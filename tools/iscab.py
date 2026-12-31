"""Minimal InstallShield 5 cabinet reader: extract(data) -> {file name: contents}."""
import struct
import zlib


def extract(data):
    if data[:4] != b'ISc(':
        raise ValueError('not an InstallShield cabinet')
    u32 = lambda o: struct.unpack_from('<I', data, o)[0]
    desc = u32(12)
    base = desc + u32(desc + 0x0c)
    ndirs, nfiles = u32(desc + 0x1c), u32(desc + 0x28)
    out = {}
    for i in range(ndirs, ndirs + nfiles):
        p = base + u32(base + 4 * i)
        name, _, flags = struct.unpack_from('<IIH', data, p)
        size, packed = struct.unpack_from('<II', data, p + 10)
        start = u32(p + 38)
        if not name or flags & 8:                      # unused entry
            continue
        name = data[base + name:data.index(b'\0', base + name)].decode('latin1')
        raw = data[start:start + packed]
        if flags & 4:                                  # chunks of raw deflate
            q, parts = 0, []
            while q < len(raw):
                n, = struct.unpack_from('<H', raw, q)
                parts.append(zlib.decompressobj(-15).decompress(raw[q + 2:q + 2 + n]))
                q += 2 + n
            raw = b''.join(parts)
        if len(raw) != size:
            raise ValueError('%s: %d bytes, expected %d' % (name, len(raw), size))
        out[name] = raw
    return out
