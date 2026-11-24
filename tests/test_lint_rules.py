"""规则层：每条新裁决的规则都要有「该报的报、不该报的不报」双向用例。

只有正向用例（能命中）不够——规则太宽会误伤，必须有反向用例证明边界。
"""
import unittest

from _util import FIXTURES, ROOT, make_unit, run_lint


class TestUnitDuration(unittest.TestCase):
    """P-04：单元时长 4–15s（模型硬边界，ADR-001 冲突 #1）。"""

    def test_16s_is_blocked(self):
        out, code = run_lint(FIXTURES / "unit_16s.md")
        self.assertIn("超出 4–15s", out)
        self.assertEqual(code, 1)

    def test_15s_passes(self):
        p = make_unit(10, 1.5)          # 15.0s
        out, code = run_lint(p)
        self.assertNotIn("超出 4–15s", out)
        self.assertEqual(code, 0)

    def test_4s_passes(self):
        p = make_unit(4, 1.0)           # 4.0s，下限
        out, _ = run_lint(p)
        self.assertNotIn("超出 4–15s", out)


class TestUnitDensity(unittest.TestCase):
    """P-08 / W-18：机位密度（注意力预算，ADR-001 冲突 #1）。"""

    def test_13_shots_blocked(self):
        out, code = run_lint(FIXTURES / "unit_density_13.md")
        self.assertIn("超过上限 12", out)
        self.assertEqual(code, 1)

    def test_12_shots_passes(self):
        p = make_unit(12, 1.0)          # 12 机位 12 秒
        out, code = run_lint(p)
        self.assertNotIn("超过上限 12", out)
        self.assertEqual(code, 0)

    def test_10_shots_low_average_warns(self):
        """10 机位但均值 1.0s/镜 → 提示（不阻断）。"""
        out, code = run_lint(FIXTURES / "unit_avg_low.md")
        self.assertIn("均值", out)
        self.assertIn("< 1.2s", out)
        self.assertEqual(code, 0, "这是提示级，不该阻断")

    def test_10_shots_ok_average_passes(self):
        """10 机位、均值 1.5s/镜 → 不报密度提示。"""
        p = make_unit(10, 1.5)
        out, _ = run_lint(p)
        self.assertNotIn("< 1.2s", out)

    def test_density_skipped_without_unit_header(self):
        """八字段无单元头时 P-08 必须声明未执行，不能拿整集镜数去比 12。"""
        out, code = run_lint(FIXTURES / "ep01_head20.md")
        self.assertIn("未执行 P-08", out)
        self.assertEqual(code, 0, "20 镜的八字段稿不该被 P-08 阻断")


class TestEnglish(unittest.TestCase):
    """W-08：正文英文要报，格式记号 Shot N 不报（ADR-001 冲突 #7）。"""

    def test_body_english_is_reported(self):
        out, _ = run_lint(FIXTURES / "w08_body_en.md")
        self.assertIn("tracking", out)
        self.assertIn("shot", out)

    def test_shot_number_not_reported(self):
        """真实八字段稿有 20 个 Shot N 记号，不该因此报 20 条英文残留。"""
        out, _ = run_lint(FIXTURES / "ep01_head20.md")
        self.assertNotIn("Shot（", out)
        self.assertNotIn("、Shot", out)


class TestTimeStep(unittest.TestCase):
    """W-10：八字段情绪行推导的时长跳过 0.5 网格（ADR-001 冲突 #8）。"""

    def test_eight_field_dur_emo_not_reported(self):
        """第 01 集有大量 1.2s 台词镜，W-10 不该报它们。"""
        out, _ = run_lint(ROOT / "照雪行40集分镜/第01集_分镜.txt", "--era", "古装")
        self.assertNotIn("W-10", out)

    def test_nine_field_odd_duration_is_reported(self):
        """九字段里写 1.2s 的『时长』字段，仍要报——那是排期量。"""
        import pathlib, tempfile
        d = pathlib.Path(tempfile.mkdtemp())
        p = d / "odd.md"
        p.write_text(
            "### 生成单元 01 ｜ 6.0 秒 ｜ 覆盖 镜头 1-3 ｜ 场 1-1 测试场\n\n"
            "[0.0-1.2] 镜头1｜固定机位 中景：人物站在门口\n"
            "[1.2-3.6] 镜头2｜固定机位 中景：人物转身\n"
            "[3.6-6.0] 镜头3｜固定机位 中景：人物离开\n\n"
            "全局约束：不换脸 / 不换衣 / 不跳场景 / 不丢道具\n",
            encoding="utf-8")
        out, _ = run_lint(p)
        self.assertIn("0.5 秒的整数倍", out)


