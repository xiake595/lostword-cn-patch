#!/usr/bin/env python3
"""Local machine configuration for TLW patch tooling (T0.3).

The repository must stay free of author-specific absolute paths, device serials and
SDK locations. Everything machine-specific lives in ``tlw.local.json`` (git-ignored),
seeded from ``tlw.local.example.json``.

Lookup order:
  1. ``$TLW_CONFIG`` (explicit file)
  2. ``tlw.local.json`` in the current directory or any parent
  3. ``tlw.local.json`` in the repository root (parent of this file's package)
  4. defaults from ``tlw.local.example.json``

Usage::

    from tlwconfig import config
    adb = config.adb()
    serial = config.serial("test")
    pkg = config.package("coexist")
"""
from __future__ import annotations

import json
import os
import shutil
from pathlib import Path
from typing import Any

EXAMPLE_NAME = "tlw.local.example.json"
LOCAL_NAME = "tlw.local.json"


def repo_root() -> Path:
    return Path(__file__).resolve().parents[1]


def _candidates() -> list[Path]:
    out: list[Path] = []
    env = os.environ.get("TLW_CONFIG")
    if env:
        out.append(Path(env).expanduser())
    here = Path.cwd().resolve()
    for parent in (here, *here.parents):
        cand = parent / LOCAL_NAME
        if cand.is_file():
            out.append(cand)
            break
    out.append(repo_root() / LOCAL_NAME)
    return out


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    merged = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _deep_merge(merged[key], value)
        else:
            merged[key] = value
    return merged


class Config:
    def __init__(self) -> None:
        example = repo_root() / EXAMPLE_NAME
        self.data: dict[str, Any] = {}
        self.source: Path | None = None
        if example.is_file():
            self.data = json.loads(example.read_text(encoding="utf-8"))
        for cand in _candidates():
            if cand.is_file():
                self.data = _deep_merge(self.data, json.loads(cand.read_text(encoding="utf-8")))
                self.source = cand
                break

    # -- generic access -----------------------------------------------------
    def get(self, dotted: str, default: Any = None) -> Any:
        node: Any = self.data
        for part in dotted.split("."):
            if not isinstance(node, dict) or part not in node:
                return default
            node = node[part]
        return node

    # -- convenience --------------------------------------------------------
    def adb(self) -> str:
        configured = self.get("adb") or os.environ.get("ADB")
        if configured and Path(configured).exists():
            return str(configured)
        found = shutil.which("adb")
        if found:
            return found
        sdk = self.get("toolchain.sdk")
        if sdk:
            cand = Path(sdk) / "platform-tools" / ("adb.exe" if os.name == "nt" else "adb")
            if cand.exists():
                return str(cand)
        raise SystemExit(
            "找不到 adb：请设置 tlw.local.json 的 adb，或环境变量 ADB"
        )

    def serial(self, role: str = "default") -> str:
        if role == "default":
            return str(self.get("devices.default", ""))
        values = self.get(f"devices.{role}") or []
        if isinstance(values, str):
            return values
        if not values:
            raise SystemExit(f"tlw.local.json 中没有 devices.{role}")
        return str(values[0])

    def package(self, role: str = "official") -> str:
        pkg = self.get(f"packages.{role}")
        if not pkg:
            raise SystemExit(f"tlw.local.json 中没有 packages.{role}")
        return str(pkg)

    def baseline(self, *parts: str) -> Path:
        root = self.get("baseline")
        base = repo_root() / root if root else repo_root() / "work" / "baseline-1.58.0"
        return base.joinpath(*parts)

    def tool(self, dotted: str) -> str:
        value = self.get(dotted)
        if value and not Path(value).is_absolute():
            value = str(repo_root() / value)
        return str(value or "")


config = Config()
