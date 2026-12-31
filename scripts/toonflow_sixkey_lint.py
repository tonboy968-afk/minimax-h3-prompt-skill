#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
toonflow_sixkey_lint.py — ToonFlow 中文六键 H3（Ref2VA）提示词专用审核器

适用目标：本地 ToonFlow 画布（tela-minimax-h3 等）的六键中文提示词模板：
  subject_definitions / summary / retention_analysis /
  detailed_description / overall_soundscape / non_diegetic_music
  · 图片引用写 {{ref N}}（ToonFlow 提交前自动转译 <Picture N>），也兼容直接写 <Picture N>
  · 说话人写 (S1) + <d>[Chinese] 台词。</d>；内心 OS 标 off-screen 且要求双唇紧闭
  · 节点时长为整数秒（本地常见 5–10s 档位），由节点参数控制，不强制正文写「X 秒单镜头」

为什么不用主脚本 h3_prompt_lint.py 审这类提示词？
  实测 29 条经人工验收合规的 ToonFlow 中文六键提示词，主脚本判 29/29 INVALID（100% 假阳性）：
  NO_REF_LABEL(29/29)、DURATION_UNSTATED(29/29)、TL_OVERLAP(42 处，因「发声时间窗 X–Y秒」
  被当成动作分段)、SPATIAL_UNANCHORED(27/29)。两套参数体系与标签体系不同，分开校验互不污染。

输入方式：
  1) 单文件：python scripts/toonflow_sixkey_lint.py prompt.txt --duration 8 --refs 4
  2) 批量 JSON（数组，每项含 prompt，可选 code/no/id、dur/duration、refs/ref_order）：
     python scripts/toonflow_sixkey_lint.py batch.json --batch --json-out report.json
  3) 多段 txt 目录：python scripts/toonflow_sixkey_lint.py ./prompts_dir --batch
  4) 自检：python scripts/toonflow_sixkey_lint.py --selftest

退出码：0 = 全部 VALID / 1 = 存在 WARN（无 ERROR） / 2 = 存在 INVALID（有 ERROR）
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

# Windows 控制台 UTF-8 输出保护
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

FIELDS = [
    "subject_definitions",
    "summary",
    "retention_analysis",
    "detailed_description",
    "overall_soundscape",
    "non_diegetic_music",
]

# 散文否定指令模式（指向画面元素的否定约束才判，不把角色散文里的「总不能」「指不准」误判成负面提示）
NEGATIVE_PATTERNS_ZH = [
    r"不要(?:出现|有|加|带|画|生成|用|配|放|拍|字幕|路人|多余)",
    r"禁止(?:出现|有|加|带|画|生成|用|配|放|拍)",
    r"严禁|杜绝|切勿|不许出现|不准(?:出现|有|加|带)",
    r"不能(?:出现|带有|加字幕|配字幕|有字幕|离开画面|出画|换装)",
    r"不得(?:出现|添加|加|有|改变|变更|换装|删减)",
    r"别出现|不出现(?:在|任何|路人)|无需出现|不生成|不添加|不配有|不带有",
]
NEGATIVE_EN = [
    r"no extra (?:people|text|subtitles)", r"no (?:people|subtitles|watermark|text|music)\b",
    r"do not (?:show|add|include|change|generate|move|cut)", r"don't (?:show|add|include|change)",
    r"must not (?:appear|change|have|add)", r"without (?:subtitles|text|music|any people)",
    r"avoid (?:showing|adding|generating|extra)",
]

# 「无X / 不X」中属于画面正向质感描述、不应误判为负面指令的常见词
NON_NEG_WHITELIST_SUBSTR = [
    "无法", "无人", "无声", "无尘", "无痕", "无瑕", "无边", "无际", "无数", "无损",
    "不刻意", "不夸张", "不费力", "不紧不慢", "不动声色", "不慌不忙", "不加修饰",
    "不带情绪", "不带半点", "不动如山", "不卑不亢",
]

# 运镜英文受控词根（H3 官方词表核心 + 常用写法）
CAMERA_EN_RE = re.compile(
    r"\b(Push(?:es|ed)? In|Pull(?:s|ed)? Out|Zoom(?:s|ed)? In|Zoom(?:s|ed)? Out|"
    r"Pan(?:s|ned)? Left|Pan(?:s|ned)? Right|Truck(?:s|ed)? Left|Truck(?:s|ed)? Right|"
    r"Tilt(?:s|ed)? Up|Tilt(?:s|ed)? Down|Pedestal(?:s|ed)? Up|Pedestal(?:s|ed)? Down|"
    r"Arc Shot|Tracking Shot|Track(?:s|ed)? (?:Left|Right|Forward|Backward)|Static Shot|"
    r"Shake Slightly|Shake Strongly|Whip Pan|Crane Shot|Handheld|Fixed Camera)\b",
    re.I,
)
# 景别与机位词
SHOT_SIZE_RE = re.compile(r"特写|大特写|近景|中近景|中景|中全景|全景|远景|半身|双人|微距|full shot|medium shot|close-up|wide shot|medium-wide|medium close-up", re.I)
CAMERA_ANGLE_RE = re.compile(r"机位|俯拍|仰拍|微俯|微仰|平视|正面|侧面|侧向|过肩|越肩|前侧|左侧|右侧|POV|主观视角|over[- ]the[- ]shoulder|low[- ]angle|high[- ]angle|side[- ]angle|front[- ]angle|front[- ]side|eye[- ]level|table height|behind [A-Z]|right foreground|left foreground|camera stays|camera starts", re.I)

ACTION_WORDS = (
    "抬", "伸", "推", "拉", "拿", "抓", "握", "提", "按", "压", "拍", "敲", "戳", "弹",
    "转", "扭", "拧", "拧开", "掀", "翻开", "翻", "走", "迈", "跨", "退", "进", "凑", "倾",
    "起", "起身", "站起", "坐下", "瘫", "靠", "躺", "蹲", "跪", "跌", "扑", "挥", "甩", "掷", "抛",
    "接", "递", "放", "塞", "揣", "摸", "掏", "抽", "拔", "插", "换", "撕", "捏", "揉", "搓",
    "抹", "擦", "抿", "吹", "叹气", "眨眼", "眨", "眯", "睁", "皱", "蹙", "撇嘴", "咬牙", "咧嘴",
    "笑", "挑眉", "扬眉", "歪头", "摇头", "点头", "抬头", "低头", "扭头", "回头", "侧头", "倾身",
    "扫视", "扫过", "瞥", "瞟", "瞪", "盯", "凝望", "注视", "移开", "挪", "拖", "拉拽", "扯",
    "落", "落下", "砸", "斩", "劈", "刺", "削", "震", "颤动", "晃", "摇晃", "旋转", "滑", "滑落",
    "掉", "掉落", "滚", "飞溅", "溅", "涌", "喷", "爆", "炸", "亮", "亮起", "泛起", "浮现", "裂开",
)

