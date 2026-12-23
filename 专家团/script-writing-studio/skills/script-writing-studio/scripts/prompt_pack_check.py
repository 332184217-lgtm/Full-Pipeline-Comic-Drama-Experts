#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""提示词包结构与口径检查（Seedance 2.0 投喂稿）。stdlib，无依赖。

用法：
  python prompt_pack_check.py <文件> [--json] [--max-unit-chars 1900]
  python prompt_pack_check.py --selftest
退出码：0 无硬伤 / 1 有硬伤 / 2 输入不可读或不像提示词包
"""
import json
import re
import sys
from pathlib import Path

UNIT = re.compile(r"^\s*#{0,3}\s*(?:生成单元|单元)\s*(\d+)")
SHOT = re.compile(r"^\s*镜头编号\s*[：:]\s*(\d+)")
FIELD = re.compile(r"^\s*([\u4e00-\u9fa5A-Za-z&/]{2,10})\s*[：:]\s*(.*)$")
TIME = re.compile(r"[（(](\d+(?:\.\d+)?)\s*[-–~]\s*(\d+(?:\.\d+)?)[）)]")
DUR = re.compile(r"(\d+(?:\.\d+)?)\s*秒")

PLATFORM_RE = re.compile(
    r"(?<!\d)\d{3,4}(?:\.\d+)?\s*[×xX*]\s*\d{3,4}(?!\d)"
    r"|(?<!\d)(?:9\s*[:：]\s*16|16\s*[:：]\s*9|4\s*[:：]\s*3|3\s*[:：]\s*4|21\s*[:：]\s*9|4\s*[:：]\s*5)(?!\d)"
    r"|(?<![A-Za-z0-9])\d{3,4}[pP](?![A-Za-z0-9])"
    r"|(?<![A-Za-z0-9])[248][kK](?![A-Za-z0-9])"
    r"|(?<![A-Za-z0-9])\d{1,3}\s*[fF][pP][sS](?![A-Za-z0-9])"
    r"|参考生视频|多模态参考")
MISSING = ["画面描述", "景别", "时长", "运镜提示", "焦点"]
# 单元标题里的总时长（若写了）与镜头累计的对齐检查
HEAD_DUR = re.compile(r"(?:总时长|时长)\s*[：:]?\s*(\d+(?:\.\d+)?)\s*秒")


MGMT = ["接下一段", "接下一大分镜", "承接上一段", "同上一段", "同一段", "继续沿用", "仍然保持", "接分镜"]
LIGHT_TPL = ["电影级布光", "高级光影", "氛围感", "电影感"]
LIGHT_EVID = ["光源", "方向", "色温", "明暗", "主光", "逆光", "侧光", "散射", "亮区", "暗区"]
# 人物情绪词（要求画面里有可见体征）；「肃杀／紧迫」属氛围与节奏，不在此列，归 RUNTIME 与节奏检查
EMO = ["悲伤", "愤怒", "害怕", "恐惧", "紧张", "震惊", "心动", "委屈", "绝望", "狂喜", "惊惶"]
MICRO = ["眼神", "眨眼", "呼吸", "肩", "手", "下颌", "眉", "嘴", "重心", "指", "额角", "喉", "眼",
         "瞳孔", "虹膜", "唇", "嘴角", "鼻翼", "鼻尖", "鼻梁", "舌尖", "舌", "眼睑", "睫", "腮",
         "下巴", "颈", "目光", "指节", "掌心", "虎口", "眉梢", "眼神方向", "手背", "手臂", "膝盖"]
HUMAN = ["人", "影", "他", "她", "角色", "沈", "陆", "赵", "手", "脸", "身", "死士", "刀"]


def parse(path):
    text = Path(path).read_text(encoding="utf-8", errors="replace")
    units = []
    cur_u = None
    cur_s = None
    for raw in text.splitlines():
        line = raw.rstrip()
        m = UNIT.match(line)
        if m:
            cur_u = {"no": int(m.group(1)), "head": line.strip(), "shots": [], "chars": 0, "fields": {}}
            units.append(cur_u)
            cur_s = None
            continue
        m = SHOT.match(line)
        if m:
            if cur_u is None:
                cur_u = {"no": 1, "head": "", "shots": [], "chars": 0, "fields": {}}
                units.append(cur_u)
            cur_s = {"no": int(m.group(1)), "fields": {}, "line": None}
            cur_u["shots"].append(cur_s)
            continue
        m = FIELD.match(line)
        if m:
            if cur_s is not None:
                cur_s["fields"][m.group(1)] = m.group(2).strip()
            elif cur_u is not None:
                cur_u["fields"][m.group(1)] = m.group(2).strip()
        if cur_u is not None:
            cur_u["chars"] += len(line)
    if not units:
        return None
    if sum(len(u["shots"]) for u in units) < 2:
        return None
    return units


def check(units, max_unit_chars=1900):
    issues = []

    def add(level, code, msg):
        issues.append({"level": level, "code": code, "msg": msg})

    for u in units:
        if u["chars"] > max_unit_chars:
            add("I", "UNIT-LONG", "单元 %02d 正文 %d 字，超过 %d" % (u["no"], u["chars"], max_unit_chars))
        ulight = u["fields"].get("光环境", "") or u["fields"].get("光影", "")
        if ulight and any(t in ulight for t in LIGHT_TPL) and not any(e in ulight for e in LIGHT_EVID):
            add("E", "LIGHT-TEMPLATE", "单元 %02d 光环境只写模板词「%s」，没有光源方向" % (u["no"], [t for t in LIGHT_TPL if t in ulight][0]))
        prev_end = None
        max_end = None
        for s in u["shots"]:
            f = s["fields"]
            for k in MISSING:
                if not f.get(k, "").strip():
                    add("W", "MISSING-FIELD", "单元 %02d 镜头 %d 缺%s字段" % (u["no"], s["no"], k))
            dur = f.get("时长", "")
            mt = TIME.search(dur)
            if mt:
                a, b = float(mt.group(1)), float(mt.group(2))
                if prev_end is not None and abs(a - prev_end) > 0.05:
                    add("E", "SHOT-TIME-GAP", "单元 %02d 镜头 %d 起始 %.2f 与上一镜结束 %.2f 不连续" % (u["no"], s["no"], a, prev_end))
                prev_end = b
                max_end = b if max_end is None else max(max_end, b)
            elif prev_end is not None:
                md = DUR.search(dur)
                if md:
                    prev_end = prev_end + float(md.group(1))
                    max_end = prev_end if max_end is None else max(max_end, prev_end)
            for key in ("画面描述", "运镜提示", "焦点"):
                val = f.get(key, "")
                for m in PLATFORM_RE.finditer(val):
                    add("E", "PLATFORM-IN-PROMPT", "单元 %02d 镜头 %d 的%s里出现平台参数「%s」" % (u["no"], s["no"], key, m.group(0)))
            for tok in MGMT:
                if tok in f.get("画面描述", ""):
                    add("W", "MGMT-WORD", "单元 %02d 镜头 %d 画面描述里出现管理语「%s」" % (u["no"], s["no"], tok))
            light = f.get("光环境", "") or f.get("光影", "")
            if light and any(t in light for t in LIGHT_TPL) and not any(e in light for e in LIGHT_EVID):
                add("E", "LIGHT-TEMPLATE", "单元 %02d 光影只写模板词「%s」，没有光源方向" % (u["no"], [t for t in LIGHT_TPL if t in light][0]))
            desc = f.get("画面描述", "")
            emo = f.get("情绪&节奏", "") or f.get("情绪", "")
            hit = [e for e in EMO if e in emo]
            size = f.get("景别", "")
            ambient = size in ("大全景", "远景", "超大远景")
            if hit and not ambient and any(h in desc for h in HUMAN) and not any(m in desc for m in MICRO):
                add("W", "EMO-NO-MICRO", "单元 %02d 镜头 %d 情绪写「%s」，画面描述无眼神/呼吸/肩手等可见体征" % (u["no"], s["no"], hit[0]))
        hm = HEAD_DUR.search(u["head"])
        if hm and max_end is not None:
            head_sec = float(hm.group(1))
            if abs(head_sec - max_end) > 0.15:
                add("I", "HEAD-DURATION", "单元 %02d 标题写 %.2f 秒，镜头累计到 %.2f 秒，对不上" % (u["no"], head_sec, max_end))
    return issues


SAMPLE_GOOD = """### 生成单元 01 ｜ 6.0 秒 · 9:16 · 24fps ｜ 覆盖 镜头 1-2 ｜ 场 1-1 雨巷
光环境：唯一光源是巷口路灯，位于人物左后方 45 度，暖黄 3200K，面部右半侧落在暗区

