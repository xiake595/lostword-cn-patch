"""T2.1: write merged TM translations into fresh official master tables.

Start from the official cache, never from an older translated table, so every
official row (including rows added by hot updates) is kept. Only string cells in
``translatable`` columns change, and only when the TM ``en`` still equals the
official text; otherwise the cell is reported as ``stale`` and left official.
Tables are re-encrypted with their original rotation (UnitMaster/GachaMaster/
PriceMaster are rotated, see lwmaster.KNOWN_ROTATION).

    python cn-patch/tools/build/master_apply.py --out out/migrated [--order v152]
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import layers  # noqa: E402
import lwmaster  # noqa: E402

CATALOG = "6d7c73da9f77e827b76d4bf384bb509b"


def catalog(cache: Path) -> dict[str, str]:
    data = json.loads((cache / CATALOG).read_text(encoding="utf-8"))
    return {a["AssetPaths"][0].rsplit("/", 1)[1][:-len(".bytes")]: a["Name"] for a in data["AssetInfos"]}


def schema_cols(schema_dir: Path, table: str) -> dict[int, dict] | None:
    path = schema_dir / f"{table}.json"
    if not path.exists():
        return None
    return {c["index"]: c for c in json.loads(path.read_text(encoding="utf-8"))}


def to_game_newlines(cn: str, official: str) -> str:
    """TM stores LF; follow the official cell's convention when it uses CRLF."""
    cn = layers.norm(cn)
    return cn.replace("\n", "\r\n") if "\r\n" in official else cn


def find_row(rows: dict, rid: str):
    if rid in rows:
        return rows[rid]
    if rid.lstrip("-").isdigit() and int(rid) in rows:
        return rows[int(rid)]
    return None


def apply_table(data: bytes, table: str, cols: dict, cells: dict[tuple[str, int], layers.Cell], apply_rulings=True):
    mt = lwmaster.load_master(data, name=table)
    rows = mt.rows()
    st = Counter()
    stale, by_source = [], Counter()
    for (rid, col), cell in cells.items():
        meta = cols.get(col)
        if not meta or not meta.get("translatable"):
            st["skip_not_translatable"] += 1
            continue
        row = find_row(rows, rid)
        if row is None or row.kind != "array" or col >= len(row.items):
            st["skip_row_missing"] += 1
            continue
        node = row.items[col]
        if node.kind != "str":
            st["skip_not_string"] += 1
            continue
        official = node.value
        if layers.norm(official) != layers.norm(cell.en):
            st["stale"] += 1
            stale.append((rid, col, cell.en, official, cell.cn, cell.source))
            continue
        final = layers.finalize(official, cell.cn, apply_rulings)
        if final != cell.cn:
            st["ruling_changed"] += 1
        new = to_game_newlines(final, official)
        if new != official:
            node.new = new
            st["applied"] += 1
            by_source[cell.source] += 1
    return mt, st, stale, by_source


def run(cache: Path, schema_dir: Path, tm_root: Path, out: Path, order, tables=None, apply_rulings=True) -> dict:
    merged, layer_stats = layers.load(tm_root, "master", order)
    per_table: dict[str, dict] = defaultdict(dict)
    for key, cell in merged.items():
        _, table, rid, col = key.split(":", 3)
        per_table[table][(rid, int(col))] = cell

    names = catalog(cache)
    (out / "master").mkdir(parents=True, exist_ok=True)
    report = {"order": list(order), "rulings": apply_rulings, "layers": layer_stats, "tables": {}, "stale": []}
    total = Counter()
    by_source = Counter()
    for table, cells in sorted(per_table.items()):
        if tables and table not in tables:
            continue
        name = names.get(table)
        cols = schema_cols(schema_dir, table)
        if not name or cols is None:
            report["tables"][table] = {"error": "no official table or schema"}
            total["skip_table"] += len(cells)
            continue
        data = (cache / name).read_bytes()
        mt, st, stale, src = apply_table(data, table, cols, cells, apply_rulings)
        if st["applied"]:
            blob = mt.encrypt()
            check = lwmaster.load_master(blob, name=table)  # re-read: rotation + parse must succeed
            if check.rotation != mt.rotation or len(check.rows()) != len(mt.rows()):
                raise RuntimeError(f"{table}: re-encrypted table does not read back")
            (out / "master" / name).write_bytes(blob)
        report["tables"][table] = {"key": name, "rotation": mt.rotation, **dict(st)}
        report["stale"] += [{"table": table, "row": r, "col": c, "tm_en": e, "official": o, "cn": z, "source": s}
                            for r, c, e, o, z, s in stale]
        total.update(st)
        by_source.update(src)
    report["total"] = dict(total)
    report["applied_by_source"] = dict(by_source)
    report["written_tables"] = sorted(t for t, v in report["tables"].items() if v.get("applied"))
    return report


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cache", type=Path, default=layers.baseline_dir() / "cache", help="official master cache dir")
    ap.add_argument("--schema", type=Path, default=layers.REPO / "cn-patch" / "schema" / "1.58.0")
    ap.add_argument("--tm", type=Path, default=layers.REPO / "tm")
    ap.add_argument("--out", type=Path, required=True, help="migration root; tables go to <out>/master/<key>")
    ap.add_argument("--order", default=",".join(layers.DEFAULT_ORDER),
                    help="TM sources by priority (default manual,cn_inherit,v152; regression: v152)")
    ap.add_argument("--table", action="append", help="limit to these tables")
    ap.add_argument("--report", type=Path)
    ap.add_argument("--no-rulings", action="store_true", help="regression: write TM values as they are")
    args = ap.parse_args(argv)
    order = tuple(s.strip() for s in args.order.split(",") if s.strip())
    report = run(args.cache, args.schema, args.tm, args.out, order, set(args.table or ()), not args.no_rulings)
    rp = args.report or args.out / "master-report.json"
    rp.parent.mkdir(parents=True, exist_ok=True)
    rp.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"tables": len(report["written_tables"]), **report["total"],
                      "by_source": report["applied_by_source"]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
