"""Profiller: paneli kullanan kişiler. Şifre yok; kimin çalıştığını seçmek içindir.

  profiles        ad, renk; silinen profil arşivlenir, geçmişi durur
  profile_prefs   kişinin görünüm / düzen seçimleri (anahtar → değer). Bilgisayar ve telefon ayrı tutulur (dev: desk / mob)
  profile_log     kim ne yaptı: hazir (sipariş hazırlandı), etiket, baski, bitti, stok, ozel

Panel her isteğe X-Astera-Profile başlığını ekler; istek başarıyla bitince hook() ilgili kaydı düşer.
Bir paket bir kez "hazırlandı" sayılır (ilk hazırlayan kişiye). Yeni'ye geri alınırsa kayıt iptal olur (undone_at).
"""
import json
import time

_db = None
COLORS = ("#3C7DD9", "#D9577C", "#2F9E6E", "#C9822B", "#7B5BD6", "#1E9AA8", "#C4473A", "#5F6B76")
KINDS = {"hazir": "Sipariş hazırladı", "etiket": "Barkod bastı", "baski": "Baskı verdi", "bitti": "Baskı onayladı", "stok": "Stok değiştirdi", "ozel": "Özel sipariş", "paydos": "Paketlemeyi bitirdi"}
MAX_PREFS = 200_000


def init(db):
    global _db
    _db = db


def _now():
    return int(time.time())


def _day(t):
    return time.strftime("%Y-%m-%d", time.localtime(t))


def migrate(c):
    c.execute("""CREATE TABLE IF NOT EXISTS profiles (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, color TEXT,
                 archived INTEGER NOT NULL DEFAULT 0, created_at INTEGER, updated_at INTEGER)""")
    c.execute("""CREATE TABLE IF NOT EXISTS profile_prefs (profile_id INTEGER NOT NULL, dev TEXT NOT NULL, rev INTEGER NOT NULL DEFAULT 0,
                 data TEXT, updated_at INTEGER, PRIMARY KEY(profile_id, dev))""")
    new = not c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='profile_log'").fetchone()
    c.execute("""CREATE TABLE IF NOT EXISTS profile_log (id INTEGER PRIMARY KEY AUTOINCREMENT, at INTEGER NOT NULL, day TEXT NOT NULL,
                 profile_id INTEGER, kind TEXT NOT NULL, ref TEXT, title TEXT, detail TEXT, qty INTEGER NOT NULL DEFAULT 0,
                 channel TEXT, undone_at INTEGER)""")
    c.execute("CREATE INDEX IF NOT EXISTS idx_plog_day ON profile_log(kind, day)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_plog_ref ON profile_log(ref, kind)")
    if new:   # eski günler boş görünmesin: önceden paketlenenler "Profilsiz" olarak eklenir
        for r in c.execute("""SELECT COALESCE(package_id, order_number) k, MAX(order_number) no, MIN(packed_at) at, SUM(quantity) q, MAX(channel) ch
                              FROM ty_lines WHERE packed_at IS NOT NULL AND state NOT IN ('cancelled','restocked') GROUP BY k""").fetchall():
            if r[0]:
                c.execute("INSERT INTO profile_log(at, day, kind, ref, title, detail, qty, channel) VALUES(?,?,?,?,?,?,?,?)",
                          (r[2], _day(r[2]), "hazir", str(r[0]), r[1], "", r[3] or 0, r[4] or "ty"))


# ------------------------------------------------------------------ profiller
def _get(pid):
    return _db().execute("SELECT * FROM profiles WHERE id=? AND archived=0", (int(pid),)).fetchone()


def _clean(b, cur=None):
    name = " ".join(str(b.get("name", cur["name"] if cur else "") or "").split())[:24]
    if not name:
        raise ValueError("Profil adı boş olamaz")
    color = str(b.get("color") or (cur["color"] if cur else "") or COLORS[0])
    if color not in COLORS:
        color = COLORS[0]
    q = "SELECT id, name FROM profiles WHERE archived=0"
    if any(r["name"].casefold() == name.casefold() and (not cur or r["id"] != cur["id"]) for r in _db().execute(q)):
        raise ValueError("Bu adda bir profil zaten var")
    return name, color


def save(b, pid=None):
    cur = _get(pid) if pid else None
    if pid and not cur:
        raise LookupError("Profil bulunamadı")
    name, color = _clean(b, cur)
    if cur:
        _db().execute("UPDATE profiles SET name=?, color=?, updated_at=? WHERE id=?", (name, color, _now(), cur["id"]))
        return cur["id"]
    return _db().execute("INSERT INTO profiles(name, color, created_at, updated_at) VALUES(?,?,?,?)", (name, color, _now(), _now())).lastrowid


