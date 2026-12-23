# -*- coding: utf-8 -*-
"""台词可机检八项（剧灵 Skill 4 的「实现层」）。

Skill 4 的七维诊断是给 AI 的判断框架；其中能在文本层数出来的部分，本脚本代劳，
剩下的（潜台词层级、金句潜力、类型语感的具体分寸）必须由 AI 复核——本脚本
全绿不等于台词合格。

用法：
  python dialogue_check.py <剧本.txt> [--genre 古装|现代|悬疑|喜剧|年代] [--json]
  python dialogue_check.py --selftest
退出码：0 无硬伤；1 有硬伤（E 级）；2 输入不可读。
"""
import argparse, json, re, sys

SPK = re.compile(r"^([^\s：:（(]{1,12})(?:[（(]([^)）]{0,20})[)）])?\s*[：:]\s*(.+)$")
HEAD = re.compile(r"^\s*(#{1,6}\s|[-*+]\s|\||>|\d+[.、])")
SCENE = re.compile(r"^\s*(第[0-9一二三四五六七八九十百]+场|场\s*\d+[-.]\d+|【.*?】)")
MARK = re.compile(r"^(镜号|\*\*画面|画面描述|景别|运镜|提示词|时长|音效)[:：\s*]")
# 分镜稿/表格稿的字段名，不能当说话人
FIELDS = ("镜号", "画面", "画面描述", "景别", "运镜", "视角", "机位", "光影", "光线", "台词",
          "音效", "音乐", "时长", "提示词", "人物", "场景", "动作", "情绪", "备注", "关联剧本",
          "角色瞬间", "关键物", "三方校验", "段落", "场号", "道具", "服装")

MODERN = ("OK", "ok", "项目", "效率", "沟通", "复盘", "落地", "赋能", "链路", "对齐",
          "推进一下", "优化一下", "指标", "闭环", "抓手", "破防", "emo", "内卷", "躺平")
EXPO = re.compile(r"你忘了|你知道(吗|吧)?|你是知道的|大家都知道|我之前说过|"
                  r"我(是|乃).{0,10}(弟子|门人|第[0-9一二三四五六七八九十]+代)|"
                  r"三年前|十年前|当年我们")
PUSH = re.compile(r"不|没|别|但是|可是|凭什么|难道|除非|休想|闭嘴|滚|为什么|谁|敢|若|否则")
CJK = re.compile(r"[\u4e00-\u9fff]")

def parse(text):
    scenes, cur, lines = [], "全文", []
    for raw in text.split("\n"):
        s = raw.strip()
        if not s:
            continue
        if SCENE.match(s):
            if lines:
                scenes.append((cur, lines))
            cur, lines = s.strip("# 【】"), []
            continue
        if HEAD.match(s):
            continue
        m = SPK.match(s)
        if m and m.group(1) not in FIELDS and CJK.search(m.group(3)):
            lines.append(dict(spk=m.group(1), tone=m.group(2) or "", line=m.group(3).strip()))
    if lines:
        scenes.append((cur, lines))
    return scenes

def bigrams(s):
    cs = CJK.findall(s)
    return {cs[i] + cs[i + 1] for i in range(len(cs) - 1)}

