"""
Tabla ısısı: dilimlenmiş dosyadaki (G-code) ısı komutları okunur, panelden verilen değerle değiştirilir.

Saklanan dosyanın aslına dokunulmaz; değişiklik yalnız yazıcıya giden kopyaya yazılır (kuyruk._do_send).
M140 / M190 dışındaki komutlar, kapatma (S0) ve ısıtma sırasındaki ara değerler olduğu gibi kalır.
"""
import hashlib
import io
import re
import zipfile

_RX = re.compile(rb"^(?:(; ?CHANGE_LAYER\b)|([ \t]*M1([49])0\b[^;\r\n]*?[SR])([0-9]+(?:\.[0-9]+)?))", re.M)
LOW = 25
HIGH = {"A1 mini": 80}
HIGH_DEF = 100


def limits(model):
    return LOW, HIGH.get(model, HIGH_DEF)


def _chunks(f):
    """Satır ortasından bölünmeyen parçalar."""
    tail = b""
    while True:
        buf = f.read(1 << 20)
        part = tail + buf
        if not buf:
            if part:
                yield part
            return
        cut = part.rfind(b"\n") + 1
        part, tail = part[:cut], part[cut:]
        if part:
            yield part


def scan(z, name):
    """{'a': ilk katman, 'b': sonraki katmanlar | None (dosyada ayrı komut yok)}; okunamazsa {}."""
    layer, wait, first, rest = 0, None, None, None
    with z.open(name) as f:
        for part in _chunks(f):
            for m in _RX.finditer(part):
                if m.group(1):
                    layer += 1
                    continue
                v = float(m.group(4))
                if v <= 0:
                    continue
                if layer < 2:
                    first = v
                    if m.group(3) == b"9":
                        wait = v
                elif rest is None:
                    rest = v
    a = wait if wait is not None else first
    if a is None or not layer:
        return {}
    return {"a": round(a), "b": None if rest is None else round(rest)}


def patch(data, plate, old, new):
    """data (.gcode.3mf) içindeki ısıları old → new çevirir; G-code'un .md5 dosyası da yenilenir. Yeni dosyayı döndürür."""
    src = zipfile.ZipFile(io.BytesIO(data))
    names = {n.lower(): n for n in src.namelist()}
    gname = names.get(f"metadata/plate_{plate}.gcode")
    if not gname:
        raise ValueError("Dosyada G-code bulunamadı")
    mname = names.get(f"metadata/plate_{plate}.gcode.md5")
    st = {"layer": 0}

    def sub(m):
        if m.group(1):
            st["layer"] += 1
            return m.group(0)
        k = "a" if st["layer"] < 2 else "b"
        v = round(float(m.group(4)))
        if v <= 0 or old.get(k) is None or v != old[k] or new.get(k) is None:
            return m.group(0)
        return m.group(2) + str(int(new[k])).encode()

    def info(i):
        n = zipfile.ZipInfo(i.filename, i.date_time)
        n.compress_type, n.external_attr = i.compress_type, i.external_attr
        return n
    out, h = io.BytesIO(), hashlib.md5()
    with zipfile.ZipFile(out, "w") as dst:
        for i in src.infolist():
            if i.filename == mname:
                continue
            if i.filename != gname:
                dst.writestr(info(i), src.read(i))
                continue
            with src.open(i) as f, dst.open(info(i), "w") as g:
                for part in _chunks(f):
                    part = _RX.sub(sub, part)
                    h.update(part)
                    g.write(part)
        if mname:
            v = src.read(mname).decode("ascii", "ignore")
            d = h.hexdigest()
            dst.writestr(info(src.getinfo(mname)), d if v.strip() and v.strip() == v.strip().lower() else d.upper())
    res = out.getvalue()
    got = scan(zipfile.ZipFile(io.BytesIO(res)), gname)
    want = {"a": new["a"], "b": None if old.get("b") is None else new["b"]}
    if got != want:
        raise ValueError("Tabla ısısı dosyaya yazılamadı")
    return res
