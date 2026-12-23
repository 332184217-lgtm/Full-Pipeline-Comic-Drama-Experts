import test from 'node:test';
import assert from 'node:assert/strict';
import { mkdirSync, writeFileSync } from 'node:fs';
import { homedir } from 'node:os';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

// The real Registry and its dependencies run unchanged. Only the external host
// boundary is fake. Redirect os.homedir before importing modules with home paths.
const root = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const isolatedHome = join(root, 'evidence', 'test-home');
process.env.USERPROFILE = isolatedHome;
process.env.HOME = isolatedHome;
assert.equal(homedir(), isolatedHome, 'tests must not touch the real profile');
mkdirSync(join(isolatedHome, '.config', 'dsh-adapter'), { recursive: true });
writeFileSync(join(isolatedHome, '.config', 'dsh-adapter', 'model-caps.json'), JSON.stringify({
  providers: {
    conflict: { fetchedAt: new Date().toISOString(), models: { reasoner: { efforts: ['low'] } } },
  },
}));
const packageRoot = resolve(process.env.ADAPTER_ROOT || join(root, 'adapter'));
const { WorkerRegistry } = await import(pathToFileURL(join(packageRoot, 'src/hub/index.mjs')));
const { GLOBAL_CONFIG_DEFAULTS } = await import(pathToFileURL(join(packageRoot, 'src/install/install.mjs')));
const clone = value => value === undefined ? undefined : JSON.parse(JSON.stringify(value));
const routeKey = choice => `${choice.provider}/${choice.model}`;
const optionsChoice = options => ({ provider: options.provider, model: options.model,
  ...(options.reasoningEffort === undefined ? {} : { reasoningEffort: options.reasoningEffort }) });
const reasoning = (...efforts) => ({ reasoning: { efforts: efforts.map(id => ({ id })), defaultEffort: efforts[0] } });

/** DSH rc.5 contract: recorded/pending choice > latest request > options;
 * select persists, preparation captures choice, and request hooks cannot change
 * provider/model/explicit effort. Two request steps expose tool-followup drift.
 * No LLM I/O, real tools, PTY, agent-loop internals, or routing heuristics mocked.
 */
