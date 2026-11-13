# -*- coding: utf-8 -*-
"""批量汇总：40 集一起看，才分得清「某集特有」还是「模板自带」。"""
import glob
import json
import os
import re
from collections import Counter

from .checks import run_checks
from .parser import parse_file
from .spec import LintReport, RULES

def _ep_of(name):
    m = re.search(r"第\s*0*(\d+)\s*集", name)
    return int(m.group(1)) if m else None


# 九字段稿的规范命名：`第NN集_单元稿.md`（聚合器 `--emit` 的产物）。
# 目录里另有 `v3-第8集_九字段.md` 这类历史版本，同名集号会撞车——优先规范命名，
# 其余的按「同一集多份」披露出来，不静默挑一个。
_CANON_MD = re.compile(r"第\s*0*\d+\s*集_单元稿\.md$")

# 备份/归档目录不进候选（见 `_collect_md` 文档）。`_备份-引证清理-20261109/` 是实际存在的
# 陷阱：整套 40 份与现役同名，且 `_` 排序在 `生成稿` 之前。
_NOT_LIVE_SEG = re.compile(r"^(_?备份|_?backup|archive|_?bak$|old$|旧)", re.I)


def collect_batch(dirpath, form="txt"):
    """返回 (待检文件, 说明)。

    `form="txt"`（默认）只吃 `第N集*.txt`（八字段镜头级）；
    `form="md"` 只吃 `第N集*.md`（九字段单元稿，含 `生成稿/` 这样的子目录）。

    **两种形态绝不混在一批里**：九字段有单元头、时长独立，混进来会把两套口径的
    数字搅在一起，而汇总表分不出哪一行是哪种稿。要另一种口径就换 `--form` 再跑一次。

    **但「没被吃」这件事必须说出来**：曾经一个目录里 39 个 .txt + 1 个 .md，
    报告写「39 集」，没人发现少了一集。
    """
    if form == "md":
        return _collect_md(dirpath)
    files, notes = [], []
    for p in glob.glob(os.path.join(dirpath, "**", "*.txt"), recursive=True):
        name = os.path.basename(p)
        m = re.search(r"第\s*0*(\d+)\s*集", name)
        if m:
            files.append((int(m.group(1)), p))
    seen = {}
    for ep, p in sorted(files):
        seen.setdefault(ep, []).append(p)
    uniq, dup = [], []
    for ep, ps in sorted(seen.items()):
        uniq.append(ps[0])
        dup.extend(ps[1:])
    # 只提示**同层**的九字段稿：那才是「和这批 .txt 并列的另一个版本」。
    # 子目录（如 `生成稿/`）是另一种交付形态，整批都不在口径内，逐类比不逐文件更清楚。
    root = os.path.abspath(dirpath)
    for ext in ("*.md", "*.markdown"):
        for p in glob.glob(os.path.join(dirpath, ext)):
            if re.search(r"第\s*0*(\d+)\s*集", os.path.basename(p)):
                notes.append((p, "九字段单元稿不在批量口径内（--batch 只扫八字段 .txt）"))
    sub_md = 0
    for ext in ("*.md", "*.markdown"):
        for p in glob.glob(os.path.join(dirpath, "**", ext), recursive=True):
            if os.path.abspath(os.path.dirname(p)) != root and \
                    re.search(r"第\s*0*(\d+)\s*集", os.path.basename(p)):
                sub_md += 1
    if sub_md:
        notes.append((os.path.join(dirpath, "<子目录>"),
                      f"子目录里另有 {sub_md} 个九字段稿，未纳入本批（口径不同，整批都不扫）"))
    for p in dup:
        notes.append((p, "同一集有多个 .txt，只取了排序第一个"))
    return uniq, notes


