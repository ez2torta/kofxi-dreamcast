#!/usr/bin/env python3
"""Reemplazo de archivos del filesystem G1ROM (p. ej. música ADX) antes de armar track03. EXPERIMENTAL.

  replace_files(dec, {"ADX0129.ADX": bytes})  ->  nuevo dict de mask-ROM descifradas con esos archivos cambiados
Usa el reempaquetador de src/g1rom_fs.py (sin cambios reproduce la imagen original byte a byte; comprobado). Reordena los archivos de cada
segmento, así que un archivo más grande solo cabe si el segmento tiene espacio libre al final; si no, falla sin escribir nada.
Después comprueba que cada archivo del resultado es el esperado (original o reemplazo).

Utilidades de ADX: adx_ps2_to_arcade (cabecera de PS2 a la de arcade, con loop), adx_resample (reduce la frecuencia; decodifica y remuestrea con ffmpeg) y adx_encode,
adx_v4_to_v3 (solo sin loop) y trim_adx (quita bloques del final y ajusta las muestras).
  python3 -I audio_swap.py ps2-adx --afs KOFXIBGM.AFS --entry 239 --out e239_v3.adx
  python3 -I audio_swap.py trim --in 0440_ADX015E.ADX --remove 860000 --out ADX015E_trim.adx
"""
import argparse, array, importlib.util, math, re, struct, subprocess, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ADX_MAX_SCALE = 0x2000                # multiplicador máximo: el juego lee (guardado & 0x1FFF) + 1
sys.path.insert(0, str(ROOT / "src"))
import g1rom_fs as G       # noqa: E402


def _roms():
    sp = importlib.util.spec_from_file_location("roms", Path(__file__).with_name("roms.py"))
    m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
    return m


def replace_files(dec, files):
    R = _roms()
    mpr = b"".join(dec[m] for m in R.MROMS)
    fs = G.parse_filesystem(mpr)
    by_name = {}
    for e in fs.entries:
        if not e.is_dir and e.name:
            by_name.setdefault(e.name, []).append(e)
    with tempfile.TemporaryDirectory() as d:
        for name, data in files.items():
            if len(by_name.get(name, [])) != 1:
                raise ValueError("%s: %d coincidencias en el filesystem (se espera 1)" % (name, len(by_name.get(name, []))))
            (Path(d) / ("%04d_%s" % (by_name[name][0].index, name))).write_bytes(data)
        new = G.repack(d, fs)
    if len(new) != len(mpr):
        raise ValueError("el reempaquetado cambió el tamaño de la imagen (%d -> %d): los archivos no caben" % (len(mpr), len(new)))
    fs2 = G.parse_filesystem(new)
    if len(fs2.entries) != len(fs.entries):
        raise ValueError("cambió el número de entradas")
    for a, b in zip(fs.entries, fs2.entries):
        if a.is_dir or not a.name:
            continue
        want = files.get(a.name, mpr[a.offset:a.offset + a.size])
        got = new[b.offset:b.offset + b.size]
        if a.name != b.name or got != want or (b.size and b.offset % 0x800):
            raise ValueError("verificación fallida en %s" % a.name)
    # ningún archivo debe cruzar los huecos de banco (0x06000000, 0x0C000000)
    for e in fs2.entries:
        if not e.is_dir and e.size:
            for bnd in (0x06000000, 0x0C000000):
                if e.offset < bnd < e.offset + e.size:
                    raise ValueError("%s cruza el hueco %#x" % (e.name, bnd))
    size = R.MROMS and len(dec[R.MROMS[0]])
    return {m: new[i * size:(i + 1) * size] for i, m in enumerate(R.MROMS)} | {k: v for k, v in dec.items() if k not in R.MROMS}


def file_location(dec, name):
    """(offset plano, tamaño, bytes) de un archivo del filesystem de las mask-ROM descifradas."""
    R = _roms()
    mpr = b"".join(dec[m] for m in R.MROMS)
    es = [e for e in G.parse_filesystem(mpr).entries if not e.is_dir and e.name == name]
    if len(es) != 1:
        raise ValueError("%s: %d coincidencias" % (name, len(es)))
    return es[0].offset, es[0].size, mpr[es[0].offset:es[0].offset + es[0].size]


def flat_to_aw(flat):
    """Offset plano de las mask-ROM -> dirección que ve el juego (cada banco tiene datos hasta 0x06000000 y un hueco de 32 MiB)."""
    if flat >= 0x0C000000:
        return flat + 0x04000000
    return flat + 0x02000000 if flat >= 0x06000000 else flat


