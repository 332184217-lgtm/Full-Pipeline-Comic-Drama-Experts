import assert from 'node:assert/strict';
import test from 'node:test';
import { WorkerRegistry } from '../src/hub/index.mjs';

const cwd = 'D:\\adapter-visibility-fixture';

function makeHarness({ withSubagents = true } = {}) {
  const calls = [];
  let createdRootMeta;
  let activationSpec;

  const rootAgent = { id: 'session-synthetic-root', session: { id: 'session-synthetic-root', header: { id: 'session-synthetic-root', cwd } } };

  const subagents = {
    async startActivation(spec) {
      activationSpec = spec;
      calls.push({ kind: 'startActivation', childId: spec.childId, maxDepth: spec.maxDepth, delivery: spec.delivery, provider: spec.provider });
      return {
        childId: spec.childId,
        messageId: 'msg-1',
        result: Promise.resolve({
          stopReason: 'completed',
          output: [{ type: 'text', text: 'worker-result' }],
        }),
        async dispose() { calls.push({ kind: 'disposeActivation', childId: spec.childId }); },
      };
    },
    async deliverPrompt(childId, content, options) {
      calls.push({ kind: 'deliverPrompt', childId, delivery: options.delivery, text: content[0].text });
      return 'msg-steered';
    },
  };

  const workspace = {
    async resolveByPath(path) { calls.push({ kind: 'resolveByPath', path }); return { async attachSession(id) { calls.push({ kind: 'attachSession', id }); } }; },
    async create(path) { calls.push({ kind: 'createWorkspace', path }); return { async attachSession(id) { calls.push({ kind: 'attachSession', id }); } }; },
  };

  const ctx = {
    get(name) {
      if (name === 'subagents' && withSubagents) return subagents;
      if (name === 'workspaceRegistry') return workspace;
      if (name === 'approval') return { setPolicy() {} };
      if (name === 'agentPresets') return undefined;
      return undefined;
    },
    on() { return () => {}; },
    agents: {
      async get() { return undefined; },
      async create(options) {
        createdRootMeta = options.meta;
        calls.push({ kind: 'createRoot', meta: options.meta });
        return { agent: rootAgent, async dispose() { calls.push({ kind: 'disposeRoot' }); } };
      },
    },
    sessions: { async flush() { calls.push({ kind: 'flush' }); } },
    logger: { warn() {}, error() {}, info() {} },
  };

  const registry = new WorkerRegistry(ctx, { publish() {} });
  registry.getConfig = () => ({
    flash_provider: 'mock-provider', flash_model: 'mock-model', flash_auto: false,
    default_timeout_seconds: 30, idle_release_seconds: 0,
  });
  registry.publish = () => {};
  registry.startWatchdog = () => {};

  return { registry, calls, getActivationSpec: () => activationSpec, getRootMeta: () => createdRootMeta, subagents };
}

async function spawnAndSettle(registry) {
  const job = await registry.spawn({
    task: 'read-only visibility regression fixture',
    cwd,
    tier: 'flash',
    effort: 'off',
    provider: 'mock-provider',
    model: 'mock-model',
  });
  await job.promise;
  return job;
}

test('worker is started as a managed subagent of a synthetic root, never attached to a Workspace', async () => {
  const h = makeHarness();
  const job = await spawnAndSettle(h.registry);

  const started = h.calls.find((call) => call.kind === 'startActivation');
  assert.ok(started !== undefined, 'worker must start through ctx.subagents.startActivation');
  assert.equal(started.provider, 'spawn');
  assert.equal(started.childId, job.sessionId, 'the hub keeps its own Session id');
  assert.equal(started.delivery, 'caller', 'results come back to the hub, not a parent notice');
  assert.equal(
    h.calls.some((call) => call.kind === 'attachSession' || call.kind === 'resolveByPath' || call.kind === 'createWorkspace'),
    false,
    'the hub must not touch Workspace grouping at all',
  );
});

test('worker can delegate one further level', async () => {
  const h = makeHarness();
  await spawnAndSettle(h.registry);

  const started = h.calls.find((call) => call.kind === 'startActivation');
  assert.equal(started.maxDepth, 2, 'root 0 -> worker 1 -> nested 2 must be allowed');
});

test('synthetic root never runs a turn, so it stays blank and hidden', async () => {
  const h = makeHarness();
  await spawnAndSettle(h.registry);

  const meta = h.getRootMeta();
  assert.ok(meta !== undefined, 'a synthetic root must be created');
  assert.equal(meta.cwd, cwd, 'the root carries the worker cwd so sandbox roots resolve');
  assert.equal(
    meta.origin,
    undefined,
    'the root itself is an ordinary blank Session; only children carry subagent origin',
  );
});

test('worker keeps its cwd, caller-facing result, and live steering', async () => {
  const h = makeHarness();
  const job = await spawnAndSettle(h.registry);

  const started = h.calls.find((call) => call.kind === 'startActivation');
  assert.equal(started.childId, job.sessionId);
  assert.equal(job.status, 'done');
  assert.equal(job.result, 'worker-result', 'result must come back to the caller');

  // dsh_worker_message keeps working through deliverPrompt.
  const running = { ...job, status: 'running' };
  h.registry.jobs.set(job.id, running);
  const receipt = await h.registry.message(job.id, 'steer me');
  assert.equal(receipt.accepted, true);
  assert.equal(receipt.delivery, 'steered');
  assert.equal(receipt.message_id, 'msg-steered');
  const steered = h.calls.find((call) => call.kind === 'deliverPrompt');
  assert.equal(steered.text, 'steer me');
});

test('continuing a settled job goes back through the subagent runtime', async () => {
  const h = makeHarness();
  const job = await spawnAndSettle(h.registry);
  const before = h.calls.filter((call) => call.kind === 'deliverPrompt').length;

  const next = await h.registry.continueJob(job.id, 'next turn', { timeout_seconds: 1 });
  assert.equal(next.continued_from, job.id);
  await next.promise;
  const after = h.calls.filter((call) => call.kind === 'deliverPrompt').length;
  assert.equal(after, before + 1, 'continuation must reach the worker through deliverPrompt');
});

test('a host without the subagent service fails closed instead of surfacing an ordinary Session', async () => {
  const h = makeHarness({ withSubagents: false });
  const job = await h.registry.spawn({
    task: 'no-subagent-fixture', cwd, tier: 'flash', effort: 'off',
    provider: 'mock-provider', model: 'mock-model',
  });
  await job.promise;

  assert.equal(job.status, 'failed');
  assert.match(job.error, /startActivation/);
  assert.equal(
    h.calls.some((call) => call.kind === 'attachSession'),
    false,
    'must not fall back to an ordinary Workspace Session',
  );
});
