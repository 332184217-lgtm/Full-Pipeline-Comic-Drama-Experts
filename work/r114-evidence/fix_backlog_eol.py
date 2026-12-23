from pathlib import Path
import hashlib
import json

path = Path(r'D:\指令库\docs\lint-rule-backlog.md')
out = Path(r'D:\指令库\work\r114-evidence\line-ending-repair.json')
assert path.resolve() == Path(r'D:\指令库\docs\lint-rule-backlog.md').resolve()
before = path.read_bytes()
lines = before.splitlines(keepends=True)
prefixes = tuple(f'> r{n}：'.encode('utf-8') for n in (109, 113, 114))
indexes = [i for i, line in enumerate(lines) if line.startswith(prefixes)]
assert len(indexes) == 3, f'Expected exactly 3 selected lines, got {len(indexes)}'
changed = []
fixed = list(lines)
for i in indexes:
    assert lines[i].endswith(b'\r\n'), f'Unexpected newline at line {i+1}'
    fixed[i] = lines[i][:-2] + b'\n'
    changed.append(i+1)
assert all(a == b for i, (a, b) in enumerate(zip(lines, fixed)) if i not in indexes)
after = b''.join(fixed)
path.write_bytes(after)
assert path.read_bytes() == after
out.write_text(json.dumps({'path': str(path), 'changedLines': changed, 'change': 'CRLF to LF only for selected three lines', 'beforeSha256': hashlib.sha256(before).hexdigest(), 'afterSha256': hashlib.sha256(after).hexdigest(), 'untouchedLinesPreserved': True}, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
print('REPAIRED_LINES=' + ','.join(map(str, changed)))
