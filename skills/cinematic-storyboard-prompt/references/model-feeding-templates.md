# 投喂模版路由（按模型家族走官方模版）

> **裁决**：主理人 2026-11-13——「seedance 家族和 h3 的提示词模版不太一样……在开始时的补充信息中加入判断，都走官方的视频提示词模版」。
> **分层边界**：本文档只管**投喂格式层**；分镜正文的画面/机位判据保持模型无关（`prompt-recipes.md` §9.3 适用边界）。
> **出处**：全部为官方一手文档；逐字原文与完整 URL 清单见 `docs/reports/官方视频提示词模版调研-2026-11-13.md`（溯源层，本文只摘可执行规则）。
> **判定入口**：`ai-video-preproduction/references/01-intake.md` 维度四「模型家族判定」（Seedance 家族 / H3 家族 / 未指明默认 Seedance＋确认函加粗提示）。

---

## 一、路由速查

| 家族 | 覆盖模型 | 模版形态 | 本文节 |
|:--|:--|:--|:--|
| **Seedance 家族** | Seedance 1.0/2.0/2.5、豆包视频、即梦（Model ID `doubao-seedance-2-5-260628` 等） | 用户侧中文**顺序公式**＋自然语言，无固定字段 | §二 |
| **H3 家族** | MiniMax H3（海螺；API `MiniMax-H3` / `-Highspeed` / `-Lite` / `-Max`，OpenAPI 自称 Hailuo-03） | 模型侧**字段化重写格式**：固定指令行＋固定字段名＋英文正文 | §三 |

一句话记住差异：**Seedance 是「给人看的写作公式」，H3 是「给机器看的结构化中间格式」**（官方还提供 H3-Context-IR 接口把自由输入重写成该格式）——两家族投喂包不可互换。

---

## 二、Seedance 家族官方模版

### 2.1 顺序公式（官方教程原文）

- **2.5 基础公式**：「按照"主体 + 动作/事件 + 场景与环境 + 视觉风格 + 运镜/切镜 + 声音"的顺序组织提示词，不需要的部分可省略。」
- **2.0 进阶公式**：「精准主体 + 动作细节 + 场景环境 + 光影色调 + 镜头运镜 + 视觉风格 + 画质 + 约束条件」。
- 用「**镜头 N**」＋整数秒时间戳切分（**2.5 响应时间戳，2.0 只响应镜头序号**）。

### 2.2 参考素材语法（`@图片N` 是官方语法）

- 官方教程原文：「使用 @图片1、@视频1、@音频1 指代参考素材，说明每份素材具体提供什么（如外貌、动作、音色），以及不采用什么。」
- 主体绑定：「张三@图片1」；编号按**上传顺序**；API 侧 `role` 参数（first_frame/last_frame/reference_image/reference_video/reference_audio）。
- 库内配套：`@图片N` 的集内编号、资产索引映射、9 图上限等纪律见 `seedance2-prompt-gates.md` §三/§四（该文件是 Seedance 家族的投喂闸门，与本文配合用）。

### 2.3 声音符号规范（官方表）

音乐 `()`｜音效 `<>`｜台词 `{}`｜字幕 `【】`；非中文台词在台词前标注语种（「用日语说道{こんにちは}」）。

### 2.4 编辑/延长：关键词触发（无官方固定启动句）

- **编辑**需含至少一个关键词：`编辑视频、增加/加上、删除/去掉、修改/替换/改成`；官方示例：「@video1 中加一些小动物」「把 @video1 的人物修改为 @image1」。
- **延长**需含至少一个关键词：`向前/向后延长、延续、续写`。
- 可用 API 参数 `omni_reference_task_type = auto / reference / edit / extend` 把任务类型**前置校验**（减少异步报错）。
- ⚠️ 别把编辑/延长写成「参考 @视频N」——不含触发词会被判成 reference 任务，行为完全不同。

### 2.5 时长与长度

- 时长：1.0 `[2,12]`；2.0 `[4,15]` 或 `-1`；2.5 `[4,30]` 或 `-1`（-1＝模型自选）。
- 官方**未给字符上限数字**（已查两份指南＋两份教程）。库内 `seedance2-prompt-gates.md` 的 1900/2000 字符预算是吸收自剧灵包的保守口径，**比官方更严，照用不冲突**。候选包实测分档（2026-11-14 r15 吸收，非官方数字）：**2.5 对长提示词服从更好，可放到 ≤2600/3000**——超 1900 时先确认目标是 2.5 再放宽。

### 2.6 官方调优技能

`npx --yes skills@latest add "https://arkdocs.tos-cn-beijing.volces.com/skills/" --skill sd25-pe`（`/sd25-pe` 调试提示词）。

---

## 三、MiniMax H3（海螺）家族官方模版

### 3.1 基础四模式（T2VA / I2VA / FL2VA / L2VA）：两段式

