# 分镜工具速查

相对本技能目录调用 `scripts/` 下入口；项目资料路径从上下文卡取。能力以当前脚本 `--help` 与实际输出为准，不在技能入口缓存规则条数。对工具的修改在仓库根运行 `python -m unittest discover -s tests -q`，并核规则索引、golden 和两种真实稿格式。

## 一、现有入口

| 工具 | 输入与作用 | 主要限制 |
|:--|:--|:--|
| `scripts/storyboard_lint.py <稿>` | 八字段、九字段、v2 的机械检查；`--source` 加原文对拍 | 不是视觉/审美验收；必须看覆盖披露 |
| `scripts/audit_source_logic.py --script <原文> --index <索引> --ep N --markdown` | 写稿前查原文缺口 | 未覆盖的物理与动机需人工核 |
| `scripts/audit_fidelity.py --script <原文> --board <工作稿目录> --ep N` | 比台词/角色与原文 | 只认其支持的八字段输入；v2 新稿无对应输入时披露未跑，另做逐项原文对照 |
| `scripts/audit_continuity.py <稿>` | 镜间连贯性代理检查 | 不能从词匹配证明空间真实成立 |
| `scripts/emotion_curve.py <稿>` | 将情绪词与时长投影成曲线 | 文字曲线不代表观众情绪与表演效果 |
| `scripts/edit_plan.py <稿> -o <输出.docx>` | 剪辑节奏与 BGM 规格 | 按实际回片重新定取用区间 |
| `scripts/asset_index.py --assets <根> --scan <原稿目录> --out <索引>` | 从原稿建资产映射；`--check` 核索引 | 保留人工决策；不从投喂参考行反推实体 |
| `scripts/aggregate_units.py --emit <八字段目录> --out <输出目录> --refs <索引>` | 存量八字段聚合为九字段；`--audit` 审计映射 | 不是 v2→投喂工具，不能当新稿内容主源 |
| `scripts/to_v2.py <八字段稿> --out <目录>` | 存量迁移为 v2 | 自动结果是迁移稿；创作语义待补 |
| `scripts/insert_source_block.py <稿> --inplace` | 给已补完 v2 回填原文块 | 不重做整稿；写入前保留版本 |
| `scripts/emit_feed.py <v2稿>` | v2→已实现的模型投喂视图 | 先读 `--help` 选择家族，未实现模板需人工核对 |
| `scripts/gen_rule_index.py --check` | 规则注册表与交付规则表对照 | 不带 `--check` 会写文档 |

## 二、使用纪律

- 读稿共用 `_shared.read_text_any()`；严格解码，失败退出 2。逻辑放实现包，CLI shim 维持兼容。
- 规则真源 `scripts/lintlib/spec.py`，词表 `patterns.py`，适用条件 `conditions.py`。新增规则先有真实失败与合法反例，按 G5 登记执行者；不为机械通过改 golden。
- 退出 1 先读报告；退出 2 是没查成。批量八字段与九字段统计分别报告；未覆盖的检查不能写通过。
- 生产只运行当前稿适用检查；修改解析器/校验器时再做全量测试。单项检查结果不能冒充整集放行。
