# -*- coding: utf-8 -*-
"""
剧本解析器 —— 把 docx / txt / md 剧本拆成「集 → 场 → 人物 → 正文证据」的结构化骨架。

这一层只做确定性工作，不做任何语义判断：
  · 集号、场号、场名、场景、时间、内外景、人物清单，全部从剧本原文直接读出来
  · 每场正文里凡是涉及穿着、伤情、道具、体态的句子，附带的行号一起抓出来，
    作为后续人工/模型判定造型的证据（剧本很少直接写"她穿什么"，但会写"扯断了裙子"）

用法：
  python parse_script.py <剧本文件> --out <项目目录>

输出：
  <项目目录>/data/episodes.draft.json   待补全的骨架（人物已填，造型待定）
  <项目目录>/data/parse_report.txt      解析报告（集数、场数、人物、异常行）
"""

import argparse
import html
import json
import re
import sys
import zipfile
from collections import Counter, OrderedDict
from pathlib import Path

# ---------------------------------------------------------------- 文本抽取

def read_docx(path):
    with zipfile.ZipFile(path) as z:
        xml = z.read("word/document.xml").decode("utf-8")
    xml = re.sub(r"</w:p>", "\n", xml)
    xml = re.sub(r"<w:tab/>", "\t", xml)
    xml = re.sub(r"<w:br/>", "\n", xml)
    xml = re.sub(r"<[^>]+>", "", xml)
    return html.unescape(xml)


def read_any(path):
    p = Path(path)
    if p.suffix.lower() == ".docx":
        raw = read_docx(p)
    elif p.suffix.lower() == ".doc":
        sys.exit("[ERR] 不支持旧版 .doc，请先另存为 .docx")
    else:
        raw = p.read_text(encoding="utf-8", errors="ignore")
    lines = [re.sub(r"[\u3000\xa0]+", " ", l).strip() for l in raw.split("\n")]
    return [l for l in lines if l]


# ---------------------------------------------------------------- 结构识别

TIME_WORDS = "清晨|凌晨|深夜|黄昏|傍晚|午后|白天|晚上|午|暮|晨|日|夜"
SCENE_RE = re.compile(
    r"^第(\d+)集\s*第(\d+)章\s*(\d+)-(\d+)-(\S+)\s+(.+?)\s+(" + TIME_WORDS + r")\s*(内|外)?\s*$"
)
EP_TITLE_RE = re.compile(r"^第(\d+)集\s*第(\d+)章\s*(?!\d+-\d+-)(.+)$")
CAST_RE = re.compile(r"^人[物员][:：]\s*(.+)$")

# 镜头标记，用于切句和给正文分段
SHOT_RE = re.compile(r"^[△▲【\[]")

# 剧本里有两种镜头行写法：带符号的「△全景：」和不带符号的「全景：」。
# 这些行是没有说话人的描述，在场所有人都适用，不能被当成台词说话人。
SHOT_WORDS = ("大特写", "中近景", "全景", "远景", "中景", "近景", "特写",
              "俯拍", "仰拍", "字幕", "画外", "音效", "音", "画面", "镜头")


def _speaker(line):
    """返回该行的说话人；镜头描述行/动作行返回 None（表示无主，全场共用）。"""
    if SHOT_RE.match(line):
        return None
    for w in SHOT_WORDS:
        if line.startswith(w + "：") or line.startswith(w + ":"):
            return None
    m = re.match(r"^([\u4e00-\u9fa5A-Za-z0-9]{1,8})[（(：:]", line)
    return m.group(1) if m else None

# 造型/状态证据词（只是线索，最终判定靠人）
COSTUME_WORDS = [
    "衣服", "衣裳", "衣", "裙", "西装", "礼服", "婚纱", "衬衫", "外套", "风衣", "大衣",
    "睡衣", "浴袍", "浴巾", "毛巾", "病号服", "制服", "工装", "围裙", "马甲", "T恤",
    "卫衣", "牛仔", "高跟鞋", "皮鞋", "运动鞋", "拖鞋", "包", "领带", "丝巾",
    "项链", "戒指", "手链", "耳环", "手表", "妆", "口红", "面膜", "头发", "发型",
    "扎", "散", "盘发", "披", "染", "换", "穿", "脱", "扒", "撕", "扯",
]
STATE_WORDS = [
    "血", "伤", "湿", "晕", "醉", "吐", "抖", "抽搐", "跪", "摔", "打", "掐",
    "红印", "巴掌", "淤", "瘀", "缝针", "绷带", "输液", "病床", "手术", "昏迷",
    "发烧", "苍白", "赤脚", "裸", "狼狈", "冷汗", "喘",
]
PROP_WORDS = [
    "手机", "卡", "黑卡", "支票", "协议", "合同", "钥匙", "香水", "花", "白莲",
    "白荷", "戒指", "刀", "枪", "绳", "酒", "咖啡", "茶", "杯",
]


def split_episode(ep_lines, ep_no, chapter_title):
    """把一集的文本行切成场。返回 scenes 列表和无法归类的行。"""
    scenes = []
    orphans = []
    cur = None
    for line in ep_lines:
        m = SCENE_RE.match(line)
        if m:
            if int(m.group(1)) != ep_no:
                orphans.append(line)
                continue
            cur = {
                "no": int(m.group(4)),
                "label": f"{m.group(3)}-{m.group(4)}-{m.group(5)}",
                "shot_title": m.group(5).strip(),
                "location": m.group(6).strip(),
                "time": m.group(7),
                "inout": m.group(8) or "",
                "cast": [],
                "lines": [],
            }
            scenes.append(cur)
            continue
        if cur is None:
            orphans.append(line)
            continue
        cm = CAST_RE.match(line)
        if cm:
            names = [n.strip() for n in re.split(r"[、,，/]", cm.group(1))]
            cur["cast"] = [n for n in names if n and len(n) <= 10]
            continue
        cur["lines"].append(line)
    return scenes, orphans


