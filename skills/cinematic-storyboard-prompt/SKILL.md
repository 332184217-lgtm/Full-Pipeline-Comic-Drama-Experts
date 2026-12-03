---
name: cinematic-storyboard-prompt
description: 将定稿剧本转为分镜与模型投喂提示词，或修复已有镜头的可读性、空间、动作、表演和衔接问题。按当前故障加载对应参考，不接管故事改写或项目总流程。
agent_created: true
---

# 分镜与提示词

交付能被独立审读、按实际接口执行并能回片对照的镜头。先确保叙事任务和事实成立，再用视听选择提高表现力；文字电影感与机检通过不能代替实际画面。

## 入口

读当前项目卡、指定原文和必要资产；取本段唯一叙事任务与必须保留的信息。用户只点改一镜就只改该镜及其受影响接缝。项目试制与效果对照按 `ai-video-preproduction/references/production-feedback.md`；故事本身有问题转 `story-craft`。

## 优化流程

1. **核验输入**：读原文、实际参考图与用户裁定，记录姿态、门窗/光源、道具状态与台词。冲突先回真源，不靠文件名判断。
2. **定位失败**：给出镜号/时间码、失败现象、影响的必懂信息和最小修法。区分事实错误、空间问题、生成能力与审美偏好。
3. **定情绪走向**：先定观众何时得到信息、人物何时改变策略、哪里需要反应或停顿；用分段表记录。已有定稿只改问题处，不强套峰位或镜数比例。
4. **逐镜改写**：一镜一个主要可见变化，必要起止状态明确。场景先定平面关系与可放机位，再选构图、景别、运镜和表演；按下表加载故障相关参考。
5. **编译投喂**：v2.2 是内容主稿；按模型家族选择格式。引用与真实素材顺序对照，删管理话术、重复约束和无证据细节；需要保留的源台词逐字对拍。
6. **独立验收**：运行适用 lint/连贯/忠实检查并列覆盖缺口；QA 回原文和图复验。真实回片才查镜头是否执行、接缝能否剪、台词能否听清。结论标当前阶段。

## 硬规则

- 原文事实、指定台词和已裁定资产不可静默改写；新增 beat 或替代台词单列变更依据。心理转可见动作，描述应能画出来。
- 画面层写可见物；台词/OS/画外音归声音层，写明说话人和方式。参考标签按目标接口语法，不把内部工程编号当动作。
- 新交付按 `references/delivery-format-v2.md`：版本与状态、段落头、原文块、分镜表、校验处置与未覆盖声明。新稿直接写 v2.2；八字段是存量工作形态，不要求手工维护重复主稿。
- 投喂视图从主稿单向派生。`emit_feed.py` 仅对其已实现格式负责；人工转换到其它模板时单列转换核对，不能声称已自动校验。
- 时长按台词实际语言与动作预算，单镜与生成单元分开；旧稿网格/时长/机位规则由现有工具检查。其它配置按接口能力核验，披露旧 lint 未覆盖项。
- **段内切镜按模式实证决定**；可用硬切的多镜模式要给清晰切点，连续镜头模式才写运镜接力。旧一次失败不足以禁止所有模式切镜，见 ADR-004。
- 先看图再定姿态、光向、画面左右和接触点；图文冲突先处理锚图。回片「没有」某细节的判断用原尺寸关键帧复验；运动/声音要有相应时间段证据。
- 无改进证据时保留上一版。两次措辞局部修补无效转资产/配置/结构，不继续堆禁止词。

## 工具与验收

脚本在本技能 `scripts/`，数据路径取项目卡。工具和命令速查见 `references/tool-guide.md`。修改校验器后先跑仓库测试；同一已验证工具版本生产时运行目标稿检查即可，避免每张返修单重复全库测试。

退出码：0 检查通过，1 查出问题，2 没查成。`--only/--skip/--scenes` 等范围收窄必须披露。提示类先核实真误报，不把告警数直接当作品分。

## 参考文件

| 文件 | 触发问题 |
|:--|:--|
| `ai-video-preproduction/references/production-feedback.md` | 试制、产物对照、阶段验收与止损 |
| `references/tool-guide.md` | 调用现有解析/审计/迁移工具 |
| `references/delivery-format-v2.md` | 主稿交付与派生契约 |
| `references/delivery-protocol.md` | 交付总闸与成片取证 |
| `references/continuity-audit.md` | 人物/物/信息状态、轴线与接缝 |
| `references/cinematic-checklist.md` | 需要定位画面平/虚/缺/糙时逐项诊断 |
| `references/scene-space-fit.md` | 房间容量、景别与机位不相容 |
| `references/blocking-direction.md` | 站位、走位与人物关系缺乏动机 |
| `references/rendering-rules.md` | 有范围的生成失败经验与图文分工 |
| `references/shot-language.md` | 可执行的机位、构图、焦段和运镜 |
| `references/shot-grammar.md` | 镜序、对话覆盖与切点 |
| `references/script-to-shot.md` | 将叙述改成可见信息 |
| `references/dialogue-and-offscreen.md` | 台词、说话人与画外音 |
| `references/dialogue-deai-flavor.md` | 台词风格问题；有授权才改定稿台词 |
| `references/acting-motivation.md` | 表演目标、策略与听者反应 |
| `references/facs-micro-expression.md` | 特写/转折需要具体面部动作 |
| `references/film-texture-anti-slop.md` | 可读性成立后仍显廉价的质感问题 |
| `references/director-style-lock.md` | 用户要求统一导演风格与漂移核验 |
| `references/emotion-and-music.md` | 设计节奏、声音与配乐；曲线是代理指标 |
| `references/unit-aggregation.md` | 存量工作稿聚合为单元 |
| `references/unit-compression.md` | 预算超标与镜间配平 |
| `references/de-watering.md` | 无叙事作用的重复单元 |
| `references/model-feeding-templates.md` | 模型家族的语法与能力路由 |
| `references/seedance2-prompt-gates.md` | Seedance 投喂、素材引用与节点核对 |
| `references/prompt-recipes.md` | 宫格、首帧、三视图等明确配方需求 |

## 分工

`story-craft` 管故事；`ai-video-preproduction` 管项目与试制；`script-continuity` 管跨集状态；`combat-storyboard` 管攻防专项；`b-roll-prompt` 管口播信息画面。改技能由 `self-iteration` 固定案例验证，不因一份文档分高就全量叠加规则。
