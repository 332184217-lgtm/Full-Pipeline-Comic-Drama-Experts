# -*- coding: utf-8 -*-
"""连贯性审计（C-01~C-04）的回归用例。

这些用例的价值在于**每一条都对应一次真实误判或真实缺陷**：
最初版本四项判据全部报错方向，改到第三版才收敛。改脚本前先跑这个。
"""
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "skills" / "cinematic-storyboard-prompt" / "scripts"))

from _util import ZHAO  # noqa: E402

import audit_continuity as AC  # noqa: E402

HEAD = """# 测试稿

## 本集参考图（投喂前按此上传）

| 编号 | 实体 | 文件（相对资产根） |
|:--|:--|:--|
| @图1 | 陆霜白 | `人物/陆霜白.png` |
| @图2 | 赵横 | `人物/赵横.png` |
| @图3 | 沈照 | `人物/沈照.png` |
| @图4 | 破庙大殿 | `角色场景道具/场景/破庙大殿.jpg` |
"""


def unit(no, secs, first, last, refs, scene="8-2 破庙大殿", prev=""):
    head = (f"\n### 生成单元 {no:02d} ｜ {secs:.1f} 秒 · 9:16 · 24fps "
            f"｜ 覆盖 镜头 {first}–{last} ｜ 场 {scene}\n")
    body = "参考：" + "｜".join(f"@图{n} = {e}" for n, e in refs) + "\n"
    if prev:
        body += f"承接上一单元：{prev}\n"
    body += "光环境：日内——门洞天光\n\n"
    for i in range(first, last + 1):
        body += (f"镜头编号：{i}\n时长：2.0 秒（0-2）\n景别：中景\n"
                 f"运镜提示：固定机位\n画面描述：占位描述。\n音效：风声\n"
                 f"焦点：某处\n情绪&节奏：肃杀 / 沉缓\n\n")
    return head + body


def run(text, gap=15):
    d = Path(tempfile.mkdtemp())
    p = d / "第01集_单元稿.md"
    p.write_text(HEAD + text, encoding="utf-8")
    try:
        return AC.audit(p, gap)
    finally:
        shutil.rmtree(d, ignore_errors=True)


def codes(probs):
    return [p["rule"] for p in probs]


class TestParse(unittest.TestCase):
    def test_counts_units_and_shots(self):
        doc, _ = run(unit(1, 4.0, 1, 2, [("4", "破庙大殿"), ("1", "陆霜白")]))
        self.assertEqual(len(doc.units), 1)
        self.assertEqual(len(doc.shots), 2)

    def test_entity_class_from_file_path(self):
        """场景不在画面里只是没拍它，不是缺陷——类别必须能从参考表读出来。"""
        doc, _ = run(unit(1, 4.0, 1, 2, [("4", "破庙大殿"), ("1", "陆霜白")]))
        self.assertEqual(doc.names["破庙大殿"], "场景")
        self.assertEqual(doc.names["陆霜白"], "角色")

    def test_zero_shots_is_an_error_not_a_pass(self):
        """解析 0 镜必须报错。静默通过比报错危险得多（lint 曾因此空转）。"""
        with self.assertRaises(SystemExit):
            run("\n\n没有单元也没有镜头\n")


class TestC01Gap(unittest.TestCase):
    """在场角色消失：挂参考 → 断若干单元 → 又挂。"""

    def _doc(self, mid_prev=""):
        return run(
            unit(1, 4.0, 1, 4, [("4", "破庙大殿"), ("1", "陆霜白")])
            + unit(2, 4.0, 5, 40, [("4", "破庙大殿"), ("2", "赵横")])
            + unit(6, 4.0, 41, 44,
                   [("4", "破庙大殿"), ("1", "陆霜白")], prev=mid_prev))

    def test_character_vanishing_is_caught(self):
        _doc, probs = self._doc()
        hit = [p for p in probs if p["rule"] == "C-01"]
        self.assertTrue(hit, probs)
        self.assertIn("陆霜白", hit[0]["detail"])
        self.assertEqual(hit[0]["shot"], "5–40")   # 缺口区间

    def test_prev_line_explains_absence(self):
        """承接句写明「藏在暗处、只给轮廓不挂参考」→ 不算缺陷。

        人在画面里（观众看得见暗处有个人），但形态不足以挂参考图；
        硬挂会让模型把她画清楚，那比不挂更坏。
        """
        _doc, probs = self._doc(mid_prev="陆霜白藏在最左那根柱子的暗处，本段只给轮廓、不挂参考")
        self.assertFalse([p for p in probs if p["rule"] == "C-01"], probs)

    def test_adjacent_units_are_not_a_gap(self):
        doc, probs = run(
            unit(1, 4.0, 1, 4, [("4", "破庙大殿"), ("1", "陆霜白")])
            + unit(2, 4.0, 5, 8, [("4", "破庙大殿"), ("1", "陆霜白")]))
        self.assertFalse([p for p in probs if p["rule"] == "C-01"], probs)

    def test_scene_entity_is_never_reported(self):
        """破庙大殿 12 个单元不挂参考也不该报——场景不在画面里只是没拍它。"""
        _doc, probs = run(
            unit(1, 4.0, 1, 4, [("4", "破庙大殿"), ("2", "赵横")])
            + unit(5, 4.0, 5, 40, [("2", "赵横")])
            + unit(9, 4.0, 41, 44, [("4", "破庙大殿"), ("2", "赵横")]))
        self.assertFalse([p for p in probs if "破庙大殿" in p.get("detail", "")], probs)


