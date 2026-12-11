"""T2.2: write UI and story translations into asset bundles.

Every text field ends up as a pure function of (official bundle, TM): the TM
winner when its ``en`` equals the official text, otherwise the official text.

The bundle we write into (the *base*) depends on whether the official bundle is
the one the previous pack was built from:

* unchanged (official sha256 == old snapshot): base = the previous pack's bundle,
  which carries v1.5.2's replaced fonts, re-packed sprite atlases and textures;
* changed: base = the new official bundle; fonts are transplanted by name
  (``m_FontData``) and every other differing image is listed for manual work.

``--base official`` forces the second path for every bundle (used to test it).
Keys follow tm/ui (``ui:<ck>/<bh>:<go path>:<component>:<field>[:dupN]``, matched
on the container key so a new bundle hash still finds its rows) and tm/story
(``story:<asset>:<ordinal>:<field>``). The enumeration is checked against the
extractors' own key sets for every bundle, so writer and TM cannot drift apart.

    python cn-patch/tools/build/bundle_apply.py --out out/migrated [--jobs 8]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import zipfile
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import layers  # noqa: E402

import UnityPy  # noqa: E402

sys.path.insert(0, str(HERE.parent / "tm"))
import story_extract  # noqa: E402
import ui_extract  # noqa: E402

PREV_DEFAULT = layers.REPO / "integrated" / "assets" / "lwlocal.zip"
SNAP_DEFAULT = layers.REPO / "cn-patch" / "baselines" / "1.58.0" / "snapshot.json"


# --------------------------------------------------------------- enumeration
def ui_fields(env):
    """[(key, obj, field)] mirroring ui_extract.extract_side's text keys."""
    ms, nodes, cache, go2tr = {}, {}, {}, {}
    for o in env.objects:
        tp = o.type.name
        if tp == "MonoScript":
            try:
                t = o.read_typetree()
            except Exception:  # noqa: BLE001
                continue
            ms[o.path_id] = str(t.get("m_ClassName") or t.get("m_Name") or "")
        elif tp in ui_extract.NODE_TYPES:
            try:
                nodes[o.path_id] = (tp, o.read_typetree())
            except Exception:  # noqa: BLE001
                pass
    for pid, (tp, tree) in nodes.items():
        if tp in ("Transform", "RectTransform"):
            go = (tree.get("m_GameObject") or {}).get("m_PathID")
            if go:
                go2tr.setdefault(go, pid)
    out, seen = [], set()
    known = {"m_text", "m_Text", "enText", "jpText", "m_textInfo"}
    for o in env.objects:
        if o.type.name != "MonoBehaviour":
            continue
        try:
            t = o.read_typetree()
        except Exception:  # noqa: BLE001
            continue
        if not isinstance(t, dict):
            continue
        script = ms.get((t.get("m_Script") or {}).get("m_PathID"), "")
        fields = []
        if isinstance(t.get("m_text"), str):
            fields.append(("m_text", "TMP"))
        if isinstance(t.get("m_Text"), str):
            if isinstance(t.get("enText"), str) or isinstance(t.get("jpText"), str):
                fields.append(("m_Text", "LOCALIZE"))
                if isinstance(t.get("enText"), str):
                    fields.append(("enText", "LOCALIZE_EN"))
            else:
                fields.append(("m_Text", "TEXT"))
        for k, v in t.items():
            if k in known or not isinstance(v, str) or not k.endswith("Text"):
                continue
            fields.append((k, "OTHER:" + (script or "?")))
        if not fields:
            continue
        go = (t.get("m_GameObject") or {}).get("m_PathID")
        obj_path = (ui_extract.go_path(go, nodes, go2tr, cache) if go else "") or "-"
        for field, kind in fields:
            if kind == "TMP":
                comp = script or "TextMeshProUGUI"
            elif kind in ("LOCALIZE", "LOCALIZE_EN"):
                comp = script or "LocalizeText"
            elif kind == "TEXT":
                comp = script or "Text"
            else:
                comp = (script or "MonoBehaviour") + "+" + kind.split(":", 1)[1]
            key = f"{obj_path}:{comp}:{field}"
            if key in seen:
                n = 2
                while f"{key}:dup{n}" in seen:
                    n += 1
                key = f"{key}:dup{n}"
            seen.add(key)
            out.append((key, o, field))
    return out


