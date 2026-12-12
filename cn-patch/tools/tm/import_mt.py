"""Import an MT batch (output.jsonl + optional keymap.json) into tm/mt/<kind>/*.tsv.

Usage:
    python cn-patch/tools/tm/import_mt.py --job E:/我的云端硬盘/tlw-mt/t42 --batch T4.2
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(HERE))

import rulings  # noqa: E402
import tmlib  # noqa: E402

HEADER = "key\ten\tjp\tcn\tstatus\tsource\tnote\n"


def load_existing(tsv_path: Path) -> dict[str, tuple[str, str, str, str, str, str, str]]:
    out: dict[str, tuple[str, str, str, str, str, str, str]] = {}
    if not tsv_path.exists():
        return out
    for row in tmlib.read_tsv(tsv_path):
        if len(row) >= 7:
            out[row[0]] = tuple(row[:7])
        elif len(row) >= 5:
            out[row[0]] = (row[0], row[1], row[2], row[3], row[4], "mt", "")
    return out


def sort_key(k: str) -> tuple:
    parts = k.split(":")
    out = []
    for p in parts:
        try:
            out.append((0, int(p)))
        except ValueError:
            out.append((1, p))
    return tuple(out)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--job", required=True, type=Path, help="MT job dir containing output.jsonl")
    ap.add_argument("--tm", type=Path, default=REPO / "tm")
    ap.add_argument("--kind", choices=("master", "ui", "story"), default="master")
    ap.add_argument("--source", default="mt:qwen3.8-27b")
    ap.add_argument("--batch", default="T4.2")
    ap.add_argument("--patch", type=Path, default=None, help="Optional JSON {key: cn} manual fixups")
    ap.add_argument("--overwrite", action="store_true", help="Overwrite existing keys in tm/mt/<kind>")
    args = ap.parse_args(argv)

    out_jsonl = args.job / "output.jsonl"
    if not out_jsonl.exists():
        raise FileNotFoundError(f"missing {out_jsonl}")

    keymap_path = args.job / "keymap.json"
    keymap: dict[str, list[str]] = (
        json.loads(keymap_path.read_text(encoding="utf-8")) if keymap_path.exists() else {}
    )
    patches: dict[str, str] = (
        json.loads(args.patch.read_text(encoding="utf-8")) if args.patch and args.patch.exists() else {}
    )

    by_table: dict[str, dict[str, tuple[str, str, str, str, str, str, str]]] = {}
    stats = {"unique_read": 0, "expanded": 0, "skipped_empty": 0, "skipped_same": 0, "patched": 0}

    for line in out_jsonl.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        rec = json.loads(line)
        stats["unique_read"] += 1
        pk = rec["key"]
        en = rec["en"]
        cn = patches.get(pk, rec.get("cn", ""))
        if pk in patches:
            stats["patched"] += 1
        cn = rulings.norm_cn(cn).strip() if cn else ""
        if not cn:
            stats["skipped_empty"] += 1
            continue
        if cn.replace("\r\n", "\n") == en.replace("\r\n", "\n"):
            stats["skipped_same"] += 1
            continue

        all_keys = keymap.get(pk, [pk])
        for k in all_keys:
            parts = k.split(":")
            if args.kind == "master" and len(parts) >= 4:
                table = parts[1]
            else:
                table = rec.get("table") or "misc"
            by_table.setdefault(table, {})[k] = (k, en, "", cn, "translated", args.source, args.batch)
            stats["expanded"] += 1

    dst_dir = args.tm / "mt" / args.kind
    dst_dir.mkdir(parents=True, exist_ok=True)
    written_tables = 0
    total_rows = 0
    added_rows = 0

    for table, new_rows in sorted(by_table.items()):
        tsv_path = dst_dir / f"{table}.tsv"
        cur = load_existing(tsv_path)
        for k, row in new_rows.items():
            if k not in cur or args.overwrite:
                if k not in cur:
                    added_rows += 1
                cur[k] = row
        with tsv_path.open("w", encoding="utf-8", newline="\n") as f:
            f.write(HEADER)
            for k in sorted(cur, key=sort_key):
                row = cur[k]
                f.write("\t".join(tmlib.esc(x) for x in row) + "\n")
        written_tables += 1
        total_rows += len(cur)

    stats.update({"tables": written_tables, "total_rows_on_disk": total_rows, "added_rows": added_rows})
    print(json.dumps(stats, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
