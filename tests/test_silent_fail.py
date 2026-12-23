"""静默失败防线：这些用例守的是「没查」与「查过且合格」必须长得不一样。

每一条都对应一个真实踩到的形态——不是假想的：
`--only` 收窄后照样印全绿、GBK 稿被读成空壳后报「格式不符」、`.docx` 当文本读
导致 9 项假「台词不存在」、全批解析失败仍退出 0、空目录审计「通过」……

写法上统一走**子进程**：验的是命令行真实行为（输出 + 退出码），
不是内部函数。函数级用例只用在没有 CLI 入口的判据上（如 suggest）。
"""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from _util import ZHAO  # noqa: E402
S = ROOT / "skills/cinematic-storyboard-prompt/scripts"
BOARD = ZHAO
V3 = BOARD / "v3-第8集_九字段.md"
PY = sys.executable


def run(script, *args):
    p = subprocess.run([PY, str(S / script), *map(str, args)],
                       capture_output=True, text=True, encoding="utf-8",
                       errors="replace")
    return (p.stdout or "") + (p.stderr or ""), p.returncode


def tmpdir():
    return Path(tempfile.mkdtemp(prefix="silent_"))


FIELD8 = """第8集
8-1 破庙 夜外
镜头编号 (Shot No.)：Shot 1
景别：全景
画面描述：沈照拔刀，刀光扫过供桌。
情绪 & 节奏：紧绷（2.5秒）
"""


class TestEncodingNotSilentlyDropped(unittest.TestCase):
    """GBK 稿必须读得出来；读不出来也要说「编码不对」，不能报「格式不符」。"""

    def test_gbk_eight_field_parses(self):
        d = tmpdir()
        f = d / "ep8_gbk.txt"
        f.write_bytes(FIELD8.encode("gbk"))
        out, rc = run("storyboard_lint.py", f)
        self.assertIn("1 个镜头", out,
                      "GBK 稿被当成空壳了：errors=ignore/replace 会静默丢掉汉字")
        self.assertEqual(rc, 0, out)

    def test_binary_garbage_fails_loudly(self):
        d = tmpdir()
        f = d / "bin.txt"
        f.write_bytes(b"\x89PNG\r\n\x1a\n" + bytes(range(256)) * 4)
        out, rc = run("storyboard_lint.py", f)
        self.assertEqual(rc, 2, out)
        self.assertIn("编码", out)


class TestNarrowedScopeIsDisclosed(unittest.TestCase):
    """`--only` / `--skip` 收窄了范围，「0 项」就必须跟着收窄。"""

    def test_only_prints_scope_and_marks_summary(self):
        # 33 = 当前规则总数（2026-11-09 加 W-23 后由 32 变 33）。
        # 这里的数字随规则数变化，增删规则要同步改——它守的是「收窄必须披露」，
        # 不是「总数必须是某个值」。
        out, rc = run("storyboard_lint.py", V3, "--only", "W-01")
        # 只断言「1 条被跑 + 收窄声明」，不写死总数：总数随规则增长，
        # 写死会让每次加规则都红一次，而红的原因跟被测语义（收窄要披露）无关。
        self.assertRegex(out, r"运行范围：1/\d+ 条规则")
        # 断言的是「必须声明哪些没跑」，不是「一共 32 条」——
        # 写死总数会让每次加规则都红一次，红的原因还跟被测语义无关。
        self.assertRegex(out, r"未执行 \d+ 条")
        self.assertIn("0 项（仅 1 条规则）", out)
        self.assertEqual(rc, 0, out)

    def test_skip_prints_scope(self):
        out, _ = run("storyboard_lint.py", V3, "--skip", "W-14")
        self.assertIn("未执行 1 条：W-14", out)

    def test_unknown_rule_code_is_an_error(self):
        out, rc = run("storyboard_lint.py", V3, "--only", "W-99")
        self.assertEqual(rc, 2, "拼错规则号 = 一条都没跑，不能退出码 0")
        self.assertIn("未知规则号", out)


class TestScenesCoverage(unittest.TestCase):
    """`--scenes` 没盖住全部镜头时，P-07 对没盖到的那部分等于没跑。"""

    def test_partial_scenes_reports_gap(self):
        out, _ = run("storyboard_lint.py", V3, "--scenes", "8-1:1-26")
        self.assertIn("只覆盖 26/96 镜", out)
        self.assertIn("未执行 P-07", out)

    def test_full_scenes_has_no_gap(self):
        out, _ = run("storyboard_lint.py", V3, "--scenes", "8-1:1-26,8-2:27-96")
        self.assertNotIn("只覆盖", out)

    def test_malformed_scenes_is_a_problem_not_a_traceback(self):
        out, rc = run("storyboard_lint.py", V3, "--scenes", "8-1")
        self.assertEqual(rc, 1, out)
        self.assertIn("--scenes 写法不对", out)
        self.assertNotIn("Traceback", out)


