"""Maintainer term rulings, shared by tm/glossary.py and the M2 build.

* ``RULING_REPLACE``: whole-substring replacements applied to every Chinese value
  written into the game (master, UI, story) and to glossary candidates.
* ``RULING_CN``: the final Chinese for an English name.  The build also applies it
  to story speaker fields (``m_name``) whose English is exactly that name, e.g.
  v1.5.2 labels Chimi's lines as 千亦 (Chimata's name).
* ``BAD_CANDIDATES``: known mismatches the glossary must not list.

Changing a ruling changes the next build; record the decision in docs/M1-DATA-STATUS.md.
"""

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
    # 2026-12-10 维护者裁定的其余用词（T1.5 / 复审 R6）
    ("米斯蒂亚", "米斯蒂娅"),
    ("茨木童子之手", "茨木童子之臂"),
    ("慧乃子", "慧之子"),
    ("词匠25号", "言语大师25号"),
    # T2.4 lint: the CN replacement font has no U+30FB (・), so a katakana middle dot
    # would render as tofu; U+00B7 (·) is the correct Chinese separator and is covered.
    ("・", "·"),
    # Same for the Japanese wave dash U+301C: the font covers the fullwidth tilde U+FF5E.
    ("\u301c", "\uff5e"),
]
# 指定英文条目的最终用词（全名与短名分开：卡片用全名，名册/列表用短名）
RULING_CN = {
    "Flandre Scarlet": "芙兰朵露·斯卡蕾特",
    "Remilia Scarlet": "蕾米莉亚·斯卡蕾特",
    "Alice Margatroid": "爱丽丝·玛格特罗伊德",
    "Ibaraki-Douji's Arm": "茨木童子之臂",
    "Wordsmith No. 25": "言语大师25号",
    # 已定用词（T1.5）；v1.5.2 剧情把 Chiyari 的 24 句说话人标成了「千亦」（天弓千亦的名字）
    "Chiyari Tenkajin": "天火人血枪",
    "Chiyari": "血枪",
    "Chimata Tenkyuu": "天弓千亦",
    "Chimata": "千亦",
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
