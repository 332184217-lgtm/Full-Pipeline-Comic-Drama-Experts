# -*- coding: utf-8 -*-
"""lintlib —— storyboard_lint 的实现包。

对外只有一个入口：`scripts/storyboard_lint.py`（CLI + 兼容旧的
`import storyboard_lint as L`）。包内分层：

    patterns.py   词表与正则
    spec.py       规则注册表、Finding / LintReport
    parser.py     文件 → 镜头结构
    checks/       每条规则一个模块，run_checks 按固定顺序编排
    render.py     单文件报告
    batch.py      跨集汇总
    cli.py        参数与入口

**顺序即输出**：checks/__init__.py 里的调用顺序决定 P/W 列表的追加顺序，
golden 样本是逐字节比对的，调换会被 tests 拦下。
"""
import sys as _sys
from pathlib import Path as _p

# `_shared.py` 在包的上一级（scripts/）。直接跑 shim 时 sys.path[0] 就是它，
# 但被别处 import 时不一定——这里兜一次底，避免「换个入口就 ImportError」。
_PARENT = str(_p(__file__).resolve().parent.parent)
if _PARENT not in _sys.path:
    _sys.path.insert(0, _PARENT)
