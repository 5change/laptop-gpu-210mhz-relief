import csv
import io
import unittest
from dataclasses import replace
from pathlib import Path
from watch210.core import Monitor, Sample, parse
from watch210.review import review
from watch210.session import Session
from tools.plot import draw

ROOT = Path(__file__).resolve().parents[1]
BAD = Sample(50, 99, 499, 210, True, False, False, False)
IDLE = Sample(44, 1, 4, 210, False, False, False, False)
OK = Sample(61, 55, 57, 2685, False, False, False, False)


class WatchTests(unittest.TestCase):
    def states(self, seq):
        mon = Monitor()
        return [mon.feed(i * 1.5, sample) for i, sample in enumerate(seq)]

    def test_idle_is_not_an_alarm(self):
        self.assertEqual(self.states([IDLE] * 5), ["normal"] * 5)
        self.assertEqual(self.states([replace(BAD, cap=False)] * 2), ["normal"] * 2)

    def test_focus_and_clock_recovery(self):
        s = Session()
        self.assertEqual(s.update(0, BAD, "game")[0], "check")
        self.assertEqual(s.update(2, BAD, "away")[:2], ("waiting", "out"))
        for t in [4, 6]:
            self.assertEqual(s.update(t, OK, "game")[0], "checking")
        self.assertEqual(s.update(8, OK, "game")[0], "recovered")
        self.assertEqual(s.count, 1)

    def test_idle_not_recovered(self):
        self.assertEqual(self.states([BAD, BAD] + [IDLE] * 3)[-1], "idle")
        self.assertNotIn("recovered", self.states([BAD, BAD] + [replace(OK, watts=160)] * 4))

    def test_broken_series(self):
        mon = Monitor()
        mon.feed(0, BAD)
        self.assertEqual(mon.feed(4, BAD), "check")
        self.assertEqual(self.states([BAD, None, BAD]), ["check", "lost", "check"])

    def test_protection_wins(self):
        for flag in ["hw_heat", "sw_heat", "brake"]:
            self.assertEqual(self.states([BAD, replace(BAD, **{flag: True})])[-1], "protect")

    def test_driver(self):
        line = "NVIDIA GeForce RTX 4060 Laptop GPU, 45, 3, 4.1, 210, Not Active, Not Active, Not Active, Not Active"
        self.assertFalse(parse(line).cap)
        for broken in ("N/A", "nan", "-1"):
            with self.assertRaises(ValueError):
                parse(line.replace("4.1", broken))
        with self.assertRaises(ValueError):
            parse(line.replace("Not Active", "Unknown"))

    def test_replay(self):
        with (ROOT / "examples/demo.csv").open(encoding="utf-8") as f:
            s, e = review(f)
        self.assertEqual((s["valid"], s["alerts"], s["recovered"]), (10, 1, 1))
        self.assertEqual([t for t, _ in e], [6, 18])

    def test_legacy_no_cap_field(self):
        data = "local_time,temp_c,gpu_percent,power_w,graphics_mhz\n2020-01-01T00:00:00,50,99,500,210\n"
        stats, _ = review(io.StringIO(data))
        self.assertEqual(stats["low"], 1)
        self.assertIsNone(stats["alerts"])

    def test_bad_rows(self):
        with self.assertRaises(ValueError):
            review(io.StringIO("cpu,temp\n1,2"))
        lines = (ROOT / "examples/demo.csv").read_text(encoding="utf-8").splitlines()
        stats, _ = review(io.StringIO("\n".join(lines[:4] + ["bad"] + lines[4:])))
        self.assertEqual((stats["lost"], stats["alerts"]), (1, 0))

    def test_published_figure(self):
        with (ROOT / "examples/incident.csv").open(encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(len(rows), 33)
        self.assertEqual(sum(float(r["clock_mhz"]) == 210 for r in rows), 19)
        self.assertEqual(draw(rows), (ROOT / "docs/incident.svg").read_text(encoding="utf-8"))
