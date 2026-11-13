# JSON 模板字段填写规范

## 定位

本文档为 `assets/templates/` 下四个 JSON 模板提供逐字段填写说明、示例和常见错误。所有模板包含 `schema_version` 字段，修改结构时必须递增版本号并记录变更。

---

## 通用规范

### 项目 ID 命名

```
PRJ-YYYYMMDD-v01
```

- `YYYYMMDD`：项目创建日期
- `v01`：版本号，每次重大修改递增

### 时间格式

所有时间字段使用 `YYYY-MM-DD HH:mm:ss` 格式。

### 枚举字段

枚举类型字段必须从模板给出的选项中选择，禁止自造值。如确需新增，先更新模板的 `schema_version`。

---

## 一、project_brief.template.json（项目简报）

**schema_version**: 1.0
**用途**: 记录项目目标、受众、渠道、KPI 与核心信息矩阵。

### 顶层字段

| 字段 | 类型 | 必填 | 填写规范 | 示例 |
|:---|:---|:---|:---|:---|
| `project_id` | string | ✅ | 按通用规范命名 | `PRJ-20260917-v01` |
| `project_name` | string | ✅ | 简洁明确的项目名 | `地铁悬疑短片_林晚` |
| `input_type` | enum | ✅ | 从枚举中选择用户输入类型 | `rough_idea` |
| `target_output` | enum | ✅ | 期望产出类型 | `full_pipeline` |
| `target_model` | string | ✅ | 目标生成模型，取值须能归入一个**模型家族**（`seedance_2.5` / `minimax_h3` / `jimeng_2.1` 等；判定表见 [01-intake.md](01-intake.md) 维度四） | `seedance_2.5` |
| `aspect_ratio` | enum | ✅ | 画幅比例 | `9:16` |
| `duration_seconds` | number | ✅ | 总时长（秒），必须为正数 | `60` |
| `release_platform` | enum | ✅ | 发布平台/类型 | `short_drama` |
| `audience` | string | ✅ | 目标受众描述 | `18-35岁都市女性，悬疑题材爱好者` |
| `needs_audio` | boolean | ✅ | 是否需要音频 | `true` |
| `needs_dialogue` | boolean | ✅ | 是否有对白 | `true` |
| `missing_info` | array | 可选 | 缺失的关键信息列表 | `["角色具体年龄", "场景城市"]` |
| `default_fill_strategy` | array | 可选 | 对缺失信息的默认补全策略 | `["角色年龄默认28岁", "场景默认一线城市"]` |

### project_brief 子对象

| 字段 | 类型 | 必填 | 填写规范 |
|:---|:---|:---|:---|
| `content_goal` | string | ✅ | 内容目标，一句话说明本片要达成什么 |
| `audience` | string | ✅ | 与顶层 audience 一致或更细化 |
| `distribution_channel` | string | ✅ | 分发渠道，如抖音/快手/B站/视频号 |
| `kpi` | array | ✅ | 关键指标，默认包含完播率/平均观看时长/互动率/转化率 |
| `core_message_matrix` | array | ✅ | 核心信息矩阵，见下方说明 |

### core_message_matrix 数组元素

| 字段 | 类型 | 必填 | 填写规范 | 示例 |
|:---|:---|:---|:---|:---|
| `message` | string | ✅ | 要传达的核心信息 | `普通人在高压下也会做出勇敢选择` |
| `priority` | enum | ✅ | high/medium/low | `high` |
| `viewer_action` | string | ✅ | 期望观众看完后的行为 | `点赞并评论"林晚加油"` |
| `constraint` | string | 可选 | 传达该信息的限制条件 | `必须在前10秒内建立悬念` |
| `target_shot` | string | 可选 | 该信息应在哪个镜头/段落出现 | `第一段Hook` |

### 填写示例（核心信息矩阵）

```json
"core_message_matrix": [
  {
    "message": "林晚是一个看似普通但内心坚韧的女性",
    "priority": "high",
    "viewer_action": "对角色产生共情",
    "constraint": "通过动作细节展现，不用旁白",
    "target_shot": "02-1（Build段角色瞬间镜）"
  }
]
```

---

## 二、project_assets.template.json（资产库）

**schema_version**: 2.0
**用途**: 六类视觉资产库与状态追踪，含角色、场景、道具、特效、光线、色彩基调、音频、关联关系及变更日志。

