"""
Trendyol Satıcı API entegrasyonu.

Yeni gelen sipariş satırlarını (orderLine) belirli aralıklarla çeker, ürünün barkodu veya
satıcı stok kodu (merchantSku) ile eşleştirir ve stoktan düşer. Her satır yalnızca bir kez
işlenir. Kargoya verilmeden iptal edilen satırlar isteğe bağlı olarak stoğa geri eklenir.

Belge: https://developers.trendyol.com  (getShipmentPackages)
"""
import base64
import os
import re
import json
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

PROD_BASE = "https://apigw.trendyol.com"
STAGE_BASE = "https://stageapigw.trendyol.com"
CANCEL_STATES = {"Cancelled", "UnSupplied"}
MAX_WINDOW_MS = 13 * 24 * 3600 * 1000  # API en fazla 14 günlük aralık kabul ediyor

_db = _lock = _get = _set = _change_stock = _split = _now = None
_sync_lock = threading.Lock()


class TrendyolError(Exception):
    pass


def init(db, lock, get_setting, set_setting, change_stock, split_codes, now):
    global _db, _lock, _get, _set, _change_stock, _split, _now
    _db, _lock, _get, _set, _change_stock, _split, _now = db, lock, get_setting, set_setting, change_stock, split_codes, now


# ---------------------------------------------------------------- settings

USE_MODES = ("ty", "custom", "stock", "farm")   # pazar yeri, özel sipariş, stok için üretim, çok makine


def _json_get(k, default):
    try:
        v = json.loads(_get(k, "") or "null")
    except ValueError:
        v = None
    return v if isinstance(v, type(default)) else default


def public_settings():
    with _lock:
        secret = _get("ty_api_secret") or ""
        return {
            "ty_seller_id": _get("ty_seller_id", ""),
            "ty_api_key": _get("ty_api_key", ""),
            "ty_api_secret_set": bool(secret),
            "ty_enabled": _get("ty_enabled", "0") == "1",
            "ty_interval_min": int(_get("ty_interval_min", "5")),
            "ty_restock_cancel": _get("ty_restock_cancel", "1") == "1",
            "ty_stage": _get("ty_stage", "0") == "1",
            "bambu_auto_names": _get("bambu_auto_names", "1") == "1",
            "bp_marker_skip": _get("bp_marker_skip", "1") == "1",
            "ty_since": int(_get("ty_since", "0") or 0),
            "ty_last_sync": int(_get("ty_last_sync", "0") or 0),
            "ty_last_error": _get("ty_last_error", ""),
            "ty_last_result": json.loads(_get("ty_last_result", "null") or "null"),
            "printers": public_printers(),
            "app_name": _get("app_name") or "Astera",
            "app_tagline": _get("app_tagline") if _get("app_tagline") is not None else "Management",
            "app_logo": _get("app_logo") or None,
            "ship_cutoff": _get("ship_cutoff") if _get("ship_cutoff") is not None else "17:00",
            "store_city": _get("store_city", "") or "",
            "ty_deduct_at": deduct_mode(),
            "setup_done": _get("setup_done", "") == "1",
            "use_modes": [m for m in (_get("use_modes", "") or "").split(",") if m in USE_MODES],
            "demo": _get("demo_on", "") == "1",
            "hints_seen": [h for h in (_get("hints_seen", "") or "").split(",") if h],
            "hints_off": _get("hints_off", "") == "1",
            "low_margin": float(_get("low_margin", "10") or 0),
            "low_margin_seen": [h for h in (_get("low_margin_seen", "") or "").split(",") if h],
            "order_rules": _rules(),
            "store_district": _get("store_district", "") or "",
            "ship_days": int(_get("ship_days", "1") or 1),
            "ship_skip_sunday": _get("ship_skip_sunday", "0") == "1",
            "plan_days": int(_get("plan_days", "14") or 14),
            "hb_enabled": _get("hb_enabled", "0") == "1",
            "sleep_from": _get("sleep_from", "00:30") or "00:30",
            "sleep_to": _get("sleep_to", "08:30") or "08:30",
            "dry_days": _json_get("dry_days", {}),
            "days_off": _json_get("days_off", []),
            "days_custom": _json_get("days_custom", []),
            "days_lead": int(_get("days_lead", "21") or 21),
            "geliver_set": bool(_get("geliver_token", "")),
            "weekly_at": _get("weekly_at") or "1 09:00",
            "ty_write": _get("ty_write", "0") == "1",
            "ty_auto_accept": _get("ty_auto_accept", "1") == "1",
        }


PRINTER_KINDS = ("open", "enclosed", "resin")


def guess_kind(name):
    n = (name or "").lower()
    if any(k in n for k in ("saturn", "mars", "photon", "halot", "sonic", "jupiter", "uniformation", "form ", "resin", "reçine", "anycubic m", "mono")):
        return "resin"
    if any(k in n for k in ("p1s", "x1", "k1", "k2", "core one", "h2d", "voron", "kapalı", "enclosed", "qidi")):
        return "enclosed"
    return "open"


def normalize_printers(items):
    """Eski sürüm makineleri düz metin olarak tutuyordu; nesneye çevir: {name, kind, image}."""
    out, seen = [], set()
    for it in items or []:
        if isinstance(it, str):
            it = {"name": it}
        name = (it.get("name") or "").strip()
        if not name or name.lower() in seen:
            continue
        seen.add(name.lower())
        kind = it.get("kind") if it.get("kind") in PRINTER_KINDS else guess_kind(name)
        img = it.get("image") if isinstance(it.get("image"), str) and it["image"].startswith("/uploads/") else None
        d = {"name": name, "kind": kind, "image": img}
        for f in ("bambu_ip", "bambu_serial", "bambu_code", "bambu_model", "bambu_noams", "mr_url", "mr_key", "sdcp_ip"):
            v = (it.get(f) or "").strip() if isinstance(it.get(f), str) else ""
            if v:
                d[f] = v
        out.append(d)
    return out


def public_printers():
    """Erişim kodu istemciye gönderilmez; sadece kayıtlı olup olmadığı bildirilir."""
    out = []
    for p in normalize_printers(json.loads(_get("printers", "[]") or "[]")):
        p = dict(p)
        p["bambu_code_set"] = bool(p.pop("bambu_code", None))
        p["mr_key_set"] = bool(p.pop("mr_key", None))
        out.append(p)
    return out


def save_settings(b):
    with _lock:
        for k in ("ty_seller_id", "ty_api_key"):
            if k in b:
                _set(k, (b[k] or "").strip())
        if b.get("ty_api_secret"):
            _set("ty_api_secret", b["ty_api_secret"].strip())
        if "ty_interval_min" in b:
            _set("ty_interval_min", max(2, int(b["ty_interval_min"] or 5)))
        for k in ("ty_restock_cancel", "ty_stage", "ty_write", "ty_auto_accept", "bambu_auto_names", "bp_marker_skip"):
            if k in b:
                _set(k, "1" if b[k] else "0")
        if "ty_enabled" in b:
            was = _get("ty_enabled", "0") == "1"
            _set("ty_enabled", "1" if b["ty_enabled"] else "0")
            # İlk açılışta geçmiş siparişleri düşmemek için başlangıç anını kaydet
            if b["ty_enabled"] and not was and not int(_get("ty_since", "0") or 0):
                _set("ty_since", int(time.time() * 1000))
        if "ty_since" in b and b["ty_since"]:
            _set("ty_since", int(b["ty_since"]))
        if "order_rules" in b:
            _set("order_rules", json.dumps(_clean_rules(b["order_rules"]), ensure_ascii=False))
        if isinstance(b.get("hint_seen"), str) and b["hint_seen"].replace("-", "").isalnum():
            seen = [h for h in (_get("hints_seen", "") or "").split(",") if h]
            if b["hint_seen"] not in seen:
                _set("hints_seen", ",".join(seen + [b["hint_seen"]])[:2000])
        if b.get("hints_reset"):
            _set("hints_seen", "")
        if "hints_off" in b:
            _set("hints_off", "1" if b["hints_off"] else "0")
        if "low_margin" in b:   # düşük kâr uyarısı eşiği (%); 0 = kapalı
            try:
                v = float(b["low_margin"] or 0)
            except (TypeError, ValueError):
                raise TrendyolError("Kâr eşiği sayı olmalı")
            _set("low_margin", f"{max(0.0, min(90.0, v)):g}")
        if isinstance(b.get("low_margin_seen_add"), list):   # görüldü işaretlenen paketler (son 800)
            seen = [h for h in (_get("low_margin_seen", "") or "").split(",") if h]
            add = [str(x)[:40] for x in b["low_margin_seen_add"] if re.fullmatch(r"[\w-]{1,40}", str(x))]
            seen = [h for h in seen if h not in add] + add
            _set("low_margin_seen", ",".join(seen[-800:]))
        if isinstance(b.get("use_modes"), list):
            _set("use_modes", ",".join(m for m in USE_MODES if m in b["use_modes"]))
        if "setup_done" in b:
            _set("setup_done", "1" if b["setup_done"] else "0")
        if b.get("ty_deduct_at") in DEDUCT_MODES:
            _set("ty_deduct_at", b["ty_deduct_at"])
        for k in ("store_city", "store_district"):
            if k in b:
                _set(k, (b[k] or "").strip()[:40])
        if "ship_cutoff" in b:
            v = (b["ship_cutoff"] or "").strip()   # boş = Trendyol'un saatini aynen kullan
            if v and not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", v):
                raise TrendyolError("Kargo saati SS:DD biçiminde olmalı")
            _set("ship_cutoff", v)
        if "ship_days" in b:
            _set("ship_days", max(0, min(7, int(b["ship_days"] or 0))))
        if "plan_days" in b:
            _set("plan_days", max(3, min(60, int(b["plan_days"] or 14))))
        for k in ("sleep_from", "sleep_to"):
            if k in b:
                v = str(b[k] or "")
                if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", v):
                    raise TrendyolError("Saat 00:30 biçiminde olmalı")
                _set(k, v)
        if "dry_days" in b and isinstance(b["dry_days"], dict):
            _set("dry_days", json.dumps({str(k)[:20]: max(1, min(365, int(v))) for k, v in b["dry_days"].items() if str(v).strip()}, ensure_ascii=False))
        if "days_off" in b and isinstance(b["days_off"], list):
            _set("days_off", json.dumps([str(x)[:20] for x in b["days_off"]][:40]))
        if "days_custom" in b and isinstance(b["days_custom"], list):
            out = []
            for x in b["days_custom"][:30]:
                if not isinstance(x, dict) or not str(x.get("name") or "").strip():
                    continue
                if not re.fullmatch(r"\d{2}-\d{2}|\d{4}-\d{2}-\d{2}", str(x.get("date") or "")):
                    raise TrendyolError("Özel gün tarihi AA-GG (her yıl) ya da YYYY-AA-GG olmalı")
                out.append({"name": str(x["name"]).strip()[:40], "date": x["date"], "icon": str(x.get("icon") or "📅")[:4],
                            "id": str(x.get("id") or ("c" + re.sub(r"\W", "", x["date"])))[:20]})
            _set("days_custom", json.dumps(out, ensure_ascii=False))
        if "days_lead" in b:
            _set("days_lead", max(3, min(90, int(b["days_lead"] or 21))))
        if "geliver_token" in b and b["geliver_token"] is not None:
            _set("geliver_token", str(b["geliver_token"]).strip()[:500])
        if "weekly_at" in b:
            v = (b["weekly_at"] or "").strip()
            if v != "off" and not re.fullmatch(r"[1-7] ([01]\d|2[0-3]):[0-5]\d", v):
                raise TrendyolError("Haftalık özet zamanı geçersiz")
            _set("weekly_at", v)
        if "ship_skip_sunday" in b:
            _set("ship_skip_sunday", "1" if b["ship_skip_sunday"] else "0")
        if "app_name" in b:
            _set("app_name", (b["app_name"] or "").strip()[:40] or "Astera")
        if "app_tagline" in b:
            _set("app_tagline", (b["app_tagline"] or "").strip()[:40])
        if "app_logo" in b:
            v = b["app_logo"]
            _set("app_logo", v if isinstance(v, str) and v.startswith("/uploads/") else "")
        if "printers" in b:
            old = {p["name"]: p for p in normalize_printers(json.loads(_get("printers", "[]") or "[]"))}
            new = normalize_printers(b["printers"])
            for p in new:   # istemci erişim kodunu / API anahtarını bilmez; boş gelirse eskisini koru
                if not p.get("bambu_code") and old.get(p["name"], {}).get("bambu_code") and p.get("bambu_ip"):
                    p["bambu_code"] = old[p["name"]]["bambu_code"]
                if not p.get("mr_key") and old.get(p["name"], {}).get("mr_key") and p.get("mr_url") and not p.pop("mr_key_clear", False):
                    p["mr_key"] = old[p["name"]]["mr_key"]
            _set("printers", json.dumps(new, ensure_ascii=False))
        _db().commit()


def _creds():
    sid = (_get("ty_seller_id") or "").strip()
    key = (_get("ty_api_key") or "").strip()
    sec = (_get("ty_api_secret") or "").strip()
    if not (sid and key and sec):
        raise TrendyolError("Satıcı ID, API Key ve API Secret girilmeli")
    base = os.environ.get("ATOLYE_TY_BASE") or (STAGE_BASE if _get("ty_stage", "0") == "1" else PROD_BASE)
    return sid, key, sec, base


# ---------------------------------------------------------------- HTTP

def _request(path, params, method="GET", body=None, extra_headers=None, raw=False, raw_body=None, content_type=None):
    with _lock:
        sid, key, sec, base = _creds()
    url = f"{base}{path.format(sid=sid)}" + (f"?{urllib.parse.urlencode(params)}" if params else "")
    token = base64.b64encode(f"{key}:{sec}".encode()).decode()
    headers = {
        "Authorization": f"Basic {token}",
        "User-Agent": f"{sid} - SelfIntegration",
        "Accept": "application/json",
    }
    headers.update(extra_headers or {})
    data = None
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    elif raw_body is not None:
        data = raw_body
        headers["Content-Type"] = content_type or "application/octet-stream"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            txt = r.read().decode("utf-8", "ignore")
            if raw:
                return txt
            return json.loads(txt) if txt.strip() else {}
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "ignore")[:600]
        if e.code in (401, 403):
            raise TrendyolError(f"Trendyol yetkilendirmeyi reddetti ({e.code}). API bilgilerini kontrol edin.")
        if e.code == 429:
            raise TrendyolError("Trendyol istek sınırına takıldı, birkaç dakika sonra tekrar denenecek.")
        try:   # {"errors":[{"message": "..."}]} biçimindeki hatayı okunur hale getir
            j = json.loads(detail)
            msgs = [x.get("message") for x in (j.get("errors") or []) if isinstance(x, dict) and x.get("message")]
            detail = "; ".join(msgs) or j.get("message") or detail
        except (ValueError, AttributeError):
            pass
        raise TrendyolError(f"Trendyol hata döndürdü ({e.code}): {detail}")
    except urllib.error.URLError as e:
        raise TrendyolError(f"Trendyol'a bağlanılamadı: {e.reason}")


