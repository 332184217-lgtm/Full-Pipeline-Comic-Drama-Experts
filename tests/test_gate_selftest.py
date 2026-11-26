#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""r76 回归用例：十闸负样本统一跑法（tools/gate_selftest.py）。

不跑完整 10 闸（要复制 40 MB 仓库、耗时数分钟），只钉三件最容易被改坏的东西：
①闸清单本身（漏一个闸等于少一条守线）；②注入器只动目标位置（注入器打偏会让
闸「没红」，看起来像 GATE-BROKEN，其实是自己没打中）；③V3 的负样本真能触发 lint。
"""
from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import gate_selftest as gs  # noqa: E402

BT = chr(96)
EXPECTED = {"G6", "G8", "V2", "V3", "V6", "V7", "G5", "G7", "ANCH", "PACK"}


class GateInventoryTest(unittest.TestCase):
    def test_all_gates_declared_once(self) -> None:
        names = [g["name"] for g in gs.GATES]
        self.assertEqual(len(names), len(set(names)), "闸名重复")
        self.assertEqual(set(names), EXPECTED, "闸清单与十闸不一致")

    def test_every_gate_has_base_and_injector(self) -> None:
        for g in gs.GATES:
            self.assertTrue(callable(g["base"]), g["name"] + " 缺基线命令")
            self.assertTrue(callable(g["inject"]), g["name"] + " 缺注入器")
            self.assertTrue(g["what"].strip(), g["name"] + " 缺说明")


class InjectorScopeTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="gs-inj-"))

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _copy(self, rel: str) -> Path:
        dst = self.tmp / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / rel, dst)
        return dst

    def test_inj_g8_only_edits_section_one_row(self) -> None:
        rel = "skills/self-iteration/references/domain-baselines.md"
        p = self._copy(rel)
        before = p.read_text(encoding="utf-8").splitlines()
        gs.inj_g8(self.tmp)
        after = p.read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(before), len(after), "注入不应增减行数")
        changed = [i for i in range(len(before)) if before[i] != after[i]]
        self.assertEqual(len(changed), 1, "注入应只改一行，实际 %d 行" % len(changed))
        idx = changed[0]
        last_one = max(i for i, ln in enumerate(before) if ln.startswith("## 一、"))
        next_sec = min([i for i, ln in enumerate(before)
                        if ln.startswith("## ") and i > last_one] + [len(before)])
        self.assertTrue(last_one < idx < next_sec, "注入打到了 §一 之外")
        self.assertIn("| 101 |", after[idx])

    def test_inj_g6_inserts_fake_completed_row(self) -> None:
        rel = "docs/自我迭代表.md"
        p = self._copy(rel)
        n = len(p.read_text(encoding="utf-8").splitlines())
        gs.inj_g6(self.tmp)
        text = p.read_text(encoding="utf-8")
        self.assertEqual(len(text.splitlines()), n + 1, "注入应只插一行")
        self.assertIn("nope-r99.md", text)
        self.assertIn("已完成", text)

    def test_inj_v2_removes_p01_row(self) -> None:
        rel = "skills/cinematic-storyboard-prompt/references/delivery-protocol.md"
        p = self._copy(rel)
        before = p.read_text(encoding="utf-8").splitlines()
        gs.inj_v2(self.tmp)
        after = p.read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(after), len(before) - 1, "应删掉一行")
        prefix = "| " + BT + "P-01" + BT + " |"
        self.assertFalse([ln for ln in after if ln.startswith(prefix)])


class V3NegativeSampleTest(unittest.TestCase):
    def test_bad_unit_trips_lint(self) -> None:
        tmp = Path(tempfile.mkdtemp(prefix="gs-v3-"))
        self.addCleanup(shutil.rmtree, tmp, True)
        bad = tmp / "work" / "_selftest_bad_unit.md"
        bad.parent.mkdir(parents=True, exist_ok=True)
        bad.write_text(gs.BAD_UNIT, encoding="utf-8")
        r = subprocess.run(
            [sys.executable,
             str(ROOT / "skills/cinematic-storyboard-prompt/scripts/storyboard_lint.py"),
             str(bad), "--era", "古装"],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
        self.assertEqual(r.returncode, 1, "负样本没触发 lint：\n" + r.stdout + r.stderr)
        # lint 默认不打印规则码，只打印判词；断判词即等价于 P-04（单元超出 4–15s）
        self.assertIn("超出 4–15s 生成范围", r.stdout, "期望抓到「单元超长」")


if __name__ == "__main__":
    unittest.main()