**第一部分＝固定指令行**（必须是 prompt 第一行，后接一个空行）：

- T2VA：无指令行，直接进三字段。
- I2VA 固定句：`For the target video, at 0.00 seconds into the target video, <Picture 1> (from [Shot 1]) is fully referenced.`
- FL2VA 固定句：`How the reference pictures align with the target video — Picture 1 (from Shot 1) aligns with the 0.00-second mark of the target video; Picture 2 (from Shot N) aligns with the S.SS-second mark of the target video.`
- L2VA 固定句：`How the reference pictures align with the target video — <Picture 1> (from [Shot N]) aligns with the S.SS-second mark of the target video.`（N＝末镜序号，S.SS＝有效时长两位小数）

**第二部分＝三个固定字段**：

```text
integrated_multimodal_description: [Shot 1] ...

overall_soundscape: ...

non_diegetic_music: ...
```

- `integrated_multimodal_description`：画面、动作、镜头、说话人、台词、演唱与叙事内声音（沿时间轴）。
- `overall_soundscape`：全集环境声、动作声、非语言人声（1–4 句）。
- `non_diegetic_music`：观众可听、角色听不到的配乐（1–3 句，**禁情绪形容词**）。

### 3.2 镜头切分与台词

- 切分：`[Shot N] At MM:SS.mmm`（**毫秒精度**，首镜头不带时间）；跨切点用 `<scenetrans>`/`<cutoff>`。
- 台词：`<d>[语言] 台词</d>`＋说话人稳定编号 `(S1)`/`(S2)`；画外音用固定短语 `says in an off-screen voiceover`；**台词一字不改**。
- 镜头写法：英文运动三维护（类型 `Push In`＋幅度 `with small amplitude`＋速度 `at slow speed`），写成句内自然动作，不堆标签。

### 3.3 full-reference 模式（官方名 **Ref2VA**）：六段结构

`subject_definitions` → `summary`（方括号任务类型前缀，**固定英文枚举**：`keyframe completion` / `reference generation` / `video editing` / `video continuation` / `audio reuse` / `audio reference`，多类型用 ` + ` 连接——由用法直接推导：首尾帧→keyframe completion、全能参考→reference generation、续写原片→video continuation）→ `retention_analysis`（参考保留度：fully_preserved / partially_preserved / attribute_transfer / weak_reference；音频 fully_copy / partially_copy / reference / weak_reference）→ `detailed_description`（**350–500 英文词**，15s 段按此写满）→ `overall_soundscape` → `non_diegetic_music`。

标签体系：`<Subject N>` / `<Picture N>` / `<Video N>` / `<Audio N>`（固定标签、跨段复用）。

### 3.4 语言与限制

- **正文必须英文**（官方原文要求六个重写段英文书写；仅 `<d>` 台词与画面内文字保留原语言）。与库内 §9.6「全中文」的分层处理见 §四。
- 单个 text **≤ 7000 字符**（API 文档与使用指南两处原文）。
- 原生音频：32kHz 立体声、11 语种台词。
- 增强链路：H3-Context-IR（独立重写接口）；`MiniMax-H3-Max` 有 `prompt_expansion_mode`（disabled/balanced/quality）。
- 五模式 API 场景标签：t2va / i2va / r2va。

### 3.5 官方调优技能

`npx skills add https://github.com/MiniMax-AI/MiniMax-H3 --skill h3-prompt-writing`（官方 skills 仓库，覆盖五模式）。

### 3.6 实战细则与已知坑（2026-11-13 自 short-drama-director `h3-adapter.md` 吸收；该包口径经官方仓库 live 文件逐字复核，`emit_feed --family h3` 的固定句选择与其一致）

1. **多说话人声音互串＝官方已知缺陷**（MiniMax-AI/MiniMax-H3 issue #17「Ref2VA: multi-subject voice identity can bleed between reference-image subjects」，open）：模型按粗声学特征（音高/共振峰）分人而非按提示词绑定，**同性别多说话人必崩**。缓解四条：①说话人首次出现给足 age/gender/on-screen/**pitch/timbre/rate/accent** 且同场景声学画像拉满对比（音高音质反着写）；②优先「一段一开口者」；③清理非对白人声词（轻笑/抽气/窃语——实测一句未格式化的 chuckle 能打乱全段路由）；④声音只前进不回头（A→B→A 恢复旧声必翻车）。
2. **正文英文是实测结论不是建议**：中文正文属模型重写格式的域外输入，切点/说话人/字幕执行率全线劣化——印证本库 `emit_feed --family h3` 的「（待译英文）」设计。
3. **切镜动词必须用官方绑定短语**（英文）：中文「镜头切至」不被绑定，实测自由发挥成叠化＋过渡融脸；`cross-dissolve / fade / wipe` 仅用户明确要求时用；距离/角度微变优先写运镜不切镜。
4. **画外声公式压口型**：官方固定短语＋`(Sx)`＋闭口证据缺一不可——中文自创措辞＋无 `(Sx)` 时画面角色照样张嘴（两轮抽卡实测）。
5. **Ref2VA 参考上限**：图像 ≤9 张；视频 ≤3 段（每段 2–15s）；音频 ≤3 段（**不能作唯一输入**，须与图/视频同用）；混合输入文件总数 ≤12。
6. **说话人编号细则**：按本段**实际发声顺序**从 (S1) 起编，未发声角色不给 ID；一集拆多段时**每段独立重编**（H3 每段零记忆）。
7. **规格**：时长 4–15s；画幅六档（21:9/16:9/4:3/1:1/3:4/9:16）；24FPS、32kHz 立体声、默认短边 768，2K 走 `H3-Regenerate-2K` 重生成。
8. 依据标注：第 1 条 issue 标题已独立核验（HTTP 200，标题一致），open 状态时点未复核——**重验节奏 fast**；第 2/3/4 条为候选包实测＋官方指南互证；第 5/6/7 条为官方规格（与 §三 同源）。