class TestDialogueSpeaker(unittest.TestCase):
    """P-09：台词说话人必须是角色名，不能是表演提示。

    实测 41 处写成「完整台词 低喝（直述）：…」，模型读到这行不知道谁开口。
    名池来自本集参考图表 + 出场人物行——九字段稿没有别的地方能反推角色名。
    """

    def _write(self, sound, extra=""):
        import tempfile
        from pathlib import Path
        body = (
            "### 生成单元 01 ｜ 4.0 秒 ｜ 覆盖 镜头 1-2 ｜ 场 1-1 测试场\n"
            "参考：@图1 = 沈照｜@图2 = 刀疤脸\n\n"
            "镜头编号：1\n时长：2 秒（0-2）\n景别：近景\n运镜提示：固定\n"
            f"画面描述：雨幕里，沈照抬眼。{extra}\n音效：{sound}\n"
            "焦点：沈照抬眼\n衔接逻辑：承接\n情绪&节奏：紧绷\n\n"
            "镜头编号：2\n时长：2 秒（2-4）\n景别：中景\n运镜提示：横移\n"
            "画面描述：刀疤脸逼近。\n音效：环境音。\n"
            "焦点：刀疤脸逼近\n衔接逻辑：承接\n情绪&节奏：紧绷\n"
        )
        p = Path(tempfile.mkdtemp()) / "u.md"
        p.write_text(body, encoding="utf-8")
        return p

    def test_speaker_as_performance_note_is_blocked(self):
        out, code = run_lint(self._write('完整台词 低喝（直述）："别让他跑了"'))
        self.assertIn("台词说话人写成「低喝」", out)
        self.assertEqual(code, 1)

    def test_speaker_as_real_name_passes(self):
        out, code = run_lint(self._write('完整台词 刀疤脸（直述）："别让他跑了"'))
        self.assertNotIn("台词说话人写成", out)
        self.assertEqual(code, 0)

    def test_short_form_of_name_passes(self):
        """「沈照道（直述）」＝沈照说，剥掉尾缀应认出来。"""
        out, code = run_lint(self._write('完整台词 刀疤脸道（直述）："别让他跑了"'))
        self.assertNotIn("台词说话人写成", out)
        self.assertEqual(code, 0)


class TestDialoguePlacement(unittest.TestCase):
    """W-19 / W-20：台词该放音效字段，不该塞进画面描述。"""

    def _write(self, body, sound="环境音雨声。"):
        import tempfile
        from pathlib import Path
        text = (
            "### 生成单元 01 ｜ 4.0 秒 ｜ 覆盖 镜头 1-2 ｜ 场 1-1 测试场\n"
            "参考：@图1 = 沈照\n\n"
            "镜头编号：1\n时长：2 秒（0-2）\n景别：近景\n运镜提示：固定\n"
            f"画面描述：{body}\n音效：{sound}\n"
            "焦点：沈照抬眼\n衔接逻辑：承接\n情绪&节奏：紧绷\n\n"
            "镜头编号：2\n时长：2 秒（2-4）\n景别：中景\n运镜提示：横移\n"
            "画面描述：沈照低头。\n音效：环境音。\n"
            "焦点：沈照低头\n衔接逻辑：承接\n情绪&节奏：紧绷\n"
        )
        p = Path(tempfile.mkdtemp()) / "u.md"
        p.write_text(text, encoding="utf-8")
        return p

    def test_carrier_without_dialogue_warns(self):
        out, _ = run_lint(self._write("画面停在沈照身上，以口型、呼吸与眼神承载这句台词。"))
        self.assertIn("以口型承载台词", out)

    def test_dialogue_inside_description_warns(self):
        out, _ = run_lint(self._write('刀疤脸盯着沈照道："你姓沈，叫沈照。"'))
        self.assertIn("画面描述里夹带台词", out)


