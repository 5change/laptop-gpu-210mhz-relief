import io
import sys
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

from tools.aggregate import aggregate
from tools.compare import count


class ToolsTests(unittest.TestCase):
    def test_bounds(self):
        self.assertEqual(count(0), 607174)
        self.assertEqual(count(4), 76843)
        self.assertEqual(count(5), 0)

    def test_align(self):
        gpu, pm = "gpu.csv", "frames.csv"
        fixtures = {
            gpu: (
                "local_time,graphics_mhz,gpu_percent,power_w,temp_c\n"
                "2020-01-01T12:00:01+08:00,210,99,506,54\n"
            ),
            pm: (
                "Application,TimeInDateTime\n"
                "test,2020-01-01 19:58:00.0000\n"
                "test,2020-01-01 20:00:04.9999\n"
                "other,2020-01-01 20:00:04.9999\n"
                "test,2020-01-01 20:00:05.0000\n"
                "test,2020-01-01 20:03:00.0000\n"
            ),
        }
        def read_fixture(path, *args, **kwargs):
            return io.StringIO(fixtures[path])

        with patch("tools.aggregate.open", read_fixture, create=True):
            anchor = datetime(2020, 1, 1, 12)
            rows = list(aggregate(gpu, pm, -28800, anchor, "test"))
            self.assertEqual(rows[6], [0, 1, 210, 99, 506, 54, 1])
            self.assertEqual(rows[7], [5, 0, "", "", "", "", 1])
            with self.assertRaises(ValueError):
                list(aggregate(gpu, pm, 0, anchor, "test"))


@unittest.skipUnless(sys.platform == "win32", "Windows desktop only")
class GuiTests(unittest.TestCase):
    def test_muted_window(self):
        from watch210 import gui
        from watch210.core import Sample

        root = gui.tk.Tk()
        root.withdraw()
        self.addCleanup(root.destroy)
        app = gui.App(root)
        app.mute.set(True)
        log = io.StringIO()
        with patch.object(Path, "mkdir"), patch.object(
            Path, "open", return_value=log
        ), patch.object(gui.threading.Thread, "start"):
            app.switch()
            bad = Sample(50, 99, 450, 210, True, False, False, False)
            cool = Sample(48, 55, 53, 2400, False, False, False, False)
            for i, s in enumerate([bad, bad, cool, cool, cool]):
                with patch.object(gui.time, "monotonic", return_value=2 * i):
                    app.q.put((2 * i, "2020-01-01T12:00:00+00:00", s, "", "unknown"))
                    app.poll()
                    if i == 1:
                        self.assertIn("Alt + Tab", app.steps["text"])
            self.assertEqual(app.prev, "recovered")
            self.assertIn("recovered", log.getvalue())
            app.switch()
            self.assertTrue(log.closed)
