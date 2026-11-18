"""包根评分/治理文档一致性闸的回归测试（r26 新增）。

r26 实测：manju 包根 6 份 self-iteration 副本里 rejection-register.md
漂移 9 行，而旧 check_drift 只扫 6 个技能目录，完全没覆盖包根。
守三件事：①6 份全同必须放过 ②任一副本内容漂移必须抓住
③包根缺文件必须抓住 ④真实仓库当前必须通过。
"""
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import check_drift  # noqa: E402


def make_env(root, mutate=None, drop=None):
    lib = root / "lib" / "self-iteration" / "references"
    pkg = root / "pkg"
    lib.mkdir(parents=True)
    pkg.mkdir(parents=True)
    body = "# {name}\n权威源\n"
    for name in check_drift.ROOT_DOCS:
        (lib / name).write_text(body.format(name=name), encoding="utf-8")
        if name == drop:
            continue
        text = body.format(name=name)
        if name == mutate:
            text += "包内多加一行（模拟快照落后）\n"
        (pkg / name).write_text(text, encoding="utf-8")
    return lib, pkg


class TestRootDocs(unittest.TestCase):
    def test_all_same_passes(self):
        with tempfile.TemporaryDirectory() as d:
            lib, pkg = make_env(Path(d))
            drift, missing, total = check_drift.compare_root_docs(lib, pkg)
            self.assertEqual(drift, [])
            self.assertEqual(missing, [])
            self.assertEqual(total, len(check_drift.ROOT_DOCS))

    def test_content_drift_caught(self):
        with tempfile.TemporaryDirectory() as d:
            lib, pkg = make_env(Path(d), mutate="rejection-register.md")
            drift, missing, _ = check_drift.compare_root_docs(lib, pkg)
            self.assertEqual(missing, [])
            self.assertTrue(any("rejection-register.md" in x for x in drift), drift)

    def test_missing_in_pkg_caught(self):
        with tempfile.TemporaryDirectory() as d:
            lib, pkg = make_env(Path(d), drop="vetting-protocol.md")
            drift, missing, _ = check_drift.compare_root_docs(lib, pkg)
            self.assertEqual(missing, [])
            self.assertTrue(any("包里没有" in x for x in drift), drift)

    def test_missing_authority_is_exit2(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "pkg").mkdir()
            drift, missing, total = check_drift.compare_root_docs(
                root / "not-there", root / "pkg")
            self.assertTrue(missing)
            self.assertEqual(total, 0)

    def test_real_repo_passes(self):
        drift, missing, total = check_drift.compare_root_docs(
            check_drift.REF_DIR, check_drift.PKG_ROOT)
        self.assertEqual(drift, [], f"包根副本与库不一致：{drift}")
        self.assertEqual(missing, [])
        self.assertEqual(total, len(check_drift.ROOT_DOCS))


if __name__ == "__main__":
    unittest.main()
