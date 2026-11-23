"""结构体检闸自身的回归测试。

守三件事：①干净结构必须放过（零误报）②编号重复/跳号必须抓住
③断链必须抓住、生成块与跨技能引用与通配符不得误报。
"""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "tools" / "check_structure.py"


def run(root):
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--root", str(root)],
        capture_output=True, text=True,
        # 入口钉的是 UTF-8（tools/_console.force_utf8_stdout），这里必须同口径解。
        encoding="utf-8", errors="replace",
    )


def make_skill(root, name, skill_md, refs):
    d = Path(root) / name
    (d / "references").mkdir(parents=True, exist_ok=True)
    (d / "SKILL.md").write_text(skill_md, encoding="utf-8")
    for fname, body in refs.items():
        (d / "references" / fname).write_text(body, encoding="utf-8")
    return d


class TestCheckStructure(unittest.TestCase):
    def test_clean_and_exemptions_pass(self):
        """连续编号 + 跨技能引用 + 规则总表生成块 + 通配符：全部应放过。"""
        with tempfile.TemporaryDirectory() as root:
            make_skill(root, "a", "see `references/one.md` and `b/references/two.md`",
                       {"one.md": "# T\n## 一、A\n## 二、B\n"})
            make_skill(root, "b", "see `references/two.md` and `references/*.md`",
                       {"two.md": "# T\n## 十、一句话\n\n## 十、规则总表\n\n"
                                  "<!-- RULE-INDEX:BEGIN 由 gen_rule_index.py 生成 -->\n\n"
                                  "<!-- RULE-INDEX:END -->\n\n## 十一、收尾\n"})
            r = run(root)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("结构体检通过", r.stdout)

    def test_numbering_jump_and_dup_caught(self):
        with tempfile.TemporaryDirectory() as root:
            make_skill(root, "a", "",
                       {"x.md": "# T\n## 一、A\n## 一、B\n## 三、C\n"})
            r = run(root)
            self.assertEqual(r.returncode, 1, r.stdout)
            self.assertIn("DUP", r.stdout)
            self.assertIn("JUMP", r.stdout)

    def test_broken_ref_caught(self):
        with tempfile.TemporaryDirectory() as root:
            make_skill(root, "a", "see `references/missing.md`",
                       {"x.md": "# T\n## 一、A\n"})
            r = run(root)
            self.assertEqual(r.returncode, 1, r.stdout)
            self.assertIn("BROKEN", r.stdout)
            self.assertIn("missing.md", r.stdout)


if __name__ == "__main__":
    unittest.main()