def _nine_field(shots, scene_heads=None, unit_tail=None, focus=None):
    """造一份九字段稿。shots = [(景别, 画面描述, 运镜, 音效)]；scene_heads = {镜序号: 场头行}。

    unit_tail 替换单元头第三段（默认「覆盖 镜头 1-n ｜ 场 1-1 测试场」）——
    场号在单元头尾部是现役 `.md` 稿的写法，要单独造得能改这一段。

    每镜固定 2 秒——这样「4 连」= 8s 仍在单元 4–15s 内，测的是景别连串，
    不会被 P-04 顺带拦下来（一条用例只该为一个规则变红）。
    """
    import tempfile
    from pathlib import Path
    n = len(shots)
    tail = unit_tail if unit_tail is not None else f"覆盖 镜头 1-{n} ｜ 场 1-1 测试场"
    foc = focus if focus is not None else ["沈照抬手"] * n
    lines = [f"### 生成单元 01 ｜ {n * 2.0:.1f} 秒 ｜ {tail}",
             "参考：@图1 = 沈照｜@图2 = 刀疤脸", ""]
    t = 0.0
    for i, (size, body, mv, sound) in enumerate(shots, 1):
        if scene_heads and i in scene_heads:
            lines += [scene_heads[i], ""]
        lines += [f"镜头编号：{i}", f"时长：2 秒（{t:g}-{t + 2:g}）",
                  f"景别：{size}", f"运镜提示：{mv}", f"画面描述：{body}",
                  f"音效：{sound}", f"焦点：{foc[i - 1]}", "衔接逻辑：承接",
                  "情绪&节奏：紧绷（2秒，中速推进）", ""]
        t += 2
    p = Path(tempfile.mkdtemp()) / "u.md"
    p.write_text("\n".join(lines), encoding="utf-8")
    return p


def _nine_multi(units):
    """造多单元九字段稿。units = [(场号串, 镜数)]，每镜 2 秒、全中景。

    用来测「场界从哪来」：单元头写场号是现役 `.md` 稿的唯一场界来源，
    单单元造法测不出「跨单元是否并段」。
    """
    import tempfile
    from pathlib import Path
    lines, n, t = [], 0, 0.0
    for no, (scene, cnt) in enumerate(units, 1):
        lines.append(f"### 生成单元 {no:02d} ｜ {cnt * 2.0:.1f} 秒 ｜ "
                     f"覆盖 镜头 {n + 1}-{n + cnt} ｜ 场 {scene}")
        lines.append("参考：@图1 = 沈照")
        lines.append("")
        for _ in range(cnt):
            n += 1
            lines += [f"镜头编号：{n}", f"时长：2 秒（{t:g}-{t + 2:g}）",
                      "景别：中景", "运镜提示：固定", "画面描述：沈照站着。",
                      "音效：雨声", "焦点：沈照抬手", "衔接逻辑：承接",
                      "情绪&节奏：紧绷（2秒，中速推进）", ""]
            t += 2
    p = Path(tempfile.mkdtemp()) / "m.md"
    p.write_text("\n".join(lines), encoding="utf-8")
    return p


class TestBodyLength(unittest.TestCase):
    """W-31：画面内容超 120 字（ADR-003 §5 的阈值，实测 4325 镜 P99=123）。"""

    def test_130_chars_warns(self):
        out, _ = run_lint(_nine_field([("中景", "沈" * 130, "固定", "雨声")] * 2))
        self.assertIn("超过 120 字", out)

    def test_100_chars_passes(self):
        out, _ = run_lint(_nine_field([("中景", "沈" * 100, "固定", "雨声")] * 2))
        self.assertNotIn("超过 120 字", out)

    def test_aggregator_source_prefix_is_exempt(self):
        """聚合器加的「原文：…｜」是对照物不是提示词，不能算进这一镜的字数。"""
        body = "原文：" + "沈" * 200 + "｜" + "沈" * 60
        out, _ = run_lint(_nine_field([("中景", body, "固定", "雨声")] * 2))
        self.assertNotIn("超过 120 字", out)


