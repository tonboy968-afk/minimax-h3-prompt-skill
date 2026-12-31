# 05 · 场景空间控制模板

## 空间先于剧情

H3 不会自动补出稳定的门、桌、栏杆、出入口和道具位置。关键空间元素必须在第一镜建立，并在后续镜头用同一名称、材质和方位引用。

只出现一两次的一次性道具不需要独立参考图，但必须写进当前镜头：颜色、材质、初始位置、在哪只手、移动后停在哪里。

## 场景锚定句

```text
The scene is {location} at {time/weather}. {Fixed landmark A} stands at {screen side/background}; {fixed landmark B} defines the opposite side; {entrance/exit} is located {direction}. The ground is {material and wet/dry state}; the dominant light comes from {direction}. The same layout, materials, and color palette remain consistent across cuts.
```

示例槽位：

- 听竹灵泉台：竹篱门在右后方，灵泉石台在左侧，藤木躺椅面向泉雾，竹影从左上方落下。
- 任务堂：摘牌木墙在画面深处，长柜台横在右侧，任务牌按区域排列，入口在左后方。
- 灵犀栏：木栏与铁链沿纵深排列，灵兽在栏内，监工从右侧通道进入，出口在角色身后。

## 首镜/空间锚定镜

```text
[Shot 1] A {wide/medium-wide} shot establishes {location}. <Subject A> is {position, posture, facing}; <Subject B> is {position, posture, facing}. {Key prop} rests at {exact position}. {Entrance, table, railing, door, window} remain visible as spatial anchors. The camera {slow push-in/static/truck} with small amplitude at slow speed.
```

空间锚定镜不必承担完整台词；它的任务是让后续近景不瞬移、不换房间、不换手。

## 方位连续性清单

每个场景生成前锁定：

- 角色 A/B 的屏幕左右和视线方向。
- 门、路、楼梯、柜台、栏杆的方位。
- 主光方向、天气和地面反射。
- 关键道具初始位置、归属手、开合状态。
- 角色移动路径：从哪进、经过什么、停在哪、从哪离开。
- 机位位于关系轴线哪一侧；越轴是否有可见移动或中性镜。

## 局部插入镜的空间兼容

```text
Tight insert at {table/waist/hand} height. From the established layout, <Subject N>'s {left/right} hand enters from {screen edge} and interacts with {object} at {position}. {Landmark} remains out of focus in the same background direction. No extra hand or duplicate object appears.
```

如果全景中道具在角色右手边，插入镜不能让左手从相反方向无解释地拿起。

## 场景复用与资产粒度

建议建立固定参考节点：

- 跨集复用场景：如听竹灵泉台、任务堂、执法堂、灵犀栏。
- 跨集复用角色：面部 + 全身；正式露脸前先定妆。
- 跨集关键道具：如停雪剑、核心账本、身份令牌。
- 一次性纸鹤、茶盏、印章、通知、绳索、木炭、滤布：直接写入当前提示词，不批量建节点。
- 纸面准确文字不依赖 H3 生成；用抽象纹路/色块，后期叠字。

## 场景转换

- 换地点、换时间必须另起生成片段或明确切镜，不要让 H3 在一个镜头里自行换景。
- 同场景小范围靠近用运镜；新主体、新视点、新状态或时间跳跃才用切镜。
- 转场特效只在剧情明确需要时使用；普通硬切更稳。
- 上一镜结尾的站位、朝向、手持物和天气状态要写入下一镜开头。

## 失败信号

- 角色瞬移、门的方向变化、桌子忽左忽右：回到空间锚定镜，减少同镜走位。
- 道具换手/消失：增加初始位置、手归属和移动结果，必要时拆道具插入镜。
- 背景群演抢戏：把无关人物降为模糊轮廓、背影或环境声，不给独立动作。
- 场景参考与文字描述打架：参考图已锁定的布局和服装，正文只保留必要动作，不重复另一套外观描述。
