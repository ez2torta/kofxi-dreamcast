"""layer_build_table (C) vs el modelo de referencia layer.remap_raw (Python), exhaustivo en u16.

Uso: gcc -o /tmp/test_apply dreamcast/loader/test_apply.c && python3 -I dreamcast/loader/test_builder.py /tmp/test_apply
"""
import importlib.util, random, subprocess, sys
from pathlib import Path

here = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("layer", here.parent / "button-layer" / "layer.py")
L = importlib.util.module_from_spec(spec); spec.loader.exec_module(L)
BTN = ["A", "B", "X", "Y", "C", "Z"]
FUNCS = ["LP", "HP", "LK", "HK", "E", "NONE"]
DEF = 6
exe = sys.argv[1]


def c_table(fn):
    out = subprocess.check_output([exe, "table"] + [str(x) for x in fn], text=True).strip()
    return bytes.fromhex(out)


def py_table(fn):
    lay = {b: FUNCS[f] for b, f in zip(BTN, fn) if f != DEF}
    return L.table_for(lay)


def check(fn):
    ct, pt = c_table(fn), py_table(fn)
    # El modelo no depende del orden de pares: se comprueba el comportamiento, no los bytes.
    for raw in range(0x10000):
        assert L.remap_raw(raw, ct) == L.remap_raw(raw, pt), (fn, hex(raw))
    return ct == pt


random.seed(7)
cases = [[DEF] * 6, [2, 3, 0, 1, 4, DEF], [0, 1, 2, 3, 4, 4], [5] * 6, [4, 5, 5, 5, 5, 5]]
cases += [[random.randint(0, DEF) for _ in BTN] for _ in range(12)]
same = sum(check(c) for c in cases)
print("OK: %d layouts, comportamiento idéntico en 65536 valores cada uno (%d con bytes idénticos)" % (len(cases), same))


# --- cheats: la imagen que parchea C debe ser idéntica a la que arma layer.py (para todas las máscaras) ---
import os, struct, tempfile
img = bytearray(L.PAYLOAD_LEN)
off = lambda a: a - L.LOAD_BASE
img[off(L.HOOK_ADDR):off(L.HOOK_ADDR) + 6] = L.HOOK_ORIG
img[off(L.HOOK_POOL):off(L.HOOK_POOL) + 4] = bytes.fromhex("0000ffff")
for a, orig_lit in L.TRIG_LITERALS.items():                  # literales de gatillo de fábrica
    img[off(a):off(a) + 4] = orig_lit
names = L.MENU
tmp = tempfile.mkdtemp()
src = os.path.join(tmp, "in.bin"); open(src, "wb").write(img)
n = len(L.CHEATS)
ok = 0
for mask in range(1 << n):
    for pr in ((0, 1), (2, 0), (3, 2)):
        out = os.path.join(tmp, "out.bin")
        subprocess.check_output([exe, "patch", src, out, str(pr[0]), str(pr[1]), str(mask)])
        exp = bytearray(img)
        lay = {0: L.LAYOUTS[names[pr[0]]], 1: L.LAYOUTS[names[pr[1]]]}
        for a, d in L.build_patches(lay, mask).items():
            exp[off(a):off(a) + len(d)] = d
        got = open(out, "rb").read()
        if mask == 0:       # sin cheats, C y Python escriben las tablas 0 y 1 igual; las 2 y 3 quedan en ceros en ambos
            pass
        assert got == bytes(exp), "máscara %#x presets %s: C y layer.py difieren" % (mask, pr)
        ok += 1
print("OK: %d combinaciones máscara x presets: C == layer.py (cheats incluidos)" % ok)

# --- el C rechaza sin escribir si algo de lo que va a pisar no es lo esperado ---
def must_reject(bad, what, mask=0b11):
    p_in = os.path.join(tmp, "bad_in.bin"); p_out = os.path.join(tmp, "bad_out.bin")
    open(p_in, "wb").write(bad)
    r = subprocess.run([exe, "patch", p_in, p_out, "0", "1", str(mask)], capture_output=True)
    assert r.returncode == 1, what + ": debía rechazarse"
    assert open(p_out, "rb").read() == bytes(bad), what + ": escribió algo pese a rechazar"
for a in L.TRIG_LITERALS:                                      # un literal de gatillo distinto
    bad = bytearray(img); bad[off(a)] ^= 1
    must_reject(bad, "literal de gatillo %#x" % a)
bad = bytearray(img); bad[off(L.STUB_ADDR) + 7] = 1; must_reject(bad, "zona del stub no vacía")
bad = bytearray(img); bad[off(L.CHEAT_ADDR) + 7] = 1; must_reject(bad, "zona de cheats no vacía")
bad = bytearray(img); bad[off(L.CHEAT_ADDR) + 7] = 1       # sin cheats la zona de cheats no se toca ni se exige vacía
open(os.path.join(tmp, "nc.bin"), "wb").write(bad)
assert subprocess.run([exe, "patch", os.path.join(tmp, "nc.bin"), os.path.join(tmp, "nc_out.bin"), "0", "1", "0"], capture_output=True).returncode == 0
print("OK: el C rechaza sin escribir ante literales de gatillo o zonas distintas de lo esperado")


# --- toggle de la música: solo escribe sel si el bloque del driver propio está como lo deja el builder ---
import struct
iblk = L.LOAD_BASE and 0x8C03F1B0 - L.LOAD_BASE
def intro_img(**kw):
    x = bytearray(img)
    w = dict(magic=0x52544E49, sel=0, lo=160146, hi=196000, b1=35854, b2=0); w.update(kw)      # lo/hi en sectores; delta2 no se usa
    struct.pack_into("<6I", x, iblk, w["magic"], w["sel"], w["lo"], w["hi"], w["b1"], w["b2"])
    return x