SYNC_STATUSES = ["Created", "Picking", "Invoiced", "Shipped", "Delivered", "Cancelled", "UnSupplied", "Returned", "UnDelivered"]
# "Yeni" sekmesi = Created. Hazırlanıyor'a (Picking) çekilen sipariş paketlenmiş, raftan çıkmış demektir;
# elle sayılan stok onları zaten içermez. Bu yüzden içe aktarma ve hazırlama listesi sadece Created'ı kullanır.
OPEN_STATUSES = ["Created"]


def pkg_status(pkg):
    """Paket durumu `status` alanındadır (sorgudaki status ile aynı ad). `shipmentPackageStatus` farklı
    adlar taşıyabiliyor: Yeni paketler status=Created iken shipmentPackageStatus=ReadyToShip döner."""
    st = pkg.get("status") or ""
    if st:
        return st
    sps = pkg.get("shipmentPackageStatus") or ""
    return "Created" if sps == "ReadyToShip" else sps


PLACEHOLDER_CODES = {"merchantsku", "sku", "barcode", "-", "0", "null", "none"}


def line_status(pkg, line):
    """Satır iptal/tedarik edilemedi ise onu, değilse paketin durumunu esas al.
    (Satır durum adları paket durumlarından farklı olabiliyor, ör. yeni siparişte paket Created iken satır başka ad taşıyabilir.)"""
    ls = line.get("orderLineItemStatusName") or ""
    return ls if ls in CANCEL_STATES else (pkg_status(pkg) or ls)


# Trendyol tarihleri "GMT+3 duvar saati" olarak kodlanmış milisaniye bekler ve döndürür.
# Gerçek (UTC) zamanı göndermek bitişi 3 saat geride bırakır ve son 3 saatin siparişleri gelmez.
TR_OFFSET_MS = 3 * 3600 * 1000


def to_ty(ms):
    return int(ms) + TR_OFFSET_MS


def from_ty(ms):
    return int(ms) - TR_OFFSET_MS if ms else 0


def fetch_packages(start_ms, end_ms, statuses=None):
    """start/end gerçek zaman (UTC ms). Her durum için ayrı sorgu atar; aynı paketi tekilleştirir."""
    start_ms, end_ms = to_ty(start_ms), to_ty(end_ms) + 10 * 60 * 1000  # bitişe saat farkı payı
    seen, out = set(), []
    for st in (statuses or [None]):
        page = 0
        while True:
            params = {"startDate": start_ms, "endDate": end_ms, "page": page, "size": 200,
                      "orderByField": "PackageLastModifiedDate", "orderByDirection": "DESC"}
            if st:
                params["status"] = st
            data = _request("/integration/order/sellers/{sid}/orders", params)
            for pkg in data.get("content") or []:
                k = (pkg.get("id"), pkg_status(pkg))
                if k not in seen:
                    seen.add(k)
                    out.append(pkg)
            total_pages = int(data.get("totalPages") or 1)
            page += 1
            if page >= total_pages or page > 50:
                break
            time.sleep(0.3)
        time.sleep(0.3)
    return out


def test_connection():
    end = to_ty(time.time() * 1000) + 10 * 60 * 1000
    data = _request("/integration/order/sellers/{sid}/orders", {
        "startDate": end - 3 * 24 * 3600 * 1000, "endDate": end, "page": 0, "size": 1,
    })
    return {"ok": True, "orders_last_3_days": data.get("totalElements", 0)}


# ---------------------------------------------------------------- matching

def _code_map():
    m = {}
    for p in _db().execute("SELECT id, barcodes FROM products WHERE archived=0"):
        for c in _split(p["barcodes"]):
            m.setdefault(c, p["id"])
    return m


def _match(codes, line):
    for f in ("barcode", "merchantSku", "sku"):
        v = (str(line.get(f) or "")).strip().lower()
        if v and v not in PLACEHOLDER_CODES and v in codes:
            return codes[v]
    return None


# Stok, sipariş paketlenip Trendyol'da Hazırlanıyor'a (veya sonrasına) geçince düşer. Yeni'deyken dokunulmaz.
PACKED_STATES = {"Picking", "Invoiced", "Shipped", "Delivered", "AtCollectionPoint", "UnDelivered", "Returned"}


def pack_time_ms(pkg):
    """Paketin Hazırlanıyor'a (veya sonrasına) geçtiği an. Trendyol packageHistories'teki ilk paketlenmiş
    durum kaydını kullanır (createdDate GMT, yani gerçek zaman damgası). Yoksa son değişiklik tarihine düşer."""
    ts = [int(h.get("createdDate") or 0) for h in (pkg.get("packageHistories") or [])
          if h.get("status") in PACKED_STATES and h.get("createdDate")]
    if ts:
        return min(ts)
    lm = int(pkg.get("lastModifiedDate") or 0)
    return lm or None


# Stoğun düşeceği aşama (Ayarlar → Mağaza ve Kargo): order = sipariş gelince, picking = Hazırlanıyor'a geçince
# (varsayılan), label = kargo barkodu basılınca (ya da kargoya verilince), shipped = kargoya verilince
DEDUCT_MODES = ("order", "picking", "label", "shipped")
SHIPPED_STATES = {"Shipped", "Delivered", "AtCollectionPoint", "UnDelivered", "Returned"}
DEDUCT_NOTE = {"order": "sipariş geldi", "picking": "paketlendi", "label": "barkod basıldı", "shipped": "kargoya verildi"}


# Sipariş notu kuralları: koşulları tutan Trendyol siparişinde kartta not görünür (ör. 500 TL üzeri → Hediye koy)
RULE_FIELDS = {"total", "qty", "product", "category", "city", "cargo"}
RULE_OPS = {">=", "<=", "=", "contains"}


def _clean_rules(rules):
    out = []
    for r in (rules if isinstance(rules, list) else [])[:20]:
        if not isinstance(r, dict) or not (r.get("text") or "").strip():
            continue
        conds = []
        for c in (r.get("conds") or [])[:8]:
            if isinstance(c, dict) and c.get("f") in RULE_FIELDS and c.get("op") in RULE_OPS:
                conds.append({"f": c["f"], "op": c["op"], "v": str(c.get("v") or "").strip()[:60]})
        out.append({"text": r["text"].strip()[:60], "on": bool(r.get("on", True)), "tone": r.get("tone") if r.get("tone") in ("gift", "info", "warn") else "gift",
                    "any": bool(r.get("any")), "conds": conds})
    return out


def _rules():
    raw = _get("order_rules")
    if raw is None:   # ilk kez: örnek kural
        return [{"text": "Hediye koy", "on": True, "tone": "gift", "any": False, "conds": [{"f": "total", "op": ">=", "v": "500"}]}]
    try:
        return _clean_rules(json.loads(raw))
    except ValueError:
        return []


def deduct_mode():
    m = _get("ty_deduct_at", "picking") or "picking"
    return m if m in DEDUCT_MODES else "picking"


def _due(status, row, mode=None):
    """Bu satırın stoğu artık düşmeli mi?"""
    mode = mode or deduct_mode()
    if status in CANCEL_STATES:
        return False
    if mode == "order":
        return True
    if mode == "picking":
        return status in PACKED_STATES
    if mode == "label":
        return bool(row["label_at"]) or status in SHIPPED_STATES
    return status in SHIPPED_STATES


def _deduct(row_key, pid, qty, order_no, name, stats):
    hb = str(row_key).startswith("hb:")   # Hepsiburada satırı (aynı pazaryeri akışı, notta ayrılır)
    have = _db().execute("SELECT stock FROM products WHERE id=?", (pid,)).fetchone()
    real = min(qty, max(0, (have["stock"] or 0) if have else 0))   # stok sıfırın altına inmez: gerçekte çıkan adet
    _change_stock(pid, -qty, "trendyol", ref=order_no, note=(("Hepsiburada · " if hb else "") + f"{name or ''} · {DEDUCT_NOTE[deduct_mode()]}").strip(" ·"))
    _db().execute("UPDATE ty_lines SET state='deducted', product_id=?, packed_at=COALESCE(packed_at, ?), ded_qty=? WHERE line_key=?",
                  (pid, _now(), real, row_key))
    stats["deducted"] += qty


def _advance(row, status, pid, restock, stats, since_ms, order_no=None, name=None):
    """Kayıtlı bir satırı Trendyol durumuna göre ilerletir. pid: eşleşen ürün (yoksa None).
    Kural: paketlenme anı takip başlangıcından sonraysa stok bir kez düşer; önceyse sayımınıza dahil değildir."""
    key, st, qty = row["line_key"], row["state"], row["quantity"]
    order_no = order_no or row["order_number"]
    name = name or row["product_name"]
    mode = deduct_mode()
    cancelled, packed = status in CANCEL_STATES, _due(status, row, mode)
    # takip başlangıcıyla karşılaştırılan an: "sipariş gelince" modunda sipariş tarihi, diğerlerinde paketlenme anı
    packed_ms = (row["order_date"] or 0) if mode == "order" else (row["packed_at"] or 0) * 1000
    if st in ("pending", "unmatched", "ignored"):
        if cancelled:
            _db().execute("UPDATE ty_lines SET state='cancelled' WHERE line_key=?", (key,))
        elif packed and pid:
            if packed_ms and packed_ms < since_ms:
                if st != "ignored":
                    _db().execute("UPDATE ty_lines SET state='ignored', product_id=? WHERE line_key=?", (pid, key))
            else:
                _deduct(key, pid, qty, order_no, name, stats)
        elif pid and not packed:
            _db().execute("UPDATE ty_lines SET state='pending', product_id=? WHERE line_key=?", (pid, key))
        elif not pid and st != "unmatched" and not packed:
            _db().execute("UPDATE ty_lines SET state='unmatched' WHERE line_key=?", (key,))
    elif st == "deducted":
        real = row["ded_qty"] if "ded_qty" in row.keys() and row["ded_qty"] is not None else qty   # gerçekte stoktan çıkan
        if cancelled and restock:
            if real:
                _change_stock(row["product_id"], real, "trendyol", ref=order_no, note="İptal — stoğa geri eklendi")
            _db().execute("UPDATE ty_lines SET state='restocked' WHERE line_key=?", (key,))
            stats["restocked"] += real
        elif status == "Created" and mode == "picking" and row["packed_at"] is None and not _is_back(row["package_id"]):
            # Eski kuralla Yeni iken düşülmüştü; artık paketlenince düşülüyor, stoğa geri koy
            if real:
                _change_stock(row["product_id"], real, "trendyol", ref=order_no, note="Yeni sipariş — paketlenince düşülecek")
            _db().execute("UPDATE ty_lines SET state='pending', packed_at=NULL, ded_qty=NULL WHERE line_key=?", (key,))
            stats["restocked"] += real


