#!/usr/bin/env python3
"""Minimal FDT / Android DTBO inspector for stock Qualcomm firmware images."""
import struct
import sys
from pathlib import Path

FDT_MAGIC = 0xD00DFEED
DTBO_MAGIC = 0xD7B7AB1E


def split_fdt_images(data: bytes):
    """Yield individual FDT blobs from a concatenated dtb.img."""
    off = 0
    while off + 40 <= len(data):
        magic, totalsize = struct.unpack_from('>II', data, off)
        if magic != FDT_MAGIC or totalsize < 40 or off + totalsize > len(data):
            break
        yield off, data[off:off + totalsize]
        off += totalsize


def dtbo_entries(data: bytes):
    """Locate FDT blobs in an Android DTBO image (table header varies by tool)."""
    pos = 0
    idx = 0
    while True:
        off = data.find(b'\xd0\x0d\xfe\xed', pos)
        if off < 0 or off + 40 > len(data):
            break
        totalsize = struct.unpack_from('>I', data, off + 4)[0]
        if totalsize < 40 or off + totalsize > len(data):
            break
        yield idx, off, data[off:off + totalsize]
        pos = off + totalsize
        idx += 1


def parse_fdt(blob: bytes):
    """Return (model, compatible, props_dict) for an FDT blob."""
    (magic, totalsize, off_struct, off_strings, off_rsvmap, version,
     last_comp, boot_cpuid, size_strings, size_struct) = struct.unpack_from('>10I', blob, 0)
    strings = blob[off_strings:off_strings + size_strings]

    def getstr(off):
        end = strings.find(b'\0', off)
        return strings[off:end].decode('utf-8', 'replace')

    props = {}
    path = []
    pos = off_struct
    end_struct = off_struct + size_struct
    while pos < end_struct:
        token = struct.unpack_from('>I', blob, pos)[0]
        pos += 4
        if token == 1:  # BEGIN_NODE
            nul = blob.find(b'\0', pos)
            name = blob[pos:nul].decode('utf-8', 'replace')
            pos = (nul + 4) & ~3
            path.append(name)
        elif token == 2:  # END_NODE
            path.pop()
        elif token == 3:  # PROP
            length, nameoff = struct.unpack_from('>II', blob, pos)
            pos += 8
            val = blob[pos:pos + length]
            pos = (pos + length + 3) & ~3
            key = '/'.join(path)
            props.setdefault(key, {})[getstr(nameoff)] = val
        elif token == 4:  # NOP
            pass
        elif token == 9:  # END
            break
        else:
            break
    return props


def fmt(v: bytes) -> str:
    if len(v) == 0:
        return '""'
    if len(v) == 4 and all(c < 32 or c > 126 for c in v):
        return f'<0x{struct.unpack(">I", v)[0]:08x}>'
    if len(v) % 4 == 0 and len(v) <= 64 and all(b == 0 for b in v[:1]):
        words = struct.unpack('>' + 'I' * (len(v) // 4), v)
        return '<' + ' '.join(f'0x{w:x}' for w in words) + '>'
    try:
        s = v.decode('utf-8').rstrip('\0')
        if all(32 <= ord(c) < 127 or c in '\n\t' for c in s):
            return '"' + s + '"'
    except UnicodeDecodeError:
        pass
    return v.hex()[:120]


def show(props, tag):
    root = props.get('', {})
    model = root.get('model', b'').decode('utf-8', 'replace')
    compat = root.get('compatible', b'').rstrip(b'\0').decode('utf-8', 'replace').replace('\0', ', ')
    print(f'=== {tag}: model={model!r} compatible={compat!r} nodes={len(props)} ===')
    interesting = ('memory', 'reserved-memory', 'chosen', 'soc', 'panel', 'touch',
                   'goodix', 'novatek', 'pm8150', 'battery', 'charger', 'wlan',
                   'bluetooth', 'ufs', 'usb', 'display', 'mdss', 'firmware', 'boot_log',
                   'qcom,', 'unixnu,')
    for k, vals in sorted(props.items()):
        if k == '' or any(t in k.lower() for t in interesting):
            print(f'  {k}')
            for pn, pv in vals.items():
                if pn in ('reg', 'ranges', 'interrupts', 'interrupt-parent', 'clocks',
                          'clock-names', 'status', 'compatible', 'device_type', 'label',
                          'linux,phandle', 'phandle', 'no-map', 'unixnu,adt-name',
                          'qcom,mdss-dsi-panel-name', 'qcom,panel-supply-entries',
                          'qcom,display-id', 'goodix,irq-gpio', 'firmware-name'):
                    print(f'    {pn} = {fmt(pv)}')


if __name__ == '__main__':
    p = Path(sys.argv[1])
    data = p.read_bytes()
    if data[:4] == b'\xd0\x0d\xfe\xed':
        for i, (_, blob) in enumerate(split_fdt_images(data)):
            show(parse_fdt(blob), f'{p.name}#{i}')
            if len(sys.argv) > 2 and sys.argv[2] == '--all':
                props = parse_fdt(blob)
                for k, vals in sorted(props.items()):
                    print(f'  {k}: ' + ', '.join(f'{pn}={fmt(pv)}' for pn, pv in vals.items()))
    elif data[:4] == struct.pack('>I', DTBO_MAGIC):
        for idx, off, blob in dtbo_entries(data):
            show(parse_fdt(blob), f'{p.name} dtbo[{idx}]@{off}')
    else:
        print('unknown format')
