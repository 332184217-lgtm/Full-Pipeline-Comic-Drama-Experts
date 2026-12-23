#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""分镜硬规则检查（04-ai-video-storyboard 第 3 节 十一字段 / 第 4 节 前置单元的可机检部分）。

支持两种版面：
  A 生产九字段：镜头编号/时长/景别/运镜提示/画面描述/音效/焦点/衔接逻辑/情绪&节奏（40 集生成稿在用）
  B 十一字段：焦段/光圈/景深与焦点锁/机位/构图/运镜/主体动作表情/台词与语气/光影/限制/下一段衔接

用法：python storyboard_rules_check.py 单元稿.md [--json] [--max-shot 15] [--selftest]

检查项（E 硬伤 / W 警告 / I 提示）：
  E MISSING-FIELD   镜头块缺必填字段（A 版 4 项、B 版 11 项）
  E EMPTY-VALUE     字段标签在、值为空
  E SHOT-GAP        同一单元内镜头编号不连续
  E UNIT-SUM        单元标注时长与各镜时长之和不符（容差 0.6 秒）
  E UNIT-DURATION   单元时长不在 4-15 秒（Seedance 可执行区间）
  E LIGHT-VAGUE     光影/光环境只写氛围词（电影感/高级光影/氛围感/有质感），没有光源或方向
  W MOVE-VAGUE      运镜提示缺方向或速度信息（写不出摄影机怎么动）
  W LIMIT-ONE-SIDED B 版「限制」只写禁止或只写保持，不是双向
  W COPY-OPEN       相邻镜头的画面描述开头 20 字完全相同（模板残渣，模型会照抄成同一张图）
  W NO-AUDIO        音效为空
  I SHOT-LONG       单镜时长超过 --max-shot（默认 15 秒）

