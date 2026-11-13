#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
storyboard_lint.py —— 分镜机械性自检器（交付总闸的 A 类自动扫描）

把"能机械判定"的问题全部自动扫出来，人只看剩下的。
它**不做审美判断、不改文件**，只报问题。

用法：
    python storyboard_lint.py <分镜.md> [--scenes "1-1:1-35,1-2:36-81"] [--source <原文.md>]
    python storyboard_lint.py <分镜.md> --skip W-14          # 跳过模板句，只看其余
    python storyboard_lint.py <分镜.md> --verbose            # 全量平铺，不聚类
    python storyboard_lint.py --batch <分镜目录>              # 跨集汇总，输出 markdown

输入格式（本库 Seedance 分镜脚本约定，提示词全中文）：
    ### 生成单元 01 ｜ 14.5 秒 ｜ 覆盖 镜头 1-9 ｜ 场 1-1 雨巷
    [00:00-00:03] 镜头1｜固定机位 大全景：……
    全局约束：……

也接受两种"每镜一块、不带单元头"的写法（整份文件按单单元处理）：
    九字段：镜头编号：12 / 时长：2.5 秒 / 景别：…… / 画面描述：……
    八字段：镜头编号 (Shot No.)：Shot 12 / 景别 / 视角 / 构图 (…)：…… / 情绪 & 节奏 (…)：紧绷（2.5秒）
    字段名允许中英对照后缀；时长可写在「时长」字段，也可写在情绪行括号里。
    一个镜头都解析不出来时会直接报错（不再静默全绿）。

检查项共 32 条：P-01~P-10 为「必须改」（阻断，影响退出码），W-01~W-22 为「需确认」。
需确认项超过 12 项时报告自动按规则聚类（先看计数表再决定要不要展开），
`--verbose` 可回到逐条平铺。

## 结构（2026-11-06 拆分）

1187 行的单文件拆成 `lintlib/` 包，本文件只做 CLI 与向后兼容：

    lintlib/patterns.py   词表与正则
    lintlib/spec.py       规则注册表、Finding / LintReport
    lintlib/parser.py     文件 → 镜头结构
    lintlib/checks/       每条规则一族一个模块，run_checks 按固定顺序编排
    lintlib/render.py     单文件报告
    lintlib/batch.py      跨集汇总

`import storyboard_lint as L` 仍然可用：下面把拆分前的公开符号全部重新导出。
**报告顺序是契约**——`lintlib/checks/__init__.py` 里的调用顺序改动会让
`tests/golden/ep8_v2.2.lint.txt` 逐字节比对失败，这是有意的。
"""
import sys
from pathlib import Path

# 直接运行时 sys.path[0] 就是本目录；被 import 时若不在 path，包内 `import _shared` 会失败。
_HERE = str(Path(__file__).resolve().parent)
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

from lintlib.spec import (  # noqa: E402,F401
    DEFAULT_TOP, FLAT_THRESHOLD, RULES, STEP, Finding, LintReport, Rule,
)
from lintlib.patterns import (  # noqa: E402,F401
    ABSOLUTE_WORDS, ABSTRACT_WORDS, ANACHRONISM, APPEARANCE_WORDS, DLG_CARRIER,
    DLG_IN_DESC, DLG_SPK_RE, GROUP_RE, LATIN_ALLOW, LATIN_RE, STAGE_RE,
)
from lintlib.parser import (  # noqa: E402,F401
    collect_names, match_name, parse_file, shot_of, tsec,
)
from lintlib.checks import run_checks  # noqa: E402,F401
from lintlib.render import (  # noqa: E402,F401
    render_coverage, render_detail, render_grouped, render_single,
)
from lintlib.batch import (  # noqa: E402,F401
    aggregate, classify, collect_batch, render_batch_md, run_batch,
)
from lintlib.cli import build_parser, main, parse_only  # noqa: E402,F401


if __name__ == "__main__":
    sys.exit(main())
