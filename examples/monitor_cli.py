#!/usr/bin/env python3
"""Live monitor: print every active call the scanner tunes to.

    python examples/monitor_cli.py 192.168.1.50

Prints system / department / talkgroup / TGID / frequency whenever the squelch
opens, de-duplicating repeats of the same call.
"""

import sys

from pysds200 import Scanner


def main() -> int:
    host = sys.argv[1] if len(sys.argv) > 1 else Scanner().host
    hz = float(sys.argv[2]) if len(sys.argv) > 2 else 5.0

    with Scanner(host) as s:
        print(f"connected to {s.model()} (fw {s.version()}) at {host}", flush=True)

        last = None

        def on_info(info):
            nonlocal last
            if not info.squelch_open:
                return
            key = (info.system, info.department, info.channel, info.tgid)
            if key == last:
                return
            last = key
            freq = f"{info.frequency_mhz:.4f} MHz" if info.frequency_mhz else "?"
            tg = f" [TGID {info.tgid}]" if info.tgid is not None else ""
            print(f"  {info.system or '?'} / {info.department or '?'} / "
                  f"{info.channel or '?'}{tg}  {freq}  "
                  f"{info.service_type or ''} {info.p25_status or ''}".rstrip(),
                  flush=True)

        s.on_info = on_info
        try:
            s.stream(hz=hz, background=False)
        except KeyboardInterrupt:
            print("\nbye", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
