#!/usr/bin/env python3
"""把八字段「镜头级」分镜聚合成九字段「生成单元」投喂稿。

规则真源：references/unit-aggregation.md
裁决依据：docs/adr/ADR-001-storyboard-rule-conflicts.md 冲突 #1 / #5

用法：
    python aggregate_units.py --check 照雪行40集分镜/第01集_分镜.txt
    python aggregate_units.py --check 照雪行40集分镜
    python aggregate_units.py --emit  照雪行40集分镜 --out 照雪行40集分镜/生成稿

三条不许破的底线：
  1. 原稿一字不动——只往 --out 目录写，不碰输入文件
  2. --scenes 由本工具自动生成，不许手填
  3. 系统性错误只改本工具重跑，禁止手改单集

## 结构（2026-11-06 拆分）

789 行的单文件拆成 `agglib/` 包，本文件只做 CLI 与向后兼容：

    agglib/spec.py    常量与字段映射（改这里 = 改规则）
    agglib/parser.py  原稿 → 场/镜头
    agglib/packer.py  场内装箱 + 焦点提取
    agglib/refs.py    实体 → 集内 @图N
    agglib/render.py  出九字段稿
    agglib/verify.py  出稿前结构自检
    agglib/audit.py   出稿后结构审计 + 漏挂/多挂
    agglib/cli.py     参数与入口

`import aggregate_units as A` 仍然可用：下面把拆分前的公开符号全部重新导出。
**出稿字节是契约**——拆分前后 40 集出稿逐文件 sha256 必须一致。
"""
from __future__ import annotations

import sys
from pathlib import Path

_HERE = str(Path(__file__).resolve().parent)
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

from agglib.spec import (  # noqa: E402,F401
    CAST_STOPWORDS, FIELD_KEYS, FLOOR, HARD, MAX_SHOT, MIN_AVG, TARGET,
)
from agglib.parser import ceil_step, parse_episode  # noqa: E402,F401
from agglib.packer import build_units, make_focus, pack  # noqa: E402,F401
from agglib.refs import (  # noqa: E402,F401
    _resolve_alias, build_ep_refmap, format_ref, load_refs, unit_char_hits, unit_entities,
)
from agglib.render import render_episode  # noqa: E402,F401
from agglib.verify import check_file, iter_files, scenes_arg  # noqa: E402,F401
from agglib.audit import (  # noqa: E402,F401
    audit_coverage, audit_emitted, char_pool, name_hits,
)
from agglib.cli import main  # noqa: E402,F401


if __name__ == "__main__":
    sys.exit(main())
