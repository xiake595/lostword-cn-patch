import json, pathlib, subprocess, sys
sys.path.insert(0, str(pathlib.Path(r"D:\Codex_Project\Lostword\repository\cn-patch\tools\master")))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import lwmaster
from tmlib import esc

REPO = pathlib.Path(r"D:\Codex_Project\Lostword\repository")
PACK = REPO / "integrated" / "assets" / "lwlocal.zip"
BASE = pathlib.Path(r"D:\Codex_Project\Lostword\work\baseline-1.58.0")
CACHE = BASE / "cache"
CATALOG = CACHE / "6d7c73da9f77e827b76d4bf384bb509b"
SCHEMA = REPO / "cn-patch" / "schema" / "1.58.0"
OUT = REPO / "tm" / "master"
REPORT = REPO / "tm" / "reports" / "master-tm-report.md"

import zipfile

cat = json.loads(CATALOG.read_text(encoding="utf-8"))
base_by_table = {}
for info in cat["AssetInfos"]:
    table = info["AssetPaths"][0].rsplit("/", 1)[1][: -len(".bytes")]
    base_by_table[table] = CACHE / info["Name"]

zipf = zipfile.ZipFile(PACK)
pack_files = {n.rsplit("/", 1)[1]: n for n in zipf.namelist() if n.startswith("lwlocal/master/")}

OUT.mkdir(parents=True, exist_ok=True)
REPORT.parent.mkdir(parents=True, exist_ok=True)

import re

def is_kana(s: str) -> bool:
    return bool(re.search(r"[\u3040-\u30ff]", s))

def norm_text(s: str) -> str:
    return s.replace("\r\n", "\n").replace("\r", "\n")

stats = []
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

    translated = suspect = new = 0
    lines = ["key\ten\tjp\tcn\tstatus\tsource\tnote"]
    for rid, row in base_rows.items():
        cn = cn_rows.get(rid)
        for idx, col in cols.items():
            if not col["is_text"]:
                continue
            en = lwmaster.to_py(row.items[idx]) if idx < len(row.items) else ""
            zh = lwmaster.to_py(cn.items[idx]) if cn is not None and idx < len(cn.items) else ""
            if not isinstance(en, str):
                continue
            key = f"master:{table}:{rid}:{idx}"
            if not zh:
                status = "new"
                new += 1
            elif zh == en:
                status = "untranslated"
            elif is_kana(zh):
                status = "suspect"
                suspect += 1
            else:
                status = "translated"
                translated += 1
            note = col["name"]
            if status == "suspect":
                note += "; 国服残留假名"
            lines.append("\t".join(esc(v) for v in [key, norm_text(en), "", norm_text(zh) if isinstance(zh, str) else "", status, "v152", note]))
    # rows present only in CN
    for rid in cn_rows.keys() - base_rows.keys():
        for idx, col in cols.items():
            if not col["is_text"]:
                continue
            zh = lwmaster.to_py(cn_rows[rid].items[idx]) if idx < len(cn_rows[rid].items) else ""
            if isinstance(zh, str) and zh:
                lines.append("\t".join(esc(v) for v in [f"master:{table}:{rid}:{idx}", "", "", norm_text(zh), "new", "v152", "仅国服有这一行"]))
    (OUT / f"{table}.tsv").write_text("\n".join(lines) + "\n", encoding="utf-8")
    stats.append({"table": table, "rows": len(base_rows), "translated": translated,
                  "new": new, "suspect": suspect, "cells": len(lines) - 1})

ok = [s for s in stats if "error" not in s]
err = [s for s in stats if "error" in s]
rep = ["# 主表 TM 报告（T1.2）", "",
       f"- 汉化数据包：`{PACK}`", f"- 官方基线：`{BASE}`", f"- schema：`{SCHEMA}`",
       f"- 产出表数：{len(ok)}  失败：{len(err)}", "",
       "| 表 | 行 | 已译格 | 新增格 | 可疑格 | TM 行 |", "| --- | --- | --- | --- | --- | --- |"]
rep += [f"| {s['table']} | {s['rows']} | {s['translated']} | {s['new']} | {s['suspect']} | {s['cells']} |" for s in ok]
if err:
    rep += ["", "## 失败", ""]
    rep += [f"- {s['table']}: {s['error']}" for s in err]
tot = {k: sum(s[k] for s in ok) for k in ("translated", "new", "suspect", "cells")}
rep += ["", f"合计 TM 行：{tot['cells']}；已译 {tot['translated']}；新增 {tot['new']}；可疑 {tot['suspect']}。"]
REPORT.write_text("\n".join(rep) + "\n", encoding="utf-8")
print(json.dumps({"tables": len(ok), "errors": len(err), **tot}, ensure_ascii=False))
