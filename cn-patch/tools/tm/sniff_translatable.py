"""R2: 给 schema 的每个 is_text 列打 `translatable` 标记。

判定顺序：
1. 列名规则（强规则，直接否定）：日期/时间、文件名/路径/URL、param/JSON、hash/version、id 列表。
2. 数据规则（看官方基线该列前若干非空值）：>=70% 是日期 / 资源文件名 / JSON / URL / 纯标识符 -> 不可译；
   >=80% 只有假名（name_kana 这类日文读音）-> 不可译。
3. 其余标可译。

输出：就地更新 `cn-patch/schema/1.58.0/*.json`（新增 translatable / translatable_reason 字段），
并写 `cn-patch/schema/REPORT-translatable.md`。
"""
import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
_WORK_DEFAULT = REPO.parent / "work"
try:  # 本机配置优先（tools/tlw.local.json），缺省回落到仓库旁的 work/
    sys.path.insert(0, str(REPO / "tools"))
    import tlwconfig  # noqa: E402
    WORK = Path(tlwconfig.config.get("paths", {}).get("work") or _WORK_DEFAULT)
except Exception:  # noqa: BLE001
    WORK = _WORK_DEFAULT
BASE = WORK / "baseline-1.58.0"
sys.path.insert(0, str(REPO / "cn-patch" / "tools" / "master"))
import lwmaster  # noqa: E402

SCHEMA = REPO / "cn-patch" / "schema" / "1.58.0"
REPO = Path(__file__).resolve().parents[3]
_WORK_DEFAULT = REPO.parent / "work"
try:  # 本机配置优先（tools/tlw.local.json），缺省回落到仓库旁的 work/
    sys.path.insert(0, str(REPO / "tools"))
    import tlwconfig  # noqa: E402
    WORK = Path(tlwconfig.config.get("paths", {}).get("work") or _WORK_DEFAULT)
except Exception:  # noqa: BLE001
    WORK = _WORK_DEFAULT

DATE = re.compile(r"^\d{4}[-/]\d{1,2}[-/]\d{1,2}([ T]\d{2}:\d{2}(:\d{2})?)?$")
FILE = re.compile(r"^[A-Za-z0-9_./\\-]+\.(png|jpe?g|json|prefab|asset|unity|bundle|mp3|ogg|wav|txt|bytes|otf|ttf|csv)$", re.I)
PATHISH = re.compile(r"^[A-Za-z0-9_./\\-]+/[A-Za-z0-9_./\\-]+$")
URL = re.compile(r"^[a-z][a-z0-9+.-]*://", re.I)
JSONV = re.compile(r"^[\[{]")
IDENT = re.compile(r"^[A-Za-z0-9_\-]+$")
KANA = re.compile(r"[\u3040-\u30ff]")
HAN = re.compile(r"[\u4e00-\u9fff]")

NAME_NEG = re.compile(
    r"(^|_)(date|time|filename|file_name|file_path|file|path|url|image|img|icon|sprite|prefab|"
    r"bundle|asset|param|params|json|hash|version|uuid|guid|code)(_|$)"
)


def classify(name: str, samples: list[str]) -> tuple[bool, str]:
    vals = [s for s in samples if isinstance(s, str) and s.strip()]
    if name.endswith("_at") or name in {"date", "time"}:
        return False, f"列名规则（{name}）"
    if name.endswith("_kana") or name == "name_kana":
        return False, f"列名规则（{name}，日文读音列）"
    if NAME_NEG.search(name):
        return False, f"列名规则（{name}）"
    if not vals:
        return True, "无样本，按默认可译"
    n = len(vals)
    if sum(1 for v in vals if DATE.match(v.strip())) >= 0.7 * n:
        return False, "数据：日期时间"
    if sum(1 for v in vals if FILE.match(v.strip())) >= 0.7 * n:
        return False, "数据：资源文件名"
    if sum(1 for v in vals if URL.match(v.strip())) >= 0.7 * n:
        return False, "数据：URL"
    if sum(1 for v in vals if JSONV.match(v.strip())) >= 0.7 * n:
        return False, "数据：JSON/数组"
    if sum(1 for v in vals if PATHISH.match(v.strip())) >= 0.7 * n:
        return False, "数据：路径"
    if sum(1 for v in vals if IDENT.match(v.strip()) and ("_" in v or any(ch.isdigit() for ch in v)) and " " not in v) >= 0.7 * n:
        return False, "数据：标识符/资源名"
    if sum(1 for v in vals if not HAN.search(v) and sum(1 for ch in v if KANA.match(ch)) >= 0.5 * len(v)) >= 0.8 * n:
        return False, "数据：纯日文假名列"
    if sum(1 for v in vals if KANA.search(v)) >= 0.5 * n:
        return False, "数据：官方原文含假名（日文列，不译）"
    return True, "文案"