class TestBatchDisclosesSkips(unittest.TestCase):
    """批量口径最危险的是「少了几集没人知道」。"""

    def test_unparsed_episode_is_listed_and_fails(self):
        d = tmpdir()
        (d / "第01集_分镜.txt").write_bytes(
            (BOARD / "第01集_分镜.txt").read_bytes())
        (d / "第99集_分镜.txt").write_text("第99集\n\n什么也没有\n", encoding="utf-8")
        out, rc = run("storyboard_lint.py", "--batch", d)
        self.assertIn("未纳入统计", out)
        self.assertIn("第99集_分镜.txt", out)
        self.assertEqual(rc, 2, "有文件没解析出来，不能报 0（那等于「没查完＝通过」）")

    def test_json_carries_skipped(self):
        d = tmpdir()
        (d / "第99集_分镜.txt").write_text("第99集\n\n空\n", encoding="utf-8")
        out, rc = run("storyboard_lint.py", "--batch", d, "--format", "json")
        self.assertEqual(rc, 2, out)
        self.assertIn("skipped", out)


class TestBatchFormMd(unittest.TestCase):
    """`--form md`（九字段稿批量）与它最容易踩的坑：**备份目录同名同集号**。

    `照雪行40集分镜/_备份-引证清理-20261109/` 里躺着整套 40 份 `第NN集_单元稿.md`，
    而 `_` 的排序在 `生成稿` 之前——按路径取第一个就会静默拿旧稿的数字，
    报告里一个字都看不出差别。所以：备份不进候选，且**排除这件事必须披露**。
    """

    def test_collect_md_skips_backup_and_prefers_live(self):
        d = tmpdir()
        (d / "生成稿").mkdir()
        (d / "_备份-引证清理").mkdir()
        src = (BOARD / "生成稿/第01集_单元稿.md").read_text(encoding="utf-8")
        (d / "生成稿/第01集_单元稿.md").write_text(src, encoding="utf-8")
        (d / "_备份-引证清理/第01集_单元稿.md").write_text(src, encoding="utf-8")

        sys.path.insert(0, str(S))
        from lintlib.batch import _collect_md
        files, notes = _collect_md(str(d))
        self.assertEqual(len(files), 1, files)
        self.assertIn("生成稿", files[0], "应当取现役那一份，不是备份")
        self.assertTrue(any("备份" in w for _, w in notes), f"排除备份必须披露：{notes}")

    def test_form_md_discloses_the_backup_dir(self):
        d = tmpdir()
        (d / "生成稿").mkdir()
        (d / "_备份-引证清理").mkdir()
        src = (BOARD / "生成稿/第01集_单元稿.md").read_text(encoding="utf-8")
        (d / "生成稿/第01集_单元稿.md").write_text(src, encoding="utf-8")
        (d / "_备份-引证清理/第01集_单元稿.md").write_text(src, encoding="utf-8")
        out, _ = run("storyboard_lint.py", "--batch", d, "--form", "md")
        self.assertIn("_备份-引证清理", out)
        self.assertIn("备份/归档目录", out)

    def test_form_md_without_md_files_exits_2(self):
        """目录里只有八字段 .txt 时，`--form md` 必须报「没找到」并退 2，不能空转成功。"""
        d = tmpdir()
        (d / "第01集_分镜.txt").write_bytes((BOARD / "第01集_分镜.txt").read_bytes())
        out, rc = run("storyboard_lint.py", "--batch", d, "--form", "md")
        self.assertEqual(rc, 2, out)
        self.assertIn("没有找到", out)
        self.assertIn(".txt", out, "要说清「八字段稿不在本批口径内」")

    def test_default_form_still_txt(self):
        """不加 `--form` 时口径必须还是八字段（旧数字不能因为新开关而变）。"""
        out, _ = run("storyboard_lint.py", "--batch", BOARD)
        self.assertIn("八字段 .txt（镜头级工作稿）", out)


