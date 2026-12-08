"""Watch the 1EA7 dongle status page for ~2 minutes: chunk94 (cached battery),
link-state flags and any pushed heartbeat frames. Run BEFORE power-cycling the
mouse so the re-link push is captured live."""
import hid
import time

VID, PID = 0x1EA7, 0x0064
DURATION = 120


def path_of():
    for d in hid.enumerate(VID, PID):
        if (d.get('usage_page') or 0) == 0xFFB5 and (d.get('usage') or 0) == 1:
            return d['path']
    return None


def snap(h):
    h.write(bytes([0xB5, 0x05, 0, 0, 0, 0, 0, 0, 0]))
    chunks = {}
    pushes = []
    end = time.time() + 1.0
    while time.time() < end:
        r = h.read(64, timeout_ms=50)
        if r and len(r) >= 8 and r[0] == 0xB5:
            if r[1] == 0x05 and r[3] == 0x04:
                chunks[r[2]] = bytes(r[4:8])
            elif r[1] == 0x67:
                pushes.append(bytes(r))
    page = bytearray(256)
    for a, v in chunks.items():
        page[a:a + 4] = v
    return bytes(page), pushes


path = path_of()
if not path:
    print('dongle 1EA7:0064 not found')
    raise SystemExit(1)

h = hid.device()
h.open_path(path)
t0 = time.time()
while time.time() - t0 < DURATION:
    page, pushes = snap(h)
    print('t+%03.0fs chunk94=[%s] flags=%s block51=[%s] pushes=%d' % (
        time.time() - t0,
        page[0x94:0x98].hex(' '),
        ' '.join('%02X' % page[i] for i in (0x23, 0x3F, 0x41, 0x66, 0x79)),
        page[0x51:0x5C].hex(' '), len(pushes)))
    for f in pushes:
        print('   PUSH ' + f.hex(' '))
    time.sleep(4)
h.close()
print('done')
