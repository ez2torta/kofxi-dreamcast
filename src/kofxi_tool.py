"""
KOF XI ROM Manager

Herramienta para cargar, analizar, desencriptar y re-encriptar
los archivos ROM de King of Fighters XI (Atomiswave).

Layout de memoria del ROM completo (Type 2 board):

  0x00000000 - 0x007FFFFF  FMEM1 (EPR flash, 8 MB) - código del programa
  0x00800000 - 0x01FFFFFF  (mirror/gap)
  0x02000000 - 0x03FFFFFF  MROM1 (mask ROM, 32 MB) - datos
  0x04000000 - 0x05FFFFFF  MROM2 (32 MB)
  0x06000000 - 0x07FFFFFF  MROM3 (32 MB)
  0x08000000 - 0x09FFFFFF  (gap)
  0x0A000000 - 0x0BFFFFFF  MROM4 (32 MB)
  0x0C000000 - 0x0DFFFFFF  MROM5 (32 MB)
  0x0E000000 - 0x0FFFFFFF  MROM6 (32 MB)
  0x10000000 - 0x11FFFFFF  (gap)
  0x12000000 - 0x13FFFFFF  MROM7 (32 MB)
"""

import os
import sys
import struct
import zlib
from dataclasses import dataclass
from typing import Optional, List, Dict, Tuple

from aw_crypto import AWCrypto

KOFXI_KEY = 0xd3
KOFXI_ROM_SIZE = 0x14000000  # 320 MB espacio de direcciones total


@dataclass
class RomFileSpec:
    name: str
    offset: int       # byte offset en la imagen combinada
    size: int          # tamaño esperado en bytes
    crc32: int         # CRC32 esperado
    description: str
    # Los que siguen son opcionales para no romper los manifiestos de otros titulos.
    # CRC32 basta para detectar un archivo truncado, no para afirmar que el set es el
    # original: SHA-1/SHA-256 son la referencia que puede contrastar cualquiera.
    sha1: str = ""
    sha256: str = ""
    decrypted_sha256: str = ""


KOFXI_ROM_FILES = [
    RomFileSpec("ax3201p01.fmem1", 0x00000000, 0x0800000, 0x6dbdd71b, "EPR Flash - Programa",
                "cce3897b104f5d923d8136485fc80eb9717ff4b5",
                "4131ec97f94f5311f40888342436b8aec59ee98e9359d971cf0f8a4a2543db39",
                "6374d8cf90ff81c6c93475b1a24a27fa1e1be6460ba21337bd4f182de5cc9657"),
    RomFileSpec("ax3201m01.mrom1", 0x02000000, 0x2000000, 0x7f9d6af9, "MPR Mask ROM 1",
                "001064ad1b8c3408efe799dc766c2728dc6512a9",
                "2dffe80f337b51ddc1e7fde402e05415a4f840f1ccf785a293fbb176edcc0c59",
                "b01f6c9aa008857e8ec61d3946e3381f6d061d76f5981b202daff834f531abbc"),
    RomFileSpec("ax3202m01.mrom2", 0x04000000, 0x2000000, 0x1ae40afa, "MPR Mask ROM 2",
                "9ee7957c86cc3a71e6971ddcd906a82c5b1e16f1",
                "85c262d9d531f54c8bbd9b22057c0e3cd1a3911ad6b60546021be154344d0f53",
                "e35fa0be1be86bae932d8c97e035e27b9940dd9e7305284666e167d1f1ad7abd"),
    RomFileSpec("ax3203m01.mrom3", 0x06000000, 0x2000000, 0x8c5e3bfd, "MPR Mask ROM 3",
                "b5443e2a1b88642cc57c5287a3122376c2d48de9",
                "cc3547f1001f87858069ccf4f37ec1909feaf5d29cdc6d645fec57250253120a",
                "a757f2673f36da7ee1b5a9ab5437d4e998b6b4108811df5f7cf958bd29a11696"),
    RomFileSpec("ax3204m01.mrom4", 0x0a000000, 0x2000000, 0xba97f80c, "MPR Mask ROM 4",
                "36f672fe833e13f0bab036b02c39123066327e20",
                "9359c6af59ae5b0bbecc0d63f37934baa9d1eb29c4cd59792809c571708477b8",
                "0e0d7dd02d1582faf277f9446197b9f748145aec3f783d061d3d65a4e41dc03f"),
    RomFileSpec("ax3205m01.mrom5", 0x0c000000, 0x2000000, 0x3c747067, "MPR Mask ROM 5",
                "54b7ff73d618e2e4e40c125c6cfe99016e69ad1a",
                "e7c6289c9c0f19dc31479b97a023eb6f2ab51b8201dbb81d619ee64ca4dd8749",
                "aea526fb086e863674908e6a2cc16d61b537f71395f8203ebd5ef210584b698e"),
    RomFileSpec("ax3206m01.mrom6", 0x0e000000, 0x2000000, 0xcb81e5f5, "MPR Mask ROM 6",
                "07faee02a58ac9c600ab3cdd525d22c16b35222d",
                "dcef894f4de4728bcda786a28af72326d3b619cb804e9643bae055f92a091862",
                "8564eefe87826b31fb5c683daeadca9664f356e9ea21bfd3c2cec34d026d7497"),
    RomFileSpec("ax3207m01.mrom7", 0x12000000, 0x2000000, 0x164f6329, "MPR Mask ROM 7",
                "a72c8cbe4ac7b98edda3d4434f6c81a370b8c39b",
                "9fdb926d069b7d13b1e82a3e0ea1a11a2000a65c4bb0b2792f3c4e65444be702",
                "12f4d36453fb73acb80bdc9dedf8a7bdb113ec449c8605d50c786ed09e1e1f92"),
]

