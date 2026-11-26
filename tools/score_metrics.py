# -*- coding: utf-8 -*-
import os, re, glob, json
root = "D:/指令库"
domains = {
 "叙事分镜": "skills/cinematic-storyboard-prompt/references",
 "打斗": "skills/combat-storyboard/references",
 "前期规划与资产": "skills/ai-video-preproduction/references",
 "自我迭代（元）": "skills/self-iteration/references",
 "故事机理": "skills/story-craft/references",
}
ev_kw = re.compile(r"实测|来源|样本|依据|官方|B 站|Av\d|r\d{2}\b|20\d\d-\d\d")
print("%-14s %5s %8s %7s %7s %7s %6s" % ("域", "refs", "KB", "判据行", "带依据", "依据率", "失败表"))
for d, p in domains.items():
    full = os.path.join(root, p)
    files = sorted(glob.glob(full + "/*.md"))
    tot_bytes = sum(os.path.getsize(f) for f in files)
    crit = ev = fail = 0
    for f in files:
        for line in open(f, encoding="utf-8", errors="ignore"):
            t = line.strip()
            if not t: continue
            is_row = t.startswith("|") and not set(t) <= set("|-: ")
            is_li = t.startswith(("- ", "* ", "1. ", "2. ", "3. ")) or re.match(r"^\d+\.", t)
            if is_row or is_li:
                crit += 1
                if ev_kw.search(t): ev += 1
                if re.search(r"反模式|常见失败|不收|禁用|红线|禁止", t): fail += 1
    print("%-14s %5d %8.1f %7d %7d %6.1f%% %6d" % (d, len(files), tot_bytes/1024, crit, ev, (ev/crit*100 if crit else 0), fail))

# 盲评包：抽 6 段，去掉来源/轮次行
targets = [
 ("S1", "skills/cinematic-storyboard-prompt/references/shot-language.md", "十七、走进角色内心"),
 ("S2", "skills/combat-storyboard/references/打斗-节奏与时间操控.md", "十一、命中镜的两段式"),
 ("S3", "skills/cinematic-storyboard-prompt/references/shot-language.md", "十六、紧张段"),
 ("S4", "skills/ai-video-preproduction/references/asset-prompt-templates.md", "十二、定妆资产板"),
 ("S5", "skills/cinematic-storyboard-prompt/references/facs-micro-expression.md", "F-07"),
 ("S6", "skills/cinematic-storyboard-prompt/references/continuity-audit.md", "机检读数的可信边界"),
]
out = "D:/指令库/work/tmp/blind"
os.makedirs(out, exist_ok=True)
for tag, rel, marker in targets:
    lines = open(os.path.join(root, rel), encoding="utf-8", errors="ignore").read().split("\n")
    start = next((i for i, L in enumerate(lines) if marker in L), None)
    if start is None:
        print("MISS", tag, marker); continue
    # 取到下一个二级标题
    end = next((j for j in range(start + 1, len(lines)) if lines[j].startswith("## ")), min(len(lines), start + 140))
    body = [L for L in lines[start:end] if not re.search(r"来源：|来源:|r\d{2} 吸收|B 站|Av\d|拆解笔记", L)]
    # 抹掉编号与标题里的领域线索
    text = "\n".join(body)
    text = re.sub(r"（2026-\d\d-\d\d r\d+ 吸收[^）]*）", "", text)
    text = re.sub(r"^## .*$", "## 待评段落", text, count=1)
    open(os.path.join(out, tag + ".md"), "w", encoding="utf-8").write(text + "\n")
    print(tag, "lines=", len(body), "chars=", len(text))
