# -*- coding: utf-8 -*-
"""原文逻辑审计（L-01~L-05）的回归用例。

这套判据改过四轮才收敛，每一条的「不报」用例比「报」的用例更重要——
假警一多，整份报告就没人看了。改判据前先跑这个。
"""
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills" / "cinematic-storyboard-prompt" / "scripts"))

sys.path.insert(0, str(ROOT / "tests"))

from _util import ZHAO  # noqa: E402

import audit_source_logic as SL  # noqa: E402
import audit_source_logic as SL  # noqa: E402

NAMES = {"沈照", "陆霜白", "赵横", "沈青松", "萧浪"}


def run(body, ep=1, names=None):
    d = Path(tempfile.mkdtemp())
    p = d / "剧本.txt"
    p.write_text(body.strip() + "\n", encoding="utf-8")
    try:
        script = SL.parse_script(p)
        return script, SL.audit(script, ep, set(names or NAMES))
    finally:
        shutil.rmtree(d, ignore_errors=True)


def codes(probs):
    return [p["rule"] for p in probs]


class TestParse(unittest.TestCase):
    def test_scene_header_variants(self):
        """场头的时间词不止日夜：第27集是「黄昏外」，第1集有「无时空」。"""
        script, _ = run("""第1集

1-1 雨巷 夜外
△ 沈照跑。

1-2 破庙 黄昏外
△ 沈照停。

1-3 虚空幻境 无时空
△ 一片白。
""")
        sc = script[1]
        self.assertEqual([s.tod for s in sc], ["夜外", "黄昏外", "无时空"])
        self.assertEqual([s.place for s in sc], ["雨巷", "破庙", "虚空幻境"])

    def test_spec_section_is_cut(self):
        """剧本每集正文后附一段 `# 第N集分镜脚本`，那是另一版，混进来会造出满屏假缺口。"""
        script, _ = run("""第1集

1-1 雨巷 夜外
△ 沈照跑。

# 第一集分镜脚本

1-1 雨巷 夜外
镜头1（2秒）【全景】雨。
""")
        self.assertEqual(len(script[1]), 1)

    def test_missing_script_exits_2(self):
        """找不到剧本要当场报错，不能静默按「0 场」放过去。"""
        self.assertEqual(SL.main(["--script", str(Path(tempfile.mkdtemp()) / "nope.txt")]), 2)


class TestL01GroupOrigin(unittest.TestCase):
    def test_total_limit_conflict_is_caught(self):
        """第8集原型：开场「两道身影」，后文直接「身后三名死士」。"""
        _s, probs = run("""第1集

1-1 破庙外 日外
△ 荒草齐腰，破庙孤立在土坡上。两道身影一前一后疾掠而来——
△ 沈照足尖点地，从草丛尖上掠过。
△ 赵横紧随其后，铁掌蓄势。
△ 赵横追至庙门外五步，猛地刹住脚步！
△ 他扫视四周——荒草被风吹得沙沙作响。
△ 赵横没有踏入。他右手微抬，示意身后三名死士停下。
""")
        hit = [p for p in probs if p["rule"] == "L-01"]
        self.assertTrue(hit, probs)
        self.assertIn("三道", hit[0]["detail"].replace("3 名", "三道"))

    def test_group_without_total_limit_is_not_reported(self):
        """埋伏从屋顶涌出、援兵赶到——没有总数限定的群像突现是设计，不是缺口。"""
        _s, probs = run("""第1集

1-1 庭院 夜外
△ 沈照站在院中，缓缓抬起头。
△ 他抬手一挥，院墙四周、屋顶上同时涌出数十名黑衣人。
""")
        self.assertFalse([p for p in probs if p["rule"] == "L-01"], probs)

    def test_reference_back_is_not_origin(self):
        """「另两名死士拔刀」是复指上文那批人，不是首次引入。"""
        _s, probs = run("""第1集

1-1 破庙外 日外
△ 两道身影疾掠而来，后面还跟着三名死士。
△ 三个人冲上土坡。
△ 一声巨响。
△ 另两名死士拔刀，守在门口。
""")
        self.assertFalse([p for p in probs if p["rule"] == "L-01"], probs)


class TestL02Count(unittest.TestCase):
    def test_total_drop_without_cause_is_caught(self):
        _s, probs = run("""第1集

1-1 庭院 夜外
△ 三名死士守在门外。
△ 沈照看着他们，没有说话。
△ 剩下两名死士同时拔刀。
""")
        self.assertTrue([p for p in probs if p["rule"] == "L-02"], probs)

    def test_one_of_them_is_not_a_total(self):
        """「数十名涌来」→「一名探出弩机」是从队里点出一个人，不是减员。"""
        _s, probs = run("""第1集

1-1 庭院 夜外
△ 数十名黑衣人从四面八方涌来。
△ 沈照退了一步。
△ 屋顶暗处，一名黑衣人探出弩机，对准沈照后心。
""")
        self.assertFalse([p for p in probs if p["rule"] == "L-02"], probs)


