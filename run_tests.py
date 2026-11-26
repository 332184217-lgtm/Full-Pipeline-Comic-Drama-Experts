#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""跑测试套件：预先把 tempfile.mkdtemp 换成本机沙箱下可写的实现。

为什么需要这个包装器：
  tempfile.mkdtemp 在 Windows 上建 0o700 目录，父目录 ACL 到这一层断开，
  本机 DSH 沙箱里子进程写自己的文件都会 PermissionError（实测 80 个 error 全是它）。
  chmod 也改不动——改权限本身就被拒。唯一可行是 os.mkdir 默认权限。

为什么不在产品代码里修：
  这不是被测代码的 bug，普通 Windows 上 mkdtemp 完全正常。往 products 里塞
  环境适配补丁会让代码带上看不出来的沙箱依赖。所以只在测试入口处绕。

用法：
  python run_tests.py            # 全量
  python run_tests.py -q         # 安静
  python run_tests.py tests.test_structure   # 单个模块
"""
import itertools
import os
import sys
import tempfile
import unittest
from pathlib import Path

_seq = itertools.count()


def _mkdtemp(suffix=None, prefix=None, dir=None):
    base = Path(dir) if dir else Path(tempfile.gettempdir())
    try:
        base.mkdir(parents=True, exist_ok=True)
    except OSError:
        pass
    while True:
        p = base / f"{(prefix or 'tmp')}{next(_seq)}{suffix or ''}"
        if not p.exists():
            os.mkdir(p)
            return str(p)


def _tmpdir(**kw):
    return _mkdtemp(**kw)


class _PatchedTD(tempfile.TemporaryDirectory):
    def __init__(self, suffix=None, prefix=None, dir=None, ignore_cleanup_errors=False, **kw):
        self.name = _mkdtemp(suffix, prefix, dir)
        super().__init__(suffix=suffix, prefix=prefix, dir=None, ignore_cleanup_errors=True)


tempfile.mkdtemp = _mkdtemp
tempfile.TemporaryDirectory = _PatchedTD


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    quiet = "-q" in argv
    argv = [a for a in argv if a != "-q"]
    loader = unittest.TestLoader()
    if argv:
        suite = loader.loadTestsFromNames(argv)
    else:
        suite = loader.discover(str(Path(__file__).parent / "tests"))
    runner = unittest.TextTestRunner(verbosity=1 if quiet else 2)
    res = runner.run(suite)
    print()
    print(f"运行 {res.testsRun} 条｜失败 {len(res.failures)}｜错误 {len(res.errors)}")
    return 0 if res.wasSuccessful() else 1


if __name__ == "__main__":
    sys.exit(main())
