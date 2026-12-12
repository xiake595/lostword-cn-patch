#!/usr/bin/env python3
"""T3.1: Automated localization smoke test & screenshot montage generator.

Walks the full Touhou LostWord acceptance checklist over ADB, checks logcat for
Unity/Java exceptions and black screens on every page, compares Explore-Event
against the official client, and stitches screenshots into compact contact sheets
to minimize vision-model token usage and image upload count.

Safety: never taps Prayer (祈愿) or any resource-consuming action. Battle entry
selects No Helper and immediately retires via MENU -> Quit -> Confirm (0 SP).

Usage:
    python tools/smoke.py --serial 127.0.0.1:16384
    python tools/smoke.py --serial 127.0.0.1:16384 --adb "C:/.../adb.exe" --per-sheet 10
    python tools/smoke.py --serial 127.0.0.1:16384 --skip-official --skip-launch
"""
from __future__ import annotations

import argparse
import io
import json
import math
import subprocess
import sys
import time
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(HERE))
from tlwconfig import config  # noqa: E402

# Reference landscape coordinates calibrated on 1920x1080 (scaled dynamically).
REF_W, REF_H = 1920, 1080

SETUP_ACTIVITY = "tlw.cn.CnSetupActivity"
GAME_ACTIVITY = "com.google.firebase.MessagingUnityPlayerActivity"

BLACK_THRESHOLD = 15.0

FONT_CANDIDATES = (
    r"C:\Windows\Fonts\msyh.ttc",
    r"C:\Windows\Fonts\msyhbd.ttc",
    r"C:\Windows\Fonts\simhei.ttf",
    r"C:\Windows\Fonts\simsun.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
)


def load_font(size: int) -> ImageFont.ImageFont:
    for p in FONT_CANDIDATES:
        if Path(p).is_file():
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()


class AdbDriver:
    def __init__(self, adb_bin: str, serial: str):
        self.adb = adb_bin
        self.serial = serial
        self.width = REF_W
        self.height = REF_H

    def run(self, *args: str, timeout: int = 60, text: bool = False) -> subprocess.CompletedProcess:
        cmd = [self.adb, "-s", self.serial, *args]
        return subprocess.run(cmd, capture_output=True, text=text, timeout=timeout)

    def screencap(self) -> tuple[bytes, Image.Image]:
        r = self.run("exec-out", "screencap", "-p", timeout=30)
        if r.returncode != 0 or not r.stdout:
            raise RuntimeError(f"screencap failed: {r.stderr}")
        im = Image.open(io.BytesIO(r.stdout))
        self.width, self.height = im.size
        return r.stdout, im

    def _scale(self, x: int, y: int) -> tuple[int, int]:
        sx = int(round(x * self.width / REF_W))
        sy = int(round(y * self.height / REF_H))
        return sx, sy

    def tap(self, x: int, y: int, wait: float = 0.0) -> None:
        sx, sy = self._scale(x, y)
        self.run("shell", "input", "tap", str(sx), str(sy))
        if wait > 0:
            time.sleep(wait)

    def swipe(self, x1: int, y1: int, x2: int, y2: int, ms: int = 400, wait: float = 0.0) -> None:
        sx1, sy1 = self._scale(x1, y1)
        sx2, sy2 = self._scale(x2, y2)
        self.run("shell", "input", "swipe", str(sx1), str(sy1), str(sx2), str(sy2), str(ms))
        if wait > 0:
            time.sleep(wait)

    def clear_logcat(self) -> None:
        self.run("logcat", "-c")

    def unity_exceptions(self) -> list[str]:
        out = self.run("logcat", "-d", "-s", "Unity:E", "Unity:W", "AndroidRuntime:E", text=True).stdout
        hits = []
        for line in out.splitlines():
            if any(k in line for k in ("Exception", "FATAL EXCEPTION", "NullReferenceException", "MissingReferenceException")):
                hits.append(line.strip())
        return hits

    def installer_logs(self) -> str:
        return self.run("logcat", "-d", "-s", "TlwCn:V", "TlwFps:V", text=True).stdout


