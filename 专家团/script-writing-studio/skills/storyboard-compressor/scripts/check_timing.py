#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""分镜时长自检：卡长对账、单镜头分档下限、1 秒档配额、台词容量、毒词、修容词、接缝。

用法：
    python check_timing.py 分镜.md
    python check_timing.py 分镜.md --platform seedance25
    python check_timing.py 分镜.md --min-insert 1.5 --strict

判定口径（见 SKILL.md 第 5 步「分配时长与防闪帧」）：
    卡：平台下限 <= 卡长 <= 平台上限；卡头时长必须等于镜头时长之和
    镜头：脸入画或带台词 >= 2s；纯插入/局部特写 >= --min-insert（默认 1.0）；任何类型 >= 1.0s
    1 秒档配额：同卡 <= 2 个，累计 <= 卡长 1/4
    台词容量：汉字数 / 4.5 <= 时长（单镜超出报 P1，卡内超出报 P0）
    毒词：命中即 P0（以 drama-expert/references/face.md 为准）

退出码：0 通过 / 1 仅提示（P1/P2） / 2 存在硬错（P0） / 3 格式不认识 / 4 参数错误
"""
import argparse
import re
import sys
from pathlib import Path

CJK = re.compile(r"[\u4e00-\u9fff]")

# 单卡上限（秒）。键名与 drama-expert/references/platforms.md 的 id 对齐，旧名保留兼容。
# 注意：这里没有 jimeng。「即梦」是入口不是模型——里面跑的是 Seedance 2.5 / 2.5 Flash（30s）
# 与 2.0（15s），所以按 Seedance 档算，不单独设档。旧「即梦视频 3.0」是火山引擎已下线接口。
PLATFORM_LIMIT = {
    "seedance25": 30.0,
    "seedance20": 15.0,
    "seedance2": 15.0,      # 旧名，兼容
    "kling4": 30.0,         # 可灵 4.0：3-30 秒
    "kling": 15.0,          # 可灵 3.0：3-15 秒
    "runway": 10.0,
    "neutral": 15.0,
    "generic": 15.0,        # 文档 id
}
# 单卡下限（秒）。平台原生最短时长，低于它等于该平台生不出来。
PLATFORM_MIN = {
    "seedance25": 4.0, "seedance20": 4.0, "seedance2": 4.0,
    "kling4": 3.0, "kling": 3.0,
    "runway": 5.0, "neutral": 2.0, "generic": 2.0,
}
# 只能取定点值的平台：卡长落不到档位上，生成端会自己截断或补帧。
# 现役平台均为区间档（Seedance 4-30／可灵 3-30／Runway 按保守档），故为空。
# 曾经这里装的是即梦视频 3.0（frames 仅 121/241）——该接口已下线，别再加回来。
POINT_ONLY = {}

# 卡片头：S01-SEG01 / SEG01 / 第 3 卡 / CARD 3
CARD = re.compile(r"(?:S\d+-)?SEG\s*\d+|第\s*\d+\s*卡|CARD\s*\d+", re.I)
# 单个时长：5s / 5秒 / 5.5S
SINGLE = re.compile(r"(?<![\d.])(\d+(?:\.\d+)?)\s*(?:s|秒)(?![\d.])", re.I)
# 时长区间：[0-5.2s] / 0.0–3.0秒 / 0至2秒
RANGE = re.compile(
    r"(\d+(?:\.\d+)?)\s*(?:s|秒)?\s*[-–—~〜至到]\s*(\d+(?:\.\d+)?)\s*(?:s|秒)", re.I
)
# 时间码：[0:00-0:03] / 00:03–00:07
TIMECODE = re.compile(r"(\d{1,2}):(\d{2})\s*[-–—~〜至到]\s*(\d{1,2}):(\d{2})")
# 镜头行行首：必须像一条镜头，否则正文里的「20–30 秒」会被当成镜头
SHOT_HEAD = re.compile(
    r"^\s*(?:\[|镜头|Shot|SHOT|\d+\s*[.、]\s|[-*|]\s*\d|[-*|]\s*\[|\d+(?:\.\d+)?\s*[-–—~〜至到]\s*\d)"
)

FACE = re.compile(r"脸|面孔|面容|表情|神情|眼眶|眼神|眼睛|双眼|抬眼|垂眼|嘴角|正脸|侧脸|她看|他看")
INSERT = re.compile(
    r"插入|局部|器物|纹理|布料|瓷|金属|纸页|照片|屏幕|手部|手指|指尖|指节|掌心|手掌|腕|"
    r"瞳孔|睫毛|喉结|锁骨|颈侧|肩线|衣角|袖口|脚|鞋|刀刃|剑身|枪管|钥匙|戒指|信封|"
    r"杯底|杯沿|杯口|碗沿|瓶口|桌面|桌角|门把|窗框|锁孔|水面|水痕|烟灰|灰尘|水珠|血珠"
)
CLOSE = re.compile(r"特写|插入|局部")
HARD_FACE = re.compile(r"整张脸|面孔|面容|表情|神情|正脸|侧脸")

TOXIC = {
    "眼眶发红": "眼周涂红，像过敏眼影；改「眼白靠近内眼角一两根极细血丝」",
    "眼圈发红": "同上，整圈红",
    "眼尾发红": "同上",
    "眼里冒光": "生成真的发光，灯泡眼",
    "眼中闪光": "同上",
    "眼神发亮": "高光过曝，人物变假",
    "眼中有光": "同上",
    "泪光闪烁": "触发哭泣模板（红眼+含泪+鼻头红+唇抖）",
    "泪水打转": "同上；改「下睫毛尖挂一颗极小的水珠，始终没有落下」",
    "泪水蓄满": "同上",
    "血丝密布": "眼白整片红，像结膜炎；只写一两根",
    "哭得梨花带雨": "成套哭泣模板",
}

FILLER = {
    "缓慢": "压成更短的表述",
    "放慢": "压成更短的表述",
    "多处停顿": "删，用动作断句",
    "缓缓": "压成更短的表述",
    "渐渐": "压成更短的表述",
    "慢慢": "压成更短的表述",
    "留白": "非「留白构图」时删",
}
# 只豁免真·运镜词组，不再整体豁免「缓慢/缓缓 + 任意动词」
FILLER_EXEMPT = re.compile(
    r"留白构图|渐变光影|"
    r"(?:缓慢|缓缓|慢慢|放慢)(?:推镜|拉镜|摇镜|移镜|升镜|降镜|推近|拉远|横移|上摇|下摇|升起|降下|跟随)"
)

APPROX = re.compile(r"约\s*\d+\s*(?:s|秒)|大约|左右|差不多\s*\d+\s*(?:s|秒)")
SPEED = 4.5  # 汉字/秒，取 4–5 字/秒区间的中值

META_PREFIX = ("时间", "地点", "场景", "时段", "光线", "机位", "运镜", "备注",
               "画面", "动作", "景别", "画幅", "平台", "模型", "风格", "音效", "音乐")


def read_text(path):
    p = Path(path)
    for enc in ("utf-8-sig", "utf-8", "gbk"):
        try:
            return p.read_text(encoding=enc)
        except (UnicodeDecodeError, LookupError):
            continue
    return p.read_text(encoding="utf-8", errors="replace")


def dialog_text(line):
    """取出这一行的台词文本。引号类全取并集，不因混用只认一种。"""
    parts = re.findall(r"[「『]([^」』]{1,300})[」』]", line)
    parts += re.findall(r"[“\"]([^”\"]{1,300})[”\"]", line)
    if parts:
        return "".join(parts)
    m = re.search(r"台词[:：](.+)$", line)
    if m:
        return m.group(1)
    m = re.search(r"[：:]\s*([^：:]{2,})$", line)  # 兜底：裸冒号台词
    if m:
        prefix = re.split(r"[：:]", line)[0]
        if not any(k in prefix for k in META_PREFIX):
            return m.group(1)
    return ""


def card_duration(line):
    """卡片头里的时长，支持 5s / 5秒 / 0-6s / 0:00-0:06。"""
    tc = TIMECODE.search(line)
    if tc:
        return float(int(tc.group(3)) * 60 + int(tc.group(4)))
    rng = RANGE.search(line)
    if rng:
        return float(rng.group(2))
    single = SINGLE.search(line)
    return float(single.group(1)) if single else None


def shot_duration(line):
    """镜头行的时长，支持 [0-3s] / [0:00-0:03] / 单独 2.5秒。返回 None 表示解析不出。"""
    tc = TIMECODE.search(line)
    if tc:
        a = int(tc.group(1)) * 60 + int(tc.group(2))
        b = int(tc.group(3)) * 60 + int(tc.group(4))
        return round(b - a, 2)
    rng = RANGE.search(line)
    if rng:
        return round(float(rng.group(2)) - float(rng.group(1)), 2)
    single = SINGLE.search(line)
    return float(single.group(1)) if single else None


def parse(text):
    cards, cur, unresolved = [], None, []
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        head_is_shot = bool(SHOT_HEAD.search(line))
        m_card = CARD.search(line)
        # 卡片头：含卡号，且不是以镜头标记开头的镜头行（修掉「0-6s 卡头被当成镜头」）
        if m_card and not head_is_shot:
            cur = {
                "label": m_card.group(0).strip(),
                "dur": card_duration(line),
                "approx": bool(APPROX.search(line)),
                "header": True,
                "shots": [],
            }
            cards.append(cur)
            continue
        if not head_is_shot:
            continue  # 正文、备注、空行：不参与解析
        d = shot_duration(line)
        if d is None:
            unresolved.append(line[:60])
            continue
        if cur is None:
            cur = {"label": "(未分卡)", "dur": None, "approx": False, "header": False, "shots": []}
            cards.append(cur)
        cur["shots"].append({"d": d, "text": line})
    return cards, unresolved


def classify(text):
    """判定一个短镜头是否属于「无脸局部」，返回 (可否 1 秒, 理由)。"""
    if dialog_text(text):
        return False, "带台词"
    close = bool(CLOSE.search(text))
    if close and re.search(r"瞳孔|睫毛", text) and not HARD_FACE.search(text):
        return True, "眼部局部微动"
    if close and not FACE.search(text):
        return True, "特写/插入且无面部词"
    if close and FACE.search(text):
        return False, "特写落在脸上"
    if INSERT.search(text):
        return True, "无脸局部器物"
    return False, "非特写、无可判插入词"


def check(cards, limit, min_insert, platform):
    out = []

    def add(level, where, msg):
        out.append({"level": level, "where": where, "msg": msg})

    pmin = PLATFORM_MIN.get(platform, 2.0)
    points = POINT_ONLY.get(platform)

    for card in cards:
        label = card["label"]
        shots = card["shots"]
        if card["dur"] is None and shots:
            card["dur"] = round(sum(s["d"] for s in shots), 2)
            card["inferred"] = True
        if card.get("approx"):
            add("P1", label, "卡头时长带「约/左右」，必须改成纯数字")
        dur = card["dur"]

        if dur is not None:
            if dur > limit + 1e-6:
                add("P0", label, f"卡长 {dur:g}s 超过平台上限 {limit:g}s")
            if dur < pmin - 1e-6:
                add("P0", label, f"卡长 {dur:g}s 低于该平台最短 {pmin:g}s")
            if points and all(abs(dur - p) > 0.05 for p in points):
                add("P1", label, f"该平台只接受 {'/'.join(f'{p:g}' for p in points)}s 定点档，"
                                 f"{dur:g}s 落不到档位上（会自截断或补帧）")
            if not shots:
                add("P1", label, "卡头有时长但没有镜头行，卡内检查全部跳过")

        # 卡长对账：这是最容易被卡头虚报蒙混过去的一项
        if dur is not None and shots:
            s = round(sum(x["d"] for x in shots), 2)
            if abs(s - dur) > 0.06:
                add("P0", label, f"卡头写 {dur:g}s，镜头合计 {s:g}s，差 {abs(s - dur):.2f}s（必须重算两边）")

        short_inserts = 0
        short_total = 0.0
        for i, sh in enumerate(shots, 1):
            d = sh["d"]
            where = f"{label} 第 {i} 镜"
            for term, hint in TOXIC.items():
                if term in sh["text"]:
                    add("P0", where, f"毒词「{term}」：{hint}")
            if APPROX.search(sh["text"]):
                add("P1", where, "时长写法带「约/左右」，必须改成纯数字")
            plain = FILLER_EXEMPT.sub("", sh["text"])
            for term, hint in FILLER.items():
                if term in plain:
                    add("P2", where, f"修容词「{term}」：{hint}")

            chars_sh = len(CJK.findall(dialog_text(sh["text"])))
            if chars_sh:
                need_sh = chars_sh / SPEED
                if need_sh > d + 0.15:
                    add("P1", where, f"本镜台词 {chars_sh} 字约需 {need_sh:.1f}s，镜头只有 {d:g}s（口型对不上）")

            if d < 1.0 - 1e-6:
                add("P0", where, f"{d:g}s 低于绝对红线 1s，任何类型都算闪帧")
                continue
            if d < 2.0 - 1e-6:
                ok, reason = classify(sh["text"])
                if ok:
                    # 只有真落在校准位上的才计入 1 秒档配额，1.8s 的插入镜不算
                    if d <= min_insert + 1e-6:
                        short_inserts += 1
                        short_total += d
                    if d < min_insert - 1e-6:
                        add("P1", where, f"{d:g}s（{reason}）低于当前 1 秒档校准位 {min_insert:g}s，按阶梯回退")
                else:
                    add("P1", where, f"{d:g}s 但{reason}，不得低于 2s；确属局部插入请写明特写主体（器物/手部/瞳孔等）")

        if short_inserts > 2:
            add("P1", label, f"1 秒档镜头 {short_inserts} 个，超过同卡上限 2 个（会碎切）")
        if dur and short_total > dur * 0.25 + 1e-6:
            add("P1", label, f"1 秒档累计 {short_total:g}s 超过卡长 1/4（{dur * 0.25:.1f}s）")

        if shots and dur:
            chars = sum(len(CJK.findall(dialog_text(s["text"]))) for s in shots)
            if chars:
                need = chars / SPEED
                if need > dur + 1e-6:
                    add("P0", label, f"卡内台词 {chars} 字约需 {need:.1f}s，超过卡长 {dur:g}s")
                elif need > dur * 0.85:
                    add("P2", label, f"台词 {chars} 字约需 {need:.1f}s，已占卡长 {need / dur:.0%}")

    # 卡与卡接缝：只换景别、主体未变是高风险信号（启发式，交人工确认）
    def size_of(sh):
        for s in ("大特写", "特写", "中近景", "近景", "中景", "全景", "远景"):
            if s in sh["text"]:
                return s
        return ""

    for a, b in zip(cards, cards[1:]):
        if not a["shots"] or not b["shots"]:
            continue
        sa, sb = size_of(a["shots"][-1]), size_of(b["shots"][0])
        if sa and sa == sb:
            add("P2", f"{a['label']}→{b['label']}", "接缝前后景别相同，确认是否同时改了角度或主体")
    return out


class Parser(argparse.ArgumentParser):
    """参数错误用 4，别和「存在 P0」的 2 混在一起。"""

    def error(self, message):
        self.print_usage(sys.stderr)
        if "invalid choice" in message and "jimeng" in message.lower():
            print("参数错误：即梦不能当平台名用。", file=sys.stderr)
            print("  即梦是入口不是模型——里面跑的是 Seedance 2.5 / 2.5 Flash（30 秒档）"
                  "与 2.0（15 秒档）。", file=sys.stderr)
            print("  旧「即梦视频 3.0」（5s/10s 定点、800 字）是火山引擎已下线接口，不要按它算。", file=sys.stderr)
            print("  请显式指定版本：", file=sys.stderr)
            print("    --platform seedance25   # 即梦 2.5 / 2.5 Flash，单卡 ≤30s", file=sys.stderr)
            print("    --platform seedance20   # 即梦 2.0，单卡 ≤15s", file=sys.stderr)
            sys.exit(4)
        print(f"参数错误：{message}", file=sys.stderr)
        sys.exit(4)


def main():
    ap = Parser(description="分镜时长自检（storyboard-compressor 配套）")
    ap.add_argument("path", help="分镜文件（.md/.txt）")
    ap.add_argument("--platform", default="neutral", choices=sorted(PLATFORM_LIMIT),
                    help="平台档位（默认 neutral）：seedance25=30s（即梦 2.5/Flash、可灵 4.0 另用 kling4） / "
                         "seedance20·kling·neutral=15s / runway=10s。"
                         "「即梦」不是平台名，请用 seedance25 或 seedance20")
    ap.add_argument("--limit", type=float, default=None, help="直接指定单卡上限（覆盖 --platform）")
    ap.add_argument("--min-insert", type=float, default=1.0, choices=[1.0, 1.5, 2.0],
                    help="1 秒档校准位：L1=1.0 / L2=1.5 / L3=2.0（默认 1.0）")
    ap.add_argument("--strict", action="store_true", help="有 P1 也按失败退出")
    args = ap.parse_args()

    limit = args.limit if args.limit else PLATFORM_LIMIT[args.platform]
    text = read_text(args.path)
    if not text.strip():
        print("文件为空。", file=sys.stderr)
        return 3
    cards, unresolved = parse(text)
    if not cards:
        print("未解析到分镜：需要卡片头（SEG01 / 第1卡）或行首带时长的镜头行（[0-3s]）。", file=sys.stderr)
        if unresolved:
            print(f"有 {len(unresolved)} 行像镜头但读不出时长，例如：{unresolved[0]}", file=sys.stderr)
        return 3

    findings = check(cards, limit, args.min_insert, args.platform)
    shots = sum(len(c["shots"]) for c in cards)
    total = sum(c["dur"] or 0 for c in cards)

    print("== 分镜时长自检 ==")
    print(f"文件：{args.path}")
    print(f"平台：{args.platform}（单卡 {PLATFORM_MIN.get(args.platform, 2.0):g}–{limit:g}s）"
          f"　1 秒档校准位：{args.min_insert:g}s")
    print(f"卡 {len(cards)} 张 / 镜头 {shots} 个 / 合计 {total:g}s")
    inferred = [c["label"] for c in cards if c.get("inferred")]
    if inferred:
        print(f"卡长由镜头累加推断：{', '.join(inferred)}")
    if unresolved:
        print(f"警告：{len(unresolved)} 行像镜头但读不出时长，已跳过（例：{unresolved[0]}）")
    print()

    if not findings:
        print("通过：未发现 P0/P1/P2。")
        return 0

    order = {"P0": 0, "P1": 1, "P2": 2}
    findings.sort(key=lambda f: (order[f["level"]], f["where"]))
    for f in findings:
        print(f"[{f['level']}] {f['where']}：{f['msg']}")

    n0 = sum(1 for f in findings if f["level"] == "P0")
    n1 = sum(1 for f in findings if f["level"] == "P1")
    n2 = len(findings) - n0 - n1
    print()
    print(f"汇总：P0 {n0} 条 / P1 {n1} 条 / P2 {n2} 条")

    if n0:
        return 2
    if n1 and args.strict:
        return 2
    return 1


if __name__ == "__main__":
    sys.exit(main())
