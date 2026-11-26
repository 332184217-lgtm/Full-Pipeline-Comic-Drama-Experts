#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""story_lint_recall.py —— story_lint 的注入法召回自检（2026-11-26 r94）

拿一份真实剧本做底稿，逐类注入已知缺陷后跑 story_lint 的 check()，统计检出率。
注意：这是「注入样本召回」，不等于真实语料召回；未注入的形态仍可能漏。

用法：
    python skills/story-craft/scripts/story_lint_recall.py <底稿.md>
    python skills/story-craft/scripts/story_lint_recall.py --selftest

退出码：0 = 注入项全部检出；1 = 有漏检；2 = 底稿不可读。
"""
import importlib.util
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('story_lint', HERE / 'story_lint.py')
SL = importlib.util.module_from_spec(spec)
spec.loader.exec_module(SL)


def codes_of(text):
    return {f['code'] for f in SL.check(SL.parse(text))}


def inject(text):
    """返回 [(代码, 说明, 注入后文本)]。每种注入只改一处，方便定位。"""
    out = []
    # 取第一个场标题行做锚
    lines = text.split('\n')
    head_i = None
    for i, l in enumerate(lines):
        if SL.SCENE_HEAD_PATTERNS[0].match(l) or SL.SCENE_HEAD_PATTERNS[1].match(l):
            head_i = i
            break
    if head_i is None:
        return out

    def after_head(block):
        return '\n'.join(lines[:head_i + 1] + block.split('\n') + lines[head_i + 1:])

    out.append(('SL-02', 'telling 直说情绪', after_head('  他感到非常愤怒。')))
    out.append(('SL-03', '万能形容词＋模糊量词＋过渡词', after_head('  与此同时，一丝隐隐的不安，深刻而令人窒息。')))
    out.append(('SL-06', '连续描写 6 行', after_head('\n'.join('  雨落下来，第 %d 滴。' % i for i in range(1, 8)))))
    # 台词类：追加一段带缩进名字的台词块
    dialog_block = ('\n' + ' ' * 20 + '测试人\n' + ' ' * 14 + '哥，' + '这一句故意写得非常长' * 4 + '。\n')
    out.append(('SL-01', '台词单句 >40 字', after_head(dialog_block)))
    out.append(('SL-04', '台词开口叫称谓', after_head('\n' + ' ' * 20 + '测试人\n' + ' ' * 14 + '哥，你先走。\n')))
    qa = '\n'
    for k in range(4):
        qa += ' ' * 20 + '测试人\n' + ' ' * 14 + ('是吗？' if k == 0 else '真的？') + '\n\n'
    out.append(('SL-05', '同一段对话 4 个问句', after_head(qa)))
    expo = '\n'
    for k in range(12):
        expo += ' ' * 20 + '测试人\n' + ' ' * 14 + '因为当年你是这样说的，所以我才记住了。\n\n'
    out.append(('SL-09', '说明性台词占比超 15%', after_head(expo)))
    # SL-07：把首个场标题的时间码改成倒的（只在带时间码的版面成立）
    tr = SL.TIME_RANGE.search(lines[head_i])
    if tr:
        new_head = SL.TIME_RANGE.sub('（%s:%s-%s:%s）' % (tr.group(3), tr.group(4), tr.group(1), tr.group(2)), lines[head_i], count=1)
        l2 = list(lines)
        l2[head_i] = new_head
        out.append(('SL-07', '场时间码倒置', '\n'.join(l2)))
    return out


def run(path):
    text = Path(path).read_bytes().decode('utf-8', 'replace')
    base = codes_of(text)
    print('底稿 %s：基线命中 %s' % (path, '、'.join(sorted(base)) or '无'))
    hit = 0
    total = 0
    for code, desc, mutated in inject(text):
        total += 1
        got = code in codes_of(mutated)
        hit += 1 if got else 0
        print('  %s %s  %s' % ('OK ' if got else 'MISS', code, desc))
    print('TOTAL %d/%d' % (hit, total))
    return 0 if hit == total else 1


def selftest():
    sample = Path(__file__).resolve().parent.parent / 'tests' / 'fixtures' / 'story_lint_sample.md'
    if sample.is_file():
        return run(str(sample))
    print('SELFTEST 需要 tests/fixtures/story_lint_sample.md')
    return 2


def main(argv):
    args = list(argv[1:])
    if '--selftest' in args:
        return selftest()
    if not args:
        print(__doc__)
        return 2
    return run(args[0])


if __name__ == '__main__':
    sys.exit(main(sys.argv))
