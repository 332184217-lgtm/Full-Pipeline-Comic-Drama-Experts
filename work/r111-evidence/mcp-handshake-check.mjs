import { spawn } from 'node:child_process';
import { writeFileSync } from 'node:fs';
const server = 'C:/Users/Lenovo/.dsh/profiles/desktop/node_modules/@zoraxylia/dsh-codex-adapter/src/server.mjs';
const evidence = 'D:/指令库/work/r111-evidence/mcp-handshake.json';
const startedAt = new Date().toISOString();
const child = spawn(process.execPath, [server], { windowsHide: true, stdio: ['pipe', 'pipe', 'pipe'] });
let buffer = '', stderr = '', settled = false;
const result = await new Promise(resolve => {
  const finish = value => { if (settled) return; settled = true; clearTimeout(timer); resolve(value); };
  const timer = setTimeout(() => finish({ ok: false, error: 'MCP initialize/tools-list timeout' }), 12000);
  child.on('error', error => finish({ ok: false, error: error.message }));
  child.on('exit', code => { if (!settled) finish({ ok: false, error: `MCP exited before handshake: ${code}` }); });
  child.stderr.on('data', bytes => { stderr = (stderr + bytes.toString()).slice(-2000); });
  child.stdout.on('data', bytes => {
    buffer += bytes.toString();
    while (buffer.includes('\n')) {
      const at = buffer.indexOf('\n');
      const line = buffer.slice(0, at); buffer = buffer.slice(at + 1);
      let message; try { message = JSON.parse(line); } catch { continue; }
      if (message.id === 1) {
        if (message.error) { finish({ ok: false, error: message.error.message }); continue; }
        if (message.result?.serverInfo?.version !== '0.2.11-local.r111.1') { finish({ ok: false, error: 'Unexpected MCP version', serverInfo: message.result?.serverInfo }); continue; }
        child.stdin.write(JSON.stringify({ jsonrpc: '2.0', method: 'notifications/initialized' }) + '\n');
        child.stdin.write(JSON.stringify({ jsonrpc: '2.0', id: 2, method: 'tools/list', params: {} }) + '\n');
      }
      if (message.id === 2) {
        const names = message.result?.tools?.map(tool => tool.name) || [];
        finish({ ok: names.includes('dsh_run_worker') && names.includes('dsh_worker_config'), serverVersion: '0.2.11-local.r111.1', toolCount: names.length, requiredTools: names.filter(name => ['dsh_run_worker', 'dsh_worker_config'].includes(name)) });
      }
    }
  });
  child.stdin.on('error', error => finish({ ok: false, error: error.message }));
  child.stdin.write(JSON.stringify({ jsonrpc: '2.0', id: 1, method: 'initialize', params: { protocolVersion: '2025-03-26', capabilities: {}, clientInfo: { name: 'r111-readonly-handshake', version: '1.0.0' } } }) + '\n');
});
child.stdin.end();
await new Promise(resolve => { if (child.exitCode !== null) return resolve(); const timer = setTimeout(() => { child.kill(); resolve(); }, 2000); child.once('exit', () => { clearTimeout(timer); resolve(); }); });
const record = { startedAt, endedAt: new Date().toISOString(), ...result, scope: 'fresh MCP process initialize + tools/list only; no worker or model request', exitCode: result.ok ? 0 : 1 };
if (!result.ok) record.stderrSignal = stderr.split(/\r?\n/).filter(line => /MODULE_NOT_FOUND|ERR_MODULE_NOT_FOUND|Cannot find package|^Error:/.test(line)).map(line => line.slice(0, 300));
writeFileSync(evidence, JSON.stringify(record, null, 2) + '\n');
console.log(JSON.stringify(record, null, 2));
process.exitCode = record.exitCode;
