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
    19004: ('芙兰朵露·斯卡蕾特', '灾难性的囚禁少女', '芙兰朵露'),
    # 2026-12-11 热更新新增 4 行
    3919: ('玛艾露贝莉·赫恩', '解读教授之人', '玛艾露贝莉'),
    5072: ('上白泽慧音', '_TEST', '慧音'),
    5084: ('风见幽香', '_TEST', '幽香'),
    8050: ('古明地觉', '地底的小女王（记忆碎片5）', '觉'),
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


def _width(s: str) -> int:
    """显示宽度：全角/假名/汉字算 2，ASCII 算 1。"""
    return sum(2 if ord(ch) > 0x2E7F else 1 for ch in s)


def roster_name(name: str, short: str) -> str:
    """名册卡片用的名字。

    卡片一行大约放得下 5 个全角字；带「·」的欧美名（蕾米莉亚·斯卡雷特）会被截成
    「蕾米莉亚·…」，所以只保留点号前的名字。其余原样返回，保留官方全名。

    带括号的名字（`(Another)`、`小小恶魔(日）小` 这类变体）一律不改：括号本身是区分
    同名变体的信息，缩成 short_name 会让多行显示成同一个名字。没有点号的 6 字名
    （比那名居天子、爱塔妮缇拉尔瓦）也不动 —— 用 short_name 兜底会把「油库里蕾米莉亚」
    这类变体缩成「蕾米莉亚」，和本体重名，风险大于收益。
    """
    if '(' in name or '（' in name:
        return name
    if '·' in name:
        head = name.split('·')[0].strip()
        if head:
            return head
    return name


def build(official_cache, cn_cache):
    """生成 UnitMaster 新字节。返回 (bytes, edits, report)。"""
    official_cache, cn_cache = Path(official_cache), Path(cn_cache)
    off_path = find(official_cache, 'UnitMaster')
    cn_path = find(cn_cache, 'UnitMaster')
    off = lwmaster.load_master(off_path.read_bytes(), name='UnitMaster')
    cn = lwmaster.load_master(cn_path.read_bytes(), name='UnitMaster')
    cn_rows = cn.rows()

    edits, stats = [], {'copied': 0, 'manual': 0, 'kana_fix': 0, 'untouched': 0}
    renamed = []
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
        if 1 in vals:
            short = str(vals.get(4, ''))
            show = roster_name(str(vals[1]), short)
            if show != str(vals[1]):
                renamed.append((rid, str(vals[1]), show))
                vals[1] = show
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

    data = off.encrypt()
    report = {
        'official_rows': len(off.rows()),
        'cn_rows': len(cn_rows),
        'edits': len(edits),
        'stats': stats,
        'renamed_short': renamed,
        'still_non_cjk': bad[:200],
        'still_non_cjk_count': len(bad),
        'rotation': off.rotation,
        'bytes': len(data),
    }
    return data, edits, report


def _save(data, edits, report, out, report_path, zip_path=None, version=None, off_path=None):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    (out / 'UnitMaster.bytes').write_bytes(data)
    (out / 'edits.json').write_text(json.dumps(edits, ensure_ascii=False, indent=1), 'utf-8')
    Path(report_path).parent.mkdir(parents=True, exist_ok=True)
    Path(report_path).write_text(json.dumps(report, ensure_ascii=False, indent=1), 'utf-8')
    print(json.dumps({k: v for k, v in report.items()
                      if k not in ('still_non_cjk', 'renamed_short')}, ensure_ascii=False))
    print('renamed for roster:', len(report['renamed_short']))

    if zip_path and off_path is not None:
        import hashlib, zipfile
        zp = Path(zip_path)
        tmp = zp.with_suffix('.tmp')
        off_md5 = hashlib.md5(Path(off_path).read_bytes()).hexdigest()
        with zipfile.ZipFile(zp) as zin, zipfile.ZipFile(tmp, 'w', zipfile.ZIP_DEFLATED) as zout:
            # 必须保留原 ZIP 注释元数据并更新 master_base，避免破坏 T2.6 MasterGuard！
            if zin.comment:
                comment_txt = zin.comment.decode('utf-8', 'replace')
                if '\n' in comment_txt:
                    tag, raw_meta = comment_txt.split('\n', 1)
                    try:
                        meta = json.loads(raw_meta)
                        if version:
                            meta['cn_version'] = version
                        mb = meta.setdefault('master_base', {})
                        mb[Path(off_path).name] = off_md5
                        zout.comment = (tag + '\n' + json.dumps(meta, sort_keys=True)).encode('utf-8')
                    except Exception:
                        zout.comment = zin.comment
                else:
                    zout.comment = zin.comment
            for item in zin.infolist():
                item_data = zin.read(item.filename)
                if item.filename == 'lwlocal/version.txt' and version:
                    item_data = version.encode('utf-8') + b'\n'
                elif item.filename == f'lwlocal/master/{Path(off_path).name}':
                    item_data = data
                zout.writestr(item, item_data)
            if f'lwlocal/master/{Path(off_path).name}' not in zin.namelist():
                zout.writestr(f'lwlocal/master/{Path(off_path).name}', data)
        tmp.replace(zp)
        print('zip updated (metadata/master_base preserved):', zp)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--cache-official')
    ap.add_argument('--cache-cn')
    ap.add_argument('--out')
    ap.add_argument('--report')
    ap.add_argument('--zip')
    ap.add_argument('--version')
    a = ap.parse_args()
    data, edits, report = build(a.cache_official, a.cache_cn)
    _save(data, edits, report, a.out, a.report, a.zip, a.version,
          find(a.cache_official, 'UnitMaster'))
    if report['still_non_cjk_count']:
        print('WARNING: still non-CJK cells', report['still_non_cjk_count'],
              report['still_non_cjk'][:10], file=sys.stderr)


if __name__ == '__main__':
    main()
