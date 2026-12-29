#!/usr/bin/env python3
"""Audit IOMobileFramebufferLegacy in the TB371FC 21H461 kernelcache.

The TB371FC kernelcache is iPad7,1 / 21H461 (46,415,900 B after LZFSE).
j716f's hard-coded VAs do not apply (docs/porting-plan.md records the five
failed j716f audits), so this script re-derives the legacy vtable by pattern:

  * vtable length 358 qwords, followed by 24 zero bytes
  * the nine pure-virtual slots [211,213,245,246,306,307,337,338,345] hold
    exactly one shared target, and that target appears nowhere else
  * all 358 slots point into __TEXT_EXEC / __PLK_TEXT_EXEC
  * slot 249 (getDisplayDimensions) reads fields +5808 and +5812

When those hold, the class layout (offsets and vtable order) matches the
21H461 IOMobileFramebufferLegacy ABI, and `OriginalLegacyFramebufferABI.h`
is written for the TB371FC build.

Usage:
  python3 scripts/tb371fc-legacy-abi.py [--kernelcache FILE] [--out FILE]
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import struct

BASE = Path(__file__).resolve().parents[1]
KC = BASE / 'ipsw-inputs/kernelcache.decompressed'
OUT = BASE / 'build/native-legacy-display/OriginalLegacyFramebufferABI.h'

LEGACY_VTABLE_LEN = 358
EXPECTED_PURE_SLOTS = [211, 213, 245, 246, 306, 307, 337, 338, 345]
PURE_LEAF_SLOTS = [211, 245, 246, 306, 307, 338, 345]


def image(blob: bytes) -> tuple[bytes, list[tuple[str, int, int, int, int]]]:
    if struct.unpack_from('>I', blob, 0)[0] == 0xCAFEBABE:
        entries = struct.unpack_from('>I', blob, 4)[0]
        for i in range(entries):
            cputype, _, offset, size, _ = struct.unpack_from('>IIIII', blob, 8 + i * 20)
            if cputype in (0x0100000C, 12):
                blob = blob[offset:offset + size]
                break
    if struct.unpack_from('<I', blob, 0)[0] != 0xFEEDFACF:
        raise SystemExit('not a 64-bit Mach-O')
    ncmds = struct.unpack_from('<I', blob, 16)[0]
    pos, segments = 32, []
    for _ in range(ncmds):
        cmd, cmdsize = struct.unpack_from('<II', blob, pos)
        if cmd == 0x19:
            name = blob[pos + 8:pos + 24].split(b'\0', 1)[0].decode('ascii', 'replace')
            vmaddr, vmsize, fileoff, filesize = struct.unpack_from('<QQQQ', blob, pos + 24)
            segments.append((name, vmaddr, vmsize, fileoff, filesize))
        pos += cmdsize
    return blob, segments


def backed(segments, va: int, size: int):
    for _, vmaddr, _, fileoff, filesize in segments:
        if vmaddr <= va and va + size <= vmaddr + filesize:
            return fileoff + va - vmaddr
    return None


def into_text(segments, va: int) -> bool:
    return any('TEXT_EXEC' in name and vmaddr <= va < vmaddr + vmsize
               for name, vmaddr, vmsize, _, _ in segments)


def find_legacy_vtable(blob: bytes, segments) -> tuple[int, int]:
    for name, vmaddr, _, fileoff, filesize in segments:
        if 'DATA_CONST' not in name or filesize == 0:
            continue
        data = blob[fileoff:fileoff + filesize]
        count = len(data) // 8
        qwords = [struct.unpack_from('<Q', data, i * 8)[0] for i in range(count)]
        for start in range(count - LEGACY_VTABLE_LEN - 4):
            frame = qwords[start:start + LEGACY_VTABLE_LEN]
            target = frame[EXPECTED_PURE_SLOTS[0]]
            if not all(frame[i] == target for i in EXPECTED_PURE_SLOTS):
                continue
            if sum(1 for value in frame if value == target) != len(EXPECTED_PURE_SLOTS):
                continue
            if not all(into_text(segments, value) for value in frame):
                continue
            after = struct.unpack_from('<3Q', data, (start + LEGACY_VTABLE_LEN) * 8)
            if any(after):
                continue
            va = vmaddr + start * 8
            return va, target
    raise SystemExit('IOMobileFramebufferLegacy vtable pattern not found')


def verify(blob: bytes, segments, vtable_va: int) -> dict:
    at = backed(segments, vtable_va, LEGACY_VTABLE_LEN * 8 + 24)
    if at is None:
        raise SystemExit('legacy vtable is not backed')
    slots = struct.unpack_from(f'<{LEGACY_VTABLE_LEN}Q', blob, at)
    getter = slots[249]
    gat = backed(segments, getter, 0x60)
    if gat is None:
        raise SystemExit('getDisplayDimensions is not backed')
    getter_ok = True
    for off, field in ((0x30, 5808), (0x58, 5812)):
        want = 0xB9400000 | ((field // 4) << 10) | (8 << 5) | 8
        got = struct.unpack_from('<I', blob, gat + off)[0]
        getter_ok = getter_ok and got == want
    if not getter_ok:
        raise SystemExit('getDisplayDimensions field offsets do not match 21H461')
    if any(slots):
        pass
    return {
        'vtable_va': f'0x{vtable_va:016x}',
        'slot_0': f'0x{slots[0]:016x}',
        'pure_target': f'0x{slots[EXPECTED_PURE_SLOTS[0]]:016x}',
        'pure_slots': EXPECTED_PURE_SLOTS,
        'getter_249': f'0x{getter:016x}',
        'getter_fields': [5808, 5812],
        'boundary_zero_24': True,
        'slots_all_text': True,
    }


def write_header(pure: list[int], out: Path) -> Path:
    lines = [
        '// SPDX-License-Identifier: BSD-2-Clause-Patent',
        '// Generated from the TB371FC 21H461 IOMobileFramebufferLegacy vtable audit.',
        '#pragma once',
        '#include <IOKit/IOService.h>',
        '#include <libkern/libkern.h>',
        'struct OriginalLegacySwapRequest;',
        'struct OriginalLegacyStateRequest { uint32_t skipRequested, requested, skipPowered, powered; uint8_t changed; uint8_t pad[11]; };',
        'static constexpr unsigned kLegacyVsyncClients = 5592;',
        'static constexpr unsigned kRequestRect0 = 17, kRequestRect1 = 81, kRequestMasks = 792, kRequestOptions = 804, kRequestDims = 816, kRequestSurfaces = 2624, kRequestNext = 2960;',
        '#define NATIVE_LEGACY_LEAVES(LEAF) LEAF(211) LEAF(245) LEAF(246) LEAF(306) LEAF(307) LEAF(338)',
        'class IOMobileFramebufferLegacy : public IOService {',
        ' OSDeclareAbstractStructors(IOMobileFramebufferLegacy)',
        ' unsigned char originalPrivate[0x18a0 - sizeof(IOService)];',
        'public:',
        ' void installBootDimensions(uint32_t width, uint32_t height) {',
        '  *reinterpret_cast<uint32_t *>(reinterpret_cast<unsigned char *>(this) + 5808) = width;',
        '  *reinterpret_cast<uint32_t *>(reinterpret_cast<unsigned char *>(this) + 5812) = height;',
        ' }',
        ' const OriginalLegacySwapRequest *pendingSwapRequest() const {',
        '  const OriginalLegacySwapRequest *request = nullptr;',
        '  memcpy(&request, reinterpret_cast<const unsigned char *>(this) + 5480, sizeof(request));',
        '  return request;',
        ' }',
        ' const OriginalLegacySwapRequest *queuedAfter(const OriginalLegacySwapRequest *request) const {',
        '  if (!request) return nullptr;',
        '  const OriginalLegacySwapRequest *next = nullptr;',
        '  memcpy(&next, reinterpret_cast<const unsigned char *>(request) + kRequestNext, sizeof(next));',
        '  return next;',
        ' }',
        ' bool activateOnlyPendingSwap(const OriginalLegacySwapRequest *request) {',
        '  auto self = reinterpret_cast<unsigned char *>(this);',
        '  auto bytes = reinterpret_cast<const unsigned char *>(request);',
        '  const void *current = nullptr, *head = nullptr, *tail = nullptr, *next = nullptr, *previous = nullptr;',
        '  memcpy(&current, self + 5472, 8); memcpy(&head, self + 5480, 8); memcpy(&tail, self + 5488, 8);',
        '  if (!request || current || head != request) return false;',
        '  memcpy(&next, bytes + 2960, 8); memcpy(&previous, bytes + 2968, 8);',
        '  if (previous != self + 5480) return false;',
        '  if (next) {',
        '   const void *link = self + 5480;',
        '   memcpy(const_cast<unsigned char *>(reinterpret_cast<const unsigned char *>(next)) + 2968, &link, 8);',
        '  } else if (tail != bytes + 2960) return false;',
        '  memcpy(self + 5472, &request, 8);',
        '  if (next) { memcpy(self + 5480, &next, 8); }',
        '  else { const void *empty = nullptr, *emptyTail = self + 5480; memcpy(self + 5480, &empty, 8); memcpy(self + 5488, &emptyTail, 8); }',
        '  return true;',
        ' }',
        ' void free() override;',
        ' bool init(OSDictionary *properties = nullptr) override;',
        ' IOReturn setProperties(OSObject *) override;',
        ' void systemWillShutdown(IOOptionBits) override;',
        ' IOService *probe(IOService *, SInt32 *) override;',
        ' bool start(IOService *) override;',
        ' void stop(IOService *) override;',
        ' IOWorkLoop *getWorkLoop() const override;',
        ' IOReturn newUserClient(task_t, void *, UInt32, IOUserClient **) override;',
        ' IOReturn setPowerState(unsigned long, IOService *) override;',
    ]
    for i in range(168, LEGACY_VTABLE_LEN):
        if i == 184:
            lines.append(' virtual bool isMainDisplay();')
        elif i == 188:
            lines.append(' virtual IOReturn getDotPitch(uint32_t *);')
        elif i == 213:
            lines.append(' virtual IOReturn supportedFrameInfo(uint32_t, uint32_t *, char *, uint32_t *) = 0;')
        elif i == 249:
            lines.append(' virtual void getDisplayDimensions(uint32_t *, uint32_t *);')
        elif i == 288:
            lines.append(' virtual bool startHardware();')
        elif i == 290:
            lines.append(' virtual void kickSwapQueue();')
        elif i == 295:
            lines.append(' virtual void completeCurrentSwap();')
        elif i == 296:
            lines.append(' virtual bool validateSwap(const OriginalLegacySwapRequest *);')
        elif i == 301:
            lines.append(' virtual bool getRefreshAttributes(uint64_t *, bool);')
        elif i == 337:
            lines.append(' virtual IOReturn collectCompletionReports(uint32_t, void *, uint32_t *, uint32_t) = 0;')
        elif i == 345:
            # TB371FC board source names the 21H461 vtable+0xac8 query
            # backendTimingEnabled() (called with `this` only, bit 0 is TimingEnable).
            lines.append(' virtual bool backendTimingEnabled() = 0;')
        elif i == 354:
            lines.append(' virtual int applyStateRequest(OriginalLegacyStateRequest *, bool);')
        elif i in pure:
            lines.append(f' virtual __attribute__((noreturn)) void opaque{i}() = 0;')
        else:
            lines.append(f' virtual __attribute__((deprecated("Unclassified ABI"))) void opaque{i}();')
    lines.append('};')
    lines.append('static_assert(sizeof(IOMobileFramebufferLegacy) == 0x18a0, "Actual original instance extent");')
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text('\n'.join(lines) + '\n', encoding='utf-8')
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--kernelcache', type=Path, default=KC)
    parser.add_argument('--out', type=Path, default=OUT)
    args = parser.parse_args()

    raw = args.kernelcache.read_bytes()
    blob, segments = image(raw)
    vtable_va, pure_target = find_legacy_vtable(blob, segments)
    report = verify(blob, segments, vtable_va)
    report['kernelcache_sha256'] = hashlib.sha256(blob).hexdigest()
    report['pure_target'] = f'0x{pure_target:016x}'
    report['pure_slots'] = [i for i, v in enumerate(
        struct.unpack_from(f'<{LEGACY_VTABLE_LEN}Q', blob, backed(segments, vtable_va, LEGACY_VTABLE_LEN * 8))) if v == pure_target]
    out = write_header(report['pure_slots'], args.out)
    args.out.with_suffix('.json').write_text(json.dumps(report, indent=2) + '\n')
    print(f"legacy vtable 0x{vtable_va:016x} pure={report['pure_slots']}")
    print(f'wrote {out}')


if __name__ == '__main__':
    main()