class TestSameSizeRun(unittest.TestCase):
    """W-32：同景别连串（其它档 >3 报，特写档 >2 报）。"""

    def test_four_medium_is_flagged(self):
        out, _ = run_lint(_nine_field([("中景", "沈照站着。", "固定", "雨声")] * 4))
        self.assertIn("连续 4 个中景", out)

    def test_three_medium_passes(self):
        """3 连是允许的：shot-grammar 说「忌超 3 镜」，第 4 个才违规。"""
        out, _ = run_lint(_nine_field([("中景", "沈照站着。", "固定", "雨声")] * 3))
        self.assertNotIn("连续 3 个中景", out)

    def test_three_closeups_is_flagged(self):
        """特写串收紧到 2：第 3 个特写就要插缓冲。"""
        out, _ = run_lint(_nine_field([("特写", "刀锋入画。", "固定", "金属声")] * 3))
        self.assertIn("连续 3 个特写", out)

    def test_two_closeups_passes(self):
        out, _ = run_lint(_nine_field([("特写", "刀锋入画。", "固定", "金属声")] * 2))
        self.assertNotIn("连续 2 个特写", out)

    def test_scene_head_breaks_the_run(self):
        """跨场不算连串：上场以中景收、下场以中景起，是两场的收尾与起手。"""
        shots = [("中景", "沈照站着。", "固定", "雨声")] * 4
        out, _ = run_lint(_nine_field(shots, scene_heads={3: "2-1 门外 夜 外"}))
        self.assertNotIn("连续 4 个中景", out)

    def test_over_shoulder_is_not_a_run(self):
        """正反打：近景A／近景B／近景A／近景B 每刀都换了人，不是「没换」。

        W-32 的原意是「同一个人被反复拍同一尺寸」。不带主体条件时，全剧最常见的
        合法写法（对切）会被报成缺陷——实测这一类占原命中的 65%。
        """
        out, _ = run_lint(_nine_field(
            [("近景", "a。", "固定", "雨声")] * 4,
            focus=["沈照", "刀疤脸", "沈照", "刀疤脸"]))
        self.assertNotIn("连续 4 个近景", out)

    def test_same_subject_still_flagged(self):
        """同一人被拍四刀近景，仍然要报——这是条件加对了，不是把规则关掉。"""
        out, _ = run_lint(_nine_field(
            [("近景", "a。", "固定", "雨声")] * 4, focus=["沈照"] * 4))
        self.assertIn("连续 4 个近景", out)

    def test_viewpoint_word_is_not_a_tier(self):
        """「主观镜头」是视角不是景别——它不能把前后两个近景连成一条串。"""
        shots = [("近景", "a。", "固定", "雨声"), ("近景", "b。", "固定", "雨声"),
                 ("主观镜头", "c。", "手持", "雨声"), ("近景", "d。", "固定", "雨声")]
        out, _ = run_lint(_nine_field(shots))
        self.assertNotIn("连续 3 个近景", out)

    def test_no_scene_info_is_disclosed(self):
        """既没场号也没场头行时，只能按单元各自成段——这件事必须印在报告里，不能静默降级。"""
        p = _nine_field([("中景", "沈照站着。", "固定", "雨声")] * 4)
        t = p.read_text(encoding="utf-8").split("\n")
        t[0] = "### 生成单元 01 ｜ 8.0 秒 ｜ 覆盖 镜头 1-4"        # 掐掉单元头里的场号
        p.write_text("\n".join(t), encoding="utf-8")
        out, _ = run_lint(p)
        self.assertIn("跨单元的连串未统计", out)
        self.assertIn("场数未统计", out)

    def test_unit_scene_change_breaks_the_run(self):
        """现役 40 集 `.md` 单元稿的写法：场号只写在单元头里，没有独立场头行。"""
        out, _ = run_lint(_nine_multi([("1-1 门外", 2), ("1-2 破庙内", 2)]))
        self.assertNotIn("连续 4 个中景", out)

    def test_same_scene_merges_across_units(self):
        """同一场跨单元要并起来数：观众看到的是连着 4 个中景，不会因为换了个生成单元就不断。"""
        out, _ = run_lint(_nine_multi([("1-1 门外", 2), ("1-1 门外", 2)]))
        self.assertIn("连续 4 个中景", out)


