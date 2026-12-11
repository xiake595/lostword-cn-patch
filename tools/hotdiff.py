"""T3.2 热更新监测：对比游戏主表/资源清单与基线，列出变了什么、哪些译文受影响。

背景：官方每次开服维护可能只热更数据（不换 APK）。已汉化的主表和资源包如果被官方覆盖，
要么译文丢失，要么旧译文被套到新结构上（黑屏/错位）。所以维护后先跑这条命令。

用法（MuMu 已连 adb，adb root 可用）：

    python tools/hotdiff.py pull --serial 127.0.0.1:16384
    python tools/hotdiff.py report

    # 或直接给目录（缓存里必须有 6d7c73da… 主表清单、9f2167e4… 资源清单）
    python tools/hotdiff.py report --cache D:\\path\\to\\files\\cache

输出：
* 控制台：变化数量 + 表名/资源路径样例 + 受影响译文格数；
* `out/hotdiff/<tag>/changed-masters.tsv`、`changed-assets.tsv`、`summary.json`；
* 退出码：0 无变化；2 有变化（便于脚本串到 T2.3 重跑）。
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

CAT_MASTER = "6d7c73da9f77e827b76d4bf384bb509b"
CAT_ASSET = "9f2167e43b009c7023ae5c713301ab94"
DEFAULT_PKG = "jp.goodsmile.touhoulostwordglobal_android"

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "cn-patch" / "tools" / "master"))
try:
    import lwmaster  # noqa: E402
except Exception:  # noqa: BLE001
    lwmaster = None


def adb(serial: str, *args: str) -> str:
    exe = "adb"
    cfg = REPO / "tlw.local.json"
    if cfg.exists():
        exe = json.loads(cfg.read_text(encoding="utf-8")).get("adb") or exe
    cmd = [exe] + (["-s", serial] if serial else []) + list(args)
    out = subprocess.run(cmd, capture_output=True, text=True)
    if out.returncode != 0:
        raise SystemExit(f"adb 失败: {' '.join(cmd)}\n{out.stderr}")
    return out.stdout


def pull(serial: str, pkg: str, dest: Path) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    for name in (CAT_MASTER, CAT_ASSET):
        adb(serial, "pull", f"/data/data/{pkg}/files/cache/{name}", str(dest / name))
    print(f"pulled catalogs -> {dest}")


def load_catalog(path: Path) -> dict:
    doc = json.loads(path.read_text(encoding="utf-8"))
    return doc if isinstance(doc, dict) else {"AssetInfos": doc}


def table_name(info: dict) -> str:
    path = (info.get("AssetPaths") or [""])[0]
    base = path.rsplit("/", 1)[-1]
    return base[:-6] if base.endswith(".bytes") else base


def master_map(cat: dict) -> dict[str, dict]:
    return {table_name(i): i for i in cat.get("AssetInfos", [])}


def asset_map(cat: dict) -> dict[str, dict]:
    # 用资源路径做键：名字（Name）本身就是内容哈希，热更后会变，不能当身份。
    out = {}
    for i in cat.get("AssetInfos", []):
        path = (i.get("AssetPaths") or [""])[0]
        if path:
            out[path] = i
    return out


def tm_translated_by_table(tm: Path) -> dict[str, dict[tuple[str, int], str]]:
    """table -> {(row, col): status}，只收主表层。"""
    out: dict[str, dict[tuple[str, int], str]] = {}
    for p in (tm / "master").glob("*.tsv"):
        table = p.stem
        cells: dict[tuple[str, int], str] = {}
        for line in p.read_text(encoding="utf-8").splitlines()[1:]:
            q = line.split("\t")
            if len(q) < 5:
                continue
            parts = q[0].split(":")
            if len(parts) != 4:
                continue
            cells[(parts[2], int(parts[3]))] = q[4]
        out[table] = cells
    return out


def schema_translatable(table: str) -> set[int]:
    p = REPO / "cn-patch" / "schema" / "1.58.0" / f"{table}.json"
    if not p.exists():
        return set()
    try:
        cols = json.loads(p.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return set()
    return {int(c["index"]) for c in cols if c.get("translatable") and "index" in c}


def compare_master_content(serial: str, pkg: str, cache_out: Path, baseline: Path,
                           old_m: dict, new_m: dict, changed: dict[str, tuple],
                           tm: Path) -> dict:
    """逐表拉新文件、解密、按 (row, col) 比对，算真正受影响的译文格数。"""
    if lwmaster is None:
        return {"error": "lwmaster 不可用"}
    cache_out.mkdir(parents=True, exist_ok=True)
    tm_cells = tm_translated_by_table(tm)
    detail = {}
    cands: list[tuple] = []
    for table in sorted(changed):
        old_name = old_m[table]["Name"]
        new_name = new_m[table]["Name"]
        new_file = cache_out / new_name
        if not new_file.exists():
            adb(serial, "pull", f"/data/data/{pkg}/files/cache/{new_name}", str(new_file))
        try:
            a = lwmaster.load_master((baseline / old_name).read_bytes(), name=table).rows()
            b = lwmaster.load_master(new_file.read_bytes(), name=table).rows()
        except Exception as exc:  # noqa: BLE001
            detail[table] = {"error": f"{type(exc).__name__}: {exc}"}
            continue
        added = set(b) - set(a)
        removed = set(a) - set(b)
        cells: set[tuple[str, int]] = set()
        for rid in set(a) & set(b):
            ra, rb = a[rid].items, b[rid].items
            for idx in range(max(len(ra), len(rb))):
                va = lwmaster.to_py(ra[idx]) if idx < len(ra) else None
                vb = lwmaster.to_py(rb[idx]) if idx < len(rb) else None
                if va != vb:
                    cells.add((rid, idx))
        old_cells = tm_cells.get(table, {})
        hit = [k for k in cells if k in old_cells]
        tr = schema_translatable(table)
        added_tr = sum(1 for rid in added if tr and len(b[rid].items) > 0)
        added_cells_tr = sum(1 for rid in added for idx in tr if idx < len(b[rid].items))
        changed_tr = sum(1 for (_rid, idx) in cells if tr and idx in tr)
        detail[table] = {
            "rows_added": len(added), "rows_removed": len(removed),
            "cells_changed": len(cells),
            "changed_translatable_cells": changed_tr,
            "added_translatable_cells": added_cells_tr,
            "tm_translated_affected": sum(1 for k in hit if old_cells[k] == "translated"),
            "tm_other_affected": sum(1 for k in hit if old_cells[k] != "translated"),
        }
        for rid in added:
            row = b[rid].items
            for idx in sorted(tr):
                if idx < len(row):
                    cands.append((table, rid, idx, "", lwmaster.to_py(row[idx]), "new_row"))
        for rid, idx in sorted(cells):
            if idx in tr:
                va = lwmaster.to_py(a[rid].items[idx]) if idx < len(a[rid].items) else ""
                vb = lwmaster.to_py(b[rid].items[idx]) if idx < len(b[rid].items) else ""
                cands.append((table, rid, idx, va, vb, "changed"))
    return {"tables": detail, "candidates": cands}


def tm_impact(tm: Path, changed_tables: set[str], changed_bundles: set[str]) -> dict:
    """统计受影响译文：主表按表名，资源包按 tm/ui/<bundle>.tsv 与剧情 note 里的 bundle hash。"""
    per_table: Counter = Counter()
    for table in sorted(changed_tables):
        p = tm / "master" / f"{table}.tsv"
        if not p.exists():
            per_table[table] = -1
            continue
        n = 0
        for line in p.read_text(encoding="utf-8").splitlines()[1:]:
            q = line.split("\t")
            if len(q) > 4 and q[4] == "translated":
                n += 1
        per_table[table] = n

    ui_cells = 0
    ui_files = 0
    for name in changed_bundles:
        p = tm / "ui" / f"{name}.tsv"
        if not p.exists():
            continue
        ui_files += 1
        for line in p.read_text(encoding="utf-8").splitlines()[1:]:
            q = line.split("\t")
            if len(q) > 4 and q[4] == "translated":
                ui_cells += 1

    story_cells = 0
    if changed_bundles:
        for p in (tm / "story").glob("*.tsv"):
            for line in p.read_text(encoding="utf-8").splitlines()[1:]:
                q = line.split("\t")
                if len(q) > 4 and q[4] == "translated" and any(b in line for b in changed_bundles):
                    story_cells += 1
    return {"masters": dict(per_table), "ui_files": ui_files, "ui_cells": ui_cells,
            "story_cells": story_cells}


def report(cache: Path, baseline: Path, tm: Path, out: Path, tag: str,
           serial: str | None = None, pkg: str = DEFAULT_PKG) -> int:
    old_m = master_map(load_catalog(baseline / CAT_MASTER))
    new_m = master_map(load_catalog(cache / CAT_MASTER))
    old_a = asset_map(load_catalog(baseline / CAT_ASSET))
    new_a = asset_map(load_catalog(cache / CAT_ASSET))

    m_changed = {t: (old_m[t].get("Hash"), old_m[t].get("Size"), new_m[t].get("Hash"), new_m[t].get("Size"))
                 for t in old_m.keys() & new_m.keys()
                 if old_m[t].get("Hash") != new_m[t].get("Hash") or old_m[t].get("Size") != new_m[t].get("Size")}
    m_added = sorted(new_m.keys() - old_m.keys())
    m_removed = sorted(old_m.keys() - new_m.keys())

    a_changed = {p: (old_a[p].get("Name"), new_a[p].get("Name"), old_a[p].get("Size"), new_a[p].get("Size"))
                 for p in old_a.keys() & new_a.keys() if old_a[p].get("Name") != new_a[p].get("Name")}
    a_added = sorted(new_a.keys() - old_a.keys())
    a_removed = sorted(old_a.keys() - new_a.keys())

    changed_bundles = {v[0] for v in a_changed.values()} | {new_a[p]["Name"] for p in a_added if p in new_a}
    content = {}
    if serial and m_changed:
        content = compare_master_content(serial, pkg, out / "cache", baseline,
                                         old_m, new_m, m_changed, tm) or {}
    ct = content.get("tables", {})
    cands = content.get("candidates", [])
    if cands:
        with (out / "tm-candidates.tsv").open("w", encoding="utf-8", newline="\n") as fh:
            fh.write("table\trow_id\tcol\told\tnew\treason\n")
            for c in cands:
                fh.write("\t".join(str(x) for x in c) + "\n")
    impact = tm_impact(tm, set(m_changed) | set(m_added), changed_bundles)

    out.mkdir(parents=True, exist_ok=True)
    with (out / "changed-masters.tsv").open("w", encoding="utf-8", newline="\n") as fh:
        fh.write("table\told_hash\tnew_hash\told_size\tnew_size\ttm_translated"
                 "\trows_added\trows_removed\tcells_changed\tchanged_translatable_cells"
                 "\tadded_translatable_cells\ttm_translated_affected\n")
        for t in sorted(m_changed):
            h0, s0, h1, s1 = m_changed[t]
            c = ct.get(t) or {}
            fh.write(f"{t}\t{h0}\t{h1}\t{s0}\t{s1}\t{impact['masters'].get(t, 0)}\t"
                     f"{c.get('rows_added', '')}\t{c.get('rows_removed', '')}\t"
                     f"{c.get('cells_changed', '')}\t{c.get('changed_translatable_cells', '')}\t"
                     f"{c.get('added_translatable_cells', '')}\t"
                     f"{c.get('tm_translated_affected', '')}\n")
        for t in m_added:
            fh.write(f"{t}\t-\t{new_m[t].get('Hash')}\t-\t{new_m[t].get('Size')}\tnew\n")
        for t in m_removed:
            fh.write(f"{t}\t{old_m[t].get('Hash')}\t-\t{old_m[t].get('Size')}\t-\tremoved\n")
    with (out / "changed-assets.tsv").open("w", encoding="utf-8", newline="\n") as fh:
        fh.write("path\told_name\tnew_name\told_size\tnew_size\n")
        for p in sorted(a_changed):
            n0, n1, s0, s1 = a_changed[p]
            fh.write(f"{p}\t{n0}\t{n1}\t{s0}\t{s1}\n")
        for p in a_added:
            fh.write(f"{p}\t-\t{new_a[p].get('Name')}\t-\t{new_a[p].get('Size')}\n")
        for p in a_removed:
            fh.write(f"{p}\t{old_a[p].get('Name')}\t-\t{old_a[p].get('Size')}\t-\n")

    areas = Counter(p.split("/")[2] if p.count("/") > 2 else p for p in list(a_changed) + a_added)
    summary = {
        "tag": tag,
        "masters_changed": len(m_changed), "masters_added": len(m_added), "masters_removed": len(m_removed),
        "assets_changed": len(a_changed), "assets_added": len(a_added), "assets_removed": len(a_removed),
        "asset_areas": dict(areas.most_common(8)),
        "content": content,
        "content_totals": {
            "rows_added": sum(c.get("rows_added") or 0 for c in ct.values()),
            "rows_removed": sum(c.get("rows_removed") or 0 for c in ct.values()),
            "cells_changed": sum(c.get("cells_changed") or 0 for c in ct.values()),
            "changed_translatable_cells": sum(c.get("changed_translatable_cells") or 0 for c in ct.values()),
            "added_translatable_cells": sum(c.get("added_translatable_cells") or 0 for c in ct.values()),
            "tm_translated_affected": sum(c.get("tm_translated_affected") or 0 for c in ct.values()),
            "tm_other_affected": sum(c.get("tm_other_affected") or 0 for c in ct.values()),
            "candidates": len(cands),
        },
        "impact": {"master_cells": sum(v for v in impact["masters"].values() if v > 0),
                   "master_tables": {k: v for k, v in impact["masters"].items() if v != 0},
                   "ui_files": impact["ui_files"], "ui_cells": impact["ui_cells"],
                   "story_cells": impact["story_cells"]},
    }
    (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"[{tag}] 主表变化 {len(m_changed)}，新增 {len(m_added)}，移除 {len(m_removed)}")
    for t in sorted(m_changed)[:20]:
        c = content.get(t) or {}
        extra = ""
        if c and "cells_changed" in c:
            extra = (f" 改动 {c['cells_changed']} 格/增 {c['rows_added']} 行/删 {c['rows_removed']} 行"
                     f"，受影响已译 {c['tm_translated_affected']} 格")
        print(f"  master {t}  {m_changed[t][2][:8]}…  TM 已译 {impact['masters'].get(t, 0)} 格{extra}")
    if len(m_changed) > 20:
        print(f"  … 另 {len(m_changed) - 20} 张，见 {out / 'changed-masters.tsv'}")
    print(f"[{tag}] 资源变化 {len(a_changed)}，新增 {len(a_added)}，移除 {len(a_removed)}；"
          f"区域 {dict(areas.most_common(5))}")
    print(f"[{tag}] 译文影响：主表 {summary['impact']['master_cells']} 格、"
          f"UI {impact['ui_cells']} 格（{impact['ui_files']} 个包）、剧情 {impact['story_cells']} 格")
    if content:
        t = summary["content_totals"]
        print(f"[{tag}] 内容比对：改 {t['cells_changed']} 格（其中可译 {t['changed_translatable_cells']}），"
              f"增 {t['rows_added']} 行（其中可译格 {t['added_translatable_cells']}），删 {t['rows_removed']} 行；"
              f"已有译文受影响 {t['tm_translated_affected']} 格")
    print(f"明细 {out}")
    return 2 if (m_changed or a_changed or m_added or a_added or m_removed or a_removed) else 0


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)

    p1 = sub.add_parser("pull", help="从设备拉两份清单")
    p1.add_argument("--serial", default="127.0.0.1:16384")
    p1.add_argument("--package", default=DEFAULT_PKG)
    p1.add_argument("--dest", type=Path, default=REPO / "out" / "hotdiff" / "cache")

    p2 = sub.add_parser("report", help="对比并输出报告")
    p2.add_argument("--cache", type=Path, default=REPO / "out" / "hotdiff" / "cache")
    p2.add_argument("--baseline", type=Path, default=REPO.parent / "work" / "baseline-1.58.0" / "cache")
    p2.add_argument("--tm", type=Path, default=REPO / "tm")
    p2.add_argument("--out", type=Path, default=REPO / "out" / "hotdiff")
    p2.add_argument("--tag", default="1.58.0-hot")
    p2.add_argument("--serial", default=None,
                    help="给了就逐表拉新文件做内容比对（需要 adb root）")
    p2.add_argument("--package", default=DEFAULT_PKG)

    args = ap.parse_args()
    if args.cmd == "pull":
        pull(args.serial, args.package, args.dest)
        return
    sys.exit(report(args.cache, args.baseline, args.tm, args.out, args.tag,
                    args.serial, args.package))


if __name__ == "__main__":
    main()