def collect_evidence(lines, name=""):
    """从正文里抽造型/状态/道具线索句。

    台词行只归说话人本人；不带角色前缀的动作行（△、【 开头）在场所有人共用。
    否则同场三个角色会拿到一模一样的证据，等于没区分。
    """
    hits = []
    for line in lines:
        spk = _speaker(line)
        if spk and name and spk != name:
            continue
        body = re.sub(r"^[△▲【\[].*?[:：]?\s*", "", line)
        for kw in COSTUME_WORDS + STATE_WORDS + PROP_WORDS:
            if kw in body:
                seg = re.split(r"[。！？；]", body)[0].strip()
                seg = seg.strip("】] ")
                if 4 <= len(seg) <= 60 and seg not in hits:
                    hits.append(seg)
                break
    return hits[:8]


# ---------------------------------------------------------------- 主流程

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("script", help="剧本文件路径（.docx / .txt / .md）")
    ap.add_argument("--out", required=True, help="项目目录，输出到 <out>/data/")
    ap.add_argument("--title", default="", help="剧名，省略则从首行推断")
    args = ap.parse_args()

    lines = read_any(args.script)
    if not lines:
        sys.exit("[ERR] 剧本为空")

    drama = args.title
    if not drama:
        first = lines[0]
        drama = re.sub(r"^[《“\"]|[》”\"]$", "", first).strip()
        if len(drama) > 40 or "第" in drama[:3]:
            drama = Path(args.script).stem

    # 按集聚合
    episodes = OrderedDict()
    cur_ep = None
    chapter_titles = {}

    for line in lines:
        sm = SCENE_RE.match(line)
        if sm:
            ep = int(sm.group(1))
            episodes.setdefault(ep, []).append(line)
            continue
        tm = EP_TITLE_RE.match(line)
        if tm:
            ep = int(tm.group(1))
            chapter_titles[ep] = tm.group(3).strip()
            episodes.setdefault(ep, [])
            cur_ep = ep
            continue
        if cur_ep is not None:
            episodes[cur_ep].append(line)

    if not episodes:
        sys.exit("[ERR] 没识别到任何「第N集 第M章」结构，请检查剧本格式")

    all_cast = Counter()
    out_eps = []
    report = [f"剧名：{drama}", f"源文件：{args.script}", ""]
    total_scenes = 0

    for ep in sorted(episodes):
        scenes, orphans = split_episode(episodes[ep], ep, chapter_titles.get(ep, ""))
        if not scenes:
            continue
        total_scenes += len(scenes)

        # 该集所有角色（按出场顺序去重）
        cast_order = []
        for s in scenes:
            for n in s["cast"]:
                if n not in cast_order:
                    cast_order.append(n)
                all_cast[n] += 1

        chars = []
        for name in cast_order:
            own = [s for s in scenes if name in s["cast"]]
            ev = []
            for s in own:
                ev.extend(collect_evidence(s["lines"], name))
            chars.append({
                "name": name,
                "costume_id": "",
                "costume": "",
                "hair": "",
                "skill": "",
                "condition": "",
                "presence": "画面",
                "props": [],
                "note": "",
                "scene_labels": [s["label"] for s in own],
                "evidence": ev[:8],
            })

        out_eps.append({
            "ep": ep,
            "title": chapter_titles.get(ep, ""),
            "duration_sec": 0,
            "hook": "",
            "scenes": [{
                "no": s["no"],
                "location": s["location"],
                "time": s["time"],
                "inout": s["inout"],
                "light": "",
                "state": "",
                "label": s["label"],
                "shot_title": s["shot_title"],
            } for s in scenes],
            "characters": chars,
        })
        if orphans:
            report.append(f"第{ep}集：{len(orphans)} 行未归入场，首行「{orphans[0][:40]}」")

    draft = {
        "drama": drama,
        "genre": "",
        "total_episodes": len(out_eps),
        "analyzed_episodes": 0,
        "characters_meta": {n: {"role": "", "ref": "", "desc": ""} for n in all_cast},
        "episodes": out_eps,
    }

    work = Path(args.out)
    (work / "data").mkdir(parents=True, exist_ok=True)
    dst = work / "data" / "episodes.draft.json"
    dst.write_text(json.dumps(draft, ensure_ascii=False, indent=2), encoding="utf-8")

    report.append("")
    report.append(f"识别集数：{len(out_eps)}")
    report.append(f"识别场数：{total_scenes}")
    report.append(f"出场人次：{sum(all_cast.values())}　独立角色：{len(all_cast)}")
    report.append("")
    report.append("角色出场场次（前 20）：")
    for n, c in all_cast.most_common(20):
        report.append(f"  {n:<8} {c:>3} 场")
    report.append("")
    report.append("场景清单（按出现次数，前 25）：")
    loc = Counter()
    for e in out_eps:
        for s in e["scenes"]:
            loc[s["location"]] += 1
    for n, c in loc.most_common(25):
        report.append(f"  {n:<28} {c:>3} 场")
    (work / "data" / "parse_report.txt").write_text("\n".join(report), encoding="utf-8")

    print(f"[OK] {len(out_eps)} 集 / {total_scenes} 场 / {len(all_cast)} 个角色")
    print(f"[OUT] {dst}")
    print(f"[OUT] {work / 'data' / 'parse_report.txt'}")
    print("[NEXT] 补全 draft 里的 costume_id / costume / skill / condition / props 后再跑 build.py")


if __name__ == "__main__":
    main()
