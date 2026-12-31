---
name: h3-video-prompt
description: 为 MiniMax H3 视频模型编写与校验可执行提示词，覆盖本地 ComfyUI 帧网格英文模式与 ToonFlow 中文六键（{{ref N}}、整数秒 duration）模式；另配「提示词前置」剧本黄金开场/留存钩子/台词审核工具（红果黄金开场方法论+漫剧爆款留存+剧本医生规则），以及面部表情、运动动作、特效力量、多人交互、空间调度、运镜与动作帧密度模板库。用户写 H3 提示词、检查提示词能否交付、排查「话说完了画面没停」「半截台词」「OS 张嘴念旁白」「参考槽错位/变脸/服饰写两遍」「站位不一致」「角色没说完话别人走远」「剧情没头没尾跳戏」「全固定镜头死板」「一镜塞太多动作/慢动作/特效」「开场配角先说话/空镜拖沓留不住人」时使用。不直接调用生成。
license: MIT
---

# H3 视频提示词工程

把「这一镜要拍什么」翻译成 **H3 能按时间轴精确执行**的文本，并用校验器拦下结构性错误。
主线负责提示词与前置剧本审核：**不调用媒体生成工具、不直接改用户画布文件**。

## 零、先选路线（重要：两套参数/标签体系不要混用脚本）

| 你的生产环境 | 写作规范参考 | 提示词校验脚本 | 时长单位与引用符号 |
|---|---|---|---|
| **本地 ComfyUI 直接提交帧数**（英文正文/英文模板为主） | `references/writer-system.md` + `cadence-spec.md` + `tts-performance.md` | `scripts/h3_prompt_lint.py` | `17k+5` 帧数网格；`<Picture N>`；英文四维表演标签 |
| **ToonFlow 本地画布六键**（`tela-minimax-h3` R2V；结构为六键，音频正文优先英文） | `references/toonflow-sixkey-guide.md` | `scripts/toonflow_sixkey_lint.py` + `scripts/h3_audio_language_check.py` | 节点整数秒 `duration` 5–10s；`{{ref N}}`（或 `<Picture N>`）；`(S1)` + `<d>[Chinese]`；`<d>` 外不写中文导演说明 |

> **为什么不能混跑**：实测 29 条经人工验收合规的 ToonFlow 中文六键提示词，拿默认 `h3_prompt_lint.py` 审会得到 **29/29 INVALID（100% 假阳性）**：`NO_REF_LABEL`(29/29，因写 `{{ref N}}`)、`DURATION_UNSTATED`(29/29，因 duration 在节点参数里)、`TL_OVERLAP`(42 处，把「发声时间窗 X–Y秒」当成动作分段)、`SPATIAL_UNANCHORED`(27/29)。反过来用 `toonflow_sixkey_lint.py` 审英文 ComfyUI 提示词也不适用——按上表选对应脚本。

## 〇.5、做短剧 / 漫剧时：先审剧本留存，再写提示词（防「格式全对但没人看」）

如果用户在做短剧/漫剧分镜，或者反馈「开场配角说话」「一张空纸占 6 秒」「主角很久不开口」「台词半截」「剧情跳戏」「全固定镜头死板」「站位变来变去」，**不要一上来就改提示词格式**：

1. **第一步：审剧本/分镜网感**（参考 `references/hongguo-opening-and-script-doctor.md`）：
   - 红果官方黄金开场：核心「**节奏不在展开，而在爆破**」「**台词像子弹而非棉花**」；黄金开场五要素（主角立刻在场、身份/处境一句话说清、性格反差立人设、核心卖点露信号、当下危机钩子）。
   - 跑审核脚本（支持分镜 beats JSON、六键提示词 JSON、纯剧本文本 `.txt/.md`）：
     ```bash
     python scripts/script_hook_doctor.py ep01.json --protagonist 主角名 --payoff-keywords 剑落,护短,反转 --json-out report.json
     python scripts/script_hook_doctor.py --selftest
     ```
   - 硬指标红线：第一句人声尽量主角先说；主角首次发声 ≤3s（>15s 判 FAIL）；禁止非特写开场 5–6s 无口播道具空镜；前 30s 主角人声占比建议 ≥50%；非必要禁空镜 0 动作（1s 左右特写除外）；本集承诺的核心爽点在本集内先兑现，断集再留具体新危机尾钩。
   - 提示词语速受 H3 原生 TTS 约束：红果成片快常靠后期倍速，H3 不能照搬塞字。动嘴台词按 **4.7–5.5 字/秒（上限 5.6）**、OS 按 **5.0–5.6 字/秒** 配发声时间窗，靠「减字、减空镜、OS 提前 ≤0.5s 开念、连珠炮吐槽交代现状、主角松弛玩世不恭姿态反差」提节奏，不靠硬切半截句凑字。但也不能走向另一极端：S14–S21 实测 6–8s 仅 12–22 字且句后长停顿，剪完撑不起一集；除动作爆点/关键情绪镜外，按 5s≈18–24、6s≈22–28、7s≈26–32、8s≈30–38 字配置，台词 0.5s 内进入并删掉句后长等待。
