// ZIP mínimo: lectura (stored/deflate, con DecompressionStream) y escritura sin compresión. Sin dependencias.

const u16 = (v, o) => v.getUint16(o, true), u32 = (v, o) => v.getUint32(o, true);

/** Entradas de un ZIP (Blob/File): [{name, size, read(): Promise<Uint8Array>}]. Solo lee el directorio central. */
export async function zipEntries(blob) {
  const tailLen = Math.min(blob.size, 65536 + 22);
  const tail = new DataView(await blob.slice(blob.size - tailLen).arrayBuffer());
  let e = -1;
  for (let i = tailLen - 22; i >= 0; i--) if (u32(tail, i) === 0x06054b50) { e = i; break; }
  if (e < 0) throw new Error("no es un ZIP válido");
  const count = u16(tail, e + 10), cdSize = u32(tail, e + 12), cdOff = u32(tail, e + 16);
  if (cdOff === 0xffffffff || count === 0xffff) throw new Error("ZIP64 no soportado: descomprímelo y elige los archivos");
  const cd = new DataView(await blob.slice(cdOff, cdOff + cdSize).arrayBuffer());
  const out = [];
  for (let p = 0, k = 0; k < count; k++) {
    if (u32(cd, p) !== 0x02014b50) throw new Error("directorio del ZIP dañado");
    const method = u16(cd, p + 10), csize = u32(cd, p + 20), size = u32(cd, p + 24);
    const nlen = u16(cd, p + 28), xlen = u16(cd, p + 30), clen = u16(cd, p + 32), local = u32(cd, p + 42);
    const name = new TextDecoder().decode(new Uint8Array(cd.buffer, p + 46, nlen));
    out.push({
      name, size, method,
      async read() {
        const lh = new DataView(await blob.slice(local, local + 30).arrayBuffer());
        const start = local + 30 + u16(lh, 26) + u16(lh, 28), raw = blob.slice(start, start + csize);
        if (method === 0) return new Uint8Array(await raw.arrayBuffer());
        if (method === 8) return new Uint8Array(await new Response(raw.stream().pipeThrough(new DecompressionStream("deflate-raw"))).arrayBuffer());
        throw new Error(name + ": método de compresión " + method + " no soportado");
      },
    });
    p += 46 + nlen + xlen + clen;
  }
  return out;
}

const CRC = new Int32Array(256).map((_, n) => { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1; return c; });
export function crc32(parts) {
  let c = -1;
  for (const p of parts) for (let i = 0; i < p.length; i++) c = CRC[(c ^ p[i]) & 255] ^ (c >>> 8);
  return (c ^ -1) >>> 0;
}

/** ZIP sin compresión (los archivos son < 4 GiB). files = [{name, parts, size, crc}] dentro de la carpeta `dir`. */
export function makeZip(files, dir) {
  const enc = new TextEncoder(), blobs = [], central = [];
  let off = 0;
  const DATE = 0x5d81, TIME = 0;   // fecha DOS fija: 2026-12-01
  for (const f of files) {
    const name = enc.encode(dir + "/" + f.name);
    const h = new DataView(new ArrayBuffer(30));
    h.setUint32(0, 0x04034b50, true); h.setUint16(4, 20, true); h.setUint16(10, TIME, true); h.setUint16(12, DATE, true);
    h.setUint32(14, f.crc, true); h.setUint32(18, f.size, true); h.setUint32(22, f.size, true); h.setUint16(26, name.length, true);
    const c = new DataView(new ArrayBuffer(46));
    c.setUint32(0, 0x02014b50, true); c.setUint16(4, 20, true); c.setUint16(6, 20, true); c.setUint16(12, TIME, true); c.setUint16(14, DATE, true);
    c.setUint32(16, f.crc, true); c.setUint32(20, f.size, true); c.setUint32(24, f.size, true); c.setUint16(28, name.length, true);
    c.setUint32(42, off, true);
    blobs.push(h, name, ...f.parts);
    central.push(c, name);
    off += 30 + name.length + f.size;
  }
  const cdSize = central.reduce((s, x) => s + x.byteLength, 0);
  const e = new DataView(new ArrayBuffer(22));
  e.setUint32(0, 0x06054b50, true); e.setUint16(8, files.length, true); e.setUint16(10, files.length, true);
  e.setUint32(12, cdSize, true); e.setUint32(16, off, true);
  return new Blob([...blobs, ...central, e], { type: "application/zip" });
}
