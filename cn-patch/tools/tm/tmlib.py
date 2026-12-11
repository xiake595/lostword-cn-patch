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

_ESC = {"\\": "\\\\", "\t": "\\t", "\r": "\\r", "\n": "\\n"}
_UNESC = {"\\\\": "\\", "\\t": "\t", "\\r": "\r", "\\n": "\n"}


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


def cjk_ratio(s: str) -> float:
    if not s:
        return 0.0
    cjk = sum(1 for ch in s if "\u4e00" <= ch <= "\u9fff")
    return cjk / len(s)
