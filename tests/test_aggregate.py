"""聚合器：边界、覆盖、时带、机位、取整。

这些用例守的是 unit-aggregation.md 里的硬约束。任何一条挂了，
生成的单元稿就不能投喂——比 lint 报错更早、更根本。
"""
import sys
import unittest
from pathlib import Path

from _util import ROOT

sys.path.insert(0, str(ROOT / "skills/cinematic-storyboard-prompt/scripts"))
import aggregate_units as A  # noqa: E402

EP08 = ROOT / "照雪行40集分镜/第08集_分镜.txt"


class TestPack(unittest.TestCase):
    def test_total_over_hard_gets_split(self):
        """20 秒的场必须切成多单元，且每单元都不超 15s。"""
        units, _ = A.pack([2.0] * 10)
        self.assertGreater(len(units), 1)
        for u in units:
            self.assertLessEqual(sum(2.0 for _ in u), A.HARD + 1e-6)

    def test_fragile_tail_is_merged(self):
        """13 个 1 秒镜：装箱得 12 + 1，尾单元 <4s 必须合并（合并后 13s ≤ 15s）。"""
        units, _ = A.pack([1.0] * 13)
        self.assertEqual(len(units), 1, "尾单元应被合并进前一单元")
        self.assertAlmostEqual(sum(1.0 for _ in units[0]), 13.0)

    def test_merge_never_exceeds_hard(self):
        """合并后若超 15s，必须二分而不是硬合。"""
        durs = [2.0] * 7 + [3.0]   # 17s：装 6 个(12s) + 2s + 3s
        units, notes = A.pack(durs)
        for u in units:
            self.assertLessEqual(sum(durs[i] for i in u), A.HARD + 1e-6)


class TestCeilStep(unittest.TestCase):
    def test_one_point_two_becomes_one_point_five(self):
        self.assertEqual(A.ceil_step(1.2), 1.5)

    def test_already_on_grid_unchanged(self):
        self.assertEqual(A.ceil_step(1.5), 1.5)
        self.assertEqual(A.ceil_step(2.0), 2.0)

    def test_rounds_up_not_down(self):
        """0.7 向上到 1.0——宁可多给余量，也不要剪的时候缺帧。"""
        self.assertEqual(A.ceil_step(0.7), 1.0)


class TestEpisode08(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ep, cls.scenes = A.parse_episode(EP08)
        cls.units, _ = A.build_units(cls.scenes)
        cls.all = [s for sc in cls.scenes for s in sc["shots"] if s.get("dur")]

    def test_parses_all_shots(self):
        self.assertEqual(self.ep, 8)
        self.assertEqual(len(self.all), 103)

    def test_every_shot_used_exactly_once(self):
        got = [s["no"] for u in self.units for s in u["shots"]]
        self.assertEqual(sorted(got), sorted(s["no"] for s in self.all))
        self.assertEqual(len(got), len(set(got)), "有镜头被重复分配")

    def test_all_units_within_time_range(self):
        for u in self.units:
            self.assertGreaterEqual(u["dur"], A.FLOOR - 1e-6, f"单元过短 {u['dur']}")
            self.assertLessEqual(u["dur"], A.HARD + 1e-6, f"单元过长 {u['dur']}")

    def test_all_units_within_shot_cap(self):
        for u in self.units:
            self.assertLessEqual(len(u["shots"]), A.MAX_SHOT)

    def test_no_unit_crosses_scene(self):
        """每个单元的镜头必须全部来自它自己那一场。"""
        for u in self.units:
            ids = {s["no"] for s in u["scene"]["shots"]}
            for s in u["shots"]:
                self.assertIn(s["no"], ids)

    def test_durations_on_half_second_grid(self):
        for s in self.all:
            self.assertAlmostEqual(s["dur"] * 2, round(s["dur"] * 2), places=6,
                                   msg=f"镜头{s['no']} 时长 {s['dur']} 不在 0.5 网格")

    def test_scenes_arg_matches_scene_count(self):
        arg = A.scenes_arg(self.scenes)
        self.assertEqual(len(arg.split(",")), len([sc for sc in self.scenes if sc["shots"]]))
        self.assertTrue(arg.startswith("8-1:1-"))


class TestFocus(unittest.TestCase):
    def test_skips_light_sentence(self):
        f = A.make_focus("日光斜切，地表浮尘在光柱中翻滚，远景轻微过曝。荒草覆盖的土坡上，一座残破古庙孤零零矗立。")
        self.assertNotIn("日光", f)
        self.assertIn("古庙", f)

    def test_empty_desc_falls_back(self):
        self.assertEqual(A.make_focus(""), "全画面")

    def test_strips_script_prefix(self):
        f = A.make_focus("原文：暴雨如瀑｜雨幕织成灰白帘幕，青石板湿滑反光")
        self.assertFalse(f.startswith("原文"))

    def test_length_capped(self):
        f = A.make_focus("一座非常非常非常非常非常非常非常长的古庙孤零零矗立在阴沉天色之下")
        self.assertLessEqual(len(f), 20)


if __name__ == "__main__":
    unittest.main()
