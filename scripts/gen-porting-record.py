#!/usr/bin/env python3
"""Generate an honest, validator-clean porting.toml for TB371FC."""
import pathlib
import tomllib

ROOT = pathlib.Path(__file__).resolve().parents[1]

DEVICE = {
    'name': 'tb371fc',
    'soc': 'SM8250',
    'os_profile': 'ipados-17.7.11-21H461',
    'summary': (
        'Lenovo Xiaoxin Pad Pro 12.7 2023 (TB371FC, spinel, SM8250, 8 GiB) working towards '
        'iPadOS 17.7.11 (21H461) on the official UniXNU Format 2 layout with companion '
        'uefi-tb371fc. Host-side hardware baseline, stock firmware extraction, IPSW input '
        'audit, board source migration and Format 2 configuration resolution are complete; '
        'no boot image has been built or flashed yet.'
    ),
}

# Every selected component in board.toml must appear in at least one area.
AREAS = [
    dict(
        id='configuration', status='implemented',
        components=['ArmDTPlatform', 'ArmCpu', 'SoftwareAES', 'XnuPrelink', 'DarwinBoot'],
        paths=['board.toml', 'feeds.toml', 'configs/**', 'dts/**', 'patches/**', 'scripts/**',
               'socs/sm8250/**', 'unixnu.local.toml.example', 'README.md', 'docs/**'],
        inputs=[
            'TB371FC / spinel / SM8250 / 8 GiB (MemTotal 7891120 kB), ZUI 16.0.474_ST_241129.',
            'UniXNU/UniXNU profile ipados-17.7.11-21H461 (iPad7,1, j120ap, chip_id 0x8011).',
            'Same-vendor SM8250 Format 2 reference Denis0x00/UniXNU-j716f + uefi-j716f.',
            'Local SM8250 SoC snapshot socs/sm8250/ (upstream UniXNU-sm8250-common is not published).',
        ],
        configuration=[
            'board.toml schema_version = 2, example = false, os_profile = ipados-17.7.11-21H461, '
            'arch.page_size = 4096, 11 components inherited from the proven j716f stack.',
            'configs/tb371fc_defconfig derived from j716f_defconfig; kernel.prelink tool = '
            'scripts/tb371fc-emit-prelink.py (21H461 !bundle.id exclusions + GOT rebinding).',
            'feeds.toml points sm8250 to local socs/sm8250; patches/xnu/series is currently empty.',
            'board.toml [ipsw] pins official Apple CDN URL, sha256 c84ad24b..., 6835124840 bytes; '
            '[payload.adt] chip_id = 8011, root_match_volume_uuid = 04769D26-2CA0-4825-B443-E2E5F88300F2, '
            'trust_cache_sha256 pinned from the OS profile.',
            '[userdata] first_lba = 3308072, last_lba = 30693370, lba_bytes = 4096 from stock gpt_main0.bin.',
        ],
        procedure=[
            'cd ../UniXNU && ./unixnu status --json -D ../UniXNU-tb371fc  (EXIT=0, 11 components).',
            'cd ../UniXNU && ./unixnu defconfig tb371fc_defconfig -D ../UniXNU-tb371fc  (EXIT=0).',
        ],
        findings=[
            'fastboot product is spinel (not sphtinel); kernel: uefi; secure: yes; unlocked: yes; '
            'slot-count: 2, current-slot: b, slot-unbootable:a:yes.',
            'A full UniXNU git checkout with component submodules is required for ./unixnu tree/fetch; '
            'CDN-assembled trees only support status/defconfig.',
            'j716f hard-coded 21H461 kernelcache VA/vtable constants do NOT match the '
            'iPad_Pro_HFR_17.7.11_21H461_Restore.ipsw kernelcache; ABI headers must be generated '
            'against the target kernelcache at build time.',
        ],
        completion=['./unixnu status, defconfig, tree, fetch and kernel all pass on a full checkout.'],
        limits=['owned_memory_size = 0 and dts/tb371fc.dts memory bank remain pending runtime FDT.'],
        next_action=['Fill owned_memory_size from the companion UEFI early-handoff log.'],
        evidence=[
            dict(kind='source', reference='board.toml', result='Format 2 manifest parsed with EXIT=0'),
            dict(kind='source', reference='docs/hardware-baseline.md', result='Measured identity, memory and partition baseline'),
            dict(kind='source', reference='docs/porting-plan.md', result='Component mapping and ABI audit findings'),
        ],
    ),
    dict(
        id='firmware', status='implemented',
        components=['DarwinBoot'],
        paths=['firmware-stock/**', 'uefi-tb371fc/**', 'proprietary-files.txt', 'scripts/parse_dtb.py',
               'scripts/sparse2raw.py', 'scripts/fat_extract.py'],
        inputs=[
            'ZUI 15.0.154_DEV_230507 fastboot package (6,214,265,530 B) and ZUI 16.0.474.7z '
            '(4,685,839,479 B, exact match for the installed system).',
            'Mu-Silicium uefi-j716f j716fPkg as the board package derivation base.',
        ],
        configuration=[
            'uefi-tb371fc/Platforms/Lenovo/tb371fcPkg (67 files) derived from j716fPkg with '
            'Tb371fcInheritedFbDxe, Tb371fcKeysDxe, Tb371fcIoConsoleBdsDxe, MemoryMapLib and '
            'Tb371fcEarlyHandoffLib; all 21 INF/INC/DEC references and .inf SOURCE files resolved.',
            'Measured framebuffer 2944x1840 BGRX32 @0x9C000000, stride 11776 (NT36532 3K panel; physical first-light contract) and '
            'High RAM 0xD0000000..0x200000000 (8 GiB SKU) are marked CANDIDATE/REQUIRED.',
            'FD base 0xCE000000 / 7 MiB is a placeholder pending hardware verification.',
        ],
        procedure=[
            'python3 scripts/parse_dtb.py firmware-stock/dtb.img',
            'python3 scripts/parse_dtb.py firmware-stock/dtbo.img',
            'python3 scripts/sparse2raw.py firmware-stock/vendor.img vendor-raw.ext4 && debugfs -R "ls -l /firmware" vendor-raw.ext4',
        ],
        findings=[
            'Stock dtb.img contains 3 kona base DTBs; /memory reg is a zero placeholder filled by ABL at runtime.',
            'UEFI FD must be measured on hardware; do not flash a placeholder FD.',
            'ZUI user build denies shell access to /sys/firmware/fdt and /proc/device-tree/*; '
            'runtime memory map will be captured by our own UEFI early handoff instead of rooting ZUI.',
        ],
        completion=['SILICIUM_UEFI.fd compiles and boots to the UniXNU menu on TB371FC.'],
        limits=['Mu-Silicium common layers (Common/Mu, Mu_Basecore, Silicon/*) are not in this skeleton.'],
        next_action=['Verify UEFI FD base, memory map and inherited framebuffer on hardware.'],
        evidence=[
            dict(kind='source', reference='README.md', result='67-file tb371fcPkg skeleton with REQUIRED markers'),
            dict(kind='source', reference='proprietary-files.txt', result='13 extracted GPU/touch/audio firmware hashes verified'),
        ],
    ),
    dict(
        id='cpu', status='planned',
        components=['ArmCpu', 'ArmDTPlatform'],
        paths=['dts/tb371fc.dts', 'socs/sm8250/dts/**', 'configs/tb371fc_defconfig'],
        inputs=['SM8250 / Kryo 585 (4x A77 + 4x A55), ARMv8.2-A without FEAT_PAuth.',
                'Stock DTB0 cpu nodes and sm8250.dtsi from the local SoC snapshot.'],
        configuration=['8-core SMP and Edge scheduler are opt-in via smp=1, matching j716f.'],
        procedure=['Inspect runtime CPU topology from the companion UEFI early FDT handoff.'],
        findings=['SM8250-AC lacks FEAT_PAuth; iPadOS 17 uses 4 KiB arm64 pages and no PAC.'],
        completion=['All 8 cores bring up with timer/IPI activity under XNU.'],
        limits=['No board CPU boot yet.'],
        next_action=['Enable smp=1 after initial single-core boot.'],
        evidence=[dict(kind='source', reference='dts/tb371fc.dts', result='Board DTS draft includes sm8250.dtsi')],
    ),
    dict(
        id='memory', status='implemented',
        components=['ArmDTPlatform'],
        paths=['dts/tb371fc.dts', 'uefi-tb371fc/Platforms/Lenovo/tb371fcPkg/Library/MemoryMapLib/**',
               'docs/hardware-baseline.md', 'board.toml'],
        inputs=['MemTotal 7891120 kB (~7.52 GiB) -> 8 GiB SKU.',
                'Stock DTB0 reserved-memory inventory (boot_log@0xb0000000 512 KiB no-map, '
                'cont_splash@0x9c000000 35 MiB, hyp@0x80000000 6 MiB, pil_* / adsp / cdsp / smem).'],
        configuration=['board.toml [payload.adt] owned_memory_size = 0 (pending runtime measurement).',
                       'MemoryMapLib High RAM = 0xD0000000..0x200000000 is a candidate value.'],
        procedure=['./unixnu status --json -D ../UniXNU-tb371fc',
                   'Capture ABL FDT + EFI memory descriptors via Tb371fcEarlyHandoffLib at first UEFI boot.'],
        findings=['Stock /memory reg is zero; ABL fills it from DDR/CDT. Rooting ZUI was rejected as '
                  'unnecessary risk; our own UEFI will record the exact runtime map.'],
        completion=['Contiguous XNU RAM window measured and owned_memory_size + memory nodes filled.'],
        limits=['No real memory bank verified yet; never use candidate values for a flashable image.'],
        next_action=['Backfill owned_memory_size and MemoryMapLib from first UEFI bring-up log.'],
        evidence=[dict(kind='source', reference='docs/hardware-baseline.md', result='Reserved-region inventory from stock DTB0')],
    ),
    dict(
        id='storage', status='implemented',
        components=['RamBlock'],
        paths=['package/storage/**', 'board.toml', 'firmware-stock/gpt_main0.bin',
               'firmware-stock/rawprogram*.xml', 'docs/hardware-baseline.md'],
        inputs=['Stock UFS LUN 0 gpt_main0.bin (4096-byte sectors) cross-checked with '
                'fastboot partition-size and /dev/block/by-name.',
                'j716f package/storage/ as the Format 2 storage derivation base.'],
        configuration=['userdata first_lba = 3308072, last_lba = 30693370, lba_bytes = 4096 '
                       '(112170184704 B, 104.47 GiB); super 3145728 sectors (12 GiB); '
                       'recovery_a 25600 sectors (100 MiB) — all match fastboot exactly.',
                       'boot_a/boot_b = 96 MiB; no vendor_boot partition; boot images target boot_a/boot_b.'],
        procedure=['Parse gpt_main0.bin (EFI PART at LBA 1, 4096-byte sectors).',
                   'Cross-check against rawprogram0.xml / rawprogram4.xml and fastboot partition-size.'],
        findings=['last_lba 30693370 matches the j716f baseline; LUN 0 = sda, LUN 4 = sde '
                  '(boot_a=sde11, boot_b=sde34, dtbo_a=sde17, dtbo_b=sde40).',
                  'package/storage has 27 files derived from j716f; SoC/ABI headers remain external.'],
        completion=['Native UFS read-only root and persistent APFS Data mount verified on hardware.'],
        limits=['Board archive build script and storage ABI headers are not generated yet.'],
        next_action=['Derive build-tb371fc-storage-active.py against the target kernelcache ABI.'],
        evidence=[
            dict(kind='source', reference='board.toml', result='Measured userdata LBA geometry'),
            dict(kind='source', reference='package/storage/README.md', result='27-file storage kit'),
        ],
    ),
    dict(
        id='display', status='implemented',
        components=['GopFramebuffer'],
        paths=['package/display/**', 'docs/hardware-baseline.md',
               'uefi-tb371fc/Platforms/Lenovo/tb371fcPkg/Drivers/Tb371fcInheritedFbDxe/**'],
        inputs=['Stock DTBO1 /fragment@39 & /fragment@40: NT36532 3K DSC video-mode panels '
                '(BOE and Tianma), 24 bpp; timing width=0x5c0(1472), height=0x730(1840), '
                'h-front 201/h-back 60/h-pulse 12, v-front 26/v-back 182/v-pulse 2.',
                'cont_splash_region@9c000000 = 0x2300000 (35 MiB).'],
        configuration=['GOP geometry 2944x1840 BGRX32 @0x9C000000 (stride 11776, measured on physical TB371FC) laid out in uefi-tb371fc; boot-time verification pending.',
                       'package/display holds 8 migrated source files from xiuyityer/UniXNU-tb371fc.'],
        procedure=['python3 scripts/parse_dtb.py firmware-stock/dtbo.img',
                   'Verify inherited framebuffer geometry and stride at first UEFI boot.'],
        findings=['Two panel suppliers (BOE / Tianma) share the NT36532 controller and '
                  'correspond to two Novatek touch firmware variants.',
                  'OriginalLegacyFramebufferABI.h is build-time generated and not committed.'],
        completion=['UniXNU menu and iPadOS desktop render at the correct resolution and refresh rate.'],
        limits=['Actual scanout geometry and colour order are unverified on hardware.'],
        next_action=['Confirm ABL framebuffer parameters in the UEFI early-handoff log.'],
        evidence=[dict(kind='source', reference='package/display/README.md', result='8-file display kit')],
    ),
    dict(
        id='input', status='implemented',
        components=['AppleKeyStoreState'],
        paths=['package/input/**', 'docs/hardware-baseline.md', 'proprietary-files.txt'],
        inputs=['DTBO1 /fragment@70/__overlay__/novatek@0 compatible = "novatek,NVT-ts-spi".',
                'Legacy Tb371fcTouchBoard.h and Tb371fcButtonsCore.h cross-checked with stock DTBO.',
                'Novatek BOE/TM touch firmware (245760 B each) from vendor.img.'],
        configuration=['SPI SE14 / QUP wrapper 2 (SE=0x00880000, QUP=0x008c0000), SMMU SID 0x63, '
                       'GCC wrapper-2 S0 vote 0x52010, SPI max 9.6 MHz; TLMM 0x0f000000, '
                       'GPIO 40-43 SPI, RESET=56, IRQ=68, PANEL_ID=82.',
                       'PM8150 PON PPID 0x008 (power/vol-down), GPIO PPID 0x0c5 (vol-up active low), '
                       'RT_STS=0x10; HID Consumer report2 power=2, volup=4, voldown=8.',
                       'Power long-press shutdown chord state machine ported from j716f.'],
        procedure=['python3 scripts/parse_dtb.py firmware-stock/dtbo.img',
                   'gcc -x c -fsyntax-only -Wall -Wextra Tb371fcButtonsCore.h Tb371fcTouchBoard.h'],
        findings=['Touch and button register/GPIO facts from the legacy repo match the stock DTBO exactly.',
                  'OriginalHidDeviceABI.h is generated at build time from the target kernelcache.'],
        completion=['Touch, power/volume keys and power long-press shutdown work under iPadOS.'],
        limits=['No compiled HID archive yet; ABI header not generated.'],
        next_action=['Generate OriginalHidDeviceABI.h from the target kernelcache and build the input archive.'],
        evidence=[dict(kind='source', reference='package/input/README.md', result='18-file input kit')],
    ),
    dict(
        id='gpu', status='implemented',
        components=['AdrenoFirmware', 'AdrenoPM4', 'ArmSmmu4K'],
        paths=['package/gpu/**', 'proprietary-files.txt', 'docs/hardware-baseline.md'],
        inputs=['Stock DTB0 qcom,kgsl-3d0@3d00000 (Adreno 650, SPI 300, chipid 0x06050002), '
                'qcom,gmu@3d6a000 (0x30000), RSCC 0x3de0000, GPUCC 0x3d90000, kgsl-smmu 0x3da0000.',
                'a650_gmu.bin, a650_sqe.fw and a650_zap.{b00,b01,b02,elf,mdt} from vendor.img.'],
        configuration=['package/gpu contains 58 source/header files (GpuProbe, GpuPowerBoard, '
                       'A650Gmu, full Adreno650, AdrenoPM4, AdrenoHfi and ArmSmmu4K headers).',
                       'All kit-internal #include dependencies are closed except ShengGmu.h (component layer).'],
        procedure=['python3 scripts/sparse2raw.py firmware-stock/vendor.img vendor-raw.ext4',
                   'debugfs -R "dump /firmware/a650_gmu.bin ..." vendor-raw.ext4',
                   'sha256sum firmware-stock/extracted/a650_*'],
        findings=['7 Adreno 650 GPU firmware files extracted with SHA-256 recorded in proprietary-files.txt.',
                  'Legacy GpuPowerBoard.h register facts align with the stock DTB0 GPU nodes.'],
        completion=['Adreno 650 KMD plus Metal acceleration verified on hardware.'],
        limits=['No GPU archive compiled; ShengGmu.h is supplied by the Format 2 component layer.'],
        next_action=['Build the GPU archive once the component tree and ABI headers are available.'],
        evidence=[dict(kind='source', reference='package/gpu/README.md', result='58-file GPU kit')],
    ),
    dict(
        id='network', status='implemented',
        components=[],
        paths=['dts/tb371fc.dts', 'docs/hardware-baseline.md'],
        inputs=['Stock DTB0 qcom,cnss-qca6390@b0000000 (QCA6390 Wi-Fi 6 + Bluetooth 5.2), '
                'wlan-en-gpio=0x65/0x14, qcom,bt-en-gpio=0x65/0x15, qcom,sw-ctrl-gpio=0x65/0x7c.'],
        configuration=['dts/tb371fc.dts exports wlan (qcom,qca6390) and bluetooth (qcom,qca6390-bt) '
                       'with unixnu,adt-name for launchd wifid/bluetoothd conditions.'],
        procedure=['python3 scripts/parse_dtb.py firmware-stock/dtb.img --all'],
        findings=['QCA6390 is the same wireless chip as j716f; WLAN main firmware is likely in '
                  'NON-HLOS.bin (FAT16 with obfuscated names) rather than /vendor/firmware/wlan.'],
        completion=['Wi-Fi and Bluetooth functional under iPadOS.'],
        limits=['WLAN/BT firmware hashes not yet extracted; no driver build or device test.'],
        next_action=['Extract WLAN/BT firmware from NON-HLOS.bin and enable the QCA6390 driver path.'],
        evidence=[dict(kind='source', reference='dts/tb371fc.dts', result='QCA6390 ADT nodes')],
    ),
    dict(
        id='audio', status='implemented',
        components=[],
        paths=['package/power/**', 'proprietary-files.txt', 'docs/hardware-baseline.md'],
        inputs=['WCD938x / Bolero / WSA macro codec from stock DTB0; '
                'tfa98xx_QS.cnt and tfa98xx_YC.cnt (24822 B each) from vendor.img.'],
        configuration=['package/power preserves RootLog and UfsProducerGate alongside PlatformPower.'],
        procedure=['debugfs -R "dump /firmware/tfa98xx_QS.cnt ..." vendor-raw.ext4'],
        findings=['Two TFA98xx amplifier calibration files exist (QS / YC), suggesting board or '
                  'supplier variants; SHA-256 recorded.'],
        completion=['Speaker, microphone and headset audio functional under iPadOS.'],
        limits=['No audio HAL or ADSP bring-up yet.'],
        next_action=['Port j716f audio HAL / ADSP board configuration to TB371FC.'],
        evidence=[dict(kind='source', reference='proprietary-files.txt', result='TFA98xx firmware hashes')],
    ),
    dict(
        id='power', status='implemented',
        components=[],
        paths=['package/power/**', 'dts/tb371fc.dts', 'docs/hardware-baseline.md'],
        inputs=['DTBO1 qcom,pm8150b@2/qcom,qpnp-smb5 (device_type = "battery", status = "ok") '
                'with chgr@1000, batif@1200, usb@1300, typec@1500, usb-pdphy@1700; '
                'qcom,fg-gen4 is status = "disabled".'],
        configuration=['package/power holds 9 migrated files (PlatformPower, RootLog, UfsProducerGate); '
                       'ApplePMGR private-layout probes are flagged for review before Format 2 use.'],
        procedure=['python3 scripts/parse_dtb.py firmware-stock/dtbo.img'],
        findings=['fastboot reports battery-soc-ok = yes, battery-voltage = 4289 mV, off-mode-charge = 1.',
                  'Fuel gauge (qcom,fg-gen4) disabled in DTBO; battery telemetry needs SMB5 path.'],
        completion=['Battery percentage, charging state and power button work under iPadOS.'],
        limits=['No compiled power archive; no device validation.'],
        next_action=['Review/rewrite PlatformPower probes for Format 2 and wire SMB5 battery telemetry.'],
        evidence=[dict(kind='source', reference='package/power/README.md', result='9-file power kit')],
    ),
    dict(
        id='packaging', status='planned',
        components=[],
        paths=['scripts/package.sh', 'unixnu.local.toml.example', 'board.toml'],
        inputs=['UniXNU Format 2 release/packaging pipeline and the companion uefi-tb371fc checkout.'],
        configuration=['scripts/package.sh is the unmodified official device packaging script; '
                       'unixnu.local.toml.example lists device, uefi, kernelcache, ipsw and REQUIRED_ inputs.'],
        procedure=['./unixnu fetch, ./unixnu kernel, ./unixnu build package, ./unixnu firmware, '
                   './unixnu payload, ./unixnu bootimg (deferred until inputs and ABI are ready).'],
        findings=['boot_a/boot_b are 96 MiB with max-download-size 768 MiB; no vendor_boot partition.'],
        completion=['boot.img builds and boots via fastboot boot or fastboot flash boot_b.'],
        limits=['Host-side packaging has not run; no boot image exists.'],
        next_action=['Complete a full UniXNU git checkout with submodules and macOS runner inputs.'],
        evidence=[dict(kind='source', reference='unixnu.local.toml.example', result='Local build input template')],
    ),
    dict(
        id='diagnostics', status='implemented',
        components=[],
        paths=['scripts/abi_audit.py', 'scripts/ipsw_range.py', 'scripts/parse_dtb.py',
               'scripts/sparse2raw.py', 'scripts/fat_extract.py', 'docs/hardware-baseline.md'],
        inputs=['fastboot getvar all, adb shell getprop/meminfo/by-name, stock boot.img/dtb.img/dtbo.img/'
                'gpt_main0.bin/vendor.img, official 21H461 IPSW.'],
        configuration=['Host-side Python tools for ZIP64 HTTP Range IPSW extraction, FDT/DTBO parsing, '
                       'Android sparse conversion, FAT16 listing and Mach-O ABI auditing.'],
        procedure=['python3 scripts/abi_audit.py --check-j716f ../porting-ref',
                   'python3 scripts/parse_dtb.py firmware-stock/dtbo.img'],
        findings=['All 5 j716f kernelcache ABI audits fail on this IPSW kernelcache; the PAC-swapped '
                  'pointer form was decoded and three exact 207-slot vtable candidates were located, '
                  'but ABI headers must be generated against the target kernelcache at build time.',
                  'The IPSW itself matches the official profile SHA-256 c84ad24b... exactly.'],
        completion=['Early XNU logs and panic diagnostics available on hardware.'],
        limits=['No hardware boot log yet; runtime FDT capture waits for UEFI bring-up.'],
        next_action=['Add Tb371fcEarlyHandoffLib log capture verification at first UEFI boot.'],
        evidence=[dict(kind='source', reference='scripts/abi_audit.py', result='Kernelcache decompression and Mach-O/ABI audit tool')],
    ),
]


