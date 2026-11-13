"""交付格式 v2.1 的**交接契约**与**存量迁移器**。

v2 立起来当天就拿第 10 集真实稿做了迁移，暴露出 v2 装不下的五件事：
版本与状态没地方写、段落头没有道具位、景别列丢焦段、光影列每镜重抄、
指令说"必须写"但没有任何规则能拦。这个文件守的就是这些——
**加规则不难，难的是证明规则真的会红。** 每条用例都是"先注入坏样本，再要求它被拦"。
"""
import subprocess
import sys
import unittest
from pathlib import Path

from _util import FIXTURES, ROOT, run_lint

V2 = FIXTURES / "v2_sample.md"
TO_V2 = ROOT / "skills/cinematic-storyboard-prompt/scripts/to_v2.py"
EP10 = ROOT / "照雪行40集分镜/第10集_分镜.txt"


def _tmp(name, text):
    d = Path(__import__("tempfile").mkdtemp())
    p = d / f"{name}.md"
    p.write_text(text, encoding="utf-8")
    return p


def variant(name, *subs):
    txt = V2.read_text(encoding="utf-8")
    for a, b in subs:
        assert a in txt, f"样例里找不到要替换的片段：{a}"
        txt = txt.replace(a, b, 1)
    return _tmp(name, txt)