# Referencias publicas para que un usuario pueda comprobar su copia sin descifrarla.
KOFXI_PAYLOAD_OFF, KOFXI_PAYLOAD_LEN = 0x100, 0x122820
KOFXI_PAYLOAD_SHA256 = "fba042d39067c9b267d0c93f708022e07935d8f1191e1fa6fb1171eca602d738"
KOFXI_ORIGINAL_ZIP_SHA256 = "8fbafb8615986981e17e49e49a80ac4806b3e758a36a1880f7b528d1bff19d44"
# El "bilinear" de la comunidad: mismo nombre, otra fmem1. Detectarlo es un aviso, no un PASS.
KOFXI_MODDED_FMEM1_CRC32 = 0x4c8ab03c
KOFXI_MODDED_FMEM1_SHA256 = "716736faf936a680df4ce493fcff0f87f326039e0793249250e84f8a36c89d9e"


class KofxiRom:
    def __init__(self, directory):
        self.directory = os.path.abspath(directory)
        self.crypto = AWCrypto(KOFXI_KEY)
        self.file_data: Dict[str, bytes] = {}

    def load(self):
        """Carga los archivos ROM desde el directorio."""
        loaded = 0
        for spec in KOFXI_ROM_FILES:
            path = os.path.join(self.directory, spec.name)
            if not os.path.exists(path):
                print(f"  AVISO: {spec.name} no encontrado")
                continue
            with open(path, 'rb') as f:
                data = f.read()
            if len(data) != spec.size:
                print(f"  AVISO: {spec.name} tamaño incorrecto ({len(data)} bytes, esperado {spec.size})")
            self.file_data[spec.name] = data
            loaded += 1
        print(f"Cargados {loaded}/{len(KOFXI_ROM_FILES)} archivos ROM")
        return loaded > 0

    def verify_crc(self):
        """Verifica CRC32 de todos los archivos cargados."""
        results = []
        for spec in KOFXI_ROM_FILES:
            data = self.file_data.get(spec.name)
            if data is None:
                results.append((spec.name, "NO ENCONTRADO", None, spec.crc32))
                continue
            actual_crc = zlib.crc32(data) & 0xFFFFFFFF
            ok = actual_crc == spec.crc32
            results.append((spec.name, "OK" if ok else "FALLO", actual_crc, spec.crc32))
        return results

    def _read_encrypted_word(self, byte_offset):
        """Lee una palabra u16 encriptada de la imagen ROM combinada."""
        for spec in KOFXI_ROM_FILES:
            if spec.offset <= byte_offset < spec.offset + spec.size:
                data = self.file_data.get(spec.name)
                if data is None:
                    return 0
                local = byte_offset - spec.offset
                if local + 2 > len(data):
                    return 0
                return struct.unpack_from('<H', data, local)[0]
        return 0

    def _decrypt_word_at(self, byte_offset):
        """Lee y desencripta una palabra u16 de la imagen ROM."""
        cipher = self._read_encrypted_word(byte_offset)
        word_addr = byte_offset // 2
        return self.crypto.decrypt_word(cipher, word_addr)

    def get_mpr_offset(self):
        """Lee el mpr_offset del header encriptado del EPR.

        mpr_offset indica dónde comienza el área de MPR-ROMs.
        Se lee de las posiciones 0x58 y 0x5a (desencriptadas).
        """
        lo = self._decrypt_word_at(0x58)
        hi = self._decrypt_word_at(0x5a)
        return lo | (hi << 16)

    def get_header(self):
        """Lee y desencripta el header Atomiswave (AtomiswaveBootID).

        El header está en los primeros ~112 bytes del EPR, encriptado.
        Estructura:
          - boardName[16]       ej: "SYSTEM_X_APP"
          - vendorName[32]      ej: "SNK PLAYMORE"
          - gameTitle[32]       ej: "THE KING OF FIGHTERS XI"
          - year[4]
          - month[2]
          - day[2]
          - unkn0, unkn1, unkn2 (u32 x3)
          - gamePC (u32)        entry point del juego
          - unkn3 (u32)
          - testPC (u32)        entry point del modo test
        """
        epr = self.file_data.get("ax3201p01.fmem1")
        if epr is None:
            return None

        # Desencriptar los primeros 112 bytes
        header_size = 112
        decrypted = self.crypto.decrypt_buffer(epr[:header_size], base_word_addr=0)

        board_name = decrypted[0:16].decode('ascii', errors='replace').rstrip('\x00')
        vendor_name = decrypted[16:48].decode('ascii', errors='replace').rstrip('\x00')
        game_title = decrypted[48:80].decode('ascii', errors='replace').rstrip('\x00')
        year = decrypted[80:84].decode('ascii', errors='replace')
        month = decrypted[84:86].decode('ascii', errors='replace')
        day = decrypted[86:88].decode('ascii', errors='replace')
        unkn0, unkn1, unkn2 = struct.unpack_from('<III', decrypted, 88)
        game_pc = struct.unpack_from('<I', decrypted, 100)[0]
        unkn3 = struct.unpack_from('<I', decrypted, 104)[0]
        test_pc = struct.unpack_from('<I', decrypted, 108)[0]

        return {
            'board_name': board_name,
            'vendor_name': vendor_name,
            'game_title': game_title,
            'year': year,
            'month': month,
            'day': day,
            'unkn0': unkn0,
            'unkn1': unkn1,
            'unkn2': unkn2,
            'game_pc': game_pc,
            'unkn3': unkn3,
            'test_pc': test_pc,
        }

    def decrypt_file(self, spec):
        """Desencripta un archivo ROM individual.

        Retorna los bytes desencriptados.
        """
        data = self.file_data.get(spec.name)
        if data is None:
            raise FileNotFoundError(f"{spec.name} no está cargado")

        base_word_addr = spec.offset // 2
        print(f"  Desencriptando {spec.name} ({len(data) // (1024*1024)} MB)...")

        def progress(current, total):
            pct = current * 100 // total
            print(f"\r  Desencriptando {spec.name}: {pct}%", end="", flush=True)

        result = self.crypto.decrypt_buffer(data, base_word_addr, callback=progress)
        print(f"\r  Desencriptando {spec.name}: 100% - OK")
        return result

    def encrypt_file(self, decrypted_data, spec):
        """Encripta datos de vuelta al formato ROM.

        Args:
            decrypted_data: bytes en texto plano (desencriptados)
            spec: RomFileSpec indicando el offset original
        """
        base_word_addr = spec.offset // 2
        print(f"  Encriptando {spec.name} ({len(decrypted_data) // (1024*1024)} MB)...")

        def progress(current, total):
            pct = current * 100 // total
            print(f"\r  Encriptando {spec.name}: {pct}%", end="", flush=True)

        result = self.crypto.encrypt_buffer(decrypted_data, base_word_addr, callback=progress)
        print(f"\r  Encriptando {spec.name}: 100% - OK")
        return result

    def decrypt_all(self, output_dir):
        """Desencripta todos los archivos ROM cargados y los guarda en output_dir."""
        os.makedirs(output_dir, exist_ok=True)
        for spec in KOFXI_ROM_FILES:
            if spec.name not in self.file_data:
                print(f"  Saltando {spec.name} (no cargado)")
                continue
            decrypted = self.decrypt_file(spec)
            output_path = os.path.join(output_dir, spec.name + ".dec")
            with open(output_path, 'wb') as f:
                f.write(decrypted)
            print(f"  Guardado: {output_path}")
        print("Desencriptación completa.")

    def encrypt_all(self, input_dir, output_dir):
        """Encripta archivos desencriptados de input_dir y los guarda en output_dir."""
        os.makedirs(output_dir, exist_ok=True)
        for spec in KOFXI_ROM_FILES:
            input_path = os.path.join(input_dir, spec.name + ".dec")
            if not os.path.exists(input_path):
                print(f"  Saltando {spec.name}.dec (no encontrado en {input_dir})")
                continue
            with open(input_path, 'rb') as f:
                decrypted_data = f.read()
            encrypted = self.encrypt_file(decrypted_data, spec)
            output_path = os.path.join(output_dir, spec.name)
            with open(output_path, 'wb') as f:
                f.write(encrypted)
            print(f"  Guardado: {output_path}")

            # Verificar CRC si los datos no fueron modificados
            actual_crc = zlib.crc32(encrypted) & 0xFFFFFFFF
            if actual_crc == spec.crc32:
                print(f"    CRC32 verificado: OK ({actual_crc:#010x})")
            else:
                print(f"    CRC32 diferente: {actual_crc:#010x} (original: {spec.crc32:#010x})")
                print(f"    (Esto es normal si modificaste los datos)")

        print("Encriptación completa.")

    def dump_hex(self, byte_offset, length, decrypted=True):
        """Genera un hex dump de una región del ROM.

        Args:
            byte_offset: offset en bytes en la imagen combinada
            length: cantidad de bytes a mostrar
            decrypted: True para mostrar datos desencriptados
        """
        lines = []
        for off in range(0, length, 16):
            addr = byte_offset + off
            hex_parts = []
            ascii_parts = []

            for j in range(0, 16, 2):
                if off + j + 1 >= length:
                    break
                if decrypted:
                    word = self._decrypt_word_at(addr + j)
                else:
                    word = self._read_encrypted_word(addr + j)

                lo = word & 0xFF
                hi = (word >> 8) & 0xFF
                hex_parts.append(f"{lo:02x} {hi:02x}")
                ascii_parts.append(chr(lo) if 32 <= lo < 127 else '.')
                ascii_parts.append(chr(hi) if 32 <= hi < 127 else '.')

            hex_str = ' '.join(hex_parts).ljust(48)
            ascii_str = ''.join(ascii_parts)
            lines.append(f"  {addr:08X}  {hex_str}  |{ascii_str}|")
        return '\n'.join(lines)

    def list_mpr_records(self, count=16):
        """Intenta leer y mostrar los records del filesystem MPR.

        Cada record es de 64 bytes (0x40) y comienza en mpr_offset.
        El contenido exacto depende del juego, pero típicamente incluye
        offsets y tamaños de archivos de datos.
        """
        mpr_offset = self.get_mpr_offset()
        records = []

        for idx in range(count):
            record_addr = mpr_offset + idx * 0x40
            # Desencriptar los 64 bytes del record
            record_data = bytearray(64)
            for j in range(0, 64, 2):
                word = self._decrypt_word_at(record_addr + j)
                struct.pack_into('<H', record_data, j, word)

            # Intentar extraer campos conocidos
            # Offset 8-11: file absolute offset, Offset 12-15: file size
            file_offset = struct.unpack_from('<I', record_data, 8)[0]
            file_size = struct.unpack_from('<I', record_data, 12)[0]

            # Nombre en bytes 16-31 (ASCII null-terminated)
            try:
                name_bytes = record_data[16:32]
                name = name_bytes.split(b'\x00')[0].decode('ascii', errors='replace')
            except Exception:
                name = ""

            attr_byte = record_data[7]

            records.append({
                'index': idx,
                'raw': bytes(record_data),
                'name': name,
                'file_offset': file_offset,
                'file_size': file_size,
                'is_dir': attr_byte == 0x40,
            })

        return mpr_offset, records