def brightness(im: Image.Image) -> float:
    g = im.convert("L").resize((160, 90))
    px = list(g.getdata())
    return sum(px) / max(len(px), 1)


def _nav_rb(im: Image.Image) -> tuple[float, float]:
    w, h = im.size
    nav = im.crop((int(w * 0.05), int(h * 0.88), int(w * 0.75), int(h * 0.97))).convert("RGB").resize((80, 12))
    px = list(nav.getdata())
    rb = sum(r - b for r, g, b in px) / max(len(px), 1)
    br = sum((r + g + b) / 3 for r, g, b in px) / max(len(px), 1)
    return rb, br


def is_title_screen(im: Image.Image) -> bool:
    """Title screen (normal or dimmed Connecting) has cool silver-blue top/bottom margins."""
    w, h = im.size
    if w < h:
        return False
    top_strip = im.crop((int(w * 0.35), int(h * 0.02), int(w * 0.65), int(h * 0.12))).convert("L")
    b_top = sum(top_strip.getdata()) / max(top_strip.width * top_strip.height, 1)
    rb, b_bot = _nav_rb(im)
    return b_top > 125 and b_bot > 120 and rb < -3.0


def is_lobby_screen(im: Image.Image) -> bool:
    """Lobby has warm brown-gold bottom nav buttons (R-B > 5) vs cool Title (R-B ~ -12)."""
    w, h = im.size
    if w < h:
        return False
    b_all = brightness(im)
    rb, b_nav = _nav_rb(im)
    if b_all < 40 or is_title_screen(im):
        return False
    if rb <= 5.0 or not (60 < b_nav < 190):
        return False
    # Ensure we're not on a full-white modal (e.g. Confirm / Maintenance / Notice)
    center = im.crop((int(w * 0.30), int(h * 0.30), int(w * 0.70), int(h * 0.60))).convert("RGB")
    c_px = list(center.resize((40, 30)).getdata())
    white_ratio = sum(1 for r, g, b in c_px if r > 225 and g > 225 and b > 225) / len(c_px)
    return white_ratio < 0.75


def _box_stats(im: Image.Image, x1: float, y1: float, x2: float, y2: float) -> tuple[float, float, float]:
    w, h = im.size
    crop = im.crop((int(w * x1), int(h * y1), int(w * x2), int(h * y2))).convert("RGB")
    px = list(crop.getdata())
    n = max(len(px), 1)
    br = sum((r + g + b) / 3 for r, g, b in px) / n
    warm = sum(1 for r, g, b in px if r > 170 and (r - b) > 45) / n
    white = sum(1 for r, g, b in px if r > 190 and g > 190 and b > 190) / n
    return br, warm, white


def has_battle_hud(im: Image.Image) -> bool:
    """True when battle MENU pill, WAVE bar, and warm BOOST diamond are all rendered."""
    if im.size[0] < im.size[1]:
        return False
    menu_br, _, _ = _box_stats(im, 0.555, 0.015, 0.615, 0.060)
    _, _, wave_white = _box_stats(im, 0.44, 0.10, 0.56, 0.15)
    _, boost_warm, _ = _box_stats(im, 0.78, 0.72, 0.89, 0.90)
    return menu_br > 125.0 and wave_white > 0.45 and boost_warm > 0.30


def has_story_skip(im: Image.Image) -> bool:
    """True when a pre-battle story scene is showing the top-right SKIP/快进 button."""
    if im.size[0] < im.size[1] or has_battle_hud(im):
        return False
    skip_br, _, skip_white = _box_stats(im, 0.91, 0.04, 0.97, 0.08)
    return skip_br > 150.0 and skip_white > 0.25


def wait_for_battle_hud(drv: AdbDriver, timeout_s: float = 42.0) -> bool:
    """Wait after tapping 出发 until the battle HUD renders, auto-skipping pre-battle story if present."""
    t0 = time.time()
    skipped_story = False
    while time.time() - t0 < timeout_s:
        time.sleep(2.5)
        try:
            _, im = drv.screencap()
        except Exception:
            continue
        if has_battle_hud(im):
            return True
        if (not skipped_story) and has_story_skip(im):
            drv.tap(1805, 65, wait=2.0)   # SKIP / 快进
            drv.tap(1170, 760, wait=3.0)  # Confirm
            skipped_story = True
    return False


