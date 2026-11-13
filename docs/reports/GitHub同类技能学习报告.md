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

---

# 第二轮（2026-10-12 续）：拆书 / 安全审查 / 翻译审校

## 八、本轮检索到的同类

| 仓库 | ⭐ | 对标本地 | 精读结论 |
|:--|:-:|:--|:--|
| **`cloudflare/security-audit-skill`** | 28.5k | `skill-vetter` | ⭐**最高价值**。15 份域参考 + 校验器 + 报告 schema。核心是**证据门槛与严重度纪律**——"没有具体受影响主体/资源/结果的候选不算发现" |
| **`LRJ347/multi-book-distillation-framework`** | 0 | `cangjie-skill` | 多书融合蒸馏（MBDF-FLV）。与本地 `cangjie-skill` **同源**（其 SKILL.md 明写"单本书→用 cangjie-skill"）。补：多书交叉、V-CONFLICT 冲突裁决、四层验证、Evidence Ledger、失败模式枚举、作者权重先验/后验分离 |
| `noahnan-max/reading-pipeline` | 6 | `cangjie-skill` | 5 层拆书流水线 + 15 references，结构完整。**本轮未深挖** |
| `yevgavrikov/claude-skill-translation-review` | 1 | `translation-localize` | ⭐思路极好：**"本地化 bug 大多不是文笔，是数字/单位/占位符被改了——先机器穷举，再人工读"**。两阶段审校 + MQM + 后果排序 |
| Android / 后端 / GitHub | — | `android-native-dev` / `fullstack-dev` / `github` | **未找到技能级对标**（检索结果全是应用与课程，非 agent skill） |

## 九、本轮学到的 + 已落地

**`skill-vetter`（1.0.0 → 1.1.0）** — 学自 `cloudflare/security-audit-skill`
- **两种工作方式**：默认只做指导（回答问题/聚焦审查），仅当用户明确要求"完整审查/出报告"才跑完整流程并建文件；两者皆可时先问一个聚焦问题。
- **证据门槛**：一个发现必须有具体的 低信任方 → 输入 → 应生效的控制 → 被跨越的边界 → 受影响资源 → 可观察后果；**不把"缺失最佳实践/猜测运行时行为/通用崩溃/自伤/清单偏离"升级为安全问题**。
- **确定性 ≠ 严重度**：只有已核实项给严重度；存疑项标"需核实"、不给严重度；附**严重度锚点**与高/中判别式。
- **最小有效修复**：指出必须保证的不变量 + 最窄改动 + 回归测试。
- **反模式清单**（9 条，改写为技能审查语境）。

**`cangjie-skill`（1.0.0 → 1.1.0）** — 学自 `MBDF-FLV`
- **核心不变量**（原子性/可追溯/可验证 + 阈值 SSOT/Routing-Evidence 分离/用户参与/终止条件 max_rounds=3）。
- **阶段 2.5 冲突裁决**：表面冲突统一｜条件冲突加适用条件｜真冲突保留 competing skills｜无法裁决降级候选。
- **证据账本**（每 skill 一份 EVIDENCE_LEDGER）+ 语义不变量保真（压缩损失必查）。
- **已知失败模式**（过度细分/过度聚合/漏核心议题/常识包装/照搬译本/凭记忆拆书）。
- **作者权重先验/后验分离**。

**`translation-localize`（1.0.0 → 1.1.0）** — 学自 `translation-review`
- **两阶段审校法（确定性优先）**：阶段一机器穷举（键位/占位符/标记对齐、数字剥标点后比、非拉丁正文里的拉丁单位、未翻译副本、长度异常）；阶段二人工读"按后果排序"后的剩余批次，用 **MQM** 出错误清单而非分数。
- **纪律**：绝不报告"整个语言没问题"；数字是数据；不静默重写；不确定标"需母语者"；阶段一发现不是意见；引用 token 不本地化。
- **批量替换前后都跑 + 占位符哨兵保护**（真实案例：把 `mm`→`мм` 的正则也改了占位符 `{mm}`）。
- **两类扫描互补**（语言文件 vs 源码硬编码）。

## 十、本轮未采纳 / 待定

