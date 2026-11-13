# -*- coding: utf-8 -*-
"""命令行入口。参数契约与拆分前完全一致。"""
import argparse
import os
import sys

from _shared import force_utf8_stdout, read_text_any

from . import source_block as SB
from .batch import run_batch
from .checks import run_checks
from .parser import parse_file
from .render import render_single
from .spec import DEFAULT_TOP, LintReport, RULES

def build_parser():
    ap = argparse.ArgumentParser()
    ap.add_argument("path", nargs="?", help="待检分镜文件；用 --batch 时可省略")
    ap.add_argument("--batch", default="", help="跨集汇总：传分镜目录，输出 markdown 报告")
    ap.add_argument("--scenes", default="", help='场次分界，如 "1-1:1-35,1-2:36-81"')
    ap.add_argument("--source", default="",
                    help="剧本原文（散文稿，如 work/剧本原文.txt）：逐字核对 v2 原文块里的"
                         "每一句台词（W-38）。不传则不做这项核对，并在覆盖范围里声明")
    ap.add_argument("--era", default="古装", choices=["古装", "现代", "架空"],
                    help="题材，决定时代错位词黑名单")
    ap.add_argument("--lang", default="zh", choices=["zh", "any"],
                    help="提示词语言要求：zh=全中文（默认，检查英文残留），any=不检查")
    ap.add_argument("--guard", default="header", choices=["header", "unit"],
                    help="负向清单放在哪：header=剧本级约束头每次带上（默认，不要求单元内有「全局约束」）；"
                         "unit=没有约束头、要求每个生成单元自带「全局约束」")
    ap.add_argument("--verbose", action="store_true",
                    help="需确认项逐条平铺，不聚类、不截断")
    ap.add_argument("--top", type=int, default=DEFAULT_TOP,
                    help=f"聚类时每类展示的明细条数（默认 {DEFAULT_TOP}）")
    ap.add_argument("--only", default=None,
                    help="只跑指定规则，逗号分隔，如 --only W-14,W-05")
    ap.add_argument("--skip", default=None,
                    help="跳过指定规则，逗号分隔，如 --skip W-14")
    ap.add_argument("--require-units", action="store_true",
                    help="没有「生成单元」头直接判为必须改（交付闸开关，默认关闭）")
    ap.add_argument("--format", default="md", choices=["md", "json"],
                    help="--batch 的输出格式，默认 md")
    ap.add_argument("--form", default="txt", choices=["txt", "md"],
                    help="--batch 扫哪种稿：txt=八字段镜头稿（默认，第N集*.txt）；"
                         "md=九字段单元稿（第N集*.md，含 生成稿/ 子目录）。"
                         "两种形态口径不同、数字不可混比；选了哪种会印在报告开头。"
                         "注意与 --format（输出格式）不是一个参数")
    return ap


def parse_only(args):
    """--only/--skip → 允许执行的规则集合；None 表示全跑。

    未知规则号直接报错退出（返回 None 之外用 `args.bad_codes` 传递）。
    曾经写 `--only W-99` 会得到空集合：一条规则都没跑，报告照样印
    「✅ 必须改：0 项 / 需确认：0 项」，看起来比全跑还干净。
    """
    only = None
    if args.only:
        only = {c.strip().upper() for c in args.only.split(",") if c.strip()}
    if args.skip:
        skip = {c.strip().upper() for c in args.skip.split(",") if c.strip()}
        base = set(RULES) if only is None else only
        only = base - skip
    bad = sorted((only or set()) - set(RULES))
    args.bad_codes = bad
    return only


def main():
    force_utf8_stdout()
    ap = build_parser()
    args = ap.parse_args()
    args.only = parse_only(args)
    args.source_text = None

    if args.bad_codes:
        print(f"未知规则号：{', '.join(args.bad_codes)}——本库共 {len(RULES)} 条，"
              f"{min(RULES)}~{max(RULES)}；拼错等于一条都没跑")
        return 2

    if not args.path and not args.batch:
        print("需要指定分镜文件，或用 --batch 指定目录")
        return 2
    if args.batch:
        return run_batch(args)

    if not os.path.isfile(args.path):
        print(f"找不到文件: {args.path}")
        return 2

    # --source：把散文剧本原文读进来并归一化，供 W-38 逐字比对。
    # 读不了就是「没查成」——退 2，不许退化成「没报问题」。
    if args.source:
        if not os.path.isfile(args.source):
            print(f"找不到原文文件: {args.source}"
                  f"（--source 要的是散文剧本原文，如 work/剧本原文.txt）")
            return 2
        args.source_text = SB.norm_line(
            SB.strip_docx_tags(read_text_any(args.source)))
        if not args.source_text:
            print(f"原文文件是空的: {args.source}——没有可比对的台词")
            return 2

    rep = LintReport(args.path, allowed=args.only)
    lines, units, implicit = parse_file(args.path)
    rep.implicit = implicit
    if args.require_units and implicit:
        rep.p("P-04", "本稿没有「生成单元」头：P-04（4–15s 生成范围）与 P-07（跨场）无法执行，"
                      "交付闸要求按生成单元交付")
    run_checks(lines, units, args, rep)
    render_single(rep, args)
    return 1 if rep.P else 0
