"""抽样跨服内容不一致的复核清单（决策 3）。

从 tm/reports/id-content-mismatch.tsv 里对 MissionMaster / EventMaster 各随机抽 50 行，
附上该行当前 TM 的 en/cn/source/note，供人工判断规则精度。
"""
import collections
import random
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]   # tools/tm/x.py -> repository/
TM = REPO / "tm"


def load(path: Path) -> dict[str, dict[str, str]]:
    lines = path.read_text(encoding="utf-8").splitlines()
    head = lines[0].split("\t")
    rows: dict[str, dict[str, str]] = {}
    for line in lines[1:]:
        q = line.split("\t")
        if len(q) < len(head):
            q += [""] * (len(head) - len(q))
        rows[q[0]] = dict(zip(head, q))
    return rows


def main() -> None:
    flagged: dict[str, list[tuple[int, float]]] = collections.defaultdict(list)
    for line in (TM / "reports" / "id-content-mismatch.tsv").read_text(encoding="utf-8").splitlines()[1:]:
        table, row, rate, _flag = line.split("\t")
        flagged[table].append((int(row), float(rate)))

    out = ["table\trow\tsame_rate\tcol\ten\tcn\tsource\tnote"]
    summary = []
    for table in ("MissionMaster", "EventMaster"):
        rows = load(TM / "master" / f"{table}.tsv")
        total = len({k.split(":")[2] for k in rows})
        fl = flagged.get(table, [])
        summary.append((table, total, len(fl)))
        random.seed(7)
        sample = random.sample(fl, min(50, len(fl)))
        for rid, rate in sorted(sample):
            cells = [v for k, v in rows.items()
                     if k.split(":")[1] == table and k.split(":")[2] == str(rid)]
            for c in cells[:2]:
                out.append("\t".join([
                    table, str(rid), f"{rate:.3f}", c["key"].split(":")[-1],
                    c["en"][:70], c["cn"][:70], c["source"], c["note"][:30],
                ]))
    (TM / "reports" / "mismatch-sample.tsv").write_text("\n".join(out) + "\n", encoding="utf-8")
    print(summary)
    print("sample rows", len(out) - 1)


if __name__ == "__main__":
    main()
