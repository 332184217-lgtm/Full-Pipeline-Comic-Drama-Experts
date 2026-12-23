#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""story_lint.py —— story-craft 第一台机器入口（剧本层，2026-11-26 r94）

对 M1 / R1 格式的剧本正文做行级与场级机检，覆盖 style-anti-ai.md 与
scene-craft.md 里原本只有人查的可数判据。不判断故事好坏，只报可指认的写法。

用法：
    python skills/story-craft/scripts/story_lint.py <剧本.md> [...]
    python skills/story-craft/scripts/story_lint.py --json <剧本.md>
    python skills/story-craft/scripts/story_lint.py --selftest

退出码：0 = 无 E 级；1 = 有 E 级；2 = 文件不可读 / 不像剧本（台词行 < 3）。
"""
import json
import re
import sys
from pathlib import Path

LINE_MAX_CHARS = 40
LINE_MAX_COMMA = 3
DESC_LINES_MAX = 5
QA_CHAIN_MAX = 3
SCENE_SHARE_MAX = 7.0
# r158(14-32): genre 3.1 短剧公式 / chinese-devices B3 / style-anti-ai 换算率
EPISODE_CHARS_BAND = (550, 900)   # 竖屏短剧单集字数带
EPISODE_SCENES_MAX = 3            # 短剧单集场数上限(1-3)
ZHIGUAI_CHARS_MAX = 1500          # 志怪单篇字数上限
SCENE_CHARS_AVG_MAX = 500         # 场均字数换算率提示线
EXPO_RATIO_MAX = 0.15

EMOTIONS = ('难过', '伤心', '愤怒', '生气', '悲伤', '悲哀', '害怕', '恐惧', '紧张',
            '激动', '绝望', '欣慰', '委屈', '痛苦', '开心', '高兴', '兴奋', '失落',
            '焦虑', '震惊', '羞愧', '孤独', '温暖', '心寒', '心酸')
TELL_PAT = re.compile(r'(?:他|她|它|我|你)[^。！？\n]{0,6}?(?:感到|觉得很|觉得十分|心里一|心头一|内心)')
TELL_EMO = re.compile('|'.join(EMOTIONS))

CLICHE_BIG = ('深刻', '美丽', '震撼', '令人窒息', '难以言喻', '无法形容', '意味深长',
              '不寒而栗')
CLICHE_VAGUE = ('几缕', '一丝', '些许', '微微', '隐隐', '淡淡地', '轻轻地')
CLICHE_TRANS = ('与此同时', '值得注意的是', '不仅如此', '总而言之', '综上所述')
CLICHE_LIKE = ('仿佛',)
WEAK_VERBS = ('开始', '然后', '只是', '非常', '真的', '地看着', '站着', '坐着')

ADDRESS = ('哥', '姐', '爹', '娘', '爸', '妈', '师父', '师傅', '老板', '大人',
           '老爷', '少爷', '公子', '姑娘', '先生', '队长', '将军', '陛下')
EXPO_MARK = ('你是', '因为', '所以', '记住', '所谓', '意思是', '也就是说', '当年',
             '其实', '你知道', '我告诉你')

SCENE_HEAD_PATTERNS = (
    re.compile(r'^\s*\*\*场景\s*(\d+)[^\n]*?\*\*\s*$'),
    re.compile(r'^\s*##\s*(\d+)\s'),
    re.compile(r'^\s*场景\s*(\d+)'),
)
TIME_RANGE = re.compile(r'[（(]\s*(\d{1,3}):(\d{2})\s*[-–—~]\s*(\d{1,3}):(\d{2})')
DIALOG_INLINE = re.compile(r'^\s*([\u4e00-\u9fa5A-Za-z·]{1,10})\s*(?:[（(][^）)]{0,20}[）)])?\s*[：:]\s*(.*)$')
DIALOG_NAME = re.compile(r'^\s*([\u4e00-\u9fa5A-Za-z·]{1,10})\s*$')
QUOTE_DIALOG = re.compile(r'^\s*>\s*\*\*([^*]{1,12})\*\*\s*(?:[（(][^）)]{0,20}[）)])?\s*$')
QUOTE_TEXT = re.compile(r'^\s*>\s*(.+)$')
PAREN_ONLY = re.compile(r'^\s*[（(][^）)]{0,24}[）)]\s*$')


def normalize(line):
    return line.replace('\u3000', ' ').rstrip('\r\n')


def count_cn(s):
    return len(re.findall(r'[\u4e00-\u9fa5]', s))


class Scene:
    def __init__(self, idx, header, line_no):
        self.idx = idx
        self.header = header
        self.line_no = line_no
        self.dialogs = []
        self.actions = []
        self.start = None
        self.end = None


def parse(text):
    lines = [normalize(l) for l in text.split('\n')]
    scenes = []
    cur = None
    i = 0
    n = len(lines)
    while i < n:
        raw = lines[i]
        head = None
        for pat in SCENE_HEAD_PATTERNS:
            m = pat.match(raw)
            if m:
                head = m
                break
        if head:
            cur = Scene(int(head.group(1)), raw.strip(), i + 1)
            tr = TIME_RANGE.search(raw)
            if tr:
                cur.start = int(tr.group(1)) * 60 + int(tr.group(2))
                cur.end = int(tr.group(3)) * 60 + int(tr.group(4))
            scenes.append(cur)
            i += 1
            continue
        if cur is None:
            i += 1
            continue

        mq = QUOTE_DIALOG.match(raw)
        if mq:
            name = mq.group(1).strip()
            j = i + 1
            while j < n:
                mt = QUOTE_TEXT.match(lines[j])
                if not mt:
                    break
                body = mt.group(1).strip()
                if body.startswith('**'):
                    break
                cur.dialogs.append((j + 1, name, body))
                j += 1
            i = j
            continue

        mn = DIALOG_NAME.match(raw)
        if mn and raw.strip() and not raw.strip().startswith(('【', '#', '>', '|', '*', '-', '（', '(')):
            j = i + 1
            body_lines = []
            while j < n and (not lines[j].strip() or PAREN_ONLY.match(lines[j])):
                j += 1
            while j < n and lines[j].startswith('    ') and lines[j].strip():
                body_lines.append((j + 1, lines[j].strip()))
                j += 1
            if body_lines:
                for ln, body in body_lines:
                    cur.dialogs.append((ln, mn.group(1), body))
                i = j
                continue

        mi = DIALOG_INLINE.match(raw)
        if mi and raw.strip() and not raw.strip().startswith(('【', '#', '>', '|', '*')):
            name, body = mi.group(1), mi.group(2).strip()
            if body and not TIME_RANGE.search(raw):
                cur.dialogs.append((i + 1, name, body))
                i += 1
                continue

        if raw.strip() and not raw.strip().startswith(('【', '#', '>', '|', '*', '-', '═', '─')):
            cur.actions.append((i + 1, raw.strip()))
        i += 1
    return scenes


def sentences(text):
    return [s for s in re.split(r'[。！？!?…]+', text) if s.strip()]
ADDR_RE = re.compile('^(' + '|'.join(sorted(ADDRESS, key=len, reverse=True)) + r')[，,]')



def check(scenes, scene_share=SCENE_SHARE_MAX):
    out = []

    def add(code, level, ln, msg, scene=None):
        out.append({'code': code, 'level': level, 'line': ln, 'scene': scene, 'msg': msg})

    total_dialog = sum(len(s.dialogs) for s in scenes)
    expo_dialog = 0

    for sc in scenes:
        events = []
        for ln, name, body in sc.dialogs:
            events.append((ln, 'd', name, body))
        for ln, txt in sc.actions:
            events.append((ln, 'a', '', txt))
        events.sort(key=lambda e: e[0])

        q_count = 0
        desc_run = 0
        for ln, kind, name, body in events:
            if kind == 'a':
                q_count = 0
                desc_run += 1
                if desc_run == DESC_LINES_MAX + 1:
                    add('SL-06', 'I', ln, '单场连续描写已 %d 行，超过 5 行须切动作或换景' % desc_run, sc.idx)
                txt = body
                if TELL_PAT.search(txt) and TELL_EMO.search(txt):
                    add('SL-02', 'W', ln, 'telling：直接说情绪（%s），换成可见动作与生理反应'
                        % TELL_EMO.search(txt).group(0), sc.idx)
                hits = [w for w in CLICHE_BIG if w in txt] + [w for w in CLICHE_VAGUE if w in txt] \
                    + [w for w in CLICHE_TRANS if w in txt] + [w for w in CLICHE_LIKE if w in txt]
                if hits:
                    add('SL-03', 'W', ln, 'AI 味套话：%s（万能形容词/模糊量词/过渡词/仿佛，搜到即审）'
                        % '、'.join(dict.fromkeys(hits)), sc.idx)
                weak = [w for w in WEAK_VERBS if w in txt]
                if weak:
                    add('SL-08', 'I', ln, '弱词/系动词：%s（多数可删，删后读一遍再决定）'
                        % '、'.join(dict.fromkeys(weak)), sc.idx)
                continue

            desc_run = 0
            for sent in sentences(body):
                s = sent.strip()
                if count_cn(s) > LINE_MAX_CHARS or s.count('，') + s.count(',') >= LINE_MAX_COMMA:
                    add('SL-01', 'E', ln, '台词单句 %d 字 / 逗号 %d 个，超过 40 字或逗号 3 个须拆：%s'
                        % (count_cn(s), s.count('，') + s.count(','), s[:24]), sc.idx)
            m_addr = ADDR_RE.match(body.strip())
            if m_addr:
                add('SL-04', 'W', ln, '台词开口叫称谓「%s」——现实中人开口不先喊称呼，直接进内容'
                    % m_addr.group(1), sc.idx)
            if re.search(r'[？?]|(?:吗|呢|么)[\s。！？]*$', body.strip()):
                q_count += 1
                if q_count == QA_CHAIN_MAX + 1:
                    add('SL-05', 'W', ln, '同一段对话已连续第 %d 个问句，问答链超过 3 轮须用动作打断、答案改由动作给出'
                        % q_count, sc.idx)
            if any(mark in body for mark in EXPO_MARK):
                expo_dialog += 1

        if sc.start is not None and sc.end is not None and sc.end <= sc.start:
            add('SL-07', 'E', sc.line_no, '场 %d 时间码结束不晚于开始（%s）' % (sc.idx, sc.header[:30]), sc.idx)

    if total_dialog >= 10 and expo_dialog / float(total_dialog) > EXPO_RATIO_MAX:
        out.append({'code': 'SL-09', 'level': 'I', 'line': 0, 'scene': None,
                    'msg': '说明性台词 %d/%d = %.0f%%，高于 15%%（style-anti-ai 四、阐述 <=15%%）'
                           % (expo_dialog, total_dialog, 100.0 * expo_dialog / total_dialog)})

    total_chars = sum(count_cn(t) for sc in scenes for _, _, t in sc.dialogs)
    if scene_share > 0 and len(scenes) >= 8 and total_chars >= 1500:
        for sc in scenes:
            share = 100.0 * sum(count_cn(t) for _, _, t in sc.dialogs) / total_chars
            if share > scene_share:
                add('SL-10', 'I', sc.line_no, '场 %d 台词占全篇 %.1f%%，超过 %.0f%% 提示线（style-anti-ai 四、单场峰值 7-13%%）'
                    % (sc.idx, share, scene_share), sc.idx)

    # --- r158(14-32): SL-11/12/13/14 -----------------------------
    head_text = ' '.join(sc.header for sc in scenes[:2])
    short_form = ('竖屏短剧' in head_text) or ('微短剧' in head_text)
    full_chars = sum(count_cn(txt) for sc in scenes for _, txt in sc.actions)
    full_chars += sum(count_cn(t) for sc in scenes for _, _, t in sc.dialogs)
    if short_form:
        if full_chars < EPISODE_CHARS_BAND[0] or full_chars > EPISODE_CHARS_BAND[1]:
            add('SL-11', 'W', 0, '短剧单集 %d 字，超出 550-900 字带（genre 三.1 一分钟集公式）' % full_chars)
        if not (1 <= len(scenes) <= EPISODE_SCENES_MAX):
            add('SL-12', 'W', 0, '短剧单集 %d 场，超出 1-3 场公式（genre 三.1）' % len(scenes))
    if ('志怪' in head_text) and (full_chars > ZHIGUAI_CHARS_MAX):
        add('SL-13', 'W', 0, '志怪单篇 %d 字，超过 1500 字上限（chinese-devices B3#7：一异事一报应）' % full_chars)
    if len(scenes) >= 2:
        avg_chars = full_chars / float(len(scenes))
        if avg_chars > SCENE_CHARS_AVG_MAX:
            add('SL-14', 'I', 0, '场均 %d 字，超过 500 字/场换算率提示线（style-anti-ai 三）' % int(avg_chars))
    return out


def report(path, findings):
    order = {'E': 0, 'W': 1, 'I': 2}
    findings = sorted(findings, key=lambda f: (order.get(f['level'], 3), f['line']))
    print(path)
    if not findings:
        print('  OK 无命中')
        return 0
    for f in findings:
        loc = ('L%d' % f['line']) if f['line'] else '全篇'
        sc = ('场 %d ' % f['scene']) if f['scene'] is not None else ''
        print('  %s %s %s%s' % (f['level'], f['code'], sc, loc))
        print('      %s' % f['msg'])
    cnt = {}
    for f in findings:
        cnt[f['code']] = cnt.get(f['code'], 0) + 1
    print('  合计 %d 条：%s' % (len(findings), '／'.join('%s×%d' % (k, v) for k, v in sorted(cnt.items()))))
    return sum(1 for f in findings if f['level'] == 'E')


GOOD = """# 样例

