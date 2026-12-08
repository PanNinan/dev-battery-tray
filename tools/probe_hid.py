import hid

SIZE_MAP = {0: 0, 1: 1, 2: 2, 3: 4}

def parse_descriptor(desc):
    """Minimal HID report descriptor parser: collect usage pages and
    flag battery-related usages (Battery System page 0x85, and Generic
    Desktop usage 0x20 'Battery Strength')."""
    pages = set()
    battery_hits = []
    cur_page = None
    i = 0
    n = len(desc)
    while i < n:
        b = desc[i]
        if b == 0xFE or b == 0x0F:  # long item, bail out
            break
        item = b & 0xFC
        size = SIZE_MAP[b & 0x03]
        val = desc[i + 1:i + 1 + size]
        if item == 0x04:  # Usage Page (global item)
            if size >= 1:
                cur_page = val[0]
                pages.add(cur_page)
        elif item == 0x08:  # Usage (local item)
            if cur_page == 0x01 and size >= 1 and val[0] == 0x20:
                battery_hits.append("GenericDesktop usage 0x20 (Battery Strength)")
        i += 1 + size
    return pages, battery_hits

def main():
    for d in hid.enumerate():
        vid, pid = d['vendor_id'], d['product_id']
        print("vid=0x%04X pid=0x%04X iface=%s bus=%s" % (
            vid, pid, d.get('interface_number'), d.get('bus_type')))
        print("  manufacturer=%r product=%r serial=%r" % (
            d.get('manufacturer_string'), d.get('product_string'),
            d.get('serial_number')))
        print("  top_usage_page=0x%04X top_usage=0x%04X" % (
            d.get('usage_page') or 0, d.get('usage') or 0))
        if d.get('usage_page') == 0x85:
            print("  *** BATTERY SYSTEM PAGE (0x85) collection present ***")
        rd = d.get('report_descriptor')
        if rd:
            desc = bytes(rd)
            pages, hits = parse_descriptor(desc)
            print("  descriptor(%d B) usage pages: %s" % (
                len(desc), ", ".join("0x%02X" % p for p in sorted(pages))))
            if 0x85 in pages:
                print("  *** BATTERY SYSTEM PAGE (0x85) in descriptor ***")
            for h in hits:
                print("  *** %s in descriptor ***" % h)
            if 0xFF00 in pages or any(p and p >= 0xFF00 for p in pages):
                print("  vendor-defined usage page present")
        print()

if __name__ == '__main__':
    main()
