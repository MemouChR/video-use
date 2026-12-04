import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).parents[1]


def load(name, rel):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


effect = load("video_use_effect", "helpers/effect.py")
matte = load("video_use_matte", "helpers/matte.py")


def meta(eid):
    return json.loads((ROOT / "effects" / eid / "effect.json").read_text(encoding="utf-8"))


class ModeDefaultsTests(unittest.TestCase):
    def test_without_mode_the_effect_is_unchanged(self):
        m = meta("banknote")
        self.assertEqual(effect.merge_params(m, {}), m["defaults"])

    def test_mode_changes_only_its_keys_and_given_params_win(self):
        m = meta("banknote")
        p = effect.merge_params(m, {"mode": "portrait", "ink": "#000000"})
        self.assertEqual(p["paper"], "#F2F3EF")          # from mode_defaults
        self.assertEqual(p["ink"], "#000000")            # given wins over the mode
        self.assertEqual(p["count"], m["defaults"]["count"])

    def test_unknown_mode_fails(self):
        with self.assertRaises(SystemExit):
            effect.merge_params(meta("impact-frame"), {"mode": "nope"})

    def test_block_c_modes_exist(self):
        self.assertIn("portrait", meta("banknote")["mode_defaults"])
        self.assertIn("ink", meta("impact-frame")["mode_defaults"])
        self.assertIn("paper", meta("sketch-words")["mode_defaults"])
        self.assertEqual(meta("orbit-ring")["defaults"]["layer"], "all")

    def test_file_params_are_copied_into_the_slot(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            photo = d / "foto.png"
            photo.write_bytes(b"png")
            slot = d / "slot"
            slot.mkdir()
            params = {"photo": str(photo)}
            effect.install_files(meta("press-front"), params, slot)
            self.assertEqual(params["photo"], "assets/foto.png")
            self.assertTrue((slot / "assets" / "foto.png").exists())
            web = {"photo": "https://example.com/x.png"}
            effect.install_files(meta("press-front"), web, slot)
            self.assertEqual(web["photo"], "https://example.com/x.png")


class MatteHelpersTests(unittest.TestCase):
    def test_wipe_enters_top_down_and_leaves_top_down(self):
        H = 100
        self.assertEqual(matte._wipe_rows(0.0, 4, 0.15, 0.35, H), (0.0, 0.0))
        y0, y1 = matte._wipe_rows(0.325, 4, 0.15, 0.35, H)
        self.assertEqual(y0, 0.0)
        self.assertAlmostEqual(y1, 50.0)
        self.assertEqual(matte._wipe_rows(2.0, 4, 0.15, 0.35, H), (0.0, 100.0))
        y0, _ = matte._wipe_rows(4.0, 4, 0.15, 0.35, H)
        self.assertAlmostEqual(y0, 100.0)

    def test_colours(self):
        self.assertEqual(list(matte._color("#C9F05A")), [0x5A, 0xF0, 0xC9])
        self.assertEqual(list(matte._color("rgba(23,48,42,0.96)")), [42, 48, 23])
        with self.assertRaises(SystemExit):
            matte._color("lima")

    def test_portrait_crop_stays_in_frame(self):
        x, y, w, h = matte._portrait_crop((300, 400, 800, 1050), 620, 800, 0.3, 0.16, 1080, 1920)
        self.assertGreaterEqual(x, 0)
        self.assertGreaterEqual(y, 0)
        self.assertLessEqual(x + w, 1080 + 1e-6)
        self.assertLessEqual(y + h, 1920 + 1e-6)
        self.assertAlmostEqual(w / h, 620 / 800)

    def test_head_box_is_capped_below_the_chin(self):
        hm = np.zeros((400, 300), np.float32)
        hm[50:350, 100:200] = 1                          # face skin running down the neck
        x0, y0, x1, y1 = matte._head_box(hm)
        self.assertAlmostEqual(y1 - y0, 130)

    def test_head_from_person_finds_the_neck(self):
        m = np.zeros((600, 400), np.float32)
        yy, xx = np.mgrid[0:600, 0:400]
        m[((xx - 200) / 70) ** 2 + ((yy - 150) / 90) ** 2 < 1] = 1      # head
        m[230:300, 170:230] = 1                                         # neck
        m[300:, 40:360] = 1                                             # shoulders
        h = matte._head_from_person(m)
        ys = np.nonzero(h > 0.5)[0]
        self.assertLess(ys.max(), 300)
        self.assertLess(ys.min(), 80)

    def test_code_grid_is_seeded(self):
        self.assertEqual(matte._code_grid(3, 40, 7), matte._code_grid(3, 40, 7))
        self.assertTrue(all(len(r) == 40 for r in matte._code_grid(5, 40, 1)))


if __name__ == "__main__":
    unittest.main()
