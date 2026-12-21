"""WhatsApp'a kendime mesaj (CallMeBot, kişisel kullanım için ücretsiz servis).

Panelin telefon bildirimleri (baskı bitti, hata, yeni sipariş …) ve baskı alarmı, seçilen türlere göre kullanıcının
kendi WhatsApp numarasına da gider. Anahtar yalnız sunucuda durur; tarayıcıya ve tanı raporuna gitmez (wa_api_key).
Aynı anda gelen bildirimler tek mesajda toplanır; servis yorulmasın diye iki mesaj arası en az 10 sn.
"""
import json
import os
import re
import threading
import time
import urllib.parse
import urllib.request

URL = os.environ.get("ATOLYE_WA_URL", "https://api.callmebot.com/whatsapp.php")
GAP = 10
# tür → bildirim anahtarı önekleri
KINDS = [
    ("gunsonu", "Gün sonu özeti", "her gün seçtiğin saatte: bekleyen, ürünleri hazır ve ürünü eksik sipariş sayısı", ()),
    ("baski", "Baskılar", "bitti, hata verdi, duraklatıldı, sıradaki tabla bekliyor, yazıcı boşta", ("pe:", "perr:", "ppz:", "job:", "pqw:", "idle:", "tmext:")),
    ("alarm", "Baskı alarmı", "kurduğun alarm çalmaya başlayınca", ("alarm:",)),
    ("siparis", "Siparişler", "yeni sipariş, geciken sipariş, kargo, iade", ("tynew", "tylate:", "ship:", "claim:")),
    ("musteri", "Müşteri", "soru ve yorumlar", ("qna:", "rev:")),
    ("diger", "Diğer", "buybox, haftalık özet", ("bb:", "week:")),
]
DEFAULT_KINDS = ["gunsonu"]
eod_fn = eod_counts_fn = None   # sunucu verir: özet metni / sayılar

_get = _set = _dblock = _db = None
_q = []
_qlk = threading.Lock()
_worker = None
_last_send = 0.0


def init(get_setting, set_setting, db_lock, db):
    global _get, _set, _dblock, _db
    _get, _set, _dblock, _db = get_setting, set_setting, db_lock, db


def _cfg():
    with _dblock:
        try:
            kinds = json.loads(_get("wa_kinds", "null") or "null")
        except (ValueError, TypeError):
            kinds = None
        last = _get("wa_last", "") or ""
        return {"on": _get("wa_on", "0") == "1", "phone": _get("wa_phone", "") or "", "key": _get("wa_api_key", "") or "",
                "eod": _get("wa_eod", "20:00") or "20:00", "eod_last": _get("wa_eod_last", "") or "",
                "kinds": kinds if isinstance(kinds, list) else list(DEFAULT_KINDS),
                "last": json.loads(last) if last.startswith("{") else None}


def public():
    c = _cfg()
    prev = None
    try:
        prev = eod_counts_fn() if eod_counts_fn else None
    except Exception:  # noqa
        prev = None
    return {"on": c["on"], "phone": c["phone"], "key_set": bool(c["key"]), "kinds": c["kinds"], "last": c["last"], "eod": c["eod"], "eod_now": prev,
            "kind_list": [{"id": k, "label": l, "hint": h} for k, l, h, _ in KINDS]}


def norm_phone(s):
    d = re.sub(r"[^\d+]", "", str(s or ""))
    if d.startswith("00"):
        d = "+" + d[2:]
    if d.startswith("0") and len(d) == 11:          # 05xx… → +905xx…
        d = "+9" + d
    if d and not d.startswith("+"):
        d = "+" + d
    if d and not re.fullmatch(r"\+\d{10,15}", d):
        raise ValueError("Telefon numarası ülke koduyla olmalı, ör. +90 5xx xxx xx xx")
    return d


def save(b):
    with _dblock:
        if "phone" in b:
            _set("wa_phone", norm_phone(b.get("phone")))
        k = str(b.get("key") or "").strip()
        if k:
            if not re.fullmatch(r"[\w-]{3,64}", k):
                raise ValueError("API anahtarı geçersiz görünüyor (yalnız harf ve rakam)")
            _set("wa_api_key", k)
        if b.get("clear_key"):
            _set("wa_api_key", "")
        if "kinds" in b:
            ok = {x[0] for x in KINDS}
            _set("wa_kinds", json.dumps([x for x in (b.get("kinds") or []) if x in ok]))
        if "eod" in b:
            v = str(b.get("eod") or "")
            if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", v):
                raise ValueError("Saat SS:DD biçiminde olmalı, ör. 20:00")
            _set("wa_eod", v)
            # saati bugün geçmişse bugünkü özet hemen gitmesin (yarından başlar); hemen görmek için "Şimdi gönder"
            lt = time.localtime()
            if lt.tm_hour * 60 + lt.tm_min >= int(v[:2]) * 60 + int(v[3:]):
                _set("wa_eod_last", time.strftime("%Y-%m-%d"))
        if "on" in b:
            on = bool(b.get("on"))
            if on and not ((_get("wa_phone", "") or "") and (_get("wa_api_key", "") or "")):
                _set("wa_on", "0")
                _db().commit()
                raise ValueError("Açmak için telefon numarası ve API anahtarı gerekli")
            _set("wa_on", "1" if on else "0")
        _db().commit()
    return public()


