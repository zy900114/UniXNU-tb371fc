#!/usr/bin/env python3
"""Build the TB371FC legacy display archive (libNativeLegacyDisplay.late.a).

Compiles the migrated board display sources against the active XNU compile
record, generates OriginalLegacyFramebufferABI.h from the target kernelcache,
then creates original-bindings.S that binds the undefined original
IOMobileFramebufferLegacy symbols to their kernelcache addresses.

This produces the display archive only; it is not evidence that display works
on hardware.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import struct
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from kernel_target import TRIPLE

DISPLAY = ROOT / 'kits/tb371fc/display'
OUT = ROOT / 'build/native-legacy-display'
RECORD = ROOT / 'build/xnu/ios-obj/DEVELOPMENT_ARM64_BCM2837/iokit/DEVELOPMENT/IOPlatformExpert.cpo.json'
HEADER = OUT / 'OriginalLegacyFramebufferABI.h'
ARCHIVE = OUT / 'libNativeLegacyDisplay.late.a'
SOURCES = [
    'NativeLegacyDisplay.cpp',
    'NativeGOPPresenter.cpp',
    'DisplayLifecycle.cpp',
    'DisplaySupport.cpp',
    'TbGpuCacheExport.cpp',
    'Tb371fcLegacyHooks.cpp',
]
# Original IOMobileFramebufferLegacy symbols that are not vtable slots.
# Derived from the 21H461 kernelcache: the constructor at ...65cc stores the
# vtable (ADRP/ADD at +0x0c), the destructor at ...6618, and the code at
# ...666c loads the OSMetaClass object at ...b35940 (same page offset as the
# value recorded by the j716f port for its 21H461 kernelcache).
FIXED_BINDINGS = {
    '__ZN25IOMobileFramebufferLegacy10gMetaClassE': 0xfffffff007b35940,
    '__ZN25IOMobileFramebufferLegacyC2EPK11OSMetaClass': 0xfffffff0067865cc,
    '__ZN25IOMobileFramebufferLegacyD2Ev': 0xfffffff006786618,
    # Found by the prologue + follow-up instruction signature of the 21H461
    # IOMobileGraphicsFamily functions; unique matches in the kernelcache.
    '_native_legacy_vsync_notify': 0xfffffff006796720,
    '_native_legacy_set_refresh_properties': 0xfffffff00679ebb8,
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
    cmd += ['-I', str(OUT), '-I', str(DISPLAY), '-w']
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
                    self.sections.append({
                        'name': name, 'addr': addr, 'size': size, 'offset': offset,
                        'reloff': reloff, 'nreloc': nreloc,
                    })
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
        for i in range((len(self.symbols))):
            symbol = self.symbols[i]
            if symbol['name'] == name and not symbol['type'] & 0x01:
                at = self.symoff + i * 16 + 4
                self.raw = self.raw[:at] + bytes([self.raw[at] | 0x01]) + self.raw[at + 1:]
                symbol['type'] |= 0x01


def legacy_slot_bindings(objects: list[Path], slots: tuple[int, ...]) -> dict[str, int]:
    bindings: dict[str, int] = {}
    for obj in objects:
        macho = MachO(obj.read_bytes())
        vtable = next((s for s in macho.symbols if s['name'] == '__ZTV19NativeLegacyDisplay'), None)
        if vtable is None:
            continue
        section = macho.sections[vtable['sect'] - 1]
        relocs = macho.relocations(section)
        for i in range(358):
            index = relocs.get(vtable['value'] + 16 + i * 8)
            if index is None:
                continue
            name = macho.symbols[index]['name']
            if 'IOMobileFramebufferLegacy' in name:
                bindings[name] = slots[i]
    return bindings


def main() -> None:
    if not RECORD.is_file():
        raise SystemExit(f'Missing XNU compile record: {RECORD}')
    if not DISPLAY.is_dir():
        raise SystemExit(f'Missing board display directory: {DISPLAY}')
    OUT.mkdir(parents=True, exist_ok=True)

    kc = kernelcache()
    spec = importlib.util.spec_from_file_location('tb_legacy_abi', ROOT / 'scripts/tb371fc-legacy-abi.py')
    abi = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(abi)
    blob, segments = abi.image(kc.read_bytes())
    vtable_va, _ = abi.find_legacy_vtable(blob, segments)
    at = abi.backed(segments, vtable_va, 358 * 8)
    slots = struct.unpack_from('<358Q', blob, at)

    subprocess.run([
        sys.executable, str(ROOT / 'scripts/tb371fc-legacy-abi.py'),
        '--kernelcache', str(kc), '--out', str(HEADER),
    ], check=True)

    record = json.loads(RECORD.read_text().strip().rstrip(','))
    objects = []
    for name in SOURCES:
        source = DISPLAY / name
        obj = OUT / (name + '.o')
        result = subprocess.run(command_for(record, source, obj),
                                cwd=Path(record['directory']).resolve(),
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        if result.returncode:
            raise SystemExit(f'{name} compile failed:\n' + result.stdout[-4000:])
        objects.append(obj)

    # DisplayLifecycle.cpp calls the static initializer of NativeLegacyDisplay
    # through an asm label; clang emits it as a local symbol, so make it global.
    native = OUT / 'NativeLegacyDisplay.cpp.o'
    macho = MachO(native.read_bytes())
    macho.globalize('__GLOBAL__sub_I_NativeLegacyDisplay.cpp')
    native.write_bytes(macho.raw)

    bindings = legacy_slot_bindings(objects, slots)
    bindings['__ZTV25IOMobileFramebufferLegacy'] = vtable_va - 16
    bindings.update(FIXED_BINDINGS)

    undefined = set()
    for obj in objects:
        for symbol in MachO(obj.read_bytes()).symbols:
            if symbol['type'] & 0x0e == 0 and 'IOMobileFramebufferLegacy' in symbol['name']:
                undefined.add(symbol['name'])
    missing = undefined - set(bindings)
    if missing:
        raise SystemExit('missing Legacy bindings: ' + ', '.join(sorted(missing)))

    assembly = OUT / 'original-bindings.S'
    assembly.write_text(''.join(
        f'.globl {name}\n.set {name}, {address:#x}\n'
        for name, address in sorted(bindings.items())
    ))
    bindings_obj = OUT / 'original-bindings.o'
    clang = record['arguments'][0]
    subprocess.run([clang, '-target', TRIPLE, '-c', str(assembly), '-o', str(bindings_obj)], check=True)
    objects.append(bindings_obj)

    ar = shutil.which('llvm-ar') or shutil.which('ar') or 'ar'
    ARCHIVE.unlink(missing_ok=True)
    subprocess.run([ar, 'rcs', str(ARCHIVE), *[str(o) for o in objects]], cwd=ROOT, check=True)

    tracked = [DISPLAY / name for name in SOURCES] + [HEADER, assembly]
    report = {
        'schema_version': 2,
        'board': 'tb371fc',
        'triple': TRIPLE,
        'archive': str(ARCHIVE),
        'archive_sha256': sha256(ARCHIVE),
        'source_sha256': {str(p.relative_to(ROOT)): sha256(p) for p in tracked},
        'bindings': {name: f'0x{address:016x}' for name, address in sorted(bindings.items())},
        'status': 'board-display-archive',
    }
    (OUT / 'build-report.json').write_text(json.dumps(report, indent=2) + '\n')
    print(f'PASS: TB371FC display archive ({ARCHIVE.stat().st_size} B, {len(objects)} objects, '
          f'{len(bindings)} bindings)')


if __name__ == '__main__':
    main()