def toggle_plan(dec, name, variants):
    """Plan de un archivo con copias alternativas elegibles en el menú.
    Devuelve ({name: bytes}, extras, S): el archivo en su sitio (el original relleno con ceros hasta S) y las variantes rellenas hasta S,
    donde S = el mayor tamaño redondeado a sectores. El record guarda un solo tamaño, por eso todas miden lo mismo."""
    _, _, orig = file_location(dec, name)
    S = -(-max(len(v) for v in [orig] + list(variants)) // 0x800) * 0x800
    pad = lambda b: bytes(b) + bytes(S - len(b))
    return {name: pad(orig)}, [pad(v) for v in variants], S


# ---------------------------------------------------------------- ADX
def adx_info(b):
    if b[:2] != b"\x80\x00":
        raise ValueError("no es ADX")
    off = struct.unpack(">H", b[2:4])[0] + 4
    ch, ns = b[7], struct.unpack(">I", b[12:16])[0]
    return {"off": off, "ch": ch, "sr": struct.unpack(">I", b[8:12])[0], "ns": ns, "ver": b[0x12]}


def adx_v4_to_v3(b):
    """Cabecera v4 (PS2) -> v3 (arcade). Solo sin loop: exige que la zona de loop esté a cero y que '(c)CRI' cierre la cabecera."""
    i = adx_info(b)
    if i["ver"] != 4:
        raise ValueError("se esperaba ADX v4")
    cr = i["off"] - 6
    if b[cr:i["off"]] != b"(c)CRI" or any(b[0x14:cr]) or b[0x13] != 0:
        raise ValueError("cabecera v4 con datos de loop u otra forma: no se convierte")
    hdr = bytearray(b[:0x12]) + b"\x03\x00" + bytes(10) + b"(c)CRI"
    hdr[2:4] = struct.pack(">H", len(hdr) - 4)
    return bytes(hdr) + b[i["off"]:]


def adx_ps2_to_arcade(b):
    """ADX de PS2 (v4) -> ADX de arcade (v3), con o sin loop.
    - Con bloque de loop (cabecera > 0x3E): se conserva el tamaño de cabecera, así los puntos de loop (bytes absolutos, alineados a sector)
      siguen valiendo. El bloque de 24 bytes de v4 (0x20..0x37) pasa a v3 (0x14..0x2B).
    - Cabecera mínima (sin loop): cabecera v3 de 0x24 bytes como la del opening arcade.
    Se descartan los valores de historial del decodificador de v4 (0x14..0x1F; son de ±6 muestras) y el relleno del AFS tras el cierre del flujo."""
    i = adx_info(b)
    if i["ver"] == 3:
        return bytes(b)
    if i["ver"] != 4 or b[0x13] != 0:
        raise ValueError("se esperaba ADX v4 sin flags")
    off = i["off"]
    if b[off - 6:off] != b"(c)CRI":
        raise ValueError("falta '(c)CRI' al final de la cabecera")
    block = 18 * i["ch"]
    end = off + -(-i["ns"] // 32) * block
    if off - 6 <= 0x38:
        hdr = bytearray(b[:0x12]) + b"\x03\x00" + bytes(10) + b"(c)CRI"
        hdr[2:4] = struct.pack(">H", len(hdr) - 4)
        off_new = len(hdr)
    else:
        if any(b[0x38:off - 6]):
            raise ValueError("cabecera v4 con datos desconocidos")
        en, ss, sb, es, eb = struct.unpack_from(">IIIII", b, 0x24)
        if en not in (0, 1) or (en and not (ss % 32 == 0 and sb == off + ss // 32 * block and es <= i["ns"] and eb == off + -(-es // 32) * block)):
            raise ValueError("loop incoherente con la cabecera (inicio %#x byte %#x)" % (ss, sb))
        hdr = bytearray(b[:off])
        hdr[0x12] = 3
        hdr[0x14:0x2C] = b[0x20:0x38]
        hdr[0x2C:0x38] = bytes(12)
    stop = bytes(b[end:end + 4])
    if stop[:2] != b"\x80\x01":
        raise ValueError("falta el cierre del flujo")
    n_stop = 4 + struct.unpack(">H", stop[2:])[0]
    return bytes(hdr) + bytes(b[off:end]) + bytes(b[end:end + n_stop])


def adx_loop(b):
    """(muestra de inicio, muestra de fin) del loop de un ADX v3, o None si no tiene."""
    i = adx_info(b)
    if i["ver"] != 3:
        raise ValueError("se esperaba ADX v3")
    if i["off"] - 6 < 0x2C:
        return None
    en, ss, _, es, _ = struct.unpack_from(">IIIII", b, 0x18)
    return (ss, es) if en == 1 else None


def _ffmpeg(args, data):
    r = subprocess.run(["ffmpeg", "-v", "error", "-nostdin"] + args, input=data, capture_output=True)
    if r.returncode or not r.stdout:
        raise ValueError("ffmpeg falló: %s" % r.stderr.decode(errors="replace")[-400:])
    return r.stdout


def adx_pcm(b):
    """PCM s16le entrelazado de un ADX, con exactamente las muestras que declara la cabecera."""
    i = adx_info(b)
    n = i["ns"] * i["ch"] * 2
    return _ffmpeg(["-f", "adx", "-i", "pipe:0", "-f", "s16le", "pipe:1"], bytes(b))[:n].ljust(n, b"\0")


def pcm_resample(pcm, ch, sr, rate):
    raw = ["-f", "s16le", "-ar", str(sr), "-ac", str(ch), "-i", "pipe:0"]
    return _ffmpeg(raw + ["-af", "aresample=%d:filter_size=64:cutoff=0.97" % rate, "-f", "s16le", "pipe:1"], pcm)


def pcm_loudness(pcm, ch, rate):
    """Sonoridad integrada (LUFS, EBU R128) de un PCM s16le."""
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostdin", "-nostats", "-f", "s16le", "-ar", str(rate), "-ac", str(ch), "-i", "pipe:0",
                        "-af", "ebur128=framelog=quiet", "-f", "null", "-"], input=pcm, capture_output=True)
    m = re.search(r"Summary:.*?I:\s+(-?[\d.]+) LUFS", r.stderr.decode(errors="replace"), re.S)
    if r.returncode or not m:
        raise ValueError("ffmpeg no midió la sonoridad: %s" % r.stderr.decode(errors="replace")[-400:])
    return float(m.group(1))


def pcm_gain_db(pcm, ch, rate, db):
    """Sube (o baja) el volumen `db` dB antes de codificar. Sin limitador: lo que pase de 0 dBFS se recorta al convertir a s16."""
    raw = ["-f", "s16le", "-ar", str(rate), "-ac", str(ch), "-i", "pipe:0"]
    return _ffmpeg(raw + ["-af", "volume=%.3fdB:precision=float" % db, "-f", "s16le", "pipe:1"], pcm)[:len(pcm)].ljust(len(pcm), b"\0")


def pcm_compress(pcm, ch, rate, makeup_db, threshold_db=-20.0, ratio=2.5):
    """Compresor suave (sin limitador): atenúa lo que pasa de `threshold_db` con `ratio` y luego sube `makeup_db`. Sin retardo (no hay lookahead)."""
    raw = ["-f", "s16le", "-ar", str(rate), "-ac", str(ch), "-i", "pipe:0"]
    af = "acompressor=threshold=%.6f:ratio=%.2f:attack=5:release=100:knee=6:makeup=%.6f" % (
        10 ** (threshold_db / 20), ratio, 10 ** (makeup_db / 20))
    return _ffmpeg(raw + ["-af", af, "-f", "s16le", "pipe:1"], pcm)[:len(pcm)].ljust(len(pcm), b"\0")


def make_process(spec, lufs_rise=3.0):
    """Proceso de volumen para el arrange antes del ADX. spec: 'none' | 'gain:<dB>' (p. ej. 'gain:3') | 'comp' (compresor suave).
    'comp' ajusta el maquillaje para subir `lufs_rise` LUFS la sonoridad de cada pista (así se compara con 'gain:3')."""
    if spec in (None, "", "none"):
        return None
    if spec.startswith("gain:"):
        db = float(spec[5:])
        return lambda pcm, ch, rate: pcm_gain_db(pcm, ch, rate, db)
    if spec == "comp":
        def proc(pcm, ch, rate):
            target = pcm_loudness(pcm, ch, rate) + lufs_rise
            makeup = lufs_rise
            for _ in range(4):
                out = pcm_compress(pcm, ch, rate, makeup)
                got = pcm_loudness(out, ch, rate)
                if abs(target - got) <= 0.25:
                    break
                makeup += target - got
            return out
        return proc
    raise ValueError("proceso desconocido: %r (none | gain:<dB> | comp)" % spec)


def adx_coefs(rate, cutoff=500):
    """Coeficientes en 1/4096, truncados como la rutina del juego (0x8C033CC0 usa ftrc)."""
    a = math.sqrt(2) - math.cos(2 * math.pi * cutoff / rate)
    b = math.sqrt(2) - 1
    c = (a - math.sqrt((a + b) * (a - b))) / b
    return int(c * 8192), int(-(c * c) * 4096)


def adx_decode_game(b, first=0, blocks=None):
    """Modelo del decodificador ADX del juego (SH-4 con FPU, 0x8C059BD8 mono y 0x8C059CF0 estéreo): multiplicador = (guardado & 0x1FFF) + 1,
    predicción en coma flotante, historial SIN saturar dentro de cada llamada (se modela todo el flujo como una sola) y salida saturada.
    Devuelve (array 'h' entrelazado, muestras cuyo valor reconstruido sale del rango de 16 bits)."""
    i = adx_info(b)
    ch = i["ch"]
    c0, c1 = (c / 4096 for c in adx_coefs(i["sr"]))
    n = -(-i["ns"] // 32) - first if blocks is None else blocks
    out = array.array("h", bytes(n * 32 * ch * 2))
    over = 0
    for k in range(ch):
        s1 = s2 = 0.0
        at = k
        for f in range(first, first + n):
            o = i["off"] + (f * ch + k) * 18
            scale = (int.from_bytes(b[o:o + 2], "big") & 0x1FFF) + 1
            for byte in b[o + 2:o + 18]:
                for d in (byte >> 4, byte & 15):
                    r = c0 * s1 + c1 * s2 + scale * (d - 16 if d > 7 else d)
                    s2, s1 = s1, r
                    if r >= 32768 or r < -32768:
                        over += 1
                        out[at] = 32767 if r > 0 else -32768
                    else:
                        out[at] = math.floor(r)
                    at += ch
    return out, over


def adx_encode(pcm, ch, rate):
    """Bloques ADX (4 bits, 32 muestras) de un PCM s16le entrelazado cuya longitud es múltiplo de 32 muestras por canal.
    Codifica en lazo cerrado contra el decodificador del juego (adx_decode_game): coeficientes truncados, predicción en coma flotante y
    multiplicador = guardado + 1 hasta 0x2000 (el juego aplica la máscara 0x1FFF). El juego no satura su historial y otros decodificadores
    sí, así que nunca se elige un valor reconstruido fuera del rango de 16 bits: todos decodifican lo mismo."""
    c0, c1 = (c / 4096 for c in adx_coefs(rate))
    x = array.array("h", pcm)
    if sys.byteorder == "big":
        x.byteswap()
    if len(x) % (32 * ch):
        raise ValueError("el PCM debe medir bloques enteros")
    out = bytearray()
    hist = [(0.0, 0.0)] * ch
    for base in range(0, len(x), 32 * ch):
        for k in range(ch):
            blk = x[base + k:base + 32 * ch:ch]
            s1, s2 = hist[k]
            hi = lo = 0
            p1, p2 = s1, s2
            for v in blk:                                   # estimación de la escala con la señal original como historia
                d = v - (c0 * p1 + c1 * p2)
                if d > hi:
                    hi = d
                elif d < lo:
                    lo = d
                p2, p1 = p1, v
            first = min(max(math.ceil(hi / 7), math.ceil(-lo / 8), 1), ADX_MAX_SCALE)
            best = None
            # el ruido de cuantización puede pedir una escala algo mayor; la máxima siempre es válida y queda de reserva
            for scale in (first, first + (first >> 2) + 1, ADX_MAX_SCALE):
                if scale == ADX_MAX_SCALE and best is not None and first < ADX_MAX_SCALE:
                    break
                scale = min(scale, ADX_MAX_SCALE)
                a1, a2, err, nib = s1, s2, 0.0, []
                for v in blk:
                    pred = c0 * a1 + c1 * a2
                    d = math.floor((v - pred) / scale + 0.5)
                    d = 7 if d > 7 else -8 if d < -8 else d
                    r = pred + d * scale
                    while r > 32767 and d > -8:
                        d -= 1
                        r -= scale
                    while r < -32768 and d < 7:
                        d += 1
                        r += scale
                    if r > 32767 or r < -32768:
                        break
                    err += (v - r) * (v - r)
                    nib.append(d & 15)
                    a2, a1 = a1, r
                else:
                    if best is None or err < best[0]:
                        best = (err, scale, nib, a1, a2)
            _, scale, nib, a1, a2 = best
            hist[k] = (a1, a2)
            out += (scale - 1).to_bytes(2, "big")
            out += bytes((nib[i] << 4) | nib[i + 1] for i in range(0, 32, 2))
    return bytes(out)


def adx_resample(b, rate=24000, process=None):
    """ADX (v3, o v4 de PS2) -> ADX v3 a `rate` Hz (divisor entero de la frecuencia original), mismo número de canales. Segunda compresión:
    decodifica y remuestrea con ffmpeg y vuelve a codificar con adx_encode; la cabecera (con el loop) se arma aquí.
    Loop: inicio y fin se dividen por la razón; si el inicio no cae en un bloque de 32 muestras se antepone silencio (< 32 muestras), y la
    cabecera se alarga para que el byte de inicio quede alineado a sector (0x800), como en los ADX del arcade.
    process: función (pcm, ch, rate) -> pcm que cambia el volumen antes de codificar (ver make_process); None = sin tocar el volumen."""
    src = adx_ps2_to_arcade(b)
    i = adx_info(src)
    ch, sr, ns = i["ch"], i["sr"], i["ns"]
    if sr % rate or sr <= rate:
        raise ValueError("solo se reduce por una razón entera (%d -> %d Hz)" % (sr, rate))
    k, block, frame = sr // rate, 18 * ch, 2 * ch
    loop = adx_loop(src)
    n_new = -(-ns // k)
    pcm = pcm_resample(adx_pcm(src), ch, sr, rate)[:n_new * frame].ljust(n_new * frame, b"\0")
    if process is not None:
        pcm = process(pcm, ch, rate)
    pad = 0
    if loop:
        pad = -(loop[0] // k) % 32
    pcm = bytes(pad * frame) + pcm
    total = pad + n_new
    nb = -(-total // 32)
    data = adx_encode(pcm.ljust(nb * 32 * frame, b"\0"), ch, rate)
    fixed = bytearray(b"\x80\x00\x00\x00\x03\x12\x04" + bytes([ch])) + struct.pack(">II", rate, total) + b"\x01\xf4\x03\x00"
    if loop:
        ls, le = pad + loop[0] // k, pad + loop[1] // k
        rel = ls // 32 * block
        off = 0x800 - rel % 0x800
        if off < 0x38:
            off += 0x800
        align = min(31, struct.unpack_from(">H", src, 0x14)[0] // k + pad)
        hdr = fixed + struct.pack(">HHIIIII", align, 1, 1, ls, off + rel, le, off + -(-le // 32) * block)
        hdr += bytes(off - 6 - len(hdr)) + b"(c)CRI"
    else:
        hdr = fixed + bytes(10) + b"(c)CRI"
    hdr[2:4] = struct.pack(">H", len(hdr) - 4)
    return bytes(hdr) + data + b"\x80\x01\x00\x0e" + bytes(14)


def trim_adx(b, remove_bytes):
    """Quita bloques enteros del final (conserva el cierre del archivo) y ajusta el total de muestras. Solo ADX sin loop."""
    i = adx_info(b)
    block = 18 * i["ch"]
    n = -(-i["ns"] // 32)
    if i["off"] + n * block > len(b):
        raise ValueError("el archivo es más corto de lo que dice la cabecera")
    k = -(-remove_bytes // block)
    if k >= n:
        raise ValueError("se pide quitar más de lo que hay")
    hdr = bytearray(b[:i["off"]])
    hdr[12:16] = struct.pack(">I", (n - k) * 32)
    return bytes(hdr) + b[i["off"]:i["off"] + (n - k) * block] + b[i["off"] + n * block:]


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("ps2-adx"); p.add_argument("--afs", required=True); p.add_argument("--entry", type=int, required=True); p.add_argument("--out", required=True)
    t = sub.add_parser("trim"); t.add_argument("--in", dest="src", required=True); t.add_argument("--remove", type=int, required=True); t.add_argument("--out", required=True)
    a = ap.parse_args()
    if a.cmd == "ps2-adx":
        with open(a.afs, "rb") as f:
            f.read(4); n = struct.unpack("<I", f.read(4))[0]
            tab = f.read(8 * n)
            o, s = struct.unpack("<II", tab[a.entry * 8:a.entry * 8 + 8])
            f.seek(o); b = f.read(s)
        out = adx_v4_to_v3(b)
    else:
        out = trim_adx(Path(a.src).read_bytes(), a.remove)
    Path(a.out).write_bytes(out)
    print(a.out, len(out), "B", adx_info(out))


if __name__ == "__main__":
    main()