| 项 | 原因 |
|:--|:--|
| `cloudflare/security-audit-skill` 的六阶段完整流程、写隔离、沙箱、coverage ledger、校验器 | 面向**代码库安全审计**，与"安装前审查技能"的场景不匹配；只采纳证据与严重度纪律 |
| `MBDF-FLV` 的多书交叉硬门槛（MB 独立链 ≥2）与四层验证阈值 | 本地 `cangjie-skill` 是**单本**拆书，多书门槛不适用；只采纳冲突裁决/证据账本/失败模式 |
| `reading-pipeline` 的 5 层流水线 | 与 cangjie 的阶段划分高度重叠，且本地已有 RIA-TV++；**未深挖** |
| `translation-review` 的 `extract.py` | 面向 ARB/JS i18n 文件格式，与本地 `l10n.py` 场景不同；只采纳方法论 |
| Android / 后端 / GitHub 的对标 | **不存在技能级对标**，无内容可学 |

---

# 第三轮（2026-10-12 续2）：拆书深挖 / 提示词工程

## 十一、本轮检索到的同类

| 仓库 | ⭐ | 对标本地 | 精读结论 |
|:--|:-:|:--|:--|
| **`noahnan-max/reading-pipeline`** | 6 | `cangjie-skill` | 5 层拆书流水线（L0 抽取 → L1 RQ 匹配 → L2 单书 → L3 概念聚合 → L3.5 跨书综合 → L4 skill）+ 10 条硬规则 + 质量红线。**RQ 门槛、差异化价值、5 类合并标签、别名纪律**是本地缺的 |
| **`treylom/prompt-engineering-skills`** | 184 | `prompt-engineering-expert` | 韩文，覆盖模型专属策略 / 图像视频 / 研究事实核查 / 幻灯片 / **专家域启动** / **Context Engineering**。模型版本专属部分剔除后，**"专家直接指名"与"单词 5 角色"**可迁移 |
| `White-Wolf-dv/Natural-Writing-Skills-Claude` | 9 | — | 让 AI 文字读起来像人写的。**本地无对应写作技能**，未采纳 |
| `SFETNI/Scientific-Writing-Skills` | 7 | — | 学术手稿人机协同质检。本地无对应技能，未采纳 |
| Android / 后端 / 视频生成 | — | — | 仍未找到技能级对标 |

## 十二、本轮学到的 + 已落地

**`cangjie-skill`（1.1.0 → 1.2.0）** — 学自 `reading-pipeline`
- **RQ 门槛**：开拆前先定"这本书要回答什么问题"，**没有聚焦问题就不开拆**（无目的阅读是最常见的失败模式）。
- **差异化价值**：同领域已拆过书时，做正面对比（这本多给了什么）；**禁止"经典/全面/深刻"这类空话**。
- **建新前先搜 + 5 类合并标签**：命中已有 skill 就**合并而非分叉**，用 `SUPPORTS / REFINES / CONTRADICTS / NEW-子面向 / NEW-新概念` 标注本次贡献；`CONTRADICTS` 触发人工复核，不得静默覆盖。
- **别名纪律**：每个概念补齐中英别名——**每一次别名遗漏都是未来的一次分叉**。
- **质量红线 +2**：必须有非空边界段（空边界 = 书摘不是方法论）；必须有差异化价值说明。
- **调用惯例 +1**：不转述引用（转述引入漂移）。

**`prompt-engineering-expert`** — 学自 `treylom/prompt-engineering-skills`
- 🆕 `docs/PROMPT-CRAFT.md`：
  - **单词的 5 种角色**（范围指定 / 目的固定 / 格式强制 / 错误禁止 / 行为指定）+ 逐条自检模板
  - **6 个禁词**（你看着办 / 干净点 / 大概 / 详细点 / 完美地 / 适量）→ **核心：不要修形容词，要加条件**
  - **专家直接指名**：MoE 路由信号 = 专家名 + 专业术语 + 框架名；在 `<role>` 里**设定为专家本人**（而非"精通 X 的专家"），附 5 个领域的 role 示例
  - **质量收敛循环**：一次成型是最贵的习惯；只改导致失败的那一处
- SKILL.md 与 GUIDE.md 已接入该文档。

## 十三、本轮未采纳

