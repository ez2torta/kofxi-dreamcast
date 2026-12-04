"""
G1ROM Filesystem Extractor / Repacker

Parser para el filesystem "G1ROM FILESYSTEM" usado en los ROMs
de Atomiswave. Este filesystem almacena los assets del juego
(sprites, paletas, audio, etc.) dentro de los datos MPR del cartucho.

El filesystem se encuentra en los datos desencriptados de los MPR ROMs,
a partir del mpr_offset (típicamente 0x02000000 para KOFXI).

Estructura de un record (64 bytes / 0x40):
  Bytes 0-7:   Atributos (byte 7: 0x40 = directorio, 0x00 = archivo)
  Bytes 8-11:  File offset (u32 LE) - relativo al inicio del área de datos
  Bytes 12-15: File size (u32 LE)
  Bytes 16-31: Filename (ASCII, null-terminated, max 16 chars)
  Bytes 32-63: Reservado (ceros)

Record 0 es especial (header):
  Bytes 0-15:  "G1ROM FILESYSTEM" (magic)
  Bytes 16-19: Entry count (u32 LE) - cantidad total de records incluyendo header
  Bytes 20-63: Reservado (ceros)
"""

import os
import struct
from dataclasses import dataclass, field
from typing import List, Optional, Tuple

RECORD_SIZE = 64
MAGIC = b"G1ROM FILESYSTEM"
ATTR_DIR = 0x40
ATTR_FILE = 0x00


@dataclass
class G1RomEntry:
    """Una entrada en el filesystem G1ROM."""
    index: int
    name: str
    offset: int          # offset en bytes relativo al inicio del área de archivos
    size: int            # tamaño en bytes
    is_dir: bool
    attr_byte: int
    raw: bytes = field(repr=False, default=b'')


@dataclass
class G1RomFilesystem:
    """Filesystem G1ROM completo."""
    entry_count: int
    entries: List[G1RomEntry]
    data_start: int      # offset en bytes donde comienzan los datos de archivo (dentro del área MPR)
    mpr_data: bytes = field(repr=False, default=b'')  # referencia a los datos MPR completos


def parse_filesystem(mpr_data: bytes, verbose: bool = False) -> G1RomFilesystem:
    """Parsea un filesystem G1ROM desde datos MPR desencriptados.

    Args:
        mpr_data: bytes con los datos MPR desencriptados concatenados
                  (empezando desde mpr_offset, es decir, desde mrom1)
        verbose: si True, imprime info de cada entrada

    Returns:
        G1RomFilesystem con todas las entradas parseadas
    """
    if len(mpr_data) < RECORD_SIZE:
        raise ValueError("Datos MPR insuficientes para un header")

    # Verificar magic
    header = mpr_data[:RECORD_SIZE]
    magic = header[:16]
    if magic != MAGIC:
        raise ValueError(f"Magic incorrecto: {magic!r} (esperado: {MAGIC!r})")

    entry_count = struct.unpack_from('<I', header, 16)[0]
    if verbose:
        print(f"G1ROM FILESYSTEM: {entry_count} entradas")

    entries = []
    file_entries = []

    for i in range(1, entry_count):
        rec_offset = i * RECORD_SIZE
        if rec_offset + RECORD_SIZE > len(mpr_data):
            if verbose:
                print(f"  Record {i}: fuera de rango, deteniendo")
            break

        raw = mpr_data[rec_offset:rec_offset + RECORD_SIZE]

        # Detectar entrada inválida (0xFF fill)
        if raw[7] == 0xFF and all(b == 0xFF for b in raw[:8]):
            continue

        attr_byte = raw[7]
        file_offset = struct.unpack_from('<I', raw, 8)[0]
        file_size = struct.unpack_from('<I', raw, 12)[0]

        # Nombre en bytes 16-31
        name_bytes = raw[16:32]
        try:
            name = name_bytes.split(b'\x00')[0].decode('ascii')
        except (UnicodeDecodeError, ValueError):
            name = f"__unknown_{i:04d}__"

        is_dir = attr_byte == ATTR_DIR

        entry = G1RomEntry(
            index=i,
            name=name,
            offset=file_offset,
            size=file_size,
            is_dir=is_dir,
            attr_byte=attr_byte,
            raw=raw,
        )
        entries.append(entry)

        if not is_dir and name and file_size > 0 and file_size < 0x10000000:
            file_entries.append(entry)

        if verbose:
            kind = "DIR " if is_dir else "FILE"
            print(f"  {i:4d}  {kind}  {name:<20s}  offset=0x{file_offset:08X}  size={file_size:>10d}")

    # El data_start es 0 (los offsets de archivo ya son absolutos
    # dentro del área MPR, relativos al mpr_offset)
    fs = G1RomFilesystem(
        entry_count=entry_count,
        entries=entries,
        data_start=0,
        mpr_data=mpr_data,
    )

    if verbose:
        print(f"\nTotal entradas válidas: {len(entries)} ({len(file_entries)} archivos)")

    return fs


