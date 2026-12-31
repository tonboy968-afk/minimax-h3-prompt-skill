#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
h3_audio_language_check.py

Check H3 / MiniMax video prompts for a real local failure mode:
Chinese director prose outside <d> can be read aloud as narration.

Rule of thumb:
- All prompt prose outside <d> should be English.
- Chinese is allowed only inside <d>[Chinese] ...</d> and the [Chinese] language tag.
- Voiceover should use the official phrase "says in an off-screen voiceover" and
  state that visible lips remain closed after the line.

The checker is intentionally standalone so legacy Chinese six-key prompts do not
become hard failures in toonflow_sixkey_lint.py. Use it for newly generated H3 nodes.

Usage:
  python h3_audio_language_check.py prompt.txt
  python h3_audio_language_check.py opening.md --json-out report.json
  python h3_audio_language_check.py ./prompts_dir
  python h3_audio_language_check.py --selftest
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

HAN_RE = re.compile(r"[\u4e00-\u9fff]")
D_BLOCK_RE = re.compile(r"<d>(.*?)</d>", re.S | re.I)
FENCE_RE = re.compile(r"```(?:[a-zA-Z0-9_-]+)?\s*\n(.*?)\n```", re.S)
SPEAKER_RE = re.compile(r"\(S\s*\d+(?:\s*,\s*S\s*\d+)*\)", re.I)

TERMINAL_MARKS = ("。", "？", "！", "?", "!")


@dataclass
class Finding:
    level: str
    code: str
    message: str
    detail: str = ""


@dataclass
class PromptReport:
    source: str
    index: int
    chars: int
    dialogue_count: int
    findings: list[Finding]

    @property
    def status(self) -> str:
        if any(f.level == "ERROR" for f in self.findings):
            return "ERROR"
        if any(f.level == "WARN" for f in self.findings):
            return "WARN"
        return "PASS"


def extract_prompt_candidates(text: str) -> list[str]:
    """Return raw prompt strings from Markdown fences, JSON text, or plain text."""
    candidates: list[str] = []

    stripped = text.lstrip()
    if stripped.startswith("{") or stripped.startswith("["):
        try:
            data = json.loads(stripped)
            strings: list[str] = []

            def walk(value):
                if isinstance(value, str):
                    if "detailed_description" in value or "<d>" in value:
                        strings.append(value)
                elif isinstance(value, dict):
                    for v in value.values():
                        walk(v)
                elif isinstance(value, list):
                    for v in value:
                        walk(v)

            walk(data)
            if strings:
                candidates.extend(strings)
        except Exception:
            pass

    fences = FENCE_RE.findall(text)
    for block in fences:
        if "detailed_description:" in block or "integrated_multimodal_description:" in block or "<d>" in block:
            candidates.append(block.strip())

    if not candidates and ("detailed_description:" in text or "integrated_multimodal_description:" in text or "<d>" in text):
        candidates.append(text.strip())

    # De-duplicate identical extraction paths.
    deduped: list[str] = []
    seen: set[int] = set()
    for item in candidates:
        key = hash(item)
        if key not in seen and item:
            seen.add(key)
            deduped.append(item)
    return deduped


