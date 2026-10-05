# Domain Docs

How the engineering skills should consume this repo's domain documentation when exploring the codebase.

## 本仓库布局（初始化时与用户确认）

**single-context**：本仓库是单上下文仓库 —— 一个仓库共用一份根目录的 `CONTEXT.md`，架构决定放 `docs/adr/`。不使用 `CONTEXT-MAP.md` 与各子项目的 `CONTEXT.md`；本次初始化不创建它们，留到第一次真正写下词条时再由技能惰性创建。

## Before exploring, read these

- **`CONTEXT.md`** at the repo root（本仓库只有这一份，不存在分上下文的 CONTEXT.md）
- **`docs/adr/`** — read ADRs that touch the area you're about to work in.

If any of these files don't exist, **proceed silently**. Don't flag their absence; don't suggest creating them upfront. The `/domain-modeling` skill (reached via `/grill-with-docs` and `/improve-codebase-architecture`) creates them lazily when terms or decisions actually get resolved.

## File structure

Single-context repo（本仓库采用）：

```
/
├── CONTEXT.md          ← 第一次写下词条时惰性创建
├── docs/adr/           ← 架构决定（ADR），同样惰性创建
└── skills/ tools/ work/ ...
```

（多上下文仓库的 `CONTEXT-MAP.md` 布局不适用于本仓库；若将来真的长成多包结构，再与用户确认后改版此文件。）

## Use the glossary's vocabulary

When your output names a domain concept (in an issue title, a refactor proposal, a hypothesis, a test name), use the term as defined in `CONTEXT.md`. Don't drift to synonyms the glossary explicitly avoids.

If the concept you need isn't in the glossary yet, that's a signal — either you're inventing language the project doesn't use (reconsider) or there's a real gap (note it for `/domain-modeling`).

## Flag ADR conflicts

If your output contradicts an existing ADR, surface it explicitly rather than silently overriding:

> _Contradicts ADR-0007 (event-sourced orders) — but worth reopening because…_
