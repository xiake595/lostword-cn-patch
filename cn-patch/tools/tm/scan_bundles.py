"""Classify the 702 CN bundles: how many assets, and which contain story text
(`m_text`/`m_name` MonoBehaviour) vs UI (`m_Text`) vs raw images.
"""
import csv, io, json, zipfile
from pathlib import Path

import UnityPy

REPO = Path(__file__).resolve().parents[3]
_WORK_DEFAULT = REPO.parent / "work"
try:  # 本机配置优先（tools/tlw.local.json），缺省回落到仓库旁的 work/
    import sys
    sys.path.insert(0, str(REPO / "tools"))
    import tlwconfig  # noqa: E402
    WORK = Path(tlwconfig.config.get("paths", {}).get("work") or _WORK_DEFAULT)
except Exception:  # noqa: BLE001
    WORK = _WORK_DEFAULT
PACK = REPO / "integrated" / "assets" / "lwlocal.zip"
OUT = WORK / "mumu-diff" / "bundle-scan.csv"

z = zipfile.ZipFile(PACK)
names = [n for n in z.namelist() if n.startswith("lwlocal/bundles/") and n.endswith("/__data")]
rows = []
for i, n in enumerate(names):
    data = z.read(n)
    story = ui = img = textasset = 0
    sample = []
    try:
        env = UnityPy.load(data)
        for obj in env.objects:
            t = obj.type.name
            if t == "Texture2D" or t == "Sprite":
                img += 1
                continue
            if t == "TextAsset":
                textasset += 1
                if not sample:
                    sample.append(f"TextAsset:{obj.peek_name()}")
                continue
            if t in ("MonoBehaviour", "GameObject"):
                try:
                    d = obj.read()
                except Exception:  # noqa: BLE001
                    continue
                txt = getattr(d, "m_Text", None) or getattr(d, "text", None)
                if isinstance(txt, str) and txt:
                    ui += 1
                    if not sample:
                        sample.append(f"UI:{getattr(d, 'm_Name', '')[:40]}:{txt[:30]}")
                else:
                    name = getattr(d, "m_Name", "") or ""
                    if getattr(d, "m_text", None) is not None or getattr(d, "m_strfst", None) is not None:
                        story += 1
                        if not sample:
                            sample.append(f"STORY:{name[:40]}")
    except Exception as exc:  # noqa: BLE001
        rows.append([n, -1, 0, 0, 0, 0, f"{type(exc).__name__}: {exc}"])
        continue
    rows.append([n.split("/")[2] + "/" + n.split("/")[3], len(env.objects), story, ui, img, textasset,
                 " | ".join(sample)])
    if (i + 1) % 100 == 0:
        print(i + 1, flush=True)

with open(OUT, "w", encoding="utf-8", newline="") as fh:
    w = csv.writer(fh)
    w.writerow(["bundle", "objects", "story", "ui", "img", "textasset", "sample"])
    w.writerows(rows)
print(json.dumps({"bundles": len(rows),
                  "with_story": sum(1 for r in rows if r[2] > 0),
                  "with_ui": sum(1 for r in rows if r[3] > 0),
                  "errors": sum(1 for r in rows if r[1] < 0)}, ensure_ascii=False))
