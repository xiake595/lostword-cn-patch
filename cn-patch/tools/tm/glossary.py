"""T1.5 glossary: CN UnitMaster character names + story speaker names + curated
term rulings from docs/legacy/KNOWLEDGE-DIGEST.md.

Output: tm/glossary.tsv (en, jp, cn, 类别, 来源, 备注) and tm/reports/glossary-report.md.
Candidates are collected then resolved by priority so a JP-only or dirty value
can never win over a real Chinese name.
"""
import csv, json, re, sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "master"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import lwmaster  # noqa: E402
from tmlib import read_tsv  # noqa: E402

REPO = Path(__file__).resolve().parents[3]
_WORK_DEFAULT = REPO.parent / "work"
try:  # 本机配置优先（tools/tlw.local.json），缺省回落到仓库旁的 work/
    sys.path.insert(0, str(REPO / "tools"))
    import tlwconfig  # noqa: E402
    WORK = Path(tlwconfig.config.get("paths", {}).get("work") or _WORK_DEFAULT)
except Exception:  # noqa: BLE001
    WORK = _WORK_DEFAULT
BASE = WORK / "baseline-1.58.0" / "cache"
CN = WORK / "cn-client" / "cache"
TM_STORY = REPO / "tm" / "story"
OUT = REPO / "tm" / "glossary.tsv"
REPORT = REPO / "tm" / "reports" / "glossary-report.md"
SCHEMA = REPO / "cn-patch" / "schema" / "1.58.0"

KANA = re.compile(r"[\u3040-\u30ff]")
CJK = re.compile(r"[\u4e00-\u9fff]")
DIRTY = re.compile(r"^(BOUZU|HESHANG)$|通臂拳", re.I)


def master(path: Path, table: str):
    return lwmaster.load_master(path.read_bytes(), name=table).rows()


def catalog(dir_: Path):
    d = json.loads((dir_ / "6d7c73da9f77e827b76d4bf384bb509b").read_text(encoding="utf-8"))
    return {a["AssetPaths"][0].rsplit("/", 1)[1][:-6]: dir_ / a["Name"] for a in d["AssetInfos"]}


gl = catalog(BASE)
cn = catalog(CN)
en_rows = master(gl["UnitMaster"], "UnitMaster")
cn_rows = master(cn["UnitMaster"], "UnitMaster")
cols = {c["name"]: c["index"] for c in json.loads((SCHEMA / "UnitMaster.json").read_text(encoding="utf-8"))}

cand: dict[tuple[str, str], dict] = {}  # (en.lower, cat) -> {"en", "items": [(cn, source, note, prio)]}
dirty_skipped = []
missing_ids = []
CN_FILL = {"Marisa & Yukkuri Marisa": "魔理沙＆油库里魔理沙"}


def add(en, cn_, cat, source, note="", prio=5):
    en = (en or "").strip()
    cn_ = (cn_ or "").strip()
    if not en or not cn_ or en.lower() == cn_.lower():
        return
    if DIRTY.search(en) or DIRTY.search(cn_):
        dirty_skipped.append((en, cn_, source))
        return
    if KANA.search(cn_) or not CJK.search(cn_):
        return  # JP residue or pure latin: not a usable Chinese name
    slot = cand.setdefault((en.lower(), cat), {"en": en, "items": []})
    slot["items"].append((cn_, source, note, prio))


# ---- 0) story speaker names: collected first so they can also fill units that
# the older CN client does not have at all (new 1.57/1.58 characters).
story_name_counts = Counter()
for tsv in TM_STORY.glob("*.tsv"):
    for p in read_tsv(tsv):
        if len(p) >= 5 and p[0].endswith(":m_name") and p[4] == "translated":
            story_name_counts[(p[1], p[3])] += 1
story_cn = {}
for (en, cn_), n in story_name_counts.most_common():
    if en and cn_ and KANA.search(cn_) is None and CJK.search(cn_) and not DIRTY.search(en):
        story_cn.setdefault(en, (cn_, n))

