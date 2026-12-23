#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""结构测试：防的是「文档与代码各说各话」这类慢性腐化。

功能测试保证「跑得对」，结构测试保证「库还是同一个库」。
这些检查全部是 2026-11-06 结构审查时人工找出来的问题，
不写成测试，下一轮还会再犯一遍。
"""
import re
import sys
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / "skills" / "cinematic-storyboard-prompt" / "scripts"
ROOT = SCRIPTS.parent
sys.path.insert(0, str(SCRIPTS))

sys.path.insert(0, str(ROOT.parent / "tests"))

from _util import ZHAO  # noqa: E402

import gen_rule_index as GRI   # noqa: E402
import gen_rule_index as GRI   # noqa: E402
import aggregate_units as A    # noqa: E402
import storyboard_lint as L    # noqa: E402


class TestRuleIndex(unittest.TestCase):
    """delivery-protocol.md 里那张规则表必须与代码一致。

    这张表曾经不存在：SKILL.md 说「完整规则见 delivery-protocol.md（唯一真源）」，
    而那份文档里一条规则都没有，32 条只活在代码里。想知道一共几条要去数代码。
    """

    def test_rule_index_matches_code(self):
        cur = GRI.DOC.read_text(encoding="utf-8")
        self.assertEqual(cur, GRI.render(cur),
                         "规则总表与 storyboard_lint.py 不一致——"
                         "跑 python scripts/gen_rule_index.py 重生成")

    def test_every_rule_has_reason(self):
        """每条规则都要能说出「为什么存在」。说不出就说明它可能在凑数。"""
        missing = [c for c in L.RULES if c not in GRI.WHY]
        self.assertEqual(missing, [], f"这些规则没有写明为什么存在：{missing}")

    def test_rule_table_mentions_all_codes(self):
        cur = GRI.DOC.read_text(encoding="utf-8")
        for code in L.RULES:
            self.assertIn(f"`{code}`", cur, f"{code} 没出现在规则总表里")


class TestRuleNumbering(unittest.TestCase):
    def test_codes_are_contiguous(self):
        """编号不许跳号。W-22 曾因撤掉一条规则而空缺，看上去像没实现。"""
        for prefix in ("P", "W"):
            nums = sorted(int(c[2:]) for c in L.RULES if c.startswith(prefix))
            self.assertEqual(nums, list(range(1, max(nums) + 1)),
                             f"{prefix} 编号有缺口：{nums}")


class TestDocLinks(unittest.TestCase):
    """文档里指向的文件必须真实存在。"""

    # 允许子目录：拆分后实现搬进了 `scripts/lintlib/`、`scripts/agglib/`。
    # 只认一层目录会让「文档写了 scripts/lintlib/nope.py」永远查不出来——
    # 断链检查静默失效，比没有检查更糟。
    LOCAL_REF = re.compile(
        r"(?<![\w\-/])(?:references|scripts)/(?:[\w\-]+/)*[\w\-]+\.(?:md|py)")

    def test_ref_pattern_sees_subdirs(self):
        """正则本身要能看见子目录，否则下面的断链检查是空的。"""
        for s in ("scripts/lintlib/spec.py", "scripts/agglib/audit.py",
                  "scripts/storyboard_lint.py", "references/delivery-protocol.md"):
            self.assertIsNotNone(self.LOCAL_REF.search(f"见 `{s}`"),
                                 f"断链正则看不见 {s}")

    def test_local_refs_exist(self):
        bad = []
        for f in sorted(ROOT.rglob("*.md")):
            txt = f.read_text(encoding="utf-8")
            for m in self.LOCAL_REF.finditer(txt):
                ref = m.group(0)
                if (ROOT / ref).exists():
                    continue
                ctx = txt[max(0, m.start() - 46):m.start()]
                # 跨技能路径（ai-video-preproduction/references/…）与外部来源引用不算
                if "/" in ctx.split("`")[-1] or "ai-video-preproduction" in ctx or "film-cinedance" in ctx:
                    continue
                bad.append(f"{f.relative_to(ROOT)} → {ref}")
        self.assertEqual(bad, [], "文档里指向了不存在的文件：\n" + "\n".join(bad))

    def test_every_reference_is_registered(self):
        """每个 references/*.md 都要在 SKILL.md 的参考文件表里。

        dialogue-and-offscreen.md 曾经是孤儿：正文提到它，但查表找不到。
        """
        # 只查「## 参考文件」之后那张表。查全文太松——正文里随便提一句
        # 「对照 dialogue-and-offscreen.md」就算过，表格里没有也查不出来。
        sk = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        tbl = sk[sk.index("## 参考文件"):]
        missing = [p.name for p in (ROOT / "references").glob("*.md") if p.name not in tbl]
        self.assertEqual(missing, [], f"这些参考文件没登记进 SKILL.md 的参考文件表：{missing}")


class TestNoDuplicatedConstants(unittest.TestCase):
    """同一份常量不许在两个脚本里各定义一次。

    SPEED_LIMITS 曾在 lint 与 emotion_curve 各一份，注释写着「改一处必须改两处」——
    那句话本身就是缺陷的供词。现在统一在 `_shared.py`。
    """

    BANNED = ("SPEED_LIMITS = ", "SPEED_SEC_RANGE = ", "CN_NUM = ", "SPK_TAIL = ")

    @staticmethod
    def _scripts():
        """所有实现文件，**递归**——2026-11-06 拆分后 storyboard_lint 的实现
        搬进了 lintlib/，只扫顶层会让这条检查静默失效（扫不到 = 全绿）。"""
        return [f for f in SCRIPTS.rglob("*.py")
                if f.name != "_shared.py" and "__pycache__" not in f.parts]

    def test_constants_only_in_shared(self):
        offenders = []
        for f in self._scripts():
            txt = f.read_text(encoding="utf-8")
            for b in self.BANNED:
                if b in txt:
                    offenders.append(f"{f.relative_to(SCRIPTS)} 里还有 `{b.strip(' =')}`")
        self.assertEqual(offenders, [],
                         "这些常量应只在 _shared.py 定义：\n" + "\n".join(offenders))

    def test_shared_symbols_are_imported_where_used(self):
        """用了 `_shared` 的符号就必须 import 它，不管逻辑搬到了哪个文件。

        原来是写死文件名的（`speed_limit` 必须在 storyboard_lint.py）。拆分后
        会误报，更糟的是它有真漏洞：**新文件用了共享符号但没 import 照样查不出**。
        改成按符号反查，与文件结构解耦。
        """
        shared = SCRIPTS / "_shared.py"
        syms = set(re.findall(r"^def (\w+)", shared.read_text(encoding="utf-8"), re.M))
        self.assertTrue(syms, "_shared.py 里一个函数都没解析到——这条测试本身失效了")
        bad = []
        for f in self._scripts():
            txt = f.read_text(encoding="utf-8")
            imported = set()
            for m in re.finditer(r"from _shared import\s*(\([^)]*\)|[^\n]+)", txt, re.S):
                imported |= set(re.findall(r"\w+", m.group(1)))
            for s in syms:
                # `(?<![\w.])` 排除 `_shared.speed_key(` 与 `obj.speed_limit(`——
                # 那些是文档里点名，不是本文件真的调用，否则注释一写就误报。
                if re.search(rf"(?<![\w.]){s}\s*\(", txt) and s not in imported:
                    bad.append(f"{f.relative_to(SCRIPTS)} 用了 {s}() 但没从 _shared import")
        self.assertEqual(bad, [], "\n".join(bad))


class TestLintPackageSplit(unittest.TestCase):
    """2026-11-06 拆分：storyboard_lint.py（1187 行）拆成 lintlib/ 包。

    拆分的风险不是「跑不对」（golden 会拦住），而是**接线漏了没人发现**：
    check 模块建好了但没进编排、shim 少导出一个符号、包内反向 import shim 成环。
    这三种都不会报错，只会静默少查一类问题。
    """

    PKG = SCRIPTS / "lintlib"

    def test_shim_reexports_public_api(self):
        """`import storyboard_lint as L` 必须仍然拿到拆分前的全部公开符号。"""
        need = ["RULES", "Rule", "Finding", "LintReport", "parse_file", "run_checks",
                "collect_names", "match_name", "shot_of", "tsec", "main",
                "render_single", "run_batch", "STEP", "FLAT_THRESHOLD", "DEFAULT_TOP"]
        missing = [n for n in need if not hasattr(L, n)]
        self.assertEqual(missing, [], f"shim 没导出这些符号：{missing}")

    def test_package_never_imports_shim(self):
        """lintlib 内部不许 import storyboard_lint——那是 shim，反向依赖就成环。"""
        bad = []
        for f in self.PKG.rglob("*.py"):
            txt = f.read_text(encoding="utf-8")
            if re.search(r"^\s*(?:import|from)\s+storyboard_lint", txt, re.M):
                bad.append(str(f.relative_to(SCRIPTS)))
        self.assertEqual(bad, [], "包内反向依赖了 shim：\n" + "\n".join(bad))

    def test_every_check_module_is_orchestrated(self):
        """写了 check 模块却没接进 run_checks = 那一族规则静默不执行。

        拆分最容易出这个错：文件建好了、import 也写对了，就是忘了调用。
        没有任何报错，报告照样全绿。
        """
        orch = (self.PKG / "checks" / "__init__.py").read_text(encoding="utf-8")
        mods = sorted(p.stem for p in (self.PKG / "checks").glob("*.py") if p.stem != "__init__")
        self.assertTrue(mods, "checks/ 下一个模块都没找到——这条测试本身失效了")
        missing = [m for m in mods if f"{m}.check(" not in orch]
        self.assertEqual(missing, [], f"这些 check 模块没进 run_checks 编排：{missing}")

    def test_every_check_module_defines_check(self):
        for p in (self.PKG / "checks").glob("*.py"):
            if p.stem == "__init__":
                continue
            self.assertIn("def check(", p.read_text(encoding="utf-8"),
                          f"{p.name} 没有 check() 入口")

    def test_rule_counts_unchanged_by_split(self):
        """P 11 条 + W 27 条。拆分只搬代码，不该多一条或少一条。

        增删规则时同步改这里——这条红的意思是「规则总数变了」，
        那就同时确认 delivery-protocol.md 与 SKILL.md 里的数字。

        2026-11-09 W 22→23：新增 W-23「台词时长不足或超 5 秒未拆镜」。
        原来这条只写在 一致性锚点.md 第四节靠人守，机器一条都没查；
        实测补回丢失台词后镜头由「无台词纯画面 1.5s」变成有台词镜（8字需2.0s），
        缺口被静默放行，而 W-19 计数反而从 12 降到 9——指标全变好、问题还在。

        2026-11-10 P 10→11 / W 23→27：交付格式改判为 v2 段落表格后，
        前面 33 条只管「内容对不对」，**没有一条管「这份文件能不能被交接」**。
        新增 format 一族：P-11（自称定稿却留待补/缺三方校验）、W-24~W-27
        （待补未清／段落编号不连续／缺稿头版本与状态／三方校验没落到镜号）。
        实测依据：第 10 集迁移稿在旧 33 条下「必改 0」，却是一份没人能判断
        该不该投产的半成品——闸门通电但不接地。

        2026-11-12 P 11 / W 27→35：把技能里写了却没人查的判据通电——W-31 画面超
        120 字、W-32 同景别连串、W-33 台词开口叫称谓、W-34 段落名重复、
        W-35 说话人粘表演词。依据是 40 集 4325 镜的实测分布（画面长度 P99=123；
        同景别连串 161 处；称谓开口 3 处；粘表演词 28 处），不是拍脑袋加规则。
        W-36（每集场数超 4）同批落地：40 集场数分布 1 场 11 集／2 场 16 集／3 场 9 集／
        4 场 3 集／6 场 1 集，4 场已是 P97，所以上限卡 4 而不是 3。
        语气词堆叠（原拟 W-37，后改号）探针只命中 1 段，量太小不立项。

        2026-11-12 r10 W 36→37：加条件层（`lintlib/conditions.py`）后，
        `W-32` 的串改成「同档 **且** 同主体」——正反打四连近景是换人不是重复，
        实测该类占原命中的 65%。新增 `W-37` 焦点写成参数说明（实测 82 镜/33 集，
        且它会让 `conditions.subjects` 取空、连带 W-32 的对切豁免失效）。

        2026-11-12 r11 W 37→38：新增 `W-38` 原文块台词与剧本原文不逐字一致（需 `--source`）。
        `P-13`/`W-29` 一直拿原文块当依据判断台词进没进声音层，但**依据本身没人查**——
        原文块是按镜取原稿「关联剧本」切片拼的，切片被改写时声音层照抄改过的话，
        漏词规则一句都报不出来。粒度取台词行不取整句：原文块本来就是把各镜切片缝起来的，
        整句跨 Script 行拼接不连续（ep10 实测整句级 71/85＝83.5%，14 条假阳全是拼接造成），
        台词行自洽（实测 13/13＝100%，零假阳）。语料只有 ep10 一份 v2 稿有原文块，
        所以阈值取「找不到即报」，等后续 38 集转 v2 后按台账复核。

        2026-11-23 r34 W 38→39：新增 `W-39` 眼部毒词（`眼眶泛红`/`泪光闪烁`/`热泪盈眶` 等 10 词）——
        这类词是标签不是画面，写的人以为在传情绪，模型只能照着画一对红眼睛；同义替换会绕开白名单，
        所以定成扫到即改、不看语境；只扫画面描述行与时间轴 body，关联剧本/原文块引文豁免（那里是原文）。
        **提示**级不阻断。

        2026-11-23 r36 W 39→40：新增 `W-40` 同 setup 连切（同一说话人＋同景别＋同运镜）——
        `W-32` 只数景别重复，管不了「两刀切出来画面一模一样」：三项全同的两镜连切是跳切。
        机位不是字段，30° 线判不了，所以只判能证成的同一 setup；八字段稿的景别行取前两段
        （景别＋机位角度）作键，实测 4 处 / 3 集，**提示**级不阻断。

        2026-11-26 r95 W 40→41：新增 `W-41` 落差节律（连续 3 镜内无 ≥2 级景别落差）——
        `W-32` 数同景别重复，管不了「每步只差一级」的邻档平铺：镜头一直在切、画框松紧没变。
        按平原（级差全程 <2 的极大段）≥3 报一次，不按滑窗重复；正反打对切免报；缺景别不判。
        40 集实测 443 段、ep8 4 条，**提示**级不阻断。

        2026-11-26 r97 W 41→42：新增 `W-42` 单镜台词超过 2 句——
        `W-23` 只算字数念不念得完，管不了「一镜塞几句」：一镜 3–5 句，出来只有一张嘴
        在动。九字段稿读音效层「完整台词」引文、v2.2 稿读画面描述层「角色（方式）：…」，
        按句末标点切句、只数含汉字的片段；40 集 10 处 / 8 集，**提示**级不阻断。

        2026-11-26 r99 W 42→43：新增 `W-43` 固定镜头占比——
        `W-31`/`W-32` 管的是单镜字数与景别连串，管不了「整集三分之一是锁死机位」：
        按集计全片占比 >30% 报一次并附越限镜号，只认纯固定运镜（「固定机位，轻微手持呼吸」不算）；
        40 集 265/4,325＝6.1%，仅第 09 集 42% 越限，**建议**级不阻断。
        """
        p = [c for c in L.RULES if c.startswith("P")]
        w = [c for c in L.RULES if c.startswith("W")]
        self.assertEqual((len(p), len(w)), (13, 43),
                         f"规则总数变了：P {len(p)} / W {len(w)}")


class TestAggPackageSplit(unittest.TestCase):
    """2026-11-06 拆分：aggregate_units.py（789 行）拆成 agglib/ 包。

    聚合器的风险与 lint 不同：它**出产物**。拆错了不会报错，只会静默改变
    装箱结果或参考图编号——所以除结构检查外，还要钉一个出稿金样本。
    """

    PKG = SCRIPTS / "agglib"
    BOARD = ZHAO

    def test_shim_reexports_public_api(self):
        need = ["FLOOR", "HARD", "MAX_SHOT", "MIN_AVG", "TARGET", "CAST_STOPWORDS",
                "ceil_step", "parse_episode", "pack", "build_units", "make_focus",
                "build_ep_refmap", "format_ref", "unit_entities", "unit_char_hits",
                "render_episode", "check_file", "scenes_arg", "audit_emitted",
                "audit_coverage", "main"]
        missing = [n for n in need if not hasattr(A, n)]
        self.assertEqual(missing, [], f"shim 没导出这些符号：{missing}")

    def test_package_never_imports_shim(self):
        bad = []
        for f in self.PKG.rglob("*.py"):
            txt = f.read_text(encoding="utf-8")
            if re.search(r"^\s*(?:import|from)\s+aggregate_units", txt, re.M):
                bad.append(str(f.relative_to(SCRIPTS)))
        self.assertEqual(bad, [], "包内反向依赖了 shim：\n" + "\n".join(bad))

    def test_ep01_golden_shape(self):
        """第 01 集的装箱结果：12 单元 / 134.5s / 89 镜。

        拆包只搬代码，这三个数一个都不该动。动了说明 pack 的边界或
        ceil_step 的取整被碰过——那是规则变更，不是重构。
        """
        ep, scenes = A.parse_episode(self.BOARD / "第01集_分镜.txt")
        units, _ = A.build_units(scenes)
        self.assertEqual(ep, 1)
        self.assertEqual(len(units), 12)
        self.assertEqual(round(sum(u["dur"] for u in units), 1), 134.5)
        self.assertEqual(sum(len(u["shots"]) for u in units), 89)


class TestLossyDecodeBanned(unittest.TestCase):
    """读稿不许用 `errors="ignore"/"replace"`。

    这是「静默失败」最典型的一种：GBK 稿按 UTF-8 宽容解码，汉字被逐个丢掉，
    只剩 `Shot`/`No` 这类 ASCII 残渣；下游解析出 0 镜，再由 P-06 报「格式不符」——
    症状是格式、病因是编码，查半天。`.docx` 当文本读同理：剧本 0 场，却报出
    9 项「台词不存在（最相近 0%）」。

    统一入口是 `_shared.read_text_any()`：严格逐级解码，全失败就报错退出。
    """

    def test_no_lossy_decode_in_scripts(self):
        offenders = []
        for f in SCRIPTS.rglob("*.py"):
            txt = f.read_text(encoding="utf-8")
            # 注释和文档字符串里会引用这个坏写法（本文档就在引用），先剥掉再扫，
            # 否则这条判据会被自己的说明文字判红。
            code = re.sub(r'""".*?"""', "", txt, flags=re.S)
            code = re.sub(r"'''.*?'''", "", code, flags=re.S)
            code = re.sub(r"#[^\n]*", "", code)
            for m in re.finditer(r'errors\s*=\s*[\'"](?:ignore|replace)[\'"]', code):
                line = code[:m.start()].count("\n") + 1
                offenders.append(f"{f.relative_to(SCRIPTS)}（剥注释后第 {line} 行）")
        self.assertEqual(offenders, [],
                         "这些地方在用宽容解码，汉字会被静默丢掉：\n" + "\n".join(offenders))

    def test_reader_handles_docx(self):
        """`read_text_any` 对 .docx 必须真解包，不能把 zip 当文本读。"""
        sys.path.insert(0, str(SCRIPTS))
        import _shared
        cands = sorted(Path(__file__).resolve().parent.parent.glob("*.docx"),
                       key=lambda p: -p.stat().st_size)
        if not cands:
            self.skipTest("样本 docx 不在仓库里")
        txt = _shared.read_text_any(cands[0])
        self.assertIn("第", txt)
        self.assertGreater(len(txt), 10000, "docx 抽出来是空的——八成又把 zip 当文本读了")


class TestSkillFlow(unittest.TestCase):
    def test_flow_has_no_fractional_steps(self):
        """流程步骤不许出现 3.5 / 3.55 / 3.8 这类编号。

        曾经有 13 步（0,1,2,2.5,3,3.5,3.55,3.6,3.7,3.8,4,5,6），
        是逐轮「再加一遍」叠出来的，读到 3.55 已经不知道还有几个。
        现在压成四段八步。
        """
        sk = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        body = sk[sk.index("## 优化流程"):sk.index("## 硬规则")]
        bad = re.findall(r"^\s*(\d+\.\d+)\.", body, re.M)
        self.assertEqual(bad, [], f"流程里还有小数编号：{bad}")

    def test_flow_says_design_before_write(self):
        """「定情绪走向」必须排在「逐镜改写」之前。

        曾经它在 3.8，即改写之后，而正文写着「先定情绪走向再写镜头」——
        位置和文字相反，实际执行的人只看位置。
        """
        sk = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        body = sk[sk.index("## 优化流程"):sk.index("## 硬规则")]
        i_design = body.index("定情绪走向")
        i_write = body.index("逐镜改写")
        self.assertLess(i_design, i_write, "定情绪走向排在了逐写之后")


if __name__ == "__main__":
    unittest.main()
