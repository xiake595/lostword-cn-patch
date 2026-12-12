# -*- coding: utf-8 -*-
"""T4.5 前置：从国服/国际服 UnityCache 或客户端 APK 抽剧情文本（按 asset_key + ordinal）。

复用 `story_extract.py` 的判定与归一化：ComicScript 的 m_odrlist 决定文本行顺序，
AssetBundle m_Container 反查 asset 路径，`norm_asset_key` 归一化。

输出 JSONL（每行一个 asset）：
  {"asset_key": "...", "path": "assets/east/comics/uo/main0/...", "fields": [{"field":"m_text","text":"..."}, ...]}

两种来源：
  * UnityCache/Shared 目录（国服/国际服下载缓存）：
      python cn-patch/tools/tm/story_cn_extract.py --src <UnityCache/Shared> --out out/cn-story.jsonl
  * 客户端安装包（国服 1.58 实测剧情文本随包分发，在 assets/assetbundle/ 下）：
      python cn-patch/tools/tm/story_cn_extract.py --apk base.apk --out out/cn-story.jsonl
"""
import argparse
import json
import os
import sys
import time
import zipfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import story_extract  # noqa: E402  (FIELDS / norm_asset_key)


def _assets_from_bytes(data: bytes) -> list[dict]:
    import UnityPy

    env = UnityPy.load(data)
    objs = {o.path_id: o for o in env.objects}
    comic = {}
    for o in env.objects:
        if o.type.name == "MonoBehaviour":
            try:
                tt = o.read_typetree()
            except Exception:  # noqa: BLE001
                continue
            if "m_odrlist" in tt:
                comic[o.path_id] = tt
    if not comic:
        return []
    path_by_pid = {}
    for o in env.objects:
        if o.type.name == "AssetBundle":
            try:
                tt = o.read_typetree()
            except Exception:  # noqa: BLE001
                continue
            for name, info in tt.get("m_Container") or []:
                pid = info["asset"]["m_PathID"]
                if pid in comic and pid not in path_by_pid:
                    path_by_pid[pid] = name
    assets = []
    for pid, tt in comic.items():
        path = path_by_pid.get(pid)
        if path is None:
            continue
        fields = []
        for ref in tt.get("m_odrlist") or []:
            eo = objs.get(ref.get("m_PathID"))
            if eo is None:
                continue
            try:
                ett = eo.read_typetree()
            except Exception:  # noqa: BLE001
                continue
            for f in story_extract.FIELDS:
                if f in ett:
                    v = ett[f]
                    if v is None:
                        v = ""
                    if not isinstance(v, str):
                        v = str(v)
                    fields.append({"field": f, "text": v})
        assets.append({"asset_key": story_extract.norm_asset_key(path),
                       "path": path, "fields": fields})
    return assets


def _one(args):
    path_s, = args
    p = Path(path_s)
    try:
        assets = _assets_from_bytes(p.read_bytes())
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "path": path_s, "error": f"{type(e).__name__}: {e}"}
    if not assets:
        return {"ok": True, "story": False, "path": path_s}
    return {"ok": True, "story": True, "path": path_s, "assets": assets}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--src", type=Path, help="UnityCache/Shared 目录")
    src.add_argument("--apk", type=Path, help="客户端 APK（读 assets/assetbundle/）")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--jobs", type=int, default=min(8, os.cpu_count() or 4))
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args(argv)

    a.out.parent.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    n_bundles = n_story = n_assets = n_fields = 0
    errors = []

    def emit(res) -> None:
        nonlocal n_bundles, n_story, n_assets, n_fields
        if not res["ok"]:
            errors.append({"path": res["path"], "error": res["error"]})
            return
        n_bundles += 1
        if not res.get("story"):
            return
        n_story += 1
        for asset in res["assets"]:
            if not asset["fields"]:
                continue
            n_assets += 1
            n_fields += len(asset["fields"])
            out.write(json.dumps(asset, ensure_ascii=False) + "\n")

    with a.out.open("w", encoding="utf-8") as out:
        if a.apk:
            with zipfile.ZipFile(a.apk) as z:
                names = sorted(n for n in z.namelist() if n.startswith("assets/assetbundle/"))
                if a.limit:
                    names = names[: a.limit]
                for i, n in enumerate(names, 1):
                    try:
                        assets = _assets_from_bytes(z.read(n))
                        emit({"ok": True, "story": bool(assets), "path": n, "assets": assets})
                    except Exception as e:  # noqa: BLE001
                        emit({"ok": False, "path": n, "error": f"{type(e).__name__}: {e}"})
                    if i % 500 == 0:
                        print(f"  {i}/{len(names)} apk bundles, story={n_story}, assets={n_assets}",
                              file=sys.stderr)
        else:
            files = [p for p in a.src.rglob("__data") if p.is_file()]
            if a.limit:
                files = files[: a.limit]
            with ProcessPoolExecutor(a.jobs) as ex:
                for i, res in enumerate(ex.map(_one, [(str(p),) for p in files], chunksize=8), 1):
                    emit(res)
                    if i % 500 == 0:
                        print(f"  {i}/{len(files)} bundles, story={n_story}, assets={n_assets}",
                              file=sys.stderr)

    print(json.dumps({"bundles_ok": n_bundles, "story_bundles": n_story, "assets": n_assets,
                      "fields": n_fields, "errors": len(errors), "seconds": round(time.time() - t0, 1)},
                     ensure_ascii=False))
    if errors:
        print(json.dumps(errors[:5], ensure_ascii=False), file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
