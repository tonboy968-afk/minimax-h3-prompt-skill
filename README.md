# minimax-h3-prompt-skill

适用于 MiniMax H3 本地 ComfyUI 的提示词工程 skill：把「这一镜要拍什么」翻译成 **H3 能按时间轴精确执行**的文本，并用校验器拦下结构性错误。

只负责提示词层：**不写剧本、不做分镜、不调用生成**。

---

## 这个仓库解决什么问题

H3 是音视频联合生成模型，提示词写错不会报错，只会「跑偏」：话说完了画面还在动、动作做到一半丢了、结尾莫名其妙配了一段音乐、人物念台词时屏幕上多出一行字幕。这些都不是随机失败，而是**结构性错误**，可以提前用规则拦下来。

仓库提供两样东西：

1. **写作规范**（`references/`）—— 时长怎么算、台词怎么写、场景元素怎么锚定、哪些写法 H3 不认。
2. **校验器**（`scripts/h3_prompt_lint.py`）—— 40 条规则，判定 VALID / WARN / INVALID，附可直接粘贴的补齐模板。

---

## 安装

```bash
git clone https://github.com/tonboy968-afk/minimax-h3-prompt-skill.git \
  ~/.workbuddy/skills/h3-video-prompt
```

WorkBuddy 自动把 `~/.workbuddy/skills/` 下的目录识别为技能。目录名必须是 `h3-video-prompt`。

依赖：Python ≥ 3.9，无第三方包。需要 `ffmpeg` / `ffprobe` 的只有 `audit_consistency.py`（可选）。

---

## 用法

### 校验一段提示词

```bash
python scripts/h3_prompt_lint.py prompt.txt --frames 243
python scripts/h3_prompt_lint.py prompt.txt --frames 243 --json   # 程序化读取
```

| 退出码 | 判定 | 处置 |
|---|---|---|
| 0 | VALID | 可交付 |
| 1 | WARN | 能修的修；修不了的说明原因后交付 |
| 2 | INVALID | **禁止交付**，按报错逐条改 |

判定为 INVALID 时，输出末尾会附一份**结构补齐清单**，把缺的块按顺序列出并给出模板：

```
  结构补齐清单（2 项，按顺序补进提示词后重跑）：
    1. [SECTION_MISSING] non_diegetic_music: N/A（不需要配乐也必须显式写 N/A，否则模型自配一段）
    2. [NO_CAMERA] 用受控词表写一句：static shot / push in slowly / pan right …
```

### 时长与帧数

H3 本地帧数只接受 **17k+5**（@24fps）。可用档位：

| 帧数 | 73 | 90 | 107 | 124 | 141 | 158 | 175 | 192 | 209 | 243 | 294 | 362 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 秒 | 3.04 | 3.75 | 4.46 | 5.17 | 5.88 | 6.58 | 7.29 | 8.00 | 8.71 | 10.13 | 12.25 | 15.08 |

时长由内容算出来，不是拿内容去填时长：

```
T = 台词字数 ÷ 4.2（播报 4.8） + 动作拍数 × 0.9 + 0.3
```

实测 294 帧（12.25s）以上开始出现中段节奏漂移；362 帧可以跑，但风险明显。

### 一致性审核（可选，advisory）

```bash
python scripts/audit_consistency.py prompt.txt
```

三项独立检查，不参与 lint 判定：

- **A 场景锚定** —— 分段引用的物件是否在场景段先建立
- **B 台词时机** —— 每段台词按 4.2 字/秒 + 标点停顿估算，能否在本段说完
- **C 画面运动** —— 每段是否有可见动作、动作是否过密

### 回归测试

改规则之前必须先跑：

```bash
python scripts/regress.py            # 全量回归，必须全绿
python scripts/regress.py --diff     # 与基线对比，查行为漂移
python scripts/regress.py --add x.txt --expect invalid --frames 243 --note "守什么"
python scripts/regress.py --save     # 确认无误后存新基线
```

当前 16 条语料（valid 6 / warn 2 / invalid 8），全绿。

---

## 规则覆盖

40 条规则，按问题类型分组：

