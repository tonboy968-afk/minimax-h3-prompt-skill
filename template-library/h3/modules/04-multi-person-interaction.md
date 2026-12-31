# 04 · 多人交互模板

## 先决定镜头任务，再决定人数

每个生成节点只承担一种主任务：

1. **空间锚定**：两人/多人位置、关系、出入口和关键道具。
2. **说话人镜**：当前台词属于谁，镜头只突出谁。
3. **听者反应镜**：台词声轨连续，画面给眼神、手部、重心或道具反应。
4. **双人关系镜**：只在站位、距离、接触或权力关系变化时使用。
5. **局部道具镜**：手、信物、账本、剑、印章、契约等状态变化。
6. **动作/环境镜**：飞剑、法术、人群退开、门被撞开等事件。

无关配角不给正脸、不写独立动作，避免 H3 把群演生成成第二主角或造成多人脸部崩坏。

## 对话轴线模板

先在生产文档中固定 overhead blocking：

```text
<Subject A> occupies screen-left and looks toward screen-right.
<Subject B> occupies screen-right and looks toward screen-left.
The camera remains on the {front/aisle} side of the axis.
{Shared prop} rests near <Subject A>'s {right/left} hand.
Background anchor behind A: {window/bamboo door/pillar}.
Background anchor behind B: {stone path/gate/railing}.
```

后续近景不能无故交换左右视线。需要越轴时，先用移动镜头、中性正面镜或角色走位重新建立空间。

## 说话人单人近景

```text
[Shot 1] Medium close-up of <Subject A> on screen-left, facing screen-right. Only <Subject A> appears in frame; {background anchor} stays softly blurred behind. <Subject A> {visible expression and one hand/body action}. <Subject A> (S1) says in a {voice timbre}, <d>[Chinese] {line}</d> The camera {one camera move}.
```

## 听者反应 + 画外音

```text
[Shot 1] Close reaction shot of <Subject B> on screen-right, facing screen-left, lips completely closed. <Subject A>'s voice continues from off-screen. <Subject B>'s gaze drops to {prop}; the fingers slowly tighten around {object}, and the shoulder shifts by a small restrained movement. <Subject A> (S1) says in an off-screen voiceover, <d>[Chinese] {line}</d> The camera holds a static shot.
```

注意：`off-screen voiceover` 表示声源不在画面内；如果说话人仍在同框，只是镜头切到听者，应写成 `continues speaking off-camera while <Subject B> ...`，并确保画面中没有第二张嘴被驱动。

## 双人接触/道具交接

高风险动作必须写清：谁的哪只手、从哪个方向、接触哪里、道具原先在谁手里、交接后在谁手里。

```text
[Shot 1] Side medium shot. <Subject A>'s right hand enters from screen-left and catches <Subject B>'s left wrist before <Subject B>'s hand reaches {target}. The wide sleeve folds over the contact point. <Subject B>'s forward motion stops; the {prop} remains in <Subject B>'s other hand. Both characters hold the position for one beat. The camera pushes in with small amplitude at slow speed toward the gripped wrist.
```

道具插入镜：

```text
[Shot 1] Table-level insert. <Subject A>'s right hand enters from {screen side}, lifts {object} from {original position}, and reveals {hidden state} underneath. No extra hand enters the frame. The same {material, color, wear} and {left/right} hand continuity is preserved.
```

## 群演/多人组

- 群演作为一个组 Subject，例如 `<Group 1> is a small crowd of outer-sect disciples in matching grey robes`，不要给每个路人独立身份和台词。
- 若群演中有人喊话，固定为 `(Sx)` 并说明来自人群中的哪一侧；画面可以只给人群局部、背影或听者反应。
- 双人参考图里的不同说话人必须映射到对应 Subject，不能把所有声音挂到主角。
- 多人同框时减少复杂手部接触、拥抱、抢夺和交叉走位；这些镜头容易多手、换脸、道具消失。可拆成“伸手—接触特写—被拉回—双方反应”。

## 镜头分配比例（经验起点，不是硬公式）

一段 60–90 秒短剧可大致轮换：

- 说话人近景约 40%–55%，但不能全部机械切脸。
- 听者反应约 15%–25%，用于承接台词和隐藏口型不完美。
- 双人关系/空间锚定约 10%–20%，用于站位、压迫感和关系变化。
- 道具/动作/特效插入约 15%–25%，用于证据、力量、节奏和剪辑点。

每 2–4 个说话镜头后应检查：是否有新的景别、视点、动作信息或道具状态变化；若没有，就合并或插入反应/局部镜。

## 剪辑衔接

- J-cut：下一人声音先进入，再切到下一人画面，适合争吵和追问。
- L-cut：当前人声音延续到听者反应，适合威胁、解释和情绪余波。
- 动作匹配：上一镜手抬起，下一镜从同一抬手方向接接触结果。
- 不要为了“全员露脸”让无关角色站在背景里；这会产生花絮视角并增加崩脸概率。
