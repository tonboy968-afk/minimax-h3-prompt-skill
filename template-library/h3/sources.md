# H3 模板来源索引与采集边界

采集时间：2027-01-01。以下链接用于溯源和后续人工复核；不代表所有内容都可直接复制。代码、提示词、模型、LoRA 和工作流分别适用各自 License / 平台条款。

## 1. 第一优先级：官方与模型卡

| 来源 | 链接 | 可提取内容 | 使用注意 |
| --- | --- | --- | --- |
| MiniMax-AI/MiniMax-H3 GitHub | https://github.com/MiniMax-AI/MiniMax-H3 | 官方 skill、T2VA/I2VA/FL2VA/L2VA/Ref2VA 示例、输入限制 | 先核对仓库 LICENSE；示例可学习结构，不大段搬运到本仓库 README。 |
| Base 提示词指南 | https://raw.githubusercontent.com/MiniMax-AI/MiniMax-H3/main/skills/h3-prompt-writing/references/base-en.txt | 三字段、关键帧路径、镜头时间轴、声音和音乐规则 | 官方英文结构优先。 |
| Full-Reference 指南 | https://raw.githubusercontent.com/MiniMax-AI/MiniMax-H3/main/skills/h3-prompt-writing/references/ref-en.txt | 六段式、`<Subject/Picture/Video/Audio N>`、`retention_analysis`、跨切台词 | ToonFlow `{{ref N}}` 是画布适配层，提交前仍需转成对应引用。 |
| ComfyUI H3 Prompt Guide | https://docs.comfy.org/tutorials/video/minimax/minimax-h3-prompt-guide | 官方运镜词、幅度/速度、切镜时间、对白格式 | 运镜只有 small/large amplitude、slow/fast speed 等受控值时最稳。 |
| ComfyUI 原生 H3 工作流 | https://docs.comfy.org/zh/tutorials/video/minimax/minimax-h3-native | 模型模式、分辨率、帧数、Turbo、参考视频/音频限制 | 快速动作在低步数 Turbo 下更容易被抹平。 |
| MiniMax 视频生成文档 | https://platform.minimax.ac.cn/docs/guides/video-generation | H3/H3 Max 时长、分辨率、参考素材数量、首尾帧规格 | API、本地 ComfyUI、ToonFlow 节点参数不完全一致。 |
| MiniMax H3 亮点示例 | https://platform.minimaxi.com/docs/guides/video-prompt | 品牌、短剧、游戏、国风等场景示例 | 示例偏 API 产品文案，需转成可执行时间轴。 |
| HuggingFace 官方模型 | https://huggingface.co/MiniMaxAI/MiniMax-H3 | 可复现案例和模型说明 | 模型权重条款独立。 |

## 2. 本地/社区微调与工作流

| 来源 | 链接 | 用途 |
| --- | --- | --- |
| DataifyResearch/Minimax-h3_Singularity_V3 | https://huggingface.co/DataifyResearch/Minimax-h3_Singularity_V3 | 用户当前使用的 Singularity V3 方向；主体、动作、环境、运镜、风格清晰，避免重复。 |
| WarmBloodAban/Minimax-h3_Singularity | https://huggingface.co/WarmBloodAban/Minimax-h3_Singularity | V2 模型卡与历史提示词经验；V3 迁移后参数需重新验证。 |
| Comfy-Org/MiniMax-H3 | https://huggingface.co/Comfy-Org/MiniMax-H3 | ComfyUI 官方打包模型与工作流依赖。 |
| Alissonerdx/Minimax-H3-ComfyUI | https://huggingface.co/Alissonerdx/Minimax-H3-ComfyUI | 社区 ComfyUI 部署、动作/表情相关生态入口；具体 LoRA 许可以模型页为准。 |
| Civitai 搜索：MiniMax H3 | https://civitai.com/search/models?query=MiniMax%20H3 | Checkpoint、LoRA、Workflow；重点看 Cinematic、Motion、Face、LongForge、Advanced Filmmaking 等分类。 |

Civitai 检索 API（只读）：

```powershell
Invoke-RestMethod "https://civitai.com/api/v1/models?query=minimax%20h3&limit=20"
```

Civitai 更偏模型和工作流，不是提示词教程；入库时记录模型版本、基础模型、LoRA 权重、工作流 JSON 和实测种子，不把工作流名称当成提示词模板。

## 3. 动作密度、抽帧质检与长镜头

