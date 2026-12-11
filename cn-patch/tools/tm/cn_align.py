"""T1.6: align CN client master tables to the clean 1.58.0 GL baseline and emit
`tm/cn_inherit/<Table>.tsv` plus a diff report against the v1.5.2 TM.

CN data source: `work/cn-client/cache` (pulled from MuMu `com.gg.lostword.bilibili`),
catalog = the CN AssetInfoMaster JSON (221 tables). GL baseline is the frozen
`work/baseline-1.58.0/cache` snapshot, schema from `cn-patch/schema/1.58.0`.
"""
import argparse, json, re, sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "master"))
import lwmaster  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parent))
from tmlib import esc, read_tsv  # noqa: E402

KANA = re.compile(r"[\u3040-\u30ff]")


def load_rows(path: Path, table: str):
    return lwmaster.load_master(path.read_bytes(), name=table).rows()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cn", required=True)
    ap.add_argument("--baseline", required=True)
    ap.add_argument("--schema", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--v152", required=True)
    ap.add_argument("--report", required=True)
    args = ap.parse_args()

    cn_dir = Path(args.cn)
    gl_dir = Path(args.baseline) / "cache"
    schema_dir = Path(args.schema)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    cn_cat = json.loads((cn_dir / "6d7c73da9f77e827b76d4bf384bb509b").read_text(encoding="utf-8"))
    gl_cat = json.loads((gl_dir / "6d7c73da9f77e827b76d4bf384bb509b").read_text(encoding="utf-8"))
    gl_by_table = {i["AssetPaths"][0].rsplit("/", 1)[1][:-6]: gl_dir / i["Name"] for i in gl_cat["AssetInfos"]}

    # v1.5.2 TM: (table, row, col) -> cn, for the "same cells, different wording" report
    v152 = {}
    for tsv in Path(args.v152).glob("*.tsv"):
        for parts in read_tsv(tsv):
            if len(parts) >= 4 and parts[3]:
                v152[parts[0]] = parts[3]

    stats, skipped, errors = [], [], []
    conflicts = []
    total = translated = suspect = untranslated = 0
    for info in cn_cat["AssetInfos"]:
        table = info["AssetPaths"][0].rsplit("/", 1)[1][:-6]
        schema_path = schema_dir / f"{table}.json"
        if not schema_path.exists() or table not in gl_by_table:
            skipped.append(table)
            continue
        cols = [c for c in json.loads(schema_path.read_text(encoding="utf-8")) if c["is_text"]]
        try:
            cn_rows = load_rows(cn_dir / info["Name"], table)
            gl_rows = load_rows(gl_by_table[table], table)
        except Exception as exc:  # noqa: BLE001
            errors.append((table, f"{type(exc).__name__}: {exc}"))
            continue
        if not cn_rows or not gl_rows:
            continue
        cn_w = len(next(iter(cn_rows.values())).items)
        gl_w = len(next(iter(gl_rows.values())).items)
        if cn_w != gl_w:
            skipped.append(f"{table}(cols {cn_w}!={gl_w})")
            continue

        lines = ["key\ten\tjp\tcn\tstatus\tsource\tnote"]
        t_trans = t_sus = t_untrans = 0
        for rid, gl_row in gl_rows.items():
            cn_row = cn_rows.get(rid)
            if cn_row is None:
                continue
            for col in cols:
                idx = col["index"]
                if idx >= gl_w:
                    continue
                en = lwmaster.to_py(gl_row.items[idx])
                zh = lwmaster.to_py(cn_row.items[idx])
                if not isinstance(en, str) or not isinstance(zh, str) or not zh:
                    continue
                key = f"master:{table}:{rid}:{idx}"
                if zh == en:
                    status = "untranslated"
                    t_untrans += 1
                elif KANA.search(zh):
                    status = "suspect"
                    t_sus += 1
                else:
                    status = "translated"
                    t_trans += 1
                if status == "translated" and key in v152 and v152[key] != zh:
                    conflicts.append((key, en, zh, v152[key]))
                lines.append("\t".join(esc(v) for v in [key, en.replace("\r\n", "\n"), "",
                                                         zh.replace("\r\n", "\n"), status, "cn_inherit",
                                                         col["name"]]))
        if len(lines) > 1:
            (out / f"{table}.tsv").write_text("\n".join(lines) + "\n", encoding="utf-8")
        total += len(lines) - 1
        translated += t_trans
        suspect += t_sus
        untranslated += t_untrans
        stats.append((table, len(gl_rows), t_trans, t_sus, t_untrans))

    rep = ["# 国服对齐报告（T1.6）", "",
           f"- 国服缓存：`{cn_dir}`（{len(cn_cat['AssetInfos'])} 张主表）",
           f"- GL 基线：`{gl_dir}`",
           f"- 产出表数：{len(stats)}  跳过：{len(skipped)}  失败：{len(errors)}", "",
           f"合计对齐行：{total}；translated {translated}；suspect {suspect}；untranslated {untranslated}。", "",
           "| 表 | GL 行 | 已译 | 可疑 | 未译 |", "| --- | --- | --- | --- | --- |"]
    rep += [f"| {t} | {r} | {a} | {b} | {c} |" for t, r, a, b, c in stats]
    rep += ["", "## 跳过（缺 schema 或列数不一致）", ""] + [f"- {s}" for s in skipped]
    if errors:
        rep += ["", "## 失败", ""] + [f"- {t}: {e}" for t, e in errors]
    if conflicts:
        sample = conflicts[:50]
        rep += ["", f"## 与 v1.5.2 译法不同的格（共 {len(conflicts)}，示例 {len(sample)}）", "",
                "| key | en | cn_inherit | v152 |", "| --- | --- | --- | --- |"]
        rep += [f"| {k} | {en[:40]} | {cn[:40]} | {v[:40]} |" for k, en, cn, v in sample]
    Path(args.report).write_text("\n".join(rep) + "\n", encoding="utf-8")
    print(json.dumps({"tables": len(stats), "rows": total, "translated": translated,
                      "suspect": suspect, "conflicts": len(conflicts),
                      "skipped": len(skipped), "errors": len(errors)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
