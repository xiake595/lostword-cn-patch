"""T2.7: assemble the server's *current* official master tables for a build.

The client version baseline (work/baseline-<ver>/cache) is frozen; the server then
hot-updates master tables without an APK update (docs/T3.2-HOT-UPDATE-DIFF.md).
A pack built on an older table overwrites the newer one the game already downloaded,
and the game never notices (its local catalog already says "new"), so new events,
exchanges and comics go missing (M2-STATUS.md section 9).

    official cache = baseline cache  +  hot dir 1  +  hot dir 2 ...   (later wins)

A hot dir is what ``tools/hotdiff.py pull/report`` leaves in out/hotdiff/cache:
the full master catalog (6d7c73da...) plus the table files that changed.  The last
catalog is authoritative; every table it lists must be present in some source with
md5 == Hash, otherwise the build stops (a hot dir from another update, a missing pull).

    python cn-patch/tools/build/official.py --hot out/hotdiff/cache --out work/official-1.58.0-20261211
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import layers  # noqa: E402
from master_apply import CATALOG  # noqa: E402


def md5_file(p: Path) -> str:
    h = hashlib.md5()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def read_catalog(cache: Path) -> list[dict]:
    return json.loads((cache / CATALOG).read_text(encoding="utf-8"))["AssetInfos"]


def table_name(info: dict) -> str:
    return info["AssetPaths"][0].rsplit("/", 1)[1].removesuffix(".bytes")


def assemble(baseline_cache: Path, hot_dirs: list[Path], dest: Path) -> dict:
    """Write the merged official cache to ``dest``; return its description.

    ``base`` maps cache file name -> official md5 (catalog Hash) for every table.
    """
    sources = [baseline_cache, *hot_dirs]
    for s in sources:
        if not (s / CATALOG).is_file():
            raise FileNotFoundError(f"no master catalog {CATALOG} in {s}")
    catalog_dir = sources[-1]
    infos = read_catalog(catalog_dir)
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    problems, base, picked = [], {}, {}
    for info in infos:
        name, want = info["Name"], info["Hash"].lower()
        src = None
        for s in reversed(sources):  # newest first
            f = s / name
            if f.is_file() and md5_file(f) == want:
                src = f
                break
        if src is None:
            problems.append(f"{table_name(info)} ({name}): no source file with md5 {want}")
            continue
        shutil.copyfile(src, dest / name)
        base[name] = want
        picked[table_name(info)] = str(src.parent)
    if problems:
        raise ValueError("official master set is incomplete:\n  " + "\n  ".join(problems[:20])
                         + (f"\n  ... {len(problems) - 20} more" if len(problems) > 20 else ""))
    shutil.copyfile(catalog_dir / CATALOG, dest / CATALOG)
    from_hot = {t: p for t, p in picked.items() if p != str(baseline_cache)}
    desc = {
        "baseline": str(baseline_cache),
        "hot": [str(h) for h in hot_dirs],
        "catalog_md5": md5_file(dest / CATALOG),
        "tables": len(base),
        "tables_from_hot": len(from_hot),
        "base": base,
    }
    (dest / "official.json").write_text(json.dumps({**desc, "from_hot": from_hot}, indent=1), encoding="utf-8")
    return desc


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--baseline", type=Path, default=layers.baseline_dir())
    ap.add_argument("--hot", type=Path, action="append", default=[], help="hot-update cache dir, oldest first")
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args(argv)
    desc = assemble(args.baseline / "cache", args.hot, args.out)
    print(json.dumps({k: v for k, v in desc.items() if k != "base"}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
