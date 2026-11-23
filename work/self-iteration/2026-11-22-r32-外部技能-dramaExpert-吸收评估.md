# 自我迭代 2026-11-22（第 32 轮）

## 表头
上轮基线：81 分（Seedance 适配，2026-11-10）｜本轮新分：47 分（dramaExpert）｜Δ = -34｜新增知识点：0 条
依据：skills/self-iteration/references/domain-baselines.md §一；打分按 skills/self-iteration/references/scoring-rubric.md 五维。

## 一、检索范围
- 通道：本机语料（用户直接投喂 `D:\文件\技能\dramaExpert-skill.zip`，纯本地 zip，无联网）。
- 读取方式：python zipfile 直接打印到 stdout，未落盘任何外部文件。
- 失效通道：无（zip 纯本地，完整读取）。
- 审查通道：skills/self-iteration/references/vetting-protocol.md 四步。

## 二、候选与打分

| 候选 | ⭐ | 许可 | 安全 | 功能 | 密度 | 迭代 | 可用 | 综合 | 判定 |
|:--|:-:|:--|:--:|:--:|:--:|:--:|:--:|:--:|:--|
| dramaExpert-skill.zip | 本地 zip | 无 LICENSE（无许可） | 24 | 6 | 10 | 0 | 7 | 47 | 只记录 |

分档说明：
- 安全 24：纯 Markdown（SKILL.md + 4 references），无可执行文件，无外传/提权/混淆；但无 LICENSE，属「无许可」，按 vetting-protocol 第 1 步只能读思路，**一个字都不能抄**。
- 功能 6：同一领域（AI 视频提示词）本库已有 cinematic-storyboard-prompt + combat-storyboard + model-feeding-templates，覆盖更完整；dramaExpert 只是另一套写法。
- 密度 10：有结构（动作/机位/护栏/平台参数表），但多数为原则性表述，可直接照做的带依据判据极少。
- 迭代 0：一次性发布，无 CHANGELOG、无评测、无重验节奏。
- 可用性 7：纯 Markdown 可直接照读，但平台参数表（Seedance 2.5/2.0、JiMeng 3.0、Kling、Runway、generic）与本库 model-feeding-templates 的官方模版体系并非同一格式，需替换工具名/路径才能用。

## 三、吸收了什么
无。综合分 47 < 基线 81，未吸收任何判据；未新增任何文件；未改动 skills/*/references/。

## 四、没吸收什么、为什么（本节不许空）
1. 平台参数表（platforms.md）：本库 model-feeding-templates.md 已有 Seedance/H3 官方投喂模版，参数表属「同领域但只是写法不同」，不构成「缺的一整类能力」（功能 6）。
2. 动作判据（action.md）：本库 combat-storyboard 已有「出招三问/力学链/打击线终点=接触点/守方对位/三同一接触帧」，与之高度同构（密度 10，功能 6）。
3. 机位/构图判据（camera.md）：本库 cinematic-storyboard-prompt/references/shot-language.md、shot-grammar.md 已有更完整的运镜/构图判据（功能 6）。
4. 护栏判据（guard.md）：本库 rendering-rules.md、cinematic-checklist.md 已有内容安全/时长/场景规范类护栏，与之部分重合（密度 10）。
5. 许可限制：无 LICENSE，按 vetting-protocol 红线第 7 条的旁支（无许可且含可执行脚本才淘汰；这里无脚本，不淘汰，但禁止复制原文），导致即使有可用判据也不能照搬，只能读思路，进一步降低吸收价值。

## 五、自检
- 改动文件：docs/自我迭代表.md（新增行 5-2，主理人临时指令登记）；本报告文件（新建）。
- 未改动 skills/*/references/，故不跑 storyboard_lint.py（无判据变动）；不改 golden。
- 结构/层级/断链：仅主控表追加一行，不涉及判据文件，无断链风险。

## 六、下一轮候选池
无（本轮为主理人临时指令，单候选评估完毕；常规通道搜索不在本轮范围）。
