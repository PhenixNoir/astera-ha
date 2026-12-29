"""
Renk değişimi: dosyadaki duraklatmada hangi makara çıkacak, hangisi hangi AMS yuvasına takılacak.

Sıra, dilimlenmiş G-code'daki renk komutlarından (T0, T1 …) okunur: product_plates.fil_seq = [[z, dosya filament no], …].
Bir yuvayı paylaşan renkler (Bas penceresindeki eşleme, print_queue.ams_map) sırayla o yuvaya takılır.
Dosyada tek renk varsa sıra bilinemez; kullanıcı baskıyı verirken bir kez seçer (product_plates.pause_pick, dosya başına saklanır).
"""
import json
import re

_db = _get = None

_GC = re.compile(rb"^(?:; ?Z_HEIGHT: ?([0-9.]+)|T([0-9]+)\b)", re.M)
MAX_SEQ = 4000
EPS = 0.011


def init(db, get_setting):
    global _db, _get
    _db, _get = db, get_setting


# ---------------------------------------------------------------- dosya

def scan(z, name):
    """G-code'daki renk sırası: [[z, filament no (1'den)], …]; art arda aynı renk bir kez yazılır."""
    out, zz, tail = [], 0.0, b""
    with z.open(name) as f:
        while True:
            buf = f.read(1 << 20)
            part = tail + buf
            if buf:
                cut = part.rfind(b"\n") + 1
                part, tail = part[:cut], part[cut:]
            for m in _GC.finditer(part):
                if m.group(1):
                    try:
                        zz = round(float(m.group(1)), 3)
                    except ValueError:
                        pass
                    continue
                t = int(m.group(2))
                if t > 31:      # T255 / T1000: yazıcının iç komutları
                    continue
                if not out or out[-1][1] != t + 1:
                    out.append([zz, t + 1])
                    if len(out) >= MAX_SEQ:
                        return out
            if not buf:
                return out


def _js(v, d):
    try:
        return json.loads(v or "") or d
    except (ValueError, TypeError):
        return d


def _near(p):
    """Duraklatma ile renk komutu aynı yere ait sayılacak en büyük yükseklik farkı (~2,5 katman)."""
    try:
        return max(0.2, min(0.8, 2.5 * float(p["z"]) / max(1, int(p.get("layer") or 1))))
    except (TypeError, ValueError):
        return 0.5


def changes(pauses, seq, tray_of):
    """Duraklatma başına: {'swaps': [(yuva, çıkan no, takılan no)], 'ready': no | None, 'auto': dosyadan okunabildi mi}."""
    out = []
    for i, p in enumerate(pauses):
        pz, hi = p["z"], pauses[i + 1]["z"] if i + 1 < len(pauses) else 1e9
        near = _near(p)
        loaded, prev, last = {}, None, None
        for z, s in seq:
            if z >= pz - EPS:
                break
            t = tray_of(s)
            if loaded.get(t) not in (None, s):
                prev = (z, t, loaded[t], s)
            loaded[t] = s
            last = s
        before, swaps, ready, first_z, chg = dict(loaded), [], None, None, None
        for z, s in seq:
            if z < pz - EPS:
                continue
            if z >= hi - EPS:
                break
            if chg is None and last is not None and s != last:
                chg = z
            t = tray_of(s)
            if before.get(t) in (None, s):
                if t not in before and last is not None and ready is None and z - pz <= near:
                    ready = s
                continue
            if t not in [x[0] for x in swaps]:
                swaps.append((t, before[t], s))
                first_z = z if first_z is None else first_z
        # duraklatma renk geçişinin hemen ardına konmuş olabilir
        if prev and pz - prev[0] <= near and (first_z is None or pz - prev[0] < first_z - pz):
            swaps = [prev[1:]]
        out.append({"swaps": swaps, "ready": None if swaps else ready, "auto": bool(swaps or chg is not None), "last": last})
    return out


