"""Inventory clean game data, plan a patch migration, and write lwlocal.zip."""

import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
import shutil
import sys
import tempfile
from zipfile import BadZipFile, ZIP_DEFLATED, ZipFile, ZipInfo


PREFIX = "lwlocal/"
VERSION = PREFIX + "version.txt"
HEX = r"[0-9a-f]{32}"
MASTER = re.compile(rf"master/{HEX}")
BUNDLE = re.compile(rf"bundles/{HEX}/{HEX}/__data")
DIGEST = re.compile(r"[0-9a-f]{64}")
DIGEST_MD5 = re.compile(r"[0-9a-f]{32}")
VERSION_LABEL = re.compile(r"[A-Za-z0-9][A-Za-z0-9._+\-]{0,62}")
METADATA_TAG = "lostword-cn-diff-v1"
CHUNK_SIZE = 1024 * 1024


def resource_key(path):
    return bool(MASTER.fullmatch(path) or BUNDLE.fullmatch(path))


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        tmp = Path(stream.name)
    try:
        with tmp.open("w", encoding="utf-8", newline="\n") as stream:
            json.dump(data, stream, ensure_ascii=False, indent=2, sort_keys=True)
            stream.write("\n")
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def hash_stream(stream):
    digest = hashlib.sha256()
    for chunk in iter(lambda: stream.read(CHUNK_SIZE), b""):
        digest.update(chunk)
    return digest.hexdigest()


def hash_file(path):
    with path.open("rb") as stream:
        return hash_stream(stream)


def version_label(label):
    if not isinstance(label, str) or not VERSION_LABEL.fullmatch(label):
        raise ValueError(f"invalid version label: {label!r}")
    return label


def game_id(version, code):
    if type(code) is not int or code <= 0:
        raise ValueError("version code must be a positive integer")
    return {"version": version_label(version), "version_code": code}


def check_dependencies(dependencies):
    if not isinstance(dependencies, dict):
        raise ValueError("dependencies must be an object mapping bundle keys to arrays")
    for key, values in dependencies.items():
        if (not BUNDLE.fullmatch(key) or not isinstance(values, list)
                or any(not isinstance(dep, str) or not BUNDLE.fullmatch(dep) for dep in values)
                or len(values) != len(set(values))):
            raise ValueError(f"invalid dependency list for {key}")
    return {key: sorted(values) for key, values in dependencies.items()}


def snapshot(args):
    files = {}
    for directory, prefix, pattern, glob in (
        (args.master_dir, "master", MASTER, "*"),
        (args.bundle_dir, "bundles", BUNDLE, "*/*/__data"),
    ):
        if not directory.is_dir():
            raise ValueError(f"input directory is missing: {directory}")
        for path in directory.glob(glob):
            key = f"{prefix}/{path.relative_to(directory).as_posix()}"
            if pattern.fullmatch(key) and path.is_file():
                files[key] = hash_file(path)
    if not files:
        raise ValueError("snapshot contains no recognized game files")
    dependencies = check_dependencies(read_json(args.dependencies)) if args.dependencies else {}
    write_json(args.out, {
        "format": 1,
        "game": game_id(args.game_version, args.version_code),
        "files": files,
        "dependencies": dependencies,
    })
    print(f"Snapshot: {len(files)} files -> {args.out}")


def load_snapshot(path):
    data = read_json(path)
    if data["format"] != 1:
        raise ValueError(f"unsupported snapshot format: {path}")
    game = game_id(data["game"]["version"], data["game"]["version_code"])
    files = data["files"]
    if not isinstance(files, dict) or not files or any(
        not resource_key(key) or not isinstance(digest, str) or not DIGEST.fullmatch(digest)
        for key, digest in files.items()
    ):
        raise ValueError(f"invalid file inventory: {path}")
    return game, files, check_dependencies(data.get("dependencies", {}))