WARDROBE_CHARS = re.compile(r"[袍裙冠簪佩靴带纱锦绸缎袖襟扣链珠玉冠饰刺绣绫罗]")


@dataclass
class Issue:
    level: str
    code: str
    msg: str
    detail: str = ""
    fix: str = ""

    def fmt(self) -> str:
        tag = {"ERROR": "✗", "WARN": "!", "INFO": "·"}[self.level]
        s = f"  {tag} [{self.code}] {self.msg}"
        if self.detail:
            s += f"\n      → {self.detail}"
        if self.fix:
            s += f"\n      ✎ 改：{self.fix}"
        return s


@dataclass
class OneResult:
    label: str
    issues: list = field(default_factory=list)
    stats: dict = field(default_factory=dict)

    def add(self, level, code, msg, detail="", fix=""):
        self.issues.append(Issue(level, code, msg, detail, fix))

    @property
    def verdict(self) -> str:
        if any(i.level == "ERROR" for i in self.issues):
            return "INVALID"
        if any(i.level == "WARN" for i in self.issues):
            return "WARN"
        return "VALID"


def strip_dialogue(text: str) -> str:
    t = re.sub(r"<d>.*?</d>", "〓", text, flags=re.S)
    t = re.sub(r"[“\"「『][^”\"」』]{1,200}[”\"」』]", "〓", t)
    return t


def parse_sections(text: str) -> tuple[list[str], dict[str, str]]:
    """按行首字段名切六键，兼容 `key:` 后换行或同行接值。返回 (按出现顺序的字段名, {字段: 内容})。"""
    order: list[str] = []
    buckets: dict[str, list[str]] = {}
    key_re = re.compile(r"^\s*(" + "|".join(FIELDS) + r")\s*:\s*(.*)$", re.I)
    cur = None
    for line in text.strip().splitlines():
        m = key_re.match(line)
        if m:
            cur = m.group(1).lower()
            order.append(cur)
            buckets[cur] = [m.group(2)]
        elif cur is not None:
            buckets[cur].append(line)
    return order, {k: "\n".join(v).strip() for k, v in buckets.items()}


def clean_d_body(raw: str) -> str:
    """去掉 <d> 开头的 [Chinese] 或英文表演标签，返回纯台词文本（保留标点）。"""
    b = raw.strip()
    b = re.sub(r"^\s*\[[^\]]*\]\s*", "", b)
    return b.strip()


def zh_char_count(s: str) -> int:
    return len(re.findall(r"[\u4e00-\u9fffA-Za-z0-9]", s))


def longest_common_substring(a: str, b: str) -> str:
    """两字符串的最长连续公共子串（用于查正文照抄长服化）。"""
    if not a or not b:
        return ""
    # 动态规划一行滚动
    prev = [0] * (len(b) + 1)
    best = 0
    best_end = 0
    for i in range(1, len(a) + 1):
        cur = [0] * (len(b) + 1)
        ai = a[i - 1]
        for j in range(1, len(b) + 1):
            if ai == b[j - 1]:
                cur[j] = prev[j - 1] + 1
                if cur[j] > best:
                    best = cur[j]
                    best_end = i
        prev = cur
    return a[best_end - best: best_end]


