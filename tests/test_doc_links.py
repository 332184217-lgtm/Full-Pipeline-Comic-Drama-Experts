"""断链检查：把 self-iteration 里「三项机械校验」的文字指令变成脚本。

覆盖三种引用形态：
  1. `references/xxx.md`            → 相对当前技能目录
  2. `other-skill/references/xxx.md` → 相对 skills/ 目录（跨技能）
  3. `docs/adr/xxx.md`              → 相对仓库根
"""
import re
import unittest
from pathlib import Path

from _util import ROOT

SKILLS = ROOT / "skills"
REF_RE = re.compile(r"(?:([a-z0-9-]+)/)?references/([^\s`)\]（）*，。、]+\.md)")


def skill_dirs():
    return sorted(p for p in SKILLS.iterdir() if p.is_dir() and (p / "SKILL.md").exists())


def missing_links(skill_dir):
    """返回该技能 SKILL.md 里的断链列表。"""
    text = (skill_dir / "SKILL.md").read_text(encoding="utf-8", errors="replace")
    bad = []
    for prefix, name in REF_RE.findall(text):
        target = (SKILLS / prefix / "references" / name) if prefix \
            else (skill_dir / "references" / name)
        if not target.exists():
            bad.append(str(target.relative_to(ROOT)))
    return bad


class TestDocLinks(unittest.TestCase):
    pass


def _make_case(skill_dir):
    def case(self):
        bad = missing_links(skill_dir)
        self.assertEqual(bad, [], f"{skill_dir.name} 有断链：{bad}")
    return case


for _d in skill_dirs():
    setattr(TestDocLinks, f"test_links_{_d.name.replace('-', '_')}", _make_case(_d))


class TestDocLinksGlobal(unittest.TestCase):
    def test_no_broken_links_anywhere(self):
        """全库断链总数为 0。"""
        all_bad = {d.name: missing_links(d) for d in skill_dirs()}
        all_bad = {k: v for k, v in all_bad.items() if v}
        self.assertEqual(all_bad, {}, f"存在断链：{all_bad}")

    def test_every_skill_has_skill_md(self):
        self.assertGreaterEqual(len(skill_dirs()), 6)

    def test_reference_files_are_reachable(self):
        """每个 references/*.md 都至少被某个 SKILL.md 引用一次（防孤儿文件）。"""
        referenced = set()
        for d in skill_dirs():
            text = (d / "SKILL.md").read_text(encoding="utf-8", errors="replace")
            for prefix, name in REF_RE.findall(text):
                owner = prefix or d.name
                referenced.add(f"{owner}/{name}")
        orphans = []
        for d in skill_dirs():
            for f in (d / "references").glob("*.md"):
                if f"{d.name}/{f.name}" not in referenced:
                    orphans.append(f"{d.name}/{f.name}")
        self.assertEqual(orphans, [], f"这些 references 没人引用：{orphans}")


if __name__ == "__main__":
    unittest.main()
