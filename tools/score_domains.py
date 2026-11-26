
# -*- coding: utf-8 -*-
import os, re, json
R = 'D:/指令库'
J = lambda *p: os.path.join(R, *p)
SW = 'skills/script-writing-studio/skills/script-writing-studio/references'
DOM = [
 ("叙事分镜", ["skills/cinematic-storyboard-prompt/references"], "skills/cinematic-storyboard-prompt/references/shot-grammar.md"),
 ("故事机理", ["skills/story-craft/references"], "skills/story-craft/references/structure.md"),
 ("压缩配平", ["skills/cinematic-storyboard-prompt/references/unit-compression.md"], "skills/cinematic-storyboard-prompt/references/unit-compression.md"),
 ("剧本创作·开发", ["专家团/script-writing-studio/skills/"+SW.replace('skills/','')+"/01-script-creation.md"], "专家团/script-writing-studio/skills/script-writing-studio/references/01-script-creation.md"),
 ("打斗", ["skills/combat-storyboard/references"], "skills/combat-storyboard/references/打斗-节奏与时间操控.md"),
 ("剧本创作·写作", ["专家团/script-writing-studio/skills/script-writing-studio/references/03-dialogue-expert.md"], "专家团/script-writing-studio/skills/script-writing-studio/references/03-dialogue-expert.md"),
 ("剧本创作·剧本医生", ["专家团/script-writing-studio/skills/script-writing-studio/references/02-script-doctor.md"], "专家团/script-writing-studio/skills/script-writing-studio/references/02-script-doctor.md"),
 ("剧本创作·本土化", ["专家团/script-writing-studio/skills/script-writing-studio/references/02c-localization.md"], "专家团/script-writing-studio/skills/script-writing-studio/references/02c-localization.md"),
 ("Seedance 适配", ["skills/cinematic-storyboard-prompt/references/seedance2-prompt-gates.md"], "skills/cinematic-storyboard-prompt/references/seedance2-prompt-gates.md"),
 ("口播 B-roll", ["skills/b-roll-prompt/references"], "skills/b-roll-prompt/references"),
 ("表情层（FACS）", ["skills/cinematic-storyboard-prompt/references/facs-micro-expression.md"], "skills/cinematic-storyboard-prompt/references/facs-micro-expression.md"),
 ("场面调度决策", ["skills/cinematic-storyboard-prompt/references/blocking-direction.md"], "skills/cinematic-storyboard-prompt/references/blocking-direction.md"),
 ("前期规划与资产", ["skills/ai-video-preproduction/references"], "skills/ai-video-preproduction/references/03-asset-lock.md"),
 ("跨集台账", ["skills/script-continuity/references"], "skills/script-continuity/references/schema.md"),
 ("自我迭代（元）", ["skills/self-iteration/references"], "skills/self-iteration/references/vetting-protocol.md"),
]
EVID = re.compile(r"实测|来源|样本|依据|官方|B 站|Av\d|r\d{2}|20\d\d-\d\d")
def files_of(paths):
    out = []
    for p in paths:
        fp = J(p)
        if os.path.isfile(fp): out.append(fp)
        elif os.path.isdir(fp):
            for dp, dn, fn in os.walk(fp):
                if '__pycache__' in dp: continue
                out += [os.path.join(dp,f) for f in fn if f.endswith('.md')]
    return sorted(set(out))
rows = []
for name, paths, _ in DOM:
    fs = files_of(paths)
    size = sum(os.path.getsize(f) for f in fs)
    crit = ev = fail = 0
    for f in fs:
        for line in open(f, encoding='utf-8', errors='ignore').read().split('\n'):
            s = line.strip()
            if not s: continue
            if s.startswith('| ') or re.match(r"^(\d+\.|[-*+] )", s):
                crit += 1
                if EVID.search(s): ev += 1
                if ('失败' in s or '反例' in s or '反模式' in s): fail += 1
    rows.append(dict(domain=name, refs=len(fs), kb=round(size/1024,1), crit=crit, ev=ev,
                     ev_pct=round(100.0*ev/crit,1) if crit else 0.0, fail=fail))
open(J('work/tmp/r71_metrics.json'),'w',encoding='utf-8').write(json.dumps(rows,ensure_ascii=False,indent=1))
for r in rows: print(r['domain'], r['refs'], r['kb'], r['crit'], r['ev_pct'], r['fail'])

os.makedirs(J('work/tmp/blind2'), exist_ok=True)
DROP = re.compile(r"来源：|来源:|B 站|bilibili|https?://|r\d{2} 吸收|吸收自|轮次")
picked = []
CLEAN = re.compile(r"\br\d{2}\b|Av\d+")
for idx, (name, _, pref) in enumerate(DOM, 1):
    fp = J(pref)
    if os.path.isdir(fp):
        cand = sorted(glob for glob in [os.path.join(fp,f) for f in os.listdir(fp)] if glob.endswith('.md'))
        best = None
        for f in cand:
            lines = open(f, encoding='utf-8', errors='ignore').read().split('\n')
            for st in range(0, max(1,len(lines)-40), 5):
                win = lines[st:st+40]
                c = sum(1 for l in win if l.strip().startswith('| ') or re.match(r"^(\d+\.|[-*+] )", l.strip()))
                if best is None or c > best[0]: best = (c, f, st, win)
        c, fp, st, win = best
    else:
        lines = open(fp, encoding='utf-8', errors='ignore').read().split('\n')
        best = None
        for st in range(0, max(1,len(lines)-40), 5):
            win = lines[st:st+40]
            c = sum(1 for l in win if l.strip().startswith('| ') or re.match(r"^(\d+\.|[-*+] )", l.strip()))
            if best is None or c > best[0]: best = (c, st, win)
        c, st, win = best
    kept = [CLEAN.sub('rNN', l) for l in win if not DROP.search(l)]
    open(J('work/tmp/blind2','S%02d.md'%idx),'w',encoding='utf-8').write('# 判据片段 S%02d\n\n'%idx + '\n'.join(kept) + '\n')
    picked.append((idx, name, os.path.basename(fp), len(kept), c))
for p in picked: print('S%02d'%p[0], p[1], p[2], p[3], 'lines /', p[4], 'crit')
