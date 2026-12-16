"""Reading and writing the Chrono Cross (USA) disc image (.bin, 2352-byte sectors).

* Sectors are CD-ROM Mode 2 Form 1: 24-byte sync/header/subheader, 2048 bytes
  of data, then EDC/ECC (rebuilt by edcecc.py whenever data changes).
* The ISO 9660 filesystem only shows SYSTEM.CNF and the executable. Everything
  else is found through the game's own file table in sectors 24-35: 4-byte
  entries, bits 0-22 = start sector, bit 23 = "dummy" flag, last byte unused
  here. A file runs up to the next real entry's start sector.
* Room archives are files of the form  u32 count, u32 offsets[count+1], data.
  Subfile 3 is the room's field script, compressed with 'sszl' (see sszl.py).
"""
import struct
import threading

SECTOR = 2352
DATA_OFF = 24


class Disc:
    def __init__(self, path):
        self.path = path
        self.f = open(path, 'rb')
        self._lock = threading.Lock()
        self.f.seek(0, 2)
        self.size = self.f.tell()
        self.toc = self._read_toc()
        self.real = [(i, e) for i, e in enumerate(self.toc) if not e[1]]
        self._idx = {i: k for k, (i, _) in enumerate(self.real)}

    def raw_sector(self, lba):
        with self._lock:          # the editor reads from several threads at once
            self.f.seek(lba * SECTOR)
            return self.f.read(SECTOR)

    def read(self, lba, count):
        return b''.join(self.raw_sector(lba + i)[DATA_OFF:DATA_OFF + 2048] for i in range(count))

    def _read_toc(self):
        t = self.read(24, 12)
        ents = []
        for i in range(0, len(t), 4):
            b0, b1, b2, b3 = t[i:i + 4]
            ents.append((b0 | b1 << 8 | (b2 & 0x7F) << 16, b2 >> 7, b3))
        while ents and ents[-1][0] == 0:
            ents.pop()
        return ents

    def file_extent(self, fid):
        """(first sector, sector count) of file number fid."""
        k = self._idx[fid]
        lba = self.real[k][1][0]
        nxt = self.real[k + 1][1][0] if k + 1 < len(self.real) else lba + 1
        return lba, nxt - lba

    def read_file(self, fid):
        lba, n = self.file_extent(fid)
        return self.read(lba, n)

    def room_archives(self):
        """Yield (file id, archive bytes, subfile offsets) for every archive whose
        subfile 3 is an 'sszl' room script."""
        for k, (fid, e) in enumerate(self.real[:-1]):
            n = self.real[k + 1][1][0] - e[0]
            if n <= 0 or n > 400:
                continue
            head = self.read(e[0], 1)
            cnt = struct.unpack_from('<I', head, 0)[0]
            if not 4 <= cnt <= 40:
                continue
            offs = struct.unpack_from('<%dI' % (cnt + 1), head, 4)
            if offs[0] != 4 + 4 * (cnt + 1):
                continue
            full = self.read(e[0], n)
            if full[offs[3]:offs[3] + 4] != b'sszl':
                continue
            yield fid, full, offs
