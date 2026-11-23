#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/ 各入口共用的控制台兜底：把 stdout/stderr 钉成 UTF-8。

## 为什么必须有这个文件

本目录的闸脚本会打 `✅`/`⚠️`/`❌` 等非 ASCII 符号。Windows 控制台默认 cp936
（GBK），这些字符一个都编不出来，脚本会在**第一行状态输出**处 `UnicodeEncodeError`
崩掉——症状长得像「稿子有问题」（G6/V7 曾整片假红，V1 一次挂 30 条也是这个）。

`skills/*/scripts/_shared.py` 里同一个函数从 r11 起覆盖了 12 个技能入口，但
`tools/` 下的闸脚本一直没接上。后果是跑验收前必须先 `export PYTHONUTF8=1`，
换台机器、换个 shell、换个人接手就再踩一遍。

r34 把它补齐：**入口自己兜，不靠环境变量**。环境变量是外部状态，写进手册也要靠人记得；
入口里的 `reconfigure` 是代码，跟着文件走。

## 用法

    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from _console import force_utf8_stdout  # noqa: E402

    force_utf8_stdout()

按 `python tools/xxx.py` 运行时 `sys.path[0]` 就是本目录，`import _console` 直接可行。
"""
from __future__ import annotations

import sys


def force_utf8_stdout() -> None:
    """把 stdout/stderr 钉成 UTF-8。**每个 tools 入口的第一句都调它。**

    不传 `errors=`：UTF-8 能编码任意字符，传 `replace` 只会掩盖真问题
    （反模式 #3：宽容解码把汉字静默丢掉）。流被替换成非 TextIOWrapper
    （测试替身、已关闭的管道）时没有 `reconfigure`，此时保持原样——
    兜底自己再抛一个异常就本末倒置了。
    """
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, OSError, ValueError):
            pass
