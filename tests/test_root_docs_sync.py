# -*- coding: utf-8 -*-
"""守线：包根体系文档清单只有一批，两处定义必须同步。

r26 起 `tools/check_drift.py` 用 `ROOT_DOCS` 守着「manju 包根 6 份 self-iteration
评分/治理文档 = 库内 references 的逐字节快照」；r39 又把同一件事加进
`专家团/manju-storyboard-studio/scripts/pack_check.py`，于是清单出现了第二份副本。

两份副本不同步的后果是**静默的**：某个文件从一份清单里被删掉，另一道闸照样绿，
漂移从此只有一道闸在看（r26 的 9 行漂移就是这么活下来的）。所以这里留一条会自动
变红的测试，而不是靠「记得两处同步改」的注释。

包不在本机时（专家包单独外发）跳过——那是正常的分发形态，不是缺陷。
"""
import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LIB_SCRIPT = ROOT / "tools" / "check_drift.py"
PKG_SCRIPT = ROOT / "专家团" / "manju-storyboard-studio" / "scripts" / "pack_check.py"

EXPECTED_COUNT = 6


def _load(path: Path, module_name: str):
    """按路径加载脚本，只取模块级常量（两个脚本的副作用都在 __main__ 里）。"""
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _bare(names):
    """两份清单写法不同：库侧带 .md 后缀，包侧是裸名。统一成裸名再比。"""
    return sorted(n[:-3] if n.endswith(".md") else n for n in names)


class RootDocsSyncTest(unittest.TestCase):
    def test_library_and_package_lists_are_the_same_set(self):
        if not PKG_SCRIPT.is_file():
            self.skipTest("专家团不在本机（包单独外发），跳过清单同步比对")

        lib = _load(LIB_SCRIPT, "check_drift_under_test")
        pkg = _load(PKG_SCRIPT, "pack_check_under_test")

        lib_docs = _bare(lib.ROOT_DOCS)
        pkg_docs = _bare(pkg.ROOT_DOCS)

        self.assertEqual(
            lib_docs,
            pkg_docs,
            "tools/check_drift.py 的 ROOT_DOCS 与 pack_check.py 的 ROOT_DOCS 必须是同一批文件："
            "两处都要改，漏一处会让一道闸静默失效",
        )
        self.assertEqual(
            EXPECTED_COUNT,
            len(pkg_docs),
            "包根体系文档清单应为 %d 份，实际 %d 份：%s"
            % (EXPECTED_COUNT, len(pkg_docs), "、".join(pkg_docs)),
        )

    def test_every_listed_doc_exists_on_both_sides(self):
        """清单里点到名的文件必须两边都在——只在清单里加名字不等于落了文件。"""
        if not PKG_SCRIPT.is_file():
            self.skipTest("专家团不在本机（包单独外发），跳过文件存在性检查")

        lib = _load(LIB_SCRIPT, "check_drift_under_test2")
        ref_dir = ROOT / "skills" / "self-iteration" / "references"
        pkg_root = ROOT / "专家团" / "manju-storyboard-studio"

        missing = []
        for name in lib.ROOT_DOCS:
            bare = name[:-3] if name.endswith(".md") else name
            if not (ref_dir / (bare + ".md")).is_file():
                missing.append("库 references 缺 %s.md" % bare)
            if not (pkg_root / (bare + ".md")).is_file():
                missing.append("包根缺 %s.md" % bare)
        self.assertEqual([], missing, "清单与实物不一致：" + "；".join(missing))


if __name__ == "__main__":
    unittest.main()
