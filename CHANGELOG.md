# CHANGELOG

## v1.0.1 · 2026-11-16 · 语言策略

**类型**：E3 可优化空间 + E2 假阳性
**证据**：
1. 用户反馈：中文四字/三字语境 H3 不识别，成品建议改英文连贯表达。
2. 现有 `ZH_COMPRESSED_IDIOM` 类失效此前只写在 SKILL.md 散文里，lint 不拦。
3. 真实提示词实测发现 `CAMERA_VOCAB_EN` 漏认 `fixed camera` / `medium shot`，
   4 条生产提示词（PIKA-005~008）被误报 `NO_CAMERA`，实际机位写得很清楚。

**出片后果**：压缩词整词被忽略 → 姿态出不来；英文机位写得对却被报缺机位 → 噪音淹没真问题。

**改动**：
1. 新增 `ZH_COMPRESSED_IDIOM`（WARN）：点名 18 个已知失效的压缩姿态词。
2. 新增 `PROMPT_LANG_ZH`（INFO，不改判定）：全中文提示词提示改写英文。
3. `CAMERA_VOCAB_EN` 补入 `static` / `fixed camera` / `handheld` / `medium shot` /
   `close-up` / `dolly` / `whip pan` 等 14 项常见合法写法。

**影响面**：
- 新增案例 `cases/warn/002-zh-compressed-idiom`（WARN，不拦交付）
- 生产提示词 005~008 的 `NO_CAMERA` 误报全部消失，**未新增任何 error**
- 9 条原有案例判定不变

**回归**：15/15 → **16/16 全绿**
**漂移**：仅新增样例，老样例 exit code 无一变化

---

## v1.0.0 · 2026-11-16 · 结构必填项升级为 ERROR

**类型**：E1 假阴性（该拦没拦）+ 判定档位变更
**证据**：
1. 用户反馈：结构缺失排不出来，例如缺运动描述、缺台词规范、缺结尾非源音乐 N/A。
2. 复现：一条缺机位、缺表演标签的中文提示词，旧版仅报 `NO_CAMERA` WARN，
   exit 1（可提交）—— 结构残缺却放行。
3. 复现：英文三字段缺 `non_diegetic_music` 旧版能报 `SECTION_MISSING`，
   但 detail 只列字段名，不给补法。

**出片后果**：无运镜 → H3 自选机位，与分镜景别轴线脱钩；无表演标签 → TTS 播音腔，
情绪全丢；无音乐声明 → 模型自配乐，与后期配乐叠加废片。

**改动**：
1. `NO_CAMERA` 由 **WARN 升 ERROR**，detail 附可直接粘贴的机位句模板。
2. 新增 `DIALOGUE_NO_PERF_TAG`（**ERROR**）：有 `<d>` 或引号台词但全篇无表演标签。
   三种合法写法均放行：`表演：` 行、`<d>[tags]` 内联、散文式英文（his voice is low）。
3. `SECTION_MISSING` / `SECTION_ORDER` / `MUSIC_UNDECLARED` 增加 `fix` 字段，
   逐字段给出可粘贴内容。
4. `Issue` 增加 `fix` 字段；`render()` 末尾输出**「结构补齐清单」**，
   把缺的块按顺序列出 + 模板，直接回答「缺什么、补什么、补在哪」。

**影响面**：
- 新增案例 `cases/invalid/006-no-perf-tag`、`007-no-camera`、`008-en-no-music`
- ⚠️ **既有样例契约收紧**：`valid/002`、`valid/003` 原本有台词无表演标签，
  按新契约已失效，已补 `表演：` 行使其真正合规（判定仍为 valid）
- 其余案例判定不变

**回归**：13/13 → **16/16 全绿**
**漂移**：`--diff` 仅报新增 6 个样例，9 条老样例 exit code 全部未变

---

## v0.6.0 · 2026-11-16 · 表演标签与中文标点

