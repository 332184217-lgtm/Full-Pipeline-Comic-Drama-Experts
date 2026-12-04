# -*- coding: utf-8 -*-
"""守线：两道闸读取同一 recipe 后仍须覆盖同一批六份包根治理文档。

r26 的包根快照闸和 r39 的包自检现共用 package-sources.json，保留公开
ROOT_DOCS 供旧调用方使用。本测试继续核对实际读取结果、固定六份数量及
两侧文件存在性，防止任一道闸漏读名单或将缺失 recipe 当作空名单通过。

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
            "tools/check_drift.py 与 pack_check.py 必须从共享 recipe 读到同一批 ROOT_DOCS："
            "任一道闸漏读都会使防线失效",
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