2. **第二步：把分镜/六键提示词写入画布或交付前**，再跑对应提示词校验器（ToonFlow 用 `toonflow_sixkey_lint.py`，ComfyUI 用 `h3_prompt_lint.py`）。ToonFlow/H3 出片前额外运行 `h3_audio_language_check.py`：`<d>` 外中文导演说明可能被整段朗读，中文只保留在台词标签内，画外音使用 `says in an off-screen voiceover` 并锁唇。
3. **解决四大画面顽疾的具体写法**（站位漂移、A 没说完 B 走远、剧情断片「我去接新人→半夜抄作业」、全 Static Shot 死板）：见 `references/toonflow-sixkey-guide.md` 第五节（场景空间锚点表+机位扇区锁+地标参照；非说话人发声窗内原地微动作锁+大位移动作排到台词说完后；上镜落幅=下镜起幅+道具状态台账+因果桥砍废戏；一镜一主运镜+景别交替+肢体几何动作与物理反馈）。台词镜优先突出说话人，但不能机械全单人：按剧情轮换说话人、听者反应、双人关系、局部接触/道具、动作/环境五类镜头；详见同节「痛点 5」。台词密度按剪辑成片反推，避免单句短、气口长、连续慢反应，详见同节「痛点 6」；`script_hook_doctor.py` 会对整段低于 160 字/分钟且非动作大镜密集的段落报 `EPISODE_DIALOGUE_DENSITY_LOW`，`toonflow_sixkey_lint.py` 会对 6s 以上且估算低于 2.5 字/秒的单镜报 `DIALOGUE_DENSITY_LOW`。参考图用法上：**优先提示词+首帧/尾帧锁空间，人物参考锁脸服化，简单交互单独提示词锁，白模只在复杂调度或反复抽卡失败时兜底**。

## 〇.6、导演级模板库：按镜头问题取模块，不要收藏万能长提示词

当用户要求强化表情、动作、特效、力量感、多人调度、空间控制或动作密度时，读取 `template-library/h3/`：

- `modules/01-facial-expression.md`：情绪外化、听者反应、画外音锁唇。
- `modules/02-motion-action.md`：起势—接触—材质反馈—余波、飞行/抓腕/手部操作。
- `modules/03-vfx-power.md`：单一特效系统、力量层级、慢动作限制、修为反噬。
- `modules/04-multi-person-interaction.md`：轴线、说话人/反应/道具插入镜、接触与道具交接、群演降权。
- `modules/05-spatial-blocking.md`：场景锚点、出入口、手位、道具台账、复用资产粒度。
- `modules/06-camera-action-density.md`：官方运镜词表、切镜条件、动作拍预算、抽帧 QA。
- `recipes/xianxia-short-drama.md`：国风修仙短剧登场、散剑、规则反制、对话戏、飞剑和反噬配方。
- `sources.md`：官方文档、GitHub、HuggingFace、Civitai、掘金、ModelScope 来源与 License 边界。

提交生成前可额外跑启发式动作密度审核：

```bash
python scripts/h3_motion_density_lint.py prompt.txt --duration 8
python scripts/h3_motion_density_lint.py prompt.md --json
python scripts/h3_motion_density_lint.py --selftest
```

该脚本只预警 `MULTIPLE_CAMERA_MOVES`、`ACTION_CHAIN_OVERLOAD`、`VFX_SYSTEM_STACK`、`SLOW_MOTION_OVERUSE`、台词过密/过疏等文本风险，不能替代抽帧看片；与 ToonFlow 六键专用 linter 并行使用。

