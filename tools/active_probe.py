import hid
import time


def path_of(vid, pid):
    for d in hid.enumerate(vid, pid):
        if (d.get('usage_page') or 0) == 0xFFB5 and (d.get('usage') or 0) == 1:
            return d['path']
    return None


AT = path_of(0x09DA, 0x0025)
EA = path_of(0x1EA7, 0x0064)
hs = []
for name, p in (('A', AT), ('E', EA)):
    h = hid.device()
    h.open_path(p)
    hs.append((name, h))

t0 = time.time()
end = t0 + 25
frames = []
while time.time() < end:
    for name, h in hs:
        r = h.read(64, timeout_ms=25)
        if r:
            frames.append((time.time() - t0, name, bytes(r)))

for _, h in hs:
    h.close()

print('captured %d frames in 25s' % len(frames))
known_kb = bytes([0xB5, 0x67, 0x22, 0x20, 0x45, 0x58])
for dt, name, f in frames:
    tag = ''
    if f[:6] == known_kb:
        tag = '  <-- keyboard heartbeat (id 22204558)'
    elif f[0] == 0xB5 and f[1] == 0x67:
        tag = '  <-- *** UNKNOWN DEVICE HEARTBEAT: id=%s state=0x%02X level=%d ***' % (
            f[2:6].hex(' '), f[6], f[7])
    print('+%.2fs %s: %s%s' % (dt, name, f.hex(' '), tag))
