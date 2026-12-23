"""注入法召回自检：把已知缺陷注入两集真实单元稿的字段，看检查器是否报出对应代码。

用法：
    python prompt_pack_recall.py --a <调参集单元稿> --b <留出集单元稿>

这是自查工具，不参与交付判定；结果用来支撑「已知形态召回」的说法，
真实语料召回仍需另行标注，不要拿它当召回率结论。
"""
import argparse
import collections
import re
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import prompt_pack_check as M

PLATFORM_VARIANTS = ['（9:16 竖版）', '（1080×1920）', '（24fps）', '（4K 超清）', '（参考生视频）']
MGMT_VARIANTS = ['，接下一段继续', '，承接上一段', '，同上一段', '，继续沿用前一镜', '，接下一大分镜', '，同一段', '，仍然保持', '，接分镜']
EMO_VARIANTS = ['愤怒', '悲伤', '恐惧', '紧张', '绝望']
LIGHT_VARIANTS = ['电影级布光', '高级光影', '氛围感拉满', '电影感']


def run(tmp, text):
    p = Path(tmp) / '_inj.md'
    p.write_text(text, encoding='utf-8')
    return [i['code'] for i in M.check(M.parse(p), 1900)]


def experiment(src, tag, tmp, limit=40):
    orig = Path(src).read_text(encoding='utf-8', errors='replace')
    units = M.parse(src)
    shots = [s for u in units for s in u['shots']]
    res = collections.Counter(); tot = collections.Counter()

    def trial(code, text):
        tot[code] += 1
        if code in run(tmp, text):
            res[code] += 1

    n = 0
    for s in shots:
        if n >= limit: break
        f = s['fields'].get('焦点')
        old = '焦点：' + f if f else ''
        if not f or orig.count(old) != 1: continue
        trial('PLATFORM-IN-PROMPT', orig.replace(old, old + PLATFORM_VARIANTS[n % 5], 1)); n += 1

    n = 0
    for s in shots:
        if n >= limit: break
        d = s['fields'].get('画面描述')
        old = '画面描述：' + d if d else ''
        if not d or orig.count(old) != 1: continue
        trial('MGMT-WORD', orig.replace(old, old + MGMT_VARIANTS[n % 8], 1)); n += 1

    n = 0
    for s in shots:
        if n >= 10: break
        d = s['fields'].get('画面描述'); key = None
        for k in ('情绪&节奏', '情绪'):
            if k in s['fields']: key = k; break
        if not d or not key: continue
        oldd = '画面描述：' + d; olde = key + '：' + s['fields'][key]
        if orig.count(oldd) != 1 or orig.count(olde) != 1: continue
        if not any(h in d for h in ['人', '他', '她', '手', '脸', '身']): continue
        d2 = d
        for w in sorted(M.MICRO, key=len, reverse=True):
            d2 = d2.replace(w, '脊背')
        t = orig.replace(olde, key + '：' + EMO_VARIANTS[n % 5], 1).replace(oldd, '画面描述：' + d2, 1)
        trial('EMO-NO-MICRO', t); n += 1

    n = 0
    for u in units:
        if n >= 8: break
        key = '光环境' if '光环境' in u['fields'] else ('光影' if '光影' in u['fields'] else None)
        if not key: continue
        old = key + '：' + u['fields'][key]
        if orig.count(old) != 1: continue
        trial('LIGHT-TEMPLATE', orig.replace(old, key + '：' + LIGHT_VARIANTS[n % 8], 1)); n += 1

    n = 0
    for u in units:
        if n >= 12: break
        for s in u['shots']:
            dur = s['fields'].get('时长', '')
            mt = M.TIME.search(dur)
            if not mt: continue
            old = '时长：' + dur
            if orig.count(old) != 1: continue
            b = float(mt.group(2))
            new = dur[:mt.start()] + '(%s-%s)' % (b + 1.5, b + 3.5) + dur[mt.end():]
            trial('SHOT-TIME-GAP', orig.replace(old, '时长：' + new, 1)); n += 1; break

    n = 0
    for u in units:
        if n >= 10: break
        for sh in u['shots']:
            key = '焦点' if '焦点' in sh['fields'] else None
            if not key: continue
            old = key + '：' + sh['fields'][key]
            if orig.count(old) != 1: continue
            trial('MISSING-FIELD', orig.replace(old, key + '：', 1)); n += 1; break

    n = 0
    for u in units:
        if n >= 10: break
        head = u['head'].strip()
        if orig.count(head) != 1: continue
        trial('HEAD-DURATION', orig.replace(head, head + ' ｜ 总时长 99.0 秒', 1)); n += 1

    n = 0
    for u in units:
        if n >= 10: break
        head = u['head'].strip()
        if orig.count(head) != 1: continue
        pad = '\n' + ('画面描述：' + '雨' * 60 + '\n') * 20
        trial('UNIT-LONG', orig.replace(head, head + pad, 1)); n += 1

    print('===', tag, Path(src).name, 'units', len(units), 'shots', len(shots))
    for code in sorted(tot):
        print('  %-20s %d/%d = %.0f%%' % (code, res[code], tot[code], 100.0 * res[code] / tot[code]))
    return res, tot


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument('--a', required=True, help='调参集单元稿')
    ap.add_argument('--b', required=True, help='留出集单元稿')
    args = ap.parse_args(argv)
    with tempfile.TemporaryDirectory() as tmp:
        ra, ta = experiment(args.a, 'TUNING', tmp)
        rb, tb = experiment(args.b, 'HELD-OUT', tmp)
    hit = sum(ra.values()); alls = sum(ta.values())
    hit2 = sum(rb.values()); alls2 = sum(tb.values())
    print('TOTAL %d/%d (tuning) + %d/%d (held-out)' % (hit, alls, hit2, alls2))
    return 0 if hit == alls and hit2 == alls2 else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))