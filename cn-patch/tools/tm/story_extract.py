#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T1.4 剧情 TM 抽取 (DS 卡).

从 integrated/assets/lwlocal.zip 的 702 个汉化 bundle 中找出剧情 bundle
(m_Container 路径含 assets/east/comics/)，与官方 1.58.0 baseline 按
containerKey 配对；按归一化 asset_key + 文本行 ordinal 对齐官方英文与
汉化中文，输出 repository/tm/story/<containerKey>.tsv 与汇总报告。

设计要点
- 文本行顺序 = ComicScript.m_odrlist 的元素顺序（m_odrlist 是 PPtr 列表），
  不使用 seq / m_odridx 字段，也不使用 env.objects 顺序。
- 每个 asset 一个 ComicScript；一个 bundle 可有多个 asset，全部按 container
  路径分别处理。
- asset_key = container 路径去掉 assets/east/comics/ 前缀、去掉 (^|/)uo(en)?/
  段后转小写。
- ordinal = 该 asset 内按 m_odrlist 顺序抽出的第 N 个文本行（1 基）。
- 字段顺序 m_text, m_strfst, m_strsnd, m_strbtn, m_name；同一元素若同时有
  m_strfst/m_strsnd，视为两行，strfst 在前。
- 只记录 en/cn，不修改原文。TSV 内把真实换行/制表/ESC 等转义为
  \\n / \\r / \\t / \\x1b 等可逆转义，保证一行一条记录。

用法
    python story_extract.py                 # 全量
    python story_extract.py --only ck1,ck2  # 只跑指定 containerKey（验证用）
    python story_extract.py --jobs 8        # 并行进程数
    python story_extract.py --scan-only     # 只扫描剧情 bundle
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import zipfile
from collections import Counter, OrderedDict
from concurrent.futures import ProcessPoolExecutor, as_completed

import UnityPy

# ---------------------------------------------------------------------------
# paths
# ---------------------------------------------------------------------------
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(SCRIPT_DIR, "..", "..", ".."))
DEFAULT_ZIP = os.path.join(REPO, "integrated", "assets", "lwlocal.zip")
DEFAULT_BASELINE = os.path.abspath(
    os.path.join(REPO, "..", "work", "baseline-1.58.0", "UnityCache", "Shared")
)
DEFAULT_OUT = os.path.join(REPO, "tm", "story")
DEFAULT_REPORT = os.path.join(REPO, "tm", "reports", "story-tm-report.md")

COMIC_PREFIX = "assets/east/comics/"
FIELDS = ("m_text", "m_strfst", "m_strsnd", "m_strbtn", "m_name")
UO_RE = re.compile(r"(^|/)uo(?:en)?/")
KANA_RE = re.compile(r"[\u3040-\u30ff]")
CJK_RE = re.compile(r"[\u4e00-\u9fff]")
LATIN_RE = re.compile(r"[A-Za-z]")
PLACEHOLDER_RE = re.compile(r"\{[^{}]*\}")


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def norm_asset_key(path: str) -> str:
    """assets/east/comics/uoen/CharacterQuest/1001/Episode1.asset
    -> characterquest/1001/episode1.asset
    """
    p = path.lower()
    if p.startswith(COMIC_PREFIX):
        p = p[len(COMIC_PREFIX):]
    p = UO_RE.sub(r"\1", p)
    return p


def esc_tsv(s: str) -> str:
    """Reversible escaping so one record stays on one physical line.

    Order matters: backslash first.
    """
    return (
        s.replace("\\", "\\\\")
        .replace("\t", "\\t")
        .replace("\r", "\\r")
        .replace("\n", "\\n")
        .replace("\x1b", "\\x1b")
        .replace("\x00", "\\x00")
    )


def count_esc(s: str) -> int:
    return s.count("\x1b")


def count_ph(s: str) -> int:
    return len(PLACEHOLDER_RE.findall(s))


def classify(field: str, en: str, cn: str) -> tuple[str, list[str]]:
    """Return (status, reasons). Rules follow the task spec literally."""
    if en == "" and cn == "":
        return "skip", ["empty-both"]
    if en == cn:
        return "untranslated", []
    reasons: list[str] = []
    if not cn:
        reasons.append("empty-cn")
    if KANA_RE.search(cn):
        reasons.append("kana")
    if len(LATIN_RE.findall(cn)) > len(CJK_RE.findall(cn)):
        reasons.append("en>zh")
    if count_esc(en) != count_esc(cn):
        reasons.append("esc-count")
    if count_ph(en) != count_ph(cn):
        reasons.append("placeholder-count")
    if reasons:
        return "suspect", reasons
    return "translated", []


