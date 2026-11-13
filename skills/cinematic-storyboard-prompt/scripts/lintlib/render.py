# -*- coding: utf-8 -*-
"""单文件报告渲染。

需确认项 ≤12 条时逐条平铺（与历史输出一致），超过则按规则聚类——
否则 40 集扫下来是一屏 300 条，真问题会被淹掉。
"""
import re

from .parser import shot_of  # noqa: F401  (保留：外部可能从这里取)
from .spec import FLAT_THRESHOLD, RULES

def _strip_unit_prefix(rep, msg):
    """隐式单单元文件里，「单元01 」这个前缀没有信息量，显示时去掉。"""
    if rep.implicit and msg.startswith("单元01 L"):
        return msg[5:]        # 去掉 "单元01 "，保留 "L20：…"
    if rep.implicit and msg.startswith("单元01 "):
        return msg[5:]
    return msg


def render_coverage(rep, args):
    off = {c[0] for c in rep.coverage}
    out = ["覆盖范围", f"  已注册 {len(RULES)} 条规则；本稿执行 {len(RULES) - len(off)} 条"]
    for item in rep.coverage:
        out.append(f"  未执行 {item[0]}：{item[1]}")
    out.append("  说明：--guard unit 才要求单元自带「全局约束」；--only/--skip 可只看某几条规则")
    out.append("")
    return "\n".join(out)


def render_detail(rep, f, idx):
    if f.code == "W-14":
        return f"    {idx}. ×{f.hits}  {f.key[:70]}"
    msg = _strip_unit_prefix(rep, f.msg)
    prefix = ""
    if f.shot and "镜头" not in msg.split("：")[0]:
        prefix = f"镜头{f.shot}（L{f.line}）  " if f.line else f"镜头{f.shot}  "
        msg = re.sub(r"^L\d+：", "", msg)
    return f"    {idx}. {prefix}{msg}"


def render_grouped(rep, args):
    counts = rep.counts()
    order = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    n14 = counts.get("W-14", 0)
    share = f"，模板句占 {round(n14 * 100 / len(rep.W))}%" if n14 and len(rep.W) else ""
    out = [f"⚠️  需确认（{len(rep.W)} 项，归并为 {len(order)} 类{share}）", ""]
    for code, n in order:
        r = RULES[code]
        hits = rep.hits_of(code)
        tail = f"{n} 项" + (f" / {hits} 处" if hits > n else "")
        out.append(f"  {code}  {r.title}  —  {tail}  [{r.level} · {r.fix}]")
    out.append("")
    out.append(f"  明细（每类前 {args.top} 条；--verbose 看全部 {len(rep.W)} 条）")
    for code, _ in order:
        items = [f for f in rep.W if f.code == code]
        if RULES[code].agg in ("sentence", "word"):
            items = sorted(items, key=lambda f: -f.hits)
        shown = items[:args.top]
        hits = sum(f.hits for f in items)
        unit_word = "句" if RULES[code].agg == "sentence" else "项"
        out.append(f"  {code}（{len(items)} {unit_word}"
                   + (f" / {hits} 处" if hits > len(items) else "") + "）")
        for k, f in enumerate(shown, 1):
            out.append(render_detail(rep, f, k))
        if len(items) > len(shown):
            out.append(f"    …另有 {len(items) - len(shown)} 项")
    return "\n".join(out)


def render_scope(rep, args):
    """--only/--skip 时**必须**声明这次只跑了哪几条。

    这段一度只在「需确认超过 12 项」时才印，于是最需要它的场景反而看不到：
    `--only W-01` 跑一份有 3 处 P-09 的稿子，输出是干净的
    「✅ 必须改：0 项 / ⚠️ 需确认：0 项」——看起来比全跑还健康。
    范围一旦被收窄，结论就必须跟着收窄，否则「0 项」是假的。
    """
    if args.only is None:
        return ""
    ran = sorted(args.only & set(RULES))
    off = sorted(set(RULES) - args.only)
    out = [f"运行范围：{len(ran)}/{len(RULES)} 条规则（--only/--skip 收窄）"]
    if off:
        out.append(f"  未执行 {len(off)} 条：{' '.join(off)}")
        out.append("  ⚠️ 下面的「0 项」只代表已执行的规则；整份稿是否合规，"
                   "要不带 --only/--skip 再跑一次")
    out.append("")
    return "\n".join(out)


def render_single(rep, args):
    if rep.allrefs:
        print(f"引用图：{', '.join('@图%d' % r for r in sorted(rep.allrefs))}")
    print(f"解析：{len(rep.units)} 个生成单元，{len(rep.alln)} 个镜头，"
          f"总时长 {rep.decl_total}s\n")

    scope = render_scope(rep, args)
    if scope:
        print(scope)

    flat = len(rep.W) <= FLAT_THRESHOLD or args.verbose
    # 传了 --scenes 就必须把覆盖范围印出来：场次区间没盖全镜头时，
    # P-07 的「0 项」和「全查过了」根本不是一回事。
    # **标了 must 的降级在 flat 模式也必须印**：flat 模式原本一律不印覆盖范围，
    # 于是「W-32 按场统计未执行」这类真降级会在干净的小报告里直接消失——
    # 越是「0 项」的报告越需要它。没标 must 的（如「未传 --scenes」这种每次默认
    # 都会发生的参数缺省）不进 flat，否则每份报告都要多五行噪音。
    must = any(len(c) > 2 and c[2] for c in rep.coverage)
    if not flat or args.scenes or must:
        print(render_coverage(rep, args))

    narrowed = f"（仅 {len(args.only)} 条规则）" if args.only is not None else ""
    print("=" * 62)
    if rep.P:
        print(f"❌ 必须改（{len(rep.P)} 项）{narrowed}")
        for f in rep.P:
            print("  •", f.msg)
    else:
        print(f"✅ 必须改：0 项{narrowed}")
    print()
    if rep.W:
        if flat:
            print(f"⚠️  需确认（{len(rep.W)} 项）")
            for f in rep.W:
                print("  •", f.msg)
        else:
            print(render_grouped(rep, args))
    else:
        print(f"⚠️  需确认：0 项{narrowed}")
    print("=" * 62)
