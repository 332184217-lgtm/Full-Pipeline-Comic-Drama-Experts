"""解析层：两种输入格式都要能读对，且「解析不到」不许静默通过。"""
import unittest

from _util import FIXTURES, ROOT, run_lint


class TestParse(unittest.TestCase):
    def test_eight_field_parses_20_shots(self):
        """八字段（镜头编号 (Shot No.)：Shot 1）要解析出 20 镜。"""
        out, _ = run_lint(FIXTURES / "ep01_head20.md")
        self.assertIn("20 个镜头", out)

    def test_nine_field_parses_3_units(self):
        """九字段（有生成单元头）要解析出 3 单元 / 21 镜。"""
        out, _ = run_lint(ROOT / "work/_ep8_v2.2.txt", "--era", "古装")
        self.assertIn("3 个生成单元", out)
        self.assertIn("21 个镜头", out)

    def test_empty_file_does_not_pass_silently(self):
        """空文件必须报「没有解析到镜头」，不许报全绿。"""
        import tempfile, pathlib
        p = pathlib.Path(tempfile.mkdtemp()) / "empty.md"
        p.write_text("", encoding="utf-8")
        out, code = run_lint(p)
        self.assertIn("没有解析到镜头", out)
        self.assertNotEqual(code, 0, "解析 0 镜却返回 0，说明闸门空转")

    def test_missing_file_returns_2(self):
        """找不到文件返回 2，区别于「有必改」的 1。"""
        _, code = run_lint(ROOT / "no_such_file_xyz.md")
        self.assertEqual(code, 2)

    def test_eight_field_declares_implicit_unit(self):
        """无单元头的稿子要在覆盖范围里声明 P-04/P-08 未执行。"""
        out, _ = run_lint(FIXTURES / "ep01_head20.md")
        self.assertIn("P-04", out)
        self.assertIn("P-08", out)


if __name__ == "__main__":
    unittest.main()
