#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""02c 本土化自检：语速换算净时长 + 中式元素残留扫描。

用法：
    python 02c_check.py 剧本.docx --lang pt-BR
    python 02c_check.py 剧本.docx --lang ja --seconds 90
    python 02c_check.py 剧本.docx --lang zh --per-episode

判定口径（见 02c-localization.md 第 1.3 节）：
    T = W / v + n * 0.22
    T / 段长 > 0.90 → P0 超时；< 0.55 → 偏干
"""
import re
import argparse

SPEED = {          # 每秒语流单位（戏剧语速中位值）
    'zh': 4.2, 'zh-fast': 5.2,
    'en': 2.7,
    'pt-BR': 2.9, 'pt-PT': 2.8,
    'es': 3.2, 'es-MX': 3.2, 'es-AR': 3.1,
    'ja': 6.9,     # 按 mora（拍）
    'ko': 3.0, 'th': 2.6,
}
UNIT = {'zh': '字', 'zh-fast': '字', 'ja': '拍'}

CJK = re.compile(r'[\u4e00-\u9fff]')
MORA = re.compile(r'[ぁ-んァ-ヶー]')

# 中式元素残留：命中只作人工复核提示，不自动判错
CN_LEAK = {
    '餐具食物': ['筷子', '碗筷', '米饭', '炒菜', '火锅', '馒头', '保温杯', '喝热水'],
    '社交动作': ['劝酒', '敬酒', '红包', '拜年', '磕头', '给面子'],
    '通讯支付': ['微信', '支付宝', '扫码支付', '朋友圈'],
    '制度名词': ['户口', '学区房', '高考', '居委会'],
}
# 货币写法混用检测
MONEY_PATTERNS = {
    'pt-BR 写法 (1.240,00)': re.compile(r'R\$\s?\d{1,3}(?:\.\d{3})*,\d{2}'),
    '原生数字 (1.240 / 3.480)': re.compile(r'\b\d{1,3}(?:\.\d{3})+\b'),
    '英式写法 (1,240.00)': re.compile(r'\b\d{1,3}(?:,\d{3})+\.\d{2}\b'),
}


def count_units(text, lang):
    """按语种计数：日语数 mora，汉语数字，其他数词。"""
    if lang.startswith('ja'):
        return len(MORA.findall(text)) or len(CJK.findall(text))
    if lang.startswith('zh'):
        return len(CJK.findall(text))
    clean = re.sub(r'[（(][^）)]*[）)]', ' ', text)
    clean = re.sub(r'[\u4e00-\u9fff]+', ' ', clean)
    return len(re.findall(r"[A-Za-zÀ-ÿ'’]+", clean))


def collect(path):
    """按集收集台词行。信息块与动作段不计入台词量。"""
    import docx
    d = docx.Document(path)
    cur, lines = None, {}
    for p in d.paragraphs:
        t = p.text.strip()
        m = re.match(r'^第\s*(\d+)\s*集', t)
        if m:
            cur = int(m.group(1))
            lines[cur] = []
            continue
        if cur is None or not t:
            continue
        if t.startswith('【') or t.startswith('△') or t.startswith('第 '):
            continue
        if re.match(r'^\d+-\d+', t):
            continue
        lines[cur].append(t)
    return d, lines


def main():
    ap = argparse.ArgumentParser(description='02c 本土化自检')
    ap.add_argument('docx')
    ap.add_argument('--lang', default='pt-BR', choices=sorted(SPEED))
    ap.add_argument('--seconds', type=float, default=90.0,
                    help='单集时长（秒），默认 90')
    a = ap.parse_args()

    v = SPEED[a.lang]
    u = UNIT.get(a.lang, '词')
    d, lines = collect(a.docx)

    print(f'语种 {a.lang}｜基准 {v} {u}/秒｜单集 {a.seconds:.0f} 秒')
    print(f"{'集':>4} {'条数':>5} {'总量':>7} {'净时长':>8} {'占比':>7}  判定")
    print('-' * 46)
    bad = 0
    for e in sorted(lines):
        n = len(lines[e])
        w = sum(count_units(t, a.lang) for t in lines[e])
        if not w:
            print(f'{e:>4} {n:>5} {0:>7} {"-":>8} {"-":>7}  无台词')
            continue
        T = w / v + n * 0.22
        r = T / a.seconds
        if r > 0.90:
            flag = 'P0 超时'; bad += 1
        elif r < 0.55:
            flag = '偏干'
        else:
            flag = 'OK'
        print(f'{e:>4} {n:>5} {w:>7} {T:>7.1f}s {r*100:>6.0f}%  {flag}')

    print(f'\n容量参考：{a.seconds:.0f} 秒可承载约 '
          f'{int(a.seconds*0.72*v)}—{int(a.seconds*0.85*v)} {u}（按 72%—85% 台词占比）')

    text = '\n'.join(p.text for p in d.paragraphs)
    hits = [(cat, w) for cat, ws in CN_LEAK.items() for w in ws if w in text]
    print('中式元素残留：', hits if hits else '无')

    money = {k: len(p.findall(text)) for k, p in MONEY_PATTERNS.items()}
    money = {k: c for k, c in money.items() if c}
    print('货币写法分布：', money if money else '未检出金额')
    if len([k for k in money if '原生' not in k]) > 1:
        print('  ⚠ 同时存在两种以上货币写法，需统一')

    print(f'\n结论：{bad} 集超时' + ('' if bad == 0 else '，需删词或拆段'))


if __name__ == '__main__':
    main()