def _note(ok, err=None):
    with _dblock:
        _set("wa_last", json.dumps({"ok": ok, "error": err, "at": int(time.time())}, ensure_ascii=False))
        _db().commit()


def _send(text, c=None):
    c = c or _cfg()
    if not (c["phone"] and c["key"]):
        return False, "Telefon numarası ya da API anahtarı eksik"
    q = urllib.parse.urlencode({"phone": c["phone"], "text": text[:1500], "apikey": c["key"], "source": "astera"})
    try:
        with urllib.request.urlopen(f"{URL}?{q}", timeout=25) as r:
            body = r.read(4000).decode("utf-8", "replace")
            code = r.status
    except Exception as e:  # noqa
        return False, f"Servise ulaşılamadı: {str(e)[:120]}"
    txt = re.sub(r"<[^>]+>", " ", body)
    txt = re.sub(r"\s+", " ", txt).strip()
    if code != 200 or re.search(r"invalid|error|not (?:valid|allowed|activated)|wrong|blocked", txt, re.I):
        return False, (txt[:160] or f"HTTP {code}")
    return True, None


def test():
    ok, err = _send("✅ Astera: WhatsApp bildirimleri çalışıyor.")
    _note(ok, err)
    if not ok:
        raise ValueError(err)
    return public()


def _kind_of(key):
    for k, _, _, pre in KINDS:
        if key.startswith(pre):
            return k
    return None


def enqueue(items):
    """items: [(key, title, body)] — panelin telefona giden bildirimleri. Açıksa ve türü seçiliyse kuyruğa girer."""
    global _worker
    try:
        c = _cfg()
    except Exception:  # noqa
        return
    if not (c["on"] and c["phone"] and c["key"]):
        return
    pick = [(t, b) for k, t, b in items if _kind_of(k or "") in c["kinds"]]
    if not pick:
        return
    with _qlk:
        _q.extend(pick)
        if _worker is None or not _worker.is_alive():
            _worker = threading.Thread(target=_run, daemon=True, name="wa")
            _worker.start()


def _run():
    global _last_send
    while True:
        wait = GAP - (time.time() - _last_send)
        if wait > 0:
            time.sleep(wait)
        time.sleep(2)   # aynı anda gelenler birikip tek mesaj olsun
        with _qlk:
            batch, _q[:] = list(_q), []
        if not batch:
            return
        if len(batch) == 1:
            t, b = batch[0]
            text = f"*{t}*" + (f"\n{b}" if b else "")
        else:
            text = "\n\n".join(f"• *{t}*" + (f"\n{b}" if b else "") for t, b in batch[:8])
            if len(batch) > 8:
                text += f"\n\n… ve {len(batch) - 8} bildirim daha (panelde)"
        ok, err = _send("🖨️ Astera\n" + text)
        _last_send = time.time()
        try:
            _note(ok, err)
        except Exception:  # noqa
            pass


def send_eod(force=False):
    """Gün sonu özetini hemen gönderir (Ayarlar'daki "Şimdi gönder")."""
    c = _cfg()
    if not (c["phone"] and c["key"]):
        raise ValueError("Önce telefon numarası ve API anahtarını kaydet")
    ok, err = _send(eod_fn())
    _note(ok, err)
    if not ok:
        raise ValueError(err)
    return public()


def eod_tick():
    """notify.tick her çalıştığında: açıksa ve gün sonu özeti seçiliyse, günde bir kez seçilen saatten sonra gönderir."""
    c = _cfg()
    if not (c["on"] and c["phone"] and c["key"] and "gunsonu" in c["kinds"] and eod_fn):
        return
    lt, today = time.localtime(), time.strftime("%Y-%m-%d")
    h, m = int(c["eod"][:2]), int(c["eod"][3:])
    if c["eod_last"] == today or lt.tm_hour * 60 + lt.tm_min < h * 60 + m:
        return
    with _dblock:
        _set("wa_eod_last", today)   # gitmese de bugün bir daha denenmez (servis düzelince yarın gider)
        _db().commit()
    text = eod_fn()

    def go():
        global _last_send
        wait = GAP - (time.time() - _last_send)
        if wait > 0:
            time.sleep(wait)
        ok, err = _send(text)
        _last_send = time.time()
        _note(ok, err)
    threading.Thread(target=go, daemon=True, name="wa-eod").start()
