"""Fichas de los juegos que arma el builder. Lo que cambia entre KOF XI y NGBC está aquí, en dreamcast/loader/game_*.h y en web/core.js
(GAMES); el resto del armado es común.

Para NGBC la conversión, la NVRAM y la capa vienen de ngbc-dreamcast (ver ngbc/NOTICE.md).
"""
import hashlib, json
from pathlib import Path
from types import SimpleNamespace as Game

HERE = Path(__file__).resolve().parent
RECIPE = HERE / "ngbc" / "receita.json"

GAMES = {
    "kofxi": Game(
        id="kofxi", volume="KOF XI", base_volume="KOFXI-BASE", first_read_len=1189920, sectors=582,
        ip_title="KING OF FIGHTERS XI", ip_date="20261201", loader="build", web_cfg=b"KOFXICFG"),
    "ngbc": Game(
        id="ngbc", volume="NGBC", base_volume="NGBC-BASE", first_read_len=1395200, sectors=682,
        ip_title="NEOGEO BATTLE COLISEUM", ip_date="20261224", loader="build_ngbc", web_cfg=b"NGBC_CFG",
        coin_layout=8),         # índice en el menú de JAPAN+COIN: el inicial cuando no hay free play
}


def recipe():
    return json.loads(RECIPE.read_text())


def build_ngbc_track04(fmem_dec):
    """Programa descifrado de NGBC -> track04 de Dreamcast. La receta solo trae los bytes nuevos: la ROM original ya se comprobó por
    SHA-256 y el resultado se comprueba aquí. No admite programas hackeados."""
    r = recipe()
    img = bytearray(fmem_dec[r["inicio"]:r["inicio"] + r["tamanho"]])
    for off, new in r["zonas"]:
        new = bytes.fromhex(new)
        img[off:off + len(new)] = new
    img += bytes(r["tamanho_track04"] - len(img))
    if hashlib.sha256(img).hexdigest() != r["sha256_track04"]:
        raise ValueError("NGBC: el track04 generado no coincide con el SHA-256 de la receta")
    return bytes(img)