def check_one(
    text: str,
    label: str = "prompt",
    duration: float | None = None,
    ref_count: int | None = None,
    ref_order: list | None = None,
    max_cps: float = 5.6,
    neg_level: str = "ERROR",
) -> OneResult:
    r = OneResult(label=label)
    text = text.strip()
    if not text:
        r.add("ERROR", "EMPTY", "提示词为空")
        return r

    order, secs = parse_sections(text)

    # ---------- 1. 六键完整性与顺序 ----------
    missing = [f for f in FIELDS if f not in secs]
    if missing:
        r.add("ERROR", "SECTION_MISSING", f"缺少必填字段：{', '.join(missing)}",
              fix="补齐六键：subject_definitions / summary / retention_analysis / detailed_description / overall_soundscape / non_diegetic_music")
    if order:
        expected = [f for f in FIELDS if f in order]
        if order != expected:
            r.add("ERROR", "SECTION_ORDER", f"字段顺序错误：{' → '.join(order)}",
                  fix=f"按标准顺序重排：{' → '.join(FIELDS)}")

    # summary 必须标 [reference generation]
    if "summary" in secs and "[reference generation]" not in secs["summary"].lower():
        r.add("WARN", "SUMMARY_TAG_MISSING", "summary 未标 [reference generation] 任务类型",
              fix="summary 首句写成：[reference generation] The target video shows ...")

    # non_diegetic_music 必须显式声明（空行/N/A 之外留空会自配音乐）
    if "non_diegetic_music" in secs:
        music_val = secs["non_diegetic_music"].strip().rstrip("。")
        if not music_val:
            r.add("ERROR", "MUSIC_UNDECLARED", "non_diegetic_music 值为空，模型可能自配背景音乐",
                  fix="无配乐需求时写：\nnon_diegetic_music:\nN/A")

    # ---------- 2. 参考标签：{{ref N}} 或 <Picture N> ----------
    subject_text = secs.get("subject_definitions", "")
    det_text = secs.get("detailed_description", "")
    # 统计全文与分段用的 ref 编号（不把 [ref N] 之类算进来）
    full_refs = [int(x) for x in re.findall(r"\{\{\s*ref\s+(\d+)\s*\}\}", text, re.I)]
    pic_refs = [int(x) for x in re.findall(r"<Picture\s*(\d+)>", text, re.I)]
    used_refs = sorted(set(full_refs + pic_refs))

    # Subject 编号定义与正文引用闭环
    defined_subjects: dict[int, str] = {}  # subject_num -> 定义行
    for line in subject_text.splitlines():
        m = re.match(r"\s*<Subject\s*(\d+)>\s*(?:是|is)\s*([^\n]+)", line, re.I)
        if m:
            n = int(m.group(1))
            defined_subjects[n] = m.group(0).strip()

    all_body_refs = re.findall(r"<Subject\s*(\d+)>", det_text + "\n" + secs.get("retention_analysis", ""))
    undeclared = sorted({int(x) for x in all_body_refs if int(x) not in defined_subjects})
    if undeclared:
        r.add("ERROR", "SUBJECT_UNDECLARED", f"正文引用了未在 subject_definitions 定义的 Subject：{undeclared}",
              detail=f"已定义 Subject：{sorted(defined_subjects.keys())}")

    if defined_subjects:
        sub_nums = sorted(defined_subjects.keys())
        if sub_nums != list(range(1, len(sub_nums) + 1)):
            r.add("WARN", "SUBJECT_NUMBER_GAP", f"Subject 编号不连续：{sub_nums}", "建议从 <Subject 1> 连续编号")

    # 每个 Subject 在定义中绑定的 ref 集合 vs 正文引用集合（正文用了该 Subject 未声明绑定的 ref 容易串脸）
    sub_bound_refs: dict[int, set[int]] = {}
    for n, line in defined_subjects.items():
        nums = [int(x) for x in re.findall(r"\{\{\s*ref\s+(\d+)\s*\}\}", line, re.I)]
        nums += [int(x) for x in re.findall(r"<Picture\s*(\d+)>", line, re.I)]
        sub_bound_refs[n] = set(nums)

    # 检查正文中 <Subject N> 附近 120 字内紧跟的 {{ref k}} 是否在该 Subject 绑定集合里
    for m in re.finditer(r"<Subject\s*(\d+)>", det_text):
        n = int(m.group(1))
        ctx = det_text[m.end(): m.end() + 120]
        near = re.findall(r"\{\{\s*ref\s+(\d+)\s*\}\}", ctx, re.I)
        if near and n in sub_bound_refs and sub_bound_refs[n]:
            bound = sub_bound_refs[n]
            for rf in near:
                # 若附近出现的是「下个 Subject 自己的 ref」要排除：简单截到下一个 <Subject 前
                sub_ctx = re.split(r"<Subject\s*\d+>", ctx)[0]
                sub_near = [int(x) for x in re.findall(r"\{\{\s*ref\s+(\d+)\s*\}\}", sub_ctx, re.I)]
                for sn in sub_near:
                    if sn not in bound:
                        r.add("ERROR", "SUBJECT_REF_MISMATCH",
                              f"正文中 <Subject {n}> 旁引用了 {{ref {sn}}}，但该 Subject 定义绑定的是 {sorted(bound)}",
                              "参考槽错位会直接把别人服装/脸套过来；请核对 ref 编号")

    # ref 连续性：允许从 1 连续递增（因为环境/道具都在 ref 里，通常全用）
    if used_refs:
        if used_refs != list(range(1, len(used_refs) + 1)):
            r.add("ERROR", "REF_INDEX_GAP", f"{{{{ref N}}}} 编号不连续：{used_refs}",
                  "编号必须从 1 连续递增，ToonFlow 按 referenceOrder（连线顺序）替换为 <Picture N>")
        if ref_count is not None and ref_order is None:
            over = [x for x in used_refs if x > ref_count]
            if over:
                r.add("ERROR", "REF_INDEX_OUT_OF_RANGE", f"引用了超出参考图数量（{ref_count}）的 ref：{over}")

    # ref_order 槽位核对：传入参考源顺序列表（节点名/文件名），若 subject_definitions 中出现与位置不符的语义提示就难判，
    # 这里重点核对：subject_definitions 用到的 ref 编号必须在 1..len(ref_order) 内。
    effective_ref_count = len(ref_order) if ref_order is not None else ref_count
    if effective_ref_count is not None:
        over = [x for x in used_refs if x > effective_ref_count]
        if over:
            r.add("ERROR", "REF_INDEX_OUT_OF_RANGE",
                  f"提示词引用了 {{ref {over}}}，但实际只接了 {effective_ref_count} 个参考源",
                  detail=f"入边顺序（前 {effective_ref_count} 槽）共 {effective_ref_count} 项")
        unused = sorted(set(range(1, effective_ref_count + 1)) - set(used_refs))
        if unused:
            r.add("WARN", "REF_UNUSED", f"已连线参考图但提示词未引用槽位：{unused}",
                  "白占 referenceOrder 槽位且容易让后续编号错位；用不到的参考图不要接")

    if not full_refs and pic_refs and full_refs != pic_refs:
        pass  # 纯 <Picture N> 用户已认可，无需额外提示

    # ---------- 3. retention_analysis 锚点精简 ----------
    subj_lines = [l.strip() for l in subject_text.splitlines() if "<Subject" in l]

    def _static_cloth_part(line_str: str) -> str:
        # 按标点切成子句，只剔除以「当前状态：」开头的那个状态子句，保留其余服化/参考子句
        clauses = re.split(r"([，。；\n])", line_str)
        out = []
        i = 0
        while i < len(clauses):
            seg = clauses[i]
            sep = clauses[i + 1] if i + 1 < len(clauses) else ""
            if not seg.strip().startswith("当前状态："):
                out.append(seg + sep)
            i += 2
        return "".join(out)

    subj_lines_static = [_static_cloth_part(l) for l in subj_lines]
    ret_text = secs.get("retention_analysis", "")
    if ret_text:
        if "<Subject" in subject_text and "fully_preserved" not in ret_text:
            r.add("WARN", "RETENTION_NO_FULLY_PRESERVED", "retention_analysis 缺少 fully_preserved 声明")
        ret_lines = [l.strip() for l in ret_text.splitlines() if "<Subject" in l]
        for rl in ret_lines:
            if "按本段状态" in rl or "状态描述呈现" in rl:
                continue
            for sl in subj_lines_static:
                common = longest_common_substring(rl, sl)
                if len(common) >= 20 and WARDROBE_CHARS.search(common):
                    r.add("WARN", "WARDROBE_ANCHOR_VERBOSE",
                          f"retention_analysis 大段照抄服化细节：「{common[:28]}…」",
                          fix="精简为：五官骨相与服化道严格保留自参考图；状态变化另写「发型冠饰按本段状态呈现」")
                    break

    # ---------- 4. 正文服化重复 & 动作/机位/负面词 ----------
    det_no_d = strip_dialogue(det_text)
    if subj_lines_static and det_no_d:
        phrases = []
        for sl in subj_lines_static:
            phrases.extend(re.split(r"[，。、；：,\.\n]", sl))
        repeats = []
        for ph in phrases:
            ph = ph.strip(" ，、")
            if len(ph) >= 14 and WARDROBE_CHARS.search(ph) and "参考" not in ph and "当前状态" not in ph and "是" not in ph[:4]:
                if ph in det_no_d and ph not in repeats:
                    repeats.append(ph)
        if repeats:
            r.add("WARN", "WARDROBE_REPEAT_IN_BODY",
                  f"正文重复描述长服化 {len(repeats)} 处：「{repeats[0][:24]}…」",
                  "参考图已锁服化，正文重复写长服化易让 H3 重新画衣服导致换装/崩脸；正文只写本段状态增量与动作")

    # 运镜与机位
    en_moves = CAMERA_EN_RE.findall(det_text)
    cn_moves = re.findall(r"推近|推镜|拉远|拉镜|左摇|右摇|左移|右移|环绕|跟拍|跟随|横移|推进|拉出|静止|固定机位|手持", det_text)
    r.stats["camera_moves"] = sorted({m for m in en_moves})
    has_shot_line = bool(re.search(r"\[Shot\s*\d+\]", det_text))
    if not has_shot_line:
        r.add("ERROR", "NO_SHOT_MARKER", "detailed_description 缺少 [Shot N] 镜头标记")
    if not en_moves and not cn_moves:
        r.add("WARN", "NO_CAMERA_MOVE", "未检测到运镜声明（英文受控词如 Push In / Truck Left，或中文推近/横移等）",
              "全固定镜头会让画面死板；给单镜头配一个主运镜并写幅度与速度，如 Push In with small amplitude at slow speed")
    if not (SHOT_SIZE_RE.search(det_text) and CAMERA_ANGLE_RE.search(det_text)):
        r.add("WARN", "CAMERA_FRAMING_INCOMPLETE", "景别或机位方位交代不全（建议同时写清景别 + 机位在何侧朝何方向拍）")
    if en_moves and len({m.lower() for m in en_moves if m.lower() == "static shot"}) == len({m.lower() for m in en_moves}):
        r.add("WARN", "STATIC_SHOT_ONLY", "全部使用 Static Shot，画面易死板", "若非刻意定格压迫感，建议加小幅 Push In / Truck / Pan 增加呼吸感")

    # 散文负面词（剔除 <d> 与标签）
    vis = strip_dialogue(text)
    neg_hits = []
    for pat in NEGATIVE_PATTERNS_ZH:
        for m in re.finditer(pat, vis):
            ctx = vis[max(0, m.start() - 8): m.end() + 12].replace("\n", " ")
            neg_hits.append((m.group(0), ctx))
    for pat in NEGATIVE_EN:
        for m in re.finditer(pat, vis, re.I):
            ctx = vis[max(0, m.start() - 8): m.end() + 12].replace("\n", " ")
            neg_hits.append((m.group(0), ctx))
    if neg_hits:
        lv = neg_level if neg_level in ("ERROR", "WARN") else "ERROR"
        sample = "；".join(f"「{w}」({ctx})" for w, ctx in neg_hits[:3])
        r.add(lv, "NEGATIVE_IN_PROSE", f"散文部分检出 {len(neg_hits)} 处负面表述（要求只写画面内可见正向内容）",
              detail=sample, fix="删掉否定词，改写成正向可见对象：如「完全看不见灯丝」改为「灯丝位置溶成一团柔和暖白高光」")

    # ---------- 5. <d> 台词容器、完整句、OS 嘴部锁、语速窗、音色 ----------
    d_matches = list(re.finditer(r"<d>(.*?)</d>", text, re.S))
    open_d = len(re.findall(r"<d>", text))
    close_d = len(re.findall(r"</d>", text))
    if open_d != close_d:
        r.add("ERROR", "D_TAG_UNCLOSED", f"<d> 标签未配对（开 {open_d} / 闭 {close_d}）")

    r.stats["dialogues"] = len(d_matches)

    # 结尾标点与半截台词
    bad_end = []
    for m in d_matches:
        b = clean_d_body(m.group(1))
        if not b:
            r.add("ERROR", "D_EMPTY", "存在空的 <d> 标签")
            continue
        if b[-1] not in ".?!。！？":
            bad_end.append(b[-18:])
    if bad_end:
        r.add("ERROR", "D_HALF_SENTENCE", f"{len(bad_end)} 条 <d> 未以完整句标点（。/？/！）收尾，会生成半截台词",
              detail="例：" + " | ".join(bad_end[:3]),
              fix="把长台词按语义拆成完整的短句放进多个 <d>，每句 <d> 都以 。或？或！ 收尾；删半句保整句，不要靠截断凑时长")

    # OS 必须锁嘴唇 + 台词框标点白名单（; 分号拆句）
    is_os = bool(re.search(r"off-screen|内心独白|内心OS|内心吐槽|画外心声", det_text, re.I))
    mouth_locked = bool(re.search(r"双唇紧闭|双唇闭合|唇线.*闭合|嘴唇紧闭|嘴部紧闭|双唇全程紧闭|唇线全程闭合|lips remain completely closed|lips remain closed|lips stay closed|mouth remains closed", det_text, re.I))
    if is_os and not mouth_locked:
        r.add("ERROR", "OS_MOUTH_NOT_LOCKED", "提示词含内心独白 / off-screen，但未声明人物双唇紧闭",
              "不锁嘴部 H3 会把 OS 当口播驱动张嘴，甚至角色越说越激动对着镜头念旁白",
              fix="在 (Sx) 前补：画面内所有人物双唇紧闭、唇线全程闭合不动")

    for m in d_matches:
        b = clean_d_body(m.group(1))
        if re.search(r"[;；]", b):
            r.add("WARN", "D_SEMICOLON", f"<d> 内含分号，建议拆成两句：…{b[-20:]}")

    # (S\d+) 检查：具身说话人缺 (Sx) 才报；公文传音/系统播报/纯画外播报无具身 Subject 说话人时豁免
    has_embodied_speaker = bool(re.search(r"<Subject\s*\d+>\s*（[^）]+）[^<\n]{0,80}(?:说道|开口|说|答|问|喊|唱)", det_text))
    if d_matches and not re.search(r"\(S\d+\)", det_text):
        if has_embodied_speaker:
            r.add("WARN", "NO_SPEAKER_ID", "具身角色有 <d> 台词但未标说话人 (S1)/(S2)",
                  "多角色时缺 (S1) 标记容易音色串线；同一段内不同说话人分别编号")

    # 相邻动嘴 <d> 直接裸贴 </d><d> 的衔接检查（OS 连珠炮允许直接贴）
    for i in range(len(d_matches) - 1):
        gap = text[d_matches[i].end(): d_matches[i + 1].start()]
        # 判断这组 <d> 是否属于同一段 OS（两个 <d> 之间离得近且前面最近引导是 off-screen）
        prev_chunk = text[max(0, d_matches[i].start() - 220): d_matches[i].start()]
        pair_is_os = ("off-screen" in prev_chunk or "内心独白" in prev_chunk) and len(gap) < 60
        if gap.strip() == "" and not pair_is_os:
            r.add("WARN", "DIALOGUE_JOIN_BARE",
                  "同段相邻两句动嘴台词直接 </d><d> 裸拼，无换气或闭嘴过渡，容易吞句或一人没说完另一人抢声",
                  fix="两句之间加衔接：第一句说完双唇闭合、换气半拍后再次张口说道：<d>[Chinese] …</d>；若想连读加「原声连贯换气接下一句」")

    # 音色基础串提取（用于跨段一致性对比）与发声时间窗语速
    # 匹配引导片段：从 (Sx) 往前最多 260 字截取，解析 发声时间窗、音色为、说话人名
    voice_timbres: dict[str, str] = {}  # 角色名 -> 基础音色串（存入 r.stats 供批量汇总）
    windows = list(re.finditer(r"发声时间窗\s*([0-9.]+)\s*[–—\-~～]\s*([0-9.]+)\s*秒?", det_text))

    # 将 <d> 归属到离它最近的前一个「发声时间窗」（若该窗之后到下一窗前）或整段
    assigned_to_window: dict[int, list[re.Match]] = {i: [] for i in range(len(windows))}
    unassigned_ds: list[re.Match] = []
    for dm in d_matches:
        # 找 dm 前面最后一个窗口
        prior = [i for i, w in enumerate(windows) if w.end() <= dm.start()]
        if prior:
            idx = prior[-1]
            # 如果中间隔了下一个发声时间窗就不属于该窗（上面 prior[-1] 已保证）
            assigned_to_window[idx].append(dm)
        else:
            unassigned_ds.append(dm)

    # Subject 编号 -> 角色名映射（给音色一致性分组用）
    subj_name_map: dict[str, str] = {}
    for m in re.finditer(r"<Subject\s*(\d+)>\s*是\s*([^，,\n]+)", subject_text):
        subj_name_map[m.group(1)] = m.group(2).strip()

    for i, w in enumerate(windows):
        a, b = float(w.group(1)), float(w.group(2))
        span = b - a
        wds = assigned_to_window[i]
        # 判定该窗是 OS 还是动嘴：看窗口前 220 字
        head = det_text[max(0, w.start() - 220): w.start()]
        win_is_os = bool(re.search(r"off-screen|内心独白|内心OS|画外心声", head))
        chars = sum(zh_char_count(clean_d_body(dm.group(1))) for dm in wds)
        if wds and span > 0:
            cps = chars / span
            who = _extract_speaker_before(head, subj_name_map)
            tm = re.search(r"音色为([^，,；\n]+)", head)
            if tm and who:
                voice_timbres.setdefault(who, tm.group(1).strip())
            r.stats.setdefault("speech_windows", []).append(
                {"range": [a, b], "chars": chars, "cps": round(cps, 2), "is_os": win_is_os, "who": who}
            )
            if cps > max_cps:
                r.add("ERROR", "SPEECH_RATE_TOO_HIGH",
                      f"{'OS' if win_is_os else '台词'} 发声窗 {a}–{b}s（{span:.1f}s）塞了 {chars} 字，实需 {cps:.2f} 字/秒 > 上限 {max_cps}",
                      "H3 原生生成超过约 5.5–5.8 字/秒会吞字、粘连或说不完。红果成片快很多靠后期倍速，提示词层要靠句短、少气口而非硬塞字",
                      fix=f"把该窗台词精简到 ≤{int(span * max_cps)} 字（删修饰词、两句合一，或把剩余整句移到下一镜）")
            elif span - 0.15 > chars / 4.0 and chars > 0 and not win_is_os:
                r.add("INFO", "SPEECH_RATE_SLOW", f"发声窗 {a}–{b}s 语速约 {cps:.2f} 字/秒（偏慢，台词少时间窗宽）")

    # 没有时间窗的兜底语速检查：整段 <d> 总字数 ÷ duration（若有）
    if d_matches and not windows:
        total_chars = sum(zh_char_count(clean_d_body(dm.group(1))) for dm in d_matches)
        if duration:
            avail = max(duration - 0.6, 1.0)
            cps = total_chars / avail
            r.stats["speech_cps_fallback"] = round(cps, 2)
            if cps > max_cps:
                r.add("ERROR", "SPEECH_RATE_TOO_HIGH",
                      f"未写发声时间窗，按整段 {duration}s 估算语速 {cps:.2f} 字/秒 > {max_cps}",
                      fix="在台词引导行补「发声时间窗 X–Y秒」并按窗口字数压缩台词")
            else:
                r.add("WARN", "SPEECH_WINDOW_MISSING", "台词未写显式「发声时间窗 X–Y秒」",
                      "显式时间窗能把发声起点和时长钉死，避免前戏太久话说完没画面或抢台词")
        else:
            r.add("WARN", "SPEECH_WINDOW_MISSING", "未检测到发声时间窗，且未传 --duration 无法估算语速容量")

    if duration and d_matches:
        density_chars = sum(zh_char_count(clean_d_body(dm.group(1))) for dm in d_matches)
        density_load = density_chars / max(duration - 0.6, 1.0)
        slow_exempt = bool(re.search(
            r"density[-_ ]exempt|intentional slow|deliberate (?:slow|pause)|necessary slow beat|"
            r"必要慢镜|刻意停顿|情绪停顿|动作爆点|高能特效",
            det_text + "\n" + secs.get("summary", ""),
            re.I,
        ))
        r.stats["dialogue_chars"] = density_chars
        r.stats["dialogue_load_cps"] = round(density_load, 2)
        if duration >= 6 and density_load < 2.5 and not slow_exempt:
            r.add(
                "WARN",
                "DIALOGUE_DENSITY_LOW",
                f"按 {duration:.0f}s 估算仅 {density_chars} 字人声（约 {density_load:.2f} 字/秒），句后再留反应/停顿会偏拖",
                "S14–S21 出片复盘：单句 12–22 字 + 长反应会导致剪辑后时长不足；红果后期倍速不能替代 H3 生成层的信息密度。",
                fix="补成主句+补刀/反转/短接话，6s 约 22–28 字、7s 约 26–32 字、8s 约 30–38 字；台词 0.5s 内进入，删句后长等待。若本镜确为动作爆点/关键情绪停顿，在 summary 标注 density-exempt 并确保不连续出现。",
            )

    r.stats["voice_timbres"] = voice_timbres

    # ---------- 6. 空镜 0 动作红线（非特写无台词纯静止段） ----------
    has_dialogue = len(d_matches) > 0
    body_for_action = strip_dialogue(det_text)
    # 去掉机位朝向描述里的「拍」字（如「朝东北拍」「向左拍」是机位而非拍击动作）
    body_for_action = re.sub(r"[\u4e00-\u9fff]{1,6}拍(?:，|。|\s|$)", "机位", body_for_action)
    # 人物/交互动作词（排除风吹竹影、光影晃动等纯环境微动）
    CHAR_ACT = (
        "抬", "伸", "推", "拉", "拿", "抓", "握", "提", "按", "压", "拍", "敲", "戳", "弹",
        "掀", "翻", "走", "迈", "跨", "退", "凑", "倾", "起身", "站起", "坐下", "瘫", "靠", "躺",
        "蹲", "跌", "扑", "挥", "甩", "掷", "抛", "接", "递", "塞", "摸", "掏", "抽", "拔", "插",
        "撕", "捏", "揉", "抿", "吹", "眨眼", "眨", "眯", "睁", "皱", "蹙", "撇嘴", "咬牙", "咧嘴",
        "笑", "挑眉", "歪头", "摇头", "点头", "抬头", "低头", "扭头", "回头", "侧头", "扫视",
        "瞥", "瞟", "瞪", "盯", "移开", "挪", "扯", "斩", "劈", "刺", "横剑", "拔剑", "收剑", "踏",
    )
    has_char_action = any(w in body_for_action for w in CHAR_ACT)
    # 明确静态声明（静止不动/空镜定格/一动不动）视作 0 动作
    static_claim = bool(re.search(r"纯空镜|空镜镜头|无动作空镜|画面静止不动|镜头画面静止|全程静止定格|一动不动|保持静止不动", body_for_action))
    is_closeup_only = bool(re.search(r"特写", det_text)) and not re.search(r"中景|全景|近景|中近景|半身|双人", det_text)
    if not has_char_action and static_claim:
        if is_closeup_only:
            r.add("WARN", "CLOSEUP_STATIC_ONLY", "纯静止特写段（若为 1s 左右短特写可接受，长静态特写易被划走）")
        else:
            r.add("ERROR", "DEAD_AIR_STATIC_SHOT", "非特写镜头写成纯静止/空镜 0 动作（漫剧留存红线）",
                  fix="非特写镜头必须有持续肢体动作或物理变化；删掉空镜段或给它加明确动作与台词/OS")
    if not has_dialogue and duration and duration > 6 and not is_closeup_only:
        r.add("INFO", "LONG_NO_VOICE_SEGMENT", f"整段 {duration}s 无 <d> 人声（动作{'丰富' if has_char_action else '偏少'}），人工确认节奏不拖")

    # 说话人音色描述缺失检查（有 <d> 但引导里既无「音色为」也无英文表演标签）
    if d_matches and "音色为" not in det_text and not re.search(r"表演：|voice:|tone:|\b(?:male|female)\s+(?:inner\s+)?voice\b", text, re.I):
        r.add("WARN", "VOICE_TONE_MISSING", "台词引导未写「音色为…」音色锚点（不同镜头 TTS 音色容易漂移）",
              fix="每个角色固定一句基础音色描述，例如：音色为清亮微懒的年轻男声，（逗号后接本段自由语气/语速）")

    return r


