#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""G5 机械闸回归测试：五项检查逐项注入受控缺陷 → exit 1；恢复 → exit 0。

只用临时目录副本，绝不改真源文件；exit 2「没查成」单独验证。
"""
from __future__ import annotations

import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "tools" / "check_g5.py"

# 复制进临时根的最小真源集（check_g5 的三个码族审计脚本也在读取路径上）
FILES = [
    "docs/判据执行对照表.md",
    "docs/lint-rule-backlog.md",
    "skills/cinematic-storyboard-prompt/scripts/lintlib/spec.py",
    "skills/cinematic-storyboard-prompt/scripts/audit_source_logic.py",
    "skills/cinematic-storyboard-prompt/scripts/audit_continuity.py",
    "skills/cinematic-storyboard-prompt/scripts/emotion_curve.py",
]

# 与 tools/check_g5.py 同款引用提取：把对照表引用到的全部 references 一并复制，
# 否则临时根会报一堆本不存在的「断链」（环境不完整，非闸门缺陷）
REF_RE = re.compile(r"skills/[a-z0-9-]+/references/[^\s`）)\]，。|]+?\.md")


def make_root(tmp: Path, table_patch=None, backlog_patch=None) -> Path:
    """复制真源到临时根，按需打补丁（返回临时根）。"""
    for rel in FILES:
        src = ROOT / rel
        dst = tmp / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)
    table_text = (ROOT / FILES[0]).read_text(encoding="utf-8")
    for ref in REF_RE.findall(table_text):
        src = ROOT / ref
        if src.is_file():
            dst = tmp / ref
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dst)
    if table_patch:
        p = tmp / FILES[0]
        p.write_text(table_patch(p.read_text(encoding="utf-8")), encoding="utf-8")
    if backlog_patch:
        p = tmp / FILES[1]
        p.write_text(backlog_patch(p.read_text(encoding="utf-8")), encoding="utf-8")
    return tmp


def run(root: Path) -> subprocess.CompletedProcess:
    # 子进程入口自己把 stdout 钉成 UTF-8（tools/_console.force_utf8_stdout），
    # 父进程不显式给 encoding 就会按 locale(GBK) 解，reader 线程 UnicodeDecodeError
    # → r.stdout 变 None → 断言报 TypeError。解码口径必须与子进程输出口径一致。
    return subprocess.run([sys.executable, str(SCRIPT), "--root", str(root)],
                          capture_output=True, text=True,
                          encoding="utf-8", errors="replace")


class CheckG5Test(unittest.TestCase):

    def test_01_real_repo_passes(self):
        r = run(ROOT)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("通过：五项一致", r.stdout)

    def test_02_hallucinated_rule_detected(self):
        """幻觉规则号：对照表塞进不存在的 W-99 → NO-SUCH-RULE。"""
        with tempfile.TemporaryDirectory() as t:
            root = make_root(Path(t), table_patch=lambda s: s + "\nW-99 伪行\n")
            r = run(root)
            self.assertEqual(r.returncode, 1, r.stdout)
            self.assertIn("NO-SUCH-RULE", r.stdout)
            self.assertIn("W-99", r.stdout)

    def test_03_unmapped_spec_code_detected(self):
        """漏映射：把对照表里的 W-38 全部改成 W-37，spec 的 W-38 不再被 §2.1 覆盖。"""
        with tempfile.TemporaryDirectory() as t:
            root = make_root(Path(t), table_patch=lambda s: s.replace("W-38", "W-37"))
            r = run(root)
            self.assertEqual(r.returncode, 1, r.stdout)
            self.assertIn("UNMAPPED", r.stdout)
            self.assertIn("W-38", r.stdout)

    def test_04_missing_reference_detected(self):
        """断链：插入不存在的 references 路径 → MISSING-REF。"""
        with tempfile.TemporaryDirectory() as t:
            root = make_root(Path(t), table_patch=lambda s: s.replace(
                "skills/cinematic-storyboard-prompt/references/delivery-format-v2.md",
                "skills/cinematic-storyboard-prompt/references/ghost-xx.md", 1))
            r = run(root)
            self.assertEqual(r.returncode, 1, r.stdout)
            self.assertIn("MISSING-REF", r.stdout)
            self.assertIn("ghost-xx.md", r.stdout)

    def test_05_backlog_g5_clause_removed(self):
        """G5 条款被删：台账 §四 锚句「两份文件一起改」移除 → G5-CLAUSE-GONE。"""
        with tempfile.TemporaryDirectory() as t:
            root = make_root(Path(t), backlog_patch=lambda s: s.replace("两份文件一起改、不许只改一边。", ""))
            r = run(root)
            self.assertEqual(r.returncode, 1, r.stdout)
            self.assertIn("G5-CLAUSE-GONE", r.stdout)
            self.assertIn("两份文件一起改", r.stdout)

    def test_06_head_table_sum_tampered(self):
        """合计造假：§一 首个分域行带特征判据减 1 → 分域合计对不上 → SUM-MISMATCH。

        篡改目标动态取自当前对照表（r31 实测行值为 160，硬编码会随口径更新腐化——
        本条 2026-11-22 r31 实测踩过：靶值 137 已随 §一 更新而失效）。"""
        with tempfile.TemporaryDirectory() as t:
            def bump(s):
                m = re.search(
                    r"\|\s*(cinematic-storyboard-prompt（\d+ 份）)\s*\|\s*(\d+)", s)
                self.assertTrue(m, "对照表 §一 cinematic 行未找到")
                return s[:m.start(2)] + str(int(m.group(2)) - 1) + s[m.end(2):]
            root = make_root(Path(t), table_patch=bump)
            r = run(root)
            self.assertEqual(r.returncode, 1, r.stdout)
            self.assertIn("SUM-MISMATCH", r.stdout)

    def test_07_missing_table_is_exit2(self):
        """三态：真源缺失 = 没查成 exit 2，绝不退化成 0。"""
        with tempfile.TemporaryDirectory() as t:
            root = make_root(Path(t))
            (root / FILES[0]).unlink()
            r = run(root)
            self.assertEqual(r.returncode, 2)
            self.assertIn("没查成", r.stderr)
            self.assertIn("全部未执行", r.stderr)


if __name__ == "__main__":
    unittest.main()