def check(scenes, genre):
    issues = []
    def add(sev, code, where, msg):
        issues.append(dict(severity=sev, code=code, where=where, msg=msg))
    for scene, lines in scenes:
        prev_len, run_len = None, 1
        for i, ln in enumerate(lines):
            n = len(CJK.findall(ln["line"]))
            ln["n"] = n
            if n > 35:
                add("E", "LONG", "%s 第%d句" % (scene, i + 1), "单句 %d 字超过 35，演员喘不过气" % n)
            if prev_len is not None and abs(n - prev_len) <= 2:
                run_len += 1
                if run_len == 3:
                    add("W", "SAME_LEN", "%s 第%d句起" % (scene, i - 1), "连续 3 句字数差 ≤2，节奏死板")
            else:
                run_len = 1
            prev_len = n
            if genre in ("古装", "年代"):
                hit = [w for w in MODERN if w in ln["line"]]
                if hit:
                    add("E", "MODERN_WORD", "%s 第%d句" % (scene, i + 1), "跨类型现代词：%s" % "／".join(hit[:3]))
            if EXPO.search(ln["line"]):
                add("W", "EXPOSITION", "%s 第%d句" % (scene, i + 1), "疑似向对方/观众讲设定")
        for i in range(len(lines) - 2):
            win = lines[i:i + 3]
            if not any(PUSH.search(w["line"]) for w in win):
                common = bigrams(win[0]["line"])
                for w in win[1:]:
                    common &= bigrams(w["line"])
                if not common:
                    add("W", "NO_ADVANCE", "%s 第%d–%d句" % (scene, i + 1, i + 3), "连续 3 句无反向力、无共享实词，疑原地踏步")
        total = sum(w["n"] for w in lines)
        if total / 4.0 > 30:
            add("I", "TIME", scene, "台词约 %.1f 秒（%d 字 / 4），超单段 30 秒上限，须拆 Part" % (total / 4.0, total))
        untag = sum(1 for w in lines if not w["tone"])
        if lines and untag / float(len(lines)) > 0.6:
            add("I", "TAG_MISS", scene, "%d/%d 句无语气或动作标签，表演信息缺失" % (untag, len(lines)))
    prof = {}
    for _, lines in scenes:
        for ln in lines:
            p = prof.setdefault(ln["spk"], dict(n=0, lens=[], bg={}))
            p["n"] += 1
            p["lens"].append(len(CJK.findall(ln["line"])))
            for b in bigrams(ln["line"]):
                p["bg"][b] = p["bg"].get(b, 0) + 1
    names = [k for k, v in prof.items() if v["n"] >= 3]
    top = {k: set(sorted(prof[k]["bg"], key=prof[k]["bg"].get, reverse=True)[:5]) for k in names}
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            a, b = names[i], names[j]
            ov = top[a] & top[b]
            la = sum(prof[a]["lens"]) / float(prof[a]["n"])
            lb = sum(prof[b]["lens"]) / float(prof[b]["n"])
            if len(ov) >= 3 and abs(la - lb) <= 2:
                add("W", "VOICE_FLAT", "%s / %s" % (a, b),
                    "高频词重叠 %d 个且平均句长差 ≤2 字，遮住名字认不出谁在说" % len(ov))
    return issues, prof

def report(issues, prof, genre):
    hard = [i for i in issues if i["severity"] == "E"]
    print("台词可机检八项｜题材 %s｜角色 %d 个｜问题 %d 条（E 硬伤 %d）" % (genre, len(prof), len(issues), len(hard)))
    for k in ("E", "W", "I"):
        for i in [x for x in issues if x["severity"] == k]:
            print("  [%s] %-12s %-22s %s" % (k, i["code"], i["where"], i["msg"]))
    if not issues:
        print("  未发现可机检问题——注意：潜台词、金句、类型分寸本脚本判不了，仍需 AI 复核。")
    return 1 if hard else 0

SELF = """第1场 夜 天台
林霜（压低）：你把人带出来了。
陈默：没有。
林霜：那你手里拿的是什么，这项目我们要 push 一下，效率第一。
陈默：你忘了吗，三年前我们就是在这里说好的，大家都知道这件事。
林霜：我恨你。
陈默：我知道。
林霜：我恨你。
陈默：我真的知道。
"""
def selftest():
    scenes = parse(SELF)
    issues, prof = check(scenes, "古装")
    codes = {i["code"] for i in issues}
    must = {"MODERN_WORD", "EXPOSITION", "SAME_LEN"}
    assert must <= codes, "selftest 未命中：%s" % (must - codes)
    assert any(c in codes for c in ("NO_ADVANCE", "VOICE_FLAT")), "selftest 未命中推进/声音项"
    print("SELFTEST OK", sorted(codes))
    return 0

def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("path", nargs="?")
    ap.add_argument("--genre", default="现代")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--force", action="store_true", help="跳过剧本格式嗅探")
    a = ap.parse_args(argv)
    if a.selftest:
        return selftest()
    if not a.path:
        print("需要剧本路径（或 --selftest）", file=sys.stderr)
        return 2
    try:
        text = open(a.path, encoding="utf-8", errors="ignore").read()
    except OSError as e:
        print("读不到文件：%s" % e, file=sys.stderr)
        return 2
    scenes = parse(text)
    nlines = len([1 for x in text.split(chr(10)) if x.strip()])
    dlg = sum(len(v) for _, v in scenes)
    marks = sum(1 for x in text.split(chr(10)) if MARK.search(x))
    if not a.force and (dlg < 3 or dlg / float(max(nlines, 1)) < 0.15 or marks >= 5):
        print("输入不像剧本：%d 行里认出 %d 句台词（%.0f%%），分镜字段行 %d 行。"
              "分镜稿/表格稿请勿用本脚本；确认无误可加 --force。"
              % (nlines, dlg, 100.0 * dlg / max(nlines, 1), marks), file=sys.stderr)
        return 2
    issues, prof = check(scenes, a.genre)
    if a.json:
        print(json.dumps(dict(genre=a.genre, roles=list(prof), issues=issues), ensure_ascii=False, indent=1))
        return 1 if any(i["severity"] == "E" for i in issues) else 0
    return report(issues, prof, a.genre)

if __name__ == "__main__":
    sys.exit(main())
