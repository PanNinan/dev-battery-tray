import hid
import time

TARGETS = [(0x09DA, 0x0025, 'A4tech'), (0x1EA7, 0x0064, '1EA7')]


def pick(vid, pid, want_vendor):
    for d in hid.enumerate(vid, pid):
        up = d.get('usage_page') or 0
        u = d.get('usage') or 0
        if want_vendor and up == 0xFFB5 and u == 1:
            return d
        if not want_vendor and up == 0x01 and u == 0x02:
            return d
    return None


def listen_vendor(vid, pid, label, secs):
    t = pick(vid, pid, True)
    if not t:
        print('%s: no vendor collection' % label)
        return
    h = hid.device()
    h.open_path(t['path'])
    frames = []
    end = time.time() + secs
    while time.time() < end:
        try:
            r = h.read(64, timeout_ms=200)
        except OSError:
            print('%s: read error' % label)
            break
        if r:
            frames.append((time.time(), bytes(r)))
    h.close()
    print('%s vendor: %d frames in %ds' % (label, len(frames), secs))
    for ts, f in frames[-12:]:
        print('   %s' % f.hex(' '))


def listen_mouse(vid, pid, label, secs):
    t = pick(vid, pid, False)
    if not t:
        print('%s: no mouse collection' % label)
        return
    h = hid.device()
    h.open_path(t['path'])
    count = 0
    err = None
    end = time.time() + secs
    while time.time() < end:
        try:
            if h.read(64, timeout_ms=200):
                count += 1
        except OSError as e:
            err = repr(e)
            break
    h.close()
    print('%s mouse-iface: %d reports %s' % (label, count, ('ERROR ' + err) if err else ''))


if __name__ == '__main__':
    print('>>> MOVE MOUSE + TYPE for the next ~36 seconds...')
    for vid, pid, label in TARGETS:
        listen_mouse(vid, pid, label, 9)
    for vid, pid, label in TARGETS:
        listen_vendor(vid, pid, label, 9)
