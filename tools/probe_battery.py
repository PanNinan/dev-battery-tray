import hid
import time

QUERY = bytes([0xB5, 0x05, 0, 0, 0, 0, 0, 0, 0])  # report id 0xB5 + 8-byte payload
TARGETS = [(0x09DA, 0x0025, 'A4tech-dongle'), (0x1EA7, 0x0064, '1EA7-dongle')]


def ffb5(vid, pid):
    for d in hid.enumerate(vid, pid):
        if (d.get('usage_page') or 0) == 0xFFB5 and (d.get('usage') or 0) == 1:
            return d
    return None


def query(vid, pid, label):
    t = ffb5(vid, pid)
    if not t:
        print('=== %s 0x%04X:0x%04X : no FFB5:0001 collection' % (label, vid, pid))
        return None
    h = hid.device()
    h.open_path(t['path'])
    chunks = {}
    heartbeat = None
    try:
        h.write(QUERY)
        end = time.time() + 1.5
        while time.time() < end:
            r = h.read(64, timeout_ms=100)
            if not r:
                continue
            if len(r) >= 8 and r[0] == 0xB5:
                if r[1] == 0x05 and r[3] == 0x04:
                    chunks[r[2]] = bytes(r[4:8])
                elif r[1] == 0x67:
                    heartbeat = bytes(r)
    finally:
        h.close()

    print('=== %s 0x%04X:0x%04X : %d/64 chunks' % (label, vid, pid, len(chunks)))
    if chunks:
        page = bytearray(256)
        for a, d4 in chunks.items():
            page[a:a + 4] = d4
        for row in range(16):
            print('   %02X: %s' % (row * 16, page[row * 16:(row + 1) * 16].hex(' ')))
    ch = chunks.get(0x94)
    if ch:
        print('   chunk94: id3=0x%02X state=0x%02X pct=%d extra=0x%02X' % (ch[0], ch[1], ch[2], ch[3]))
    if heartbeat:
        print('   heartbeat: %s -> state=0x%02X level=%d' % (heartbeat.hex(' '), heartbeat[6], heartbeat[7]))
    return {'chunks': chunks, 'heartbeat': heartbeat}


def motion_test(secs=10):
    cands = {}
    for d in hid.enumerate():
        if (d.get('usage_page') or 0) == 0x01 and (d.get('usage') or 0) == 0x02 \
                and d.get('vendor_id') in (0x09DA, 0x1EA7):
            cands[(d['vendor_id'], d['product_id'])] = d
    handles = []
    for key in sorted(cands):
        d = cands[key]
        h = hid.device()
        try:
            h.open_path(d['path'])
            handles.append((key, h))
        except Exception as e:
            print('open failed 0x%04X:0x%04X: %r' % (key[0], key[1], e))
    counts = {}
    print('>>> MOVE THE MOUSE NOW for %d seconds...' % secs)
    end = time.time() + secs
    while time.time() < end:
        for key, h in handles:
            if h.read(64, timeout_ms=20):
                counts[key] = counts.get(key, 0) + 1
    for key, h in handles:
        h.close()
    for key in sorted(counts):
        print('motion 0x%04X:0x%04X = %d reports' % (key[0], key[1], counts[key]))


if __name__ == '__main__':
    res = {}
    for vid, pid, label in TARGETS:
        res[(vid, pid)] = query(vid, pid, label)
    motion_test(10)
