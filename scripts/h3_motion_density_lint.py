#!/usr/bin/env python3
"""Heuristic motion/action-density reviewer for MiniMax H3 prompts.

This is an advisory linter: it catches common overloaded shot patterns before a
paid/local generation. It does not understand video semantics and must not be
treated as a substitute for watching contact sheets.

Usage:
    python h3_motion_density_lint.py prompt.txt --duration 8
    python h3_motion_density_lint.py prompt.md --duration 8 --json
    python h3_motion_density_lint.py --selftest
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable

SHOT_RE = re.compile(r"(?=\[Shot\s+\d+\])", re.I)
D_TAG_RE = re.compile(r"<d>.*?</d>", re.I | re.S)
CHINESE_RE = re.compile(r"[\u4e00-\u9fff]")
DURATION_RE = re.compile(r"duration\s*[:=]\s*(\d+(?:\.\d+)?)", re.I)

CAMERA_PATTERNS = {
    "push in": r"\bpush(?:es|ing)? in\b",
    "pull out": r"\bpull(?:s|ing)? out\b",
    "zoom in": r"\bzoom(?:s|ing)? in\b",
    "zoom out": r"\bzoom(?:s|ing)? out\b",
    "truck": r"\btruck(?:s|ing)? (?:left|right)\b",
    "pan": r"\bpan(?:s|ning)? (?:left|right)\b",
    "tilt": r"\btilt(?:s|ing)? (?:up|down)\b",
    "pedestal": r"\bpedestal(?:s|ing)? (?:up|down)\b",
    "arc": r"\barc(?:s|ing)? shot\b|\barc(?:s|ing)? around\b",
    "tracking": r"\btracking shot\b|\bcamera tracks\b",
    "POV": r"\bPOV\b",
    "roll": r"\broll(?:s|ing)? (?:clockwise|counterclockwise)\b",
    "shake": r"\bshake(?:s|ing)? (?:slightly|strongly)\b|\bhandheld shake\b",
}

ACTION_VERBS = [
    "walks", "runs", "rushes", "steps", "turns", "stands", "sits", "kneels",
    "rises", "leans", "retreats", "enters", "exits", "jumps", "lands", "falls",
    "raises", "lifts", "lowers", "reaches", "grabs", "catches", "holds",
    "pulls", "pushes", "presses", "points", "opens", "closes", "throws",
    "swings", "draws", "slashes", "strikes", "punches", "kicks", "blocks",
    "dodges", "freezes", "spreads", "bursts", "slams", "drops", "bends",
    "rotates", "dives", "launches", "sheathes", "unsheathes", "steps forward",
]

SEQUENTIAL_MARKER_RE = re.compile(
    r"\b(?:and then|followed by|after that|before|once|then|next|immediately|meanwhile|as he|as she)\b",
    re.I,
)

VFX_SYSTEMS = {
    "fire/heat": r"\b(fire|flame|flames|ember|embers|burning|scorching heat)\b",
    "lightning": r"\b(lightning|electric arc|sparks?|thunder)\b",
    "ice/cold": r"\b(frost|ice|icy|freezing mist|cold vapor)\b",
    "explosion": r"\b(explosion|explodes|blast|detonates?|fireball)\b",
    "shockwave": r"\b(shockwave|shock wave|pressure wave)\b",
    "sword-energy": r"\b(sword qi|sword energy|blade glow|energy beam|spiritual energy)\b",
    "smoke/dust": r"\b(smoke|dust cloud|debris cloud)\b",
}

DIALOGUE_HEAVY_ACTION_EXEMPT = {"vfx_stack", "high_action_verb_count", "multiple_action_beats"}


@dataclass
class Finding:
    severity: str
    code: str
    shot: str
    message: str
    suggestion: str


def extract_review_text(raw: str) -> str:
    """Review the generation body when a Markdown/doc file contains known fields."""
    if "integrated_multimodal_description" in raw:
        raw = raw.split("integrated_multimodal_description", 1)[1]
        raw = re.split(r"\n(?:overall_soundscape|non_diegetic_music)\s*:", raw, maxsplit=1)[0]
    elif "detailed_description" in raw:
        raw = raw.split("detailed_description", 1)[1]
        raw = re.split(r"\n(?:overall_soundscape|non_diegetic_music)\s*:", raw, maxsplit=1)[0]

    # Markdown files often contain explanatory Chinese prose. Prefer fenced blocks
    # that look like actual H3 prompts; otherwise use the extracted/whole text.
    blocks = re.findall(r"```(?:text|prompt|english)?\s*(.*?)```", raw, flags=re.S | re.I)
    prompt_blocks = [b for b in blocks if "[Shot" in b or "<d>" in b or "camera" in b.lower()]
    if prompt_blocks:
        return "\n\n".join(prompt_blocks)
    return raw


def split_shots(text: str) -> list[tuple[str, str]]:
    matches = list(SHOT_RE.finditer(text))
    if not matches:
        return [("Shot 1", text)]
    shots: list[tuple[str, str]] = []
    for i, match in enumerate(matches):
        start = match.start()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        body = text[start:end]
        label_match = re.match(r"\[Shot\s+(\d+)\]", body, re.I)
        label = f"Shot {label_match.group(1)}" if label_match else f"Shot {i + 1}"
        shots.append((label, body))
    return shots


def count_patterns(text: str, patterns: dict[str, str]) -> dict[str, int]:
    lowered = text.lower()
    return {name: len(re.findall(pattern, lowered, flags=re.I)) for name, pattern in patterns.items()}


def count_action_verbs(text: str) -> int:
    lowered = text.lower()
    # Camera movement is not character action.
    lowered = re.sub(r"[^.\n]*the camera[^.\n]*[.\n]?", " ", lowered)
    total = 0
    for verb in ACTION_VERBS:
        total += len(re.findall(rf"\b{re.escape(verb)}\b", lowered))
    return total


def chinese_dialogue_chars(text: str) -> int:
    total = 0
    for block in D_TAG_RE.findall(text):
        total += len(CHINESE_RE.findall(block))
    return total


def estimate_duration(text: str, cli_duration: float | None) -> float | None:
    if cli_duration:
        return float(cli_duration)
    m = DURATION_RE.search(text)
    if m:
        return float(m.group(1))
    return None


def review_shot(label: str, body: str, duration: float | None, shot_count: int) -> list[Finding]:
    findings: list[Finding] = []
    no_dialogue_body = D_TAG_RE.sub(" ", body)

    camera_counts = count_patterns(no_dialogue_body, CAMERA_PATTERNS)
    active_cameras = {k: v for k, v in camera_counts.items() if v}
    # Static plus one move is contradictory; two distinct moving families are a chain.
    moving_families = {k: v for k, v in active_cameras.items() if k != "POV"}
    if len(moving_families) >= 3:
        findings.append(Finding(
            "WARN", "MULTIPLE_CAMERA_MOVES", label,
            f"检测到 {len(moving_families)} 类运镜：{', '.join(moving_families)}。短片段内连续运镜可能被模型自动拆切或导致场景漂移。",
            "只保留一个主运镜；复杂调度改成明确 [Shot N] 切镜，或拆成独立生成节点。"
        ))
    elif "static" in body.lower() and len(moving_families) >= 2:
        findings.append(Finding(
            "WARN", "STATIC_CONFLICTS_WITH_MOVE", label,
            "同时出现 static shot 和其他运镜指令。",
            "删除 static，或删除冲突的推拉摇移。"
        ))

    # Remove camera speed wording so normal slow camera movement is not treated as slow-mo.
    action_text = re.sub(r"camera[^.\n]*slow speed", "camera movement", no_dialogue_body, flags=re.I)
    slow_motion = len(re.findall(r"\bslow[- ]motion\b|\bin slow motion\b", action_text, flags=re.I))
    slowly = len(re.findall(r"\bslowly\b", action_text, flags=re.I))
    if slow_motion >= 2 or (slow_motion >= 1 and slowly >= 2) or slowly >= 4:
        findings.append(Finding(
            "WARN", "SLOW_MOTION_OVERUSE", label,
            f"慢动作/缓慢类词密度偏高（slow-motion={slow_motion}, slowly={slowly}）。",
            "只在关键接触、碎片或眼神转折保留一个慢动作段，并写明何时恢复正常速度。"
        ))

    verbs = count_action_verbs(no_dialogue_body)
    markers = len(SEQUENTIAL_MARKER_RE.findall(no_dialogue_body))
    duration_hint = duration if duration and shot_count == 1 else None
    if duration_hint:
        verb_limit = max(6, round(duration_hint * 1.15))
        if (verbs >= verb_limit and markers >= 1) or verbs >= verb_limit + 4:
            findings.append(Finding(
                "WARN", "ACTION_CHAIN_OVERLOAD", label,
                f"约 {duration_hint:g}s 内检测到 {verbs} 个动作词和 {markers} 个顺序连接词，存在动作漏拍/乱序风险。",
                "按起势、接触、反馈、余波合并可并行的小动作；进门、坐下、递物、转头、离开等串行过程拆镜。"
            ))
    elif (verbs >= 10 and markers >= 2) or verbs >= 14:
        findings.append(Finding(
            "WARN", "ACTION_CHAIN_OVERLOAD", label,
            f"检测到 {verbs} 个动作词和 {markers} 个顺序连接词，可能超过单镜容量。",
            "拆成多个 5–10 秒节点，或用明确切镜时间分隔。"
        ))

    vfx_counts = count_patterns(no_dialogue_body, VFX_SYSTEMS)
    active_vfx = {k: v for k, v in vfx_counts.items() if v}
    if len(active_vfx) >= 3:
        findings.append(Finding(
            "WARN", "VFX_SYSTEM_STACK", label,
            f"同一镜出现 {len(active_vfx)} 类特效/破坏系统：{', '.join(active_vfx)}。",
            "保留一个主特效系统；蓄力、飞行、命中、爆炸/余波拆镜，用材质反馈和声音表现力量。"
        ))

    chars = chinese_dialogue_chars(body)
    has_strong_action = verbs >= 4 or len(active_vfx) >= 1 or len(moving_families) >= 1
    if duration_hint and duration_hint >= 6 and chars < duration_hint * 2.2 and not has_strong_action:
        findings.append(Finding(
            "INFO", "DIALOGUE_OR_ACTION_TOO_SPARSE", label,
            f"约 {duration_hint:g}s 仅 {chars} 个中文字，且未检测到明显动作/特效/运镜负载，可能出现长停顿或尾部静止。",
            "补听者反应、手部动作、道具信息，缩短时长，或把本镜与相邻台词镜合并。"
        ))

    if duration_hint and chars > duration_hint * 5.8:
        findings.append(Finding(
            "WARN", "DIALOGUE_DENSITY_TOO_HIGH", label,
            f"约 {duration_hint:g}s 内有 {chars} 个中文字，估算超过 5.8 字/秒，可能说不完或被迫加速。",
            "拆镜、删冗余规则说明，或提高 duration；不要只依赖后期倍速。"
        ))

    if re.search(r"\bno cuts\b", body, flags=re.I) and len(moving_families) >= 2:
        findings.append(Finding(
            "WARN", "NO_CUTS_CONFLICT", label,
            "写了 one continuous shot/no cuts，却安排了多个运镜阶段。",
            "保留单一主运镜，或删除 no cuts 并使用官方切镜时间格式。"
        ))

    return findings


def lint_text(raw: str, duration: float | None = None) -> list[Finding]:
    text = extract_review_text(raw)
    duration = estimate_duration(text, duration)
    shots = split_shots(text)
    findings: list[Finding] = []
    for label, body in shots:
        findings.extend(review_shot(label, body, duration, len(shots)))
    return findings


def print_human(findings: Iterable[Finding]) -> None:
    findings = list(findings)
    if not findings:
        print("PASS: 未发现明显动作密度风险（启发式审核，仍需抽帧看片）。")
        return
    order = {"ERROR": 0, "WARN": 1, "INFO": 2}
    for f in sorted(findings, key=lambda x: order.get(x.severity, 9)):
        print(f"[{f.severity}] {f.code} {f.shot}")
        print(f"  问题：{f.message}")
        print(f"  建议：{f.suggestion}")
    warns = sum(f.severity == "WARN" for f in findings)
    infos = sum(f.severity == "INFO" for f in findings)
    print(f"\n汇总：{warns} WARN, {infos} INFO。该工具为 advisory，不替代人工审片。")


def selftest() -> int:
    bad = """