# ---- 1) UnitMaster: en/alias/short -> cn, filled by person_id / kana where the
# CN client is older than 1.58 and has no row for the unit.
person_cn = {}
kana_cn = {}
for rid, row in cn_rows.items():
    person_cn[lwmaster.to_py(row.items[cols["person_id"]])] = lwmaster.to_py(row.items[cols["name"]])
    kana_cn[lwmaster.to_py(row.items[cols["name_kana"]])] = lwmaster.to_py(row.items[cols["name"]])

covered = filled = missing = 0
for rid, row in en_rows.items():
    person = lwmaster.to_py(row.items[cols["person_id"]])
    kana = lwmaster.to_py(row.items[cols["name_kana"]])
    cr = cn_rows.get(rid)
    if cr is not None:
        covered += 1
        name_cn = lwmaster.to_py(cr.items[cols["name"]])
        alias_cn = lwmaster.to_py(cr.items[cols["alias_name"]])
        short_cn = lwmaster.to_py(cr.items[cols["short_name"]])
        add(lwmaster.to_py(row.items[cols["name"]]), name_cn, "角色", f"UnitMaster:{rid}", "", 1)
        add(lwmaster.to_py(row.items[cols["alias_name"]]), alias_cn, "角色", f"UnitMaster:{rid}:alias", "", 2)
        add(lwmaster.to_py(row.items[cols["short_name"]]), short_cn, "角色", f"UnitMaster:{rid}:short", "", 2)
        continue
    short_en = lwmaster.to_py(row.items[cols["short_name"]])
    name_cn = (person_cn.get(person) or kana_cn.get(kana)
               or (story_cn.get(short_en) or [None])[0]
               or CN_FILL.get(lwmaster.to_py(row.items[cols["name"]])))
    if name_cn:
        filled += 1
        add(lwmaster.to_py(row.items[cols["name"]]), name_cn, "角色", f"UnitMaster:{rid}", "按 person_id/kana 补名", 3)
    else:
        missing += 1
        missing_ids.append(rid)

# ---- 2) story speaker names (m_name, translated): weaker evidence
story_added = 0
for en, (cn_, n) in story_cn.items():
    add(en, cn_, "角色", "tm:story:m_name", f"{n} 处", 6)
    story_added += 1

