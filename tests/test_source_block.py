"""剧本原文块（v2.2 引文层）。

这一段格式不是为了好看：v2 表格没有「关联剧本」列，台词只要没进声音层就彻底
不可见。原文块把「这一段的依据」摆在正文前，`W-29`/`P-13` 才查得动。

所以这个文件守两件事：
  ① **查得出来**——漏词、区间不符、缺块都要红，而且要红在正确的级别上；
  ② **查得准**——原文不得污染提示词检查（不是把剧本散文当提示词审），
     也不能被当成模板句统计。查得太糙，人就会把块删掉换清静，比不查更坏。
"""
import re
import subprocess
import sys
import unittest
from pathlib import Path

from _util import FIXTURES, ROOT, ZHAO, run_lint

V2 = FIXTURES / "v2_sample.md"
SCRIPTS = ROOT / "skills/cinematic-storyboard-prompt/scripts"
INSERT = SCRIPTS / "insert_source_block.py"
TO_V2 = SCRIPTS / "to_v2.py"
EP08 = ZHAO / "第08集_分镜.txt"

SRC_START = "> 〔原文·镜 1–5〕"
DLG_2 = '完整台词 陆霜白（平静）："你连刀都不会拿。"'


def _tmp(name, text):
    from _util import mkdtemp
    p = Path(mkdtemp()) / f"{name}.md"
    p.write_text(text, encoding="utf-8")
    return p


def variant(name, *subs):
    txt = V2.read_text(encoding="utf-8")
    for a, b in subs:
        assert a in txt, f"样例里找不到要替换的片段：{a}"
        txt = txt.replace(a, b, 1)
    return _tmp(name, txt)


def strip_source(text):
    """把原文块整块删掉（模拟「有人嫌麻烦删了」）。"""
    out, i = [], 0
    lines = text.split("\n")
    while i < len(lines):
        if lines[i].startswith("> 〔原文"):
            i += 1
            while i < len(lines) and lines[i].startswith(">"):
                i += 1
            continue
        out.append(lines[i])
        i += 1
    return "\n".join(out)


class TestParse(unittest.TestCase):
    """解析：原文挂在段落上，且**不进 text**。"""

    def test_source_is_attached_to_unit(self):
        sys.path.insert(0, str(SCRIPTS))
        from lintlib.parser import parse_file
        _lines, units, _imp = parse_file(V2)
        u = units[0]
        self.assertIn("source", u)
        self.assertEqual((u["source"]["n0"], u["source"]["n1"]), (1, 5))
        self.assertIn("你连刀都不会拿", u["source"]["text"])

    def test_source_does_not_pollute_prompt_checks(self):
        """原文里的散文词（仿佛/不是…而是）不该被 W-15/W-17/W-20 当成提示词病。

        这是「加入新格式不得改变既有规则输出」的具体判据：原文若混进 unit["text"]，
        一段剧本散文能凭空报出十几条抽象词与解释性话术。
        """
        out, code = run_lint(V2)
        self.assertIn("必须改：0 项", out)
        self.assertNotIn("解释性话术", out)
        self.assertNotIn("抽象词", out)

    def test_source_not_in_unit_text(self):
        """原文块**不进** unit["text"]——这是「不污染提示词检查」的结构性保证。

        进了就会拿剧本散文当提示词审：一段里十几个「仿佛」「不是…而是」，
        W-15/W-17 当场报一片，人为了清静只能把原文块删掉。
        """
        sys.path.insert(0, str(SCRIPTS))
        from lintlib.parser import parse_file
        _lines, units, _imp = parse_file(V2)
        # 用只出现在原文块里的精确串——「你连刀都不会拿」在声音列也有，
        # 那句走的是 _v2_pseudo 合法路径，会误伤。
        self.assertFalse(any("沈照的刀举到胸口，停住不动" in t for t in units[0]["text"]),
                         "原文混进了 unit['text']")


class TestMissingBlock(unittest.TestCase):
    def test_final_without_block_blocks(self):
        out, code = run_lint(_tmp("定稿无原文", strip_source(V2.read_text(encoding="utf-8"))))
        self.assertIn("没有「剧本原文块」", out)
        self.assertEqual(code, 1, out)

    def test_draft_without_block_only_warns(self):
        txt = strip_source(V2.read_text(encoding="utf-8")).replace("状态：定稿", "状态：迁移稿", 1)
        out, code = run_lint(_tmp("迁移无原文", txt))
        self.assertIn("必须改：0 项", out)
        self.assertIn("没有「剧本原文块」", out)
        self.assertEqual(code, 0, out)


