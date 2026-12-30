"""
Bambu'ya doğrudan baskı: ürün başına dilimlenmiş tabla dosyaları (.gcode.3mf), baskı planı ve yazıcı kuyruğu.

- Her ürüne yazıcı modeli (A1 / P1S / P2S …) ve tabladaki adet (1–6) başına bir dosya yüklenir. Dosyanın içinden
  hangi yazıcı için dilimlendiği, süre, gram ve kullanılan filament slotları okunur; model tutmazsa kaydedilmez.
- "Bas": istenen adet tabla dosyalarıyla bölünür (önce tam adet + en az tabla, olmazsa en az fazlayla yukarı),
  seçilen yazıcılara süreye göre dengeli dağıtılır. Her yazıcının yalnız ilk tablası gönderilir, kalanı "bekliyor".
- Sıradaki tabla kendiliğinden başlamaz: kullanıcı "Tabla boşaltıldı, başlat" deyip "tabla boş" onayını verir.
- Gönderim: dosya yazıcının SD kartına FTPS ile yüklenir, MQTT "project_file" komutuyla başlatılır.
  Filament / AMS uyumu denetlenmez: dosyadaki slot düzeni olduğu gibi kullanılır (ams_mapping = 0, 1, 2 …).
- Baskı kaydı Panel'in normal baskısıdır (print_jobs): yazıcı izlemesi (bambu.py) ona bağlanır, bitince sonuç
  penceresi "Tamamlandı — stoğa ekle" ile adet düzeltilerek girilir. Hata / iptalde stok değişmez, tabla "başarısız".
"""
import hashlib
import io
import json
import os
import re
import ssl
import threading
import time
import unicodedata
import uuid
import zipfile
import xml.etree.ElementTree as ET

import bambu
import isi
import renk

_db = _lock = _get = _set = _now = None
PLATE_DIR = UPLOAD_DIR = None
on_failed = None      # sunucu verir: başarısız biten baskıyı stok değiştirmeden kapatır (job_id)
after_create = None   # sunucu verir: açılan baskıya makara atar (job_id)

MAX_QTY = 6
MODELS = ["A1", "A1 mini", "P1S", "P1P", "P2S", "X1C", "X1E", "H2D", "H2S"]
# slice_info.config'teki printer_model_id → model
MODEL_IDS = {"N2S": "A1", "N1": "A1 mini", "C12": "P1S", "C11": "P1P", "N7": "P2S", "BL-P001": "X1C", "BL-P002": "X1",
             "C13": "X1E", "O1D": "H2D", "O1S": "H2S"}
ACTIVE = {"RUNNING", "PREPARE", "PAUSE", "SLICING"}
LIVE = ("sending", "printing", "finished")   # yazıcıyı meşgul tutan durumlar
PREP_MIN = 6          # ısınma / kalibrasyon: tahmini bitişe eklenir, yazıcı başlayınca kendi süresiyle düzeltir


def init(db, lock, get_setting, set_setting, now, data_dir, upload_dir):
    global _db, _lock, _get, _set, _now, PLATE_DIR, UPLOAD_DIR
    _db, _lock, _get, _set, _now = db, lock, get_setting, set_setting, now
    PLATE_DIR = os.path.join(data_dir, "plates")
    UPLOAD_DIR = upload_dir
    os.makedirs(PLATE_DIR, exist_ok=True)
    c = _db()
    c.executescript("""
    CREATE TABLE IF NOT EXISTS product_plates (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        product_id INTEGER NOT NULL,
        model TEXT NOT NULL,
        qty INTEGER NOT NULL,
        path TEXT NOT NULL,
        orig_name TEXT,
        plate INTEGER DEFAULT 1,
        minutes INTEGER,
        grams REAL,
        filaments TEXT,
        n_filaments INTEGER,
        objects INTEGER,
        thumb TEXT,
        size INTEGER,
        md5 TEXT,
        created_at INTEGER,
        UNIQUE(product_id, model, qty)
    );
    CREATE TABLE IF NOT EXISTS print_queue (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        batch TEXT,
        product_id INTEGER,
        plate_id INTEGER,
        printer TEXT NOT NULL,
        model TEXT,
        qty INTEGER NOT NULL,
        minutes INTEGER,
        grams REAL,
        pos REAL,
        status TEXT NOT NULL DEFAULT 'waiting',
        job_id INTEGER,
        error TEXT,
        good INTEGER,
        created_at INTEGER,
        sent_at INTEGER,
        finished_at INTEGER
    );
    CREATE INDEX IF NOT EXISTS ix_pq_printer ON print_queue(printer, status);
    """)
    cols = {r[1] for r in c.execute("PRAGMA table_info(print_queue)")}
    if "ams_map" not in cols:   # dosyadaki filament no → yazıcıdaki yuva (0'dan; 4 = 2. AMS'nin 1. yuvası)
        c.execute("ALTER TABLE print_queue ADD COLUMN ams_map TEXT")
    pcols = {r[1] for r in c.execute("PRAGMA table_info(product_plates)")}
    if "bed_type" not in pcols:  # dosyanın dilimlendiği plaka (soğuk / dokulu PEI …)
        c.execute("ALTER TABLE product_plates ADD COLUMN bed_type TEXT")
    if "pauses" not in pcols:    # dosyadaki duraklatmalar [{z, layer, kind}] (custom_gcode_per_layer.xml'den)
        c.execute("ALTER TABLE product_plates ADD COLUMN pauses TEXT")
    if "fil_seq" not in pcols:   # G-code'daki renk sırası [[z, filament no]]; yalnız duraklatmalı dosyalarda okunur
        c.execute("ALTER TABLE product_plates ADD COLUMN fil_seq TEXT")
        c.execute("ALTER TABLE product_plates ADD COLUMN pause_pick TEXT")   # dosyadan okunamayan duraklatmada kullanıcının seçtiği makara
    if "bed_t" not in pcols:     # dosyadaki tabla ısısı {a: ilk katman, b: sonrası} (isi.py)
        c.execute("ALTER TABLE product_plates ADD COLUMN bed_t TEXT")
    if "opts" not in cols:      # baskı seçenekleri: tabla seviyeleme, akış / titreşim kalibrasyonu, timelapse, ilk katman denetimi
        c.execute("ALTER TABLE print_queue ADD COLUMN opts TEXT")
    c.commit()
    threading.Thread(target=_loop, daemon=True, name="kuyruk").start()


# ---------------------------------------------------------------- dosya okuma

# Bambu Studio'daki plaka adları → kısa anahtar + Türkçe ad + soğuk mu sıcak mı
BEDS = {"cool": ("cool_plate", "Soğuk plaka (Cool)", "soğuk"), "supertack": ("supertack_plate", "Cool Plate SuperTack", "soğuk"),
        "engineering": ("eng_plate", "Engineering plaka", "sıcak"), "high temp": ("hot_plate", "Pürüzsüz PEI (High Temp)", "sıcak"),
        "smooth": ("hot_plate", "Pürüzsüz PEI", "sıcak"), "textured": ("textured_plate", "Dokulu PEI", "sıcak")}


def bed_info(raw):
    r = (raw or "").lower()
    for k, v in BEDS.items():
        if k in r:
            return {"key": v[0], "label": v[1], "temp": v[2], "raw": raw}
    return {"key": None, "label": raw or None, "temp": None, "raw": raw} if raw else None


def model_name(s):
    s = re.sub(r"^\s*Bambu\s*Lab\s*", "", s or "", flags=re.I).strip()
    for m in MODELS:
        if s.lower() == m.lower():
            return m
    return s


