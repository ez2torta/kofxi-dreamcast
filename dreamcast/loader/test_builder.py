"""layer_build_table / apply_layer (C) vs el modelo de referencia layer.py, exhaustivo en u16.

Cubre los predefinidos del menú y los slots CUSTOM, donde cualquier botón admite cualquier función (hotkeys y moneda incluidas).

Uso: gcc -o /tmp/test_apply dreamcast/loader/test_apply.c && python3 -I dreamcast/loader/test_builder.py /tmp/test_apply
"""
import importlib.util, os, random, struct, subprocess, sys, tempfile
from pathlib import Path

here = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("layer", here.parent / "button-layer" / "layer.py")
L = importlib.util.module_from_spec(spec); spec.loader.exec_module(L)
BTN = ["A", "B", "X", "Y", "C", "Z"]
FUNCS = ["LP", "HP", "LK", "HK", "E", "HP+LP", "HK+LK", "LP+LK", "HP+HK", "COIN", "NONE"]
DEF, COIN, NONE = 11, 9, 10
STOCK = [DEF] * 6
exe = sys.argv[1]


def py_lay(fn):
    """La asignación que arma el loader."""
    return {b: FUNCS[f] for b, f in zip(BTN, fn) if f != DEF}


def c_table(fn):
    out = subprocess.check_output([exe, "table"] + [str(x) for x in fn], text=True).strip()
    return bytes.fromhex(out)


def py_table(fn):
    return L.table_for(py_lay(fn))         # sin asignaciones: tabla en ceros = pasa todo


def check(fn):
    ct, pt = c_table(fn), py_table(fn)
    assert L.table_has_coin(ct) == (COIN in fn), fn
    # El modelo no depende del orden de pares: se comprueba el comportamiento, no los bytes.
    for raw in range(0x10000):
        assert L.remap_raw(raw, ct) == L.remap_raw(raw, pt), (fn, hex(raw))
    return ct == pt


random.seed(7)
cases = [STOCK, [2, 3, 0, 1, 4, DEF], [0, 1, 2, 3, 4, 4], [NONE] * 6, [2, 3, 0, 1, 4, COIN], [COIN] * 6, [DEF] * 5 + [COIN], [5, 6, 7, 8, COIN, 4]]
cases += [[random.randint(0, DEF) for _ in BTN] for _ in range(12)]
same = sum(check(c) for c in cases)
print("OK: %d asignaciones comportamiento idéntico en 65536 valores cada una (%d con bytes idénticos)" % (len(cases), same))

# --- imagen mínima del juego: gancho, literales de gatillo y el sitio de la moneda del port ---
off = lambda a: a - L.LOAD_BASE
POOL = 0x8C0F4C24
def put(buf, a, data):
    buf[off(a):off(a) + len(data)] = data
img = bytearray(L.PAYLOAD_LEN)
put(img, L.HOOK_ADDR, L.HOOK_ORIG)
put(img, L.HOOK_POOL, bytes.fromhex("0000ffff"))
for a, orig_lit in L.TRIG_LITERALS.items():                  # literales de gatillo de fábrica
    put(img, a, orig_lit)