### 顶层字段概览

| 字段 | 类型 | 说明 |
|:---|:---|:---|
| `characters` | array | 角色资产数组 |
| `scenes` | array | 场景资产数组 |
| `props` | array | 道具资产数组 |
| `effects` | array | 特效资产数组（v2.0新增） |
| `lighting` | array | 光线资产数组（v2.0新增） |
| `style` | array | 色彩基调数组（原 styles，前缀从 V 改为 S） |
| `audio` | array | 声音策略数组 |
| `asset_relations` | array | 资产关联关系数组（v2.0新增） |
| `asset_change_log` | array | 资产变更日志 |
| `action_index` | array | 动作索引 |

### characters 数组元素

| 字段 | 类型 | 必填 | 填写规范 | 示例 |
|:---|:---|:---|:---|:---|
| `id` | string | ✅ | C+序号 | `C01` |
| `name` | string | ✅ | 角色名 | `林晚` |
| `type_label` | enum | ✅ | 主角/反派/配角/路人 | `主角` |
| `appearance` | string | ✅ | 详细面容描述，禁止抽象词 | `短发及耳，发尾微翘，左眼下方一颗小痣` |
| `costume` | string | ✅ | 服装描述 | `深灰色双排扣西装，金色纽扣，白衬衫` |
| `appearance_anchors` | array | ✅ | 3-5个跨镜头不可变特征 | `["短发及耳发尾微翘", "左眼下方小痣", "深灰双排扣西装", "金色纽扣", "左手银色手表"]` |
| `color_anchors` | object | ✅ | 主色+辅色+光效色，具体色值 | `{"primary": "#4A4A4A", "secondary": "#D4AF37", "light_effect": "#FFFFFF"}` |
| `expression_range` | array | ✅ | 主要表情列表 | `["疲惫皱眉", "咬牙", "无奈叹气", "嘴角微扬"]` |
| `action_range` | array | ✅ | 主要动作列表 | `["拉吊环", "挥拳", "靠墙", "掏手机"]` |
| `related_props` | array | 可选 | 关联道具 ID | `["P01", "P03"]` |
| `locked` | array | ✅ | 不可改变项摘要 | `["发型", "痣位置", "西装款式颜色"]` |

### state_tracking 子对象（角色/道具共用）

| 字段 | 类型 | 说明 |
|:---|:---|:---|
| `costume` | string | 当前服装状态（换装/破损/沾水） |
| `injury` | string | 受伤状态 |
| `emotion` | string | 当前情绪 |
| `position` | string | 当前位置 |
| `held_props` | array | 当前持有的道具 ID |

### scenes 数组元素

| 字段 | 类型 | 必填 | 填写规范 | 示例 |
|:---|:---|:---|:---|:---|
| `id` | string | ✅ | M+序号 | `M01` |
| `name` | string | ✅ | 场景名 | `地铁车厢` |
| `space` | string | ✅ | 空间结构描述 | `单侧车门，另一侧广告灯箱，顶部环形扶手` |
| `entrances` | array | ✅ | 出入口列表 | `["车厢两端滑动门"]` |
| `fixed_props` | array | ✅ | 固定道具列表 | `["座椅", "扶手", "吊环", "广告灯箱"]` |
| `environment_personality` | string | ✅ | 环境性格，禁止只写地点 | `冷白灯光被车窗外霓虹反复扫过，空车厢里只有广告声` |
| `lighting_base` | object | ✅ | 主光+辅光+氛围光 | `{"key_light": "冷白顶灯4000K", "fill_light": "车窗霓虹蓝紫", "ambient_light": "广告灯箱暖黄"}` |
| `movable_elements` | array | 可选 | 可动元素 | `["晃动的吊环", "飞驰的窗外光影", "闪烁的广告灯箱"]` |
| `related_assets` | array | 可选 | 关联资产 ID | `["C01", "P02"]` |

### props 数组元素

