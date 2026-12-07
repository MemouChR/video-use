import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "helpers"))
import look  # noqa: E402


class SliderTest(unittest.TestCase):
    def test_returns_to_original_unless_kept(self):
        self.assertEqual(look._slider_pos(0.0, False), 0.0)
        self.assertEqual(look._slider_pos(1.0, False), 0.0)
        self.assertEqual(look._slider_pos(1.0, True), 1.0)


class PaletteTest(unittest.TestCase):
    def test_colors_dark_to_light_with_matching_points(self):
        frame = np.zeros((320, 180, 3), np.uint8)
        for i, v in enumerate((10, 70, 130, 190, 250)):
            frame[:, i * 36:(i + 1) * 36] = v
        colors = look.pick_colors(frame)
        values = [int(c["hex"][1:3], 16) for c in colors]
        self.assertEqual(len(colors), 5)
        self.assertEqual(values, sorted(values))
        for c, v in zip(colors, values):
            x = int(c["x_pct"] / 100 * 180)
            self.assertLess(abs(int(frame[100, x, 0]) - v), 25)


class ThumbTimesTest(unittest.TestCase):
    def test_strips_stay_inside_the_range_in_order(self):
        times = look.thumb_times(2.0, 10.0, 5, 2.0)
        self.assertEqual(times, sorted(times))
        self.assertGreaterEqual(times[0], 2.0)
        self.assertLessEqual(times[-1] + 2.0, 12.0)


class GraderTest(unittest.TestCase):
    def test_same_seed_same_frame_and_bw_has_no_color(self):
        fr = np.full((64, 64, 3), (40, 120, 200), np.uint8)
        a = look.Grader("film", 64, 64)(fr)
        self.assertTrue(np.array_equal(a, look.Grader("film", 64, 64)(fr)))
        bw = look.Grader("bw", 64, 64)(fr).astype(int)
        self.assertLessEqual(np.abs(bw[..., 0] - bw[..., 2]).max(), 1)


if __name__ == "__main__":
    unittest.main()
