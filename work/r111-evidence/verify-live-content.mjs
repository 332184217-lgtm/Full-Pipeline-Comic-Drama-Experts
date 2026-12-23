import { readFileSync, writeFileSync } from 'node:fs';
const root = 'D:/指令库/';
const load = name => JSON.parse(readFileSync(root + 'work/r111-evidence/' + name, 'utf8'));
const flash = load('hub-3-8t4-mx8qeg31.json');
const pro = load('hub-5-8t4-mx8qiikn.json');
const agents = readFileSync(root + 'AGENTS.md', 'utf8').split(/\r?\n/);
const taskLines = readFileSync(root + 'docs/自我迭代表.md', 'utf8').split(/\r?\n/).filter(line => line.startsWith('| 1-3 |'));
const resultText = flash.job.result || '';
const taskText = pro.job.result || '';
const flashRead = flash.log.some(event => event.kind === 'tool' && event.tool === 'read');
const flashPwsh = flash.log.some(event => event.kind === 'tool' && event.tool === 'pwsh');
const flashPrinted = flash.log.some(event => event.kind === 'tool-result' && event.detail?.trim() === 'R111_FLASH_SHELL_OK');
const flashContent = flash.job.status === 'done' && flash.job.stopReason === 'completed' && flashRead && flashPwsh && flashPrinted && resultText.includes(agents[0]) && resultText.includes(agents[2]) && resultText.includes('R111_FLASH_SHELL_OK');
const proContent = pro.job.status === 'done' && pro.job.stopReason === 'completed' && pro.log.some(event => event.kind === 'tool' && event.tool === 'grep') && taskLines.length === 1 && taskText.includes(taskLines[0]) && taskText.includes('进行中');
const pwshCalls = flash.log.filter(event => event.kind === 'tool' && event.tool === 'pwsh');
const omitPermission = pwshCalls.every(event => !event.detail?.includes('sandbox_permissions'));
const record = {
  collectedAt: new Date().toISOString(),
  claim: 'Installed adapter provides real read/final-return through imported flash and pro on the exact measured routes',
  verdict: flashContent && proContent ? 'PROVEN' : 'FAILED',
  flash: { jobId: flash.job.id, provider: flash.job.provider, model: flash.job.model, toolCalls: flash.job.toolCalls, readSeen: flashRead, pwshSeen: flashPwsh, shellOutputSeen: flashPrinted, exactContentMatched: flashContent },
  pro: { jobId: pro.job.id, provider: pro.job.provider, model: pro.job.model, toolCalls: pro.job.toolCalls, exactTaskRowMatched: proContent },
  supplementalConstraint: { claim: 'flash omits sandbox_permissions on every pwsh call', verdict: omitPermission ? 'PROVEN' : 'FAILED', pwshCalls: pwshCalls.length, note: 'Retain this failure; functional content success does not prove parameter omission. No claim of PTY repair or all model routes available.' },
  limits: ['amd/DeepSeek-V4.1-Flash initial live test timed out; its probe returned route_error', 'flash route a/gpt-6.1-sol is only a session override; disk defaults were not changed', 'real warm/cold LLM continuation and rollback were not exercised', 'contract tests are independent evidence, not substitutes for real tools'],
};
writeFileSync(root + 'work/r111-evidence/live-content-verification.json', JSON.stringify(record, null, 2) + '\n');
console.log(JSON.stringify(record, null, 2));
process.exitCode = record.verdict === 'PROVEN' ? 0 : 1;
