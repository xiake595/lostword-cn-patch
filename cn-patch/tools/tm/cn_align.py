"""T1.6 国服对齐（R1/R2/R3 修正版）。

- R2：只处理 schema 里 `translatable=true` 的列；
- R1：对每一行比较两服的"非文案列"（is_text=false 的数值/枚举/id 列），
  相同率 < 80% 判为跨服行内容不一致：该行不继承，标 `misaligned`；
  整表相同率 < 10% 的表整表不继承（GachaMaster / HomeBannerMaster / LoadingSettingMaster 等）；
- 清单写 `tm/reports/id-content-mismatch.tsv`（table, row, same_rate）；
- 同时列出 v1.5.2 里落在这些行上的已译格（`tm/reports/v152-id-mismatch.tsv`）。
"""
import argparse
import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
_WORK_DEFAULT = REPO.parent / "work"
try:  # 本机配置优先（tools/tlw.local.json），缺省回落到仓库旁的 work/
    sys.path.insert(0, str(REPO / "tools"))
    import tlwconfig  # noqa: E402
    WORK = Path(tlwconfig.config.get("paths", {}).get("work") or _WORK_DEFAULT)
except Exception:  # noqa: BLE001
    WORK = _WORK_DEFAULT
BASE = WORK / "baseline-1.58.0"
sys.path.insert(0, str(REPO / "cn-patch" / "tools" / "master"))
sys.path.insert(0, str(REPO / "cn-patch" / "tools" / "tm"))
import lwmaster  # noqa: E402
from tmlib import esc, prune_tsv, read_tsv  # noqa: E402

KANA = re.compile(r"[\u3040-\u3096\u3099-\u309a\u309d-\u30fa\u30fd-\u30fe]")
# F6: 国服层的值必须含汉字或假名才是译文；键名（APP_...）、"-" 占位、国服自己的英文写法
# 都不是译文（写进游戏会抹掉国际服说明或显示键名）。
CJK = re.compile(r"[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff]")
ROW_OK = 0.80
TABLE_OK = 0.10


def load_rows(path: Path, table: str):
    return lwmaster.load_master(path.read_bytes(), name=table).rows()


def row_same_rate(gl_items, cn_items, idxs) -> float | None:
    if not idxs:
        return None
    same = 0
    for i in idxs:
        a = lwmaster.to_py(gl_items[i]) if i < len(gl_items) else None
        b = lwmaster.to_py(cn_items[i]) if i < len(cn_items) else None
        if a == b:
            same += 1
    return same / len(idxs)


def cell_status(bad_row: bool, zh: str, en: str) -> str:
    """F6: 只有含汉字/假名的值才算译文；键名、`-`、全角问号、数字是国服层的非译文。"""
    if bad_row:
        return "misaligned"
    if zh == en:
        return "untranslated"
    if KANA.search(zh):
        return "suspect"
    if not CJK.search(zh):
        return "cn_nontext"
    return "translated"


