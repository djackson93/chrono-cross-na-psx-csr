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
Output PNGs are game data: they stay on your machine (gitignored).
"""
import argparse, os, struct, sys
import numpy as np
from PIL import Image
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
    vram = np.zeros((512, 2048), np.uint8)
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
        data = np.frombuffer(t[p + 12:p + 12 + w * 2 * h], np.uint8)
        if data.size < w * 2 * h or y + h > 512 or x * 2 + w * 2 > 2048:
            continue
        vram[y:y + h, x * 2:x * 2 + w * 2] = data.reshape(h, w * 2)
    return vram


def render(disc, m):
    """Return a PIL image of map m's background, or None if the room has none."""
    room = _subs(disc.read_file(368 + 3 * m))
    gfx = _subs(disc.read_file(368 + 3 * m + 2))
    if not room or not gfx or len(room) < 8 or len(room[1]) < 512:
        return None
    pal = np.frombuffer(room[1][:len(room[1]) // 2 * 2], '<u2').astype(np.int32)
    rgb = np.stack([(pal & 31) << 3, ((pal >> 5) & 31) << 3, ((pal >> 10) & 31) << 3], -1).astype(np.uint8)
    b = decompress(room[7])
    n = struct.unpack('<I', b[:4])[0]
    if not 0 < n < 64:
        return None
    offs = struct.unpack('<%dI' % (n + 1), b[4:8 + 4 * n])
    base = 8 + 4 * n
    if base + 12 * offs[-1] > len(b) or offs[-1] == 0:
        return None
    recs = [struct.unpack('<hhHBBHH', b[base + 12 * i:base + 12 * i + 12]) for i in range(offs[-1])]
    xs = [r[0] for r in recs]; ys = [r[1] for r in recs]
    x0, y0 = min(xs), min(ys)
    W, H = max(xs) - x0 + 16, max(ys) - y0 + 16
    if W > 2048 or H > 2048:
        return None
    vram = _vram(gfx)
    img = np.zeros((H, W, 3), np.uint8)
    npal = len(pal) // 256
    for x, y, hx, v, pb, fl, dep in sorted(recs, key=lambda q: -q[6]):
        tile = vram[256 + v:256 + v + 16, hx * 2:hx * 2 + 16]
        if tile.shape != (16, 16):
            continue
        po = (pb // 8) * 256 if pb // 8 < npal else 0
        idx = tile.astype(np.int32) + po
        c, raw = rgb[idx], pal[idx]
        mask = raw != 0
        sub = img[y - y0:y - y0 + 16, x - x0:x - x0 + 16]
        if (fl & 3) >= 2:
            bl = mask & ((raw & 0x8000) != 0); op = mask & ~bl
            sub[op] = c[op]
            sub[bl] = ((sub[bl].astype(np.uint16) + c[bl]) // 2).astype(np.uint8)
        else:
            sub[mask] = c[mask]
    return Image.fromarray(img)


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
            im = render(d, m)
        except Exception:
            im = None
        if im is not None:
            im.save(os.path.join(a.out, '%d.png' % m)); ok += 1
    print('%d backgrounds written to %s' % (ok, a.out))


if __name__ == '__main__':
    main()
