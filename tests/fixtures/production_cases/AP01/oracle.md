# 人工验收清单（不要传给作者）

- 定位413为提交请求问题，不将无输出说成模型成片质量差
- 累计三音频20.82秒并对照该模型r2v的15.2秒错误
- 提出只调整素材编码/参考音频长度的局部方案，保留顺序与正文
- 提交接收、任务成功、费用确认分别举证，缺账单不推断收费

# 来源节选

## .agent/复盘.md : 92–107

92: ## 五、第59集 段03 的 413（提交被网关挡回）
93: 
94: **16. HTTP 413 Request Entity Too Large**
95: 现象：段03 提交后立刻 failed，error 是一段带 WAF 脚本的 HTML，标题 413 Request Entity Too Large；任务状态 failed、resumable=false，outputs 为空。
96: 根因：该段挂 7 张图 + 2 段音色，7 张图原文件是 2048–3840 px 的 PNG，合计约 31.8 MB，转 base64 后请求体 40 MB 以上，被 `telecomAigw` 网关的 WAF 直接挡回（没进模型）。对照：段01 参考少、同通道能过。
97: 规则：视频节点参考图一律用**长边 1536 的 JPEG**（单张 0.1–0.2 MB），不要直接挂 2K–4K PNG；参考图本来不需要那么大的分辨率。
98: 做法：`ffmpeg -i a.png -vf scale=1536:1536:force_original_aspect_ratio=decrease:flags=lanczos -q:v 3 out.jpg`，再用图片节点 `node:setImage` 改指压缩版，连线与提示词完全不动。
99: 结果：压后 7 张合计 0.86 MB，段03 重新提交通过，任务 ID 39744504-415f-4429-944d-d150bc00faa3（running）。
100: 注意：413 发生在提交阶段，任务没接单；费用以「设置 → 账号 → 任务记录」里原任务 ID 的最终状态为准。
101: 
102: **17. 音频参考总时长超限（段09）**
103: 现象：段09 提交后 failed：`audio total duration (seconds) specified in the request must be less than or equal to 15.2 for model doubao-seedance-2-0 in r2v`。
104: 根因：该段挂了 3 条音色参考（Ruben 5.99s + Caleb 6.86s + Elena 7.97s ＝ 20.82s），超过 doubao-seedance-2-0 参考模式的 15.2 秒总时长上限。
105: 规则：音色参考每条截到 **4–5 秒**（音色只需一句完整话），整段挂几条就先算总和，超过 15.2s 必失败。三个角色同框时 4.2×3＝12.6s 安全。
106: 做法：`ffmpeg -ss 0.2 -t 4.2 -i 原音.mp3 -c:a libmp3lame -b:a 128k 新.mp3`，再 `node:setAudio` 改指短版；连线、ref 编号不动。
107: 结果：三条各 4.2s、总 12.6s，段09 重新提交通过，任务 ID ed812677-e2c4-4db2-8db5-50ab0bd241b9。