def _process_line(pkg, line, codes, restock, since_ms, stats, key=None):
    key = key or _line_key(pkg, line)
    order_no = str(pkg.get("orderNumber") or "")
    order_date = from_ty(pkg.get("orderDate") or 0)
    status = line_status(pkg, line)
    if status == "Picking" and _is_auto(pkg.get("id")):
        status = "Created"   # Trendyol'da kendiliğinden İşleme alındı; burada siz hazırlayana kadar Yeni (stok düşmez)
    qty = line_qty(line)
    cancelled, packed = status in CANCEL_STATES, status in PACKED_STATES
    row = _db().execute("SELECT * FROM ty_lines WHERE line_key=?", (key,)).fetchone()
    t = _now()
    pid = None if cancelled else _match(codes, line)
    pt = pack_time_ms(pkg) if packed else None

    pkg_id = str(pkg.get("id") or "")
    # Kısmi iptal: Trendyol paketi böler; iptal edilen adet ve kalan adet ayrı paketlerde aynı satır kimliğiyle gelebilir.
    # Kalan (canlı) kısım satırın asıl kaydını alır, iptal edilen kısım ayrı bir kayda yazılır; böylece sipariş
    # İptal'e düşmez ve kalan adet Hazırlanıyor'a çekilebilir.
    if row is not None and pkg_id and row["package_id"] and row["package_id"] != pkg_id:
        if cancelled and row["ty_status"] not in CANCEL_STATES:
            key = f"{key}@{pkg_id}"
            row = _db().execute("SELECT * FROM ty_lines WHERE line_key=?", (key,)).fetchone()
        elif not cancelled:
            _db().execute("UPDATE ty_lines SET package_id=? WHERE line_key=?", (pkg_id, key))
            if row["state"] in ("cancelled", "restocked"):   # bölünmeden önce iptal sanılmıştı: yeniden açık satır
                _db().execute("UPDATE ty_lines SET state=? WHERE line_key=?", ("pending" if pid else "unmatched", key))
            row = _db().execute("SELECT * FROM ty_lines WHERE line_key=?", (key,)).fetchone()
    if row is not None and not cancelled and row["state"] in ("cancelled", "restocked") and row["ty_status"] in CANCEL_STATES:
        # önceki sürüm kısmi iptalde açık kalemi de iptal sanmıştı: satırı yeniden aç (paketlenince stok yine düşer)
        _db().execute("UPDATE ty_lines SET state=?, quantity=? WHERE line_key=?", ("pending" if pid else "unmatched", qty, key))
        row = _db().execute("SELECT * FROM ty_lines WHERE line_key=?", (key,)).fetchone()
    if row is not None and not cancelled and row["state"] == "deducted" and qty < (row["quantity"] or 0):
        diff = row["quantity"] - qty   # düşülmüş adetten bir kısmı iptal edildi
        real = row["ded_qty"] if row["ded_qty"] is not None else row["quantity"]
        back = max(0, real - qty)        # önce stokta olmayan (düşülemeyen) kısım iptal sayılır
        if restock and row["product_id"] and back:
            _change_stock(row["product_id"], back, "trendyol", ref=order_no, note=f"Kısmi iptal — {back} adet stoğa geri eklendi")
            stats["restocked"] += back
        _db().execute("UPDATE ty_lines SET quantity=?, ded_qty=? WHERE line_key=?", (qty, min(real, qty) if row["ded_qty"] is not None else None, key))
        row = _db().execute("SELECT * FROM ty_lines WHERE line_key=?", (key,)).fetchone()

    if row is None:
        state = "cancelled" if cancelled else ("pending" if pid else "unmatched")
        _db().execute(
            """INSERT INTO ty_lines(line_key,order_number,package_id,order_date,barcode,merchant_sku,product_name,
                                    quantity,ty_status,state,product_id,updated_at,packed_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (key, order_no, str(pkg.get("id") or ""), order_date, line.get("barcode"), line.get("merchantSku"),
             line.get("productName"), qty, status, state, pid, t, (pt // 1000) if pt else None))
        if state == "unmatched" and not packed:
            stats["unmatched"] += 1
    else:
        # Paketlenme anı: Trendyol geçmişi varsa o; yoksa Yeni→Hazırlanıyor geçişini şimdi gördük
        if packed and not row["packed_at"]:
            _db().execute("UPDATE ty_lines SET packed_at=? WHERE line_key=?", ((pt // 1000) if pt else t, key))
        if row["quantity"] != qty and row["state"] in ("pending", "unmatched", "ignored"):
            _db().execute("UPDATE ty_lines SET quantity=? WHERE line_key=?", (qty, key))
        # yalnız durum değiştiyse yaz: her eşitlemede binlerce satırı boşuna güncellemek diski yoruyor ve açık panellere
        # "siparişler değişti" haberi gidip listeyi baştan indirtiyordu
        _db().execute("UPDATE ty_lines SET ty_status=?, updated_at=? WHERE line_key=? AND ty_status IS NOT ?", (status, t, key, status))
    _store_details(pkg, line, key)
    row = _db().execute("SELECT * FROM ty_lines WHERE line_key=?", (key,)).fetchone()
    eff_pid = pid if row["state"] in ("unmatched", "ignored") else (row["product_id"] or pid)
    _advance(row, status, eff_pid, restock, stats, since_ms, order_no, line.get("productName"))


def _since():
    return int(_get("ty_since", "0") or 0)


def rematch_code(code):
    """Bir barkod ürüne eklendiğinde, o barkodla bekleyen eşleşmemiş satırları hemen ilerletir."""
    codes = _code_map()
    stats = {"deducted": 0, "restocked": 0}
    restock = _get("ty_restock_cancel", "1") == "1"
    for row in _db().execute("SELECT * FROM ty_lines WHERE state IN ('unmatched','ignored') AND lower(barcode)=lower(?)", (code,)).fetchall():
        pid = codes.get((row["barcode"] or "").strip().lower())
        if pid:
            _advance(row, row["ty_status"] or "", pid, restock, stats, _since())
    return stats


def sync(manual=False):
    _OPEN_CACHE["at"] = 0   # açık sipariş önbelleği tazelensin
    if not _sync_lock.acquire(blocking=False):
        return {"busy": True}
    try:
        with _lock:
            since = int(_get("ty_since", "0") or 0)
            if not since:
                since = int(time.time() * 1000)
                _set("ty_since", since)
                _db().commit()
            restock = _get("ty_restock_cancel", "1") == "1"
        end = int(time.time() * 1000)
        start = end - MAX_WINDOW_MS   # takip öncesi gelmiş Yeni siparişler de paketlenince düşülsün
        stats = {"packages": 0, "deducted": 0, "unmatched": 0, "restocked": 0, "at": _now()}
        try:
            packages = fetch_packages(start, end, SYNC_STATUSES)
        except TrendyolError as e:
            with _lock:
                _set("ty_last_error", str(e))
                _set("ty_last_sync", _now())
                _db().commit()
            if manual:
                raise
            return {"error": str(e)}
        with _lock:
            try:
                codes = _code_map()
                for pkg in packages:
                    stats["packages"] += 1
                    for line, key in package_lines(pkg):
                        _process_line(pkg, line, codes, restock, since, stats, key)
                _set("ty_last_error", "")
                _set("ty_last_sync", _now())
                _set("ty_last_result", json.dumps(stats))
                _db().commit()
            except Exception:
                _db().rollback()
                raise
        try:
            aa = auto_accept()
            if aa.get("accepted"):
                stats["auto_accepted"] = aa["accepted"]
        except Exception as e:   # noqa — kendiliğinden işleme alma eşitlemeyi bozmasın
            print("Kendiliğinden işleme alma hatası:", e)
        if _get("ty_backfill_v1") == "1" and _get("ty_backfill_dist") != "1":
            try:   # ilçe bu sürümden önce saklanmıyordu: açık siparişler için doldur
                stats["backfilled_dist"] = backfill_details(max_days=21, where="district IS NULL")
                with _lock:
                    _set("ty_backfill_dist", "1")
                    _db().commit()
            except TrendyolError:
                pass
        if _get("ty_backfill_v1") == "1" and _get("ty_backfill_com") != "1":
            try:
                stats["backfilled_com"] = backfill_details(where="commission IS NULL")
                with _lock:
                    _set("ty_backfill_com", "1")
                    _db().commit()
            except TrendyolError:
                pass
        if _get("ty_backfill_v1") != "1":
            try:
                stats["backfilled"] = backfill_details()
                with _lock:
                    _set("ty_backfill_v1", "1")
                    _db().commit()
            except TrendyolError:
                pass   # sonraki eşitlemede yeniden denenir
        return stats
    finally:
        _sync_lock.release()


def pkg_deadline(pkg):
    """Trendyol'un bu paket için verdiği kargoya son teslim anı (ms). Uzatılmışsa uzatılmış olanı kullanır.
    agreedDeliveryDate gerçek zaman damgası olarak gelir (örnekte TR saatiyle 23:59'a denk düşüyor)."""
    vals = [int(pkg.get(k) or 0) for k in ("extendedAgreedDeliveryDate", "agreedDeliveryDate")]
    return max(vals) or None


LINE_ID_FIELDS = ("id", "lineId", "orderLineId")


def package_lines(pkg):
    """Paketteki satırları benzersiz anahtarlarıyla döndürür.
    Trendyol aynı üründen birden çok adeti bazen aynı barkodlu ayrı satırlar olarak yollar; satır kimliği yoksa
    eski sürüm bunları tek satır sanıyordu. İlk satır eski anahtarını korur (önceden işlenenler iki kez düşülmesin),
    sonrakiler sıra numarası alır."""
    out, seen = [], {}
    lines = pkg.get("lines") or []
    ids = [next((l.get(f) for f in LINE_ID_FIELDS if l.get(f)), None) for l in lines]
    # Kısmi iptalde aynı satır kimliği bir iptal, bir açık kalemle iki kez gelebilir: asıl anahtar açık kalemin,
    # iptal edilen kalem ayrı anahtar alır (yoksa sonuncusu öncekinin üstüne yazar ve sipariş İptal'e düşer)
    owner = {}
    for i, (l, lid) in enumerate(zip(lines, ids)):
        if lid and (lid not in owner or (lines[owner[lid]].get("orderLineItemStatusName") in CANCEL_STATES
                                         and l.get("orderLineItemStatusName") not in CANCEL_STATES)):
            owner[lid] = i
    for i, line in enumerate(lines):
        lid = ids[i]
        if lid:
            split = owner.get(lid) != i and line.get("orderLineItemStatusName") in CANCEL_STATES
            key = f"{lid}#c{i}" if split else str(lid)
        else:
            base = f"{pkg.get('id')}-{line.get('barcode')}"
            n = seen.get(base, 0) + 1
            seen[base] = n
            key = base if n == 1 else f"{base}#{n}"
        out.append((line, key))
    return out


def line_qty(line):
    """Satırdaki adet. Adet başına indirim detayları daha fazla kalem gösteriyorsa onu esas al."""
    q = int(line.get("quantity") or 1)
    per_item = line.get("discountDetails")
    if isinstance(per_item, list) and len(per_item) > q:
        q = len(per_item)
    return max(1, q)


def _f(v):
    try:
        return float(v) if v not in (None, "") else None
    except (TypeError, ValueError):
        return None


def line_unit_revenue(line):
    """Satıcıya kalan birim fiyat (KDV dahil): brüt − satıcının kendi indirimi.
    Trendyol'un karşıladığı indirim satıcıya yine ödendiği için düşülmez."""
    g = _f(line.get("lineGrossAmount"))
    if g is not None:
        return round(g - (_f(line.get("lineSellerDiscount")) or 0), 2)
    dd = line.get("discountDetails")
    if isinstance(dd, list) and dd and any(isinstance(x, dict) and "lineItemPrice" in x for x in dd):
        tot = sum((_f(x.get("lineItemPrice")) or 0) + (_f(x.get("lineItemTyDiscount")) or 0) for x in dd)
        return round(tot / len(dd), 2)
    for f in ("lineUnitPrice", "price"):
        v = _f(line.get(f))
        if v is not None:
            return round(v, 2)
    a = _f(line.get("amount"))
    if a is not None:
        return round(a - (_f(line.get("discount")) or 0), 2)
    return None


PKG_SHAPE = {}   # hata raporu için: son görülen paketlerdeki alan adları ve evet/hayır bayrakları (değer yok)


def _shape(d):
    return {k: (v if isinstance(v, bool) else type(v).__name__) for k, v in d.items()} if isinstance(d, dict) else {}


def pkg_info(pkg):
    """Paket düzeyinde saklanan bilgiler: müşterinin ödediği toplam, müşteri, şehir, son teslim."""
    try:
        sh = _shape(pkg)
        for k, v in sh.items():
            if v is True or k not in PKG_SHAPE:
                PKG_SHAPE[k] = v
        ln = (pkg.get("lines") or [None])[0]
        for k, v in _shape(ln).items():
            if v is True or ("line." + k) not in PKG_SHAPE:
                PKG_SHAPE["line." + k] = v
    except Exception:
        pass
    total = _f(pkg.get("packageTotalPrice"))
    if total is None:
        total = _f(pkg.get("totalPrice"))
    addr = pkg.get("shipmentAddress") or pkg.get("invoiceAddress") or {}
    name = " ".join(x for x in (pkg.get("customerFirstName"), pkg.get("customerLastName")) if x).strip()
    if not name and isinstance(addr, dict):
        name = (addr.get("fullName") or " ".join(x for x in (addr.get("firstName"), addr.get("lastName")) if x)).strip()
    city = (addr.get("city") if isinstance(addr, dict) else None) or None
    district = ((addr.get("district") or addr.get("countyName")) if isinstance(addr, dict) else None) or None
    cno = pkg.get("cargoTrackingNumber")
    micro = pkg_micro(pkg, addr)
    # paketteki indirim etiketleri (ör. "Sepette %20 İndirim", Plus'a özel fiyat); Plus siparişini tanımak için saklanır
    disc = [{"n": str(d.get("displayName") or "")[:80], "a": _f(d.get("discountAmount"))} for d in (pkg.get("discountDisplays") or []) if isinstance(d, dict) and d.get("displayName")]
    cid = pkg.get("customerId")
    shp = [int(h.get("createdDate") or 0) for h in (pkg.get("packageHistories") or [])
           if h.get("status") in SHIPPED_STATES and h.get("createdDate")]
    return {"pkg_total": total, "discounts": json.dumps(disc, ensure_ascii=False) if disc else None, "customer": name or None,
            "customer_id": str(cid) if cid not in (None, "", 0) else None,
            "shipped_at": min(shp) if shp else None,   # kargoya verildiği an (ms): barem süresi kaçtı mı
            "city": city, "district": district, "deadline": pkg_deadline(pkg),
            "cargo_no": str(cno) if cno not in (None, "", 0) else None,
            "cargo_provider": pkg.get("cargoProviderName") or None,
            "cargo_link": pkg.get("cargoTrackingLink") or None, "micro": micro}


def pkg_micro(pkg, addr=None):
    """Mikroihracat paketi mi: Trendyol paketi "micro": true işaretiyle verir. Dönen değer ülke kodu (ör. SA, RO) ya da "1"."""
    if not pkg.get("micro"):
        return None
    addr = addr if isinstance(addr, dict) else (pkg.get("shipmentAddress") or pkg.get("invoiceAddress") or {})
    cc = ""
    if isinstance(addr, dict):
        cc = str(addr.get("countryCode") or addr.get("country") or "").strip()
    return cc[:40] or "1"


def _line_com(line):
    """Satırın komisyon oranı. Trendyol çoğunlukla "commission" verir; farklı adla gelirse (ör. kampanyalı / Plus tarifesi)
    adında "commission" geçen ilk sayısal alan kullanılır."""
    v = _f(line.get("commission"))
    if v is not None:
        return v
    for k, x in line.items():
        if "commission" in k.lower() and isinstance(x, (int, float)) and not isinstance(x, bool) and 0 <= x <= 100:
            return float(x)
    return None


def _store_details(pkg, line, key, info=None):
    info = info or pkg_info(pkg)
    lid = next((line.get(f) for f in LINE_ID_FIELDS if line.get(f)), None)
    _db().execute("""UPDATE ty_lines SET unit_price=COALESCE(?, unit_price), pkg_total=COALESCE(?, pkg_total),
                     customer=COALESCE(?, customer), city=COALESCE(?, city), deadline=COALESCE(?, deadline),
                     line_id=COALESCE(?, line_id), cargo_no=COALESCE(?, cargo_no), cargo_provider=COALESCE(?, cargo_provider),
                     cargo_link=COALESCE(?, cargo_link), commission=COALESCE(?, commission), district=COALESCE(?, district),
                     discounts=COALESCE(?, discounts), customer_id=COALESCE(?, customer_id), shipped_at=COALESCE(shipped_at, ?), micro=COALESCE(?, micro) WHERE line_key=?""",
                  (line_unit_revenue(line), info["pkg_total"], info["customer"], info["city"], info["deadline"],
                   str(lid) if lid else None, info.get("cargo_no"), info.get("cargo_provider"), info.get("cargo_link"),
                   _line_com(line), info.get("district"), info.get("discounts"), info.get("customer_id"), info.get("shipped_at"), info.get("micro"), key))


def _line_key(pkg, line):
    for l, k in package_lines(pkg):
        if l is line:
            return k
    return str(line.get("id") or f"{pkg.get('id')}-{line.get('barcode')}")


_OPEN_CACHE = {"at": 0, "pk": None}


def _open_lines():
    # Hazırla listesi pano, Hazırla sayfası ve baskı penceresinden art arda istenebilir: Trendyol'a 20 sn'de en fazla bir kez sorulur
    end = int(time.time() * 1000)
    if _OPEN_CACHE["pk"] is not None and time.time() - _OPEN_CACHE["at"] < 20:
        packages = _OPEN_CACHE["pk"]
    else:
        packages = fetch_packages(end - MAX_WINDOW_MS, end, OPEN_STATUSES)
        _OPEN_CACHE.update(at=time.time(), pk=packages)
    with _lock:
        codes = _code_map()
        names = {r["id"]: r["name"] for r in _db().execute(
            "SELECT id, name || COALESCE(' — ' || NULLIF(variant_label,''), '') name FROM products")}
        out, seen = [], set()
        for pkg in packages:
            for line, key in package_lines(pkg):
                status = line_status(pkg, line)
                if status not in OPEN_STATUSES:
                    continue
                if key in seen:
                    continue
                seen.add(key)
                row = _db().execute("SELECT state, ded_qty FROM ty_lines WHERE line_key=?", (key,)).fetchone()
                pid = _match(codes, line)
                out.append({
                    "line_key": key, "order_number": str(pkg.get("orderNumber") or ""),
                    "package_id": str(pkg.get("id") or ""), "order_date": from_ty(pkg.get("orderDate") or 0),
                    "barcode": line.get("barcode"), "merchant_sku": line.get("merchantSku"),
                    "product_name": line.get("productName"), "quantity": line_qty(line),
                    "ty_status": status, "product_id": pid, "matched_name": names.get(pid),
                    "known_state": row["state"] if row else None, "known_ded": row["ded_qty"] if row else None,
                    "deadline": pkg_deadline(pkg), "micro": pkg_micro(pkg),
                })
    out.sort(key=lambda x: x["order_date"], reverse=True)
    return out


def _hb_open_lines():
    """Hepsiburada'nın Yeni (paketlenmemiş) satırları: eşitlemede kaydedilenlerden."""
    with _lock:
        codes = _code_map()
        names = {r["id"]: r["name"] for r in _db().execute(
            "SELECT id, name || COALESCE(' — ' || NULLIF(variant_label,''), '') name FROM products")}
        rows = [dict(r) for r in _db().execute(
            """SELECT * FROM ty_lines WHERE channel='hb' AND ty_status IN ('Created','Awaiting') AND state NOT IN ('cancelled','restocked')""")]
    out = []
    for r in rows:
        pid = r["product_id"] or _match(codes, {"barcode": r["barcode"], "merchantSku": r["merchant_sku"]})
        out.append({"line_key": r["line_key"], "order_number": r["order_number"], "package_id": r["package_id"], "order_date": r["order_date"],
                    "barcode": r["barcode"], "merchant_sku": r["merchant_sku"], "product_name": r["product_name"], "quantity": r["quantity"],
                    "ty_status": r["ty_status"], "product_id": pid, "matched_name": names.get(pid), "known_state": r["state"],
                    "known_ded": r["ded_qty"], "deadline": r["deadline"], "channel": "hb"})
    return out


def diagnose():
    """Trendyol'un gerçekte ne döndürdüğünü özetler: durum başına paket sayısı, görülen durum adları, örnek paket."""
    now_ms = int(time.time() * 1000)
    start, end = to_ty(now_ms - MAX_WINDOW_MS), to_ty(now_ms) + 10 * 60 * 1000
    report = {"window": {"startDate": start, "endDate": end, "note": "GMT+3 kodlu ms"}, "by_status": {}, "seen": {}, "sample": None}
    for st in [None, "Awaiting", "Created", "Picking", "Invoiced", "Shipped"]:
        params = {"startDate": start, "endDate": end, "page": 0, "size": 50,
                  "orderByField": "PackageLastModifiedDate", "orderByDirection": "DESC"}
        if st:
            params["status"] = st
        try:
            data = _request("/integration/order/sellers/{sid}/orders", params)
        except TrendyolError as e:
            report["by_status"][st or "(durumsuz)"] = f"HATA: {e}"
            continue
        content = data.get("content") or []
        report["by_status"][st or "(durumsuz)"] = data.get("totalElements", len(content))
        for pkg in content:
            if st == "Picking" and report.get("sample_picking") is None:
                report["sample_picking"] = {
                    "orderNumber": pkg.get("orderNumber"), "status": pkg.get("status"),
                    "lastModifiedDate": pkg.get("lastModifiedDate"),
                    "packageHistories": [{"status": h.get("status"), "createdDate": h.get("createdDate")} for h in (pkg.get("packageHistories") or [])][:6],
                    "lines": [{"id": l.get("id"), "barcode": l.get("barcode"), "quantity": l.get("quantity"),
                               "orderLineItemStatusName": l.get("orderLineItemStatusName")} for l in (pkg.get("lines") or [])[:3]],
                }
            key = f"paket={pkg.get('status')}/{pkg.get('shipmentPackageStatus')}"
            report["seen"][key] = report["seen"].get(key, 0) + 1
            for line in pkg.get("lines") or []:
                lk = f"satır={line.get('orderLineItemStatusName')}"
                report["seen"][lk] = report["seen"].get(lk, 0) + 1
            multi = len(pkg.get("lines") or []) > 1 or any(int(l.get("quantity") or 1) > 1 for l in pkg.get("lines") or [])
            if (report["sample"] is None or (multi and not report.get("_multi"))) and (st == "Created" or not st):
                report["_multi"] = multi
                report["sample"] = {
                    "orderNumber": pkg.get("orderNumber"), "status": pkg.get("status"),
                    "shipmentPackageStatus": pkg.get("shipmentPackageStatus"), "orderDate": pkg.get("orderDate"),
                    "agreedDeliveryDate": pkg.get("agreedDeliveryDate"),
                    "extendedAgreedDeliveryDate": pkg.get("extendedAgreedDeliveryDate"),
                    "packageHistories": [{"status": h.get("status"), "createdDate": h.get("createdDate")} for h in (pkg.get("packageHistories") or [])][:6],
                    "son_teslim_TR_saati": time.strftime("%d.%m %H:%M", time.gmtime(pkg_deadline(pkg) / 1000 + 3 * 3600)) if pkg_deadline(pkg) else None,
                    "line_fields": sorted((pkg.get("lines") or [{}])[0].keys()),
                    "lines": [{"id": l.get("id"), "lineId": l.get("lineId"), "orderLineId": l.get("orderLineId"),
                               "discountDetails_count": len(l.get("discountDetails") or []),
                               "productName": l.get("productName"), "barcode": l.get("barcode"), "merchantSku": l.get("merchantSku"),
                               "orderLineItemStatusName": l.get("orderLineItemStatusName"), "quantity": l.get("quantity")}
                              for l in (pkg.get("lines") or [])[:3]],
                }
        time.sleep(0.3)
    report.pop("_multi", None)
    with _lock:
        lt = time.localtime(); day0 = int(time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday, 0, 0, 0, 0, 0, -1)))
        report["atolye"] = {
            "takip_acik": _get("ty_enabled", "0") == "1",
            "takip_baslangici": time.strftime("%d.%m %H:%M", time.localtime(_since() / 1000)) if _since() else None,
            "satir_durumlari": {r["k"]: r["c"] for r in _db().execute(
                "SELECT ty_status || '/' || state k, COUNT(*) c FROM ty_lines GROUP BY ty_status, state")},
            "bugun_paketlenen_satir": _db().execute("SELECT COUNT(*) FROM ty_lines WHERE packed_at>=?", (day0,)).fetchone()[0],
        }
    return report


