#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
h3_prompt_lint.py — MiniMax H3 提示词结构校验器

判定目标：把提示词分成 VALID / WARN / INVALID 三档，只拦「H3 无法按预期执行」的结构性错误，
不评价审美、不评价文采。

依据：MiniMax-AI/MiniMax-H3 官方 skills/h3-prompt-writing 规范
      references/base-en.txt (T2VA/I2VA/FL2VA/L2VA)
      references/ref-en.txt  (Ref2VA 六段式)

用法：
    python h3_prompt_lint.py prompt.txt --frames 243
    python h3_prompt_lint.py prompt.txt --frames 243 --json
    python h3_prompt_lint.py --selftest

退出码：0 = VALID / 1 = WARN / 2 = INVALID
"""

import argparse
import json
import re
import sys
from dataclasses import dataclass, field
from typing import Any

FPS = 24
FPS_TOL = 0.05          # 秒级容差（两位小数舍入带来的误差）
SEG_GAP_TOL = 0.12      # 分段间隙容差

# ---------------------------------------------------------------- 常量表

NEGATIVE_ZH = [
    "不要", "禁止", "避免", "不得", "不能", "不可以", "无需", "不准",
    "切勿", "杜绝", "勿", "别出现", "不出现", "不使用", "不放",
]
NEGATIVE_EN = [
    "no ", "not ", "without ", "avoid", "don't", "do not", "never",
    "must not", "should not", "free of", "absent",
]

ABSTRACT_ZH = ["唯美", "高级感", "电影感", "大片感", "氛围感拉满", "震撼", "惊艳", "绝美"]
ABSTRACT_EN = ["cinematic", "beautiful", "stunning", "masterpiece", "epic",
               "high quality", "best quality", "8k", "ultra detailed"]

# 官方 base-en.txt §4.3 受控运镜词表（英文提示词用）
CAMERA_VOCAB_EN = [
    "zoom in", "zoom out", "push in", "pull out", "pan left", "pan right",
    "truck left", "truck right", "tilt up", "tilt down", "pedestal up",
    "pedestal down", "arc shot", "tracking shot", "static shot",
    "shake slightly", "shake strongly", "pov", "roll clockwise",
    "roll counterclockwise",
    # v1.0.1：常见合法写法，之前会漏判成 NO_CAMERA
    "static", "fixed camera", "locked-off", "handheld", "hand-held",
    "dolly", "crane shot", "whip pan", "over-the-shoulder", "close-up",
    "medium shot", "wide shot", "full shot", "two-shot",
]
CAMERA_ZH = [
    "推近", "拉远", "推镜", "拉镜", "左摇", "右摇", "左移", "右移",
    "上摇", "下摇", "升镜", "降镜", "环绕", "跟拍", "固定", "静止",
    "手持", "晃动", "第一人称", "主观视角", "俯拍", "仰拍",
]

# 台词表演标签词表（references/tts-performance.md 四维：情绪 / 语速 / 音高 / 状态）
# 中文标签 TTS 识别率低，规范要求写英文。(v1.0.0)
PERF_MARKERS = ("表演：", "表演:", "表演 ", "voice:", "voice：", "tone:")
PERF_WORDS = [
    # 语气 / 情绪
    "angry", "sarcastic", "cheerful", "excited", "calm", "anxious", "fearful",
    "resigned", "detached", "tired", "hoarse", "muttering", "murmuring",
    "cold tone", "warm tone", "flat tone", "gasping", "trembling",
    # 语速
    "speaking rapidly", "speaking slowly", "speaking haltingly", "pacing evenly",
    "rushed", "clipped",
    # 音高
    "high pitch", "low pitch", "monotone", "rising intonation", "falling intonation",
    # 状态（生理）
    "out of breath", "whisper", "swallowing hard", "voice cracking", "barely audible",
    "breathless", "straining",
]

# 中文压缩姿态/成语：H3 整词不识别，必须拆成肢体级几何描述。(v1.0.1)
ZH_COMPRESSED_IDIOMS = [
    "大字型", "盘腿而坐", "盘膝而坐", "俯首帖耳", "交头接耳", "正襟危坐",
    "抱头鼠窜", "目瞪口呆", "张牙舞爪", "手舞足蹈", "蹑手蹑脚", "大摇大摆",
    "横眉冷对", "怒发冲冠", "眉飞色舞", "垂头丧气", "昂首挺胸", "席地而坐",
]

BASE_EN_FIELDS = ["integrated_multimodal_description", "overall_soundscape", "non_diegetic_music"]
REF_EN_FIELDS = ["subject_definitions", "summary", "retention_analysis",
                 "detailed_description", "overall_soundscape", "non_diegetic_music"]

DIALOGUE_ZH_RE = re.compile(r"[“\"「『]([^”\"」』]{1,200})[”\"」』]")
DIALOGUE_EN_RE = re.compile(r"<d>(.*?)</d>", re.S)

# 台词是「内容」不是「指令」：引号/标签内的字既不是画面描述，也不是负面约束。
# 负面词、画面物件锚定都必须先剔除台词再扫描。(v0.5.0 / v1.0.0)
DIALOGUE_SPAN_RE = re.compile(
    r"“[^”]*”|「[^」]*」|『[^』]*』|<d>.*?</d>", re.S)

# 「无X」不是否定的常见词（v0.5.0 E2）：台词或画面里的正常用词，
# 命中前缀即跳过，避免「无法呼吸」「无能的人」被当成负面表述。
UN_NON_NEGATION_2 = frozenset({
    "无法", "无能", "无奈", "无限", "无意", "无非", "无论", "无疑",
    "无形", "无辜", "无可", "无端", "无价", "无忧", "无暇", "无趣",
    "无从", "无谓", "无际", "无边", "无垠", "无尽", "无数", "无声",
    "无风", "无云", "无尘", "无痕", "无碍",
})
UN_NON_NEGATION_3 = frozenset({"无人机", "无花果", "无影灯", "无条件"})


def strip_dialogue(text: str) -> str:
    """把台词整段替换成占位符，保留其余文本与位置。"""
    return DIALOGUE_SPAN_RE.sub("〓", text)
SPEAKER_ID_RE = re.compile(r"\((S\d+(?:,S\d+)*)\)")
REF_LABEL_RE = re.compile(r"<(Picture|Video|Audio)\s*(\d+)>")
PIC_PLAIN_RE = re.compile(r"\bPicture\s+(\d+)\b")

# 时间分段：0.0–1.0s / 0.0-1.0s / 0.0–1.0秒 / 0.0s–1.0s / 00:01.200
SEG_RANGE_RE = re.compile(
    r"(?P<a>\d+(?:\.\d+)?)\s*(?:s|秒)?\s*[–—\-~～至到]\s*(?P<b>\d+(?:\.\d+)?)\s*(?:s|秒)")
SHOT_CUT_RE = re.compile(r"\[Shot\s+(\d+)\].*?At\s+(\d{2}):(\d{2})\.(\d{3})")
DURATION_CLAIM_ZH = re.compile(r"(\d+(?:\.\d+)?)\s*(?:秒|s)\s*(?:单镜头|一镜到底|长|时长)")
DURATION_CLAIM_EN = re.compile(r"(\d+(?:\.\d+)?)\s*-?\s*second", re.I)


# ---------------------------------------------------------------- 数据结构

@dataclass
class Issue:
    level: str          # ERROR / WARN / INFO
    code: str
    msg: str
    detail: str = ""
    fix: str = ""       # 可直接粘贴的补齐片段，供 render 汇总「结构补齐清单」

    def fmt(self) -> str:
        tag = {"ERROR": "✗", "WARN": "!", "INFO": "·"}[self.level]
        line = f"  {tag} [{self.code}] {self.msg}"
        if self.detail:
            line += f"\n      → {self.detail}"
        if self.fix:
            line += f"\n      ✎ 补：{self.fix}"
        return line


@dataclass
class Result:
    issues: list = field(default_factory=list)
    stats: dict = field(default_factory=dict)

    def add(self, level, code, msg, detail="", fix=""):
        self.issues.append(Issue(level, code, msg, detail, fix))

    @property
    def errors(self):
        return [i for i in self.issues if i.level == "ERROR"]

    @property
    def warns(self):
        return [i for i in self.issues if i.level == "WARN"]

    @property
    def verdict(self):
        if self.errors:
            return "INVALID"
        if self.warns:
            return "WARN"
        return "VALID"


# ---------------------------------------------------------------- 工具

def valid_frame_count(n: int) -> bool:
    """H3 本地帧数网格：17k+5"""
    return n >= 5 and (n - 5) % 17 == 0


def frames_to_span(n: int) -> tuple[float, str]:
    """返回 (实际秒数, 两位小数文本)"""
    sec = n / FPS
    return sec, f"{sec + 1e-9:.2f}"   # 避免银行家舍入把 10.125 写成 10.12


def detect_mode(text: str) -> str:
    low = text.lower()
    if all(f + ":" in low for f in ("subject_definitions", "retention_analysis")):
        return "ref-en"
    if "integrated_multimodal_description:" in low:
        return "base-en"
    return "base-zh"


# ---------------------------------------------------------------- 检查项

def check_frames(res: Result, frames: int | None):
    if frames is None:
        res.add("WARN", "FRAMES_UNKNOWN",
                "未提供帧数，无法校验时长与网格对齐",
                "用 --frames 传入实际提交给 H3 的 length（如 243 对应 10.13 秒）")
        return
    sec, txt = frames_to_span(frames)
    res.stats["frames"] = frames
    res.stats["seconds"] = round(sec, 4)
    res.stats["duration_text"] = txt
    if not valid_frame_count(frames):
        k = round((frames - 5) / 17)
        near = [5 + 17 * k, 5 + 17 * (k + 1)]
        res.add("ERROR", "FRAMES_OFF_GRID",
                f"帧数 {frames} 不在 17k+5 网格上",
                f"最近合法值：{near[0]}（{near[0]/24:.2f}s）或 {near[1]}（{near[1]/24:.2f}s）")
    if not (73 <= frames <= 294):
        res.add("WARN", "FRAMES_OUT_OF_SWEETSPOT",
                f"帧数 {frames} 超出实测稳定区间 73–294",
                "更短易丢动作、更长易节奏漂移")


def check_duration_claim(res: Result, text: str, frames: int | None):
    """提示词里声明的时长必须与实际帧数一致"""
    if frames is None:
        return
    sec, txt = frames_to_span(frames)
    claims = []
    for m in DURATION_CLAIM_ZH.finditer(text):
        claims.append(float(m.group(1)))
    for m in DURATION_CLAIM_EN.finditer(text):
        claims.append(float(m.group(1)))
    if not claims:
        res.add("WARN", "DURATION_UNSTATED",
                "提示词未显式声明总时长",
                f"应在开场写「{txt} 秒单镜头，一镜到底」；H3 依赖此声明对齐节奏")
        return
    bad = [c for c in claims if abs(c - sec) > FPS_TOL + 0.02]
    if bad:
        res.add("ERROR", "DURATION_MISMATCH",
                f"声明时长 {sorted(set(bad))} 与实际 {frames} 帧（{txt}s）不一致",
                "H3 会按声明时长铺时间线，与实际帧数不符必然导致话没说完/动作被截")


def check_timeline_coverage(res: Result, text: str, frames: int | None):
    """时间分段必须无缝覆盖 [0, 总时长]"""
    spans = [(float(m.group("a")), float(m.group("b"))) for m in SEG_RANGE_RE.finditer(text)]
    if not spans:
        res.add("WARN", "NO_TIMELINE",
                "未检测到时间分段（0.0–1.0s 形式）",
                "分段能让 H3 把动作绑到时间点；没有分段时全靠长句推断，遵循度会明显下降")
        return
    spans_sorted = sorted(spans)
    res.stats["segments"] = len(spans_sorted)

    # 起点
    if spans_sorted[0][0] > SEG_GAP_TOL:
        res.add("ERROR", "TL_HEAD_GAP",
                f"时间线起点是 {spans_sorted[0][0]}s，前面有空白",
                "H3 会把空档理解成静止，导致开场拖沓；应从 0.0 起")
    # 覆盖与重叠
    cursor = spans_sorted[0][0]
    for a, b in spans_sorted:
        if a - cursor > SEG_GAP_TOL:
            res.add("ERROR", "TL_GAP",
                    f"{cursor:.2f}s–{a:.2f}s 之间没有动作描述（空档 {a-cursor:.2f}s）",
                    "空档会让 H3 自行发挥，是「画面跑偏」的常见来源")
        if a < cursor - SEG_GAP_TOL:
            res.add("WARN", "TL_OVERLAP",
                    f"分段 [{a:.2f}, {b:.2f}] 与前段重叠",
                    "重叠段的时间归属不明确，动作可能被压缩")
        cursor = max(cursor, b)
    # 尾部
    if frames is not None:
        sec, txt = frames_to_span(frames)
        if sec - cursor > SEG_GAP_TOL:
            res.add("ERROR", "TL_TAIL_GAP",
                    f"最后一段结束于 {cursor:.2f}s，但视频长 {txt}s，尾部 {sec-cursor:.2f}s 无内容",
                    "尾部空档最典型的后果就是「话没说完画面已停」；要么补段，要么缩短帧数")
        if cursor - sec > SEG_GAP_TOL:
            res.add("ERROR", "TL_OVERFLOW",
                    f"最后一段结束于 {cursor:.2f}s，超过视频长度 {txt}s",
                    "超出部分不会被生成，台词/动作会被硬截断")


def check_shots(res: Result, text: str, frames: int | None):
    shots = SHOT_CUT_RE.findall(text)
    if not shots:
        return
    cuts = []
    for idx, mm, ss, ms in shots:
        cuts.append((int(idx), int(mm) * 60 + int(ss) + int(ms) / 1000))
    res.stats["cuts"] = len(cuts)
    last = -1.0
    for idx, t in cuts:
        if t <= last:
            res.add("ERROR", "SHOT_ORDER",
                    f"[Shot {idx}] 切点 {t:.3f}s 未严格递增",
                    "规范要求 cut time strictly increasing")
        last = t
    if frames is not None and cuts:
        sec, txt = frames_to_span(frames)
        if cuts[-1][1] >= sec:
            res.add("ERROR", "SHOT_OVERRUN",
                    f"最后一个切点 {cuts[-1][1]:.3f}s 不落在视频长度 {txt}s 之内")


MUSIC_DECL_RE = re.compile(r"背景音乐\s*[:：]\s*\S+")


def check_music_declared(res: Result, text: str, mode: str):
    """中文模板必填「背景音乐」声明行。

    H3 是音视频联合生成：没写背景音乐，它会自己配一段。该段与后期配乐叠加后
    整条片子作废（旧片 15 条实测）。官方英文模板对应字段 non_diegetic_music，
    无音乐亦须显式写 N/A；中文模板同理，写 `背景音乐：n/a。`。
    """
    if mode != "base-zh":
        return
    if MUSIC_DECL_RE.search(text):
        return
    res.add("ERROR", "MUSIC_UNDECLARED",
            "缺少「背景音乐：」声明行（结构必填项）",
            "H3 音视频联合生成，未声明背景音乐时会自行生成一段，与后期配乐冲突 —— 直接废片。"
            "对应官方模板的 non_diegetic_music，无音乐也须显式写 n/a",
            fix="在时长句下一行补：背景音乐：n/a。"
                "若确实需要配乐，写乐器+速度+强弱变化（如「单簧管低音区长音，慢速，尾段渐弱」），"
                "不要写情绪形容词")


def check_negatives(res: Result, text: str):
    """0 负面提示词：只描述画面里有什么。

    v0.5.0 起先剔除引号/<d> 内的台词再扫描：角色说「我无法呼吸」是剧情，
    不是对画面的否定约束；台词必须忠实保留，不能为了过 lint 去改词。
    """
    vis = strip_dialogue(text)
    hits = []
    for w in NEGATIVE_ZH:
        for m in re.finditer(re.escape(w), vis):
            ctx = vis[max(0, m.start() - 12):m.end() + 18].replace("\n", " ")
            hits.append((w, ctx.strip()))
    for w in NEGATIVE_EN:
        for m in re.finditer(re.escape(w), vis, re.I):
            ctx = vis[max(0, m.start() - 12):m.end() + 18].replace("\n", " ")
            hits.append((w.strip(), ctx.strip()))
    # 「无字幕 / 无配乐」这类也算否定；但「无边 / 无际 / 无法 / 无能」是正常用词。
    # 前缀白名单见 UN_NON_NEGATION_2/3，长词按前 2–3 字判定（如「无法呼吸」→「无法」）。
    for m in re.finditer(r"无[\u4e00-\u9fff]{1,4}", vis):
        word = m.group(0)
        if word[:3] in UN_NON_NEGATION_3 or word[:2] in UN_NON_NEGATION_2:
            continue
        ctx = vis[max(0, m.start() - 10):m.end() + 12].replace("\n", " ")
        hits.append((word, ctx.strip()))
    if hits:
        uniq = []
        seen = set()
        for w, ctx in hits:
            key = (w, ctx[:26])
            if key in seen:
                continue
            seen.add(key)
            uniq.append((w, ctx))
        detail = "；".join(f"「{w}」…{c}" for w, c in uniq[:4])
        res.add("ERROR", "NEGATIVE_PROMPT",
                f"检测到 {len(uniq)} 处负面表述（要求 0 负面）",
                f"{detail}\n      → 改成正面描述：想让它不在，就别写它；想让它空，就写「画面里只有…」")


def check_abstract(res: Result, text: str):
    # 台词里的「惊艳」「震撼」是人物在说话，不是提示词的审美要求。(v0.5.0)
    vis = strip_dialogue(text)
    hits = [w for w in ABSTRACT_ZH + ABSTRACT_EN if re.search(re.escape(w), vis, re.I)]
    if hits:
        res.add("WARN", "ABSTRACT_WORDS",
                f"出现抽象词：{', '.join(hits[:5])}",
                "规范原文：Prefer concrete visual and audio details over abstract words")


def check_dialogue(res: Result, text: str, mode: str):
    zh = DIALOGUE_ZH_RE.findall(text)
    en = DIALOGUE_EN_RE.findall(text)
    res.stats["dialogue_zh"] = len(zh)
    res.stats["dialogue_en"] = len(en)

    if zh and en:
        res.add("WARN", "MIXED_DIALOGUE_FORMAT",
                f"同时用了中文引号（{len(zh)}）与 <d>（{len(en)}）",
                "同一提示词里对白格式应统一，混用会让模型对白边界识别不稳")

    # <d> 内标点白名单
    # v0.6.0：表演标签整段剔除。旧实现只认 ^\[[A-Za-z]+\]，
    # 遇到 <d>[low, hoarse] ...</d> 会把标签自身的方括号判成非法标点。
    # v0.7.0：<d> 里是中文时按中文标点判定。旧实现拿英文白名单卡中文，
    # 「！」「。」「……」「、」全被判非法 —— 正确的中文台词反而过不了。
    for body in en:
        body_wo_tag = re.sub(r"^\s*\[[^\]]*\]\s*", "", body).strip()
        is_cjk = bool(re.search(r"[\u4e00-\u9fff]", body_wo_tag))
        if is_cjk:
            illegal = re.findall(r"[;；\\~～@#￥%&*_\[\]{}<>|]", body_wo_tag)
            terminators = ".?!。？！"
        else:
            illegal = re.findall(r"[;；、…\\~～@#￥%&*_\[\]{}<>|]", body_wo_tag)
            terminators = ".?!"
        if illegal:
            res.add("ERROR", "D_PUNCT",
                    f"<d> 内出现非白名单标点：{''.join(sorted(set(illegal)))}",
                    f"原文：…{body_wo_tag[-40:]}\n      → "
                    + ("中文台词允许 。，？！、……；分号应拆成两句"
                       if is_cjk else "规范只允许 , . ? !；分号应拆成两句"))
        if body_wo_tag and body_wo_tag[-1] not in terminators:
            res.add("ERROR", "D_TERMINATOR",
                    f"<d> 结尾不是 {'/'.join(terminators)}：…{body_wo_tag[-24:]}",
                    "完整句必须有终止标点。若这句确实是喊到一半被切断，"
                    "改写 `<cutoff>` 说明，或补完句子",
                    fix=f"把结尾改成 {terminators} 之一，例如「…{body_wo_tag[-10:]}。」")

    # 中文对白句末标点
    for body in zh:
        if body and body[-1] in "，,、；;：:":
            res.add("WARN", "ZH_DIALOGUE_TERMINATOR",
                    f"中文对白以「{body[-1]}」结尾：…{body[-16:]}",
                    "会被读成半句，建议用 ？ ！。")


def check_dialogue_performance(res: Result, text: str):
    """台词规范：有人声就必须给英文四维表演标签。

    v1.0.0 新增。没有标签时 TTS 走默认播音腔，情绪全部丢失 ——
    这是「画面对了但人物死了」的主因，属结构性缺失，判 ERROR。
    """
    zh = DIALOGUE_ZH_RE.findall(text)
    en = DIALOGUE_EN_RE.findall(text)
    if not (zh or en):
        return

    # 标签的三种合法写法：
    #   1) 单独一行 「表演：tired and hoarse, speaking slowly, low pitch.」
    #   2) <d>[low, hoarse] ...</d> 方括号内联
    #   3) 散文式英文描述（his voice is low and hoarse）
    has_marker = any(m in text for m in PERF_MARKERS)
    has_inline = bool(re.search(r"<d>\s*\[[^\]]+\]", text))
    low = text.lower()
    word_hits = [w for w in PERF_WORDS if w in low]

    if has_marker or has_inline or word_hits:
        res.stats["perf_tags"] = (len(word_hits) + (1 if has_inline else 0))
        return

    n = len(zh) + len(en)
    res.add("ERROR", "DIALOGUE_NO_PERF_TAG",
            f"有 {n} 句台词，但全篇没有任何表演标签",
            "TTS 会按默认播音腔朗读，情绪、语速、音高全丢 —— 台词等于白写。"
            "中文字面描述（如「低声说，声音发干」）TTS 识别率低，规范要求英文标签",
            fix="每句台词下一行加：表演：<情绪>, <语速>, <音高>, <状态>。"
                "例：表演：tired and hoarse, speaking slowly, low pitch, out of breath。"
                "系统音用：monotone and flat, pacing evenly, calm and detached, high pitch。")


def check_speaker(res: Result, text: str):
    ids = SPEAKER_ID_RE.findall(text)
    flat = []
    for g in ids:
        flat.extend(g.split(","))
    if not flat:
        if DIALOGUE_EN_RE.search(text):
            res.add("WARN", "NO_SPEAKER_ID",
                    "有 <d> 对白但没有说话人 ID (S1)",
                    "多角色或跨镜头时，缺少 ID 会让音色在镜头间漂移")
        return
    uniq = sorted(set(flat))
    res.stats["speakers"] = uniq
    # 首次出现是否带身份描述
    first = SPEAKER_ID_RE.search(text)
    if first:
        head = text[max(0, first.start() - 160):first.start()]
        if len(head.strip()) < 12:
            res.add("WARN", "SPEAKER_NO_IDENTITY",
                    f"说话人 {first.group(0)} 首次出现时缺少身份描述",
                    "规范要求给：角色类型/年龄/性别/是否在画面/音高/音色/语速/口音")


def check_reference_labels(res: Result, text: str, mode: str):
    labels = REF_LABEL_RE.findall(text)
    plain = PIC_PLAIN_RE.findall(text)
    if mode == "ref-en" and not labels:
        res.add("WARN", "NO_REF_LABEL",
                "Ref2VA 六段式但没有 <Picture N>/<Video N> 标签",
                "参考标签必须全篇一致")
    # 同一编号被两种写法混用
    if labels and plain:
        res.add("WARN", "LABEL_STYLE_MIX",
                "同时出现 <Picture 1> 与 Picture 1 两种写法",
                "FL2VA 用不带括号、I2VA/Ref2VA 用带括号，同一提示词内不要混")
    # 编号连续性
    for kind in ("Picture", "Video", "Audio"):
        nums = sorted({int(n) for k, n in labels if k == kind})
        if nums and nums != list(range(1, len(nums) + 1)):
            res.add("ERROR", "REF_LABEL_GAP",
                    f"<{kind} N> 编号不连续：{nums}",
                    "编号必须从 1 连续递增，并与实际输入数量一致")


FIELD_FIX = {
    "subject_definitions": "<Subject 1> is <是谁>. <Subject 2> is <是谁>. …（参考对象必须先定义再引用）",
    "summary": "One sentence: who does what, where, and how it ends.",
    "retention_analysis": "State what each <Picture N>/<Video N> is kept for: identity / prop / wardrobe / layout / lighting.",
    "detailed_description": "Split into timecoded beats: 0.0-2.0s: … / 2.0-5.0s: …；每段动作 + 表情 + 声音。",
    "overall_soundscape": "Ambient bed and diegetic sound only: waves, rope creak, wind, footsteps.",
    "non_diegetic_music": "N/A（不需要配乐也必须显式写 N/A，否则模型自配一段）",
    "integrated_multimodal_description": "整镜的画面 + 动作 + 台词，按时间顺序连写。",
}


def check_sections(res: Result, text: str, mode: str):
    """模板必填字段：缺哪个就报哪个，并给出可直接粘贴的写法。"""
    if mode not in ("ref-en", "base-en"):
        return
    fields = REF_EN_FIELDS if mode == "ref-en" else BASE_EN_FIELDS
    label = "Ref2VA 六段式" if mode == "ref-en" else "Base 英文模板"

    present = []
    for f in fields:
        m = re.search(rf"^{f}\s*:", text, re.M)
        if m:
            present.append((m.start(), f))
    missing = [f for f in fields if f not in {n for _, n in present}]
    if missing:
        res.add("ERROR", "SECTION_MISSING",
                f"{label}缺少 {len(missing)} 个必填字段：{', '.join(missing)}",
                "模板字段是硬契约，缺段等于没写；缺 non_diegetic_music 时模型会自行配乐，"
                "与后期配乐叠加直接废片",
                fix="\n          ".join(f"{f}: {FIELD_FIX.get(f, '<补内容>')}" for f in missing))
    present.sort()
    actual = [f for _, f in present]
    if actual and actual != [f for f in fields if f in actual]:
        res.add("ERROR", "SECTION_ORDER",
                f"字段顺序错误：{' → '.join(actual)}",
                f"正确顺序：{' → '.join(fields)}",
                fix=f"按此顺序重排：{' → '.join(fields)}")


def check_scenetrans_cutoff(res: Result, text: str):
    has_cut = bool(re.search(r"\[Shot\s+[2-9]", text))
    dlg_count = len(DIALOGUE_EN_RE.findall(text)) + len(DIALOGUE_ZH_RE.findall(text))
    if has_cut and dlg_count >= 2 and "scenetrans" not in text.lower():
        res.add("WARN", "SCENETRANS_MISSING",
                "有多镜头且多处对白，但未使用 <scenetrans>",
                "跨镜头续话不标 <scenetrans>，H3 会在切点重开局，造成台词断成两截")
    if "cutoff" not in text.lower() and dlg_count >= 3:
        res.add("INFO", "CUTOFF_NOT_USED",
                "未使用 <cutoff>",
                "仅当台词确实被片尾截断时才需要；如果每句都在时长内说完则可忽略")


def check_camera(res: Result, text: str, mode: str):
    """机位与运镜：结构必填项（v1.0.0 由 WARN 升为 ERROR）。

    没有机位/运镜声明时，H3 自选机位，和分镜写的景别、轴线全部脱钩。
    这是「拍出来不是我要的那个镜头」的首要原因，不能只报警不拦。
    """
    if mode == "base-zh":
        hit = [w for w in CAMERA_ZH if w in text]
        if not hit:
            res.add("ERROR", "NO_CAMERA",
                    "缺少机位/运镜描述（结构必填项）",
                    "无声明时 H3 自选机位，与分镜的景别、轴线、视点全部脱钩",
                    fix="在风格句下一行写：固定机位，中景。镜头全程不动。"
                        "（手持跟拍 / 过肩镜头 / 第一人称视角 / 俯拍 同理，必须点名一种）")
        res.stats["camera_terms"] = hit[:6]
    else:
        low = text.lower()
        hit = [w for w in CAMERA_VOCAB_EN if w in low]
        if not hit:
            res.add("ERROR", "NO_CAMERA",
                    "缺少受控运镜词（结构必填项）",
                    "规范 §4.3：motion type + amplitude + speed；缺了 H3 自选机位",
                    fix="用受控词表写一句：static shot / push in slowly / pan right / "
                        "tracking shot / tilt up / arc shot，后接幅度与速度")
        res.stats["camera_terms_en"] = hit[:6]


def check_five_elements(res: Result, text: str, mode: str):
    """用户核心诉求：每段都要能被识别执行 —— 动作/语气/表情/运镜/声音"""
    if mode != "base-zh":
        return
    spans = sorted((float(m.group("a")), float(m.group("b")), m.start(), m.end())
                   for m in SEG_RANGE_RE.finditer(text))
    if not spans:
        return
    text_len = len(text)
    missing = {"动作": [], "表情": [], "声音": []}
    ACTION = ("伸", "抬", "转", "走", "站", "坐", "俯", "退", "抓", "放", "推", "拉",
              "点头", "摇头", "眨", "笑", "皱眉", "转身", "举手", "低头", "抬头",
              "观察", "看", "注视", "盯", "贴", "按", "松", "收", "握", "碰", "触",
              "迈", "靠", "倾", "蹲", "起", "落下", "摆动", "挥", "扑", "抱", "递",
              "掀", "掀开", "拨", "抚", "拍", "搂", "扶", "扶住", "撑", "屈", "弯")
    FACE = ("表情", "眉", "眼", "嘴", "唇", "嘴角", "脸", "神情", "神色", "眼神",
            "咬牙", "睁", "闭", "皱", "哭", "笑", "羞", "红", "白", "沉下", "柔和",
            "紧张", "惊", "怒", "悲", "喜", "凝", "视线", "目光", "凝视", "扫过", "移开")
    SOUND = ("说", "喊", "问", "道", "低语", "喃", "叫", "声音", "声", "：“", "：\"",
             "答", "回", "嚷", "念", "叹", "哼", "咳嗽", "喘息", "呼吸声", "脚步声")
    for i, (a, b, s_pos, e_pos) in enumerate(spans):
        seg_end = spans[i + 1][2] if i + 1 < len(spans) else text_len
        seg = text[e_pos:seg_end]
        if len(seg.strip()) < 6:
            continue
        if not any(w in seg for w in ACTION):
            missing["动作"].append(f"{a:.1f}-{b:.1f}s")
        if not any(w in seg for w in FACE):
            missing["表情"].append(f"{a:.1f}-{b:.1f}s")
        if not any(w in seg for w in SOUND):
            missing["声音"].append(f"{a:.1f}-{b:.1f}s")
    for k, segs in missing.items():
        if segs:
            lvl = "INFO" if k == "声音" else "WARN"
            res.add(lvl, f"SEG_NO_{k}",
                    f"{len(segs)} 个分段缺少{k}描述：{', '.join(segs[:4])}",
                    "每个分段都应可独立执行：若有动作必须写清肢体与幅度；"
                    "表情决定面部稳定；声音决定音轨是否有人声")


SPATIAL_NOUNS = ["柜台", "桌子", "桌面", "椅子", "沙发", "床", "门", "窗", "楼梯",
                 "地板", "天花板", "墙壁", "书架", "灯", "镜子", "窗帘", "地毯"]

ACTION_VERBS = ["推", "拉", "抬", "放", "拿", "取", "走", "站", "坐", "蹲", "退", "进",
                "转", "伸", "扶", "拨", "按", "摸", "贴", "擦拭", "擦过", "抓", "握", "放",
                "弯", "俯", "靠", "撑", "举", "挥", "拍", "递", "掀", "掀开", "打开",
                "关上", "推开", "坐下", "起身", "站起", "低头", "抬头", "回头", "点头"]


def check_spatial_anchor(res: Result, text: str):
    """后文引用的空间元素，必须在场景描述段先建立。
    H3 不会凭空生成场景里没描述过的东西（实测：写了「柜台」但场景段没提，
    整段「走到柜台后/撑柜台」全部失效）。"""
    paras = [p.strip() for p in text.split("\n") if p.strip()]
    if len(paras) < 2:
        return
    # 场景段 = 时间分段之前的段落（通常前 3 段）
    head_end = len(paras)
    for i, p in enumerate(paras):
        if SEG_RANGE_RE.search(p):
            head_end = i
            break
    head = "\n".join(paras[:head_end]) if head_end > 0 else paras[0]
    body = text[len(head):] if head_end > 0 else text

    # 台词内容不是画面元素：H3 不会因为角色念到「床」就往画面里放一张床。
    # 先把引号内的台词剔除再扫描（2026-11-11 E2：台词「这床怎么在晃」被误判）。
    body_visual = re.sub(r"“[^”]*”|「[^」]*」|\"[^\"]*\"", "", body)

    missing = []
    for n in SPATIAL_NOUNS:
        if n in body_visual and n not in head:
            missing.append(n)
    if missing:
        res.add("ERROR", "SPATIAL_UNANCHORED",
                f"后文引用了场景描述里没有的空间元素：{', '.join(sorted(set(missing)))}",
                "H3 不会凭空补出没描述过的物件；先在场景句里把它写出来（位置+材质），"
                "后面才能引用。实测：漏写「柜台」导致整段取杯/撑柜台动作全部消失")


def check_action_density(res: Result, text: str):
    """单段动作过多会丢。实测：一段写 4 个动作，H3 只执行 2 个。"""
    spans = sorted((float(m.group("a")), float(m.group("b")), m.start(), m.end())
                   for m in SEG_RANGE_RE.finditer(text))
    if not spans:
        return
    text_len = len(text)
    heavy = []
    for i, (a, b, s_pos, e_pos) in enumerate(spans):
        seg_end = spans[i + 1][2] if i + 1 < len(spans) else text_len
        seg = text[e_pos:seg_end]
        hits = set()
        for v in ACTION_VERBS:
            if v in seg:
                hits.add(v)
        if len(hits) >= 4:
            heavy.append((f"{a:.1f}-{b:.1f}s", len(hits)))
    if heavy:
        detail = ", ".join(f"{k}({n}个)" for k, n in heavy)
        res.add("WARN", "ACTION_TOO_DENSE",
                f"分段动作密度过高：{detail}",
                "实测一段 4 个动作时 H3 只执行 2 个（漏掉的通常是中间那个）。"
                "每段控制在 2-3 个动作，多出来的拆到下一段")


def check_zh_compressed_idioms(res: Result, text: str):
    """中文压缩姿态/成语：整词不识别，必须拆成肢体级几何描述。

    v1.0.1 新增。依据 2026-11-14 出片实测：「大字型」整词被忽略，姿态出不来。
    只报 WARN —— 这类词本身不是错误，是写法风险，人工可判定是否接受。
    """
    vis = strip_dialogue(text)
    hits = [w for w in ZH_COMPRESSED_IDIOMS if w in vis]
    if hits:
        res.add("WARN", "ZH_COMPRESSED_IDIOM",
                f"出现压缩姿态/成语词：{', '.join(hits[:5])}",
                "实测整词会被忽略（「大字型」姿态完全出不来）。"
                "H3 认肢体级几何描述，不认四字压缩词",
                fix="拆成可执行的肢体描述：写清哪个部位、朝哪个方向、到什么位置、"
                    "被什么固定。例：双臂向左右水平伸直、双腕绑在横木两端、双腿向左右大张")


def check_prompt_language(res: Result, text: str, mode: str):
    """语言策略：成品优先英文连贯表达（v1.0.1，INFO 不改判定）。

    中文字面在四字/三字压缩语境下 H3 识别不稳；英文连写对它更确定。
    只提示，不拦交付 —— 中文提示词在结构合规时依然可用。
    """
    if mode != "base-zh":
        return
    zh_chars = len(re.findall(r"[\u4e00-\u9fff]", text))
    if zh_chars < 40:
        return
    res.add("INFO", "PROMPT_LANG_ZH",
            f"全中文提示词（{zh_chars} 个汉字），建议改写成英文连贯表达",
            "H3 对英文连写的时空关系与肢体描述遵循更稳；中文在四字/三字语境下容易整词丢失，"
            "需要人为拆句（见 SKILL.md「语言策略」）",
            fix="保留时间分段与帧数不变，把每段改写成一句英文连写："
                "主语 + 肢体动作 + 方向/幅度 + 表情 + 声音；"
                "台词仍可用中文，放进 <d>[标签] 中文台词</d>")


def check_length(res: Result, text: str):
    n = len(text)
    res.stats["chars"] = n
    if n > 4200:
        res.add("WARN", "TOO_LONG",
                f"提示词 {n} 字符，偏长",
                "过长不是不能跑，而是细节密度下降、前后描述互相覆盖的概率上升")


# ---------------------------------------------------------------- 主流程

def lint(text: str, frames: int | None = None, mode: str = "auto") -> Result:
    res = Result()
    text = text.strip()
    if not text:
        res.add("ERROR", "EMPTY", "提示词为空")
        return res

    if mode == "auto":
        mode = detect_mode(text)
    res.stats["mode"] = mode

    check_frames(res, frames)
    check_duration_claim(res, text, frames)
    check_timeline_coverage(res, text, frames)
    check_shots(res, text, frames)
    check_negatives(res, text)
    check_music_declared(res, text, mode)
    check_abstract(res, text)
    check_dialogue(res, text, mode)
    check_dialogue_performance(res, text)
    check_speaker(res, text)
    check_reference_labels(res, text, mode)
    check_sections(res, text, mode)
    check_scenetrans_cutoff(res, text)
    check_camera(res, text, mode)
    check_five_elements(res, text, mode)
    check_spatial_anchor(res, text)
    check_action_density(res, text)
    check_zh_compressed_idioms(res, text)
    check_prompt_language(res, text, mode)
    check_length(res, text)
    return res


def render(res: Result) -> str:
    order = {"ERROR": 0, "WARN": 1, "INFO": 2}
    issues = sorted(res.issues, key=lambda i: order[i.level])
    head = {
        "VALID": "✅ VALID — 结构合规，可直接提交 H3",
        "WARN": "⚠️  WARN — 可提交，但存在降低遵循度的风险点",
        "INVALID": "❌ INVALID — 存在结构性错误，H3 很可能无法按预期执行",
    }[res.verdict]
    lines = [head, ""]
    if res.stats:
        kv = " | ".join(f"{k}={v}" for k, v in res.stats.items())
        lines.append(f"  stats: {kv}")
        lines.append("")
    if issues:
        lines.append(f"  共 {len(res.errors)} error / {len(res.warns)} warn / "
                     f"{len(res.issues)-len(res.errors)-len(res.warns)} info")
        for i in issues:
            lines.append(i.fmt())
    else:
        lines.append("  未发现任何问题。")

    # 结构补齐清单：把「缺什么、补什么、补在哪」一次列清，避免逐条猜。
    fixing = [i for i in issues if i.level == "ERROR" and i.fix]
    if fixing:
        lines.append("")
        lines.append(f"  结构补齐清单（{len(fixing)} 项，按顺序补进提示词后重跑）：")
        for n, i in enumerate(fixing, 1):
            lines.append(f"    {n}. [{i.code}] {i.fix}")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(description="MiniMax H3 提示词结构校验器")
    ap.add_argument("file", nargs="?", help="提示词文本文件（UTF-8）")
    ap.add_argument("--text", help="直接传提示词字符串")
    ap.add_argument("--frames", type=int, help="实际提交给 H3 的 length（帧）")
    ap.add_argument("--mode", default="auto", choices=["auto", "base-zh", "base-en", "ref-en"])
    ap.add_argument("--json", action="store_true", help="输出 JSON")
    args = ap.parse_args()

    if args.text:
        text = args.text
    elif args.file:
        with open(args.file, encoding="utf-8") as f:
            text = f.read()
    else:
        text = sys.stdin.read()

    res = lint(text, args.frames, args.mode)
    if args.json:
        print(json.dumps({
            "verdict": res.verdict,
            "stats": res.stats,
            "issues": [i.__dict__ for i in res.issues],
        }, ensure_ascii=False, indent=2))
    else:
        print(render(res))

    sys.exit({"VALID": 0, "WARN": 1, "INVALID": 2}[res.verdict])


if __name__ == "__main__":
    main()
