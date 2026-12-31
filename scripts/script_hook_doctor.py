#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
script_hook_doctor.py — 短剧 / 漫剧剧本与分镜的留存钩子 + 剧本医生规则审核器

定位：在写 H3 提示词「之前」审剧本与分镜，避免「提示词格式全对，但拍出来没人看」。
顺序铁律：先过本脚本审剧本留存与爽点结构 → 改完剧本 → 再写六键提示词 → 跑 toonflow_sixkey_lint.py。

融合方法论（规则自研抽象归纳）：
  1. 红果官方《短剧编剧教程·黄金开场》+ 漫剧投放爆款方法论：
     - 节奏不在展开，而在爆破；前 3 秒必须见冲突动作与主角存在感，忌空镜道具长开场与配角抢第一句。
     - 主角尽早开口（吐槽/冲突宣言），台词像子弹而非棉花；单集先兑现本集承诺的核心爽点，断集尾钩牵引下集。
  2. 剧本医生（opening_preview 开篇 5 核心任务 / pacing_eval 五类节点与四大问题 / dialogue 台词 5 类问题）：
     - 所有判断以原文明确事件/台词为证据，不把「节奏升级」「爽点密集」等作者自评当证据。
     - 强情绪、反派挑衅、打脸狠话不误判；机器只出「确定性结构问题 + 原文证据卡 + 人工复核建议」。

输入三种格式（自动识别）：
  A. 分镜 beats JSON 数组：[{no, kind: "say"|"act", who: "沈闲・内心 OS", text, dur, start, end}, ...]
  B. H3 提示词 JSON 数组：[{code, dur, prompt: "<六键全文>"}, ...]（自动从六键提取各说话人台词与窗口）
  C. 剧本文本 .txt / .md：每行 `角色：台词`、`角色（注）：台词`、或普通动作描写行；按 4.8 字/秒+动作估算时间轴。

用法：
  python scripts/script_hook_doctor.py ep01.json --protagonist 沈闲 --payoff-keywords 剑落,护短,冰蓝剑光
  python scripts/script_hook_doctor.py --selftest

退出码：0 = PASS / 1 = WARN / 2 = FAIL
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

sys.path.insert(0, str(Path(__file__).resolve().parent))

# 动作与冲突关键词（用于从画面描述抽取事件证据，严禁把自评形容词当证据）
CONFLICT_KW = ["威胁", "杀", "剑", "退婚", "逼", "按手印", "签", "强逼", "羞辱", "欺负", "挑衅", "动手", "抢", "夺", "害", "追杀", "威胁", "滚", "废物", "发配", "停发", "革去", "违约", "作废", "压肩", "指"]
PAYOFF_KW = ["剑落", "护短", "护在", "冰蓝", "出剑", "打脸", "反转", "突破", "揭穿", "碾压", "一剑", "挡下", "震退", "剑气", "刮目相看", "契约作废", "退兵", "认怂", "道歉"]
CRISIS_KW = ["死", "杀", "危", "剑光", "出鞘", "剑指", "架在", "抵在", "刺向", "斩下", "逼", "威胁", "劫", "审", "发配", "废除", "抓", "拿下", "滚", "期限", "三日"]
TWIST_KW = ["没想到", "原来", "竟然", "突然", "反转", "身份", "出关", "破境", "改变主意", "反悔", "临时", "取消", "本座", "因为"]
HOOK_KW = ["三日", "三天", "期限", "限你", "必来", "等我", "目标", "决定", "准备", "若再", "否则", "矿场", "复核", "考场", "入职", "选拔", "大比", "明日", "今晚", "子时", "真相", "是谁"]
EMOTION_HYPE_RE = re.compile(r"[!！？?]{1,2}|[，,].{0,6}[！!]")
ACTION_BEAT_VERBS = ["走", "跑", "跳", "冲", "推", "拉", "抬", "拿", "抓", "挥", "砍", "刺", "挡", "摔", "跌", "跪", "站", "起", "坐", "掏", "翻", "撕", "按", "指", "踢", "砸", "转"]


def zh_count(s: str) -> int:
    return len(re.findall(r"[\u4e00-\u9fffA-Za-z0-9]", s))


def clean_d(raw: str) -> str:
    return re.sub(r"^\s*\[[^\]]*\]\s*", "", raw.strip()).strip()


def norm_speaker(raw: str) -> str:
    s = raw.strip()
    s = re.sub(r"·.*$|・.*$|（.*?）|\(.*?\)", "", s)
    s = s.replace("台词", "").replace("内心", "").replace("旁白", "").replace("独白", "").strip(" ：:.-")
    return s or "未具名"


def is_os_label(s: str, text_block: str = "") -> bool:
    return bool(re.search(r"内心\s*OS|内心独白|os\b|off-screen", s, re.I) or re.search(r"off-screen|内心独白|内心OS", text_block))


