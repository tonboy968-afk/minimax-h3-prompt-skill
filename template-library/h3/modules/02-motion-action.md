# 02 · 运动动作模板

## 动作四段式

不要只写“激烈打斗、快速奔跑、做出动作”。按可逐帧验收的顺序写：

```text
起势 wind-up → 接触/位移 contact or travel → 材质/身体反馈 reaction → 余波与下一镜接口 follow-through
```

## 单主动作模板

```text
[Shot 1] {shot size and camera angle} establishes <Subject N> at {screen position} in {scene anchor}.
<Subject N> {starting posture and weight distribution}.
At the start of the shot, {initiation: which body part moves first, direction, distance, speed}.
The movement continues as {single main action}, with {hand/foot/weapon/prop} traveling along {clear path} until it reaches {contact point or destination}.
On contact, {material/body/object response}: {cloth, hair, dust, water, wood, metal, body recoil, sound}.
The force carries into {follow-through: sleeve, hair, blade, dust, staggered step, breathing}.
The camera {one camera move} with {amplitude} amplitude at {speed} speed and ends on {end composition}.
overall_soundscape: {footsteps, fabric, impact, object sound, breath}.
non_diegetic_music: N/A
```

## 常用动作槽位

### 起身/逼近

```text
<Subject N> pushes up from the chair with both hands, shifts weight onto the front foot, and takes two short steps toward <target>; the chair scrapes backward and the sleeve swings with the turn.
```

### 抓腕/阻拦

```text
<Subject N>'s hand enters from {screen side} and closes around <Subject M>'s wrist before the hand reaches {target}. <Subject M>'s motion stops; the wide sleeve folds over the contact point, and both characters' weight shifts by a small half-step.
```

### 飞行/俯冲

适合独立 5 秒节点；若撞击在下一镜，本镜不要提前完成撞击。

```text
The sword rises fast from {origin}, banks toward {direction}, rolls once in the air, then points downward and accelerates through {cloud/rain/light particles}. Foreground {bamboo leaves/cloud layers} streak past faster than the distant mountain. The camera tracks the blade from behind with large amplitude at fast speed and holds just before the downward impact.
```

### 手部精细操作

```text
The camera holds a table-level insert of both hands. The thumb lifts the paper edge, the index finger slides the seal aside, and the folded page opens by one section; paper fibers bend and the red stamp remains slightly raised.
```

## 动作密度预算

| 时长 | 建议主动作拍数 | 适用 |
| --- | ---: | --- |
| 5s | 1–2 | 一个动作起点+接触，或一句短台词加一个手部反馈。 |
| 6–7s | 2–3 | 起势、移动/接触、反馈；不建议再塞完整对话往返。 |
| 8–10s | 3–4 | 可含一次切镜或一次台词交接；超过 4 个因果动作优先拆节点。 |

顺序连接词不是越多越好。`walks in, sits down, hands the letter, turns, falls, stands, leaves` 这类链式动作会漏中间环节；应拆镜或删掉不影响剧情的过程。

## 连续性接口

- 上一镜站着，下一镜不能从坐姿重新开始；写明 `continues from the standing position`。
- 道具归属变化要写清：`the scroll moves from <Subject N>'s hand into <Subject M>'s hand`。
- 大位移后给一个脚步或重心落定，避免滑行。
- 长链纯尾帧容易变脸；同场景多镜优先逐镜挂角色/场景参考，不把所有身份赌在上一帧。

## 失败信号

- 人物滑行、脚不沾地：补脚步、重心、地面接触声和起步/停步。
- 手变长、穿模：减少手伸向镜头的极端透视，改用侧前方机位或局部道具插入镜。
- 动作尾部定格：让衣袖、头发、尘埃、呼吸或下一步惯性穿过剪辑点。
- 动作被 Turbo 步数抹平：快速动作提高采样步数，或缩短生成区间、后期加速，而不是堆更多慢动作。