def story_fields(env):
    """[(key, obj, field)] mirroring story_extract.extract_assets (1-based ordinal per asset)."""
    objs = {o.path_id: o for o in env.objects}
    comic = {}
    for o in env.objects:
        if o.type.name == "MonoBehaviour":
            tt = o.read_typetree()
            if "m_odrlist" in tt:
                comic[o.path_id] = tt
    path_by_pid = {}
    for o in env.objects:
        if o.type.name == "AssetBundle":
            for name, info in o.read_typetree().get("m_Container") or []:
                pid = info["asset"]["m_PathID"]
                if pid in comic and pid not in path_by_pid:
                    path_by_pid[pid] = name
    out, count = [], Counter()
    for pid, tt in comic.items():
        path = path_by_pid.get(pid)
        if path is None:
            continue
        akey = story_extract.norm_asset_key(path)
        for ref in tt.get("m_odrlist") or []:
            eo = objs.get(ref.get("m_PathID"))
            if eo is None:
                continue
            ett = eo.read_typetree()
            for f in story_extract.FIELDS:
                if f in ett:
                    count[akey] += 1
                    out.append((f"story:{akey}:{count[akey]}:{f}", eo, f))
    return out


def is_story(env) -> bool:
    for o in env.objects:
        if o.type.name == "MonoBehaviour":
            try:
                if "m_odrlist" in o.read_typetree():
                    return True
            except Exception:  # noqa: BLE001
                continue
    return False


# ------------------------------------------------------------------ worker
_TM = None


def _init(tm_root: str, order: tuple):
    global _TM  # noqa: PLW0603
    ui, _ = layers.load(Path(tm_root), "ui", order)
    story, _ = layers.load(Path(tm_root), "story", order)
    # ui keys: strip the bundle hash so a new bh still matches  ui:<ck>/<bh>:<rest>
    ui_by_ck = {}
    for k, c in ui.items():
        head, rest = k[3:].split(":", 1)
        ui_by_ck[(head.split("/")[0], rest)] = c
    _TM = {"ui": ui_by_ck, "story": story}


def read_text(o, field, cache):
    t = cache.get(o.path_id)
    if t is None:
        t = cache[o.path_id] = o.read_typetree()
    v = t.get(field)
    return "" if v is None else str(v)


def fonts(env):
    out = {}
    for o in env.objects:
        if o.type.name == "Font":
            t = o.read_typetree()
            out[str(t.get("m_Name") or "")] = (o, t)
    return out


def font_bytes(t):
    v = t.get("m_FontData")
    return bytes(v) if v is not None else b""