---

## 何时用

| 用户想做的事 | 本技能的输出 |
|---|---|
| 把分镜写成 H3 提示词 | 合规提示词全文 + lint 判定 |
| 检查一段提示词能不能交付 | VALID / WARN / INVALID + 逐条问题 |
| 排查出片失败（尾部黑屏、动作没做、台词断） | 定位到具体的结构性原因 |
| 确定这一镜该用多少帧 | 落在 17k+5 网格上的档位 |

**不接的活**：写剧本 → `$short-drama-write`；做分镜 → `$short-drama-storyboard`；
生成图片视频 → `$short-drama-produce` 或本地 ComfyUI。

## 三步用法

### 1. 写提示词

按 `references/writer-system.md` 的规范写。先定帧数，再写时间线。
帧数必须在 73/90/107/124/141/158/175/192/209/243/294 里选，秒数按表换算。

**先读 `references/cadence-spec.md` 定时长。** 一句话：时长由内容算出来，不是拿内容去填时长。

```text
T = 台词字数 ÷ 4.2（播报 4.8） + 动作拍数 × 0.9 + 0.3
```

算完往上取最近的档位。5 秒能讲完的事写成 10 秒，H3 会自己编重复小动作，出来就是会动的图片。
每镜还要过四道门：人声 ≥2 句、可见动作 ≥2 个、叙事范围一句话说清、时长误差 ≤1 个档位。

**台词按 `references/tts-performance.md` 写。** 标点是 TTS 的指挥棒，不是书面语法：
`。` 降调长停，`，` 短停顿，`？` 上扬，`……` 拖长渐弱，`——` 急停。
**每句台词都要配英文四维表演标签**（情绪 / 语速 / 音高 / 状态），写在台词下一行：

```text
他低声说：“这水压得我无法呼吸。”
表演：tired and hoarse, speaking slowly, low pitch, out of breath.
```

系统音单独用 `monotone and flat, pacing evenly, calm and detached`。
没有标签时 TTS 走默认播音腔，情绪全丢 —— `[lint: DIALOGUE_NO_PERF_TAG]` 判 ERROR。

### 1.5 结构契约：这六块缺一不可

写之前先对齐表；交稿前 lint 会逐块核。**缺哪块报哪块，并给出可直接粘贴的补法。**

| 块 | 位置 | 判定 | 缺了会怎样 |
|---|---|---|---|
| 风格句 | 第一行 | — | 画面质感漂移 |
| 机位/运镜 | 风格句下一行 | `NO_CAMERA` ERROR | H3 自选机位，与分镜的景别轴线脱钩 |
| 时长句 | 主体描述之后 | `DURATION_UNSTATED` / `DURATION_MISMATCH` | 话没说完画面就停 |
| **背景音乐声明** | 时长句下一行 | `MUSIC_UNDECLARED` ERROR | 模型自配一段，与后期配乐叠加直接废片 |
| 时间分段 | 正文 | `TL_*` / `NO_TIMELINE` | 空档处画面跑偏 |
| 台词表演标签 | 每句台词下一行 | `DIALOGUE_NO_PERF_TAG` ERROR | 人物说话没有情绪，等于白写 |

英文模板走字段契约，缺段同样是 ERROR（`SECTION_MISSING`），
`non_diegetic_music` 无音乐也必须显式写 `N/A`。

**lint 通过后会在末尾输出「结构补齐清单」**，把缺的块按顺序列出并附模板，照着补完再跑一次即可。

### 2. 跑校验

```bash
python scripts/h3_prompt_lint.py <prompt.txt> --frames 243
python scripts/h3_prompt_lint.py <prompt.txt> --frames 243 --json   # 程序化读取
```

| 退出码 | 判定 | 处置 |
|---|---|---|
| 0 | VALID | 可交付 |
| 1 | WARN | 能修的修；修不了的说明原因后交付 |
| 2 | INVALID | **禁止交付**，按报错逐条改，最多自纠 3 轮 |

修复优先级：`NEGATIVE_PROMPT` > `DURATION_MISMATCH` > `TL_*` > `SEG_NO_*` > 其他

### 3. 交付

```text
【提示词】
<全文>

【lint】
verdict=VALID | frames=243 | segments=3 | errors=0 warnings=0
```

