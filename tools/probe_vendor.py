import hid
import time

SIZE_MAP = {0: 0, 1: 1, 2: 2, 3: 4}

def has_battery_collection(desc):
    i = 0
    n = len(desc)
    cur = 0
    while i < n:
        b = desc[i]
        if b == 0xFE or b == 0x0F:
            break
        item = b & 0xFC
        size = SIZE_MAP[b & 0x03]
        val = desc[i + 1:i + 1 + size]
        if item == 0x04 and size >= 1:
            cur = val[0]
        if cur == 0x85:
            return True
        i += 1 + size
    return False

def collect_candidates():
    out = []
    for d in hid.enumerate():
        if d.get('bus_type') not in (None, 1):
            continue
        up = d.get('usage_page') or 0
        rd = d.get('report_descriptor')
        vendor = up >= 0xFF00
        battery = up == 0x85 or (rd and has_battery_collection(bytes(rd)))
        if vendor or battery:
            out.append(d)
    return out

def dump_feature(dev):
    got_any = False
    for rid in range(0, 16):
        try:
            data = dev.get_feature_report(rid, 256)
        except Exception:
            continue
        if data:
            b = bytes(data)
            # report_id byte + at least one non-zero payload byte
            if len(b) > 1 and any(b[1:]):
                got_any = True
                print("  FEAT rid=0x%02X len=%d : %s" % (rid, len(b), b.hex(' ')))
    if not got_any:
        print("  (no readable feature reports)")

def dump_input(dev, secs):
    end = time.time() + secs
    seen = 0
    while time.time() < end:
        data = dev.read(256, timeout_ms=250)
        if data:
            seen += 1
            b = bytes(data)
            print("  IN   %-3d : %s" % (len(b), b.hex(' ')))
            if seen > 400:
                break
    if seen == 0:
        print("  (no input reports in %ds)" % secs)

def main():
    listen_secs = 20
    for d in collect_candidates():
        print("=== vid=0x%04X pid=0x%04X iface=%s usage_page=0x%04X usage=0x%04X" % (
            d['vendor_id'], d['product_id'], d.get('interface_number'),
            d.get('usage_page') or 0, d.get('usage') or 0))
        try:
            h = hid.device()
            h.open_path(d['path'])
        except Exception as e:
            print("  open failed: %r" % e)
            continue
        try:
            dump_feature(h)
            dump_input(h, listen_secs)
        except Exception as e:
            print("  probe error: %r" % e)
        finally:
            try:
                h.close()
            except Exception:
                pass
        print()

if __name__ == '__main__':
    main()
