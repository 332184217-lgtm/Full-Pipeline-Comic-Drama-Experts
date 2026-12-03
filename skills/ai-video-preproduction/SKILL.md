---
name: ai-video-preproduction
description: 规划 AI 视频项目、锁定资产、核对生成配置、安排短段试制与回片验收。已有剧本仅需镜头写作时转 cinematic-storyboard-prompt。
---

# AI 视频生产规划

把剧本、资产、实际接口与成片验收连起来。**先读 `references/production-feedback.md`** 确认本轮任务与阶段；具体制作只加载下表对应模块。

## 开工卡

从当前项目取：原文版本、集号与叙事任务、语言/风格/画幅、资产和用户裁定、供应商/模型/模式、时长范围与算力授权。关键事实缺失标影响段，已有授权内的独立工作继续推进。项目值只保存在当前上下文卡，历史日志用于核对裁定原文。

## 制作路径

1. **需求与事实**：定义这一段必须让观众看懂什么，列成功与失败条件；原文与裁定逐项有据。
2. **资产与空间**：真正打开参考图核光源、形制、状态、角度、文字与动线。图文冲突优先修素材或换实现。共轴正反打用同一平面关系核验，不能只看两张图各自漂亮。
3. **分镜与投喂**：镜头具体写法交 `cinematic-storyboard-prompt`。新稿直接按 v2.2 写；旧稿迁移保留兼容，投喂视图单向派生。模型家族格式与内容主稿分开核对。
4. **配置回读**：实际入边/素材排序/引用、provider/model/mode、时长、音频总秒数与请求体大小逐项检查；配置更动后重读。上限来自该接口当时能力，不能跨模型套用。
5. **困难短段试制**：在已授权预算内先验最危险的空间/动作/文字/声音组合，记录全部任务与结果。用户只要文字时交可执行试制包，不进入生成。
6. **回片与交付**：区分稿件就绪、接线就绪、样片已验证、可剪、成片已验收；每一级都有真实证据。优先评必懂信息、连续性、声音与动作，再评审美。局部后期能解决时，先给时间码处方和代价。

## 必守条件

- 核对顺序：看得懂 → 接得上 → 听得清 → 动得稳 → 有推进 → 有美感。语义和空间错误不能由画质分抵销。
- 每镜一个主要任务；必要的起势、落点与接收反应作为因果链安排，不为字面「单任务」拆成碎片。
- **单元时长与机位数分开核验**。旧稿 lint 的 4–15s/≤12 机位是特定配置约束；其它家族按 `cinematic-storyboard-prompt/references/model-feeding-templates.md` 与实际能力核验。报告指出旧 lint 未覆盖的模型能力。
- **段内能否硬切由具体接口与样片决定**。E03 已有多镜切点记录；不再把「一次生成只能连续运镜」推广到所有模式。困难切换先做短样。
- 参考图和生成结果要目检；文件存在、OCR 或模式字段正确不能代替内容验收。未知值写未知。
- 来源正确性和费用状态独立核实；失败提交不自动等于未收费。

## 参考文件

| 文件 | 何时读 |
|:--|:--|
| `references/production-feedback.md` | 所有阶段的成功条件、试制、产出对照、止损与部署核验 |
| `references/01-intake.md` | 从零项目，补齐必要需求与技术入口 |
| `references/02-confirmation.md` | 将需求定为可核验项目简报 |
| `references/03-asset-lock.md` | 锁资产、处理图文冲突与变更依赖 |
| `references/04-storyboard.md` | 叙事任务、节拍与分镜准备 |
| `references/05-quality-gate.md` | 质量预检、回片缺陷与最小返修 |
| `references/06-final-check.md` | 提交前复读、最终缺口与回退 |
| `references/07-manju-checklist.md` | 用户要求漫剧 0–9 全阶段核查时，按项目值限定旧阈值 |
| `references/cross-monitoring.md` | 需要查跨阶段断链与依赖传播 |
| `references/cross-format-spec.md` | 转换交付形态与字段映射 |
| `references/asset-prompt-templates.md` | 角色/场景/道具出图模板及共轴正反打 |
| `references/json-schema-guide.md` | 填写现有 JSON 模板 |
| `references/creation-library.md` | 当前专项故障需补充制作方法时按主题查 |

JSON 模板位于 `assets/templates/`。只在下游消费它时填写，不为流程齐全另造一套台账。镜头写作归 `cinematic-storyboard-prompt`，故事改写归 `story-craft`，跨集状态归 `script-continuity`；专项打斗和口播按需调用。
