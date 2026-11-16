#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""提示词 × 画面一致性审核（h3-video-prompt 配套）

三项：
  A 场景对得上 —— 分段里引用的物件/人物，是否在场景段先建立
  B 台词时机对得上 —— 每段台词按 4.2 字/秒 + 标点停顿估算，是否能在该段内说完
  C 时间点画面运动对得上 —— 每段是否有可见动作、动作是否过密、运镜是否连续
"""
import re
import sys

CPS = 4.2                     # 人物台词 字/秒
PAUSE = {"，": 0.22, ",": 0.22, "。": 0.30, ".": 0.30, "？": 0.30, "?": 0.30,
         "！": 0.28, "!": 0.28, "……": 0.45, "——": 0.20, "、": 0.12}
BUDGET_BUFFER = 0.35          # 段末留白，避免尾音被切

ACTION_BASE = ["lift", "set", "turn", "slide", "pour", "draw", "push", "slap",
               "roll", "straighten", "smooth", "move", "tip", "drop", "plant",
               "reach", "pull", "grip", "press", "take", "tilt", "open",
               "close", "step", "walk", "kneel", "lean", "bow"]
FACE_EN = ["eyes", "brows", "mouth", "smile", "jaw", "gaze", "chin", "face",
           "expression", "lips", "throat"]
SOUND_EN = ["scrapes", "slosh", "rustles", "hiss", "gutter", "cough", "chokes",
            "says", "swallows", "trickle", "room tone", "choke"]


def _hits(text, words):
    """按词边界匹配并去重（lift/lifts/lifted 只算一个）。"""
    low = text.lower()
    found = set()
    for w in words:
        if re.search(rf"\b{re.escape(w)}(?:s|es|ed|d|ing)?\b", low):
            found.add(w)
    return sorted(found)


def parse(path):
    """按「时间分段行 + 其后连续非空行」切段；空行或字段头终止当前段。"""
    txt = open(path, encoding="utf-8").read()
    FIELDS = ("overall_soundscape", "non_diegetic_music", "subject_definitions",
              "summary", "retention_analysis", "detailed_description",
              "integrated_multimodal_description")
    head, segs = "", []
    cur = None
    for line in txt.splitlines():
        bare = line.strip()
        m = re.match(r"^\s*(\d+(?:\.\d+)?)\s*[-–]\s*(\d+(?:\.\d+)?)\s*s\s*[:：]", line)
        if m:
            cur = [float(m.group(1)), float(m.group(2)), bare[m.end():].strip()]
            segs.append(cur)
            continue
        if any(bare.lower().startswith(f + ":") for f in FIELDS):
            cur = None
            continue
        if not bare:
            cur = None                      # 空行结束当前段
            continue
        if cur is not None:
            cur[2] += "\n" + bare
        elif not segs:
            head += line + "\n"
    return head, segs, txt


def speech_seconds(s):
    """中文台词的估算时长：字数/语速 + 标点停顿。"""
    zh = re.sub(r"<d>.*?</d>", lambda m: m.group(0), s, flags=re.S)
    bodies = re.findall(r"<d>(.*?)</d>", zh, re.S)
    total = 0.0
    detail = []
    for b in bodies:
        b2 = re.sub(r"^\s*\[[^\]]*\]\s*", "", b)          # 去表演标签
        chars = len(re.findall(r"[\u4e00-\u9fff]", b2))
        pause = 0.0
        for p, v in PAUSE.items():
            pause += b2.count(p) * v
        total += chars / CPS + pause
        detail.append(f"{chars}字+{pause:.2f}s停顿")
    return total, detail


def audit(path):
    head, segs, full = parse(path)
    print(f"### 提示词：{path}")
    print(f"分段数：{len(segs)}   场景段字数：{len(head)}")
    print()

    # ---------- A 场景锚定 ----------
    PROPS = ["bed", "quilt", "pillow", "side table", "bowl", "lamp", "window",
             "sleeve", "robe", "mattress", "chamber"]
    body = " ".join(s[2] for s in segs).lower()
    head_low = head.lower()
    print("【A 场景锚定】分段引用但场景段未建立的元素：")
    miss = [p for p in PROPS if p in body and p not in head_low]
    print("  " + ("无 —— 全部先建立后引用 ✅" if not miss else "❌ " + ", ".join(miss)))
    if miss:
        print("  → 这些物件后文会用到，但场景段没写，H3 不会凭空补出来")
    print()

    # ---------- B 台词时机 ----------
    print("【B 台词时机】（4.2 字/秒 + 标点停顿，段末留 0.35s）")
    print("  %-14s %6s %8s %8s %6s  %s" % ("分段", "时长", "台词占用", "可用", "判定", "明细"))
    ok_all = True
    for a, b, seg in segs:
        dur = b - a
        need, detail = speech_seconds(seg)
        avail = dur - BUDGET_BUFFER
        if need == 0:
            verdict, mark = "无台词", "·"
        elif need <= avail:
            verdict, mark = "说得完", "✅"
        else:
            verdict, mark = "说不完", "❌"
            ok_all = False
        print("  %5.2f-%-7.2f %6.2fs %8.2fs %8.2fs %6s  %s"
              % (a, b, dur, need, avail, mark, "; ".join(detail) or "—"))
    print("  " + ("全部台词可在本段内说完 ✅" if ok_all else "❌ 有台词超出本段容量，需缩短台词或延长该段"))
    print()

    # ---------- C 画面运动 ----------
    print("【C 画面运动】（可见动作 / 表情 / 声音，逐段）")
    print("  %-14s %5s %5s %5s  %s" % ("分段", "动作", "表情", "声音", "判定"))
    for a, b, seg in segs:
        low = seg.lower()
        acts = _hits(seg, ACTION_BASE)
        faces = [v for v in FACE_EN if v in low]
        sounds = [v for v in SOUND_EN if v in low]
        dense = len(acts) >= 4
        blank = not acts
        mark = "❌ 无动作" if blank else ("⚠ 过密" if dense else "✅")
        print("  %5.2f-%-7.2f %5d %5d %5d  %s  %s"
              % (a, b, len(acts), len(faces), len(sounds), mark,
                 ",".join(acts[:5]) if acts else "—"))
    print()

    # ---------- 全局 ----------
    print("【全局】")
    print("  时间线覆盖：%.2f → %.2f 秒" % (segs[0][0], segs[-1][1]))
    gaps = [(segs[i][1], segs[i + 1][0]) for i in range(len(segs) - 1)
            if abs(segs[i + 1][0] - segs[i][1]) > 0.01]
    print("  段间空档：" + ("无 ✅" if not gaps else f"❌ {gaps}"))
    cams = re.findall(r"(static|push in|pull out|pan \w+|tilt \w+|tracking|handheld)", full, re.I)
    print(f"  运镜声明：{sorted(set(c.lower() for c in cams))} —— 单镜头 {'✅' if len(set(c.lower() for c in cams))<=2 else '⚠ 多项，注意别互相打架'}")
    lines = re.findall(r"<d>(.*?)</d>", full, re.S)
    chars = sum(len(re.findall(r"[\u4e00-\u9fff]", re.sub(r"^\s*\[[^\]]*\]", "", l))) for l in lines)
    print(f"  台词：{len(lines)} 句 / {chars} 字 / 全集 {segs[-1][1]:.2f}s → 密度 {chars/segs[-1][1]:.2f} 字/秒（上限 4–5）")


if __name__ == "__main__":
    audit(sys.argv[1])
