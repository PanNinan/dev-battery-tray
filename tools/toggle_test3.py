import hid
import time
import winsound


def path_of(vid, pid):
    for d in hid.enumerate(vid, pid):
        if (d.get('usage_page') or 0) == 0xFFB5 and (d.get('usage') or 0) == 1:
            return d['path']
    return None


def sample(path, pushes):
    """Query the status page once; record chunk frames and any B5 67 push frames."""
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


def phase(path, pushes, n=5):
    return [sample(path, pushes) for _ in range(n)]


AT = path_of(0x09DA, 0x0025)
EA = path_of(0x1EA7, 0x0064)
pushes = []

print('PHASE 1/3 baseline (mouse ON), 5 samples...')
base = phase(AT, pushes)

winsound.Beep(600, 200)
winsound.Beep(600, 200)
print('>>> BEEP-BEEP: TURN COMBO MOUSE OFF NOW (5 samples, ~8s)')
off = phase(AT, pushes)

winsound.Beep(1000, 800)
print('>>> LOOOONG BEEP: TURN COMBO MOUSE ON NOW (5 samples, ~8s)')
on = phase(AT, pushes)

snaps = base + off + on
n = len(snaps)
cands = []
for offst in range(256):
    series = [s[offst] for s in snaps]
    if len(set(series)) == 1:
        continue
    b0 = series[0]
    # candidate: stable in baseline, changed by the end, few distinct values
    if series[-1] != b0 and len(set(series)) <= 4:
        cands.append((offst, series))

print('total snapshots: %d' % n)
print('stable->changed candidate offsets (%d):' % len(cands))
for offst, series in cands[:40]:
    print('   0x%02X: %s' % (offst, ' '.join('%02X' % v for v in series)))
print('chunk94 series: %s' % ' '.join('%02X' % s[0x94] for s in snaps))
print('B5 67 push frames captured: %d' % len(pushes))
for f in pushes:
    print('   ' + f.hex(' '))