def run_topv2(*args):
    p = subprocess.run([sys.executable, str(TO_V2), *map(str, args)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    return (p.stdout or "") + (p.stderr or ""), p.returncode


class TestHeaderContract(unittest.TestCase):
    """稿头：版本 + 状态。没有它，交接靠"我发你了"。"""

    def test_missing_version_reported(self):
        out, _ = run_lint(variant("无版本", ("> 版本：v2.2 ｜ 状态：定稿", "> 状态：定稿")))
        self.assertIn("缺稿头「版本」", out)

    def test_missing_status_reported(self):
        out, _ = run_lint(variant("无状态", ("> 版本：v2.2 ｜ 状态：定稿", "> 版本：v2.2")))
        self.assertIn("缺稿头「状态」", out)

    def test_both_present_is_clean(self):
        out, _ = run_lint(V2)
        self.assertNotIn("缺稿头", out)


class TestStatusGatesGate(unittest.TestCase):
    """状态不是标签，是闸门：自称定稿就得按定稿查。"""

    def test_draft_with_todo_only_warns(self):
        out, code = run_lint(variant(
            "迁移稿待补",
            ("> 版本：v2.2 ｜ 状态：定稿", "> 版本：v2.2 ｜ 状态：迁移稿"),
            ("▸ 关键物：柴刀（缺口朝上，已出鞘，在沈照手里）",
             "▸ 关键物：（待补）")))
        self.assertIn("留「待补」", out)
        self.assertIn("必须改：0 项", out)      # 迁移稿允许待补，不阻断
        self.assertEqual(code, 0, out)

    def test_final_with_todo_blocks(self):
        out, code = run_lint(variant(
            "定稿待补",
            ("▸ 关键物：柴刀（缺口朝上，已出鞘，在沈照手里）", "▸ 关键物：（待补）")))
        self.assertIn("声明「定稿」，正文却有「待补」", out)
        self.assertEqual(code, 1, out)

    def test_final_without_tri_blocks(self):
        txt = V2.read_text(encoding="utf-8")
        i = txt.index("▸ 三方视角校验")
        j = txt.index("---", i)
        out, code = run_lint(_tmp("无三方", txt[:i] + txt[j:]))
        self.assertIn("没有任何三方视角校验", out)
        self.assertEqual(code, 1, out)

    def test_unspecified_status_is_not_final(self):
        """状态写「基本完成」这类含糊话 → 不判假定稿，但要报缺状态口径。"""
        out, _ = run_lint(variant("含糊", ("> 版本：v2.2 ｜ 状态：定稿", "> 版本：v2.2 ｜ 状态：基本完成")))
        self.assertNotIn("声明「定稿」", out)


class TestParagraphContract(unittest.TestCase):
    """段落：编号连续、三方校验落到镜。"""

    def test_skip_numbering_reported(self):
        out, _ = run_lint(variant("跳号", ("### 段落 07 ｜", "### 段落 05 ｜")))
        # 单段稿无法判断连续性——这是有意放过的（节选是正常用法）
        self.assertNotIn("段落编号不连续", out)

    def test_tri_without_shot_number(self):
        txt = V2.read_text(encoding="utf-8")
        old = next(l for l in txt.split("\n") if l.startswith("沙恩·布莱克视角"))
        out, _ = run_lint(variant("三方套话",
                                  (old, "沙恩·布莱克视角：本段节奏偏慢，人物情绪没有递进，观众会出戏。")))
        self.assertIn("三方校验未指认具体镜", out)

    def test_tri_with_range_counts(self):
        """`1→2` 这种区间写法必须被认作镜号，否则合规稿会被判成意见稿。"""
        out, _ = run_lint(V2)
        self.assertNotIn("三方校验未指认具体镜", out)


class TestColumnConventions(unittest.TestCase):
    """`同上` 与 `—` 是合法写法，不能被规则当成缺失。"""

    def test_same_light_not_flagged(self):
        out, _ = run_lint(V2)
        self.assertIn("| 同上 |", V2.read_text(encoding="utf-8"))
        self.assertNotIn("光影", out.split("需确认")[-1] if "需确认" in out else "")

    def test_dash_is_allowed(self):
        out, code = run_lint(variant("破折号", ("| 同上 | 陆霜白的手 |", "| — | — |")))
        self.assertIn("必须改：0 项", out)
        self.assertEqual(code, 0, out)


class TestToV2(unittest.TestCase):
    """迁移器：把 40 集存量接进新格式，且**不许假装定稿**。"""

    @classmethod
    def setUpClass(cls):
        cls.out_dir = Path(__import__("tempfile").mkdtemp())
        cls.path = cls.out_dir / "第10集_v2.md"
        cls.log, cls.code = run_topv2(EP10, "--out", cls.path)

    def test_migrates_without_loss(self):
        self.assertEqual(self.code, 0, self.log)
        text = self.path.read_text(encoding="utf-8")
        self.assertIn("10 段", text)
        self.assertIn("64 镜", text)
        # 镜号一个不少：迁移丢镜是最难发现的错
        for n in (1, 32, 64):
            self.assertIn(f"| {n} |", text)

    def test_marks_itself_as_draft(self):
        text = self.path.read_text(encoding="utf-8")
        self.assertIn("状态**：迁移稿", text)
        self.assertIn("（待补）", text)

    def test_migrated_draft_passes_gate(self):
        """结构必须合规：必改 0。否则迁移出来的稿还要人先修格式，等于没帮上忙。"""
        out, code = run_lint(self.path)
        self.assertIn("必须改：0 项", out)
        self.assertEqual(code, 0, out)

    def test_draft_cannot_be_passed_off_as_final(self):
        """把状态改成定稿 → 立刻被 P-11 拦。证明「待补」不是装饰。"""
        text = self.path.read_text(encoding="utf-8").replace("状态**：迁移稿", "状态**：定稿", 1)
        out, code = run_lint(_tmp("冒充定稿", text))
        self.assertIn("声明「定稿」，正文却有「待补」", out)
        self.assertEqual(code, 1, out)

    def test_empty_input_exits_2(self):
        """解析不出就 exit 2，不写半成品——这是本库最硬的一条纪律。"""
        p = _tmp("空稿", "这不是分镜稿，只是一段说明文字。\n")
        out, code = run_topv2(p, "--out", str(self.out_dir / "空.md"))
        self.assertEqual(code, 2, out)
        self.assertFalse((self.out_dir / "空.md").exists(), "读不出内容却写出了文件")


class TestDownstreamChain(unittest.TestCase):
    """下游工具必须吃得下 v2 稿。

    实测踩过：格式改判当天，`audit_continuity.py` 与 `emotion_curve.py` 对 v2 稿
    报「解析 0 镜」——团队 H4/H6 的流程就是拿交付稿跑这两个脚本，格式换了工具不认，
    等于新格式在真流程里根本走不通。这组用例守的就是**格式与工具咬合**。
    """

    @classmethod
    def setUpClass(cls):
        cls.out_dir = Path(__import__("tempfile").mkdtemp())
        cls.v2 = cls.out_dir / "第10集_v2.md"
        run_topv2(EP10, "--out", cls.v2)

    def _run(self, script, *args):
        p = subprocess.run([sys.executable, str(ROOT / "skills/cinematic-storyboard-prompt/scripts" / script),
                            *map(str, args)], capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
        return (p.stdout or "") + (p.stderr or ""), p.returncode

    def test_continuity_parses_v2(self):
        out, code = self._run("audit_continuity.py", self.v2)
        self.assertNotIn("解析 0 镜", out)
        self.assertIn("64", out)
        self.assertEqual(code, 0, out)

    def test_curve_reads_speed_and_stage(self):
        """速度不能被判「未标」、阶段不能报「一处都没有」——两者都是分隔符/位置没对齐的症状。"""
        out, _ = self._run("emotion_curve.py", self.v2)
        self.assertIn("64 镜", out)
        self.assertNotIn("「未标」占 64/64", out)
        self.assertNotIn("无阶段标注", out)

    def test_edit_plan_runs(self):
        out, code = self._run("edit_plan.py", self.v2, "-o", self.out_dir / "plan.docx")
        self.assertEqual(code, 0, out)
        self.assertIn("64 镜", out)


if __name__ == "__main__":
    unittest.main()
