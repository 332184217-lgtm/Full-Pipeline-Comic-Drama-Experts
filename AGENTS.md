# 接手导航

这是漫剧生产技能与工具仓库。当前执行方向先读 `docs/维护与验收.md`；本轮目标、状态与下一步只查 `docs/自我迭代表.md`。术语见 `CONTEXT.md`。

- 所有任务先拆成有明确目标、完成标准和先后顺序的小任务；一次只推进一项，核对结果并更新进度后再开始下一项。当前项遇到问题先处理或明确记录阻塞，再调整计划；每次改动只覆盖当前小任务，避免同时铺开多项工作。
- 用户交办优先，按主控表登记；改进方法见 `skills/self-iteration/SKILL.md`。先固定真实失败与成功条件，再做产物对照。
- 创作细则唯一源为 `skills/*/references/`；主入口只保存流程和分支指针。改判据前读相关 `docs/adr/` 与 `docs/lint-rule-backlog.md`，新增执行者按 G5 登记。
- 生产阶段与质量声明见 `skills/ai-video-preproduction/references/production-feedback.md`。机检/文档分不代表成片提升；没有回片就保留待测。
- 改库→同步仓库专家包→核实际安装副本。库内 drift=0 不能替代实际 DSH 专家目录检查。专家包入口与交接在包内 README/HANDOFF；只使用宿主真实可用工具。
- 源盘与在制项目默认只读，当前改进任务不修改生产剧本/画布或生成媒体；具体授权以用户本轮任务为准。`corpus/` 是只读派生快照，不是判据源。
- `docs/kb-absorption/` 和既有 `work/self-iteration/` 报告保留历史，只追加新轮；旧分数/旧拒绝理由不可冒充当前实证。历史交接 `docs/交接-总览-2026-11-18.md` 仅在追溯时读取。
- 收工更新主控表与轮报告，按 `docs/维护与验收.md` 跑适用验收。报告真实退出码、覆盖范围与未测项，不为通过改 golden。
- 每个工作日维护一份 `work/daily-log/YYYY-MM-DD.md`，同日各会话追加，收工汇总一次；按北京时间记录实际模型及其来源、各项工作的起止时间、内容、结果和证据，失败与未完成项也要记。跨日分记，模型或时间未核实则明记未知，历史补记注明来源与补记时间。

Issue 后端与工具约定见 `docs/agents/issue-tracker.md`；标签见 `docs/agents/triage-labels.md`；领域文档约定见 `docs/agents/domain.md`。不自动发布远端内容。