class TestKinshipOpen(unittest.TestCase):
    """W-33：台词开口叫称谓。"""

    def test_kinship_opening_warns(self):
        out, _ = run_lint(_nine_field([
            ("中景", "沈照站着。", "固定", '完整台词 沈照（直述）："大人，属下告退。"')] * 2))
        self.assertIn("台词开口叫称谓", out)

    def test_plain_opening_passes(self):
        out, _ = run_lint(_nine_field([
            ("中景", "沈照站着。", "固定", '完整台词 沈照（直述）："刀放下。"')] * 2))
        self.assertNotIn("台词开口叫称谓", out)

    def test_narration_with_kinship_passes(self):
        """叙述句里出现「娘」不是开口叫称谓——只看引号开头。"""
        out, _ = run_lint(_nine_field([
            ("中景", "他喊了声娘。", "固定", "环境音")] * 2))
        self.assertNotIn("台词开口叫称谓", out)


class TestSpeakerEmoTail(unittest.TestCase):
    """W-35：说话人粘了表演词（角色名后面挂「喝道/惨叫」）。"""

    def test_emo_tail_warns(self):
        out, _ = run_lint(_nine_field([
            ("中景", "沈照站着。", "固定", '完整台词 沈照喝道（直述）："刀放下。"')] * 2))
        self.assertIn("说话人写成「沈照喝道」", out)

    def test_neutral_say_verb_passes(self):
        """「X 道」是剧本传统简写（＝X 说），剥掉就对——不能报，否则 228 条噪音。"""
        out, _ = run_lint(_nine_field([
            ("中景", "沈照站着。", "固定", '完整台词 沈照道（直述）："刀放下。"')] * 2))
        self.assertNotIn("说话人写成", out)

    def test_plain_name_passes(self):
        out, _ = run_lint(_nine_field([
            ("中景", "沈照站着。", "固定", '完整台词 刀疤脸（直述）："刀放下。"')] * 2))
        self.assertNotIn("粘了表演词", out)


class TestFocusField(unittest.TestCase):
    """W-37：焦点写成参数说明（`焦点锁死、不做情绪化处理`）。"""

    def test_param_focus_warns(self):
        out, _ = run_lint(_nine_field(
            [("近景", "a。", "固定", "雨声")] * 2,
            focus=["焦点锁死、不做情绪化处理"] * 2))
        self.assertIn("这是生成参数，不是视觉落点", out)

    def test_real_focus_passes(self):
        out, _ = run_lint(_nine_field(
            [("近景", "a。", "固定", "雨声")] * 2, focus=["沈照握刀的手"] * 2))
        self.assertNotIn("这是生成参数", out)

    def test_param_with_subject_passes(self):
        """`焦点固定在沈照脸上`：参数只是附注，落点还在——报它就是误伤。"""
        out, _ = run_lint(_nine_field(
            [("近景", "a。", "固定", "雨声")] * 2, focus=["焦点固定在沈照脸上"] * 2))
        self.assertNotIn("这是生成参数", out)

    def test_dash_passes(self):
        """`—` 是 v2 明确允许的「本镜没有特定落点」，不是缺陷。"""
        out, _ = run_lint(_nine_field(
            [("近景", "a。", "固定", "雨声")] * 2, focus=["—"] * 2))
        self.assertNotIn("这是生成参数", out)


