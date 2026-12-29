#!/usr/bin/env python3
"""Audit IOHIDDevice in the TB371FC 21H461 kernelcache and generate the ABI header.

The IOHIDDevice constructor is located by its instruction signature; the
constructor stores the vtable (ADRP/ADD at +0x0c). The vtable must have 207
slots, a 24-byte zero boundary, and the single abstract slot 180.

Usage:
  python3 scripts/tb371fc-hid-abi.py [--kernelcache FILE] [--out FILE]
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import struct

BASE = Path(__file__).resolve().parents[1]
KC = BASE / 'ipsw-inputs/kernelcache.decompressed'
OUT = BASE / 'build/tb371fc-input/OriginalHidDeviceABI.h'

HID_VTABLE_LEN = 207
ECTOR_SIGNATURE = bytes.fromhex(
    'fd7bbfa9fd0300912bd90094489100f008011791080000f9fd7bc1a8c0035fd6'
)


def image(raw: bytes):
    if struct.unpack_from('>I', raw, 0)[0] == 0xCAFEBABE:
        for i in range(struct.unpack_from('>I', raw, 4)[0]):
            cputype, _, offset, size, _ = struct.unpack_from('>IIIII', raw, 8 + i * 20)
            if cputype in (0x0100000C, 12):
                raw = raw[offset:offset + size]
                break
    ncmds = struct.unpack_from('<I', raw, 16)[0]
    pos, segments = 32, []
    for _ in range(ncmds):
        cmd, cmdsize = struct.unpack_from('<II', raw, pos)
        if cmd == 0x19:
            name = raw[pos + 8:pos + 24].split(b'\0', 1)[0].decode('ascii', 'replace')
            segments.append((name, *struct.unpack_from('<QQQQ', raw, pos + 24)))
        pos += cmdsize
    return raw, segments


def va_of(segments, file_offset: int):
    for name, vmaddr, _, fileoff, filesize in segments:
        if fileoff <= file_offset < fileoff + filesize:
            return vmaddr + file_offset - fileoff
    return None


def backed(segments, va: int, size: int):
    for _, vmaddr, _, fileoff, filesize in segments:
        if vmaddr <= va and va + size <= vmaddr + filesize:
            return fileoff + va - vmaddr
    return None


def find_vtable(raw: bytes, segments) -> tuple[int, int]:
    hits = []
    start = 0
    while True:
        i = raw.find(ECTOR_SIGNATURE, start)
        if i < 0:
            break
        hits.append(i)
        start = i + 1
    if len(hits) != 1:
        raise SystemExit(f'IOHIDDevice constructor signature: {len(hits)} hits')
    ctor = hits[0]
    w = struct.unpack_from('<I', raw, ctor + 0x0c)[0]
    if (w & 0x9F000000) != 0x90000000:
        raise SystemExit('constructor does not start with ADRP')
    ctor_va = va_of(segments, ctor)
    imm = (((w >> 5) & 0x7FFFF) << 2) | ((w >> 29) & 3)
    if imm & (1 << 20):
        imm -= 1 << 21
    page = (ctor_va & ~0xfff) + (imm << 12)
    w2 = struct.unpack_from('<I', raw, ctor + 0x10)[0]
    if (w2 & 0xFF800000) != 0x91000000:
        raise SystemExit('constructor vtable store is not ADRP+ADD')
    vtable = page + ((w2 >> 10) & 0xFFF)
    return vtable, ctor_va


def verify(raw: bytes, segments, vtable: int) -> dict:
    at = backed(segments, vtable, HID_VTABLE_LEN * 8 + 24)
    if at is None:
        raise SystemExit('IOHIDDevice vtable not backed')
    slots = struct.unpack_from(f'<{HID_VTABLE_LEN}Q', raw, at)
    if not all(slots) or raw[at + HID_VTABLE_LEN * 8:at + HID_VTABLE_LEN * 8 + 24] != bytes(24):
        raise SystemExit('unexpected IOHIDDevice vtable extent or boundary')
    pure = [i for i, value in enumerate(slots) if value == slots[180]]
    if pure != [180]:
        raise SystemExit(f'unexpected abstract slots: {pure}')
    return {'vtable_va': f'0x{vtable:016x}', 'pure_slots': pure,
            'slot_180': f'0x{slots[180]:016x}'}


def write_header(pure: list[int], out: Path) -> Path:
    lines = [
        '// SPDX-License-Identifier: BSD-2-Clause-Patent',
        '// Generated from the TB371FC 21H461 IOHIDDevice vtable audit.',
        '#pragma once',
        '#include <IOKit/IOService.h>',
        '#include <IOKit/IOMemoryDescriptor.h>',
        'class IOHIDDevice : public IOService {',
        ' OSDeclareAbstractStructors(IOHIDDevice)',
        ' unsigned char originalPrivate[0xd0 - sizeof(IOService)];',
        'public:',
        ' using IOService::setProperty;',
        ' IOReturn Dispatch(IORPC) override;',
        ' void free() override;',
        ' bool init(OSDictionary *properties = nullptr) override;',
        ' bool setProperty(const OSSymbol *, OSObject *) override;',
        ' bool willTerminate(IOService *, IOOptionBits) override;',
        ' IOReturn configureReport(IOReportChannelList *, IOReportConfigureAction, void *, void *) override;',
        ' IOReturn updateReport(IOReportChannelList *, IOReportUpdateAction, void *, void *) override;',
        ' bool start(IOService *) override;',
        ' void stop(IOService *) override;',
        ' bool handleOpen(IOService *, IOOptionBits, void *) override;',
        ' void handleClose(IOService *, IOOptionBits) override;',
        ' bool handleIsOpen(const IOService *) const override;',
        ' bool matchPropertyTable(OSDictionary *, SInt32 *) override;',
        ' IOReturn message(UInt32, IOService *, void *) override;',
        ' IOReturn newUserClient(task_t, void *, UInt32, OSDictionary *, IOUserClient **) override;',
    ]
    for i in range(168, HID_VTABLE_LEN):
        if i == 171:
            lines.append(' virtual OSString *newTransportString() const;')
        elif i == 173:
            lines.append(' virtual OSString *newProductString() const;')
        elif i == 180:
            lines.append(' virtual IOReturn newReportDescriptor(IOMemoryDescriptor **) const = 0;')
        elif i == 181:
            lines.append(' virtual IOReturn handleReport(IOMemoryDescriptor *, unsigned, IOOptionBits);')
        else:
            lines.append(
                f' virtual __attribute__((deprecated("Unqualified prototype: never call from source"))) void opaque{i}();'
            )
    lines.append('};')
    lines.append('static_assert(sizeof(IOHIDDevice) == 0xd0, "Original device instance size");')
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text('\n'.join(lines) + '\n', encoding='utf-8')
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--kernelcache', type=Path, default=KC)
    parser.add_argument('--out', type=Path, default=OUT)
    args = parser.parse_args()

    raw, segments = image(args.kernelcache.read_bytes())
    vtable, ctor = find_vtable(raw, segments)
    report = verify(raw, segments, vtable)
    report['ctor_va'] = f'0x{ctor:016x}'
    report['kernelcache_sha256'] = hashlib.sha256(raw).hexdigest()
    out = write_header(report['pure_slots'], args.out)
    args.out.with_suffix('.json').write_text(json.dumps(report, indent=2) + '\n')
    print(f"IOHIDDevice vtable 0x{vtable:016x} ctor 0x{ctor:016x} pure={report['pure_slots']}")
    print(f'wrote {out}')


if __name__ == '__main__':
    main()
