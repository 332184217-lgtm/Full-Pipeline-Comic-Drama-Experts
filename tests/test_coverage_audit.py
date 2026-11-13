"""漏挂 / 多挂的覆盖审计测试。

背景：结构审计（`audit_emitted`）查编号连续、文件存在、闲置编号、重复映射，
四项全绿，但配角根本没拿到参考图——实测漏挂 21 个配角 / 103 个镜头。
这一类只有把**原稿画面描述**和**出稿参考行**对着读才查得出，所以单立一个脚本
（`audit_coverage`）和一组测试。

第二条线是「空镜单元不该退回场级 cast」：第38集镜头 23–30 全是水珠与光纹，
一个角色都没入画，却因为「一个都没扫到就退回 cast」把 4 张图挂了上去。
"""
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "skills/cinematic-storyboard-prompt/scripts"))

import aggregate_units as AU      # noqa: E402


def _shot(no, desc, secs=2.0, script=""):
    """构造原稿的一个镜头块（八字段形态）。"""
    s = f"镜头编号 (Shot No.)：Shot {no}\n"
    if script:
        s += f"关联剧本 (Related Script)：{script}\n"
    s += ("景别 / 视角 / 构图 (Shot / Angle / Composition)："
          "中景 / 平视（眼高） / 三分法构图（50mm）\n")
    s += f"画面描述 (Visual Description)：{desc}\n"
    s += f"情绪 & 节奏 (Emotion & Pacing)：紧绷 / 快节奏（{secs}秒，无台词纯画面镜头）\n"
    s += "运镜提示 (Camera Movement)：缓慢横移，速度恒定（动机：建立空间）\n\n"
    return s


def _scene(cast, shots, name="雨巷", tod="夜外", sid="1-1"):
    return f"{sid} {name} {tod}\n出场人物：{cast}\n\n" + "".join(shots)


class TestCoverageAudit(unittest.TestCase):
    def setUp(self):
        self.src = Path(tempfile.mkdtemp())
        self.out = Path(tempfile.mkdtemp())
        self.decided = {
            "沈照": ("角色", "p/沈照.png"),
            "刀疤脸": ("角色", "p/刀疤脸.png"),
            "沈青松": ("角色", "p/沈青松.png"),
            "雨巷": ("场景", "s/雨巷.png"),
        }

    def tearDown(self):
        shutil.rmtree(self.src, ignore_errors=True)
        shutil.rmtree(self.out, ignore_errors=True)

    def _write(self, raw, ref):
        (self.src / "第01集_分镜.txt").write_text("第01集\n" + raw, encoding="utf-8")
        (self.out / "第01集_单元稿.md").write_text(
            "### 生成单元 01 ｜ 4.0 秒 · 9:16 · 24fps ｜ 覆盖 镜头 1–2 ｜ 场 1-1 雨巷\n"
            f"参考：{ref}\n", encoding="utf-8")

    def test_clean_pair_reports_nothing(self):
        raw = _scene("沈照，刀疤脸", [_shot(1, "沈照站在雨里。"),
                                     _shot(2, "刀疤脸贴着墙根挪动。")])
        self._write(raw, "@图1 = 沈照｜@图2 = 刀疤脸｜@图3 = 雨巷")
        probs, notes, _ = AU.audit_coverage(self.src, self.out, self.decided, {})
        self.assertEqual(probs, [], probs)
        self.assertEqual(notes, [], notes)

    def test_missing_char_in_ref_is_caught(self):
        raw = _scene("沈照，刀疤脸", [_shot(1, "沈照站在雨里。"),
                                     _shot(2, "刀疤脸贴着墙根挪动。")])
        self._write(raw, "@图1 = 沈照｜@图2 = 雨巷")
        probs, _notes, st = AU.audit_coverage(self.src, self.out, self.decided, {})
        self.assertTrue(any("漏挂「刀疤脸」" in p for p in probs), probs)
        self.assertEqual(st["漏挂"], 1)

    def test_script_mention_is_not_a_hit(self):
        """关联剧本里被台词**提到**的人不在画面里，不算漏挂。

        「孤儿？沈青松的儿子，也配叫孤儿？」点了沈青松的名，但画面里没有他。
        若把 script 字段一起扫，全剧会造出上百处假漏挂（实测 142 处）。
        """
        raw = _scene("沈照", [_shot(
            1, "雨幕深处一片漆黑，看不清人影。",
            script='赵横的声音从雨中压来：“孤儿？沈青松的儿子，也配叫孤儿？”')])
        self._write(raw, "@图1 = 沈照｜@图2 = 雨巷")
        probs, _notes, _st = AU.audit_coverage(self.src, self.out, self.decided, {})
        self.assertFalse(any("沈青松" in p for p in probs), probs)

    def test_extra_char_in_ref_is_noted(self):
        raw = _scene("沈照，刀疤脸", [_shot(1, "沈照站在雨里。"),
                                     _shot(2, "刀疤脸贴着墙根挪动。")])
        self._write(raw, "@图1 = 沈照｜@图2 = 刀疤脸｜@图3 = 沈青松｜@图4 = 雨巷")
        probs, notes, _ = AU.audit_coverage(self.src, self.out, self.decided, {})
        self.assertEqual(probs, [], probs)
        self.assertTrue(any("多挂「沈青松」" in n for n in notes), notes)

    def test_missing_unit_file_is_caught(self):
        (self.src / "第01集_分镜.txt").write_text(
            "第01集\n" + _scene("沈照", [_shot(1, "沈照站在雨里。")]), encoding="utf-8")
        probs, _n, _s = AU.audit_coverage(self.src, self.out, self.decided, {})
        self.assertTrue(any("缺单元稿" in p for p in probs), probs)

    def test_placeholder_ref_is_skipped_not_failed(self):
        """没给 --refs 出的稿参考行是占位符，应跳过而不是把全单元判成漏挂。"""
        raw = _scene("沈照", [_shot(1, "沈照站在雨里。")])
        self._write(raw, "沈照 @图 编号需与资产表核对")
        probs, _n, st = AU.audit_coverage(self.src, self.out, self.decided, {})
        self.assertEqual(probs, [], probs)
        self.assertEqual(st["跳过"], 1)


