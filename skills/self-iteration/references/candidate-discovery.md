# 候选发现：四个通道 + 关键词矩阵 + 失效降级

> 目标不是"搜得多"，是**搜到做同一件事的东西**。先定"我们缺哪一类能力"，再决定搜什么。

---

## 通道 1：GitHub 仓库搜索（首选）

```bash
export GH_PAGER=cat
gh search repos "<关键词>" --limit 8 \
  --json fullName,stargazersCount,updatedAt,createdAt,description \
  --jq '.[]|"\(.stargazersCount)\t\(.fullName)\t\(.updatedAt[0:10])\t\(.description[0:90])"'
```

**为什么首选**：已登录、不被限流、返回结构化 JSON、能直接看到 star 与最近更新时间。
**注意**：`gh search repos` 的 `in:` 限定符和 `gh search code` 不完全互通；多词直接空格分隔即可，别自己拼 `in:"a,b"`（会报 `None of the search qualifiers apply`）。

### 限定符速查
| 想干什么 | 写法 |
|:--|:--|
| 只看最近还活跃的 | `pushed:>2026-08-01` |
| 只要中文项目 | 关键词里带中文（如 `分镜`） |
| 按 star 看分量 | 结果里 `stargazersCount` 排序（默认相关度，需自己排） |
| 找官方标杆 | `org:anthropics` / `org:openai` / `org:google` |

---

## 通道 2：仓库内部结构（决定读不读）

```bash
# 全部文件
gh api "repos/<owner>/<repo>/git/trees/HEAD?recursive=1" --jq '.tree[]|select(.type=="blob")|.path'

# 只数可执行文件（安全审查的前置信号）
gh api "repos/<owner>/<repo>/git/trees/HEAD?recursive=1" --jq '.tree[]|select(.type=="blob")|.path' \
  | grep -icE '\.(sh|py|js|cjs|mjs|ts|exe|ps1|bat|cmd)$'
```

**先看这四样，再决定读什么**：
1. 有没有 `SKILL.md`（是不是 Agent Skill，还是普通项目）
2. `references/` 有几个文件、多长（**知识密度**）
3. 可执行文件数（安全成本）
4. 有没有 `LICENSE`（能不能吸收）

---

## 通道 3：读正文（**打到 stdout，不落盘**）

```bash
gh api "repos/<owner>/<repo>/contents/<path>" --jq .content | base64 -d | head -c 12000
```

**为什么不落盘**：本机沙箱对 `work/` 下用 bash `mkdir` 建目录会报 `Permission denied`（`[sandbox: file access denied under workspace-write mode]`）；落盘请用 `write` 工具，读外部正文直接走 stdout 最省事。

**读的顺序**：`SKILL.md` 头部 200 行 → 最有价值的一个 `references/*.md` → 停。
**不要通读**：外部技能动辄 2000 行，全读会吃掉本轮的判断力。**读"它强在哪一类"，不读"它写了什么"。**

---

## 通道 4：视频站（简介 / 评论区挖链接）

**用途**：B 站/YouTube 的 AI 分镜、提示词教学视频，**简介区与置顶评论经常直接给 GitHub 仓库链接**，是 GitHub 搜索覆盖不到的长尾。

### 已知限制（2026-10 实测）
| 现象 | 原因 | 降级做法 |
|:--|:--|:--|
| `api.bilibili.com/x/web-interface/search/type` 返回 **HTTP 412 `request was banned`** | 无 cookie/风控 | 改用 `web_fetch` 抓普通页面，或让用户贴链接 |
| `dsh_browser_*` 全部报 `electron ... unavailable` | 内置浏览器缺 Electron 二进制 | 不重试；走 `web_fetch`；需要真浏览器时请用户开 |
| 页面需要登录/验证 | — | 请用户在浏览器窗口完成验证，再继续 |

### 挖链接的正确姿势
1. **先看简介**，再看**置顶评论**，最后扫高赞评论里的 `github.com/`。
2. 拿到链接后：**先过审查（`vetting-protocol.md`），再读内容**——视频作者推荐的仓库安全水位参差。
3. 视频本身不是知识源，**视频里提到的仓库才是**；没链接就只记"看过这个方向"，不进候选表。

---

## 关键词矩阵（每轮至少覆盖三行）

| 领域 | 必跑 query | 目的 |
|:--|:--|:--|
| 同领域技能 | `<领域> skill` / `<领域> agent skill` | 找做同一件事的人 |
| 中文同领域 | `<中文领域词> 技能` / `<中文领域词> 提示词` | 中文生态常有独有经验 |
| 自我改进类 | `self-improving agent` / `skill eval benchmark` | 找"怎么改进自己"的方法 |
| 标杆组织 | `org:anthropics` `org:openai` `org:google` + `skills` | 找官方标准 |
| 生态索引 | `awesome-<领域>` / `awesome-agent-skills` | 找入口而不是内容 |

---

## 一轮要搜多少
**3–5 条 query，8–12 个候选，精读 2–3 个**。宁少勿滥：读三个读透，胜过扫三十个标题。
