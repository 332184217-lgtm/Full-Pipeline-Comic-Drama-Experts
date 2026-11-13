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


if __name__ == "__main__":
    unittest.main()
