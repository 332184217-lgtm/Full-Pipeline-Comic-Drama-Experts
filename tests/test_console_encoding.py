"""控制台编码防线：Windows 默认 GBK 时，整条工具链不能崩在第一行输出上。

真实踩到的形态：`D:\\指令库` 的 shell 代码页是 cp936，脚本打的 `✅`/`⚠️`/`❌`
一个都编不出来，在第一行状态输出处 `UnicodeEncodeError` 崩掉——交接文档 §13
的 V1 一次挂 81 条，**全是这一个根因**，症状却长得像「稿子有问题」；
V2 更是直接崩，被误读成「规则索引漂移」。

守两件事：
1. **每个 CLI 入口第一句把 stdout/stderr 钉成 UTF-8**（`_shared.force_utf8_stdout`），
   GBK 控制台上照样打得出状态符号；
2. **别把兜底删掉**——所以跨两个实现包（`lintlib` 报告 / `agglib` 聚合器）
   和两个流（stdout 的 ✅⚠️ / stderr 的 ❌）各验一遍。

写法上故意把子进程的输出编码设成 GBK：只有入口真 reconfigure 过，
才可能既不崩、又吐得出完整的 UTF-8 文本（按 UTF-8 解码不出现替换字）。
"""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
S = ROOT / "skills/cinematic-storyboard-prompt/scripts"
PY = sys.executable


def run_gbk(script, *args):
    """在「输出编码 = GBK」的子进程里跑一个脚本，返回 CompletedProcess。

    显式清掉 `PYTHONUTF8`：靠 `PYTHONUTF8=1` 绕过这个坑，等于在测
    「环境变量修好了」，测不出脚本自身有没有兜底。
    """
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "gbk"
    env.pop("PYTHONUTF8", None)
    return subprocess.run([PY, str(S / script), *map(str, args)],
                          capture_output=True, text=True, encoding="utf-8",
                          errors="replace", env=env, cwd=str(ROOT))


class TestGbkConsole(unittest.TestCase):
    def assertNoCrash(self, p, label):
        self.assertNotIn("UnicodeEncodeError", p.stderr or "",
                         f"{label}：在 GBK 控制台上编不出输出，入口没兜住")
        self.assertNotIn("Traceback", p.stderr or "",
                         f"{label}：子进程崩了\n{p.stderr}")

    def test_rule_index_check_survives_gbk(self):
        """检查类命令的 `✅` 必须打得出来，退出码还得是 0。"""
        p = run_gbk("gen_rule_index.py", "--check")
        self.assertNoCrash(p, "gen_rule_index --check")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("✅", p.stdout)
        self.assertNotIn("\ufffd", p.stdout)

    def test_lint_report_survives_gbk(self):
        """lint 报告里的 `✅` 与 `⚠️` 都要活着穿过 GBK 控制台。"""
        p = run_gbk("storyboard_lint.py", "work/_ep8_v2.2.txt", "--era", "古装")
        self.assertNoCrash(p, "storyboard_lint ep8")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("✅", p.stdout)
        self.assertIn("⚠️", p.stdout)
        self.assertNotIn("\ufffd", p.stdout)

    def test_stderr_emoji_survives_gbk(self):
        """报错路径走的是 stderr，也得钉成 UTF-8——两个流都要兜。"""
        missing = Path(tempfile.mkdtemp()) / "missing"
        p = run_gbk("aggregate_units.py", "--audit", missing)
        self.assertNoCrash(p, "aggregate_units --audit")
        self.assertEqual(p.returncode, 2, "找不到目录必须退 2，不能退化成 0")
        self.assertIn("❌", p.stderr)
        self.assertNotIn("\ufffd", p.stderr)


TOOLS = ROOT / "tools"
# 闸脚本的命名约定：`check_*.py` 与 `clean_corpus.py`。新增闸照此命名即自动纳入守线。
GATE_GLOBS = ("check_*.py", "clean_corpus.py")


def gate_scripts():
    found = []
    for pat in GATE_GLOBS:
        found.extend(sorted(TOOLS.glob(pat)))
    return found


def run_gbk_tools(name, *args):
    """在「输出编码 = GBK、且没有 PYTHONUTF8」的子进程里跑一个 tools 闸。"""
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "gbk"
    env.pop("PYTHONUTF8", None)
    return subprocess.run([PY, str(TOOLS / name), *map(str, args)],
                          capture_output=True, text=True, encoding="utf-8",
                          errors="replace", env=env, cwd=str(ROOT))


class TestToolsGatesSurviveGbk(unittest.TestCase):
    """`tools/` 的闸也必须自己兜 GBK 控制台——不能靠 `PYTHONUTF8=1`。

    r34 前这 5 个入口没接兜底（技能层 12 个入口 r11 就接了，`tools/` 漏了），
    于是整套验收命令要先 export 两个环境变量；换台机器、换个 shell 就重踩一遍
    （V1 曾因此一次挂 30 条，症状却像「稿子有问题」）。

    这两条守的是「那两个环境变量不再必要」：行为上一个字节都不许崩，
    结构上新闸不许漏。**不要把兜底改回「靠环境变量」。**
    """

    def test_every_gate_script_calls_the_guard(self):
        """新加的闸脚本得调 force_utf8_stdout()，别只靠人记得。"""
        missing = [p.name for p in gate_scripts()
                   if "force_utf8_stdout()" not in p.read_text(encoding="utf-8", errors="replace")]
        self.assertEqual(missing, [],
                         f"这些闸入口没调 force_utf8_stdout()，GBK 控制台上会崩：{missing}")

    def test_gates_run_clean_under_gbk(self):
        """GBK 子进程里跑真闸：不许崩，也不许中文/状态符号变成替换字。"""
        for name in ("check_iteration_table.py", "check_structure.py",
                     "check_drift.py", "check_g5.py"):
            with self.subTest(gate=name):
                p = run_gbk_tools(name)
                self.assertNotIn("UnicodeEncodeError", p.stderr or "",
                                 f"{name}：GBK 控制台上编不出输出，入口没兜住")
                self.assertNotIn("Traceback", p.stderr or "",
                                 f"{name}：子进程崩了\n{p.stderr}")
                self.assertNotIn("\ufffd", p.stdout or "",
                                 f"{name}：输出被以错误编码写出（GBK 字节冒充 UTF-8）")
                self.assertIn(p.returncode, (0, 1),
                              f"{name} 退出码 {p.returncode} = 没查成；"
                              f"stdout={p.stdout[-400:]} stderr={p.stderr[-400:]}")


if __name__ == "__main__":
    unittest.main()