**场景 1  夜.外  谷口（0:00-0:10）**

  火雨泼天。十二座熔炉依次炸裂。

                    听雪
              折断我的同一秒，他们杀了我全家。

**场景 2  夜.内  柴房（0:10-0:40）**

  柴堆深处，少年跪着擦地。手腕锁链拖地。

                    弟子
              听雪？崩了刃的废物，配劈柴。
"""

BAD = """# 样例

**场景 1  夜.外  谷口（0:00-0:10）**

  他感到非常愤怒，与此同时，一丝隐隐的不安在心里一沉。

  她站着，看着远处。

                    听雪
              哥，我觉得这里的一切都非常美丽而且令人窒息，因为当年我们一起在这里长大所以我知道每一块石头的位置。

                    弟子
              是吗？

                    听雪
              是的。

                    弟子
              真的？

                    听雪
              真的。

                    弟子
              确定？

                    听雪
              确定。

                    弟子
              当真？

                    听雪
              当真。
"""


def selftest():
    ok = True
    g = check(parse(GOOD))
    if g:
        ok = False
        print('SELFTEST FAIL 好样例有命中：%s' % g)
    b = check(parse(BAD))
    codes = {f['code'] for f in b}
    for want in ('SL-01', 'SL-02', 'SL-03', 'SL-04', 'SL-05'):
        if want not in codes:
            ok = False
            print('SELFTEST FAIL 坏样例漏 %s' % want)
    print('SELFTEST %s' % ('OK' if ok else 'FAILED'))
    for f in sorted(b, key=lambda f: f['line']):
        print('  %s %s L%s %s' % (f['level'], f['code'], f['line'], f['msg'][:50]))
    return 0 if ok else 1


def main(argv):
    args = list(argv[1:])
    if '--selftest' in args:
        return selftest()
    as_json = '--json' in args
    args = [a for a in args if a != '--json']
    scene_share = SCENE_SHARE_MAX
    if '--scene-share' in args:
        k = args.index('--scene-share')
        try:
            scene_share = float(args[k + 1])
        except (IndexError, ValueError):
            print('--scene-share 需要一个数字')
            return 2
        del args[k:k + 2]
    if not args:
        print(__doc__)
        return 2
    rc = 0
    payload = {}
    for p in args:
        path = Path(p)
        if not path.is_file():
            print('无法读取：%s' % p)
            return 2
        text = path.read_bytes().decode('utf-8', 'replace')
        scenes = parse(text)
        dialogs = sum(len(s.dialogs) for s in scenes)
        if dialogs < 3:
            print('%s 不像剧本（台词行 %d < 3）' % (p, dialogs))
            return 2
        findings = check(scenes, scene_share)
        if as_json:
            payload[p] = {'scenes': len(scenes), 'dialogs': dialogs, 'findings': findings}
        else:
            e = report(p, findings)
            rc = max(rc, 1 if e else 0)
    if as_json:
        print(json.dumps(payload, ensure_ascii=False, indent=1))
        rc = 1 if any(f['level'] == 'E' for v in payload.values() for f in v['findings']) else 0
    return rc


if __name__ == '__main__':
    sys.exit(main(sys.argv))
