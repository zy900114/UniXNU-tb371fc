#!/usr/bin/env python3
"""Build the TB371FC temporary board bridging archive (libTb371fcBoardBringup.a).

Compiles package/board/Tb371fcBoardStubs.c against the active kernel compile
record and writes a build-report.json with source/archive SHA-256 digests.
This archive is a linking bridge only; it is NOT a bootable board driver set.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from kernel_target import ARCH, IOS_VERSION, TRIPLE

# tree/kits/<kit> links to the device repository's package/ directory.
SOURCE = ROOT / 'kits/tb371fc/board/Tb371fcBoardStubs.c'
OUT = ROOT / 'build/tb371fc-board-active'
RECORD = ROOT / 'build/xnu/ios-obj/DEVELOPMENT_ARM64_BCM2837/iokit/DEVELOPMENT/IOPlatformExpert.cpo.json'


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def command_for(record: dict, source: Path, output: Path) -> list[str]:
    args = record['arguments']
    cmd, i = [], 0
    while i < len(args):
        v = args[i]
        if v == record['file']:
            cmd.append(str(source))
        elif v == '-o':
            cmd += ['-o', str(output)]
            i += 1
        elif v in ('-MF', '-MJ', '-MT', '-MQ'):
            i += 1
        elif v == '-Xclang' and i + 1 < len(args) and args[i + 1].startswith('-W'):
            i += 1
        elif v.startswith('-W'):
            pass
        else:
            cmd.append(v)
        i += 1
    return cmd


def main() -> None:
    if not RECORD.is_file():
        raise SystemExit(f'Missing XNU compile record: {RECORD}')
    record = json.loads(RECORD.read_text().strip().rstrip(','))
    OUT.mkdir(parents=True, exist_ok=True)
    obj = OUT / 'Tb371fcBoardStubs.o'
    cmd = command_for(record, SOURCE, obj)
    result = subprocess.run(cmd, cwd=Path(record['directory']).resolve(),
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if result.returncode:
        raise SystemExit('compile failed:\n' + result.stdout[-4000:])
    ar = shutil.which('llvm-ar') or shutil.which('ar') or 'ar'
    archive = OUT / 'libTb371fcBoardBringup.a'
    archive.unlink(missing_ok=True)
    subprocess.run([ar, 'rcs', str(archive), str(obj)], cwd=ROOT, check=True)
    report = {
        'schema_version': 2,
        'board': 'tb371fc',
        'triple': TRIPLE,
        'archive': str(archive),
        'archive_sha256': sha256(archive),
        'source_sha256': {'kits/tb371fc/board/Tb371fcBoardStubs.c': sha256(SOURCE)},
        'status': 'linking-bridge-only',
    }
    (OUT / 'build-report.json').write_text(json.dumps(report, indent=2) + '\n')
    print(f'PASS: TB371FC board linking bridge ({archive.stat().st_size} B)')


if __name__ == '__main__':
    main()