def main() -> None:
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

    v152 = {}
    for tsv in Path(args.v152).glob("*.tsv"):
        for parts in read_tsv(tsv):
            if len(parts) >= 7 and parts[3]:
                v152[parts[0]] = (parts[3], parts[4])

    stats, skipped, errors, conflicts = [], [], [], []
    produced: set[str] = set()
    mismatch_rows = []      # (table, rid, same_rate)
    v152_affected = []      # (table, rid, col, v152 value)
    total = translated = suspect = untranslated = misaligned = missing_total = cn_nontext = 0
    for info in cn_cat["AssetInfos"]:
        table = info["AssetPaths"][0].rsplit("/", 1)[1][:-6]
        schema_path = schema_dir / f"{table}.json"
        if not schema_path.exists() or table not in gl_by_table:
            skipped.append(table)
            continue
        cols = json.loads(schema_path.read_text(encoding="utf-8"))
        text_cols = [c for c in cols if c.get("translatable")]
        if not text_cols:
            skipped.append(table + "(no translatable column)")
            continue
        # R1: 非文案列 = 所有 translatable=false 的列（数值、枚举、日期、文件名、JSON 参数）
        id_cols = [c["index"] for c in cols if not c.get("translatable")]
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

        rates = {}
        missing_rows = []
        text_idx = [c["index"] for c in text_cols]
        for rid, gl_row in gl_rows.items():
            cn_row = cn_rows.get(rid)
            if cn_row is None:
                if any(isinstance(lwmaster.to_py(gl_row.items[i]), str) and lwmaster.to_py(gl_row.items[i])
                       for i in text_idx if i < len(gl_row.items)):
                    missing_rows.append(rid)
                continue
            r = row_same_rate(gl_row.items, cn_row.items, id_cols)
            if r is not None:
                rates[rid] = r
        misaligned_rids = {rid for rid, r in rates.items() if r < ROW_OK}
        table_rate = (len(rates) - len(misaligned_rids)) / len(rates) if rates else 1.0
        inherit_table = not rates or table_rate >= TABLE_OK

        for rid in sorted(misaligned_rids):
            mismatch_rows.append((table, rid, round(rates[rid], 3), "low_rate"))

        lines = ["key\ten\tjp\tcn\tstatus\tsource\tnote"]
        t_trans = t_sus = t_untrans = t_mis = t_nontext = 0
        for rid, gl_row in gl_rows.items():
            cn_row = cn_rows.get(rid)
            if cn_row is None:
                continue
            bad_row = rid in misaligned_rids or rid in missing_rows or not inherit_table
            for col in text_cols:
                idx = col["index"]
                if idx >= gl_w:
                    continue
                en = lwmaster.to_py(gl_row.items[idx])
                zh = lwmaster.to_py(cn_row.items[idx])
                if not isinstance(en, str) or not isinstance(zh, str) or not zh:
                    continue
                key = f"master:{table}:{rid}:{idx}"
                status = cell_status(bad_row, zh, en)
                if status == "misaligned":
                    t_mis += 1
                elif status == "untranslated":
                    t_untrans += 1
                elif status == "suspect":
                    t_sus += 1
                elif status == "cn_nontext":
                    t_nontext += 1
                else:
                    t_trans += 1
                if status == "translated" and key in v152 and v152[key][0] != zh:
                    conflicts.append((key, en, zh, v152[key][0]))
                if bad_row and key in v152 and v152[key][1] == "translated":
                    v152_affected.append((table, rid, idx, v152[key][0]))
                if status == "misaligned" and key in v152:
                    pass
                lines.append("\t".join(esc(v) for v in [
                    key, en.replace("\r\n", "\n"), "", zh.replace("\r\n", "\n"), status, "cn_inherit", col["name"],
                ]))
        if len(lines) > 1:
            (out / f"{table}.tsv").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
            produced.add(f"{table}.tsv")
        total += len(lines) - 1
        translated += t_trans
        suspect += t_sus
        untranslated += t_untrans
        misaligned += t_mis
        cn_nontext += t_nontext
        missing_total += len(missing_rows)
        stats.append({"table": table, "row_rate": round(table_rate, 3), "inherit": inherit_table,
                      "bad_rows": len(misaligned_rids), "total": len(lines) - 1,
                      "translated": t_trans, "untranslated": t_untrans, "suspect": t_sus,
                      "misaligned": t_mis, "cn_nontext": t_nontext})

    # 清单与报告
    pruned = prune_tsv(out, produced)  # F1：不再产出的表删掉，避免旧状态被 T2 读进去
    reports = Path(args.report).parent
    reports.mkdir(parents=True, exist_ok=True)
    with (reports / "id-content-mismatch.tsv").open("w", encoding="utf-8", newline="\n") as fh:
        fh.write("table\trow\tsame_rate\tflag\n")
        for t, rid, r, flag in mismatch_rows:
            fh.write(f"{t}\t{rid}\t{r}\t{flag}\n")
    with (reports / "v152-id-mismatch.tsv").open("w", encoding="utf-8", newline="\n") as fh:
        fh.write("table\trow\tcol\tvalue\n")
        for t, rid, idx, v in v152_affected:
            fh.write(f"{t}\t{rid}\t{idx}\t{v}\n")

    rep = ["# 国服对齐报告（T1.6，R1/R2 修正版）", "",
           f"- 国服缓存：`{args.cn}`（{len(cn_cat['AssetInfos'])} 张主表）",
           f"- GL 基线：`{gl_dir}`", f"- schema：`{schema_dir}`",
           f"- 产出表数：{len(stats)}  跳过：{len(skipped)}  失败：{len(errors)}  清理旧文件：{len(pruned)}",
           f"- 判据：同 id 行的非文案列（数值/枚举/id）相同率 < {ROW_OK:.0%} 判跨服不一致；整表 < {TABLE_OK:.0%} 整表不继承。",
           "",
           f"合计对齐行：{total}；translated {translated}；suspect {suspect}；untranslated {untranslated}；misaligned {misaligned}；cn_nontext {cn_nontext}（国服非译文，F6）。",
           f"跨服不一致行（同 id 非文案列相同率 < 80%）：{len(mismatch_rows)}；CN 缺行（版本差，不继承）：{missing_total}；v1.5.2 落在不一致行上的已译格：{len(v152_affected)}。",
           "", "## 整表不继承", "",
           "| 表 | 行一致率 | 不一致行 |", "| --- | --- | --- |"]
    rep += [f"| {s['table']} | {s['row_rate']:.1%} | {s['bad_rows']} |"
            for s in sorted(stats, key=lambda s: s["row_rate"]) if not s["inherit"]]
    rep += ["", "## 全部分表", "",
            "| 表 | 行一致率 | 继承 | 不一致行 | 已译 | 未译 | 可疑 | 跨服标 | 国服非译文 |",
            "| --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    rep += [f"| {s['table']} | {s['row_rate']:.1%} | {'是' if s['inherit'] else '否'} | {s['bad_rows']} | "
            f"{s['translated']} | {s['untranslated']} | {s['suspect']} | {s['misaligned']} | {s['cn_nontext']} |" for s in stats]
    if skipped:
        rep += ["", "## 跳过", ""] + [f"- {s}" for s in skipped]
    if errors:
        rep += ["", "## 失败", ""] + [f"- {t}: {e}" for t, e in errors]
    Path(args.report).write_text("\n".join(rep) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({"tables": len(stats), "rows": total, "translated": translated,
                      "suspect": suspect, "untranslated": untranslated, "misaligned": misaligned,
                      "cn_nontext": cn_nontext,
                      "mismatch_rows": len(mismatch_rows), "v152_affected": len(v152_affected),
                      "conflicts": len(conflicts), "skipped": len(skipped), "errors": len(errors),
                      "pruned": len(pruned)},
                     ensure_ascii=False))


if __name__ == "__main__":
    main()
