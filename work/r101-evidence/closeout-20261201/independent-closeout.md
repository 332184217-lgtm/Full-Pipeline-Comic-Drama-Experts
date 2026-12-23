# r101 独立收口验收记录（本会话）

- 取证窗口：2026-12-01 11:05–11:44（Asia/Shanghai）；本会话不修改 r101 报告、主控表、维护文档，不执行 apply，不生成媒体，不发布远端。
- 分工：上一会话负责正文写入；本记录只保存独立验收与反证。

## 冻结断言与结论

1. **实际部署与磁盘副本：PROVEN（范围=磁盘有效文件契约）**
   - 原会话直接解压核对链：seq1522 `pwsh --apply --json` → seq1524 启动 `pwsh-699773682a1f4480` → seq1538 job_output → seq1539 工具结果。
   - seq1539 `isError=false`，`SYNCED`、`applied=true`、`verified_files=151`、exit code 0；原始工具返回保存在 `original-apply-tool-result.json`、解析后的 JSON 在 `original-apply.stdout.json`、启动命令在 `original-apply-launch.json`。
   - 独立只读 `python -B tools/sync_manju_expert.py --source D:\指令库\专家团\manju-storyboard-studio --target C:\Users\Lenovo\.dsh\experts\manju-storyboard-studio --json`：exit0，`MATCH`，有效 151/151，changed/missing/extras=0/0/0。双方 plugin.json 2.0.0；独立 SHA-256 也全部相符。排除缓存/忽略项；不证明运行时加载、热重载。
   - 部署前最终口径：source151/target130，same87/changed43/missing21/extras0。历史较早盘点的 149/130、36异/19缺是另一时点，不能混称。

2. **备份完整性：PROVEN（范围=清单常规文件内容）**
   - `work/_deploy-backups/manju-storyboard-studio-20261201T030503.945939Z-1ccfb0876b/manifest.json` SHA-256=`8ed67169dfab95ab3da63bb4d41ae952f7bc21d895bd077a2dad8461d9c8dcd6`。
   - 清单217=实际217=哈希相符217；missing/hash mismatches/unlisted=0；旧有效130＋忽略87，可独立重建前置87/43/21/0。
   - 未做恢复演练；不覆盖 ACL/ADS、运行时加载、活动会话 reload。

3. **r101 最终文档收工：FAILED（当前读到的中间/过时记录，不可当最终收工）**
   - 读到的报告声称 G6 在主控表更新到 r101 后重跑，但所引用 `acceptance-20261201T031113615344Z/G6.stdout.txt` 明确是 `69任务/77轮；当前轮次r100`，命令结束早于主控表更新时间。需重跑并保存更新后 G6 原始证据。
   - 报告、主控表与交接旧文将 V1 写为473 tests；直接原始日志为 `Ran 474 tests`。旧 Python 环境的最新独立重跑为 `474 tests / skipped=2 / exit0`；DSH primary runtime 重跑为 `474 tests / skipped=3 / exit0`（额外 skipped 由运行环境差异造成）。活文档应改为实际对应命令环境的474，skip数量须按最终命令记录。
   - 四个历史报告链接使用 `../work/self-iteration/...`，从报告目录解析到 `work/work/self-iteration/...`，均断链；应改为同目录 `./<历史报告>.md`。
   - 报告“输出为UTF-8”覆盖过宽：`deploy-after.json` 是 PowerShell 生成的 UTF-16LE BOM（FF FE），应缩小为 acceptance stdout/stderr 为 UTF-8，并注明该 JSON 编码。
   - “36个不同文件”属于较早149/130盘点；最终 apply 前是43差异/21缺失，应显式标注两个时点。
   - 已知8例只能是公开历史文本回归，`CASEBOOK_OK`、8例、`quality_assessed=false`；不得视为未见留出或成片质量证据。下一次独立成片验收应另取未参与修订的新镜段，并与已知案例开发对照分开。

4. **仓库维护验收：NOT PROVEN as a single final batch**
   - 本会话独立重跑输出目录：`work/r101-evidence/closeout-20261201/final-acceptance-20261201T034254144930Z/`。
   - 通过/按预期：G6、G5、V2、V3、V4(exit1且40/4325/6595.1、55必改/3942需确认)、V5(exit0且必须改0/需确认96)、V6(drift0/119+包根6)、V7(59 references)、G8、ANCH、CASEBOOK、NO_OBSERVATIONS(exit2/NOT_PROVEN/NO-OBSERVATIONS AP01)、PACK、DEPLOY_READ_ONLY(MATCH/151)。
   - V1 exit0、实测474；旧 Python skipped2，DSH runtime skipped3，需在活文档中选定并记录最终命令环境，不能写473。
   - G7：旧验收 Python（含 pypdf）exit0；DSH primary runtime exit2，明确缺 pypdf，未安装依赖。本会话不安装依赖；因此 G7 在当前主运行时没有可复核的单批绿色证据，但已有旧环境 exit0 原始输出。
   - 独立脚本第一次解析 CASEBOOK 的 case_count 为0是脚本字段解析错误；原始 stdout 明确 case_count=8、quality_assessed=false，不能把脚本摘要当证据。
   - 运行期间 source/corpus/golden/三份正文哈希未变；没有发现生产盘完整审计。