def _extract_speaker_before(head: str, subj_name_map: dict[str, str] | None = None) -> str:
    """从发声时间窗前的文本提取说话角色名：优先 <Subject N>（角色名）或中文姓名括号（排除 off-screen 等英文标签）。"""
    # 1) 最近的 <Subject N>（角色名）
    subj_hits = list(re.finditer(r"<Subject\s*(\d+)>\s*(?:（([^）]+)）)?", head))
    # 2) 最近的中文角色括号
    cn_parens = [m for m in re.finditer(r"（([^（）\n]{1,12})）", head)
                 if re.search(r"[\u4e00-\u9fff]", m.group(1)) and "off-screen" not in m.group(1).lower() and m.group(1) not in ("断句",)]
    last_subj_pos = subj_hits[-1].start() if subj_hits else -1
    last_paren_pos = cn_parens[-1].start() if cn_parens else -1
    if last_paren_pos > last_subj_pos and cn_parens:
        return cn_parens[-1].group(1).strip()
    if subj_hits:
        sid = subj_hits[-1].group(1)
        if subj_hits[-1].group(2) and "off-screen" not in subj_hits[-1].group(2).lower():
            return subj_hits[-1].group(2).strip()
        if subj_name_map and sid in subj_name_map:
            return subj_name_map[sid]
        return f"Subject{sid}"
    # 系统音/旁白等无 Subject 的情况
    if "公文" in head or "传音" in head or "系统" in head:
        return "系统/传音"
    m3 = re.search(r"\((S\d+)\)", head)
    return m3.group(1) if m3 else "未命名说话人"


