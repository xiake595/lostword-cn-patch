"""Push a built pack's resources straight into a rooted test device (smoke test, T2.5/T3.1).

Skips the APK/installer round trip: copies ``<build>/migrated`` (or a lwlocal.zip)
into the game's caches, backing up every file it overwrites, and can restore them.
Bundles get a fresh ``__info`` (``-1\\n<mtime>\\n1\\n__data``) like the installer writes.
Only for the coexist/test package; never point it at the official package.

    python cn-patch/tools/build/device_pack.py push    out/build/<ver>/migrated --serial 127.0.0.1:16384
    python cn-patch/tools/build/device_pack.py restore --serial 127.0.0.1:16384
"""
from __future__ import annotations

import argparse
import hashlib
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "master"))
from device_master import find_adb  # noqa: E402

PKG = "jp.goodsmile.touhoulostwordglobal_andr0id"
STAGE = "/data/local/tmp/lwpack-stage"
BACKUP = "/data/local/tmp/lwpack-backup"


def sh(adb, serial, cmd, check=True):
    r = subprocess.run([adb, "-s", serial, "shell", "su", "-c", cmd], capture_output=True, text=True)
    if check and r.returncode != 0:
        raise RuntimeError(f"device command failed: {cmd[:120]}\n{r.stderr or r.stdout}")
    return r.stdout


def md5(p: Path) -> str:
    return hashlib.md5(p.read_bytes()).hexdigest()


def device_md5s(adb, serial, paths):
    out = {}
    if not paths:
        return out
    for i in range(0, len(paths), 50):
        chunk = " ".join(f"'{p}'" for p in paths[i:i + 50])
        for line in sh(adb, serial, f"md5sum {chunk} 2>/dev/null", check=False).splitlines():
            if "  " in line:
                h, p = line.split("  ", 1)
                out[p.strip()] = h
    return out


def push(args, adb):
    src = args.src
    if src.suffix == ".zip":
        import zipfile
        tmp = Path(tempfile.mkdtemp(prefix="lwpack-"))
        with zipfile.ZipFile(src) as z:
            for n in z.namelist():
                if n.startswith("lwlocal/master/") or (n.startswith("lwlocal/bundles/") and n.endswith("__data")):
                    z.extract(n, tmp)
        src = tmp / "lwlocal"
    data = f"/data/user/0/{args.package}/files/cache"
    ext = f"/data/media/0/Android/data/{args.package}/files/UnityCache/Shared"
    items = []  # (local, device path, kind)
    for p in sorted((src / "master").glob("*")):
        items.append((p, f"{data}/{p.name}", "master"))
    for p in sorted((src / "bundles").glob("*/*/__data")):
        items.append((p, f"{ext}/{p.parent.parent.name}/{p.parent.name}/__data", "bundle"))
    have = device_md5s(adb, args.serial, [d for _, d, _ in items])
    todo = [(l, d, k) for l, d, k in items if have.get(d) != md5(l)]
    print(f"{len(items)} resources, {len(items) - len(todo)} already identical on device, {len(todo)} to push")
    if not todo:
        return 0
    sh(adb, args.serial, f"am force-stop {args.package}; rm -rf {STAGE}; mkdir -p {STAGE}; chmod 777 {STAGE}")
    stage_local = Path(tempfile.mkdtemp(prefix="lwstage-"))
    script = ["set -e", f"B={BACKUP}/{args.package}"]
    cache_owner = sh(adb, args.serial, f"stat -c %u:%g {data}").strip()
    ext_owner = sh(adb, args.serial, f"stat -c %u:%g {ext}").strip()
    for i, (local, dev, kind) in enumerate(todo):
        shutil.copyfile(local, stage_local / f"{i}.bin")
        rel = dev.split(f"/{args.package}/", 1)[1]
        script += [f'if [ -e "{dev}" ] && [ ! -e "$B/{rel}" ]; then mkdir -p "$(dirname "$B/{rel}")"; cp -p "{dev}" "$B/{rel}";'
                   + (f' [ -e "{dev[:-6]}__info" ] && cp -p "{dev[:-6]}__info" "$B/{rel[:-6]}__info";' if kind == "bundle" else "")
                   + " fi",
                   f'[ -e "{dev}" ] || echo "{dev}" >> "$B/created.list"',
                   f'mkdir -p "$(dirname "{dev}")"; cp "{STAGE}/{i}.bin" "{dev}"']
        if kind == "master":
            script += [f'chown {cache_owner} "{dev}"; chmod 600 "{dev}"']
        else:
            info = dev[:-6] + "__info"
            script += [f'chown {ext_owner} "{dev}"; chmod 660 "{dev}"',
                       f'printf -- "-1\\n%s\\n1\\n__data" "$(stat -c %Y "{dev}")" > "{info}"',
                       f'chown {ext_owner} "{info}"; chmod 660 "{info}"']
    script.append(f"rm -rf {STAGE}")
    (stage_local / "apply.sh").write_text("\n".join(script) + "\n", encoding="utf-8", newline="\n")
    subprocess.run([adb, "-s", args.serial, "push", f"{stage_local}/.", STAGE], check=True, capture_output=True)
    sh(adb, args.serial, f"mkdir -p {BACKUP}/{args.package}; sh {STAGE}/apply.sh")
    after = device_md5s(adb, args.serial, [d for _, d, _ in todo])
    bad = [d for l, d, _ in todo if after.get(d) != md5(l)]
    shutil.rmtree(stage_local, ignore_errors=True)
    if bad:
        print(f"verify FAILED for {len(bad)} files, e.g. {bad[:3]}")
        return 1
    print(f"pushed and verified {len(todo)} files; backups in {BACKUP}/{args.package}")
    return 0


def restore(args, adb):
    root = f"/data/user/0/{args.package}"
    ext = f"/data/media/0/Android/data/{args.package}"
    b = f"{BACKUP}/{args.package}"
    script = (f'am force-stop {args.package}; cd {b} || exit 1; '
              f'[ -f created.list ] && while read f; do rm -f "$f" "${{f%__data}}__info"; done < created.list; '
              f'for f in $(find files -type f); do case "$f" in files/UnityCache/*) d="{ext}/$f";; *) d="{root}/$f";; esac; '
              f'cp -p "$f" "$d"; done; echo restored $(find files -type f | wc -l)')
    print(sh(adb, args.serial, script).strip())
    if args.drop_backup:
        sh(adb, args.serial, f"rm -rf {b}")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("action", choices=("push", "restore"))
    ap.add_argument("src", nargs="?", type=Path, help="push: <build>/migrated or a lwlocal.zip")
    ap.add_argument("--serial", required=True)
    ap.add_argument("--package", default=PKG)
    ap.add_argument("--adb")
    ap.add_argument("--drop-backup", action="store_true", help="restore: delete the backup afterwards")
    args = ap.parse_args(argv)
    if args.package == "jp.goodsmile.touhoulostwordglobal_android":
        ap.error("refusing to modify the official package")
    adb = find_adb(args.adb)
    if args.action == "push":
        if not args.src:
            ap.error("push needs a source")
        return push(args, adb)
    return restore(args, adb)


if __name__ == "__main__":
    sys.exit(main())
