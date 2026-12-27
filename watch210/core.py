# SPDX-License-Identifier: GPL-3.0-only
"""Read-only RTX 4060 Laptop telemetry and state transitions. No GPU controls."""
import csv, math, os, subprocess
from pathlib import Path
from dataclasses import dataclass

FIELDS = (
    "name,temperature.gpu,utilization.gpu,power.draw,clocks.gr,"
    "clocks_event_reasons.sw_power_cap,clocks_event_reasons.sw_thermal_slowdown,"
    "clocks_event_reasons.hw_thermal_slowdown,clocks_event_reasons.hw_power_brake_slowdown"
)


@dataclass(frozen=True)
class Sample:
    temp: float
    util: float
    watts: float
    mhz: float
    cap: bool
    sw_heat: bool
    hw_heat: bool
    brake: bool


def parse(line):
    name, temp, util, power, f, *flags = next(csv.reader([line], skipinitialspace=True))
    if "NVIDIA" not in name or len(flags) != 4:
        raise ValueError("未识别本机独显")
    flags = [f.strip().lower() for f in flags]
    if any(x not in ("active", "not active") for x in flags):
        raise ValueError("驱动未提供完整限频原因")
    v = list(map(float, (temp, util, power, f)))
    if not all(math.isfinite(x) and x >= 0 for x in v) or v[1] > 100 or v[3] == 0:
        raise ValueError("读数无效")
    return Sample(*v, *(x == "active" for x in flags))


def query(index=0):
    exe = Path(os.environ["SystemRoot"]) / "System32" / "nvidia-smi.exe"
    res = subprocess.run(
        [str(exe), "-i", str(index), "--query-gpu=" + FIELDS, "--format=csv,noheader,nounits"],
        creationflags=subprocess.CREATE_NO_WINDOW,
        capture_output=True,
        timeout=4,
        check=True,
    )
    lines = [s for s in res.stdout.decode("utf8", "replace").splitlines() if s.strip()]
    if len(lines) != 1:
        raise ValueError("独显未就绪")
    return parse(lines[0])


# The elapsed-time checks are for notification only, not firmware control.
class Monitor:
    def __init__(self):
        self.alarm = False
        self.last = None
        self.reset_counts()

    def reset_counts(self):
        self.bad = self.good = self.quiet = 0

    def feed(self, t, s):
        if self.last is not None and not 0 < t - self.last <= 3.5:
            self.reset_counts()
        self.last = t
        if s is None:
            self.reset_counts()
            return "lost"
        if s.sw_heat or s.hw_heat or s.brake:
            self.reset_counts()
            return "protect"
        hit = 210 <= s.mhz <= 300 and s.util >= 90 and s.cap
        self.bad = self.bad + 1 if hit else 0
        if self.bad >= 2:
            self.alarm = True
        if not self.alarm:
            return "check" if hit else "normal"
        # Idle can legitimately be 210 MHz. Never label that as clock recovery.
        ready = s.mhz >= 1000 and 0 < s.watts <= 140 and (not s.cap or s.util >= 70)
        quiet = s.util < 40 and 0 < s.watts < 45 and not s.cap and s.mhz < 1000
        self.good = self.good + 1 if ready else 0
        self.quiet = self.quiet + 1 if quiet else 0
        if self.good >= 3:
            self.alarm = False
            self.reset_counts()
            return "recovered"
        if self.quiet >= 3:
            return "idle"
        if self.good:
            return "checking"
        return "alarm"
