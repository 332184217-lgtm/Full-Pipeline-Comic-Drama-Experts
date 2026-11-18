# AGENTS.md

## 接手先读

**这个仓库是一个漫剧分镜生产系统**（7 技能 / 51 条 lint / 3 专家包 / 《照雪行》40 集）。零背景接手：

1. 读 **`docs/交接-指令库-2026-11-12.md`**（全库交接手册：目录地图、技能路由、判据治理、待办、验收命令）
2. 跑该文档 §13 的七条验收命令，全过才算接手完成
3. 改判据前必看 `docs/adr/` 三份 ADR 与 `docs/lint-rule-backlog.md` 台账
4. **判据只认 `skills/*/references/`**（执行层）；`docs/kb-absorption/` 与 `work/self-iteration/` 已冻结
5. 专家团另有 `专家团/交接-漫剧分镜工坊-2026-11-06.md`（讲团）与 manju 包内 `HANDOFF.md`（讲人；老唐/剧灵以包内 README 与使用手册为准）

## Agent skills

### Issue tracker

Issues are tracked in this repo's GitHub Issues (`332184217-lgtm/shipingskill`), read and written through the deck plugin tools. See `docs/agents/issue-tracker.md`.

### Triage labels

Default five-role vocabulary (`needs-triage` / `needs-info` / `ready-for-agent` / `ready-for-human` / `wontfix`), plus the `wayfinder:*` labels — all created in the tracker. See `docs/agents/triage-labels.md`.

### Domain docs

single-context — one root `CONTEXT.md` + `docs/adr/`, both created lazily. See `docs/agents/domain.md`.