镜头编号：1
时长：2.0 秒（0-2.0）
景别：全景
运镜提示：缓慢横移，速度恒定（动机：建立空间）
画面描述：雨幕斜织，青石板积水反光，巷口人影站定
音效：雨声
焦点：巷口人影
情绪&节奏：紧绷 / 中速推进

镜头编号：2
时长：4.0 秒（2.0-6.0）
景别：近景
运镜提示：缓慢推进，2 秒 0.4 米
画面描述：她攥紧袖口，喉头动了一下，眼神从地面抬到巷口
音效：雨声压过来
焦点：她的眼睛
情绪&节奏：紧绷 / 慢
"""

SAMPLE_BAD = SAMPLE_GOOD.replace("9:16", "9:16").replace("时长：2.0 秒（0-2.0）", "时长：2.0 秒（0-2.0）") \
    + "\n" + "\n".join([
        "### 生成单元 02 ｜ 6.0 秒 ｜ 覆盖 镜头 3 ｜ 场 1-1",
        "光环境：电影级布光，高级光影，氛围感拉满",
        "",
        "镜头编号：3",
        "时长：3.0 秒（9-12）",
        "景别：近景",
        "运镜提示：跟拍，画面描述里写 1080p 输出",
        "画面描述：她显得很悲伤，接下一段继续走",
        "音效：无",
        "焦点：她",
        "情绪&节奏：悲伤 / 慢",
        "",
        "镜头编号：4",
        "时长：2.0 秒（13-15）",
        "景别：中景",
        "运镜提示：固定",
        "画面描述：她抬手抹雨水，肩膀抖了一下",
        "音效：雨",
        "焦点：她的手",
        "情绪&节奏：悲伤 / 慢",
        ""])


SAMPLE_STRUCT = (
    "### 生成单元 07 ｜ 总时长 6.0 秒 ｜ 覆盖 镜头 1-1 ｜ 场 3-1\n"
    "光环境：窗外天光，位于人物右侧，冷白 5600K\n\n"
    "镜头编号：1\n"
    "时长：2.0 秒（0-2.0）\n"
    "景别：中景\n"
    "运镜提示：固定\n"
    "画面描述：她站在门口，手扶着门框，眼神扫过屋内\n"
    "音效：雨声\n"
    "情绪&节奏：警惕 / 慢\n"
)


def selftest():
    ok = True
    good = check(parse_text(SAMPLE_GOOD))
    if good:
        ok = False
        print("selftest-good: FAIL", good)
    bad = check(parse_text(SAMPLE_BAD))
    codes = {i["code"] for i in bad}
    need = {"PLATFORM-IN-PROMPT", "LIGHT-TEMPLATE", "MGMT-WORD", "EMO-NO-MICRO", "SHOT-TIME-GAP"}
    miss = need - codes
    if miss:
        ok = False
        print("selftest-bad: MISSING", sorted(miss))
    third = check(parse_text(SAMPLE_STRUCT))
    codes3 = {i["code"] for i in third}
    need3 = {"HEAD-DURATION", "MISSING-FIELD"}
    miss3 = need3 - codes3
    if miss3:
        ok = False
        print("selftest-struct: MISSING", sorted(miss3))
    print("SELFTEST", "OK" if ok else "FAIL", sorted(codes | codes3))
    return 0 if ok else 1


def parse_text(text):
    units = []
    cur_u = None
    cur_s = None
    for raw in text.splitlines():
        line = raw.rstrip()
        m = UNIT.match(line)
        if m:
            cur_u = {"no": int(m.group(1)), "head": line.strip(), "shots": [], "chars": 0, "fields": {}}
            units.append(cur_u)
            cur_s = None
            continue
        m = SHOT.match(line)
        if m:
            if cur_u is None:
                cur_u = {"no": 1, "head": "", "shots": [], "chars": 0, "fields": {}}
                units.append(cur_u)
            cur_s = {"no": int(m.group(1)), "fields": {}}
            cur_u["shots"].append(cur_s)
            continue
        m = FIELD.match(line)
        if m:
            if cur_s is not None:
                cur_s["fields"][m.group(1)] = m.group(2).strip()
            elif cur_u is not None:
                cur_u["fields"][m.group(1)] = m.group(2).strip()
        if cur_u is not None:
            cur_u["chars"] += len(line)
    return units


def stats(directory, max_unit_chars=1900):
    """汇总一个目录（或单文件）的全部读数，用于复核 617 单元 / 4,346 镜这类数字。"""
    root = Path(directory)
    files = sorted(root.rglob('*.md')) if root.is_dir() else [root]
    total_units = total_shots = 0
    codes = {}
    for f in files:
        units = parse(f)
        total_units += len(units)
        total_shots += sum(len(u['shots']) for u in units)
        for it in check(units, max_unit_chars):
            codes[it['code']] = codes.get(it['code'], 0) + 1
    print(json.dumps({'files': len(files), 'units': total_units, 'shots': total_shots, 'codes': codes}, ensure_ascii=False, sort_keys=True))
    return 0


def main(argv):
    if "--selftest" in argv:
        return selftest()
    if "--stats" in argv:
        i = argv.index("--stats")
        target = argv[i + 1] if i + 1 < len(argv) else "."
        mu = 1900
        if "--max-unit-chars" in argv:
            j = argv.index("--max-unit-chars")
            try:
                mu = int(argv[j + 1])
            except Exception:
                return 2
        return stats(target, mu)
    args = [a for a in argv if not a.startswith("--")]
    if not args:
        print("用法: prompt_pack_check.py <文件> [--json] [--max-unit-chars 1900]")
        return 2
    path = args[0]
    max_unit = 1900
    if "--max-unit-chars" in argv:
        i = argv.index("--max-unit-chars")
        try:
            max_unit = int(argv[i + 1])
        except Exception:
            return 2
    units = parse(path)
    if units is None:
        print("输入不像提示词包：没认出单元或镜头（镜头 ≤1）")
        return 2
    issues = check(units, max_unit)
    e = sum(1 for i in issues if i["level"] == "E")
    w = sum(1 for i in issues if i["level"] == "W")
    i_ = sum(1 for i in issues if i["level"] == "I")
    shots = sum(len(u["shots"]) for u in units)
    if "--json" in argv:
        print(json.dumps({"file": str(path), "units": len(units), "shots": shots, "E": e, "W": w, "I": i_, "issues": issues}, ensure_ascii=False))
    else:
        print("提示词包检查：%s" % path)
        print("单元 %d｜镜头 %d｜硬伤 E %d｜警告 W %d｜提示 I %d" % (len(units), shots, e, w, i_))
        for it in issues[:40]:
            print("  [%s] %-18s %s" % (it["level"], it["code"], it["msg"]))
    return 1 if e else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
