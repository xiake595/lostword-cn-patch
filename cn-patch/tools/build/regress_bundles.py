"""T2.5 (bundle part): re-read generated bundles and compare text with a previous pack.

For each bundle of the previous lwlocal.zip, read text with the extractors
(ui_extract.extract_side / story_extract.extract_assets) from the previous bundle
and from the generated one (``<gen>/bundles/...``, or the official bundle when the
build shipped nothing for it). Every difference is listed with the TM status of
that key so it can be explained. Also reports fonts whose bytes differ.

    python cn-patch/tools/build/regress_bundles.py --gen out/m2-regress
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import zipfile
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import layers  # noqa: E402

import UnityPy  # noqa: E402

sys.path.insert(0, str(HERE.parent / "tm"))
import story_extract  # noqa: E402
import ui_extract  # noqa: E402
from tmlib import read_tsv  # noqa: E402


def texts(data: bytes) -> tuple[str, dict]:
    env = UnityPy.load(data)
    ext = story_extract.extract_assets(env)
    if ext:
        return "story", {f"story:{k}:{i}:{f}": v for k, a in ext.items() for i, (f, v) in enumerate(a["rows"], 1)}
    t, _, _ = ui_extract.extract_side(env)
    return "ui", {k: v["text"] for k, v in t.items()}


def font_shas(data: bytes) -> dict:
    out = {}
    for o in UnityPy.load(data).objects:
        if o.type.name == "Font":
            t = o.read_typetree()
            out[str(t.get("m_Name"))] = hashlib.sha256(bytes(t.get("m_FontData") or b"")).hexdigest()
    return out


def check(task):
    ck, bh, prev_zip, gen_root, official_root = task
    z = zipfile.ZipFile(prev_zip)
    prev = z.read(f"lwlocal/bundles/{ck}/{bh}/__data")
    gpath = Path(gen_root) / "bundles" / ck / bh / "__data"
    shipped = gpath.exists()
    gen = gpath.read_bytes() if shipped else (Path(official_root) / ck / bh / "__data").read_bytes()
    kind, a = texts(prev)
    _, b = texts(gen)
    diffs = []
    for k in sorted(a.keys() | b.keys()):
        if layers.norm(a.get(k, "")) != layers.norm(b.get(k, "")):
            key = k if kind == "story" else f"ui:{ck}/{bh}:{k}"
            diffs.append({"key": key, "previous": a.get(k), "generated": b.get(k)})
    fp, fg = font_shas(prev), font_shas(gen)
    fonts = sorted(n for n in fp if fp[n] != fg.get(n))
    return {"ck": ck, "bh": bh, "kind": kind, "shipped": shipped, "fields": len(a),
            "identical_bytes": prev == gen, "diffs": diffs, "font_diffs": fonts}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--gen", type=Path, required=True)
    ap.add_argument("--previous", type=Path, default=layers.REPO / "integrated" / "assets" / "lwlocal.zip")
    ap.add_argument("--official", type=Path, default=layers.baseline_dir() / "UnityCache" / "Shared")
    ap.add_argument("--tm", type=Path, default=layers.REPO / "tm")
    ap.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    args = ap.parse_args(argv)
    with zipfile.ZipFile(args.previous) as z:
        items = [n.split("/")[2:4] for n in z.namelist() if n.startswith("lwlocal/bundles/") and n.endswith("__data")]
    tasks = [(ck, bh, str(args.previous), str(args.gen), str(args.official)) for ck, bh in items]
    with ProcessPoolExecutor(args.jobs) as ex:
        res = list(ex.map(check, tasks, chunksize=4))

    status = {}
    for sub in ("ui", "story"):
        for f in (args.tm / sub).glob("*.tsv"):
            for p in read_tsv(f):
                if len(p) >= 5:
                    status[p[0]] = p[4]
    st, why = Counter(), Counter()
    for r in res:
        st[f"{r['kind']}_bundles"] += 1
        st[f"{r['kind']}_fields"] += r["fields"]
        st["identical_bytes"] += r["identical_bytes"]
        st["font_diff_bundles"] += bool(r["font_diffs"])
        for d in r["diffs"]:
            s = status.get(d["key"], "no_tm_row")
            d["tm_status"] = s
            why[(r["kind"], s)] += 1
            st["diff_fields"] += 1
    out = {"total": dict(st), "diff_by_status": [{"kind": k, "tm_status": s, "fields": n} for (k, s), n in why.most_common()],
           "bundles": [r for r in res if r["diffs"] or r["font_diffs"]]}
    (args.gen / "regress-bundles.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(out["total"], ensure_ascii=False))
    for w in out["diff_by_status"]:
        print(" ", w)
    return 0


if __name__ == "__main__":
    sys.exit(main())