def check_prompt(prompt: str, source: str = "<prompt>", index: int = 0) -> PromptReport:
    findings: list[Finding] = []
    dialogue_blocks = D_BLOCK_RE.findall(prompt)

    outside_d = D_BLOCK_RE.sub("", prompt)
    outside_d = outside_d.replace("[Chinese]", "")
    han = HAN_RE.findall(outside_d)
    if han:
        sample = "".join(han[:40])
        findings.append(Finding(
            "ERROR",
            "ZH_PROSE_OUTSIDE_D",
            f"Found {len(han)} Chinese characters outside <d>; H3 may narrate director prose.",
            f"Sample: {sample}",
        ))

    for i, body in enumerate(dialogue_blocks, 1):
        body = body.strip()
        # Language tag is allowed at the beginning, e.g. [Chinese] 台词。
        spoken = re.sub(r"^\s*\[[^\]]+\]\s*", "", body).strip()
        if not spoken:
            findings.append(Finding("ERROR", "EMPTY_DIALOGUE", f"<d> #{i} is empty."))
        elif not spoken.endswith(TERMINAL_MARKS):
            findings.append(Finding(
                "ERROR",
                "DIALOGUE_NOT_TERMINATED",
                f"<d> #{i} does not end with a complete terminal mark.",
                spoken[-40:],
            ))

    # Speaker binding: a voice line should have an (Sx) shortly before it.
    for match in D_BLOCK_RE.finditer(prompt):
        prefix = prompt[max(0, match.start() - 180):match.start()]
        if not SPEAKER_RE.search(prefix):
            findings.append(Finding(
                "WARN",
                "SPEAKER_ID_NEAR_D_MISSING",
                "No (Sx) speaker ID found within 180 chars before a <d> block.",
                match.group(0)[:100],
            ))

    lower = prompt.lower()
    if "<d>" in prompt and ("off-screen" in lower or "voiceover" in lower or "inner voice" in lower):
        if "says in an off-screen voiceover" not in lower:
            findings.append(Finding(
                "WARN",
                "NONSTANDARD_VOICEOVER_PHRASE",
                "Voiceover detected but official phrase 'says in an off-screen voiceover' was not found.",
                "Use: <Subject N> (Sx) says in an off-screen voiceover: <d>...</d> while ... lips remain completely closed.",
            ))
        if "lips remain completely closed" not in lower and "lips stay closed" not in lower and "lips remain closed" not in lower:
            findings.append(Finding(
                "WARN",
                "VOICEOVER_LIP_LOCK_MISSING",
                "Voiceover detected but a closed-lip statement was not found.",
                "Add after </d>: while his/her lips remain completely closed.",
            ))

    if "<d></d>" in prompt.replace(" ", ""):
        findings.append(Finding("ERROR", "EMPTY_D_TAG", "An empty <d></d> tag is present."))

    return PromptReport(
        source=source,
        index=index,
        chars=len(prompt),
        dialogue_count=len(dialogue_blocks),
        findings=findings,
    )


def iter_files(path: Path):
    if path.is_file():
        yield path
        return
    exts = {".txt", ".md", ".json", ".prompt"}
    for p in path.rglob("*"):
        if p.is_file() and p.suffix.lower() in exts and ".git" not in p.parts:
            yield p


def run(paths: list[Path]) -> tuple[list[PromptReport], int]:
    reports: list[PromptReport] = []
    error_count = 0
    for path in paths:
        if not path.exists():
            reports.append(PromptReport(str(path), 0, 0, 0, [Finding("ERROR", "PATH_NOT_FOUND", "Path does not exist.")]))
            error_count += 1
            continue
        for file_path in iter_files(path):
            text = file_path.read_text(encoding="utf-8", errors="replace")
            candidates = extract_prompt_candidates(text)
            for i, prompt in enumerate(candidates):
                report = check_prompt(prompt, str(file_path), i)
                reports.append(report)
                if report.status == "ERROR":
                    error_count += 1
    return reports, error_count


def print_reports(reports: list[PromptReport]) -> None:
    for r in reports:
        icon = {"PASS": "✓", "WARN": "!", "ERROR": "✗"}[r.status]
        print(f"{icon} [{r.status}] {r.source}#{r.index} chars={r.chars} d={r.dialogue_count}")
        for f in r.findings:
            print(f"    {f.level} {f.code}: {f.message}")
            if f.detail:
                print(f"      {f.detail}")
    errors = sum(1 for r in reports if r.status == "ERROR")
    warns = sum(1 for r in reports if r.status == "WARN")
    print(f"\n{len(reports)} prompt(s), {errors} error(s), {warns} warning(s).")


def selftest() -> int:
    bad = """detailed_description:
赵凌霄的声音从门外传来，沈闲全程闭嘴 (S1)：<d>[Chinese] 沈闲，滚出来！</d>"""
    good = """detailed_description:
Zhao Lingxiao (S1) says in an off-screen voiceover: <d>[Chinese] 沈闲，滚出来！</d> while Shen Xian's lips remain completely closed."""
    rb = check_prompt(bad, "bad", 0)
    rg = check_prompt(good, "good", 0)
    assert rb.status == "ERROR", rb
    assert any(f.code == "ZH_PROSE_OUTSIDE_D" for f in rb.findings)
    assert rg.status == "PASS", rg
    print("selftest PASS")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check H3 prompts for Chinese prose being narrated and voiceover format.")
    parser.add_argument("paths", nargs="*", help="Prompt files, Markdown/JSON files, or directories.")
    parser.add_argument("--json-out", help="Write JSON report to this path.")
    parser.add_argument("--selftest", action="store_true", help="Run built-in regression samples.")
    args = parser.parse_args(argv)

    if args.selftest:
        return selftest()
    if not args.paths:
        parser.print_help()
        return 2

    reports, error_count = run([Path(p) for p in args.paths])
    print_reports(reports)

    if args.json_out:
        payload = [asdict(r) for r in reports]
        Path(args.json_out).write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    return 1 if error_count else 0


if __name__ == "__main__":
    raise SystemExit(main())