put(img, L.LIMIT_ADDR - len(L.LIMIT_STUB), L.LIMIT_STUB)     # la función anulada donde va el limitador de moneda
img0 = bytes(img)                                            # sin el sitio de la moneda (el loader debe rechazarla)
put(img, L.COIN_INSN - 2, struct.pack("<H", 0xD100 | (POOL - ((L.COIN_INSN - 2 + 4) & ~3)) // 4))
put(img, L.COIN_INSN, L.COIN_INSN_DC)
put(img, POOL, struct.pack("<I", L.COIN_REG))
tmp = tempfile.mkdtemp()
src = os.path.join(tmp, "in.bin"); open(src, "wb").write(img)
n = len(L.CHEATS)


def c_patchfn(src_path, fn1, fn2, mask=0, mg=False, out=None):
    out = out or os.path.join(tmp, "out.bin")
    if os.path.exists(out): os.remove(out)
    r = subprocess.run([exe, "patchfn", src_path, out, str(mask)] + [str(x) for x in fn1 + fn2] + (["mg"] if mg else []), capture_output=True)
    return r.returncode, open(out, "rb").read() if os.path.exists(out) else None


# --- la imagen que parchea C debe ser idéntica a la que arma layer.py (todas las máscaras de cheats) ---
JAPAN = [2, 3, 0, 1, 4, 4]       # A=LK B=HK X=LP Y=HP C=E Z=E
FAB = [DEF] * 5 + [COIN]         # slot CUSTOM con Z (y L) como moneda
LAY_CASES = ((STOCK, STOCK), (FAB, FAB), ([5, 6, 7, 8, COIN, NONE], JAPAN))
ok = 0
for mask in range(1 << n):
    for fn1, fn2 in LAY_CASES:
        rc, got = c_patchfn(src, fn1, fn2, mask)
        assert rc == 0, (fn1, fn2, mask)
        exp = bytearray(img)
        for a, d in L.build_patches({0: py_lay(fn1), 1: py_lay(fn2)}, mask, POOL).items():
            put(exp, a, d)
        assert got == bytes(exp), "máscara %#x %s %s: C y layer.py difieren" % (mask, fn1, fn2)
        ok += 1
print("OK: %d combinaciones máscara x asignaciones: C == layer.py (cheats y moneda incluidos)" % ok)

# --- los predefinidos del menú: tabla de C == layer.py, sin moneda, y el sitio de la moneda intacto ---
for i, name in enumerate(L.MENU):
    j = (i + 1) % len(L.MENU)
    for mask in (0, (1 << n) - 1):
        out = os.path.join(tmp, "preset.bin")
        subprocess.check_output([exe, "patch", src, out, str(i), str(j), str(mask)])
        exp = bytearray(img)
        for a, d in L.build_patches({0: L.LAYOUTS[name], 1: L.LAYOUTS[L.MENU[j]]}, mask).items():
            put(exp, a, d)
        assert open(out, "rb").read() == bytes(exp), "predefinido %s: C y layer.py difieren" % name
assert L.MENU[0] == "japan" and L.LAYOUTS["japan"]["Z"] == "E", "de fábrica Z tiene que ser E"
print("OK: %d predefinidos: C == layer.py; de fábrica Z = E" % len(L.MENU))

# --- sin moneda en ninguna tabla no se toca el sitio del juego; con ella sí; el reset va siempre ---
rc, got = c_patchfn(src, STOCK, STOCK, 0)
assert rc == 0 and got[off(L.COIN_INSN):off(L.COIN_INSN) + 2] == L.COIN_INSN_DC
assert got[off(L.RESET_ADDR):off(L.RESET_ADDR) + L.RESET_LEN] == L.build_reset_routine()
rc, got = c_patchfn(src, FAB, FAB, 0)
assert rc == 0 and got[off(L.COIN_INSN):off(L.COIN_INSN) + 2] == L.COIN_INSN_AW
assert struct.unpack_from("<I", got, off(POOL))[0] == L.COIN_WORD and got[off(L.COIN_WORD)] == L.COIN_IDLE
print("OK: con COIN en Z se activa la moneda (literal, byte y lectura parcheados); el reset va siempre")

# --- el C rechaza sin escribir si algo de lo que va a pisar no es lo esperado ---
def must_reject(bad, what, mask=0b11, fns=(FAB, FAB)):
    p_in = os.path.join(tmp, "bad_in.bin")
    open(p_in, "wb").write(bad)
    rc, got = c_patchfn(p_in, *fns, mask)
    assert rc == 1, what + ": debía rechazarse"
    assert got == bytes(bad), what + ": escribió algo pese a rechazar"
for a in L.TRIG_LITERALS:                                      # un literal de gatillo distinto
    bad = bytearray(img); bad[off(a)] ^= 1
    must_reject(bad, "literal de gatillo %#x" % a)
bad = bytearray(img); bad[off(L.STUB_ADDR) + 7] = 1; must_reject(bad, "zona del stub no vacía")
bad = bytearray(img); put(bad, L.COIN_INSN, L.COIN_INSN_AW); must_reject(bad, "la lectura ya no es la constante del port")
bad = bytearray(img); bad[off(POOL)] ^= 1; must_reject(bad, "literal distinto de 0xA0600280")
bad = bytearray(img); bad[off(L.COIN_INSN - 2) + 1] = 0xD2; must_reject(bad, "la carga previa no es de r1")
must_reject(bytearray(img0), "imagen sin el sitio de la moneda")
bad = bytearray(img); bad[off(L.COIN_ADDR) + 5] = 1; must_reject(bad, "zona de la rutina de moneda no vacía", 0)
bad = bytearray(img); bad[off(L.COIN_WORD)] = 1; must_reject(bad, "byte de moneda no vacío", 0)
bad = bytearray(img); bad[off(L.CHEAT_ADDR) + 7] = 1; must_reject(bad, "zona de cheats no vacía")
bad = bytearray(img); bad[off(L.RESET_ADDR) + 7] = 1; must_reject(bad, "zona del reset no vacía", 0, (STOCK, STOCK))
bad = bytearray(img); bad[off(L.CHEAT_ADDR) + 7] = 1       # sin cheats la zona de cheats no se toca ni se exige vacía
open(os.path.join(tmp, "nc.bin"), "wb").write(bad)
assert c_patchfn(os.path.join(tmp, "nc.bin"), STOCK, STOCK, 0)[0] == 0
print("OK: el C rechaza sin escribir ante literales de gatillo, sitio de la moneda o zonas distintas de lo esperado")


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
    pool_real = L.coin_site(bytearray(orig[:L.PAYLOAD_LEN]))
    layer_ranges = [(a, a + len(d)) for a, d in L.build_patches({0: py_lay(STOCK), 1: py_lay(STOCK)}, (1 << n) - 1, pool_real).items()]
    for s, e in runs:
        for a, b in layer_ranges:
            assert not (L.LOAD_BASE + s < b and a <= L.LOAD_BASE + e), "tramo Mad Gear %#x solapa con la capa %#x" % (L.LOAD_BASE + s, a)
    # Mad Gear + capa: el C coincide con Mad Gear (Python) + layer.build_patches
    okm = 0
    for mask in (0, 0b101, (1 << n) - 1):
        for fn1, fn2 in LAY_CASES[1:]:
            out3 = os.path.join(tmp, "mgl.bin")
            rc, got = c_patchfn(src2, fn1, fn2, mask, mg=True, out=out3)
            assert rc == 0
            exp = bytearray(mg[:P])
            for a, d in L.build_patches({0: py_lay(fn1), 1: py_lay(fn2)}, mask, pool_real).items():
                exp[a - L.LOAD_BASE:a - L.LOAD_BASE + len(d)] = d
            assert got == bytes(exp), "Mad Gear + capa difiere (máscara %#x, %s %s)" % (mask, fn1, fn2)
            okm += 1
    print("OK: Mad Gear (%d tramos, %d B): C == imagen real, rechaza bases ya parcheadas, sin solapes, y %d combinaciones con la capa idénticas a Python"
          % (len(runs), sum(e - s + 1 for s, e in runs), okm))