## 最小修正清单（交给写入会话）

1. 在最终表落定后重跑 G6，并把新 stdout/stderr/commands.json 路径写入报告；删去“r100 G6 冒充 r101”的说法。
2. 活文档把 473 改成 474；skip 数量绑定到实际使用的 Python 环境；旧交接补一条勘误但不回改历史事实。
3. 修复 r101 报告四处历史链接：`../work/self-iteration/` → `./`。
4. 缩小“输出为 UTF-8”声明，注明 deploy-after.json 为 UTF-16LE BOM。
5. 明确36/19与43/21属于不同盘点时点，并各自指向可得证据。
6. 明确已知案例是开发回归，独立质量验收另取未参与修订新镜段。
7. 重新核对最终命令集：G7 在有 pypdf 的既有验收环境重跑或明确保留“当前运行时缺依赖”；不把旧批次的绿色直接升级为最终批次。

## 限制

- 原会话日志仍在追加，整个 zstd 文件 SHA-256 是取证时点值；本记录只依赖 seq 记录本身，不依赖整文件最终哈希。
- 本记录不改变任何被审对象；上一会话若继续写入，需重新读取并重跑最终验收。

## 2026-12-01 12:01 独立复核补记（覆盖前述过时快照）

### 已解决并独立重验

- 最终证据目录 `work/r101-evidence/final-docs-20261201/` 中 G6 stdout 为「69 任务 / 78 轮记录；当前轮次 r101」；本会话再次运行 `python tools/check_iteration_table.py`，exit 0，同样确认 r101。r100 旧日志误用问题已解决。
- 最新报告、主控表的 V1 计数已为 474 tests / skipped=2；本会话用当前 `python`（WindowsApps shim 指向 Python 3.14.3）重跑，exit 0、474 tests、skipped=2。G7 在相同环境 exit 0。最终 `commands.json` 没记录解释器路径/版本，建议把 Python 3.14.3 补入该批证据元数据，以便复现跳过数。
- 本会话按维护入口重新跑完整只读验收批：G6/G5、V1–V7、G7/G8、ANCH、CASEBOOK、NO_OBSERVATIONS、PACK、DEPLOY_READ_ONLY 均符合各自预期退出码。具体范围：V2 56 条；V3 2 tests；V4 exit 1（40集/4325镜/6595.1s，55必改/3942需确认，属于既有稿发现，不是通过稿件）；V5 exit 0（必须改0、需确认96）；V6 drift=0（119技能文件+包根6）；V7 59 references；G7 覆盖320文件、117段/6分册；CASEBOOK 8例且 `quality_assessed=false`；NO_OBSERVATIONS exit 2 / `NOT_PROVEN`；部署只读 `MATCH` 151/151、差异0。本结论只证明该解释器/当前磁盘快照的这组命令输出，不证明运行时重载或成片质量。
- 案例边界在报告中已正确写明：8例是公开历史文本回归，不是未见留出；成片提升仍 `NOT PROVEN`。

### 仍未收口的文档缺陷

1. r101 报告仍有四个坏链接：r65、r71、r92、r93 都写 `../work/self-iteration/...`；按报告所在目录解析会落到 `work/work/self-iteration/`。本会话逐一 `Test-Path`，四个错误目标均不存在，对应的 `work/self-iteration/<文件>` 均存在。应把前缀改成 `./`。
2. 报告 §二仍称「实际 DSH 专家包与仓库包含36个不同文件」，没有标出这是旧盘点；当前最终 apply 前口径是 source151/target130、same87/changed43/missing21/extras0。应明确旧36与最终43属于不同时间点，避免读成互相矛盾。
3. 报告仍称整批「输出为UTF-8」。直接检查 `G6.stdout.txt` 发现 UTF-16LE BOM（FF FE），并成功按该编码读出 G6 结果；此处声明不成立。应按实际日志逐项限定编码，至少注明该文件不是 UTF-8。
4. 主控表 §2 仍以「V1–V7 + G6 + G5 闸 + G7 全过」概述，但 V4 的真实预期结果是 exit 1 且有55项必改。虽然报告与维护指南另外写明了这个语义，建议将该表述收窄为「各检查符合预期退出码」，避免把发现稿件问题表述成全绿。

### 更新后的结论

- **最终 G6 / V1 / 本次只读验收批：PROVEN**（范围仅限本会话确认的文件快照、Python 3.14.3 与上述命令；V4 exit 1 按已声明语义解释）。
- **r101 文档收口：FAILED**。决定性反证是仍存在四处坏链及 UTF-8 误述，另有36/43时点和「全过」措辞需要澄清。被审的三份正文没有在本会话改动。

### 交回文档写入会话的最小修正

- 把四个 `../work/self-iteration/` 链接改为 `./`；将36个文件差异标成旧盘点并与最终43差异/21缺失分时点；修正输出编码声明；将主控表「全过」改为「符合预期退出码」或同等精确说法。
- 写入完成后重新读取三份文档，重跑 G6；若验收命令/日志有更新，重跑相应整批并更新证据元数据。不得触碰生产素材，不执行 apply，不安装依赖。