def q(s):
    return '"' + s.replace('\\', '\\\\').replace('"', '\\"').replace('\n', '\\n') + '"'


def arr(items, indent='  '):
    return '[\n' + ''.join(f'{indent}{q(x)},\n' for x in items) + indent[:-2] + ']'


def main():
    lines = ['schema_version = 1', '', '[device]']
    for k, v in DEVICE.items():
        lines.append(f'{k} = {q(v)}')
    for a in AREAS:
        lines += ['', '[[area]]', f'id = {q(a["id"])}', f'status = {q(a["status"])}',
                  f'components = {arr(a["components"])}', f'paths = {arr(a["paths"])}']
        for key in ('inputs', 'configuration', 'procedure', 'findings', 'completion', 'limits', 'next_action'):
            lines.append(f'{key} = {arr(a[key])}')
        lines.append('evidence = [')
        for e in a['evidence']:
            lines.append('  { ' + ', '.join(f'{k} = {q(v)}' for k, v in e.items()) + ' },')
        lines.append(']')
    out = ROOT / 'porting.toml'
    out.write_text('\n'.join(lines) + '\n', encoding='utf-8')
    d = tomllib.loads(out.read_text(encoding='utf-8'))
    print(f'wrote {out}: {len(d["area"])} areas, {out.stat().st_size} bytes')


if __name__ == '__main__':
    main()
