import os
import sys
from collections import defaultdict

ROOT = sys.argv[1]
OUT = sys.argv[2]

rows = []
for root, dirs, files in os.walk(ROOT):
    dirs.sort()
    for f in sorted(files):
        p = os.path.join(root, f)
        try:
            sz = os.path.getsize(p)
        except OSError:
            sz = -1
        rows.append((os.path.relpath(p, ROOT), sz))

with open(OUT, 'w', encoding='utf-8') as fh:
    for rel, sz in rows:
        fh.write('%10.1f KB\t%s\n' % (sz / 1024.0, rel))

print('files: %d' % len(rows))