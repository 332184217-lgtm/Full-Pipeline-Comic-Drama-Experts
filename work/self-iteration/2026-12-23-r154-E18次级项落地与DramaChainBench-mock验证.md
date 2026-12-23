# r154 E18 次级项落地＋DramaChain_Bench mock 验证

> 主理人指令：E18 次级项继续；跑完跑 DramaChain_Bench 的 mock 验证环境。

## 一、E18 次级项落地（6 项全部完成）

> 来源：`香蕉家族四技能合集.zip`（无 LICENSE，按 r147 授权本项目内部最小吸收；剥离「不反问」工作流）。

| 项 | 落点 | 内容 |
|:--|:--|:--|
| 配角功能单一化 | `construction.md` §二.6（r152 已落） | F10 定向：短剧配角（非行动圈岗位）功能单一化，与 `structure.md` §六 行动圈分工写明 |
| 快慢变速 | `dialogue-deai-flavor.md` §十三.6 | 句间节奏：先 3–6 字快刀句劈开局面，再 8–16 字算账句；忌匀速腔也忌连续五句两三个字（与 NOTE 碎句化同向） |
| 同一事实五种招数 | `dialogue-deai-flavor.md` §十三.7 | 「门九点落锁」五例（催促/撇清/试探/威胁/护人）＋换招反制；与 §十一.1 说话目的性分工 |
| 段落豁免显式标注 | `dialogue-deai-flavor.md` §十三.8 | 静场宣判/官腔人设/文言体段首标注豁免；与 NOTE 豁免段同源 |
| 台词删除列清单 | `de-watering.md` §七自检 | 删台词必须逐条列清单＋理由，不静默删；要精简只能列建议清单问用户 |
| 打压戏禁区 | `de-watering.md` D-20a | 主角被压到最低点段落不删不压（翻盘靠它蓄力）；与 `genre.md` §八受挫配额同源（那条管配额、这条管保护）；自检清单五处改六处 |

## 二、DramaChain_Bench mock 验证

### 环境

- **Python**：3.12.14（bundled runtime）。
- **FFmpeg**：9.0.2（PATH 可用）。
- **安装**：`pip install -e work/vendor/DramaChain_Bench/evaluation` 到隔离 venv `work/vendor/_dramachain-venv/`（**不污染系统环境**；vendor 目录本身只读，venv 是独立目录）。
- **vendor 完整性**：`git status` 干净（冻结完整，未修改任何 vendor 文件）。

### mock 运行

```
python -m dramachain run --input examples/samples.jsonl --mode mock --out outputs/mock
```

**结果：exit 0，9 samples，mode=mock，0 failed。**

| 子任务 | n | failed | avg_overall |
|:--|:--|:--|:--|
| storyboard__single | 1 | 0 | 4.0 |
| image__single | 3 | 0 | 4.0 |
| image__cross | 1 | 0 | 4.0 |
| video__single | 2 | 0 | 3.5 |
| video__cross | 1 | 0 | 4.0 |
| episode__single | 1 | 0 | 4.0 |

输出结构：`outputs/mock/index.json`＋`demo_teahouse/subtasks/<stage>__<scope>__<model>/result.jsonl`＋`summary.json`。`result.jsonl` 含完整维度评分结构（active_dims/masked_dims/L1/L2/score/tags/reason/markers/api_calls），**prompt_tokens=0、completion_tokens=0**（mock 不调模型，确定性给分）。

### 结论

- **环境验证通过**：安装、CLI、样本加载、维度门控、评分聚合、输出落盘全链路可用。
- **mock 分数（3.5–4.0）是确定性占位值，不是真实质量信号**——只证明 setup 正确，不证明任何产出质量。
- **真实 agentic 评分**须先列参数表（评审模型/样本/花费）获主理人批准；默认评审模型 storyboard→gpt-5.6-sol、image→doubao-seed-2.1-pro、video/episode→gemini-3.1-pro-preview，需对应 API key。
- 公开版省略 RAFT/ImageBind/pyiqa——真实评分时证据工具缺这几项，分数可能与论文不同，报告须注明。

## 三、验收

- lint 80 tests 全过、G5/G6/doc_links 过。
- 专家包 `build --apply` BUILT 2 文件（de-watering/dialogue-deai-flavor）、`sync --apply` SYNCED（153 文件核验），复验 MATCH；备份 `work/_deploy-backups/manju-storyboard-studio-20261223T094234…`。
- G6 通过（96 任务/129 轮，当前 r154）。
- vendor 目录只读冻结完整；venv 隔离；未生成媒体、未改生产源、未调真实评审模型。

## 四、未做

- 真实 agentic 评分（待主理人批准参数表）。
- 用库内产出跑 DramaChain 他评（待确定对比对象与样本）。
- 未改任何判据之外的内容；未生成媒体。
