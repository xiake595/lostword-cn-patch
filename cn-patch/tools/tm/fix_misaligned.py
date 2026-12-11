"""R1（决策 3-A）：把跨服内容明显不一致的格降级，回退官方英文。

判据来自 `cn_align.py` 的 `same_rate`：同一行里非文本列与国服一致的比例。
`sama_rate < 0.4` 的行基本可以确定“同一 id 在国服是另一条任务/活动”，
其国服译文写回国际服会把 A 关卡的名字安到 B 关卡上（v1.5.2 已发布的内容里就有）。

只降级 status=translated 的格（改成 untranslated + note），不删除 cn 原文：
原文留在清单 `tm/reports/r1-downgraded.tsv` 里，人工复核后可整行恢复。
"""
from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

NOTE_TAG = "R1 跨服内容不一致·待复核"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tm", type=Path, required=True)
    ap.add_argument("--mismatch", type=Path, required=True)
    ap.add_argument("--report", type=Path, required=True)
    ap.add_argument("--rate", type=float, default=0.4)
    ap.add_argument("--tables", default="MissionMaster,EventMaster")
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()

    tables = {t for t in args.tables.split(",") if t}
    rows: dict[str, float] = {}
    for line in args.mismatch.read_text(encoding="utf-8").splitlines()[1:]:
        table, rid, rate, _flag = line.split("\t")
        if table in tables and float(rate) < args.rate:
            rows.setdefault(rid, float(rate))

    hits: list[tuple[str, str, str, str, str]] = []
    per_table: Counter = Counter()
    files = 0
    for table in sorted(tables):
        path = args.tm / "master" / f"{table}.tsv"
        if not path.exists():
            continue
        lines = path.read_text(encoding="utf-8").splitlines()
        if not lines:
            continue
        head = lines[0].split("\t")
        si, ci, en_i = head.index("status"), head.index("cn"), head.index("en")
        ni = head.index("note") if "note" in head else -1
        changed = False
        out = [lines[0]]
        for line in lines[1:]:
            q = line.split("\t")
            if len(q) <= max(si, ci):
                out.append(line)
                continue
            key = q[0]
            parts = key.split(":")
            rid = parts[2] if len(parts) > 2 else ""
            if q[si] == "translated" and rid in rows:
                rate = rows[rid]
                hits.append((key, q[en_i] if en_i < len(q) else "", q[ci], q[si],
                             f"rate={rate:.3f}"))
                per_table[table] += 1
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
        fh.write("key\ten\told_cn\told_status\trate\n")
        for h in hits:
            fh.write("\t".join(x.replace("\n", "\\n") for x in h) + "\n")
    print(json.dumps({"rows": len(rows), "files": files, "cells": len(hits),
                      "by_table": dict(per_table), "applied": bool(args.apply),
                      "report": str(args.report)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
