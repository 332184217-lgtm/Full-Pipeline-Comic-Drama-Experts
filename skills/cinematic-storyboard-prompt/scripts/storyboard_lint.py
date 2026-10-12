#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
storyboard_lint.py —— 分镜机械性自检器（交付总闸的 A 类自动扫描）

把"能机械判定"的问题全部自动扫出来，人只看剩下的。
它**不做审美判断、不改文件**，只报问题。

用法：
    python storyboard_lint.py <分镜.md> [--scenes "1-1:1-35,1-2:36-81"] [--source <原文.md>]

输入格式（本库 Seedance 分镜脚本约定）：
    ### 生成单元 01 ｜ 14.5s ｜ 覆盖 镜头 1-9 ｜ 场 1-1 雨巷
    > [00:00-00:03] 镜头1｜Static Wide 大全景：……
    > 全局约束：……
"""
import argparse
import os
import re
import sys
from collections import Counter

# ---------- 规则表（可按项目扩展）----------

# 时代/世界观错位词（古装题材默认黑名单；现代题材请改用 --era modern 关闭）
ANACHRONISM = {
    "古装": ["路灯", "电灯", "霓虹", "电线", "玻璃窗", "金属栏杆", "塑料", "水泥",
             "汽车", "手机", "手表", "拉链", "手电筒", "屏幕", "LED"],
}

# 外观重述词（多参生视频时，外观应交给参考图，不该写进画面描述）
APPEARANCE_WORDS = ["发型", "头发", "短发", "长发", "束发", "脸型", "五官",
                    "服饰", "服装", "衣料", "材质", "款式的", "身高", "体型"]

# 绝对化/矛盾表述（容易与场景图/其他设定打架）
# 注意：不列「唯一光源」——幻境等场景里单光源是合法的
ABSOLUTE_WORDS = ["唯一的光", "唯一的暖色", "唯一的暖色块", "只有一盏"]

# 群像人数（只查"同一主体的人数是否一致"）。
# 不查 一/两 —— 它们通常是合法用法（"另一人""两人对峙"），查了只会产生噪音。
GROUP_RE = re.compile(r"([一二三四五六七八九十\d]+)\s*(?:名|人|双)\s*(黑衣人|追兵|手下|随从|护卫|众人)?")

UNIT_RE = re.compile(r"^#{2,4}\s*生成单元\s*(\d+)\s*[｜|]\s*([\d.]+)\s*s\s*[｜|]\s*(.*)$")
SHOT_RE = re.compile(r"^>?\s*\[(\d+):([\d.]+)-(\d+):([\d.]+)\]\s*镜头(\d+)[｜|](.*)$")
REF_RE = re.compile(r"@图(\d+)")


def sec(m, s):
    return int(m) * 60 + float(s)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("path")
    ap.add_argument("--scenes", default="", help='场次分界，如 "1-1:1-35,1-2:36-81"')
    ap.add_argument("--source", default="", help="原文文件（用于台词保留检查）")
    ap.add_argument("--era", default="古装", choices=["古装", "现代", "架空"],
                    help="题材，决定时代错位词黑名单")
    args = ap.parse_args()

    if not os.path.isfile(args.path):
        print(f"找不到文件: {args.path}")
        return 2
    lines = open(args.path, encoding="utf-8", errors="ignore").read().split("\n")

    units = []          # (编号, 声明时长, 场次, [镜头...], 是否有全局约束, 起止行)
    cur = None
    for i, l in enumerate(lines, 1):
        m = UNIT_RE.match(l.strip())
        if m:
            if cur:
                units.append(cur)
            cur = {"no": int(m.group(1)), "decl": float(m.group(2)),
                   "scene": m.group(3).strip(), "shots": [], "guard": False,
                   "line": i, "refs": set(), "text": []}
            continue
        if cur is None:
            continue
        cur["text"].append(l)
        if "全局约束" in l:
            cur["guard"] = True
        for r in REF_RE.findall(l):
            cur["refs"].add(int(r))
        s = SHOT_RE.match(l.strip())
        if s:
            cur["shots"].append({
                "n": int(s.group(5)),
                "start": sec(s.group(1), s.group(2)),
                "end": sec(s.group(3), s.group(4)),
                "size": s.group(6).split("：")[0].strip(),
                "body": s.group(6),
                "line": i,
            })
    if cur:
        units.append(cur)

    P = []   # problems
    W = []   # warnings

    # 1) 镜号连续唯一
    alln = [sh["n"] for u in units for sh in u["shots"]]
    if alln:
        exp = list(range(1, len(alln) + 1))
        if alln != exp:
            miss = sorted(set(exp) - set(alln))
            dup = [n for n, c in Counter(alln).items() if c > 1]
            P.append(f"镜号不连续/重复：共{len(alln)}个，应为1-{len(alln)}；"
                     f"缺{miss or '无'}；重复{dup or '无'}")

    # 2/3) 单元时长与时间轴
    for u in units:
        if not u["shots"]:
            P.append(f"单元{u['no']:02d}：没有解析到镜头")
            continue
        first, last = u["shots"][0]["start"], u["shots"][-1]["end"]
        actual = round(last - first, 2)
        if abs(actual - u["decl"]) > 0.01:
            P.append(f"单元{u['no']:02d}：声明{u['decl']}s，时间轴实际{actual}s（差{round(actual-u['decl'],2)}s）")
        if not (4 <= u["decl"] <= 15):
            P.append(f"单元{u['no']:02d}：时长{u['decl']}s 超出 4–15s 生成范围")
        for a, b in zip(u["shots"], u["shots"][1:]):
            if abs(a["end"] - b["start"]) > 0.01:
                P.append(f"单元{u['no']:02d}：镜头{a['n']}结束{a['end']}s ≠ 镜头{b['n']}开始{b['start']}s（时间轴断裂）")
        if u["shots"][0]["start"] != 0:
            W.append(f"单元{u['no']:02d}：时间轴不是从 0 开始（{u['shots'][0]['start']}s）")
        if not u["guard"]:
            P.append(f"单元{u['no']:02d}：缺「全局约束」（负向清单）")
        if len(u["refs"]) > 9:
            P.append(f"单元{u['no']:02d}：引用了 {len(u['refs'])} 张图，超过上限 9")

    # 4) 跨场检测
    if args.scenes:
        bounds = []
        for part in args.scenes.split(","):
            k, rng = part.split(":")
            lo, hi = rng.split("-")
            bounds.append((k.strip(), int(lo), int(hi)))
        for u in units:
            if not u["shots"]:
                continue
            a, b = u["shots"][0]["n"], u["shots"][-1]["n"]
            hit = [k for k, lo, hi in bounds if not (b < lo or a > hi)]
            if len(hit) > 1:
                P.append(f"单元{u['no']:02d}（镜头{a}-{b}）：**跨场** {'/'.join(hit)} —— 一次生成里换场，风险高")

    # 5) 时代错位词
    bad = ANACHRONISM.get(args.era, [])
    if bad:
        for u in units:
            for i, l in enumerate(u["text"], u["line"]):
                for w in bad:
                    if w in l and "不出现任何现代物件" not in l and "禁用" not in l:
                        W.append(f"单元{u['no']:02d} L{i}：出现「{w}」（{args.era}题材可能穿帮，确认是否为禁用清单里的列举）")

    # 6) 外观重述（只看时间轴行；兼容带/不带 > 前缀两种写法）
    for u in units:
        for i, l in enumerate(u["text"], u["line"]):
            if "[00:" not in l or "镜头" not in l:
                continue
            for w in APPEARANCE_WORDS:
                if w in l:
                    W.append(f"单元{u['no']:02d} L{i}：画面描述里出现「{w}」——多参生视频时外观应交给参考图")

    # 7) 绝对化表述
    for u in units:
        for i, l in enumerate(u["text"], u["line"]):
            for w in ABSOLUTE_WORDS:
                if w in l:
                    W.append(f"单元{u['no']:02d} L{i}：出现绝对化表述「{w}」——确认与场景图光源是否一致")

    # 8) 群像人数一致性（同一主体的人数字不能变）
    whole = "\n".join(l for u in units for l in u["text"])
    # 前文若有"另一/两人一/两人中间/中间那/其中一"，这些是合法用法，跳过
    groups = {}
    for m in GROUP_RE.finditer(whole):
        num, noun = m.group(1), (m.group(2) or "群像")
        prev = whole[max(0, m.start() - 3):m.start()]
        if any(k in prev for k in ["另", "两人一", "两人中", "中间那", "其中"]):
            continue
        groups.setdefault(noun, Counter())[num] += 1
    for noun, c in groups.items():
        nums = [n for n in c if n not in ("一", "两")]
        if len(set(nums)) > 1:
            W.append(f"「{noun}」的人数字不统一：" + "、".join(f"{k}×{v}" for k, v in sorted(c.items())))

    # 9) 参考图汇总
    allrefs = set()
    for u in units:
        allrefs |= u["refs"]
    if allrefs:
        print(f"引用图：{', '.join('@图%d' % r for r in sorted(allrefs))}")
    print(f"解析：{len(units)} 个生成单元，{len(alln)} 个镜头，"
          f"总时长 {round(sum(u['decl'] for u in units), 2)}s\n")

    print("=" * 62)
    if P:
        print(f"❌ 必须改（{len(P)} 项）")
        for x in P:
            print("  •", x)
    else:
        print("✅ 必须改：0 项")
    print()
    if W:
        print(f"⚠️  需确认（{len(W)} 项）")
        for x in W[:60]:
            print("  •", x)
        if len(W) > 60:
            print(f"  …另有 {len(W)-60} 项")
    else:
        print("⚠️  需确认：0 项")
    print("=" * 62)
    return 1 if P else 0


if __name__ == "__main__":
    sys.exit(main())