退出码：0 无 E；1 有 E；2 读不到 / 不像分镜单元稿。
"""
import argparse
import json
import re
import sys

A_FIELDS = ["时长", "景别", "运镜提示", "画面描述"]
A_ALL = {"镜头编号", "时长", "景别", "运镜提示", "画面描述", "音效", "焦点", "衔接逻辑", "情绪&节奏", "情绪与节奏"}
B_FIELDS = ["焦段", "光圈", "景深与焦点锁", "机位", "构图", "运镜", "主体动作/表情",
            "台词与语气", "光影", "限制", "下一段衔接"]
VAGUE_LIGHT = ["电影感", "高级光影", "氛围感", "有质感", "光影丰富", "电影质感"]
MOVE_DIR = ["推", "拉", "摇", "移", "跟", "升", "降", "横", "固定", "锁焦", "环绕", "俯", "仰", "甩", "滑", "绕", "停", "静", "收"]
MOVE_SPEED = ["恒定", "匀速", "缓慢", "极缓慢", "快速", "极快", "加速", "减速", "呼吸级", "静止", "稳定", "收住", "定住", "一顿", "缓入", "缓", "慢", "快", "顿", "距"]
LABEL_RE = re.compile(r"^([\u4e00-\u9fa5A-Za-z&/]{2,12})[：:]\s*(.*)$")
UNIT_RE = re.compile(r"生成单元\s*(\d+)")
UNIT_DUR_RE = re.compile(r"([\d.]+)\s*秒")
SHOT_RE = re.compile(r"镜头编号[：:]\s*(\d+)")
COVER_RE = re.compile(r"覆盖\s*镜头\s*(\d+)\s*[–\-~]\s*(\d+)")
DUR_RE = re.compile(r"([\d.]+)\s*秒")


def parse(text):
    units = []
    cur = None
    shot = None
    for raw in text.split("\n"):
        line = raw.strip().replace("\u3000", " ").rstrip()
        if not line:
            continue
        m = UNIT_RE.search(line)
        if m and ("秒" in line and ("覆盖" in line or "fps" in line)):
            cur = {"no": int(m.group(1)), "head": line, "dur": None, "shots": [], "fields": set()}
            m2 = UNIT_DUR_RE.search(line)
            if m2:
                cur["dur"] = float(m2.group(1))
            mc = COVER_RE.search(line)
            if mc:
                cur["cover"] = [int(mc.group(1)), int(mc.group(2))]
            units.append(cur)
            shot = None
            continue
        if cur is None:
            continue
        m = SHOT_RE.match(line)
        if m:
            shot = {"no": int(m.group(1)), "labels": {}, "raw": line}
            cur["shots"].append(shot)
            continue
        lm = LABEL_RE.match(line)
        if lm and shot is not None:
            shot["labels"][lm.group(1)] = lm.group(2).strip()
            continue
        if lm and shot is None:
            cur["fields"].add(lm.group(1))
    return units


def check(text, max_shot=15.0):
    units = parse(text)
    issues = []

    def add(level, code, msg):
        issues.append((level, code, msg))

    if not units:
        return None, []
    mode = "A"
    labels = set()
    for u in units:
        for s in u["shots"]:
            labels |= set(s["labels"].keys())
    if len(labels & set(B_FIELDS)) >= 4:
        mode = "B"
    for u in units:
        shots = u["shots"]
        if not shots:
            add("E", "MISSING-FIELD", "单元 %02d 下没有任何镜头编号行" % u["no"])
            continue
        req = B_FIELDS if mode == "B" else A_FIELDS
        total = 0.0
        for s in shots:
            missing = [f for f in req if f not in s["labels"]]
            if missing:
                add("E", "MISSING-FIELD", "单元 %02d 镜头 %d 缺 %s" % (u["no"], s["no"], "、".join(missing)))
            for k, v in s["labels"].items():
                if v == "" and k in req:
                    add("E", "EMPTY-VALUE", "单元 %02d 镜头 %d 的「%s」为空" % (u["no"], s["no"], k))
            d = s["labels"].get("时长", "")
            m = DUR_RE.search(d)
            if m:
                sec = float(m.group(1))
                total += sec
                if sec > max_shot:
                    add("I", "SHOT-LONG", "单元 %02d 镜头 %d 单镜 %.1f 秒（>%g）" % (u["no"], s["no"], sec, max_shot))
            light = s["labels"].get("光影") or ""
            if light and any(w in light for w in VAGUE_LIGHT) and not any(w in light for w in ["光源", "主光", "方向", "色温", "亮区", "暗区"]):
                add("E", "LIGHT-VAGUE", "单元 %02d 镜头 %d 光影只有氛围词：%s" % (u["no"], s["no"], light[:24]))
            mv = s["labels"].get("运镜提示") or s["labels"].get("运镜") or ""
            if mv and not (any(w in mv for w in MOVE_DIR) and any(w in mv for w in MOVE_SPEED)):
                add("W", "MOVE-VAGUE", "单元 %02d 镜头 %d 运镜写不出方向或速度：%s" % (u["no"], s["no"], mv[:28]))
            lim = s["labels"].get("限制") or ""
            if lim:
                keep = any(w in lim for w in ["保持", "必须", "允许", "需要"])
                ban = any(w in lim for w in ["禁止", "不允许", "不要", "不得"])
                if not (keep and ban):
                    add("W", "LIMIT-ONE-SIDED", "单元 %02d 镜头 %d 限制不是双向：%s" % (u["no"], s["no"], lim[:24]))
            if not (s["labels"].get("音效") or "").strip() and mode == "A":
                add("W", "NO-AUDIO", "单元 %02d 镜头 %d 音效为空" % (u["no"], s["no"]))
        nos = [s["no"] for s in shots]
        for a, b in zip(nos, nos[1:]):
            if b != a + 1:
                add("E", "SHOT-GAP", "单元 %02d 镜头编号 %d → %d 不连续" % (u["no"], a, b))
        if u["dur"] is not None and total > 0:
            if abs(u["dur"] - total) > 0.6:
                add("E", "UNIT-SUM", "单元 %02d 标注 %.1f 秒，各镜合计 %.1f 秒" % (u["no"], u["dur"], total))
            if not (4.0 <= u["dur"] <= 15.0):
                add("E", "UNIT-DURATION", "单元 %02d 时长 %.1f 秒不在 4-15 秒" % (u["no"], u["dur"]))
        for prev, cur2 in zip(shots, shots[1:]):
            a = (prev["labels"].get("画面描述") or "").strip()
            b = (cur2["labels"].get("画面描述") or "").strip()
            if len(a) >= 15 and len(b) >= 15 and a[:15] == b[:15]:
                add("W", "COPY-OPEN", "单元 %02d 镜头 %d/%d 画面描述开头 15 字相同：%s" % (u["no"], prev["no"], cur2["no"], a[:15]))
    return {"mode": mode, "units": len(units), "shots": sum(len(u["shots"]) for u in units)}, issues


SELFTEST = """### 生成单元 01 ｜ 3.0 秒 · 9:16 · 24fps ｜ 覆盖 镜头 1-3 ｜ 场 1-1 雨巷

