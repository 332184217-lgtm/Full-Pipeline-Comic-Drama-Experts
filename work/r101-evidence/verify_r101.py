"""Capture r101 acceptance commands and raw outputs; never change source criteria."""
from __future__ import annotations
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[2]
EVIDENCE = Path(__file__).resolve().parent

def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def main():
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    output = EVIDENCE / ('acceptance-' + stamp)
    output.mkdir()
    suite = ROOT / 'tests/fixtures/production_cases/suite.json'
    data = json.loads(suite.read_text(encoding='utf-8'))
    suite_hash = sha(suite)
    no_observations = {'suite_id': data['suite_id'], 'suite_sha256': suite_hash,
                       'revision': 'negative-control-no-observations',
                       'environment': {'provider': 'offline', 'model': 'fixture', 'mode': 'test',
                                       'settings': {'attempt_budget_per_case': 1, 'currency': 'CNY'}},
                       'cases': [{'id': case['id'], 'attempts': [], 'user_corrections': None}
                                 for case in data['cases']]}
    baseline_negative = output / 'no-observations-baseline.json'
    candidate_negative = output / 'no-observations-candidate.json'
    for path in (baseline_negative, candidate_negative):
        path.write_text(json.dumps(no_observations, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    baseline_arg = baseline_negative.relative_to(ROOT).as_posix()
    candidate_arg = candidate_negative.relative_to(ROOT).as_posix()
    sources = {}
    for case in data['cases']:
        for item in case['provenance']:
            path = Path(item['path'])
            key = str(path)
            current = sha(path) if path.is_file() else None
            sources[key] = {'frozen_sha256': item['sha256'], 'current_sha256': current,
                            'matches': current == item['sha256']}
    (output / 'source-provenance-before.json').write_text(json.dumps(sources, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    protected = [ROOT / 'corpus', ROOT / 'tests/golden']
    protected_files = {}
    for directory in protected:
        if directory.is_dir():
            for path in directory.rglob('*'):
                if path.is_file():
                    protected_files[str(path.relative_to(ROOT))] = sha(path)
    for pattern in ('tests/**/*golden*', 'tests/**/*expected*'):
        for path in ROOT.glob(pattern):
            if path.is_file():
                protected_files[str(path.relative_to(ROOT))] = sha(path)
    commands = [
        ('G6', ['tools/check_iteration_table.py'], [0]),
        ('G5', ['tools/check_g5.py'], [0]),
        ('V1', ['-m', 'unittest', 'discover', '-s', 'tests', '-q'], [0]),
        ('V2', ['skills/cinematic-storyboard-prompt/scripts/gen_rule_index.py', '--check'], [0]),
        ('V3', ['-m', 'unittest', 'discover', '-s', 'tests', '-p', 'test_lint_golden.py', '-q'], [0]),
        ('V4', ['skills/cinematic-storyboard-prompt/scripts/storyboard_lint.py', '--batch', '照雪行40集分镜', '--era', '古装'], [0, 1]),
        ('V5', ['skills/cinematic-storyboard-prompt/scripts/storyboard_lint.py', '照雪行40集分镜/生成稿/第31集_单元稿.md', '--era', '古装'], [0, 1]),
        ('V6', ['tools/check_drift.py'], [0]),
        ('V7', ['tools/check_structure.py'], [0]),
        ('G7', ['tools/clean_corpus.py', '--check'], [0]),
        ('G8', ['tools/check_scores.py'], [0]),
        ('ANCH', ['tools/check_anchors.py'], [0]),
        ('CASEBOOK', ['tools/production_benchmark.py', '--suite', 'tests/fixtures/production_cases/suite.json', '--json'], [0]),
        ('NO_OBSERVATIONS', ['tools/production_benchmark.py', '--suite', 'tests/fixtures/production_cases/suite.json', '--baseline', baseline_arg, '--candidate', candidate_arg, '--json'], [2]),
        ('PACK', ['专家团/manju-storyboard-studio/scripts/pack_check.py'], [0]),
    ]
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', PYTHONIOENCODING='utf-8')
    results = []
    for label, args, expected in commands:
        start = datetime.now(timezone.utc)
        proc = subprocess.run([sys.executable, *args], cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        stdout = output / (label + '.stdout.txt')
        stderr = output / (label + '.stderr.txt')
        stdout.write_bytes(proc.stdout)
        stderr.write_bytes(proc.stderr)
        result = {'id': label, 'command': [sys.executable, *args], 'cwd': str(ROOT),
                  'started_utc': start.isoformat(), 'finished_utc': datetime.now(timezone.utc).isoformat(),
                  'exit_code': proc.returncode, 'expected_exit_codes': expected,
                  'matches_expected_exit': proc.returncode in expected,
                  'stdout': str(stdout.relative_to(ROOT)), 'stdout_sha256': sha(stdout),
                  'stderr': str(stderr.relative_to(ROOT)), 'stderr_sha256': sha(stderr)}
        if label == 'NO_OBSERVATIONS':
            reply = json.loads(proc.stdout.decode('utf-8'))
            result['reported_status'] = reply.get('status')
            result['reasons'] = reply.get('reasons', [])
            result['matches_negative_control'] = (proc.returncode == 2 and reply.get('status') == 'NOT_PROVEN'
                and any(str(reason).startswith('NO-OBSERVATIONS ') for reason in reply.get('reasons', [])))
        results.append(result)
        print(f'{label}: exit {proc.returncode}; logs {output.name}/{label}.*.txt', flush=True)
        (output / 'commands.json').write_text(json.dumps(results, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    changes = {str(path): {'before': item['current_sha256'], 'after': sha(Path(path)) if Path(path).is_file() else None}
               for path, item in sources.items() if (sha(Path(path)) if Path(path).is_file() else None) != item['current_sha256']}
    protected_changes = {path: {'before': value, 'after': sha(ROOT / path) if (ROOT / path).is_file() else None}
                         for path, value in protected_files.items() if (sha(ROOT / path) if (ROOT / path).is_file() else None) != value}
    summary = {'created_utc': stamp, 'python': sys.version, 'root': str(ROOT),
               'suite_sha256': sha(suite), 'source_count': len(sources),
               'source_hash_mismatches': [path for path, item in sources.items() if not item['matches']],
               'source_changes_during_commands': changes,
               'protected_file_count': len(protected_files), 'protected_changes': protected_changes,
               'unexpected_exits': [r['id'] for r in results if not r['matches_expected_exit']],
               'notes': ['V4/V5 exit 1 means existing draft defects found, not draft acceptance.',
                         'NO_OBSERVATIONS must return NOT_PROVEN and exit 2.',
                         'Source hashes cover cited original documents; this is not a complete before/after production-disk audit.',
                         'No tool result evaluates actual new footage quality.']}
    (output / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(summary, ensure_ascii=False, indent=2), flush=True)
    return int(bool(summary['unexpected_exits'] or changes or protected_changes or summary['source_hash_mismatches']))

if __name__ == '__main__':
    raise SystemExit(main())
