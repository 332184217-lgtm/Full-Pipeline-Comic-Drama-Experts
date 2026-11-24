# -*- coding: utf-8 -*-
"""清理生成稿里的「原文：…｜」引证前缀（只删前缀，保留真实画面描述）。

来历：2026-11-09 的一次性清洗脚本（原在仓库根目录 clean_cite.py），对 40 集单元稿批量剥离
「画面描述：原文：<引证>｜<真实描述>」里的引证段。2026-11-24（r42，P2-4 收编）核证：
照雪行40集分镜/生成稿/ 的 40 份单元稿已 0 处残留，脚本无任何代码/文档引用，
故不删也不留在根目录——移入 tools/ 并补这次核证与只读模式。

用法：
  python tools/clean_cite.py --check   # 只数不改；有残留则 exit 1（当前应为 0）
  python tools/clean_cite.py           # 兜底真清一遍（幂等，已清过的文件不动）

边界：只动「生成稿/」下 *_单元稿.md 行首形态的引证前缀，不碰判据与 golden，
不碰「照雪行40集分镜/」其它子目录；该目录是主理人定的测试素材，不入库。
"""
import io, sys, os, glob, re
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

D = r"D:\指令库\照雪行40集分镜\生成稿"
PAT = re.compile(r'^画面描述：原文：[^｜]*｜(.*)$')

CHECK = '--check' in sys.argv

total = 0
touched = 0
files = 0
report = []
for f in sorted(glob.glob(os.path.join(D, "*_单元稿.md"))):
    files += 1
    with open(f, encoding='utf-8') as fh:
        lines = fh.read().split('\n')
    c = 0
    out = []
    for l in lines:
        m = PAT.match(l)
        if m:
            out.append('画面描述：' + m.group(1))
            c += 1
        else:
            out.append(l)
    if c:
        if not CHECK:
            with open(f, 'w', encoding='utf-8', newline='\n') as fh:
                fh.write('\n'.join(out))
        total += c
        touched += 1
        report.append((os.path.basename(f)[:3], c))

if CHECK:
    print('--check：%d 份单元稿，%d 份有引证前缀残留，共 %d 处' % (files, touched, total))
    print('分布:', ' '.join('%s=%d' % r for r in report) or '（无）')
    sys.exit(1 if total else 0)

print('清理完成：%d 个文件，共 %d 处' % (touched, total))
print('分布:', ' '.join('%s=%d' % r for r in report))
