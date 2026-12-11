"""Shared TSV escaping for the TM files (T1.2–T1.4 write, T1.5/T2 read).

Plain TSV cannot carry tabs or newlines inside a value, but game strings do
(descriptions, dialogue). Write every field through :func:`esc` and read it back
through :func:`unesc`. Backslash is escaped first so the transform is reversible.

    \\  ->  \\
    TAB ->  \t
    CR  ->  \r
    LF  ->  \n
"""
from __future__ import annotations

HEADER = ["key", "en", "jp", "cn", "status", "source", "note"]

_ESC = {"\\": "\\\\", "\t": "\\t", "\r": "\\r", "\n": "\\n", "\x1b": "\\x1b", "\x00": "\\x00"}
_UNESC = {"\\\\": "\\", "\\t": "\t", "\\r": "\r", "\\n": "\n"}
_UNESC4 = {"\\x1b": "\x1b", "\\x00": "\x00"}


def esc(value) -> str:
    if value is None:
        return ""
    s = str(value)
    out = []
    for ch in s:
        out.append(_ESC.get(ch, ch))
    return "".join(out)


def unesc(value: str) -> str:
    if not value or "\\" not in value:
        return value
    out = []
    i = 0
    while i < len(value):
        four = value[i:i + 4]
        if four in _UNESC4:  # story_extract escapes the \x1b control code (player name) this way
            out.append(_UNESC4[four])
            i += 4
            continue
        two = value[i:i + 2]
        if two in _UNESC:
            out.append(_UNESC[two])
            i += 2
        else:
            out.append(value[i])
            i += 1
    return "".join(out)


def row(fields) -> str:
    return "\t".join(esc(f) for f in fields)


def parse_line(line: str) -> list[str]:
    return [unesc(p) for p in line.split("\t")]


def read_tsv(path):
    """Yield field lists (unescaped) skipping the header."""
    with open(path, encoding="utf-8", newline="\n") as fh:
        first = True
        for line in fh:
            line = line.rstrip("\r\n")
            if first:
                first = False
                continue
            if not line:
                continue
            yield parse_line(line)


def prune_tsv(dir_path, keep: set[str]) -> list[str]:
    """Delete `*.tsv` files in `dir_path` whose name is not in `keep` (F1).

    Extractors must call this after writing so a table that is no longer produced
    (dropped column, table no longer inherited) does not leave a stale TSV behind.
    """
    from pathlib import Path

    removed = []
    d = Path(dir_path)
    if not d.is_dir():
        return removed
    for p in sorted(d.glob("*.tsv")):
        if p.name not in keep:
            p.unlink()
            removed.append(p.name)
    return removed


def cjk_ratio(s: str) -> float:
    if not s:
        return 0.0
    cjk = sum(1 for ch in s if "\u4e00" <= ch <= "\u9fff")
    return cjk / len(s)
