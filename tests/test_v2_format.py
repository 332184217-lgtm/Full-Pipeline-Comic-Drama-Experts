"""交付格式 v2（ADR-003）：段落表格的解析、规则生效、派生对拍。

双向纪律：既证明**能解析出镜头**，也证明**格式坏掉时会阻断**——
「表格在、镜头 0 个」是本库最危险的假绿形态（2026-11-05 已犯过一次）。
"""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from _util import FIXTURES, run_lint

ROOT = Path(__file__).resolve().parent.parent
EMIT = ROOT / "skills/cinematic-storyboard-prompt/scripts/emit_feed.py"
V2 = FIXTURES / "v2_sample.md"


def run_emit(*args):
    p = subprocess.run([sys.executable, str(EMIT), *map(str, args)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    return (p.stdout or "") + (p.stderr or ""), p.returncode


def variant(name, *subs):
    """基于 v2 样例改造一份，用于注入错误。subs 是 (原文, 替换) 二元组。"""
    txt = V2.read_text(encoding="utf-8")
    for a, b in subs:
        assert a in txt, f"样例里找不到要替换的片段：{a}"
        txt = txt.replace(a, b, 1)
    p = Path(tempfile.mkdtemp()) / f"{name}.md"
    p.write_text(txt, encoding="utf-8")
    return p


class TestV2Parse(unittest.TestCase):
    """解析层：段落头 → 单元，表格行 → 镜头。"""

    def test_sample_parses_all_shots(self):
        out, code = run_lint(V2)
        self.assertIn("1 个生成单元，5 个镜头", out)
        self.assertIn("总时长 10.0s", out)
        self.assertEqual(code, 0, out)

    def test_no_false_blocking(self):
        """合规样例不该有任何必改项——否则规则太宽，真问题会被淹没。"""
        out, _ = run_lint(V2)
        self.assertIn("必须改：0 项", out)

    def test_column_order_is_not_fixed(self):
        """列序由表头决定，不是位置写死——挪动列不该影响解析。"""
        p = variant("列序",
                    ("| 镜号 | 景别·视角 | 运镜 | 画面内容 |", "| 镜号 | 运镜 | 景别·视角 | 画面内容 |"),
                    ("|:-:|:--|:--|:--|", "|:-:|:--|:--|:--|"),
                    ("| 1 | 中景／平视 | 固定机位 |", "| 1 | 固定机位 | 中景／平视 |"),
                    ("| 2 | 近景／平视 | 固定机位 |", "| 2 | 固定机位 | 近景／平视 |"),
                    ("| 3 | 中景／略仰 | 横移 |", "| 3 | 横移 | 中景／略仰 |"),
                    ("| 4 | 特写／平视 | 固定机位 |", "| 4 | 固定机位 | 特写／平视 |"),
                    ("| 5 | 近景／平视 | 慢推 |", "| 5 | 慢推 | 近景／平视 |"))
        out, code = run_lint(p)
        self.assertIn("5 个镜头", out)
        self.assertEqual(code, 0, out)

    def test_missing_table_blocks(self):
        """只有段落头、没有表格 → 必须阻断（不是「0 项通过」）。"""
        p = variant("删表格", ("| 镜号 |", "__DEL__| 镜号 |"))
        txt = p.read_text(encoding="utf-8")
        p.write_text("\n".join(l for l in txt.split("\n") if not l.startswith("|")),
                     encoding="utf-8")
        out, code = run_lint(p)
        self.assertIn("未能解析出任何镜头", out)
        self.assertEqual(code, 1, out)

    def test_supplement_line_merges_into_shot(self):
        """表格写不下的补充行并入该镜画面内容，不另立字段。"""
        p = variant("补充", ("▸ 三方视角校验",
                            "> 镜头 5 补充：刀锋从画面右下入画，只露半截。\n\n▸ 三方视角校验"))
        out, code = run_lint(p)
        self.assertIn("5 个镜头", out)
        self.assertEqual(code, 0, out)


class TestV2Rules(unittest.TestCase):
    """规则层：38 条规则要真在 v2 上跑，不能只解析不检查。"""

    def test_duration_off_grid(self):
        out, _ = run_lint(variant("时长1.2", ("| 2.0 | 火堆暖光", "| 1.2 | 火堆暖光")))
        self.assertIn("0.5 秒步长", out)

    def test_paragraph_over_15s(self):
        out, code = run_lint(variant("段落16秒", ("10.0 秒 ｜ 破庙对峙", "16.0 秒 ｜ 破庙对峙")))
        self.assertIn("超出 4–15s", out)
        self.assertEqual(code, 1, out)

    def test_dialogue_in_picture(self):
        out, _ = run_lint(variant("画面夹台词",
                                  ("刀身缺口正对镜头",
                                   '刀身缺口正对镜头，陆霜白道："看清楚了。"')))
        self.assertIn("画面描述里夹带台词", out)

    def test_speaker_as_performance_hint(self):
        """P-09：说话人位置写「低喝」而不是人名 → 阻断。v2 里台词在表格格子中，
        行首不是「音效」二字，不补解析入口这条规则会静默空转。"""
        out, code = run_lint(variant("P09", ("完整台词 陆霜白（平静）", "完整台词 低喝（平静）")))
        self.assertIn("台词说话人写成", out)
        self.assertEqual(code, 1, out)

    def test_at_ref_in_picture(self):
        """W-17：@图N 只许出现在参考行，不许进画面。"""
        out, _ = run_lint(variant("W17", ("刀身缺口正对镜头", "刀身缺口正对镜头，@图2 的手")))
        self.assertIn("@图编号", out)

    def test_appearance_restated(self):
        """W-05：画面里重述外观 → 应交给参考图。"""
        out, _ = run_lint(variant("W05", ("刀身缺口正对镜头", "刀身缺口正对镜头，发型没乱")))
        self.assertIn("画面描述里出现「发型」", out)

    def test_english_leftover(self):
        out, _ = run_lint(variant("W08", ("| 横移 |", "| tracking shot |")))
        self.assertIn("英文残留", out)


class TestEmitFeed(unittest.TestCase):
    """派生层：v2 → 九字段投喂视图，只搬字段不改字。"""

    def test_emit_produces_nine_fields(self):
        out, code = run_emit(V2)
        self.assertEqual(code, 0, out)
        for label in ("镜头编号：", "时长：", "景别：", "运镜提示：",
                      "画面描述：", "音效：", "光影氛围：", "焦点：", "衔接逻辑：", "情绪&节奏："):
            self.assertIn(label, out)
        self.assertIn("### 生成单元 07 ｜ 10.0 秒 ｜ 覆盖 镜头 1–5", out)
        self.assertIn("段落 07 关键物：柴刀（缺口朝上，已出鞘，在沈照手里）", out)
        self.assertIn("## 稿件交接补充", out)
        self.assertIn("## 未覆盖声明", out)

    def test_emitted_feed_passes_lint(self):
        """派生出来的九字段稿必须自己也能过 lint——否则两个形态各有一套标准。"""
        tmp = Path(tempfile.mkdtemp()) / "feed.md"
        _out, code = run_emit(V2, "--out", tmp)
        self.assertEqual(code, 0)
        out, code = run_lint(tmp)
        self.assertIn("5 个镜头", out)
        self.assertIn("必须改：0 项", out)
        self.assertEqual(code, 0, out)

    def test_check_self_consistent(self):
        tmp = Path(tempfile.mkdtemp()) / "feed.md"
        run_emit(V2, "--out", tmp)
        out, code = run_emit(V2, "--check", tmp)
        self.assertIn("对拍一致", out)
        self.assertEqual(code, 0, out)

    def test_check_detects_drift(self):
        """投喂稿被手改过 → 对拍必须报差异，不能默认一致。"""
        tmp = Path(tempfile.mkdtemp()) / "feed.md"
        run_emit(V2, "--out", tmp)
        txt = tmp.read_text(encoding="utf-8").replace("沈照的刀", "沈照的手")
        tmp.write_text(txt, encoding="utf-8")
        out, code = run_emit(V2, "--check", tmp)
        self.assertIn("对拍不一致", out)
        self.assertEqual(code, 1, out)

    def test_check_detects_light_drift(self):
        """ADR-003 明确映射的光影列必须输出，并纳入逐镜对拍。"""
        tmp = Path(tempfile.mkdtemp()) / "feed.md"
        run_emit(V2, "--out", tmp)
        text = tmp.read_text(encoding="utf-8")
        self.assertIn("光影氛围：", text)
        text = text.replace("光影氛围：火堆暖光自下方打亮下颌，雨水在左脸反光",
                            "光影氛围：错误的灯光", 1)
        tmp.write_text(text, encoding="utf-8")
        out, code = run_emit(V2, "--check", tmp)
        self.assertIn("光影氛围", out)
        self.assertEqual(code, 1, out)

    def test_check_detects_emotion_drift(self):
        """v2 的逐镜情绪映射到「情绪&节奏」，对拍必须覆盖。"""
        tmp = Path(tempfile.mkdtemp()) / "feed.md"
        run_emit(V2, "--out", tmp)
        text = tmp.read_text(encoding="utf-8")
        self.assertIn("情绪&节奏：张力7 / 中速推进", text)
        text = text.replace("情绪&节奏：张力7 / 中速推进",
                            "情绪&节奏：张力1 / 沉缓", 1)
        tmp.write_text(text, encoding="utf-8")
        out, code = run_emit(V2, "--check", tmp)
        self.assertIn("情绪&节奏", out)
        self.assertEqual(code, 1, out)

    def test_check_detects_unit_metadata_drift(self):
        """段落关键物、稿头状态与未覆盖声明都属于交接契约。"""
        tmp = Path(tempfile.mkdtemp()) / "feed.md"
        run_emit(V2, "--out", tmp)
        text = tmp.read_text(encoding="utf-8")
        text = text.replace("段落 07 关键物：柴刀（缺口朝上，已出鞘，在沈照手里）",
                            "段落 07 关键物：错误状态", 1)
        text = text.replace("版本：v2.2 ｜ 状态：定稿", "版本：v2.2 ｜ 状态：错误", 1)
        text = text.replace("跨场检测：未跑（单场样例）", "跨场检测：已跑", 1)
        tmp.write_text(text, encoding="utf-8")
        out, code = run_emit(V2, "--check", tmp)
        self.assertIn("关键物", out)
        self.assertIn("稿件交接补充", out)
        self.assertIn("未覆盖声明", out)
        self.assertEqual(code, 1, out)

    def test_check_detects_reference_drift(self):
        """参考行是H3/Seedance引用契约，删除它不能对拍通过。"""
        tmp = Path(tempfile.mkdtemp()) / "feed.md"
        run_emit(V2, "--out", tmp)
        text = "\n".join(line for line in tmp.read_text(encoding="utf-8").splitlines()
                            if not line.startswith("参考：")) + "\n"
        tmp.write_text(text, encoding="utf-8")
        out, code = run_emit(V2, "--check", tmp)
        self.assertIn("派生结构", out)
        self.assertEqual(code, 1, out)

    def test_out_and_check_same_path_is_rejected(self):
        """不能先覆盖旧投喂稿再拿新文件和自己对拍。"""
        tmp = Path(tempfile.mkdtemp()) / "feed.md"
        out, code = run_emit(V2, "--out", tmp, "--check", tmp)
        self.assertIn("不能指向同一文件", out)
        self.assertEqual(code, 2, out)

    def test_check_rejects_duplicate_shot_numbers(self):
        """重复镜号不能在dict建模时互相覆盖后假装对拍一致。"""
        tmp = Path(tempfile.mkdtemp()) / "feed.md"
        run_emit(V2, "--out", tmp)
        text = tmp.read_text(encoding="utf-8").replace("镜头编号：5", "镜头编号：4", 1)
        tmp.write_text(text, encoding="utf-8")
        out, code = run_emit(V2, "--check", tmp)
        self.assertIn("重复镜号无法安全逐镜对拍", out)
        self.assertEqual(code, 1, out)


if __name__ == "__main__":
    unittest.main()
