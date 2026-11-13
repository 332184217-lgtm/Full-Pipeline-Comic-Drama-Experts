"""金标准：九字段输出必须逐字节不变。

这是全库唯一的「输出契约」回归。失败时不要直接改 golden——
先证明输出变化是故意的，再单独提交一次并写明理由。
"""
import unittest

from _util import GOLDEN, ROOT, run_lint


class TestGolden(unittest.TestCase):
    def test_ep8_output_is_byte_identical(self):
        out, code = run_lint(ROOT / "work/_ep8_v2.2.txt", "--era", "古装")
        want = (GOLDEN / "ep8_v2.2.lint.txt").read_text(encoding="utf-8")
        self.assertEqual(out, want, "九字段输出变了——先确认是有意的，再更新 golden")
        self.assertEqual(code, 0)

    def test_golden_has_no_required_fix(self):
        want = (GOLDEN / "ep8_v2.2.lint.txt").read_text(encoding="utf-8")
        self.assertIn("必须改：0 项", want)


if __name__ == "__main__":
    unittest.main()
