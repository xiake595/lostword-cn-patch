"""给 mismatch-sample.tsv 做机器初筛，估计规则精度（决策 3 的“先抽 50 行”）。

判据：en 里出现 [Lx.y] / [L^x] 关卡记号时，cn 里的关卡记号必须一致；
Mission 名里还常带「通关…吧」「获得…所有★」结构，记号不一致基本可断定错位。
"""
import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
SAMPLE = REPO / "tm" / "reports" / "mismatch-sample.tsv"

MARK = re.compile(r"L\^?(\d+(?:\.\d+)?)")   # 国服里常写成 L^2，不带方括号


def marks(text: str) -> set[str]:
    return {m.group(1).replace("^", "") for m in MARK.finditer(text or "")}


def main() -> None:
    lines = SAMPLE.read_text(encoding="utf-8").splitlines()
    head = lines[0].split("\t")
    i_en, i_cn, i_tab = head.index("en"), head.index("cn"), head.index("table")
    stat = {"contradict": 0, "no_marker": 0, "agree": 0}
    per_table: dict[str, dict[str, int]] = {}
    for line in lines[1:]:
        q = line.split("\t")
        if len(q) < len(head):
            continue
        table = q[i_tab]
        d = per_table.setdefault(table, {"contradict": 0, "no_marker": 0, "agree": 0})
        a, b = marks(q[i_en]), marks(q[i_cn])
        if not a:
            stat["no_marker"] += 1
            d["no_marker"] += 1
        elif b and a != b:
            stat["contradict"] += 1
            d["contradict"] += 1
        else:
            stat["agree"] += 1
            d["agree"] += 1
    print(stat)
    for k, v in per_table.items():
        print(k, v)


if __name__ == "__main__":
    main()
