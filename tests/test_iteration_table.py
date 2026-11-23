"""G6 迭代表体检闸自身的回归测试。

守两件事：①干净表必须放过（零误报）②「表脱节」的每一种形态必须抓住，
含「已完成却没报告」「报告文件不存在」「多头进行中」「当前轮次无记录」。
最后一条用真实主控表跑，表一旦写坏 V1 立刻红。
"""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "tools" / "check_iteration_table.py"

TEMPLATE = """# 长期自我迭代主控表

| 项 | 内容 |
|:--|:--|
| 当前轮次 | {current} |

## 3. 阶段与任务主表

| ID | 任务 | 状态 | 证据 |
|:--|:--|:--|:--|
{tasks}

## 4. 轮次记录

| 轮次 | 日期 | 报告 |
|:--|:--|:--|
{rounds}
"""

DONE_TASK = "| 0-1 | 已做完的事 | 已完成 | `work/self-iteration/r1.md` |"
R1_ROUND = "| r1 | 2026-11-18 | `work/self-iteration/r1.md` |"


def run(root, table=None):
    cmd = [sys.executable, str(SCRIPT), "--root", str(root)]
    if table is not None:
        cmd += ["--table", str(table)]
    # 入口钉 UTF-8（tools/_console），父进程按 UTF-8 解，否则 GBK 解码崩。
    return subprocess.run(cmd, capture_output=True, text=True,
                          encoding="utf-8", errors="replace")


def make_env(current="r1", tasks=None, rounds=None, with_report=True):
    tmp = tempfile.TemporaryDirectory()
    root = Path(tmp.name)
    (root / "docs").mkdir()
    (root / "work" / "self-iteration").mkdir(parents=True)
    if with_report:
        (root / "work" / "self-iteration" / "r1.md").write_text("# r1\n", encoding="utf-8")
    text = TEMPLATE.format(current=current,
                           tasks=tasks if tasks is not None else DONE_TASK,
                           rounds=rounds if rounds is not None else R1_ROUND)
    table = root / "docs" / "self-iteration-table.md"
    table.write_text(text, encoding="utf-8")
    return tmp, root, table


class TestIterationTable(unittest.TestCase):
    def test_clean_table_passes(self):
        tmp, root, table = make_env()
        with tmp:
            r = run(root, table)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("迭代表通过", r.stdout)

    def test_completed_without_evidence_caught(self):
        tmp, root, table = make_env(tasks="| 0-1 | 没证据 | 已完成 | — |")
        with tmp:
            r = run(root, table)
            self.assertEqual(r.returncode, 1, r.stdout)
            self.assertIn("NO-EVIDENCE", r.stdout)

    def test_missing_evidence_file_caught(self):
        tmp, root, table = make_env(
            tasks="| 0-1 | 指向不存在 | 已完成 | `work/self-iteration/nope.md` |")
        with tmp:
            r = run(root, table)
            self.assertEqual(r.returncode, 1, r.stdout)
            self.assertIn("MISSING", r.stdout)

    def test_two_in_progress_caught(self):
        tasks = ("| 0-1 | 甲 | 进行中 | — |\n"
                 "| 0-2 | 乙 | 进行中 | — |")
        tmp, root, table = make_env(tasks=tasks)
        with tmp:
            r = run(root, table)
            self.assertEqual(r.returncode, 1, r.stdout)
            self.assertIn("MULTI-INPROGRESS", r.stdout)

    def test_bad_status_caught(self):
        tmp, root, table = make_env(tasks="| 0-1 | 乱写 | 差不多做完 | — |")
        with tmp:
            r = run(root, table)
            self.assertEqual(r.returncode, 1, r.stdout)
            self.assertIn("BAD-STATUS", r.stdout)

    def test_current_round_without_record_caught(self):
        tmp, root, table = make_env(current="r9")
        with tmp:
            r = run(root, table)
            self.assertEqual(r.returncode, 1, r.stdout)
            self.assertIn("NO-ROUND", r.stdout)

    def test_round_report_missing_caught(self):
        tmp, root, table = make_env(
            rounds="| r1 | 2026-11-18 | `work/self-iteration/gone.md` |")
        with tmp:
            r = run(root, table)
            self.assertEqual(r.returncode, 1, r.stdout)
            self.assertIn("MISSING", r.stdout)

    def test_duplicate_ids_and_rounds_caught(self):
        tmp, root, table = make_env(
            tasks=DONE_TASK + "\n" + DONE_TASK,
            rounds=R1_ROUND + "\n" + R1_ROUND)
        with tmp:
            r = run(root, table)
            self.assertEqual(r.returncode, 1, r.stdout)
            self.assertIn("DUP-ID", r.stdout)
            self.assertIn("DUP-ROUND", r.stdout)

    def test_table_missing_is_exit2(self):
        with tempfile.TemporaryDirectory() as d:
            r = run(d, Path(d) / "none.md")
            self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
            self.assertIn("没查成", r.stderr)

    def test_missing_section_is_exit2(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            table = root / "t.md"
            table.write_text("# 只有标题\n\n| 当前轮次 | r1 |\n", encoding="utf-8")
            r = run(root, table)
            self.assertEqual(r.returncode, 2, r.stdout + r.stderr)

    def test_real_table_passes(self):
        """真实主控表必须通过——表写坏了 V1 立刻红。"""
        r = subprocess.run([sys.executable, str(SCRIPT)], capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("迭代表通过", r.stdout)


if __name__ == "__main__":
    unittest.main()
