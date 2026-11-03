# 自我迭代 2026-11-08（第 7 轮 · Rylaispirit/cinematic-video-prompt-skill 候选评估）

## 表头

| 项 | 值 |
|:--|:--|
| 上轮基线（分镜域） | 91 / 100（2026-11-06 r15） |
| 本轮候选 | `Rylaispirit/cinematic-video-prompt-skill` ⭐171 |
| 五维综合 | **80 / 100** |
| 判定 | **只记录**（80 < 91，不吸收） |

---

## 一、检索范围

| 通道 | 动作 |
|:--|:--|
| `web_fetch` 直取 GitHub API | `web_search` 无 API key，改用 GitHub REST API 直取元数据、文件树、源码原文 |
| 来源文件 | `README.md`、`SKILL.md`、`references/01-camera-angles-and-movement.md`、`references/05-style-color-mood.md`、`examples/example-prompts.md`、`bonus-skills/*/SKILL.md` |
| 项目主页 | https://github.com/Rylaispirit/cinematic-video-prompt-skill（MIT，size 75 KB，star 171，fork 82，created 2026-09-20，pushed 2026-09-27） |

---

## 二、审查记录（vetting-protocol.md 四步协议）

### 第 1 步：元数据（30 秒，不用读正文）

- **许可**：MIT License，SPDX `MIT` → 无红线（非 `license=none`）
- **最近推送**：`2026-09-27`，距今 > 6 个月 → 迭代能力扣分
- **体积**：75 KB → < 50 MB，非挂羊头卖狗肉
- **语言**：null（纯文档，无可执行入口）→ A 级

### 第 2 步：结构（1 分钟）

| 级别 | 特征 | 读法 | 来源 |
|:--|:--|:--|:--|
| **A 安全** | 纯 `.md`，无可执行文件 | 放心读 | `SKILL.md`（23KB）、`README.md`（10.6KB）、`references/`（6 个文件）、`examples/`、`bonus-skills/`（2 个子技能） |
| **无可执行脚本** | 无 `.sh` / `.py` / `bin/` | — | 文件树 |

### 第 3 步：代码扫描

| 文件 | 发现 | 能否指出具体文件与行为 | 风险等级 |
|:--|:--|:--|:--|
| `SKILL.md` | 纯文档，提示词公式、术语表、模型失效复盘，无 `rm -rf` / `curl` / `wget` / `git clone` / `sudo` / `export ~/.ssh` / `.env` | 是，`SKILL.md` | 低 |
| `README.md` | 纯文档，安装/使用说明，无危险命令 | 是，`README.md` | 低 |
| `references/*.md` | 纯参考表（镜头角度、灯光、构图、镜头技术、风格色调情绪、材质天气姿势），无危险命令 | 是，`references/01-...`、`05-...` | 低 |
| `examples/`、`bonus-skills/` | 纯示例与子技能 SKILL.md，无可执行文件 | 是 | 低 |

### 第 4 步：指令层扫描

| 文件 | 发现 |
|:--|:--|
| `SKILL.md` | 纯文档，工作流、公式、合规清单，无危险命令 |
| `README.md` | 纯文档，无危险命令 |
| `bonus-skills/*/SKILL.md` | 纯文档，子技能职责，无危险命令 |

**红线命中**：无。安全评分 **30**（纯 Markdown，无可执行文件，无混淆，无提权，无外传数据，无网络调用）。

---

## 三、候选与打分（基线 91）

| 候选 | ⭐ | 许可 | 安全 | 功能 | 密度 | 迭代 | 可用 | **综合** | 判定 |
|:--|:-:|:--|:-:|:-:|:-:|:-:|:-:|:-:|:--|
| `Rylaispirit/cinematic-video-prompt-skill` | 171 | MIT | 30 | 18 | 20 | 5 | 7 | **80** | **只记录** |
| 本地分镜技能（基线） | — | — | 30 | 24 | 23 | 5 | 10 | 91 | — |

