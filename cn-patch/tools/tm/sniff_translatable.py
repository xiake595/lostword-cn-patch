"""R2/F2/F3: 给 schema 的每个列打 `translatable` 标记。

判定顺序：
1. v1.5.2 证据（最高优先）：该列在 v1.5.2 汉化包里有中文译文 -> 可译。
   这条会覆盖数据规则和 `is_text=false`（F2：CostumeMaster.name 这类显示名列被误判成非文本）。
2. 列名规则（强规则）：日期/时间、文件名/路径/URL、param/JSON、hash/version、id 列表。
3. 数据规则（官方基线前 80 个非空值）：>=70% 是日期 / 资源文件名 / JSON / URL / 路径 / 纯标识符 -> 不可译。
   纯假名列（name_kana）按列名排除；不再因为"整列含假名"排除整列（F2）。
4. 无样本 -> 不可译（F3：默认不再乐观）。
5. 其余标可译。

`[...]` 开头的值不再单独当成 JSON（F2：`[Spirit P] …` 是名字不是数组）。

输出：就地更新 `cn-patch/schema/1.58.0/*.json`（translatable / translatable_reason），
并写 `cn-patch/schema/1.58.0/REPORT-translatable.md`。
"""
import json
import re
import sys
import zipfile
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
PACK = REPO / "integrated" / "assets" / "lwlocal.zip"
sys.path.insert(0, str(REPO / "cn-patch" / "tools" / "master"))
sys.path.insert(0, str(REPO / "cn-patch" / "tools" / "tm"))
import lwmaster  # noqa: E402

SCHEMA = REPO / "cn-patch" / "schema" / "1.58.0"

# F6：这些列即使 v1.5.2 里有中文也不能回写。值是游戏参数（数字/事件 ID/日期），
# 写回会改动游戏逻辑；描述列（description）照常可译。
NON_TEXT_COLUMNS = {("SettingMaster", "value")}

DATE = re.compile(r"^\d{4}[-/]\d{1,2}[-/]\d{1,2}([ T]\d{2}:\d{2}(:\d{2})?)?$")
FILE = re.compile(r"^[A-Za-z0-9_./\\-]+\.(png|jpe?g|json|prefab|asset|unity|bundle|mp3|ogg|wav|txt|bytes|otf|ttf|csv)$", re.I)
PATHISH = re.compile(r"^[A-Za-z0-9_./\\-]+/[A-Za-z0-9_./\\-]+$")
URL = re.compile(r"^[a-z][a-z0-9+.-]*://", re.I)
# F2：[Spirit P] 这类方括号名字不是 JSON；只有 { 或 [ 后紧跟 " / 数字 / [ / { 才算
JSONV = re.compile(r"^\{|^\[\s*[\"{0-9\[]")
IDENT = re.compile(r"^[A-Za-z0-9_\-]+$")
HAN = re.compile(r"[\u4e00-\u9fff]")

# F3：按列名分词，命中这些 token / 后缀的一律不可译
NEG_TOKENS = {
    "date", "time", "filename", "file", "filepath", "path", "url", "image", "img", "icon",
    "sprite", "prefab", "bundle", "asset", "param", "params", "parameter", "json", "hash",
    "version", "uuid", "guid", "code",
}


def tokens(name: str) -> set[str]:
    return {t for t in re.split(r"[._\-]", name.lower()) if t}


def has_v152_cn(base_rows, cn_rows, idx: int) -> int:
    """该列在 v1.5.2 里有多少格是中文且与官方英文不同（F2 的"已发布"证据）。"""
    if not cn_rows:
        return 0
    n = 0
    for rid, cn in cn_rows.items():
        if idx >= len(cn.items):
            continue
        zh = lwmaster.to_py(cn.items[idx])
        if not isinstance(zh, str) or not HAN.search(zh):
            continue
        row = base_rows.get(rid)
        if row is None:
            n += 1  # 仅国服有的行也是 v1.5.2 的真实译文
            continue
        en = lwmaster.to_py(row.items[idx]) if idx < len(row.items) else ""
        if zh.strip() != (en.strip() if isinstance(en, str) else ""):
            n += 1
    return n


def classify(name: str, samples: list[str], v152: int) -> tuple[bool, str]:
    if v152 > 0:
        return True, f"v1.5.2 已发布中文（{v152} 格）"
    tn = tokens(name)
    if name.endswith("_ids") or name == "ids":
        return False, f"列名规则（{name}，id 列表）"
    if name.endswith("_kana") or name == "name_kana":
        return False, f"列名规则（{name}，日文读音列）"
    if tn & NEG_TOKENS:
        return False, f"列名规则（{name}）"
    vals = [s for s in samples if isinstance(s, str) and s.strip()]
    if not vals:
        return False, "无样本，默认不可译"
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
    return True, "文案"


