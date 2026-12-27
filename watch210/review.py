"""Parse the public monitor CSV and historical GPU-only CSVs. No device access."""

import csv
import math
from datetime import datetime
from .core import Sample, Monitor


def flag(value):
    if value.strip().lower() in ("true", "active"):
        return True
    if value.strip().lower() in ("false", "not active"):
        return False
    raise ValueError("unknown flag")


def review(stream):
    rows = csv.DictReader(stream, skipinitialspace=True)
    names = set(rows.fieldnames or [])
    metrics = ["temp", "util", "watts", "mhz"]
    flags = ["cap", "sw_heat", "hw_heat", "brake"]
    if "graphics_mhz" in names:
        metrics = ["temp_c", "gpu_percent", "power_w", "graphics_mhz"]
        flags = [
            "sw_power_cap",
            "sw_thermal_slowdown",
            "hw_thermal_slowdown",
            "hw_power_brake_slowdown",
        ]
    if not set(metrics + ["local_time"]) <= names:
        raise ValueError("请使用助手日志或配套 gpu.csv。其他 CSV 格式不兼容。")
    full = set(flags) <= names
    stats = dict(
        valid=0,
        lost=0,
        busy=0,
        low=0,
        over140_low=0,
        capped_low=0,
        thermal=0,
        brake=0,
        alerts=0,
        recovered=0,
        gaps=0,
    )
    monitor = Monitor()
    last = None
    start = None
    events = []
    for row in rows:
        try:
            t = datetime.fromisoformat(row["local_time"]).timestamp()
            v = [float(row[k]) for k in metrics]
            if not all(math.isfinite(x) and x >= 0 for x in v) or v[1] > 100 or not v[3]:
                raise ValueError("invalid sample")
            bits = [flag(row[k]) for k in flags] if full else [False] * 4
        except (TypeError, ValueError, OverflowError, OSError, AttributeError):
            stats["lost"] += 1
            monitor.reset_counts()
            continue
        if start is None:
            start = t
        if last is not None and not 0 < t - last <= 3.5:
            stats["gaps"] += 1
        last = t
        s = Sample(*v, *bits)
        stats["valid"] += 1
        stats["busy"] += int(s.util >= 90)
        if s.util >= 90 and s.mhz <= 300:
            stats["low"] += 1
            stats["over140_low"] += int(s.watts > 140)
            stats["capped_low"] += int(s.cap)
        if full:
            stats["thermal"] += int(s.sw_heat or s.hw_heat)
            stats["brake"] += int(s.brake)
            was = monitor.alarm
            key = monitor.feed(t, s)
            if monitor.alarm and not was:
                stats["alerts"] += 1
                events.append((round(t - start, 1), "持续低频"))
            if key == "recovered":
                stats["recovered"] += 1
                events.append((round(t - start, 1), "频率回升"))
    if not stats["valid"]:
        raise ValueError("没有有效样本，请检查日志字段、驱动支持及采样状态。")
    if not full:
        for k in ("capped_low", "thermal", "brake", "alerts", "recovered"):
            stats[k] = None
    return stats, events


def summary(stream):
    stats, events = review(stream)
    labels = [
        "有效样本",
        "无效或中断行",
        "利用率 ≥90%",
        "其中 ≤300 MHz",
        "其中报告 >140 W",
        "其中软件功耗受限",
        "热限制样本",
        "供电保护样本",
        "持续低频告警次数",
        "频率回升次数",
        "有效点间隔异常次数",
    ]
    for name, value in zip(labels, stats.values()):
        print(f"{name}  {value if value is not None else '未记录'}")
    for t, label in events:
        print(f"{t:+9.1f} s   {label}")
    print("时间相对首个有效点。样本数不能当作故障次数。未告警不能排除其他原因。")