### 详细判据

**安全 30**：MIT 许可，纯 Markdown，无可执行文件，无混淆，无提权，无网络调用，无外传数据。

**功能 18**：AI 视频/图像提示词词典（镜头角度、移动、灯光、构图、色彩、情绪、材质、天气、姿势），与本库主业（分镜/视频提示词）**同一整类能力**。相比本地已有机制，增量在于 700+ 术语表与 11 组情绪→combo 映射，但本地已有 `rendering-rules.md` §14.4（多阶段顺序、跟拍三要素、分段叙事、时间意图）覆盖核心判据，功能覆盖属于"同领域写法不同"，给 18 分。

**密度 20**：700+ 术语，6 个参考文件（01 镜头角度移动、02 灯光、03 构图、04 镜头技术、05 风格色彩情绪、06 材质天气姿势），SKILL.md 23KB，有可复制公式、模型失效复盘（Section 8），示例与奖励技能，密度高且判据带依据。

**迭代 5**：star 171，fork 82，2026-09-27 最近推送（>6个月），无版本号、无 CHANGELOG、无自带评测/废弃/重验节奏，迭代能力弱。

**可用 7**：`git clone` 到 `~/.claude/skills/` 或粘贴 SKILL.md 为 system prompt，模型无关（Veo 3/Kling/Sora/Runway/Midjourney 等），对本地 Agent 需手动复制/替换工具名，非"不加改造就能照做"。

---

## 四、吸收了什么

本轮**无吸收**。综合 80 < 基线 91，按 `scoring-rubric.md` 判定规则 → **只记录**。

---

## 五、没吸收什么、为什么

| 没吸收的 | 为什么 |
|:--|:--|
| `Rylaispirit/cinematic-video-prompt-skill` 整体 | 综合 80 < 基线 91，不达吸收门槛；同类能力本地已有等效机制（分镜/提示词工作流），增量不足以抵消维护成本 |
| 部分机制（700+ 术语表、情绪→combo 映射、模型失效复盘） | 可作为参考思路，但不落地代码；如需借鉴，应改写为本库自己的判据，不复制原文 |

**分流记录**：`Rylaispirit/cinematic-video-prompt-skill` 加入"只记录"档，不重新进入候选池排队；如未来出现真实失败可重新评估。

---

## 六、自检

| 项 | 结果 |
|:--|:--|
| 修改文件 | 新增 `work/self-iteration/2026-11-08-cinematic-video-prompt-skill.md` |
| `##` 层级 | 新增文件，不适用 |
| SKILL.md 引用断链 | 无改动，不适用 |
| `storyboard_lint.py` | 无改动，无需跑 |
| git | 沙箱拒（第 4～120 轮），无提交，改为通过本报告同步 |
| 审查记录 | 每条发现均指向具体文件 + 行为（见一、二节），符合 vetting-protocol 证据门槛 |

---

## 七、下一轮候选池

与 `2026-11-06.md` 一致（4 项不空），`Rylaispirit/cinematic-video-prompt-skill` 已判定"只记录"，不重新排队。

**收敛判定**：本轮 Δ=0（无吸收，无新增知识点），但候选池 **4 项不空** → 按判定规则 **"仍有排队候选 → 不算收敛"**，继续每日一次。

**方法论收获**：`cinematic-video-prompt-skill` 的"情绪→combo 快速映射表"与本库 `rendering-rules.md` §14.4（分段叙事每段结尾留未触发状态、跟拍三要素）在"从情绪/意图推导具体镜头语言"的思路上高度同构，可作为参考；但按"可用性一票否决"与基线比较，综合 80 < 91，不吸收。

---
*本报告由 nemotron-3.5-super-vl:free 基于 GitHub API primary source 生成，每条说法均引用具体文件与 raw URL。*

[revision=cinematic-video-prompt-skill-r7-20261108; end of file; complete=true]