def extract_all(fs: G1RomFilesystem, output_dir: str, verbose: bool = True):
    """Extrae todos los archivos del filesystem a un directorio.

    Cada archivo se guarda con un prefijo de índice para preservar el orden
    original y evitar colisiones por nombres duplicados:
        0003_0000.PAL, 0004_0000.UNI, ...

    También genera un archivo _manifest.txt que mapea cada índice a su
    nombre original, offset y tamaño. Este manifiesto es usado por repack()
    para reconstruir el filesystem.

    Los archivos de 0 bytes se crean como archivos vacíos.

    Args:
        fs: filesystem parseado
        output_dir: directorio de salida
        verbose: imprimir progreso
    """
    os.makedirs(output_dir, exist_ok=True)

    extracted = 0
    skipped = 0
    manifest_lines = []

    for entry in fs.entries:
        if entry.is_dir:
            continue
        if not entry.name or entry.size >= 0x10000000:
            skipped += 1
            continue

        # Nombre con prefijo de índice: "0003_0000.PAL"
        fname = f"{entry.index:04d}_{entry.name}"

        # Verificar que los datos estén dentro del rango (para archivos no vacíos)
        if entry.size > 0 and entry.offset + entry.size > len(fs.mpr_data):
            if verbose:
                print(f"  AVISO: {entry.name} fuera de rango "
                      f"(offset=0x{entry.offset:08X} size={entry.size}, "
                      f"mpr_data_len={len(fs.mpr_data)})")
            skipped += 1
            continue

        if entry.size > 0:
            file_data = fs.mpr_data[entry.offset:entry.offset + entry.size]
        else:
            file_data = b''

        output_path = os.path.join(output_dir, fname)
        with open(output_path, 'wb') as f:
            f.write(file_data)

        manifest_lines.append(
            f"{entry.index:04d}\t{entry.name}\t0x{entry.offset:08X}\t{entry.size}\t{fname}"
        )

        extracted += 1
        if verbose:
            size_str = f"{entry.size:,} bytes" if entry.size > 0 else "(vacío)"
            print(f"  Extraído: {fname} ({size_str})")

    # Escribir manifiesto
    manifest_path = os.path.join(output_dir, "_manifest.txt")
    with open(manifest_path, 'w') as f:
        f.write("# G1ROM Filesystem Manifest\n")
        f.write("# index\toriginal_name\toffset\tsize\textracted_name\n")
        for line in manifest_lines:
            f.write(line + "\n")

    if verbose:
        print(f"\nExtraídos: {extracted}, Saltados: {skipped}")
        print(f"Manifiesto: {manifest_path}")

    return extracted


def _load_manifest(fs_dir: str) -> dict:
    """Carga el manifiesto _manifest.txt y retorna un dict {index: extracted_name}."""
    manifest = {}
    manifest_path = os.path.join(fs_dir, "_manifest.txt")
    if not os.path.exists(manifest_path):
        return manifest
    with open(manifest_path, 'r') as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith('#'):
                continue
            parts = line.split('\t')
            if len(parts) >= 5:
                idx = int(parts[0])
                manifest[idx] = parts[4]  # extracted_name (e.g. "0003_0000.PAL")
    return manifest