镜头编号：1
时长：2.0 秒（0-2）
景别：大全景
运镜提示：缓慢横移，速度恒定（动机：建立空间）
画面描述：雨幕织成灰白帘幕，青石板湿滑反光，巷口人影冲出。
音效：环境音暴雨
焦点：雨巷
衔接逻辑：建立空间

镜头编号：3
时长：2.0 秒（2-4）
景别：特写
运镜提示：定机位
画面描述：雨幕织成灰白帘幕，青石板湿滑反光，血水被冲散。
音效：
焦点：血水
衔接逻辑：细节强调
"""


def selftest():
    info, issues = check(SELFTEST)
    codes = sorted({c for _, c, _ in issues})
    assert info and info["mode"] == "A", info
    for want in ("SHOT-GAP", "MOVE-VAGUE", "NO-AUDIO", "COPY-OPEN", "UNIT-DURATION"):
        assert want in codes, "缺少 " + want + "，实得 " + str(codes)
    assert "MISSING-FIELD" not in codes, "字段齐备不该报 MISSING-FIELD：" + str(codes)
    print("SELFTEST OK 命中 " + str(codes))
    return 0


def main(argv):
    ap = argparse.ArgumentParser(add_help=True)
    ap.add_argument("path", nargs="?")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--max-shot", type=float, default=15.0)
    a = ap.parse_args(argv[1:])
    if a.selftest:
        return selftest()
    if not a.path:
        print("用法: python storyboard_rules_check.py 单元稿.md [--json] [--max-shot 15] [--selftest]")
        return 2
    try:
        with open(a.path, "r", encoding="utf-8-sig") as f:
            text = f.read()
    except OSError as e:
        print("读不到输入：" + a.path + "（" + str(e) + "）")
        return 2
    info, issues = check(text, a.max_shot)
    if info is None:
        print("不像分镜单元稿：没有「生成单元 N」+「镜头编号」结构（" + a.path + "）")
        return 2
    errs = [i for i in issues if i[0] == "E"]
    warns = [i for i in issues if i[0] == "W"]
    infos = [i for i in issues if i[0] == "I"]
    if a.json:
        print(json.dumps({"mode": info["mode"], "units": info["units"], "shots": info["shots"],
                          "E": len(errs), "W": len(warns), "I": len(infos),
                          "issues": [{"level": x, "code": y, "msg": z} for x, y, z in issues]},
                         ensure_ascii=False, indent=1))
    else:
        print("分镜硬规则检查：" + a.path)
        print("版面 " + info["mode"] + "｜单元 " + str(info["units"]) + "｜镜头 " + str(info["shots"])
              + "｜硬伤 E " + str(len(errs)) + "｜警告 W " + str(len(warns)) + "｜提示 I " + str(len(infos)))
        for lvl, code, msg in issues[:80]:
            print("  [" + lvl + "] " + code.ljust(16) + msg)
        if len(issues) > 80:
            print("  …… 另有 " + str(len(issues) - 80) + " 条未列出（用 --json 取全量）")
        if not errs:
            print("结论：无硬伤")
    return 1 if errs else 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    sys.exit(main(sys.argv))
