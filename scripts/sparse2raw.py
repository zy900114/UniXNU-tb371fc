#!/usr/bin/env python3
"""Convert an Android sparse image (.img) to a raw ext4 image for debugfs."""
import struct
import sys
from pathlib import Path

MAGIC = 0xED26FF3A
CHUNK_RAW = 0xCAC1
CHUNK_FILL = 0xCAC2
CHUNK_DONT_CARE = 0xCAC3
CHUNK_CRC32 = 0xCAC4


def convert(src: Path, dst: Path):
    with src.open('rb') as f, dst.open('wb') as out:
        hdr = f.read(28)
        if len(hdr) < 28:
            raise ValueError('truncated sparse header')
        magic, major, minor, fhsz, chsz, blk_sz, total_blks, total_chunks, crc = struct.unpack_from('<IHHHHIIII', hdr)
        if magic != MAGIC:
            print('not an Android sparse image; copying verbatim')
            f.seek(0)
            while True:
                b = f.read(1 << 20)
                if not b:
                    break
                out.write(b)
            return
        f.seek(fhsz)
        print(f'sparse v{major}.{minor} blk_sz={blk_sz} total_blks={total_blks} chunks={total_chunks}')
        written = 0
        for i in range(total_chunks):
            ch = f.read(chsz)
            ctype, _, chunk_sz, total_sz = struct.unpack_from('<HHII', ch)
            payload = f.read(total_sz - chsz)
            if ctype == CHUNK_RAW:
                out.write(payload)
                written += len(payload)
            elif ctype == CHUNK_FILL:
                val = payload[:4]
                out.write(val * (blk_sz * chunk_sz // 4))
                written += blk_sz * chunk_sz
            elif ctype == CHUNK_DONT_CARE:
                out.write(b'\0' * (blk_sz * chunk_sz))
                written += blk_sz * chunk_sz
            elif ctype == CHUNK_CRC32:
                pass
            else:
                raise ValueError(f'unknown chunk type {ctype:#x} at chunk {i}')
        print(f'wrote {written} bytes ({written / 1024**2:.1f} MiB)')


if __name__ == '__main__':
    convert(Path(sys.argv[1]), Path(sys.argv[2]))
