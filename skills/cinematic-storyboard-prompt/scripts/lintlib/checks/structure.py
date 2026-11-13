# -*- coding: utf-8 -*-
"""时轴与结构：时长补齐、镜号连续、单元 4–15s、机位密度、时间轴断裂、跨场。"""
from collections import Counter

from ..patterns import TABLE_HEAD_RE


def check(lines, units, args, rep):
    alln = [sh["n"] for u in units for sh in u["shots"]]

    # 0) 九字段块：按「时长」累计补齐 start/end，并核对括号里的区间
    for u in units:
        t = 0.0
        for sh in u["shots"]:
            if sh["start"] is None:
                d = sh["dur"] if sh["dur"] is not None else 0.0
                sh["start"], sh["end"] = t, round(t + d, 2)
                if sh["rng"] and (abs(sh["rng"][0] - sh["start"]) > 0.01
                                  or abs(sh["rng"][1] - sh["end"]) > 0.01):
                    rep.w("W-01",
                          f"单元{u['no']:02d} 镜头{sh['n']}：时长区间写 {sh['rng'][0]:g}-{sh['rng'][1]:g}，"
                          f"按累计应为 {sh['start']:g}-{sh['end']:g}",
                          unit=u["no"], shot=sh["n"], line=sh["line"])
            t = sh["end"]
        if u["decl"] == 0:      # 隐式单元：没有单元头，声明时长取累计
            u["decl"] = round(t, 2)

    # 1) 镜号连续唯一
    # 0 镜 ≠ 没问题：格式对不上时必须报错，不能报全绿骗人
    # v2 表格（ADR-003）也要算进来：表格在、镜头 0 个 = 解析器没接上，不是稿子合格。
    has_table = any(TABLE_HEAD_RE.match(l.strip()) for l in lines)
    if not alln and (has_table or any(("镜头" in l) or ("Shot" in l) for l in lines)):
        rep.p("P-06",
              "未能解析出任何镜头——文件里明明有镜头内容，但格式不符合本库约定："
              "v2 交付稿需 `| 镜号 | 景别 | … |` 表头 + 每行以镜号开头；"
              "九/八字段块需以「镜头编号：12」或「镜头编号 (Shot No.)：Shot 1」开头，"
              "时间轴写法需「[00:00-00:03] 镜头1｜…」。先对齐格式，否则本次检查全部空转")
    if alln:
        exp = list(range(1, len(alln) + 1))
        if alln != exp:
            miss = sorted(set(exp) - set(alln))
            dup = [n for n, c in Counter(alln).items() if c > 1]
            rep.p("P-01",
                  f"镜号不连续/重复：共{len(alln)}个，应为1-{len(alln)}；"
                  f"缺{miss or '无'}；重复{dup or '无'}")

    # 2/3) 单元时长与时间轴
    for u in units:
        if not u["shots"]:
            rep.p("P-06", f"单元{u['no']:02d}：没有解析到镜头", unit=u["no"])
            continue
        first, last = u["shots"][0]["start"], u["shots"][-1]["end"]
        actual = round(last - first, 2)
        if abs(actual - u["decl"]) > 0.01:
            rep.p("P-02",
                  f"单元{u['no']:02d}：声明{u['decl']}s，时间轴实际{actual}s（差{round(actual-u['decl'],2)}s）",
                  unit=u["no"])
        if u.get("implicit"):
            if u["decl"] == 0:
                rep.p("P-04",
                      "整份文件没解析到任何时长——每镜需有「时长：2.5 秒」"
                      "或情绪行括号内「（2.5秒…）」，否则时长类检查全部空转",
                      unit=u["no"])
            else:
                rep.coverage.append(
                    ("P-04", "本稿没有「生成单元」头，整份按单个隐式单元处理；"
                             "该规则只对拆好单元的交付稿生效"))
        elif u["decl"] == 0:
            rep.p("P-04",
                  f"单元{u['no']:02d}：没解析到时长（每镜需有「时长：2.5 秒」"
                  f"或情绪行括号内「（2.5秒…）」）——时长类检查本次跳过",
                  unit=u["no"])
        elif not (4 <= u["decl"] <= 15):
            rep.p("P-04", f"单元{u['no']:02d}：时长{u['decl']}s 超出 4–15s 生成范围", unit=u["no"])
        # P-08 / W-18：单元机位密度。ADR-001 冲突 #1——时长由模型定、机位由注意力定，两量不换算。
        # 只能在「有真实单元头」时查：implicit 单单元的镜头数是整集的镜数，不是单元机位。
        if u.get("implicit"):
            rep.coverage.append(
                ("P-08", "同 P-04：没有「生成单元」头时机位密度按整集算无意义，"
                         "该规则只对拆好单元的交付稿生效"))
        elif u["shots"]:
            n_sh = len(u["shots"])
            if n_sh > 12:
                rep.p("P-08",
                      f"单元{u['no']:02d}：{n_sh} 个机位超过上限 12（注意力预算，"
                      f"见 docs/adr/ADR-001-storyboard-rule-conflicts.md 冲突 #1）",
                      unit=u["no"])
            elif n_sh >= 9 and u["decl"]:
                avg = u["decl"] / n_sh
                if avg < 1.2:
                    rep.w("W-18",
                          f"单元{u['no']:02d}：{n_sh} 个机位、均值 {avg:.2f}s/镜（< 1.2s）"
                          f"——注意力会被稀释，压到 8 机位以内或给足时长",
                          unit=u["no"])
        for a, b in zip(u["shots"], u["shots"][1:]):
            if abs(a["end"] - b["start"]) > 0.01:
                rep.p("P-03",
                      f"单元{u['no']:02d}：镜头{a['n']}结束{a['end']}s ≠ 镜头{b['n']}开始{b['start']}s（时间轴断裂）",
                      unit=u["no"], shot=b["n"], line=b["line"])
        if u["shots"][0]["start"] != 0:
            rep.w("W-02", f"单元{u['no']:02d}：时间轴不是从 0 开始（{u['shots'][0]['start']}s）",
                  unit=u["no"])
        if args.guard == "unit" and not u["guard"]:
            rep.w("W-03", f"单元{u['no']:02d}：没有「全局约束」（--guard unit 要求每单元自带负向清单）",
                  unit=u["no"])
        if len(u["refs"]) > 9:
            rep.p("P-05", f"单元{u['no']:02d}：引用了 {len(u['refs'])} 张图，超过上限 9", unit=u["no"])


    # 4) 跨场检测
    if args.scenes:
        bounds = []
        try:
            for part in args.scenes.split(","):
                k, rng = part.split(":")
                lo, hi = rng.split("-")
                bounds.append((k.strip(), int(lo), int(hi)))
        except ValueError:
            rep.p("P-07", f"--scenes 写法不对：`{args.scenes}`，应为 `8-1:1-26,8-2:27-96`；跨场检测未执行")
            bounds = []
        if bounds:
            # 场次区间必须盖住全部镜头，否则没盖到的那部分等于没查。
            # 曾经 `--scenes "8-1:1-26"` 跑一份 96 镜的稿子：27–96 不在任何场次里，
            # P-07 一条不报，报告写「本稿执行 32 条规则」——覆盖是假的。
            nums = [s["n"] for u in units for s in u["shots"]]
            outside = [n for n in nums if not any(lo <= n <= hi for _, lo, hi in bounds)]
            if outside:
                rep.coverage.append((
                    "P-07",
                    f"--scenes 只覆盖 {len(nums) - len(outside)}/{len(nums)} 镜；"
                    f"镜头 {outside[0]}–{outside[-1]} 等 {len(outside)} 个不在任何场次区间内，"
                    f"这些镜头的跨场判定未执行"))
            for u in units:
                if not u["shots"]:
                    continue
                a, b = u["shots"][0]["n"], u["shots"][-1]["n"]
                hit = [k for k, lo, hi in bounds if not (b < lo or a > hi)]
                if len(hit) > 1:
                    rep.p("P-07",
                          f"单元{u['no']:02d}（镜头{a}-{b}）：**跨场** {'/'.join(hit)} —— 一次生成里换场，风险高",
                          unit=u["no"])