def preview_open_orders():
    """Son 14 günün Yeni (Created) siparişlerini, stoğa dokunmadan listeler."""
    return {"lines": _open_lines()}


def pick_list():
    """Şu an Yeni durumundaki siparişlerdeki ürünleri toplar: hangi üründen toplam kaç adet, kaç siparişte.
    Hepsiburada'nın açık siparişleri de (kayıtlı satırlardan) eklenir."""
    hb_on = _get("hb_enabled", "0") == "1"
    try:
        lines = _open_lines() if (_get("ty_seller_id") or "") else []
    except TrendyolError:
        if not hb_on:
            raise
        lines = []
    if hb_on:
        lines += _hb_open_lines()
    seen = {l["line_key"] for l in lines}
    lines += [l for l in _back_lines() if l["line_key"] not in seen]
    with _lock:
        prods = {r["id"]: dict(r) for r in _db().execute("SELECT id, name || COALESCE(' — ' || NULLIF(variant_label,''), '') name, thumbnail, stock, print_type FROM products")}
    groups = {}
    for l in lines:
        key = f"p{l['product_id']}" if l["product_id"] else f"b{(l['barcode'] or l['product_name'] or '?').lower()}"
        g = groups.setdefault(key, {
            "product_id": l["product_id"], "name": l["matched_name"] or l["product_name"] or l["barcode"],
            "ty_name": l["product_name"], "barcode": l["barcode"], "quantity": 0, "orders": [],
            "thumbnail": None, "stock": None, "print_type": None,
        })
        if l["product_id"] and l["product_id"] in prods:
            p = prods[l["product_id"]]
            g.update(thumbnail=p["thumbnail"], stock=p["stock"], print_type=p["print_type"], name=p["name"])
        g["quantity"] += l["quantity"]
        g["orders"].append({"order_number": l["order_number"], "quantity": l["quantity"], "order_date": l["order_date"],
                            "known_state": l["known_state"], "known_ded": l.get("known_ded"), "deadline": l["deadline"], "channel": l.get("channel", "ty"), "back": bool(l.get("back"))})
    items = sorted(groups.values(), key=lambda g: (-g["quantity"], g["name"] or ""))
    for g in items:
        g["order_count"] = len({o["order_number"] for o in g["orders"]})
        # Takipte düşülmüş Yeni siparişler stoktan zaten çıkmış durumda; raftaki fiziksel adet = stok + bunlar
        # stoktan düşülmüş ama henüz kargoya verilmemiş adet rafta sayılır; stok yetmezken düşülen kısım (gerçekte olmayan) sayılmaz
        deducted = sum((o["quantity"] if o.get("known_ded") is None else o["known_ded"]) for o in g["orders"] if o["known_state"] == "deducted")
        g["on_shelf"] = (g["stock"] + deducted) if g["stock"] is not None else None
        g["shortage"] = max(0, g["quantity"] - g["on_shelf"]) if g["on_shelf"] is not None else None
    # Bugün paketlenenler: Trendyol'da bugün Hazırlanıyor'a geçen tüm satırlar (düşülmeyenler ayrıca işaretli)
    lt = time.localtime()
    day0 = int(time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday, 0, 0, 0, 0, 0, -1)))
    with _lock:
        packed = [dict(r) for r in _db().execute(
            """SELECT t.product_id, COALESCE(p.name || COALESCE(' — ' || NULLIF(p.variant_label,''), ''), t.product_name) name, p.thumbnail, SUM(t.quantity) quantity,
                      COUNT(DISTINCT t.order_number) order_count, MAX(t.packed_at) last_at,
                      SUM(CASE WHEN t.state='deducted' THEN t.quantity ELSE 0 END) deducted,
                      MAX(CASE WHEN t.state='unmatched' OR t.product_id IS NULL THEN 1 ELSE 0 END) unmatched,
                      MAX(t.barcode) barcode
               FROM ty_lines t LEFT JOIN products p ON p.id=t.product_id
               WHERE t.packed_at>=? AND t.state NOT IN ('cancelled','restocked')
               GROUP BY COALESCE(t.product_id, 'b:' || lower(COALESCE(t.barcode, t.product_name)))
               ORDER BY last_at DESC""", (day0,))]
        po = _db().execute("""SELECT COUNT(DISTINCT order_number) o, COALESCE(SUM(quantity),0) q FROM ty_lines
                              WHERE packed_at>=? AND state NOT IN ('cancelled','restocked')""", (day0,)).fetchone()
        enabled, since = _get("ty_enabled", "0") == "1", _since()
    return {"items": items, "packed_today": packed, "packed_orders_today": po["o"], "packed_units_today": po["q"],
            "tracking_enabled": enabled, "since": since, "order_count": len({l["order_number"] for l in lines}),
            "unit_count": sum(l["quantity"] for l in lines), "fetched_at": _now()}


