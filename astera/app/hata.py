"""
Bambu yazıcının duraklama / hata sebebini Türkçe açıklamaya çevirir.

Girdi yazıcının MQTT raporundaki: gcode_state, print_error (8 haneli onaltılık "MMMM-EEEE"), hms listesi
({attr, code} → "MMMM-AAAA-CCCC-CCCC"), stg_cur (aşama), tray_now (o an beslenen yuva).
- MMMM: 0300 yazıcı, 0700–0703 AMS 1–4, 1200–1203 AMS Lite, 07FF / 12FF yan makara tutucu, 0C00 kamera.
- HMS'te AMS kodlarının ikinci grubunda yuva yazar: 2000 = 1. yuva … 2300 = 4. yuva (AMS Lite dolanma: 8000 … 8300).
- Aşama 5 (M400) G-code'a eklenen duraklatmadır: "filament değiştirme zamanı".
Metinler Bambu'nun hata kodları sayfasından (wiki.bambulab.com/en/hms/error-code) Türkçeleştirildi.
"""
import re
import time

import renk

dismissed = {}     # uyarı kimliği -> zaman: bir cihazda "Gördüm" denince her yerde kapanır

# sahne: mode (empty/back/tangle/jam) · at (cut/clog/stuck/cover/door) · bed (spag/layer/hot/none)
S_STEPS_RESUME = "Devam ettirin"