def process(task) -> dict:
    ck, bh, official_path, prev_zip, mode, out_root, old_sha, rulings_on = task
    res = {"ck": ck, "bh": bh, "ok": False, "st": Counter(), "stale": [], "assets_todo": [], "error": ""}
    try:
        off_bytes = Path(official_path).read_bytes()
        off_sha = hashlib.sha256(off_bytes).hexdigest()
        z = zipfile.ZipFile(prev_zip)
        prev_name = f"lwlocal/bundles/{ck}/{bh}/__data"
        prev_bytes = z.read(prev_name) if prev_name in z.namelist() else None
        reuse = mode == "auto" and prev_bytes is not None and old_sha == off_sha
        res["base"] = "previous" if reuse else "official"

        off_env = UnityPy.load(off_bytes)
        story = is_story(off_env)
        res["kind"] = "story" if story else "ui"
        enum = story_fields if story else ui_fields
        off_list = enum(off_env)
        # extractor parity: same keys as the TM was built from
        if story:
            ext = story_extract.extract_assets(off_env)
            want = {f"story:{k}:{i}:{f}" for k, a in ext.items() for i, (f, _) in enumerate(a["rows"], 1)}
        else:
            want = set(ui_extract.extract_side(off_env)[0])
        got = {k for k, _, _ in off_list}
        if got != want:
            raise RuntimeError(f"key enumeration differs from extractor: +{len(got - want)} -{len(want - got)}")
        off_cache = {}
        official_text = {k: read_text(o, f, off_cache) for k, o, f in off_list}

        base_env = UnityPy.load(prev_bytes) if reuse else off_env
        base_list = enum(base_env) if reuse else off_list
        if reuse and {k for k, _, _ in base_list} != got:
            raise RuntimeError("previous bundle has a different text layout than the official one")

        tm = _TM["story" if story else "ui"]
        trees, dirty = {}, set()
        for key, o, field in base_list:
            tmkey = key if story else (ck, key)
            off = official_text[key]
            cell = tm.get(tmkey)
            target = off
            tm_cn = None
            if cell is not None:
                if layers.norm(cell.en) == layers.norm(off):
                    tm_cn = cell.cn  # ui/story TM keep exact line endings (story escapes \r)
                    res["st"]["applied"] += 1
                else:
                    res["st"]["stale"] += 1
                    res["stale"].append({"key": key, "tm_en": cell.en[:80], "official": off[:80]})
            final = layers.finalize(off, tm_cn, rulings_on)
            if final is not None:
                if final != tm_cn:
                    res["st"]["ruling_changed"] += 1
                target = final
            cur = read_text(o, field, trees)
            if cur != target:
                trees[o.path_id][field] = target
                dirty.add(o.path_id)
                res["st"]["changed_fields"] += 1

        if not reuse and prev_bytes is not None:
            # transplant fonts; list other image differences for manual work
            pf, of = fonts(UnityPy.load(prev_bytes)), fonts(base_env)
            for name, (o, t) in of.items():
                if name in pf and font_bytes(pf[name][1]) and font_bytes(pf[name][1]) != font_bytes(t):
                    t["m_FontData"] = list(font_bytes(pf[name][1]))
                    o.save_typetree(t)
                    res["st"]["fonts_transplanted"] += 1
                    dirty.add(-1)
            res["assets_todo"] = asset_diffs(prev_bytes, off_bytes)

        for pid in dirty:
            if pid == -1:
                continue
            obj = next(o for o in base_env.objects if o.path_id == pid)
            obj.save_typetree(trees[pid])
        dest = Path(out_root) / "bundles" / ck / bh / "__data"
        if dirty:
            data = base_env.file.save(packer="lz4")
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
            res["written"] = "modified"
        elif reuse:
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(prev_bytes)  # byte-identical reuse
            res["written"] = "reused"
        else:
            res["written"] = None  # identical to official: nothing to ship
        res["ok"] = True
    except Exception as exc:  # noqa: BLE001
        res["error"] = f"{type(exc).__name__}: {exc}"
    res["st"] = dict(res["st"])
    return res


def asset_diffs(prev_bytes, off_bytes):
    """Non-font images whose pixels differ between the previous and the new official bundle."""
    def imgs(data):
        out = {}
        for o in UnityPy.load(data).objects:
            if o.type.name in ("Texture2D", "Sprite"):
                try:
                    d = o.read()
                    key = (o.type.name, d.m_Name)
                    out[key] = hashlib.sha256(d.image.tobytes()).hexdigest()
                except Exception:  # noqa: BLE001
                    continue
        return out
    a, b = imgs(prev_bytes), imgs(off_bytes)
    return sorted(f"{t}:{n}" for (t, n) in a.keys() | b.keys() if a.get((t, n)) != b.get((t, n)))


