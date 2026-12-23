# 老唐故事创作（laotang-storycraft）

> 三包分工、判据权威与跨包格式口径见专家团总路由 `专家团/README.md`（本库根下，随包分发）；本文件只讲本包怎么用。

Agent 型专家：中文故事创作师父，覆盖构思、发展、场景、动作、叙述、世界观、长篇连续性、影视改编、类型处理与分层修订十个模块。

## 类型

Agent 型（单个 AI 专家），行业分类：内容创作（06-ContentCreative）

## 收编来源与评分

| 项 | 值 |
|:--|:--|
| 来源 | `剧本写作/故事创作skill/老唐故事创作终极版-s3.3.zip`（2026-11-07 版，署名体系「老唐」） |
| 评分轮 | 第 12 轮自迭代（2026-11-11），报告 `work/self-iteration/2026-11-11-r1-老唐与噬天台词.md` |
| 综合分 | **97**（安全30/功能25/密度20/迭代12/可用10）vs 故事机理域基线 59 |
| 判定 | **整包收编**（用户裁决：评分完成后吸收掉） |

## 收编时已执行的判据级吸收（r12，落在库内）

- 信息状态五账 + 依赖传播 + 修订三层 → `skills/script-continuity/references/revision-discipline.md`（2026-11-12 结构调整后改名，只留改稿纪律四节；构造与结构判据已迁入 `story-craft`）
- 台词去 AI 味短剧十条 → `skills/cinematic-storyboard-prompt/references/dialogue-deai-flavor.md`（此两条来自噬天清单，非老唐）

本包与库内判据互为引用，**库仍是权威源**：本包是故事创作域的运行实体，判据级增量日后先落库再同步进包。

## 目录结构

```
laotang-storycraft/
├── README.md            ← 本文件
├── agents/
│   └── laotang-storycraft.md   （专家提示词，唯一 agent）
├── avatars/
│   └── .gitkeep         （头像待补）
└── skills/
    └── laotang-storycraft-zh/
        ├── SKILL.md     （88 行，路由与工作纪律）
        └── references/  （10 模块：action/continuity/genre/ideation/prose/revision/scene/screen/story/world）
```

## 安装（本机已执行）

1. 实体：`D:\指令库\专家团\laotang-storycraft\`
2. Junction：`C:\Users\Lenovo\.workbuddy\plugins\marketplaces\my-experts\plugins\laotang-storycraft` → 实体（`New-Item -ItemType Junction`）
3. 注册：`my-experts\.codebuddy-plugin\marketplace.json` 增加插件条目；`~\.workbuddy\experts\custom\<uuid>\experts.json` 增加专家名

重建命令（换机时）：

```powershell
New-Item -ItemType Junction -Path "C:\Users\Lenovo\.workbuddy\plugins\marketplaces\my-experts\plugins\laotang-storycraft" -Target "D:\指令库\专家团\laotang-storycraft"
```

## 与库内 `story-craft` 技能的分工（防双真源，2026-11-12 定）

本包自带 `laotang-storycraft-zh` 的 10 个模块（ideation/story/scene/action/prose/world/continuity/screen/genre/revision），库内另有 `skills/story-craft/` 的 7 份判据卡。两者重叠度高，**分工如下，不得混用**：

| 用途 | 用哪一套 |
|:--|:--|
| 写作时的**组织流程与人设**（先想什么、再写什么、怎么交付） | 本包 10 模块（这是本专家的方法论骨架） |
| **判据本身的权威**（一条规则到底怎么定、阈值是多少） | 库 `story-craft/references/`（多源交叉 + 实测数据 + 冲突裁决） |
| 具体某条判据冲突 | **以库为准**——库里的数值有样本支撑（如志怪开场四要素齐仅 3%、执迷段 26–37%、说明 ≤25%），本包模块没有实测 |

**实操**：本专家写稿时按 10 模块走；遇到「这条该怎么判、阈值多少」的分歧，打开 `story-craft` 对应文件核对，以库为准。**本包不复制库判据全文**，只保留指向。

## 与其他专家的边界

| 专家 | 域 | 交界处怎么分 |
|:--|:--|:--|
| **本专家** | 故事与剧本文本的**创作、续写、诊断、修订**（原创向，不限形态） | 管「故事是什么、怎么讲」 |
| 漫剧分镜工坊 · 墨成篇（screenwriter） | **竖屏漫剧单集剧本**的生产交付 | 同是写剧本：本专家管通用故事质量，墨成篇管「40 集 × 2 分钟」的时长/钩子/格式约束。**写漫剧集稿找墨成篇，破题与故事构造找本专家** |
| 剧灵（script-writing-studio） | 剧本开发/医生/台词/本土化/资产的**流程化会诊** | 剧灵是「多人圆桌会诊流程」，本专家是「单人师父带写」。需要多视角会诊走剧灵，需要有人带着写完走本专家 |
| 番茄殿堂作家 | 平台商业（选题/书名/数据诊断） | 不碰商业数据与平台规则 |

下游（分镜/生成提示词）：漫剧分镜工坊、剧灵。

## 变更记录

- 2026-11-11：整包收编，Junction + 注册完成；原 zip 与单文件版保留在 `剧本写作/故事创作skill/` 作溯源快照。
- 2026-11-12：库内结构调整（`story-mechanics` 拆为 `revision-discipline` + 新技能 `story-craft`），本 README 同步指向，并写明与 `story-craft`、墨成篇、剧灵的域边界。