| 来源 | 链接 | 高价值点 |
| --- | --- | --- |
| ModelScope：用 H3 做角色 PV | https://www.modelscope.cn/posts/435952 | 时间分段、动作从第一帧启动、惯性、视差、LOCKS、ffmpeg 8fps 联系表、四层审核、尾部停住/滑行/手变长等故障表。 |
| Fuser H3 Prompt Guide | https://fuser.studio/articles/minimax-h3-prompt-guide | 实测连续多个运镜会被扩写器切成多个镜头；单镜头建议一个运镜并显式 `one continuous shot, no cuts`。 |
| KitCut 本地 8GB H3 实践 | https://kitcut.ai/blog/minimax-h3-local-8gb-gpu | 六段式字数下限、可见文字、静态镜头和本地生成失败经验。 |
| shinshin86/comfy-agent H3 文档 | https://raw.githubusercontent.com/shinshin86/comfy-agent/HEAD/docs/minimax-h3-prompting.md | 时长与叙事拍数匹配、10s 内 2–3 拍、15s 才适合时间码镜头表。 |
| xolo88/working H3 Guide | https://github.com/xolo88/working | 单镜头动作过多会乱序；按“景别→站位→外观→单一主动作→表情→运镜→声音”组织。 |
| KursatAs/ComfyUI-H3-Multishot-Advance | https://github.com/KursatAs/ComfyUI-H3-Multishot-Advance | 独立片段 `---` 与片段内 `[Shot N]` 的层级区别；连续性模式不等于生成模式。 |

## 4. 短剧台词、多人交互与空间调度

| 来源 | 链接 | 可迁移方法 |
| --- | --- | --- |
| 掘金：AI 短剧成本与六条提示词经验 | https://juejin.cn/post/7708805885188243483 | 一段一件事、先空间后动作、承接上一镜、口头/内心/画外分开、听者反应、参考素材点名、固定音色。 |
| MagicBoat：AI 微短剧对话视线 | https://www.magicboat.net/mobile/en/blog/ai-microdrama-dialogue-eyelines | 轴线、左右视线、共享道具、空间锚定镜、反应镜/道具插入镜、J-cut/L-cut。 |
| 火山引擎 Seedance 2.0 指南 | https://www.volcengine.com/docs/82379/2222480 | 主体定义、肢体细化、低缓连续动作、动作过渡、情绪外化表；跨模型方法需按 H3 实测校准。 |
| 掘金：H3 人脸僵硬/Face Motion | https://juejin.cn/post/7722382025470967859 | 表情迁移 LoRA、头部网格、眼神/抬头时机仍需单变量复测；不要只靠“表情自然”。 |
| 掘金：全本地自动短剧 skill | https://juejin.cn/post/7699820746461560859 | 固定音色描述、音频参考只继承音色、角色/场景参考图与文字描述避免打架。 |

## 5. 社区提示词合集与代码项目

| 来源 | 链接 | 处理方式 |
| --- | --- | --- |
| 掘金：H3 视频提示词合集介绍 | https://juejin.cn/post/7669241080844517385 | 作者称 222 条、MIT 开源；需找到实际仓库后核对 LICENSE、原始提示词与“重构提示词”标注。 |
| GitHub 搜索：`minimax h3 prompt` | https://github.com/search?q=minimax+h3+prompt&type=repositories | 候选仓库很多，按 LICENSE、最近更新、真实 issue/提交、是否含工作流和测试筛选；不按 star 数直接信任。 |
| GitHub 搜索 API | `https://api.github.com/search/repositories?q=minimax+h3+prompt&per_page=20` | 只读查询；记录 full_name、license、pushed_at、stargazers_count。 |
| 掘金搜索 | https://juejin.cn/search?query=MiniMax%20H3%20%E6%8F%90%E7%A4%BA%E8%AF%8D | 关键词：运镜、动作、特效、R2V、Ref2VA、ComfyUI、短剧、口型、尾帧、变脸。 |
| Civitai 搜索 | https://civitai.com/search/models?query=MiniMax%20H3 | 找工作流内嵌提示词、LoRA 触发词和示例视频。 |

## 6. 入库规则

每条外部模板进入本库前记录：

```yaml
id: source-yyyy-mm-dd-001
title:
author:
url:
license: unknown | MIT | Apache-2.0 | GPL-3.0 | CC-BY | other
model: H3-Base | H3-Ref2VA | Singularity | other
duration_s:
mode: T2VA | I2VA | FL2VA | L2VA | Ref2VA | ToonFlow-R2V
categories: [expression, motion, vfx, power, interaction, blocking, camera, density, audio]
verified_by_us: false
changes: 仅总结方法 / 原创改写 / 复制原文（需许可）
notes:
```

- License 不明时只保留链接和方法摘要，不复制长提示词。
- GPL/AGPL 代码不混入 MIT 脚本；可通过独立进程或仅参考思路实现。
- 社区“万能模板”必须标注模型版本和生成参数；没有成片/抽帧证据时标记为未验证。
- 与本仓库实测冲突时，以用户当前 ToonFlow + 本地 H3 R2V 出片结果为准。