def parse(data):
    """.gcode.3mf içinden: model, tabla no, süre (dk), gram, filamentler [{slot, color, type, g}], nesne sayısı, önizleme."""
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile:
        raise ValueError("Dosya açılamadı: .gcode.3mf (dilimlenmiş proje) olmalı")
    names = {n.lower(): n for n in z.namelist()}
    gcodes = sorted(int(m.group(1)) for n in names if (m := re.fullmatch(r"metadata/plate_(\d+)\.gcode", n)))
    if not gcodes:
        raise ValueError("Dosyada G-code yok: Bambu Studio'da dilimleyip “Dışa aktar → Dilimlenmiş tabla dosyası” (.gcode.3mf) ile kaydedin")
    plate = gcodes[0]
    info = {"plate": plate, "plates_sliced": len(gcodes), "minutes": None, "grams": None, "filaments": [], "objects": None,
            "model": None, "model_raw": None, "n_filaments": None, "thumb": None}
    ps = {}
    if "metadata/project_settings.config" in names:
        try:
            ps = json.loads(z.read(names["metadata/project_settings.config"]).decode("utf-8", "ignore"))
        except ValueError:
            ps = {}
    raw = ps.get("printer_model") or ""
    mid = None
    if "metadata/slice_info.config" in names:
        root = ET.fromstring(z.read(names["metadata/slice_info.config"]))
        pls = root.findall("plate")
        for pl in pls:
            meta = {m.get("key"): m.get("value") for m in pl.findall("metadata")}
            if len(pls) > 1 and str(meta.get("index")) != str(plate):
                continue
            mid = meta.get("printer_model_id")
            try:
                info["minutes"] = round(int(float(meta.get("prediction") or 0)) / 60) or None
            except ValueError:
                pass
            try:
                info["grams"] = round(float(meta.get("weight") or 0), 1) or None
            except ValueError:
                pass
            info["objects"] = len([o for o in pl.findall("object") if (o.get("skipped") or "false").lower() != "true"]) or None
            for f in pl.findall("filament"):
                try:
                    slot = int(f.get("id") or 1)
                    g = round(float(f.get("used_g") or 0), 1)
                except ValueError:
                    continue
                col = (f.get("color") or "")[:7].upper()
                info["filaments"].append({"slot": slot, "color": col if re.fullmatch(r"#[0-9A-F]{6}", col) else None,
                                          "type": (f.get("type") or "")[:20], "g": g})
            break
    if not info["grams"] and info["filaments"]:
        info["grams"] = round(sum(f["g"] for f in info["filaments"]), 1) or None
    cols = ps.get("filament_colour") if isinstance(ps.get("filament_colour"), list) else []
    info["n_filaments"] = max([len(cols)] + [f["slot"] for f in info["filaments"]] + [1])
    info["model_raw"] = raw or mid or ""
    info["bed"] = bed_info(ps.get("curr_bed_type") or "")
    info["model"] = model_name(raw) if raw else MODEL_IDS.get(mid or "")
    th = names.get(f"metadata/plate_{plate}.png")
    if th:
        info["thumb"] = z.read(th)
    info["pauses"] = _pauses(z, names, plate, ps)
    info["fil_seq"] = _seq(z, names, plate) if info["pauses"] else None
    info["bed_t"] = _bed_t(z, names, plate)
    return info


def _bed_t(z, names, plate):
    try:
        return isi.scan(z, names[f"metadata/plate_{plate}.gcode"])
    except (KeyError, ValueError, OSError, zipfile.BadZipFile):
        return {}


def _seq(z, names, plate):
    try:
        return renk.scan(z, names[f"metadata/plate_{plate}.gcode"])
    except Exception as e:  # noqa — sıra okunamazsa kullanıcıya sorulur
        print("Renk sırası okunamadı:", e)
        return []


# Bambu Studio / OrcaSlicer katman komutları (Metadata/custom_gcode_per_layer.xml); type sırası CustomGCode::Type'tan
_CG_TYPES = {"0": "color", "1": "pause", "2": "tool", "3": "template", "4": "custom",
             "colorchange": "color", "pauseprint": "pause", "toolchange": "tool", "template": "template", "custom": "custom"}
_PAUSE_CMDS = re.compile(r"(?im)^\s*(M400\s+U1|M601|M0|M1|PAUSE)\b")


def _num(v, default=None):
    if isinstance(v, list):
        v = v[0] if v else None
    try:
        return float(str(v).split(",")[0])
    except (TypeError, ValueError):
        return default


def _pauses(z, names, plate, ps):
    """Dosyadaki duraklatmalar (G-code taranmaz; dilimleyicinin kaydettiği katman listesinden):
    [{z, layer, kind}] — kind: 'pause' (Duraklat) ya da 'custom' (içinde duraklatma komutu olan özel G-code)."""
    n = names.get("metadata/custom_gcode_per_layer.xml")
    if not n:
        return []
    try:
        root = ET.fromstring(z.read(n))
    except ET.ParseError:
        return []
    lh, first = _num(ps.get("layer_height"), 0.2) or 0.2, _num(ps.get("initial_layer_print_height"), None)
    first = first or lh
    out = []
    for pl in root.iter("plate"):
        pi = pl.find("plate_info")
        if pi is not None and str(pi.get("id") or "1") != str(plate):
            continue
        for ly in pl.iter("layer"):
            kind = _CG_TYPES.get(str(ly.get("type") or "").strip().lower())
            code = ly.get("gcode") or ly.get("extra") or ""
            if kind == "pause" or (kind in ("custom", "template") and _PAUSE_CMDS.search(code.replace("\\n", "\n"))):
                zz = _num(ly.get("top_z"))
                if zz is None:
                    continue
                layer = max(1, round((zz - first) / lh) + 1) if lh > 0 else None
                out.append({"z": round(zz, 2), "layer": layer, "kind": "pause" if kind == "pause" else "custom"})
    return sorted(out, key=lambda x: x["z"])


def inspect(product_id, data):
    """Yüklemeden önce dosyayı oku: yazıcı modeli, tabladaki nesne → adet önerisi, plaka, süre / gram / renkler."""
    info = parse(data)
    p = _db().execute("SELECT name, COALESCE(set_size, 1) ss FROM products WHERE id=?", (product_id,)).fetchone()
    ss = max(1, int(p["ss"] or 1)) if p else 1
    obj = info.get("objects")
    qty = max(1, round(obj / ss)) if obj else None
    taken = None
    if info["model"] and qty:
        r = _db().execute("SELECT orig_name FROM product_plates WHERE product_id=? AND model=? AND qty=?", (product_id, info["model"], qty)).fetchone()
        taken = r["orig_name"] if r else None
    return {"model": info["model"], "model_raw": info["model_raw"], "known_model": info["model"] in MODELS, "objects": obj, "set_size": ss,
            "qty": qty if qty and qty <= MAX_QTY else None, "qty_raw": qty, "max_qty": MAX_QTY, "bed": info.get("bed"),
            "minutes": info["minutes"], "grams": info["grams"], "filaments": info["filaments"], "plates_sliced": info["plates_sliced"],
            "taken": taken, "pauses": info.get("pauses") or [], "thumb": ("data:image/png;base64," + __import__("base64").b64encode(info["thumb"]).decode()) if info.get("thumb") else None}


def pauses_backfill():
    """Duraklatma bilgisi olmayan eski plakalar: dosyadan yalnız katman listesi okunur (açılışta bir kez)."""
    with _lock:
        rows = _db().execute("SELECT id, path FROM product_plates WHERE pauses IS NULL").fetchall()
    for r in rows:
        try:
            with open(os.path.join(PLATE_DIR, os.path.basename(r["path"])), "rb") as f:
                z = zipfile.ZipFile(f)
                names = {n.lower(): n for n in z.namelist()}
                gc = sorted(int(m.group(1)) for n in names if (m := re.fullmatch(r"metadata/plate_(\d+)\.gcode", n)))
                ps = {}
                if "metadata/project_settings.config" in names:
                    try:
                        ps = json.loads(z.read(names["metadata/project_settings.config"]).decode("utf-8", "ignore"))
                    except ValueError:
                        ps = {}
                pz = _pauses(z, names, gc[0] if gc else 1, ps)
        except (OSError, zipfile.BadZipFile, KeyError):
            pz = []
        with _lock:
            _db().execute("UPDATE product_plates SET pauses=? WHERE id=?", (json.dumps(pz), r["id"]))
            _db().commit()
    # duraklatmalı eski dosyaların renk sırası (bir kez)
    with _lock:
        rows = _db().execute("SELECT id, path, plate FROM product_plates WHERE fil_seq IS NULL AND COALESCE(pauses,'[]') <> '[]'").fetchall()
    for r in rows:
        try:
            with open(os.path.join(PLATE_DIR, os.path.basename(r["path"])), "rb") as f:
                z = zipfile.ZipFile(f)
                sq = _seq(z, {n.lower(): n for n in z.namelist()}, r["plate"] or 1)
        except (OSError, zipfile.BadZipFile):
            sq = []
        with _lock:
            _db().execute("UPDATE product_plates SET fil_seq=? WHERE id=?", (json.dumps(sq), r["id"]))
            _db().commit()


def bed_backfill():
    """Tabla ısısı okunmamış eski dosyalar (açılışta bir kez, arka planda)."""
    with _lock:
        rows = _db().execute("SELECT id, path, plate FROM product_plates WHERE bed_t IS NULL").fetchall()
    for r in rows:
        try:
            with open(os.path.join(PLATE_DIR, os.path.basename(r["path"])), "rb") as f:
                z = zipfile.ZipFile(f)
                t = _bed_t(z, {n.lower(): n for n in z.namelist()}, r["plate"] or 1)
        except (OSError, zipfile.BadZipFile):
            t = {}
        with _lock:
            _db().execute("UPDATE product_plates SET bed_t=? WHERE id=?", (json.dumps(t), r["id"]))
            _db().commit()


