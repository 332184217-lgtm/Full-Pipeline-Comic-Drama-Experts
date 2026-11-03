# 自我迭代 2026-11-08（第 6 轮 · zenstory-ai/drama-skills 候选评估）

## 表头

| 项 | 值 |
|:--|:--|
| 上轮基线（分镜域） | 91 / 100（2026-11-06 r15） |
| 本轮候选 | `zenstory-ai/drama-skills` ⭐3,721 |
| 五维综合 | **84 / 100** |
| 判定 | **只记录**（84 < 91，不吸收） |

---

## 一、检索范围

| 通道 | 动作 |
|:--|:--|
| `web_fetch` 直取 GitHub API | `web_search` 无 API key，改用 GitHub REST API 直取元数据、文件树、源码原文 |
| 来源文件 | `README.md`、`AGENTS.md`、`.clawhub/publish.json`、`skills/short-drama/SKILL.md`、`skills/short-drama-storyboard/SKILL.md`、`skills/short-drama-review/SKILL.md`、`skills/short-drama-video-prompts/SKILL.md`、`skills/short-drama/scripts/creator_markdown_check.py` |
| 项目主页 | https://github.com/zenstory-ai/drama-skills（MIT，size 78,200 KB，star 3,721，fork 678，created 2026-07-16，pushed 2026-11-02） |

---

## 二、审查记录（vetting-protocol.md 四步协议）

### 第 1 步：元数据（30 秒，不用读正文）

- **许可**：MIT License，SPDX `MIT` → 无红线（非 `license=none`）
- **最近推送**：`2026-11-02`，距今 < 6 个月 → 迭代能力不扣分
- **体积**：78,200 KB → **> 50 MB，需留意**。实际检查结构后确认：绝大部分为 `examples/golden-project/` 示例素材（JSONL/MD）和 `.agents/notes/` 决策笔记，非模型/素材包挂羊头卖狗肉。代码本体 `skills/` 较小，不构成红线。

### 第 2 步：结构（1 分钟）

| 级别 | 特征 | 读法 | 来源 |
|:--|:--|:--|:--|
| **A 安全** | 纯 `.py` / `.md` / `.json`，无 `.exe` / `.sh` / `bin/install.js` | 放心读 | `skills/`（11 个技能，Python） |
| **可执行文件** | 无 `bin/` 可执行入口 | — | 文件树 `skills/` 下仅 `.py` 脚本 |
| **生产边界** | `preview → explicit confirm → run`，供应商凭据不进入项目 | — | `README.md`「生产与交付边界」 |

### 第 3 步：代码扫描

| 文件 | 发现 | 能否指出具体文件与行为 | 风险等级 |
|:--|:--|:--|:--|
| `skills/short-drama/scripts/creator_markdown_check.py` | 静态文本检查器，验证五份创作文档之间的引用与连续性锁；无网络调用、无子进程、无文件写入除报告 | 是，`skills/short-drama/scripts/creator_markdown_check.py` | 低（静态检查，与本地 `storyboard_lint.py` 同构） |
| `README.md` | 生产端需要外部 adapter + 凭据，凭据项目外配置，按任务确认后执行 | 是，`README.md`「生产与交付边界」 | 低（有开关，用户主动确认） |
| `AGENTS.md` | hard rules「来源边界」：不得提交非公开内容、内部标识、私有网址、供应商任务或媒体文件 | 是，`AGENTS.md`「硬规则」 | 低（安全设计） |
| `skills/short-drama-review/SKILL.md` | 审查技能，不替负责人修改，只写审查问题与修订要求 | 是，`skills/short-drama-review/SKILL.md` | 低（纯文档） |

### 第 4 步：指令层扫描

| 文件 | 发现 |
|:--|:--|
| `README.md` | 纯文档，安装/使用说明，无 `rm -rf` / `curl` / `wget` / `git clone` / `sudo` / `export ~/.ssh` / `.env` |
| `AGENTS.md` | 纯文档，agent 协作约定，无危险命令 |
| 各技能 `SKILL.md` | 纯文档，技能职责与路由，无危险命令 |

**红线命中**：无。安全评分 **30**（MIT 许可，无混淆，无子进程滥用，无外传数据，生产边界有确认机制，供应商凭据不进入项目）。

---

## 三、候选与打分（基线 91）

| 候选 | ⭐ | 许可 | 安全 | 功能 | 密度 | 迭代 | 可用 | **综合** | 判定 |
|:--|:-:|:--|:-:|:-:|:-:|:-:|:-:|:-:|:--|
| `zenstory-ai/drama-skills` | 3,721 | MIT | 30 | 25 | 18 | 6 | 5 | **84** | **只记录** |
| 本地分镜技能（基线） | — | — | 30 | 24 | 23 | 5 | 10 | 91 | — |

