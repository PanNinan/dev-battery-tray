"""DevBatteryTray - show wireless keyboard/mouse battery in the system tray.

Reads battery percentage from 2.4G dongle status pages (Telink/OnMicro
"FFB5" vendor collection, report B5, chunk 0x94 = [id3, state, pct, extra]).
Protocol reference: krisgfx9/Wireless-Device-Battery-Monitor (raigor driver).
"""
import os
import subprocess
import sys
import threading
import time

import hid
import pystray
from pystray import Menu, MenuItem as Item
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
LOG_PATH = os.path.join(HERE, 'battery_tray.log')
UNKNOWN_LOG = os.path.join(HERE, 'unknown_devices.log')

POLL_SECONDS = 30
READ_WINDOW = 1.2          # seconds to collect frames after the query
QUERY = bytes([0xB5, 0x05, 0, 0, 0, 0, 0, 0, 0])

# dongles: A = A4Tech combo receiver (keyboard), E = 1EA7 receiver (mouse)
TARGETS = [
    {'vid': 0x09DA, 'pid': 0x0025, 'name': '键盘', 'id': bytes([0x22, 0x20, 0x45, 0x58])},
    {'vid': 0x1EA7, 'pid': 0x0064, 'name': '鼠标', 'id': bytes([0x28, 0x94, 0x02, 0x00])},
]

state = {}           # (vid,pid) -> {'name','pct','ts','present'}
dyn_devices = {}     # id4 bytes -> {'name','pct','ts','dongle'}
lock = threading.Lock()
_icon = None


def log(msg):
    try:
        with open(LOG_PATH, 'a', encoding='utf-8') as f:
            f.write('%s %s\n' % (time.strftime('%Y-%m-%d %H:%M:%S'), msg))
    except OSError:
        pass


def vendor_path(vid, pid):
    for d in hid.enumerate(vid, pid):
        if (d.get('usage_page') or 0) == 0xFFB5 and (d.get('usage') or 0) == 1:
            return d
    return None


def handle_push(key, frame):
    """B5 67 push frame: [B5 67 id0..id3 state level]. Discover unknown devices."""
    if len(frame) < 8:
        return
    dev_id = frame[2:6]
    level = frame[7]
    known = {t['id'] for t in TARGETS}
    if dev_id in known or level > 100:
        return
    with lock:
        ent = dyn_devices.get(dev_id)
        if ent is None:
            with open(UNKNOWN_LOG, 'a', encoding='utf-8') as f:
                f.write('%s dongle=%04X:%04X id=%s state=0x%02X level=%d\n' % (
                    time.strftime('%Y-%m-%d %H:%M:%S'), key[0], key[1],
                    dev_id.hex(' '), frame[6], level))
            ent = dyn_devices[dev_id] = {
                'name': '设备(%s)' % dev_id.hex(''), 'pct': None, 'ts': 0, 'dongle': key}
        if level <= 100:
            ent['pct'] = level
            ent['ts'] = time.time()


def poll_dongle(vid, pid):
    """Query one dongle status page.

    Returns (pct or None, frames_seen, dongle_present).
    """
    dev = vendor_path(vid, pid)
    if dev is None:
        return None, 0, False
    self_id = None
    for t in TARGETS:
        if (t['vid'], t['pid']) == (vid, pid):
            self_id = t['id']
            break
    h = hid.device()
    h.open_path(dev['path'])
    pct = None
    frames = 0
    try:
        n = h.write(QUERY)
        if n <= 0:
            return None, 0, True
        end = time.time() + READ_WINDOW
        while time.time() < end:
            r = h.read(64, timeout_ms=80)
            if not r:
                continue
            frames += 1
            if len(r) >= 8 and r[0] == 0xB5:
                if r[1] == 0x05 and r[2] == 0x94 and r[3] == 0x04 and r[6] <= 100:
                    pct = r[6]
                elif r[1] == 0x67:
                    frame = bytes(r)
                    handle_push((vid, pid), frame)
                    # a heartbeat from this dongle's own device carries a fresh
                    # level (e.g. pushed right after re-link); prefer it over
                    # the firmware-cached page value
                    if frame[7] <= 100 and frame[2:6] == self_id:
                        pct = frame[7]
    finally:
        try:
            h.close()
        except Exception:
            pass
    return pct, frames, True


