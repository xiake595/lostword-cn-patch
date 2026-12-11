"""T2.3: one command from "official baseline + tm/" to an installable lwlocal.zip.

    python cn-patch/tools/build/build_pack.py --version v1.6-1.58.0-20261220
    python cn-patch/tools/build/build_pack.py --version v1.6-preview-1.58.0-20261210 --order v152   # regression

Steps:
  1. master_apply  -> <out>/migrated/master/<key>
  2. bundle_apply  -> <out>/migrated/bundles/<A>/<B>/__data
  3. write <out>/lwlocal.zip (version.txt first, sorted entries, fixed timestamps,
     deflate, datapack metadata comment) and validate it with datapack.inspect_archive
  4. <out>/build-report.json: sources, counts, stale cells, image work list, SHA-256

Only resources that differ from the official baseline are shipped; the installer
copies them over the game's cache (see integrated/src/tlw/cn/CnSetupActivity.java).
Masters must come from the server's *current* data: refresh the baseline when a
hot update lands (FIX-c043-stale-master-20261210.md) before building.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
import time
from pathlib import Path
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import layers  # noqa: E402
import master_apply  # noqa: E402
import bundle_apply  # noqa: E402
import datapack  # noqa: E402
import lint  # noqa: E402


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def write_zip(path: Path, version: str, game: dict, migrated: Path) -> dict:
    files = sorted(p for p in migrated.rglob("*") if p.is_file() and datapack.resource_key(p.relative_to(migrated).as_posix()))
    tmp = path.with_suffix(".tmp")
    with ZipFile(tmp, "w") as out:
        out.comment = (datapack.METADATA_TAG + "\n" + json.dumps({"game": game, "cn_version": version},
                                                               sort_keys=True)).encode("utf-8")
        out.writestr(datapack.zip_entry(datapack.VERSION), version + "\n")  # first entry: installer fast path
        for p in files:
            with p.open("rb") as src, out.open(datapack.zip_entry(datapack.PREFIX + p.relative_to(migrated).as_posix()), "w") as dst:
                shutil.copyfileobj(src, dst, 1 << 20)
    with ZipFile(tmp) as z:
        _, stats = datapack.inspect_archive(z)
    tmp.replace(path)
    stats["sha256"] = sha256(path)
    stats["masters"] = sum(1 for p in files if p.parent.name == "master")
    stats["bundles"] = sum(1 for p in files if p.name == "__data")
    return stats


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--version", required=True, help="data version label, e.g. v1.6-1.58.0-20261220 (D4)")
    ap.add_argument("--baseline", type=Path, default=layers.baseline_dir())
    ap.add_argument("--snapshot", type=Path, default=bundle_apply.SNAP_DEFAULT,
                    help="snapshot of --baseline (game version) and of the data the previous pack was built on")
    ap.add_argument("--previous", type=Path, default=bundle_apply.PREV_DEFAULT)
    ap.add_argument("--tm", type=Path, default=layers.REPO / "tm")
    ap.add_argument("--order", default=",".join(layers.DEFAULT_ORDER),
                    help="master TM priority; bundles always use manual,v152 (default manual,cn_inherit,v152)")
    ap.add_argument("--base", choices=("auto", "official"), default="auto")
    ap.add_argument("--jobs", type=int, default=0)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--no-rulings", action="store_true",
                    help="regression only: do not apply cn-patch/tools/tm/rulings.py")
    ap.add_argument("--skip-lint", action="store_true",
                    help="T2.4: skip the text lint gate (fatal findings otherwise stop the build)")
    ap.add_argument("--lint-report", type=Path)
    args = ap.parse_args(argv)

    version = datapack.version_label(args.version)
    out = args.out or layers.REPO / "out" / "build" / version
    migrated = out / "migrated"
    if migrated.exists():
        shutil.rmtree(migrated)
    out.mkdir(parents=True, exist_ok=True)
    game = json.loads(args.snapshot.read_text(encoding="utf-8"))["game"]
    order = tuple(s.strip() for s in args.order.split(",") if s.strip())
    t0 = time.time()

    print("[1/4] lint", file=sys.stderr)
    lint_rep = None
    if args.skip_lint:
        print("  skipped (--skip-lint)", file=sys.stderr)
    else:
        lint_rep = lint.run(args.tm, order=order, report=args.lint_report)
        (out / "lint-report.json").write_text(json.dumps(lint_rep, ensure_ascii=False, indent=1),
                                              encoding="utf-8")
        if lint_rep["fatal"]:
            print(f"lint 发现 {lint_rep['fatal']} 个致命项，见 {lint_rep['report']}；"
                  f"修好或确认后可用 --skip-lint 跳过", file=sys.stderr)
            return 2

    print("[2/4] master tables", file=sys.stderr)
    mrep = master_apply.run(args.baseline / "cache", layers.REPO / "cn-patch" / "schema" / game["version"],
                            args.tm, migrated, order, apply_rulings=not args.no_rulings)
    (out / "master-report.json").write_text(json.dumps(mrep, ensure_ascii=False, indent=1), encoding="utf-8")

    print("[3/4] asset bundles", file=sys.stderr)
    bargs = ["--out", str(migrated), "--official", str(args.baseline / "UnityCache" / "Shared"),
             "--previous", str(args.previous), "--old-snapshot", str(args.snapshot), "--tm", str(args.tm),
             "--order", ",".join(s for s in order if s in ("manual", "v152")) or "v152", "--base", args.base]
    if args.no_rulings:
        bargs.append("--no-rulings")
    if args.jobs:
        bargs += ["--jobs", str(args.jobs)]
    if bundle_apply.main(bargs) != 0:
        print("bundle write-back reported errors; see bundle-report.json", file=sys.stderr)
        return 1
    brep_path = migrated / "bundle-report.json"
    brep = json.loads(brep_path.read_text(encoding="utf-8"))
    brep_path.replace(out / "bundle-report.json")

    print("[4/4] lwlocal.zip", file=sys.stderr)
    stats = write_zip(out / "lwlocal.zip", version, game, migrated)
    report = {
        "version": version, "game": game, "order": list(order), "base_mode": args.base,
        "rulings": not args.no_rulings,
        "seconds": round(time.time() - t0, 1),
        "master": {"tables_written": len(mrep["written_tables"]), **mrep["total"],
                   "by_source": mrep["applied_by_source"], "layers": mrep["layers"], "stale": len(mrep["stale"])},
        "bundles": {**brep["total"], "stale": len(brep["stale"]),
                    "image_work_bundles": len(brep["assets_todo"])},
        "zip": stats,
        "lint": lint_rep,
    }
    (out / "build-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