## 三条最容易犯的错

1. **写负面描述** —— H3 无法执行否定。「不要有路人」要删掉，或改成「画面里只有她和一个柜台」。
2. **场景段漏写后面要用的空间元素** —— 漏写「柜台」，后面「双手撑向柜台」整段动作会被跳过。H3 不会凭空补物件。
3. **一段塞太多动作** —— 超过 3 个只执行 2 个，且**漏掉的通常是中间那个**。

## 语言策略：成品默认英文连贯表达（2026-11-16）

**提示词正文写英文，台词保留中文。** 这不是偏好，是遵循率问题。

H3 的时空与肢体理解在英文连写里更确定；中文一旦压缩成三字/四字语境，
它会把整个词当成一个语义块，而不是可执行的肢体指令：

| 中文写法 | 出片结果 | 英文等价写法 |
|---|---|---|
| 大字型躺着 | 整词被忽略，人平躺不动 | both arms straight out to the sides, both ankles bound to the posts |
| 盘腿而坐 | 腿姿出不来 | knees bent outward, both ankles crossed in front of the pelvis |
| 俯首帖耳 | 只有点头，没有倾身 | torso tilted forward, head lowered, ear close to the other's mouth |
| 目瞪口呆 | 只有睁眼，嘴不动 | eyes wide, jaw dropped, no sound |

三条落地规则：

1. **正文英文连写，一句一段**：主语 + 肢体动作 + 方向/幅度 + 表情 + 声音。
   不要把一个动作拆成多个短句，也不要堆形容词。
2. **台词保留中文**，放进 `<d>[表演标签] 中文台词</d>`。中文台词的全角标点
   （`。，？！、……`）在 lint 里按中文规则判，不会被当成非法字符。
3. **必须用中文时**，把压缩词全部拆成肢体级描述再写，别指望 H3 懂成语。

lint 侧配套两条：`ZH_COMPRESSED_IDIOM` 会点名已知失效的压缩姿态词；
`PROMPT_LANG_ZH` 会提示改写英文（INFO，不影响交付判定）。

## 词表覆盖盲区（写作时按词表用词，2026-11-13 批量实测）

- 机位词写 `右移/左移`，不写「横移」（不在 CAMERA_ZH 词表，NO_CAMERA 会判缺机位）。
  英文侧已收录 `fixed camera` / `static` / `medium shot` / `close-up` 等常见写法（v1.0.1 补）。
- 声音行写 `闷声/响声`，「闷响」不算 SOUND 词。
- 动作行写 `摆动/剧烈摆动`，「猛摆/乱摆」不算 ACTION 词。
- **引号 / `<d>` 内的台词不再参与负面词与空间锚定扫描**（v0.5.0 起）。
  角色说「我无法呼吸」「这床怎么在晃」不会被判错 —— 台词忠实保留，不必为了过 lint 改词。
- ACTION_TOO_DENSE 按字面计数，台词里的「站/坐/进」会虚增计数——画面动作实际不超标时属无害，说明后交付。

## 漫剧不是会动的图片（叙事密度）

技术合规只是及格线。镜头能不能用，取决于**观众闭着眼能不能听懂发生了什么**。

| 指标 | 下限 | 说明 |
|---|---|---|
| 每镜台词/旁白 | **≥ 2 句人声** | 系统播报、内心独白、对白都算。一句都没有的镜头，只能是衔接用的极短镜 |
| 每镜肢体动作 | **≥ 2 个可见变化** | 只有「微微皱眉」「眼神移动」= 会动的图片，除非是特写慢动作刻意为之 |
| 每镜叙事范围 | **必须写进分镜** | 这一镜交代了什么新信息？答不上来就删掉或合并 |
| 台词密度 | 每秒 4–5 字 | 10 秒镜放 40 字已是上限，超过就分到下一镜 |

**判断标准**：把这一镜的台词全部静音，只看画面，能看出情节在推进吗？看不出 → 动作不够；
把画面关掉只听声音，能听懂发生了什么吗？听不懂 → 台词不够。

画面精细度是锦上添花。轻微的穿帮不影响观感，**人物不动、没人说话才是废片**。

## 已知模型边界（不要试图用提示词修）

