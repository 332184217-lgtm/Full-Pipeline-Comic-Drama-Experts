"""Repair only the five changed lines in two existing mixed-EOL files."""
import hashlib
import json
from pathlib import Path

root = Path(__file__).resolve().parents[2]
specs = [
    ('docs/lint-rule-backlog.md', {135: '> r109：30°线', 136: '> r113：依据用户'}),
    ('skills/cinematic-storyboard-prompt/references/cinematic-checklist.md', {
        17: '| A7 |', 18: '', 19: '> **A7 最小记录格式**',
    }),
]
validated = []
for relative, expected in specs:
    path = root / relative
    before = path.read_bytes()
    lines = before.splitlines(keepends=True)
    for number, prefix in expected.items():
        content = lines[number - 1].rstrip(b'\r\n').decode('utf-8')
        if (prefix and not content.startswith(prefix)) or (not prefix and content):
            raise SystemExit(f'Refusing drifted target {relative}:{number}')
    after_lines = lines.copy()
    for number in expected:
        line = lines[number - 1]
        if line.endswith(b'\r\n'):
            after_lines[number - 1] = line[:-2] + b'\n'
    assert all(old == new for i, (old, new) in enumerate(zip(lines, after_lines), 1) if i not in expected)
    validated.append((path, relative, before, b''.join(after_lines), list(expected)))
results = []
for path, relative, before, after, numbers in validated:
    if before != after:
        path.write_bytes(after)
    results.append({'path': relative, 'scoped_lines': numbers, 'changed': before != after,
                    'before_sha256': hashlib.sha256(before).hexdigest(),
                    'after_sha256': hashlib.sha256(after).hexdigest()})
print(json.dumps(results, ensure_ascii=False, indent=2))