| 项 | 原因 |
|:--|:--|
| `reading-pipeline` 的 `config.yaml` / vault 路径 / Obsidian 指针卡 / 季度重蒸馏 | 绑定其自建知识库结构，与本地"单本拆书产出 skill 包"的形态不同；只采纳方法论 |
| `reading-pipeline` 的 L3/L3.5 概念聚合与跨书综合 | 本地 `cangjie-skill` 是**单本**拆书，跨书部分由 `MBDF-FLV` 那一路覆盖 |
| `treylom` 的模型版本专属内容（GPT-6 / Opus 5.5 / Gemini 3.1 差异、图像/视频/幻灯片分册） | 版本化太快，且多数与本地技能无关 |
| `Natural-Writing-Skills` / `Scientific-Writing-Skills` | 本地无对应技能；如需可另建 |

---

# 第四轮（2026-10-12 续3）：把方法论用起来 + 补齐缺口

## 十四、方向①：用升级后的 `skill-vetter` 1.1.0 真跑一遍审查

**动机**：前三轮从 8 个 GitHub 仓库吸收了内容，却**从未审查过来源**——这本身就是一个漏洞。

**产出**：`技能来源审查报告.md`（按 skill-vetter 的四步协议 + 证据门槛 + 严重度纪律）。

| 源技能 | ⭐ | 许可 | 判定 |
|:--|:-:|:--|:--|
| `phileiny/h3-storyboard-skill` | 176 | MIT | ✅ 安全（纯 Markdown） |
| `cloudflare/security-audit-skill` | 28582 | MIT | ✅ 安全（脚本纯 `fs/path/util`） |
| `treylom/prompt-engineering-skills` | 184 | NOASSERTION | ⚠️ 文档安全；**hook 需知悉**（deny-only 的 `PreToolUse:Bash` 钩子，全局拦截） |
| `noahnan-max/reading-pipeline` | 6 | MIT | ✅ 安全（会调 `docling/pandoc/pdftotext`） |
| `yevgavrikov/claude-skill-translation-review` | 1 | MIT | ✅ 安全（`extract.py` 纯 stdlib，零危险模式） |
| `LRJ347/multi-book-distillation-framework` | 0 | MIT | ⚠️ 根目录文档安全；**`plugins/` 中风险**（`fs.rmSync(recursive)` + 符号链接到 `DSH_CHECKOUT`） |
| `aicontentskills/ai-video-storyboard-skill` | 64 | **无** | ✅ 内容安全（无许可 → 只取通用做法，不复制原文） |
| `macrochen/video-storyboard-skill` | 2 | **无** | ⚠️ **指令层要求执行 shell**（`run_shell_command`+`pbcopy`，强绑 macOS）→ 未采纳 |

**结论**：8 个来源**均未发现**外传数据、凭证索取、读取 `~/.ssh`/`MEMORY.md`、混淆代码、提权。两处需注意的部分（treylom 的 `hooks/`、MBDF 的 `plugins/`）**我们都没有采纳** → 无暴露。

**两条新的长期约定**：
1. 只从开源技能取**文档与根目录方法**，不取 `plugins/`、`hooks/`、`scripts/` 等**可执行子树**——除非单独审查。
2. **采纳前先查 LICENSE**；无许可的仓库只取"通用做法"，不复制原文。

## 十五、方向②：新建写作技能（补齐缺口）

**动机**：本地 12 个技能里**没有"写作"技能**，而检索显示这类技能在 GitHub 上很成熟。

**学自**：`White-Wolf-dv/Natural-Writing-Skills-Claude`（⭐9，基于维基百科"AI 写作迹象"社区指南；8 种语言，**无中文**）与 `SFETNI/Scientific-Writing-Skills`（⭐7，`ANTI_AI_WRITING_STYLE.md` 6 类词表）。

**产出**：🆕 `~/.workbuddy-ai/skills/natural-writing/`
- `SKILL.md` — 九类 AI 味模式（空洞形容 / 重复总结 / 僵化结构 / 滥用列表 / 模糊归因 / "不是X而是Y" / 过渡词过载 / 无端拔高 / 残留聊天腔）+ **语域混搭**（书卷气+口语）+ 句长变化 + 12 项自检 + 边界（不用于欺骗性规避检测、不故意引入错误）
- `references/ai-tells-zh.md` — **中文 AI 味词表**（8 类，逐条给替代写法 + 改前改后对照）← 上游**没有中文版**，这是本地新增
- `references/ai-tells-en.md` — 英文 AI 味词表（6 类）

**本地技能数：12 → 13。**