def pause_view(pl):
    """Bas penceresi için duraklatmalar: + auto (renk dosyadan okunuyor) ve pick (kullanıcının seçtiği)."""
    pz, seq = _js(pl["pauses"], []), _js(pl["fil_seq"], [])
    pick = _js(pl["pause_pick"], {})
    ch = changes(pz, seq, lambda s: 0)
    return [{**p, "auto": c["auto"], "pick": pick.get(str(p["z"]))} for p, c in zip(pz, ch)]


# ---------------------------------------------------------------- renk adı / makara

def _rgb(h):
    h = (h or "").lstrip("#")
    try:
        return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    except (ValueError, IndexError):
        return None


def dist(a, b):
    from kuyruk import col_dist
    return col_dist(a, b)


def color_name(h):
    c = _rgb(h)
    if not c:
        return "Yeni renk"
    r, g, b = c
    mx, mn = max(c), min(c)
    if mx < 50:
        return "Siyah"
    if mn > 215:
        return "Beyaz"
    d = mx - mn
    if d < 25:
        return "Açık gri" if mx > 150 else "Gri"
    x = ((g - b) / d) % 6 if mx == r else (b - r) / d + 2 if mx == g else (r - g) / d + 4
    x = (x * 60 + 360) % 360
    for lim, n in ((15, "Kırmızı"), (40, "Turuncu"), (65, "Sarı"), (160, "Yeşil"), (200, "Turkuaz"), (255, "Mavi"), (290, "Mor"), (345, "Pembe")):
        if x < lim:
            return n
    return "Kırmızı"


def best_spool(color, ty, prefer=()):
    """Bu renk ve türde stoktaki makara (tercih: bu baskıya yazılmış olan)."""
    ty = (ty or "PLA").upper().split("-")[0].split(" ")[0]
    c = [(r["id"] not in prefer, dist(r["color_hex"], color), r["id"], r) for r in _db().execute(
        "SELECT * FROM spools WHERE archived=0 AND COALESCE(remaining, 1) > 0 AND UPPER(COALESCE(material,'')) LIKE ?", (ty + "%",))]
    c = sorted((x for x in c if x[1] <= 18), key=lambda x: x[:3])
    return c[0][3] if c else None


def _fil(color, ty, g, pid, prefer, spool=None):
    sp = spool or best_spool(color, ty, prefer)
    name = sp["color_name"] if sp else None
    if not name:
        m = sorted(((dist(r["color_hex"], color), r["color_name"]) for r in _db().execute(
            "SELECT color_hex, color_name FROM product_materials WHERE product_id=? AND color_hex IS NOT NULL", (pid,)) if r["color_name"]), key=lambda x: x[0])
        name = m[0][1] if m and m[0][0] < 40 else color_name(color)
    return {"color": color, "name": name, "g": g, "type": ty, "spool_id": sp["id"] if sp else None, "code": sp["code"] if sp else None,
            "spool": " ".join(x for x in ((sp["brand"], sp["material"]) if sp else ()) if x) or None,
            "left": round(sp["remaining"]) if sp and sp["remaining"] is not None else None}


# ---------------------------------------------------------------- duraklama anı

def slot_label(tray, model, units=1):
    from hata import LITE_MODELS
    if tray == "ext":
        return {"unit": "ext", "ams": None, "slot": None, "label": "Yan makara"}
    lite = model in LITE_MODELS
    a, s = tray // 4 + 1, tray % 4 + 1
    return {"unit": "lite" if lite else "box", "ams": a, "slot": s, "label": f"{'AMS Lite' if lite else 'AMS'}{f' {a}' if a > 1 or units > 1 else ''} · Yuva {s}"}


