"""扫描 tm/ 下所有 TSV 的中文列，标出 GB2312 无法编码的汉字（日文字形残留，R4）。

用法：
    python cn-patch/tools/tm/glyph_lint.py
输出：
    tm/reports/glyph-lint.tsv   每行：file/table/row/col/cell
    stdout                      JSON 汇总（按字符计数）
"""
import json
import sys
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
TM = REPO / "tm"
OUT = TM / "reports" / "glyph-lint.tsv"

DIRS = ["master", "story", "ui", "cn_inherit", "assets"]
CN_COLS = {"cn", "zh", "中文", "译文"}


def bad_chars(s: str):
    out = []
    for ch in s:
        if ord(ch) < 0x80 or not (0x3000 <= ord(ch) <= 0x9FFF):
            continue
        try:
            ch.encode("gb2312")
        except UnicodeEncodeError:
            out.append(ch)
    return out


def main() -> None:
    rows = []
    counter = Counter()
    scanned = 0
    for d in DIRS:
        base = TM / d
        if not base.is_dir():
            continue
        for p in sorted(base.rglob("*.tsv")):
            with p.open(encoding="utf-8", newline="") as fh:
                header = fh.readline().rstrip("\r\n").split("\t")
                idxs = [i for i, h in enumerate(header) if h.strip().lower() in CN_COLS]
                st = next((i for i, h in enumerate(header) if h.strip().lower() == 'status'), None)
                if not idxs:
                    continue
                for ln, line in enumerate(fh, start=2):
                    parts = line.rstrip("\r\n").split("\t")
                    if st is not None and (st >= len(parts) or parts[st] not in (
                            "translated", "new", "new_empty", "new_real", "new_cn_only")):
                        continue
                    for i in idxs:
                        if i >= len(parts) or not parts[i]:
                            continue
                        scanned += 1
                        bad = bad_chars(parts[i])
                        if bad:
                            counter.update(bad)
                            rows.append((f"{d}/{p.name}", ln, header[i], parts[i]))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write("file\tline\tcol\tcell\n")
        for r in rows:
            fh.write("\t".join(str(x) for x in r) + "\n")
    print(json.dumps({"scanned_cells": scanned, "bad_cells": len(rows),
                      "chars": counter.most_common(20)}, ensure_ascii=False))


if __name__ == "__main__":
    sys.exit(main())
