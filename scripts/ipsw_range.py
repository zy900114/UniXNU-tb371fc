#!/usr/bin/env python3
"""Read selected members from a remote IPSW (ZIP64) via HTTP Range requests."""
import io
import sys
import urllib.request
import zipfile
from pathlib import Path

URL = ('https://updates.cdn-apple.com/2025SpringFCS/fullrestores/122-77166/'
       'DCA6CFE8-90E9-4B92-880D-3DE171798E40/iPad_Pro_HFR_17.7.11_21H461_Restore.ipsw')
SIZE = 6835124840
SHA256 = 'c84ad24b6981a859eec499b1802be9ac593acfd3dc0a185a76d06e4d767a1451'


class HTTPRangeFile(io.RawIOBase):
    def __init__(self, url, size, chunk=1 << 20):
        self.url, self.size, self.chunk = url, size, chunk
        self.pos = 0

    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.pos

    def seek(self, offset, whence=io.SEEK_SET):
        if whence == io.SEEK_SET:
            self.pos = offset
        elif whence == io.SEEK_CUR:
            self.pos += offset
        elif whence == io.SEEK_END:
            self.pos = self.size + offset
        return self.pos

    def read(self, n=-1):
        if n is None or n < 0:
            n = self.size - self.pos
        if n == 0 or self.pos >= self.size:
            return b''
        end = min(self.pos + n, self.size) - 1
        req = urllib.request.Request(self.url, headers={'Range': f'bytes={self.pos}-{end}'})
        with urllib.request.urlopen(req, timeout=60) as r:
            data = r.read()
        self.pos += len(data)
        return data


if __name__ == '__main__':
    args = sys.argv[1:]
    out = Path('.')
    if '--out' in args:
        i = args.index('--out')
        out = Path(args[i + 1])
        args = args[:i] + args[i + 2:]
    out.mkdir(parents=True, exist_ok=True)
    zf = zipfile.ZipFile(HTTPRangeFile(URL, SIZE))
    for name in args:
        if name == '--list':
            for i in zf.infolist():
                print(f'{i.compress_size:>12} {i.file_size:>12}  {i.filename}')
            continue
        data = zf.read(name)
        dest = out / Path(name).name
        dest.write_bytes(data)
        print(f'{name} -> {dest} ({len(data)} bytes)')