def run_intro(x, sel):
    pi, po = os.path.join(tmp, "i_in.bin"), os.path.join(tmp, "i_out.bin")
    open(pi, "wb").write(x)
    r = subprocess.run([exe, "intro", pi, po, str(sel)], capture_output=True)
    return r.returncode, open(po, "rb").read()
for sel in (0, 1):
    rc, out = run_intro(intro_img(), sel)
    exp = intro_img(sel=sel)
    assert rc == 0 and out == bytes(exp), "intro sel=%d" % sel
for what, bad in (("magic", intro_img(magic=0)), ("sel previo", intro_img(sel=1)), ("lo vacío", intro_img(lo=0)),
                  ("hi <= lo", intro_img(hi=160146)), ("delta1 vacío", intro_img(b1=0))):
    rc, out = run_intro(bad, 1)
    assert rc == 1 and out == bytes(bad), "intro: %s debía rechazarse sin escribir" % what
for sel in (2, 3, -1):
    rc, out = run_intro(intro_img(), sel)
    assert rc == 1 and out == bytes(intro_img()), "intro sel=%d fuera de rango" % sel
rc, out = run_intro(img, 0)                                      # imagen sin el bloque (driver de megavolt): ni siquiera sel 0 pasa la validación
assert rc == 1
print("OK: apply_intro valida el bloque del driver propio y solo escribe sel (2 selecciones, 9 rechazos)")


# --- Mad Gear (+ rematch v11): el C debe dar la imagen Mad Gear real y no pisar nada de la capa ---
import os
orig_dir = os.environ.get("KOFXI_ORIG_DIR", "KOF XI GDI - capa botones (P1 alt, P2 stick)")
mg_dir = os.environ.get("KOFXI_MADGEAR_DIR", "kofxi_madgear_gdi")
if not ((here / "madgear_data.h").exists() and (here / "gen_madgear_data.py").exists()):
    print("OMITIDO: Mad Gear (no está incluido en este repositorio)")
elif not (Path(orig_dir, "track04.iso").exists() and Path(mg_dir, "track04.iso").exists()):
    print("OMITIDO: Mad Gear (faltan %s o %s; no están versionados)" % (orig_dir, mg_dir))
else:
    gspec = importlib.util.spec_from_file_location("gen_madgear_data", here / "gen_madgear_data.py")
    G = importlib.util.module_from_spec(gspec); gspec.loader.exec_module(G)
    orig, mg, runs = G.build(orig_dir, mg_dir)
    chk = subprocess.run([sys.executable, "-I", str(here / "gen_madgear_data.py"), "--original", orig_dir, "--madgear", mg_dir,
                          "--check", str(here / "madgear_data.h")], capture_output=True, text=True)
    assert chk.returncode == 0, "madgear_data.h no coincide con las imágenes: " + chk.stdout + chk.stderr
    P = L.PAYLOAD_LEN
    src2 = os.path.join(tmp, "orig.bin"); open(src2, "wb").write(orig[:P])
    out2 = os.path.join(tmp, "mg.bin")
    assert subprocess.run([exe, "madgear", src2, out2], capture_output=True).returncode == 0
    assert open(out2, "rb").read() == bytes(mg[:P]), "apply_madgear (C) no da Mad Gear + v11"
    # una base ya parcheada o distinta se rechaza sin escribir
    r = subprocess.run([exe, "madgear", out2, os.path.join(tmp, "x.bin")], capture_output=True)
    assert r.returncode == 1 and open(os.path.join(tmp, "x.bin"), "rb").read() == open(out2, "rb").read()
    # los tramos no solapan con nada de lo que escribe la capa (con cheats, para todos los puertos)
    layer_ranges = [(a, a + len(d)) for a, d in L.build_patches({0: L.LAYOUTS["japan"], 1: L.LAYOUTS["chile"]}, (1 << n) - 1).items()]
    for s, e in runs:
        for a, b in layer_ranges:
            assert not (L.LOAD_BASE + s < b and a <= L.LOAD_BASE + e), "tramo Mad Gear %#x solapa con la capa %#x" % (L.LOAD_BASE + s, a)
    # Mad Gear + capa: el C coincide con Mad Gear (Python) + layer.build_patches
    okm = 0
    for mask in (0, 0b101, (1 << n) - 1):
        for pr in ((0, 1), (3, 2)):
            out3 = os.path.join(tmp, "mgl.bin")
            r = subprocess.run([exe, "patch", src2, out3, str(pr[0]), str(pr[1]), str(mask), "mg"], capture_output=True)
            assert r.returncode == 0, r.stdout
            exp = bytearray(mg[:P])
            lay = {0: L.LAYOUTS[names[pr[0]]], 1: L.LAYOUTS[names[pr[1]]]}
            for a, d in L.build_patches(lay, mask).items():
                exp[a - L.LOAD_BASE:a - L.LOAD_BASE + len(d)] = d
            assert open(out3, "rb").read() == bytes(exp), "Mad Gear + capa difiere (máscara %#x, presets %s)" % (mask, pr)
            okm += 1
    print("OK: Mad Gear (%d tramos, %d B): C == imagen real, rechaza bases ya parcheadas, sin solapes, y %d combinaciones con la capa idénticas a Python"
          % (len(runs), sum(e - s + 1 for s, e in runs), okm))
