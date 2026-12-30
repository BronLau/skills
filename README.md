# Codex Skills

个人维护的 Codex Skills 集合。

## Skills

### cl-write-prd

根据当前会话中已确认的原型、交互与业务决策，在指定的飞书文档中编写或更新万镜台 AI 需求文档。

- **开始写作**　文档只有标题且未指定大纲或具体写法时，先给出建议大纲，等确认后分阶段写入。指定章节或要求直接写时，按授权范围执行。要求先预览时，确认后再写入。
- **组织内容**　根据本次变化设计大纲和 Prompt 结构，按需参考飞书范本。核心决策优先使用可编辑的飞书原生画板，验收标准按能力模块使用文档待办复选框。
- **页面设计**　实际写入或更新 PRD 时检查万镜台 AI 原型，有变化才同步到同一公开站点。默认插入相应的在线原型链接和已确认的页面截图，仅在明确要求时提供离线 HTML。手动配图或无法取得合格截图时用黄色“截图内容描述”占位。局部补图保留范围外的原型入口和其他页面。
- **更新已有内容**　按块编辑并回读校验，保留范围外内容。遇到版本冲突、写入权限不足或无法确认写入结果时停止写入并说明原因。

#### 调用示例

```text
使用 $cl-write-prd，根据本次确认的原型和需求，开始编写万镜台 AI 需求文档 <飞书文档链接>
使用 $cl-write-prd，只补充“批量导入”失败弹窗的截图 <飞书文档链接>
```

### [cl-debug](cl-debug/SKILL.md)

提供 `user_input_id` 或 `taskid` 后，逐条排查万镜台 AI 任务的失败原因、卡点、重试和交付结果。只发完整任务号也能启动排查。调用量、成本、成功率等统计分析不触发此技能。

默认在已授权的生产环境只读查询，遵循对话中指定的环境。公开版提供排查流程，查询依赖本机已有的只读工具或用户提供的记录。

从 v1.1.0 起，逐条排查 5 条及以上任务时自动生成[交互数表](cl-debug/references/result-tables.md)，支持按状态、模型和渠道筛选，按耗时排序，并可展开失败原因、重试和阶段时间线。复杂链路或明确要求时，少量任务也可使用。公开版的渲染脚本只读取脱敏摘要和内置模板，使用 Python 3 标准库，无法内嵌时回退到 Markdown 明细表。

#### 调用示例

```text
user_input_id=123456
使用 $cl-debug 排查测试环境中 taskid=example_123456 卡在生成中的原因
```

### ai-character-cards

根据人物参考图片提炼可编辑特征，统筹设计有面容差异的原创写实人物，使用 Codex 内置生图批量生成四视图角色卡。

核心流程：

1. 综合参考图，按 8 项结构提炼面部特征，确认修改项和生成数量；
2. 规划每个人的面部比例、主要辨识点及五官配合，再补齐妆造；
3. 分角色文生图，检查面孔差异与四视图一致性，交付原图、角色资料、实际提示词和本地预览。

调用示例：

```text
使用 $ai-character-cards，分析我上传的人物图片，确认特征和数量后生成一批有面容差异的写实四视图角色卡。
```

### v2role-card

从上传的视频中识别主要人物、抽取关键帧和分析视觉风格，并为每个目标角色生成一张与源视频风格一致的 16:9 四视图角色卡。

核心流程：

1. 解析视频并生成带时间点的候选帧与联系表；
2. 提议主要角色数量，整理每个角色的外貌、发型、服装、体态、身份识别锚点和视频风格；
3. 沿用用户已明确的角色和风格，按需预览并合并确认未决事项。
4. 分角色整理身份与服装参考图；
5. 生成左侧正面头肩大特写、右侧全身正面/90 度侧面/背面的单行角色卡；
6. 校验身份、服装、角度、构图和 16:9 比例后交付。

调用示例：

```text
使用 $v2role-card 为我上传的视频中的每位主要角色制作一张沿用原片风格的 16:9 四视图角色卡。
```

### image-role-card

根据一张或多张静态参考图，为已有角色制作 16:9 四视图卡。沿用原图画风，优先保留动物、吉祥物、怪兽、机甲和玩偶等角色的轮廓、部件连接、非对称标记和材质。对原图未展示的部位，按其对辨识度的影响请求补图或标注推断。

在本机填写 Vidu Key 后可以使用 GPT-Image-2.6 生图。Codex 也可使用内置生图，其他智能体可调用宿主已接入的图生图工具。[Vidu 配置](image-role-card/references/vidu-image.md) · [其他生图工具](image-role-card/references/image-backend.md)

