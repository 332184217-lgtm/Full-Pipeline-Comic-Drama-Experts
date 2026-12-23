# -*- coding: utf-8 -*-
"""节奏可机检：六项节奏检查＋一项时长提示（剧灵 Professor 01/01b 的「实现层」）。

01b-rhythm-matrix 的节奏档位、3-7-30 法则、呼吸镜头合法条件、平台节奏红线
原本是给 AI 的判断框架加「待填档案」；其中能在文本层数出来的部分由本脚本代劳。
数不出来的（慢镜头是否真的承担情绪、钩子是否真的好）必须由 AI 复核——
本脚本全绿不等于节奏对。

用法：
  python pace_check.py <剧本.txt> --tier short [--target-seconds 90] [--json]
  python pace_check.py --selftest
档位：film（电影感中速）/ short（短视频中高密度，默认）/ action（高密度动作或强钩子）/ slow（慢节奏但高信息）
退出码：0 无硬伤；1 有硬伤（E 级）；2 输入不可读或不像剧本。
"""
import argparse, json, re, sys

SPK = re.compile(r"^([^\s：:（(]{1,12})(?:[（(]([^)）]{0,20})[)）])?\s*[：:]\s*(.+)$")
HEAD = re.compile(r"^\s*(#{1,6}\s|[-*+]\s|\||>|\d+[.、])")
SCENE = re.compile(r"^\s*(第[0-9一二三四五六七八九十百]+场|场\s*\d+[-.]\d+|【.*?】)")
MARK = re.compile(r"^(镜号|\*\*画面|画面描述|景别|运镜|提示词|时长|音效)[:：\s*]")
FIELDS = ("镜号", "画面", "画面描述", "景别", "运镜", "视角", "机位", "光影", "光线", "台词",
          "音效", "音乐", "时长", "提示词", "人物", "场景", "动作", "情绪", "备注", "关联剧本",
          "角色瞬间", "关键物", "三方校验", "段落", "场号", "道具", "服装", "发布平台", "节奏档位")
CJK = re.compile(r"[\u4e00-\u9fff]")

# 钩子：观众在头几秒必须看到的「有事发生」
HOOK = re.compile(r"撞|摔|砸|夺|抢|掐|扇|踹|推|拽|拖|按在|血|碎|裂|爆|喊|吼|尖叫|哭|跪|逃|追|"
                  r"冲进|闯|踹开|甩|砸门|掀|泼|亮出|指|掏|拔|刀|枪|耳光|晕|倒|抓|"
                  r"拍|掌|拳|踢|踩|砍|刺|捅|绑|勒|逼|威胁|尸体|血污|兵器|伤|死|杀|狞|嘲|冷笑|大笑|掐住|推倒|撞|扔|撕|咬")
# 反转 / 冲突标记
TURN = re.compile(r"不|没|别|但是|可是|凭什么|难道|除非|休想|闭嘴|滚|为什么|谁敢|否则|"
                  r"其实|原来|反而|早就|骗|装作|翻脸|瞒|假的|假的吧|已经死|背叛|离婚|开除|赶出去")
# 目标 / 阻力
GOAL = re.compile(r"我要|我得|必须|不能|不许|要么|不然|求|帮我|让我|凭什么|敢|打算|决定|走|离开|留下")

# 阈值口径见 references/01c-pace-checks.md「阈值是怎么定出来的」：dead / breath / scene 已用 18 部真实短剧剧本校准，
# 红线定在「只点最慢的一到两成」的位置，宁宽不吵。
TIERS = {"film": dict(open=5.0, turn=30.0, goal=45.0, dead=12.0, breath=2, scene=90.0),
         "short": dict(open=5.0, turn=15.0, goal=30.0, dead=8.0, breath=1, scene=45.0),
         "action": dict(open=3.0, turn=10.0, goal=20.0, dead=7.0, breath=1, scene=30.0),
         "slow": dict(open=5.0, turn=45.0, goal=60.0, dead=15.0, breath=99, scene=120.0)}


SCENE2 = re.compile(r"^\s*\*{0,2}\s*(场景\s*\d+|第\s*\d+\s*场|场\s*\d+)")
END_PUNCT = re.compile(r"[\u3002\uff01\uff1f.\u3001\uff0c\uff1b\uff1a\u2026\u2014\uff09)]$")
TONE = re.compile(r"^[（(][^)）]{0,30}[)）]$")


def indent(raw):
    n = 0
    for ch in raw:
        if ch == " ":
            n += 1
        elif ch == chr(9):
            n += 4
        else:
            break
    return n


def speaker_name(s):
    t = s.strip().strip("*").strip()
    if not t or len(t) > 12 or END_PUNCT.search(t) or TONE.match(t):
        return None
    if t in FIELDS or not CJK.search(t) or re.search(r"[，。！？、；：]", t):
        return None
    return t


