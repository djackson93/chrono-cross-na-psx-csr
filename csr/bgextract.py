"""Render field-map backgrounds straight from the disc.

    python -m csr.bgextract --disc1 "Chrono Cross (Disc 1).bin" [--out csr/editor/backgrounds] [--maps 150-170]

How a room background is stored (worked out on map 165, checked across disc 1):
  room file  = 368 + 3*map      sub 1 = CLUTs (256 colours each, PSX 15-bit)
                                sub 7 = sszl-compressed tile map
  gfx file   = room file + 2    8bpp TIM pages uploaded to VRAM y=256 (subs whose
                                header says 8bpp/no CLUT; NPC sprites are skipped)
Tile map (decompressed):
  u32 n_layers, (n+1) u32 cumulative tile counts, then 12-byte records:
  x s16, y s16, src u16 (VRAM halfword X of the 16x16 tile), v u8 (row in the
  page band), pal u8 (palette = pal // 8), flags u16 (low 2 bits = blend mode,
  >=2 is semi-transparent), depth u16 (bigger = further back).
Colour 0 is transparent. Semi-transparent pixels (STP bit set) are blended 50/50.
Plain Python only (no Pillow/numpy needed). Output PNGs are game data: they stay on your machine (gitignored).
"""
import argparse, os, struct, zlib
from .disc import Disc
from .sszl import decompress


def _subs(f):
    n = int.from_bytes(f[0:4], 'little')
    if not 0 < n < 200 or 8 + 4 * n > len(f):
        return None
    o = [int.from_bytes(f[4 + 4 * i:8 + 4 * i], 'little') for i in range(n + 1)]
    if o != sorted(o) or o[-1] > len(f):
        return None
    return [f[o[i]:o[i + 1]] for i in range(n)]


def _vram(gfx):
    """8bpp VRAM band as a bytearray, 2048 bytes per line, 512 lines."""
    vram = bytearray(2048 * 512)
    for t in gfx:
        if len(t) < 20 or t[0] != 0x10:
            continue
        fl = struct.unpack('<I', t[4:8])[0]
        if fl & 7 != 1:          # 8bpp only (the background pages)
            continue
        p = 8
        if fl & 8:
            p += struct.unpack('<I', t[p:p + 4])[0]
        _, x, y, w, h = struct.unpack('<IHHHH', t[p:p + 12])
        bw = w * 2
        data = t[p + 12:p + 12 + bw * h]
        if len(data) < bw * h or y + h > 512 or x * 2 + bw > 2048:
            continue
        for r in range(h):
            o = (y + r) * 2048 + x * 2
            vram[o:o + bw] = data[r * bw:(r + 1) * bw]
    return vram


def png_bytes(w, h, rgb):
    """Encode a w*h RGB bytearray as PNG."""
    raw = b''.join(b'\x00' + bytes(rgb[y * w * 3:(y + 1) * w * 3]) for y in range(h))
    def chunk(t, d):
        c = t + d
        return struct.pack('>I', len(d)) + c + struct.pack('>I', zlib.crc32(c) & 0xffffffff)
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(raw, 6)) + chunk(b'IEND', b''))


def render(disc, m):
    """Return (width, height, rgb bytearray) of map m's background, or None if it has none."""
    room = _subs(disc.read_file(368 + 3 * m))
    gfx = _subs(disc.read_file(368 + 3 * m + 2))
    if not room or not gfx or len(room) < 8 or len(room[1]) < 512:
        return None
    pal = struct.unpack('<%dH' % (len(room[1]) // 2), room[1][:len(room[1]) // 2 * 2])
    rgb = [((c & 31) << 3, ((c >> 5) & 31) << 3, ((c >> 10) & 31) << 3) for c in pal]
    npal = len(pal) // 256
    b = decompress(room[7])
    n = struct.unpack('<I', b[:4])[0]
    if not 0 < n < 64:
        return None
    offs = struct.unpack('<%dI' % (n + 1), b[4:8 + 4 * n])
    base = 8 + 4 * n
    if offs[-1] == 0 or base + 12 * offs[-1] > len(b):
        return None
    recs = [struct.unpack('<hhHBBHH', b[base + 12 * i:base + 12 * i + 12]) for i in range(offs[-1])]
    x0 = min(r[0] for r in recs); y0 = min(r[1] for r in recs)
    W = max(r[0] for r in recs) - x0 + 16; H = max(r[1] for r in recs) - y0 + 16
    if W > 2048 or H > 2048:
        return None
    vram = _vram(gfx)
    img = bytearray(W * H * 3)
    for x, y, hx, v, pb, fl, dep in sorted(recs, key=lambda q: -q[6]):   # far layers first
        if hx * 2 + 16 > 2048 or 256 + v + 16 > 512:
            continue
        po = (pb // 8) * 256 if pb // 8 < npal else 0
        blend = (fl & 3) >= 2
        for r in range(16):
            src = (256 + v + r) * 2048 + hx * 2
            dst = ((y - y0 + r) * W + (x - x0)) * 3
            for i, ix in enumerate(vram[src:src + 16]):
                raw = pal[ix + po]
                if not raw:
                    continue                      # colour 0 = see-through
                c = rgb[ix + po]; d = dst + i * 3
                if blend and raw & 0x8000:        # semi-transparent pixel: 50/50
                    img[d] = (img[d] + c[0]) >> 1; img[d + 1] = (img[d + 1] + c[1]) >> 1; img[d + 2] = (img[d + 2] + c[2]) >> 1
                else:
                    img[d] = c[0]; img[d + 1] = c[1]; img[d + 2] = c[2]
    return W, H, img


def save_png(disc, m, path):
    """Render map m to path. Returns False if the map has no background."""
    r = render(disc, m)
    if r is None:
        return False
    with open(path, 'wb') as f:
        f.write(png_bytes(*r))
    return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--disc1', required=True)
    ap.add_argument('--out', default=os.path.join(os.path.dirname(__file__), 'editor', 'backgrounds'))
    ap.add_argument('--maps', default='0-1299')
    a = ap.parse_args()
    lo, _, hi = a.maps.partition('-')
    os.makedirs(a.out, exist_ok=True)
    d = Disc(a.disc1)
    ok = 0
    for m in range(int(lo), int(hi or lo) + 1):
        try:
            ok += save_png(d, m, os.path.join(a.out, '%d.png' % m))
        except Exception:
            pass
    print('%d backgrounds written to %s' % (ok, a.out))


if __name__ == '__main__':
    main()
