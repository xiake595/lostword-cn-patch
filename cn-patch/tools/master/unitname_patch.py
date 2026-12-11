# -*- coding: utf-8 -*-
"""填充 UnitMaster 角色名（中文），并写回 datapack。

用途：T4.1 —— 游戏里所有人名仍为英文，国服客户端已提供 741 行中文名
（name / alias_name / short_name）。官方 1.58.0 比国服多 56 行，由
glossary + 手工表补齐。name_kana 不翻译（国服原有假名照抄）。

用法：
  python tools/master/unitname_patch.py            # 只生成 out/unitname/*
  python tools/master/unitname_patch.py --zip integrated/assets/lwlocal.zip \
      --version v1.6-20261211                      # 同时更新 datapack 压缩包
"""
import argparse
import io
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lwmaster

KANA = re.compile(r'[\u3040-\u30ff]')
CN_KEYS = (1, 2, 3, 4)

# 官方有、国服没有的行：rid -> (name, alias_name, short_name)
MANUAL = {
    11002: ('雾雨魔理沙', '_TEST', '魔理沙'),
    1132: ('尘冢姥芽', '隐居圣域的山姥首领', '姥芽'),
    1133: ('封兽魑魅', '身份不明的狂暴野兽', '魑魅'),
    1134: ('道神驯子', '幽闭圣域的道祖神', '驯子'),
    2047: ('坂田合欢乃', '传说中的山之保姆', '合欢乃'),
    2052: ('火焰猫燐', '火焰轮葬送车', '燐'),
    2078: ('今泉影狼', '全副武装的海狼', '影狼'),
    2100: ('黑谷山女', '传播疫病的怪兽', '山女'),
    2104: ('封兽鵺', '请注意到我☆未知少女', '鵺'),
    2109: ('杖刀偶磨弓', '为角色扮演而生的偶像', '磨弓'),
    2111: ('吉吊八千慧', '行走的灵丹妙药', '八千慧'),
    2116: ('骊驹早鬼', '刚欲同盟无敌的女王（化石EX）', '早鬼'),
    2122: ('饭纲丸龙', '不能让部下发现我在角色扮演', '龙'),
    2124: ('姬虫百百世', '挖掘钻探的怪兽', '百百世'),
    2130: ('豫母都日狭美', '不请自来的温泉游客', '日狭美'),
    3013: ('八云蓝', '传授古老疗法的狐狸', '蓝'),
    3025: ('茨木华扇', '极其狡诈的鬼（Wild EX）', '华扇'),
    3101: ('琪斯美', '恐怖的井中精灵（地底EX）', '琪斯美'),
    3113: ('牛崎润美', '深渊的乳母', '润美'),
    3116: ('骊驹早鬼', '神秘的野兽女士', '早鬼'),
    4024: ('圣白莲', '逐渐褪色的古老教诲', '白莲'),
    4042: ('因幡帝', '海边的兔子', '帝'),
    4069: ('摩多罗隐岐奈', '至高无上究极绝对的秘密神（Hidden EX）', '隐岐奈'),
    5069: ('摩多罗隐岐奈', '最至高无上究极绝对的秘密神（Hidden PH）', '隐岐奈'),
    8051: ('古明地恋', '天生纯白之美（多元宇宙轨迹1-4）', '恋'),
    9372: ('星君(日)', '无', '星君'),
    9373: ('星君(月)', '无', '星君'),
    9374: ('星君(火)', '无', '星君'),
    9375: ('星君(水)', '无', '星君'),
    9376: ('星君(木)', '无', '星君'),
    9377: ('星君(金)', '无', '星君'),
    9378: ('星君(土)', '无', '星君'),
    9379: ('星君(星)', '无', '星君'),
    9380: ('星君(无)', '无', '星君'),
    9381: ('心君(日)', '无', '心君'),
    9382: ('心君(月)', '无', '心君'),
    9383: ('心君(火)', '无', '心君'),
    9384: ('心君(水)', '无', '心君'),
    9385: ('心君(木)', '无', '心君'),
    9386: ('心君(金)', '无', '心君'),
    9387: ('心君(土)', '无', '心君'),
    9388: ('心君(星)', '无', '心君'),
    9389: ('心君(无)', '无', '心君'),
    10010: ('西行寺幽幽子', '暗根之国的死龙（多元宇宙轨迹8-9）', '幽幽子'),
    11107: ('爱塔妮缇拉尔瓦', '过于接近神的蝴蝶妖精（Hidden PH）', '拉尔瓦'),
    12001: ('博丽灵梦', '降神巫女的假期', '灵梦'),
    13001: ('博丽灵梦', '降神巫女（记忆碎片5）', '灵梦'),
    13009: ('八云紫', 'DOUBLE BIND', '紫'),
    15002: ('雾雨魔理沙＆油库里魔理沙', '流星与魔法伙伴弹', '魔理沙＆油库里魔理沙'),
    15009: ('八云紫', '神隐背后的幕后黑手（樱花EX）', '紫'),
    15010: ('西行寺幽幽子', '轻盈的夏末幽灵', '幽幽子'),
    16002: ('雾雨魔理沙', '星雨之夜的魔法使（多元宇宙轨迹1-4）', '魔理沙'),
    17015: ('铃仙·优昙华院·因幡', '都城治安队长（多元宇宙轨迹1-1）', '铃仙'),
    17037: ('东风谷早苗', '人神合一的假期', '早苗'),
    19004: ('芙兰朵露·斯卡雷特', '灾难性的囚禁少女', '芙兰朵露'),
}

