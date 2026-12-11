"""Generate master-table column schemas from an Il2CppDumper dump.cs.

T1.1: for each master table listed in the game's AssetInfoMaster catalog, find the
MessagePack row type (``<X>Record`` / ``<X>EnemyRecord`` ...), collect ``[MessagePackMember(n)]``
fields (walking base classes), verify the column count against the real decrypted table,
and write ``cn-patch/schema/<game>/<Table>.json``.

Usage:
  python generate.py --dump work/il2cpp/out/dump.cs --baseline work/baseline-1.58.0 \
      --out cn-patch/schema/1.58.0 --report cn-patch/schema/REPORT-master-schema.md
"""
import argparse, json, re, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "cn-patch" / "tools" / "master"))
import lwmaster  # noqa: E402

CATALOG = "6d7c73da9f77e827b76d4bf384bb509b"  # AssetInfoMaster, plain JSON

# Semantic is_text corrections (KNO-000007: 列名 != 语义). Everything else: string => text.
NOT_TEXT = {
    ("CostumeMaster", "name"): "序号（1/2/3…），真实名称在 description/album_visible",
    ("SkillEffectMaster", "name"): "日文内部名（博麗霊夢-スペカA1），不翻译",
}

# Columns that stay is_text=True but are not player-facing copy; report only.
INTERNAL_TEXT = {
    ("UnitMaster", "name"): "角色内部键（如 reimu），中文名不在主表",
}


def parse_dump(text: str):
    """Return {class: (base or None, [(index, name, type)])}. Body ends at a top-level '}'."""
    classes = {}
    for m in re.finditer(r"public class (\w+)(?: : (\w+)[^\n]*)? // TypeDefIndex: \d+\n\{", text):
        name, base = m.group(1), m.group(2)
        start = m.end()
        depth = 1
        i = start
        while i < len(text) and depth:
            c = text[i]
            if c == "{":
                depth += 1
            elif c == "}":
                depth -= 1
            i += 1
        body = text[start : i - 1]
        fields = []
        for fm in re.finditer(
            r"\[MessagePackMember\((\d+)\)\]\s*\n\s*public ([\w\.<>\[\], ]+?) (\w+);", body
        ):
            fields.append((int(fm.group(1)), fm.group(3), fm.group(2).strip()))
        classes[name] = (base, fields)
    return classes


def resolve(classes, name, seen=None):
    seen = seen or set()
    if name in seen or name not in classes:
        return None
    seen.add(name)
    base, fields = classes[name]
    inherited = resolve(classes, base, seen) if base else None
    if inherited is None and base and base not in ("object", "MasterRecord", "EnemyRecord",
                                                  "System.Object"):
        # base is generic/unknown: look it up with generics stripped
        pass
    rows = list(inherited or [])
    known = {idx for idx, _, _ in rows}
    for idx, fname, ftype in sorted(fields):
        if idx in known:
            rows = [(i, n, t) for i, n, t in rows if i != idx]
        rows.append((idx, fname, ftype))
    rows.sort()
    if rows and [i for i, _, _ in rows] != list(range(len(rows))):
        return None  # non-contiguous indices: not our messagepack row
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dump", required=True)
    ap.add_argument("--baseline", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--report", required=True)
    args = ap.parse_args()

    text = Path(args.dump).read_text(encoding="utf-8", errors="replace")
    classes = parse_dump(text)
    cat = json.loads((Path(args.baseline) / "cache" / CATALOG).read_text(encoding="utf-8"))

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    ok, mismatch, unresolved, empty = [], [], [], []
    for info in cat["AssetInfos"]:
        asset = info["AssetPaths"][0]
        table = asset.rsplit("/", 1)[1][: -len(".bytes")]
        stem = table[: -len("Master")] if table.endswith("Master") else table
        candidates = [stem + "Record"]
        for cname, (base, fields) in classes.items():
            if fields and (cname == stem + "Record"):
                break
        fields = None
        for cand in candidates:
            fields = resolve(classes, cand)
            if fields:
                break
        if not fields:
            # last resort: a class whose name contains the stem and has MessagePack fields
            for cname in classes:
                if cname.endswith("Record") and cname.startswith(stem) and resolve(classes, cname):
                    fields = resolve(classes, cname)
                    break
        if not fields:
            unresolved.append(table)
            continue

        rows = None
        path = Path(args.baseline) / "cache" / info["Name"]
        if path.exists():
            try:
                tbl = lwmaster.load_master(path.read_bytes(), name=table)
                data = tbl.rows()
                first = next(iter(data.values()), None)
                rows = len(first.items) if first is not None else 0
            except Exception as exc:  # noqa: BLE001
                rows = f"err:{type(exc).__name__}"
        if rows == 0:
            empty.append(table)
        elif rows != len(fields):
            mismatch.append((table, len(fields), rows))

        schema = []
        for idx, fname, ftype in fields:
            is_text = ftype == "string"
            if (table, fname) in NOT_TEXT:
                is_text = False
            schema.append({"index": idx, "name": fname, "type": ftype, "is_text": is_text})
        (out / f"{table}.json").write_text(
            json.dumps(schema, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
        )
        ok.append(table)

    rep = [
        "# 主表列结构报告（T1.1）",
        "",
        f"- 来源 dump：`{args.dump}`",
        f"- 主表目录条目：{len(cat['AssetInfos'])}",
        f"- 生成 schema：{len(ok)}",
        f"- 失败（找不到行类型）：{len(unresolved)} {unresolved}",
        f"- 列数不一致：{len(mismatch)}",
        f"- 空表（无法用数据校验）：{len(empty)} {empty}",
        "",
    ]
    if mismatch:
        rep += ["| 表 | schema 列数 | 解密数据列数 |", "| --- | --- | --- |"]
        rep += [f"| {t} | {a} | {b} |" for t, a, b in mismatch]
    Path(args.report).write_text("\n".join(rep) + "\n", encoding="utf-8")
    print(json.dumps({"ok": len(ok), "unresolved": unresolved, "mismatch": mismatch, "empty": empty},
                     ensure_ascii=False))


if __name__ == "__main__":
    main()
