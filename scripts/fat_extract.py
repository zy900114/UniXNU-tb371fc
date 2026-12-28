#!/usr/bin/env python3
"""Minimal FAT32 reader/extractor for Qualcomm NON-HLOS.bin modem images."""
import struct
import sys
from pathlib import Path


class FAT32:
    def __init__(self, path: Path):
        self.data = path.read_bytes()
        b = self.data
        self.bps = struct.unpack_from('<H', b, 11)[0]
        self.spc = b[13]
        self.reserved = struct.unpack_from('<H', b, 14)[0]
        self.nfats = b[16]
        self.root_entries = struct.unpack_from('<H', b, 17)[0]
        self.fat16 = struct.unpack_from('<H', b, 24)[0]
        self.fat32 = struct.unpack_from('<I', b, 36)[0]
        self.root_cluster = struct.unpack_from('<I', b, 44)[0]
        self.fat_off = self.reserved * self.bps
        if self.root_entries and self.fat16:
            self.fat_bits = 16
            self.fat_size = self.fat16
            root_dir_sectors = (self.root_entries * 32 + self.bps - 1) // self.bps
            self.root_dir_off = (self.reserved + self.nfats * self.fat_size) * self.bps
            self.data_off = self.root_dir_off + root_dir_sectors * self.bps
            self.root_cluster = 0  # fixed root directory
        else:
            self.fat_bits = 32
            self.fat_size = self.fat32
            self.root_dir_off = None
            self.data_off = (self.reserved + self.nfats * self.fat_size) * self.bps
        print(f'FAT{self.fat_bits} bps={self.bps} spc={self.spc} fat_off={self.fat_off} '
              f'data_off={self.data_off} root_cluster={self.root_cluster}', file=sys.stderr)

    def cluster_off(self, c):
        return self.data_off + (c - 2) * self.spc * self.bps

    def next_cluster(self, c):
        if self.fat_bits == 16:
            return struct.unpack_from('<H', self.data, self.fat_off + c * 2)[0] & 0xFFF
        v = struct.unpack_from('<I', self.data, self.fat_off + c * 4)[0]
        return v & 0x0FFFFFFF

    def chain(self, start):
        out = bytearray()
        c = start
        seen = set()
        while 2 <= c < (0xFFF8 if self.fat_bits == 16 else 0x0FFFFFF8) and c not in seen:
            seen.add(c)
            off = self.cluster_off(c)
            out += self.data[off:off + self.spc * self.bps]
            c = self.next_cluster(c)
        return bytes(out)

    def listdir(self, cluster):
        raw = self.chain(cluster) if cluster else self.data[self.root_dir_off:self.root_dir_off + self.root_entries * 32]
        entries = []
        for i in range(0, len(raw), 32):
            e = raw[i:i + 32]
            if e[0] == 0x00:
                break
            if e[0] == 0xE5 or e[11] == 0x0F:
                continue
            name = e[:11].decode('ascii', 'replace').strip()
            ext = name[8:].strip()
            base = name[:8].strip()
            fname = f'{base}.{ext}' if ext else base
            attr = e[11]
            cl = (struct.unpack_from('<H', e, 20)[0] << 16) | struct.unpack_from('<H', e, 26)[0]
            size = struct.unpack_from('<I', e, 28)[0]
            entries.append((fname, attr, cl, size))
        return entries

    def walk(self, cluster=None, prefix=''):
        for name, attr, cl, size in self.listdir(cluster):
            p = prefix + '/' + name
            if attr & 0x10:
                yield from self.walk(cl, p)
            elif not (attr & 0x08):
                yield p, cl, size

    def read(self, cl, size):
        return self.chain(cl)[:size]


if __name__ == '__main__':
    fs = FAT32(Path(sys.argv[1]))
    if len(sys.argv) > 2 and sys.argv[2] == '--extract':
        dest = Path(sys.argv[3])
        dest.mkdir(parents=True, exist_ok=True)
        for p, cl, size in fs.walk():
            if any(k in p.lower() for k in ('wlan', 'bdwlan', 'qca', 'fw', 'bt', 'nvm')):
                out = dest / Path(p).name
                out.write_bytes(fs.read(cl, size))
                print(f'{size:>10}  {p} -> {out}')
    else:
        for p, cl, size in fs.walk():
            print(f'{size:>10}  {p}')