def parse(text):
    # 两种常见版面都读：
    #   A 行内式（剧本/分镜通用）：角色（语气）：台词
    #   B 块式（M1 标准剧本）：**场景 N ...** 场景行 + 独立角色行 + 缩进台词块 + 缩进动作行
    scenes, cur, rows = [], "全文", []
    spk = None
    for raw in text.split(chr(10)):
        if not raw.strip():
            spk = None
            continue
        s = raw.strip()
        if SCENE2.match(s) or SCENE.match(s):
            if rows:
                scenes.append((cur, rows))
            cur = re.sub(r"\*+", "", s)[:40]
            rows, spk = [], None
            continue
        if HEAD.match(s) or MARK.match(s):
            continue
        m = SPK.match(s.lstrip("* ").strip())
        if m and m.group(1) not in FIELDS and CJK.search(m.group(3)):
            body = m.group(3).strip()
            rows.append(dict(kind="d", spk=m.group(1), text=body, n=len(CJK.findall(body))))
            spk = m.group(1)
            continue
        if indent(raw) >= 8:
            name = speaker_name(s)
            if name:
                spk = name
                continue
            if TONE.match(s):
                continue
            n = len(CJK.findall(s))
            if n >= 2:
                rows.append(dict(kind="d", spk=spk or "", text=s.strip("*").strip(), n=n))
            continue
        spk = None
        n = len(CJK.findall(s))
        if n >= 2:
            rows.append(dict(kind="a", spk="", text=s, n=n))
    if rows:
        scenes.append((cur, rows))
    return scenes


def seconds(row, rate=4.0):
    if row["kind"] == "d":
        return max(0.8, row["n"] / rate)
    return max(1.0, row["n"] / 6.0)


def check(scenes, tier, target, rate=4.0):
    P = TIERS[tier]
    issues = []

    def add(sev, code, where, msg):
        issues.append(dict(severity=sev, code=code, where=where, msg=msg))

    flat = []
    for scene, rows in scenes:
        for r in rows:
            flat.append((scene, r))
    if not flat:
        return issues, 0.0

    t = 0.0
    for scene, r in flat:
        r["t0"], r["t1"] = t, t + seconds(r, rate)
        t = r["t1"]
    total = t

    def window(limit):
        return [(sc, r) for sc, r in flat if r["t0"] < limit]

    win = window(P["open"])
    if not any(r["kind"] == "d" or HOOK.search(r["text"]) for sc, r in win):
        add("E", "OPEN_HOOK", "0–%.0f 秒" % P["open"],
            "开场只有环境或静态动作，没有台词、没有冲突动作——观众在这段就会划走")

    win = window(P["turn"])
    if not any(TURN.search(r["text"]) for sc, r in win):
        add("W", "FIRST_TURN", "0–%.0f 秒" % P["turn"],
            "%.0f 秒内没有反转或冲突标记（不／凭什么／其实／原来／骗…）" % P["turn"])

    win = window(P["goal"])
    dlg = [r for sc, r in win if r["kind"] == "d"]
    if not any(GOAL.search(r["text"]) for sc, r in win) and not any(TURN.search(r["text"]) for sc, r in win):
        add("W", "GOAL_VISIBLE", "0–%.0f 秒" % P["goal"],
            "%.0f 秒内既没有目标词、也没有冲突词——看不出谁想要什么（只缺目标词不算，动作可以代替表达）" % P["goal"])

    run, run_start, breaths = [], None, []
    for sc, r in flat:
        is_quiet = r["kind"] == "a" and not HOOK.search(r["text"]) and not TURN.search(r["text"])
        if is_quiet:
            if not run:
                run_start = r["t0"]
            run.append((sc, r))
        else:
            if run and run[-1][1]["t1"] - run_start >= P["dead"]:
                breaths.append((run_start, run[-1][1]["t1"], run[0][0]))
            run = []
    if run and run[-1][1]["t1"] - run_start >= P["dead"]:
        breaths.append((run_start, run[-1][1]["t1"], run[0][0]))

    for t0, t1, sc in breaths:
        add("W", "DEAD_AIR", "%s｜%.1f–%.1f 秒" % (sc, t0, t1),
            "连续 %.1f 秒无台词、无冲突动作；按 01b「呼吸镜头合法条件」须写明承担情绪／悬念／关系／信息／记忆点／蓄力哪一项，否则删或并" % (t1 - t0))
    if len(breaths) > P["breath"]:
        add("W", "BREATH_BUDGET", "全篇",
            "%s 档慢段 %d 处，超过上限 %d 处" % (tier, len(breaths), P["breath"]))

    for scene, rows in scenes:
        span = rows[-1]["t1"] - rows[0]["t0"]
        if span > P["scene"]:
            add("I", "SCENE_LONG", scene, "单场约 %.1f 秒，超过 %s 档建议 %.0f 秒" % (span, tier, P["scene"]))

    if target:
        dev = abs(total - target) / float(target)
        if dev > 0.2:
            add("I", "RUNTIME", "全篇", "估算 %.1f 秒，目标 %.0f 秒，偏差 %.0f%%（>20%%）" % (total, target, dev * 100))
    return issues, total


