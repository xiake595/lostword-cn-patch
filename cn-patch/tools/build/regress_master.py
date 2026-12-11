"""T2.5 (master part): compare generated tables with a previous pack, cell by cell.

Independent of the TM: reads the previous lwlocal.zip, the official cache and the
generated ``<out>/master``. For every string cell the previous pack changed
(pack != official), the generated value must equal the pack value. Also checks
that the generated tables keep every official row.

    python cn-patch/tools/build/regress_master.py --gen out/m2-regress
"""
from __future__ import annotations

import argparse
import json
import sys
import zipfile
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import layers  # noqa: E402
import lwmaster  # noqa: E402
from master_apply import catalog, schema_cols  # noqa: E402


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--gen", type=Path, required=True)
    ap.add_argument("--previous", type=Path, default=layers.REPO / "integrated" / "assets" / "lwlocal.zip")
    ap.add_argument("--cache", type=Path, default=layers.baseline_dir() / "cache")
    ap.add_argument("--schema", type=Path, default=layers.REPO / "cn-patch" / "schema" / "1.58.0")
    ap.add_argument("--samples", type=int, default=20)
    args = ap.parse_args(argv)

    names = catalog(args.cache)
    z = zipfile.ZipFile(args.previous)
    pack = {n.rsplit("/", 1)[1]: n for n in z.namelist() if n.startswith("lwlocal/master/")}
    st, why = Counter(), Counter()
    samples, per_table = [], {}
    for table, key in sorted(names.items()):
        if key not in pack:
            continue
        cols = schema_cols(args.schema, table) or {}
        off = lwmaster.load_master((args.cache / key).read_bytes(), name=table).rows()
        prev = lwmaster.load_master(z.read(pack[key]), name=table).rows()
        gpath = args.gen / "master" / key
        gen = lwmaster.load_master(gpath.read_bytes(), name=table).rows() if gpath.exists() else off
        t = Counter()
        if set(gen) != set(off):
            t["row_set_differs"] += 1
        for rid, prow in prev.items():
            orow, grow = off.get(rid), gen.get(rid)
            if orow is None:
                t["prev_row_not_official"] += 1
                continue
            for i, pnode in enumerate(prow.items):
                if pnode.kind != "str" or i >= len(orow.items) or orow.items[i].kind != "str":
                    continue
                pv, ov = lwmaster.to_py(pnode), lwmaster.to_py(orow.items[i])
                if pv == ov:
                    continue
                t["prev_changed"] += 1
                gv = lwmaster.to_py(grow.items[i])
                if layers.norm(gv) == layers.norm(pv):
                    t["kept"] += 1
                    continue
                meta = cols.get(i, {})
                reason = ("not_translatable" if not meta.get("translatable")
                          else "generated_official" if gv == ov else "generated_other")
                t["lost_" + reason] += 1
                why[(table, meta.get("name", i), reason)] += 1
                if len(samples) < args.samples:
                    samples.append({"table": table, "row": rid, "col": i, "official": ov[:60],
                                    "previous": pv[:60], "generated": gv[:60], "reason": reason})
        per_table[table] = dict(t)
        st.update(t)
    out = {"total": dict(st), "lost_by_column": [
        {"table": a, "column": b, "reason": c, "cells": n} for (a, b, c), n in why.most_common()],
        "samples": samples, "tables": per_table}
    rp = args.gen / "regress-master.json"
    rp.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(out["total"], ensure_ascii=False))
    for r in out["lost_by_column"][:15]:
        print(" ", r)
    return 0 if not any(k.startswith("lost_") or k == "row_set_differs" for k in st) else 1


if __name__ == "__main__":
    sys.exit(main())