class TestDialogueMatch(unittest.TestCase):
    """台词对拍——这一段格式存在的唯一技术理由。"""

    def test_complete_line_matches_after_punctuation_normalization(self):
        """完整台词允许引号/中文标点差异，不能因排版误报。"""
        sys.path.insert(0, str(SCRIPTS))
        from lintlib.source_block import same_line
        self.assertTrue(same_line('“你？一个经脉尽断的废人？”', '你一个经脉尽断的废人'))
        self.assertFalse(same_line('这世上有一种功法，以纯阳内力…',
                                   '这世上有一种功法，以纯阳内力，强行冲开断裂经脉。'))

    def test_missing_line_in_final_blocks(self):
        out, code = run_lint(variant("漏词定稿", (DLG_2, "环境音 雨打碎瓦的闷响")))
        self.assertIn("原文有台词「你连刀都不会拿。」（陆霜白）", out)
        self.assertEqual(code, 1, out)

    def test_missing_line_in_draft_only_warns(self):
        out, code = run_lint(variant("漏词迁移",
                                     (DLG_2, "环境音 雨打碎瓦的闷响"),
                                     ("状态：定稿", "状态：迁移稿")))
        self.assertIn("原文有台词", out)
        self.assertIn("必须改：0 项", out)
        self.assertEqual(code, 0, out)

    def test_truncated_sound_line_is_not_complete_delivery(self):
        """仅有台词前缀不算完整收录，必须由 W-29 明示截断缺口。"""
        long_line = "这世上有一种功法，以纯阳内力，强行冲开断裂经脉。"
        out, code = run_lint(variant(
            "截断台词",
            (DLG_2, f'完整台词 陆霜白（平静）："{long_line[:12]}'),   # 截断，无右引号
            ("你连刀都不会拿。", long_line)))                        # 原文换成长句
        self.assertIn("原文有台词", out)
        self.assertIn("这世上有一种功法", out)
        self.assertEqual(code, 1, out)  # fixture 为定稿，P-13 阻断不完整台词

    def test_speech_regex_ignores_onomatopoeia(self):
        """只认引号会把「脚下又是一声“咔嚓”」当台词。"""
        sys.path.insert(0, str(SCRIPTS))
        from lintlib.source_block import speech_hits
        self.assertEqual(speech_hits("脚下又是一声“咔嚓”。"), [])
        self.assertEqual(len(speech_hits('赵横冷笑道：“你也配？”')), 1)


class TestRangeAndDup(unittest.TestCase):
    def test_range_mismatch_reported(self):
        out, _ = run_lint(variant("区间不符", (SRC_START, "> 〔原文·镜 1–4〕")))
        self.assertIn("原文块标「镜 1–4」", out)

    def test_two_blocks_in_one_segment_reported(self):
        txt = V2.read_text(encoding="utf-8").replace(
            "\n| 镜号 |", f"\n{SRC_START}\n> 多出来的第二块\n\n| 镜号 |", 1)
        out, _ = run_lint(_tmp("双块", txt))
        self.assertIn("本段有 2 个原文块", out)


class TestMerge(unittest.TestCase):
    """拼接去重叠：相邻镜的「关联剧本」本来就重叠，直接相加会复读。"""

    def test_overlap_removed(self):
        sys.path.insert(0, str(SCRIPTS))
        from lintlib.source_block import merge_fragments
        text, spans = merge_fragments([
            (1, "赵横被绑在石柱上。他抬起头。"),
            (2, "他抬起头。目光死死盯着沈照。"),
        ])
        self.assertEqual(text.count("他抬起头。"), 1)
        self.assertIn("目光死死盯着沈照", text)
        self.assertEqual(spans[1][0], 2)

    def test_contained_fragment_not_duplicated(self):
        sys.path.insert(0, str(SCRIPTS))
        from lintlib.source_block import merge_fragments
        text, _ = merge_fragments([(1, "赵横被绑在石柱上，绳子勒得很紧。"),
                                   (2, "赵横被绑在石柱上")])
        self.assertEqual(text, "赵横被绑在石柱上，绳子勒得很紧。")

    def test_wrap_never_breaks_inside_quotes(self):
        """断句不能在引号内切：`“你？一个废人？”` 被劈开会让台词对拍算成两句。"""
        sys.path.insert(0, str(SCRIPTS))
        from lintlib.source_block import wrap
        lines = wrap('赵横大笑道：“你？一个经脉尽断的废人？”他喘了口气。')
        joined = "".join(lines)
        self.assertIn("“你？一个经脉尽断的废人？”", joined)
        self.assertFalse(any(l.startswith("”") for l in lines), lines)