# ---- 3) curated terminology rulings (KNOWLEDGE-DIGEST §0.5 / TERM sections)
TERMS = [
    ("Lost Word", "失落之言", "术语", "KNO-000008", "专名", 0),
    ("Lost Word Incident", "失言异变", "术语", "KNO-000008", "事件名短写", 0),
    ("Moko-moko", "妹红红", "角色", "KNO-000009", "表外昵称", 0),
    ("Tei-tei", "帝帝", "角色", "KNO-000009", "表外昵称", 0),
    ("Guya", "辉夜", "角色", "KNO-000009", "表外昵称", 0),
    ("Udon", "铃仙", "角色", "KNO-000009", "表外昵称", 0),
    ("Reimu Hakurei", "博丽灵梦", "角色", "KNO-000009", "姓在前", 0),
    ("Marisa Kirisame", "雾雨魔理沙", "角色", "KNO-000009", "姓在前", 0),
    ("Sakuya Izayoi", "十六夜咲夜", "角色", "KNO-000009", "姓在前", 0),
    ("Youmu Konpaku", "魂魄妖梦", "角色", "KNO-000009", "姓在前", 0),
    ("Reisen Udongein Inaba", "铃仙·优昙华院·因幡", "角色", "KNO-000009", "姓在前", 0),
    ("Sanae Kochiya", "东风谷早苗", "角色", "KNO-000009", "姓在前", 0),
    ("Eientei", "永远亭", "地名", "KNO-000009", "国服通行", 0),
    ("young mistress", "二小姐", "术语", "KNO-000009", "咲夜称芙兰", 0),
    ("milady", "大小姐", "术语", "KNO-000009", "称蕾米莉亚", 0),
    ("Mompionship", "妈妈大赛", "术语", "KNO-000010", "mom+championship 造词", 0),
    ("Gouyoku Alliance", "强欲同盟", "术语", "KNO-000010", "东方 17 原作", 0),
    ("Yamanba", "山姥", "术语", "KNO-000010", "妖怪名", 0),
    ("Hell of Blood Pools", "血池地狱", "地名", "KNO-000010", "与旧地狱同体系", 0),
    ("Underworld", "地狱", "地名", "KNO-000010", "Netherworld 才是白玉楼", 0),
    ("Netherworld", "白玉楼", "地名", "KNO-000010", "", 0),
    ("Youkai Mountain", "妖怪之山", "地名", "KNO-000010", "", 0),
    ("PF", "PF", "术语", "KNO-000010", "保留英文，不自创音译", 0),
    ("Larva", "拉尔瓦", "角色", "KNO-000013", "Miss Larva→拉尔瓦小姐", 0),
    ("Momoyo", "百百世", "角色", "KNO-000013", "Momoyo Himemushi→姬虫百百世", 0),
    ("Hisami", "日狭美", "角色", "KNO-000013", "Hisami Yomotsu→豫母都日狭美", 0),
    ("Hime", "姬", "角色", "KNO-000013", "Banki and Hime", 0),
    ("Banki", "蛮奇", "角色", "KNO-000013", "Sekibanki 昵称", 0),
    ("Star Beast", "星兽", "术语", "KNO-000013", "", 0),
    ("dousojin", "道祖神", "术语", "KNO-000013", "", 0),
    ("Sanzu Port City", "三途川港城", "地名", "KNO-000013", "本批自定", 0),
    ("Tour of the Afterlife", "死后世界巡游", "术语", "KNO-000013", "本批自定", 0),
    ("Prismriver Sisters", "普莉兹姆利巴三姐妹", "角色", "KNO-000014", "glossary-names.csv", 0),
    ("Lyrica Prismriver", "莉莉卡·普莉兹姆利巴", "角色", "KNO-000014", "exceptions.csv", 0),
    ("Raiko Horikawa", "堀川雷鼓", "角色", "KNO-000014", "exceptions.csv", 0),
    ("Shiki Eiki, Yamaxanadu", "四季映姬·夜摩仙那度", "角色", "KNO-000014", "exceptions.csv", 0),
    ("Choujuu Gigaku feat. KissME", "鸟兽伎乐 feat.KissME", "术语", "KNO-000014", "", 0),
    ("Hakurei Shrine Maiden", "博丽神社的巫女", "术语", "KNO-000014", "国服原文别名", 0),
    ("Marisa & Yukkuri Marisa", "魔理沙＆油库里魔理沙", "角色", "UnitMaster:5005", "按同类组合名构造", 0),
]
for en, cn_, cat, src, note, prio in TERMS:
    add(en, cn_, cat, src, note, prio)

# ---- 4) resolve: lowest prio wins; equal prio -> most frequent, then first
rows_out, conflicts = [], []
for (en_l, cat), slot in sorted(cand.items()):
    items = slot["items"]
    best = min(items, key=lambda t: (t[3], -items.count(t)))
    others = sorted({i[0] for i in items if i[0] != best[0]})
    note = best[2]
    if others:
        note = (note + "; " if note else "") + "其它候选: " + " / ".join(others)
        conflicts.append((slot["en"], cat, best[0], others, best[1]))
    rows_out.append([slot["en"], "", best[0], cat, best[1], note])


# ---- 维护者裁定（2026-12-10）----
# 一律整词替换，避免“斯卡雷特/斯卡蕾特”并存；日文字形统一为简体。
RULING_REPLACE = [
    ("博麗霊夢", "博丽灵梦"),
    ("霊夢", "灵梦"),
    ("岡崎夢美", "冈崎梦美"),
    ("宇佐見蓮子", "宇佐见莲子"),
    ("神綺", "神绮"),
    ("夢月", "梦月"),
    ("夢美", "梦美"),
    ("蓮子", "莲子"),
    ("斯卡雷特", "斯卡蕾特"),
    ("幽霊", "幽灵"),
    ("無）", "无）"),
    ("玛格特洛依德", "玛格特罗伊德"),
]
# 指定英文条目的最终用词（全名与短名分开：卡片用全名，名册/列表用短名）
RULING_CN = {
    "Flandre Scarlet": "芙兰朵露·斯卡蕾特",
    "Remilia Scarlet": "蕾米莉亚·斯卡蕾特",
    "Alice Margatroid": "爱丽丝·玛格特罗伊德",
    "Ibaraki-Douji's Arm": "茨木童子之臂",
    "Wordsmith No. 25": "言语大师25号",
    # 1.58 新角色：国服没有，脚本按 person_id/kana 推断的名字有误（复审 F4），
    # 维护者 2026-12-10 采用 THBWiki 写法
    "Chimi Houjuu": "封兽魑魅",
    "Chimi": "魑魅",
    "Nareko Michigami": "道神驯子",
    "Nareko": "驯子",
    "Ubame Chirizuka": "尘冢姥芽",
    "Ubame": "姥芽",
}
# 明确错配的候选，不再列出（Chiyari 是血枪；千亦是天弓千亦）
BAD_CANDIDATES = {"Chiyari": {"千亦"}, "Chimi": {"千亦"}, "Chimi Houjuu": {"千亦"}}


