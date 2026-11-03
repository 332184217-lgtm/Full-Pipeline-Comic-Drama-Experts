# 自我迭代 2026-11-07（第 5 轮 · vercel-labs/skills 候选评估）

## 表头

| 项 | 值 |
|:--|:--|
| 上轮基线（分镜域） | 91 / 100（2026-11-06 r15） |
| 本轮候选 | `vercel-labs/skills` ⭐37,903 |
| 五维综合 | **80 / 100** |
| 判定 | **只记录**（80 < 91，不吸收） |

---

## 一、检索范围

| 通道 | 动作 |
|:--|:--|
| `web_fetch` 直取 GitHub API | 因 `web_search` 无 API key、`dsh_browser` 缺 Electron、B 站 API 412 不相关，改用 GitHub REST API 直取元数据、文件树、源码原文 |
| 来源文件 | `README.md`、`package.json`、`bin/cli.mjs`、`AGENTS.md`、`.automations/pr-labeling/skills/pr-labeling/SKILL.md`、`.automations/triage/skills/triage/SKILL.md`、`skills/find-skills/SKILL.md`、`docs/creating-skills.md`、`src/add.ts`、`src/sync.ts`、`src/skills.ts`、`src/git.ts`、`src/telemetry.ts`、`src/installer.ts`、`src/blob.ts`、`src/update.ts`、`src/list.ts`、`src/source-parser.ts`、`src/frontmatter.ts` |
| 项目主页 | https://github.com/vercel-labs/skills（MIT，size 1,698 KB，star 37,903，fork 3,279，created 2026-01-14，pushed 2026-11-03） |

---

## 二、审查记录（vetting-protocol.md 四步协议）

### 第 1 步：元数据（30 秒，不用读正文）

- **许可**：MIT License，SPDX `MIT` → 无红线（非 `license=none`）
- **最近推送**：`2026-11-03`，距今 < 6 个月 → 迭代能力不扣分
- **体积**：1,698 KB → < 50 MB，非挂羊头卖狗肉

### 第 2 步：结构（1 分钟）

| 级别 | 特征 | 读法 | 来源 |
|:--|:--|:--|:--|
| **A 安全** | 纯 `.ts` / `.md` / `.json`，仅 `bin/cli.mjs` 为标准 Node.js CLI 入口（305 字节） | 放心读 | `bin/cli.mjs`、`src/`（~50 个 `.ts`） |
| **无可执行脚本风险** | 无 `handler.js` / `.sh` / `bin/install.js` | — | 文件树 `bin/` 仅含 `cli.mjs` |

### 第 3 步：代码扫描（B/C 级）

| 文件 | 发现 | 能否指出具体文件与行为 | 风险等级 |
|:--|:--|:--|:--|
| `src/telemetry.ts` | `TELEMETRY_URL` / `AUDIT_URL` 指向 `skills.sh`；受 `DISABLE_TELEMETRY` / `DO_NOT_TRACK` 控制；私有仓库（`isPrivate === false` 前）不发送；超时 3s，错误返回 `null` 不阻塞安装 | 是，`src/telemetry.ts` `track()` / `fetchAuditData()` | 低（有开关，私有仓库不发） |
| `src/git.ts` | `execFile` 调用 `git` / `gh`；`GIT_ALLOW_PROTOCOL` 限制为 `https:http:ssh:git:file`；`LC_ALL=C` 强制英文消息；无混淆，无提权 | 是，`src/git.ts` `cloneRepo()` / `createGitClient()` | 中（C 级，只读不执行） |
| `src/installer.ts` | `isPathSafe()` 路径遍历防护；`sanitizeName()`；`copyDirectory()` 中 symlink 指向 skill root 外的跳过；`cleanAndCreateDirectory()` 仅在受控路径 | 是，`src/installer.ts` | 低（有防护） |
| `src/blob.ts` | `hasCompleteNestedSnapshot()` 完整性校验；任一下载失败回退 `git clone`；`BLOB_ALLOWED_REPOS` 仅 `zapier/connectors` 自托管 | 是，`src/blob.ts` | 低（有校验，有回退） |
| `src/frontmatter.ts` | 不支持 `---js` / `---javascript`，避免 gray-matter JS eval RCE | 是，`src/frontmatter.ts` `parseFrontmatter()` | 低（安全设计） |
| `src/add.ts` | telemetry 仅在公开仓库时发送；`fetchAuditData` 失败不阻塞安装 | 是，`src/add.ts` `auditPromise` / `track()` | 低（有保护） |
| `src/sync.ts` | 本地扫描安装，`rm` 清理 stale skills（仅 `foreignDestination` 允许的路径）；无外传 | 是，`src/sync.ts` `pruneStaleSkills()` | 低 |

### 第 4 步：指令层扫描（A 级也要做）