**中文引号台词会被烧成画面字幕**（2026-11-16 A/B 实测）：中文提示词里把台词写成
`她低声说：“大郎，把药喝了。”`，H3 会把这句话渲染到画面下方当字幕（15 秒片 4 句里出现 3 句）。
同一提示词改用 `她低声说 <d>[calm, warm] 大郎，把药喝了。</d>` 后，字幕完全消失、台词正常入音轨。
**所以这不是「提示词写错」，是台词容器的选择问题** —— 中文提示词的台词一律用 `<d>` 包裹。

「抬眼看向画面中的小物件」（如墙上挂钟）经常不执行，即使句子完全合规。
这是生成器优先级问题。对策：让物件成为动作落点（走过去、拿起来、手指按上去），或接受不执行。

**四字成语式姿态词遵循差**（2026-11-14 出片实测）：「大字型」整词被忽略，人物姿态出不来。
对策：拆成肢体级几何描述并置于场景段最前——「双臂向左右水平伸直、双腕用细铁丝绑牢在横木两端，
双腿向左右大张、双踝绑牢在立柱下端铁环上，双脚吊离地面半尺，躯干正对镜头」。
同理适用于「盘腿而坐」「俯首帖耳」这类压缩姿态词。`[lint: ZH_COMPRESSED_IDIOM]` 会点名已知失效的词。

## 迭代本技能（严格受控）

**默认不动。** 没有确定性证据不改规则。完整协议见 `references/iteration-protocol.md`。

三个允许入口，除此之外不改：
- **E1 假阴性**：出片失败但 lint 判 VALID，且确认是结构问题、非模型边界
- **E2 假阳性**：合规提示词被误判，人工复核确认无问题
- **E3 可量化漏检**：≥10 条真实提示词中，规则漏掉某类问题且能算出比例

强制八步：复现 → 归因 → 立据 → 只改一条 → 全量回归 → 漂移检查 → 写 CHANGELOG → 存基线。

```bash
python scripts/regress.py              # 全量回归，必须全绿
python scripts/regress.py --diff       # 与基线对比，查行为漂移
python scripts/regress.py --add x.txt --expect invalid --frames 243 --note "守什么"
python scripts/regress.py --save       # 确认无误后存新基线
```

任何一步不满足就停在原地。**停在原地没有损失，改错一条规则会污染后续所有判断。**

版本号：补规则 +0.0.1 / 修规则 +0.1.0 / 改判定档位 +1.0.0

## 文件

```
SKILL.md                                     本文件
references/
  writer-system.md                           提示词规范（含 lint 规则映射，默认 ComfyUI 英文模式）
  writer-system.orig.md                      原始版本（未整理，供对照）
  iteration-protocol.md                      受控迭代协议
  cadence-spec.md / tts-performance.md       时长节奏与 TTS 表演规范
  hongguo-opening-and-script-doctor.md       红果黄金开场 + 漫剧留存 + 剧本医生规则融合手册（新增）
  toonflow-sixkey-guide.md                   ToonFlow 中文六键模板 + 画布 MCP 实操 + 四大画面痛点解法（新增）
scripts/
  h3_prompt_lint.py                          校验器（默认 ComfyUI 帧网格模式），exit 0/1/2
  toonflow_sixkey_lint.py                    ToonFlow 六键结构/引用/台词/语速审核器（批量+音色跨段一致性，自带自检）
  h3_audio_language_check.py                 H3 音频语言检查：拦截 <d> 外中文导演说明、半截台词和不规范画外音（自带自检）
  script_hook_doctor.py                      剧本/分镜留存钩子 + 剧本医生证据卡审核器（自带自检）（新增）
  audit_consistency.py                       英文模式三项一致性辅助检查
  regress.py                                 回归测试与基线管理（已修复 Windows 路径斜杠兼容）
cases/{valid,warn,invalid}/                  判定语料，每个样例带 .meta（16 条原基线）
baseline.json                                当前基线快照
.backup/                                     迭代前的规则备份
```

## 与 Drama Skills 配合

```text
$short-drama-storyboard → 分镜.md（镜头/时长/景别/连续性锁）
        ↓ 本技能
H3 提示词 + lint 判定
        ↓
本地 ComfyUI H3 出片
```

**时长以分镜层为准，但要换算到帧网格上**。分镜写「6 秒」时，
提示词里要么落 141 帧（5.88s）要么 158 帧（6.58s），不能直接写 6 秒。
