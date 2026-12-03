#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""G8 闸回归测试：五项检查逐项注入受控缺陷 → exit 1；未改 → exit 0；缺文件 → exit 2。

只用临时目录副本，绝不改真源文件。缺陷注入一律改「整行 / 整格」，不用整段子串
（r65 首跑教训：说明段里的同名文字与格内的其它轮次号会让缺陷测不出来）。
"""
from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "tools" / "check_scores.py"
REL = Path("skills/self-iteration/references/domain-baselines.md")


def run(root: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--root", str(root)],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )


class G8Test(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="g8-"))
        dst = self.tmp / REL
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / REL, dst)

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def patch(self, old: str, new: str) -> None:
        p = self.tmp / REL
        text = p.read_text(encoding="utf-8")
        self.assertIn(old, text)
        p.write_text(text.replace(old, new, 1), encoding="utf-8")

    def patch_cell(self, name: str, col: int, value: str) -> None:
        """把 §一 里某域行的第 col 个单元格整格换掉（0 起算，2＝依据列）。"""
        p = self.tmp / REL
        lines = p.read_text(encoding="utf-8").splitlines(True)
        hit = 0
        for i, line in enumerate(lines):
            if line.startswith("| **" + name + "**") or line.startswith("| " + name + " |"):
                cells = line.rstrip("\n").strip().strip("|").split("|")
                self.assertGreater(len(cells), col)
                cells[col] = " " + value + " "
                lines[i] = "|" + "|".join(cells) + "|\n"
                hit += 1
                break
        self.assertEqual(hit, 1, name)
        p.write_text("".join(lines), encoding="utf-8")

    def test_negative_score_is_not_silently_skipped(self) -> None:
        self.patch_cell("叙事分镜", 1, "**-1**")
        r = run(self.tmp)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("OUT-OF-RANGE", r.stdout)

    def test_partial_numeric_cells_are_not_valid_scores(self) -> None:
        for value in ("67.9", "67oops", "unknown"):
            with self.subTest(value=value):
                self.patch_cell("叙事分镜", 1, value)
                r = run(self.tmp)
                self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
                self.assertIn("INVALID-SCORE", r.stdout)

    def test_non_numeric_cells_are_not_silently_skipped(self) -> None:
        self.patch_cell("叙事分镜", 1, "unknown")
        r = run(self.tmp)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("INVALID-SCORE", r.stdout)

    def test_clean_passes(self) -> None:
        r = run(self.tmp)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_out_of_range(self) -> None:
        self.patch_cell("叙事分镜", 1, "**101**")
        r = run(self.tmp)
        self.assertEqual(r.returncode, 1)
        self.assertIn("OUT-OF-RANGE", r.stdout)

    def test_saturated_without_ledger(self) -> None:
        # 满分 100 的行必须在 §七 溢出清单留痕；r71 重评后清单只留历史两行，
        # 故改用不在清单里的 Seedance 适配注入满分。
        self.patch_cell("Seedance 适配", 1, "**100**")
        r = run(self.tmp)
        self.assertEqual(r.returncode, 1)
        self.assertIn("SATURATED-NO-LEDGER", r.stdout)

    def test_saturated_with_ledger_passes(self) -> None:
        # 反面：清单里有的域给满分 → 不报红（防闸门把合法满分一律判死）
        self.patch_cell("叙事分镜", 1, "**100**")
        r = run(self.tmp)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_missing_evidence(self) -> None:
        self.patch_cell("叙事分镜", 2, "无依据")
        r = run(self.tmp)
        self.assertEqual(r.returncode, 1)
        self.assertIn("NO-EVIDENCE", r.stdout)

    def test_no_status(self) -> None:
        self.patch("**评分状态**：", "**评分记录**：")
        r = run(self.tmp)
        self.assertEqual(r.returncode, 1)
        self.assertIn("NO-STATUS", r.stdout)

    def test_missing_file(self) -> None:
        (self.tmp / REL).unlink()
        r = run(self.tmp)
        self.assertEqual(r.returncode, 2)


if __name__ == "__main__":
    unittest.main()