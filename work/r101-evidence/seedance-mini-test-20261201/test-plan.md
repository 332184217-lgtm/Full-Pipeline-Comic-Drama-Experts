# Seedance 2.0 mini：剧本→提示词单次试验冻结记录

- 试验日期：2026-12-01（Asia/Shanghai）
- 状态：BLOCKED（Toonflow 无在线运行时；尚未调用 Seedance；未生成媒体）
- 生产原件：只读；不修改剧本、画布、资产或既有输出。
- 试验目标：仅判断一段剧本转换成 Seedance 2.0 mini 提示词后，能否在一次 5 秒试制中满足冻结的文本事实与动作关系；不外推到整集或整体能力。

## 冻结剧本输入

来源：`D:/文件/视频/A+剧/THEY_FRAMED_THE_JANITOR_全60集_定稿V5.1.docx`，E58 原文段落 P2362–P2364：

> △ Ruben把一叠空表格放进柜子。他现在穿的是普通T恤，胳膊上有一道新的划伤。
>
> RUBEN：“Reyes lady came by. She didn't come in. She stood outside for ten minutes and left.”
>
> 〔中〕雷耶斯太太来过。没进来。在外面站了十分钟就走了。

本次只测这一段，不把后续 P2365–P2368 的 Caleb 问答混入 5 秒单镜。

## 冻结生成条件

- 模型：Seedance 2.0 mini（provider、modelId、模式、价格须从 Toonflow 在线能力表读取；当前尚未读取）
- 时长：5 秒
- 画幅：9:16
- 画面：真人写实
- 结构：单个连续镜头；不预设参考图，除非运行时确认真实输入
- 台词：英文原句逐字保留，不改词、不加词、不翻译
- 试验次数：最多 1 次生成；失败也计入结果，不重试
- 预算：需在运行时读取并记录；未知费用不能填 0

## 文本成功条件

1. 不丢失 Ruben 把一叠空表格放进柜子的动作事实。
2. 不丢失 Ruben 穿普通 T 恤及手臂有新划伤的事实；不得擅自加入特写或夸大伤口。
3. 英文台词逐字一致，且在 5 秒内有可执行的对白/动作安排。
4. “她没进来、在外面站十分钟后离开”作为对白内容保留，不把它虚构成画面中已经出现的女人。
5. 不凭空增加剧本未给出的家具几何、人物走位、切镜、音乐、参考图内容或空间关系。
6. 提示词中区分剧本事实、必要的最小制作假设和生成后必须目检/听检的项目。

## 生成后独立验收

- 逐秒检查是否单镜、是否出现切换/跳变。
- 检查 Ruben、柜子、表格、T 恤和手臂状态是否可辨。
- 检查是否出现不应出现的第二人物或把“她没进来”错误画成女人入画。
- 实际听对白：逐字、说话人、时长、是否增删词。
- 检查动作与对白是否互相抢占，是否在 5 秒内完成主要动作。
- 记录首轮可用/不可用、失败位置、实际可用秒、费用和用户纠错；不写综合提升百分比。

## 当前阻塞

`toonflow_connection status` 返回 `disconnected / NO_LIVE_RUNTIME`，toolCount=0；当前无法读取 Seedance 2.0 mini 的实时 schema、提交一次生成或核验输出。已尝试连接但没有在线运行时。不能把历史 B3 的 doubao 2.0 配置冒充 mini，也不能把已有文本或旧视频当作本次结果。

## 第二轮复核（goal round 2）

- 再次调用 Toonflow status：仍为 `disconnected`、`registered=false`、`toolCount=0`、`runtimePid=0`。
- 再次调用 connect：仍返回 `NO_LIVE_RUNTIME`，没有产生可用连接。
- 本轮未提交生成、未重试 Seedance、未修改生产原件。
- 当前仍保留 Goal active；按目标策略，尚未在连续三轮确认同一阻塞前标记 BLOCKED。

## 第三轮复核（goal round 3）

- Toonflow status 仍为 `disconnected`、`registered=false`、`toolCount=0`、`runtimePid=0`。
- 再次 connect 仍返回 `NO_LIVE_RUNTIME`。
- Windows 进程检查未发现 Toonflow 运行进程。
- 本轮未读取到实时 Seedance schema，未提交生成，未产生输出/费用/媒体。
- 同一决定性阻塞已在 goal round 1、2、3 连续复现：没有在线 Toonflow 运行时。

