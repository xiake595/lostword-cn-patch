"""T1.2 主表 TM：从 v1.5.2 的 79 张汉化主表反抽，按 schema 的 `translatable` 列抽取。

统计口径（R3 修正）：
- cells         ：参与抽取的可译格总数
- translated    ：有中文且不等于英文
- untranslated  ：中文==英文（或中文为空但英文非空）
- new           ：v1.5.2 该格没有中文（含官方英文本身为空的情况）
- new_empty_en  ：new 里官方英文为空（不需要翻译）
- new_real      ：new 里官方英文非空（真正待翻译）
- suspect       ：中文里残留真假名（不含「・」「ー」）
- mt_pool       ：untranslated 里英文含单词的格（机翻池上限）
- gb2312_bad    ：中文含 GB2312 不能编码的汉字（日文字形残留）
"""
import json
import re
import sys
import zipfile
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
sys.path.insert(0, str(REPO / "tools"))
import lwmaster  # noqa: E402
from tmlib import esc, prune_tsv  # noqa: E402

REPO = Path(__file__).resolve().parents[3]
_WORK_DEFAULT = REPO.parent / "work"
try:  # 本机配置优先（tools/tlw.local.json），缺省回落到仓库旁的 work/
    sys.path.insert(0, str(REPO / "tools"))
    import tlwconfig  # noqa: E402
    WORK = Path(tlwconfig.config.get("paths", {}).get("work") or _WORK_DEFAULT)
except Exception:  # noqa: BLE001
    WORK = _WORK_DEFAULT

PACK = REPO / "integrated" / "assets" / "lwlocal.zip"
BASE = WORK / "baseline-1.58.0"
CACHE = BASE / "cache"
CATALOG = CACHE / "6d7c73da9f77e827b76d4bf384bb509b"
SCHEMA = REPO / "cn-patch" / "schema" / "1.58.0"
OUT = REPO / "tm" / "master"
REPORT = REPO / "tm" / "reports" / "master-tm-report.md"

# R3: 「・」(U+30FB) 与「ー」(U+30FC) 不算假名残留
KANA = re.compile(r"[\u3040-\u3096\u3099-\u309a\u309d-\u30fa\u30fd-\u30fe]")
WORD = re.compile(r"[A-Za-z]{2,}")
GB_BAD = re.compile(r"[^\x00-\x7f]")


def is_kana(s: str) -> bool:
    return bool(KANA.search(s))


def gb_bad_exempt(en: str) -> bool:
    """EN 官方原文本身就是 CJK/日文 -> 该列不是英文文案，不做 GB 检查。"""
    return any(0x3040 <= ord(ch) <= 0x9fff for ch in en)


def gb_bad(s: str) -> bool:
    for ch in s:
        if ord(ch) < 0x80 or not (0x4E00 <= ord(ch) <= 0x9FFF):
            continue
        try:
            ch.encode("gb2312")
        except UnicodeEncodeError:
            return True
    return False


def norm_text(s: str) -> str:
    return s.replace("\r\n", "\n").replace("\r", "\n")