def parse_beats_json(arr: list) -> list[dict]:
    """统一解析为 beats：start/end/dur/voices[{who,mode,text}]/action/is_closeup/label"""
    beats = []
    cursor = 0.0
    for idx, it in enumerate(arr):
        if isinstance(it, str):
            dur = max(5.0, min(10.0, round(zh_count(it) / 4.8 + 1.5)))
            b = {"label": f"#{idx+1}", "dur": dur, "voices": [{"who": "未具名", "mode": "say", "text": it}], "action": "", "is_closeup": False, "start": cursor, "end": cursor + dur}
            beats.append(b)
            cursor += dur
            continue

        # 读取时长
        dur = it.get("dur") or it.get("duration")
        start = it.get("start")
        end = it.get("end")
        if dur is None:
            if start is not None and end is not None:
                dur = float(end) - float(start)
            else:
                dur = 8.0
        dur = float(dur)

        if start is None:
            start = cursor
        start = float(start)
        end = float(end) if end is not None else start + dur
        cursor = end
        label = str(it.get("code") or it.get("no") or it.get("key") or f"#{idx+1}")

        voices = []
        action = ""
        is_closeup = False

        # 格式 A：直接带 who/text 的分镜 beats
        if "text" in it and ("who" in it or "kind" in it) and "prompt" not in it:
            who_raw = str(it.get("who", ""))
            kind = str(it.get("kind", ""))
            txt = str(it.get("text", "")).strip()
            act_txt = str(it.get("action", "") or it.get("visual", "") or it.get("desc", ""))
            if txt:
                mode = "os" if ("os" in kind.lower() or is_os_label(who_raw)) else "say"
                voices.append({"who": norm_speaker(who_raw), "mode": mode, "text": txt})
            action = act_txt if act_txt else ("" if txt else f"{who_raw}")
            is_closeup = "特写" in act_txt
            # 估算本段发声起点：act 段 0；say 段若给出 speechSec 则默认在 0.8s 左右开始
            if voices:
                for v in voices:
                    v["local_start"] = 0.8 if start == 0 else 0.8
                    v["local_end"] = min(dur, 0.8 + zh_count(v["text"]) / 4.8)
                    v["abs_start"] = start + v["local_start"]
        else:
            # 格式 B：六键 prompt 解析
            prompt = str(it.get("prompt", "") or it.get("text", ""))
            try:
                from toonflow_sixkey_lint import parse_sections
                _, secs = parse_sections(prompt)
                det = secs.get("detailed_description", prompt)
            except Exception:
                det = prompt
            action = re.sub(r"<d>.*?</d>", " ", det, flags=re.S)
            action = re.sub(r"\s+", " ", action)
            is_closeup = bool(re.search(r"特写", det)) and not re.search(r"中景|全景|中近景|双人", det)

            # 按说话引导片段切分 <d>，找到每个引导对应的说话人和窗口
            d_list = list(re.finditer(r"<d>(.*?)</d>", det, re.S))
            prev_end = 0
            for dm in d_list:
                head = det[max(prev_end, dm.start() - 300): dm.start()]
                # 检查中间是否跨越了上一个 </d>：只取最近一段引导（以最后一个 </d> 之后或换行分句为准）
                seg_after_last_d = head.split("</d>")[-1]
                # 若这段以衔接语开头（如「原声连贯换气接下一句」），说话人继承上一个
                who = None
                # 优先中文名括号
                for m in re.finditer(r"（([^）]+)）", seg_after_last_d):
                    if re.search(r"[\u4e00-\u9fff]", m.group(1)) and "off-screen" not in m.group(1).lower():
                        who = m.group(1).strip()
                if not who:
                    m2 = re.search(r"<Subject\s*(\d+)>", seg_after_last_d)
                    if m2:
                        sub_id = m2.group(1)
                        subj_def = secs.get("subject_definitions", "") if isinstance(secs, dict) else ""
                        m3 = re.search(rf"<Subject\s*{sub_id}>\s*是\s*([^，,\n]+)", subj_def)
                        who = m3.group(1).strip() if m3 else f"Subject{sub_id}"
                if not who:
                    # 继承上一个说话人，除非公文/系统传音
                    if voices and "公文" not in seg_after_last_d and "传音" not in seg_after_last_d and "系统" not in seg_after_last_d:
                        who = voices[-1]["who"]
                    elif "公文" in seg_after_last_d or "传音" in seg_after_last_d:
                        who = "公文传音"
                    else:
                        who = "旁白/画外音"

                mode = "os" if is_os_label("", seg_after_last_d) or not re.search(r"开口说道|说道|张嘴|张口", seg_after_last_d) and re.search(r"画外|传音|off-screen", seg_after_last_d) else "say"
                wtext = clean_d(dm.group(1))
                # 窗口解析：优先引导里的 发声时间窗 A–B秒
                wm = re.search(r"发声时间窗\s*([0-9.]+)\s*[–—\-~～]\s*([0-9.]+)", seg_after_last_d)
                if wm:
                    t0, t1 = float(wm.group(1)), float(wm.group(2))
                else:
                    t0 = 0.8 if not voices else voices[-1]["local_end"] + 0.3
                    t1 = min(dur, t0 + zh_count(wtext) / 4.8)
                voices.append({"who": who, "mode": mode, "text": wtext, "local_start": t0, "local_end": t1, "abs_start": start + t0})
                prev_end = dm.end()

        beats.append({
            "label": label, "start": start, "end": end, "dur": end - start,
            "voices": voices, "action": action, "is_closeup": is_closeup,
            "has_action": any(v in action for v in ACTION_BEAT_VERBS) and not re.search(r"画面静止不动|一动不动", action),
        })
    return beats


def parse_script_text(raw: str) -> list[dict]:
    """把文学剧本拆成伪 beats（每场/每行连续说话归并到镜头估算块），便于做剧本级首句与留存统计。"""
    lines = [l.strip() for l in raw.splitlines() if l.strip() and not l.startswith("#")]
    raw_beats = []
    cursor = 0.0
    for ln in lines:
        if re.match(r"^(第.{1,4}[集章节]|【?场\s*[0-9一二三四五六七八九十]+|场景\s*[0-9一二三四五六七八九十]+|INT\.|EXT\.)", ln, re.I):
            continue
        m = re.match(r"^([^\s：:（(]{1,8})[（(]?([^）)]*)[）)]?\s*[：:]\s*(.+)$", ln)
        if m and m.group(1) not in ("镜头", "画面", "景别", "备注", "时间", "地点"):
            who = norm_speaker(m.group(1))
            note = m.group(2)
            txt = m.group(3).strip().strip("“”\"")
            mode = "os" if re.search(r"OS|内心|独白|旁白", note, re.I) else "say"
            dur = max(5.0, min(10.0, round(zh_count(txt) / 4.8 + 1.2)))
            raw_beats.append({"label": ln[:12], "start": cursor, "end": cursor + dur, "dur": dur,
                              "voices": [{"who": who, "mode": mode, "text": txt, "local_start": 0.3, "local_end": dur - 0.3, "abs_start": cursor + 0.3}],
                              "action": note, "is_closeup": False, "has_action": bool(note)})
            cursor += dur
        else:
            dur = 4.0 if not re.search(r"剑|打|冲|跑|掀|砸|飞", ln) else 6.0
            raw_beats.append({"label": ln[:12], "start": cursor, "end": cursor + dur, "dur": dur,
                              "voices": [], "action": ln, "is_closeup": "特写" in ln,
                              "has_action": any(v in ln for v in ACTION_BEAT_VERBS)})
            cursor += dur
    return raw_beats


# ---------------------------------------------------------------- 检查主体

class DoctorReport:
    def __init__(self):
        self.issues = []
        self.sections = {}
        self.stats = {}

    def add(self, level, code, msg, evidence="", suggestion=""):
        # level: ERROR(FAIL级结构毒点) / WARN / INFO
        self.issues.append({"level": level, "code": code, "msg": msg, "evidence": evidence, "suggestion": suggestion})

    @property
    def verdict(self) -> str:
        if any(i["level"] == "ERROR" for i in self.issues):
            return "FAIL"
        if any(i["level"] == "WARN" for i in self.issues):
            return "WARN"
        return "PASS"


def extract_text_evidence(full_text: str, keywords: list[str], limit: int = 3) -> list[str]:
    """按句号/换行/台词标签切原句，返回包含关键词的真实原句（不拿作者自评形容词充当事件）。"""
    # 从六键或剧本文本中提取候选句：<d> 内优先，其次非标签散文句
    cands = []
    for m in re.finditer(r"<d>(.*?)</d>", full_text, re.S):
        cands.append(clean_d(m.group(1)))
    stripped = re.sub(r"<d>.*?</d>", "\n", full_text, flags=re.S)
    for line in stripped.splitlines():
        for s in re.split(r"[。！？；\n]", line):
            s = s.strip()
            if 6 <= len(s) <= 90:
                cands.append(s)
    # 去重保序
    seen = set()
    out = []
    for kw in keywords:
        for c in cands:
            if c in seen:
                continue
            if kw in c:
                seen.add(c)
                out.append(c)
                if len(out) >= limit:
                    return out
    return out


