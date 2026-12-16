"""'sszl' LZSS compression used for Chrono Cross room scripts.

Written from the game's own decompressor (0x80033654, US disc 1):
  header: 'sszl', u32 decompressed size, 4 bytes (not read by the game; we copy
          the original's bytes back unchanged), then a bitstream.
  bitstream: read MSB-first. Flag bit 1 -> 8-bit literal byte.
             Flag bit 0 -> 12-bit ring-buffer position, 0 = end of data;
                           then 4-bit length, copy (length + 2) bytes.
  ring buffer: 4096 bytes, zero-filled, write position starts at 1.
"""
import struct


class _BitReader:
    def __init__(self, d, p):
        self.d, self.p, self.mask, self.cur = d, p, 0, 0

    def bit(self):
        if self.mask == 0:
            self.cur = self.d[self.p]; self.p += 1; self.mask = 0x80
        b = self.cur & self.mask
        self.mask >>= 1
        return 1 if b else 0

    def bits(self, n):
        v = 0
        for _ in range(n):
            v = (v << 1) | self.bit()
        return v


def decompress(src):
    if src[:4] != b'sszl':
        raise ValueError('not an sszl block')
    br = _BitReader(src, 12)
    ring = bytearray(4096); r = 1; out = bytearray()
    while True:
        if br.bit():
            c = br.bits(8); out.append(c); ring[r] = c; r = (r + 1) & 0xFFF
        else:
            pos = br.bits(12)
            if pos == 0:
                break
            for k in range(br.bits(4) + 2):
                c = ring[(pos + k) & 0xFFF]; out.append(c); ring[r] = c; r = (r + 1) & 0xFFF
    return bytes(out)


class _BitWriter:
    def __init__(self):
        self.out = bytearray(); self.cur = 0; self.n = 0

    def bits(self, v, k):
        for i in range(k - 1, -1, -1):
            self.cur = (self.cur << 1) | ((v >> i) & 1); self.n += 1
            if self.n == 8:
                self.out.append(self.cur); self.cur = 0; self.n = 0

    def finish(self):
        if self.n:
            self.out.append(self.cur << (8 - self.n))
        return bytes(self.out)


def compress(data, header_extra=b'\0\0\0\0'):
    """Greedy LZSS with one-step lazy matching. Produces output the game's
    decoder accepts (round-trip tested on every room script of disc 1)."""
    MAXD, MINL, MAXL = 4095, 2, 17
    n = len(data); bw = _BitWriter(); i = 0; chains = {}

    def insert(j):
        if j + 1 < n:
            chains.setdefault(data[j:j + 2], []).append(j)

    def best(i):
        if i + 1 >= n:
            return 0, 0
        bl = bj = 0
        for j in reversed(chains.get(data[i:i + 2], [])):
            if i - j > MAXD:
                break
            if (1 + j) & 0xFFF == 0:        # ring position 0 would read as "end"
                continue
            l = 0
            while l < MAXL and i + l < n and data[j + l] == data[i + l]:
                l += 1
            if l > bl:
                bl, bj = l, j
            if l == MAXL:
                break
        return bl, bj

    while i < n:
        l, j = best(i)
        if l >= MINL:
            l2, _ = best(i + 1) if i + 1 < n else (0, 0)
            if l2 > l + 1:
                bw.bits(1, 1); bw.bits(data[i], 8); insert(i); i += 1
                continue
            bw.bits(0, 1); bw.bits((1 + j) & 0xFFF, 12); bw.bits(l - 2, 4)
            for k in range(l):
                insert(i + k)
            i += l
        else:
            bw.bits(1, 1); bw.bits(data[i], 8); insert(i); i += 1
    bw.bits(0, 1); bw.bits(0, 12)            # end marker
    return b'sszl' + struct.pack('<I', n) + header_extra + bw.finish()
