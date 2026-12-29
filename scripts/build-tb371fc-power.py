#!/usr/bin/env python3
"""Build the TB371FC platform power hooks archive (libTb371fcPower.a).

Compiles package/power/Tb371fcPowerHooks.c against the active XNU compile
record. The hooks are pointer/state variables consumed by drivers/ArmCpu.
This archive only provides correct object types and zero defaults; ArmCpu
installs its own handlers at boot when the matching boot arguments are given.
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

SOURCE = ROOT / 'kits/tb371fc/power/Tb371fcPowerHooks.c'
OUT = ROOT / 'build/tb371fc-power'
RECORD = ROOT / 'build/xnu/ios-obj/DEVELOPMENT_ARM64_BCM2837/iokit/DEVELOPMENT/IOPlatformExpert.cpo.json'


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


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
    return cmd + ['-I', str(source.parent), '-w']


def main() -> None:
    if not RECORD.is_file():
        raise SystemExit(f'Missing XNU compile record: {RECORD}')
    if not SOURCE.is_file():
        raise SystemExit(f'Missing power hooks source: {SOURCE}')
    OUT.mkdir(parents=True, exist_ok=True)
    record = json.loads(RECORD.read_text().strip().rstrip(','))
    obj = OUT / 'Tb371fcPowerHooks.o'
    result = subprocess.run(command_for(record, SOURCE, obj),
                            cwd=Path(record['directory']).resolve(),
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if result.returncode:
        raise SystemExit('compile failed:\n' + result.stdout[-4000:])
    ar = shutil.which('llvm-ar') or shutil.which('ar') or 'ar'
    archive = OUT / 'libTb371fcPower.a'
    archive.unlink(missing_ok=True)
    subprocess.run([ar, 'rcs', str(archive), str(obj)], cwd=ROOT, check=True)
    report = {
        'schema_version': 2,
        'board': 'tb371fc',
        'triple': TRIPLE,
        'archive': str(archive),
        'archive_sha256': sha256(archive),
        'source_sha256': {str(SOURCE.relative_to(ROOT)): sha256(SOURCE)},
        'status': 'board-power-hooks',
    }
    (OUT / 'build-report.json').write_text(json.dumps(report, indent=2) + '\n')
    print(f'PASS: TB371FC power hooks ({archive.stat().st_size} B)')


if __name__ == '__main__':
    main()