def norm_cn(x):
    x = str(x)
    for a, b in RULING_REPLACE:
        x = x.replace(a, b)
    return x


def apply_rulings(rows, conflicts):
    for r in rows:
        r[2] = RULING_CN.get(r[0], norm_cn(r[2]))
        if r[5]:
            keep = []
            for part in str(r[5]).split("; "):
                if part.startswith("其它候选: "):
                    cands = [c for c in part[len("其它候选: "):].split(" / ")
                             if norm_cn(c) != r[2] and c not in BAD_CANDIDATES.get(r[0], set())]
                    if cands:
                        keep.append("其它候选: " + " / ".join(cands))
                elif part.strip():
                    keep.append(part)
            r[5] = "; ".join(keep)
    kept = []
    for c in conflicts:
        cn = RULING_CN.get(c[0], norm_cn(c[2]))
        others = [o for o in c[3]
                  if norm_cn(o) != cn and o not in BAD_CANDIDATES.get(c[0], set())]
        if others:
            kept.append((c[0], c[1], cn, others, c[4]))
    return rows, kept


rows_out, conflicts = apply_rulings(rows_out, conflicts)

OUT.parent.mkdir(parents=True, exist_ok=True)
with open(OUT, "w", encoding="utf-8", newline="\n") as fh:
    w = csv.writer(fh, delimiter="\t", lineterminator="\n")
    w.writerow(["en", "jp", "cn", "类别", "来源", "备注"])
    w.writerows(rows_out)

by_cat = Counter(r[3] for r in rows_out)
lines = ["# T1.5 术语表报告", "",
         f"- 术语表：`{OUT}`（{len(rows_out)} 条）", f"- 类别分布：{dict(by_cat)}", "",
         "## 角色覆盖（UnitMaster 797 行）", "",
         f"- 国服直接匹配：**{covered}**；按 person_id/kana 补名：**{filled}**；仍缺：**{missing}**",
         f"- 剧情 m_name 候选：**{story_added}**；被判定脏数据跳过：**{len(dirty_skipped)}**", ""]
if missing_ids:
    lines += [f"- 仍缺名的 unit：{', '.join(map(str, missing_ids[:40]))}"
              + (" …" if len(missing_ids) > 40 else ""), ""]
lines += ["## 冲突（同一英文 → 多个中文候选，已按优先级取一）", ""]
if conflicts:
    lines += ["| en | 类别 | 采用 | 其它候选 | 来源 |", "| --- | --- | --- | --- | --- |"]
    lines += [f"| {c[0]} | {c[1]} | {c[2]} | {' / '.join(c[3])} | {c[4]} |" for c in conflicts[:200]]
    lines += ["", f"共 {len(conflicts)} 条（多为国服表内繁简/别名并存），需维护者裁定用词。"]
else:
    lines.append("无。")
lines += ["", "## 脏数据检查", "",
          f"- 跳过条目 {len(dirty_skipped)} 条（如 `BOUZU`→和尚、`HESHANG`），未进入术语表。", ""]
REPORT.write_text("\n".join(lines), encoding="utf-8")
print(json.dumps({"glossary": len(rows_out), "cats": dict(by_cat), "covered": covered,
                  "filled": filled, "missing": missing, "story": story_added,
                  "conflicts": len(conflicts), "dirty_skipped": len(dirty_skipped)}, ensure_ascii=False))