def repack(fs_dir: str, original_fs: G1RomFilesystem, hw_gap_boundaries=None) -> bytes:
    """Reempaqueta archivos modificados en una imagen G1ROM filesystem.

    Lee los archivos desde fs_dir usando los nombres con prefijo de índice
    (generados por extract_all). Si un archivo no se encuentra en fs_dir,
    se usan los datos originales.

    El buffer resultante replica la estructura del ROM original:
    - Los 7 MROMs de 32 MB se concatenan secuencialmente (224 MB total)
    - Los archivos se alinean a 0x800 bytes
    - Los archivos NO cruzan los gaps del hardware DMA (0x06000000, 0x0C000000)
    - En cada segmento de hardware se coloca una copia de la tabla del
      filesystem con offsets relativos al inicio del segmento
    - El padding entre segmentos se rellena con 0xFF

    Args:
        fs_dir: directorio con archivos extraídos (con prefijo de índice)
        original_fs: filesystem original para referencia

    Returns:
        bytes con la nueva imagen MPR (filesystem + datos de archivos)
    """
    manifest = _load_manifest(fs_dir)

    # Recopilar todas las entradas de archivos válidas (incluyendo vacías)
    file_entries = [e for e in original_fs.entries
                    if not e.is_dir and e.name and e.size < 0x10000000]

    # Calcular tabla del filesystem (records)
    total_records = original_fs.entry_count
    fs_table_size = total_records * RECORD_SIZE

    # Recopilar datos de archivos, usando índice para buscar por nombre exacto
    file_datas: dict = {}  # key = entry.index
    modified = []
    for entry in file_entries:
        # Buscar el archivo por nombre con prefijo de índice
        extracted_name = manifest.get(entry.index, f"{entry.index:04d}_{entry.name}")
        path = os.path.join(fs_dir, extracted_name)

        if os.path.exists(path):
            with open(path, 'rb') as f:
                file_datas[entry.index] = f.read()
            # Detectar si fue modificado
            if entry.size > 0:
                original = original_fs.mpr_data[entry.offset:entry.offset + entry.size]
                if file_datas[entry.index] != original:
                    modified.append(extracted_name)
            elif len(file_datas[entry.index]) > 0:
                modified.append(extracted_name)
        else:
            # Usar datos originales
            if entry.size > 0:
                file_datas[entry.index] = original_fs.mpr_data[entry.offset:entry.offset + entry.size]
            else:
                file_datas[entry.index] = b''

    if modified:
        print(f"  Archivos modificados: {len(modified)}")
        for name in modified[:10]:
            print(f"    - {name}")
        if len(modified) > 10:
            print(f"    ... y {len(modified) - 10} más")

    # Recalcular offsets.
    # El buffer MPR es secuencial (sin gaps) pero los archivos NO pueden
    # cruzar los gaps del hardware DMA.
    #
    # Los gaps de hardware corresponden a estos offsets en el buffer secuencial:
    #   0x06000000 (entre mrom3 y mrom4)
    #   0x0C000000 (entre mrom6 y mrom7)
    #
    # En cada segmento de hardware, el primer 0x11000 bytes se reservan para
    # una copia de la tabla del filesystem (con offsets relativos al segmento).
    # El padding entre el último archivo de un segmento y el inicio del
    # siguiente se rellena con 0xFF.
    ALIGNMENT = 0x800
    HW_GAP_BOUNDARIES = hw_gap_boundaries if hw_gap_boundaries is not None else [0x06000000, 0x0C000000]

    def align_up(val, alignment):
        return (val + alignment - 1) & ~(alignment - 1)

    FS_TABLE_RESERVED = align_up(fs_table_size, ALIGNMENT)  # 0x11000

    def skip_hw_gaps(offset, size):
        """Si el bloque [offset, offset+size] cruza un gap de hardware, salta
        al inicio del siguiente segmento + espacio para la tabla FS."""
        if size == 0:
            return offset
        for boundary in HW_GAP_BOUNDARIES:
            if offset < boundary and offset + size > boundary:
                return boundary + FS_TABLE_RESERVED
        return offset

    # También reservar espacio para la tabla FS al inicio de cada segmento
    def skip_fs_reserved(offset):
        """Si offset cae dentro del área reservada para la tabla FS de un
        segmento, salta al final del área reservada."""
        for boundary in HW_GAP_BOUNDARIES:
            if boundary <= offset < boundary + FS_TABLE_RESERVED:
                return boundary + FS_TABLE_RESERVED
        return offset

    current_offset = align_up(fs_table_size, ALIGNMENT)
    new_offsets: dict = {}  # key = entry.index

    for entry in file_entries:
        data = file_datas.get(entry.index, b'')
        if len(data) > 0:
            current_offset = skip_fs_reserved(current_offset)
            current_offset = skip_hw_gaps(current_offset, len(data))
            new_offsets[entry.index] = current_offset
            current_offset = align_up(current_offset + len(data), ALIGNMENT)
        else:
            new_offsets[entry.index] = entry.offset  # mantener offset original para vacíos

    total_size = max(current_offset, len(original_fs.mpr_data))

    # Inicializar desde datos originales para preservar padding y metadatos
    output = bytearray(original_fs.mpr_data[:total_size])
    if total_size > len(original_fs.mpr_data):
        output.extend(b'\x00' * (total_size - len(original_fs.mpr_data)))

    # Escribir header principal (record 0) — tabla con offsets absolutos
    output[0:16] = MAGIC
    struct.pack_into('<I', output, 16, total_records)

    # Escribir cada record en la tabla principal (offsets absolutos)
    for entry in original_fs.entries:
        rec_offset = entry.index * RECORD_SIZE
        if rec_offset + RECORD_SIZE > len(output):
            continue
        output[rec_offset:rec_offset + RECORD_SIZE] = entry.raw
        if not entry.is_dir and entry.index in new_offsets:
            new_data = file_datas.get(entry.index, b'')
            struct.pack_into('<I', output, rec_offset + 8, new_offsets[entry.index])
            struct.pack_into('<I', output, rec_offset + 12, len(new_data))

    # Rellenar records vacíos/padding con 0xFF (mantiene formato original)
    for i in range(len(original_fs.entries) + 1, total_records):
        rec_offset = i * RECORD_SIZE
        if rec_offset + RECORD_SIZE <= len(output):
            output[rec_offset:rec_offset + RECORD_SIZE] = b'\xFF' * RECORD_SIZE

    # Escribir copias de la tabla FS en cada segmento de hardware.
    # En las copias, cada archivo usa un offset relativo a su PROPIO segmento:
    #   - Archivos en segmento 0 (< 0x06000000): offset sin cambio
    #   - Archivos en segmento 1 (0x06000000-0x0BFFFFFF): offset - 0x06000000
    #   - Archivos en segmento 2 (>= 0x0C000000): offset - 0x0C000000
    # Esta transformación es igual en TODAS las copias.
    SEGMENT_BASES = [0x00000000] + HW_GAP_BOUNDARIES  # [0x00, 0x06000000, 0x0C000000]

    def get_segment_base(offset):
        """Retorna la base del segmento al que pertenece un offset."""
        for base in reversed(SEGMENT_BASES):
            if offset >= base:
                return base
        return 0

    for boundary in HW_GAP_BOUNDARIES:
        if boundary + FS_TABLE_RESERVED > total_size:
            continue
        # Copiar la tabla principal como base (incluye padding)
        output[boundary:boundary + FS_TABLE_RESERVED] = output[0:FS_TABLE_RESERVED]
        # Ajustar offsets: cada archivo se hace relativo a su propio segmento.
        # Recorrer TODOS los slots de registros (incluyendo posibles entradas
        # pasadas del entry_count) para capturar registros "fantasma".
        num_slots = FS_TABLE_RESERVED // RECORD_SIZE
        for i in range(1, num_slots):
            rec_abs = boundary + i * RECORD_SIZE
            if rec_abs + RECORD_SIZE > total_size:
                break
            # Saltar records de padding (all 0xFF)
            rec_data = output[rec_abs:rec_abs + RECORD_SIZE]
            if rec_data == b'\xFF' * RECORD_SIZE:
                continue
            # Leer el offset del archivo en este slot
            abs_offset = struct.unpack_from('<I', output, rec_abs + 8)[0]
            seg_base = get_segment_base(abs_offset)
            if seg_base > 0:
                rel_offset = abs_offset - seg_base
                struct.pack_into('<I', output, rec_abs + 8, rel_offset)

    # Escribir datos de archivos
    for entry in file_entries:
        if entry.index in new_offsets and entry.index in file_datas:
            data = file_datas[entry.index]
            if len(data) > 0:
                off = new_offsets[entry.index]
                output[off:off + len(data)] = data

    return bytes(output)