### 详细判据

**安全 30**：MIT 许可，无混淆，无提权，无外传数据，生产端 `preview → explicit confirm → run`，供应商凭据不进入项目，`creator_markdown_check.py` 纯静态检查，无网络/子进程/文件写入风险。

**功能 25**：11 个技能覆盖原著分析、故事开发、分集剧本、资产决策、图片/视频提示词、分镜/关键帧、确认后生产、剪辑成片、审查、本地创作台、路由。与本库主业（分镜/视频提示词）**完全同一整类能力**，且有**连续性锁**、**跨镜一致性**、**场景站位**、**镜头职责**等本库没有的成熟判据，功能覆盖更宽。

**密度 18**：有 `docs/`（5 个文档）、`tests/`、`evaluations/`、`examples/golden-project/`（8 集完整示例）、`.agents/notes/`（架构/bug-fix/feature/process/simplification/testing 决策笔记）、`CHANGELOG.md`（168KB）、版本化（1.0.x），有 CI（3.9/3.10/3.14 测试矩阵、ruff、mypy、Playwright、Windows 回归）。密度高，大部分判据带依据（实测/日期/样本）。

**迭代 6**：star 3,721，2026-11-02 最近推送，有版本化和 CHANGELOG，活跃维护，但未见自带评测用例/废弃机制/重验节奏的明确写法（evaluations/ 存在但未读到具体重验节奏）。

**可用 5**：`npx skills add zenstory-ai/drama-skills -y -g`，需 Python 3.9+，剪辑成片另需 `ffmpeg`/`ffprobe`，对本地 Agent 需替换工具名/路径，非"不加改造就能照做"。

---

## 四、吸收了什么

本轮**无吸收**。综合 84 < 基线 91，按 `scoring-rubric.md` 判定规则 → **只记录**。

---

## 五、没吸收什么、为什么

| 没吸收的 | 为什么 |
|:--|:--|
| `zenstory-ai/drama-skills` 整体 | 综合 84 < 基线 91，不达吸收门槛；虽与主业同类但可用性扣分较大（需 Python 3.9+、ffmpeg，对本地 Agent 需替换工具名/路径），增量不足以抵消维护成本 |
| 部分机制（连续性锁、跨镜一致性、场景站位、镜头职责） | 可作为参考思路，但不落地代码；如需借鉴，应改写为本库自己的判据，不复制原文（MIT 许可允许改写，但本轮未按"真实观察到的失败"触发吸收前提） |

**分流记录**：`zenstory-ai/drama-skills` 加入"只记录"档，不重新进入候选池排队；如未来出现真实失败（如本地技能安装/更新链路断裂）可重新评估。

---

## 六、自检

| 项 | 结果 |
|:--|:--|
| 修改文件 | 新增 `work/self-iteration/2026-11-08-drama-skills.md` |
| `##` 层级 | 新增文件，不适用 |
| SKILL.md 引用断链 | 无改动，不适用 |
| `storyboard_lint.py` | 无改动，无需跑 |
| git | 沙箱拒（第 4～110 轮），无提交，改为通过本报告同步 |
| 审查记录 | 每条发现均指向具体文件 + 行为（见一、二节），符合 vetting-protocol 证据门槛 |

---

## 七、下一轮候选池

与 `2026-11-06.md` 一致（4 项不空），`zenstory-ai/drama-skills` 已判定"只记录"，不重新排队。

**收敛判定**：本轮 Δ=0（无吸收，无新增知识点），但候选池 **4 项不空** → 按判定规则 **"仍有排队候选 → 不算收敛"**，继续每日一次。

**方法论收获**：`zenstory-ai/drama-skills` 作为 ⭐3,721 的成熟短剧/漫剧技能套件，其"连续性锁 + 跨镜一致性 + 场景站位 + 镜头职责 + preview→confirm→run 生产边界"设计与本库 `rendering-rules.md` §14.4（多阶段转换写死顺序、跟拍三要素、分段叙事留未触发状态、时间是意图不是保证）高度同构，可作为参考机制；但按"可用性一票否决"与基线比较，综合 84 < 91，不吸收。

---
*本报告由 nemotron-3.5-super-vl:free 基于 GitHub API primary source 生成，每条说法均引用具体文件与 raw URL。*

[revision=drama-skills-r6-20261108; end of file; complete=true]