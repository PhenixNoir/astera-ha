"""Baskı alarmı: basan bir yazıcıya isteğe bağlı "bitince çal" kurulur. Yalnız panelde çalar (tam ekran pencere + ses).

Durumlar (ayar 'print_alarms' içinde, yazıcı adına göre):
  armed    kuruldu, baskı sürüyor
  ringing  baskı bitti (ya da durdu / hata verdi) → çalıyor
  snoozed  ertelendi; 5 dk sonra yeniden ringing olur
Durdurma yok: çalmaya başladıktan sonra alarm, o makineye yeni baskı verilince (yazıcı yeniden basmaya geçince)
kendiliğinden kalkar. Kuruluyken (henüz çalmadan) kaldırılabilir.
Durum her okuyuşta (GET) yazıcıların anlık durumundan hesaplanır; panel açık değilse çalacak kimse de yoktur.
"""
import json
import threading
import time

SNOOZE_SEC = 5 * 60
ACTIVE = ("RUNNING", "PREPARE", "PAUSE", "SLICING")   # yazıcı basıyor (duraklatma da baskının içinde sayılır)

_get = _set = None
bambu = None
_lk = threading.Lock()
on_ring = None   # sunucu verir: alarm çalmaya başlayınca (ilk kez) çağrılır — WhatsApp'a kendime mesaj


def init(get_setting, set_setting, bambu_mod):
    global _get, _set, bambu
    _get, _set, bambu = get_setting, set_setting, bambu_mod


def _now():
    return int(time.time())


def _load():
    try:
        d = json.loads(_get("print_alarms", "{}") or "{}")
        return d if isinstance(d, dict) else {}
    except (ValueError, TypeError):
        return {}


def _save(d):
    _set("print_alarms", json.dumps(d, ensure_ascii=False))


def _printers():
    try:
        return {p.get("name"): p for p in (bambu.snapshot()["printers"] if bambu else [])}
    except Exception:  # noqa
        return {}


def _active(p):
    return bool(p) and p.get("online") is not False and str(p.get("state") or "").upper() in ACTIVE


def _step(d, pr, t):
    """Durumları ilerletir; değiştiyse True."""
    ch = False
    for name in list(d):
        a, p = d[name], pr.get(name)
        st = str((p or {}).get("state") or "").upper()
        if a["state"] == "armed":
            if p and p.get("online") is not False and st not in ACTIVE:
                a.update(state="ringing", ended_at=t, end_state=st or "IDLE", rung_at=t)
                ch = True
                if on_ring:
                    try:
                        on_ring(name, a)
                    except Exception as e:  # noqa
                        print("Alarm bildirimi:", e)
            elif _active(p):
                # bitiş saati tahmini ve dosya adı güncel kalsın
                if p.get("remaining_min") is not None:
                    a["eta"] = t + int(p["remaining_min"]) * 60
                if p.get("file"):
                    a["file"] = p["file"]
        else:
            # çalmaya başladıktan sonra makine yeniden basmaya geçtiyse: yeni baskı verildi, alarm biter
            if _active(p):
                del d[name]
                ch = True
                continue
            if a["state"] == "snoozed" and t >= int(a.get("snooze_until") or 0):
                a.update(state="ringing", rung_at=t)
                ch = True
    return ch


def listing():
    with _lk:
        d, t = _load(), _now()
        if _step(d, _printers(), t):
            _save(d)
    items = [{"printer": k, **v} for k, v in d.items()]
    items.sort(key=lambda x: ({"ringing": 0, "snoozed": 1, "armed": 2}.get(x["state"], 3), x["printer"]))
    return {"items": items, "now": t, "snooze_sec": SNOOZE_SEC}


def arm(printer):
    printer = str(printer or "").strip()
    with _lk:
        p = _printers().get(printer)
        if not p:
            raise ValueError("Yazıcı bulunamadı")
        if not _active(p):
            raise ValueError("Bu yazıcı şu an basmıyor; alarm yalnız süren baskıya kurulur")
        d, t = _load(), _now()
        rm = p.get("remaining_min")
        d[printer] = {"state": "armed", "set_at": t, "file": p.get("file") or "",
                      "eta": t + int(rm) * 60 if rm is not None else None}
        _save(d)
    return listing()


def off(printer):
    with _lk:
        d = _load()
        a = d.get(printer)
        if a and a["state"] != "armed":
            raise ValueError("Çalan alarm kapatılamaz; ertele. Bu makineye yeni baskı verince kendiliğinden kapanır.")
        d.pop(printer, None)
        _save(d)
    return listing()


def snooze(printer=None):
    """printer yoksa çalan bütün alarmlar ertelenir."""
    with _lk:
        d, t = _load(), _now()
        for k, a in d.items():
            if (printer is None or k == printer) and a["state"] == "ringing":
                a.update(state="snoozed", snooze_until=t + SNOOZE_SEC, snoozes=int(a.get("snoozes") or 0) + 1)
        _save(d)
    return listing()