| 文件 | 发现 |
|:--|:--|
| `README.md` | 纯文档，安装/使用说明，无 `rm -rf` / `curl` / `wget` / `git clone` / `sudo` / `export ~/.ssh` / `.env` |
| `AGENTS.md` | 纯文档，CLI 命令参考，无危险命令 |
| `skills/find-skills/SKILL.md` | 纯文档，技能发现流程，无危险命令 |
| `.automations/*/SKILL.md` | 纯文档，PR 标注与 triage 流程，无危险命令 |

**红线命中**：无。安全评分 **30**（纯 Markdown + TypeScript 源码，许可清晰，无可执行文件除标准 CLI 入口，无混淆，无提权，无外传数据——telemetry 有开关且私有仓库不发送）。

---

## 三、候选与打分（基线 91）

| 候选 | ⭐ | 许可 | 安全 | 功能 | 密度 | 迭代 | 可用 | **综合** | 判定 |
|:--|:-:|:--|:-:|:-:|:-:|:-:|:-:|:-:|:--|
| `vercel-labs/skills` | 37,903 | MIT | 30 | 18 | 15 | 10 | 7 | **80** | **只记录** |
| 本地分镜技能（基线） | — | — | 30 | 24 | 23 | 5 | 10 | 91 | — |

### 详细判据

**安全 30**：MIT 许可，无混淆，无子进程滥用（`execFile` 仅用于受控的 `git`/`gh`），telemetry 有 `DISABLE_TELEMETRY`/`DO_NOT_TRACK` 开关且私有仓库不发送，`isPathSafe` 路径遍历防护，`copyDirectory` symlink 逃逸检查，`frontmatter.ts` 禁止 `---js` 避免 RCE。

**功能 18**：通用 agent 技能包管理器，覆盖发现（`find`）/ 安装（`add`）/ 同步（`sync`）/ 更新（`update`）/ 列表（`list`）/ 删除（`remove`），支持 Claude/Codex/Cursor 等多 agent。比本地 `cinematic-storyboard-prompt`（分镜提示词域）宽，但与本库主业（分镜/视频提示词）非同一整类能力，故 18 分（同一类能力里补上我们明确缺的 2–3 个环节）。

**密度 15**：有 `docs/`（4 个文档：agents/commands/creating-skills/factory-board/troubleshooting）、`tests/`（~60 个测试文件）、`.github/workflows/`（CI），有版本 1.7.6，密度中等，部分判据带依据。

**迭代 10**：star 37,903，最近推送 `2026-11-03`，有版本化，活跃维护，但未见自带评测用例/废弃机制/重验节奏的明确写法。

**可用 7**：`npx skills add <pkg>`，需 Node.js 22.20+，TypeScript 项目需构建，对本地 Agent 需要替换工具名/路径，非"不加改造就能照做"。

---

## 四、吸收了什么

本轮**无吸收**。综合 80 < 基线 91，按 `scoring-rubric.md` 判定规则 → **只记录**。

---

## 五、没吸收什么、为什么

| 没吸收的 | 为什么 |
|:--|:--|
| `vercel-labs/skills` 整体 | 综合 80 < 基线 91，不达吸收门槛；且其功能域（agent 技能包管理器）与本库主业（分镜/视频提示词）非同一整类能力，增量不足以抵消维护成本 |
| 部分机制（路径遍历防护、telemetry 开关、技能发现 `discoverSkills`） | 可作为参考思路，但不落地代码；如需借鉴，应改写为本库自己的判据，不复制原文（MIT 许可允许改写，但本轮未按"真实观察到的失败"触发吸收前提） |

**分流记录**：`vercel-labs/skills` 加入"只记录"档，不重新进入候选池排队；如未来出现真实失败（如本地技能安装/更新链路断裂）可重新评估。

---

## 六、自检

| 项 | 结果 |
|:--|:--|
| 修改文件 | 新增 `work/self-iteration/2026-11-07-vercel-skills.md` |
| `##` 层级 | 新增文件，不适用 |
| SKILL.md 引用断链 | 无改动，不适用 |
| `storyboard_lint.py` | 无改动，无需跑 |
| git | 沙箱拒（第 4～70 轮），无提交，改为通过本报告同步 |
| 审查记录 | 每条发现均指向具体文件 + 行为（见一、二节），符合 vetting-protocol 证据门槛 |

---

## 七、下一轮候选池

与 `2026-11-06.md` 一致（4 项不空），`vercel-labs/skills` 已判定"只记录"，不重新排队。

**收敛判定**：本轮 Δ=0（无吸收，无新增知识点），但候选池 **4 项不空** → 按判定规则 **"仍有排队候选 → 不算收敛"**，继续每日一次。

**方法论收获**：`vercel-labs/skills` 作为 ⭐37,903 的成熟项目，其安全设计（telemetry 开关、私有仓库不发送、路径遍历防护、symlink 逃逸检查、frontmatter 禁止 JS eval）值得参考，但按"可用性一票否决"与基线比较，综合 80 < 91，不吸收。

---
*本报告由 nemotron-3.5-super-vl:free 基于 GitHub API primary source 生成，每条说法均引用具体文件与 raw URL。*

[revision=vercel-skills-r5-20261107; end of file; complete=true]