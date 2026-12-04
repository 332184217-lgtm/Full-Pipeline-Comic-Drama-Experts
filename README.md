# 漫剧生产技能与工具仓库

本仓库是漫剧（AI 微短剧 / 动画微短剧）生产与改进的技能库、工具库与验收库。连接故事、资产、分镜、投喂、回片与后期。

## 关键入口（按顺序阅读）

| 文件 | 用途 |
|---|---|
| `AGENTS.md` | 接手导航：当前执行方向、改进纪律、每日工作日志约定 |
| `CONTEXT.md` | 术语表：内容主稿、生成单元、阶段证据、冻结案例等 |
| `docs/维护与验收.md` | 维护与验收入口：回归命令、分发与实际安装、生产改进证据 |
| `docs/自我迭代表.md` | 长期自我迭代主控表：当前轮次、阶段任务、开工/收工规程 |
| `docs/adr/ADR-004-production-feedback.md` | 生产反馈架构决策记录 |
| `docs/lint-rule-backlog.md` |  lint 规则台账与 G5 判据登记 |
| `skills/self-iteration/SKILL.md` | 改进方法：真实失败、冻结对照与最小试验 |

## 远端仓库

- GitHub：`332184217-lgtm/Full-Pipeline-Comic-Drama-Experts`（已公开）
- 远端 URL：`https://github.com/332184217-lgtm/Full-Pipeline-Comic-Drama-Experts.git`
- Issue 与规格远端后端：GitHub `332184217-lgtm/Full-Pipeline-Comic-Drama-Experts`（已由 `shipingskill` 重命名）

## 构建工坊分发包

干净检出包含包维护源，不包含工坊生成快照。按包内 `package-sources.json` 从权威库重建，默认只读检查，显式 `--apply` 才复制：

```powershell
python tools/build_manju_expert.py --apply
python 专家团/manju-storyboard-studio/scripts/pack_check.py --library .
```

构建不部署；实际安装核验仍按 `docs/维护与验收.md`。来源分类及取舍见 `docs/adr/ADR-005-expert-sources-and-generated-packages.md`。

## 常用验收命令（在仓库根运行，干净检出先构建）

```powershell
python tools/check_iteration_table.py   # G6
python tools/check_g5.py                # G5 闸
python -m unittest discover -s tests -q # V1
python skills/cinematic-storyboard-prompt/scripts/gen_rule_index.py --check  # V2
python -m unittest discover -s tests -p test_lint_golden.py -q  # V3
python tools/check_drift.py             # V6
python tools/check_structure.py         # V7
```

## 目录约定

| 目录 | 说明 | 是否入库 |
|---|---|---|
| `skills/` | 技能实现与判据来源（唯一判据真源） | 是 |
| `tools/` | 验收与同步工具 | 是 |
| `tests/` | 回归测试与生产对照用例 | 是 |
| `docs/` | 架构、ADR、规则台账、接手文档 | 是 |
| `work/self-iteration/` | 轮次报告与改进证据（按需入库） | 是 |
| `work/daily-log/` | 每日工作日志（YYYY-MM-DD.md） | 是 |
| `专家团/` | 包清单、角色、交接、检查脚本与头像等真正维护源入库；另两包无库内上游的技能也作为源。工坊六技能及六份治理文档由权威源构建，生成快照不重复入库 | 源入库，快照忽略 |
| `照雪行40集分镜/` | 40 集分镜对照基准，**不入库**，作对照保留 | 否 |
| `漫剧/` | 在制漫剧项目材料，**不入库**，源盘只读 | 否 |
| `剧本写作/` | 个人剧本知识库素材，**不入库**，源材料 | 否 |
| `work/r101-evidence/`、`work/video-breakdown/` | 部署验证与视频拆解证据，**不入库**，过程产物 | 否 |

## 每日工作日志

每个工作日维护一份 `work/daily-log/YYYY-MM-DD.md`，同日各会话追加、收工汇总一次；按北京时间记录实际模型及其来源、各项工作的起止时间、内容、结果和证据，失败与未完成项也要记。

## 不自动发布远端内容

仓库更改默认不自动发布到远端，推送需显式执行 `git push`。
