# -*- coding: utf-8 -*-
"""agglib —— aggregate_units 的实现包。

对外只有 `scripts/aggregate_units.py`（CLI + 兼容旧的 `import aggregate_units as A`）。

    spec.py    常量与字段映射（改这里 = 改规则）
    parser.py  原稿 → 场/镜头
    packer.py  场内装箱与焦点提取
    refs.py    实体 → 集内 @图N
    render.py  出九字段稿
    verify.py  出稿前结构自检
    audit.py   出稿后结构审计 + 漏挂/多挂
    cli.py     参数与入口
"""
import sys as _sys
from pathlib import Path as _p

# `asset_index.py` 在包的上一级（scripts/）。直接跑 shim 时 sys.path[0] 就是它，
# 被别处 import 时不一定——兜一次底，避免 load_refs 里 ImportError。
_PARENT = str(_p(__file__).resolve().parent.parent)
if _PARENT not in _sys.path:
    _sys.path.insert(0, _PARENT)