# ---------------------------------------------------------------- 自检与批量


def _selftest_prompt() -> str:
    return """subject_definitions:
<Subject 1> 是阿闲，面部参考与全身服化参考 {{ref 1}}、{{ref 2}}，当前状态：神色松弛。身穿青灰粗布长袍腰束旧麻布腰带。
<Subject 2> 是后山竹林环境，场景参考 {{ref 3}}。
summary:
[reference generation] The target video shows a man on a bench talking.
retention_analysis:
<Subject 1> (appears in [Shot 1]): fully_preserved - 五官骨相与服化道严格保留自参考图。
<Subject 2> (appears in [Shot 1]): fully_preserved - 场景地形保留自参考图。
detailed_description:
国产3D国漫半写实画风，斜阳暖光。
[Shot 1] 镜头采用中近景，机位在人物正前方偏左平视拍，The camera performs a Push In with small amplitude at slow speed. 窗外竹影轻晃。阿闲抬手挠了挠下巴，翘起二郎腿。
<Subject 1>（阿闲）的内心独白以画外音呈现（off-screen），音色为清亮微懒的年轻男声，痞气自嘲、语速偏快，发声时间窗 1.0–6.0秒，画面内所有人物双唇紧闭、唇线全程闭合不动 (S1)：<d>[Chinese] 我叫阿闲，在这破山头苟了八年，灵田的规矩我懂。</d>。
落幅画面：阿闲继续转着草茎。
overall_soundscape:
风吹过竹叶沙沙声。
non_diegetic_music:
N/A"""


