# r111：DSH 0.2.2-rc.5 子智能体派发兼容包

待安装完整包：`D:\指令库\work\runtime-fixes\r111-dsh-adapter\adapter`。
包名保留 `@zoraxylia/dsh-codex-adapter`，版本为 `0.2.11-local.r111.1`。本次只在本输出目录写入；未安装、未重启、未发布、未安装依赖、未修改 profile / ASAR / 主控 / 日志，未使用 Node REPL 或派发子代理。

## 来源与改动

基线：`C:\Users\Lenovo\.dsh\profiles\desktop\node_modules\@zoraxylia\dsh-codex-adapter` 的 0.2.11。宿主 pwsh 完整复制 109 个文件，排除各层 `node_modules` / `.git`，拒绝覆盖既有输出，逐文件校验 SHA-256。原始 2,485,503 字节；源清单见 [source-manifest.json](evidence/source-manifest.json)。最终仍为 109 个包文件，其中仅 5 个有变化，104 个与源逐字节一致；MIT LICENSE、NOTICE、上游 Client UI、图片及 bundle patch 均保留。

| 包内文件 | 改动 |
| --- | --- |
| `src/hub/index.mjs` | 最终 pinned 路由也调用精确模型 `effortForModel`；无/未知 reasoning 元数据省略 effort；明确元数据冲突抛错，不更换 provider。移除旧 `system-prompt/assemble` 和 `agent/request` 改路由钩子；新建完成后、工作前原生 `agent.model.select`。cold resume 优先 `model.current()` 的持久/待用选择并校验，保留省略 effort 的 Auto；warm 续话不重选旧路由。续话状态反映当前选择，选择失败时释放句柄。 |
| `src/install/install.mjs` | `preset_flash` 默认 `minimal` → `standard`；`preset_pro` 仍为 `default`。 |
| `src/server.mjs` | MCP 自报版本同步为本地版本。 |
| `lib/server.mjs` | 同步已有预构建 MCP 文件的 flash 默认与本地版本；不重建 UI。 |
| `package.json` | 保留包名、修改版本；删除 `prepack` / `prepublishOnly`。其余依赖及资源声明保留。 |

完整差异：[r111-compat.patch](evidence/r111-compat.patch)。五文件前后哈希：[changes.json](evidence/changes.json)。全部最终包文件哈希：[adapter-manifest.json](evidence/adapter-manifest.json)。五个原始文件保存在 `evidence/upstream/`。包完整性检查：[package-audit.json](evidence/package-audit.json)，生成时再次确认全部 109 个安装源文件未被本任务改变。

## 红绿与重现

测试缝为真实 `WorkerRegistry.spawn` / `continueJob`，导入完整真实包；fake host 仅替代宿主 API 边界：元数据、持久模型选择、步骤固定契约、会话/预设服务和事件。每次模拟两步请求，包含工具结果后的后续步骤；不是 grep 源码。测试 HOME/USERPROFILE 先指向本输出的 `evidence/test-home/`，不写真实配置或历史。

| 最终同一套测试 | 通过 / 失败 | 实际退出码 | 证据 |
| --- | --- | --- | --- |
| 未修改的安装真源 0.2.11 | 0 / 22 | 1 | [输出](evidence/regression-upstream.txt)、[退出码及命令](evidence/regression-upstream.json) |
| 本地修复包 | 22 / 0 | 0 | [输出](evidence/regression-final.txt)、[退出码及命令](evidence/regression-final.json) |
| JavaScript 语法 | 53 个文件全部通过 | 0 | [逐文件输出](evidence/syntax-check.txt)、[JSON](evidence/syntax-check.json) |

同一测试脚本 SHA-256：`a2913f53c8450affd77a15163c75e630ec6a168ff113182ba912212a4a2e09b9`。最终对照于北京时间 2026-12-04 16:25:24—16:25:25 运行；Node 为本机 v24.22.2，完整汇总见 [verification.json](evidence/verification.json)。最初未修复制包 19 项全红及第一轮 19 项全绿也保留在 `regression-before.*` / `regression-after.*`；补充 Auto 边界先出现 21 绿 1 红，见 `regression-auto-before.*`，修复后才运行最终 22 项同套对照。

覆盖 amd/zhiyun 不支持 reasoning 时 off/high/max 均不发送；支持模型的正确 effort 保留与就近映射；配置 pin/部分显式覆盖后验证最终路由；无、空或不可读 metadata；local/upstream 显式冲突；新建原生选择及钩子移除；cold 的持久待用选择、Auto、元数据变化、冲突清理；warm 尊重当前持久选择；flash/pro 默认。

在本目录运行（不需要依赖安装）：

```powershell
& 'C:\Users\Lenovo\.dsh\node-official\node-v24.22.2-win-x64\node.exe' .\scripts\verify.mjs
```

要再现红绿，增加 `--upstream '<完整未修0.2.11包目录>'`。安装前可指向上述安装源；安装后应指向旧版本回滚件的解包目录。验证脚本只重写本输出内的验证证据。

## 集成与回滚

此目录是普通工作区 bundle。安装由主代理/用户进行，应由 `plugin_manager` 管理同名包，不手改 profile 或 ASAR。已有源码 MCP 入口声明 SDK/zod 依赖而本包按要求不带 node_modules；操作者应采用能正确解析声明依赖的包管理安装方式。主代理已决定先 `npm pack --ignore-scripts` 生成本地 tgz 再安装；本任务没有执行打包或安装。版本是本地预发布标识，应显式选择本地包，不依赖其高于上游 0.2.11 的自动更新排序。

需要重放五文件修改时，可先另建本输出目录内的完整 0.2.11 副本，再运行 `node scripts/apply-local-patch.mjs <副本绝对目录>`；`--reverse` 从本地补丁还原原始五文件。脚本在首写前核对全部包文件哈希，拒绝越出本输出、拒绝修改冻结的 adapter 产物；该辅助写入脚本仅做了语法检查，未执行覆盖回放。审阅/常规补丁工具可使用上述 unified diff。

实际安装后的回滚：由操作者通过 `plugin_manager` 显式安装事先保存的原始 0.2.11 tgz（主代理已另行准备），或上游精确版本 `@zoraxylia/dsh-codex-adapter@0.2.11`。不要把恢复了旧 prepack 脚本的本地目录直接打包触发构建，也不要手工覆盖已安装文件。

## 验证边界

本次完成的是本地源码兼容回归和语法/哈希核验，未发真实 LLM 请求，未验证安装后的 provider、MCP 依赖解析、真实 read/pwsh/PTY 或 UI 行为。fake host 中的工具事件不是实际读写成功证据。未重建资源，也未运行安装包未附带的上游测试目录。`standard` 仅改变缺省值，既存的显式 `preset_flash=minimal`、会话覆盖及 pro 配置均不迁移；安装后应由操作者核对其有效值。未改动未固定路由的自动发现/探测策略，也不承诺旧版缺少原生 model API 的宿主兼容性。

精确交付文件列表见 [FILELIST.txt](FILELIST.txt)；本地包源码与回归脚本已冻结。