# -------------------------------------------------------------------- main
def targets(tm_root: Path, prev_zip: Path, official_root: Path):
    """Bundles in the previous pack plus any bundle a TM row names."""
    keys, prev_bh = set(), defaultdict(set)
    with zipfile.ZipFile(prev_zip) as z:
        for n in z.namelist():
            if n.endswith("/__data") and n.startswith("lwlocal/bundles/"):
                _, _, ck, bh, _ = n.split("/")
                keys.add(ck)
                prev_bh[ck].add(bh)
    for f in (tm_root / "ui").glob("*.tsv"):
        keys.add(f.stem.split("_")[0])
    for f in (tm_root / "story").glob("*.tsv"):
        keys.add(f.stem)
    out = []
    for ck in sorted(keys):
        d = official_root / ck
        if not d.is_dir():
            out.append((ck, None))
            continue
        have = [bh for bh in sorted(os.listdir(d)) if (d / bh / "__data").is_file()]
        # a container may hold an older and a newer bundle; keep the one the previous
        # pack targeted while it still exists, otherwise take every official one (update)
        same = [bh for bh in have if bh in prev_bh.get(ck, ())]
        out += [(ck, bh) for bh in (same or have)]
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--official", type=Path, default=layers.baseline_dir() / "UnityCache" / "Shared")
    ap.add_argument("--previous", type=Path, default=PREV_DEFAULT)
    ap.add_argument("--old-snapshot", type=Path, default=SNAP_DEFAULT,
                    help="snapshot of the official data the previous pack was built from")
    ap.add_argument("--tm", type=Path, default=layers.REPO / "tm")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--order", default="manual,v152")
    ap.add_argument("--base", choices=("auto", "official"), default="auto")
    ap.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    ap.add_argument("--limit", type=int, default=0, help="debug: first N bundles")
    ap.add_argument("--no-rulings", action="store_true", help="regression: write TM values as they are")
    args = ap.parse_args(argv)
    order = tuple(s.strip() for s in args.order.split(",") if s.strip())
    old = json.loads(args.old_snapshot.read_text(encoding="utf-8"))["files"]

    tasks, missing = [], []
    for ck, bh in targets(args.tm, args.previous, args.official):
        if bh is None:
            missing.append(ck)
            continue
        tasks.append((ck, bh, str(args.official / ck / bh / "__data"), str(args.previous), args.base,
                      str(args.out), old.get(f"bundles/{ck}/{bh}/__data"), not args.no_rulings))
    if args.limit:
        tasks = tasks[:args.limit]

    results = []
    with ProcessPoolExecutor(args.jobs, initializer=_init, initargs=(str(args.tm), order)) as ex:
        futs = [ex.submit(process, t) for t in tasks]
        for i, f in enumerate(as_completed(futs), 1):
            results.append(f.result())
            if i % 100 == 0:
                print(f"  {i}/{len(tasks)}", file=sys.stderr)

    total = Counter()
    for r in results:
        total.update(r["st"])
        total[f"base_{r.get('base')}"] += 1
        total[f"written_{r.get('written')}"] += 1
        if r["error"]:
            total["errors"] += 1
    report = {"order": list(order), "base_mode": args.base, "rulings": not args.no_rulings, "total": dict(total),
              "official_missing_containers": missing,
              "errors": [{"ck": r["ck"], "bh": r["bh"], "error": r["error"]} for r in results if r["error"]],
              "stale": [dict(s, ck=r["ck"]) for r in results for s in r["stale"]],
              "assets_todo": [{"ck": r["ck"], "bh": r["bh"], "items": r["assets_todo"]}
                              for r in results if r["assets_todo"]],
              "bundles": [{k: r.get(k) for k in ("ck", "bh", "kind", "base", "written", "st")} for r in results]}
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "bundle-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(report["total"], ensure_ascii=False))
    return 1 if report["errors"] else 0


if __name__ == "__main__":
    sys.exit(main())