def _js(v):
    try:
        return json.loads(v or "{}") or {}
    except (ValueError, TypeError):
        return {}


BED_PRESETS = {"textured_plate": 60, "hot_plate": 60, "supertack_plate": 45, "cool_plate": None, "eng_plate": None}


def bed_temps():
    """Tabla türü → basılacak ısı (Ayarlar → Tabla ısıları). None: dosyadaki ısı kalır."""
    s = _js(_get("bed_temps", "{}"))
    return {k: s.get(k, d) for k, d in BED_PRESETS.items()}


def set_bed_temps(m):
    """Yalnız gönderilen türler değişir; boş değer = dosyadaki ısı."""
    out = bed_temps()
    for k, v in (m or {}).items():
        if k not in BED_PRESETS:
            continue
        if v in (None, ""):
            out[k] = None
            continue
        try:
            v = int(v)
        except (TypeError, ValueError):
            raise ValueError("Tabla ısısı sayı olmalı")
        if not isi.LOW <= v <= isi.HIGH_DEF:
            raise ValueError(f"Tabla ısısı {isi.LOW}–{isi.HIGH_DEF} °C arasında olmalı")
        out[k] = v
    _set("bed_temps", json.dumps(out))
    return out


def _is_pla(fil):
    """Tabladaki bütün filamentler PLA mı (PLA-CF vb. dahil). Türü yazmayan dosyada hazır ısı uygulanmaz."""
    return bool(fil) and all(str(f.get("type") or "").upper().startswith("PLA") for f in fil)


def bed_target(pl, opts):
    """Seçilen tablaya göre yazılacak ısı ya da None (tabla "Dosyadaki", hazır ısı boş, PLA değil, dosya ısısı okunamadı)."""
    t = bed_temps().get((opts or {}).get("bed_type") or "auto")
    old = _js(pl.get("bed_t"))
    try:
        fil = json.loads(pl.get("filaments") or "[]")
    except ValueError:
        fil = []
    if t is None or not old.get("a") or not _is_pla(fil):
        return None
    t = min(t, isi.limits(pl.get("model"))[1])
    new = {"a": t, "b": None if old.get("b") is None else t}
    return None if new == old else new


def set_pause_pick(plate_id, z, spool_id=None, part=False):
    """Dosyadan rengi okunamayan duraklatma: takılacak makara (ya da "parça yerleştirilecek"). Dosya başına hatırlanır."""
    r = _db().execute("SELECT * FROM product_plates WHERE id=?", (plate_id,)).fetchone()
    if not r:
        raise ValueError("Dosya bulunamadı")
    z = next((p["z"] for p in json.loads(r["pauses"] or "[]") if abs(p["z"] - float(z)) < 0.005), None)
    if z is None:
        raise ValueError("Duraklatma bulunamadı")
    if spool_id and not _db().execute("SELECT 1 FROM spools WHERE id=?", (int(spool_id),)).fetchone():
        raise ValueError("Makara bulunamadı")
    m = json.loads(r["pause_pick"] or "{}")
    m[str(z)] = {"spool_id": int(spool_id)} if spool_id else {"part": True}
    if not spool_id and not part:
        m.pop(str(z))
    _db().execute("UPDATE product_plates SET pause_pick=? WHERE id=?", (json.dumps(m), plate_id))
    return _clean_plate(_db().execute("SELECT * FROM product_plates WHERE id=?", (plate_id,)).fetchone())


def set_loaded(printer, tray, fil, reported):
    """Duraklamada takılan makara: yuva kaydı ve "en son takılı renk" yenilenir, sonraki baskı doğru yuvayı bilir."""
    with _lock:
        try:
            a = json.loads(_get("ams_slots", "{}") or "{}") or {}
        except ValueError:
            a = {}
        m = a.setdefault(printer, {})
        m.pop(str(tray), None)
        if fil.get("spool_id"):
            for k in [k for k, v in m.items() if v == fil["spool_id"]]:
                m.pop(k)
            m[str(tray)] = fil["spool_id"]
        _set("ams_slots", json.dumps(a))
    remember_trays(printer, {tray: (fil["color"], fil.get("type") or "PLA")}, reported)


def _clean_plate(r):
    d = dict(r)
    d["bed"] = bed_info(d.get("bed_type") or "")
    try:
        d["pauses"] = renk.pause_view(d)
    except (ValueError, KeyError, TypeError):
        d["pauses"] = []
    t = _js(d.pop("bed_t", None))
    d["heat"] = {**t, "max": isi.limits(d.get("model"))[1]} if t.get("a") else None
    d.pop("fil_seq", None)
    d.pop("pause_pick", None)
    try:
        d["filaments"] = json.loads(d.get("filaments") or "[]")
    except ValueError:
        d["filaments"] = []
    if d["heat"]:
        d["heat"]["pla"] = _is_pla(d["filaments"])
    d.pop("path", None)
    return d


def plates(product_id):
    return [_clean_plate(r) for r in _db().execute("SELECT * FROM product_plates WHERE product_id=? ORDER BY model, qty", (product_id,))]


def summary():
    """Ürün listesi için: ürün → [[model, adet], …] ve kuyrukta bekleyen adet."""
    out, q = {}, {}
    for r in _db().execute("SELECT product_id, model, qty FROM product_plates ORDER BY qty"):
        out.setdefault(r["product_id"], []).append([r["model"], r["qty"]])
    for r in _db().execute("SELECT product_id, SUM(qty) n FROM print_queue WHERE status='waiting' GROUP BY product_id"):
        q[r["product_id"]] = r["n"]
    return out, q


