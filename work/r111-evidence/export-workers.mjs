import { writeFileSync } from 'node:fs';
import { hub } from 'file:///C:/Users/Lenovo/.dsh/profiles/desktop/node_modules/@zoraxylia/dsh-codex-adapter/src/hub-client.mjs';
const ids = process.argv.slice(2);
if (ids.length === 0 || ids.some(id => !/^[a-zA-Z0-9._-]+$/.test(id))) throw new Error('Expected bounded worker job ids');
for (const id of ids) {
  const job = await hub.get(id, 0);
  const events = await hub.log(id);
  const record = { collectedAt: new Date().toISOString(), job, log: events.log };
  writeFileSync(`D:/指令库/work/r111-evidence/${id}.json`, JSON.stringify(record, null, 2) + '\n');
  console.log(JSON.stringify({id:job.id, status:job.status, provider:job.provider, model:job.model, toolCalls:job.toolCalls, error:job.error, result:job.result}));
}