def import_open_orders(deduct_keys):
    """Seçilen açık satırları stoktan düşer. Seçilmeyen eşleşmiş satırlar 'yoksayıldı' olarak işaretlenir;
    eşleşmeyenler, ürün seçilebilsin diye eşleşmeyenler listesine eklenir."""
    deduct_keys = set(deduct_keys or [])
    lines = _open_lines()
    stats = {"deducted": 0, "lines": 0, "unmatched": 0, "ignored": 0}
    with _lock:
        try:
            t = _now()
            for l in lines:
                if l["known_state"] and l["known_state"] != "ignored":
                    continue  # daha önce işlenmiş, iki kez düşme
                if l["known_state"] == "ignored" and l["line_key"] not in deduct_keys:
                    continue
                if l["product_id"] and l["line_key"] in deduct_keys:
                    state = "deducted"
                    _change_stock(l["product_id"], -l["quantity"], "trendyol", ref=l["order_number"],
                                  note=(l["product_name"] or "") + " (açık sipariş aktarımı)")
                    stats["deducted"] += l["quantity"]
                    stats["lines"] += 1
                elif not l["product_id"] and l["line_key"] in deduct_keys:
                    state = "unmatched"
                    stats["unmatched"] += 1
                else:
                    state = "ignored"
                    stats["ignored"] += 1
                _db().execute(
                    """INSERT OR REPLACE INTO ty_lines(line_key,order_number,package_id,order_date,barcode,merchant_sku,product_name,
                       quantity,ty_status,state,product_id,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (l["line_key"], l["order_number"], l["package_id"], l["order_date"], l["barcode"],
                     l["merchant_sku"], l["product_name"], l["quantity"], l["ty_status"], state,
                     l["product_id"] if state == "deducted" else None, t))
            _db().commit()
        except Exception:
            _db().rollback()
            raise
    return stats


def manual_match(key, product_id, save_barcode):
    row = _db().execute("SELECT * FROM ty_lines WHERE line_key=?", (key,)).fetchone()
    if not row:
        raise TrendyolError("Satır bulunamadı")
    if row["state"] not in ("unmatched", "ignored"):
        raise TrendyolError("Bu satır zaten işlenmiş")
    p = _db().execute("SELECT id, barcodes FROM products WHERE id=?", (product_id,)).fetchone()
    if not p:
        raise TrendyolError("Ürün seçin")
    code = (row["barcode"] or "").strip()
    if save_barcode and code and code.lower() not in PLACEHOLDER_CODES and code.lower() not in _split(p["barcodes"]):
        new = ", ".join([c.strip() for c in (p["barcodes"] or "").split(",") if c.strip()] + [code])
        _db().execute("UPDATE products SET barcodes=? WHERE id=?", (new, product_id))
    stats = {"deducted": 0, "restocked": 0}
    _advance(row, row["ty_status"] or "", product_id, _get("ty_restock_cancel", "1") == "1", stats, _since())
    if save_barcode and code:
        rematch_code(code)
    return {"ok": True, **stats}


# ---------------------------------------------------------------- background loop

def _loop():
    while True:
        time.sleep(30)
        try:
            with _lock:
                enabled = _get("ty_enabled", "0") == "1"
                interval = int(_get("ty_interval_min", "5")) * 60
                last = int(_get("ty_last_sync", "0") or 0)
            if enabled and time.time() - last >= interval:
                sync()
            with _lock:
                plast = int(_get("ty_products_sync", "0") or 0)
            if enabled and time.time() - plast >= PRODUCT_SYNC_EVERY:
                sync_products()
            with _lock:
                blast = int(_get("ty_buybox_sync", "0") or 0)
            if enabled and time.time() - blast >= BUYBOX_EVERY:
                check_buybox()
        except Exception as e:  # noqa
            print("Trendyol senkronizasyon hatası:", e)


def start_poller():
    threading.Thread(target=_loop, daemon=True, name="trendyol-poller").start()


# ---------------------------------------------------------------- sipariş listesi, fiyat geçmişi, Hazırlanıyor'a çekme

def backfill_details(max_days=90, where="unit_price IS NULL"):
    """Bu sürümden önce kaydedilmiş satırların fiyat/müşteri bilgilerini Trendyol'dan doldurur.
    Sadece mevcut satırları günceller; stoğa dokunmaz."""
    where = f"({where}) AND COALESCE(channel,'ty')='ty'"   # Hepsiburada satırları Trendyol'dan doldurulmaz
    with _lock:
        r = _db().execute(f"SELECT MIN(NULLIF(order_date, 0)) m, COUNT(*) n FROM ty_lines WHERE {where}").fetchone()
    if not r["n"]:
        return 0
    now_ms = int(time.time() * 1000)
    floor = now_ms - max_days * 24 * 3600 * 1000
    oldest = max(int(r["m"]) - 24 * 3600 * 1000, floor) if r["m"] else floor
    end, filled = now_ms, 0
    while end > oldest:
        start = max(oldest, end - MAX_WINDOW_MS)
        packages = fetch_packages(start, end, SYNC_STATUSES)
        with _lock:
            for pkg in packages:
                info = pkg_info(pkg)
                for line, key in package_lines(pkg):
                    if _db().execute(f"SELECT 1 FROM ty_lines WHERE line_key=? AND {where}", (key,)).fetchone():
                        _store_details(pkg, line, key, info)
                        filled += 1
            _db().commit()
        end = start
    return filled


ORDER_TABS = {
    "new": {"Created", "Awaiting"},
    "picking": {"Picking", "Invoiced"},
    "shipped": {"Shipped", "AtCollectionPoint"},
    "delivered": {"Delivered"},
    "cancelled": {"Cancelled", "UnSupplied", "Returned", "UnDelivered"},
}
ACTIVE_TABS = ("new", "picking")


def _tab_of(status):
    return next((t for t, sts in ORDER_TABS.items() if status in sts), "picking" if status else "new")


def orders(month=None, start=None, end=None):
    """Kayıtlı Trendyol satırlarını paketlere toplar. Yeni ve Hazırlanıyor her zaman tamamı;
    diğer sekmeler seçilen aralığın (start–end ms; yoksa ayın) siparişleri (sipariş tarihine göre)."""
    if month and re.fullmatch(r"\d{4}-\d{2}", month):
        y, m = map(int, month.split("-"))
    else:
        t = time.localtime()
        y, m = t.tm_year, t.tm_mon
    a = int(time.mktime((y, m, 1, 0, 0, 0, 0, 0, -1))) * 1000
    ny, nm = (y + 1, 1) if m == 12 else (y, m + 1)
    b = int(time.mktime((ny, nm, 1, 0, 0, 0, 0, 0, -1))) * 1000
    if start and end and int(end) > int(start):
        a, b = int(start), int(end)
    with _lock:
        rows = [dict(r) for r in _db().execute(
            """SELECT t.*, p.thumbnail, p.ty_commission usual_commission, p.name || COALESCE(' — ' || NULLIF(p.variant_label,''), '') matched_name
               FROM ty_lines t LEFT JOIN products p ON p.id=t.product_id
               ORDER BY t.order_date DESC""")]
    pk = {}
    for r in rows:
        k = r["package_id"] or r["order_number"] or r["line_key"]
        g = pk.setdefault(k, {"package_id": r["package_id"], "order_number": r["order_number"], "order_date": r["order_date"], "channel": r.get("channel") or "ty",
                              "customer": r["customer"], "city": r["city"], "district": r["district"], "pkg_total": r["pkg_total"], "deadline": r["deadline"],
                              "packed_at": r["packed_at"], "cargo_no": r["cargo_no"], "cargo_provider": r["cargo_provider"],
                              "cargo_link": r["cargo_link"], "label_at": r["label_at"], "shipped_at": r.get("shipped_at"), "hb_pkg": r.get("hb_pkg"), "micro": r.get("micro"),
                              "statuses": [], "lines": [], "discounts": None})
        if r.get("discounts") and not g["discounts"]:
            try:
                g["discounts"] = json.loads(r["discounts"])
            except ValueError:
                pass
        for f in ("customer", "city", "district", "pkg_total", "deadline", "packed_at", "cargo_no", "cargo_provider", "cargo_link", "label_at", "shipped_at", "hb_pkg", "micro"):
            g[f] = g[f] or r.get(f)
        g["statuses"].append(r["ty_status"] or "")
        g["lines"].append({"line_key": r["line_key"], "product_id": r["product_id"], "name": r["matched_name"] or r["product_name"] or r["barcode"],
                           "ty_name": r["product_name"], "barcode": r["barcode"], "thumbnail": r["thumbnail"], "quantity": r["quantity"],
                           "unit_price": r["unit_price"], "state": r["state"], "status": r["ty_status"], "line_id": r["line_id"],
                           "ded": r["ded_qty"] if r["state"] == "deducted" else None,
                           "commission": r["commission"], "usual_commission": r["usual_commission"]})
    out, counts = [], {t: 0 for t in ORDER_TABS}
    hist = customer_history()
    try:
        ctags = customer_tags()
    except Exception as e:  # noqa
        print("Müşteri etiketleri hesaplanamadı:", e)
        ctags = {}
    hb_write = _get("hb_write", "0") == "1"
    with _lock:
        notes = {r["order_number"]: (r["note"], r["updated_at"]) for r in _db().execute("SELECT * FROM ty_notes")}
        backs = {r["package_id"]: (r["at"], r["auto"]) for r in _db().execute("SELECT * FROM ty_back")}
    stale = []
    for g in pk.values():
        g["note"], g["note_at"] = notes.get(g["order_number"], (None, None))
        g["repeat"] = hist.get(g["order_number"])
        g["ctags"] = ctags.get(g["order_number"])
        live = [st for st in g["statuses"] if st not in CANCEL_STATES]
        g["status"] = live[0] if live else (g["statuses"][0] if g["statuses"] else "")
        g["tab"] = _tab_of(g["status"])
        g["back_at"], g["auto_acc"] = None, None
        bk = backs.get(str(g["package_id"]))
        if bk:
            if bk[1] and g["tab"] == "new":   # Trendyol'da kendiliğinden İşleme alındı, burada Yeni
                g["auto_acc"] = bk[0]
            elif g["tab"] == "picking" and not bk[1]:   # yanlışlıkla çekildi, burada Yeni'ye geri alındı
                g["tab"], g["back_at"] = "new", bk[0]
            elif g["tab"] not in ("new", "picking"):
                stale.append(str(g["package_id"]))
        # Trendyol Plus / indirimli komisyon: indirim etiketinde "Plus" geçiyor ya da satırın komisyonu ürünün olağan komisyonundan düşük
        names = " ".join(d.get("n", "") for d in (g["discounts"] or [])).lower()
        g["plus"] = "plus" in names
        cuts = [(l["commission"], l["usual_commission"]) for l in g["lines"] if (l["commission"] or 0) > 0 and l["usual_commission"] and l["commission"] < l["usual_commission"] - 0.4]
        g["comm_cut"] = {"rate": min(c[0] for c in cuts), "usual": max(c[1] for c in cuts)} if cuts else None
        del g["statuses"]
        if g["tab"] not in ACTIVE_TABS and not (a <= (g["order_date"] or 0) < b):
            continue
        counts[g["tab"]] += 1
        hb = g["channel"] == "hb"
        if g["back_at"] or g["auto_acc"]:   # geri alınmış / Trendyol'da zaten İşleme alınmış: "hazırla" yalnız burada işaretler
            g["can_pick"], g["can_unpack"] = True, False
            g["can_label"] = bool(g.get("hb_pkg")) if hb else True
        elif hb:   # Hepsiburada: "Paketlemeyi Hepsiburada'ya gönder" açıksa uygulamadan paketlenir, etiket Hepsiburada'dan
            ok_ids = all(l["line_id"] and not str(l["line_id"]).startswith(f"hb:{g['order_number']}-")
                         for l in g["lines"] if l["status"] not in CANCEL_STATES)
            g["can_pick"] = hb_write and g["tab"] == "new" and ok_ids
            g["can_label"] = g["tab"] in ("picking", "shipped") and bool(g.get("hb_pkg"))
            g["can_unpack"] = hb_write and g["tab"] == "picking" and bool(g.get("hb_pkg"))
        else:
            g["can_pick"] = g["tab"] == "new" and all(l["line_id"] for l in g["lines"] if l["status"] not in CANCEL_STATES)
            g["can_label"] = g["tab"] in ("picking", "shipped") or g["tab"] == "new" and bool(g.get("cargo_no"))
        out.append(g)
    tr = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]
    cur = time.localtime()
    if stale:   # pazaryerinde Hazırlanıyor'dan çıkmış (kargoya verildi / iptal): geri alma işareti artık gereksiz
        with _lock:
            _db().executemany("DELETE FROM ty_back WHERE package_id=?", [(x,) for x in stale])
            _db().commit()
    return {"packages": out, "counts": counts, "month": f"{y:04d}-{m:02d}", "label": f"{tr[m - 1]} {y}",
            "is_current": (y, m) == (cur.tm_year, cur.tm_mon), "last_sync": int(_get("ty_last_sync", "0") or 0),
            "tracking_enabled": _get("ty_enabled", "0") == "1", "hb_write": hb_write}


# ---------------------------------------------------------------- kargo etiketi (ortak etiket, ZPL)
# Trendyol "ortak etiket" yalnızca Trendyol Express (TEX) ve Aras Kargo (Trendyol öder) için, yalnızca ZPL verir.
# Paket Hazırlanıyor (Picking) ya da Faturalandı olduktan sonra istenir: önce createCommonLabel, sonra getCommonLabel.

def label_supported(provider):
    p = (provider or "").lower()
    return "trendyol express" in p or p.startswith("tex") or "aras" in p


def package_cargo(package_id):
    """Paketin kayıtlı kargo bilgisi; takip numarası yoksa Trendyol'dan paketi tazeleyip yeniden okur."""
    with _lock:
        r = _db().execute("""SELECT MAX(order_number) o, MAX(cargo_no) n, MAX(cargo_provider) p, MAX(order_date) d
                             FROM ty_lines WHERE package_id=?""", (str(package_id),)).fetchone()
    if not r or not r["o"]:
        raise TrendyolError("Paket bulunamadı")
    if r["n"] and r["p"]:
        return {"order_number": r["o"], "cargo_no": r["n"], "cargo_provider": r["p"]}
    d = int(r["d"] or _now() * 1000)
    data = _request("/integration/order/sellers/{sid}/orders",
                    {"orderNumber": r["o"], "startDate": to_ty(d - 14 * 86400000), "endDate": to_ty(_now() * 1000 + 86400000), "size": 50})
    with _lock:
        for pkg in data.get("content") or []:
            if str(pkg.get("id")) != str(package_id):
                continue
            info = pkg_info(pkg)
            for line, key in package_lines(pkg):
                _store_details(pkg, line, key, info)
        _db().commit()
        r = _db().execute("SELECT MAX(order_number) o, MAX(cargo_no) n, MAX(cargo_provider) p FROM ty_lines WHERE package_id=?",
                          (str(package_id),)).fetchone()
    if not r["n"]:
        raise TrendyolError("Bu pakette henüz kargo takip numarası yok")
    return {"order_number": r["o"], "cargo_no": r["n"], "cargo_provider": r["p"]}


def _addr_text(a):
    """Sokak/bina kısmı: address1 + address2; yoksa fullAddress."""
    parts = [str(a.get(k) or "").strip() for k in ("address1", "address2")]
    t = " ".join(x for x in parts if x)
    return t or str(a.get("fullAddress") or "").strip()


def label_data(package_ids):
    """Kendi etiketimiz için paket bilgileri. Adres saklanmaz; her seferinde Trendyol'dan taze okunur.
    {labels: [...], errors: [{package_id, error}]}"""
    want = [str(x) for x in package_ids]
    with _lock:
        rows = {r["package_id"]: dict(r) for r in _db().execute(
            f"""SELECT package_id, MAX(order_number) order_number, MIN(order_date) order_date FROM ty_lines
                WHERE package_id IN ({','.join('?' * len(want))}) GROUP BY package_id""", want)}
    labels, errors, cache = [], [], {}
    for pid in want:
        r = rows.get(pid)
        if not r or not r["order_number"]:
            errors.append({"package_id": pid, "error": "Paket bulunamadı"})
            continue
        on = r["order_number"]
        if on not in cache:
            d = int(r["order_date"] or _now() * 1000)
            try:
                data = _request("/integration/order/sellers/{sid}/orders",
                                {"orderNumber": on, "startDate": to_ty(d - 14 * 86400000), "endDate": to_ty(_now() * 1000 + 86400000), "size": 50})
            except TrendyolError as e:
                errors.append({"package_id": pid, "order_number": on, "error": str(e)})
                continue
            cache[on] = data.get("content") or []
        pkg = next((x for x in cache[on] if str(x.get("id")) == pid), None)
        if not pkg:
            errors.append({"package_id": pid, "order_number": on, "error": "Paket Trendyol'da bulunamadı"})
            continue
        with _lock:
            info = pkg_info(pkg)
            for line, key in package_lines(pkg):
                _store_details(pkg, line, key, info)
            _db().commit()
        cno = pkg.get("cargoTrackingNumber")
        if cno in (None, "", 0):
            errors.append({"package_id": pid, "order_number": on, "error": "Bu pakette henüz kargo takip numarası yok"})
            continue
        a = pkg.get("shipmentAddress") or {}
        name = (a.get("fullName") or " ".join(x for x in (a.get("firstName"), a.get("lastName")) if x)
                or " ".join(x for x in (pkg.get("customerFirstName"), pkg.get("customerLastName")) if x) or "").strip()
        labels.append({
            "package_id": pid, "order_number": str(pkg.get("orderNumber") or on), "tracking": str(cno),
            "provider": pkg.get("cargoProviderName") or "", "name": name, "company": (a.get("company") or "").strip(),
            "address": _addr_text(a), "neighborhood": (a.get("neighborhood") or "").strip(),
            "district": (a.get("district") or a.get("countyName") or "").strip(), "city": (a.get("city") or "").strip(),
            "boxes": int(pkg.get("boxQuantity") or 1), "deci": pkg.get("cargoDeci") or pkg.get("deci"),
        })
    return {"labels": labels, "errors": errors}


# ---------------------------------------------------------------- Trendyol'a yazma (fiyat, kargo firması)
# Hepsi Ayarlar'daki "Trendyol'a değişiklik gönder" anahtarına bağlı; kapalıyken hiçbir şey gönderilmez.

CARGO_CODES = [("TEXMP", "Trendyol Express"), ("ARASMP", "Aras Kargo"), ("YKMP", "Yurtiçi Kargo"), ("SURATMP", "Sürat Kargo"),
               ("PTTMP", "PTT Kargo"), ("HOROZMP", "Horoz Lojistik"), ("DHLECOMMP", "DHL eCommerce"), ("CEVAMP", "CEVA Lojistik"),
               ("KOLAYGELSINMP", "Kolay Gelsin")]


def write_enabled():
    with _lock:
        return _get("ty_write", "0") == "1"


def _need_write():
    if not write_enabled():
        raise TrendyolError("Trendyol'a değişiklik gönderme kapalı. Açmak için: Satış → Trendyol ayarları → \"Trendyol'a değişiklik gönder\".")


def price_info(barcode):
    with _lock:
        r = _db().execute("SELECT barcode, title, sale_price, list_price, updated_at FROM ty_products WHERE barcode=?", (barcode,)).fetchone()
    return dict(r) if r else None


def update_price(barcode, sale, lst=None):
    """Yalnızca fiyat gönderilir (stok gönderilmez). Sonuç toplu işlem kimliğiyle sorgulanır."""
    _need_write()
    sale = round(float(sale), 2)
    if sale <= 0:
        raise TrendyolError("Satış fiyatı 0'dan büyük olmalı")
    cur = price_info(barcode)
    if not cur:
        raise TrendyolError("Bu barkod Trendyol ürün listesinde yok; önce Satış sayfasından ürünleri eşitleyin")
    lst = round(float(lst), 2) if lst not in (None, "") else max(sale, float(cur["list_price"] or 0))
    if lst < sale:
        raise TrendyolError("Liste fiyatı satış fiyatından düşük olamaz")
    data = _request("/integration/inventory/sellers/{sid}/products/price-and-inventory", None, method="POST",
                    body={"items": [{"barcode": barcode, "salePrice": sale, "listPrice": lst}]})
    bid = data.get("batchRequestId")
    res = {"batch": bid, "status": "PENDING", "old": {"sale": cur["sale_price"], "list": cur["list_price"]}, "new": {"sale": sale, "list": lst}}
    for _ in range(6):   # sonuç genelde birkaç saniyede gelir
        time.sleep(2)
        try:
            st = batch_status(bid)
        except TrendyolError:
            continue
        if st["status"] in ("SUCCESS", "FAILED"):
            res.update(st)
            break
    if res["status"] == "SUCCESS":
        with _lock:
            _db().execute("UPDATE ty_products SET sale_price=?, list_price=? WHERE barcode=?", (sale, lst, barcode))
            _db().commit()
    return res


def batch_status(bid):
    d = _request(f"/integration/product/sellers/{{sid}}/products/batch-requests/{bid}", None)
    items = d.get("items") or []
    if not items:
        return {"status": "PENDING", "reasons": []}
    it = items[0]
    st = (it.get("status") or "").upper()
    reasons = [str(x) for x in (it.get("failureReasons") or [])]
    return {"status": "SUCCESS" if st == "SUCCESS" else "FAILED" if st in ("FAILED", "FAILURE", "ERROR") else "PENDING", "reasons": reasons}


def change_cargo(package_id, code):
    _need_write()
    codes = dict(CARGO_CODES)
    if code not in codes:
        raise TrendyolError("Geçersiz kargo firması")
    with _lock:
        r = _db().execute("SELECT MAX(ty_status) st, MAX(cargo_provider) p FROM ty_lines WHERE package_id=?", (str(package_id),)).fetchone()
    if not r or not r["st"]:
        raise TrendyolError("Paket bulunamadı")
    if r["st"] not in ("Created", "Picking", "Invoiced"):
        raise TrendyolError("Kargoya verilmiş siparişin kargo firması değiştirilemez")
    _request(f"/integration/order/sellers/{{sid}}/shipment-packages/{package_id}/cargo-providers", None, method="PUT",
             body={"cargoProvider": code})
    with _lock:   # takip no / firma tazelensin diye boşalt; package_cargo Trendyol'dan yeniden okur
        _db().execute("UPDATE ty_lines SET cargo_no=NULL, cargo_provider=NULL, cargo_link=NULL WHERE package_id=?", (str(package_id),))
        _db().commit()
    time.sleep(1.5)
    try:
        info = package_cargo(package_id)
    except TrendyolError:
        info = None
    return {"ok": True, "old": r["p"], "new": codes[code], "cargo": info}


# ---------------------------------------------------------------- Trendyol'daki ürünü düzenleme (onaylı ürün v2)

def _sf(fn):
    """storeFrontCode isteyen servisler: önce kayıtlı/başlıksız, gerekirse TR ile dener."""
    with _lock:
        sf = _get("ty_storefront")
    try:
        return fn({"storeFrontCode": sf} if sf else None)
    except TrendyolError as e:
        if "storefront" in str(e).lower() and not sf:
            with _lock:
                _set("ty_storefront", "TR")
                _db().commit()
            return fn({"storeFrontCode": "TR"})
        raise


_cat_cache = {}


def category_attrs(cat_id):
    cat_id = int(cat_id)
    c = _cat_cache.get(cat_id)
    if c and time.time() - c[0] < 12 * 3600:
        return c[1]
    data = None
    for path in (f"/integration/product/product-categories/{cat_id}/attributes", f"/integration/product/categories/{cat_id}/attributes"):
        try:
            data = _sf(lambda h: _request(path, None, extra_headers=h))
            break
        except TrendyolError as e:
            if "(404)" not in str(e):
                raise
    out = []
    for ca in (data or {}).get("categoryAttributes") or []:
        a = ca.get("attribute") or {}
        out.append({"id": a.get("id"), "name": a.get("name"), "required": bool(ca.get("required")), "allow_custom": bool(ca.get("allowCustom")),
                    "multi": bool(ca.get("allowMultipleAttributeValues")), "varianter": bool(ca.get("varianter")), "slicer": bool(ca.get("slicer")),
                    "values": [{"id": v.get("id"), "name": v.get("name")} for v in ca.get("attributeValues") or []]})
    _cat_cache[cat_id] = (time.time(), out)
    return out


def product_detail(barcode):
    data = _sf(lambda h: _request("/integration/product/sellers/{sid}/products/approved", {"barcode": barcode, "size": 1}, extra_headers=h))
    items = data.get("content") or []
    if not items:
        raise TrendyolError("Bu barkod Trendyol'daki onaylı ürünlerde bulunamadı")
    it = items[0]
    var = next((v for v in it.get("variants") or [] if v.get("barcode") == barcode), (it.get("variants") or [{}])[0])
    cat = it.get("category") or {}
    attrs = []
    try:
        attrs = category_attrs(cat.get("id")) if cat.get("id") else []
    except TrendyolError:
        attrs = []
    return {
        "content_id": it.get("contentId"), "main_id": it.get("productMainId"), "title": it.get("title") or "",
        "description": it.get("description") or "", "images": [i.get("url") for i in it.get("images") or [] if i.get("url")],
        "attributes": [{"id": a.get("attributeId"), "name": a.get("attributeName"), "value_id": a.get("attributeValueId"),
                        "value": a.get("attributeValue")} for a in it.get("attributes") or []],
        "category": {"id": cat.get("id"), "name": cat.get("name")}, "brand": it.get("brand") or {},
        "variant": {"barcode": var.get("barcode"), "stock_code": var.get("stockCode") or "", "vat": var.get("vatRate"),
                    "delivery": ((var.get("deliveryOption") or {}).get("deliveryDuration")), "url": var.get("productUrl"),
                    "variants": len(it.get("variants") or [])},
        "cat_attrs": attrs, "write": write_enabled(),
    }


def _int(v):
    try:
        return int(v) if v not in (None, "") else None
    except (TypeError, ValueError):
        return None


# ---------------------------------------------------------------- termin (sevkiyat süresi) toplu güncelleme
on_delivery_change = None   # server.py: Trendyol'da panel dışında değişen terminler için bildirim
EXPECT_KEEP = 2 * 86400


def _expect_delivery(pairs):
    """Panelin gönderdiği terminler: sonraki eşitlemede 'dışarıda değişti' sayılmasın."""
    t = _now()
    with _lock:
        try:
            ex = json.loads(_get("ty_delivery_sent", "{}") or "{}")
        except ValueError:
            ex = {}
        ex = {b: v for b, v in ex.items() if t - int(v[1]) < EXPECT_KEEP}
        for b, d in pairs:
            ex[str(b)] = [int(d), t]
        _set("ty_delivery_sent", json.dumps(ex))
        _db().commit()


def _delivery_changes(old, items):
    """old: {barcode: gün}. Panelin göndermediği termin değişiklikleri: [{barcode, title, old, new}]."""
    try:
        ex = json.loads(_get("ty_delivery_sent", "{}") or "{}")
    except ValueError:
        ex = {}
    out = []
    for x in items:
        b, n = x["barcode"], x.get("delivery")
        o = old.get(b)
        if o is None or n is None or int(o) == int(n):
            continue
        e = ex.get(b)
        if e and int(e[0]) == int(n) and _now() - int(e[1]) < EXPECT_KEEP:
            continue
        out.append({"barcode": b, "title": x.get("title") or b, "old": int(o), "new": int(n)})
    return out


def set_delivery_bulk(pairs):
    """pairs: [(barcode, gün)]. 1000'erlik parçalar halinde gönderilir; her parçanın sonucu beklenir.
    {sent, ok: [barcode], failed: [{barcode, reason}], pending}"""
    _need_write()
    _expect_delivery(pairs)
    ok, failed, pending = [], [], 0
    for k in range(0, len(pairs), 1000):
        part = pairs[k:k + 1000]
        body = {"items": [{"barcode": b, "deliveryOptions": {"deliveryDuration": int(d)}} for b, d in part]}
        d = _sf(lambda h: _request("/integration/product/sellers/{sid}/products/delivery-info-bulk-update", None, method="POST",
                                   body=body, extra_headers=h))
        res = _batch_all(d.get("batchRequestId"), len(part))
        for b, dd in part:
            st = res["items"].get(str(b))
            if st and st[0] == "FAILED":
                failed.append({"barcode": b, "reason": st[1] or "Trendyol reddetti"})
            elif st and st[0] == "SUCCESS":
                ok.append(b)
            else:
                pending += 1   # Trendyol bu barkod için sonuç bildirmedi: başarılı sayılmaz, ürün tazelemesinde gerçeği okunur
        with _lock:
            for b, dd in part:
                if b in ok:
                    _db().execute("UPDATE ty_products SET delivery=? WHERE barcode=?", (int(dd), b))
            _db().commit()
    if pending:   # sonucu belirsiz olanlar: biraz sonra ürünler tazelenip Trendyol'daki gerçek termin okunur
        threading.Timer(90, _resync_quiet).start()
    return {"sent": len(pairs), "ok": ok, "failed": failed, "pending": pending}


def _resync_quiet():
    try:
        sync_products()
    except Exception as e:  # noqa
        print("Termin sonrası ürün tazeleme hatası:", e)


def _batch_all(bid, n, tries=15):
    """Toplu isteğin bütün kalemlerinin sonucu. {done: bool, items: {barcode: (SUCCESS|FAILED, neden)}}"""
    out = {"done": False, "items": {}}
    for _ in range(tries):
        time.sleep(2)
        try:
            d = _request(f"/integration/product/sellers/{{sid}}/products/batch-requests/{bid}", None)
        except TrendyolError:
            continue
        for it in d.get("items") or []:
            b = str(((it.get("requestItem") or {}).get("barcode")) or it.get("barcode") or "")
            st = str(it.get("status") or "").upper()
            if b and st in ("SUCCESS", "FAILED", "FAILURE", "ERROR"):
                out["items"][b] = ("SUCCESS" if st == "SUCCESS" else "FAILED", "; ".join(map(str, it.get("failureReasons") or [])))
        if str(d.get("status") or "").upper() == "COMPLETED" or len(out["items"]) >= n:
            out["done"] = True
            break
    return out


def _batch_wait(bid, tries=6):
    res = {"batch": bid, "status": "PENDING", "reasons": []}
    for _ in range(tries):
        time.sleep(2)
        try:
            st = batch_status(bid)
        except TrendyolError:
            continue
        if st["status"] in ("SUCCESS", "FAILED"):
            res.update(st)
            break
    return res


def update_content(barcode, ch):
    """ch: {title?, description?, images?: [url], attributes?: [{id, value_id?, custom?}], stock_code?, delivery?}
    Yalnızca değişen alanlar gönderilir; alan hiç yazılmazsa Trendyol'da olduğu gibi kalır."""
    _need_write()
    cur = product_detail(barcode)
    out = {}
    item = {"contentId": cur["content_id"]}
    if "title" in ch:
        t = (ch["title"] or "").strip()
        if not 5 <= len(t) <= 100:
            raise TrendyolError("Başlık 5–100 karakter olmalı")
        item["title"] = t
    if "description" in ch:
        d = (ch["description"] or "").strip()
        if not d:
            raise TrendyolError("Açıklama boş olamaz")
        item["description"] = d[:30000]
    if "images" in ch:
        imgs = [u for u in ch["images"] if isinstance(u, str) and u.startswith("https://")][:8]
        if not imgs:
            raise TrendyolError("En az bir görsel olmalı (https bağlantısı)")
        item["images"] = [{"url": u} for u in imgs]
    if "attributes" in ch:
        attrs = []
        for a in ch["attributes"]:
            if a.get("value_id"):
                attrs.append({"attributeId": int(a["id"]), "attributeValueId": int(a["value_id"])})
            elif (a.get("custom") or "").strip():
                attrs.append({"attributeId": int(a["id"]), "customAttributeValue": a["custom"].strip()[:100]})
        item["attributes"] = attrs
    if len(item) > 1:
        d = _sf(lambda h: _request("/integration/product/sellers/{sid}/products/content-bulk-update", None, method="POST",
                                   body={"items": [item]}, extra_headers=h))
        out["content"] = _batch_wait(d.get("batchRequestId"))
    if "stock_code" in ch:
        sc = (ch["stock_code"] or "").strip()
        if not sc:
            raise TrendyolError("Stok kodu boş olamaz")
        d = _sf(lambda h: _request("/integration/product/sellers/{sid}/products/variant-bulk-update", None, method="POST",
                                   body={"items": [{"barcode": barcode, "stockCode": sc}]}, extra_headers=h))
        out["variant"] = _batch_wait(d.get("batchRequestId"))
    if "delivery" in ch:
        _expect_delivery([(barcode, ch["delivery"])])
        d = _sf(lambda h: _request("/integration/product/sellers/{sid}/products/delivery-info-bulk-update", None, method="POST",
                                   body={"items": [{"barcode": barcode, "deliveryOptions": {"deliveryDuration": int(ch["delivery"])}}]},
                                   extra_headers=h))
        out["delivery"] = _batch_wait(d.get("batchRequestId"))
    if not out:
        raise TrendyolError("Değişiklik yok")
    if "title" in ch and out.get("content", {}).get("status") == "SUCCESS":
        with _lock:
            _db().execute("UPDATE ty_products SET title=? WHERE content_id=?", (item["title"], str(cur["content_id"])))
            _db().commit()
    return out


def image_gallery():
    """Bizim Trendyol ürünlerimizin görselleri (yeni ürün / düzenleme için seçilebilir, hepsi https)."""
    with _lock:
        rows = _db().execute("SELECT title, images FROM ty_products WHERE images IS NOT NULL AND images<>'[]' GROUP BY content_id ORDER BY title").fetchall()
    out = []
    for r in rows:
        try:
            imgs = json.loads(r["images"] or "[]")
        except ValueError:
            imgs = []
        if imgs:
            out.append({"title": r["title"], "images": [u for u in imgs if str(u).startswith("https://")]})
    return out


def _zpl_parts(x):
    """Yanıtın içinden ZPL etiketlerini toplar (düz metin ya da JSON içinde, her koli için bir tane)."""
    out = []
    if isinstance(x, str):
        t = x.strip()
        if "^XA" in t:
            if t.startswith("{") or t.startswith("["):
                try:
                    return _zpl_parts(json.loads(t))
                except ValueError:
                    pass
            out.append(t)
    elif isinstance(x, dict):
        for v in x.values():
            out += _zpl_parts(v)
    elif isinstance(x, list):
        for v in x:
            out += _zpl_parts(v)
    return out


def common_label(cargo_no, boxes=1):
    """Ortak etiketin ZPL'lerini döndürür (gerekirse önce oluşturur)."""
    path = f"/integration/sellers/{{sid}}/common-label/{urllib.parse.quote(str(cargo_no))}"

    def get():
        try:
            return _zpl_parts(_request(path, None, raw=True))
        except TrendyolError:
            return []
    z = get()
    if z:
        return z
    try:
        _request(path, None, method="POST", body={"format": "ZPL", "boxQuantity": max(1, int(boxes or 1))}, raw=True)
    except TrendyolError as e:
        z = get()
        if z:
            return z
        raise TrendyolError(f"Etiket istenemedi: {e}")
    for wait in (1, 1.5, 2, 3, 4):
        time.sleep(wait)
        z = get()
        if z:
            return z
    raise TrendyolError("Trendyol etiketi henüz hazırlamadı; biraz sonra tekrar deneyin")


def mark_label(package_id):
    with _lock:
        _db().execute("UPDATE ty_lines SET label_at=? WHERE package_id=?", (_now(), str(package_id)))
        if deduct_mode() == "label":   # stok barkod basılınca düşüyor
            codes, stats = _code_map(), {"deducted": 0, "restocked": 0}
            restock = _get("ty_restock_cancel", "1") == "1"
            for row in _db().execute("SELECT * FROM ty_lines WHERE package_id=? AND state IN ('pending','unmatched')", (str(package_id),)).fetchall():
                eff = row["product_id"] or codes.get((row["barcode"] or "").strip().lower())
                _advance(row, row["ty_status"] or "", eff, restock, stats, _since(), row["order_number"], row["product_name"])
        _db().commit()


def _is_back(package_id):
    return bool(_db().execute("SELECT 1 FROM ty_back WHERE package_id=?", (str(package_id or ""),)).fetchone())


def _is_auto(package_id):
    return bool(package_id) and bool(_db().execute("SELECT 1 FROM ty_back WHERE package_id=? AND auto=1", (str(package_id),)).fetchone())


# ---------------------------------------------------------------- yeni siparişi Trendyol'da kendiliğinden "İşleme alındı" yapmak
# Müşteri siparişin hazırlandığını hemen görür (soru azalır). Bu uygulamada sipariş Yeni kalır, stok düşmez; siz
# "Hazırlanıyor'a çek" deyince yalnız burada Hazırlanıyor'a geçer ve stok o an düşer. Trendyol'a ikinci istek gitmez.
_auto_fail = {}


def auto_accept(limit=40):
    with _lock:
        if _get("ty_auto_accept", "1") != "1" or not _get("ty_seller_id", ""):
            return {"accepted": 0}
        cs = sorted(CANCEL_STATES)
        rows = [dict(r) for r in _db().execute(
            f"""SELECT package_id, order_number, line_id, quantity, ty_status FROM ty_lines
                WHERE COALESCE(channel,'ty')='ty' AND package_id IS NOT NULL AND package_id<>''
                  AND package_id IN (SELECT package_id FROM ty_lines WHERE ty_status='Created' AND COALESCE(channel,'ty')='ty'
                                     AND COALESCE(order_date,0) >= ?)
                  AND package_id NOT IN (SELECT package_id FROM ty_back)
                  AND COALESCE(ty_status,'') NOT IN ({','.join('?' * len(cs))})""", ((_now() - 14 * 86400) * 1000, *cs))]
    pk = {}
    for r in rows:
        pk.setdefault(r["package_id"], []).append(r)
    ok, errs = [], []
    for pid_, live in list(pk.items())[:limit]:
        if _auto_fail.get(pid_, 0) >= 3 or any(r["ty_status"] != "Created" for r in live) or any(not r["line_id"] for r in live):
            continue
        body = {"lines": [{"lineId": int(r["line_id"]) if str(r["line_id"]).isdigit() else r["line_id"], "quantity": r["quantity"]} for r in live],
                "params": {}, "status": "Picking"}
        if ok or errs:
            time.sleep(0.25)
        try:
            _request(f"/integration/order/sellers/{{sid}}/shipment-packages/{pid_}", None, method="PUT", body=body)
        except TrendyolError as e:
            _auto_fail[pid_] = _auto_fail.get(pid_, 0) + 1
            errs.append({"package_id": pid_, "order_number": live[0]["order_number"], "error": str(e)})
            continue
        with _lock:
            _db().execute("INSERT OR REPLACE INTO ty_back(package_id, at, auto) VALUES(?,?,1)", (pid_, _now()))
            _db().commit()
        ok.append(pid_)
    if errs:
        print("Trendyol kendiliğinden işleme alma:", errs[0]["error"])
    return {"accepted": len(ok), "errors": errs}


def back_to_new(package_ids):
    """Yanlışlıkla Hazırlanıyor'a çekilen siparişleri burada Yeni'ye geri alır. Trendyol / Hepsiburada'daki durum değişmez,
    stoktan düşülen adet geri eklenmez (sipariş yine hazırlanacak). Yalnız Hazırlanıyor'daki siparişler alınır."""
    _OPEN_CACHE["at"] = 0   # açık sipariş önbelleği tazelensin
    done, errors, t = [], [], _now()
    with _lock:
        for pid_ in [str(x) for x in package_ids]:
            rows = _db().execute("SELECT ty_status, order_number FROM ty_lines WHERE package_id=?", (pid_,)).fetchall()
            live = [r for r in rows if (r["ty_status"] or "") not in CANCEL_STATES]
            if not live or not any(r["ty_status"] in ORDER_TABS["picking"] for r in live):
                errors.append({"package_id": pid_, "order_number": rows[0]["order_number"] if rows else None, "error": "Sipariş Hazırlanıyor durumunda değil"})
                continue
            _db().execute("INSERT OR REPLACE INTO ty_back(package_id, at) VALUES(?,?)", (pid_, t))
            _db().execute("UPDATE ty_lines SET packed_at=NULL WHERE package_id=?", (pid_,))   # bugün paketlenenlerden çıkar
            done.append(pid_)
        _db().commit()
    return {"done": done, "errors": errors}


def back_ids(package_ids):
    with _lock:
        have = {r[0] for r in _db().execute("SELECT package_id FROM ty_back")}
    return [str(x) for x in package_ids if str(x) in have]


def back_done(package_ids):
    """Geri alınmış ya da Trendyol'da kendiliğinden İşleme alınmış sipariş hazırlandı: işaret kalkar, bugün
    paketlenenlere girer. Kendiliğinden alınmışsa stok şimdi düşer. Pazaryerine istek gitmez."""
    _OPEN_CACHE["at"] = 0   # açık sipariş önbelleği tazelensin
    t = _now()
    stats = {"deducted": 0, "restocked": 0}
    with _lock:
        restock = _get("ty_restock_cancel", "1") == "1"
        codes = _code_map()
        for pid_ in [str(x) for x in package_ids]:
            auto = _is_auto(pid_)
            _db().execute("DELETE FROM ty_back WHERE package_id=?", (pid_,))
            if not auto:
                _db().execute("UPDATE ty_lines SET packed_at=? WHERE package_id=?", (t, pid_))
                continue
            cs = sorted(CANCEL_STATES)
            for r in _db().execute(f"SELECT * FROM ty_lines WHERE package_id=? AND COALESCE(ty_status,'') NOT IN ({','.join('?' * len(cs))})",
                                   (pid_, *cs)).fetchall():
                _db().execute("UPDATE ty_lines SET ty_status='Picking', packed_at=?, updated_at=? WHERE line_key=?", (t, t, r["line_key"]))
                row = _db().execute("SELECT * FROM ty_lines WHERE line_key=?", (r["line_key"],)).fetchone()
                eff = row["product_id"] or codes.get((row["barcode"] or "").strip().lower())
                _advance(row, "Picking", eff, restock, stats, _since(), row["order_number"], row["product_name"])
        _db().commit()
    return {"done": [str(x) for x in package_ids], "errors": [], "deducted": stats["deducted"]}


def _back_lines():
    """Geri alınmış (Trendyol'da Hazırlanıyor ama burada Yeni) siparişlerin satırları: Hazırla listesine girsin."""
    with _lock:
        codes = _code_map()
        names = {r["id"]: r["name"] for r in _db().execute(
            "SELECT id, name || COALESCE(' — ' || NULLIF(variant_label,''), '') name FROM products")}
        rows = [dict(r) for r in _db().execute(
            f"""SELECT t.* FROM ty_lines t JOIN ty_back b ON b.package_id=t.package_id
                WHERE t.ty_status IN ({','.join('?' * (len(ORDER_TABS['picking']) + 1))}) AND t.state NOT IN ('cancelled','restocked')""",
            (*ORDER_TABS["picking"], "Created"))]
    return [{"line_key": r["line_key"], "order_number": r["order_number"], "package_id": r["package_id"], "order_date": r["order_date"],
             "barcode": r["barcode"], "merchant_sku": r.get("merchant_sku"), "product_name": r["product_name"], "quantity": r["quantity"],
             "ty_status": r["ty_status"], "product_id": r["product_id"] or _match(codes, {"barcode": r["barcode"], "merchantSku": r.get("merchant_sku")}),
             "matched_name": names.get(r["product_id"]), "known_state": r["state"], "known_ded": r["ded_qty"], "deadline": r["deadline"],
             "channel": r.get("channel") or "ty", "back": True} for r in rows]


def set_picking(package_ids):
    """Seçilen Yeni paketleri Trendyol'da Hazırlanıyor'a çeker; başarılı olanların stoğu hemen düşer."""
    _OPEN_CACHE["at"] = 0   # açık sipariş önbelleği tazelensin
    done, errors = [], []
    restock = _get("ty_restock_cancel", "1") == "1"
    codes = _code_map()
    stats = {"deducted": 0, "restocked": 0}
    for pid_ in package_ids:
        pid_ = str(pid_)
        with _lock:
            rows = _db().execute("SELECT * FROM ty_lines WHERE package_id=?", (pid_,)).fetchall()
        live = [r for r in rows if (r["ty_status"] or "") not in CANCEL_STATES]
        if not live:
            errors.append({"package_id": pid_, "error": "Paket bulunamadı"})
            continue
        if any(r["ty_status"] not in ORDER_TABS["new"] for r in live):
            errors.append({"package_id": pid_, "order_number": live[0]["order_number"], "error": "Sipariş artık Yeni durumunda değil"})
            continue
        if any(not r["line_id"] for r in live):
            errors.append({"package_id": pid_, "order_number": live[0]["order_number"], "error": "Satır kimliği yok; bir kez eşitleyip tekrar deneyin"})
            continue
        body = {"lines": [{"lineId": int(r["line_id"]) if str(r["line_id"]).isdigit() else r["line_id"], "quantity": r["quantity"]} for r in live],
                "params": {}, "status": "Picking"}
        if done or errors:
            time.sleep(0.2)   # Trendyol istek sınırına takılmamak için
        try:
            _request(f"/integration/order/sellers/{{sid}}/shipment-packages/{pid_}", None, method="PUT", body=body)
        except TrendyolError as e:
            errors.append({"package_id": pid_, "order_number": live[0]["order_number"], "error": str(e)})
            continue
        with _lock:
            t = _now()
            for r in live:
                _db().execute("UPDATE ty_lines SET ty_status='Picking', packed_at=COALESCE(packed_at, ?), updated_at=? WHERE line_key=?", (t, t, r["line_key"]))
                row = _db().execute("SELECT * FROM ty_lines WHERE line_key=?", (r["line_key"],)).fetchone()
                eff = row["product_id"] or codes.get((row["barcode"] or "").strip().lower())
                _advance(row, "Picking", eff, restock, stats, _since(), row["order_number"], row["product_name"])
            _db().commit()
        done.append(pid_)
    return {"done": done, "errors": errors, "deducted": stats["deducted"]}


# ---------------------------------------------------------------- Trendyol ürünleri: fiyat, komisyon, görsel, başlık

PRODUCT_SYNC_EVERY = 6 * 3600
on_products = None   # server.py: eşleşen ürünlere uygular (fiyat, komisyon, boş görseller)


def _attr(attrs, *names):
    for a in attrs or []:
        if (a.get("attributeName") or "").lower() in names:
            return a.get("attributeValue")
    return None


def _norm_v2(item):
    out = []
    imgs = [i.get("url") for i in item.get("images") or [] if i.get("url")]
    cat = (item.get("category") or {}).get("name") if isinstance(item.get("category"), dict) else item.get("categoryName")
    color = _attr(item.get("attributes"), "renk", "color")
    for v in item.get("variants") or []:
        price = v.get("price") or {}
        out.append({"barcode": v.get("barcode"), "stock_code": v.get("stockCode"), "content_id": str(item.get("contentId") or ""),
                    "main_id": item.get("productMainId"), "title": item.get("title"),
                    "sale_price": _f(price.get("salePrice")), "list_price": _f(price.get("listPrice")),
                    "commission": _f(v.get("commission")), "images": imgs, "category": cat,
                    "color": _attr(v.get("attributes"), "renk", "color") or color, "url": v.get("productUrl"),
                    "on_sale": 1 if v.get("onSale", True) else 0, "archived": 1 if v.get("archived") else 0,
                    "delivery": _int((v.get("deliveryOption") or v.get("deliveryOptions") or {}).get("deliveryDuration"))})
    return out


def _norm_v1(item):
    return [{"barcode": item.get("barcode"), "stock_code": item.get("stockCode"), "content_id": str(item.get("productContentId") or ""),
             "main_id": item.get("productMainId"), "title": item.get("title"), "sale_price": _f(item.get("salePrice")),
             "list_price": _f(item.get("listPrice")), "commission": None,
             "images": [i.get("url") for i in item.get("images") or [] if i.get("url")], "category": item.get("categoryName"),
             "color": item.get("color") or _attr(item.get("attributes"), "renk", "color"), "url": item.get("productUrl"),
             "on_sale": 1 if item.get("onSale", True) else 0, "archived": 1 if item.get("archived") else 0,
             "delivery": _int(item.get("deliveryDuration") or (item.get("deliveryOption") or {}).get("deliveryDuration"))}]


def fetch_products():
    """Onaylı ürünleri sayfa sayfa çeker. Önce V2 servisi (komisyon içerir), olmazsa eski V1."""
    headers = {"storeFrontCode": _get("ty_storefront")} if _get("ty_storefront") else None
    out, page, token = [], 0, None
    try:
        while page < 100:
            params = {"page": page, "size": 100}
            if token:
                params = {"nextPageToken": token, "size": 100}
            try:
                data = _request("/integration/product/sellers/{sid}/products/approved", params, extra_headers=headers)
            except TrendyolError as e:
                if headers is None and "storefront" in str(e).lower():
                    headers = {"storeFrontCode": "TR"}
                    with _lock:
                        _set("ty_storefront", "TR")
                        _db().commit()
                    continue
                raise
            for it in data.get("content") or []:
                out.extend(_norm_v2(it))
            page += 1
            token = data.get("nextPageToken") if page * 100 >= 10000 else None
            if page >= int(data.get("totalPages") or 1) and not token:
                break
            time.sleep(0.3)
        return out
    except TrendyolError as e:
        if "(404)" not in str(e) and "(410)" not in str(e):
            raise
    out, page = [], 0     # V2 yoksa eski servis
    while page < 100:
        data = _request("/integration/product/sellers/{sid}/products", {"approved": "true", "page": page, "size": 200})
        for it in data.get("content") or []:
            out.extend(_norm_v1(it))
        page += 1
        if page >= int(data.get("totalPages") or 1):
            break
        time.sleep(0.3)
    return out


def sync_products():
    try:
        items = [x for x in fetch_products() if x.get("barcode")]
    except TrendyolError as e:
        with _lock:
            _set("ty_products_error", str(e))
            _set("ty_products_sync", _now())
            _db().commit()
        raise
    with _lock:
        t = _now()
        old = {r["barcode"]: r["delivery"] for r in _db().execute("SELECT barcode, delivery FROM ty_products")}
        changes = _delivery_changes(old, items)
        _db().execute("DELETE FROM ty_products")
        for x in items:
            _db().execute("""INSERT OR REPLACE INTO ty_products(barcode,stock_code,content_id,main_id,title,sale_price,list_price,commission,
                             images,category,color,url,on_sale,archived,updated_at,delivery) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                          (x["barcode"], x["stock_code"], x["content_id"], x["main_id"], x["title"], x["sale_price"], x["list_price"],
                           x["commission"], json.dumps(x["images"]), x["category"], x["color"], x["url"], x["on_sale"], x["archived"], t,
                           x.get("delivery")))
        _set("ty_products_sync", t)
        _set("ty_products_error", "")
        _db().commit()
    applied = on_products() if on_products else {}
    if changes and on_delivery_change:
        try:
            on_delivery_change(changes)
        except Exception as e:  # noqa
            print("Termin değişikliği bildirimi hatası:", e)
    return {"products": len(items), "delivery_changes": len(changes), **(applied or {})}


# ---------------------------------------------------------------- Buybox takibi

BUYBOX_EVERY = 15 * 60
BUYBOX_PRICE_FRESH = 30 * 60     # bizim fiyatımız bundan eskiyse önce ürünleri tazele (yanlış alarm olmasın)


def fetch_buybox(barcodes):
    """Trendyol buybox servisi: barkod başına buybox sıramız, 1./2./3. sıradaki fiyatlar. İstek başına en fazla 10 barkod."""
    headers = {"storeFrontCode": _get("ty_storefront") or "TR"}
    out = []
    for i in range(0, len(barcodes), 10):
        data = _request("/integration/product/sellers/{sid}/products/buybox-information", None, method="POST",
                        body={"barcodes": barcodes[i:i + 10]}, extra_headers=headers)
        out.extend(data.get("buyboxInfo") or [])
        if i + 10 < len(barcodes):
            time.sleep(0.15)
    return out


def check_buybox():
    with _lock:
        plast = int(_get("ty_products_sync", "0") or 0)
    if time.time() - plast >= BUYBOX_PRICE_FRESH:
        try:
            sync_products()
        except TrendyolError as e:
            print("Buybox öncesi ürün tazeleme hatası:", e)
    with _lock:
        ours = {r["barcode"]: r["sale_price"] for r in _db().execute(
            "SELECT barcode, sale_price FROM ty_products WHERE COALESCE(on_sale,1)=1 AND COALESCE(archived,0)=0 AND barcode<>''")}
    try:
        info = fetch_buybox(list(ours)) if ours else []
    except TrendyolError as e:
        with _lock:
            _set("ty_buybox_error", str(e))
            _set("ty_buybox_sync", _now())
            _db().commit()
        raise
    t = _now()
    multi = lost = 0
    with _lock:
        for x in info:
            bc = str(x.get("barcode") or "")
            if bc not in ours:
                continue
            order = int(x.get("buyboxOrder") or 0) or None
            bb, p2, p3 = _f(x.get("buyboxPrice")), _f(x.get("secondBuyboxPrice")), _f(x.get("thirdBuyboxPrice"))
            m = 1 if x.get("hasMultipleSeller") else 0
            our = ours[bc]
            if order == 1 and bb:
                our = bb            # buybox bizdeyse buybox fiyatı bizim güncel fiyatımızdır
            multi += m
            prev = _db().execute("SELECT * FROM ty_buybox WHERE barcode=?", (bc,)).fetchone()
            changed = not prev or (prev["buybox_order"], prev["buybox_price"], prev["second_price"], prev["our_price"]) != (order, bb, p2, our)
            is_lost = bool(order and order > 1)
            lost += is_lost
            lost_since = (prev["lost_since"] if prev and prev["lost_since"] else t) if is_lost else None
            _db().execute("""INSERT OR REPLACE INTO ty_buybox(barcode,buybox_order,buybox_price,second_price,third_price,multi,our_price,
                             checked_at,changed_at,lost_since) VALUES(?,?,?,?,?,?,?,?,?,?)""",
                          (bc, order, bb, p2, p3, m, our, t, t if changed else (prev["changed_at"] if prev else t), lost_since))
            if changed and m:
                _db().execute("INSERT INTO ty_buybox_log(barcode,buybox_order,buybox_price,second_price,our_price,at) VALUES(?,?,?,?,?,?)",
                              (bc, order, bb, p2, our, t))
        if ours:
            ph = ",".join("?" * len(ours))
            _db().execute(f"DELETE FROM ty_buybox WHERE barcode NOT IN ({ph})", list(ours))
        _db().execute("DELETE FROM ty_buybox_log WHERE at<?", (t - 90 * 86400,))
        _set("ty_buybox_sync", t)
        _set("ty_buybox_error", "")
        _db().commit()
    return {"checked": len(info), "multi": multi, "lost": lost}


def set_note(order_number, note):
    """Siparişe elle yazılan not (hediye paketi, renk değişikliği…); boş not siler."""
    order_number = str(order_number or "").strip()
    if not re.fullmatch(r"[\w-]{1,40}", order_number):
        raise TrendyolError("Sipariş numarası geçersiz")
    note = (note or "").strip()[:500]
    with _lock:
        if note:
            _db().execute("INSERT INTO ty_notes(order_number,note,updated_at) VALUES(?,?,?) "
                          "ON CONFLICT(order_number) DO UPDATE SET note=excluded.note, updated_at=excluded.updated_at",
                          (order_number, note, _now()))
        else:
            _db().execute("DELETE FROM ty_notes WHERE order_number=?", (order_number,))
        _db().commit()
    return {"order_number": order_number, "note": note or None, "note_at": _now() if note else None}


def _norm_name(s):
    return re.sub(r"\s+", " ", str(s or "").strip().lower().replace("ı", "i").replace("İ", "i"))


def customer_tags():
    """Sipariş no → müşterinin geçmişinden kendiliğinden çıkan etiketler (bu sipariş dışındaki siparişlere bakılır):
    sadık (3+ sipariş), çok harcayan, daha önce iade / iptal etmiş, teslim almamış."""
    with _lock:
        rows = [dict(r) for r in _db().execute(
            """SELECT order_number, MAX(customer_id) cid, MAX(customer) name, MAX(city) city, MAX(pkg_total) total,
                      GROUP_CONCAT(DISTINCT COALESCE(ty_status,'')) sts
               FROM ty_lines WHERE order_number IS NOT NULL GROUP BY order_number""")]
        try:
            claimed = {r[0] for r in _db().execute("SELECT DISTINCT order_number FROM ty_claims")}
        except Exception:   # noqa — iade tablosu yoksa
            claimed = set()
    try:
        big = float(_get("ctag_big", "3000") or 3000)
    except ValueError:
        big = 3000.0
    by_nc = {}
    for r in rows:
        if r["cid"] and r["name"]:
            by_nc.setdefault((_norm_name(r["name"]), _norm_name(r["city"])), r["cid"])
    groups = {}
    for r in rows:
        nc = (_norm_name(r["name"]), _norm_name(r["city"]))
        key = r["cid"] or by_nc.get(nc) or (("n:" + "|".join(nc)) if nc[0] else None)
        if key:
            st = set((r["sts"] or "").split(","))
            r["live"] = bool(st - CANCEL_STATES - {""}) or st == {""}
            r["ret"] = "Returned" in st or r["order_number"] in claimed
            r["can"] = "Cancelled" in st and not r["live"]
            r["und"] = "UnDelivered" in st
            groups.setdefault(key, []).append(r)
    out = {}
    for lst in groups.values():
        if len(lst) < 2:
            continue
        live = [x for x in lst if x["live"]]
        spend = sum(float(x["total"] or 0) for x in live)
        for r in lst:
            oth = [x for x in lst if x is not r]
            tags = []
            if len(live) >= 3:
                tags.append({"k": "loyal", "t": f"Sadık müşteri · {len(live)} sipariş"})
            if spend >= big and len(live) >= 2:
                tags.append({"k": "big", "t": f"Toplam {spend:,.0f} ₺".replace(",", ".")})
            n = sum(x["ret"] for x in oth)
            if n:
                tags.append({"k": "ret", "t": "Daha önce iade etti" + (f" ×{n}" if n > 1 else "")})
            n = sum(x["can"] for x in oth)
            if n:
                tags.append({"k": "can", "t": "Daha önce iptal etti" + (f" ×{n}" if n > 1 else "")})
            if any(x["und"] for x in oth):
                tags.append({"k": "und", "t": "Teslim almadığı sipariş var"})
            if tags:
                out[r["order_number"]] = tags
    return out


def customer_history():
    """Sipariş no → aynı müşterinin kaçıncı siparişi. Müşteri Trendyol müşteri numarasıyla, yoksa ad + şehir ile tanınır.
    İptal edilmiş siparişler sayılmaz. Yalnız birden çok siparişi olan müşteriler döner."""
    cancel = tuple(CANCEL_STATES)
    q = ",".join("?" * len(cancel))
    with _lock:
        rows = [dict(r) for r in _db().execute(
            f"""SELECT order_number, MIN(order_date) d, MAX(customer_id) cid, MAX(customer) name, MAX(city) city,
                       SUM(CASE WHEN COALESCE(ty_status,'') IN ({q}) THEN 0 ELSE 1 END) live
                FROM ty_lines WHERE order_number IS NOT NULL GROUP BY order_number""", cancel)]
    by_nc = {}
    for r in rows:
        if r["cid"] and r["name"]:
            by_nc.setdefault((_norm_name(r["name"]), _norm_name(r["city"])), r["cid"])
    groups = {}
    for r in rows:
        if not r["live"]:
            continue
        nc = (_norm_name(r["name"]), _norm_name(r["city"]))
        key = r["cid"] or by_nc.get(nc) or (("n:" + "|".join(nc)) if nc[0] else None)
        if key:
            groups.setdefault(key, []).append(r)
    out = {}
    for lst in groups.values():
        if len(lst) < 2:
            continue
        lst.sort(key=lambda r: r["d"] or 0)
        for i, r in enumerate(lst):
            out[r["order_number"]] = {"n": i + 1, "total": len(lst),
                                     "prev": [{"no": x["order_number"], "date": x["d"]} for x in lst if x is not r][-5:]}
    return out


# ---------------------------------------------------------------- iade: dönen ürünün kararı

RET_STATES = ("Returned", "UnDelivered")
_RET_NEW = {"stock": "restocked", "reprint": "ret_dmg", "trash": "ret_trash"}


def returns_pending():
    """Müşteriden dönen paketler (İade / Teslim edilemedi): stoktan düşülmüş, ne olacağı henüz seçilmemiş satırlar,
    ve son günlerde karar verilenler (geri alınabilsin diye)."""
    with _lock:
        rows = _db().execute("""SELECT line_key, order_number, package_id, product_id, product_name, quantity, ty_status, updated_at
                                FROM ty_lines WHERE state='deducted' AND ty_status IN ('Returned','UnDelivered') AND product_id IS NOT NULL
                                ORDER BY updated_at DESC LIMIT 300""").fetchall()
        done = _db().execute("""SELECT r.line_key, r.order_number, r.product_id, r.qty, r.decision, r.decided_at, l.product_name
                                FROM ty_returns r LEFT JOIN ty_lines l ON l.line_key=r.line_key
                                WHERE r.decided_at>? ORDER BY r.decided_at DESC LIMIT 30""", (_now() - 7 * 86400,)).fetchall()
    return {"pending": [dict(r) for r in rows], "done": [dict(r) for r in done]}


def return_decide(line_keys, decision):
    """decision: stock (stoğa ekle) · reprint (hasarlı, yeniden basılsın) · trash (çöp) · undo (kararı geri al)."""
    if decision not in _RET_NEW and decision != "undo":
        raise TrendyolError("Geçersiz karar")
    n = 0
    with _lock:
        for k in line_keys:
            row = _db().execute("SELECT * FROM ty_lines WHERE line_key=?", (k,)).fetchone()
            if not row:
                continue
            if decision == "undo":
                r = _db().execute("SELECT * FROM ty_returns WHERE line_key=?", (k,)).fetchone()
                if not r:
                    continue
                if r["decision"] == "stock" and r["qty"]:
                    _change_stock(r["product_id"], -r["qty"], "trendyol", ref=row["order_number"], note="İade kararı geri alındı — stoktan düşüldü")
                _db().execute("UPDATE ty_lines SET state='deducted' WHERE line_key=?", (k,))
                _db().execute("DELETE FROM ty_returns WHERE line_key=?", (k,))
                n += 1
                continue
            if row["state"] != "deducted" or row["ty_status"] not in RET_STATES or not row["product_id"]:
                continue
            qty = row["quantity"] or 0
            if decision == "stock" and qty:
                _change_stock(row["product_id"], qty, "trendyol", ref=row["order_number"], note="İade — stoğa geri eklendi")
            _db().execute("INSERT OR REPLACE INTO ty_returns(line_key,order_number,product_id,qty,decision,decided_at) VALUES(?,?,?,?,?,?)",
                          (k, row["order_number"], row["product_id"], qty, decision, _now()))
            _db().execute("UPDATE ty_lines SET state=? WHERE line_key=?", (_RET_NEW[decision], k))
            n += 1
        _db().commit()
    return n