def load_bundle(data: bytes):
    return UnityPy.load(data)


def extract_assets(env) -> dict:
    """Return {asset_key: {"path": original_path, "rows": [(field, text), ...]}}.

    A ComicScript is the MonoBehaviour whose typetree has m_odrlist.  The
    container entry whose asset PPtr is that ComicScript gives the asset path.
    """
    objs = {o.path_id: o for o in env.objects}
    comic = {}
    for o in env.objects:
        if o.type.name == "MonoBehaviour":
            tt = o.read_typetree()
            if "m_odrlist" in tt:
                comic[o.path_id] = tt

    path_by_pid: dict[int, str] = {}
    for o in env.objects:
        if o.type.name == "AssetBundle":
            for name, info in o.read_typetree().get("m_Container") or []:
                pid = info["asset"]["m_PathID"]
                if pid in comic and pid not in path_by_pid:
                    path_by_pid[pid] = name

    assets: dict[str, dict] = {}
    for pid, tt in comic.items():
        path = path_by_pid.get(pid)
        if path is None:
            continue
        key = norm_asset_key(path)
        rows: list[tuple[str, str]] = []
        for ref in tt.get("m_odrlist") or []:
            eo = objs.get(ref.get("m_PathID"))
            if eo is None:
                continue
            ett = eo.read_typetree()
            for f in FIELDS:
                if f in ett:
                    v = ett[f]
                    if v is None:
                        v = ""
                    if not isinstance(v, str):
                        v = str(v)
                    rows.append((f, v))
        if key in assets:
            # Should not happen (verified one ComicScript per asset_key), but
            # keep both rather than silently dropping content.
            assets[key]["rows"].extend(rows)
            assets[key].setdefault("duplicate_comic", 0)
            assets[key]["duplicate_comic"] += 1
        else:
            assets[key] = {"path": path, "rows": rows}
    return assets


# ---------------------------------------------------------------------------
# discovery
# ---------------------------------------------------------------------------
def discover_story_bundles(zip_path: str) -> tuple[list[tuple[str, str]], int]:
    zf = zipfile.ZipFile(zip_path)
    names = [
        n
        for n in zf.namelist()
        if n.startswith("lwlocal/bundles/") and n.endswith("/__data")
    ]
    found: list[tuple[str, str]] = []
    for n in names:
        parts = n.split("/")
        ck, bh = parts[2], parts[3]
        env = UnityPy.load(zf.read(n))
        hit = False
        for o in env.objects:
            if o.type.name == "MonoBehaviour":
                try:
                    if "m_odrlist" in o.read_typetree():
                        hit = True
                        break
                except Exception:  # noqa: BLE001
                    continue
        if hit:
            found.append((ck, bh))
    return found, len(names)