def inspect_archive(archive):
    """Check the layout shared by existing integrated packs and diff packs."""
    members = {}
    for item in archive.infolist():
        if item.is_dir():
            continue
        name = item.filename
        key = name.removeprefix(PREFIX)
        # Former releases included one or both manifests and pack-time __info.
        legacy = key in ("manifest.json", "master/manifest.json") or (
            key.endswith("/__info") and BUNDLE.fullmatch(key.removesuffix("__info") + "__data")
        )
        if not name.startswith(PREFIX) or not (name == VERSION or resource_key(key) or legacy):
            raise ValueError(f"unexpected ZIP member: {name}")
        if name in members:
            raise ValueError(f"duplicate ZIP member: {name}")
        if resource_key(key) and item.file_size == 0:
            raise ValueError(f"empty payload member: {name}")
        members[name] = item

    payload = {name: item for name, item in members.items() if resource_key(name[len(PREFIX):])}
    if not payload:
        raise ValueError("ZIP has no installable game resources")
    installed = {name: item for name, item in members.items() if not name.endswith("/__info")}
    shipped_masters = {name[len(PREFIX) + len("master/"):] for name in payload if name.startswith(PREFIX + "master/")}
    stats = {
        "entries": len(members),
        "installed_entries": len(installed),
        "masters": len(shipped_masters),
        "bundles": len(payload) - len(shipped_masters),
        "payload_bytes": sum(item.file_size for name, item in installed.items() if name != VERSION),
    }
    if archive.comment.startswith(METADATA_TAG.encode() + b"\n"):
        meta = json.loads(archive.comment.split(b"\n", 1)[1])
        stats["game"] = game_id(meta["game"]["version"], meta["game"]["version_code"])
        stats["cn_version"] = version_label(meta["cn_version"])
        if "master_base" in meta:  # T2.6/T2.7: official md5 each shipped master was built on
            base = meta["master_base"]
            if (not isinstance(base, dict) or set(base) != shipped_masters
                    or any(not isinstance(v, str) or not DIGEST_MD5.fullmatch(v) for v in base.values())):
                raise ValueError("diff ZIP master_base does not match the shipped master tables")
            stats["master_base"] = base
        if (VERSION not in members or members[VERSION].file_size > 128
                or archive.read(VERSION).decode("utf-8").strip() != stats["cn_version"]
                or len(payload) + 1 != len(members)):
            raise ValueError("diff ZIP metadata, version.txt or file layout does not match")
    return payload, stats


def dependency_issue(key, old_files, new_files, old_deps, new_deps):
    pending = [key]
    visited = set()
    while pending:
        dep = pending.pop()
        if dep in visited:
            continue
        visited.add(dep)
        if dep not in old_files or dep not in new_files or dep not in old_deps or dep not in new_deps:
            return "dependency_evidence_missing", dep
        if old_files[dep] != new_files[dep] or old_deps[dep] != new_deps[dep]:
            return "dependency_changed", dep
        pending.extend(old_deps[dep])
    return None, None


def migrated_files(directory, new_files):
    if directory is None:
        return {}
    if not directory.is_dir():
        raise ValueError(f"migration directory is missing: {directory}")
    files = {}
    for path in sorted(directory.rglob("*")):
        if not path.is_file():
            continue
        key = path.relative_to(directory).as_posix()
        if not resource_key(key) or key not in new_files:
            raise ValueError(f"migrated file has no matching new official target: {key}")
        if path.stat().st_size == 0 or hash_file(path) == new_files[key]:
            raise ValueError(f"migrated file is empty or identical to the official file: {key}")
        files[key] = path
    return files


def plan_entries(previous, old_files, new_files, old_deps, new_deps, migrated, across_builds):
    by_container = defaultdict(list)
    for key in sorted(new_files):
        if BUNDLE.fullmatch(key):
            by_container[key.split("/")[1]].append(key)
    plan = []
    for key in sorted(previous | migrated.keys()):
        old_hash, new_hash = old_files.get(key), new_files.get(key)
        row = {"key": key, "old_sha256": old_hash, "new_sha256": new_hash}
        if key in migrated:
            status = "migrated"
        elif new_hash is None:
            status = "new_baseline_missing"
            if BUNDLE.fullmatch(key):
                row["candidate_keys"] = by_container[key.split("/")[1]]
        elif old_hash is None:
            status = "old_baseline_missing"
        elif old_hash != new_hash:
            status = "original_changed"
        elif MASTER.fullmatch(key):
            status = "review_master" if across_builds else "reuse"
        else:
            issue, dep = dependency_issue(key, old_files, new_files, old_deps, new_deps)
            status = issue or "reuse"
            if issue:
                row["dependency"] = dep
        row["status"] = status
        plan.append(row)
    return plan


def zip_entry(name):
    # Fixed ordering, timestamp, permissions and compression for repeatable builds.
    entry = ZipInfo(name, (1980, 1, 1, 0, 0, 0))
    entry.create_system = 3
    entry.external_attr = 0o100644 << 16
    entry.compress_type = ZIP_DEFLATED
    return entry