def launch_to_lobby(drv: AdbDriver, pkg: str, is_coexist: bool, timeout_s: int = 120) -> dict:
    info: dict = {"package": pkg, "installer_log": "", "entered_lobby": False, "elapsed_s": 0.0}
    t0 = time.time()
    drv.run("shell", "am", "force-stop", pkg)
    time.sleep(1.0)
    drv.clear_logcat()
    activity = f"{pkg}/{SETUP_ACTIVITY}" if is_coexist else f"{pkg}/{GAME_ACTIVITY}"
    drv.run("shell", "am", "start", "-n", activity)

    if is_coexist:
        # Wait for CnSetupActivity to finish (fast path or fresh extract)
        while time.time() - t0 < 120:
            log = drv.installer_logs()
            if "game activity started" in log:
                info["installer_log"] = log.strip()
                break
            time.sleep(1.5)

    # Wait for Title screen to load, tap Game Start cleanly, then wait until Lobby appears
    last_tap = 0.0
    while time.time() - t0 < timeout_s:
        time.sleep(3.0)
        try:
            _, im = drv.screencap()
        except Exception:
            continue
        w, h = im.size
        if w < h:
            continue  # still portrait splash/setup
        if is_lobby_screen(im):
            time.sleep(3.0)
            info["entered_lobby"] = True
            info["elapsed_s"] = round(time.time() - t0, 1)
            return info
        if is_title_screen(im) and (time.time() - last_tap >= 12.0):
            if last_tap == 0.0:
                time.sleep(4.0)  # let Title input initialize on cold boot
            drv.tap(960, 880, wait=1.0)
            last_tap = time.time()

    info["elapsed_s"] = round(time.time() - t0, 1)
    return info


def stitch_montage(
    records: list[dict],
    out_path: Path,
    cols: int = 2,
    tile_w: int = 960,
    tile_h: int = 540,
    header_h: int = 38,
    quality: int = 88,
) -> Path:
    if not records:
        return out_path
    rows = math.ceil(len(records) / cols)
    pad = 8
    cell_w = tile_w + pad
    cell_h = tile_h + header_h + pad
    canvas = Image.new("RGB", (cols * cell_w + pad, rows * cell_h + pad), (18, 20, 26))
    draw = ImageDraw.Draw(canvas)
    font = load_font(22)

    for idx, rec in enumerate(records):
        c = idx % cols
        r = idx // cols
        x0 = pad + c * cell_w
        y0 = pad + r * cell_h

        im = Image.open(rec["path"]).convert("RGB").resize((tile_w, tile_h), Image.LANCZOS)
        ok = (not rec["black"]) and (len(rec["exceptions"]) == 0) and (not rec.get("hud_missing", False))
        hdr_bg = (30, 56, 42) if ok else (120, 28, 28)
        draw.rectangle([x0, y0, x0 + tile_w, y0 + header_h], fill=hdr_bg)
        hud_tag = " | HUD=MISS" if rec.get("hud_missing") else (" | HUD=OK" if rec.get("hud_checked") else "")
        label = (
            f"[{rec['index']:02d}] {rec['label']}  "
            f"| bright={rec['brightness']:.0f} | exc={len(rec['exceptions'])}{hud_tag}"
        )
        draw.text((x0 + 10, y0 + 6), label, fill=(245, 245, 245), font=font)
        canvas.paste(im, (x0, y0 + header_h))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path, quality=quality)
    return out_path


