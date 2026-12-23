import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync, readdirSync, writeFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
const root = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const evidence = join(root, 'evidence');
const parse = path => JSON.parse(readFileSync(path, 'utf8').replace(/^\uFEFF/, ''));
const sha = buffer => createHash('sha256').update(buffer).digest('hex');
const expectedChanges = ['lib/server.mjs', 'package.json', 'src/hub/index.mjs', 'src/install/install.mjs', 'src/server.mjs'];
const source = parse(join(evidence, 'source-manifest.json'));
function inventory(dir, prefix = '') {
  return readdirSync(dir, { withFileTypes: true }).sort((a, b) => a.name.localeCompare(b.name)).flatMap(entry => {
    const relative = prefix + entry.name;
    assert.ok(!['node_modules', '.git'].includes(entry.name), `excluded directory found: ${relative}`);
    assert.ok(!entry.isSymbolicLink(), `unexpected symbolic link: ${relative}`);
    if (entry.isDirectory()) return inventory(join(dir, entry.name), relative + '/');
    const buffer = readFileSync(join(dir, entry.name));
    return [{ path: relative, bytes: buffer.length, sha256: sha(buffer) }];
  });
}
const packaged = inventory(join(root, 'adapter')).sort((a, b) => a.path.localeCompare(b.path));
assert.deepEqual(packaged.map(f => f.path).sort(), source.files.map(f => f.path).sort(), 'copy must retain the entire original package');
const originals = new Map(source.files.map(file => [file.path, file]));
const changed = packaged.filter(file => file.sha256 !== originals.get(file.path).sha256).map(file => ({ path: file.path,
  beforeSha256: originals.get(file.path).sha256, afterSha256: file.sha256 }));
assert.deepEqual(changed.map(f => f.path).sort(), expectedChanges);
for (const file of source.files) assert.equal(sha(readFileSync(join(source.source, file.path))), file.sha256, `installed source changed: ${file.path}`);
for (const file of changed) assert.equal(sha(readFileSync(join(evidence, 'upstream', file.path))), file.beforeSha256, `bad pristine snapshot: ${file.path}`);
const manifest = parse(join(root, 'adapter', 'package.json'));
assert.equal(manifest.name, '@zoraxylia/dsh-codex-adapter');
assert.equal(manifest.version, '0.2.11-local.r111.1');
assert.equal(manifest.scripts.prepack, undefined);
assert.equal(manifest.scripts.prepublishOnly, undefined);
for (const file of ['LICENSE', 'NOTICE', 'lib/client.js', 'cordis.patch.yml', 'worker.cordis.yml']) {
  assert.equal(packaged.find(item => item.path === file)?.sha256, originals.get(file)?.sha256, `retained resource changed: ${file}`);
}
// Produce ordinary unified hunks from a bounded LCS after stripping the common
// prefix/suffix. The replay utility additionally checks byte hashes before any write.
function unified(path, oldText, newText) {
  const lines = text => text.replaceAll('\r\n', '\n').replace(/\n$/, '').split('\n');
  const a = lines(oldText), b = lines(newText);
  let prefix = 0, suffix = 0;
  while (prefix < a.length && prefix < b.length && a[prefix] === b[prefix]) prefix++;
  while (suffix < a.length - prefix && suffix < b.length - prefix && a[a.length - 1 - suffix] === b[b.length - 1 - suffix]) suffix++;
  const x = a.slice(prefix, a.length - suffix), y = b.slice(prefix, b.length - suffix);
  const matrix = Array.from({ length: x.length + 1 }, () => new Uint16Array(y.length + 1));
  for (let i = x.length - 1; i >= 0; i--) for (let j = y.length - 1; j >= 0; j--)
    matrix[i][j] = x[i] === y[j] ? matrix[i + 1][j + 1] + 1 : Math.max(matrix[i + 1][j], matrix[i][j + 1]);
  const ops = a.slice(0, prefix).map(text => ({ kind: ' ', text }));
  let i = 0, j = 0;
  while (i < x.length || j < y.length) {
    if (i < x.length && j < y.length && x[i] === y[j]) { ops.push({ kind: ' ', text: x[i++] }); j++; }
    else if (j < y.length && (i === x.length || matrix[i][j + 1] > matrix[i + 1][j])) ops.push({ kind: '+', text: y[j++] });
    else ops.push({ kind: '-', text: x[i++] });
  }
  ops.push(...a.slice(a.length - suffix).map(text => ({ kind: ' ', text })));
  const groups = [];
  for (let index = 0; index < ops.length; index++) {
    if (ops[index].kind === ' ') continue;
    const start = Math.max(0, index - 3), end = Math.min(ops.length, index + 4);
    const last = groups.at(-1);
    if (last && start <= last.end) last.end = Math.max(last.end, end);
    else groups.push({ start, end });
  }
  const oldPositions = [1], newPositions = [1];
  for (const op of ops) { oldPositions.push(oldPositions.at(-1) + Number(op.kind !== '+')); newPositions.push(newPositions.at(-1) + Number(op.kind !== '-')); }
  let output = `--- a/${path}\n+++ b/${path}\n`;
  for (const group of groups) {
    const oldCount = oldPositions[group.end] - oldPositions[group.start];
    const newCount = newPositions[group.end] - newPositions[group.start];
    output += `@@ -${oldPositions[group.start]},${oldCount} +${newPositions[group.start]},${newCount} @@\n`;
    output += ops.slice(group.start, group.end).map(op => op.kind + op.text + '\n').join('');
  }
  return output;
}
const diff = changed.map(file => unified(file.path,
  readFileSync(join(evidence, 'upstream', file.path), 'utf8'), readFileSync(join(root, 'adapter', file.path), 'utf8'))).join('');
writeFileSync(join(evidence, 'r111-compat.patch'), diff);
writeFileSync(join(evidence, 'changes.json'), JSON.stringify({ sourceVersion: '0.2.11', targetVersion: manifest.version, files: changed }, null, 2) + '\n');
writeFileSync(join(evidence, 'adapter-manifest.json'), JSON.stringify({ name: manifest.name, version: manifest.version, files: packaged }, null, 2) + '\n');
const audit = { generatedAtUtc: new Date().toISOString(), installedSourceUnchanged: true,
  sourceFiles: source.files.length, packagedFiles: packaged.length, changedFiles: changed.length,
  unchangedFiles: packaged.length - changed.length, excluded: ['node_modules', '.git'],
  lifecycleScriptsRemoved: ['prepack', 'prepublishOnly'], preservedLicenseNoticeAndUI: true,
  packageDirectory: join(root, 'adapter'), changedPaths: changed.map(file => file.path), exitCode: 0 };
writeFileSync(join(evidence, 'package-audit.json'), JSON.stringify(audit, null, 2) + '\n');
console.log(JSON.stringify(audit, null, 2));
