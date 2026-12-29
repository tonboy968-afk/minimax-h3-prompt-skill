#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
regress.py — h3-video-prompt 规则回归测试

用途：任何对 lint 规则的改动，都必须先通过本工具的全量回归。
这是「受控迭代」的执行层：没有全绿，不许发布。

判定基准：cases/ 下每个样例都带 .meta 声明 frames 与预期判定。
预期判定只有三档，与 lint 退出码一一对应：
    valid -> exit 0
    warn  -> exit 1
    invalid -> exit 2

用法：
    python regress.py                    # 全量回归
    python regress.py --save             # 把当前结果存为基线 baseline.json
    python regress.py --diff             # 与基线对比，列出行为变化（改规则后必跑）
    python regress.py --add <case.txt> --expect <valid|warn|invalid> --frames N --note "说明"
    python regress.py --json

退出码：0 = 全绿 / 1 = 有失败或行为漂移
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CASES = ROOT / "cases"
LINT = ROOT / "scripts" / "h3_prompt_lint.py"
BASELINE = ROOT / "baseline.json"

EXPECT_TO_EXIT = {"valid": 0, "warn": 1, "invalid": 2}
EXIT_TO_VERDICT = {0: "valid", 1: "warn", 2: "invalid"}


def parse_meta(path: Path) -> dict:
    """解析同名 .meta 文件：key=value 每行一条。"""
    meta = path.with_suffix(".meta")
    out: dict[str, str] = {}
    if meta.exists():
        for line in meta.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            out[k.strip()] = v.strip()
    return out


def collect() -> list[dict]:
    items = []
    for verdict in ("valid", "warn", "invalid"):
        d = CASES / verdict
        if not d.is_dir():
            continue
        for txt in sorted(d.glob("*.txt")):
            meta = parse_meta(txt)
            items.append(
                {
                    "file": txt,
                    "rel": txt.relative_to(ROOT).as_posix(),
                    "expect": verdict,
                    "frames": meta.get("frames", "243"),
                    "note": meta.get("note", ""),
                }
            )
    return items


def run_lint(case: dict) -> tuple[int, str]:
    cmd = [sys.executable, str(LINT), str(case["file"]), "--frames", str(case["frames"])]
    p = subprocess.run(cmd, capture_output=True, text=True)
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def do_regress(verbose: bool = False) -> tuple[bool, list[dict]]:
    items = collect()
    if not items:
        print("!! cases/ 下没有任何样例，无法回归")
        return False, []

    results = []
    ok_all = True
    for c in items:
        code, out = run_lint(c)
        want = EXPECT_TO_EXIT[c["expect"]]
        ok = code == want
        ok_all = ok_all and ok
        results.append(
            {
                "rel": c["rel"],
                "expect": c["expect"],
                "exit": code,
                "ok": ok,
                "note": c["note"],
            }
        )
        if not ok:
            print(f"  ✗ {c['rel']}")
            print(f"      期望 {c['expect']}(exit {want})，实际 exit {code}")
            if verbose:
                for line in out.splitlines()[:12]:
                    print(f"      | {line}")
        elif verbose:
            print(f"  ✓ {c['rel']}  ({c['expect']})")

    total = len(results)
    passed = sum(1 for r in results if r["ok"])
    print()
    print(f"回归结果：{passed}/{total} 通过")
    if not ok_all:
        bad = [r["rel"] for r in results if not r["ok"]]
        print(f"失败样例：{', '.join(bad)}")
        print("→ 规则改动未通过全量回归，禁止发布。")
    return ok_all, results


def do_save(results: list[dict]) -> None:
    snap = {r["rel"]: r["exit"] for r in results}
    BASELINE.write_text(json.dumps(snap, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"基线已保存：{BASELINE}（{len(snap)} 个样例）")


def do_diff(results: list[dict]) -> bool:
    if not BASELINE.exists():
        print("!! 基线不存在，先跑 --save")
        return False
    old = json.loads(BASELINE.read_text(encoding="utf-8"))
    changed = []
    for r in results:
        prev = old.get(r["rel"])
        if prev is None:
            changed.append((r["rel"], "新增", prev, r["exit"]))
        elif prev != r["exit"]:
            changed.append((r["rel"], "变化", prev, r["exit"]))
    removed = [k for k in old if k not in {r["rel"] for r in results}]

    if not changed and not removed:
        print("✓ 与基线完全一致，无行为漂移")
        return True

    print("!! 检测到行为漂移：")
    for rel, kind, prev, cur in changed:
        p = EXIT_TO_VERDICT.get(prev, str(prev)) if prev is not None else "—"
        c = EXIT_TO_VERDICT.get(cur, str(cur))
        print(f"  {kind}  {rel}: {p} → {c}")
    for rel in removed:
        print(f"  移除  {rel}")
    print()
    print("→ 逐条确认这些漂移是否符合本次改动的预期。未预期的漂移必须回退。")
    return False


def do_add(path: str, expect: str, frames: str, note: str) -> int:
    if expect not in EXPECT_TO_EXIT:
        print(f"!! --expect 只能是 {list(EXPECT_TO_EXIT)}")
        return 2
    src = Path(path)
    if not src.exists():
        print(f"!! 找不到 {src}")
        return 2
    dst_dir = CASES / expect
    dst_dir.mkdir(parents=True, exist_ok=True)
    dst = dst_dir / src.name
    dst.write_text(src.read_text(encoding="utf-8"), encoding="utf-8")
    dst.with_suffix(".meta").write_text(
        f"frames={frames}\nnote={note or '未注明'}\n", encoding="utf-8"
    )
    print(f"已添加案例：{dst.relative_to(ROOT)}")
    print("提示：加完立刻跑一次 regress.py，确认该案例按预期判定。")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="h3-video-prompt 规则回归测试")
    ap.add_argument("--save", action="store_true", help="保存当前结果为基线")
    ap.add_argument("--diff", action="store_true", help="与基线对比")
    ap.add_argument("--add", metavar="CASE.txt", help="添加一个样例")
    ap.add_argument("--expect", choices=list(EXPECT_TO_EXIT), help="配合 --add 指定预期")
    ap.add_argument("--frames", default="243", help="配合 --add 指定帧数")
    ap.add_argument("--note", default="", help="配合 --add 说明该样例守的是什么")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("-v", "--verbose", action="store_true")
    a = ap.parse_args()

    if a.add:
        return do_add(a.add, a.expect, a.frames, a.note)

    ok, results = do_regress(a.verbose)

    if a.json:
        print(json.dumps({"ok": ok, "results": results}, ensure_ascii=False, indent=2))
        return 0 if ok else 1

    if a.save:
        if not ok:
            print("!! 回归未全绿，拒绝保存基线")
            return 1
        do_save(results)
        return 0

    if a.diff:
        drift_ok = do_diff(results)
        return 0 if (ok and drift_ok) else 1

    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