**类型**：E2 假阳性
**证据**：
1. `<d>[low, hoarse] This bed is moving.</d>` → 报 `D_PUNCT 非白名单标点：[]`，
   空括号，实际罚的是表演标签自身的方括号。旧实现只剔除 `^\[[A-Za-z]+\]`，
   遇到带空格的 `[low, hoarse]` 不匹配。
2. `<d>卧槽，有宝箱！</d>` → 报 `D_TERMINATOR`，因为白名单只有半角 `.?!`。
   正确的中文台词被判错，`<d>` 里写中文根本无法交付。

**出片后果**：无（纯误报）。但会把正确写法逼成错误写法 —— 删掉标签、把「！」改「!」。

**改动**：
1. `D_PUNCT`：表演标签整段剔除，正则改为 `^\s*\[[^\]]*\]\s*`。
2. `D_TERMINATOR`：`<d>` 内容含汉字时，终止符白名单扩为 `. ? ! 。 ？ ！`；
   纯英文仍只认 `. ? !`。
3. `D_PUNCT`：含汉字的原文按中文标点判（允许 `、……`），纯英文仍只允许 `, . ? !`。
4. 错误信息附原文片段，不再出现「非法标点：[]」这种空集提示。

**影响面**：
- 新增案例 `cases/valid/005-en-inline-perf-tag`、`cases/valid/006-en-dialogue-zh-punct`
- 生产提示词 006/007 的 2 处 `D_PUNCT` / `D_TERMINATOR` 误报消失

**回归**：11/11 → **13/13 全绿**

---

## v0.5.0 · 2026-11-16 · 台词不再被当成画面指令

**类型**：E2 假阳性
**证据**：
1. 用户反馈：人声台词里的「无法」「无能」这类词被当负面词报错。
2. 复现：台词「这水压得我无法呼吸」「我真是个无能的人」→
   `NEGATIVE_PROMPT` ERROR，exit 2，提示词整条判 INVALID。
3. 归因：`check_negatives()` 的 `无[\u4e00-\u9fff]{1,4}` 是无差别扫描，
   把台词内容、以及「无法/无能/无奈」这类正常用词一律当否定。

**出片后果**：无（纯误报）。但会逼创作者改台词去讨好 lint —— 台词是剧情，不能改。

**改动**：
1. 新增 `strip_dialogue()` / `DIALOGUE_SPAN_RE`：扫描前把 `“…”`、`「…」`、`『…』`、
   `<d>…</d>` 整段替换为占位符。
2. `check_negatives()` 与 `check_abstract()` 改用剔除台词后的文本。
3. 新增前缀白名单 `UN_NON_NEGATION_2`（29 词：无法/无能/无奈/无限/无意…）
   与 `UN_NON_NEGATION_3`（无人机/无花果…），长词按前 2–3 字判定，
   使「无法呼吸」「无能的人」放行，而「无人物」「无水」仍被拦。

**影响面**：
- 新增案例 `cases/valid/004-dialogue-negative-words`
- `cases/invalid/001-negative`（真负面）仍判 INVALID，防误伤已验证
- 其余案例判定不变

**回归**：10/10 → **11/11 全绿**

---

## v0.1.0 · 2026-11-11 · 首次封装

**类型**：封装（不改判定逻辑）

**来源**：用户自制文件
路径：本地 ComfyUI 整合包内的一份自制规范（具体路径已隐去）
- `h3_prompt_writer_system.md`（8459 B）
- `h3_prompt_lint.py`（27302 B，629 行）

**改动**：

1. `references/writer-system.md` — 整理版
   - 增加目录与分节编号
   - 每条要求标注对应 `[lint: CODE]`，建立规范与校验器的双向映射
   - 第 6 节自查清单右侧加 lint 规则列
   - 附录表格增加 lint 列
   - **移除 docstring 中 `--selftest` 的说明**（该参数在实现中不存在，实测报
     `unrecognized arguments`），改为指向 `scripts/regress.py`
   - 第 7 节「已知模型能力边界」明确标注：**不应写进 lint 规则**
   - 原文所有实测细节、数字、示例**逐字保留**，未做删减