def save_plate(product_id, model, qty, data, orig_name):
    """Yükleneni okur, modeli doğrular, diske yazar. Aynı hücrede eski dosya varsa yerine geçer."""
    model = model_name(model)
    if model not in MODELS:
        raise ValueError("Bilinmeyen yazıcı modeli")
    if not 1 <= qty <= MAX_QTY:
        raise ValueError(f"Tabla adedi 1–{MAX_QTY} olmalı")
    info = parse(data)
    if not info["model"]:
        raise ValueError("Dosyada hangi yazıcı için dilimlendiği yazmıyor; Bambu Studio / OrcaSlicer ile dilimlenmiş .gcode.3mf yükleyin")
    if info["model"] != model:
        raise ValueError(f"Bu dosya {info['model']} için dilimlenmiş; {model} satırına yüklenemez")
    name = f"{uuid.uuid4().hex}.gcode.3mf"
    with open(os.path.join(PLATE_DIR, name), "wb") as f:
        f.write(data)
    thumb = None
    if info["thumb"]:
        tn = f"{uuid.uuid4().hex}.png"
        with open(os.path.join(UPLOAD_DIR, tn), "wb") as f:
            f.write(info["thumb"])
        thumb = f"/uploads/{tn}"
    warn = []
    if info["plates_sliced"] > 1:
        warn.append(f"Dosyada {info['plates_sliced']} dilimlenmiş tabla var; {info['plate']}. tabla basılacak")
    with _lock:
        old = _db().execute("SELECT * FROM product_plates WHERE product_id=? AND model=? AND qty=?", (product_id, model, qty)).fetchone()
        busy = old and _db().execute("SELECT 1 FROM print_queue WHERE plate_id=? AND status IN ('waiting','sending')", (old["id"],)).fetchone()
        if busy:
            os.remove(os.path.join(PLATE_DIR, name))
            raise ValueError("Bu dosya kuyrukta bekleyen bir tablada kullanılıyor; önce o tablayı iptal edin")
        if old:
            _db().execute("DELETE FROM product_plates WHERE id=?", (old["id"],))
            _rm(old)
        cur = _db().execute(
            """INSERT INTO product_plates(product_id,model,qty,path,orig_name,plate,minutes,grams,filaments,n_filaments,objects,thumb,size,md5,created_at,bed_type,pauses,fil_seq,pause_pick,bed_t)
               VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (product_id, model, qty, name, (orig_name or "")[:160], info["plate"], info["minutes"], info["grams"],
             json.dumps(info["filaments"]), info["n_filaments"], info["objects"], thumb, len(data), hashlib.md5(data).hexdigest(), _now(),
             (info.get("bed") or {}).get("raw"), json.dumps(info.get("pauses") or []),
             json.dumps(info["fil_seq"]) if info.get("fil_seq") is not None else None, old["pause_pick"] if old else None, json.dumps(info.get("bed_t") or {})))
        _db().commit()
        row = _db().execute("SELECT * FROM product_plates WHERE id=?", (cur.lastrowid,)).fetchone()
    d = _clean_plate(row)
    d["warnings"] = warn
    return d


def _rm(row):
    try:
        os.remove(os.path.join(PLATE_DIR, os.path.basename(row["path"])))
    except OSError:
        pass


def delete_plate(plate_id):
    r = _db().execute("SELECT * FROM product_plates WHERE id=?", (plate_id,)).fetchone()
    if not r:
        raise ValueError("Dosya bulunamadı")
    if _db().execute("SELECT 1 FROM print_queue WHERE plate_id=? AND status IN ('waiting','sending')", (plate_id,)).fetchone():
        raise ValueError("Bu dosya kuyrukta bekleyen bir tablada kullanılıyor; önce o tablayı iptal edin")
    _db().execute("DELETE FROM product_plates WHERE id=?", (plate_id,))
    _rm(r)
    return {"ok": True}


# ---------------------------------------------------------------- yazıcılar

def printers():
    """Bambu bağlantısı olan yazıcılar: ad, model, canlı durum."""
    live = {p["name"]: p for p in bambu.snapshot()["printers"]}
    out = []
    for c in bambu.configs():
        if c.get("kind") != "bambu":
            continue
        st = live.get(c["name"]) or {}
        state = (st.get("state") or "").upper()
        busy = _db().execute("SELECT id, status FROM print_queue WHERE printer=? AND status IN ('sending','printing') LIMIT 1",
                             (c["name"],)).fetchone()
        # biten tablanın sonucu girilmedi: tabla büyük ihtimalle hâlâ dolu, yeni iş kendiliğinden gönderilmez
        full = _db().execute("SELECT 1 FROM print_queue WHERE printer=? AND status='finished' LIMIT 1", (c["name"],)).fetchone()
        out.append({"name": c["name"], "model": c.get("model") or "", "ams": c.get("ams", True), "online": bool(st.get("online")),
                    "state": state, "percent": st.get("percent"), "remaining_min": st.get("remaining_min"), "error": st.get("error"),
                    "file": st.get("file") or "", "bed_full": bool(full),
                    "free": bool(st.get("online")) and state not in ACTIVE and not busy and not full})
    return out


def _cfg(name):
    return next((c for c in bambu.configs() if c["name"] == name and c.get("kind") == "bambu"), None)


# ---------------------------------------------------------------- plan

def _combo(sizes, target):
    """sizes: {adet: dakika}. Tam `target` için en az tabla; yoksa en az fazlayla. (adetler listesi, toplam) döner."""
    if not sizes:
        return None, 0
    top = target + max(sizes)
    best = [None] * (top + 1)        # n -> (tabla, dakika, [adetler])
    best[0] = (0, 0, [])
    for n in range(1, top + 1):
        for s, m in sizes.items():
            if s <= n and best[n - s] is not None:
                c = best[n - s]
                cand = (c[0] + 1, c[1] + m, sorted(c[2] + [s], reverse=True))
                if best[n] is None or cand[:2] < best[n][:2]:
                    best[n] = cand
    for n in range(target, top + 1):
        if best[n] is not None:
            return best[n][2], n
    return None, 0


def plan(product_id, qty, names):
    qty = max(1, min(999, int(qty or 1)))
    pls = {}
    for r in _db().execute("SELECT * FROM product_plates WHERE product_id=?", (product_id,)):
        pls.setdefault(r["model"], {})[r["qty"]] = r
    prs = {p["name"]: p for p in printers()}
    use = [n for n in names if n in prs and pls.get(prs[n]["model"])]
    if not use:
        return {"ok": False, "error": "Seçili yazıcılar için bu ürünün baskı dosyası yok", "plates": [], "printers": []}
    # birleşik adetler: her adet için en hızlı yazıcının süresi (bölmeyi belirler)
    sizes = {}
    for n in use:
        for q, r in pls[prs[n]["model"]].items():
            m = r["minutes"] or 60
            sizes[q] = min(sizes.get(q, m), m)
    combo, total = _combo(sizes, qty)
    if not combo:
        return {"ok": False, "error": "Bu adet mevcut dosyalarla bölünemedi", "plates": [], "printers": []}
    # yazıcının şu anki yükü: basılan işin kalanı + kuyrukta bekleyenler
    load = {}
    for n in use:
        p = prs[n]
        cur = (p["remaining_min"] or 0) if p["state"] in ACTIVE else 0
        wait = _db().execute("SELECT COALESCE(SUM(minutes),0) FROM print_queue WHERE printer=? AND status='waiting'", (n,)).fetchone()[0]
        load[n] = cur + (wait or 0)
    base = dict(load)
    out = []
    for q in sorted(combo, key=lambda x: -sizes[x]):        # uzun tablalar önce (en uzun işi en boş yazıcıya)
        cand = [(load[n] + (pls[prs[n]["model"]][q]["minutes"] or 60), n) for n in use if q in pls[prs[n]["model"]]]
        fin, n = min(cand)
        r = pls[prs[n]["model"]][q]
        load[n] = fin
        out.append({"printer": n, "qty": q, "plate_id": r["id"], "minutes": r["minutes"], "grams": r["grams"],
                    "filaments": json.loads(r["filaments"] or "[]"), "thumb": r["thumb"]})
    by = []
    for n in use:
        mine = [x for x in out if x["printer"] == n]
        if mine:
            mine.sort(key=lambda x: -x["qty"])
            by.append({"name": n, "model": prs[n]["model"], "plates": mine, "minutes": sum(x["minutes"] or 0 for x in mine),
                       "queued_before": base[n], "ends_in": load[n]})
    order = [x for b in by for x in b["plates"]]
    return {"ok": True, "target": qty, "total": total, "extra": total - qty, "split": sorted(combo, reverse=True),
            "plates": order, "printers": by, "makespan": max(b["ends_in"] for b in by),
            "grams": round(sum(x["grams"] or 0 for x in order), 1), "minutes": sum(x["minutes"] or 0 for x in order)}


def _clean_map(m):
    """{"1": 2, "2": 0, …}: dosyadaki filament no → yuva (0–15). Geçersizler atılır."""
    out = {}
    for k, v in (m or {}).items():
        try:
            k, v = int(k), int(v)
        except (TypeError, ValueError):
            continue
        if 1 <= k <= 32 and 0 <= v <= 15:
            out[str(k)] = v
    return out


PRINT_OPTS = {"bed_leveling": True, "flow_cali": False, "vibration_cali": False, "timelapse": False, "layer_inspect": False}
BED_TYPES = {"auto", "textured_plate", "hot_plate", "cool_plate", "eng_plate", "supertack_plate"}


def _clean_opts(o):
    if not isinstance(o, dict):
        return None
    out = {k: bool(o[k]) for k in PRINT_OPTS if k in o}
    if o.get("bed_type") in BED_TYPES:
        out["bed_type"] = o["bed_type"]
    return out or None


def start(product_id, qty, names, empty_ok, maps=None, opts=None, repeat=1):
    """empty_ok yoksa tablalar yalnız kuyruğa girer; yazıcı boşalınca "tabla boş mu" sorulur.
    repeat: aynı plan art arda kaç kez kuyruğa girsin (her yazıcının tablaları o kadar tekrarlanır)."""
    repeat = max(1, min(20, int(repeat or 1)))
    pl = plan(product_id, qty, names)
    if not pl["ok"]:
        raise ValueError(pl["error"])
    batch = uuid.uuid4().hex[:10]
    t = _now()
    sent, queued = [], []
    with _lock:
        first = {}
        for b in pl["printers"]:
            had = _db().execute("SELECT COUNT(*) FROM print_queue WHERE printer=? AND status IN ('waiting','sending','printing','finished')",
                                (b["name"],)).fetchone()[0]
            pos = _db().execute("SELECT COALESCE(MAX(pos),0) FROM print_queue WHERE printer=? AND status='waiting'", (b["name"],)).fetchone()[0]
            for k, x in enumerate(b["plates"] * repeat):
                am = _clean_map((maps or {}).get(b["name"]))
                op = _clean_opts((opts or {}).get(b["name"]) if isinstance(opts, dict) and b["name"] in opts else opts)
                cur = _db().execute(
                    """INSERT INTO print_queue(batch,product_id,plate_id,printer,model,qty,minutes,grams,pos,status,created_at,ams_map,opts)
                       VALUES(?,?,?,?,?,?,?,?,?,'waiting',?,?,?)""",
                    (batch, product_id, x["plate_id"], b["name"], b["model"], x["qty"], x["minutes"], x["grams"], pos + k + 1, t,
                     json.dumps(am) if am else None, json.dumps(op) if op else None))
                if k == 0 and not had:
                    first[b["name"]] = cur.lastrowid
                queued.append(cur.lastrowid)
        _db().commit()
    errors = []
    busy = {p["name"] for p in printers() if not p["online"] or p["state"] in ACTIVE} if first else set()
    for n, qid in first.items():
        if not empty_ok or n in busy:   # basan / çevrimdışı yazıcıda bekler, bitince tabla onayı sorulur
            continue
        try:
            send(qid, True, _locked=False)
            sent.append(qid)
        except ValueError as e:
            errors.append(f"{n}: {e}")
    return {"batch": batch, "plan": pl, "sent": sent, "queued": [q for q in queued if q not in sent], "errors": errors}


# ---------------------------------------------------------------- gönderim

def _ascii(s):
    s = unicodedata.normalize("NFKD", (s or "").translate(str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")))
    s = re.sub(r"[^A-Za-z0-9_-]+", "_", s.encode("ascii", "ignore").decode()).strip("_")
    return s[:40] or "baski"


def _hex_rgb(h):
    h = (h or "").lstrip("#")
    try:
        return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    except (ValueError, IndexError):
        return None


def col_dist(a, b):
    """İki renk arası algısal uzaklık (istemcideki colDist ile aynı ölçek)."""
    x, y = _hex_rgb(a), _hex_rgb(b)
    if not x or not y:
        return 999
    rm = (x[0] + y[0]) / 2
    dr, dg, db = x[0] - y[0], x[1] - y[1], x[2] - y[2]
    return ((2 + rm / 256) * dr * dr + 4 * dg * dg + (2 + (255 - rm) / 256) * db * db) ** .5 / 3


def tray_plan(q, pl):
    """{yuva: (renk, tür)}: bu tablada hangi yuvaya hangi renk takılı olmalı (aynı yuvayı paylaşanlardan ilki)."""
    try:
        amap = json.loads(q["ams_map"] or "{}") or {}
        fil = json.loads(pl["filaments"] or "[]") or []
    except (ValueError, TypeError):
        return {}
    out = {}
    for f in sorted(fil, key=lambda x: int(x.get("slot") or 0)):
        try:
            i = int(f.get("slot") or 0)
        except (TypeError, ValueError):
            continue
        if i < 1 or not f.get("color"):
            continue
        tray = int(amap[str(i)]) if str(i) in amap else i - 1
        if 0 <= tray <= 15 and tray not in out:
            out[tray] = (f["color"][:7].upper(), (f.get("type") or "PLA"))
    return out


def ams_last():
    try:
        return json.loads(_get("ams_last", "{}") or "{}")
    except ValueError:
        return {}


def remember_trays(printer, trays, reported):
    """Yazıcıda en son hangi yuvada hangi rengin takılı olduğunu hatırla. rep: o an yazıcının bildirdiği renk
    (yazıcıdan sonradan elle değiştirilirse fark edilsin diye)."""
    with _lock:
        a = ams_last()
        m = a.setdefault(printer, {})
        for tray, (c, ty) in trays.items():
            m[str(tray)] = {"c": c, "ty": ty, "rep": reported.get(tray), "t": _now()}
        _set("ams_last", json.dumps(a))
        _db().commit()


def _assign_mapped_spools(jid, q, pl):
    """Renk eşlemesi + AMS yuvası kayıtları: dosyadaki her filamentin hangi makaradan basılacağı bellidir.
    Gram o makaraya yazılır; baskı bitince oradan düşer (renkten tahmin gerekmez)."""
    try:
        slots = (json.loads(_get("ams_slots", "{}") or "{}") or {}).get(q["printer"]) or {}
        amap = json.loads(q["ams_map"] or "{}") or {}
        fil = json.loads(pl["filaments"] or "[]") or []
    except (ValueError, TypeError):
        return
    if not fil:
        return
    # yuvaya kayıtlı makara bu tablanın rengini tutmuyorsa (makara değişmiş): stoktan aynı renkte makara bul, yoksa kaydı kaldır
    changed = False
    for tray, (c, ty) in tray_plan(q, pl).items():
        sid = slots.get(str(tray))
        cur = _db().execute("SELECT color_hex FROM spools WHERE id=?", (int(sid),)).fetchone() if sid else None
        if cur and col_dist(cur["color_hex"], c) <= 30:
            continue
        cand = sorted(((col_dist(r["color_hex"], c), r["id"]) for r in _db().execute(
            "SELECT id, color_hex, material FROM spools WHERE archived=0 AND COALESCE(remaining, 1) > 0 AND UPPER(COALESCE(material,'')) LIKE ?",
            ((ty or "PLA").upper().split("-")[0].split(" ")[0] + "%",)) if int(r["id"]) not in [int(v) for k, v in slots.items() if k != str(tray)]), key=lambda x: x[0])
        if cand and cand[0][0] <= 18:
            slots[str(tray)] = cand[0][1]
        elif sid:
            slots.pop(str(tray), None)
        else:
            continue
        changed = True
    if changed:
        try:
            a = json.loads(_get("ams_slots", "{}") or "{}") or {}
        except ValueError:
            a = {}
        a[q["printer"]] = slots
        _set("ams_slots", json.dumps(a))
    first = tray_plan(q, pl)
    per = {}
    for f in fil:
        try:
            i, g = int(f.get("slot") or 0), float(f.get("g") or 0)
        except (TypeError, ValueError):
            continue
        if i < 1 or g <= 0:
            continue
        tray = int(amap[str(i)]) if str(i) in amap else i - 1
        sid = slots.get(str(tray))
        if tray in first and f.get("color") and col_dist(first[tray][0], f["color"]) > 18:   # yuvayı paylaşan sonraki renk: kendi makarasından düşer
            sp = renk.best_spool(f["color"][:7], f.get("type"))
            sid = sp["id"] if sp else None
        if not sid or not _db().execute("SELECT 1 FROM spools WHERE id=? AND archived=0", (int(sid),)).fetchone():
            continue
        per[int(sid)] = per.get(int(sid), 0) + g
    for sid, g in per.items():
        _db().execute("INSERT INTO job_spools(job_id,spool_id,grams) VALUES(?,?,?)", (jid, sid, round(g, 1)))


def send(qid, empty_ok, _locked=False):
    """Kuyruktaki tablayı yazıcıya gönderir. Tabla boş onayı olmadan gönderilmez."""
    if not empty_ok:
        raise ValueError("Tabla boş mu? Onay olmadan baskı gönderilmez")
    with _lock:
        q = _db().execute("SELECT * FROM print_queue WHERE id=?", (qid,)).fetchone()
        if not q:
            raise ValueError("Tabla bulunamadı")
        if q["status"] != "waiting":
            raise ValueError("Bu tabla beklemede değil")
        cfg = _cfg(q["printer"])
        if not cfg:
            raise ValueError("Yazıcının Bambu bağlantısı yok (Ayarlar → Makineler)")
        pr = next((p for p in printers() if p["name"] == q["printer"]), None)
        if not pr or not pr["online"]:
            raise ValueError("Yazıcı çevrimdışı")
        if pr["state"] in ACTIVE:
            raise ValueError("Yazıcı şu an basıyor")
        if _db().execute("SELECT 1 FROM print_queue WHERE printer=? AND status IN ('sending','printing') AND id<>?", (q["printer"], qid)).fetchone():
            raise ValueError("Bu yazıcıya gönderilmiş başka bir tabla var")
        pl = _db().execute("SELECT * FROM product_plates WHERE id=?", (q["plate_id"],)).fetchone()
        if not pl or not os.path.exists(os.path.join(PLATE_DIR, pl["path"])):
            raise ValueError("Tabla dosyası bulunamadı (silinmiş olabilir)")
        p = _db().execute("SELECT * FROM products WHERE id=?", (q["product_id"],)).fetchone()
        t = _now()
        cur = _db().execute(
            """INSERT INTO print_jobs(product_id,print_type,quantity,printer,note,started_at,ends_at,status,bambu_state)
               VALUES(?,?,?,?,?,?,?,'printing','PREPARE')""",
            (q["product_id"], (p["print_type"] if p else None) or "FDM", q["qty"], q["printer"],
             f"Panel → {q['printer']}: {pl['orig_name'] or 'tabla'}", t, t + ((pl["minutes"] or 60) + PREP_MIN) * 60))
        jid = cur.lastrowid
        _db().execute("UPDATE print_queue SET status='sending', job_id=?, sent_at=?, error=NULL WHERE id=?", (jid, t, qid))
        if cfg.get("ams", True):
            try:
                _assign_mapped_spools(jid, q, pl)
            except Exception as e:  # noqa — eşlenemezse renkten tahmin (after_create) devreye girer
                print("Eşlenen makara atama hatası:", e)
        _db().commit()
        if after_create:
            try:
                after_create(jid)
                _db().commit()
            except Exception as e:  # noqa
                print("Makara atama hatası:", e)
    try:
        amap = json.loads(q["ams_map"] or "{}")
    except ValueError:
        amap = {}
    try:
        opts = json.loads(q["opts"] or "{}") or {}
    except (ValueError, IndexError, KeyError):
        opts = {}
    threading.Thread(target=_do_send, args=(qid, jid, dict(cfg), dict(pl), (p["name"] if p else "baski"), amap, opts), daemon=True,
                     name=f"kuyruk-send-{qid}").start()
    return {"ok": True, "job_id": jid}


def _stor(f, path, data):
    """STOR; Bambu'nun FTP sunucusu TLS kapanışını beklemez, unwrap takılır: veriyi yollayıp bağlantıyı kapat."""
    conn = f.transfercmd(f"STOR {path}")
    try:
        conn.settimeout(60)
        mv = memoryview(data)
        for i in range(0, len(data), 64 * 1024):
            conn.sendall(mv[i:i + 64 * 1024])
    finally:
        try:
            conn.close()
        except Exception:
            pass
    try:
        f.voidresp()
    except Exception:  # noqa — yanıt gelmese de dosya yazılmış olabilir; boyutla doğrulanır
        pass
    try:
        got = f.size(path)
    except Exception:  # noqa
        got = None
    if got is not None and got != len(data):
        raise RuntimeError(f"dosya eksik yüklendi ({got}/{len(data)} bayt)")


def _ftp_lines(f, cmd):
    """LIST / NLST. Bambu'nun FTP sunucusu TLS kapanışını (close_notify) göndermez; ftplib unwrap'ta takılıp hata verir.
    Bu yüzden eski temizlik hiç çalışmıyordu. Satırları okuyup bağlantıyı kendimiz kapatıyoruz."""
    conn = f.transfercmd(cmd)
    buf = b""
    try:
        conn.settimeout(15)
        while True:
            try:
                ch = conn.recv(65536)
            except (ssl.SSLError, OSError):
                break
            if not ch:
                break
            buf += ch
    finally:
        try:
            conn.close()
        except Exception:  # noqa
            pass
    try:
        f.voidresp()
    except Exception:  # noqa
        pass
    return [x for x in buf.decode("utf-8", "replace").splitlines() if x.strip()]


def ftp_list(f, d):
    """d klasöründeki dosyalar: [{name, size, date}] (klasörler hariç)."""
    out = []
    try:
        for ln in _ftp_lines(f, f"LIST {d}"):
            parts = ln.split(None, 8)
            if len(parts) < 9 or ln[:1] == "d":
                continue
            try:
                size = int(parts[4])
            except ValueError:
                size = None
            out.append({"name": parts[8].split("/")[-1], "size": size, "date": " ".join(parts[5:8])})
        if out:
            return out
    except Exception:  # noqa
        pass
    try:   # LIST desteklenmezse yalnız adlar
        return [{"name": n.split("/")[-1], "size": None, "date": ""} for n in _ftp_lines(f, f"NLST {d}") if "." in n.split("/")[-1]]
    except Exception:  # noqa
        return []


KEEP_FILES = 12          # yazıcı başına Panel'in sakladığı dosya: en son kullanılanlar kalır, gerisi silinir
_PF_RX = re.compile(r"^astera_p(\d+)_")


def _pf_used():
    try:
        return json.loads(_get("pf_used", "{}") or "{}")
    except ValueError:
        return {}


def _pf_touch(printer, name, drop=()):
    with _lock:
        u = _pf_used()
        m = u.setdefault(printer, {})
        if name:
            m[name] = _now()
        for n in drop:
            m.pop(n, None)
        _set("pf_used", json.dumps(u))
        _db().commit()


def on_printer():
    """{yazıcı: [plaka id, …]}: Panel'in yazıcıya yüklediği (bildiği) dosyalar; yeniden gönderilmez."""
    out = {}
    for pr, m in _pf_used().items():
        ids = sorted({int(x.group(1)) for x in (_PF_RX.match(n) for n in m) if x})
        if ids:
            out[pr] = ids
    return out


def _cleanup(f, rdir, printer, keep_name):
    """Panel'in eski dosyalarını sil: eski adlandırma (astera_<kuyruk no>_…) hepsi, yenilerden en son kullanılan KEEP_FILES kalır."""
    used = _pf_used().get(printer, {})
    files = [x["name"] for x in ftp_list(f, rdir) if x["name"].startswith("astera_")]
    ours = sorted([n for n in files if _PF_RX.match(n)], key=lambda n: used.get(n, 0), reverse=True)
    drop = [n for n in files if not _PF_RX.match(n)] + [n for n in ours[KEEP_FILES:] if n != keep_name]
    gone = []
    for n in drop:
        try:
            f.delete(rdir + n)
            gone.append(n)
        except Exception:  # noqa
            pass
    missing = [n for n in used if n not in files and n != keep_name]
    if gone or missing:
        _pf_touch(printer, None, drop=gone + missing)


NEW_FW_MODELS = {"P2S", "H2D", "H2S", "H2C", "X2D"}


def _new_fw(cfg):
    return (cfg.get("model") or "").upper().replace(" ", "") in NEW_FW_MODELS


def _plate_md5(data, plate):
    """Tabladaki G-code'un MD5'i (3mf içindeki .md5 dosyası, yoksa hesaplanır)."""
    import io
    import zipfile
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            nm = f"Metadata/plate_{plate}.gcode"
            try:
                v = z.read(nm + ".md5").decode("ascii", "ignore").strip()
                if len(v) == 32:
                    return v.upper()
            except KeyError:
                pass
            return hashlib.md5(z.read(nm)).hexdigest().upper()
    except Exception:  # noqa
        return None


def _do_send(qid, jid, cfg, pl, pname, amap=None, opts=None):
    err = None
    try:
        with open(os.path.join(PLATE_DIR, pl["path"]), "rb") as fh:
            data = fh.read()
        heat = bed_target(pl, opts)
        if heat:   # seçilen tablanın hazır ısısı: yalnız giden kopyada; adı değiştiği için yazıcıdaki eski kopya kullanılmaz
            data = isi.patch(data, pl["plate"] or 1, _js(pl.get("bed_t")), heat)
        # aynı dosyanın adı hep aynı: yazıcıda varsa yeniden yüklenmez (SD kart dolmaz, gönderim hızlanır)
        name = f"astera_p{pl['id']}_{_ascii(pname)[:32]}_{pl['qty']}x_{hashlib.md5(data).hexdigest()[:6]}.gcode.3mf"
        newfw = _new_fw(cfg)
        rdir = "/"
        f = bambu._ftps(cfg["ip"], cfg["code"])

        def have(path):
            try:
                return f.size(path) == len(data)
            except Exception:  # noqa
                return False
        try:
            if newfw:
                # P2S / H2 serisi file:///sdcard/ yolunu reddeder (0500-4002); dosya cache/ içinde, adres ftp:///cache/
                if have("/cache/" + name):
                    rdir = "/cache/"
                else:
                    try:
                        try:
                            f.mkd("/cache")
                        except Exception:  # noqa — zaten var
                            pass
                        _stor(f, "/cache/" + name, data)
                        rdir = "/cache/"
                    except Exception:  # noqa — cache/ yazılamadıysa köke
                        if not have("/" + name):
                            _stor(f, "/" + name, data)
            elif not have("/" + name):
                _stor(f, "/" + name, data)
            _pf_touch(cfg["name"], name)
            try:   # eski / fazla Panel dosyalarını sil; olmazsa önemli değil
                _cleanup(f, rdir, cfg["name"], name)
            except Exception:  # noqa
                pass
        finally:
            try:
                f.quit()
            except Exception:  # noqa
                pass
        w = bambu._threads.get(cfg["name"])
        if not w or not hasattr(w, "command"):
            raise RuntimeError("yazıcı bağlantısı kapalı")
        if _new_fw(cfg) and (_get("bp_marker_skip", "1") or "1") == "1":
            bambu.xcam(cfg["name"], "buildplate_marker_detector", False, 4)   # tabla işareti uyarısı baskıyı durdurmasın
        if cfg.get("ams", True):
            # yuvaların yazıcıdaki renk ayarını bu tablaya göre güncelle (Generic + renk) ve hatırla
            try:
                rep = bambu.tray_colors(cfg["name"])
                units = (max(rep) // 4 + 1) if rep else 1
                want = {t: v for t, v in tray_plan({"ams_map": json.dumps(amap or {})}, pl).items() if t < units * 4}
                for tray, (c, ty) in want.items():
                    if col_dist(rep.get(tray), c) > 20:
                        bambu.set_tray(cfg["name"], tray, c, ty)
                if want:
                    remember_trays(cfg["name"], want, rep)
            except Exception as e:  # noqa
                print("AMS renk ayarı yazılamadı:", e)
        o = {**PRINT_OPTS, **(opts or {})}
        n_fil = max(1, int(pl.get("n_filaments") or 1))
        body = {"print": {"command": "project_file", "param": f"Metadata/plate_{pl['plate'] or 1}.gcode",
                          "project_id": "0", "profile_id": "0", "task_id": "0", "subtask_id": "0",
                          "subtask_name": name[:-len(".gcode.3mf")], "file": name,
                          "url": ("ftp://" + rdir + name) if newfw else (_get("bambu_url_prefix", "file:///sdcard/") or "file:///sdcard/") + name,
                          "md5": (_plate_md5(data, pl['plate'] or 1) if newfw else None) or hashlib.md5(data).hexdigest().upper(),
                          "timelapse": o["timelapse"], "bed_type": o.get("bed_type") or "auto",
                          "bed_levelling": o["bed_leveling"], "bed_leveling": o["bed_leveling"], "flow_cali": o["flow_cali"],
                          "vibration_cali": o["vibration_cali"], "layer_inspect": o["layer_inspect"], "use_ams": bool(cfg.get("ams", True))}}
        if cfg.get("ams", True):
            # dosyadaki filament i → yuva: kullanıcının eşlemesi, yoksa dilimlendiği sıra
            # (eşleme varken tablada kullanılmayan filamentler -1: Bambu Studio da böyle yollar)
            used = set()
            try:
                used = {int(f["slot"]) for f in json.loads(pl.get("filaments") or "[]")}
            except (ValueError, TypeError, KeyError):
                pass
            body["print"]["ams_mapping"] = [int(amap[str(i + 1)]) if str(i + 1) in (amap or {}) else (i if not amap or (i + 1) in used else -1)
                                            for i in range(min(n_fil, 16))]
            if newfw:   # yeni yazılım: yuva ayrıca {ams_id, slot_id} olarak da istenir
                body["print"]["ams_mapping2"] = [{"ams_id": t // 4, "slot_id": t % 4} if t >= 0 else {"ams_id": 255, "slot_id": 255}
                                                 for t in body["print"]["ams_mapping"]]
        try:   # hata penceresinde yuva renkleri dosyadakiler olsun
            fl = json.loads(pl.get("filaments") or "[]")
            # hata penceresindeki yuva renkleri: dosya rengi, eşlendiği yuvaya
            bambu._pending_colors[cfg["name"]] = {str(int((amap or {}).get(str(f["slot"]), f["slot"] - 1)) % 4 + 1): f["color"] for f in fl if f.get("color")}
        except (ValueError, TypeError, KeyError):
            pass
        resp = w.command(body, timeout=25)
        if resp is not None and str(resp.get("result", "success")).lower() not in ("success", "ok"):
            raise RuntimeError(f"yazıcı reddetti: {resp.get('reason') or resp.get('result')}")
    except Exception as e:  # noqa
        err = str(e) or e.__class__.__name__
        if "530" in err or "login" in err.lower():
            err = "FTP girişi reddedildi (erişim kodu doğru mu?)"
        elif isinstance(e, OSError) and "reddetti" not in err:
            err = f"dosya yazıcıya yüklenemedi: {err}"
    with _lock:
        if err:
            # baskı başlamadı: kaydı geri al, stok / filament değişmez
            _db().execute("DELETE FROM job_spools WHERE job_id=?", (jid,))
            _db().execute("DELETE FROM print_jobs WHERE id=? AND status='printing'", (jid,))
            _db().execute("UPDATE print_queue SET status='failed', error=?, job_id=NULL, finished_at=? WHERE id=?", (err[:300], _now(), qid))
        else:
            _db().execute("UPDATE print_queue SET status='printing' WHERE id=? AND status='sending'", (qid,))
        _db().commit()


# ---------------------------------------------------------------- durum takibi

def refresh():
    """Kuyruktaki gönderilmiş tablaların durumunu bağlı baskı kaydından günceller. Kilit altında çağrılır."""
    t = _now()
    live = {p["name"]: p for p in bambu.snapshot()["printers"]}
    changed = False
    for q in _db().execute("SELECT * FROM print_queue WHERE status IN ('printing','finished')").fetchall():
        j = _db().execute("SELECT * FROM print_jobs WHERE id=?", (q["job_id"],)).fetchone() if q["job_id"] else None
        new, err, good = q["status"], None, None
        if not j:
            new, err = "failed", "Baskı kaydı silindi"
        elif j["status"] == "printing":
            st = (j["bambu_state"] or "").upper()
            lst = ((live.get(q["printer"]) or {}).get("state") or "").upper()
            if st == "FAILED":
                new, err = "failed", "Yazıcı hata verdi ya da baskı iptal edildi"
                if on_failed:
                    try:
                        on_failed(j["id"])
                    except Exception as e:  # noqa
                        print("Başarısız baskı kapatılamadı:", e)
            elif j["bambu_task"] and (st == "FINISH" or (j["ends_at"] <= t and st not in ACTIVE)):
                new = "finished"
            elif not j["bambu_task"] and t - (q["sent_at"] or t) > 600 and lst not in ACTIVE:
                # 10 dakikada yazıcı baskıya hiç başlamadı (dosya açılamadı, kapak / tabla uyarısı …)
                _db().execute("DELETE FROM job_spools WHERE job_id=?", (j["id"],))
                _db().execute("DELETE FROM print_jobs WHERE id=?", (j["id"],))
                new, err = "failed", "Yazıcı baskıyı başlatmadı (yazıcı ekranına bakın)"
        elif j["status"] in ("success", "partial"):
            new, good = "done", j["good_quantity"]
        else:
            new, err = "failed", "Sonuç: başarısız" if j["status"] == "failed" else "İptal edildi"
        if new != q["status"] or good is not None and good != q["good"]:
            _db().execute("UPDATE print_queue SET status=?, error=COALESCE(?, error), good=COALESCE(?, good), finished_at=COALESCE(finished_at, ?) WHERE id=?",
                          (new, err, good, t if new in ("done", "failed") or new == "finished" else None, q["id"]))
            changed = True
    if changed:
        _db().commit()
    return changed


def _loop():
    while True:
        time.sleep(10)
        try:
            with _lock:
                refresh()
        except Exception as e:  # noqa
            print("Kuyruk güncelleme hatası:", e)


def _row(q, names):
    d = dict(q)
    d["product_name"] = names.get(q["product_id"], ("Ürün", None))[0]
    d["thumbnail"] = names.get(q["product_id"], ("", None))[1]
    return d


def board():
    """Kuyruk ekranı: yazıcı başına şu anki tabla + bekleyenler; son kayıtlar."""
    refresh()
    names = {r["id"]: (r["name"] + (f" — {r['variant_label']}" if r["variant_label"] else ""), r["thumbnail"])
             for r in _db().execute("SELECT id, name, variant_label, thumbnail FROM products")}
    pl = {r["id"]: r for r in _db().execute("SELECT id, filaments, thumb, orig_name FROM product_plates")}
    def full(q):
        d = _row(q, names)
        p = pl.get(q["plate_id"])
        d["filaments"] = json.loads(p["filaments"] or "[]") if p else []
        d["plate_thumb"] = p["thumb"] if p else None
        d["file"] = p["orig_name"] if p else None
        try:
            d["ams_map"] = json.loads(q["ams_map"] or "{}") or {}
        except (ValueError, TypeError):
            d["ams_map"] = {}
        if q["job_id"]:
            j = _db().execute("SELECT status, ends_at, started_at, bambu_state, bambu_percent, bambu_task FROM print_jobs WHERE id=?", (q["job_id"],)).fetchone()
            if j:
                d["job"] = dict(j)
        return d
    out = []
    for p in printers():
        cur = _db().execute("""SELECT * FROM print_queue WHERE printer=? AND status IN ('sending','printing','finished')
                               ORDER BY sent_at DESC LIMIT 1""", (p["name"],)).fetchone()
        last_fail = _db().execute("""SELECT * FROM print_queue WHERE printer=? AND status='failed' AND finished_at>?
                                     AND COALESCE(error,'') NOT LIKE '%kapatıldı%' ORDER BY finished_at DESC LIMIT 1""", (p["name"], _now() - 12 * 3600)).fetchone()
        wait = _db().execute("SELECT * FROM print_queue WHERE printer=? AND status='waiting' ORDER BY pos, id", (p["name"],)).fetchall()
        # sıradaki tabla başlatıldı ama öncekinin sonucu (stoğa ekleme) henüz girilmedi
        pend = _db().execute("SELECT * FROM print_queue WHERE printer=? AND status='finished' AND id<>? ORDER BY sent_at",
                             (p["name"], cur["id"] if cur else 0)).fetchall()
        out.append({**p, "current": full(cur) if cur else None, "failed": full(last_fail) if last_fail and not cur else None,
                    "pending": [full(x) for x in pend], "waiting": [full(w) for w in wait]})
    hist = [full(q) for q in _db().execute("""SELECT * FROM print_queue WHERE status IN ('done','failed','cancelled')
                                              ORDER BY COALESCE(finished_at, created_at) DESC LIMIT 40""")]
    return {"printers": out, "history": hist}


def move(qid, d):
    q = _db().execute("SELECT * FROM print_queue WHERE id=? AND status='waiting'", (qid,)).fetchone()
    if not q:
        raise ValueError("Tabla beklemede değil")
    rows = _db().execute("SELECT id FROM print_queue WHERE printer=? AND status='waiting' ORDER BY pos, id", (q["printer"],)).fetchall()
    ids = [r["id"] for r in rows]
    i = ids.index(qid)
    j = max(0, min(len(ids) - 1, i + (1 if d > 0 else -1)))
    ids[i], ids[j] = ids[j], ids[i]
    for k, x in enumerate(ids):
        _db().execute("UPDATE print_queue SET pos=? WHERE id=?", (k + 1, x))
    return {"ok": True}


def cancel(qid):
    q = _db().execute("SELECT * FROM print_queue WHERE id=?", (qid,)).fetchone()
    if not q or q["status"] not in ("waiting", "failed"):
        raise ValueError("Yalnız bekleyen ya da başarısız tabla kaldırılabilir")
    if q["status"] == "waiting":
        _db().execute("UPDATE print_queue SET status='cancelled', finished_at=? WHERE id=?", (_now(), qid))
    else:
        # kartta görünmesin, geçmişte kalsın (eskiden finished_at yeni olduğu için kart gitmiyor, "kapatıldı" üst üste ekleniyordu)
        _db().execute("UPDATE print_queue SET error=CASE WHEN COALESCE(error,'') LIKE '%kapatıldı%' THEN error ELSE COALESCE(error,'') || ' · kapatıldı' END WHERE id=?", (qid,))
    return {"ok": True}


def clear(ids):
    """Kuyruğu temizle: yalnız ekranda gösterilen ve hâlâ bekleyen tablalar çıkar; basan, bitmiş ya da o arada gönderilen kalır."""
    out = []
    for i in ids:
        if _db().execute("UPDATE print_queue SET status='cancelled', finished_at=? WHERE id=? AND status='waiting'", (_now(), i)).rowcount:
            out.append(i)
    return {"ids": out}


def restore(ids):
    """Temizlemeyi geri al: tablalar eski sırasına döner (pos değişmemişti). Dosyası silinmiş tabla dönmez."""
    n = 0
    for i in ids:
        n += _db().execute("""UPDATE print_queue SET status='waiting', finished_at=NULL WHERE id=? AND status='cancelled' AND sent_at IS NULL
                              AND finished_at>? AND plate_id IN (SELECT id FROM product_plates)""", (i, _now() - 3600)).rowcount
    return {"restored": n}


def retry(qid):
    """Başarısız tablayı aynı yazıcının kuyruğunun başına "bekliyor" olarak koyar (gönderim yine onayla)."""
    q = _db().execute("SELECT * FROM print_queue WHERE id=?", (qid,)).fetchone()
    if not q or q["status"] != "failed":
        raise ValueError("Yalnız başarısız tabla tekrar basılır")
    if not _db().execute("SELECT 1 FROM product_plates WHERE id=?", (q["plate_id"],)).fetchone():
        raise ValueError("Tabla dosyası silinmiş")
    pos = _db().execute("SELECT COALESCE(MIN(pos),1) FROM print_queue WHERE printer=? AND status='waiting'", (q["printer"],)).fetchone()[0]
    cur = _db().execute("""INSERT INTO print_queue(batch,product_id,plate_id,printer,model,qty,minutes,grams,pos,status,created_at,ams_map,opts)
                           VALUES(?,?,?,?,?,?,?,?,?,'waiting',?,?,?)""",
                        (q["batch"], q["product_id"], q["plate_id"], q["printer"], q["model"], q["qty"], q["minutes"], q["grams"], pos - 1, _now(), q["ams_map"], q["opts"]))
    _db().execute("UPDATE print_queue SET finished_at=? WHERE id=?", (_now() - 13 * 3600, qid))
    return {"ok": True, "id": cur.lastrowid}


def dup(qid, n=1):
    """Kuyruktaki (bekleyen, basılan, biten ya da geçmişteki) tablanın kopyasını aynı yazıcının kuyruğunun sonuna ekler."""
    n = max(1, min(20, int(n or 1)))
    with _lock:
        q = _db().execute("SELECT * FROM print_queue WHERE id=?", (qid,)).fetchone()
        if not q:
            raise ValueError("Tabla bulunamadı")
        if not _db().execute("SELECT 1 FROM product_plates WHERE id=?", (q["plate_id"],)).fetchone():
            raise ValueError("Tabla dosyası silinmiş")
        pos = _db().execute("SELECT COALESCE(MAX(pos),0) FROM print_queue WHERE printer=? AND status='waiting'", (q["printer"],)).fetchone()[0]
        ids = []
        for k in range(n):
            cur = _db().execute("""INSERT INTO print_queue(batch,product_id,plate_id,printer,model,qty,minutes,grams,pos,status,created_at,ams_map,opts)
                                   VALUES(?,?,?,?,?,?,?,?,?,'waiting',?,?,?)""",
                                (q["batch"], q["product_id"], q["plate_id"], q["printer"], q["model"], q["qty"], q["minutes"], q["grams"], pos + k + 1, _now(), q["ams_map"], q["opts"]))
            ids.append(cur.lastrowid)
        _db().commit()
    return {"ok": True, "ids": ids, "qty": q["qty"] * n}


def next_for(printer):
    """Bildirim için: yazıcının sıradaki bekleyen tablası (ürün adı, adet) ya da None."""
    r = _db().execute("""SELECT q.qty, COALESCE(p.name || COALESCE(' — ' || NULLIF(p.variant_label,''), ''), 'Ürün') name
                         FROM print_queue q LEFT JOIN products p ON p.id=q.product_id
                         WHERE q.printer=? AND q.status='waiting' ORDER BY q.pos, q.id LIMIT 1""", (printer,)).fetchone()
    return (r["name"], r["qty"]) if r else None


def last_product(pid):
    """Bas penceresindeki "Geçen seferki gibi": bu ürünün gönderilmiş son partisi (toplam adet, yazıcı başına renk → yuva, seçenekler)."""
    q = _db().execute("SELECT * FROM print_queue WHERE product_id=? AND sent_at IS NOT NULL ORDER BY sent_at DESC LIMIT 1", (pid,)).fetchone()
    if not q:
        return {"qty": 0, "printers": []}
    rows = [q]
    if q["batch"]:
        rows = _db().execute("SELECT * FROM print_queue WHERE batch=? AND product_id=? AND status<>'cancelled' ORDER BY id", (q["batch"], pid)).fetchall() or [q]

    def js(v):
        try:
            return json.loads(v or "{}") or {}
        except (ValueError, TypeError):
            return {}
    pr = {}
    for r in rows:
        pr[r["printer"]] = js(r["ams_map"])
    return {"qty": sum(r["qty"] for r in rows), "printers": [{"name": n, "ams_map": m} for n, m in pr.items()], "opts": js(q["opts"]), "at": q["sent_at"]}


def last_settings(printer=None, qid=None):
    """Tekrar bas: yazıcıya en son gönderilen tablanın ayarları (ürün, adet, renk → yuva, baskı seçenekleri).
    Bas penceresi bunlarla dolu açılır; kullanıcı değiştirip gönderir."""
    if qid:
        q = _db().execute("SELECT * FROM print_queue WHERE id=?", (int(qid),)).fetchone()
    else:
        q = _db().execute("""SELECT * FROM print_queue WHERE printer=? AND sent_at IS NOT NULL AND sent_at>?
                             ORDER BY sent_at DESC LIMIT 1""", (printer, _now() - 3 * 86400)).fetchone()
    if q:
        def js(v):
            try:
                return json.loads(v or "{}") or {}
            except (ValueError, TypeError):
                return {}
        return {"source": "queue", "id": q["id"], "printer": q["printer"], "product_id": q["product_id"], "qty": q["qty"],
                "plate_id": q["plate_id"], "ams_map": js(q["ams_map"]), "opts": js(q["opts"]), "status": q["status"]}
    j = _db().execute("""SELECT product_id, quantity FROM print_jobs WHERE printer=? AND product_id IS NOT NULL
                         ORDER BY COALESCE(started_at, 0) DESC, id DESC LIMIT 1""", (printer,)).fetchone()
    if j:
        return {"source": "job", "printer": printer, "product_id": j["product_id"], "qty": j["quantity"], "ams_map": {}, "opts": {}}
    raise ValueError("Bu yazıcıda Panel'den verilmiş bir baskı bulunamadı")