def run_smoke(args: argparse.Namespace) -> int:
    adb_bin = args.adb or config.adb()
    serial = args.serial or config.serial("default")
    coexist_pkg = args.package or config.package("coexist")
    official_pkg = args.official_package or config.package("official")

    run_tag = args.tag or time.strftime("%Y%m%d-%H%M%S")
    out_dir = (args.out or (REPO / "out" / "smoke")) / run_tag
    raw_dir = out_dir / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)

    drv = AdbDriver(adb_bin, serial)
    records: list[dict] = []

    def capture(step_id: str, label: str, black_wait: float = 12.0, require_battle_hud: bool = False) -> dict:
        idx = len(records) + 1
        t_cap = time.time()
        png_bytes, im = drv.screencap()
        b = round(brightness(im), 1)
        while b < BLACK_THRESHOLD and (time.time() - t_cap < black_wait):
            time.sleep(2.0)
            png_bytes, im = drv.screencap()
            b = round(brightness(im), 1)
        p = raw_dir / f"{idx:02d}_{step_id}.png"
        p.write_bytes(png_bytes)
        exc = drv.unity_exceptions()
        hud_missing = require_battle_hud and (not has_battle_hud(im))
        rec = {
            "index": idx,
            "id": step_id,
            "label": label,
            "path": str(p),
            "size": list(im.size),
            "brightness": b,
            "black": b < BLACK_THRESHOLD,
            "hud_checked": require_battle_hud,
            "hud_missing": hud_missing,
            "exceptions": exc,
        }
        records.append(rec)
        status = "OK" if (not rec["black"] and not exc and not hud_missing) else "FAIL"
        hud_info = f" hud={'MISS' if hud_missing else 'OK'}" if require_battle_hud else ""
        print(f"[{idx:02d}] {status:4s} {step_id:24s} bright={b:5.1f} exc={len(exc)}{hud_info} ({label})", flush=True)
        drv.clear_logcat()
        return rec

    def go_home(wait: float = 5.5) -> None:
        drv.tap(1860, 62, wait=wait)

    launch_info = {"skipped": True}
    if not args.skip_launch:
        print(f"Launching coexist client ({coexist_pkg}) on {serial}...", flush=True)
        launch_info = launch_to_lobby(drv, coexist_pkg, is_coexist=True, timeout_s=120)
        if not launch_info["entered_lobby"]:
            print("WARNING: timed out detecting lobby; capturing current screen anyway", flush=True)

    drv.clear_logcat()

    # 1. 主界面
    capture("lobby", "主界面")

    # 2. 商店 (FeatureProductShopMaster)
    drv.tap(150, 960, wait=7.0)
    capture("shop", "商店")
    go_home()

    # 3. 伙伴 + 4. 伙伴-角色详情 + 5. 伙伴-角色详情(右侧下滑)
    drv.tap(410, 960, wait=7.0)
    capture("friends", "伙伴列表")
    drv.tap(220, 260, wait=5.5)
    capture("friend_detail_top", "伙伴-角色详情(上部)")
    drv.swipe(1150, 860, 1150, 220, ms=450, wait=2.0)
    capture("friend_detail_scroll", "伙伴-角色详情(右侧下滑)")
    go_home()

    # 6. 绘卷 + 7. 绘卷详情(解说) + 8. 绘卷详情(特性)
    drv.tap(680, 960, wait=7.0)
    capture("cards", "绘卷列表")
    drv.tap(145, 260, wait=5.0)
    capture("card_detail_lore", "绘卷详情(解说)")
    drv.tap(1535, 165, wait=2.0)
    capture("card_detail_trait", "绘卷详情(特性)")
    go_home()

    # 9. 设施 (modal popup -> close button at 960, 935)
    drv.tap(945, 960, wait=5.5)
    capture("facilities", "设施")
    drv.tap(960, 935, wait=3.5)

    # 10. 任务
    drv.tap(1215, 960, wait=7.0)
    capture("tasks", "任务")
    go_home()

    # 11. 交易所 (确保非空)
    drv.tap(235, 420, wait=7.5)
    capture("exchange", "交易所(确认非空)")
    go_home()

    # 12. 特殊-御伽文库 (向下滑2次确保可见未解锁漫画的解锁按钮)
    drv.tap(1375, 650, wait=2.5)
    drv.tap(635, 860, wait=7.0)
    drv.swipe(1000, 820, 1000, 220, ms=400, wait=1.8)
    drv.swipe(1000, 820, 1000, 220, ms=400, wait=2.2)
    capture("otogi_library", "特殊-御伽文库(未解锁按钮)")
    go_home()

    # 13. 派遣
    drv.tap(1595, 650, wait=6.5)
    capture("errands", "派遣")
    go_home()

    # 14. 图鉴
    drv.tap(1375, 170, wait=6.5)
    capture("journal", "图鉴")
    go_home()

    # 15. 探索-活动 (默认落到活动页签，再显式点一次活动页签确保)
    drv.tap(1750, 860, wait=7.0)
    drv.tap(1380, 960, wait=3.5)
    capture("explore_event", "探索-活动(共存版)")

    # 16. 探索-活动-战斗关卡 (校验热更新新增敌人/单位不会导致战斗卡死无 UI，自动跳过战前剧情并无损撤退)
    drv.tap(1380, 740, wait=5.5)   # 底部当期剧情活动横幅 (e.g. Winter's Warmth)
    drv.tap(1350, 260, wait=5.5)   # 顶部第一张战斗关
    drv.tap(960, 355, wait=7.0)    # 没有助战角色
    drv.tap(1600, 955, wait=4.0)   # 出发
    wait_for_battle_hud(drv, timeout_s=45.0)
    capture("event_battle_stage", "活动普通-战斗关卡", require_battle_hud=True)
    # MENU -> Quit -> Confirm (无损撤退，0 SP 消耗)
    drv.tap(1125, 42, wait=2.0)
    drv.tap(1555, 975, wait=2.0)
    drv.tap(1170, 760, wait=8.0)

    # 17. 探索-每日
    drv.tap(1200, 960, wait=4.5)
    capture("explore_daily", "探索-每日")

    # 18. 探索-主线 (滚到底部进第2章前篇 -> 第4节普通难度)
    drv.tap(1025, 960, wait=5.0)
    drv.swipe(1400, 750, 1400, 200, ms=400, wait=1.5)
    drv.swipe(1400, 750, 1400, 200, ms=400, wait=1.5)
    drv.swipe(1400, 750, 1400, 200, ms=400, wait=2.0)
    drv.tap(1350, 440, wait=5.5)   # Ch.2 Scarlet Devil Tower Act 1
    drv.tap(1350, 270, wait=5.0)   # 第4节 女仆在职中 (普通难度)
    capture("explore_main_ch2", "探索-主线(第2章普通)")

    # 19. 探索-主线-普通难度无战斗关卡 (女仆在职中 第4话)
    drv.tap(1350, 460, wait=12.0)
    drv.tap(960, 540, wait=3.5)    # 跳过标题横幅进入首句对话
    drv.tap(960, 540, wait=2.5)
    capture("main_story_stage", "主线普通-无战斗关卡")
    # 快进 -> Confirm 退出剧情关
    drv.tap(1805, 65, wait=2.0)
    drv.tap(1170, 760, wait=7.5)

    # 20. 探索-主线-普通难度战斗关卡 (女仆在职中 探索战斗8)
    drv.tap(1350, 680, wait=5.0)   # 探索战斗8
    drv.tap(960, 355, wait=7.0)    # 没有助战角色
    drv.tap(1600, 955, wait=4.0)   # 出发 -> 等待战斗操作 HUD 就绪
    wait_for_battle_hud(drv, timeout_s=45.0)
    capture("main_battle_stage", "主线普通-战斗关卡", require_battle_hud=True)
    # MENU -> Quit -> Confirm (无损撤退，0 SP 消耗)
    drv.tap(1125, 42, wait=2.0)
    drv.tap(1555, 975, wait=2.0)
    drv.tap(1170, 760, wait=8.0)
    go_home(wait=4.0)

    # 21. 官方版 探索-活动 对照
    official_info = {"skipped": True}
    if not args.skip_official:
        print(f"Launching official client ({official_pkg}) for Explore-Event comparison...", flush=True)
        drv.run("shell", "am", "force-stop", coexist_pkg)
        official_info = launch_to_lobby(drv, official_pkg, is_coexist=False, timeout_s=120)
        drv.clear_logcat()
        drv.tap(1750, 860, wait=7.0)
        drv.tap(1380, 960, wait=3.5)
        capture("official_explore_event", "探索-活动(官方对照)")
        drv.run("shell", "am", "force-stop", official_pkg)

    # Stitch contact sheets (saving tokens & upload calls)
    sheets: list[str] = []
    per_sheet = max(1, args.per_sheet)
    for s_idx in range(0, len(records), per_sheet):
        chunk = records[s_idx:s_idx + per_sheet]
        sheet_path = out_dir / f"sheet-{(s_idx // per_sheet) + 1:02d}.jpg"
        stitch_montage(chunk, sheet_path, cols=args.cols, tile_w=args.tile_width, tile_h=int(args.tile_width * 9 / 16))
        sheets.append(str(sheet_path))

    # Also build a single-image all-in-one overview if multiple sheets were produced
    overview_path = out_dir / "sheet-all.jpg"
    if len(sheets) > 1:
        all_cols = min(4, len(records))
        stitch_montage(records, overview_path, cols=all_cols, tile_w=640, tile_h=360, header_h=30, quality=85)
    else:
        overview_path = Path(sheets[0]) if sheets else overview_path

    # Dedicated side-by-side Explore-Event comparison if official ran
    compare_path = None
    co_ev = next((r for r in records if r["id"] == "explore_event"), None)
    off_ev = next((r for r in records if r["id"] == "official_explore_event"), None)
    if co_ev and off_ev:
        cp = out_dir / "compare-events.jpg"
        stitch_montage([co_ev, off_ev], cp, cols=2, tile_w=960, tile_h=540)
        compare_path = str(cp)

    total_exc = sum(len(r["exceptions"]) for r in records)
    total_black = sum(1 for r in records if r["black"])
    total_hud_missing = sum(1 for r in records if r.get("hud_missing"))
    master_guard_inactive = "hot-update guard: inactive" in str(launch_info.get("installer_log", ""))
    report = {
        "tag": run_tag,
        "serial": serial,
        "coexist_package": coexist_pkg,
        "official_package": official_pkg,
        "launch_coexist": launch_info,
        "launch_official": official_info,
        "summary": {
            "pages": len(records),
            "black_screens": total_black,
            "unity_exceptions": total_exc,
            "battle_hud_missing": total_hud_missing,
            "master_guard_inactive": master_guard_inactive,
            "passed": (
                total_black == 0
                and total_exc == 0
                and total_hud_missing == 0
                and not master_guard_inactive
            ),
        },
        "sheets": sheets,
        "overview": str(overview_path),
        "event_compare": compare_path,
        "steps": records,
    }
    report_path = out_dir / "report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\n=== SMOKE SUMMARY ===")
    print(json.dumps({
        "out_dir": str(out_dir),
        "summary": report["summary"],
        "sheets": sheets,
        "overview": str(overview_path),
        "event_compare": compare_path,
    }, ensure_ascii=False, indent=2))
    return 0 if report["summary"]["passed"] else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--serial", default="127.0.0.1:16384", help="ADB device serial (default 127.0.0.1:16384)")
    ap.add_argument("--adb", default="", help="Override adb executable path")
    ap.add_argument("--package", default="", help="Coexist package name (default from tlw.local.json)")
    ap.add_argument("--official-package", default="", help="Official package name (default from tlw.local.json)")
    ap.add_argument("--out", type=Path, default=None, help="Output root dir (default out/smoke)")
    ap.add_argument("--tag", default="", help="Run folder name (default timestamp)")
    ap.add_argument("--per-sheet", type=int, default=10, help="Tiles per montage sheet (default 10 -> 2 sheets for 20 pages)")
    ap.add_argument("--cols", type=int, default=2, help="Columns per montage sheet (default 2)")
    ap.add_argument("--tile-width", type=int, default=960, help="Tile width in pixels (default 960 -> 960x540)")
    ap.add_argument("--skip-launch", action="store_true", help="Assume coexist app is already in Lobby")
    ap.add_argument("--skip-official", action="store_true", help="Skip official client Explore-Event comparison")
    args = ap.parse_args(argv)
    return run_smoke(args)


if __name__ == "__main__":
    sys.exit(main())
