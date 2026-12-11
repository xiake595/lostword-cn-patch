"""F6: 把“不是译文”的值从 translated 降级为待人工翻译。

背景（复审反馈 R2 / M2-STATUS §三1）：国服层里有一部分值根本不是译文，却被记为
translated，写回游戏会把国际服原文抹掉或直接显示键名：

* CommonStringMaster 的 `english_value` 列给的是键名（`APP_MISSION_TITLE_NAME`）；
* Bullet/Shot/Spellcard 说明里国服用 `-` 占位；
* EnemyMaster 有全角 `？？？`；
* SettingMaster.value 是游戏参数（数字、日期、事件 ID）。

这些格子只做“降级 + 记录”，不删除内容、不猜译文：改回 untranslated 后下游自动回落到
官方英文，同时把原值写进报告，等人工翻译或单独裁定。

只处理能确定不是译文的形态，纯英文的曲名、UI 英文写法等一律不动（那是人工判断范围）。
"""
from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path

KEY_NAME = re.compile(r"^[A-Z][A-Z0-9]*(?:_[A-Z0-9]+)+$")   # APP_MISSION_TITLE_NAME
DASHES = re.compile(r"^-{1,4}$")                                # -, --
FULLWIDTH_Q = re.compile(r"^[？]+$")                            # ？？？
NUMERIC = re.compile(r"^[+-]?\d+(?:\.\d+)?$")
CJK = re.compile(r"[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]")

NOTE_TAG = "F6 非译文·待人工翻译"


def classify(cn: str, pure_english: bool = False) -> str | None:
    v = (cn or "").strip()
    if not v:
        return None
    if KEY_NAME.match(v):
        return "key_name"
    if DASHES.match(v):
        return "dash"
    if FULLWIDTH_Q.match(v):
        return "fullwidth_question"
    if NUMERIC.match(v):
        return "numeric"
    if pure_english and not CJK.search(v):
        return "pure_english"
    return None


def iter_cells(tm: Path):
    for p in sorted(tm.rglob("*.tsv")):
        rel = p.relative_to(tm).as_posix()
        if rel.startswith("reports/") or p.name == "glossary.tsv":
            continue
        yield p, rel


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tm", type=Path, required=True)
    ap.add_argument("--report", type=Path, required=True)
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--skip-top", default="story",
                    help="comma-separated top-level TM dirs to leave alone (default: story)")
    ap.add_argument("--pure-english", action="store_true",
                    help="also treat any translated value without a CJK char as non-text "
                         "(维护者决定：这类保留官方英文，不写回国服写法)")
    args = ap.parse_args()
    skip = {s for s in args.skip_top.split(",") if s}

    hits: list[tuple[str, str, str, str, str, str]] = []
    per: Counter = Counter()
    files = 0
    for path, rel in iter_cells(args.tm):
        if rel.split("/", 1)[0] in skip:
            continue
        lines = path.read_text(encoding="utf-8").splitlines()
        if not lines:
            continue
        head = lines[0].split("\t")
        if "status" not in head or "cn" not in head:
            continue
        si, ci, en_i = head.index("status"), head.index("cn"), head.index("en")
        ni = head.index("note") if "note" in head else -1
        changed = False
        out = [lines[0]]
        for line in lines[1:]:
            q = line.split("\t")
            if len(q) <= max(si, ci):
                out.append(line)
                continue
            if q[si] == "translated":
                kind = classify(q[ci], args.pure_english)
                if kind:
                    hits.append((rel, q[0], q[en_i] if en_i < len(q) else "", q[ci], q[si], kind))
                    per[kind] += 1
                    q[si] = "untranslated"
                    if ni >= 0 and ni < len(q):
                        q[ni] = (q[ni] + "; " if q[ni] else "") + NOTE_TAG
                    changed = True
                    out.append("\t".join(q))
                    continue
            out.append(line)
        if changed:
            files += 1
            if args.apply:
                path.write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n")

    args.report.parent.mkdir(parents=True, exist_ok=True)
    with args.report.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write("file\tkey\ten\tcn\told_status\tkind\n")
        for h in hits:
            fh.write("\t".join(x.replace("\n", "\\n") for x in h) + "\n")
    print(json.dumps({"files": files, "cells": len(hits), "by_kind": dict(per),
                      "applied": bool(args.apply), "report": str(args.report)},
                     ensure_ascii=False))


if __name__ == "__main__":
    main()
