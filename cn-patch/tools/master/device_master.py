#!/usr/bin/env python3
"""Pull / push / restore one master-table file on a rooted test device.

    python device_master.py --serial 127.0.0.1:16384 --package <pkg> status <key>
    python device_master.py ... pull <key> -o local_file
    python device_master.py ... push local_file [--key <key>]   # backs up the device copy first
    python device_master.py ... restore <key>                   # puts the backup back

The first push of a key saves the device's file to /data/local/tmp/lwmaster-backup/<pkg>/<key>;
later pushes keep that first backup, so `restore` always returns to the pre-experiment state.
The game is force-stopped before every write.  Owner/permissions are copied from the cache dir.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import shutil
import subprocess
import sys
from pathlib import Path

BACKUP_ROOT = "/data/local/tmp/lwmaster-backup"
STAGE = "/data/local/tmp/lwmaster-stage.bin"


def find_adb(explicit: str | None) -> str:
    for cand in (explicit, os.environ.get("ADB"), shutil.which("adb"),
                 r"D:\Android\SDK\platform-tools\adb.exe"):
        if cand and (Path(cand).is_file() or shutil.which(cand)):
            return cand
    sys.exit("device_master: adb not found (use --adb or set ADB)")


class Device:
    def __init__(self, adb: str, serial: str, package: str):
        self.adb, self.serial, self.pkg = adb, serial, package
        self.cache = f"/data/user/0/{package}/files/cache"

    def run(self, *args, check=True, binary=False):
        r = subprocess.run([self.adb, "-s", self.serial, *args], capture_output=True, timeout=300)
        if check and r.returncode:
            sys.exit(f"adb {' '.join(args)} failed: {r.stderr.decode(errors='replace').strip()}")
        return r.stdout if binary else r.stdout.decode(errors="replace").strip()

    def su(self, cmd: str, check=True) -> str:
        return self.run("shell", f"su -c '{cmd}'", check=check)

    def md5(self, path: str) -> str:
        out = self.su(f"md5sum {path} 2>/dev/null", check=False)
        return out.split()[0] if out else ""

    def size(self, path: str) -> str:
        return self.su(f"stat -c %s {path} 2>/dev/null", check=False)


def _md5(data: bytes) -> str:
    return hashlib.md5(data).hexdigest()


def cmd_status(dev: Device, args) -> int:
    target = f"{dev.cache}/{args.key}"
    backup = f"{BACKUP_ROOT}/{dev.pkg}/{args.key}"
    print(f"device  {target}: size={dev.size(target) or '-'} md5={dev.md5(target) or '-'}")
    print(f"backup  {backup}: size={dev.size(backup) or '-'} md5={dev.md5(backup) or '-'}")
    return 0


def cmd_pull(dev: Device, args) -> int:
    data = dev.run("exec-out", f"su -c 'cat {dev.cache}/{args.key}'", binary=True)
    if not data:
        sys.exit("device_master: empty pull (missing file or no root)")
    Path(args.out).write_bytes(data)
    print(f"pulled {args.key}: {len(data)} B md5={_md5(data)} -> {args.out}")
    return 0


def _write(dev: Device, local: Path, key: str):
    target = f"{dev.cache}/{key}"
    dev.run("shell", f"am force-stop {dev.pkg}")
    dev.run("push", str(local), STAGE)
    owner = dev.su(f"stat -c %u:%g {dev.cache}")
    dev.su(f"cat {STAGE} > {target} && chown {owner} {target} && chmod 600 {target} && rm {STAGE}")
    want = _md5(local.read_bytes())
    got = dev.md5(target)
    if got != want:
        sys.exit(f"device_master: verify failed for {target}: {got} != {want}")
    return target, want


def cmd_push(dev: Device, args) -> int:
    local = Path(args.file)
    key = args.key or local.name
    target = f"{dev.cache}/{key}"
    backup = f"{BACKUP_ROOT}/{dev.pkg}/{key}"
    if not dev.size(backup):
        if not dev.size(target):
            sys.exit(f"device_master: {target} does not exist; nothing to back up")
        dev.su(f"mkdir -p {BACKUP_ROOT}/{dev.pkg} && cp -p {target} {backup}")
        print(f"backup  {backup} (md5={dev.md5(backup)})")
    else:
        print(f"backup  kept existing {backup} (md5={dev.md5(backup)})")
    target, md5 = _write(dev, local, key)
    print(f"pushed  {local} -> {target} ({local.stat().st_size} B, md5={md5})")
    return 0


def cmd_restore(dev: Device, args) -> int:
    target = f"{dev.cache}/{args.key}"
    backup = f"{BACKUP_ROOT}/{dev.pkg}/{args.key}"
    if not dev.size(backup):
        sys.exit(f"device_master: no backup at {backup}")
    dev.run("shell", f"am force-stop {dev.pkg}")
    owner = dev.su(f"stat -c %u:%g {dev.cache}")
    dev.su(f"cp {backup} {target} && chown {owner} {target} && chmod 600 {target}")
    print(f"restored {target} (md5={dev.md5(target)}); backup kept")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="device_master", description=__doc__.split("\n\n")[0])
    ap.add_argument("--adb")
    ap.add_argument("--serial", required=True)
    ap.add_argument("--package", required=True)
    sub = ap.add_subparsers(dest="command", required=True)
    p = sub.add_parser("status"); p.add_argument("key")
    p = sub.add_parser("pull"); p.add_argument("key"); p.add_argument("-o", "--out", required=True)
    p = sub.add_parser("push"); p.add_argument("file"); p.add_argument("--key")
    p = sub.add_parser("restore"); p.add_argument("key")
    args = ap.parse_args(argv)
    dev = Device(find_adb(args.adb), args.serial, args.package)
    return {"status": cmd_status, "pull": cmd_pull, "push": cmd_push,
            "restore": cmd_restore}[args.command](dev, args)


if __name__ == "__main__":
    sys.exit(main())