class TestCastFallback(unittest.TestCase):
    CHAR = {"chars": ["沈照", "沈青松"]}

    def _build(self, shots):
        d = Path(tempfile.mkdtemp())
        try:
            p = d / "第01集_分镜.txt"
            p.write_text("第01集\n" + shots, encoding="utf-8")
            _ep, scenes = AU.parse_episode(p)
            units, _ = AU.build_units(scenes)
            return scenes, units
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_empty_unit_does_not_fall_back_when_scene_has_hits(self):
        # 直接构造单元，不走装箱——装箱会把两个短镜合成一个单元，测不到「空镜单元」
        sc = {"id": "1-1", "name": "雨巷", "cast": "沈照，沈青松"}
        empty = {"scene": sc, "shots": [
            {"no": 2, "desc": "干涸溪床底部一颗透明水珠从石缝中渗出。",
             "mv": "锁焦定机位", "size": "特写 / 俯角"}]}
        ents = AU.unit_entities(empty["scene"], empty, self.CHAR,
                                allow_cast_fallback=False)
        self.assertNotIn("沈照", ents, ents)
        self.assertNotIn("沈青松", ents, ents)
        self.assertIn("雨巷", ents, ents)        # 场景照挂

    def test_whole_empty_scene_still_falls_back(self):
        """整场都识别不到人 → 仍退回 cast，不静默漏图。"""
        shots = _scene("沈照", [_shot(1, "干涸溪床底部一颗透明水珠从石缝中渗出。")])
        _s, units = self._build(shots)
        ents = AU.unit_entities(units[0]["scene"], units[0], self.CHAR,
                                allow_cast_fallback=True)
        self.assertIn("沈照", ents, ents)

    def test_no_idle_number_after_dropping_empty_unit_chars(self):
        """只在空镜单元出现过的人不该占号——占了就是让用户多传一张废图。"""
        shots = _scene("沈照，沈青松", [
            _shot(1, "沈照站在雨里。"),
            _shot(2, "干涸溪床底部一颗透明水珠从石缝中渗出。"),
        ])
        scenes, units = self._build(shots)
        decided = {"沈照": ("角色", "p/沈照.png"), "沈青松": ("角色", "p/沈青松.png"),
                   "雨巷": ("场景", "s/雨巷.png")}
        info = AU.build_ep_refmap(scenes, units, decided, {}, 1)
        used = {info["map"].get(e) for ents in info["per_unit"] for e in ents} - {None}
        self.assertEqual(set(info["files"]) - used, set(),
                         "清单里有没人用的编号")
        self.assertNotIn("沈青松", info["map"], info["map"])


if __name__ == "__main__":
    unittest.main()