def delete(pid):
    if not _get(pid):
        raise LookupError("Profil bulunamadı")
    _db().execute("UPDATE profiles SET archived=1, updated_at=? WHERE id=?", (_now(), int(pid)))
    _db().execute("DELETE FROM profile_prefs WHERE profile_id=?", (int(pid),))


def _week0(t):
    lt = time.localtime(t)
    return time.strftime("%Y-%m-%d", time.localtime(time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday - lt.tm_wday, 12, 0, 0, 0, 0, -1))))


def listing():
    t = _now()
    d0, w0, m0 = _day(t), _week0(t), _day(t)[:7] + "-01"
    cnt = {}
    for r in _db().execute("""SELECT COALESCE(profile_id, 0) p, COUNT(*) o, SUM(qty) q, SUM(day=?) t_o, SUM(CASE WHEN day=? THEN qty ELSE 0 END) t_q,
                              SUM(day>=?) w_o, SUM(day>=?) m_o, MAX(at) la FROM profile_log WHERE kind='hazir' AND undone_at IS NULL GROUP BY 1""", (d0, d0, w0, m0)):
        cnt[r["p"]] = {"today": r["t_o"], "today_qty": r["t_q"], "week": r["w_o"], "month": r["m_o"], "total": r["o"], "total_qty": r["q"] or 0, "last_at": r["la"]}
    zero = {"today": 0, "today_qty": 0, "week": 0, "month": 0, "total": 0, "total_qty": 0, "last_at": None}
    ps = [{"id": r["id"], "name": r["name"], "color": r["color"], "archived": bool(r["archived"]), **cnt.get(r["id"], zero)}
          for r in _db().execute("SELECT * FROM profiles ORDER BY archived, id")]
    return {"profiles": [p for p in ps if not p["archived"]], "old": [p for p in ps if p["archived"] and p["total"]], "none": cnt.get(0, zero), "colors": COLORS, "day": d0}


# ------------------------------------------------------------------ kişisel ayarlar
def prefs(pid, dev):
    if not _get(pid):
        raise LookupError("Profil bulunamadı")
    dev = "mob" if dev == "mob" else "desk"
    r = _db().execute("SELECT * FROM profile_prefs WHERE profile_id=? AND dev=?", (int(pid), dev)).fetchone()
    if r:
        return {"rev": r["rev"], "data": json.loads(r["data"] or "{}")}
    # bu tür cihazda ilk kez: öbür cihazdaki seçimlerle başla; ekrana bağlı olanlar gelmesin
    o = _db().execute("SELECT data FROM profile_prefs WHERE profile_id=?", (int(pid),)).fetchone()
    if not o:
        return {"rev": 0, "data": None}
    return {"rev": 0, "data": {k: v for k, v in json.loads(o["data"] or "{}").items() if k not in ("uisize", "density", "navl", "fps", "pview")}}


def prefs_patch(pid, dev, b):
    if not _get(pid):
        raise LookupError("Profil bulunamadı")
    dev = "mob" if dev == "mob" else "desk"
    cur = prefs(pid, dev)
    data = {} if b.get("full") else dict(cur["data"] or {})
    for k, v in (b.get("set") or {}).items():
        if isinstance(k, str) and isinstance(v, str) and len(k) <= 40:
            data[k] = v
    for k in b.get("del") or []:
        data.pop(k, None)
    raw = json.dumps(data, ensure_ascii=False)
    if len(raw) > MAX_PREFS:
        raise ValueError("Profil ayarları çok büyük")
    rev = cur["rev"] + 1
    _db().execute("INSERT OR REPLACE INTO profile_prefs(profile_id, dev, rev, data, updated_at) VALUES(?,?,?,?,?)", (int(pid), dev, rev, raw, _now()))
    return {"rev": rev, "base": cur["rev"]}


# ------------------------------------------------------------------ günlük
def pid_of(headers):
    v = (headers.get("X-Astera-Profile") or "").strip()
    return int(v) if v.isdigit() and int(v) and _get(v) else None


def add(pid, kind, ref=None, title="", detail="", qty=0, channel=None):
    t = _now()
    _db().execute("INSERT INTO profile_log(at, day, profile_id, kind, ref, title, detail, qty, channel) VALUES(?,?,?,?,?,?,?,?,?)",
                  (t, _day(t), pid, kind, None if ref is None else str(ref), str(title or "")[:120], str(detail or "")[:400], int(qty or 0), channel))


def _pkg(ref):
    rows = _db().execute("SELECT order_number, product_name, quantity, channel FROM ty_lines WHERE package_id=?", (str(ref),)).fetchall()
    if not rows:
        return str(ref), "", 0, "hb" if str(ref).startswith("hb-") else "ty"
    return rows[0]["order_number"], ", ".join(f"{r['product_name']}{' ×%d' % r['quantity'] if (r['quantity'] or 1) > 1 else ''}" for r in rows), \
        sum(r["quantity"] or 0 for r in rows), rows[0]["channel"] or "ty"


