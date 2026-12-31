# 01 · 面部表情模板

## 使用边界

- 用于近景、特写、反应镜和台词镜；不要在全景里要求模型同时演清眉、眼、嘴角和手指。
- 抽象情绪必须拆成可见顺序：眼神先变 → 呼吸/吞咽 → 下颌/嘴唇 → 头部或手部余波。
- 一条 5–8 秒片段只完成一次情绪转折；连续“震惊→愤怒→委屈→释然”会让表情跳变。
- 说话角色的台词放在 `<d>` 内；未说话角色必须写双唇闭合，避免 H3 给他加口型。

## 微表情时间轴

```text
[Shot 1] A tight close-up frames <Subject N>'s face at eye level, with shallow depth of field and the eyes kept in sharp focus.
During the first second, <Subject N> holds the previous expression while the gaze locks on <target-or-prop>.
At 00:01.000, the change starts in the eyes: the eyelids tighten slightly, the pupils settle, and the gaze stops moving.
A restrained breath moves through the nose; the jaw clenches once, then the lips part only enough for the line.
<Subject N> (S1) says in a <voice-timbre>, <d>[Chinese] {line}</d>
After the line, the mouth closes naturally and the expression remains held through the final frame.
The camera {one camera move or static shot} with small amplitude at slow speed.
overall_soundscape: {room tone, breath, fabric movement, prop sound}.
non_diegetic_music: N/A
```

## 常用情绪外化槽位

| 情绪 | 可见动作，不要只写形容词 |
| --- | --- |
| 隐忍愤怒 | 下颌线绷紧、咬肌微动、呼吸压低、手指缓慢收拢、眼神不眨地盯住对方。 |
| 心虚嘴硬 | 视线先飘向侧后方，喉结轻滚，语速变快，说完立刻抿嘴并补一个多余手势。 |
| 震惊 | 眨眼停住、嘴唇微张但没有声音、吸气短促、手中物件停顿或轻微下坠。 |
| 委屈克制 | 眼眶泛红但不落泪，低头避开视线，指尖捏住袖口，声音放轻而不是大哭。 |
| 释然 | 肩膀缓慢落下，呼气，紧绷的手指松开，嘴角只出现很小的弧度。 |
| 强者压迫 | 表情变化很小，仅眼皮微垂、视线缓慢抬起、周围声音和动作短暂收束。 |
| 疼痛反噬 | 脸色失色、唇角压住吸气、手指抓住衣袖或桌沿、身体重心短暂下沉后强行站稳。 |

## 听者反应镜

适合 1.5–3 秒短镜；必须带新信息或物理反馈，不能只写“认真听”。

```text
[Shot 1] Close reaction shot of <Subject N>. While <off-screen speaker> continues, <Subject N>'s eyes shift toward {prop/hand/door}; the fingers tighten once around {object}, and the lips remain closed. The camera pushes in with small amplitude at slow speed and holds on the changed gaze.
```

画外音说话时，当前画面角色锁唇：

```text
<Off-screen speaker> (S1) says in an off-screen voiceover, <d>[Chinese] {line}</d> while <Subject N> keeps the lips completely closed and reacts only through {visible physical response}.
```

## 失败信号与拆分

- 表情夸张成鬼脸、五官漂移：减少同时出现的表情部位，只保留眼神、呼吸、嘴部中的两个主动作。
- 台词结束后仍持续张嘴：补 `closes the mouth naturally after the final word`。
- 反应镜没有动作导致“会动的图片”：加入捏纸、抬眼、后退半步、指节发白、器物轻响等反馈。
- 情绪转折超过一次：拆成两个生成节点，或用明确切镜时间分成两个 `[Shot N]`。
