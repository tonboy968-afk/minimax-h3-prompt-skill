# CHANGELOG

## v1.2.0 · 2027-01-01 · 导演级 H3 模板库与动作密度审核

**类型**：生产经验模块化 + E3 可量化漏检工具化

**证据**：用户要求把本轮短剧制作经验固化为可复用模板库，覆盖面部表情、运动动作、特效画面、力量感、多人交互、场景空间控制和动作帧密度审核，并检索 GitHub、HuggingFace、Civitai、掘金等社区资源后合并进既有仓库。此前实际生产中反复出现：女主登场运镜平淡、随手散剑动作过实、多人全景像花絮、说话镜头分配机械、单镜动作/慢动作/特效堆叠、台词少且句后停顿长、高密度台词又容易变成 AI 金句。

**改动**：
1. 新增 `template-library/h3/`：
   - `README.md`：模板组装顺序、使用原则和后续扩展项。
   - `sources.md`：MiniMax 官方 GitHub/Base/Ref 指南、ComfyUI 文档、HuggingFace、Civitai API 检索、掘金、ModelScope、多人轴线与情绪外化资料；记录 License/复制边界。
   - `modules/01-facial-expression.md` 至 `06-camera-action-density.md`：表情、动作、特效力量、多人交互、空间调度、运镜与密度模板。
   - `recipes/xianxia-short-drama.md`：国风修仙短剧登场、散剑、规则反制、任务堂文戏、飞剑、旧伤反噬和剪辑密度配方。
2. 新增 `scripts/h3_motion_density_lint.py`：advisory 启发式审核器，识别多运镜、动作链过载、特效系统堆叠、慢动作滥用、单镜台词过密/过疏和 `no cuts` 冲突；支持文本/Markdown、`--duration`、`--json`、`--strict` 与 `--selftest`。
3. `README.md`、`SKILL.md` 增加模板库入口、适用场景和脚本用法。

**来源边界**：社区文章和第三方提示词不整段复制；本版以原创可组合模板、短方法总结和来源索引为主。Civitai 检索结果主要是模型、LoRA 与工作流，不是成体系提示词文档；具体资源入库前仍需核对作者、模型版本、License 与实测参数。

**回归**：`h3_motion_density_lint.py --selftest` 通过；对《师姐别护了》S14–S21 Markdown 提示词集合试跑无明显动作密度告警。该脚本为启发式文本审核，不替代 ToonFlow 六键专用校验、音频语言检查和出片后抽帧质检。

---

## v1.1.4 · 2026-12-31 · 高密度台词去 AI 腔

**证据**：S22–S29 节拍稿提升台词密度后，用户反馈“台词的 AI 味太重”。主要表现为四字排比、对仗金句、法条式引用和流程汇报，主角沈闲过于像项目经理/法务，缺少胆小苟道、怕麻烦和现场口语。

**改动**：`references/toonflow-sixkey-guide.md` 新增「痛点 7：台词加密后变成 AI 金句和流程汇报」，给出 AI 汇报写法到现场口语的对照；本地短剧经验同步记录“规则翻译成具体后果、主角先怕再解决、配角不播报设定”。

---

## v1.1.3 · 2026-12-31 · 成片台词密度复盘与剪辑时长反推

**类型**：E3 可量化漏检 + 生产经验固化

**证据**：《师姐别护了》S14–S21 共 8 条、56 秒 H3 节点出片后，用户反馈“台词太少、说话慢吞吞，剪辑完做不成一集”，只能并入第一集。复盘显示单镜多为 12–22 个汉字的一句短台词，且提示词保留句后反应、呼吸和等待；H3 原生语速不能通过红果后期倍速弥补，导致原始素材有效信息密度偏低。

**改动**：
1. `references/toonflow-sixkey-guide.md` 新增「痛点 6：单镜台词太少、句后长停顿，剪完撑不起一集」，给出 5–10s 节点的起步台词容量、0.5s 内开口、删除句后长等待、J-cut 与短反应镜规则。
2. `scripts/script_hook_doctor.py` 新增整段密度指标 `voice_chars_per_minute` 与 `EPISODE_DIALOGUE_DENSITY_LOW`：总时长 ≥45s、人声低于 160 字/分钟且非高能动作大镜占比较高时告警。
3. `scripts/toonflow_sixkey_lint.py` 新增 `DIALOGUE_DENSITY_LOW`：6s 以上节点按可发声时长估算低于 2.5 字/秒时给 WARN；明确动作爆点或关键情绪停顿可在 summary 标注 `density-exempt`。
4. `SKILL.md` 与本地短剧经验同步该口径：不照搬红果倍速，但也不能用短句+长反应填充 H3 整数秒。

