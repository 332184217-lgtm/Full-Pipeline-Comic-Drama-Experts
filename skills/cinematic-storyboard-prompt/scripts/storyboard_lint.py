#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
storyboard_lint.py —— 分镜机械性自检器（交付总闸的 A 类自动扫描）

把"能机械判定"的问题全部自动扫出来，人只看剩下的。
它**不做审美判断、不改文件**，只报问题。

用法：
    python storyboard_lint.py <分镜.md> [--scenes "1-1:1-35,1-2:36-81"] [--source <原文.md>]

输入格式（本库 Seedance 分镜脚本约定，提示词全中文）：
    ### 生成单元 01 ｜ 14.5 秒 ｜ 覆盖 镜头 1-9 ｜ 场 1-1 雨巷
    [00:00-00:03] 镜头1｜固定机位 大全景：……
    全局约束：……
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

# 抽象词 / 不可见的心理描写（分镜画面层不该出现——模型画不出来，必须转成可见动作）
ABSTRACT_WORDS = ["卸力", "勉强", "气势", "气场", "狼狈", "从容", "试图", "企图",
                  "心里", "心中", "似乎", "仿佛", "显得", "压迫感", "神态",
                  "心生", "暗想", "不由"]

# 群像人数（只查"同一主体的人数是否一致"）。
# 不查 一/两 —— 它们通常是合法用法（"另一人""两人对峙"），查了只会产生噪音。
GROUP_RE = re.compile(r"([一二三四五六七八九十\d]+)\s*(?:名|人)\s*(死士|黑衣人|追兵|手下|随从|护卫|众人)?")

# 英文残留：本库提示词要求全中文，只允许下面这几类拉丁字母
# （产品名 / 品牌名 / 单位 / 文件扩展名），其余一律视为残留
LATIN_RE = re.compile(r"[A-Za-z]{2,}")
LATIN_ALLOW = {"seedance", "jimeng", "kling", "panavision", "os", "fps",
               "png", "jpg", "jpeg", "webp", "gif",
               "mp4", "mov", "wav", "mp3", "md", "txt", "docx", "xlsx", "pptx"}

UNIT_RE = re.compile(r"^#{2,4}\s*生成单元\s*(\d+)\s*[｜|]\s*([\d.]+)\s*(?:s|秒)[^｜|]*[｜|]\s*(.*)$")
# 时间轴段头（旧写法）：秒数直写 [0-1.5]，或分秒写法 [00:00-00:01.5]
SHOT_RE = re.compile(
    r"^>?\s*\[(?:(?P<sh>\d+):(?P<ss>[\d.]+)|(?P<s>[\d.]+))"
    r"-(?:(?P<eh>\d+):(?P<es>[\d.]+)|(?P<e>[\d.]+))\]\s*镜头(?P<n>\d+)[｜|](?P<body>.*)$")
# 九字段块（本库默认写法）：镜头编号 / 时长 / 景别 / 运镜提示 / 画面描述 / 音效 / 焦点 / 衔接逻辑 / 情绪&节奏
SHOTNO_RE = re.compile(r"^镜头编号[：:]\s*(\d+)")
DUR_RE = re.compile(r"^时长[：:]\s*([\d.]+)\s*秒(?:\s*[（(]\s*([\d.]+)\s*[-–]\s*([\d.]+)\s*[）)])?")
SIZE_RE = re.compile(r"^景别[：:]\s*(.+?)\s*$")
DESC_RE = re.compile(r"^画面描述[：:]\s*(.+?)\s*$")
MV_RE = re.compile(r"^运镜提示[：:]\s*(.+?)\s*$")
EMO_RE = re.compile(r"^情绪&节奏[：:]\s*(.+?)\s*$")
REF_LINE_RE = re.compile(r"^(参考|固定)[^：:]*[：:]\s*(.*)$")
REF_RE = re.compile(r"@图(\d+)")

# 时间轴步长：本库要求 0.5 秒为步长
STEP = 0.5


