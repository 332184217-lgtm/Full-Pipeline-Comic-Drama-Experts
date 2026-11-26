# -*- coding: utf-8 -*-
"""story_lint / story_lint_recall 的回归用例（V1）。

口径：只判退出码与代码集合，不比对文案。
"""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LINT = ROOT / 'skills' / 'story-craft' / 'scripts' / 'story_lint.py'
RECALL = ROOT / 'skills' / 'story-craft' / 'scripts' / 'story_lint_recall.py'
FIXTURE = ROOT / 'skills' / 'story-craft' / 'tests' / 'fixtures' / 'story_lint_sample.md'


def run(script, *args):
    return subprocess.run([sys.executable, str(script)] + list(args),
                          capture_output=True, text=True,
                          encoding='utf-8', errors='replace')


class StoryLintTest(unittest.TestCase):
    def test_selftest_passes(self):
        p = run(LINT, '--selftest')
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn('SELFTEST OK', p.stdout)

    def test_fixture_has_no_e_level(self):
        p = run(LINT, str(FIXTURE))
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)

    def test_long_dialogue_is_e(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / 'bad.md'
            f.write_text('**场景 1  夜.外  谷口（0:00-0:10）**\n\n'
                         '                    甲\n              你走，你留，你死，你活，你自己选，我不拦你。\n\n'
                         '                    乙\n              走。\n\n'
                         '                    甲\n              不走。\n',
                         encoding='utf-8')
            p = run(LINT, str(f))
            self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
            self.assertIn('SL-01', p.stdout)

    def test_inverted_timecode_is_e(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / 'bad.md'
            f.write_text('**场景 1  夜.外  谷口（0:40-0:10）**\n\n'
                         '                    甲\n              走。\n\n'
                         '                    乙\n              不走。\n\n'
                         '                    甲\n              那就死。\n', encoding='utf-8')
            p = run(LINT, str(f))
            self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
            self.assertIn('SL-07', p.stdout)

    def test_unreadable_is_2(self):
        p = run(LINT, str(ROOT / 'no-such-script.md'))
        self.assertEqual(p.returncode, 2, p.stdout + p.stderr)

    def test_not_a_script_is_2(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / 'prose.md'
            f.write_text('# 一篇文章\n\n这不是剧本。\n', encoding='utf-8')
            p = run(LINT, str(f))
            self.assertEqual(p.returncode, 2, p.stdout + p.stderr)

    def test_recall_all_caught(self):
        p = run(RECALL, str(FIXTURE))
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn('TOTAL 8/8', p.stdout)


if __name__ == '__main__':
    unittest.main()
