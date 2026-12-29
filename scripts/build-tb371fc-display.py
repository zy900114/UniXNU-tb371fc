#!/usr/bin/env python3
"""Build the TB371FC legacy display archive (libNativeLegacyDisplay.late.a).

Compiles the migrated board display sources against the active XNU compile
record, generating OriginalLegacyFramebufferABI.h from the target kernelcache
first. Writes build-report.json with archive and source digests so the kernel
link step can verify the archive.

This produces the display archive only; it is not evidence that display works
on hardware.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import shutil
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


def main() -> None:
    if not RECORD.is_file():
        raise SystemExit(f'Missing XNU compile record: {RECORD}')
    if not DISPLAY.is_dir():
        raise SystemExit(f'Missing board display directory: {DISPLAY}')
    OUT.mkdir(parents=True, exist_ok=True)

    subprocess.run([
        sys.executable, str(ROOT / 'scripts/tb371fc-legacy-abi.py'),
        '--kernelcache', str(kernelcache()), '--out', str(HEADER),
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

    ar = shutil.which('llvm-ar') or shutil.which('ar') or 'ar'
    ARCHIVE.unlink(missing_ok=True)
    subprocess.run([ar, 'rcs', str(ARCHIVE), *[str(o) for o in objects]], cwd=ROOT, check=True)

    tracked = [DISPLAY / name for name in SOURCES] + [HEADER]
    report = {
        'schema_version': 2,
        'board': 'tb371fc',
        'triple': TRIPLE,
        'archive': str(ARCHIVE),
        'archive_sha256': sha256(ARCHIVE),
        'source_sha256': {str(p.relative_to(ROOT)): sha256(p) for p in tracked},
        'status': 'board-display-archive',
    }
    (OUT / 'build-report.json').write_text(json.dumps(report, indent=2) + '\n')
    print(f'PASS: TB371FC display archive ({ARCHIVE.stat().st_size} B, {len(objects)} objects)')


if __name__ == '__main__':
    main()