def bigram_sim(a: str, b: str) -> float:
    def bg(s):
        s = re.sub(r"[\s\W_]+", "", s)
        return {s[i:i+2] for i in range(len(s) - 1)} if len(s) >= 2 else {s} if s else set()
    A, B = bg(a), bg(b)
    return len(A & B) / len(A | B) if (A or B) else 0.0


def audit(beats: list[dict], full_text: str, protagonist: str | None = None,
          payoff_keywords: list[str] | None = None,
          min_ep_dur: float = 60, max_ep_dur: float = 150,
          protagonist_all_names: list[str] | None = None,
          from_script_text: bool = False) -> DoctorReport:
    rep = DoctorReport()
    if not beats:
        rep.add("ERROR", "EMPTY_INPUT", "未解析到任何剧本行或分镜段")
        return rep

    # 推断主角（若未传，取台词+OS总字数最多的角色）
    who_chars = Counter()
    for b in beats:
        for v in b["voices"]:
            who_chars[v["who"]] += zh_count(v["text"])
    if not protagonist:
        protagonist = who_chars.most_common(1)[0][0] if who_chars else "主角"
        rep.stats["protagonist_inferred"] = protagonist
    names_set = {protagonist}
    if protagonist_all_names:
        names_set.update(protagonist_all_names)

    total_dur = beats[-1]["end"]
    rep.stats["total_duration"] = round(total_dur, 2)
    rep.stats["segment_count"] = len(beats)
    rep.stats["protagonist"] = protagonist
    rep.stats["speakers"] = dict(who_chars)

    # ---------- 1. 开场留存：第一句话说谁、主角第几秒开口、开场空镜 ----------
    first_voice = None
    first_voice_beat = None
    for b in beats:
        if b["voices"]:
            # 段内按 abs_start 排序取第一句
            v = sorted(b["voices"], key=lambda x: x["abs_start"])[0]
            first_voice = v
            first_voice_beat = b
            break

    if not first_voice:
        rep.add("ERROR", "NO_VOICE_AT_ALL", "全集没有任何人声（台词/OS/传音）")
    else:
        fv_start = round(first_voice["abs_start"], 2)
        fv_who = first_voice["who"]
        rep.stats["first_voice"] = {"who": fv_who, "start_sec": fv_start, "text": first_voice["text"][:40]}
        if first_voice_beat is beats[0] and beats[0]["dur"] >= 5 and not beats[0]["voices"]:
            pass  # 不可达，防御
        # 首句是道具/空镜且首段无台词
        if not beats[0]["voices"]:
            b0 = beats[0]
            if b0["dur"] >= 3:
                is_cu = b0["is_closeup"]
                lvl = "WARN" if is_cu else "ERROR"
                rep.add(lvl, "OPENING_EMPTY_SHOT",
                        f"开场第 1 段（0–{b0['dur']:.0f}s）无任何台词人声，是{'特写' if is_cu else '空镜/纯动作镜头'}（{b0['action'][:45]}）",
                        evidence=f"0–{b0['dur']:.1f}s 无口播；第一句人声直到 {fv_start:.1f}s 才出现（{fv_who}）",
                        suggestion="红果黄金开场忌讳一张空纸/空景占 5–6 秒：把主角吐槽 OS 压在第 0–0.5 秒进，空镜缩到 1s 左右特写或直接让主角边动边说开场")
        # 首句说话人归属
        if fv_who not in names_set:
            if fv_start >= 10:
                rep.add("ERROR", "NPC_STEALS_OPENING",
                        f"开场第一句人声是配角「{fv_who}」（{fv_start:.1f}s），主角「{protagonist}」迟迟不出声",
                        evidence=f"{fv_start:.1f}s：{fv_who}说「{first_voice['text'][:32]}」",
                        suggestion="让主角第一句 OS/吐槽抢在配角前开口，或先由主角一句 0.5s 内起念的短吐槽定场再让反派接冲突")
            elif fv_start >= 3:
                rep.add("WARN", "NPC_SPEAKS_FIRST",
                        f"第一句人声由配角「{fv_who}」先说（{fv_start:.1f}s 内主角未开口）",
                        evidence=f"首句：{fv_who}「{first_voice['text'][:30]}」",
                        suggestion="若反派起冲突，主角最好紧跟 ≤1s 吐槽接梗，不要让主角长时间只挨打不说话")

    # 主角首次发声时间（在 30 秒范围内找，超过全集时长也精确算）
    prot_first = None
    for b in beats:
        for v in b["voices"]:
            if v["who"] in names_set or v["who"] == protagonist:
                prot_first = v
                break
        if prot_first:
            break
    if prot_first:
        pf_t = round(prot_first["abs_start"], 2)
        rep.stats["protagonist_first_voice_sec"] = pf_t
        if pf_t > 15:
            rep.add("ERROR", "PROTAGONIST_VOICE_TOO_LATE",
                    f"主角「{protagonist}」直到第 {pf_t}s 才第一次发声",
                    evidence=f"主角第一句（{prot_first['mode']}）：{prot_first['text'][:40]}",
                    suggestion="红果漫剧主角应在开场 0–3 秒出声建立存在与脑回路；用主角连珠炮 OS 交代穿越身份、处境、金手指/苟道逻辑")
        elif pf_t > 3:
            rep.add("WARN", "PROTAGONIST_VOICE_AFTER_3S", f"主角首次发声在第 {pf_t}s（>3s 黄金钩子线）",
                    suggestion="把主角 OS 起点压到 0.3–1s，前 3 秒让观众听见主角的嘴和态度")
    else:
        rep.add("ERROR", "PROTAGONIST_NO_VOICE", f"全篇未检测到主角「{protagonist}」的任何台词或 OS")

    # 前 30s 主角人声字数占比
    w30_prot = 0
    w30_total = 0
    for b in beats:
        for v in b["voices"]:
            # 近似按句全落在 30s 内的重叠比例计入
            if v["abs_start"] < 30:
                overlap_frac = 1.0
                est_end = v.get("local_end", 6.0) - v.get("local_start", 0.0)
                seg_dur = v["abs_start"] + max(est_end, 0.5) - b["start"] + b["start"]  # abs end approx
                abs_end = b["start"] + v.get("local_end", v.get("local_start", 0) + zh_count(v["text"]) / 4.8)
                if abs_end > 30:
                    overlap_frac = max(0.0, min(1.0, (30 - v["abs_start"]) / max(abs_end - v["abs_start"], 0.1)))
                c = zh_count(v["text"]) * overlap_frac
                w30_total += c
                if v["who"] in names_set:
                    w30_prot += c
    share30 = round(w30_prot / w30_total, 3) if w30_total else 0.0
    rep.stats["opening_30s_protagonist_voice_share"] = share30
    if w30_total < 45:
        rep.add("WARN", "OPENING_30S_TOO_QUIET", f"前 30 秒人声总字数仅约 {w30_total:.0f} 字，信息量偏低",
                suggestion="红果「台词像子弹而非棉花」：前 30 秒应有密集对话或吐槽（OS 连珠炮交代现状 + 反派冲突压上）")
    if share30 < 0.35 and w30_total > 20:
        rep.add("WARN", "PROTAGONIST_VOICE_SHARE_LOW",
                f"前 30 秒主角人声字数占比仅 {share30*100:.0f}%（<35%），镜头被配角对话牵着走",
                suggestion="提高主角 OS 吐槽/接梗密度；男主内心吐槽不停正是人设记忆点")

    # ---------- 2. 零动作空镜与拖沓：无台词长段、连续无人声、Static Shot 单调 ----------
    silent_segs = [b for b in beats if not b["voices"]]
    silent_secs = sum(b["dur"] for b in silent_segs)
    silent_ratio = silent_secs / total_dur if total_dur else 0
    rep.stats["no_voice_seconds"] = round(silent_secs, 1)
    rep.stats["no_voice_ratio"] = round(silent_ratio, 3)

    FX_SPECTACLE_KW = ["剑落", "剑光", "剑气", "气浪", "掀飞", "炸裂", "灵压", "冲击波", "爆开", "雷光", "冰蓝", "一剑", "横扫"]
    def _is_spectacle(b):
        return any(k in b["action"] for k in FX_SPECTACLE_KW)
    long_dead_all = [b for b in silent_segs if b["dur"] > 6 and not b["is_closeup"]]
    long_dead = [b for b in long_dead_all if not _is_spectacle(b)]
    spectacle_silent = [b for b in long_dead_all if _is_spectacle(b)]
    if long_dead:
        rep.add("WARN", "LONG_SILENT_SEGMENTS", f"{len(long_dead)} 段超过 6s 的非特写镜头无任何台词/OS",
                evidence="、".join(f"{b['label']}({b['dur']:.0f}s)" for b in long_dead[:6]),
                suggestion="非必要禁止长时间空镜 0 动作；纯打斗/高能特效大镜可保留但前应有钩子台词铺垫，其余配主角吐槽 OS")
    if spectacle_silent:
        rep.add("INFO", "SPECTACLE_NO_VOICE_OK", f"{len(spectacle_silent)} 段长无人声段属于高能特效/爽点大场面动作镜（{'、'.join(b['label'] for b in spectacle_silent[:4])}），不按空镜扣罚")

    total_voice_chars = sum(who_chars.values())
    voice_cpm = total_voice_chars / total_dur * 60 if total_dur else 0
    spectacle_secs = sum(b["dur"] for b in spectacle_silent)
    rep.stats["total_voice_chars"] = total_voice_chars
    rep.stats["voice_chars_per_minute"] = round(voice_cpm, 1)
    if total_dur >= 45 and voice_cpm < 160 and spectacle_secs / total_dur < 0.25:
        rep.add(
            "WARN",
            "EPISODE_DIALOGUE_DENSITY_LOW",
            f"整段约 {total_dur:.0f}s 只有 {total_voice_chars} 字人声（{voice_cpm:.0f} 字/分钟），剪辑后可能撑不满一集",
            evidence="S14–S21 实测教训：6–8s 单镜仅 12–22 字、句后留反应/呼吸，H3 原速偏慢且气口长，成片有效时长会进一步缩短。",
            suggestion="除明确动作爆点/关键特写外，把每镜补到约 22–38 字（按 5–8s 递增），用主句+补刀/反转/短接话提高信息密度；台词 0.5s 内进入，删掉句后长等待，反应镜压到 1–1.5s 并带器物或动作反馈。",
        )

    # 连续无台词段 ≥2（20s 以上连续没人声算留存洼地，纯动作连贯打斗另算但 WARN 提醒）
    run = []
    runs_bad = []
    for b in beats:
        if not b["voices"]:
            run.append(b)
        else:
            if len(run) >= 2 and sum(x["dur"] for x in run) >= 14:
                runs_bad.append(run)
            run = []
    if len(run) >= 2 and sum(x["dur"] for x in run) >= 14:
        runs_bad.append(run)
    if runs_bad:
        rep.add("WARN", "CONSECUTIVE_NO_VOICE_RUN",
                f"出现 {len(runs_bad)} 段连续 ≥2 镜且 ≥14s 无台词区段",
                evidence="；".join(f"{r[0]['start']:.0f}–{r[-1]['end']:.0f}s({len(r)}镜)" for r in runs_bad[:3]),
                suggestion="检查是否在该段塞入旁白/内心吐槽；红果漫剧不允许观众连续十几秒没人跟他说话")

    # ---------- 3. 时长档位与总时长（纯剧本文本模式时长为估算值，不查节点整数档位） ----------
    bad_tiers = [] if from_script_text else [b for b in beats if b["dur"] < 5 or b["dur"] > 10 or abs(b["dur"] - round(b["dur"])) > 0.01]
    if bad_tiers:
        rep.add("WARN", "DURATION_OFF_INTEGER_TIER",
                f"{len(bad_tiers)} 段时长不在本地 H3 节点整数秒 5–10s 档位内",
                evidence="、".join(f"{b['label']}={b['dur']:.2f}s" for b in bad_tiers[:8]),
                suggestion="ToonFlow 本地 tela H3 节点 duration 仅支持整数 5–10 秒，改时长后同步核对发声时间窗")
    if total_dur < min_ep_dur:
        rep.add("INFO", "EPISODE_SHORTER_THAN_TARGET", f"总时长 {total_dur:.0f}s 低于参考区间 {min_ep_dur}–{max_ep_dur}s（剧情交代优先，短而爆也可接受）")
    elif total_dur > max_ep_dur:
        rep.add("WARN", "EPISODE_LONGER_THAN_TARGET", f"总时长 {total_dur:.0f}s 超出参考上限 {max_ep_dur}s",
                suggestion="单集时长按剧情走向上下浮动即可，但要检查超出的部分是有效冲突升级还是重复拉扯")

    # ---------- 4. 核心爽点本集兑现与断集钩子 ----------
    all_dialogue_and_action = full_text
    pk = payoff_keywords if payoff_keywords else PAYOFF_KW
    # 找核心爽点关键词首次出现的时间码：按 beats 中的 action/voices 位置找
    payoff_hit_times = []
    pk_used = []
    for k in pk:
        pk_used.append(k)
        for b in beats:
            blob = b["action"] + " " + " ".join(v["text"] for v in b["voices"])
            if k in blob:
                payoff_hit_times.append((b["start"], k, b["label"]))
                break
    first_payoff_t = min([t[0] for t in payoff_hit_times], default=None)
    rep.stats["payoff_keywords"] = pk_used
    rep.stats["first_payoff_time_sec"] = first_payoff_t

    if first_payoff_t is None:
        rep.add("WARN", "NO_CORE_PAYOFF_FOUND",
                f"全片未检索到核心爽点关键词（{', '.join(pk[:8])}），确认本集是否只铺垫不兑现",
                suggestion="第一集定生死：本集承诺的核心卖点（如护短剑落/第一次反击）应在本集内兑现，不能把唯一爆点整集挪去下集")
    else:
        ratio = first_payoff_t / total_dur if total_dur else 0
        rep.stats["first_payoff_ratio"] = round(ratio, 3)
        if ratio > 0.80 and total_dur > 80:
            rep.add("WARN", "PAYOFF_VERY_LATE",
                    f"核心爽点直到第 {first_payoff_t:.0f}s（全片 {ratio*100:.0f}% 处）才首次兑现，前 80% 全在受压铺垫",
                    suggestion="前段高压之后若太晚才给释放，观众撑不到爽点就划走了；压缩前段重复施压，把爽点前置或在中段先给小反击")

    # 尾集钩子（最后 2 段的关键词证据 + 泛泛预告排除）
    tail = beats[-2:] if len(beats) >= 2 else beats
    tail_blob = " ".join(b["action"] + " " + " ".join(v["text"] for v in b["voices"]) for b in tail)
    tail_hits = [w for w in HOOK_KW if w in tail_blob]
    tail_crisis = [w for w in CRISIS_KW if w in tail_blob]
    rep.stats["tail_hook_keywords"] = tail_hits
    if not tail_hits and not tail_crisis:
        rep.add("WARN", "WEAK_END_HOOK",
                "结尾 2 段未检索到明确的期限、威胁、新目标、抉择或危机逼近词（可能为平淡收尾/总结陈词）",
                evidence="结尾：…" + tail_blob[-60:],
                suggestion="红果 6 类强尾钩：危机型/威胁型（三日后来取命/执法堂复核）、目标型（我要三天冲上五层）、悬念/反转型（金印突然说话）、情感型——结尾必须留给观众一个下集非看不可的具体问题")
    elif len(tail_hits) + len(tail_crisis) <= 2 and "更大危机" in tail_blob:
        rep.add("WARN", "VAGUE_END_HOOK", "尾钩含泛泛预告（「更大危机即将到来」类无具体威胁对象）",
                suggestion="写出具体的威胁对象、代价与时间点（谁、什么时候、要干什么、主角会损失什么）")

    # ---------- 5. 剧本医生：开篇 5 核心任务证据卡 ----------
    raw_body_text = full_text
    # 黄金开场五要素关键词证据
    identity_ev = extract_text_evidence(raw_body_text, ["我叫", "我是", "穿越", "蓝星", "外门", "弟子", "杂役", "炼气", "身份", "苟了", "年"] + [protagonist], 3)
    personality_ev = extract_text_evidence(raw_body_text, ["苟", "躺平", "怂", "怕死", "吐槽", "规矩", "条例", "冷静", "算", "绝不吃亏", "马扎", "转草茎", "玩世不恭"], 3)
    situation_ev = extract_text_evidence(raw_body_text, CONFLICT_KW, 3)
    charm_ok = bool(identity_ev and personality_ev and situation_ev)
    # 有效期待点（短期目标 + 长期方向）
    expect_ev = extract_text_evidence(raw_body_text, ["我要", "我想", "打算", "目标", "打算", "躺平", "安稳", "苟住", "活下去", "翻身", "报仇", "保护", "必须", "不能去", "想办法", "逃"], 3)
    # 世界观规则
    world_ev = extract_text_evidence(raw_body_text, ["宗门", "长老会", "门规", "灵田", "契约", "修炼", "炼气", "境界", "灵眼", "月令", "执法堂", "符", "灵力", "仙", "修士"], 3)
    # 核心卖点节点：冲突/卡点/转折/爽点分类证据
    node_groups = {
        "conflict_冲突": extract_text_evidence(raw_body_text, CONFLICT_KW, 4),
        "cliff_point_卡点危机": extract_text_evidence(raw_body_text, CRISIS_KW, 4),
        "twist_转折": extract_text_evidence(raw_body_text, TWIST_KW, 3),
        "payoff_爽点": extract_text_evidence(raw_body_text, pk_used, 3),
    }
    # 剔除「动作套话假阳性」：如「剑」出现在「停雪剑/佩剑」道具名里，未必是冲突，保留证据但标记 strength 由人复核
    hook_ev_tail = tail_blob[-120:] if tail_blob else ""

    rep.sections["opening_five_tasks"] = {
        "score_rule": "5任务达标≥4且尾钩 high 记 3；≥3 且尾钩 medium 记 2；≤2 或尾钩 weak 记 0–1（最终由人按原文证据定档，工具不伪造语义评分）",
        "task1_protagonist_charm": {
            "identity_evidence": identity_ev, "personality_evidence": personality_ev, "situation_evidence": situation_ev,
            "suggest_achieved": charm_ok,
            "note": "身份/性格/处境三项必须都有明确原文事件支撑；只有角色名或作者自评不算。主角是否只有被动挨打没有主动选择也要看 evidence。",
        },
        "task2_effective_expectation": {
            "evidence": expect_ev, "suggest_achieved": bool(expect_ev),
            "note": "男频常见：干掉/碾压对手、征服异性、让同伴变好；女频：被爱/解脱、打脸敌人、保护同伴。看是否有明确短期目标而非靠偶发事件推着走。",
        },
        "task3_worldview": {
            "evidence": world_ev, "suggest_achieved": bool(world_ev),
            "note": "世界观规则需清晰（穿越/修仙/系统/宗门制度），避免未解释的跨阶设定硬砸。",
        },
        "task4_core_selling_point": {
            "nodes": node_groups,
            "node_types_found": [k for k, v in node_groups.items() if v],
            "suggest_achieved": len([k for k, v in node_groups.items() if v]) >= 3 and bool(node_groups["payoff_爽点"]),
            "note": "卡点/冲突/转折至少 3 类有效且至少 1 个爽点或反转触发；小口角小互怼不算大爽点，必须有实质结果（如剑落护短、契约作废、对方吃瘪退走）。",
        },
        "task5_end_hook": {
            "tail_excerpt": hook_ev_tail, "keywords": tail_hits + tail_crisis,
            "suggest_level": "high" if (tail_hits and tail_crisis) else ("medium" if (tail_hits or tail_crisis) else "low"),
            "note": "high=冲击主角生命/事业/核心目标迫使下集立即处理；low=气氛悬念或泛泛预告。",
        },
    }

    # ---------- 6. 剧本医生：节奏四大问题机检预筛 ----------
    pacing_issues = []
    # 拖沓（已由 silent runs 与重复台词佐证）
    if runs_bad or long_dead:
        pacing_issues.append({"type": "pacing_dragging", "severity": "moderate",
                              "evidence": f"{len(long_dead)} 段 >6s 无人声非特写段，{len(runs_bad)} 段连续无人声 ≥14s",
                              "suggestion": "删减纯环境过渡与重复等待镜头；同一信息不要换个镜头再解释一遍"})
    # 同质化：beats 动作描述相似度（相邻动作高度相似且无台词推进）或台词 bigram 重复
    rep_beats_pairs = []
    all_lines = [(b["label"], v["who"], v["text"]) for b in beats for v in b["voices"]]
    for i in range(len(all_lines)):
        for j in range(i + 1, min(len(all_lines), i + 8)):
            if bigram_sim(all_lines[i][2], all_lines[j][2]) >= 0.62:
                rep_beats_pairs.append((all_lines[i], all_lines[j]))
    if len(rep_beats_pairs) >= 2:
        pacing_issues.append({"type": "repetitive_info_in_dialogue", "severity": "moderate",
                              "evidence": f"{len(rep_beats_pairs)} 对近距离台词相似度 >0.62（换句话重复同一意思）",
                              "suggestion": "同一场内不要反复解释同一立场，删并保留更狠更有梗的那句"})
    # 大爽点稀缺：payoff 仅 1 个或没有
    payoff_node_count = 0
    for b in beats:
        blob = b["action"] + " " + " ".join(v["text"] for v in b["voices"])
        if any(k in blob for k in pk_used):
            payoff_node_count += 1
    if payoff_node_count == 0 or len([g for g in node_groups["payoff_爽点"]]) == 0:
        pacing_issues.append({"type": "payoff_sparse", "severity": "severe",
                              "evidence": f"全片爽点证据段仅 {payoff_node_count} 段",
                              "suggestion": "按节奏规范：大爽点稀缺时节奏分上限 ≤2；纯保护/暧昧/态度软化若不改变局势信息或主线结果，只能算小爽点"})
    rep.sections["pacing_four_problems_precheck"] = {
        "note": "机器只做确定性预筛；正式 0–3 分按剧本医生协议：先打五类节点（conflict/cliff_point/payoff/twist/hook），查拖沓与同质化，再按封顶规则算分。repetitive_plot 触发则总分 ≤1，大爽点稀缺则 ≤2。",
        "payoff_evidence_segment_count": payoff_node_count,
        "issues": pacing_issues,
    }

    # ---------- 7. 剧本医生：台词 5 类问题定位（确定性机检项） ----------
    dialogue_issues = []
    speaker_history = []
    for b in beats:
        for v in b["voices"]:
            t = v["text"].strip()
            if not t:
                continue
            # 7.1 句子不通顺/半截：结尾逗号冒号破折号或虚词收尾
            if t[-1] in "，,：:；;、—–-" or re.search(r"(的|和|与|把|被|在|是|及)$", t):
                dialogue_issues.append({
                    "speaker": v["who"], "location": f"{b['label']}（{b['start']:.0f}s）", "evidence": t,
                    "problem_type": "句子不通顺 / 读不懂（疑似半截句）",
                    "reason": f"台词末尾为「{t[-1]}」，句子未说完就被切进 <d>",
                    "suggestion": "按语义改成完整短句并以 。/？/！ 结尾；删半句保整句，不靠截断凑时长",
                })
            # 7.2 单句无标点超 34 字一口气读不完
            for sub in re.split(r"[。！？!?]", t):
                clean_sub = re.sub(r"[，、,：:\s]", "", sub)
                if len(clean_sub) >= 34 and not re.search(r"[，,、]", sub):
                    dialogue_issues.append({
                        "speaker": v["who"], "location": f"{b['label']}", "evidence": sub[:50] + "…",
                        "problem_type": "节奏冗余 / 一口气无气口长句",
                        "reason": f"连续 {len(clean_sub)} 字无逗号停顿，TTS 会像念稿一口气读完",
                        "suggestion": "按 12–18 字加一个短停顿或拆成两口气；冲突处用句号短促断句",
                    })
            # 7.3 场景情绪不符：高压段（动作含杀/剑压/威胁）却 >45 字纯解释性长句且无冲突语气
            if len(t) >= 48 and not re.search(r"[！!？?]", t) and re.search(r"杀|剑|逼|威胁|压|罪|死", b["action"]) and "。" in t:
                # 仅当连续出现 ≥2 个解释连接词才提示，避免误伤
                exp_cnt = sum(w in t for w in ["因为", "所以", "也就是说", "其实", "本来", "如果", "按照", "规定", "条例"])
                if exp_cnt >= 2:
                    dialogue_issues.append({
                        "speaker": v["who"], "location": f"{b['label']}", "evidence": t[:60] + "…",
                        "problem_type": "场景情绪不符（高压戏中长篇解释）",
                        "reason": "画面处于剑拔弩张/生命威胁时，台词连续用因果解释推进，气势泄掉",
                        "suggestion": "把背景解释挪给动作前的 OS 吐槽，现场开口只留短促狠话或应对指令",
                    })
            # 7.4 节奏冗余：近距离重复表达
            for plabel, pwho, ptxt in speaker_history[-6:]:
                if pwho == v["who"] and len(t) >= 8 and len(ptxt) >= 8 and bigram_sim(ptxt, t) >= 0.6:
                    dialogue_issues.append({
                        "speaker": v["who"], "location": f"{b['label']}（{b['start']:.0f}s）", "evidence": f"前句「{ptxt}」↔ 本句「{t}」",
                        "problem_type": "节奏冗余",
                        "reason": f"同一角色近距离两句台词重合度高（相似度 {bigram_sim(ptxt, t):.2f}），重复表达同一信息",
                        "suggestion": "合并成一句更带刺/更有梗的台词，省出的时间给动作或对方反应",
                    })
                    break
            speaker_history.append((b["label"], v["who"], t))

    # 问答匹配复查（答非所问只做 review 提示，反派强势打断不算错）
    q_unanswered = 0
    flat_v = [(b["label"], v["who"], v["text"], b["start"]) for b in beats for v in b["voices"]]
    for i in range(len(flat_v) - 1):
        l1, w1, t1, _ = flat_v[i]
        l2, w2, t2, _ = flat_v[i + 1]
        if "？" in t1 and w1 != w2 and t2.strip():
            # 提取问句 2 字实词片段做重叠检查，并给打断/答非所问豁免词
            if not re.search(r"闭嘴|住口|滚|废话|答不答|你管|少管|呵|呵|可笑|不必|不需要|凭什么|敢|我偏|就不|懒得", t2):
                qw = set(re.findall(r"[\u4e00-\u9fff]{2}", re.sub(r"[？?]", " ", t1)))
                tw = set(re.findall(r"[\u4e00-\u9fff]{2}", t2))
                if qw and not (qw & tw):
                    q_unanswered += 1
    rep.sections["dialogue_issues_precheck"] = {
        "deterministic_issues": dialogue_issues,
        "review_only_qa_unmatched_count": q_unanswered,
        "review_note": "另有 {} 处「问句后接话无明显词面承接」需人工看一眼：反派强势打断/绕开话题属正常戏剧冲突，若出现像回答另一件事、说话对象错位（「他」指谁不清）才判为台词逻辑不成立。角色口吻不符请对照下方「角色台词样本卡」人工核查身份/阶层一致性。".format(q_unanswered),
    }

    # 角色口吻对比卡（方便一眼看角色声音是否前后一致）
    voice_cards = {}
    for b in beats:
        for v in b["voices"]:
            if v["who"] not in voice_cards:
                voice_cards[v["who"]] = []
            if len(voice_cards[v["who"]]) < 5:
                voice_cards[v["who"]].append(v["text"][:45])
    rep.sections["speaker_voice_cards"] = voice_cards

    # 汇总统计：总台词字数与平均语速密度
    total_sp_chars = sum(zh_count(v["text"]) for b in beats for v in b["voices"])
    total_voices = sum(len(b["voices"]) for b in beats)
    rep.stats["total_voice_sentences"] = total_voices
    rep.stats["total_voice_chars"] = total_sp_chars
    rep.stats["overall_chars_per_sec"] = round(total_sp_chars / total_dur, 2) if total_dur else 0

    # 把 dialogue 中的半截句和确定性严重问题升级为 ERROR（因为半截句 100% 出戏）
    half_cnt = sum(1 for d in dialogue_issues if "半截句" in d["problem_type"])
    if half_cnt:
        rep.add("ERROR", "DIALOGUE_HALF_SENTENCES", f"检出 {half_cnt} 句以逗号/冒号/虚词收尾的半截台词（剧本或 <d> 硬截断）",
                evidence="；".join(d["evidence"][:24] for d in dialogue_issues if "半截句" in d["problem_type"])[:160],
                suggestion="先删冗余修饰词把整句保下来，或拆成两句完整短句；绝对禁止把一句话从中间切两半分给不同镜头当结尾")
    # 长串问题写入 WARN
    if len(dialogue_issues) - half_cnt >= 4:
        rep.add("WARN", "DIALOGUE_QUALITY_CLUSTER", f"另有 {len(dialogue_issues) - half_cnt} 处台词冗长/重复/高压解释问题（详见 dialogue_issues_precheck）",
                suggestion="红果「台词像子弹而非棉花」：单句保一个信息爆点或情绪爆点，解释性废话挪到短 OS")

    return rep


