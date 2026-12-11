"""T2.4: lint the translations that are about to be written into the game.

    python cn-patch/tools/build/lint.py
    python cn-patch/tools/build/lint.py --kind story --tm tm

The input is the *merged* TM (manual > cn_inherit > v152, see ``layers.py``) after
maintainer rulings, i.e. the exact strings the writer will put into the master
tables, the UI bundles and the story bundles.  Fatal findings make the build fail
(``build_pack.py`` runs this before writing); warnings are only recorded.

Report: ``out/lint/report.tsv`` (one row per finding) and a JSON summary on stdout.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "tm"))
sys.path.insert(0, str(REPO / "tools"))

import layers  # noqa: E402
import rulings  # noqa: E402

# The CN replacement font: bundle 314db829.../4f7a2872..., object DFTFLeiShoStdN-W7.
FONT_BUNDLE = "lwlocal/bundles/314db829d8c817469b7b016950eedc3e/4f7a28726011db3e8c19e2da6e271e53/__data"
FONT_NAME = "DFTFLeiShoStdN-W7"

KANA = re.compile(r"[\u3040-\u30ff\u31f0-\u31ff\uff66-\uff9f]")
CJK = re.compile(r"[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff]")
ESCAPE = re.compile(r"\x1b[0-9A-Za-z]*")
TAG = re.compile(r"<[^>]*>")
BRACE = re.compile(r"\{[^{}]*\}")
PERCENT = re.compile(r"%%|%[sd]")
TAGNAME = re.compile(r"<(/?)([A-Za-z]+)")
BANNED = ("失落之语",)  # literal "Lost Word" in CN lore; the game's name is 东方归言录
# The katakana long sound mark and iteration marks are punctuation in practice
# (「可乐好温啊ー！」 is a published v1.5.2 line), not leftover kana.
KANA_PUNCT = set("\u30fc\u30fd\u30fe")


def stripped(text: str) -> str:
    return TAG.sub("", ESCAPE.sub("", text))


def tag_balance(text: str) -> dict[str, int]:
    """opens - closes per tag name; all values must be 0."""
    out: dict[str, int] = {}
    for close, name in TAGNAME.findall(text):
        out[name] = out.get(name, 0) + (-1 if close else 1)
    return {k: v for k, v in out.items() if v}


def placeholders(text: str) -> tuple[list[str], list[str], list[str]]:
    return (sorted(BRACE.findall(text)), sorted(PERCENT.findall(text)), sorted(ESCAPE.findall(text)))


def kana_ratio(text: str) -> float:
    t = stripped(text)
    letters = [ch for ch in t if not ch.isspace() and ch not in KANA_PUNCT]
    if not letters:
        return 0.0
    return sum(1 for ch in letters if KANA.match(ch)) / len(letters)


def load_glyphs(pack: Path, cache: Path) -> set[int]:
    if cache.exists():
        return set(json.loads(cache.read_text(encoding="utf-8")))
    import UnityPy  # noqa: PLC0415

    data = zipfile.ZipFile(pack).read(FONT_BUNDLE)
    fonts = [o.read() for o in UnityPy.load(data).objects if o.type.name == "Font"]
    font = next(t for t in fonts if t.m_Name == FONT_NAME)
    cps = font_codepoints(bytes(font.m_FontData))
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(sorted(cps)), encoding="utf-8")
    return cps


def font_codepoints(fd: bytes) -> set[int]:
    """TrueType/OpenType cmap formats 4, 6 and 12 (enough for the CN font)."""
    def u16(o: int) -> int:
        return int.from_bytes(fd[o:o + 2], "big")

    def u32(o: int) -> int:
        return int.from_bytes(fd[o:o + 4], "big")

    cps: set[int] = set()
    cmap = next(u32(12 + i * 16 + 8) for i in range(u16(4)) if fd[12 + i * 16:16 + i * 16] == b"cmap")
    for i in range(u16(cmap + 2)):
        off = cmap + u32(cmap + 4 + i * 8 + 4)
        fmt = u16(off)
        if fmt == 4:
            seg = u16(off + 6) // 2
            ends = [u16(off + 14 + 2 * j) for j in range(seg)]
            starts = [u16(off + 16 + seg * 2 + 2 * j) for j in range(seg)]
            for s, e in zip(starts, ends):
                if not (s == 0xFFFF and e == 0xFFFF):
                    cps.update(range(s, e + 1))
        elif fmt == 12:
            for j in range(u32(off + 12)):
                b = off + 16 + j * 12
                cps.update(range(u32(b), u32(b + 4) + 1))
        elif fmt == 6:
            first, count = u16(off + 6), u16(off + 8)
            cps.update(range(first, first + count))
    return cps


def check(en: str, cn: str, glyphs: set[int]) -> list[tuple[str, str, str]]:
    """Return [(check, severity, detail)]."""
    out: list[tuple[str, str, str]] = []
    p_en, p_cn = placeholders(en), placeholders(cn)
    if p_en != p_cn:
        # CN wording may add/repeat values (e.g. 「{1}% 概率」 reorders {0}/{1}) or use a
        # different format spec; a human must look, but it is not a build blocker.
        out.append(("placeholder", "warning", f"en={p_en} cn={p_cn}"))
    unbalanced = tag_balance(cn)
    if unbalanced:
        out.append(("tag_balance", "fatal", f"cn 标签不平衡：{unbalanced}"))
    if en.count("\n") != cn.count("\n"):
        out.append(("newline", "warning", f"en={en.count(chr(10))} cn={cn.count(chr(10))}"))
    ratio = kana_ratio(cn)
    if ratio > 0.05:
        out.append(("kana", "warning", f"{ratio:.0%} 假名"))
    missing = sorted({ord(ch) for ch in stripped(cn)
                      if ord(ch) >= 0x2E80 and ord(ch) not in glyphs})
    if missing:
        out.append(("font", "fatal", "缺字形：" + " ".join(f"U+{c:04X}" for c in missing[:12])))
    if not CJK.search(cn) and re.search(r"[A-Za-z]", cn):
        out.append(("pure_english", "warning", "译文无中文"))
    if "\u30fb" in cn:
        out.append(("middle_dot", "warning", "用了 U+30FB ・"))
    for term in BANNED:
        if term in cn:
            out.append(("glossary", "warning", f"含「{term}」"))
    if len(cn) > max(2 * len(en), len(en) + 40):
        out.append(("overflow", "warning", f"长度 {len(cn)} vs 英文 {len(en)}"))
    return out


KINDS = ("master", "ui", "story")


def cells(tm: Path, kind: str, order) -> list[tuple[str, str, str, str]]:
    merged, stats = layers.load(tm, kind, order=order)
    rows = []
    for key, cell in merged.items():
        cn = layers.finalize(cell.en, cell.cn, True)
        if cn and cn != cell.en:
            rows.append((key, cell.en, cn, cell.status))
    return rows


def run(tm: Path, kinds=KINDS, order=layers.DEFAULT_ORDER, pack: Path | None = None,
        report: Path | None = None) -> dict:
    pack = pack or REPO / "integrated" / "assets" / "lwlocal.zip"
    report = report or REPO / "out" / "lint" / "report.tsv"
    glyphs = load_glyphs(pack, REPO / "out" / "lint" / "glyphs.json")

    by_check: dict[str, int] = {}
    by_kind: dict[str, int] = {}
    fatal = total = 0
    report.parent.mkdir(parents=True, exist_ok=True)
    with report.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write("kind\tkey\ten\tcn\tcheck\tseverity\tdetail\n")
        for kind in kinds:
            rows = cells(tm, kind, order)
            total += len(rows)
            for key, en, cn, _status in rows:
                for chk, sev, detail in check(en, cn, glyphs):
                    fh.write("\t".join(x.replace("\t", " ").replace("\n", "\\n")
                                       for x in (kind, key, en, cn, chk, sev, detail)) + "\n")
                    by_check[chk] = by_check.get(chk, 0) + 1
                    by_kind[kind] = by_kind.get(kind, 0) + 1
                    fatal += sev == "fatal"
    return {"cells": total, "findings": sum(by_check.values()),
            "fatal": fatal, "by_check": by_check, "by_kind": by_kind, "report": str(report)}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tm", type=Path, default=REPO / "tm")
    ap.add_argument("--kind", choices=KINDS + ("all",), default="all")
    ap.add_argument("--order", default=",".join(layers.DEFAULT_ORDER))
    ap.add_argument("--pack", type=Path, help="datapack zip that carries the CN font (default integrated/assets/lwlocal.zip)")
    ap.add_argument("--report", type=Path)
    args = ap.parse_args(argv)
    kinds = KINDS if args.kind == "all" else (args.kind,)
    order = tuple(s.strip() for s in args.order.split(",") if s.strip())
    summary = run(args.tm, kinds, order, args.pack, args.report)
    print(json.dumps(summary, ensure_ascii=False))
    return 1 if summary["fatal"] else 0


if __name__ == "__main__":
    sys.exit(main())