function fakeHost(metadata = {}, config = {}) {
  const sessions = new Map();
  const audits = [];
  const metadataCalls = [];
  const presetResolutions = [];
  const llm = {
    async resolveModelInfo(provider, model) {
      metadataCalls.push(`${provider}/${model}`);
      const info = metadata[`${provider}/${model}`];
      if (info instanceof Error) throw info;
      return clone(info);
    },
    listProviders() { throw new Error('Pinned routes must not search other providers'); },
    async listModels() { throw new Error('Pinned routes must not enumerate alternative models'); },
  };
  async function build(options, resumed) {
    const sessionId = resumed ? options.resumeSessionId : options.sessionId;
    const state = resumed ? sessions.get(sessionId) : { id: sessionId, saved: undefined, latest: undefined };
    assert.ok(state, 'resume must load an existing durable session');
    sessions.set(sessionId, state);
    const listeners = new Map();
    const audit = { resumed, hooks: [], selections: [], requests: [], sequence: [], disposed: false };
    audits.push(audit);
    const agentCtx = {
      on(name, callback) {
        audit.hooks.push(name);
        const entries = listeners.get(name) || [];
        entries.push(callback);
        listeners.set(name, entries);
        return () => {};
      },
    };
    const emit = (name, ...args) => { for (const listener of listeners.get(name) || []) listener(...args); };
    const middleware = async (name, initial, args = []) => {
      const callbacks = listeners.get(name) || [];
      const dispatch = i => i === callbacks.length ? Promise.resolve(initial)
        : callbacks[i](...args, () => dispatch(i + 1));
      return dispatch(0);
    };
    let pending;
    const agent = {
      session: state,
      model: {
        current() { return clone(state.saved || state.latest || optionsChoice(options.agentOptions)); },
        async select(selection) {
          audit.sequence.push('select');
          audit.selections.push(clone(selection));
          state.saved = clone(selection);
        },
      },
      followup(message) { audit.sequence.push('followup'); pending = message; },
      async whenIdle() {
        audit.sequence.push('idle');
        if (!pending) return;
        pending = undefined;
        for (let step = 1; step <= 2; step++) {
          const fixed = agent.model.current();
          emit('session/event', state, { type: 'step/start', data: { turn: 1, step } });
          await middleware('system-prompt/assemble', { variables: {} }, [{ variables: {} }, {}]);
          const proposed = await middleware('agent/request', clone(fixed), [{}]);
          if (fixed.provider !== proposed.provider || fixed.model !== proposed.model || fixed.reasoningEffort !== proposed.reasoningEffort) {
            throw new Error(`step preparation fixed ${routeKey(fixed)} @ ${fixed.reasoningEffort ?? '(absent)'} but request proposed ${routeKey(proposed)} @ ${proposed.reasoningEffort ?? '(absent)'}`);
          }
          const info = metadata[routeKey(fixed)];
          const supported = info?.reasoning?.efforts?.map(e => e.id) || [];
          if (proposed.reasoningEffort !== undefined && !supported.includes(proposed.reasoningEffort)) {
            throw new Error(`UNSUPPORTED_REASONING_EFFORT ${routeKey(proposed)}: ${proposed.reasoningEffort}`);
          }
          audit.requests.push(clone(proposed));
          state.latest = clone(proposed);
          if (step === 1) {
            emit('session/event', state, { type: 'tool/call', data: { name: 'read', input: { fixture: true } } });
            emit('session/event', state, { type: 'tool/result', data: { name: 'read', ok: true } });
          }
        }
        emit('session/event', state, { type: 'assistant/message', data: { message: { content: [{ type: 'text', text: 'fixture completed' }] } } });
        emit('session/event', state, { type: 'turn/end', data: { reason: { kind: 'completed' } } });
      },
    };
    await options.setup?.(agentCtx, agent);
    audit.sequence.push(resumed ? 'resume-resolved' : 'create-resolved');
    return { agent, async dispose() { audit.disposed = true; } };
  }
  const services = {
    llm,
    loader: { async await() {} },
    agentPresets: {
      async resolve(id) { presetResolutions.push(id); return { id: id || 'default' }; },
      async mount() {},
    },
    approval: { setPolicy() {} },
  };
  const ctx = {
    llm,
    agents: { create: options => build(options, false), resume: options => build(options, true) },
    sessions: { async flush() {} },
    get(name) { return services[name]; },
  };
  const registry = new WorkerRegistry(ctx, { publish() {} });
  registry.getConfig = () => ({ ...GLOBAL_CONFIG_DEFAULTS, idle_release_seconds: 3600, ...config });
  const cleanup = () => {
    if (registry.watchdog) clearInterval(registry.watchdog);
    for (const job of registry.jobs.values()) registry.releaseIdle(job);
  };
  return { registry, audits, sessions, metadataCalls, presetResolutions, cleanup };
}
const task = { task: 'r111 contract fixture', cwd: root, source: 'verify-script' };
async function settle(registry, options) {
  const job = await registry.spawn({ ...task, ...options });
  await job.promise;
  return job;
}
function completed(job) { assert.equal(job.status, 'done', job.error || 'job did not complete'); }

