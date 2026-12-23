import { spawnSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { mkdirSync, readFileSync, readdirSync, writeFileSync } from 'node:fs';
import { dirname, join, relative, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const evidence = join(root, 'evidence');
mkdirSync(evidence, { recursive: true });
const testFile = join(root, 'tests', 'worker-registry-compat.test.mjs');
const testSha256 = createHash('sha256').update(readFileSync(testFile)).digest('hex');
const upstreamIndex = process.argv.indexOf('--upstream');
const upstream = upstreamIndex < 0 ? undefined : resolve(process.argv[upstreamIndex + 1]);
const env = { ...process.env, HOME: join(evidence, 'test-home'), USERPROFILE: join(evidence, 'test-home') };
const reports = [];
function regression(label, target, expectedExit) {
  const args = ['--test', testFile];
  const startedAtUtc = new Date().toISOString();
  const result = spawnSync(process.execPath, args, { cwd: root, env: { ...env, ADAPTER_ROOT: target }, encoding: 'utf8' });
  const text = `${result.stdout || ''}${result.stderr || ''}${result.error ? result.error.stack + '\n' : ''}`;
  writeFileSync(join(evidence, `${label}.txt`), text);
  const report = { command: [process.execPath, ...args], adapterRoot: target, testSha256,
    startedAtUtc, finishedAtUtc: new Date().toISOString(), exitCode: result.status, signal: result.signal,
    expectedExit, matchedExpected: result.status === expectedExit };
  writeFileSync(join(evidence, `${label}.json`), JSON.stringify(report, null, 2) + '\n');
  reports.push(report);
  console.log(`${label}: exit=${result.status}, expected=${expectedExit}`);
  console.log(text.split(/\r?\n/).filter(line => /(?:tests |pass |fail |duration_ms)/.test(line)).join('\n'));
}
if (upstream) regression('regression-upstream', upstream, 1);
regression('regression-final', join(root, 'adapter'), 0);
function jsFiles(dir) {
  return readdirSync(dir, { withFileTypes: true }).flatMap(entry => {
    const path = join(dir, entry.name);
    if (entry.isDirectory()) return ['node_modules', '.git'].includes(entry.name) ? [] : jsFiles(path);
    return /\.(mjs|cjs|js)$/.test(entry.name) ? [path] : [];
  });
}
const syntax = [];
for (const file of [...jsFiles(join(root, 'adapter')), ...jsFiles(join(root, 'tests')), ...jsFiles(join(root, 'scripts'))].sort()) {
  const result = spawnSync(process.execPath, ['--check', file], { cwd: root, env, encoding: 'utf8' });
  syntax.push({ path: relative(root, file).replaceAll('\\', '/'), exitCode: result.status,
    ...(result.stdout || result.stderr || result.error ? { output: `${result.stdout || ''}${result.stderr || ''}${result.error || ''}` } : {}) });
}
const syntaxReport = { command: 'node --check <each JavaScript file>', checked: syntax.length,
  exitCode: syntax.every(item => item.exitCode === 0) ? 0 : 1, files: syntax };
writeFileSync(join(evidence, 'syntax-check.json'), JSON.stringify(syntaxReport, null, 2) + '\n');
writeFileSync(join(evidence, 'syntax-check.txt'), syntax.map(item => `${item.exitCode} ${item.path}${item.output ? '\n' + item.output : ''}`).join('\n') + '\n');
const summary = { runtime: { executable: process.execPath, node: process.version, electron: process.versions.electron || null },
  testSha256, regressions: reports, syntax: { checked: syntax.length, exitCode: syntaxReport.exitCode },
  exitCode: reports.every(item => item.matchedExpected) && syntaxReport.exitCode === 0 ? 0 : 1 };
writeFileSync(join(evidence, 'verification.json'), JSON.stringify(summary, null, 2) + '\n');
console.log(`syntax: ${syntax.length} files, exit=${syntaxReport.exitCode}`);
process.exitCode = summary.exitCode;