def render_report(rep: DoctorReport) -> str:
    lines = []
    icon = {"PASS": "✅", "WARN": "⚠️", "FAIL": "❌"}[rep.verdict]
    lines.append(f"{icon} 剧本/分镜留存审核：{rep.verdict}")
    s = rep.stats
    lines.append(f"  主角：{s.get('protagonist')} | 段数：{s.get('segment_count')} | 总时长：{s.get('total_duration')}s")
    fv = s.get("first_voice", {})
    lines.append(f"  首句人声：{fv.get('start_sec', '-')}s {fv.get('who', '-')}「{fv.get('text', '')}…」")
    lines.append(f"  主角首次发声：{s.get('protagonist_first_voice_sec', '-')}s | 前30s主角人声占比：{round(s.get('opening_30s_protagonist_voice_share',0)*100)}% | 全片平均人声密度：{s.get('overall_chars_per_sec',0)} 字/秒")
    lines.append(f"  无人声时长：{s.get('no_voice_seconds',0)}s（{round(s.get('no_voice_ratio',0)*100)}%） | 核心爽点首现：{s.get('first_payoff_time_sec', '未命中')}s")

    order = {"ERROR": 0, "WARN": 1, "INFO": 2}
    issues = sorted(rep.issues, key=lambda x: order[x["level"]])
    if issues:
        lines.append("\n【问题与整改建议】")
        for i in issues:
            tag = {"ERROR": "✗ [FAIL]", "WARN": "!", "INFO": "·"}[i["level"]]
            lines.append(f"{tag} [{i['code']}] {i['msg']}")
            if i["evidence"]:
                lines.append(f"    证据：{i['evidence']}")
            if i["suggestion"]:
                lines.append(f"    建议：{i['suggestion']}")

    o5 = rep.sections.get("opening_five_tasks", {})
    if o5:
        lines.append("\n【剧本医生 · 开篇 5 核心任务证据卡】（结论须由原文证据确认，作者自评不计分）")
        t1 = o5["task1_protagonist_charm"]
        lines.append(f"  1) 主角魅力三要素（身份/性格/处境）：建议达标={t1['suggest_achieved']}")
        lines.append(f"     身份证据：{t1['identity_evidence'][:2]}")
        lines.append(f"     性格证据：{t1['personality_evidence'][:2]}")
        lines.append(f"     处境证据：{t1['situation_evidence'][:2]}")
        t2 = o5["task2_effective_expectation"]
        lines.append(f"  2) 有效期待点（短目标+长方向）：建议达标={t2['suggest_achieved']} 证据：{t2['evidence'][:2]}")
        t3 = o5["task3_worldview"]
        lines.append(f"  3) 世界观规则：建议达标={t3['suggest_achieved']} 证据：{t3['evidence'][:2]}")
        t4 = o5["task4_core_selling_point"]
        lines.append(f"  4) 核心卖点触点（命中 {len(t4['node_types_found'])} 类，需 ≥3 且含爽点）：建议达标={t4['suggest_achieved']}")
        for k, v in t4["nodes"].items():
            lines.append(f"     {k}: {v[:2]}")
        t5 = o5["task5_end_hook"]
        lines.append(f"  5) 集尾钩子（high/medium/low 参考 {t5['suggest_level']}）：{t5['tail_excerpt'][-70:]}")

    dq = rep.sections.get("dialogue_issues_precheck", {})
    d_list = dq.get("deterministic_issues", [])
    if d_list:
        lines.append(f"\n【剧本医生 · 台词问题定位明细】共 {len(d_list)} 条（另 {dq['review_only_qa_unmatched_count']} 处问答衔接仅作人工复查）")
        for n, d in enumerate(d_list[:20], 1):
            lines.append(f"  D{n:02d} [{d['problem_type']}] {d['speaker']} @ {d['location']}：{d['evidence']}")
            lines.append(f"      → {d['reason']} | 改法：{d['suggestion']}")

    lines.append("\n【角色口吻样本卡】（供核查「角色口吻不符」与跨场口吻统一）")
    for who, samples in rep.sections.get("speaker_voice_cards", {}).items():
        lines.append(f"  {who}（{len(samples)} 条样本）：" + " / ".join(samples[:3]))
    return "\n".join(lines)


