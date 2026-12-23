#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""资产索引规则检查：05-core-assets 第四五节（编号 / 状态）的可机检部分。

用法：python asset_rules_check.py 资产索引.md [--json] [--selftest]

检查项：E 硬伤 / W 警告 / I 提示
  E MISSING-ASSET      状态「无图」却有分镜引用
  E NO-CANONICAL       被引用 >0 却无一行已定/定稿
  E DUPLICATE-CANONICAL 同名多行已定/定稿（聚合器取哪张不可复现）
  E PREMATURE-CANON    v0.x 标了已定/定稿
  E BAD-ID             编号前缀不在白名单或格式不符
  W MIXED-VOCAB        混用六态（待补/参考/候选/定稿/需重做/废弃）与生产四态（已定/待确认/弃用/无图）
  W ORPHAN-CANON       已定/定稿但引用 0
  I NO-ID-COLUMN       整份索引没有编号列

退出码：0 无 E；1 有 E；2 读不到或不像资产索引。
"""
import json
import re
import sys

DOC_VOCAB = {"待补", "参考", "候选", "定稿", "需重做", "废弃"}
PROD_VOCAB = {"已定", "待确认", "弃用", "无图"}
CANON = {"定稿", "已定"}
ID_PREFIXES = {"CH", "SC", "PR", "CO", "MU", "ST", "CL", "NP", "CA", "AU", "VI", "MAP", "SCV", "SB", "CR", "FF"}
ID_RE = re.compile(r"^([A-Z]{2,3})\d{3,4}_")
VER_RE = re.compile(r"_v(\d+)\.(\d+)")

def cells(line):
    s = line.strip()
    if not s.startswith("|"):
        return None
    return [c.strip() for c in s.strip("|").split("|")]


def parse(text):
    rows = []
    for raw in text.split("\n"):
        c = cells(raw)
        if not c or len(c) < 4:
            continue
        state_idx = None
        for i, v in enumerate(c):
            v2 = v.strip("* ")
            if v2 in DOC_VOCAB or v2 in PROD_VOCAB:
                state_idx = i
                break
        if state_idx is None or state_idx == 0:
            continue
        name = c[0].strip("* ")
        refs = None
        for v in c[state_idx + 1:]:
            v2 = v.strip("* ")
            if re.fullmatch(r"\d+", v2):
                refs = int(v2)
        rows.append({"name": name, "state": c[state_idx].strip("* "), "refs": refs})
    return rows

def check(text):
    rows = parse(text)
    issues = []

    def add(level, code, msg):
        issues.append((level, code, msg))

    if not rows:
        return None, []
    states = {r["state"] for r in rows}
    if states & DOC_VOCAB and states & PROD_VOCAB:
        add("W", "MIXED-VOCAB", "混用六态（" + "/".join(sorted(states & DOC_VOCAB)) + "）与生产四态（"
            + "/".join(sorted(states & PROD_VOCAB)) + "）")
    id_seen = False
    for r in rows:
        m = ID_RE.match(r["name"])
        if m:
            id_seen = True
            if m.group(1) not in ID_PREFIXES:
                add("E", "BAD-ID", "编号前缀不在白名单：" + r["name"])
        vm = VER_RE.search(r["name"])
        if vm and r["state"] in CANON and int(vm.group(1)) == 0:
            add("E", "PREMATURE-CANON", "v0." + vm.group(2) + " 标了 " + r["state"] + "：" + r["name"])
        if r["state"] == "无图" and (r["refs"] or 0) > 0:
            add("E", "MISSING-ASSET", "无图却引用 " + str(r["refs"]) + " 次：" + r["name"])
        if r["state"] in CANON and r["refs"] == 0:
            add("W", "ORPHAN-CANON", r["state"] + " 但引用 0：" + r["name"])
    if not id_seen:
        add("I", "NO-ID-COLUMN", "整份索引没有 CH001/SC001 形式的编号（按名称索引）")
    by_name = {}
    for r in rows:
        by_name.setdefault(r["name"], []).append(r)
    for name, group in by_name.items():
        canon = [g for g in group if g["state"] in CANON]
        refs = max([g["refs"] or 0 for g in group] or [0])
        if len(canon) > 1:
            add("E", "DUPLICATE-CANONICAL", name + " 有 " + str(len(canon)) + " 行定稿/已定")
        elif not canon and refs > 0:
            add("E", "NO-CANONICAL", name + " 被引用 " + str(refs) + " 次却无定稿行")
    return rows, issues

def report(rows, issues, as_json):
    errs = [i for i in issues if i[0] == "E"]
    warns = [i for i in issues if i[0] == "W"]
    infos = [i for i in issues if i[0] == "I"]
    if as_json:
        print(json.dumps({"rows": len(rows), "E": len(errs), "W": len(warns), "I": len(infos),
                          "issues": [{"level": a, "code": b, "msg": c} for a, b, c in issues]},
                         ensure_ascii=False, indent=1))
        return
    print("资产索引规则检查：行数 " + str(len(rows)) + "｜硬伤 E " + str(len(errs))
          + "｜警告 W " + str(len(warns)) + "｜提示 I " + str(len(infos)))
    for lvl, code, msg in issues:
        print("  [" + lvl + "] " + code.ljust(20) + msg)
    if not errs:
        print("结论：无硬伤（其余 " + str(len(warns) + len(infos)) + " 条需人工判断）")


SELFTEST = """| 名称 | 类型 | 文件 | 尺寸 | 状态 | 引用 |
|:--|:--|:--|:--|:--|--:|
| CH001_花十 | 角色 | a.png | 1024x1024 | 定稿 | 12 |
| SC001_茶餐厅 | 场景 | b.png | 1024x1024 | 定稿 | 8 |
| PR001_打火机 | 道具 | c.png | 1024x1024 | 无图 | 3 |
| CH002_露夏_v0.3 | 角色 | d.png | 1024x1024 | 定稿 | 5 |
| CH003_阿强 | 角色 | e.png | 1024x1024 | 候选 | 4 |
"""


def selftest():
    rows, issues = check(SELFTEST)
    codes = sorted({c for _, c, _ in issues})
    assert rows, "selftest 没解析出任何行"
    for want in ("MISSING-ASSET", "PREMATURE-CANON", "NO-CANONICAL", "MIXED-VOCAB"):
        assert want in codes, "缺少 " + want + "，实得 " + str(codes)
    assert "BAD-ID" not in codes, "CH 是合法前缀，不该报 BAD-ID"
    print("SELFTEST OK 命中 " + str(codes))
    return 0


def main(argv):
    args = [a for a in argv[1:] if not a.startswith("--")]
    flags = {a for a in argv[1:] if a.startswith("--")}
    if "--selftest" in flags:
        return selftest()
    if not args:
        print("用法: python asset_rules_check.py <资产索引.md> [--json] [--selftest]")
        return 2
    try:
        with open(args[0], "r", encoding="utf-8-sig") as f:
            text = f.read()
    except OSError as e:
        print("读不到输入：" + args[0] + "（" + str(e) + "）")
        return 2
    rows, issues = check(text)
    if rows is None:
        print("不像资产索引：没有一行带状态列（" + args[0] + "）")
        return 2
    report(rows, issues, "--json" in flags)
    return 1 if any(i[0] == "E" for i in issues) else 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    sys.exit(main(sys.argv))
