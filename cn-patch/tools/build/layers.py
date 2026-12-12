"""Translation-memory layers for the M2 write-back (T2.1/T2.2).

A layer is one TM source (``manual``, ``cn_inherit``, ``v152``...). Layers are
merged by priority: the first layer that has a usable translation for a key wins.
A cell is usable only when its status is in the layer's accepted set, its ``cn``
is non-empty and differs from ``en``.  A cn_inherit value must also contain
Chinese/Japanese characters: the CN server's own English, key names and "-"
placeholders it carries in some columns are not translations (M2 finding).

The ``en`` column is kept with every winner so the writer can refuse a stale
translation: the official text changed since the TM row was made.
"""
from __future__ import annotations

import re
import sys
from dataclasses import dataclass
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(HERE.parent / "tm"))
sys.path.insert(0, str(HERE.parent / "master"))
sys.path.insert(0, str(REPO / "tools"))

from tmlib import read_tsv  # noqa: E402
import rulings  # noqa: E402

# Statuses each source may contribute.  v152 "suspect" cells (kana residue) were
# shipped, so they stay; cn_inherit "suspect"/"misaligned" never do.
ACCEPT = {
    "manual": None,  # any status
    "cn_inherit": {"translated"},
    # "new": UI fields the official bundle leaves empty but v1.5.2 filled (94 cells)
    "v152": {"translated", "suspect", "new"},
    "mt": {"translated"},
}

# CJK ideographs + kana.  Fullwidth punctuation alone ("？？？") does not count.
_CJK = re.compile(r"[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff]")
NEEDS_CJK = {"cn_inherit"}

DEFAULT_ORDER = ("manual", "cn_inherit", "v152", "mt")  # MAINTENANCE-PLAN: manual > cn_inherit > v152 > mt
REGRESSION_ORDER = ("v152",)                       # T2.5: reproduce v1.5.2


def work_dir() -> Path:
    try:
        from tlwconfig import config  # noqa: PLC0415
        base = config.baseline()
        return base.parent
    except Exception:  # noqa: BLE001
        return REPO.parent / "work"


def baseline_dir() -> Path:
    try:
        from tlwconfig import config  # noqa: PLC0415
        return config.baseline()
    except Exception:  # noqa: BLE001
        return REPO.parent / "work" / "baseline-1.58.0"


def cn_client_dir() -> Path:
    """国服客户端解包目录（T4.1 角色名、T1.6 原文的来源）。"""
    import os  # noqa: PLC0415
    env = os.environ.get("TLW_CN_CLIENT")
    if env:
        return Path(env)
    return work_dir() / "cn-client"


@dataclass
class Cell:
    en: str
    cn: str
    source: str
    status: str


def norm(s: str) -> str:
    return s.replace("\r\n", "\n").replace("\r", "\n")


def finalize(en: str, cn: str | None, apply_rulings: bool = True) -> str | None:
    """Apply maintainer rulings (cn-patch/tools/tm/rulings.py) to a value about to be written.

    ``cn`` None means "no TM translation": only an exact-name ruling can fill it.
    Returns None when nothing should change.
    """
    if not apply_rulings:
        return cn
    fixed = rulings.norm_cn(cn) if cn is not None else None
    named = rulings.RULING_CN.get((en or "").strip())
    # exact-name ruling fills untranslated names and replaces wrong ones (Chiyari -> 千亦),
    # but keeps a translation that already contains the decided name (e.g. a CN title prefix)
    if named and (fixed is None or named not in fixed):
        return named
    return fixed


def layer_files(tm_root: Path, source: str, kind: str) -> list[Path]:
    """kind: 'master', 'ui' or 'story'.  manual/<kind>, mt/<kind>, v152 -> tm/<kind>, cn_inherit -> tm/cn_inherit."""
    if source == "manual":
        d = tm_root / "manual" / kind
    elif source == "cn_inherit":
        d = tm_root / "cn_inherit" if kind == "master" else None
    elif source == "v152":
        d = tm_root / kind
    elif source == "mt":
        d = tm_root / "mt" / kind
    else:
        raise ValueError(f"unknown TM source: {source}")
    return sorted(d.glob("*.tsv")) if d and d.is_dir() else []


def load(tm_root: Path, kind: str, order=DEFAULT_ORDER, keep=None) -> tuple[dict[str, Cell], dict]:
    """Return ({key: winning Cell}, stats).  ``keep(key)`` may filter keys early."""
    merged: dict[str, Cell] = {}
    stats = {"by_source": {}, "overridden": {}, "rejected_no_cjk": {}}
    for source in order:
        accept = ACCEPT[source]
        used = over = no_cjk = 0
        for f in layer_files(tm_root, source, kind):
            for p in read_tsv(f):
                if len(p) < 5:
                    continue
                key, en, _jp, cn, status = p[:5]
                if keep and not keep(key):
                    continue
                if accept is not None and status not in accept:
                    continue
                if not cn or norm(cn) == norm(en):
                    continue
                if source in NEEDS_CJK and not _CJK.search(cn):
                    no_cjk += 1
                    continue
                if key in merged:
                    if norm(merged[key].cn) != norm(cn):
                        over += 1
                    continue
                merged[key] = Cell(en, cn, source, status)
                used += 1
        stats["by_source"][source] = used
        stats["rejected_no_cjk"][source] = no_cjk
        stats["overridden"][source] = over  # lower-priority values that lost to a different winner
    return merged, stats