def swap(st, model="", ams=True):
    """Panelden verilen baskı renk değişimi için durduysa: çıkan ve takılacak makara. Değilse None."""
    q = _db().execute("""SELECT q.*, p.name pname, p.variant_label vl FROM print_queue q LEFT JOIN products p ON p.id=q.product_id
                         WHERE q.printer=? AND q.status IN ('sending','printing') ORDER BY q.sent_at DESC LIMIT 1""", (st.get("name"),)).fetchone()
    pl = q and _db().execute("SELECT * FROM product_plates WHERE id=?", (q["plate_id"],)).fetchone()
    if not pl:
        return None
    pz = _js(pl["pauses"], [])
    if not pz:
        return None
    # hangi duraklatma: yazıcının bildirdiği katmana en yakın olan. Elle durdurulmuş baskı (uzak katman) renk değişimi sayılmaz
    ly = st.get("layer")
    if ly:
        i = min(range(len(pz)), key=lambda k: abs((pz[k].get("layer") or 0) - ly))
        if abs((pz[i].get("layer") or 0) - ly) > 2:
            return None
    elif len(pz) == 1 and st.get("gcode_pause"):
        i = 0
    else:
        return None
    amap = _js(q["ams_map"], {})
    fil = {int(f.get("slot") or 0): f for f in _js(pl["filaments"], [])}
    pick, seq = _js(pl["pause_pick"], {}), _js(pl["fil_seq"], [])

    def tray_of(s):
        return "ext" if not ams else int(amap.get(str(s), s - 1))
    ch = changes(pz, seq, tray_of)
    prefer = [r["spool_id"] for r in _db().execute("SELECT spool_id FROM job_spools WHERE job_id=?", (q["job_id"],))] if q["job_id"] else []
    base = seq[0][1] if seq else min(fil, default=1)

    def of(s):
        f = fil.get(s) or {}
        return _fil(f.get("color") or "#888888", f.get("type") or "PLA", round(f["g"]) if f.get("g") else None, q["product_id"], prefer)

    def picked(k):
        v = pick.get(str(pz[k]["z"])) or {}
        sp = _db().execute("SELECT * FROM spools WHERE id=?", (v.get("spool_id"),)).fetchone() if v.get("spool_id") else None
        return _fil(sp["color_hex"], sp["material"], None, q["product_id"], (), sp) if sp else None

    def at(k):
        """k. duraklatmada yapılacaklar: [(yuva, çıkan, takılan)] ya da []"""
        if ch[k]["swaps"]:
            return [(t, of(a), of(b)) for t, a, b in ch[k]["swaps"]]
        if ch[k]["auto"]:
            return []
        new = picked(k)
        if not new:
            return []
        old = next((x for x in (picked(j) for j in range(k - 1, -1, -1)) if x), None) or of(ch[k]["last"] or base)
        return [(tray_of(ch[k]["last"] or base), old, new)]
    todo = [k for k in range(len(pz)) if ch[k]["swaps"] or (not ch[k]["auto"] and (pick.get(str(pz[k]["z"])) or {}).get("spool_id"))]
    units = len(st.get("ams") or []) or 1
    name = (q["pname"] or "Baskı") + (f" — {q['vl']}" if q["vl"] else "")
    out = {"product": name, "qty": q["qty"], "z": pz[i]["z"], "layer": pz[i].get("layer")}
    now = at(i)
    if not now:
        if ch[i]["ready"] is None or not ams:
            return None
        return {**out, "ready": {**of(ch[i]["ready"]), **slot_label(tray_of(ch[i]["ready"]), model, units)}}
    nx = next((k for k in todo if k > i), None)
    nxt = at(nx) if nx is not None else []
    return {**out, "n": todo.index(i) + 1 if i in todo else 1, "of": max(1, len(todo)),
            "items": [{"tray": t, "out": a, "in": b, **slot_label(t, model, units)} for t, a, b in now],
            "next": {"name": nxt[0][2]["name"], "color": nxt[0][2]["color"], "layer": pz[nx].get("layer")} if nxt else None}


def apply(st, al):
    """hata.describe çıktısını renk değişimine göre zenginleştirir (pencere, yazıcı kartı ve telefon bildirimi aynı metni kullanır)."""
    s = al.get("swap")
    if not s:
        return al
    x = s["items"][0] if s.get("items") else s["ready"]
    f = x["in"] if s.get("items") else x
    al.update(level="gc", kind="gcode", unit=x["unit"], ams=x["ams"], slot=x["slot"], scene={},
              text=f"{f['name']} tak: {x['label']}" if s.get("items") else f"{f['name']} sırası geldi: {x['label']}")
    return al
