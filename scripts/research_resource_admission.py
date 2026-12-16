"""Small host admission check for bounded synthetic/browser validation.

No Docker check: this command never runs the external Oscar workload.
"""
import json
from pathlib import Path
import shutil


def check() -> dict:
    values = {}
    for line in Path('/proc/meminfo').read_text().splitlines():
        key, _, raw = line.partition(':')
        if key in {'MemAvailable', 'SwapTotal', 'SwapFree'}:
            values[key] = int(raw.strip().split()[0])
    disk = shutil.disk_usage('/tmp').free // 1024
    swap_used = 0 if not values['SwapTotal'] else 100 * (values['SwapTotal'] - values['SwapFree']) // values['SwapTotal']
    result = {'mem_available_kib': values['MemAvailable'], 'swap_used_percent': swap_used,
              'disk_available_kib': disk, 'admitted': values['MemAvailable'] >= 4194304
              and swap_used < 70 and disk >= 15728640}
    return result


if __name__ == '__main__':
    measured = check()
    print(json.dumps(measured, sort_keys=True))
    raise SystemExit(0 if measured['admitted'] else 2)
