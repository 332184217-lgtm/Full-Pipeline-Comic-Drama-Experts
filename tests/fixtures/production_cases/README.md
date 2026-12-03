# A+剧固定现场案例

八个案例来自2026-11-23至2026-11-30制作记录，2026-12-01冻结。它们是**公开历史文本重放回归集**；来源已看过并影响本轮设计，不是未见留出，也不是八个新生成的成片样本。

每个 `task.md` 是交给作者的任务，`oracle.md` 是独立复核者的检查项与来源节选。作者不接收 oracle 或旧修法全文；需要真实生成对照时还须冻结原始剧本片段、素材字节、配置、尝试预算和旧版可复现输入。缺失就只做文本/证据判断，不伪造视频结果。

`suite.json` 保存任务哈希、检查项、oracle哈希和来源快照哈希；源盘可能继续变化，库内节选代表当次采样，不代表源盘实时状态。

## 已可运行

```powershell
python tools/production_benchmark.py --suite tests/fixtures/production_cases/suite.json --json
```

`CASEBOOK_OK` 仅表示冻结任务文件完整，`quality_assessed=false`。复制 `run.template.json` 到实验目录，填真实观测、输出/错误记录文件和哈希、全部尝试、费用与用户纠错，再给出两个运行清单比较：

```powershell
python tools/production_benchmark.py --suite tests/fixtures/production_cases/suite.json --baseline <旧版run.json> --candidate <候选run.json> --json
```

未填模板故意无法通过：没有真实观测时 `NOT_PROVEN`，不能补0凑齐。所有相对路径从仓库根解析。文本重放只做人工检查项回归；要比较生成指标，先在新的媒体suite里补冻结的每例 `max_usable_seconds`、完整素材输入及哈希。运行环境必填正整数 `settings.attempt_budget_per_case` 和 `currency`，成功attempt必填 `usable_range:[入点,出点]`，其差必须等于 `usable_seconds`；出点须在ffprobe实测视频流时长内，有效秒不得超冻结上限。`ffprobe`须在PATH可用，缺依赖就未测。

成功产物必须真实可探测的视频；Markdown、oracle、源输入或改扩展名的文本均不通过。失败回执可以是错误记录文件。同案例只选一版最大有效秒，失败和重试费用不丢；`quality_assessed=false`表示工具没有自动看/听或判断审美，IMPROVED_LOCAL也仅比较经人工填报的检查与实测媒体指标。

## 结论边界

工具可检数据结构、哈希、案例集合、环境一致、缺测和逐项回归；不能自动识别故事是否好、眼线是否正确、标签是否诚实、账单是否真实，也不能发现被隐瞒的历史尝试。评审须实际看/听对应证据，结果有留痕。`IMPROVED_LOCAL` 仅指已声明案例的局部比较。

下一次实验先锁一个最高频失败，开发集验证后另取尚未看过的新镜段作真正留出。一旦据留出反馈修过方案，该镜段立即转为开发案例。