def main() -> None:
    cat = json.loads((BASE / "6d7c73da9f77e827b76d4bf384bb509b").read_text(encoding="utf-8"))
    by = {i["AssetPaths"][0].rsplit("/", 1)[1][:-6]: BASE / i["Name"] for i in cat["AssetInfos"]}
    rows_cache: dict[str, dict] = {}

    total = on = off = 0
    flags: list[tuple[str, str, bool, str]] = []
    for sp in sorted(SCHEMA.glob("*.json")):
        table = sp.stem
        cols = json.loads(sp.read_text(encoding="utf-8"))
        rows = None
        if table in by:
            try:
                if table not in rows_cache:
                    rows_cache[table] = lwmaster.load_master(by[table].read_bytes(), name=table).rows()
                rows = rows_cache[table]
            except Exception:  # noqa: BLE001
                rows = None
        sample_rows = list(rows.values())[:80] if rows else []
        for c in cols:
            total += 1
            if not c.get("is_text"):
                c["translatable"] = False
                c["translatable_reason"] = "非字符串列"
                off += 1
                continue
            samples = [lwmaster.to_py(r.items[c["index"]]) for r in sample_rows if c["index"] < len(r.items)]
            ok, reason = classify(c["name"], samples)
            c["translatable"] = ok
            c["translatable_reason"] = reason
            on += ok
            off += not ok
            flags.append((table, c["name"], ok, reason))
        sp.write_text(json.dumps(cols, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")

    # 人工白名单：T4.1 实测 UnitMaster 第 1 列是游戏内显示名
    for table_col in [("UnitMaster", "name"), ("UnitMaster", "alias_name"), ("UnitMaster", "short_name")]:
        sp = SCHEMA / f"{table_col[0]}.json"
        if not sp.exists():
            continue
        cols = json.loads(sp.read_text(encoding="utf-8"))
        for c in cols:
            if c["name"] == table_col[1] and c.get("is_text"):
                c["translatable"] = True
                c["translatable_reason"] = "人工白名单（T4.1 实测显示名）"
        sp.write_text(json.dumps(cols, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")

    by_reason: dict[str, int] = {}
    for _, _, ok, reason in flags:
        if not ok:
            by_reason[reason] = by_reason.get(reason, 0) + 1

    rep = ["# schema 可翻译列标记（R2）", "",
           f"- 列总数：{total}；可译：{on}；不可译：{off}",
           f"- 规则：列名强规则 -> 数据抽样（日期/资源文件名/URL/JSON/路径/标识符/纯假名列）-> 人工白名单",
           "", "## 不可译原因分布", "", "| 原因 | 列数 |", "| --- | --- |"]
    rep += [f"| {k} | {v} |" for k, v in sorted(by_reason.items(), key=lambda kv: -kv[1])]
    rep += ["", "## 明细（仅不可译）", "", "| 表 | 列 | 原因 |", "| --- | --- | --- |"]
    rep += [f"| {t} | {c} | {r} |" for t, c, ok, r in flags if not ok]
    (SCHEMA / "REPORT-translatable.md").write_text("\n".join(rep) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({"columns": total, "translatable": on, "not_translatable": off}, ensure_ascii=False))


if __name__ == "__main__":
    main()