def run_selftest() -> int:
    good = _selftest_prompt()
    passed = failed = 0

    def expect(name: str, text: str, want_invalid: bool, must_code: str | None = None, **kw):
        nonlocal passed, failed
        res = check_one(text, label=name, duration=8, **kw)
        is_inv = res.verdict == "INVALID"
        ok = is_inv == want_invalid
        if must_code and not any(i.code == must_code for i in res.issues):
            ok = False
        if ok:
            passed += 1
            print(f"  ✓ {name} -> {res.verdict}")
        else:
            failed += 1
            print(f"  ✗ {name} 期望 INVALID={want_invalid}，实际 {res.verdict}，must_code={must_code}")
            for i in res.issues:
                print("     ", i.code, i.msg)

    print("=== toonflow_sixkey_lint 自检 ===")
    expect("good_base", good, False)
    expect("good_base_full_ref", good, False, ref_order=["a", "b", "c"])
    expect("half_d_comma", good.replace("灵田的规矩我懂。", "灵田的规矩我，"), True, "D_HALF_SENTENCE")
    expect("half_d_colon", good.replace("灵田的规矩我懂。", "我只想说："), True, "D_HALF_SENTENCE")
    expect("half_d_nodots", good.replace("灵田的规矩我懂。", "灵田的规矩我懂"), True, "D_HALF_SENTENCE")
    expect("os_no_lips", good.replace("画面内所有人物双唇紧闭、唇线全程闭合不动", "神色平静"), True, "OS_MOUTH_NOT_LOCKED")
    expect("neg_in_prose", good.replace("窗外竹影轻晃", "窗外不要出现路人"), True, "NEGATIVE_IN_PROSE")
    expect("neg_wl_ok", good.replace("窗外竹影轻晃", "室内寂静无声"), False)
    expect("ref_gap", good.replace("{{ref 2}}", "{{ref 3}}"), True, "REF_INDEX_GAP")
    expect("ref_overflow", good, True, "REF_INDEX_OUT_OF_RANGE", ref_order=["a", "b"])
    expect("subj_undeclared", good.replace("<Subject 1>（阿闲）", "<Subject 9>（阿闲）"), True, "SUBJECT_UNDECLARED")
    expect("speech_too_fast", good.replace("发声时间窗 1.0–6.0秒", "发声时间窗 1.0–2.2秒"), True, "SPEECH_RATE_TOO_HIGH")
    sparse_dialogue = re.sub(r"<d>.*?</d>", "<d>[Chinese] 快走。</d>", good, flags=re.S)
    expect("dialogue_density_low", sparse_dialogue, False, "DIALOGUE_DENSITY_LOW")
    expect("section_missing", good.replace("non_diegetic_music:\nN/A", ""), True, "SECTION_MISSING")
    expect("section_order", good.replace("summary:\n[reference generation] The target video shows a man on a bench talking.\nretention_analysis:",
                                         "retention_analysis:\nsummary:\n[reference generation] The target video shows a man on a bench talking."), True, "SECTION_ORDER")
    expect("music_empty", good.replace("N/A", "   "), True, "MUSIC_UNDECLARED")
    # 专门测非特写纯静止 0 动作
    da_clean = good.replace("阿闲抬手挠了挠下巴，翘起二郎腿。", "镜头画面静止不动，环境静止。")
    da_clean = re.sub(r"<Subject 1>（阿闲）的内心独白.*?。\n", "", da_clean, flags=re.S)
    expect("dead_air_clean", da_clean, True, "DEAD_AIR_STATIC_SHOT")
    # 正文精确照抄 ≥14 字服化片段，期望判 WARN 且命中 WARDROBE_REPEAT_IN_BODY
    good_wardrobe = good.replace(
        "当前状态：神色松弛。身穿青灰粗布长袍腰束旧麻布腰带。",
        "当前状态：神色松弛，身穿青灰粗布长袍腰束旧麻布腰带。",
    ).replace("阿闲抬手挠了挠下巴，翘起二郎腿。", "阿闲身穿青灰粗布长袍腰束旧麻布腰带，抬手挠了挠下巴。")
    res_w = check_one(good_wardrobe, label="wardrobe_repeat")
    ok_w = res_w.verdict == "WARN" and any(i.code == "WARDROBE_REPEAT_IN_BODY" for i in res_w.issues)
    if ok_w:
        passed += 1
        print("  ✓ wardrobe_repeat_detected -> 命中 WARN WARDROBE_REPEAT_IN_BODY")
    else:
        failed += 1
        print(f"  ✗ wardrobe_repeat_detected 未命中，实际 {res_w.verdict}")

    print(f"自检结果：{passed}/{passed+failed} 通过")
    return 0 if failed == 0 else 1