2. `scripts/h3_prompt_lint.py` — 原样复制，未改动一行逻辑

3. `scripts/regress.py` — 新增
   - 全量回归：跑 `cases/` 比对预期退出码
   - `--save` / `--diff`：基线快照与行为漂移检测
   - `--add`：登记新案例（强制带 frames 与 note）

4. `cases/` — 新增 6 个初始语料
   - `valid/001-basic-124f` 最小合规
   - `warn/001-action-dense` 末段 4 动作
   - `invalid/001-negative` 负面描述
   - `invalid/002-duration-mismatch` 8 秒声明对 243 帧
   - `invalid/003-tail-gap` 时间线收在 4.0s / 视频 10.13s
   - `invalid/004-spatial-unanchored` 场景段未写柜台但动作引用柜台

**回归**：6/6 全绿。逐条确认命中规则：
- `004` → `SPATIAL_UNANCHORED`（后文引用了场景描述里没有的空间元素：柜台）
- `003` → `TL_TAIL_GAP`（尾部 6.12s 无内容）

**影响面**：仅新增封装层，未改变任何判定行为。原文件保留在原路径不动。

**待观察**：
- `TOO_LONG`（单段 >2.5 秒）尚未建对应案例，暂未验证阈值
- `SECTION_ORDER` / `SECTION_MISSING`（ref2va 六段式）未建案例
- 多机位场景（`SHOT_ORDER` / `SHOT_OVERRUN`）未建案例

以上三项属于「已有规则但无案例覆盖」，后续补案例不算版本变更（只加 cases）。

---

## v0.2.0 · 2026-11-11 · E2 假阳性修复

**类型**：E2 结构错误 — 假阳性

**证据**：
- 真实产物：一份 192 帧（8.00 秒）的镜头提示词（项目内容已隐去）
- lint 报错：`✗ [NEGATIVE_PROMPT] 检测到 1 处负面表述 → 「无边海水」`
- 人工复核：**「无边海水」是描述海面开阔的正面形容，不构成否定指令**，H3 可正常执行
- 归因：`check_negatives()` 中 `r"无[\u4e00-\u9fff]{1,4}"` 用于捕获「无字幕/无配乐」，
  但正则过宽，把「无边/无际/无垠/无尽/无数」这类正面词一并吞掉

**改动**：`scripts/h3_prompt_lint.py` → `check_negatives()` 增加白名单
```python
_UN_PREFIX_ALLOW = ("无边", "无际", "无垠", "无尽", "无数", "无声无息")
if m.group(0).startswith(_UN_PREFIX_ALLOW):
    continue
```
只加白名单，未改动正则本身，保留原有「无字幕/无配乐」检出能力。

**影响面**：
- 新增案例 `cases/valid/002-open-sea-192f`（192 帧，含「无边海水」，预期 valid）
- 原有 6 个案例判定**全部不变**（漂移检查确认）

**回归**：6/6 → **7/7 全绿**
**漂移**：`--diff` 仅报「新增 002-open-sea: — → valid」，属预期；无其他案例行为变化

**回滚点**：`.backup/h3_prompt_lint.py.v0.1.0`

**遗留观察**：
- 「无声」未加入白名单——它在「无声的雨」里是正面，在「无声音」里是负面，存在歧义。
  在拿到 ≥10 条真实语料量化歧义比例前（E3 门槛），**不加**。
- 白名单目前是字面枚举，后续若出现新的正面「无X」词，需按 E2 流程逐条补充，不做正则泛化。

---

## v0.3.0 · 2026-11-11 · E1 假阴性：缺少背景音乐声明

**类型**：E1 结构错误 — 假阴性（该拦没拦）

**证据**：
1. 提示词原文：某短剧项目一集的全部 9 条镜头提示词（重写前），
   以及旧片 15 条实际出片所用的提示词
