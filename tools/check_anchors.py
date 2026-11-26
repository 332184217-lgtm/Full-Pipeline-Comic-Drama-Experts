# -*- coding: utf-8 -*-
"""锚点集守线：确认盲评锚点未被改动，及其源文件自冻结以来是否变过。

锚点集 = 15 域各 1 段（另 4 段重抽）判据片段，用于域基线的可复算重评。
锚点是**冻结件**：字节一变，历史评分与域分就不可比，故本脚本只报不改。

用法：
  python tools/check_anchors.py            # 校验（默认）
  python tools/check_anchors.py --root .   # 指定仓库根
退出码：0 干净（源漂移只作警告）；1 有锚点被改/缺失（`--strict` 时源漂移也算）；2 清单不可读。

**源漂移的语义**：锚点是字节冻结件，源文件变了不影响历史分数可比性，只说明「该域判据改过、该重评」。
故默认只打印 `SOURCE-DRIFT` 警告并 exit 0；要把它当阻断（如发布前全量核）加 `--strict`。
"""
import argparse, hashlib, json, os, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _console import force_utf8_stdout  # noqa: E402

force_utf8_stdout()

MANIFEST = os.path.join('tests', 'fixtures', 'scoring_anchors', 'manifest.json')


def sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(65536), b''):
            h.update(chunk)
    return h.hexdigest()


def dir_sha(path):
    """目录指纹：对其下所有 .md 的 (相对路径, sha256) 升序再取 sha256。"""
    rows = []
    for dp, dn, fn in os.walk(path):
        dn[:] = [d for d in dn if d != '__pycache__']
        for f in fn:
            if f.endswith('.md'):
                fp = os.path.join(dp, f)
                rows.append((os.path.relpath(fp, path).replace('\\', '/'), sha(fp)))
    h = hashlib.sha256()
    for rel, s in sorted(rows):
        h.update(('%s\t%s\n' % (rel, s)).encode('utf-8'))
    return h.hexdigest(), len(rows)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--root', default='.')
    ap.add_argument('--strict', action='store_true',
                    help='源文件漂移也算失败（发布前全量核时用）')
    args = ap.parse_args(argv)
    root = os.path.abspath(args.root)
    mf = os.path.join(root, MANIFEST)
    if not os.path.isfile(mf):
        print('ANCHOR-MANIFEST-MISSING %s' % MANIFEST)
        return 2
    try:
        man = json.load(open(mf, encoding='utf-8'))
        anchors = man['anchors']
    except Exception as e:
        print('ANCHOR-MANIFEST-BROKEN %s: %s' % (MANIFEST, e))
        return 2
    base = os.path.dirname(mf)
    problems = []
    for a in anchors:
        tag = a['tag']
        fp = os.path.join(base, a['file'])
        if not os.path.isfile(fp):
            problems.append('ANCHOR-MISSING %s（%s）' % (tag, a['file']))
        else:
            got = sha(fp)
            if got != a['sha256']:
                problems.append('ANCHOR-TAMPERED %s sha256 %s != 冻结值 %s' % (tag, got[:12], a['sha256'][:12]))
        src = os.path.join(root, a['source'])
        if a.get('source_kind') == 'dir':
            if not os.path.isdir(src):
                problems.append('SOURCE-MISSING %s（%s）' % (tag, a['source']))
            else:
                got, n = dir_sha(src)
                if got != a['source_sha256']:
                    problems.append('SOURCE-DRIFT %s（%s：%d 个 md 指纹已变，须显式重评或重冻结）' % (tag, a['source'], n))
        else:
            if not os.path.isfile(src):
                problems.append('SOURCE-MISSING %s（%s）' % (tag, a['source']))
            elif sha(src) != a['source_sha256']:
                problems.append('SOURCE-DRIFT %s（%s 已改，须显式重评或重冻结）' % (tag, a['source']))
    hard = [p for p in problems if not p.startswith('SOURCE-DRIFT')]
    soft = [p for p in problems if p.startswith('SOURCE-DRIFT')]
    for p in hard:
        print('✘ ' + p)
    for p in soft:
        print(('✘ ' if args.strict else '△ ') + p)
    if hard or (soft and args.strict):
        print('锚点集校验失败：%d 项（%d 硬 / %d 源漂移）' % (len(hard) + (len(soft) if args.strict else 0), len(hard), len(soft)))
        return 1
    if soft:
        print('✔ 锚点集 %d 段：字节与冻结值一致；%d 项源漂移仅提示（该域判据改过，择期重评）' % (len(anchors), len(soft)))
        return 0
    print('✔ 锚点集 %d 段：字节与冻结值一致，源文件无漂移' % len(anchors))
    return 0


if __name__ == '__main__':
    sys.exit(main())