# MROMs en orden secuencial (sin gaps) para el buffer del filesystem.
# El filesystem G1ROM usa offsets secuenciales donde los 7 MROMs de 32 MB
# se concatenan directamente: mrom1|mrom2|mrom3|mrom4|mrom5|mrom6|mrom7.
# Los gaps en el espacio de direcciones del hardware (0x08-0x09, 0x10-0x11)
# son manejados transparentemente por el controlador DMA del cartucho y
# NO afectan los offsets del filesystem.
MPR_MROM_FILES = [
    "ax3201m01.mrom1.dec",
    "ax3202m01.mrom2.dec",
    "ax3203m01.mrom3.dec",
    "ax3204m01.mrom4.dec",
    "ax3205m01.mrom5.dec",
    "ax3206m01.mrom6.dec",
    "ax3207m01.mrom7.dec",
]
MPR_MROM_SIZE = 0x2000000  # 32 MB cada uno


def build_mpr_data_from_decrypted(decrypted_dir: str, verbose: bool = True,
                                   mrom_files=None, mrom_size=None) -> bytes:
    """Construye los datos MPR concatenados desde archivos .dec desencriptados.

    Los archivos .dec se concatenan secuencialmente (sin gaps) en el orden
    de los MROMs. El resultado es un buffer continuo de 224 MB (7 × 32 MB)
    donde los offsets del filesystem G1ROM son directamente aplicables.

    Args:
        decrypted_dir: directorio con los archivos .dec
        verbose: imprimir progreso
    """
    actual_mrom_files = mrom_files or MPR_MROM_FILES
    actual_mrom_size = mrom_size or MPR_MROM_SIZE

    mpr_data = bytearray()

    for filename in actual_mrom_files:
        path = os.path.join(decrypted_dir, filename)
        if os.path.exists(path):
            with open(path, 'rb') as f:
                data = f.read()
            if verbose:
                print(f"  {filename}: {len(data) // (1024*1024)} MB @ offset 0x{len(mpr_data):08X}")
            mpr_data.extend(data)
        else:
            if verbose:
                print(f"  AVISO: {filename} no encontrado, rellenando con ceros")
            mpr_data.extend(b'\x00' * actual_mrom_size)

    return bytes(mpr_data)


def write_mpr_data_to_decrypted(mpr_data: bytes, decrypted_dir: str, verbose: bool = True,
                                mrom_files=None, mrom_size=None):
    """Escribe datos MPR de vuelta a los archivos .dec individuales.

    Inverso de build_mpr_data_from_decrypted. Divide el buffer secuencial
    en chunks de 32 MB, uno por cada MROM.
    """
    actual_mrom_files = mrom_files or MPR_MROM_FILES
    actual_mrom_size = mrom_size or MPR_MROM_SIZE

    os.makedirs(decrypted_dir, exist_ok=True)

    for i, filename in enumerate(actual_mrom_files):
        offset = i * actual_mrom_size
        chunk = mpr_data[offset:offset + actual_mrom_size]
        if len(chunk) < actual_mrom_size:
            chunk = chunk + b'\x00' * (actual_mrom_size - len(chunk))
        path = os.path.join(decrypted_dir, filename)
        with open(path, 'wb') as f:
            f.write(chunk)
        if verbose:
            print(f"  Escrito: {filename} ({len(chunk) // (1024*1024)} MB)")
