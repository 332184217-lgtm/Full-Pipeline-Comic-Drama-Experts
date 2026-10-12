# GitHub 同类技能学习报告

> 日期：2026-10-12 ｜ 方法：`gh` CLI 检索 + 抓取原文精读 → 与本地 12 个技能对比 → 提炼可迁移知识 → 落地优化
> 本报告记录「找到什么 / 学到什么 / 改了什么 / 没采纳什么」。

---

## 一、检索范围

用 `gh search repos` 按主题检索（claude skills / storyboard / shot list / video production / prompt engineering / localization / book distillation），并从 `anthropics/skills` 官方仓库拉取对照样本。重点精读 4 份同类技能原文。

## 二、找到的同类技能

| 仓库 | ⭐ | 与本地哪个技能同类 | 精读结论 |
|:--|:-:|:--|:--|
| **`anthropics/skills`** | 180k | `skill-creator`、`impeccable`(frontend-design) | 官方权威。其 `skill-creator`（485 行 + eval 闭环 + agents + scripts）**远丰富于本地**（76 行）；`frontend-design`（71 行）**比本地 `impeccable`（187 行 + 30 references）薄** |
| **`phileiny/h3-storyboard-skill`** | 176 | `cinematic-storyboard-prompt` / `ai-video-preproduction` | ⭐**最高价值**。1990 行、繁体、MiniMax H3 专属，但**每条规则都带实测证据**（日期/样本/PSNR）。分镜与表演的"模型物理限制"归纳，本地完全没有 |
| **`aicontentskills/ai-video-storyboard-skill`** | 64 | 同上 | 通用短视频分镜规划。有**平台节奏表 / 视觉主题块 / 模型无关原则 / Why-this-works**，但**其 SKILL.md 里列的 4 个 references 在仓库中不存在**——完整度不如本地 |
| **`macrochen/video-storyboard-skill`** | 2 | 同上 | 49 行，"沐阳 15s 万能公式"。**强依赖 macOS `pbcopy`**，平台绑定，参考价值有限 |
| `noahnan-max/reading-pipeline` | 6 | `cangjie-skill` | 5 层拆书流水线 + 15 references，结构完整。**本轮未深挖**，可作后续 |
| `haowjy/creative-writing-skills` | 512 | 剧本/写作相关 | 含 hooks / commands / CI，工程化程度高。**本轮未深挖** |
| `BehiSecc` / `ComposioHQ` / `travisvn` / `alirezarezvani` 等 awesome 合集 | 10k–77k | 索引 | 用于发现候选，本身不是技能 |

## 三、逐项对比：它们强在哪、弱在哪

### 3.1 h3-storyboard（本地最该学的）
- **强**：全部结论**带实测证据**（"2026-09-19，同一颗镜头只改景别"、"PSNR 42→23"、"8 颗 4 份提示词 × 2 seed"）；明确区分**已验证 / partly / 系统级限制**；直面"模型做不到什么"，而不是只讲"怎么写更好看"。
- **弱**：绑定 MiniMax H3；`<d>` 标签、ComfyUI 参数等专属细节不可迁移；繁中、术语未统一。
- **本地差距**：本地 `cinematic` 有"运镜必须可执行""禁止心理描写"，但**没有"模型物理限制"这一层**——例如"不要拍接触驱动的因果""尺寸讲裁切关系不讲分数""机位优先于表情""空间只能在图里定"。

### 3.2 ai-video-storyboard-skill
- **强**：平台节奏表（按时长定镜数）；**"视觉主题块"**（先锁一致性再写每镜）；**模型无关**提示词原则；输出带 **"Why this works"** 创作说明 + 后期清单。
- **弱**：只讲结构不讲镜头语法；references 缺失；面向广告/口播，非连载剧情。
- **本地差距**：本地有漫剧量化基准，但**缺通用短视频平台节奏表**；有"调性文档"但**没有"视觉主题块"这种交付形态**；输出**没有"Why this works"**。

### 3.3 anthropics/skill-creator
- **强**：`description` 作为**主触发机制** + "**pushy description**"对抗欠触发；**渐进式披露**（<500 行、>300 行加 TOC、按领域分文件）；**无意外原则**；写作风格（解释 why 而非堆 MUST）；完整 eval 闭环（with/without 对照 → 量化断言 → benchmark → viewer → 迭代）。
- **弱**：eval 闭环依赖其自带 scripts / agents / eval-viewer，本地没有。
- **本地差距**：本地 `skill-creator` 只有"Concise / Anatomy / Progressive Disclosure（一句话）/ 6 步流程"，**缺上述全部原则**。

### 3.4 anthropics/frontend-design vs 本地 impeccable
- 本地 `impeccable`（187 行 + 30 references）**比官方 71 行更厚**，且带"AI Slop Test"。→ **无需向官方对齐**，本地反而更完整。

## 四、提炼出的可迁移知识