class TestParagraphNameDup(unittest.TestCase):
    """W-34：段落名重复（v2 段落表格稿才有段落名）。"""

    def _v2(self, name2):
        import tempfile
        from pathlib import Path
        head = ("# 样例\n\n> 版本：v2.2 ｜ 状态：定稿\n\n"
                "### 段落 01 ｜ 4.0 秒 ｜ 破庙对峙 ｜ 覆盖 镜头 1–2\n"
                "▸ 场景：破庙内\n▸ 人物：沈照\n▸ 参考：@图1 = 沈照\n\n"
                "| 镜号 | 景别·视角 | 运镜 | 画面内容 | 音效·台词 | 时长 | 光影氛围 | 焦点 | 情绪 | 衔接·剪辑 |\n"
                "|:-:|:--|:--|:--|:--|:-:|:--|:--|:--|:--|\n"
                "| 1 | 中景／平视 | 固定机位 | 沈照站着 | 环境音 | 2.0 | 火光 | 沈照 | 张力7 / 中速 | 承接 |\n"
                "| 2 | 近景／平视 | 固定机位 | 沈照低头 | 环境音 | 2.0 | 火光 | 沈照 | 张力7 / 中速 | 承接 |\n\n")
        tail = (f"### 段落 02 ｜ 4.0 秒 ｜ {name2} ｜ 覆盖 镜头 3–4\n"
                "▸ 场景：破庙内\n▸ 人物：沈照\n▸ 参考：@图1 = 沈照\n\n"
                "| 镜号 | 景别·视角 | 运镜 | 画面内容 | 音效·台词 | 时长 | 光影氛围 | 焦点 | 情绪 | 衔接·剪辑 |\n"
                "|:-:|:--|:--|:--|:--|:-:|:--|:--|:--|:--|\n"
                "| 3 | 中景／平视 | 固定机位 | 沈照抬眼 | 环境音 | 2.0 | 火光 | 沈照 | 张力8 / 中速 | 承接 |\n"
                "| 4 | 近景／平视 | 固定机位 | 沈照握刀 | 环境音 | 2.0 | 火光 | 沈照 | 张力8 / 中速 | 承接 |\n")
        p = Path(tempfile.mkdtemp()) / "v2.md"
        p.write_text(head + tail, encoding="utf-8")
        return p

    def test_same_name_warns(self):
        out, _ = run_lint(self._v2("破庙对峙"))
        self.assertIn("段落名「破庙对峙」在本集出现 2 次", out)

    def test_different_names_pass(self):
        out, _ = run_lint(self._v2("刀锋入鞘"))
        self.assertNotIn("段落名", out)


class TestSceneCount(unittest.TestCase):
    """W-36：每集场数上限 4（`script-to-shot.md`「每集场景转换 ≤3 次」）。"""

    @staticmethod
    def _doc(n_scenes):
        """每场 1 镜、每镜 2 秒——单元时长 2n 落在 4–15s 内，不惊动 P-04。"""
        shots = [("中景", f"第{i}场，沈照站着。", "固定", "雨声") for i in range(1, n_scenes + 1)]
        heads = {i: f"1-{i} 场景{i} 夜 内" for i in range(1, n_scenes + 1)}
        return _nine_field(shots, scene_heads=heads)

    def test_five_scenes_warns(self):
        out, _ = run_lint(self._doc(5))
        self.assertIn("本集 5 场（上限 4）", out)

    def test_four_scenes_passes(self):
        """4 场是 P97 水位（40 集里只有 3 集到 4 场）——到 4 不算错，第 5 场才问。"""
        out, _ = run_lint(self._doc(4))
        self.assertNotIn("上限 4", out)

    def test_unit_scene_count_warns(self):
        """现役 `.md` 稿没有独立场头行，场数只能从单元头尾部数。"""
        out, _ = run_lint(_nine_multi([(f"1-{i} 场景{i}", 2) for i in range(1, 6)]))
        self.assertIn("本集 5 场（上限 4）", out)

    def test_scenes_arg_is_not_the_scene_count(self):
        """`--scenes` 是镜号区间，不是场数——给了 1 个区间不能把 5 场盖成 1 场。"""
        out, _ = run_lint(self._doc(5), "--scenes", "1-1:1-5")
        self.assertIn("本集 5 场（上限 4）", out)