def _collect_md(dirpath):
    """`--form md` 那一路：九字段单元稿 `第N集*.md`（含 `生成稿/` 等子目录）。

    两条挑文件的纪律，都是踩出来的：

    1. **备份/归档目录一律不进候选**。`照雪行40集分镜/_备份-引证清理-20261109/`
       里躺着整套 40 份与现役同名的 `第NN集_单元稿.md`，而 `_` 排在 `生成稿` 前面——
       按路径取第一个就会**静默拿旧稿的数字**，报告里一个字都看不出差别。
       排除掉的目录要逐条披露，否则「少算了哪批」又变成没人知道的事。
    2. **同集多份优先规范命名**（`第NN集_单元稿.md`）**且优先 `生成稿/`**，
       落选的（`v3-第8集_九字段.md`／`v4-…`）逐条披露——挑哪个不能是排序的副产品。
    """
    notes = []
    cand, archived = [], {}
    for p in glob.glob(os.path.join(dirpath, "**", "*.md"), recursive=True):
        ep = _ep_of(os.path.basename(p))
        if ep is None:
            continue
        if any(_NOT_LIVE_SEG.search(seg)
               for seg in os.path.relpath(p, dirpath).split(os.sep)[:-1]):
            d = os.path.dirname(p)
            archived[d] = archived.get(d, 0) + 1
            continue
        canon = 0 if _CANON_MD.search(os.path.basename(p)) else 1
        live = 0 if "生成稿" in os.path.relpath(p, dirpath) else 1
        cand.append((ep, (canon, live, p), p))
    seen = {}
    for ep, _rank, p in sorted(cand, key=lambda t: (t[0], t[1])):
        seen.setdefault(ep, []).append(p)
    uniq, dup = [], []
    for ep, ps in sorted(seen.items()):
        uniq.append(ps[0])
        dup.extend(ps[1:])
    for d, n in sorted(archived.items()):
        notes.append((d, f"{n} 个九字段稿在备份/归档目录里，整批未纳入"
                         f"（同集有现役版本，纳入会把旧稿数字混进来）"))
    # 反过来也要说：这批 .txt 没被吃，要那套数字得换 --form 再跑一次。
    n_txt = sum(1 for p in glob.glob(os.path.join(dirpath, "**", "*.txt"), recursive=True)
                if _ep_of(os.path.basename(p)) is not None)
    if n_txt:
        notes.append((dirpath, f"{n_txt} 个八字段 .txt 稿不在本批口径内（--form md 只扫九字段）；"
                               f"要比那套数字请用默认 --form txt 再跑一次"))
    for p in dup:
        notes.append((p, "同一集有多个 .md，取了「生成稿/第NN集_单元稿」优先的那个"))
    return uniq, notes


def classify(n_hit, n_total):
    if not n_total:
        return "—"
    r = n_hit / n_total
    if r >= 0.8:
        return "系统性"
    if r >= 0.25:
        return "多发"
    return "偶发"


def aggregate(reports):
    agg = {}
    n_eps = len(reports)
    for rep in reports:
        for f in rep.W:
            a = agg.setdefault(f.code, {"eps": set(), "n": 0, "hits": 0, "keys": Counter()})
            a["eps"].add(rep.path)
            a["n"] += 1
            a["hits"] += f.hits
            if RULES[f.code].agg in ("sentence", "word") and f.key:
                a["keys"][f.key] += f.hits
    for code, a in agg.items():
        a["n_eps"] = len(a["eps"])
        a["verdict"] = classify(a["n_eps"], n_eps)
    return agg