# print_error: AMS ailesi (07xx / 12xx / 07FF / 12FF) — son dört hane
AMS_ERR = {
    "8011": ("Filament bitti", "warn", {"mode": "empty"}, ["Aynı yuvaya yeni makara takın", "Yazıcı filamenti kendisi çeker", S_STEPS_RESUME]),
    "8004": ("AMS filamenti geri çekemedi", "warn", {"mode": "back"}, ["Makaranın sıkışmadığına, filament ucunun düz kesik olduğuna bakın", "Tüpün bükülmediğini kontrol edin", "Gerekirse filamenti elle biraz geri sarın", S_STEPS_RESUME]),
    "8003": ("Filament ekstruderden çekilemedi", "warn", {"mode": "back", "at": "stuck"}, ["Kafadaki kesici kolunu elle bastırıp filamenti kesin", "Filamenti AMS tarafından geri çekin", S_STEPS_RESUME]),
    "8015": ("Filament kafadan çekilemedi; ekstruder ya da tüp içinde kopmuş olabilir", "warn", {"mode": "back", "at": "stuck"}, ["Kafadaki kesici kolunu elle bastırıp filamenti kesin", "Filamenti AMS tarafından geri çekin", "Kopuk parça kaldıysa kafadan çıkarın", S_STEPS_RESUME]),
    "8005": ("AMS filamenti dışarı veremedi", "warn", {"mode": "jam"}, ["Makaranın dönebildiğini, filamentin sıkışmadığını kontrol edin", "Filament ucunu düz kesip yeniden takın", S_STEPS_RESUME]),
    "8006": ("Filament kafaya / tüpe beslenemedi", "warn", {"mode": "jam"}, ["Tüpün yerinden çıkmadığını, bükülmediğini kontrol edin", "Filament ucunu düz kesip yeniden takın", S_STEPS_RESUME]),
    "8007": ("Filament akıtılamadı; ekstruder tıkalı olabilir", "warn", {"at": "clog"}, ["Nozuldan filament gelip gelmediğine bakın", "Tıkalıysa nozulu temizleyin", S_STEPS_RESUME]),
    "8010": ("Makara ya da filament takılmış olabilir", "warn", {"mode": "tangle"}, ["Makaradaki filamentin dolanıp düğüm olmadığına bakın", "Makara kenarına sıkışan filamenti kurtarın", S_STEPS_RESUME]),
    "8013": ("Eski filamenti boşaltma zaman aşımına uğradı", "warn", {"at": "clog"}, ["Nozuldan filament akıp akmadığına bakın", "Atık kanalını kontrol edin", S_STEPS_RESUME]),
    "8001": ("Filament kesilemedi", "warn", {"at": "cut"}, ["Kafadaki kesici kolunu elle birkaç kez bastırıp bırakın", "Takılan filament parçası varsa temizleyin", S_STEPS_RESUME]),
    "8002": ("Kesici takıldı", "warn", {"at": "cut"}, ["Kafadaki kesici kolunu elle birkaç kez bastırıp bırakın", "Takılan filament parçası varsa temizleyin", S_STEPS_RESUME]),
    "8012": ("AMS eşleme tablosu alınamadı", "warn", {}, ["Yazıcı ekranından tekrar deneyin"]),
    "8014": ("Kafadaki filamentin konumu bulunamadı", "warn", {"at": "stuck"}, ["Kafada kopuk filament olup olmadığını kontrol edin", S_STEPS_RESUME]),
    "8016": ("Ekstruder normal akıtmıyor", "warn", {"at": "clog"}, ["Nozuldan filament gelip gelmediğine bakın", "Tıkalıysa nozulu temizleyin", S_STEPS_RESUME]),
    "4001": ("AMS kapatıldı ama filament hâlâ yüklü", "info", {}, ["Yazıcı ekranından filamenti çıkarın"]),
}
# print_error: yazıcı (0300) ve kamera (0C00)
SYS_ERR = {
    "0300-4006": ("Nozul tıkandı", "bad", {"at": "clog"}, ["Baskıyı iptal edin", "Nozulu ısıtıp soğuk çekme yapın ya da değiştirin", "Yeniden başlatın"]),
    "0300-8014": ("Nozul filamentle kaplandı", "bad", {"at": "clog"}, ["Nozulun etrafındaki birikmeyi temizleyin", "Baskı iyiyse devam ettirin, değilse iptal edin"]),
    "0300-8016": ("Nozul filamentle tıkandı", "bad", {"at": "clog"}, ["Nozulu temizleyin", "Baskı iyiyse devam ettirin, değilse iptal edin"]),
    "0300-8008": ("Nozul sıcaklığında arıza", "bad", {"at": "stuck"}, ["Kafa kablosunun bağlantısını kontrol edin", "Yazıcıyı kapatıp açın"]),
    "0300-8009": ("Tabla sıcaklığında arıza", "bad", {"bed": "hot"}, ["Tabla kablosunun bağlantısını kontrol edin", "Yazıcıyı kapatıp açın; sürerse Bambu desteğe yazın"]),
    "0300-8018": ("Kabin sıcaklığında arıza", "bad", {}, ["Kapağı / kapıyı kontrol edin", "Yazıcıyı kapatıp açın"]),
    "0300-800D": ("Parça düştü ya da ekstruder normal akıtmıyor", "warn", {"bed": "spag"}, ["Tablaya bakın", "Baskı iyiyse devam ettirin, değilse iptal edin"]),
    "0300-800A": ("Atık kanalında filament yığıldı", "warn", {"at": "stuck"}, ["Kafanın arkasındaki atık kanalını temizleyin", S_STEPS_RESUME]),
    "0300-8003": ("Spagetti hatası algılandı", "warn", {"bed": "spag"}, ["Kamerayla ya da gidip tablaya bakın", "Baskı iyiyse devam ettirin, değilse iptal edin"]),
    "0300-800C": ("Adım kaçırma oldu; katman kayması olabilir", "warn", {"bed": "layer"}, ["Baskıda kayma olup olmadığına bakın", "İyiyse devam ettirin"]),
    "0300-8002": ("İlk katman hatalı görünüyor", "warn", {"bed": "layer"}, ["İlk katmana bakın (yapışma, boşluk)", "İyiyse devam ettirin, değilse tablayı temizleyip yeniden başlatın"]),
    "0300-8005": ("Kafanın ön kapağı yerinden çıktı", "warn", {"at": "cover"}, ["Kapağı yerine takın (mıknatıslı)", S_STEPS_RESUME]),
    "0300-8007": ("Elektrik kesintisinden kalan yarım baskı var", "info", {}, ["Yazıcı ekranından devam ya da iptal seçin"]),
    "0300-8017": ("Tablada yabancı cisim var", "warn", {"bed": "layer"}, ["Tabladaki cismi kaldırın", S_STEPS_RESUME]),
    "0300-4000": ("Z ekseni sıfırlanamadı", "bad", {"bed": "layer"}, ["Tablanın altında engel olmadığını kontrol edin", "Yeniden başlatın"]),
    "0300-4009": ("X / Y ekseni sıfırlanamadı", "bad", {"at": "stuck"}, ["Kafanın serbestçe hareket ettiğini kontrol edin", "Yeniden başlatın"]),
    "0300-4002": ("Otomatik tabla seviyeleme başarısız", "bad", {"bed": "layer"}, ["Tablayı ve nozul ucunu temizleyin", "Yeniden başlatın"]),
    "0300-400A": ("Rezonans ölçümü başarısız", "bad", {}, ["Yazıcının sağlam bir zeminde durduğunu kontrol edin", "Yeniden başlatın"]),
    "0300-400E": ("Motor öz denetimi başarısız", "bad", {}, ["Yazıcıyı kapatıp açın; sürerse Bambu desteğe yazın"]),
    "0500-8062": ("Tabla konum işareti bulunamadı", "info", {"bed": "none"}, ["Panel bu uyarıyı kendiliğinden geçer ve baskıyı sürdürür (Ayarlar → Yazıcılar'dan kapatılabilir)", "Plaka takılı değilse baskıyı iptal edin"]),
    "0300-8006": ("Tabla işareti bulunamadı", "warn", {"bed": "none"}, ["Baskı plakasının doğru takıldığını kontrol edin", S_STEPS_RESUME]),
    "0300-8011": ("Takılı plaka G-code'dakiyle aynı değil", "warn", {"bed": "none"}, ["Doğru plakayı takın", S_STEPS_RESUME]),
    "0300-8019": ("Baskı plakası yerleştirilmemiş", "warn", {"bed": "none"}, ["Baskı plakasını takın", S_STEPS_RESUME]),
    "0300-800F": ("Kapı açıldı, baskı duraklatıldı", "warn", {"at": "door"}, ["Kapıyı kapatın", S_STEPS_RESUME]),
    "0300-400C": ("Baskı iptal edildi", "info", {}, []),
    "0300-400D": ("Elektrik kesintisinden sonra devam edilemedi", "bad", {}, ["Baskıyı yeniden başlatın"]),
    "0300-400B": ("Yazıcının iç haberleşmesinde sorun", "bad", {}, ["Yazıcıyı kapatıp açın"]),
    "0300-800E": ("Baskı dosyası açılamadı", "bad", {}, ["Dosyayı yeniden gönderin"]),
    "0300-8010": ("Kafa fanı hızı anormal", "bad", {"at": "stuck"}, ["Fanda tel / döküntü olup olmadığına bakın", "Temizleyip devam ettirin ya da iptal edin"]),
    "0300-4005": ("Nozul fanı hızı anormal", "bad", {"at": "stuck"}, ["Fanda tel / döküntü olup olmadığına bakın"]),
    "0300-800B": ("Filament kesilemedi / kesici takıldı", "warn", {"at": "cut"}, ["Kafadaki kesici kolunu elle birkaç kez bastırıp bırakın", S_STEPS_RESUME]),
    "0300-8004": ("Filament bitti", "warn", {"mode": "empty"}, ["Yeni makara takın", S_STEPS_RESUME]),
    "0300-8015": ("Filament bitti", "warn", {"mode": "empty"}, ["Yeni makara takın", S_STEPS_RESUME]),
    "0300-8000": ("Baskı duraklatıldı", "info", {}, ["Hazır olunca devam ettirin"]),
    "0300-8001": ("Baskı elle duraklatıldı", "info", {}, ["Hazır olunca devam ettirin"]),
    "0300-8013": ("Baskı elle duraklatıldı", "info", {}, ["Hazır olunca devam ettirin"]),
    "0C00-8001": ("İlk katman hatalı görünüyor", "warn", {"bed": "layer"}, ["İlk katmana bakın", "İyiyse devam ettirin"]),
    "0C00-C003": ("İlk katman hatalı görünüyor", "warn", {"bed": "layer"}, ["İlk katmana bakın", "İyiyse devam ettirin"]),
    "0C00-8002": ("Spagetti hatası algılandı", "warn", {"bed": "spag"}, ["Tablaya bakın", "Baskı iyiyse devam ettirin, değilse iptal edin"]),
    "0C00-C004": ("Spagetti hatası olabilir", "warn", {"bed": "spag"}, ["Tablaya bakın", "Baskı iyiyse devam ettirin, değilse iptal edin"]),
    "0C00-8005": ("Atık kanalında filament yığıldı", "warn", {"at": "stuck"}, ["Atık kanalını temizleyin", S_STEPS_RESUME]),
    "0C00-C006": ("Atık kanalında filament yığıldı", "warn", {"at": "stuck"}, ["Atık kanalını temizleyin", S_STEPS_RESUME]),
    "0C00-8009": ("Tabla işareti bulunamadı", "warn", {"bed": "none"}, ["Plakayı kontrol edin", S_STEPS_RESUME]),
    "0C00-800A": ("Takılı plaka G-code'dakiyle aynı değil", "warn", {"bed": "none"}, ["Doğru plakayı takın", S_STEPS_RESUME]),
}
# HMS (AMS / AMS Lite): ikinci grubun ilk iki hanesi "2X" → yuva X+1; son iki grup → sebep
HMS_AMS = {
    ("2", "0002-0001"): ("Filament bitti", "warn", {"mode": "empty"}, ["Yuvaya yeni makara takın", "Yazıcı filamenti kendisi çeker", S_STEPS_RESUME]),
    ("2", "0002-0002"): ("Yuva boş", "warn", {"mode": "empty"}, ["Yuvaya makara takın", S_STEPS_RESUME]),
    ("2", "0002-0003"): ("Filament AMS içinde kopmuş olabilir", "warn", {"mode": "tangle"}, ["Makarayı çıkarın, kopan parçayı besleme tüpünden çekin", "Filament ucunu düz kesip yeniden takın", S_STEPS_RESUME]),
    ("2", "0002-0004"): ("Filament kafada kopmuş olabilir", "warn", {"mode": "back", "at": "stuck"}, ["Kafadaki kopuk parçayı çıkarın", "Filamenti yeniden takın", S_STEPS_RESUME]),
    ("2", "0002-0005"): ("Filament bitti, eski filament boşaltılamadı; kafada takılmış olabilir", "warn", {"mode": "empty", "at": "stuck"}, ["Kafada filament kalıp kalmadığına bakın", "Yuvaya yeni makara takın", S_STEPS_RESUME]),
    ("2", "0002-0006"): ("Filament akıtılamadı (boşa baskı algılandı)", "warn", {"at": "clog"}, ["Kesici kolunu bastırıp filamenti kesin", "Filamenti çekip yeniden takın", S_STEPS_RESUME]),
    ("2", "0002-0009"): ("Filament akıtılamadı; ekstruder tıkalı ya da filament ince olabilir", "warn", {"at": "clog"}, ["Nozulu kontrol edin", S_STEPS_RESUME]),
    ("8", "0002-0001"): ("Filament dolanmış ya da takılmış olabilir", "warn", {"mode": "tangle"}, ["Makaradaki filamentin dolanıp düğüm olmadığına bakın", "Makara kenarına sıkışan filamenti kurtarın", "Tüpün aşırı bükülmediğini kontrol edin", S_STEPS_RESUME]),
    ("7", "0001-0001"): ("Filament hız / uzunluk ölçümünde sorun", "warn", {"mode": "jam"}, ["Besleyicideki ölçüm tekerini kontrol edin", S_STEPS_RESUME]),
}
HMS_SYS = [
    (r"^0300-0300-000[12]", ("Kafa soğutma fanı yavaş ya da durdu", "bad", {"at": "stuck"}, ["Fanda tel / döküntü olup olmadığına bakın", "Fan kablosunu kontrol edin"])),
    (r"^0300-0200-0001", ("Nozul ısıtıcısında arıza", "bad", {"at": "stuck"}, ["Kafa kablosunu ve nozulun takılı olduğunu kontrol edin", "Yazıcıyı kapatıp açın"])),
    (r"^0300-0100-0001", ("Tabla ısıtıcısında arıza", "bad", {"bed": "hot"}, ["Tabla kablosunu kontrol edin", "Yazıcıyı kapatıp açın"])),
    (r"^0C00-0300-0003-0008", ("Spagetti hatası olabilir", "warn", {"bed": "spag"}, ["Tablaya bakın", "Baskı iyiyse devam ettirin, değilse iptal edin"])),
    (r"^0C00-0300-0002-001C", ("Nozul tıkanmış olabilir", "warn", {"at": "clog"}, ["Nozulu kontrol edin"])),
    (r"^0C00-0300-0002-000C", ("İlk katman hatalı görünüyor", "warn", {"bed": "layer"}, ["İlk katmana bakın", "İyiyse devam ettirin"])),
]
# kod yokken aşamadan (stg_cur)
STAGE = {
    6: ("Filament bitti", "warn", {"mode": "empty"}, ["Yeni makara takın", S_STEPS_RESUME]),
    16: ("Baskı elle duraklatıldı (yazıcıdan ya da Bambu Handy'den). Hata yok.", "info", {}, ["Hazır olunca devam ettirin"]),
    17: ("Kafanın ön kapağı yerinden çıktı", "warn", {"at": "cover"}, ["Kapağı yerine takın", S_STEPS_RESUME]),
    20: ("Nozul sıcaklığında arıza", "bad", {"at": "stuck"}, ["Kafa kablosunu kontrol edin"]),
    21: ("Tabla sıcaklığında arıza", "bad", {"bed": "hot"}, ["Tabla kablosunu kontrol edin"]),
    23: ("Adım kaçırma oldu", "warn", {"bed": "layer"}, ["Baskıda kayma olup olmadığına bakın", S_STEPS_RESUME]),
    26: ("AMS bağlantısı koptu", "warn", {}, ["AMS kablosunu kontrol edin", S_STEPS_RESUME]),
    27: ("Kafa soğutma fanı yavaş", "bad", {"at": "stuck"}, ["Fanı kontrol edin"]),
    32: ("Nozul filamentle kaplandı", "bad", {"at": "clog"}, ["Nozulu temizleyin"]),
    33: ("Kesici hatası", "warn", {"at": "cut"}, ["Kesici kolunu elle bastırıp bırakın", S_STEPS_RESUME]),
    34: ("İlk katman hatalı görünüyor", "warn", {"bed": "layer"}, ["İlk katmana bakın", "İyiyse devam ettirin"]),
    35: ("Nozul tıkanmış olabilir", "bad", {"at": "clog"}, ["Nozulu kontrol edin"]),
}
GCODE_STAGES = (5, 30)      # M400 duraklatma (dosyaya eklenen): filament değiştirme / parça yerleştirme
LITE_MODELS = ("A1", "A1 mini")


