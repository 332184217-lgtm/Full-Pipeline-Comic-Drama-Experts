import os
import sys

ROOT = sys.argv[1]
_ = None
OUT = sys.argv[2]

entries = []
for root, dirs, files in os.walk(ROOT):
    dirs.sort()
    rel = os.path.relpath(root, ROOT)
    depth = 0 if rel == '.' else rel.count(os.sep) + 1
    total = 0
    for f in files:
        try:
            total += os.path.getsize(os.path.join(root, f))
        except OSError:
            pass
    entries.append((rel, depth, len(files), total))

entries.sort(key=lambda e: (e[1], e[0]))

lines = []
for rel, depth, n, total in entries:
    name = '.' if rel == '.' else rel.replace(os.sep, '/')
    lines.append('%s  [%d files, %.1f MB]' % (name, n, total / 1048576.0))

with open(OUT, 'w', encoding='utf-8') as fh:
    fh.write('\n'.join(lines))

print('dirs: %d' % len(entries))