class TestInsertTool(unittest.TestCase):
    """回填工具：不冲掉人工内容，且幂等。"""

    @classmethod
    def setUpClass(cls):
        from _util import mkdtemp
        cls.dir = Path(mkdtemp())
        cls.board = cls.dir / "第08集_v2.md"
        p = subprocess.run([sys.executable, str(TO_V2), str(EP08), "--out", str(cls.board)],
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        assert p.returncode == 0, p.stdout + p.stderr

    def _run(self, *args):
        p = subprocess.run([sys.executable, str(INSERT), *map(str, args)],
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        return (p.stdout or "") + (p.stderr or ""), p.returncode

    def test_idempotent(self):
        out1 = self.dir / "a.md"
        out2 = self.dir / "b.md"
        log, code = self._run(self.board, "--src", EP08, "--out", out1)
        self.assertEqual(code, 0, log)
        log, code = self._run(out1, "--src", EP08, "--out", out2)
        self.assertEqual(code, 0, log)
        self.assertEqual(out1.read_text(encoding="utf-8"), out2.read_text(encoding="utf-8"),
                         "重跑改变了字节：原文块被叠成两块或位置漂了")

    def test_every_segment_gets_a_block(self):
        text = self.board.read_text(encoding="utf-8")
        segs = len(re.findall(r"^### 段落 \d+", text, re.M))
        self.assertEqual(len(re.findall(r"^> 〔原文·镜", text, re.M)), segs)

    def test_bad_shot_range_exits_2(self):
        """段落覆盖的镜号在原稿里不存在 → exit 2，不写半成品。"""
        broken = self.dir / "broken.md"
        broken.write_text(
            "# 第 8 集\n\n> 版本：v2.2 ｜ 状态：迁移稿\n\n"
            "### 段落 01 ｜ 5.0 秒 ｜ 甲 ｜ 覆盖 镜头 900–905\n\n"
            "| 镜号 | 景别 | 运镜 | 画面内容 | 音效·台词 | 时长 | 光影氛围 | 焦点 | 情绪 | 衔接·剪辑 |\n"
            "|:-:|:--|:--|:--|:--|:-:|:--|:--|:--|:--|\n"
            "| 900 | 中景／平视 | 固定 | 空镜 | 环境音 风 | 1.0 | — | — | 张力5 / 沉缓 | — |\n",
            encoding="utf-8")
        out = self.dir / "nope.md"
        log, code = self._run(broken, "--src", EP08, "--out", out)
        self.assertEqual(code, 2, log)
        self.assertFalse(out.exists())


class TestToV2EmitsBlock(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from _util import mkdtemp
        cls.path = Path(mkdtemp()) / "ep08.md"
        p = subprocess.run([sys.executable, str(TO_V2), str(EP08), "--out", str(cls.path)],
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        assert p.returncode == 0, p.stdout + p.stderr

    def test_block_before_table(self):
        text = self.path.read_text(encoding="utf-8")
        for seg in re.finditer(r"^### 段落 \d+.*$", text, re.M):
            tail = text[seg.end():seg.end() + 900]
            i_src = tail.find("> 〔原文")
            i_tab = tail.find("| 镜号 |")
            self.assertGreaterEqual(i_src, 0, f"段落没有原文块：{seg.group(0)}")
            self.assertLess(i_src, i_tab, "原文块必须在分镜表之前")

    def test_dialogue_not_truncated_in_table(self):
        """含「完整台词」的格子不许被 60 字压断——被压断的台词读不全，对拍就假绿。"""
        text = self.path.read_text(encoding="utf-8")
        for line in text.split("\n"):
            if "完整台词" not in line or not line.startswith("|"):
                continue
            cell = line.split("完整台词", 1)[1]
            self.assertTrue(cell.rstrip().endswith("|") or '”' in cell or '"' in cell, line[:120])


class TestSourceVerbatim(unittest.TestCase):
    """`W-38`：原文块里的台词必须能在 `--source` 剧本原文里逐字找到。

    这条补的是链上最后一环：`P-13`/`W-29` 拿原文块当依据判断「台词进没进声音层」，
    可原文块本身是按镜取原稿「关联剧本」切片拼的——切片被改写，声音层就忠实照抄
    那句改过的话，漏词规则一句都报不出来。所以要把「依据本身可靠」也变成判据。

    四个方向都要守：干净的不许误报、改了字的必须报、没给 --source 不许假装查过、
    给了 --source 却没对象（非 v2 稿）必须显式说「没查成」。
    """

    # 与 fixtures/v2_sample.md 原文块里的两句台词逐字一致
    SRC_OK = (
        "陆霜白背对着他，刀尖垂到地面，平静道：“你连刀都不会拿。”\n"
        "沈照盯着那道缺口，低声道：“我不会，但我不退。”\n"
    )

    def _source(self, name, text):
        from _util import mkdtemp
        p = Path(mkdtemp()) / f"{name}.txt"
        p.write_text(text, encoding="utf-8")
        return p

    def test_clean_block_reports_nothing(self):
        """原文块与剧本原文逐字一致 → W-38 不许报（这是它该有的默认态）。"""
        src = self._source("src_ok", self.SRC_OK)
        out, _ = run_lint(V2, "--only", "W-38", "--source", str(src))
        self.assertIn("需确认：0 项", out)

    def test_rewritten_dialogue_is_reported(self):
        """剧本原文里那句被改过字 → 必须报，且报出是哪个说话人的哪一句。"""
        src = self._source("src_tampered", self.SRC_OK.replace("我不会，但我不退", "我不退，但我不怕"))
        out, _ = run_lint(V2, "--only", "W-38", "--source", str(src))
        # flat 报告的明细不带规则号，所以断言报文本身
        self.assertIn("需确认（1 项）", out)
        self.assertIn("在 --source 剧本原文里找不到逐字对应", out)
        self.assertIn("我不会，但我不退", out)       # 报的是原文块那句（被改的是源）
        self.assertIn("沈照", out)

    def test_docx_tags_in_source_are_stripped(self):
        """`work/剧本原文.txt` 每段带 `[Normal] ` 前缀，剥不干净会每句都差几个字符。"""
        src = self._source("src_docx", "".join(
            f"[Normal] {l}\n" for l in self.SRC_OK.splitlines() if l.strip()))
        out, _ = run_lint(V2, "--only", "W-38", "--source", str(src))
        self.assertIn("需确认：0 项", out)

    def test_without_source_is_disclosed_not_silent(self):
        """没给 --source 时不许假装查过：覆盖范围要印「未做逐字核对」。"""
        out, _ = run_lint(V2, "--only", "W-38", "--scenes", "7-1:1-5")
        self.assertIn("需确认：0 项", out)             # 一条问题都没报
        self.assertIn("未传 --source", out)           # 但口径说清楚了：没查过

    def test_source_on_non_v2_is_disclosed_as_no_object(self):
        """给了 --source 却碰上非 v2 稿（没有原文块）→ 标 must，flat 报告也要露头。"""
        out, _ = run_lint(EP08, "--only", "W-38", "--source", str(self._source("s", self.SRC_OK)))
        self.assertIn("台词逐字核对无对象", out)

    def test_missing_source_file_exits_2(self):
        """--source 指向不存在的文件 → exit 2（没查成），不许退化成 0。"""
        _, code = run_lint(V2, "--only", "W-38", "--source", str(V2.parent / "没有这个文件.txt"))
        self.assertEqual(code, 2)

    def test_empty_source_file_exits_2(self):
        """--source 是空文件 → 没有可比对的台词，同样是「没查成」。"""
        _, code = run_lint(V2, "--only", "W-38", "--source", str(self._source("empty", "")))
        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