class TestDialogueSpeedDual(unittest.TestCase):
    """W-23 双档语速（2026-11-14 主理人裁决：正常 4 字/秒、快念 6 字/秒）。

    裁决原文口径：本地闸门保持通用保守（正常档照样报），但消息分两档——
    连快念都塞不下才是必须修，快念可容只是提示。**触发并集与旧单档完全一致**
    （旧 words>20 ∪ dur<need4 ＝ 新 words>30 ∪ dur<need6 ∪ dur<need4 ∪ words>20，
    因 words>30 ⊃ words>20、dur<need6 ⊃ dur<need4）——所以 40 集计数不变（103），
    golden 不动（ep8 无 W-23）。
    """

    def _doc(self, words, dur):
        import tempfile
        from pathlib import Path
        line = "字" * words
        body = [f"### 生成单元 01 ｜ {dur:.1f} 秒 ｜ 覆盖 镜头 1-1 ｜ 场 1-1 测试场",
                "参考：@图1 = 沈照", "",
                "镜头编号：1", f"时长：{dur:g} 秒（0-{dur:g}）",
                "景别：中景", "运镜提示：固定", "画面描述：沈照站着说话。",
                f"音效：完整台词 沈照（直述）：\"{line}\"", "焦点：沈照",
                "衔接逻辑：承接", "情绪&节奏：紧绷", ""]
        p = Path(tempfile.mkdtemp()) / "s.md"
        p.write_text("\n".join(body), encoding="utf-8")
        return p

    def test_fast_unfit_is_hard(self):
        """9 字塞 1.0s：快念需 1.5s 塞不下 → 硬档「连快念都念不完」。"""
        out, _ = run_lint(self._doc(9, 1.0))
        self.assertIn("连快念都念不完", out)
        self.assertIn("必须拆成多镜", out)

    def test_over_30_words_is_hard_cap(self):
        """35 字（快念口径 6×5=30 已超）：即使镜长够也报硬档超 5 秒。"""
        out, _ = run_lint(self._doc(35, 10.0))
        self.assertIn("快念口径 6 字/秒 × 5 秒 = 30 字", out)

    def test_normal_unfit_fast_fit_is_soft(self):
        """9 字塞 1.5s：正常需 2.2s、快念 1.5s 可容 → 软档给快念出口。"""
        out, _ = run_lint(self._doc(9, 1.5))
        self.assertIn("快念 6 字/秒可容", out)
        self.assertIn("写明快念", out)
        self.assertNotIn("连快念都念不完", out)

    def test_20_to_30_words_soft_cap(self):
        """25 字镜长 8s：正常档塞得下但按正常口径超 5 秒 → 软档超时提示。"""
        out, _ = run_lint(self._doc(25, 8.0))
        self.assertIn("按正常口径已超 5 秒", out)
        self.assertIn("快念 6 字/秒可容", out)

    def test_comfortable_not_reported(self):
        """8 字 2.0s：正常档刚好可容 → 不报。"""
        out, _ = run_lint(self._doc(8, 2.0))
        self.assertNotIn("W-23", out)


class TestEyePoison(unittest.TestCase):
    """W-39：眼部毒词（r33 从专家包收编的 F-01 闸门，r34 实装成机检）。

    为什么不能当措辞问题放过：「眼眶泛红」不是抽象，它明确要求渲染眼球表面——
    模型做不到中间态，只给整体充血或高光，出片就是红眼圈/玻璃眼。而这一条
    40 集只命中 1 处（第 12 集「脸上满是烟灰，眼眶泛红」），所以只做提示级。
    """

    def test_poison_word_is_reported(self):
        out, code = run_lint(_nine_field([("中景", "她眼眶泛红，死死攥着刀。", "固定", "雨声")] * 2))
        self.assertIn("眼部毒词「眼眶泛红」", out)
        self.assertEqual(code, 0, "提示级，不该阻断")

    def test_concrete_physiology_passes(self):
        """L1–L4 的落点是合法写法，不能报。"""
        out, _ = run_lint(_nine_field(
            [("中景", "眼白布满血丝，下眼睑发红；睫毛成束，眨眼后未干。", "固定", "雨声")] * 2))
        self.assertNotIn("眼部毒词", out)

    def test_synonym_poison_still_reported(self):
        """「热泪盈眶」「眼睛里含着泪」都是同一类：换成同义毒词不算改好。"""
        out, _ = run_lint(_nine_field([("特写", "热泪盈眶。", "固定", "雨声")] * 2))
        self.assertIn("热泪盈眶", out)

    def test_related_script_quote_is_exempt(self):
        """关联剧本行是引文：剧本原文里的「眼眶泛红」不能报，也不能改。"""
        import tempfile
        from pathlib import Path
        body = ['### 生成单元 01 ｜ 4.0 秒 ｜ 覆盖 镜头 1-2 ｜ 场 1-1 测试场',
                '参考：@图1 = 沈照', '']
        for n in (1, 2):
            body += [f'镜头编号：{n}', f'时长：2 秒（{(n - 1) * 2}-{n * 2}）',
                     '景别：中景', '运镜提示：固定',
                     '关联剧本 (Related Script)：她脸上满是烟灰，眼眶泛红。',
                     '画面描述：雪粒斜织，她抬手抹了把脸。',
                     '音效：风声', '焦点：沈照的手', '衔接逻辑：承接',
                     '情绪&节奏：紧绷（2秒）', '']
        p = Path(tempfile.mkdtemp()) / 'u.md'
        p.write_text('\n'.join(body), encoding='utf-8')
        out, _ = run_lint(p)
        self.assertNotIn('眼部毒词', out)


