"""Lab step 5: measure batch throughput on your hardware and correct replenish.py's compute budget.

    python measure_throughput.py                          # the offline stand-in, on this CPU
    python measure_throughput.py --tsfm chronos           # the pinned Chronos-2, on a GPU if you have one
    python measure_throughput.py --tsfm chronos --price-per-hour 0.35 --update

Times the nightly batch (all 2,000 series, 14 days) three times and reports
series per second. replenish.py assumes 250 series per accelerator-second at
$2.50 an hour; the script prints the budget with your measurement instead, and
--update writes the measured values into replenish.py (git checkout restores it).
Measure the model you will run: the stand-in's speed says nothing about Chronos-2's.
"""
import argparse
import os
import platform
import re
import time
from pathlib import Path

from greenleaf.data import load
from greenleaf.tsfm import foundation_model

LAB = Path(__file__).resolve().parent
SERIES = 80 * 6_000          # replenish.py's nightly series count


def hardware(backend):
    if backend == "chronos":
        import torch
        if torch.cuda.is_available():
            return torch.cuda.get_device_name(0)
    return f"{platform.processor() or platform.machine()} CPU, {os.cpu_count()} cores"


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--tsfm", choices=["standin", "chronos"], default="standin")
    parser.add_argument("--price-per-hour", type=float, default=2.50, help="what your hardware costs per hour")
    parser.add_argument("--update", action="store_true", help="write the measured values into replenish.py")
    args = parser.parse_args(argv)
    d = load()
    m = foundation_model(args.tsfm)
    T, n = d["history_days"], len(d["series"])
    m.predict(d["sales"][:64], d["discount"][:64], d["display"][:64], d["holiday"], T, 14)     # warm up
    times = []
    for _ in range(3):
        t0 = time.perf_counter()
        m.predict(d["sales"], d["discount"], d["display"], d["holiday"], T, 14)
        times.append(time.perf_counter() - t0)
    rate = n / min(times)
    hw = hardware(args.tsfm)
    hours = SERIES / rate / 3600
    print(f"{m.version} on {hw}")
    print(f"batch of {n:,} series x 14 days: best of 3 = {min(times):.2f} s -> {rate:,.0f} series per second")
    print(f"replenish.py assumed 250 series/s at $2.50/hour: "
          f"{SERIES / 250 / 3600:.2f} hours, ${SERIES / 250 / 3600 * 2.50:.2f} a night")
    print(f"measured: {SERIES:,} series in {hours:.2f} hours, ${hours * args.price_per_hour:.2f} a night "
          f"at ${args.price_per_hour:.2f}/hour; {'fits' if hours < 1 else 'does NOT fit'} the one-hour batch window")
    if args.update:
        path = LAB / "replenish.py"
        s = path.read_text()
        s = re.sub(r"^TSFM_SERIES_PER_GPU_SEC = .*$",
                   f"TSFM_SERIES_PER_GPU_SEC = {rate:,.0f}".replace(",", "_") + f"             # measured: {m.version.split(' ')[0]} on {hw}",
                   s, flags=re.M)
        s = re.sub(r"^GPU_HOUR = .*$", f"GPU_HOUR = {args.price_per_hour:.2f}" + "                             # $ per hour of that hardware",
                   s, flags=re.M)
        path.write_text(s)
        print("updated replenish.py; run `python replenish.py` for the corrected budget")


if __name__ == "__main__":
    main()