def poll_once():
    for t in TARGETS:
        key = (t['vid'], t['pid'])
        pct, frames, present = None, 0, False
        try:
            pct, frames, present = poll_dongle(*key)
        except Exception as e:
            log('poll %04X:%04X error: %r' % (key[0], key[1], e))
        with lock:
            ent = state.setdefault(key, {'name': t['name'], 'pct': None, 'ts': 0, 'present': False})
            ent['present'] = present
            if pct is not None:
                ent['pct'] = pct
                ent['ts'] = time.time()
            elif not present:
                # receiver unplugged: the cached value is meaningless, clear it
                ent['pct'] = None
            # dongle present but no valid pct this cycle (transient glitch):
            # keep the last known value


def poll_loop():
    while True:
        try:
            poll_once()
        except Exception as e:
            log('poll loop error: %r' % e)
        update_ui()
        time.sleep(POLL_SECONDS)


# ---------------- UI ----------------

def _font(size):
    for name in ('segoeui.ttf', 'segoeuib.ttf', 'arial.ttf'):
        try:
            return ImageFont.truetype('C:/Windows/Fonts/' + name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def make_icon(pct):
    img = Image.new('RGBA', (64, 64), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    if pct is None:
        text, color = '?', (170, 170, 170, 255)
    else:
        text = str(pct)
        color = ((80, 200, 120, 255) if pct > 40 else
                 (255, 176, 0, 255) if pct >= 20 else (255, 70, 70, 255))
    size = 42 if len(text) <= 2 else 32
    font = _font(size)
    bbox = d.textbbox((0, 0), text, font=font)
    w, hgt = bbox[2] - bbox[0], bbox[3] - bbox[1]
    d.text(((64 - w) / 2 - bbox[0], (64 - hgt) / 2 - bbox[1]), text, font=font, fill=color)
    return img


def fmt_state():
    parts = []
    with lock:
        for t in TARGETS:
            ent = state.get((t['vid'], t['pid']), {})
            pct = ent.get('pct')
            parts.append('%s %s' % (t['name'], ('%d%%' % pct) if pct is not None else '—'))
        for dev_id, ent in dyn_devices.items():
            pct = ent.get('pct')
            parts.append('%s %s' % (ent['name'], ('%d%%' % pct) if pct is not None else '—'))
    return ' | '.join(parts)


def lowest_pct():
    vals = []
    with lock:
        for t in TARGETS:
            v = state.get((t['vid'], t['pid']), {}).get('pct')
            if v is not None:
                vals.append(v)
        for ent in dyn_devices.values():
            if ent.get('pct') is not None:
                vals.append(ent['pct'])
    return min(vals) if vals else None


def update_ui():
    if _icon is None:
        return
    try:
        _icon.icon = make_icon(lowest_pct())
        _icon.title = '外设电量: ' + fmt_state()
        _icon.update_menu()
    except Exception as e:
        log('update_ui error: %r' % e)


def refresh_action(icon, item):
    threading.Thread(target=poll_once, daemon=True).start()


def autostart_path():
    return os.path.join(os.environ.get('APPDATA', ''),
                        r'Microsoft\Windows\Start Menu\Programs\Startup',
                        'DevBatteryTray.lnk')


def toggle_autostart(icon, item):
    p = autostart_path()
    try:
        if os.path.exists(p):
            os.remove(p)
            log('autostart removed')
        else:
            exe = sys.executable.replace('python.exe', 'pythonw.exe')
            script = os.path.join(HERE, 'battery_tray.pyw')
            ps = ("$s=(New-Object -ComObject WScript.Shell).CreateShortcut('%s');"
                  "$s.TargetPath='%s';$s.Arguments='%s';$s.WorkingDirectory='%s';$s.Save()"
                  % (p, exe, script, HERE))
            subprocess.run(['powershell', '-NoProfile', '-Command', ps], check=False)
            log('autostart created -> %s' % p)
    except OSError as e:
        log('autostart toggle error: %r' % e)


def exit_action(icon, item):
    icon.stop()


def build_menu():
    return Menu(
        Item(lambda item: fmt_state(), None, enabled=False),
        Menu.SEPARATOR,
        Item('立即刷新', refresh_action),
        Item('开机自启', toggle_autostart,
             checked=lambda item: os.path.exists(autostart_path()), radio=False),
        Menu.SEPARATOR,
        Item('退出', exit_action),
    )


def main():
    global _icon
    log('starting (pid %d)' % os.getpid())
    _icon = pystray.Icon('DevBatteryTray', make_icon(None), '外设电量', menu=build_menu())
    threading.Thread(target=poll_loop, daemon=True).start()
    _icon.run()


if __name__ == '__main__':
    main()