def _active(ref, kind="hazir"):
    return _db().execute("SELECT id FROM profile_log WHERE ref=? AND kind=? AND undone_at IS NULL", (str(ref), kind)).fetchone()


def prepared(pid, refs):
    for x in refs:
        if not _active(x):
            add(pid, "hazir", x, *_pkg(x))


def labeled(pid, refs, already=()):
    """Barkod basıldı. Panelde Hazırlanıyor'a çekilmemiş (pazaryerinin kendi ekranından çekilmiş) paketin ilk barkodu da hazırlama sayılır."""
    t = _now()
    for x in dict.fromkeys(str(r) for r in refs):
        if _db().execute("SELECT 1 FROM profile_log WHERE ref=? AND kind='etiket' AND COALESCE(profile_id,0)=? AND at>?", (x, pid or 0, t - 600)).fetchone():
            continue   # aynı basım iki istekle bildirilebiliyor
        if x not in already:
            prepared(pid, [x])
        add(pid, "etiket", x, *_pkg(x))


def undo(refs):
    for x in refs:
        _db().execute("UPDATE profile_log SET undone_at=? WHERE ref=? AND kind='hazir' AND undone_at IS NULL", (_now(), str(x)))


def before(name, req, args):
    """Kayıt için işlemden önceki hâli gerekenler."""
    if name in ("api_ty_label", "api_ty_label_data", "api_ty_label_mark"):
        ids = [str(x) for x in (req.json().get("package_ids") or [])][:100]
        if ids:
            return {r[0] for r in _db().execute(f"SELECT DISTINCT package_id FROM ty_lines WHERE label_at IS NOT NULL AND package_id IN ({','.join('?' * len(ids))})", ids)}
        return set()
    if name == "api_order_update":
        r = _db().execute("SELECT stage, status FROM custom_orders WHERE id=?", (int(args["oid"]),)).fetchone()
        return (r["stage"], r["status"]) if r else None
    return None


def _prod(pid):
    r = _db().execute("SELECT name FROM products WHERE id=?", (int(pid or 0),)).fetchone()
    return r["name"] if r else ""


def hook(name, req, args, res, pre):
    pid = pid_of(req.h.headers)
    if name == "api_ty_picking":
        prepared(pid, [str(x) for x in res.get("done") or []])
        lab = (res.get("labels") or {}).get("printed") or []
        if lab:
            labeled(pid, lab, set(map(str, lab)))
    elif name == "api_ty_label":
        labeled(pid, res.get("printed") or [], pre or ())
    elif name == "api_ty_label_data" and req.json().get("mark", True):
        labeled(pid, [x["package_id"] for x in res.get("labels") or []], pre or ())
    elif name == "api_ty_label_mark":
        labeled(pid, req.json().get("package_ids") or [], pre or ())
    elif name in ("api_ty_back", "api_hb_unpack"):
        b = req.json()
        ids = b.get("package_ids") or ([b["package_id"]] if b.get("package_id") else [])
        ok = res.get("done") if isinstance(res, dict) and isinstance(res.get("done"), list) else None
        undo(ids if ok is None else ok)
    elif name == "api_job_create":
        add(pid, "baski", res.get("id"), res.get("product_name") or res.get("name") or res.get("title") or "Baskı", res.get("printer"), res.get("quantity") or 0)
    elif name == "api_jobs_multi":
        for j in res.get("jobs") or []:
            add(pid, "baski", j["id"], j.get("product_name") or "Baskı", j.get("printer"), j.get("quantity") or 0)
    elif name == "api_pq_start":
        b = req.json()
        add(pid, "baski", f"p{b.get('product_id')}", _prod(b.get("product_id")), ", ".join(str(x) for x in (b.get("printers") or [])), int(b.get("qty") or 0) * max(1, int(b.get("repeat") or 1)))
    elif name == "api_job_complete":
        r = _db().execute("SELECT * FROM print_jobs WHERE id=?", (int(args["jid"]),)).fetchone()
        if r and not _active(r["id"], "bitti"):
            k = r.keys()
            add(pid, "bitti", r["id"], _prod(r["product_id"]) or (r["title"] if "title" in k else "") or "Baskı", r["printer"] if "printer" in k else "", r["good_quantity"] or 0)
    elif name == "api_product_stock":
        b = req.json()
        d = b.get("delta")
        add(pid, "stok", args["pid"], _prod(args["pid"]), str(b.get("reason") or b.get("note") or ""), int(d) if isinstance(d, (int, float)) else 0)
    elif name == "api_order_update" and pre:
        if (res.get("stage"), res.get("status")) != pre:
            add(pid, "ozel", args["oid"], " ".join(x for x in (res.get("first_name"), res.get("last_name")) if x) or res.get("title") or f"#{args['oid']}", res.get("stage_label") or {"new": "Yeni", "printing": "Baskıda", "ready": "Hazır", "delivered": "Teslim edildi", "cancelled": "İptal"}.get(res.get("status"), res.get("stage") or ""))