def run_selftest() -> int:
    print("=== script_hook_doctor 自检 ===")
    # 坏剧本：空镜 6s → 反派说话 30s → 主角 42s 才开口且半截
    bad = [
        {"no": 1, "kind": "act", "who": "无口播动作段", "dur": 6, "text": ""},
        {"no": 2, "kind": "say", "who": "反派・台词", "dur": 10, "text": "你这废物，今天这字签也得签，不签也得签。"},
        {"no": 3, "kind": "say", "who": "反派・台词", "dur": 10, "text": "爷爷我在这宗门横着走，谁敢管我的闲事。"},
        {"no": 4, "kind": "act", "who": "无口播动作段", "dur": 8, "text": ""},
        {"no": 5, "kind": "say", "who": "主角・台词", "dur": 8, "text": "按网文第一定律，我这时候会被退婚或者，"},
        {"no": 6, "kind": "act", "who": "无口播动作段", "dur": 8, "text": ""},
    ]
    # 好剧本：主角 0.4s 吐槽开场 + 反派压迫 + 主角反击 + 核心护短剑落兑现 + 三日期限尾钩
    good = [
        {"no": 1, "kind": "say", "who": "阿闲・内心 OS", "dur": 8, "text": "我叫阿闲，穿越修仙界苟了八年炼气三层。今天灵田被人堵门，真是躺平都能中枪。"},
        {"no": 2, "kind": "say", "who": "反派・台词", "dur": 7, "text": "沈闲，给你脸不要脸。一个炼气三层也配占灵眼？"},
        {"no": 3, "kind": "say", "who": "阿闲・内心 OS", "dur": 8, "text": "修炼是不可能修炼的，苟命条例第七条，能拖就拖，出头的事让师姐先上。"},
        {"no": 4, "kind": "say", "who": "阿闲・台词", "dur": 7, "text": "师兄且慢，按门规这契约得验印才生效。"},
        {"no": 5, "kind": "say", "who": "反派・台词", "dur": 6, "text": "废什么话，给我按住，今天这手印他不按也得按！"},
        {"no": 6, "kind": "say", "who": "阿闲・内心 OS", "dur": 8, "text": "完了完了，要真按下去我这灵田就没了，今天非丢命不可。"},
        {"no": 7, "kind": "act", "who": "冰蓝剑落", "dur": 9, "text": "", "action": "冰蓝剑光撕裂天空，一剑钉在两人中间，护短剑落震飞反派，契约被剑气劈碎作废"},
        {"no": 8, "kind": "say", "who": "大师姐・台词", "dur": 8, "text": "我的人，你也敢动？灵田归扶光峰，滚回去告诉赤阳。"},
        {"no": 9, "kind": "say", "who": "阿闲・内心 OS", "dur": 8, "text": "爽是爽，可公文刚到了：三日后执法堂复核修为，不到炼气五层就发配矿场！"},
        {"no": 10, "kind": "say", "who": "阿闲・台词", "dur": 6, "text": "三天跳两层？行，今晚就卷，卷不死就往死里卷！"},
    ]
    # 把 good 第 7 段无台词 act 但动作丰富，duration 合规
    r_bad = audit(parse_beats_json(bad), "\n".join(x["text"] for x in bad), protagonist="阿闲", payoff_keywords=["剑落", "护短"])
    r_good = audit(parse_beats_json(good), "\n".join(x["text"] + " " + x.get("action", "") for x in good), protagonist="阿闲", payoff_keywords=["剑落", "护短"])
    # protagonist 阿闲 vs bad who norm_speaker("主角・台词") -> 主角；把 bad 主角名改为 阿闲 再测
    bad[4]["who"] = "阿闲・台词"
    r_bad = audit(parse_beats_json(bad), "\n".join(x["text"] for x in bad), protagonist="阿闲", payoff_keywords=["剑落", "护短"])

    ok1 = r_bad.verdict == "FAIL" and any(i["code"] in ("NPC_STEALS_OPENING", "NPC_SPEAKS_FIRST") for i in r_bad.issues) and any(i["code"] == "DIALOGUE_HALF_SENTENCES" for i in r_bad.issues)
    print(f"  {'✓' if ok1 else '✗'} bad_script -> {r_bad.verdict} codes={[i['code'] for i in r_bad.issues]}")
    ok2 = r_good.verdict in ("PASS", "WARN") and not any(i["level"] == "ERROR" for i in r_good.issues)
    print(f"  {'✓' if ok2 else '✗'} good_script -> {r_good.verdict} codes={[i['code'] for i in r_good.issues]}")
    return 0 if (ok1 and ok2) else 1