def render_batch_md(reports, elapsed, skipped=(), notes=(), form="txt"):
    n_eps = len(reports)
    n_shot = sum(len(r.alln) for r in reports)
    n_sec = round(sum(r.decl_total for r in reports), 1)
    n_p = sum(len(r.P) for r in reports)
    n_w = sum(len(r.W) for r in reports)
    agg = aggregate(reports)
    w14 = agg.get("W-14", {})
    n14 = w14.get("n", 0)
    share = f"（模板句占 {round(n14 * 100 / n_w)}%）" if n_w and n14 else ""

    L = []
    L.append(f"# 批量分镜自检 · {n_eps} 集\n")
    L.append(f"{n_eps} 集 / {n_shot} 镜 / {n_sec}s / 用时 {elapsed:.1f}s\n")
    # 口径写在数字下面：`--form` 与 `--format` 只差一个字母，看报告的人必须一眼
    # 知道这批数字是八字段还是九字段——两种形态的镜数/时长不可混比。
    form_title = "八字段 .txt（镜头级工作稿）" if form == "txt" else "九字段 .md（生成单元稿）"
    L.append(f"口径：**{form_title}**——换另一种形态请用 `--form {'md' if form == 'txt' else 'txt'}` 另跑一次，"
             f"两种形态的数字不能放在一张表里比\n")
    # 未纳入统计的文件必须写在最前面。曾经这些文件被 `continue` 掉，
    # 报告只统计成功的那些，读的人无从知道少了几集——「结论覆盖全片」就成了假设。
    if skipped or notes:
        L.append(f"## 未纳入统计 · {len(skipped) + len(notes)} 个\n")
        for p in skipped:
            L.append(f"- `{os.path.basename(p)}`：解析出 0 镜（格式不符或空文件）")
        grouped = {}
        for p, why in notes:
            grouped.setdefault(why, []).append(os.path.basename(p))
        for why, names in grouped.items():
            head = "、".join(f"`{n}`" for n in names[:4])
            more = f" 等 {len(names)} 个" if len(names) > 4 else ""
            L.append(f"- {head}{more}：{why}")
        if skipped:
            L.append("\n> 有文件没解析出来，本报告的「全绿」只覆盖已解析的集，"
                     "不能当作全片通过。\n")
        else:
            L.append("")
    L.append(f"必改 **{n_p}** 项；需确认 **{n_w}** 项，归并为 {len(agg)} 类{share}\n")

    L.append("## 一、按规则（跨集）\n")
    L.append("| 规则 | 问题 | 级别 | 处置 | 命中集 | 条数 | 处数 | 判定 |")
    L.append("|:--|:--|:--|:--|--:|--:|--:|:--|")
    for code, a in sorted(agg.items(), key=lambda kv: -kv[1]["n"]):
        r = RULES[code]
        L.append(f"| {code} | {r.title} | {r.level} | {r.fix} | {a['n_eps']}/{n_eps} "
                 f"| {a['n']} | {a['hits']} | {a['verdict']} |")
    L.append("")

    # 全片最高频
    tops = [(c, a["keys"].most_common(5)) for c, a in agg.items()
            if RULES[c].agg == "sentence" and a["keys"]]
    if tops:
        L.append("## 二、全片最高频模板句（跨集合并）\n")
        L.append("| ×次数 | 句子 |")
        L.append("|--:|:--|")
        for code, items in tops:
            for k, v in items:
                L.append(f"| {v} | {k[:70]} |")
        L.append("")

    L.append("## 三、按集\n")
    L.append("| 集 | 镜 | 时长s | 必改 | 需确认 | 模板句 | 其他 |")
    L.append("|--:|--:|--:|--:|--:|--:|--:|")
    for i, rep in enumerate(reports, 1):
        c = rep.counts()
        n14e = c.get("W-14", 0)
        L.append(f"| {i:02d} | {len(rep.alln)} | {rep.decl_total} | {len(rep.P)} "
                 f"| {len(rep.W)} | {n14e} | {len(rep.W) - n14e} |")
    L.append("")

    # 自动结论
    L.append("## 四、结论（自动生成）\n")
    if n_p == 0:
        L.append("**结构性检查全绿**：镜号连续、声明时长与时间轴吻合、时间轴无断裂、引用图未超限。"
                 "问题全部在文字层。\n")
    else:
        L.append(f"**有 {n_p} 项必须改**，先修这些再谈其余。\n")
    by_fix = {}
    for c, a in agg.items():
        by_fix.setdefault(RULES[c].fix, []).append((c, a))
    titles = {"模板": "一类：改模板句库，一次清零一片（不要逐集手工改）",
              "批量": "二类：统一批量替换即可",
              "人工": "三类：需逐集人工判断"}
    for fix in ("模板", "批量", "人工"):
        items = sorted(by_fix.get(fix, []), key=lambda kv: -kv[1]["n"])
        if not items:
            continue
        L.append(f"**{titles[fix]}**\n")
        for c, a in items:
            extra = f"，命中 {a['n_eps']}/{n_eps} 集"
            if a["verdict"] == "系统性":
                extra += "（系统性）"
            L.append(f"- {c} {RULES[c].title}：{a['n']} 项 / {a['hits']} 处{extra}")
        L.append("")
    sys_codes = [c for c, a in agg.items() if a["verdict"] == "系统性" and RULES[c].fix == "模板"]
    if sys_codes:
        L.append(f"命中 ≥80% 集数的模板类问题有 {len(sys_codes)} 类："
                 f"{'、'.join(sys_codes)}。这类缺陷不在任何单集，而在出稿模板里——"
                 f"逐集改会改 40 遍，改模板只改一次。\n")
    manual_tot = sum(a["n"] for _, a in by_fix.get("人工", []))
    if manual_tot:
        L.append(f"真正要人看的是「人工」类那 {manual_tot} 项。\n")
    cover = [c for r in reports for c in r.coverage]
    if cover:
        if form == "txt":
            n_imp = sum(1 for r in reports if any(c[0] == "P-04" for c in r.coverage))
            L.append(f"⚠️ 覆盖范围：{n_eps} 集中有 {n_imp} 集没有「生成单元」头，"
                     f"P-04（4–15s 生成范围）与 P-07（跨场）未执行。"
                     f"这批语料只能做镜头级检查，不能代替单元级交付闸。")
        else:
            offs = sorted({c[0] for c in cover})
            L.append(f"⚠️ 覆盖范围：本批是九字段单元稿，未执行的规则：{' '.join(offs)}。"
                     f"九字段稿带「生成单元」头，P-04（4–15s）可执行；P-07 仍需 --scenes；"
                     f"明细在单集报告里。")
        # 标了 must 的降级（如 W-32 读不到场界只能整段统计）跨集汇总时也要露头，
        # 否则单集报告里印了、汇总表里看不见，看汇总的人会以为按场统计过。
        must = sorted({c[0] for c in cover if len(c) > 2 and c[2]})
        if must:
            L.append(f"⚠️ 另有口径收窄：{' '.join(must)}——明细在单集报告里，"
                     f"别把这里的「0 项」当成全查过了。")
    return "\n".join(L)


