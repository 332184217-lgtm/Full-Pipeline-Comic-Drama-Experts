# 自我迭代 2026-11-24（第 43 轮）

## 表头

上轮基线：86 分（2026-11-24，r42）｜本轮新分：86 分｜Δ = 0｜新增知识点：0 条

> 非评分轮。`3-3` 的 P2 批次里，P2-3 已列清单等主理人点名（不能自行删），本轮把**不需要裁决的两项**做掉：P2-2（junction 硬路径集中）与 P2-6（settings.json 消失根因）。两项都属于「换机就会疼」的卫生项，改动只落在 `专家团/` 的档案文本与复核证据上，判据 / golden / 库内 `skills/` 零改动。

## 一、本轮按表选了哪一行

`3-3`（`docs/自我迭代表.md:77`，状态 `待裁决`）的 **P2 卫生批次**。表上 `1-3` 余项与 `6-2`（06·07 册）都卡在评分会话、`2-1` 待主理人裁决，故按「最小 ID 可落部分」处理，并在 §六 列出仍需点名的项。

## 二、两项的判据与窄口径

- **P2-2**（`docs/缺陷解决计划-2026-11-17.md:67`）：「档案内 4+ 处 `C:\Users\...marketplaces\...` 集中到 README『安装』节一处，档案内写『见 README』」，验收「换机只需改一处」。窄口径：**只治 `agents/*.md`（派单实际被执行的文本）**，README 的安装节就是那个「一处」，不必清空。
- **P2-6**（`:71`）：「保留 `pack_check.py` 兜底；排一次『消失现场』取证，查不到就降级为已知现象」，验收「LESSONS L14 有结论」。窄口径：**L14 已于 2026-11-22 收口**（`LESSONS.md:147`：plugin.json 不声明它、同类两包根本没有、它是宿主侧运行时状态文件，包内不可控，处置＝pack_check 自动重建兜底，L14 不再挂「待查」），故本轮**不重查、只复核机制还在**。

## 三、实装与实测

### P2-2：agents 内机器路径清零（3 文件 / 6 处）

| 文件（改前行号） | 改前 | 改后 |
|:--|:--|:--|
| `agents/qa-officer.md:43` | `python "C:\Users\Lenovo\...\manju-storyboard-studio\skills\cinematic-storyboard-prompt\scripts\storyboard_lint.py"` | `python "skills/cinematic-storyboard-prompt/scripts/storyboard_lint.py"` |
| `agents/qa-officer.md:38` | `cd "D:\指令库" && python -m unittest discover -s tests -q` | `cd "<指令库仓库根>" && python run_tests.py`（并补一句：**别改成 unittest discover**，本机沙箱 `tempfile.mkdtemp` 的 0o700 目录会让 80 个用例 PermissionError，`run_tests.py` 就是绕它的包装器） |
| `agents/manju-storyboard-studio-team-lead.md:46` | `C:\Users\...\manju-storyboard-studio\skills\` | `skills/`（相对包根，跨项目通用） |
| `agents/manju-storyboard-studio-team-lead.md:53` | 「包内技能是 `D:\指令库\skills\` 的快照」 | 「包内技能是**判据库仓库** `skills/` 的快照（库根位置见 `docs/交接-总览-2026-11-18.md` §15）」，并给全量测试命令 `python run_tests.py` |
| `agents/manju-storyboard-studio-team-lead.md:71` | `python "D:/指令库/专家团/manju-storyboard-studio/scripts/pack_check.py" "D:/指令库/专家团/manju-storyboard-studio"` | `cd "<包根>" && python scripts/pack_check.py`（脚本缺省即自检自己所在包，实测输出仍指向 `D:/指令库/专家团/manju-storyboard-studio`） |
| `agents/rhythm-music-advisor.md:36` | `python "C:\Users\...\scripts\emotion_curve.py"` | `python "skills/cinematic-storyboard-prompt/scripts/emotion_curve.py"` |

复核（`grep` 直读，不靠记忆）：

- `专家团/manju-storyboard-studio/agents` 目录内 `C:\Users`/`C:/Users`/`marketplaces`/`D:\指令库`/`D:/指令库` **命中 0**；
- `//scripts` 全包命中 0（r39 起点即已清零，本轮复核未回潮）；
- 包内自检实跑（在包根）：`python scripts/pack_check.py` → **exit 0，结论「全过（0）」**，六项全 ✔（settings.json 存在且 agent 正确 / validate 仅 1 条已知 junction 误报 / 技能快照与库零漂移 / 包根 6 份体系文档 sha256 一致 / 9 个 agent 编制一致 / 无副本类命名）。

### P2-6：settings.json 兜底机制复核

- `scripts/pack_check.py:56-79` `check_settings()`：文件缺失时**当场重建** `{"agent": <plugin.json 的 agentName>}` 并写 warning（代码注释即写明「这是本脚本存在的主要理由」）；存在但 JSON 非法 / agent 不一致则记 problem。
- 本轮实跑该路径的正常分支（`✔ settings.json：存在且 agent 正确`），重建分支不触发、也不**制造**缺失去试（那是破坏性验证，收益低）。
- L14 的结论与上面代码一致：包内无机制可保、宿主侧运行时状态、只能靠每次开工先跑一次兜底。**P2-6 据此打勾**，证据＝`LESSONS.md:147` 的根因收口 + `pack_check.py:71-79` 的重建实现 + 本轮 exit 0。

## 四、没改什么

- 判据层（`skills/*/references/`）、golden、lint 规则实现、`tools/` 任何闸门：**零改动**；
- 库内 `skills/` 与包内技能快照：**零改动**（V6/pack_check 均报零漂移）；
- README 的安装节保留机器路径——那正是 P2-2 说的「集中到一处」，删掉反而没法换机；
- P2-3 的删除对象：**一个字节未动**，等主理人点名（r42 报告 §二 清单）。

## 五、闸门结果

| 闸 | 结果 |
|:--|:--|
| G6 迭代表 | exit 0（36 任务 / 20 轮记录 / r43） |
| G5 对照表一致性 | exit 0（五项一致，spec 53 条） |
| V1 测试 | exit 0（`python run_tests.py`：371 条 / 失败 0 / 错误 0） |
| pack_check（包内自检） | exit 0（全过 0） |

判据 / golden / 库内 skills 零改动，故 V2–V7 与 r42 同口径（53 条 lint、56 份 refs、drift=0）。

## 六、残留与下一轮候选

1. **P2-3 待点名**：六条建议删（`archive/` 174 MB 等）＋2 条建议留（两个 jimeng 候选包）；另 `技能/作品/` 8 个 mp4 占 786 MB 建议单列。
2. **P2-4 剩余**：`work/` 过程件（`fidelity-report.json`、`edit_plan/`、`rhythm_audit/`、`tmp/`、`tmp_emit/`）按 `work/_*` 改名还是删。
3. `1-3` 余项 / `6-2`（06·07 册）需评分会话；`2-1`（38 集转 v2.2）待裁决。