class TestL03Equipment(unittest.TestCase):
    def test_bare_hand_vs_glove(self):
        _s, probs = run("""第1集

1-1 庭院 夜外
△ 赵横掌心向上，掌纹里全是泥。
△ 一只铁手套砸在地上，溅起尘土。
""")
        self.assertTrue([p for p in probs if p["rule"] == "L-03"], probs)

    def test_knuckle_alone_is_not_bare_hand(self):
        """铁手套也有指节。把「指节」当裸手特征，每集都会误报一次。"""
        _s, probs = run("""第1集

1-1 庭院 夜外
△ 铁手套的指节缝里透出红光。
△ 一只铁手套砸在地上。
""")
        self.assertFalse([p for p in probs if p["rule"] == "L-03"], probs)


class TestL04TimeJump(unittest.TestCase):
    def test_day_to_night_without_bridge(self):
        _s, probs = run("""第1集

1-1 街头 日外
△ 沈照走在街上。

1-2 客栈 夜内
△ 沈照推门进来。
""")
        self.assertTrue([p for p in probs if p["rule"] == "L-04"], probs)

    def test_unreal_time_is_exempt(self):
        """「无时空」不算时间点，不参与跳变判定。"""
        _s, probs = run("""第1集

1-1 街头 日外
△ 沈照走在街上。

1-2 虚空幻境 无时空
△ 一片白。
""")
        self.assertFalse([p for p in probs if p["rule"] == "L-04"], probs)


class TestL05Presence(unittest.TestCase):
    BODY = """第1集

1-1 破庙外 日外
△ 沈照被一掌震退，陆霜白跃入庙门。
△ 赵横追至门外，刹住脚步。
△ 他扫视四周。
△ 他抬手示意。
"""

    def _scene(self, tail_lines):
        return self.BODY + "".join(f"△ {x}\n" for x in tail_lines)

    def test_entering_then_vanishing_is_caught(self):
        """第8集原型：陆霜白镜头15 跃入殿，8-2 里到第 27/37 句才「从暗处闪出」。"""
        body = self.BODY.replace("1-1 破庙外 日外", "1-1 殿外 日外").replace(
            "沈照被一掌震退，陆霜白跃入庙门。", "陆霜白跃入庙门。")
        body += "\n1-2 破庙大殿 日内\n"
        body += "".join(f"△ {x}\n" for x in [
            "赵横站在门槛外，眉心拧起。", "地面有几处新翻的泥土。", "横梁上挂着断绳。",
            "几处阴影不太自然。", "赵横冷声开口。", "一名死士跨过门槛。",
            "他走得很慢，脚尖试探地面。", "他又迈出两步。", "死士回过头。",
            "话没说完，脚下咔嚓一声。", "翻板弹开，人掉了下去。", "赵横脸色一沉。",
            "另两名死士拔刀。", "赵横没有退。", "殿深处的黑里。",
            "一个身影从神像后走出。", "沈照托着一块青玉。", "赵横瞳孔骤缩。",
            "他往前迈了一步。", "又停住。", "两人对峙。", "赵横纵身跃起。",
            "沈照侧身翻滚。", "赵横再出一掌。", "沈照就地一滚。", "第三掌劈下。",
            "沈照被震飞撞柱。", "玉从手中滑落。", "赵横大步跨上前。",
            "脚下翻板弹开。", "双掌下拍。", "绳索收紧，倒吊起来。",
            "陆霜白从暗处闪出。",
        ])
        _s, probs = run(body)
        hit = [p for p in probs if p["rule"] == "L-05"]
        self.assertTrue(hit, probs)
        self.assertIn("陆霜白", hit[0]["detail"])

    def test_new_character_late_entry_is_not_reported(self):
        """本场才登场的新人物，后段出现是设计（救兵），不该报。"""
        body = self.BODY.replace("1-1 破庙外 日外", "1-1 殿外 日外") + "\n1-2 破庙大殿 日内\n"
        body += "".join(f"△ {x}\n" for x in [
            "赵横站在门槛外。", "地面有新土。", "横梁挂着断绳。", "阴影不太自然。",
            "赵横下令。", "死士进门。", "他试探着走。", "又走两步。",
            "脚下咔嚓。", "翻板弹开。", "赵横脸色一沉。", "两人拔刀。",
            "赵横不退。", "殿深处有黑影。", "一个人走出来。", "托着青玉。",
            "赵横瞳孔缩。", "他迈了一步。", "又停住。", "萧浪从梁上落下。",
        ])
        _s, probs = run(body)
        for p in probs:
            if p["rule"] == "L-05":
                self.assertNotIn("萧浪", p["detail"], p)


class TestRealEpisode8(unittest.TestCase):
    """对真实剧本的冒烟：第8集应报出「死士来历」与「陆霜白缺席」两项。"""

    def test_real_script(self):
        p = ROOT / "work" / "剧本原文.txt"
        idx = ZHAO / "_规范" / "资产索引.md"
        if not p.exists():
            self.skipTest("剧本原文不存在")
        script = SL.parse_script(p)
        names = SL.load_names(idx if idx.exists() else None, script)
        probs = SL.audit(script, 8, names)
        self.assertEqual({x["rule"] for x in probs}, {"L-01", "L-05"}, probs)


if __name__ == "__main__":
    unittest.main()