def run_batch(args):
    import time
    t0 = time.time()
    form = getattr(args, "form", "txt")
    files, notes = collect_batch(args.batch, form)
    if not files:
        print(f"目录下没有找到「第N集」命名的分镜文件: {args.batch}")
        for p, why in notes:
            print(f"  跳过 {os.path.basename(p)}：{why}")
        return 2
    reports, skipped = [], []
    for p in files:
        rep = LintReport(p, allowed=args.only)
        lines, units, implicit = parse_file(p)
        rep.implicit = implicit
        if not units or not any(u["shots"] for u in units):
            skipped.append(p)
            continue
        run_checks(lines, units, args, rep)
        reports.append(rep)
    if not reports:
        if args.format == "json":
            print(json.dumps({"episodes": 0, "shots": 0, "seconds": 0.0,
                              "skipped": skipped,
                              "not_counted": [{"file": p, "why": w} for p, w in notes],
                              "error": "所有文件都没解析到镜头"}, ensure_ascii=False, indent=2))
        else:
            print("所有文件都没解析到镜头，检查格式")
            for p in skipped:
                print(f"  {os.path.basename(p)}")
        return 2
    elapsed = time.time() - t0
    if args.format == "json":
        print(json.dumps({
            "episodes": len(reports),
            "shots": sum(len(r.alln) for r in reports),
            "seconds": round(sum(r.decl_total for r in reports), 1),
            "skipped": skipped,
            "not_counted": [{"file": p, "why": w} for p, w in notes],
            "rules": {c: {"title": RULES[c].title, "n": a["n"], "hits": a["hits"],
                          "episodes": a["n_eps"], "verdict": a["verdict"],
                          "top": a["keys"].most_common(10)}
                      for c, a in aggregate(reports).items()},
            "problems": {os.path.basename(r.path): [f.msg for f in r.P] for r in reports if r.P},
        }, ensure_ascii=False, indent=2))
    else:
        print(render_batch_md(reports, elapsed, skipped, notes, form))
    # 有文件没解析出来时不能报 0：那等于「没查完 ＝ 通过」。
    if skipped:
        return 2
    return 1 if any(r.P for r in reports) else 0