| # | 知识点 | 来源 | 已落到本地哪里 |
|:-:|:--|:--|:--|
| 1 | **构图优先**：先问"这镜要达成什么"→ 定构图 → 最后写内容 | h3 | aivp `04-storyboard.md` 核心原则 0；cinematic `rendering-rules.md` §1 |
| 2 | **一镜一拍**（表情节拍 ≤2–3/镜，拆 2–3 秒短镜）+ **大肢体动作例外** | h3 | `rendering-rules.md` §2（作为 aivp"单镜头单任务"的实证依据与例外） |
| 3 | **不拍接触/碰撞/液体量**：拍"不拍那一刻"，量写死界线 | h3 | `rendering-rules.md` §3 |
| 4 | **动作主词=做动作的身体部位** + "距离恒为零" | h3 | `rendering-rules.md` §4 |
| 5 | **尺寸讲裁切关系**，不写分数/单位；俯视角会拆掉角色 | h3 | `rendering-rules.md` §5 |
| 6 | **形状比例交给参考图**（空白版参考图；不喂有内容的图） | h3 | `rendering-rules.md` §6 |
| 7 | **表演读不读得到先看镜头够不够近**（脸≥1/3 画面高）；框被"必须容纳什么"撑开 | h3 | `rendering-rules.md` §7 |
| 8 | **先决定机位再写表情**；角色在看的不能在背后；群众建立一次就好 | h3 | `rendering-rules.md` §8 |
| 9 | **空间靠图定**：左右位置/轴线改不动，只能重做场景图；平面图→3D 灰模→图像模型 | h3 | `rendering-rules.md` §9 |
| 10 | **多人：同框只交代关系，台词一律单人正反打** | h3 | `rendering-rules.md` §10；aivp `creation-library.md` §13 铁律 |
| 11 | **跨镜头同一个人：宣告没用，每颗重新供给** | h3 | `rendering-rules.md` §11 |
| 12 | **平台节奏表**（按时长定镜数） | ai-video-storyboard | cinematic `prompt-recipes.md` §9.1 |
| 13 | **视觉主题块**（先锁一致性再写每镜） | ai-video-storyboard | `prompt-recipes.md` §9.2 |
| 14 | **模型无关提示词** + 输出带 **"Why this works"** + 后期清单 | ai-video-storyboard | `prompt-recipes.md` §9.3–9.5 |
| 15 | **pushy description / 渐进式披露 / 无意外原则 / 写作风格 / 测试迭代** | anthropics skill-creator | `skill-creator/SKILL.md`（0.1.0 → 0.2.0） |

## 五、已落地的优化（清单）

**cinematic-storyboard-prompt**
- 🆕 `references/rendering-rules.md`——生成端实证规则（11 节 + 写法通病速查表）。
- ✏️ `references/prompt-recipes.md`——新增 §9「整片规划与输出形态」。
- ✏️ `SKILL.md`——参考文件表纳入 rendering-rules；优化流程新增第 3.5 步「过一遍生成端限制」。

**ai-video-preproduction**
- ✏️ `references/04-storyboard.md`——新增核心原则 0「构图优先（顺序铁律）」；延伸参考补 rendering-rules。
- ✏️ `references/creation-library.md` §13——补「同框只交代关系、台词一律单人正反打」铁律。

**skill-creator**（用户级）
- ✏️ `SKILL.md` 扩写（0.1.0 → 0.2.0）：pushy description、渐进式披露细化、写作风格、无意外原则、测试与迭代。改动前已存快照 `skill-creator_snapshot-2026-10-12.zip`。

## 六、去重说明

- h3 的"一镜一拍"**不另立平行规则**，而是作为 aivp"单镜头单任务"的**实证依据 + 例外（大肢体动作）**并入，避免同一约束两处表述。
- "视觉主题块"与本地已有的"色彩基调 / 调性文档"**合并**到 `prompt-recipes.md` §9.2（说明它是"交付形态"，权威内容仍指向 aivp 的调性资产），不重复定义。
- "多人同框只交代关系"与本地"多人做减法 / 三人对话改两人+反应"**合并为一条铁律**，不并列。

## 七、未采纳 / 待定

| 项 | 原因 |
|:--|:--|
| h3 的 `<d>` 标签、ComfyUI/采样参数、逐条 PSNR 实验细节 | 模型专属，不可迁移；只保留结论与证据强度 |
| `macrochen/video-storyboard-skill` 的 `pbcopy` 流程 | 强绑 macOS，本地为 Windows |
| `ai-video-storyboard-skill` 的 4 个 references | 仓库中**不存在**，无内容可学 |
| anthropics `skill-creator` 的 eval-viewer / agents / scripts | 依赖其自带 Python 与子代理，本地版本没有；只采纳方法论 |
| `reading-pipeline`（拆书）vs `cangjie-skill` | 结构完整，**本轮未深挖**，建议作下一轮 |
| `haowjy/creative-writing-skills` | 工程化（hooks/CI）值得看，**本轮未深挖** |
| 向官方 `frontend-design` 对齐 `impeccable` | 本地版本**更厚**，无需对齐 |
