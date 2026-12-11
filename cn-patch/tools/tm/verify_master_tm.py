"""Verify tm/master reproduces every v1.5.2 CN cell (T1.2 acceptance)."""
import json, sys, zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "master"))
import lwmaster  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parent))
from tmlib import read_tsv  # noqa: E402

REPO = Path(__file__).resolve().parents[3]
_WORK_DEFAULT = REPO.parent / "work"
try:  # 本机配置优先（tools/tlw.local.json），缺省回落到仓库旁的 work/
    sys.path.insert(0, str(REPO / "tools"))
    import tlwconfig  # noqa: E402
    WORK = Path(tlwconfig.config.get("paths", {}).get("work") or _WORK_DEFAULT)
except Exception:  # noqa: BLE001
    WORK = _WORK_DEFAULT
BASE = WORK / "baseline-1.58.0"
PACK = REPO / "integrated" / "assets" / "lwlocal.zip"
REPO = Path(__file__).resolve().parents[3]
_WORK_DEFAULT = REPO.parent / "work"
try:  # 本机配置优先（tools/tlw.local.json），缺省回落到仓库旁的 work/
    sys.path.insert(0, str(REPO / "tools"))
    import tlwconfig  # noqa: E402
    WORK = Path(tlwconfig.config.get("paths", {}).get("work") or _WORK_DEFAULT)
except Exception:  # noqa: BLE001
    WORK = _WORK_DEFAULT
SCHEMA = REPO / "cn-patch" / "schema" / "1.58.0"
TM = REPO / "tm" / "master"

cat = json.loads((BASE / "cache" / "6d7c73da9f77e827b76d4bf384bb509b").read_text(encoding="utf-8"))
want = {}
for tsv in TM.glob("*.tsv"):
    for p in read_tsv(tsv):
        if len(p) >= 4:
            want[p[0]] = p[3]

zipf = zipfile.ZipFile(PACK)
pack = {n.rsplit("/", 1)[1]: n for n in zipf.namelist() if n.startswith("lwlocal/master/")}
checked = diff = 0
for info in cat["AssetInfos"]:
    table = info["AssetPaths"][0].rsplit("/", 1)[1][:-6]
    name = pack.get(info["Name"])
    schema = SCHEMA / f"{table}.json"
    if not name or not schema.exists():
        continue
    cols = [c for c in json.loads(schema.read_text(encoding="utf-8")) if c["is_text"]]
    rows = lwmaster.load_master(zipf.read(name), name=table).rows()
    for rid, row in rows.items():
        for col in cols:
            idx = col["index"]
            if idx >= len(row.items):
                continue
            zh = lwmaster.to_py(row.items[idx])
            if not isinstance(zh, str):
                continue
            key = f"master:{table}:{rid}:{idx}"
            if key in want:
                checked += 1
                if want[key] != zh.replace("\r\n", "\n"):
                    diff += 1
print(json.dumps({"checked": checked, "diff": diff}, ensure_ascii=False))
