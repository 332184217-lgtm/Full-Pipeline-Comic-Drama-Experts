#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""情绪曲线与剪辑节奏的回归测试。

两个脚本都只测**纯计算部分**：解析、打分、诊断、BPM 推导。
绘图与 Word 输出依赖 PIL/python-docx，缺库时要能整条链路降级跳过，
所以不在测试里碰它们。
"""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent /
                    "skills" / "cinematic-storyboard-prompt" / "scripts"))

import edit_plan as EP        # noqa: E402
import emotion_curve as EC    # noqa: E402


def shot8(no, emo, speed, secs):
    """八字段：时长写在情绪行里。"""
    return (f"镜头编号 (Shot No.)：Shot {no}\n"
            f"景别 / 视角 / 构图：中景 / 平视 / 三分法（50mm）\n"
            f"画面描述：刀锋擦着门框过去，木屑落进土里。\n"
            f"情绪 & 节奏 (Emotion & Pacing)：{emo} / {speed}（{secs}秒，无台词纯画面镜头）\n"
            f"运镜提示：缓慢推进\n\n")


def scene8(head, cast, shots):
    return f"{head}\n出场人物：{cast}\n\n" + "".join(shots)


def unit9(no, scene, shots):
    """九字段：时长独立成字段，场景写在单元头里。"""
    body = ""
    for i, (emo, speed, secs) in enumerate(shots, 1):
        body += (f"镜头编号：{i}\n时长：{secs} 秒（0-{secs}）\n景别：中景\n"
                 f"运镜提示：固定机位\n画面描述：门外的草被风压成一片。\n"
                 f"音效：风声\n焦点：草尖\n衔接逻辑：承接上一镜\n"
                 f"情绪&节奏：{emo} / {speed}\n　\n")
    return (f"### 生成单元 {no:02d} ｜ 10.0 秒 · 9:16 · 24fps ｜ "
            f"覆盖 镜头 1–{len(shots)} ｜ 场 {scene} 破庙大殿\n"
            f"参考：@图1 = 沈照｜@图2 = 破庙大殿\n"
            f"光环境：日内——门光在近门处\n\n" + body)


class TestParse(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())

    def tearDown(self):
        import shutil
        shutil.rmtree(self.d, ignore_errors=True)

    def _w(self, name, text):
        p = self.d / name
        p.write_text(text, encoding="utf-8")
        return p

    def test_eight_field_duration_in_emotion_line(self):
        p = self._w("第01集_分镜.txt", "第01集\n" + scene8(
            "1-1 雨巷 夜外", "沈照", [shot8(1, "紧绷", "快节奏", 1.5),
                                      shot8(2, "肃杀", "极快节奏", 1.0)]))
        doc = EC.parse_doc(p)
        self.assertEqual(len(doc["shots"]), 2)
        self.assertEqual([s["secs"] for s in doc["shots"]], [1.5, 1.0])
        self.assertEqual(doc["shots"][1]["emo"], "肃杀")
        self.assertEqual(doc["shots"][1]["speed"], "极快节奏")
        self.assertEqual(doc["dur"], 2.5)

    def test_nine_field_duration_is_separate(self):
        p = self._w("第01集_单元稿.md", unit9(1, "8-2", [
            ("紧绷", "快节奏", 2.0), ("肃杀", "沉缓", 3.0)]))
        doc = EC.parse_doc(p)
        self.assertEqual(len(doc["shots"]), 2)
        self.assertEqual([s["secs"] for s in doc["shots"]], [2.0, 3.0])

    def test_nine_field_scene_comes_from_unit_header(self):
        """九字段没有独立场头行，场景写在单元头里（`… ｜ 场 8-2 破庙大殿`）。

        只认行首的实现会让整张曲线图的场景标签全是「?」——实测第一版就是。
        """
        p = self._w("第01集_单元稿.md", unit9(1, "8-2", [("紧绷", "快节奏", 2.0)]))
        doc = EC.parse_doc(p)
        self.assertEqual(doc["shots"][0]["scene"], "8-2")

    def test_shots_without_duration_are_dropped(self):
        """没有时长的镜头不进曲线——它没法参与切点密度计算。"""
        p = self._w("第01集_分镜.txt", "第01集\n" + scene8(
            "1-1 雨巷 夜外", "沈照",
            [shot8(1, "紧绷", "快节奏", 1.5)]).replace("（1.5秒", "（秒"))
        self.assertEqual(EC.parse_doc(p)["shots"], [])


class TestScore(unittest.TestCase):
    def test_known_words_map_to_expected_tension(self):
        self.assertEqual(EC.tension_of("暴怒"), 9.5)
        self.assertEqual(EC.tension_of("苍凉余韵"), 3.0)
        self.assertGreater(EC.tension_of("惊惶"), EC.tension_of("温情"))

    def test_unknown_word_falls_back_to_keyword_or_neutral(self):
        self.assertGreater(EC.tension_of("猛然暴起"), 8.0)    # 关键词兜底
        self.assertEqual(EC.tension_of("说不上来的状态"), 5.0)  # 完全猜不出→中性

    def test_speed_bucket_strips_notes(self):
        self.assertEqual(EC.speed_bucket("快节奏（含停顿）"), "快节奏")
        self.assertEqual(EC.speed_bucket("沉缓（无台词）"), "沉缓")
        self.assertEqual(EC.speed_bucket("极快节奏"), "极快节奏")


class TestCurve(unittest.TestCase):
    def _doc(self, rows):
        shots = [{"no": i + 1, "unit": "01", "scene": "1-1", "emo": e, "speed": "",
                  "dur": s, "secs": s, "stage": "", "tension": EC.tension_of(e),
                  "spd": EC.speed_of(sp)} for i, (e, sp, s) in enumerate(rows)]
        return {"ep": 1, "shots": shots, "dur": round(sum(x["secs"] for x in shots), 2)}

    def test_peak_position_and_cut_rate(self):
        rows = [("温情", "沉缓", 3.0)] * 5 + [("暴怒", "极快节奏", 1.0)] * 2 + \
               [("温情", "沉缓", 3.0)] * 5
        cv = EC.curve(self._doc(rows))
        self.assertEqual(cv["n"], 12)
        # 前面 5 镜温情，第 6 镜开始暴怒 → 峰在第一个暴怒镜（第 6 镜）
        self.assertEqual(cv["peak_at"], 6)
        # 总时长 5×3 + 2×1 + 5×3 = 32s，12 镜 → 0.375 切/秒
        self.assertAlmostEqual(cv["cut_rate"], 12 / 32, places=2)

    def test_flat_curve_has_low_std(self):
        flat = EC.curve(self._doc([("肃杀", "快节奏", 1.5)] * 20))
        varied = EC.curve(self._doc(
            [("温情", "沉缓", 3.0)] * 10 + [("暴怒", "极快节奏", 1.0)] * 10))
        self.assertLess(flat["tension_std"], 0.2)
        self.assertGreater(varied["tension_std"], 2.0)


class TestDiagnose(unittest.TestCase):
    def _run(self, rows):
        shots = [{"no": i + 1, "unit": "01", "scene": "1-1", "emo": e, "speed": sp,
                  "dur": s, "secs": s, "stage": "", "tension": EC.tension_of(e),
                  "spd": EC.speed_of(sp)} for i, (e, sp, s) in enumerate(rows)]
        doc = {"ep": 1, "shots": shots, "dur": round(sum(x["secs"] for x in shots), 2)}
        return EC.diagnose(doc, EC.curve(doc))

    def _rules(self, probs):
        return {p["rule"] for p in probs}

    def test_monotone_emotion_is_caught(self):
        probs = self._run([("肃杀", "快节奏", 1.5)] * 30)
        self.assertIn("E-01", self._rules(probs))

    def test_varied_emotion_is_not_flagged(self):
        rows = ([("温情", "沉缓", 3.0)] * 8 + [("惊惶", "极快节奏", 1.0)] * 4 +
                [("悲怆", "沉缓", 3.5)] * 4 + [("暴怒", "极快节奏", 0.8)] * 8 +
                [("苍凉余韵", "沉缓", 3.0)] * 6)
        probs = self._run(rows)
        self.assertNotIn("E-01", self._rules(probs))
        self.assertNotIn("E-09", self._rules(probs))

    def test_speed_word_vs_duration_mismatch_is_caught(self):
        """写「极快节奏」却给 2.5 秒——模型按词理解，剪辑按时长执行，等同两个指令。"""
        probs = self._run([("肃杀", "极快节奏", 2.5)] * 10)
        self.assertIn("E-03", self._rules(probs))

    def test_speed_word_matching_duration_is_clean(self):
        rows = ([("温情", "沉缓", 3.5)] * 5 + [("暴怒", "极快节奏", 1.0)] * 5 +
                [("紧绷", "快节奏", 1.5)] * 5 + [("悲怆", "中速推进", 2.5)] * 5 +
                [("苍凉余韵", "沉缓", 3.0)] * 5)
        self.assertNotIn("E-03", self._rules(self._run(rows)))

    def test_no_breathing_slow_shot_is_caught(self):
        probs = self._run([("肃杀", "极快节奏", 0.9)] * 30)
        self.assertIn("E-04", self._rules(probs))

    def test_peak_at_opening_is_caught(self):
        rows = [("暴怒", "极快节奏", 1.0)] * 3 + [("温情", "沉缓", 3.0)] * 27
        self.assertIn("E-09", self._rules(self._run(rows)))

    def test_peak_in_middle_is_caught(self):
        """峰落在 20–60% 是短剧最隐形的失败：既不算开场顶满，也不算结尾没落。

        实测 40 集峰位中位 42%，正是这一带——高潮演在中段，最后 40% 靠余波走完。
        这条判据是补上 E-09（<20%）与 E-06（>85%，且末段高于均值）之间的空档。
        """
        # 24 镜（判据要求 n ≥ 20），峰落在第 11 镜 = 46%
        rows = ([("紧绷", "快节奏", 1.5)] * 10 + [("暴怒", "极快节奏", 1.0)] * 2 +
                [("紧绷", "快节奏", 1.5)] * 12)
        self.assertIn("E-10", self._rules(self._run(rows)))

    def test_peak_near_end_is_not_flagged(self):
        rows = ([("温情", "沉缓", 3.0)] * 12 + [("暴怒", "极快节奏", 1.0)] * 3 +
                [("苍凉余韵", "沉缓", 3.0)] * 3)
        rules = self._rules(self._run(rows))
        self.assertNotIn("E-10", rules)
        self.assertNotIn("E-09", rules)

    def test_missing_stage_label_is_caught(self):
        probs = self._run([("肃杀", "快节奏", 1.5)] * 20)
        self.assertIn("E-07", self._rules(probs))

    def test_stage_label_present_is_not_flagged(self):
        shots = [{"no": i, "unit": "01", "scene": "1-1", "emo": "肃杀", "speed": "快节奏",
                  "dur": 1.5, "secs": 1.5, "stage": "转",
                  "tension": EC.tension_of("肃杀"), "spd": EC.speed_of("快节奏")}
                 for i in range(1, 21)]
        doc = {"ep": 1, "shots": shots, "dur": 30.0}
        self.assertNotIn("E-07", {p["rule"] for p in EC.diagnose(doc, EC.curve(doc))})

    def test_empty_doc_reports_blocking(self):
        doc = {"ep": 1, "shots": [], "dur": 0}
        self.assertEqual(EC.diagnose(doc, EC.curve(doc))[0]["rule"], "E-00")


class TestBpm(unittest.TestCase):
    def test_bpm_lands_in_usable_range(self):
        for avg in (0.8, 1.11, 1.5, 1.97, 2.36, 3.43, 4.0):
            bpm, k = EP.bpm_for(avg)
            self.assertTrue(72 <= bpm <= 144, f"{avg}s → {bpm}")
            # 对齐关系必须自洽：k 拍 × 60/BPM ≈ 均镜长
            self.assertAlmostEqual(k * 60 / bpm, avg, delta=avg * 0.08)

    def test_one_and_half_second_gives_120_bpm(self):
        """1.5s/镜 → 120BPM 每 3 拍一切。这是短剧最常见的对齐，可当标尺。"""
        self.assertEqual(EP.bpm_for(1.5), (120, 3))

    def test_regression_default_value_bug(self):
        """初值写成 (120,1) 会让所有集都输出「每 1 拍一切」——密度错 4 倍。"""
        self.assertNotEqual(EP.bpm_for(1.97), (120, 1))


class TestSegments(unittest.TestCase):
    def test_scene_boundary_splits_and_function_assigned(self):
        shots = []
        for i, (sc, emo, sp, s) in enumerate(
                [("1-1", "温情", "沉缓", 3.0)] * 6 + [("1-2", "暴怒", "极快节奏", 1.0)] * 6, 1):
            shots.append({"no": i, "unit": "01", "scene": sc, "emo": emo, "speed": sp,
                          "dur": s, "secs": s, "stage": "",
                          "tension": EC.tension_of(emo), "spd": EC.speed_of(sp)})
        doc = {"ep": 1, "shots": shots, "dur": 24.0}
        segs = EP.segments(doc)
        self.assertEqual(len(segs), 2)
        self.assertEqual(segs[0]["scene"], "1-1")
        self.assertEqual(segs[1]["func"], "高位维持")   # pos 0.75，还不到收束
        self.assertTrue(all(s["func"] for s in segs))


class TestPeakSegment(unittest.TestCase):
    """峰值段定位：段均值最高的段 ≠ 峰值所在的段。

    这两者混过一次：第 8 集机械稿的峰在第 72 镜（70% 处），但段平均张力最高的
    是开头那段，于是文档把结论写成「峰值在段 01」——和实际完全相反。
    """

    def _mk(self, shot_nos, peak_at, ratio):
        shots = [{"no": n} for n in shot_nos]
        # 每 8 镜一段
        segs = []
        for i in range(0, len(shots), 8):
            grp = shots[i:i + 8]
            segs.append({"no": i // 8 + 1, "from": grp[0]["no"], "to": grp[-1]["no"],
                         "tension": 9.0 if i == 0 else 5.0})   # 故意让第一段均值最高
        cv = {"peak_at": peak_at, "peak_ratio": ratio}
        return cv, shots, segs

    def test_uses_peak_shot_not_highest_mean(self):
        cv, shots, segs = self._mk(range(1, 25), peak_at=20, ratio=0.83)
        seg = EP.peak_segment(cv, shots, segs)
        self.assertEqual(seg["no"], 3, "应定位到第 20 镜所在的第 3 段，而不是均值最高的第 1 段")

    def test_out_of_range_peak_does_not_crash(self):
        cv, shots, segs = self._mk(range(1, 3), peak_at=99, ratio=0.5)
        self.assertIsNotNone(EP.peak_segment(cv, shots, segs))

    def test_empty_segments_returns_none(self):
        self.assertIsNone(EP.peak_segment({"peak_at": 1, "peak_ratio": 0}, [{"no": 1}], []))


class TestVerdict(unittest.TestCase):
    def _v(self, ratio, peak_at=10):
        seg = {"no": 3}
        return EP.verdict_of({"peak_ratio": ratio, "peak_at": peak_at}, seg)

    def test_early_peak_tells_you_to_hold_music(self):
        self.assertIn("开局就顶满", self._v(0.05))

    def test_mid_peak_tells_you_to_move_the_climax(self):
        self.assertIn("高潮演在中段", self._v(0.42))

    def test_late_peak_is_praised(self):
        self.assertIn("集末给钩子", self._v(0.7))

    def test_no_segment_does_not_crash(self):
        self.assertIn("按场次切段", EP.verdict_of({"peak_ratio": 0.5, "peak_at": 1}, None))


if __name__ == "__main__":
    unittest.main()
