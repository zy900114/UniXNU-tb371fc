#!/usr/bin/env python3
"""Decompress the 21H461 IM4P/LZFSE kernelcache and inspect its Mach-O layout.

Usage:
  PYTHONPATH=<dir-with-lzfse> python3 scripts/abi_audit.py
  PYTHONPATH=<dir-with-lzfse> python3 scripts/abi_audit.py --check-j716f <porting-ref-dir>
"""
import hashlib
import importlib.util
import pathlib
import struct
import sys

BASE = pathlib.Path(__file__).resolve().parents[1]
SRC = BASE / 'ipsw-inputs/kernelcache.release.ipad7'
OUT = BASE / 'ipsw-inputs/kernelcache.decompressed'


def decompress():
    import lzfse
    if OUT.is_file():
        return OUT.read_bytes()
    raw = SRC.read_bytes()
    i = raw.find(b'IM4P')
    if i < 0:
        raise ValueError('IM4P header not found')
    p = raw.find(b'bvx2', i)
    if p < 0:
        raise ValueError('LZFSE (bvx2) payload not found')
    out = lzfse.decompress(raw[p:])
    OUT.write_bytes(out)
    print(f'decompressed {SRC.name} -> {OUT.name} ({len(out)} bytes)')
    return out


def macho(blob: bytes):
    magic = struct.unpack_from('>I', blob, 0)[0]
    if magic == 0xCAFEBABE:
        nfat = struct.unpack_from('>I', blob, 4)[0]
        for i in range(nfat):
            cputype, _, off, size, _ = struct.unpack_from('>IIIII', blob, 8 + i * 20)
            if cputype in (0x0100000C, 12):
                blob = blob[off:off + size]
                break
    assert struct.unpack_from('<I', blob, 0)[0] == 0xFEEDFACF, 'not a 64-bit Mach-O'
    ncmds = struct.unpack_from('<I', blob, 16)[0]
    pos, segs = 32, []
    for _ in range(ncmds):
        cmd, cmdsize = struct.unpack_from('<II', blob, pos)
        if cmd == 0x19:  # LC_SEGMENT_64
            segname = blob[pos + 8:pos + 24].split(b'\0', 1)[0].decode('ascii', 'replace')
            vmaddr, vmsize, fileoff, filesize = struct.unpack_from('<QQQQ', blob, pos + 24)
            nsects = struct.unpack_from('<I', blob, pos + 64)[0]
            sections = []
            for s in range(nsects):
                at = pos + 72 + s * 80
                sectname = blob[at:at + 16].split(b'\0', 1)[0].decode('ascii', 'replace')
                saddr, ssize, soff = struct.unpack_from('<QQI', blob, at + 16)
                sections.append({'name': sectname, 'addr': saddr, 'size': ssize, 'fileoff': soff})
            segs.append({'name': segname, 'vmaddr': vmaddr, 'vmsize': vmsize,
                         'fileoff': fileoff, 'filesize': filesize, 'sections': sections})
        pos += cmdsize
    return {'segments': segs}


def backed_offset(segs, va: int, size: int, blob_len: int):
    for seg in segs:
        if seg['vmaddr'] <= va and va + size <= seg['vmaddr'] + seg['filesize']:
            off = seg['fileoff'] + (va - seg['vmaddr'])
            if 0 <= off and off + size <= blob_len:
                return off
    return None


def main():
    blob = decompress()
    img = macho(blob)
    print(f'kernelcache sha256: {hashlib.sha256(blob).hexdigest()}')
    for s in img['segments']:
        print(f"  {s['name']:<20s} vmaddr=0x{s['vmaddr']:016x} filesize=0x{s['filesize']:x}")
    slide = 0x1000000
    va = 0xFFFFFFF004BD3B20
    off = backed_offset(img['segments'], va + slide, 32, len(blob))
    if off is not None:
        print(f'IOAcceleratorES C2 candidate @ +slide: {hashlib.sha256(blob[off:off+32]).hexdigest()}')
    if '--check-j716f' in sys.argv:
        ref = pathlib.Path(sys.argv[sys.argv.index('--check-j716f') + 1])
        sys.path.insert(0, str(ref))
        spec = importlib.util.spec_from_file_location('j716f_builder', ref / 'build-j716f-display-keystore.py')
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        m.require = lambda cond, why: (_ for _ in ()).throw(AssertionError(why)) if not cond else None
        for name in ['audit_accelerator_kernelcache', 'audit_kernelcache', 'audit_hid_kernelcache',
                     'audit_usb_xdci_kernelcache', 'audit_usb_xhci_kernelcache']:
            try:
                getattr(m, name)(OUT)
                print('PASS', name)
            except Exception as e:
                print('FAIL', name, str(e)[:200])


if __name__ == '__main__':
    main()