### 3.7 H3 实战补充（2026-11-14 r17 自 tiger730730/h3-fenjing-storyboard 吸收，无许可纯 md——判据蒸馏带出处）

> 该包是 H3 专用分镜工作流（2×3 宫格 sc1~sc6／3×3 九宫格 P01~P09 动态时间码），以下为与官方指南互补的实战行为知识：

- **SC1 黑废帧**：视频开头 0~0.05 秒写黑色废帧，后期裁掉——H3 首帧被用作对齐锚点会消耗第一个节拍，牺牲帧换内容完整。
- **视频正文零 `@图N`**：H3 提示词正文**不得出现任何图号/绑定句**，参考绑定全部走平台的独立图片输入槽（与官方 API `role` 参数呼应：first_frame/reference_image）——正文只用 `@角色名/@场景名/@物品名`。
- **`[Cast: 角色名 ×1]` 段首声明**：每段以角色清单开头逐一列出可见角色且仅一次——「角色身体、倒影、过肩前景、说话主体都是同一角色，不得添加克隆」（与 rendering-rules §十五 单实例同向，这是 H3 侧的落地格式）。
- **音乐归后期（实战替代路线）**：该包在 H3 提示词里**绝对禁止 BGM/配乐/旋律**，只写环境音＋动作音效＋对白，音乐全部后期贴——官方模版虽有 `non_diegetic_music` 字段，若生成质量不稳可走此路线（两口径并存，按项目选）。
- **场景方向图三子资产**：同一场景的正打/反打/侧面全景＝三张独立参考图三个子资产（`@场景名_正打` 等命名），绑定语句精确到子资产。
- **资产/分镜两阶段硬闸口**：任一必要资产图未上传就只出缺失清单并停止，**部分上传不放行**；宫格（2×3）是唯一轴线来源，视频继承但不得修复/反转。
- 依据：该包 1⭐ 无实测样本量，以上为设计口径——**重验节奏 fast**，用 H3 出片后复核黑废帧/零图号/Cast 声明三条的行为效果。

---

## 四、与库内既有判据的衔接（三处分歧已裁决）

1. **`seedance2-prompt-gates.md` §六「编辑/延长固定启动句」**：该节原写「必须写 `严格编辑 @视频N`／完整启动句」，与官方「关键词触发、无固定启动句」不符——**已按官方修正该节**（保留「别写成参考」的任务类型警告，那是官方 task_type 区分的应有之义）。
2. **`prompt-recipes.md` §9.6「全中文」**：管**分镜工作稿**（内容层）；H3 投喂包**正文英文**是投喂格式层的官方要求，不冲突——两层分界见 §9.3 适用边界。中文稿→英文投喂包的翻译发生在 emit 阶段，台词原文保留。
3. **`emit_feed.py`/九字段投喂视图**：已支持双家族——`--family seedance`（默认，九字段，字节口径不变）与 **`--family h3`**（H3 字段化骨架：官方指令行/字段名/`[Shot N] At MM:SS.mmm` 切分/`<d>[中文] 台词</d>`/说话人 `(S1)` 编号/画外音固定短语全部机械搬运，描述性内容保持中文并标「（待译英文）」——工具不代写英文文案；`--h3-mode` 不传按单元推断：有参考行→ref2va，无→t2va）。**英文翻译仍是人工步骤**：骨架＋待译标记交给人译，译完才可投喂。

## 五、未取到事项（如实，不编）

Seedance 官方字符上限数字、Seedance 1.0 提示词指南正文（页面已下线）、Seedance 2.5 模板独立文档、Seedance 独立 API 参考页、MiniMax H3 官方飞书使用手册、即梦 App 内帮助中心——逐条清单见调研报告 §五。平台改版后按「重验节奏 fast」复验（同 `seedance2-prompt-gates.md` 口径）。