| 字段 | 类型 | 必填 | 填写规范 | 示例 |
|:---|:---|:---|:---|:---|
| `id` | string | ✅ | P+序号 | `P01` |
| `name` | string | ✅ | 道具名 | `银色录音笔` |
| `appearance` | string | ✅ | 详细外观描述 | `圆柱形铝合金机身，长约10cm，表面拉丝纹路` |
| `color_anchors` | object | ✅ | 主色+辅色 | `{"primary": "#C0C0C0", "secondary": "#FF0000"}` |
| `size_ratio` | string | ✅ | 尺寸/比例 | `长约10cm，直径约1.5cm，可握于掌心` |
| `material` | string | ✅ | 材质 | `铝合金压铸机身，表面拉丝纹路，顶部塑料按键` |
| `story_function` | string | ✅ | 剧情功能 | `录音设备，录制时顶部红灯常亮` |
| `related_character` | string | 可选 | 关联角色 ID | `C01` |
| `is_key` | boolean | ✅ | 是否为关键道具 | `true` |
| `rationality_check` | object | 可选 | 合理性检查（武器/工具类必填） | `{"grip_structure": "单手持握", "balance": "重心居中", "wear_marks": "机身有细微划痕"}` |

### effects 数组元素（v2.0 新增）

| 字段 | 类型 | 必填 | 填写规范 | 示例 |
|:---|:---|:---|:---|:---|
| `id` | string | ✅ | V+序号 | `V01` |
| `name` | string | ✅ | 特效名 | `录音笔红光脉冲` |
| `type` | enum | ✅ | 光效/粒子/法阵/爆炸/残影/天气特效 | `光效` |
| `appearance` | string | ✅ | 外观描述 | `顶部红色指示灯发出脉冲式红光，光晕半径约2cm` |
| `color` | object | ✅ | 主色+渐变+峰值 | `{"primary": "#FF0000", "gradient": "#FF6666", "peak": "#FFFFFF"}` |
| `trigger_condition` | string | ✅ | 触发条件，必须可验证 | `C01按下录音笔按键时触发，录制期间持续` |
| `dynamic_description` | string | ✅ | 动态描述 | `脉冲式明暗交替，周期约1秒，光晕随呼吸微微扩散收缩` |
| `related_assets` | array | 可选 | 关联资产 ID | `["P01", "C01"]` |
| `scene_interaction` | string | 可选 | 与场景互动 | `红光在C01手指和车厢地板上投下微弱红色反光` |

### lighting 数组元素（v2.0 新增）

| 字段 | 类型 | 必填 | 填写规范 | 示例 |
|:---|:---|:---|:---|:---|
| `id` | string | ✅ | L+序号 | `L01` |
| `light_type` | enum | ✅ | 自然光/人工光/混合光 | `混合光` |
| `direction` | string | ✅ | 光源方向 | `顶部正下方投射，辅光从车窗侧面打入` |
| `color_temperature` | object | ✅ | 主光+辅光色温 | `{"key": "4000K冷白", "fill": "6500K冷蓝"}` |
| `shadow_ratio` | string | ✅ | 阴影比例 | `软阴影，阴影浓度约30%` |
| `time_weather` | string | ✅ | 时间天气 | `夜晚，室外阴雨` |

### style 数组元素

| 字段 | 类型 | 必填 | 填写规范 | 示例 |
|:---|:---|:---|:---|:---|
| `id` | string | ✅ | S+序号（原 V 改为 S） | `S01` |
| `primary_color` | string | ✅ | 主色调，具体色值 | `#2C3E50` |
| `saturation` | enum | ✅ | 高饱和/中饱和/低饱和/去饱和 | `低饱和` |
| `contrast_style` | enum | ✅ | 高对比/中对比/低对比/胶片对比 | `中高对比` |
| `visual_style` | string | 可选 | 视觉风格描述 | `冷灰蓝调，暗部偏蓝青，亮部偏冷白` |
| `applicable_scenes` | array | 可选 | 适用场景/段落 | `["全片通用，段5回忆段落除外"]` |
| `forbidden` | array | 可选 | 禁止项 | `["暖色滤镜", "高饱和绿植"]` |

### asset_relations 数组元素（v2.0 新增）

| 字段 | 类型 | 必填 | 填写规范 | 示例 |
|:---|:---|:---|:---|:---|
| `relation_type` | enum | ✅ | 关联类型 | `角色-道具` |
| `from_asset` | string | ✅ | 起始资产 ID | `C01` |
| `to_asset` | string | ✅ | 目标资产 ID | `P01` |
| `relation_desc` | string | ✅ | 关系描述 | `林晚持有并使用录音笔` |
| `bidirectional` | boolean | ✅ | 是否双向关联 | `true` |

### 填写示例（资产关联关系）