**回归**：`toonflow_sixkey_lint.py --selftest` 18/18 通过；`script_hook_doctor.py --selftest` 通过，好样例保持 PASS（仅保留高能动作镜 INFO），坏样例稳定命中低密度告警。

---

## v1.1.2 · 2026-12-31 · 英文六键误报修正与导演镜头分配规则

**类型**：E2 假阳性 + 生产经验固化

**证据**：《师姐别护了》S14–S21 使用英文导演正文、中文 `<d>` 台词的 ToonFlow 六键提示词送审时，`toonflow_sixkey_lint.py` 对合规英文写法产生误报：`camera pushes in` 等屈折运镜未被 `Push In` 词根识别；`over-the-shoulder`、`eye-level`、`front-side`、`two-shot` 等英文机位/景别词未收录；`lips remain completely closed` 与 `young male inner voice` 未分别被锁唇和音色锚点规则识别。与此同时，用户两次校准镜头策略：台词镜要优先突出说话人、减少无关群像，但不能把所有镜头机械改成单人说话，需按剧情分配反应、关系、接触、道具和动作镜头。

**改动**：
1. `scripts/toonflow_sixkey_lint.py` 扩充英文运镜屈折形式、景别/机位词、英文锁唇句和英文音色描述识别；不改变中文提示词既有判定档位。
2. `references/toonflow-sixkey-guide.md` 新增「痛点 5：台词镜要突出说话人，但不能机械地全部单人化」，固化说话人、听者反应、双人关系、局部接触/道具、动作/环境五类镜头的分配标准。
3. `SKILL.md` 增加对应入口，后续短剧分镜/H3 提示词任务可直接复用。

**回归**：`toonflow_sixkey_lint.py --selftest` 17/17 通过；`h3_audio_language_check.py --selftest` 通过；S14–S21 共 8 条提示词音频语言检查为 0 error / 0 warning，六键检查无 ERROR，仅剩未使用显式中文发声时间窗的 advisory WARN（当前 H3 正文采用自然时间线，时长由 ToonFlow 整数秒节点参数控制）。

---

## v1.1.1 · 2026-12-31 · H3 音频语言检查

**证据**：《师姐别护了》ToonFlow 本地 `tela-minimax-h3-v3-10eros-r2v` 出片时，S01 中 `<d>` 外的中文配音引导（“赵凌霄的声音从右后竹篱门外传来……沈闲全程双唇闭合……”）被模型当成旁白整段念出。MiniMax/ComfyUI 官方提示词指南建议正文使用英文，台词原文放在 `<d>` 内；画外音使用 `says in an off-screen voiceover`，并在台词后说明画内角色双唇闭合。

**改动**：
1. 新增 `scripts/h3_audio_language_check.py`：支持 txt/md/json/目录，抽取 H3 代码块或 JSON 字符串，检查 `<d>` 外残留中文字符、空/未终止台词、台词附近说话人 ID、画外音官方句式与锁唇说明；支持 `--json-out` 与 `--selftest`。
2. `references/toonflow-sixkey-guide.md` 与 `SKILL.md` 增加 v1.1.1 音频红线：新六键正文优先英文，中文只保留在 `[Chinese]` 与 `<d>` 台词内；每个独立视频按本条发声顺序重排 `(Sx)`。

**回归**：`h3_audio_language_check.py --selftest` 通过；《师姐别护了》V2 的 C01/S01–S04 共 5 段英文正文提示词检查为 0 error / 0 warning。

---

## v1.1.0 · 2026-12-29 · ToonFlow 中文六键审核 + 剧本黄金开场/留存前置审核

**类型**：E2 假阳性（不同生产模式参数体系冲突）+ E3 可量化漏检 + 跨平台基础设施修复