def tsec(h, s, plain):
    """把时间轴起点/终点转成秒；plain 非空＝秒数直写，否则为 mm:ss。"""
    return float(plain) if plain is not None else int(h) * 60 + float(s)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("path")
    ap.add_argument("--scenes", default="", help='场次分界，如 "1-1:1-35,1-2:36-81"')
    ap.add_argument("--source", default="", help="原文文件（用于台词保留检查）")
    ap.add_argument("--era", default="古装", choices=["古装", "现代", "架空"],
                    help="题材，决定时代错位词黑名单")
    ap.add_argument("--lang", default="zh", choices=["zh", "any"],
                    help="提示词语言要求：zh=全中文（默认，检查英文残留），any=不检查")
    ap.add_argument("--guard", default="header", choices=["header", "unit"],
                    help="负向清单放在哪：header=剧本级约束头每次带上（默认，不要求单元内有「全局约束」）；"
                         "unit=没有约束头、要求每个生成单元自带「全局约束」")
    args = ap.parse_args()

    if not os.path.isfile(args.path):
        print(f"找不到文件: {args.path}")
        return 2
    lines = open(args.path, encoding="utf-8", errors="ignore").read().split("\n")

    units = []          # (编号, 声明时长, 场次, [镜头...], 是否有全局约束, 起止行)
    cur = None
    cur_shot = None
    for i, l in enumerate(lines, 1):
        m = UNIT_RE.match(l.strip())
        if m:
            if cur:
                units.append(cur)
            cur = {"no": int(m.group(1)), "decl": float(m.group(2)),
                   "scene": m.group(3).strip(), "shots": [], "guard": False,
                   "line": i, "refs": set(), "text": []}
            cur_shot = None
            continue
        if cur is None:
            continue
        # 生成单元结束后的修订说明/待确认/附录不是提示词正文，避免误报
        if re.match(r"^#{2,}\s*(八、修订说明|九、待确认|附[:：]|附：|附录)", l.strip()):
            units.append(cur)
            cur = None
            cur_shot = None
            continue
        cur["text"].append(l)
        if "全局约束" in l:
            cur["guard"] = True
        for r in REF_RE.findall(l):
            cur["refs"].add(int(r))
        s = SHOT_RE.match(l.strip())
        if s:
            cur["shots"].append({
                "n": int(s.group("n")),
                "start": tsec(s.group("sh"), s.group("ss"), s.group("s")),
                "end": tsec(s.group("eh"), s.group("es"), s.group("e")),
                "size": s.group("body").split("：")[0].strip(),
                "body": s.group("body"),
                "plain": s.group("s") is not None,
                "dur": None, "rng": None, "line": i,
            })
            cur_shot = None
            continue
        m = SHOTNO_RE.match(l.strip())
        if m:
            cur_shot = {"n": int(m.group(1)), "dur": None, "rng": None,
                        "start": None, "end": None, "size": "", "body": "",
                        "plain": True, "line": i}
            cur["shots"].append(cur_shot)
            continue
        if cur_shot is not None:
            m = DUR_RE.match(l.strip())
            if m:
                cur_shot["dur"] = float(m.group(1))
                if m.group(2) is not None:
                    cur_shot["rng"] = (float(m.group(2)), float(m.group(3)))
                continue
            m = SIZE_RE.match(l.strip())
            if m:
                cur_shot["size"] = m.group(1)
                continue
            m = MV_RE.match(l.strip())
            if m:
                cur_shot["mv"] = m.group(1)
                continue
            m = EMO_RE.match(l.strip())
            if m:
                cur_shot["emo"] = m.group(1)
                continue
            m = DESC_RE.match(l.strip())
            if m:
                cur_shot["body"] = m.group(1)
                continue
        m = REF_LINE_RE.match(l.strip())
        if m:
            cur.setdefault("ref_lines", []).append(
                (m.group(1), frozenset(REF_RE.findall(m.group(2)))))
    if cur:
        units.append(cur)

    P = []   # problems
    W = []   # warnings

    # 0) 九字段块：按「时长」累计补齐 start/end，并核对括号里的区间
    for u in units:
        t = 0.0
        for sh in u["shots"]:
            if sh["start"] is None:
                d = sh["dur"] if sh["dur"] is not None else 0.0
                sh["start"], sh["end"] = t, round(t + d, 2)
                if sh["rng"] and (abs(sh["rng"][0] - sh["start"]) > 0.01
                                  or abs(sh["rng"][1] - sh["end"]) > 0.01):
                    W.append(f"单元{u['no']:02d} 镜头{sh['n']}：时长区间写 {sh['rng'][0]:g}-{sh['rng'][1]:g}，"
                             f"按累计应为 {sh['start']:g}-{sh['end']:g}")
            t = sh["end"]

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
        if args.guard == "unit" and not u["guard"]:
            W.append(f"单元{u['no']:02d}：没有「全局约束」（--guard unit 要求每单元自带负向清单）")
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

    # 6) 外观重述（只看画面描述：字段块的「画面描述：」行，或旧时间轴行）
    for u in units:
        for i, l in enumerate(u["text"], u["line"]):
            st = l.strip()
            if not (DESC_RE.match(st) or SHOT_RE.match(st)):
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

    # 9) 英文残留（本库要求提示词全中文；产品名/单位/扩展名在白名单里）
    if args.lang == "zh":
        found = {}
        for u in units:
            for i, l in enumerate(u["text"], u["line"]):
                for w in LATIN_RE.findall(l):
                    if w.lower() in LATIN_ALLOW:
                        continue
                    found.setdefault(w, f"L{i}")
        if found:
            W.append("英文残留（本库要求全中文，仅允许产品名/单位/文件扩展名）："
                     + "、".join(f"{w}（{loc}）" for w, loc in sorted(found.items())))

    # 10) 时间写法：秒数直写 + 0.5 秒步长
    ms_fmt = [(u["no"], sh["n"]) for u in units for sh in u["shots"] if not sh["plain"]]
    if ms_fmt:
        W.append("时间轴用了分秒格式（本库要求秒数直写，如 [0-1.5]）："
                 + "、".join(f"单元{u:02d} 镜头{n}" for u, n in ms_fmt[:6])
                 + ("…" if len(ms_fmt) > 6 else ""))
    off = []
    for u in units:
        for sh in u["shots"]:
            for v in (sh["start"], sh["end"]):
                if abs(v / STEP - round(v / STEP)) > 1e-6:
                    off.append(f"单元{u['no']:02d} 镜头{sh['n']}={v:g}s")
    if off:
        W.append(f"时间边界不是 {STEP:g} 秒的整数倍（本库要求 {STEP:g} 秒步长）："
                 + "、".join(off[:8]) + ("…" if len(off) > 8 else ""))

    # 11) 冗余自检（跨层 / 跨字段重复——最容易被忽略的一类）
    # 11a 「参考」与「固定」的 @图 完全相同 → 两行是一回事
    for u in units:
        refs = dict(u.get("ref_lines", []))
        if "参考" in refs and "固定" in refs and refs["参考"] == refs["固定"]:
            W.append(f"单元{u['no']:02d}：「参考」与「固定」的 @图 完全相同——合并成一行")
    # 11b 「运镜提示」里重复了「景别」
    for u in units:
        for sh in u["shots"]:
            sz, mv = (sh.get("size") or "").strip(), (sh.get("mv") or "")
            if sz and sz in mv:
                W.append(f"单元{u['no']:02d} 镜头{sh['n']}：运镜提示里重复了景别「{sz}」")
    # 11c 「情绪&节奏」写了与「时长」重复 / 不改变生成结果的注解
    for u in units:
        for sh in u["shots"]:
            emo = sh.get("emo") or ""
            if "秒" in emo or "无台词" in emo or "建立镜头" in emo:
                W.append(f"单元{u['no']:02d} 镜头{sh['n']}：情绪&节奏里有冗余注解「{emo}」"
                         f"——秒数与「时长」字段重复，镜种注解不改变生成结果")
    # 11e 画面描述里出现抽象词 / 心理描写（模型画不出来，要转成可见动作）
    for u in units:
        for i, l in enumerate(u["text"], u["line"]):
            if not DESC_RE.match(l.strip()):
                continue
            for w in ABSTRACT_WORDS:
                if w in l:
                    W.append(f"单元{u['no']:02d} L{i}：画面描述里出现抽象词「{w}」"
                             f"——模型画不出来，转成可见动作")
    # 11f 画面描述出现画外因果（写了画面里看不到的：不在画面的目标、心理状态、因果推理、没做什么）
    OFFSCREEN_TRIGGERS = [
        # 不在画面里的目标/地点
        "朝破庙", "逃向", "奔向", "跃向", "扑向", "躲进", "冲进",
        # 心理状态 / 意图
        "紧追不舍", "等待指令", "蓄势待发",
        # 描述"没做什么"
        "没有继续", "没有出手",
        # 因果词
        "顺势",
    ]
    for u in units:
        for i, l in enumerate(u["text"], u["line"]):
            st = l.strip()
            # 跳过修订说明区域
            if st.startswith("**v") or st.startswith("- 镜头") or st.startswith("| "):
                continue
            if not DESC_RE.match(st):
                continue
            for w in OFFSCREEN_TRIGGERS:
                if w in l:
                    W.append(f"单元{u['no']:02d} L{i}：画面描述里出现画外因果「{w}」"
                             f"——只写当下画面可见的动作/物品/表情，不写画面里看不到的目标/意图/因果")
    # 11g 单元正文里出现 AI 读不到的元数据 / 重复约束（@图编号、全局：时长/画幅/帧率、参考图约束句）
    # 规则：单元正文只写角色名/场景名，不写 @图N；@图编号只出现在资产表和画面描述里的具体引用
    META_RE = re.compile(r"@图\d+")
    REPEATED_REF_CONSTRAINTS = ["外观一律", "参考图为准", "全程不变"]
    EXPLANATORY_PHRASES = [
        "做铺垫", "留出动机", "为镜头", "为整场", "第一次露出来", "露出来",
        "本镜把", "意味着", "解释", "不是", "而是", "升级为",
    ]
    for u in units:
        for i, l in enumerate(u["text"], u["line"]):
            st = l.strip()
            # 跳过修订说明区域
            if st.startswith("**v") or st.startswith("- 镜头") or st.startswith("| "):
                continue
            if META_RE.search(st) and st.startswith("参考"):
                W.append(f"单元{u['no']:02d} L{i}：参考行出现 @图编号「{st[:50]}…」"
                         f"——只写角色名/场景名（如'陆霜白 赵横 破庙外'），不写 @图N")
            if st.startswith("参考"):
                for w in REPEATED_REF_CONSTRAINTS:
                    if w in st:
                        W.append(f"单元{u['no']:02d} L{i}：参考行重复约束「{w}」"
                                 f"——约束头已有的规则不要在单元里反复写，只保留角色名/场景名")
            if st.startswith("全局："):
                W.append(f"单元{u['no']:02d} L{i}：出现生产参数行「{st[:50]}…」"
                         f"——时长/画幅/帧率放单元标题，不写进正文")
            if st.startswith(("衔接逻辑：", "画面描述：", "运镜提示：", "焦点：")):
                for w in EXPLANATORY_PHRASES:
                    if w in st:
                        W.append(f"单元{u['no']:02d} L{i}：提示词字段里出现解释性话术「{w}」"
                                 f"——提示词只写可见承接/画面动作；解释放修订说明或审查备注")
    # 11d 同一句（≥18 字）在多个单元原样重复 → 模板句等于没写
    dup = {}
    for u in units:
        for l in u["text"]:
            t = l.strip()
            if len(t) < 18 or t.startswith(("#", "|", ">", "-")):
                continue
            if t.startswith(("光环境", "承接", "参考", "全局")):
                continue
            dup.setdefault(t, []).append(u["no"])
    for t, us in dup.items():
        if len(us) > 1:
            W.append(f"同一句在 {len(us)} 处原样重复（单元{us}）：{t[:44]}…——模板句等于没写，改成这一镜特有的")

    # 12) 参考图汇总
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