def main() -> None:
    cat = json.loads(CATALOG.read_text(encoding="utf-8"))
    base_by_table = {}
    for info in cat["AssetInfos"]:
        table = info["AssetPaths"][0].rsplit("/", 1)[1][: -len(".bytes")]
        base_by_table[table] = CACHE / info["Name"]

    zipf = zipfile.ZipFile(PACK)
    pack_files = {n.rsplit("/", 1)[1]: n for n in zipf.namelist() if n.startswith("lwlocal/master/")}

    OUT.mkdir(parents=True, exist_ok=True)
    REPORT.parent.mkdir(parents=True, exist_ok=True)

    stats = []
    gb_rows = []
    produced: set[str] = set()
    for table, base_path in sorted(base_by_table.items()):
        pack_name = pack_files.get(base_path.name)
        schema_path = SCHEMA / f"{table}.json"
        if not pack_name or not schema_path.exists():
            continue
        cols = {c["index"]: c for c in json.loads(schema_path.read_text(encoding="utf-8"))}
        try:
            base_rows = lwmaster.load_master(base_path.read_bytes(), name=table).rows()
            cn_rows = lwmaster.load_master(zipf.read(pack_name), name=table).rows()
        except Exception as exc:  # noqa: BLE001
            stats.append({"table": table, "error": f"{type(exc).__name__}: {exc}"})
            continue

        translated = untranslated = new = new_empty = new_real = suspect = mt_pool = bad = 0
        lines = ["key\ten\tjp\tcn\tstatus\tsource\tnote"]
        for rid, row in base_rows.items():
            cn = cn_rows.get(rid)
            for idx, col in cols.items():
                if not col.get("translatable"):
                    continue
                en = lwmaster.to_py(row.items[idx]) if idx < len(row.items) else ""
                zh = lwmaster.to_py(cn.items[idx]) if cn is not None and idx < len(cn.items) else ""
                if not isinstance(en, str):
                    continue
                key = f"master:{table}:{rid}:{idx}"
                if not zh:
                    # F5：status 里直接区分官方英文空 / 真有英文待译，机翻批次不用再判断
                    if not en.strip():
                        status = "new_empty"
                        new_empty += 1
                    else:
                        status = "new_real"
                        new_real += 1
                    new += 1
                elif zh == en:
                    status = "untranslated"
                    untranslated += 1
                    if WORD.search(en):
                        mt_pool += 1
                elif is_kana(zh):
                    status = "suspect"
                    suspect += 1
                else:
                    status = "translated"
                    translated += 1
                note = col["name"]
                if status == "suspect":
                    note += "; 国服残留假名"
                # R4：只有官方英文是英文时，中文里的日文字形才算残留（EN 本身是日文的列不译）
                if isinstance(zh, str) and zh and not is_kana(en) and not gb_bad_exempt(en) and gb_bad(zh):
                    bad += 1
                    note += "; 日文字形(非GB2312)"
                    gb_rows.append((table, rid, idx, col["name"], norm_text(en), norm_text(zh)))
                if status == "untranslated" and WORD.search(en):
                    note += "; 待机翻"
                elif status == "new_empty":
                    note += "; 官方英文为空"
                elif status == "new_real":
                    note += "; 待翻译"
                lines.append("\t".join(esc(v) for v in [
                    key, norm_text(en), "", norm_text(zh) if isinstance(zh, str) else "", status, "v152", note,
                ]))
        # 仅国服有的行
        for rid in cn_rows.keys() - base_rows.keys():
            for idx, col in cols.items():
                if not col.get("translatable"):
                    continue
                zh = lwmaster.to_py(cn_rows[rid].items[idx]) if idx < len(cn_rows[rid].items) else ""
                if isinstance(zh, str) and zh:
                    lines.append("\t".join(esc(v) for v in [
                        f"master:{table}:{rid}:{idx}", "", "", norm_text(zh), "new_cn_only", "v152", "仅国服有这一行",
                    ]))
        (OUT / f"{table}.tsv").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
        produced.add(f"{table}.tsv")
        stats.append({"table": table, "rows": len(base_rows), "cells": len(lines) - 1,
                      "translated": translated, "untranslated": untranslated, "new": new,
                      "new_empty": new_empty, "new_real": new_real, "suspect": suspect,
                      "mt_pool": mt_pool, "gb_bad": bad})

    pruned = prune_tsv(OUT, produced)  # F1：本次没有产出的旧 TSV 删掉
    lint = REPO / "tm" / "reports" / "gb2312-lint.tsv"
    with lint.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write("table\trow\tcol_index\tcolumn\ten\tcn\n")
        for t, rid, idx, cname, en, zh in gb_rows:
            fh.write(f"{t}\t{rid}\t{idx}\t{cname}\t{en}\t{zh}\n")

    ok = [s for s in stats if "error" not in s]
    err = [s for s in stats if "error" in s]
    keys = ("cells", "translated", "untranslated", "new", "new_empty", "new_real", "suspect", "mt_pool", "gb_bad")
    tot = {k: sum(s[k] for s in ok) for k in keys}
    rep = ["# 主表 TM 报告（T1.2，R2/R3 修正版）", "",
           f"- 汉化数据包：`{PACK}`", f"- 官方基线：`{BASE}`", f"- schema：`{SCHEMA}`",
           "- 只抽取 `translatable=true` 的列（R2）；status 直接区分 `new_empty`（官方英文为空）与 `new_real`（真正待译）（F5）；假名判定排除「・」「ー」。",
           f"- 产出表数：{len(ok)}  失败：{len(err)}  清理旧文件：{len(pruned)}", "",
           "## 汇总", "",
           "| 指标 | 数值 |", "| --- | --- |"]
    rep += [f"| {label} | {tot[k]} |" for k, label in [
        ("cells", "可译格总数"), ("translated", "已译"), ("untranslated", "未译（同英文/中文空）"),
        ("new", "无中文（new）"), ("new_empty", "  其中官方英文为空"), ("new_real", "  其中真正待译"),
        ("suspect", "疑似假名残留"), ("mt_pool", "机翻池（未译且英文含单词）"), ("gb_bad", "日文字形（GB2312 外）"),
    ]]
    rep += ["", "## 分表", "",
            "| 表 | 行 | 可译格 | 已译 | 未译 | new | new实译 | 可疑 | 机翻池 | 日文字形 |",
            "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    rep += [f"| {s['table']} | {s['rows']} | {s['cells']} | {s['translated']} | {s['untranslated']} | "
            f"{s['new']} | {s['new_real']} | {s['suspect']} | {s['mt_pool']} | {s['gb_bad']} |" for s in ok]
    if err:
        rep += ["", "## 失败", ""] + [f"- {s['table']}: {s['error']}" for s in err]
    REPORT.write_text("\n".join(rep) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({"tables": len(ok), "errors": len(err), "pruned": len(pruned), **tot}, ensure_ascii=False))


if __name__ == "__main__":
    main()
