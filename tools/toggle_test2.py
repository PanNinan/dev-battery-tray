import hid
import time
import winsound


def path_of(vid, pid):
    for d in hid.enumerate(vid, pid):
        if (d.get('usage_page') or 0) == 0xFFB5 and (d.get('usage') or 0) == 1:
            return d['path']
    return None


def snap(path):
    h = hid.device()
    h.open_path(path)
    h.write(bytes([0xB5, 0x05, 0, 0, 0, 0, 0, 0, 0]))
    ch = {}
    end = time.time() + 1.2
    while time.time() < end:
        r = h.read(64, timeout_ms=80)
        if r and len(r) >= 8 and r[0] == 0xB5 and r[1] == 0x05 and r[3] == 0x04:
            ch[r[2]] = bytes(r[4:8])
    h.close()
    page = bytearray(256)
    for a, v in ch.items():
        page[a:a + 4] = v
    return bytes(page)


def listen(paths, secs):
    hs = []
    for p in paths:
        h = hid.device()
        h.open_path(p)
        hs.append(h)
    frames = []
    t0 = time.time()
    end = time.time() + secs
    while time.time() < end:
        for h in hs:
            r = h.read(64, timeout_ms=60)
            if r:
                frames.append((time.time() - t0, bytes(r)))
    for h in hs:
        h.close()
    return frames


AT = path_of(0x09DA, 0x0025)
EA = path_of(0x1EA7, 0x0064)

A0 = snap(AT)
E0 = snap(EA)
print('baseline  A chunk94: %s   E chunk94: %s' % (A0[0x94:0x98].hex(' '), E0[0x94:0x98].hex(' ')))

winsound.Beep(1200, 150)
winsound.Beep(1200, 150)
print('>>> TWO BEEPS: TURN COMBO MOUSE OFF NOW')
time.sleep(2)
fr1 = listen([AT, EA], 10)
A1 = snap(AT)
E1 = snap(EA)
print('after-off A chunk94: %s   E chunk94: %s' % (A1[0x94:0x98].hex(' '), E1[0x94:0x98].hex(' ')))

winsound.Beep(800, 700)
print('>>> LONG BEEP: TURN COMBO MOUSE ON NOW')
time.sleep(2)
fr2 = listen([AT, EA], 14)
A2 = snap(AT)
E2 = snap(EA)
print('after-on  A chunk94: %s   E chunk94: %s' % (A2[0x94:0x98].hex(' '), E2[0x94:0x98].hex(' ')))


def diff(x, y):
    return ['%02X:%02X->%02X' % (i, x[i], y[i]) for i in range(256) if x[i] != y[i]]


print('A on->off : %s' % diff(A0, A1))
print('A off->on : %s' % diff(A1, A2))
print('E on->off : %s' % diff(E0, E1))
print('E off->on : %s' % diff(E1, E2))
for dt, f in fr1 + fr2:
    print('  frame +%.1fs: %s' % (dt, f.hex(' ')))
