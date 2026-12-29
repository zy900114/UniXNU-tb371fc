#!/usr/bin/env python3
"""Build the TB371FC input archive (libTb371fcInput.late.a).

Compiles the migrated touch/buttons/HID sources against the active XNU compile
records, generates OriginalHidDeviceABI.h from the target kernelcache, then
creates original-bindings.S that binds the undefined original IOHIDDevice
symbols to their kernelcache addresses.

This produces the input archive only; it is not evidence that touch or the
buttons work on hardware.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from kernel_target import TRIPLE

INPUT = ROOT / 'kits/tb371fc/input'
OUT = ROOT / 'build/tb371fc-input'
HEADER = OUT / 'OriginalHidDeviceABI.h'
ARCHIVE = OUT / 'libTb371fcInput.late.a'
CXX_RECORD = ROOT / 'build/xnu/ios-obj/DEVELOPMENT_ARM64_BCM2837/iokit/DEVELOPMENT/IOPlatformExpert.cpo.json'
C_RECORD = ROOT / 'build/xnu/ios-obj/DEVELOPMENT_ARM64_BCM2837/osfmk/DEVELOPMENT/action.o.json'
SOURCES = [
    'Tb371fcTouch/Tb371fcTouchRuntime.cpp',
    'Tb371fcTouch/Tb371fcTouchReport.c',
    'Tb371fcTouch/Tb371fcTouchPublish.c',
    'Tb371fcButtons/Tb371fcButtonsRuntime.cpp',
    'Tb371fcInput/Tb371fcHidLifecycle.cpp',
    'NovatekProtocol/NvtProtocol.c',
    'QcomGeniSpi/GeniSpi.c',
    'ShengHidInput/NativeHidInput.cpp',
]
# Original IOHIDDevice symbols that are not vtable slots. Derived from the
# 21H461 kernelcache constructor signature and its ADRP/ADD references.
FIXED_BINDINGS = {
    '__ZN11IOHIDDeviceC2EPK11OSMetaClass': 0xfffffff005ad94f8,
    '__ZN11IOHIDDeviceD2Ev': 0xfffffff005ad9518,
    '__ZN11IOHIDDevice10gMetaClassE': 0xfffffff007ae6fa0,
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def kernelcache() -> Path:
    candidates = [
        ROOT / 'ipsw-inputs/kernelcache.decompressed',
        ROOT.parents[3] / 'ipsw/21H461/kernelcache.decompressed',
    ]
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    raise SystemExit('kernelcache.decompressed not found (ipsw fetch first)')


def command_for(record: dict, source: Path, output: Path) -> list[str]:
    args = record['arguments']
    cmd, i = [], 0
    while i < len(args):
        value = args[i]
        if value == record['file']:
            cmd.append(str(source))
        elif value == '-o':
            cmd += ['-o', str(output)]
            i += 1
        elif value in ('-MF', '-MJ', '-MT', '-MQ'):
            i += 1
        elif value == '-Xclang' and i + 1 < len(args) and args[i + 1].startswith('-W'):
            i += 1
        elif value.startswith('-W'):
            pass
        else:
            cmd.append(value)
        i += 1
    cmd += ['-I', str(OUT), '-I', str(source.parent), '-w']
    for directory in INPUT.iterdir():
        if directory.is_dir():
            cmd += ['-I', str(directory)]
    return cmd


class MachO:
    """Minimal Mach-O object/symbol/relocation reader."""

    def __init__(self, raw: bytes):
        self.raw = raw
        self.sections = []
        self.symbols = []
        ncmds = struct.unpack_from('<I', raw, 16)[0]
        pos, symtab = 32, None
        for _ in range(ncmds):
            cmd, cmdsize = struct.unpack_from('<II', raw, pos)
            if cmd == 0x19:
                nsects = struct.unpack_from('<I', raw, pos + 64)[0]
                for n in range(nsects):
                    at = pos + 72 + n * 80
                    name = raw[at:at + 16].split(b'\0', 1)[0].decode('latin1')
                    addr, size = struct.unpack_from('<QQ', raw, at + 32)
                    offset, _, reloff, nreloc = struct.unpack_from('<IIII', raw, at + 48)
                    self.sections.append({'name': name, 'addr': addr, 'size': size, 'offset': offset,
                                          'reloff': reloff, 'nreloc': nreloc})
            elif cmd == 0x2:
                symtab = struct.unpack_from('<IIII', raw, pos + 8)
            pos += cmdsize
        if symtab is None:
            raise SystemExit('object has no symbol table')
        self.symoff, nsyms, self.stroff, _ = symtab
        for i in range(nsyms):
            strx, ntype, nsect, _, value = struct.unpack_from('<IBBHQ', raw, self.symoff + i * 16)
            end = raw.find(b'\0', self.stroff + strx)
            name = raw[self.stroff + strx:end].decode('latin1')
            self.symbols.append({'name': name, 'type': ntype, 'sect': nsect, 'value': value})

    def relocations(self, section: dict) -> dict[int, int]:
        out = {}
        for i in range(section['nreloc']):
            offset, bits = struct.unpack_from('<II', self.raw, section['reloff'] + i * 8)
            if (bits >> 27) & 1 and (bits >> 28) == 0 and ((bits >> 25) & 3) == 3:
                out[section['addr'] + offset] = bits & 0xFFFFFF
        return out

    def globalize(self, name: str) -> None:
        for i, symbol in enumerate(self.symbols):
            if symbol['name'] == name and not symbol['type'] & 0x01:
                at = self.symoff + i * 16 + 4
                self.raw = self.raw[:at] + bytes([self.raw[at] | 0x01]) + self.raw[at + 1:]
                symbol['type'] |= 0x01


def vtable_bindings(obj: Path, slots: tuple[int, ...]) -> tuple[dict[str, int], int | None]:
    macho = MachO(obj.read_bytes())
    vtable = next((s for s in macho.symbols if s['name'] == '__ZTV14NativeHidInput'), None)
    if vtable is None:
        return {}, None
    section = macho.sections[vtable['sect'] - 1]
    relocs = macho.relocations(section)
    bindings: dict[str, int] = {}
    for i in range(207):
        index = relocs.get(vtable['value'] + 16 + i * 8)
        if index is None:
            continue
        name = macho.symbols[index]['name']
        if 'IOHIDDevice' in name:
            bindings[name] = slots[i]
    return bindings, vtable['value']


def main() -> None:
    if not CXX_RECORD.is_file() or not C_RECORD.is_file():
        raise SystemExit('Missing XNU compile records')
    if not INPUT.is_dir():
        raise SystemExit(f'Missing board input directory: {INPUT}')
    OUT.mkdir(parents=True, exist_ok=True)

    kc = kernelcache()
    subprocess.run([
        sys.executable, str(ROOT / 'scripts/tb371fc-hid-abi.py'),
        '--kernelcache', str(kc), '--out', str(HEADER),
    ], check=True)
    hid_report = json.loads(HEADER.with_suffix('.json').read_text())
    hid_vtable = int(hid_report['vtable_va'], 16)

    # Read the IOHIDDevice vtable slots from the kernelcache.
    spec = importlib.util.spec_from_file_location('tb_hid_abi', ROOT / 'scripts/tb371fc-hid-abi.py')
    hid = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(hid)
    raw, segments = hid.image(kc.read_bytes())
    at = hid.backed(segments, hid_vtable, 207 * 8)
    slots = struct.unpack_from('<207Q', raw, at)

    cxx = json.loads(CXX_RECORD.read_text().strip().rstrip(','))
    c_rec = json.loads(C_RECORD.read_text().strip().rstrip(','))
    objects = []
    for name in SOURCES:
        source = INPUT / name
        obj = OUT / (name.replace('/', '_') + '.o')
        record = c_rec if name.endswith('.c') else cxx
        result = subprocess.run(command_for(record, source, obj),
                                cwd=Path(record['directory']).resolve(),
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        if result.returncode:
            raise SystemExit(f'{name} compile failed:\n' + result.stdout[-4000:])
        objects.append(obj)

    # Tb371fcHidLifecycle.cpp calls the static initializer of NativeHidInput
    # through an asm label; clang emits it as a local symbol, so make it global.
    native_hid = OUT / 'ShengHidInput_NativeHidInput.cpp.o'
    macho = MachO(native_hid.read_bytes())
    macho.globalize('__GLOBAL__sub_I_NativeHidInput.cpp')
    native_hid.write_bytes(macho.raw)

    bindings, _ = vtable_bindings(OUT / 'ShengHidInput_NativeHidInput.cpp.o', slots)
    bindings['__ZTV11IOHIDDevice'] = hid_vtable - 16
    bindings.update(FIXED_BINDINGS)

    undefined = set()
    for obj in objects:
        for symbol in MachO(obj.read_bytes()).symbols:
            if symbol['type'] & 0x0e == 0 and 'IOHIDDevice' in symbol['name']:
                undefined.add(symbol['name'])
    missing = undefined - set(bindings)
    if missing:
        raise SystemExit('missing IOHIDDevice bindings: ' + ', '.join(sorted(missing)))

    assembly = OUT / 'original-bindings.S'
    assembly.write_text(''.join(
        f'.globl {name}\n.set {name}, {address:#x}\n'
        for name, address in sorted(bindings.items())
    ))
    bindings_obj = OUT / 'original-bindings.o'
    subprocess.run([cxx['arguments'][0], '-target', TRIPLE, '-c', str(assembly), '-o', str(bindings_obj)], check=True)
    objects.append(bindings_obj)

    # Tianma touch firmware (the runtime accepts only panel id 1 / 245760 bytes).
    firmware_candidates = []
    if os.environ.get('TB371FC_TOUCH_FIRMWARE'):
        firmware_candidates.append(Path(os.environ['TB371FC_TOUCH_FIRMWARE']))
    firmware_candidates.append(ROOT / 'kits/tb371fc/firmware/novatek_ts_tm_fw.bin')
    firmware = next((p for p in firmware_candidates if p.is_file()), None)
    firmware_bytes = firmware.stat().st_size if firmware else 0
    firmware_asm = OUT / 'touch-firmware.S'
    firmware_asm.write_text('\n'.join([
        '.section __DATA_CONST,__const',
        '.globl _native_touch_firmware',
        '.p2align 4',
        '_native_touch_firmware:',
        f'.incbin "{firmware}"' if firmware else '.space 16',
        '.globl _native_touch_firmware_size',
        '.p2align 2',
        '_native_touch_firmware_size:',
        f'.long {firmware_bytes}',
    ]) + '\n')
    firmware_obj = OUT / 'touch-firmware.o'
    subprocess.run([cxx['arguments'][0], '-target', TRIPLE, '-c', str(firmware_asm), '-o', str(firmware_obj)], check=True)
    objects.append(firmware_obj)

    ar = shutil.which('llvm-ar') or shutil.which('ar') or 'ar'
    ARCHIVE.unlink(missing_ok=True)
    subprocess.run([ar, 'rcs', str(ARCHIVE), *[str(o) for o in objects]], cwd=ROOT, check=True)

    tracked = [INPUT / name for name in SOURCES] + [HEADER, assembly, firmware_asm]
    report = {
        'schema_version': 2,
        'board': 'tb371fc',
        'triple': TRIPLE,
        'archive': str(ARCHIVE),
        'archive_sha256': sha256(ARCHIVE),
        'source_sha256': {str(p.relative_to(ROOT)): sha256(p) for p in tracked},
        'bindings': {name: f'0x{address:016x}' for name, address in sorted(bindings.items())},
        'status': 'board-input-archive',
    }
    (OUT / 'build-report.json').write_text(json.dumps(report, indent=2) + '\n')
    print(f'PASS: TB371FC input archive ({ARCHIVE.stat().st_size} B, {len(objects)} objects, '
          f'{len(bindings)} bindings)')


if __name__ == '__main__':
    main()
