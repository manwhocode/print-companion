export async function validateCameraArchive (archive: Blob, ids: readonly string[], signal?: AbortSignal) {
  // The camera writes contiguous ZIP_STORED entries, optionally with a
  // signed data descriptor (Python ZipStream), without extras or comments.
  const invalid = new Error('Invalid camera ZIP')
  const count = ids.length
  if (archive.size < 22 || count < 1 || count > 1000 || signal?.aborted) throw invalid
  // Check membership independently of order. Each requested photo must occur exactly once.
  const expected = new Set(ids.map(id => 'U1-' + id + '.jpg'))
  if (expected.size !== count) throw invalid
  const end = new DataView(await archive.slice(-22).arrayBuffer())
  const size = end.getUint32(12, true)
  const offset = end.getUint32(16, true)
  if (end.getUint32(0, true) !== 0x06054b50 || end.getUint32(4, true) !== 0 ||
      end.getUint16(8, true) !== count || end.getUint16(10, true) !== count ||
      end.getUint16(20, true) !== 0 || offset + size !== archive.size - 22 ||
      size < 46 * count || size > 2 * 1024 * 1024) throw invalid
  const directory = new DataView(await archive.slice(offset, offset + size).arrayBuffer())
  // CRC-32 of the uncompressed photo. Read at most one photo (4 MiB) at a
  // time instead of expanding a 128 MiB gallery into another full buffer.
  const table = new Uint32Array(256)
  for (let i = 0; i < table.length; i++) {
    let n = i
    for (let bit = 0; bit < 8; bit++) n = (n >>> 1) ^ ((n & 1) ? 0xedb88320 : 0)
    table[i] = n
  }
  let pos = 0, cursor = 0
  for (let i = 0; i < count; i++) {
    if (signal?.aborted || pos + 46 > size || directory.getUint32(pos, true) !== 0x02014b50) throw invalid
    const flags = directory.getUint16(pos + 8, true)
    const crc = directory.getUint32(pos + 16, true)
    const length = directory.getUint32(pos + 20, true)
    const nameSize = directory.getUint16(pos + 28, true)
    const header = 30 + nameSize
    const next = cursor + header + length + (flags === 8 ? 16 : 0)
    if ((flags !== 0 && flags !== 8) || directory.getUint16(pos + 10, true) !== 0 ||
        length < 4 || length > 4 * 1024 * 1024 || length !== directory.getUint32(pos + 24, true) ||
        !nameSize || nameSize > 255 || pos + 46 + nameSize > size || directory.getUint32(pos + 30, true) !== 0 ||
        directory.getUint16(pos + 34, true) !== 0 || directory.getUint32(pos + 42, true) !== cursor ||
        next > offset) throw invalid
    const name = new Uint8Array(directory.buffer, pos + 46, nameSize)
    if (!expected.delete(String.fromCharCode(...name))) throw invalid
    const data = await archive.slice(cursor, next).arrayBuffer()
    const local = new DataView(data)
    if (signal?.aborted || local.getUint32(0, true) !== 0x04034b50 ||
        local.getUint32(26, true) !== nameSize) throw invalid
    // Version, flags, method, timestamps and filename must agree with the directory.
    for (let j = 0; j < 10; j++) if (local.getUint8(4 + j) !== directory.getUint8(pos + 6 + j)) throw invalid
    for (let j = 0; j < nameSize; j++) if (local.getUint8(30 + j) !== directory.getUint8(pos + 46 + j)) throw invalid
    let fields = 14
    if (flags === 8) {
      if (local.getUint32(header + length, true) !== 0x08074b50 ||
          local.getUint32(14, true) || local.getUint32(18, true) || local.getUint32(22, true)) throw invalid
      fields = header + length + 4
    }
    if (local.getUint32(fields, true) !== crc || local.getUint32(fields + 4, true) !== length ||
        local.getUint32(fields + 8, true) !== length) throw invalid
    const bytes = new Uint8Array(data, header, length)
    let sum = 0xffffffff
    for (let j = 0; j < bytes.length; j++) sum = (sum >>> 8) ^ table[(sum ^ bytes[j]) & 255]
    if ((~sum >>> 0) !== crc) throw invalid
    cursor = next
    pos += 46 + nameSize
  }
  if (pos !== size || cursor !== offset) throw invalid
}