def write_pack(path, version, game, archive, selected, migrated):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        tmp = Path(stream.name)
    try:
        with ZipFile(tmp, "w") as output:
            meta = {"game": game, "cn_version": version}
            output.comment = (METADATA_TAG + "\n" + json.dumps(meta, sort_keys=True)).encode("utf-8")
            output.writestr(zip_entry(VERSION), version + "\n")
            for key in selected:
                name = PREFIX + key
                source = migrated[key].open("rb") if key in migrated else archive.open(name)
                with source, output.open(zip_entry(name), "w") as dest:
                    shutil.copyfileobj(source, dest, CHUNK_SIZE)
        with ZipFile(tmp) as output:
            _, stats = inspect_archive(output)
        stats["sha256"] = hash_file(tmp)
        tmp.replace(path)
        return stats
    finally:
        tmp.unlink(missing_ok=True)


def pack(args):
    old_game, old_files, old_deps = load_snapshot(args.old_snapshot)
    new_game, new_files, new_deps = load_snapshot(args.new_snapshot)
    version = version_label(args.cn_version)
    migrated = migrated_files(args.migrated, new_files)
    output = args.out_dir / "lwlocal.zip"
    if output.resolve() == args.previous.resolve():
        raise ValueError("output ZIP must be separate from the previous ZIP")
    report = args.out_dir / "diff-report.json"
    with ZipFile(args.previous) as archive:
        old_pack, stats = inspect_archive(archive)
        if "game" in stats and stats["game"] != old_game:
            raise ValueError("previous diff ZIP does not match the old snapshot's game build")
        plan = plan_entries({name[len(PREFIX):] for name in old_pack}, old_files, new_files,
                            old_deps, new_deps, migrated, old_game != new_game)
        selected = [row["key"] for row in plan if row["status"] in ("reuse", "migrated")]
        summary = Counter(row["status"] for row in plan)
        result = {
            "old_game": old_game, "new_game": new_game, "cn_version": version,
            "summary": dict(summary), "entries": plan,
            "new_original_keys": sorted(new_files.keys() - old_files.keys() - migrated.keys()),
            "pack": None,
        }
        if args.report_only:
            write_json(report, result)
        elif selected:
            args.out_dir.mkdir(parents=True, exist_ok=True)
            result["pack"] = write_pack(output, version, new_game, archive, selected, migrated)
            write_json(report, result)
        else:
            write_json(report, result)
            raise ValueError(f"no eligible files; review {report} and rerun with migrated files")
    print(f"{dict(sorted(summary.items()))} -> {report}")
    if result["pack"]:
        print(f"Packed {len(selected)} resources -> {output} (SHA-256 {result['pack']['sha256']})")


def inspect(args):
    with ZipFile(args.zip) as archive:
        _, stats = inspect_archive(archive)
    if "game" in stats:
        stats["sha256"] = hash_file(args.zip)
    print(json.dumps(stats, sort_keys=True))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    snap = sub.add_parser("snapshot", help="hash a clean game's cache files")
    snap.add_argument("--master-dir", required=True, type=Path)
    snap.add_argument("--bundle-dir", required=True, type=Path)
    snap.add_argument("--game-version", required=True)
    snap.add_argument("--version-code", required=True, type=int)
    snap.add_argument("--dependencies", type=Path)
    snap.add_argument("--out", required=True, type=Path)
    snap.set_defaults(run=snapshot)
    diff = sub.add_parser("pack", help="compare snapshots and assemble a new patch")
    diff.add_argument("--old-snapshot", required=True, type=Path)
    diff.add_argument("--new-snapshot", required=True, type=Path)
    diff.add_argument("--previous", required=True, type=Path, help="previous integrated lwlocal.zip")
    diff.add_argument("--migrated", type=Path, help="reviewed replacements in master/ and bundles/")
    diff.add_argument("--cn-version", required=True)
    diff.add_argument("--out-dir", required=True, type=Path)
    diff.add_argument("--report-only", action="store_true")
    diff.set_defaults(run=pack)
    check = sub.add_parser("inspect", help="validate layout and print installer statistics as JSON")
    check.add_argument("zip", type=Path)
    check.set_defaults(run=inspect)
    args = parser.parse_args()
    try:
        args.run(args)
    except (OSError, ValueError, TypeError, KeyError, BadZipFile) as error:
        parser.exit(1, f"datapack: {error}\n")


if __name__ == "__main__":
    main()