def main() -> None:
    cat = json.loads((BASE / "cache" / "6d7c73da9f77e827b76d4bf384bb509b").read_text(encoding="utf-8"))
    by = {i["AssetPaths"][0].rsplit("/", 1)[1][:-6]: BASE / "cache" / i["Name"] for i in cat["AssetInfos"]}

    zipf = zipfile.ZipFile(PACK)
    pack_files = {n.rsplit("/", 1)[1]: n for n in zipf.namelist() if n.startswith("lwlocal/master/")}

    total = on = off = 0
    flags: list[tuple[str, str, bool, str]] = []
    overrides: list[tuple[str, str, int, str]] = []
    for sp in sorted(SCHEMA.glob("*.json")):
        table = sp.stem
        cols = json.loads(sp.read_text(encoding="utf-8"))
        rows = cn_rows = None
        if table in by:
            try:
                rows = lwmaster.load_master(by[table].read_bytes(), name=table).rows()
            except Exception:  # noqa: BLE001
                rows = None
        pack_name = pack_files.get(by[table].name) if table in by else None
        if pack_name:
            try:
                cn_rows = lwmaster.load_master(zipf.read(pack_name), name=table).rows()
            except Exception:  # noqa: BLE001
                cn_rows = None
        sample_cache: dict[int, list] = {}

        def samples_of(idx: int) -> list:
            if idx in sample_cache:
                return sample_cache[idx]
            vals: list = []
            if rows is not None:
                for r in rows.values():
                    if idx >= len(r.items):
                        continue
                    v = lwmaster.to_py(r.items[idx])
                    if isinstance(v, str) and v.strip():
                        vals.append(v)
                        if len(vals) >= 80:
                            break
            sample_cache[idx] = vals
            return vals

        for c in cols:
            total += 1
            hits = 0
            if rows is not None:
                hits = has_v152_cn(rows, cn_rows, c["index"])
            if (table, c["name"]) in NON_TEXT_COLUMNS:
                c["translatable"] = False
                c["translatable_reason"] = "游戏参数（F6：值必须原样保留）"
                off += 1
                flags.append((table, c["name"], False, c["translatable_reason"]))
                continue
            if not c.get("is_text"):
                # F2：v1.5.2 证明这一列是可显示文本（例：CostumeMaster.name）
                if hits > 0:
                    c["is_text"] = True
                    c["translatable"] = True
                    c["translatable_reason"] = f"v1.5.2 已发布中文（{hits} 格）"
                    overrides.append((table, c["name"], hits, "原判非字符串列"))
                    on += 1
                    flags.append((table, c["name"], True, c["translatable_reason"]))
                else:
                    c["translatable"] = False
                    c["translatable_reason"] = "非字符串列"
                    off += 1
                continue
            samples = samples_of(c["index"])
            ok, reason = classify(c["name"], samples, hits)
            if ok and reason.startswith("v1.5.2"):
                overrides.append((table, c["name"], hits, "原按数据/列名规则不可译"))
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

    rep = ["# schema 可翻译列标记（R2 + F2/F3）", "",
           f"- 列总数：{total}；可译：{on}；不可译：{off}",
           f"- v1.5.2 证据优先：命中 {len(overrides)} 列（含被误判为非字符串列的显示名列）",
           "- 判定顺序：v1.5.2 证据 -> 列名强规则 -> 数据抽样（日期/文件名/URL/JSON/路径/标识符）-> 人工白名单",
           "- 无样本列默认不可译；`[...]` 开头不再单独判 JSON；假名不再整列排除。",
           "", "## 不可译原因分布", "", "| 原因 | 列数 |", "| --- | --- |"]
    rep += [f"| {k} | {v} |" for k, v in sorted(by_reason.items(), key=lambda kv: -kv[1])]
    rep += ["", "## v1.5.2 已发布中文而按规则会判不可译（F2 覆盖）", "",
            "| 表 | 列 | 中文格数 | 原判 |", "| --- | --- | --- | --- |"]
    rep += [f"| {t} | {c} | {n} | {why} |" for t, c, n, why in overrides]
    rep += ["", "## 明细（仅不可译）", "", "| 表 | 列 | 原因 |", "| --- | --- | --- |"]
    rep += [f"| {t} | {c} | {r} |" for t, c, ok, r in flags if not ok]
    (SCHEMA / "REPORT-translatable.md").write_text("\n".join(rep) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({"columns": total, "translatable": on, "not_translatable": off,
                      "v152_override": len(overrides)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
