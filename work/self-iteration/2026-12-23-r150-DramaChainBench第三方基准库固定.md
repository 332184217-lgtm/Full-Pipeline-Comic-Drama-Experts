# r150 DramaChain_Bench 第三方基准库固定

> 主理人指令：找到权威评测库，固定使用作为第三方评分标准库，对本专家团与对比对象做权威评分。要求：一起固定（rubric＋评审器）、直接跑它的评审器、mock 模式随便跑、真实评分才问、对比对象＝第三方库＋本专家团以外的内容、克隆但绝对冻结不得修改。

## 一、仓库核实（web_fetch 已读 README）

| 项 | 内容 |
|:--|:--|
| 仓库 | `Tencent-Hunyuan/DramaChain_Bench`（ICLR 2027，端到端短剧生成基准） |
| 许可 | Apache-2.0（`generation/` 部分 MIT）——可合法固定引用 |
| 评分体系 | 五轴（F 输入遵循/C 内部一致/P 生成合理/Q 视觉质量/E 影视表现力）× 六粒度（分镜/单镜关键帧/整集关键帧/单镜视频/整集分镜视频/多集成片），**63 个叶子维度** |
| 人工细则 | `rubrics/RUBRIC.md`/`rubric.json`/`RUBRIC_zh.md`/`rubric_zh.json`（五档评分＋归因标签） |
| 评审器 | DramaChain Agentic Judge（`evaluation/`，`python -m dramachain run`）；评审模型 preset：storyboard→gpt-5.6-sol、image→doubao-seed-2.1-pro、video/episode→gemini-3.1-pro-preview；也支持 openai-compatible 自定义 |
| mock 模式 | 离线自检：不调模型、确定性给分、无需 API key |
| 与论文差异 | 公开版省略 RAFT 光流、ImageBind、pyiqa（MUSIQ/NIMA/TOPIQ-NR）——分数可能与论文报告不同，报告他评结果时须注明 |
| 限制 | 仅 2 star、3 commits（新仓库）；证据工具权重不在仓库内、需另下载；YOLO/DINOv3 等限制性许可模型默认关闭 |

## 二、克隆与冻结

- **位置**：`work/vendor/DramaChain_Bench/`（外部依赖区，不进 `skills/` 判据源）。
- **冻结 commit**：`83dcf8b49c46db612d1a84e57d9c248abc65e270`（2026-12-21 11:44:44 +0800，main 分支 HEAD）。
- **冻结纪律（绝对）**：本目录**只读**——任何情况下不得修改、更新、升级、删除或重新克隆覆盖；评分只引用不改动。若上游更新，另开新目录（如 `work/vendor/DramaChain_Bench-v2/`）并重新登记，旧目录保留作历史对照。
- 克隆方式：`git clone --depth 1`（浅克隆，减少体积；冻结以 commit 哈希为准）。

## 三、登记落点

- `skills/self-iteration/references/scoring-rubric.md` 新增 **r149 第三方基准库**节：冻结 commit、用途、五轴六粒度 63 维、评审器命令、mock/真实评分边界、与库内自评（五维量表）并立不互替、对外报告须注明冻结 commit 与「公开版省略项」。
- 主控表新增 **14-24** 任务行（进行中）＋ §4 追加 **r150** 轮次行＋表头当前轮次改 r150。
- 当日日志登记（见 `work/daily-log/2026-12-23.md`）。

## 四、使用边界（按主理人裁决）

| 场景 | 规则 |
|:--|:--|
| mock 模式 | **随便跑**——不调模型、不花钱，用于验证环境与样本格式 |
| 真实 agentic 评分 | **先列参数表获主理人批准**——评审模型、样本、预计花费；批准后才跑 |
| 对比对象 | 第三方库产出 vs 本专家团产出 vs 其它对比对象；库内自评（五维量表）与他评（DramaChain 63 维）并立对照，不互相替代 |
| 报告纪律 | 他评结果须注明冻结 commit `83dcf8b4…` 与「公开版省略 RAFT/ImageBind/pyiqa，分数可能与论文不同」 |

## 五、验收

- 克隆成功（exit 0），目录结构完整（evaluation/generation/rubrics/LICENSE/README）。
- `scoring-rubric.md` 已登记冻结纪律；主控表 14-24/r150 已登记。
- 未生成媒体、未改生产源、未运行任何外部脚本（vendor 内代码未执行）。
- G6 通过（94 任务/126 轮，当前 r150）；vendor 目录 `git status` 干净（冻结完整）。

## 六、未做

- 未安装 evaluation 包（`pip install -e`）——安装属运行准备，待首次真实/mock 评分前再做，且安装不改 vendor 内容。
- 未跑 mock 模式——等主理人确认首次评分样本与对比对象后再跑。
- 未改任何判据；vendor 目录零写入。