class TestAuditorsRefuseEmptyInput(unittest.TestCase):
    """「一集都没对上」不能算通过。"""

    def test_continuity_batch_all_fail_exits_nonzero(self):
        d = tmpdir()
        for i in (1, 2):
            (d / f"第{i:02d}集_单元稿.md").write_text(f"# 第{i}集 单元稿\n\n空\n",
                                                     encoding="utf-8")
        out, rc = run("audit_continuity.py", d, "--batch")
        self.assertEqual(rc, 2, out)
        self.assertIn("没解析出来", out)

    def test_source_logic_unknown_episode(self):
        d = tmpdir()
        f = d / "script.txt"
        f.write_text("第1集\n1-1 破庙 夜外\n△ 沈照拔刀。\n", encoding="utf-8")
        out, rc = run("audit_source_logic.py", "--script", f, "--ep", "99")
        self.assertEqual(rc, 2, out)
        self.assertIn("没有第99集", out)

    def test_fidelity_empty_script_stops(self):
        d = tmpdir()
        f = d / "empty.txt"
        f.write_text("", encoding="utf-8")
        out, rc = run("audit_fidelity.py", "--script", f, "--board", BOARD)
        self.assertEqual(rc, 2, out)
        self.assertIn("0 场", out)
        self.assertNotIn("台词不存在", out, "零数据下不许继续产出比对结论")

    def test_emotion_batch_reports_skipped(self):
        d = tmpdir()
        (d / "第01集_单元稿.md").write_text(
            "### 生成单元 01 ｜ 6.0 秒 ｜ 覆盖 镜头 1-3 ｜ 场 1-1 破庙\n\n"
            + "\n".join(f"镜头编号：{i}\n时长：2 秒（{2*(i-1)}-{2*i}）\n"
                        f"景别：中景\n运镜提示：固定\n画面描述：沈照站着。"
                        for i in (1, 2, 3)) + "\n", encoding="utf-8")
        (d / "第99集_单元稿.md").write_text("# 第99集\n\n空\n", encoding="utf-8")
        out, rc = run("emotion_curve.py", d, "--batch")
        self.assertEqual(rc, 2, out)
        self.assertIn("未纳入统计", out)
        self.assertIn("第99集_单元稿.md", out)


class TestAggregateRefusesEmpty(unittest.TestCase):
    def test_check_flags_zero_shot_episode(self):
        d = tmpdir()
        f = d / "第91集_分镜.txt"
        f.write_text("第91集\n\n空\n", encoding="utf-8")
        out, rc = run("aggregate_units.py", "--check", d)
        self.assertNotEqual(rc, 0, "一集都没解析出来，退出码不能是 0")
        self.assertIn("解析出 0 场", out)

    def test_emit_refuses_zero_unit_episode(self):
        d = tmpdir()
        (d / "第91集_分镜.txt").write_text("第91集\n\n空\n", encoding="utf-8")
        out, rc = run("aggregate_units.py", "--emit", d, "--out", d / "out")
        self.assertEqual(rc, 2, out)
        self.assertIn("拒绝出稿", out)
        self.assertNotIn("Traceback", out, "拒绝要给出理由，不能靠崩栈")

    def test_audit_empty_dir_is_not_a_pass(self):
        d = tmpdir()
        (d / "out").mkdir()
        out, rc = run("aggregate_units.py", "--audit", d / "out")
        self.assertEqual(rc, 2, out)
        self.assertIn("无对象", out)
        self.assertNotIn("✅", out)

    def test_emit_without_refs_does_not_crash(self):
        """没给 --refs 时参考行应出占位符，而不是 TypeError。"""
        d = tmpdir()
        (d / "第01集_分镜.txt").write_bytes(
            (BOARD / "第01集_分镜.txt").read_bytes())
        out, rc = run("aggregate_units.py", "--emit", d, "--out", d / "out")
        self.assertNotIn("Traceback", out)
        self.assertEqual(rc, 0, out)


class TestAssetSuggest(unittest.TestCase):
    def test_unknown_sizes_are_not_treated_as_same(self):
        """尺寸读不出（webp）时，多个版本不能被当成「同图不同编码」自动定版。"""
        sys.path.insert(0, str(S))
        import asset_index as AI
        hits = [("角色", "人物/角色/甲.webp", None, 900),
                ("角色", "人物/角色/甲_alt.webp", None, 1200)]
        idx, why = AI.suggest(hits)
        self.assertIsNone(idx, "全 None 不等于「同尺寸」，自动定版会挂错画面")
        self.assertIn("尺寸读不出", why)


if __name__ == "__main__":
    unittest.main()