def load_batch_items(path: Path) -> list[dict]:
    if path.is_dir():
        items = []
        for p in sorted(path.glob("*.txt")):
            dur_m = None
            items.append({"label": p.stem, "text": p.read_text(encoding="utf-8")})
        return items
    raw = path.read_text(encoding="utf-8")
    if path.suffix.lower() == ".json" or raw.lstrip().startswith("["):
        arr = json.loads(raw)
        if isinstance(arr, dict):
            # 支持 {"items": [...]} 或 {"prompts": [...]} 或 {code: prompt_str}
            if "items" in arr:
                arr = arr["items"]
            elif "prompts" in arr:
                arr = arr["prompts"]
            else:
                arr = [{"label": k, "text": v} for k, v in arr.items()]
        items = []
        for idx, it in enumerate(arr):
            if isinstance(it, str):
                items.append({"label": f"item_{idx+1}", "text": it})
                continue
            label = str(it.get("code") or it.get("no") or it.get("id") or f"item_{idx+1}")
            prompt = it.get("prompt") or it.get("text") or ""
            dur = it.get("dur") or it.get("duration")
            refs = it.get("ref_order") if "ref_order" in it else it.get("refs")
            rcount = it.get("ref_count")
            items.append({"label": label, "text": prompt, "dur": dur, "refs": refs, "ref_count": rcount})
        return items
    # 纯文本单段
    return [{"label": path.stem, "text": raw}]