2. 出片后果（用户现场反馈，2026-11-11）：
   `背景音乐` 缺失时 H3 自行生成一段背景音乐，与后期统一配乐叠加，
   节奏与情绪全错，**整条片子作废**。
3. 归因：不是模型边界。官方 `MiniMax-AI/MiniMax-H3` 的 `skills/h3-prompt-writing`
   把 `non_diegetic_music` 与 `integrated_multimodal_description`、`overall_soundscape`
   并列为**三个核心必填字段**，无音乐时也必须显式写 `N/A`。
   中文模板里对应的一行就是 `背景音乐：`。缺这行 = 让模型替创作者做音乐决定。
4. 最小复现：`cases/invalid/005-no-music.txt`（其余完全合规，仅缺该行）→ 改动前 exit 0。

**改动**：`scripts/h3_prompt_lint.py` 新增
```python
MUSIC_DECL_RE = re.compile(r"背景音乐\s*[:：]\s*\S+")

def check_music_declared(res, text, mode):
    if mode != "base-zh": return
    if MUSIC_DECL_RE.search(text): return
    res.add("ERROR", "MUSIC_UNDECLARED", ...)
```
只对 `base-zh` 生效；`base-en` 已由 `BASE_EN_FIELDS` 强制 `non_diegetic_music`。

**影响面**：
- 新增案例 `cases/invalid/005-no-music`（期望 INVALID）
- 其余 7 个案例按新结构补入 `背景音乐：n/a。` 一行，**判定全部不变**
- 任何缺该行的中文提示词从 VALID 变为 INVALID（这是本次改动的目的）

**回归**：7/7 → **8/8 全绿**
**漂移**：`--diff` 仅报「新增 005-no-music: — → invalid」，符合预期；无其他案例行为变化

**回滚点**：`.backup/h3_prompt_lint.py.v0.2.0`

**遗留观察**：
- 规则只校验「有没有声明」，不校验声明内容是否合规（例如写了情绪形容词「悲伤的钢琴曲」）。
  这类判定需要先积累真实配乐提示词语料，暂不做。

---

## v0.4.0 · 2026-11-11 · E2 假阳性：台词里的名词被当成空间元素

**类型**：E2 结构错误 — 假阳性（不该拦却拦了）

**证据**：
1. 提示词原文：某短剧项目一集中的一条镜头提示词（重写后），
   9.8–12.25s 段有台词「这床怎么在晃。」
2. lint 完整报错：
   `✗ [SPATIAL_UNANCHORED] 后文引用了场景描述里没有的空间元素：床` → exit 2
3. 人工复核：该镜头场景是开阔水面与漂浮物，画面里本来就没有床；「床」只出现在角色台词里，
   是他刚醒时的错觉表达。H3 不会因为台词念到某个名词就往画面里放那个物件 ——
   SPATIAL_UNANCHORED 针对的是**画面描述**里引用了场景段没建立的物件。
   → 结论：提示词本身没问题，规则把台词当成了画面描述。

**改动**：`scripts/h3_prompt_lint.py` → `check_spatial_anchor()`
```python
body_visual = re.sub(r"“[^”]*”|「[^」]*」|\"[^\"]*\"", "", body)
if n in body_visual and n not in head:
```
只剔除引号内台词再扫描，场景段（head）与规则其他逻辑一字未动。

**影响面**：
- 新增案例 `cases/valid/003-dialogue-noun-192f`（192 帧，台词含「床」，期望 valid）
- `cases/invalid/004-spatial-unanchored`（场景段真缺柜台）**仍判 INVALID**，防误伤已验证
- 其余案例判定不变

**回归**：8/8 → **9/9 全绿**
**漂移**：`--diff` 仅报「新增 003-dialogue-noun: — → valid」，符合预期

**回滚点**：`.backup/h3_prompt_lint.py.v0.3.0`

**遗留观察**：
- 若台词里出现「门」而画面确实需要门（角色边说边指向门），剔除台词后仍会漏拦。
  这属于画面描述本身该写清楚的范畴，交给书写规范而不是 lint 猜。
