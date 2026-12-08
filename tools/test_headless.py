import importlib.util
import time

spec = importlib.util.spec_from_file_location(
    'battery_tray', r'C:\Users\admin\dev-battery-tray\battery_tray.pyw')
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

mod.poll_once()
time.sleep(0.2)
print('state:', mod.fmt_state())
print('lowest:', mod.lowest_pct())
with mod.lock:
    for k, v in mod.state.items():
        print('  %04X:%04X -> %s' % (k[0], k[1], v))