def main() -> int:
    ap = argparse.ArgumentParser(description="短剧/漫剧留存钩子 + 剧本医生审核器")
    ap.add_argument("file", nargs="?", help="beats JSON / 六键提示词 JSON / 剧本文本 (.txt/.md)")
    ap.add_argument("--protagonist", default=None, help="主角姓名（不传则按台词量最多角色推断）")
    ap.add_argument("--protagonist-alias", default=None, help="主角其他称呼（逗号分隔）")
    ap.add_argument("--payoff-keywords", default=None, help="本集核心爽点关键词（逗号分隔），如 剑落,护短,剑气")
    ap.add_argument("--min-ep-dur", type=float, default=60)
    ap.add_argument("--max-ep-dur", type=float, default=150)
    ap.add_argument("--json-out", help="保存 JSON 审核报告到指定路径")
    ap.add_argument("--json", action="store_true", help="输出 JSON")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()

    if args.selftest:
        return run_selftest()
    if not args.file:
        print("请提供剧本/分镜文件路径或 --selftest", file=sys.stderr)
        return 2

    p = Path(args.file)
    raw = p.read_text(encoding="utf-8")
    if p.suffix.lower() == ".json" or raw.lstrip().startswith("["):
        arr = json.loads(raw)
        beats = parse_beats_json(arr)
        full_text = "\n".join(
            (b["action"] or "") + " " + " ".join(v["text"] for v in b["voices"]) for b in beats
        )
    else:
        beats = parse_script_text(raw)
        full_text = raw

    pk = [x.strip() for x in args.payoff_keywords.split(",") if x.strip()] if args.payoff_keywords else None
    aliases = [x.strip() for x in args.protagonist_alias.split(",") if x.strip()] if args.protagonist_alias else None
    is_script_txt = not (p.suffix.lower() == ".json" or raw.lstrip().startswith("["))
    rep = audit(beats, full_text, protagonist=args.protagonist, payoff_keywords=pk,
                min_ep_dur=args.min_ep_dur, max_ep_dur=args.max_ep_dur, protagonist_all_names=aliases,
                from_script_text=is_script_txt)

    if args.json:
        print(json.dumps({"verdict": rep.verdict, "stats": rep.stats, "issues": rep.issues, "sections": rep.sections}, ensure_ascii=False, indent=2))
    else:
        print(render_report(rep))

    if args.json_out:
        Path(args.json_out).write_text(json.dumps(
            {"verdict": rep.verdict, "stats": rep.stats, "issues": rep.issues, "sections": rep.sections},
            ensure_ascii=False, indent=2), encoding="utf-8")

    return {"PASS": 0, "WARN": 1, "FAIL": 2}[rep.verdict]


if __name__ == "__main__":
    sys.exit(main())
