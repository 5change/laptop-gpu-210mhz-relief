"""Aggregate a single session into non-identifying five-second bins.

Use only with the documented exports. Time alignment must be checked manually.
"""

import argparse
import csv
import gzip
from collections import defaultdict
from datetime import datetime, timedelta
from statistics import median


def aggregate(gpu_path, frame_path, offset, anchor, target):
    bins = defaultdict(list)
    counts = defaultdict(int)
    first = last = None
    with open(gpu_path, encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f, skipinitialspace=True):
            stamp = datetime.fromisoformat(row["local_time"]).replace(tzinfo=None)
            second = int((stamp - anchor).total_seconds() // 5) * 5
            if -30 <= second < 135:
                bins[second].append(
                    tuple(
                        float(row[k])
                        for k in ("graphics_mhz", "gpu_percent", "power_w", "temp_c")
                    )
                )
    reader = gzip.open if str(frame_path).endswith(".gz") else open
    with reader(frame_path, "rt", encoding="utf-8-sig", newline="") as f:
        rows = csv.reader(f)
        names = next(rows)
        col = names.index("TimeInDateTime")
        app = names.index("Application")
        # Only parse an absolute second once, ignoring subsecond fractions.
        # All window boundaries are on exact seconds.
        prev = None
        for row in rows:
            if not row or row[app].lower() != target.lower():
                continue
            raw = row[col].split(".")[0]
            if raw != prev:
                stamp = datetime.strptime(raw, "%Y-%m-%d %H:%M:%S") + timedelta(seconds=offset)
                second = int((stamp - anchor).total_seconds() // 5) * 5
                first = stamp if first is None else min(stamp, first)
                last = stamp if last is None else max(stamp, last)
                prev = raw
            if -30 <= second < 135:
                counts[second] += 1
    if (
        first is None
        or first > anchor - timedelta(seconds=30)
        or last < anchor + timedelta(seconds=135)
    ):
        raise ValueError(
            "Frame stream does not span window. Check clock offset and process name."
        )
    if not bins:
        raise ValueError("No GPU data in the chosen window")
    for sec in range(-30, 135, 5):
        points = bins[sec]
        values = [round(median(c), 2) for c in zip(*points)] if points else [""] * 4
        yield [sec, len(points), *values, counts[sec]]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("gpu")
    p.add_argument("frames")
    p.add_argument("output")
    p.add_argument("--anchor", required=True, help="GPU local time YYYY-MM-DDTHH:MM:SS")
    p.add_argument("--offset", required=True, type=int, help="seconds to add to PresentMon clock")
    p.add_argument("--app", default="VALORANT-Win64-Shipping.exe")
    args = p.parse_args()
    data = list(
        aggregate(
            args.gpu,
            args.frames,
            args.offset,
            datetime.strptime(args.anchor, "%Y-%m-%dT%H:%M:%S"),
            args.app,
        )
    )
    with open(args.output, "x", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            ["start_s", "samples", "clock_mhz", "util_pct", "reported_w", "temp_c", "presents"]
        )
        w.writerows(data)


if __name__ == "__main__":
    main()