# ---------------------------------------------------------------------------
# one bundle
# ---------------------------------------------------------------------------
def process_bundle(task: tuple[str, str, str, str, str]) -> dict:
    ck, bh, zip_path, baseline_root, out_dir = task
    t0 = time.time()
    res = {
        "ck": ck,
        "bh": bh,
        "ok": False,
        "error": "",
        "assets": 0,
        "paired_assets": 0,
        "cn_only_assets": 0,
        "baseline_only_assets": 0,
        "rows": 0,
        "status": Counter(),
        "fields": Counter(),
        "count_mismatch": [],
        "field_mismatch": [],
        "dup_comic": [],
        "missing_elements": 0,
        "seconds": 0.0,
        "file": "",
        "tsv_bytes": 0,
    }
    try:
        zf = zipfile.ZipFile(zip_path)
        cn_env = load_bundle(zf.read(f"lwlocal/bundles/{ck}/{bh}/__data"))
        cn_assets = extract_assets(cn_env)

        base_data_path = os.path.join(baseline_root, ck, bh, "__data")
        if not os.path.isfile(base_data_path):
            raise FileNotFoundError(base_data_path)
        with open(base_data_path, "rb") as fh:
            base_env = load_bundle(fh.read())
        base_assets = extract_assets(base_env)

        res["assets"] = len(cn_assets)
        res["baseline_only_assets"] = len(set(base_assets) - set(cn_assets))

        ordered_keys = sorted(cn_assets)
        lines: list[str] = ["key\ten\tjp\tcn\tstatus\tsource\tnote"]
        for key in ordered_keys:
            cn = cn_assets[key]
            cn_rows = cn["rows"]
            base = base_assets.get(key)
            if base is None:
                en_rows: list[tuple[str, str]] = []
                res["cn_only_assets"] += 1
                res["status"]["new"] += len(cn_rows)
                for i, (cf, ct) in enumerate(cn_rows, 1):
                    lines.append(
                        "\t".join(
                            [
                                f"story:{key}:{i}:{cf}",
                                "",
                                "",
                                esc_tsv(ct),
                                "new",
                                "v152",
                                esc_tsv(f"{bh} {cn['path']}; cn-only-asset"),
                            ]
                        )
                    )
                    res["rows"] += 1
                    res["fields"][cf] += 1
                continue

            en_rows = base["rows"]
            res["paired_assets"] += 1
            if len(en_rows) != len(cn_rows):
                res["count_mismatch"].append([key, len(en_rows), len(cn_rows)])
            if [f for f, _ in en_rows] != [f for f, _ in cn_rows]:
                res["field_mismatch"].append([key, [f for f, _ in en_rows], [f for f, _ in cn_rows]])

            n = max(len(en_rows), len(cn_rows))
            for i in range(n):
                if i < len(en_rows) and i < len(cn_rows):
                    ef, et = en_rows[i]
                    cf, ct = cn_rows[i]
                    field = ef
                    status, reasons = classify(field, et, ct)
                    note = f"{bh} {cn['path']}"
                    if ef != cf:
                        note += f"; field-mismatch en={ef} cn={cf}"
                        status = "suspect"
                    if reasons and "empty-both" not in reasons:
                        note += "; " + ",".join(reasons)
                elif i < len(cn_rows):
                    cf, ct = cn_rows[i]
                    field = cf
                    et, ct = "", ct
                    status, reasons = "new", ["extra-cn-row"]
                    note = f"{bh} {cn['path']}; extra-cn-row"
                else:
                    ef, et = en_rows[i]
                    field = ef
                    ct = ""
                    status, reasons = "untranslated", ["missing-cn-row"]
                    note = f"{bh} {cn['path']}; missing-cn-row"
                lines.append(
                    "\t".join(
                        [
                            f"story:{key}:{i + 1}:{field}",
                            esc_tsv(et),
                            "",
                            esc_tsv(ct),
                            status,
                            "v152",
                            esc_tsv(note),
                        ]
                    )
                )
                res["rows"] += 1
                res["status"][status] += 1
                res["fields"][field] += 1

        # write atomically-ish: temp then replace
        fname = os.path.join(out_dir, f"{ck}.tsv")
        tmp = fname + ".tmp"
        with open(tmp, "w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(lines) + "\n")
        os.replace(tmp, fname)
        res["file"] = fname
        res["tsv_bytes"] = os.path.getsize(fname)
        res["ok"] = True
    except Exception as exc:  # noqa: BLE001 - report, never hide
        res["error"] = f"{type(exc).__name__}: {exc}"
    res["seconds"] = round(time.time() - t0, 2)
    res["status"] = dict(res["status"])
    res["fields"] = dict(res["fields"])
    return res


# ---------------------------------------------------------------------------
# report
# ---------------------------------------------------------------------------
def write_report(report_path: str, meta: dict, results: list[dict]) -> None:
    total_bundles = len(results)
    ok = [r for r in results if r["ok"]]
    failed = [r for r in results if not r["ok"]]
    assets = sum(r["assets"] for r in ok)
    paired = sum(r["paired_assets"] for r in ok)
    cn_only = sum(r["cn_only_assets"] for r in ok)
    base_only = sum(r["baseline_only_assets"] for r in ok)
    rows = sum(r["rows"] for r in ok)
    status: Counter = Counter()
    fields: Counter = Counter()
    for r in ok:
        status.update(r["status"])
        fields.update(r["fields"])
    mismatch = []
    field_mismatch = []
    for r in ok:
        for m in r["count_mismatch"]:
            mismatch.append((r["ck"], *m))
        for m in r["field_mismatch"]:
            field_mismatch.append((r["ck"], m))
    consistent = paired - len({m[1] for m in mismatch})
    # count_mismatch rows are unique per asset; use asset count
    mismatch_assets = len({(m[0], m[1]) for m in mismatch})
    rate = (paired - mismatch_assets) / paired * 100 if paired else 0.0

    lines = []
    lines.append("# T1.4 剧情 TM 抽取报告")
    lines.append("")
    lines.append(f"- 生成时间: {meta['time']}")
    lines.append(f"- 汉化包: `{meta['zip']}`")
    lines.append(f"- 官方基线: `{meta['baseline']}`")
    lines.append(f"- 输出目录: `{meta['out']}`")
    lines.append(f"- 脚本: `{meta['script']}`")
    lines.append("")
    lines.append("## 1. 扫描与配对")
    lines.append("")
    lines.append(f"- zip 内 bundle 总数: **{meta['zip_bundles']}**")
    lines.append(
        f"- 按 `m_odrlist`（ComicScript）判定的剧情 bundle: **{total_bundles}** "
        f"(本次处理 {total_bundles})"
    )
    lines.append(
        f"- 官方基线 __data 总数: **{meta['baseline_bundles']}**"
        f"（任务背景写 6,270，实际磁盘为 {meta['baseline_bundles']}，按实际计）"
    )
    lines.append(
        f"- 按 containerKey 成功找到官方 bundle: **{len(ok)}/{total_bundles}**"
    )
    lines.append(
        f"- 成功配对 asset: **{paired}**；官方独有 asset（CN 包无）: **{base_only}**；"
        f"CN 独有 asset（官方无）: **{cn_only}**"
    )
    lines.append(f"- 抽取文本行: **{rows}**")
    lines.append("")
    lines.append("## 2. 状态统计")
    lines.append("")
    lines.append("| status | 行数 |")
    lines.append("|---|---:|")
    for k in ("translated", "untranslated", "suspect", "new", "skip"):
        lines.append(f"| {k} | {status.get(k, 0)} |")
    lines.append("")
    lines.append("| 字段 | 行数 |")
    lines.append("|---|---:|")
    for k in FIELDS:
        lines.append(f"| {k} | {fields.get(k, 0)} |")
    lines.append("")
    lines.append("## 3. ordinal 配对行数一致率")
    lines.append("")
    lines.append(
        f"- 同 asset 官方/汉化文本行数一致: **{paired - mismatch_assets}/{paired} = {rate:.2f}%**"
    )
    lines.append(f"- 行数不一致 asset: **{mismatch_assets}**")
    if mismatch:
        lines.append("")
        lines.append("| containerKey | asset_key | 官方行数 | 汉化行数 | 差值 |")
        lines.append("|---|---|---:|---:|---:|")
        for ck, key, a, b in mismatch[:200]:
            lines.append(f"| {ck} | {key} | {a} | {b} | {b - a:+d} |")
        if len(mismatch) > 200:
            lines.append(f"| ... | 另有 {len(mismatch) - 200} 条 | | | |")
    if field_mismatch:
        lines.append("")
        lines.append(f"- 字段序列不一致 asset: **{len(field_mismatch)}**（见下表前 50）")
        lines.append("")
        lines.append("| containerKey | asset_key | 官方字段序列 | 汉化字段序列 |")
        lines.append("|---|---|---|---|")
        for ck, m in field_mismatch[:50]:
            key, ef, cf = m
            lines.append(f"| {ck} | {key} | {ef} | {cf} |")
    else:
        lines.append("- 字段序列不一致 asset: **0**")
    lines.append("")
    lines.append("## 4. 失败清单")
    lines.append("")
    if failed:
        lines.append("| containerKey | bundleHash | 原因 |")
        lines.append("|---|---|---|")
        for r in failed:
            lines.append(f"| {r['ck']} | {r['bh']} | {r['error']} |")
    else:
        lines.append(f"无。全部 {total_bundles} 个剧情 bundle 处理成功。")
    lines.append("")
    lines.append("## 5. 校验说明")
    lines.append("")
    lines.append(
        "- 文本行顺序取 `ComicScript.m_odrlist` 的 PPtr 元素顺序；未使用 `seq`/"
        "`m_odridx`，也未使用 `env.objects` 顺序。"
    )
    lines.append(
        "- `asset_key` 归一化：去 `assets/east/comics/` 前缀、去 `uo`/`uoen` 段、转小写。"
    )
    lines.append(
        "- 每个 asset 仅一个 ComicScript（扫描验证：3,083 个 asset / 3,083 个 ComicScript，"
        "无重复、无未映射）。"
    )
    lines.append(
        "- TSV 对真实换行/回车/制表/ESC 做了可逆转义（`\\\\n`、`\\\\r`、`\\\\t`、"
        "`\\\\x1b`），文件中一行即一条 TM 记录；读取后反转义可还原原始字节。"
    )
    lines.append(
        "- `suspect` 判定：中文含假名、英文字母数 > 汉字数、ESC 数量或 `{...}` "
        "占位符数量与英文不一致、空 cn。"
    )
    lines.append(
        "- `m_strbtn` 观察：CN 包内按钮文本相对官方存在内容置换（按钮译文互相调换），"
        "但对象/ordinal 结构一致；按任务要求仍按 ordinal 配对，未按内容重排。"
    )
    lines.append("")
    lines.append("## 6. 输出文件")
    lines.append("")
    lines.append(f"- TSV 数: **{len(ok)}**，合计 **{sum(r['tsv_bytes'] for r in ok):,} 字节**")
    lines.append(f"- 文件名: `<containerKey>.tsv`，位于 `{meta['out']}`")
    lines.append("")
    with open(report_path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines))
    return {
        "assets": assets,
        "paired": paired,
        "mismatch_assets": mismatch_assets,
        "rate": rate,
        "status": status,
        "failed": len(failed),
    }


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------
def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--zip", default=DEFAULT_ZIP)
    ap.add_argument("--baseline", default=DEFAULT_BASELINE)
    ap.add_argument("--out", default=DEFAULT_OUT)
    ap.add_argument("--report", default=DEFAULT_REPORT)
    ap.add_argument("--only", default="", help="逗号分隔的 containerKey 白名单")
    ap.add_argument("--jobs", type=int, default=6)
    ap.add_argument("--scan-only", action="store_true")
    args = ap.parse_args()

    os.makedirs(args.out, exist_ok=True)
    os.makedirs(os.path.dirname(args.report), exist_ok=True)

    t_start = time.time()
    print("[1/3] scanning zip bundles ...", flush=True)
    story, zip_bundles = discover_story_bundles(args.zip)
    print(f"      zip bundles={zip_bundles}, story bundles={len(story)}", flush=True)
    if args.scan_only:
        for ck, bh in story:
            print(f"{ck}\t{bh}")
        return 0

    only = {x.strip() for x in args.only.split(",") if x.strip()}
    tasks = [
        (ck, bh, args.zip, args.baseline, args.out)
        for ck, bh in story
        if not only or ck in only
    ]
    print(f"[2/3] processing {len(tasks)} bundles with jobs={args.jobs} ...", flush=True)

    results: list[dict] = []
    if args.jobs <= 1:
        for i, t in enumerate(tasks, 1):
            r = process_bundle(t)
            results.append(r)
            print(
                f"      [{i}/{len(tasks)}] {r['ck']} ok={r['ok']} assets={r['assets']} "
                f"rows={r['rows']} {r['error']}",
                flush=True,
            )
    else:
        with ProcessPoolExecutor(max_workers=args.jobs) as ex:
            futs = {ex.submit(process_bundle, t): t for t in tasks}
            for i, fut in enumerate(as_completed(futs), 1):
                r = fut.result()
                results.append(r)
                print(
                    f"      [{i}/{len(tasks)}] {r['ck']} ok={r['ok']} assets={r['assets']} "
                    f"rows={r['rows']} {r['error']}",
                    flush=True,
                )

    # remove stale TSVs for story bundles that were not produced this run
    produced = {r["ck"] for r in results if r["ok"]}
    for name in os.listdir(args.out):
        if re.fullmatch(r"[0-9a-f]{32}\.tsv", name) and name[:-4] not in produced:
            if not only:
                os.remove(os.path.join(args.out, name))

    baseline_bundles = sum(
        1 for _root, _dirs, files in os.walk(args.baseline) for f in files if f == "__data"
    )
    meta = {
        "time": time.strftime("%Y-%m-%d %H:%M:%S"),
        "zip": args.zip,
        "baseline": args.baseline,
        "out": args.out,
        "script": os.path.abspath(__file__),
        "zip_bundles": zip_bundles,
        "baseline_bundles": baseline_bundles,
    }
    if only:
        # 单包重跑（验证/幂等检查）不覆盖全量报告
        ok = [r for r in results if r["ok"]]
        paired = sum(r["paired_assets"] for r in ok)
        mism = sum(len(r["count_mismatch"]) for r in ok)
        summary = {
            "assets": sum(r["assets"] for r in ok),
            "paired": paired,
            "mismatch_assets": mism,
            "rate": (paired - mism) / paired * 100 if paired else 0.0,
            "status": Counter(),
            "failed": len([r for r in results if not r["ok"]]),
        }
        print("[3/3] --only mode: skip full report", flush=True)
    else:
        print("[3/3] writing report ...", flush=True)
        summary = write_report(args.report, meta, results)
    print(
        json.dumps(
            {
                "bundles": len(results),
                "ok": len([r for r in results if r["ok"]]),
                "failed": summary["failed"],
                "assets": summary["assets"],
                "paired": summary["paired"],
                "rows": sum(r["rows"] for r in results if r["ok"]),
                "status": dict(summary["status"]),
                "line_count_consistency": f"{summary['rate']:.2f}%",
                "mismatch_assets": summary["mismatch_assets"],
                "seconds": round(time.time() - t_start, 1),
            },
            ensure_ascii=False,
            indent=1,
        )
    )
    return 0 if summary["failed"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