def main() -> int:
    ap = argparse.ArgumentParser(description="ToonFlow 中文六键 H3 提示词审核器")
    ap.add_argument("file", nargs="?", help="提示词 .txt、批量 .json 或目录")
    ap.add_argument("--text", help="直接传一段提示词文本")
    ap.add_argument("--batch", action="store_true", help="按批量模式处理（默认 .json/目录也自动走批量）")
    ap.add_argument("--duration", type=float, default=None, help="单段时长（秒），整数 5–10 为本地常见档位")
    ap.add_argument("--refs", type=int, default=None, help="该段参考图数量（槽位总数）")
    ap.add_argument("--ref-order", nargs="+", default=None, help="按入边顺序传入参考图名称，核对 ref 槽位上限")
    ap.add_argument("--max-cps", type=float, default=5.6, help="发声时间窗语速上限（字/秒），默认 5.6")
    ap.add_argument("--neg-warn", action="store_true", help="把散文负面词从 ERROR 降为 WARN")
    ap.add_argument("--json", action="store_true", help="输出 JSON 结果")
    ap.add_argument("--json-out", help="把 JSON 报告另存到指定文件")
    ap.add_argument("--selftest", action="store_true", help="运行内置自检样例")
    args = ap.parse_args()

    if args.selftest:
        return run_selftest()

    if args.text is not None:
        items = [{"label": "inline", "text": args.text, "dur": args.duration}]
    elif args.file:
        p = Path(args.file)
        items = load_batch_items(p)
        if (args.batch or p.is_dir() or p.suffix.lower() == ".json") and len(items) == 1 and not isinstance(items[0].get("text"), str):
            pass
    else:
        print("请提供提示词文件、--text 或 --selftest", file=sys.stderr)
        return 2

    is_batch = args.batch or (args.file and (Path(args.file).is_dir() or Path(args.file).suffix.lower() == ".json")) or len(items) > 1
    neg_level = "WARN" if args.neg_warn else "ERROR"

    results = []
    all_timbres: dict[str, list[tuple[str, str]]] = {}
    for it in items:
        dur = it.get("dur") if it.get("dur") is not None else args.duration
        ro = it.get("refs") if it.get("refs") is not None else args.ref_order
        rc = it.get("ref_count") if it.get("ref_count") is not None else args.refs
        r = check_one(it["text"], label=it["label"], duration=dur, ref_count=rc, ref_order=ro, max_cps=args.max_cps, neg_level=neg_level)
        for who, tm in r.stats.get("voice_timbres", {}).items():
            all_timbres.setdefault(who, []).append((it["label"], tm))
        results.append(r)

    # 跨段音色一致性（批量模式下）
    cross_issues: list[str] = []
    if is_batch:
        for who, pairs in all_timbres.items():
            base_set = sorted({tm for _, tm in pairs})
            if len(base_set) > 1:
                cross_issues.append(f"角色「{who}」基础音色跨段不一致：{base_set}（出现在 {', '.join(sorted({lbl for lbl, _ in pairs}))}）")

    n_invalid = sum(1 for r in results if r.verdict == "INVALID")
    n_warn = sum(1 for r in results if r.verdict == "WARN")
    n_valid = sum(1 for r in results if r.verdict == "VALID")
    overall_invalid = n_invalid > 0
    overall_warn = (not overall_invalid) and (n_warn > 0 or len(cross_issues) > 0)
    overall = "INVALID" if overall_invalid else ("WARN" if overall_warn else "VALID")

    if args.json or args.json_out:
        payload = {
            "overall": overall,
            "summary": {"total": len(results), "valid": n_valid, "warn": n_warn, "invalid": n_invalid},
            "cross_voice_issues": cross_issues,
            "items": [
                {
                    "label": r.label, "verdict": r.verdict, "stats": r.stats,
                    "issues": [i.__dict__ for i in r.issues],
                } for r in results
            ],
        }
        s = json.dumps(payload, ensure_ascii=False, indent=2)
        if args.json:
            print(s)
        if args.json_out:
            Path(args.json_out).write_text(s, encoding="utf-8")

    if not args.json:
        print(f"ToonFlow 六键审核：{overall}（共 {len(results)} 段：VALID {n_valid} / WARN {n_warn} / INVALID {n_invalid}）")
        for r in results:
            icon = {"VALID": "✓", "WARN": "!", "INVALID": "✗"}[r.verdict]
            print(f"\n{icon} {r.label}  [{r.verdict}]  (dialogues={r.stats.get('dialogues', 0)})")
            for i in r.issues:
                print(i.fmt())
        if cross_issues:
            print("\n跨段一致性问题：")
            for c in cross_issues:
                print(f"  ! [VOICE_TONE_DRIFT] {c}")

    return {"VALID": 0, "WARN": 1, "INVALID": 2}[overall]


if __name__ == "__main__":
    sys.exit(main())