integrated_multimodal_description:
[Shot 1] A medium shot shows the hero. The camera pans left, pushes in, arcs around, and pulls out.
He walks in, sits down, reaches for the letter, grabs it, opens it, turns, stands, draws his sword,
slashes, jumps, lands, runs, and turns again, and then fire, lightning, ice, explosion and shockwave fill the room.
He moves in slow motion, slowly turns, slowly raises his hand, and slowly walks forward.
<d>[Chinese] 短。</d>
overall_soundscape: room tone.
non_diegetic_music: N/A
"""
    findings = lint_text(bad, duration=8)
    codes = {f.code for f in findings}
    required = {
        "MULTIPLE_CAMERA_MOVES",
        "ACTION_CHAIN_OVERLOAD",
        "VFX_SYSTEM_STACK",
        "SLOW_MOTION_OVERUSE",
    }
    missing = required - codes
    if missing:
        print(f"SELFTEST FAIL: missing {missing}; got {codes}")
        return 1

    good = """
[Shot 1] A close shot frames his hand on the folded notice. He presses the paper flat, lifts one edge,
and reveals the red seal. The camera pushes in with small amplitude at slow speed.
<Subject 1> (S1) says, <d>[Chinese] 这印是假的，去执法堂。</d>
overall_soundscape: paper rustle and quiet room tone.
non_diegetic_music: N/A
"""
    good_findings = [f for f in lint_text(good, duration=6) if f.severity == "WARN"]
    if good_findings:
        print("SELFTEST FAIL: good sample produced WARN:")
        print_human(good_findings)
        return 1
    print("SELFTEST PASS")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="H3 motion/density advisory linter")
    parser.add_argument("file", nargs="?", help="Prompt text or Markdown file")
    parser.add_argument("--duration", type=float, help="Duration in seconds; overrides detected duration")
    parser.add_argument("--json", action="store_true", help="Output JSON")
    parser.add_argument("--strict", action="store_true", help="Return exit code 1 on WARN")
    parser.add_argument("--selftest", action="store_true", help="Run built-in tests")
    args = parser.parse_args(argv)

    if args.selftest:
        return selftest()
    if not args.file:
        parser.error("file is required unless --selftest is used")

    path = Path(args.file)
    raw = path.read_text(encoding="utf-8")
    findings = lint_text(raw, args.duration)

    if args.json:
        print(json.dumps([asdict(f) for f in findings], ensure_ascii=False, indent=2))
    else:
        print_human(findings)

    if args.strict and any(f.severity == "WARN" for f in findings):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