```json
"asset_relations": [
  {"relation_type": "角色-道具", "from_asset": "C01", "to_asset": "P01", "relation_desc": "林晚持有录音笔", "bidirectional": true},
  {"relation_type": "角色-特效", "from_asset": "C01", "to_asset": "V01", "relation_desc": "林晚触发红光", "bidirectional": true},
  {"relation_type": "场景-光线", "from_asset": "M01", "to_asset": "L01", "relation_desc": "地铁车厢对应混合光", "bidirectional": false}
]
```

---

## 三、version_log.template.json（版本日志）

**schema_version**: 1.0
**用途**: 追踪资产、分镜、Prompt、生成各阶段的版本变更与回滚路径。

### versions 数组元素

| 字段 | 类型 | 必填 | 填写规范 | 示例 |
|:---|:---|:---|:---|:---|
| `version_id` | string | ✅ | 版本唯一标识 | `storyboard_v02` |
| `type` | enum | ✅ | project/asset/prompt/generation/repair | `asset` |
| `object_id` | string | ✅ | 变更对象 ID | `C01` |
| `changed_at` | string | ✅ | 变更时间 | `2026-09-17 14:30:00` |
| `change_summary` | string | ✅ | 变更摘要 | `林晚服装从黑色西装改为深灰色双排扣西装` |
| `rollback_to` | string | 可选 | 回滚目标版本 | `assets_v01` |
| `accepted_shots` | array | 可选 | 本版本接受的镜头 | `["01", "02-1", "03"]` |
| `discarded_shots` | array | 可选 | 本版本废弃的镜头 | `["02-2"]` |
| `failure_causes` | array | 可选 | 失败原因 | `["角色面部漂移", "道具颜色不一致"]` |
| `final_score` | number | 可选 | 最终评分（0-100） | `85` |

### 版本号命名规范

| 对象 | 格式 | 示例 |
|:---|:---|:---|
| 分镜稿 | `storyboard_v{NN}` | `storyboard_v01` |
| 资产库 | `assets_v{NN}` | `assets_v02` |
| 完整项目 | `PRJ-YYYYMMDD-v{NN}` | `PRJ-20260917-v01` |
| Prompt | `prompt_{对象}_v{NN}` | `prompt_C01_face_v03` |

---

## 四、authority_reference_check.template.json（权威资料对照）

**schema_version**: 1.0
**用途**: 记录联网权威资料的来源级别、对照模块、采用/不采用原因和版本影响。

### 资料来源级别

| 级别 | 定义 | 用途 |
|:---|:---|:---|
| 一级 | 官方产品/平台/标准文档 | 可用于纠偏正式规则 |
| 二级 | 专业组织与行业教材 | 可用于纠偏正式规则 |
| 三级 | 高校课程、出版社教材、同行评议论文 | 用于补充术语和理论 |
| 四级 | 博客、论坛、经验帖 | 仅作现象参考，不得写成正式规则 |

### records 数组元素

| 字段 | 类型 | 必填 | 填写规范 | 示例 |
|:---|:---|:---|:---|:---|
| `level` | enum | ✅ | 一级/二级/三级/四级 | `一级` |
| `domain` | string | ✅ | 对照领域 | `镜头语言` |
| `source` | string | ✅ | 资料来源名称 | `Seedance 2.5 官方技术文档` |
| `url` | string | ✅ | 资料链接 | `https://...` |
| `use` | string | ✅ | 采用内容/不采用原因 | `采用：单镜头运动变量不超过2个的建议` |

### 采用规则

- 一级和二级资料可用于纠偏正式规则
- 三级用于补充术语和理论
- 四级不得写成正式规则，仅作现象参考

---

## 五、常见错误

| 错误 | 正确做法 |
|:---|:---|
| 色彩锚点只写"红色""蓝色" | 必须写具体色值，如 `#FF0000` |
| 外观锚点少于3个 | 主要角色必须3-5个不可变特征 |
| 特效资产混入道具或场景 | 特效必须独立登记为 V-类 |
| 资产状态变化覆盖原始版本 | 必须登记新版本（如 C01-v2），不覆盖 |
| 枚举字段自造值 | 必须从模板选项中选择，新增需先升级 schema_version |
| 关联关系只写单向 | 角色-道具等关系应标记 bidirectional: true |
| 版本日志不记录回滚路径 | 每次变更必须记录 rollback_to 或说明无需回滚 |
