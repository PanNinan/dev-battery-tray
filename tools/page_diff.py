"""Dump or diff the 256-byte B5 status page of a dongle.

Usage:
  page_diff.py dump <vid:pid> <out.bin>
  page_diff.py diff <vid:pid> <ref.bin>

'diff' skips per-dongle quiet zones (rolling counters / event logs observed
during development) so only meaningful changes show.
"""
import sys
import time

import hid

QUIET = {
    0x09DA: [range(0x1C, 0x1F), range(0x3D, 0x40), range(0x57, 0x58), range(0xD2, 0xD3),
             range(0xE6, 0x100)],
    0x1EA7: [range(0x1B, 0x1D), range(0x27, 0x29), range(0x51, 0x5C), range(0xD7, 0xE8)],
}


def parse_vp(s):
    v, p = s.split(':')
    return int(v, 16), int(p, 16)


def path_of(vid, pid):
    for d in hid.enumerate(vid, pid):
        if (d.get('usage_page') or 0) == 0xFFB5 and (d.get('usage') or 0) == 1:
            return d['path']
    return None


def read_page(path):
    h = hid.device()
    h.open_path(path)
    h.write(bytes([0xB5, 0x05, 0, 0, 0, 0, 0, 0, 0]))
    chunks = {}
    pushes = []
    end = time.time() + 1.2
    while time.time() < end:
        r = h.read(64, timeout_ms=60)
        if r and len(r) >= 8 and r[0] == 0xB5:
            if r[1] == 0x05 and r[3] == 0x04:
                chunks[r[2]] = bytes(r[4:8])
            elif r[1] == 0x67:
                pushes.append(bytes(r))
    h.close()
    page = bytearray(256)
    for a, v in chunks.items():
        page[a:a + 4] = v
    return bytes(page), pushes


def main():
    mode, vp, arg = sys.argv[1], parse_vp(sys.argv[2]), sys.argv[3]
    vid, pid = vp
    path = path_of(vid, pid)
    if not path:
        print('dongle %04X:%04X not found' % vp)
        raise SystemExit(1)
    page, pushes = read_page(path)
    for f in pushes:
        print('PUSH ' + f.hex(' '))

    if mode == 'dump':
        with open(arg, 'wb') as fh:
            fh.write(page)
        print('dumped 256 bytes to %s; chunk94=%s' % (arg, page[0x94:0x98].hex(' ')))
    elif mode == 'diff':
        with open(arg, 'rb') as fh:
            ref = fh.read()
        quiet = []
        for rng in QUIET.get(vid, []):
            quiet.extend(rng)
        diffs = ['%02X:%02X->%02X' % (i, ref[i], page[i])
                 for i in range(256) if ref[i] != page[i] and i not in quiet]
        print('meaningful diffs vs %s: %s' % (arg, diffs if diffs else '(none)'))
        print('chunk94: ref=%s now=%s' % (ref[0x94:0x98].hex(' '), page[0x94:0x98].hex(' ')))


if __name__ == '__main__':
    main()