def hms_str(h):
    try:
        a, c = int(h.get("attr") or 0), int(h.get("code") or 0)
    except (TypeError, ValueError, AttributeError):
        return None
    return f"{a >> 16:04X}-{a & 0xFFFF:04X}-{c >> 16:04X}-{c & 0xFFFF:04X}"


def pe_str(e):
    try:
        e = int(e or 0)
    except (TypeError, ValueError):
        return None
    return f"{e >> 16:04X}-{e & 0xFFFF:04X}" if e else None


def _unit(module, model, tray_now):
    """Hangi besleme ünitesi: lite / box / ext ve AMS no (1..4)."""
    m = (module or "").upper()
    if m.endswith("FF") or tray_now == 254:
        return "ext", None
    if m.startswith("12"):
        return "lite", int(m[2:], 16) + 1
    if m.startswith("07"):
        return ("lite" if model in LITE_MODELS else "box"), int(m[2:], 16) + 1
    return ("lite" if model in LITE_MODELS else "box"), None


swap_of = None      # (st, model) → renk değişimi bilgisi; server.py bağlar (renk.swap)


def describe(st, model=""):
    """st: yazıcı durumu (bambu._status satırı). Duraklama / hata yoksa None."""
    state = (st.get("state") or "").upper()
    if state not in ("PAUSE", "FAILED") or not st.get("online"):
        return None
    stg = st.get("stg")
    try:
        stg = int(stg) if stg is not None else None
    except (TypeError, ValueError):
        stg = None
    tray_now = st.get("tray_now")
    pe = pe_str(st.get("error_code"))
    hms = [x for x in (hms_str(h) for h in (st.get("hms") or [])) if x]
    out = {"code": None, "text": None, "level": "warn", "scene": {}, "steps": [], "unit": None, "ams": None, "slot": None, "kind": "err"}
    found = None
    if state == "PAUSE" and stg in GCODE_STAGES and not pe:
        out.update(kind="gcode", level="gc", text="Dosyaya eklenen duraklatmaya gelindi: filamenti değiştirin ya da parçayı (mıknatıs, somun) yerleştirin",
                   steps=["Yeni filamenti takın ya da parçayı yerleştirin", "Nozuldan biraz akıtıp temizleyin", S_STEPS_RESUME],
                   scene={"at": "gcode"}, code="G-code'daki duraklatma")
        found = True
    if not found and pe:
        mod, err = pe.split("-")
        if re.match(r"^(07|12)(0[0-3]|FF)$", mod) and err in AMS_ERR:
            found = AMS_ERR[err]
            out["unit"], out["ams"] = _unit(mod, model, tray_now)
        elif pe in SYS_ERR:
            found = SYS_ERR[pe]
        out["code"] = f"Hata {pe}"
    if not found:
        for h in hms:
            mod, g2, g3, g4 = h.split("-")
            if re.match(r"^(07|12)(0[0-3]|FF)$", mod):
                hit = HMS_AMS.get((g2[0], f"{g3}-{g4}"))
                if hit:
                    found = hit
                    out["unit"], out["ams"] = _unit(mod, model, tray_now)
                    if not mod.endswith("FF"):
                        out["slot"] = int(g2[1], 16) + 1
                    out["code"] = f"HMS {h}"
                    break
            for rx, hit in HMS_SYS:
                if re.match(rx, h):
                    found = hit
                    out["code"] = f"HMS {h}"
                    break
            if found:
                break
    if not found and state == "PAUSE" and stg in STAGE:
        found = STAGE[stg]
    if found is True:
        pass
    elif found:
        text, level, scene, steps = found
        out.update(text=text, level=level, scene=dict(scene), steps=list(steps))
    else:
        unknown = pe or (hms[0] if hms else None)
        if unknown:
            out.update(text="Yazıcı bir hata bildirdi; bu kodun Türkçesi henüz Panel'de yok", level="bad" if state == "FAILED" else "warn",
                       steps=["Yazıcı ekranındaki mesaja bakın", "Koda Bambu sayfasından bakın"], code=out["code"] or f"HMS {unknown}")
        else:
            out.update(kind="user", level="info", text="Baskı duraklatıldı (yazıcıdan ya da Bambu Handy'den). Hata yok.", steps=["Hazır olunca devam ettirin"])
    if out["level"] == "info" and out["kind"] == "err":
        out["kind"] = "user"
    if state == "FAILED":
        out["level"] = "bad"
    # yuva: koddan gelmediyse o an beslenen yuva
    if out["scene"].get("mode") and out["slot"] is None and isinstance(tray_now, int) and tray_now < 254:
        out["slot"] = tray_now % 4 + 1
        if out["ams"] is None:
            out["ams"] = tray_now // 4 + 1
    if out["scene"] and not out["unit"] and (out["scene"].get("mode") or out["scene"].get("at") in ("stuck", "clog", "cut")):
        out["unit"] = "ext" if tray_now == 254 else ("lite" if model in LITE_MODELS else ("box" if st.get("ams") else None))
    if out["unit"] == "box" and model in LITE_MODELS:
        out["unit"] = "lite"
    out["state"] = state
    out["layer"] = st.get("layer")
    out["total_layers"] = st.get("total_layers")
    out["colors"] = slot_colors(st)
    plain = out["kind"] != "err"
    if state == "PAUSE" and plain and swap_of:   # panelden verilen baskıda renk değişimi: hangi makara, hangi yuva
        try:
            out["swap"] = swap_of({**st, "gcode_pause": out["kind"] == "gcode"}, model)
            renk.apply(st, out)
        except Exception as e:  # noqa — bilgi çıkarılamazsa bilinen pencere açılır
            print("Renk değişimi:", e)
    # aynı baskıdaki ikinci duraklatma ayrı uyarıdır: katman da anahtara girer
    key = "|".join(str(x) for x in (st.get("name"), st.get("task"), state, pe or "", ",".join(hms), stg if plain else "", st.get("layer") or "" if plain else ""))
    out["id"] = key
    out["seen"] = key in dismissed       # "Gördüm" denmiş: pencere açılmaz, kuyruk kartında yine görünür
    return out


def slot_colors(st):
    """4 yuvanın rengi: önce baskı dosyasındaki filament renkleri (dosya hangi yuvayı nasıl dilimlediyse),
    yoksa yazıcının AMS'te bildirdiği renk. Bilinmeyen yuva None."""
    out = [None, None, None, None]
    tn = st.get("tray_now") if isinstance(st.get("tray_now"), int) else None
    ams_no = (tn // 4) if tn is not None and tn < 254 else 0
    for u in st.get("ams") or []:
        if u.get("id") == ams_no:
            for t in u.get("trays") or []:
                i = t.get("id")
                if isinstance(i, int) and 0 <= i < 4 and t.get("color"):
                    out[i] = t["color"]
    fc = st.get("file_colors") or {}
    for k, c in fc.items():
        try:
            i = int(k) - 1
        except (TypeError, ValueError):
            continue
        if 0 <= i < 4 and c:
            out[i] = c
    return out


def dismiss(aid):
    dismissed[aid] = time.time()
    for k in [k for k, t in dismissed.items() if time.time() - t > 7 * 86400]:
        dismissed.pop(k, None)