**证据**：
1. **E2（29/29 假阳性）**：同一项目 29 条经人工复核认可并搭建到 ToonFlow 画布的合规中文六键提示词，用默认 `h3_prompt_lint.py --frames 192` 审核结果为 **29/29 INVALID**。误报分布：`NO_REF_LABEL`(29/29，提示词写 `{{ref N}}` 由 ToonFlow 自动转译)、`DURATION_UNSTATED`(29/29，ToonFlow 时长由节点整数秒参数控制)、`TL_OVERLAP`(42 处，把「发声时间窗 X–Y秒」识别成动作分段)、`TL_OVERFLOW`(14 处)、`SPATIAL_UNANCHORED`(27/29)。人工复核确认这批样本符合 ToonFlow 生产契约。
2. **E3（同组旧版 58 条问题提示词漏检）**：这批旧提示词存在 **17 处 `<d>` 以逗号/冒号/破折号结尾的半截台词**（30% 漏检严重级），默认脚本虽有 `D_TERMINATOR`，但对本模式因参考槽规则等混杂报错；同时 128 处 `retention_analysis` 大段照抄服化、47 段缺发声时间窗、36 段缺固定音色锚点、10 段全 Static Shot 完全无提示。
3. **E1（剧本留存漏检）**：上述旧版分镜首段为 6s 无口播道具空镜、第一句人声为配角（6.8s）、主角 22.8s 才开口且第一句为半截台词、无人声总长 71s（17%）、连续 27s 无人声、核心卖点爽点未在本段配置内兑现，观众前 3 秒即流失。
4. **Windows 跨平台漂移**：在 Windows 下运行 `regress.py --diff` 报 16 条全部「移除+新增」，因 `baseline.json` 用 `/` 而 Windows `str(relative_to)` 生成 `\`。

**出片后果**：ToonFlow 用户要么被主 linter 误报逼着删掉 `{{ref N}}` 和发声时间窗（破坏画布接线与语速控制），要么干脆不用 linter，导致 17/58 半截台词与服化重复照抄直接进生产；剧本留存问题不前置拦截则出现「格式全对但前 3 秒划走」。

**改动**（遵守协议：不改默认 `h3_prompt_lint.py` 的既有规则与判定档位，新增独立脚本避免交叉污染）：
1. 新增 `scripts/toonflow_sixkey_lint.py`：面向 ToonFlow 中文六键与整数秒 duration 的专用审核器。覆盖六键顺序与 `non_diegetic_music`、`[reference generation]` 标签、`<d>` 配对与完整句终止标点（`D_HALF_SENTENCE`）、OS `off-screen` 锁嘴唇（`OS_MOUTH_NOT_LOCKED`）、`{{ref N}}`/`<Picture N>` 编号连续与槽位范围及 Subject 声明/绑定一致性、发声时间窗语速（默认上限 5.6 字/秒，`--max-cps` 可调）、跨段基础音色一致性（`VOICE_TONE_DRIFT`，非具身公文传音不绑 `(S1)` 豁免）、服化重复描述检测（`WARDROBE_ANCHOR_VERBOSE` / `WARDROBE_REPEAT_IN_BODY`，状态变化豁免）、散文精准负面指令（不误伤「总不能」「指不准」）、非特写静止 0 动作红线（`DEAD_AIR_STATIC_SHOT`）。支持单文件、目录、JSON 批量与 `--selftest`（内置 17 条正反样例）。
2. 新增 `scripts/script_hook_doctor.py`：写提示词前的剧本/分镜留存审核器（支持 beats JSON、六键提示词 JSON、纯剧本文本）。机检首句归属与首句秒数、主角首次发声秒数（>3s WARN、>15s ERROR）、开场无口播道具空镜、前 30s 主角人声占比、长无人声段与连续无人声区段（含高能特效爽点大镜豁免）、5–10s 整数时长档位、核心爽点关键词首次兑现时间占比、集尾具体钩子词；并按剧本医生方法论输出「开篇 5 任务原文证据卡（作者自评不算证据）」「节奏四大问题预筛」「台词五类问题确定性定位明细与角色口吻样本卡」。自带 `--selftest`。
3. 新增 `references/hongguo-opening-and-script-doctor.md`、`references/toonflow-sixkey-guide.md`：沉淀红果黄金开场「节奏不在展开而在爆破」「台词像子弹而非棉花」、漫剧爆款留存（第一集定生死、连压必放、先兑现爽点再留强尾钩）、H3 语速物理约束（红果后期倍速不可照搬，动嘴 4.7–5.5 / OS 5.0–5.6 字/秒）、开场松弛吐槽连珠炮公式与原台词取舍原则，以及站位一致性、防非说话人抢戏离场、剧情因果与道具动线衔接、运镜去死板四大顽疾的系统解法与画布 MCP 实操防坑。
4. `scripts/regress.py` 样例相对路径改用 `.as_posix()` 输出，消除 Windows `\` 与 `baseline.json` 中 `/` 的假漂移（对判定结果与退出码零影响）。
5. `SKILL.md` 与 `README.md` 增加双路线选择表与前置剧本审核流程说明。

**影响面**：原 `h3_prompt_lint.py` **零代码改动**；`baseline.json` 无需变更；原 16 条语料退出码零变化。

**回归**：
- 原 `regress.py`：**16/16 全绿**，`regress.py --diff`：**与基线完全一致，无行为漂移**（Windows 平台实测）。
- `toonflow_sixkey_lint.py --selftest`：**17/17 通过**；实测本轮 29 条合规样本 **29/29 VALID（0 WARN）**；旧 58 条问题样本 **17 条 INVALID（17 处半截句 100% 命中）**。
- `script_hook_doctor.py --selftest`：坏剧本稳定 FAIL，好剧本稳定 PASS/WARN（无 ERROR）。

---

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