| 组 | 代码 |
|---|---|
| 时长与时间线 | `FRAMES_OFF_GRID` `DURATION_MISMATCH` `TL_HEAD_GAP` `TL_GAP` `TL_TAIL_GAP` `TL_OVERFLOW` `TL_OVERLAP` `NO_TIMELINE` |
| 结构必填 | `NO_CAMERA` `MUSIC_UNDECLARED` `SECTION_MISSING` `SECTION_ORDER` `DIALOGUE_NO_PERF_TAG` |
| 负面约束 | `NEGATIVE_PROMPT`（台词内容已排除） |
| 台词 | `D_PUNCT` `D_TERMINATOR` `ZH_DIALOGUE_TERMINATOR` `MIXED_DIALOGUE_FORMAT` `NO_SPEAKER_ID` `SPEAKER_NO_IDENTITY` |
| 空间与动作 | `SPATIAL_UNANCHORED` `ACTION_TOO_DENSE` `SEG_NO_动作/表情/声音` |
| 参考图 | `NO_REF_LABEL` `REF_LABEL_GAP` `LABEL_STYLE_MIX` |
| 语言 | `ZH_COMPRESSED_IDIOM` `PROMPT_LANG_ZH` |
| 其他 | `SHOT_ORDER` `SHOT_OVERRUN` `SCENETRANS_MISSING` `CUTOFF_NOT_USED` `ABSTRACT_WORDS` `TOO_LONG` |

修复优先级：`NEGATIVE_PROMPT` > `DURATION_MISMATCH` > `TL_*` > `SEG_NO_*` > 其他。

---

## 示例：潘金莲喂药 · 15 秒单镜头

`examples/pan-jinlian-feeding/` 是一段完整的 T2V 实测（题材为公版故事），同种子跑了两版，
只改提示词，用来展示规范怎么落地、以及哪些地方 H3 仍然不听话：

| 版本 | 字符数 | 遵循度 | 画面字幕 |
|---|---:|---|---|
| 英文版 | 3300 | 7 拍中 6 拍 | 无 |
| 中文精简版 | **811** | **7 拍全中** | **有（3/4 句台词被烧进画面）** |

结论是中文精简版的遵循度不输英文，但踩到了「中文引号台词会被渲染成画面字幕」这个坑——
两版成片都放在示例目录里，可以直接对比。

示例还包含可直接 Load 的 ComfyUI 工作流（star7 + pika LoRA + 动作修复 LoRA）。

---

## 三条最容易犯的错

1. **写负面描述** —— H3 无法执行否定。「不要有路人」要删掉，或改成「画面里只有她和一个柜台」。
2. **场景段漏写后面要用的空间元素** —— 漏写「柜台」，后面「双手撑向柜台」整段动作会被跳过。H3 不会凭空补物件。
3. **一段塞太多动作** —— 超过 3 个只执行 2 个，且**漏掉的通常是中间那个**。

---

## 已验证的模型边界（不要试图用提示词修）

- **中文引号台词会被烧成画面字幕**。`她低声说：“大郎，把药喝了。”` 会被渲染成画面下方字幕；
  改用 `她低声说 <d>[calm, warm] 大郎，把药喝了。</d>` 后字幕消失、台词正常入音轨。
  **中文提示词的台词也一律用 `<d>` 包裹。**
- **四字压缩姿态词整词不识别**。「大字型」姿态完全出不来，必须拆成肢体级几何描述。
- **「抬眼看向画面小物件」经常不执行**，即使句子完全合规。对策：让物件成为动作落点，或接受不执行。
- **长镜头中段最容易塌**。15 秒片实测中段 4 秒画面几乎静止、音频掉到 -55 dB。控制在 12 秒内，或给中段配台词。

---

## 目录结构

```
SKILL.md                    技能主文件（WorkBuddy 读取）
CHANGELOG.md                每次规则改动的证据与回归结果
baseline.json               回归基线快照
references/
  writer-system.md          提示词规范（每条要求标注对应 lint 规则）
  writer-system.orig.md     原始未整理版，供对照
  cadence-spec.md           时长与节奏计算
  tts-performance.md        台词表演层：标点即指令、四维英文标签
  iteration-protocol.md     受控迭代协议（改规则前必读）
scripts/
  h3_prompt_lint.py         校验器，40 条规则，exit 0/1/2
  audit_consistency.py      一致性审核（advisory，不参与判定）
  regress.py                回归测试与基线管理
cases/                      判定语料，每个样例带 .meta（frames + 守住什么）
.backup/                    历史版本校验器，回滚点
```

---

## 受控迭代

这个技能的判定直接影响生产决策：lint 说 VALID 就送去出片，出片是花钱和花时间的。规则一旦漂移，错误会被写进成片。

所以演进速度必须**慢于**使用速度。三个允许入口（E1 假阴性 / E2 假阳性 / E3 可量化漏检）与强制八步流程见 `references/iteration-protocol.md`。

**任何一步不满足就停在原地。改错一条规则会污染后续所有判断。**

---

## License

MIT，见 [LICENSE](LICENSE)。