class TestSameSetupCut(unittest.TestCase):
    """W-40：同 setup 连切（同一说话人＋同景别＋同运镜）。

    为什么不能当风格偏好放过：两刀切出来的画面三项全同，观众看到的是同一个镜头
    抖了一下——这是跳切，不是换镜头；而 W-32 只数景别重复（第 4 个才报），
    管不了「只换台词、不换画面」的两连。八字段稿里同 setup 相邻每集几十对，
    换说话人的都是合法正反打，所以只报同说话人、且定位提示级：40 集命中 4 处。
    """

    def test_same_setup_pair_reported(self):
        """同说话人＋近景＋同运镜（动机不同也算同 setup）：报，且不阻断。"""
        out, code = run_lint(_nine_field([
            ("近景", "沈照盯着门外。", "短距推入面部后收住，焦点锁眼（动机：逼迫）",
             '完整台词 沈照（直述）："我们走"'),
            ("近景", "沈照攥紧刀柄。", "短距推入面部后收住，焦点锁眼（动机：锁定）",
             '完整台词 沈照（直述）："现在就走"'),
        ]))
        self.assertIn("同一 setup", out)
        self.assertEqual(code, 0, "提示级，不该阻断")

    def test_reverse_shot_passes(self):
        """正反打：同景别同运镜但换说话人——角度可能不同，不报。"""
        out, _ = run_lint(_nine_field([
            ("近景", "沈照盯着门外。", "短距推入面部后收住，焦点锁眼",
             '完整台词 沈照（直述）："我们走"'),
            ("近景", "沈青松抬眼。", "短距推入面部后收住，焦点锁眼",
             '完整台词 沈青松（直述）："去哪儿"'),
        ]))
        self.assertNotIn("同一 setup", out)

    def test_different_size_passes(self):
        """换了景别就不是同一 setup：近景→特写是正常的推进。"""
        out, _ = run_lint(_nine_field([
            ("近景", "沈照盯着门外。", "短距推入面部后收住，焦点锁眼",
             '完整台词 沈照（直述）："我们走"'),
            ("特写", "沈照攥紧刀柄。", "短距推入面部后收住，焦点锁眼",
             '完整台词 沈照（直述）："现在就走"'),
        ]))
        self.assertNotIn("同一 setup", out)

    def test_different_move_passes(self):
        """同景别同说话人但运镜不同：切点变了，不报。"""
        out, _ = run_lint(_nine_field([
            ("近景", "沈照盯着门外。", "短距推入面部后收住，焦点锁眼",
             '完整台词 沈照（直述）："我们走"'),
            ("近景", "沈照攥紧刀柄。", "手持微晃（动机：怒意震荡）",
             '完整台词 沈照（直述）："现在就走"'),
        ]))
        self.assertNotIn("同一 setup", out)

    def test_no_dialogue_passes(self):
        """无台词的两镜同 setup 不算「一句台词一镜」：空镜连切可能是刻意的静场。"""
        out, _ = run_lint(_nine_field([
            ("近景", "沈照盯着门外。", "短距推入面部后收住，焦点锁眼", "雨声"),
            ("近景", "沈照攥紧刀柄。", "短距推入面部后收住，焦点锁眼", "雨声"),
        ]))
        self.assertNotIn("同一 setup", out)


if __name__ == "__main__":
    unittest.main()