# 国服行里仍是假名的少数行，手工修正 (name, alias, short)
KANA_FIX = {
    1023: ('铃仙', '普通的月兔', '铃仙'),
    1028: ('玛艾露贝莉·赫恩', None, '玛艾露贝莉'),
    2053: ('灵乌路空(Another)', None, '空'),
    2090: ('永江衣玖(Another)', None, '衣玖'),
    4054: ('小野塚小町(Another)', None, '小町'),
    7010: ('西行寺幽幽子', None, '幽幽子'),
    8011: ('魂魄妖梦', None, '妖梦'),
    50050: ('油库里觉', None, '觉'),

    1802: ('玛艾露贝莉·赫恩', '_TEST', '玛艾露贝莉'),
    1918: ('北白河千百合', '_TEST', '千百合'),
    2004: ('芙兰朵露·斯卡雷特', '_TEST', '芙兰朵露'),
    2035: ('斯塔·萨菲娅', '_TEST', '斯塔'),
    3003: ('蕾米莉亚·斯卡雷特', '_TEST', '蕾米莉亚'),
    5030: ('琪露诺', '_TEST', '琪露诺'),
    5032: ('爱丽丝·玛格特罗依德', '_TEST', '爱丽丝'),
    8073: ('露米娅', '【红PH】超暗晦的宵暗妖怪', '露米娅'),
    9408: ('异变的残滓（无）', '无', '异变的残滓'),
    50005: ('油库里咲夜', '_TEST', '咲夜'),
    51011: ('油库里妖梦', '_TEST', '妖梦'),
}


def find(cache, table):
    for key, info in lwmaster.manifest_names(Path(cache)).items():
        if info['table'] == table:
            return Path(cache) / key
    raise SystemExit(f'找不到 {table} 于 {cache}')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--cache-official')
    ap.add_argument('--cache-cn')
    ap.add_argument('--out')
    ap.add_argument('--report')
    ap.add_argument('--zip')
    ap.add_argument('--version')
    a = ap.parse_args()

    off_path = find(a.cache_official, 'UnitMaster')
    cn_path = find(a.cache_cn, 'UnitMaster')
    off = lwmaster.load_master(off_path.read_bytes(), name='UnitMaster')
    cn = lwmaster.load_master(cn_path.read_bytes(), name='UnitMaster')
    cn_rows = cn.rows()

    edits, stats = [], {'copied': 0, 'manual': 0, 'kana_fix': 0, 'untouched': 0}
    for rid, r in off.rows().items():
        base = [lwmaster.to_py(x) for x in r.items]
        if rid in KANA_FIX:
            nm, al, sh = KANA_FIX[rid]
            vals = {c: v for c, v in ((1, nm), (3, al), (4, sh)) if v}
            stats['kana_fix'] += 1
        elif rid in cn_rows:
            cr = cn_rows[rid]
            cvals = [lwmaster.to_py(x) for x in cr.items]
            vals = {c: cvals[c] for c in CN_KEYS if c < len(cvals) and str(cvals[c]).strip()}
            stats['copied'] += 1
        elif rid in MANUAL:
            nm, al, sh = MANUAL[rid]
            vals = {1: nm, 3: al, 4: sh}
            stats['manual'] += 1
        else:
            stats['untouched'] += 1
            continue
        for c, new in vals.items():
            if str(base[c]) != str(new):
                edits.append({'table': 'UnitMaster', 'row_id': rid, 'col': c, 'old': base[c], 'new': new})

    lwmaster.apply_edits(off, [(e["row_id"], e["col"], e["new"], e["old"]) for e in edits])

    # 质检：1/3/4 列不允许残留假名/纯英文（_TEST 与个别拉丁标题除外）
    bad = []
    for rid, r in off.rows().items():
        for c in (1, 3, 4):
            v = str(lwmaster.to_py(r.items[c]))
            if not v:
                continue
            if KANA.search(v):
                bad.append((rid, c, v))
            elif not re.search(r'[\u4e00-\u9fff\u3000-\u303f\uff00-\uffef]', v):
                bad.append((rid, c, v))

    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / 'UnitMaster.bytes').write_bytes(off.encrypt())
    (out / 'edits.json').write_text(json.dumps(edits, ensure_ascii=False, indent=1), 'utf-8')
    report = {
        'official_rows': len(off.rows()),
        'cn_rows': len(cn_rows),
        'edits': len(edits),
        'stats': stats,
        'still_non_cjk': bad[:200],
        'still_non_cjk_count': len(bad),
        'rotation': off.rotation,
        'bytes': len(off.encrypt()),
    }
    Path(a.report).parent.mkdir(parents=True, exist_ok=True)
    Path(a.report).write_text(json.dumps(report, ensure_ascii=False, indent=1), 'utf-8')
    print(json.dumps({k: v for k, v in report.items() if k != 'still_non_cjk'}, ensure_ascii=False))

    if a.zip:
        import zipfile
        zp = Path(a.zip)
        tmp = zp.with_suffix('.tmp')
        with zipfile.ZipFile(zp) as zin, zipfile.ZipFile(tmp, 'w', zipfile.ZIP_DEFLATED) as zout:
            for item in zin.infolist():
                data = zin.read(item.filename)
                if item.filename == 'lwlocal/version.txt' and a.version:
                    data = a.version.encode('utf-8') + b'\n'
                elif item.filename == 'lwlocal/master/4c6c82a379efc3a6900021cb359ab194':
                    data = (out / 'UnitMaster.bytes').read_bytes()
                zout.writestr(item, data)
            if 'lwlocal/master/4c6c82a379efc3a6900021cb359ab194' not in zin.namelist():
                zout.writestr('lwlocal/master/4c6c82a379efc3a6900021cb359ab194',
                              (out / 'UnitMaster.bytes').read_bytes())
        tmp.replace(zp)
        print('zip updated:', zp)

    if bad:
        print('WARNING: still non-CJK cells', len(bad), bad[:10], file=sys.stderr)


if __name__ == '__main__':
    main()
