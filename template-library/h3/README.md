# MiniMax H3 提示词模板库 v0.1

面向本地 ComfyUI / ToonFlow / Ref2VA 的可组合提示词模块。目标不是收藏“万能长提示词”，而是把反复翻车的导演决策拆成可替换槽位：表情、动作、力量反馈、特效、多人交互、空间站位、运镜与动作密度。

> 采集日期：2027-01-01。外部资料只做方法总结、短引用和来源索引；复制社区完整提示词前必须核对原作者 License。

## 目录

- [`sources.md`](./sources.md)：官方文档、GitHub、HuggingFace、Civitai、掘金、ModelScope 等来源与采集方式。
- [`modules/01-facial-expression.md`](./modules/01-facial-expression.md)：面部微表情与台词反应。
- [`modules/02-motion-action.md`](./modules/02-motion-action.md)：肢体动作、惯性、接触和余波。
- [`modules/03-vfx-power.md`](./modules/03-vfx-power.md)：特效系统、力量感和冲击反馈。
- [`modules/04-multi-person-interaction.md`](./modules/04-multi-person-interaction.md)：多人对话、接触、道具交接和画外音。
- [`modules/05-spatial-blocking.md`](./modules/05-spatial-blocking.md)：空间锚点、轴线、出入口、手位和道具状态。
- [`modules/06-camera-action-density.md`](./modules/06-camera-action-density.md)：运镜词表、切镜条件、慢动作和动作帧密度预算。
- [`recipes/xianxia-short-drama.md`](./recipes/xianxia-short-drama.md)：国风短剧常用组合配方。

审核脚本：

```bash
python scripts/h3_motion_density_lint.py prompt.txt --duration 8
python scripts/h3_motion_density_lint.py --selftest
```

该脚本只做启发式 WARN，不替代人工看片；它用于在提交生成前发现“一镜塞太多动作、多个运镜、多个特效系统、慢动作滥用”等高风险写法。

## 使用原则

1. **一个生成片段只承担一个主事件**。一个事件可以包含起势、接触、反馈和落幅，但不要把进门、坐下、递文件、转头、摔倒、站起、离开全塞进 5–8 秒。
2. **先锁空间和主体，再写时间动作**。角色左右、朝向、出入口、道具在哪只手、场景固定物必须先出现。
3. **情绪必须外化成可见变化**。不写“愤怒、悲伤、很有压迫感”，写下颌、呼吸、手指、重心、脚步、器物反应。
4. **一条镜头只给一个主运镜**。需要推、摇、环绕、升降多次变化时，用明确切镜时间拆成多个 `[Shot N]`，或拆成独立生成节点。
5. **特效一次只开一个主系统**。冰霜、剑气、爆炸、雷光、火焰、冲击波同时出现会互相吞掉；用材质反馈和声音表现力量。
6. **多人镜头按说话人/反应/关系/局部道具/动作环境轮换**。无关角色不给正脸；接触和道具交接必须写明手、方向、归属变化。
7. **台词、OS、画外音继续遵守六键规范**：英文导演正文，中文只放 `<d>[Chinese] ...</d>`，OS/画外音写明双唇闭合。
8. **模板是起点不是事实**。每个槽位都要按当前参考图、时长、模型版本和已验证节点修改；生成后用抽帧联系表检查动作起点、接触点、尾部静止和变脸。

## 推荐组装顺序

ToonFlow / Ref2VA 六键：

```text
subject_definitions:
<Subject N> ... from {{ref N}}.

summary:
[reference generation] 一句话说明本镜事件。

retention_analysis:
<Subject N> ... fully_preserved - 只保留身份/服装/场景锚点。

detailed_description:
风格句。
[Shot 1] 景别 + 空间站位 + 主体状态。
时间顺序：起势 → 接触/变化 → 材质反馈 → 人物余波。
运镜作为动作写入句中。
说话人、台词、锁唇和环境声。

overall_soundscape:
物理环境声、动作声、非语言人声；不重复完整台词。

non_diegetic_music:
N/A 或乐器/速度/力度变化。
```

普通 Base 模式使用 `integrated_multimodal_description`、`overall_soundscape`、`non_diegetic_music` 三字段；I2VA/FL2VA/L2VA 还要在正文前加官方帧对齐句。

## 后续扩展

- 为每个模块补 3–5 条已实测样例和失败视频抽帧。
- 增加 `templates/json/`，供 ToonFlow 批量构建脚本读取。
- 给审核器增加 Markdown 多代码块、`[Shot N]` 时间戳和 `{{ref N}}` 感知。
- 建立“社区提示词入库表”：来源 URL、作者、License、模型版本、时长、是否实测、可复用模块。
