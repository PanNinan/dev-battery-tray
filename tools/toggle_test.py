import hid
import time

VID, PID = 0x09DA, 0x0025


def dev_path():
    for d in hid.enumerate(VID, PID):
        if (d.get('usage_page') or 0) == 0xFFB5 and (d.get('usage') or 0) == 1:
            return d
    return None


def read_page(path):
    h = hid.device()
    h.open_path(path)
    h.write(bytes([0xB5, 0x05, 0, 0, 0, 0, 0, 0, 0]))
    chunks = {}
    hb = []
    end = time.time() + 1.2
    while time.time() < end:
        r = h.read(64, timeout_ms=80)
        if r and len(r) >= 8 and r[0] == 0xB5:
            if r[1] == 0x05 and r[3] == 0x04:
                chunks[r[2]] = bytes(r[4:8])
            elif r[1] == 0x67:
                hb.append(bytes(r))
    h.close()
    page = bytearray(256)
    for a, v in chunks.items():
        page[a:a + 4] = v
    return bytes(page), hb


def listen(path, secs, label):
    h = hid.device()
    h.open_path(path)
    frames = []
    end = time.time() + secs
    while time.time() < end:
        r = h.read(64, timeout_ms=100)
        if r:
            frames.append(bytes(r))
    h.close()
    print('%s: %d frames' % (label, len(frames)))
    for f in frames:
        print('   ' + f.hex(' '))
    return frames


t = dev_path()['path']

P_on, hb = read_page(t)
print('P_on  chunk94: %s   heartbeats: %s' % (P_on[0x94:0x98].hex(' '), [x.hex(' ') for x in hb]))

print('>>> TURN COMBO MOUSE OFF NOW')
time.sleep(3)
listen(t, 9, 'during-off')
P_off, hb = read_page(t)
print('P_off chunk94: %s' % P_off[0x94:0x98].hex(' '))

print('>>> TURN COMBO MOUSE ON NOW')
time.sleep(2)
listen(t, 14, 'during-on')
P_on2, hb = read_page(t)
print('P_on2 chunk94: %s   heartbeats: %s' % (P_on2[0x94:0x98].hex(' '), [x.hex(' ') for x in hb]))

d1 = ['%02X:%02X->%02X' % (i, P_on[i], P_off[i]) for i in range(256) if P_on[i] != P_off[i]]
d2 = ['%02X:%02X->%02X' % (i, P_off[i], P_on2[i]) for i in range(256) if P_off[i] != P_on2[i]]
print('ON -> OFF: %s' % d1)
print('OFF-> ON : %s' % d2)