```text
使用 $image-role-card 为我上传的角色图片制作四视图卡，尽量还原原图。
```

### video-reverse-replicate-product

输入一段成片视频和可选的 1-3 张同一目标产品图片，输出一套可复刻的生产素材包：分镜大纲、角色/场景/产品参考图、段级生视频提示词，以及可选的复刻成片。提供产品图时保留原片剧情与产品调度，把原片产品替换为用户产品；不提供时保持原流程。

与底座 `video-reverse-replicate` 的四点差异：

- 角色参考图走抽帧 I2I：按角色卡出现镜头从原片抽 3 张候选帧，按用户选择或明确委托定稿后与角色卡 Prompt 一起图生图，帧锁身份、Prompt 锁构图。
- 成片全程无字幕，由提示词控制而非后期裁剪；
- 生成段时长上限由 ≤15s 放宽到 ≤30s，段越少跨段衔接点越少；
- 可选产品替换：原片控制产品的数量、位置、尺度、朝向和光影，用户图片控制造型、包装、材质与品牌标识，多图共同定义同一个产品。

参考图选定后核对身份和产品映射，有歧义或用户要求预览时再请其确认。选帧不代表授权外发或付费。视频仅在明确要求且授权范围清楚时生成。

调用示例：

```text
使用 $video-reverse-replicate-product 复刻这段视频，并把里面的产品替换成我提供的产品图。
```

### video-white-model-prompt

从唯一参考视频生成近白远黑的单目相对深度白模，或由 Qwen 3.8 Omni Flash 提取结构化原片事实、Qwen 3.8 Max 核验事实并绑定替换素材，再由程序组装提示词，调用 Doubao Seedance 生成分段成片。

三种产出范围：仅白模、白模+提示词+Seedance 成片、无白模+提示词+Seedance 成片。不支持只反推提示词。

核心特点：

- 合并收集必要缺项和配置来源，按需逐步引导，沿用已提供的信息。
- 分段时长可选 15s（Seedance 2.0）或 30s（Seedance 2.5）；
- 按公共规范输出“主体与场景定义 → 整体视听设定 → 分镜与声音”，使用统一镜头标题和声音标记；
- 第一阶段在所需授权齐全且预检通过后开始。Max 纠正通过校验后自动采纳。展示完整提示词和生成范围，获得提交授权后创建视频任务。
- 精确镜头时间保留在结构化事实和分段计划中，正文用近似整秒显示；视频下载校验后先交付，按用户要求做内容检查。
- 密钥只从环境变量或本机 Key 文件读取，不要求用户在聊天中粘贴。

调用示例：

```text
使用 $video-white-model-prompt 把这段参考视频生成白模，并反推提示词生成 Seedance 成片。
```

## 本地安装

将 Skill 目录复制或软链接到 Codex Skills 目录：

```bash
mkdir -p ~/.codex/skills
ln -s /absolute/path/to/skills/cl-write-prd ~/.codex/skills/cl-write-prd
ln -s /absolute/path/to/skills/cl-debug ~/.codex/skills/cl-debug
ln -s /absolute/path/to/skills/ai-character-cards ~/.codex/skills/ai-character-cards
ln -s /absolute/path/to/skills/v2role-card ~/.codex/skills/v2role-card
ln -s /absolute/path/to/skills/image-role-card ~/.codex/skills/image-role-card
ln -s /absolute/path/to/skills/video-reverse-replicate-product ~/.codex/skills/video-reverse-replicate-product
ln -s /absolute/path/to/skills/video-white-model-prompt ~/.codex/skills/video-white-model-prompt
```

安装后可在新的 Codex 对话轮次中使用对应的 `$skill-name` 触发。

## 密钥与配置

两个视频类 Skill 需要模型 API Key，均只从环境变量或本机 Key 文件读取，不在仓库中保存任何凭证：

- `video-reverse-replicate-product`：`DASHSCOPE_API_KEY`，需开通 qwen3.8-max、qwen3.5-omni-plus、qwen-image-3.0-pro、wan3.0-video；依赖 `pip install openai dashscope pillow`。
- `video-white-model-prompt`：`DASHSCOPE_API_KEY` 用于 Qwen；Ark 配置中的 `ARK_API_KEY` 用于 Seedance，人物素材库另使用同一 Ark 配置文件中的 `accessKey`、`secretKey`；带白模或待上传素材时使用独立 TOS 配置文件，TOS 凭证仅用于 STS/TOS 上传；依赖见 `video-white-model-prompt/requirements.txt`。

深度模型路径可通过 `DEPTH_ANYTHING_MODEL` 环境变量或 `--depth-model` 指定，也可放在 `video-white-model-prompt/models/` 下。
