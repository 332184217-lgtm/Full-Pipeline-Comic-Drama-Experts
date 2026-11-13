# -*- coding: utf-8 -*-
"""迁移器的两条硬路径：参考行（--refs）与台词漏收审计。

为什么要单独守：
  ① `--refs` 上一版是**死代码**——按旧签名调 `build_ep_refmap()`，异常被
     `except Exception` 吞掉，只往 stderr 打一句「参考行生成跳过」然后 exit 0。
     用户给了资产索引、拿到的是没有 @图N 的稿子，却以为挂上了。
  ② v2 表格**没有「关联剧本」列**。台词只要没进声音层，迁移后连痕迹都没有，
     而 W-19 只在画面明写「以口型承载台词」时才报（第 10 集 12 镜里只报得出 2 镜）。
     所以这条审计必须在迁移时做，不能指望下游回头比对原稿。
"""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from _util import ROOT

TO_V2 = ROOT / "skills/cinematic-storyboard-prompt/scripts/to_v2.py"
EP8 = ROOT / "照雪行40集分镜/第08集_分镜.txt"
EP10 = ROOT / "照雪行40集分镜/第10集_分镜.txt"
INDEX = ROOT / "照雪行40集分镜/_规范/资产索引.md"


def run(*args):
    p = subprocess.run([sys.executable, str(TO_V2), *map(str, args)],
                       capture_output=True, text=True, encoding="utf-8",
                       errors="replace")
    return (p.stdout or "") + (p.stderr or ""), p.returncode


class TestRefs(unittest.TestCase):
    """参考行：给了索引就必须挂上；挂了就必须是**段落级**（ADR-002 铁律②）。"""

    def setUp(self):
        self.out = Path(tempfile.mkdtemp()) / "ep10.md"

    def test_refs_are_per_segment(self):
        out, code = run(EP10, "--refs", INDEX, "--out", self.out)
        self.assertEqual(code, 0, out)
        text = self.out.read_text(encoding="utf-8")
        blocks = text.split("### 段落")
        with_refs = [b for b in blocks if "▸ 参考：" in b]
        self.assertGreaterEqual(len(with_refs), 8, "绝大多数段落都该有参考行")
        # 场级挂法会把全场的号抄进每一段——第 10 集一整场只有 10 段，
        # 若每段参考行字数完全相同，说明挂的是场不是段。
        lines = {len([l for l in b.splitlines() if l.startswith("▸ 参考：")])
                 for b in with_refs}
        self.assertEqual(lines, {1}, "每段只能有一行参考")
        ref_lines = [l for b in with_refs for l in b.splitlines()
                     if l.startswith("▸ 参考：")]
        self.assertGreater(len(set(ref_lines)), 1, "各段参考行不该一模一样（那是场级）")

    def test_person_line_matches_refs(self):
        """「人物」与「参考」必须同源。

        实测踩过：段落 08 的场头 cast 只有沈照，画面里镜 52–54 有萧浪与陆霜白，
        「人物」写两个、「参考」挂四个，同一张段落头自相矛盾。
        """
        _, code = run(EP10, "--refs", INDEX, "--out", self.out)
        self.assertEqual(code, 0)
        for b in self.out.read_text(encoding="utf-8").split("### 段落")[1:]:
            person = next((l for l in b.splitlines() if l.startswith("▸ 人物：")), "")
            ref = next((l for l in b.splitlines() if l.startswith("▸ 参考：")), "")
            if not person or not ref:
                continue
            names = [x.replace("（见画面）", "") for x in
                     person[len("▸ 人物："):].split("／") if x.strip()]
            for n in names:
                self.assertIn(n, ref, f"人物里有 {n}，参考行却没挂")

    def test_bad_index_exits_2_without_writing(self):
        """给了 --refs 却出不来参考行 → 必须停，不能写半成品。"""
        bad = Path(tempfile.mkdtemp()) / "空索引.md"
        bad.write_text("# 空\n\n| 名称 | 类型 | 文件 | 尺寸 | 状态 |\n|:--|:--|:--|:--|:--|\n",
                       encoding="utf-8")
        out_path = Path(tempfile.mkdtemp()) / "should_not_exist.md"
        out, code = run(EP10, "--refs", bad, "--out", out_path)
        self.assertEqual(code, 2, out)
        self.assertFalse(out_path.exists(), "失败时不许留下半成品文件")


class TestDialogueLossAudit(unittest.TestCase):
    """台词没进声音层 → 迁移时必须写在稿头，不许只打 stderr。"""

    def setUp(self):
        self.out = Path(tempfile.mkdtemp()) / "ep8.md"

    def test_ep8_reports_lost_lines(self):
        out, code = run(EP8, "--out", self.out)
        self.assertEqual(code, 0, out)
        text = self.out.read_text(encoding="utf-8")
        self.assertIn("台词未进声音层", text)
        # 稿头点名到镜：只报个总数，改稿的人还得自己比对原稿
        self.assertRegex(text, r"镜 \d+（[\u4e00-\u9fa5]{2,4}）")

    def test_sound_effect_quote_is_not_dialogue(self):
        """`“咔嚓”`／`“咔”` 是拟声，不是台词——按引号判会误报 4 镜。"""
        _, code = run(EP8, "--out", self.out)
        self.assertEqual(code, 0)
        head = self.out.read_text(encoding="utf-8").split("### 段落")[0]
        self.assertNotIn("咔嚓", head)
        self.assertNotIn("嘣", head)

    def test_no_lost_line_no_warning(self):
        """没有漏收就不该有告警——告警一旦变成背景噪音，真出事时没人看。"""
        src = Path(tempfile.mkdtemp()) / "干净.md"
        src.write_text(
            "第 99 集\n"
            "99-1 空地 日外\n"
            "出场人物：沈照\n\n"
            "镜头编号 (Shot No.)：Shot 1\n"
            "关联剧本 (Related Script)：沈照道：“我来了。”\n"
            "景别 / 视角 / 构图 (Shot / Angle / Composition)：中景 / 平视（眼高） / 三分法（50mm）\n"
            "画面描述 (Visual Description)：日光斜切，沈照站在空地中央。\n"
            "情绪 & 节奏 (Emotion & Pacing)：冷峻沉静 / 中速推进（2秒）\n"
            "声音设计 (Sound Design)：环境音风过草梢。完整台词 沈照（直述）：\"我来了。\"\n"
            "衔接逻辑 (Transition Logic)：场景建立镜头。\n"
            "运镜提示 (Camera Movement)：固定机位（动机：建立空间）\n",
            encoding="utf-8")
        out, code = run(src, "--out", Path(tempfile.mkdtemp()) / "o.md")
        self.assertEqual(code, 0, out)
        self.assertNotIn("台词未进声音层", out)

    def test_ep10_lists_twelve_lost_lines(self):
        """第 10 集实测 12 镜：只报「有漏收」而不报是哪几镜，等于让人自己再查一遍。"""
        out, code = run(EP10, "--out", self.out)
        self.assertEqual(code, 0, out)
        head = self.out.read_text(encoding="utf-8").split("### 段落")[0]
        self.assertIn("12 镜", head)
        for shot in (4, 5, 8, 28, 62):
            self.assertIn(f"镜 {shot}（", head)


if __name__ == "__main__":
    unittest.main()
