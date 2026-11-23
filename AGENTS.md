# AGENTS.md

## 接手先读

> **本文件是纯导航页，不含结论、不维护数字、不定义判据。** 全库唯一需通读的是 `docs/交接-总览-2026-11-18.md`——零背景接手只读它即可完整了解全部情况（结构、纪律、现状快照、勘误表、验收命令、接手第一件事均内嵌）。

**这个仓库是一个漫剧分镜生产系统**（7 技能 / 52 条 lint / 3 专家包 / 《照雪行》40 集）。零背景接手：

1. 通读 **`docs/交接-总览-2026-11-18.md`**（唯一需通读的一份）；其 §15 是「接手后第一件事」，§12 是全库唯一数字口径
2. 读 **`docs/自我迭代表.md`**（长期主控表：当前水位、四阶段任务、**下一轮该做哪条**、开工/收工规程）；本轮按表选目标，不另起一套进度。方向性问题另见 `docs/自我全面迭代计划-2026-11-18.md`
3. 旧手册 `docs/交接-指令库-2026-11-12.md` **已归档**（r17 历史快照，含过期数字，正文不回改、不作结论来源），仅作历史检索
4. 跑总览 §10.5 的 **V1–V7 七条验收命令**（命令真源在总览，带期望值），全过才算接手完成；每轮收工另跑 G6 / G7
5. 改判据前必看 `docs/adr/` 三份 ADR 与 `docs/lint-rule-backlog.md` 台账
6. **判据只认 `skills/*/references/`**（执行层）；`docs/kb-absorption/`（溯源层）与 `work/self-iteration/`（轮次层）**只追加、不改写判据，轮次继续**；`corpus/` 是**只读语料快照**（资料层），不是判据源，边界见 `corpus/README.md` §0
7. 专家团另有 `专家团/交接-漫剧分镜工坊-2026-11-06.md`（讲团）与 manju 包内 `HANDOFF.md`（讲人；老唐/剧灵以包内 README 与使用手册为准）
8. 收工：按主控表 §1 更新状态与轮次记录，跑 `python tools/check_iteration_table.py`（G6）与 `python tools/clean_corpus.py --check`（G7），**不绿不许提交**

## Agent skills

### Issue tracker

Issues are tracked in this repo's GitHub Issues (`332184217-lgtm/shipingskill`), read and written through the deck plugin tools. See `docs/agents/issue-tracker.md`.

### Triage labels

Default five-role vocabulary (`needs-triage` / `needs-info` / `ready-for-agent` / `ready-for-human` / `wontfix`), plus the `wayfinder:*` labels — all created in the tracker. See `docs/agents/triage-labels.md`.

### Domain docs

single-context — one root `CONTEXT.md` + `docs/adr/`, both created lazily. See `docs/agents/domain.md`.
