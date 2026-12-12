# -*- coding: utf-8 -*-
"""T4.5：用国服剧情文本回填 tm/story/*.tsv 的未译行（B 型硬编码）。

配对键：`story:<asset_key>:<ordinal>:<field>` 的 ordinal = 该 asset 内 m_odrlist
顺序展开后的**行序号**（1 基），与 story_extract.py / story_cn_extract.py 的
产物完全一致。

国服剧情文本来源两种：
  * 国服客户端安装包自带 bundle（assets/assetbundle/）——1.58 实测 1,646 个 asset；
  * 国服 UnityCache（若存在剧情 bundle）。
两者都归一化为每 asset 一行：{"asset_key","path","fields":[{"field","text"}]}。

回填规则（默认保守）：
  * 只处理 status=untranslated 且 cn 为空或与 en 相同的行；
  * 只回填 --fields 指定的字段（默认 m_text；m_name 等可选）；
  * 结构保护：同一 (asset, field) 在 TM 的行数与国服行数必须相等，
    否则整组跳过（--allow-partial 可关闭）；
  * CN 文本必须含 CJK 且与 en 不同，否则跳过。

用法：
  python cn-patch/tools/tm/story_cn_fill.py --cn work/cn-story-apk.assets.jsonl --tm tm/story --dry-run
  python cn-patch/tools/tm/story_cn_fill.py --cn ... --tm tm/story --report out/cn_fill_report.json
"""
import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from story_extract import esc_tsv  # noqa: E402

CJK = re.compile(r"[\u4e00-\u9fff]")
KEY_RE = re.compile(r"^story:(.+):(\d+):([a-z_]+)$")
DEFAULT_FIELDS = "m_text"


def load_cn(path: Path) -> dict[str, list[tuple[str, str]]]:
    out: dict[str, list[tuple[str, str]]] = {}
    for line in path.open(encoding="utf-8"):
        line = line.strip()
        if not line:
            continue
        rec = json.loads(line)
        out[rec["asset_key"]] = [(f["field"], f["text"]) for f in rec["fields"]]
    return out


def cn_counts(cn: dict[str, list[tuple[str, str]]]) -> Counter:
    c = Counter()
    for asset, rows in cn.items():
        for field, _ in rows:
            c[(asset, field)] += 1
    return c


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cn", type=Path, required=True)
    ap.add_argument("--tm", type=Path, required=True)
    ap.add_argument("--fields", default=DEFAULT_FIELDS, help="comma separated field list")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--allow-partial", action="store_true", help="skip structure guard")
    ap.add_argument("--report", type=Path)
    a = ap.parse_args(argv)

    fields = {f.strip() for f in a.fields.split(",") if f.strip()}
    cn = load_cn(a.cn)
    cn_c = cn_counts(cn)

    # per (asset, field) TM row counts over the whole TM (not just untranslated)
    tm_c = Counter()
    files = sorted(a.tm.glob("*.tsv"))
    parsed = []
    for f in files:
        lines = f.read_text(encoding="utf-8").splitlines()
        if not lines:
            continue
        body = [ln.split("\t") for ln in lines[1:]]
        for parts in body:
            if len(parts) < 6:
                continue
            m = KEY_RE.match(parts[0])
            if not m:
                continue
            tm_c[(m.group(1), m.group(3))] += 1
        parsed.append((f, lines[0], body))

    valid_groups = {k for k, n in tm_c.items() if cn_c.get(k, -1) == n}
    stats = Counter()
    per_file = []
    examples = []
    for f, header, body in parsed:
        out_lines = [header]
        changed = 0
        for parts in body:
            if len(parts) < 6:
                out_lines.append("\t".join(parts))
                stats["bad_row"] += 1
                continue
            key, en, jp, cnv, status, source = parts[0], parts[1], parts[2], parts[3], parts[4], parts[5]
            note = parts[6] if len(parts) > 6 else ""
            m = KEY_RE.match(key)
            if not m:
                out_lines.append("\t".join(parts))
                stats["bad_key"] += 1
                continue
            asset, ordinal, field = m.group(1), int(m.group(2)), m.group(3)
            if status != "untranslated" or field not in fields:
                out_lines.append("\t".join(parts))
                stats["skip_status_or_field"] += 1
                continue
            if cnv.strip() not in ("", en.strip()):
                out_lines.append("\t".join(parts))
                stats["skip_has_cn"] += 1
                continue
            if not a.allow_partial and (asset, field) not in valid_groups:
                out_lines.append("\t".join(parts))
                stats["skip_structure"] += 1
                continue
            rows = cn.get(asset)
            if not rows:
                out_lines.append("\t".join(parts))
                stats["no_asset"] += 1
                continue
            if ordinal < 1 or ordinal > len(rows):
                out_lines.append("\t".join(parts))
                stats["no_ordinal"] += 1
                continue
            cf, ct = rows[ordinal - 1]
            ct = ct or ""
            if cf != field or not CJK.search(ct) or ct.strip() == en.strip():
                out_lines.append("\t".join(parts))
                stats["no_text"] += 1
                continue
            new_note = (note + "; " if note else "") + "cn-story"
            out_lines.append("\t".join([key, en, jp, esc_tsv(ct), "translated", "cn_inherit", new_note]))
            changed += 1
            stats["filled"] += 1
            stats["filled_" + field] += 1
            if len(examples) < 8:
                examples.append((key, en[:60], ct[:60]))
        if changed:
            stats["files_changed"] += 1
            per_file.append({"file": f.name, "filled": changed})
            if not a.dry_run:
                tmp = f.with_suffix(".tsv.tmp")
                tmp.write_text("\n".join(out_lines) + "\n", encoding="utf-8", newline="\n")
                tmp.replace(f)

    report = {"cn_assets": len(cn), "tm_files": len(files), "fields": sorted(fields),
              "structure_groups": len(valid_groups), "stats": dict(stats),
              "files": per_file, "examples": examples}
    print(json.dumps({k: v for k, v in report.items() if k not in ("files", "examples")},
                     ensure_ascii=False))
    for ex in examples:
        print("  ", ex, file=sys.stderr)
    if a.report:
        a.report.parent.mkdir(parents=True, exist_ok=True)
        a.report.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