class TestC02Exclusive(unittest.TestCase):
    """互斥道具：同镜阻断，跨镜提示。"""

    def _doc(self, body_a, body_b):
        t = unit(1, 4.0, 1, 2, [("4", "破庙大殿"), ("2", "赵横")])
        t = t.replace("画面描述：占位描述。", f"画面描述：{body_a}。", 1)
        t = t.replace("画面描述：占位描述。", f"画面描述：{body_b}。", 1)
        return run(t)

    def test_same_shot_is_blocking(self):
        _doc, probs = self._doc("他掌纹里嵌着泥，铁手套歪在腕上", "别的东西")
        hit = [p for p in probs if p["rule"] == "C-02"]
        self.assertTrue(hit)
        self.assertEqual(hit[0]["level"], "阻断")

    def test_cross_shot_is_only_a_hint(self):
        """沈照的指甲缝 vs 赵横的铁手套——两个人，报阻断就是假警。"""
        _doc, probs = self._doc("他指甲缝里嵌着白灰", "一只铁手套砸在地上")
        hit = [p for p in probs if p["rule"] == "C-02"]
        self.assertTrue(hit)
        self.assertEqual(hit[0]["level"], "提示")

    def test_knuckle_is_not_bare_hand(self):
        """铁手套也有指节。把「指节」当裸手特征，会让每集都误报一次。"""
        _doc, probs = self._doc("铁手套的指节缝里透出红光", "一只铁手套砸在地上")
        self.assertFalse([p for p in probs if p["rule"] == "C-02"], probs)


class TestC03Count(unittest.TestCase):
    def test_total_drop_is_caught(self):
        t = unit(1, 4.0, 1, 3, [("4", "破庙大殿"), ("2", "赵横")])
        t = t.replace("画面描述：占位描述。", "画面描述：三名死士在门外排成一列。", 1)
        t = t.replace("画面描述：占位描述。", "画面描述：剩下两名死士同时拔刀。", 1)
        _doc, probs = run(t)
        hit = [p for p in probs if p["rule"] == "C-03"]
        self.assertTrue(hit, probs)

    def test_one_of_them_is_not_a_total(self):
        """「一名死士从队伍里出来」是点个人，不是全队只剩一人。"""
        t = unit(1, 4.0, 1, 3, [("4", "破庙大殿"), ("2", "赵横")])
        t = t.replace("画面描述：占位描述。", "画面描述：三名死士在门外排成一列。", 1)
        t = t.replace("画面描述：占位描述。", "画面描述：一名死士从队伍里出来。", 1)
        _doc, probs = run(t)
        self.assertFalse([p for p in probs if p["rule"] == "C-03"], probs)

    def test_drop_with_visible_cause_passes(self):
        t = unit(1, 4.0, 1, 4, [("4", "破庙大殿"), ("2", "赵横")])
        t = t.replace("画面描述：占位描述。", "画面描述：三名死士在门外排成一列。", 1)
        t = t.replace("画面描述：占位描述。", "画面描述：他掉进坑里。", 1)
        t = t.replace("画面描述：占位描述。", "画面描述：剩下两名死士拔刀。", 1)
        _doc, probs = run(t)
        self.assertFalse([p for p in probs if p["rule"] == "C-03"], probs)


class TestC04Distance(unittest.TestCase):
    def _doc(self, a, b, mid="占位描述。", unit_=4):
        t = unit(1, 4.0, 1, 3, [("4", "破庙大殿"), ("2", "赵横")])
        t = t.replace("画面描述：占位描述。", f"画面描述：{a}", 1)
        t = t.replace("画面描述：占位描述。", f"画面描述：{mid}", 1)
        t = t.replace("画面描述：占位描述。", f"画面描述：{b}", 1)
        return run(t)

    def test_unit_change_is_a_conflict(self):
        """镜头 16 说「门外五步」，镜头 17 说「门槛前一寸」——观众会记住前一个。"""
        _doc, probs = self._doc("他冲到离庙门五步的地方刹住。", "鞋尖停在门槛前一寸。")
        hit = [p for p in probs if p["rule"] == "C-04"]
        self.assertTrue(hit, probs)

    def test_bu_dao_is_not_a_distance(self):
        """「不到两寸」是否定/约量，不是距离口径。"""
        _doc, probs = self._doc("他头偏开不到两寸。", "他退到第五步才停。")
        self.assertFalse([p for p in probs if p["rule"] == "C-04"], probs)

    def test_movement_between_is_accepted(self):
        _doc, probs = self._doc("他离庙门五步。", "他走到门前一步。",
                                mid="他上前逼近。")
        self.assertFalse([p for p in probs if p["rule"] == "C-04"], probs)


class TestRealEpisode8(unittest.TestCase):
    """对 v3 第 8 集实稿的冒烟——修完应当只剩跨角色的提示项。"""

    def test_v3_has_no_blocking(self):
        p = ZHAO / "v3-第8集_九字段.md"
        if not p.exists():
            self.skipTest("v3 第 8 集不存在")
        doc, probs = AC.audit(p, 15)
        self.assertEqual(len(doc.shots), 96)
        block = [x for x in probs if x["level"] == "阻断"]
        self.assertEqual(block, [], block)


if __name__ == "__main__":
    unittest.main()
