import hid
import time


def read_page(vid, pid):
    dev = None
    for d in hid.enumerate(vid, pid):
        if (d.get('usage_page') or 0) == 0xFFB5 and (d.get('usage') or 0) == 1:
            dev = d
            break
    if not dev:
        return None, {}
    h = hid.device()
    h.open_path(dev['path'])
    h.write(bytes([0xB5, 0x05, 0, 0, 0, 0, 0, 0, 0]))
    chunks = {}
    end = time.time() + 1.2
    while time.time() < end:
        r = h.read(64, timeout_ms=80)
        if r and len(r) >= 8 and r[0] == 0xB5 and r[1] == 0x05 and r[3] == 0x04:
            chunks[r[2]] = bytes(r[4:8])
    h.close()
    page = bytearray(256)
    for a, v in chunks.items():
        page[a:a + 4] = v
    return bytes(page), chunks


def diffs(snaps):
    out = []
    for a, b in zip(snaps, snaps[1:]):
        out.append([i for i in range(256) if a[i] != b[i]])
    return out


for vid, pid, label in [(0x09DA, 0x0025, 'A4tech'), (0x1EA7, 0x0064, '1EA7')]:
    snaps = []
    chunks_last = {}
    for _ in range(3):
        p, c = read_page(vid, pid)
        snaps.append(p)
        chunks_last = c
        time.sleep(3)
    ds = diffs(snaps)
    print('%s: page diffs between 3 snapshots (4s apart):' % label)
    print('   snap0->1 changed offsets: %s' % (ds[0] if ds else 'n/a'))
    print('   snap1->2 changed offsets: %s' % (ds[1] if len(ds) > 1 else 'n/a'))
    ch = chunks_last.get(0x94)
    print('   chunk94 now: %s' % (ch.hex(' ') if ch else 'n/a'))
