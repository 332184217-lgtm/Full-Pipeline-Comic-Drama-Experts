import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { copyFileSync, lstatSync, readFileSync } from 'node:fs';
import { dirname, isAbsolute, join, relative, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
const root = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const reverse = process.argv.includes('--reverse');
const argument = process.argv.slice(2).find(item => item !== '--reverse');
assert.ok(argument, 'Usage: node scripts/apply-local-patch.mjs <fresh-complete-copy-inside-this-output> [--reverse]');
const target = resolve(argument);
const rel = relative(root, target);
assert.ok(rel && !rel.startsWith('..') && !isAbsolute(rel), 'Only a copy inside this exclusive output directory may be changed');
assert.notEqual(target.toLowerCase(), join(root, 'adapter').toLowerCase(), 'The frozen deliverable must not be edited');
const parse = path => JSON.parse(readFileSync(path, 'utf8').replace(/^\uFEFF/, ''));
const sha = path => createHash('sha256').update(readFileSync(path)).digest('hex');
const changes = parse(join(root, 'evidence', 'changes.json')).files;
const expected = parse(join(root, 'evidence', reverse ? 'adapter-manifest.json' : 'source-manifest.json')).files;
// Validate every package file and every replacement before the first write.
for (const file of expected) {
  const path = join(target, file.path);
  assert.ok(lstatSync(path).isFile() && !lstatSync(path).isSymbolicLink(), `Not a regular file: ${file.path}`);
  assert.equal(sha(path), file.sha256, `Unexpected source bytes: ${file.path}`);
}
for (const file of changes) {
  const from = join(root, reverse ? 'evidence/upstream' : 'adapter', file.path);
  assert.equal(sha(from), reverse ? file.beforeSha256 : file.afterSha256, `Bad replacement: ${file.path}`);
}
for (const file of changes) {
  const from = join(root, reverse ? 'evidence/upstream' : 'adapter', file.path);
  copyFileSync(from, join(target, file.path));
  assert.equal(sha(join(target, file.path)), reverse ? file.beforeSha256 : file.afterSha256);
}
console.log(`${reverse ? 'Reversed' : 'Applied'} ${changes.length} verified changes in ${target}`);