for (const provider of ['amd', 'zhiyun']) {
  for (const effort of ['off', 'high', 'max']) {
    test(`pinned ${provider} without reasoning metadata omits ${effort} on both request steps`, async t => {
      const h = fakeHost({ [`${provider}/plain`]: {} }); t.after(h.cleanup);
      const job = await settle(h.registry, { provider, model: 'plain', effort });
      completed(job);
      assert.equal(job.effort, undefined);
      assert.deepEqual(h.metadataCalls, [`${provider}/plain`]);
      assert.equal(h.audits[0].requests.length, 2);
      for (const request of h.audits[0].requests) {
        assert.equal(Object.hasOwn(request, 'reasoningEffort'), false);
        assert.equal(request.provider, provider);
      }
    });
  }
}
for (const effort of ['off', 'high', 'max']) {
  test(`pinned reasoning model preserves supported ${effort}`, async t => {
    const h = fakeHost({ 'reasoning/exact': reasoning('off', 'high', 'max') }); t.after(h.cleanup);
    const job = await settle(h.registry, { provider: 'reasoning', model: 'exact', effort });
    completed(job);
    assert.ok(h.metadataCalls.includes('reasoning/exact'), 'final pinned model metadata was not resolved');
    assert.deepEqual(h.audits[0].requests.map(r => r.reasoningEffort), [effort, effort]);
  });
}
test('pinned model uses exact-model supported nearest effort', async t => {
  const h = fakeHost({ 'reasoning/medium-only': reasoning('medium') }); t.after(h.cleanup);
  const job = await settle(h.registry, { provider: 'reasoning', model: 'medium-only', effort: 'high' });
  completed(job);
  assert.equal(job.effort, 'medium');
  assert.deepEqual(h.audits[0].requests.map(r => r.reasoningEffort), ['medium', 'medium']);
});
test('config pin and partial explicit override validate the final route', async t => {
  const h = fakeHost({ 'amd/plain': {}, 'zhiyun/plain': {} }, { flash_provider: 'amd', flash_model: 'plain' }); t.after(h.cleanup);
  const first = await settle(h.registry, { effort: 'max' }); completed(first);
  const second = await settle(h.registry, { provider: 'zhiyun', effort: 'high' }); completed(second);
  assert.deepEqual(h.metadataCalls, ['amd/plain', 'zhiyun/plain']);
  assert.equal(second.provider, 'zhiyun');
  assert.equal(second.model, 'plain');
});
for (const [label, info] of [['undefined', undefined], ['lookup unavailable', new Error('metadata unavailable')], ['empty efforts', reasoning()]]) {
  test(`pinned ${label} reasoning metadata does not guess an effort`, async t => {
    const h = fakeHost({ 'amd/plain': info }); t.after(h.cleanup);
    completed(await settle(h.registry, { provider: 'amd', model: 'plain', effort: 'high' }));
    for (const request of h.audits[0].requests) assert.equal(Object.hasOwn(request, 'reasoningEffort'), false);
  });
}
test('explicit local/upstream reasoning conflict fails closed without creating or rerouting', async t => {
  const h = fakeHost({ 'conflict/reasoner': reasoning('high') }); t.after(h.cleanup);
  await assert.rejects(h.registry.spawn({ ...task, provider: 'conflict', model: 'reasoner', effort: 'high' }), /reasoning.*conflict.*conflict\/reasoner/i);
  assert.equal(h.audits.length, 0);
  assert.equal(h.registry.jobs.size, 0);
});
test('create selects natively after creation and before work, with no route-changing hooks', async t => {
  const h = fakeHost({ 'reasoning/exact': reasoning('high') }); t.after(h.cleanup);
  completed(await settle(h.registry, { provider: 'reasoning', model: 'exact', effort: 'high' }));
  const audit = h.audits[0];
  assert.deepEqual(audit.selections, [{ provider: 'reasoning', model: 'exact', reasoningEffort: 'high' }]);
  assert.ok(audit.sequence.indexOf('create-resolved') < audit.sequence.indexOf('select'));
  assert.ok(audit.sequence.indexOf('select') < audit.sequence.indexOf('followup'));
  assert.equal(audit.hooks.includes('agent/request'), false);
  assert.equal(audit.hooks.includes('system-prompt/assemble'), false);
});
test('cold resume respects pending durable model selection and uses native select before work', async t => {
  const h = fakeHost({ 'reasoning/exact': reasoning('high'), 'zhiyun/plain': {} }); t.after(h.cleanup);
  const first = await settle(h.registry, { provider: 'reasoning', model: 'exact', effort: 'high' }); completed(first);
  await first.handle.agent.model.select({ provider: 'zhiyun', model: 'plain' });
  h.registry.releaseIdle(first);
  const next = await h.registry.continueJob(first.id, 'continue r111 contract fixture'); await next.promise;
  completed(next);
  assert.equal(next.sessionId, first.sessionId);
  assert.equal(next.provider, 'zhiyun');
  assert.equal(next.model, 'plain');
  assert.equal(next.effort, undefined);
  assert.equal(h.audits[1].resumed, true);
  assert.deepEqual(h.audits[1].selections, [{ provider: 'zhiyun', model: 'plain' }]);
  assert.ok(h.audits[1].sequence.indexOf('resume-resolved') < h.audits[1].sequence.indexOf('select'));
  assert.equal(h.audits[1].hooks.includes('agent/request'), false);
  assert.equal(h.audits[1].hooks.includes('system-prompt/assemble'), false);
  assert.deepEqual(h.audits[1].requests, [{ provider: 'zhiyun', model: 'plain' }, { provider: 'zhiyun', model: 'plain' }]);
});
test('warm continuation keeps current durable choice without reselecting stale job route', async t => {
  const h = fakeHost({ 'reasoning/exact': reasoning('high'), 'amd/plain': {} }); t.after(h.cleanup);
  const first = await settle(h.registry, { provider: 'reasoning', model: 'exact', effort: 'high' }); completed(first);
  await first.handle.agent.model.select({ provider: 'amd', model: 'plain' });
  const count = h.audits[0].selections.length;
  const next = await h.registry.continueJob(first.id, 'warm r111 contract fixture'); await next.promise;
  completed(next);
  assert.equal(h.audits.length, 1);
  assert.equal(h.audits[0].selections.length, count);
  assert.equal(next.provider, 'amd');
  assert.equal(next.effort, undefined);
  assert.deepEqual(h.audits[0].requests.slice(-2), [{ provider: 'amd', model: 'plain' }, { provider: 'amd', model: 'plain' }]);
});
test('cold resume preserves omitted Auto effort on a reasoning-capable saved route', async t => {
  const h = fakeHost({ 'reasoning/exact': reasoning('high', 'off') }); t.after(h.cleanup);
  const first = await settle(h.registry, { provider: 'reasoning', model: 'exact', effort: 'high' }); completed(first);
  await first.handle.agent.model.select({ provider: 'reasoning', model: 'exact' });
  h.registry.releaseIdle(first);
  const next = await h.registry.continueJob(first.id, 'keep Auto after cold resume'); await next.promise;
  completed(next);
  assert.deepEqual(h.audits[1].selections, [{ provider: 'reasoning', model: 'exact' }]);
  assert.equal(next.effort, undefined);
});
test('cold resume drops a saved effort when exact-model reasoning metadata disappears', async t => {
  const metadata = { 'reasoning/exact': reasoning('high') };
  const h = fakeHost(metadata); t.after(h.cleanup);
  const first = await settle(h.registry, { provider: 'reasoning', model: 'exact', effort: 'high' }); completed(first);
  h.registry.releaseIdle(first);
  metadata['reasoning/exact'] = {};
  const next = await h.registry.continueJob(first.id, 'model no longer has reasoning'); await next.promise;
  completed(next);
  assert.deepEqual(h.audits[1].selections, [{ provider: 'reasoning', model: 'exact' }]);
  assert.equal(next.effort, undefined);
});
test('cold resume metadata conflict fails closed and disposes its acquired handle', async t => {
  const h = fakeHost({ 'reasoning/exact': reasoning('high'), 'conflict/reasoner': reasoning('high') }); t.after(h.cleanup);
  const first = await settle(h.registry, { provider: 'reasoning', model: 'exact', effort: 'high' }); completed(first);
  await first.handle.agent.model.select({ provider: 'conflict', model: 'reasoner', reasoningEffort: 'high' });
  h.registry.releaseIdle(first);
  const next = await h.registry.continueJob(first.id, 'refuse incompatible saved metadata'); await next.promise;
  assert.equal(next.status, 'failed');
  assert.match(next.error, /reasoning.*conflict.*conflict\/reasoner/i);
  assert.equal(h.audits[1].requests.length, 0);
  assert.equal(h.audits[1].disposed, true);
  assert.equal(next.handle, null);
});
test('flash default is standard and pro default is unchanged', () => {
  assert.equal(GLOBAL_CONFIG_DEFAULTS.preset_flash, 'standard');
  assert.equal(GLOBAL_CONFIG_DEFAULTS.preset_pro, 'default');
});