def report(issues, total, tier, target):
    hard = [i for i in issues if i["severity"] == "E"]
    print("节奏可机检（六项＋时长提示）｜档位 %s｜估算 %.1f 秒%s｜问题 %d 条（E 硬伤 %d）"
          % (tier, total, ("／目标 %.0f 秒" % target) if target else "", len(issues), len(hard)))
    for k in ("E", "W", "I"):
        for i in [x for x in issues if x["severity"] == k]:
            print("  [%s] %-13s %-24s %s" % (k, i["code"], i["where"], i["msg"]))
    if not issues:
        print("  未发现可数问题。慢镜头是否真的承担功能、钩子是否真的好，仍须人工复核。")


GOOD = """第1场 办公室 日 内
林悦：这份报告我昨天就交了。
主管：我没看到。
林悦（压着火）：你没看邮箱。
主管：我说没看到，就是没看到。
"""

COLD = """第1场 老街 晨 外
清晨的阳光照在青石板路上。
远处有卖早点的摊子，蒸汽慢慢升起来。
一只猫从墙头跳下来，走过整条街。
风吹动晾在竹竿上的衣服。
"""

LONG = """第1场 空屋 夜 内
墙上的钟停了很久。
桌上落了一层灰。
窗帘一半垂在地上。
窗外的路灯忽明忽暗。
地板缝里长出一点草。
门框上的旧春联褪成白色。
"""


def selftest():
    ok = True
    sc = parse(GOOD)
    iss, total = check(sc, "short", 0)
    hard = [i for i in iss if i["severity"] == "E"]
    print("selftest-good:", "OK" if not hard else "FAIL", [i["code"] for i in hard])
    ok = ok and not hard
    sc = parse(COLD)
    iss, total = check(sc, "short", 0)
    codes = [i["code"] for i in iss if i["severity"] == "E"]
    print("selftest-cold:", "OK" if "OPEN_HOOK" in codes else "FAIL", codes)
    ok = ok and "OPEN_HOOK" in codes
    sc = parse(LONG)
    iss, total = check(sc, "short", 0)
    codes = [i["code"] for i in iss]
    print("selftest-dead:", "OK" if "DEAD_AIR" in codes else "FAIL", codes)
    ok = ok and "DEAD_AIR" in codes
    print("SELFTEST", "OK" if ok else "FAIL")
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("script", nargs="?")
    ap.add_argument("--tier", default="short", choices=sorted(TIERS))
    ap.add_argument("--target-seconds", type=float, default=0.0)
    ap.add_argument("--rate", type=float, default=4.0, help="台词语速 字/秒，默认 4.0（实测中位数，见 references/01c-pace-checks.md）")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--stats", action="store_true",
                    help="只打印六项检查在本稿的触发条数（JSON），用于观测报警面")
    ap.add_argument("--dump-words", action="store_true",
                    help="打印三张词表与四档参数，供与 references/01c-pace-checks.md 对账")
    a = ap.parse_args()
    if a.dump_words:
        for name, rx in (("HOOK", HOOK), ("TURN", TURN), ("GOAL", GOAL)):
            print("%s｜%s" % (name, "｜".join(sorted(set(x for x in rx.pattern.split("|") if x)))))
        for k in sorted(TIERS):
            print("TIER｜%s｜%s" % (k, "｜".join("%s=%s" % (n, v) for n, v in TIERS[k].items())))
        return 0
    if a.selftest:
        return selftest()
    if not a.script:
        print("用法：python pace_check.py <剧本.txt> --tier short [--target-seconds 90] [--json]")
        return 2
    try:
        text = open(a.script, encoding="utf-8", errors="ignore").read()
    except OSError as e:
        print("读不了：%s" % e)
        return 2
    scenes = parse(text)
    dlg = sum(1 for _, rows in scenes for r in rows if r["kind"] == "d")
    nl = len([l for l in text.split("\n") if l.strip()])
    if not a.force and (dlg < 2 or (nl and dlg / float(nl) < 0.10)):
        print("输入不像剧本：%d 行里认出 %d 句台词（%.0f%%）。分镜稿请先转剧本，或加 --force。"
              % (nl, dlg, 100.0 * dlg / nl if nl else 0))
        return 2
    issues, total = check(scenes, a.tier, a.target_seconds, a.rate)
    if a.stats:
        cnt = {}
        for i in issues:
            cnt[i["code"]] = cnt.get(i["code"], 0) + 1
        print(json.dumps(dict(tier=a.tier, seconds=round(total, 1), counts=cnt), ensure_ascii=False))
        return 1 if any(i["severity"] == "E" for i in issues) else 0
    if a.json:
        print(json.dumps(dict(tier=a.tier, seconds=round(total, 1), target=a.target_seconds,
                              issues=issues), ensure_ascii=False, indent=1))
    else:
        report(issues, total, a.tier, a.target_seconds)
    return 1 if any(i["severity"] == "E" for i in issues) else 0


if __name__ == "__main__":
    sys.exit(main())
