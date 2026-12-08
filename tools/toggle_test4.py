import hid
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))


def path_of(vid, pid):
    for d in hid.enumerate(vid, pid):
        if (d.get('usage_page') or 0) == 0xFFB5 and (d.get('usage') or 0) == 1:
            return d['path']
    return None


def sample(path, pushes):
    h = hid.device()
    h.open_path(path)
    h.write(bytes([0xB5, 0x05, 0, 0, 0, 0, 0, 0, 0]))
    ch = {}
    end = time.time() + 1.0
    while time.time() < end:
        r = h.read(64, timeout_ms=50)
        if r and len(r) >= 8 and r[0] == 0xB5:
            if r[1] == 0x05 and r[3] == 0x04:
                ch[r[2]] = bytes(r[4:8])
            elif r[1] == 0x67:
                pushes.append(bytes(r))
    h.close()
    page = bytearray(256)
    for a, v in ch.items():
        page[a:a + 4] = v
    return bytes(page)


def main():
    mode = sys.argv[1]          # 'base' | 'cmp'
    ref_path = sys.argv[2] if len(sys.argv) > 2 else None
    AT = path_of(0x09DA, 0x0025)
    EA = path_of(0x1EA7, 0x0064)
    pushes = []
    n = 4 if mode == 'base' else 5
    snaps = [sample(AT, pushes) for _ in range(n)]
    last = snaps[-1]

    if mode == 'base':
        with open(os.path.join(HERE, 'base.bin'), 'wb') as f:
            f.write(last)
        esnaps = [sample(EA, pushes) for _ in range(3)]
        with open(os.path.join(HERE, 'ebase.bin'), 'wb') as f:
            f.write(esnaps[-1])
        print('baselines saved. A chunk94: %s   E chunk94: %s' % (
            last[0x94:0x98].hex(' '), esnaps[-1][0x94:0x98].hex(' ')))
    else:
        with open(ref_path, 'rb') as f:
            ref = f.read()
        changed = [i for i in range(256) if any(x[i] != ref[i] for x in snaps)]
        print('offsets differing from reference at any sample: %d' % len(changed))
        interesting = []
        for i in changed:
            series = [x[i] for x in snaps]
            if len(set(series)) <= 4 and series[-1] != ref[i]:
                interesting.append((i, ref[i], series))
        for i, rv, series in interesting[:40]:
            print('  0x%02X: ref=%02X  series: %s' % (i, rv, ' '.join('%02X' % v for v in series)))
        if not interesting:
            print('  (only always-churning counters differed)')
        # full diff of the last snapshot for reference
        d = ['%02X:%02X->%02X' % (i, ref[i], last[i]) for i in range(256) if ref[i] != last[i]]
        print('last-snapshot diff: %s' % (d if len(d) < 40 else '%d bytes changed' % len(d)))

    e = sample(EA, pushes)
    print('E dongle chunk94: %s' % e[0x94:0x98].hex(' '))
    ebase_p = os.path.join(HERE, 'ebase.bin')
    if mode == 'cmp' and os.path.exists(ebase_p):
        with open(ebase_p, 'rb') as f:
            eref = f.read()
        ed = ['%02X:%02X->%02X' % (i, eref[i], e[i])
              for i in range(256) if eref[i] != e[i]
              and not (0xE0 <= i <= 0xFF)]  # skip rolling log region
        print('E page diff (log region excluded): %s' % (ed if ed else '(none)'))
    for f in pushes:
        print('  push frame: ' + f.hex(' '))


if __name__ == '__main__':
    main()