HOOKED = {"api_ty_picking", "api_ty_label", "api_ty_label_data", "api_ty_label_mark", "api_ty_back", "api_hb_unpack", "api_job_create", "api_jobs_multi", "api_pq_start",
          "api_job_complete", "api_product_stock", "api_order_update"}


def assign(lid, pid):
    if pid and not _get(pid):
        raise LookupError("Profil bulunamadı")
    if not _db().execute("UPDATE profile_log SET profile_id=? WHERE id=?", (int(pid) if pid else None, int(lid))).rowcount:
        raise LookupError("Kayıt bulunamadı")


# ------------------------------------------------------------------ istatistik
def _periods(period, n):
    lt = time.localtime()
    out = []
    for i in range(n):
        if period == "month":
            y, m = lt.tm_year, lt.tm_mon - i
            while m < 1:
                y, m = y - 1, m + 12
            a = f"{y}-{m:02d}-01"
            y2, m2 = (y + 1, 1) if m == 12 else (y, m + 1)
            e = _day(time.mktime((y2, m2, 0, 12, 0, 0, 0, 0, -1)))
        elif period == "week":
            a = _day(time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday - lt.tm_wday - 7 * i, 12, 0, 0, 0, 0, -1)))
            e = _day(time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday - lt.tm_wday - 7 * i + 6, 12, 0, 0, 0, 0, -1)))
        else:
            a = e = _day(time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday - i, 12, 0, 0, 0, 0, -1)))
        out.append({"from": a, "to": e, "orders": 0, "qty": 0, "by": {}})
    return out


def stats(period="day"):
    period = period if period in ("day", "week", "month") else "day"
    ps = _periods(period, {"day": 30, "week": 16, "month": 12}[period])
    rows = _db().execute("""SELECT day, COALESCE(profile_id,0) p, COUNT(*) o, SUM(qty) q FROM profile_log
                            WHERE kind='hazir' AND undone_at IS NULL AND day>=? GROUP BY 1, 2""", (ps[-1]["from"],)).fetchall()
    for r in rows:
        for x in ps:
            if x["from"] <= r["day"] <= x["to"]:
                x["orders"] += r["o"]
                x["qty"] += r["q"] or 0
                b = x["by"].setdefault(str(r["p"]), {"o": 0, "q": 0})
                b["o"] += r["o"]
                b["q"] += r["q"] or 0
                break
    best = {}
    for r in _db().execute("SELECT COALESCE(profile_id,0) p, day, COUNT(*) o FROM profile_log WHERE kind='hazir' AND undone_at IS NULL GROUP BY 1, 2 ORDER BY o"):
        b = best.setdefault(str(r["p"]), {"days": 0})
        b["days"] += 1
        b["best"], b["best_day"] = r["o"], r["day"]
    kinds = {}
    for r in _db().execute("SELECT COALESCE(profile_id,0) p, kind, COUNT(*) n, SUM(qty) q FROM profile_log WHERE undone_at IS NULL GROUP BY 1, 2"):
        kinds.setdefault(str(r["p"]), {})[r["kind"]] = {"n": r["n"], "q": r["q"] or 0}
    return {"period": period, "rows": ps, "best": best, "kinds": kinds, "kind_labels": KINDS, **listing()}


def log(q):
    w, a = ["undone_at IS NULL"], []
    if q.get("kind") in KINDS:
        w.append("kind=?"); a.append(q["kind"])
    if q.get("from"):
        w.append("day>=?"); a.append(q["from"])
    if q.get("to"):
        w.append("day<=?"); a.append(q["to"])
    if str(q.get("profile") or "").isdigit():
        w.append("COALESCE(profile_id,0)=?"); a.append(int(q["profile"]))
    n = min(1000, max(1, int(q.get("limit") or 500)))
    rows = _db().execute(f"SELECT id, at, day, COALESCE(profile_id,0) profile_id, kind, ref, title, detail, qty, channel FROM profile_log WHERE {' AND '.join(w)} ORDER BY at DESC, id DESC LIMIT ?", a + [n]).fetchall()
    total = _db().execute(f"SELECT COUNT(*) FROM profile_log WHERE {' AND '.join(w)}", a).fetchone()[0]
    return {"rows": [dict(r) for r in rows], "total": total}
