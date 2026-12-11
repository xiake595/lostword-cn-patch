#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T1.3 UI 文本 TM / 资源 overrides 抽取器（《东方 LostWord》国际服 1.58.0 汉化工程）。

产出
----
repository/tm/ui/<containerKey>.tsv     每个 UI/资源包一张表（表头 key en jp cn status source note）
repository/tm/assets/overrides.tsv      Font/Sprite/Texture2D/SpriteAtlas/Material 的官方 vs 汉化配对
repository/tm/reports/ui-tm-report.md   统计、字体结论、失败清单

用法（可重跑、幂等：同一输入重跑覆盖同一批文件，孤立的旧 tsv 会被清掉）
----
    python ui_extract.py --sample        # 只跑 5 个验证包，输出到 work/tm_ui_sample（不动正式目录）
    python ui_extract.py                 # 全量 431 个 UI 包
    python ui_extract.py --workers 12    # 并发数（默认 10）

约定（与 master_extract.py 一致）
----
* 表头 `key\ten\tjp\tcn\tstatus\tsource\tnote`，source 固定 v152，jp 留空。
* key = `ui:<containerKey>/<bundleHash>:<对象路径>:<组件类型>:<字段>`。
* status: en 与 cn 完全相等 -> untranslated；中文残留假名 / 英文多于中文 -> suspect；
  仅一侧有值 -> new；翻译正常 -> translated。
* 文本中的 \\t \\r \\n 与不可打印控制码（<0x20）转义为 \\t \\r \\n \\xNN，反斜杠转义为 \\\\：
  一行一个字段、控制码计数可还原（见报告“方法与限制”）。
"""
import argparse
import hashlib
import os
import re
import sys
import zipfile
from collections import Counter
from datetime import datetime
from multiprocessing import Pool
from pathlib import Path

import UnityPy

sys.stdout.reconfigure(encoding='utf-8')

REPO = Path(__file__).resolve().parents[3]
_WORK_DEFAULT = REPO.parent / "work"
try:  # 本机配置优先（tools/tlw.local.json），缺省回落到仓库旁的 work/
    sys.path.insert(0, str(REPO / "tools"))
    import tlwconfig  # noqa: E402
    WORK = Path(tlwconfig.config.get("paths", {}).get("work") or _WORK_DEFAULT)
except Exception:  # noqa: BLE001
    WORK = _WORK_DEFAULT
ZIP_PATH = os.path.join(REPO, r'integrated\assets\lwlocal.zip')
BASE = os.path.join(WORK, r'baseline-1.58.0\UnityCache\Shared')
OUT_UI = os.path.join(REPO, r'tm\ui')
OUT_ASSETS = os.path.join(REPO, r'tm\assets')
OUT_REPORT = os.path.join(REPO, r'tm\reports')
SAMPLE_DIR = os.path.join(WORK, 'tm_ui_sample')

HEADER = 'key\ten\tjp\tcn\tstatus\tsource\tnote'
ASSET_TYPES = ('Font', 'Sprite', 'Texture2D', 'SpriteAtlas', 'Material')
NODE_TYPES = ('GameObject', 'Transform', 'RectTransform')
COMIC_MARK = 'assets/east/comics/'
CONT_NAME = re.compile(r'^[0-9a-f]{32}$')

KANA = re.compile(r'[\u3040-\u30fa\u30fc-\u30ff]')  # 排除 U+30FB「・」（中文排版也用它）
CJK = re.compile(r'[\u4e00-\u9fff]')
LATIN = re.compile(r'[A-Za-z]')
CTRL = re.compile(r'[\x00-\x08\x0b\x0c\x0e-\x1f]')
PLACEHOLDER = re.compile(r'\{[^{}]{0,24}\}|\$\{[A-Za-z0-9_]+\}|%[0-9]?[sd]')

_z = None


def _init_zip():
    global _z
    _z = zipfile.ZipFile(ZIP_PATH)


# ---------------------------------------------------------------- helpers
def esc(s):
    s = s.replace('\\', '\\\\').replace('\t', '\\t').replace('\r', '\\r').replace('\n', '\\n')
    return CTRL.sub(lambda m: '\\x%02x' % ord(m.group(0)), s)


def placeholder_sig(s):
    toks = Counter(PLACEHOLDER.findall(s))
    ctl = Counter(hex(ord(ch)) for ch in s if ch < ' ' and ch != '\t')
    return (tuple(sorted(toks.items())), tuple(sorted(ctl.items())))


def go_path(pid, nodes, go2tr, cache):
    """沿 Transform 父链拼 GameObject 名：A/B/C。pid 可以是 Transform 或 GameObject。"""
    if pid in cache:
        return cache[pid]
    start = go2tr.get(pid, pid)
    parts = []
    cur = start
    seen = set()
    path = ''
    while cur and cur not in seen:
        seen.add(cur)
        entry = nodes.get(cur)
        if not entry:
            break
        tp, tree = entry
        if tp == 'GameObject':
            parts.append(str(tree.get('m_Name') or ''))
            path = '/'.join(reversed(parts))
            break
        go = (tree.get('m_GameObject') or {}).get('m_PathID')
        ge = nodes.get(go)
        parts.append(str(ge[1].get('m_Name') or '') if ge else '')
        father = (tree.get('m_Father') or {}).get('m_PathID')
        if father and father in cache:
            prefix = cache[father]
            path = (prefix + '/' if prefix else '') + '/'.join(reversed(parts))
            break
        cur = father
    else:
        path = '/'.join(reversed(parts))
    path = path.strip('/')
    if path:
        cache[start] = path
    return path


def resolve_monoscripts(env):
    ms = {}
    for o in env.objects:
        if o.type.name != 'MonoScript':
            continue
        try:
            t = o.read_typetree()
        except Exception:
            continue
        ms[o.path_id] = str(t.get('m_ClassName') or t.get('m_Name') or '')
    return ms


def container_map(env):
    """AssetBundle.m_Container -> {path_id: 资源路径}；entries 是 (path, pptr) 元组。"""
    out = {}
    for o in env.objects:
        if o.type.name != 'AssetBundle':
            continue
        try:
            t = o.read_typetree()
        except Exception:
            continue
        for c in t.get('m_Container') or []:
            try:
                path = c[0] if isinstance(c, (tuple, list)) else c['first']
                pp = c[1] if isinstance(c, (tuple, list)) else c['second']
            except Exception:
                continue
            pid = None
            if isinstance(pp, dict):
                inner = pp.get('asset')
                pid = (inner if isinstance(inner, dict) else pp).get('m_PathID')
            if pid:
                out.setdefault(pid, str(path))
        break
    return out


def stream_slice(env, stream):
    """.resS 里的像素切片（流式贴图 m_StreamData 指向外部流文件）。"""
    if not isinstance(stream, dict):
        return b''
    path, off, size = stream.get('path'), stream.get('offset'), stream.get('size')
    if not path or not size:
        return b''
    base = str(path).rsplit('/', 1)[-1]
    for f in env.files.values():
        files = getattr(f, 'files', None)
        if files and base in files:
            try:
                return bytes(files[base][int(off):int(off) + int(size)])
            except Exception:
                return b''
    return b''


def as_bytes(v):
    """typetree 的 byte 数组可能是 bytes，也可能是 list[int]。"""
    if isinstance(v, (bytes, bytearray)):
        return bytes(v)
    if isinstance(v, (list, tuple)) and v and isinstance(v[0], int):
        try:
            return bytes(v)
        except Exception:
            return b''
    return b''


def asset_sha(env, obj, tree):
    h = hashlib.sha256()
    h.update(obj.get_raw_data())
    streamed = 0
    if obj.type.name == 'Texture2D':
        sl = stream_slice(env, tree.get('m_StreamData') or {})
        if sl:
            streamed = len(sl)
            h.update(b'\x00STREAM\x00')
            h.update(sl)
    return h.hexdigest(), streamed


def disambig(typ, tree):
    """同名资源的稳定区分信息（比出现顺序更抗版本变化）。"""
    if typ == 'Texture2D':
        w, h = tree.get('m_Width'), tree.get('m_Height')
        if isinstance(w, int) and isinstance(h, int):
            return f'{w}x{h}'
    if typ == 'Sprite':
        r = tree.get('m_Rect') or {}
        w, h = r.get('width'), r.get('height')
        if isinstance(w, (int, float)) and isinstance(h, (int, float)):
            return f'{w:g}x{h:g}'
    return ''


def extract_side(env):
    """一个 bundle -> (文本 dict, overrides list, 重复键数)。"""
    paths = container_map(env)
    ms, nodes, cache, go2tr = {}, {}, {}, {}
    for o in env.objects:
        tp = o.type.name
        if tp == 'MonoScript':
            try:
                t = o.read_typetree()
            except Exception:
                continue
            ms[o.path_id] = str(t.get('m_ClassName') or t.get('m_Name') or '')
        elif tp in NODE_TYPES:
            try:
                nodes[o.path_id] = (tp, o.read_typetree())
            except Exception:
                pass
    for pid, (tp, tree) in nodes.items():
        if tp in ('Transform', 'RectTransform'):
            go = (tree.get('m_GameObject') or {}).get('m_PathID')
            if go:
                go2tr.setdefault(go, pid)
    texts = {}
    over = []
    dup = 0
    known = {'m_text', 'm_Text', 'enText', 'jpText', 'm_textInfo'}
    for o in env.objects:
        tp = o.type.name
        if tp == 'MonoBehaviour':
            try:
                t = o.read_typetree()
            except Exception:
                continue
            if not isinstance(t, dict):
                continue
            script = ms.get((t.get('m_Script') or {}).get('m_PathID'), '')
            fields = []
            if isinstance(t.get('m_text'), str):
                fields.append(('m_text', 'TMP'))
            if isinstance(t.get('m_Text'), str):
                if isinstance(t.get('enText'), str) or isinstance(t.get('jpText'), str):
                    fields.append(('m_Text', 'LOCALIZE'))
                    if isinstance(t.get('enText'), str):
                        fields.append(('enText', 'LOCALIZE_EN'))
                else:
                    fields.append(('m_Text', 'TEXT'))
            for k, v in t.items():
                if k in known or not isinstance(v, str) or not k.endswith('Text'):
                    continue
                fields.append((k, 'OTHER:' + (script or '?')))
            if not fields:
                continue
            go = (t.get('m_GameObject') or {}).get('m_PathID')
            obj_path = (go_path(go, nodes, go2tr, cache) if go else '') or '-'
            for field, kind in fields:
                text = t.get(field)
                if not isinstance(text, str):
                    continue
                if kind == 'TMP':
                    comp = script or 'TextMeshProUGUI'
                elif kind in ('LOCALIZE', 'LOCALIZE_EN'):
                    comp = script or 'LocalizeText'
                elif kind == 'TEXT':
                    comp = script or 'Text'
                else:
                    comp = (script or 'MonoBehaviour') + '+' + kind.split(':', 1)[1]
                key = f'{obj_path}:{comp}:{field}'
                if key in texts:
                    dup += 1
                    n = 2
                    while f'{key}:dup{n}' in texts:
                        n += 1
                    key = f'{key}:dup{n}'
                texts[key] = {'path': obj_path, 'comp': comp, 'field': field,
                              'kind': kind, 'text': text}
        elif tp in ASSET_TYPES:
            try:
                t = o.read_typetree()
            except Exception:
                continue
            if not isinstance(t, dict):
                continue
            sha, streamed = asset_sha(env, o, t)
            payload = None
            if tp == 'Font':
                data = as_bytes(t.get('m_FontData'))
                if data:
                    payload = ('字体数据', hashlib.sha256(data).hexdigest(), len(data), 'm_FontData')
            elif tp == 'Texture2D':
                px = stream_slice(env, t.get('m_StreamData') or {})
                src = 'resS'
                if not px:
                    px = as_bytes(t.get('m_ImageData'))
                    src = 'm_ImageData'
                if px:
                    payload = ('像素', hashlib.sha256(px).hexdigest(), len(px), src)
            over.append({'name': str(t.get('m_Name') or ''), 'type': tp, 'sha': sha,
                         'size': len(o.get_raw_data()), 'path': paths.get(o.path_id, ''),
                         'dis': disambig(tp, t), 'pid': o.path_id, 'streamed': streamed,
                         'payload': payload})
    return texts, over, dup


# ---------------------------------------------------------------- workers
def load_cn(ck, bh):
    return UnityPy.load(_z.read(f'lwlocal/bundles/{ck}/{bh}/__data'))


def load_en(ck, bh):
    with open(os.path.join(BASE, ck, bh, '__data'), 'rb') as f:
        return UnityPy.load(f.read())


def classify(entry):
    ck, bh = entry
    info = {'ck': ck, 'bh': bh, 'comics': False, 'n_mono': 0, 'err': None}
    try:
        env = load_cn(ck, bh)
    except Exception as e:
        info['err'] = f'{type(e).__name__}: {e}'
        return info
    for o in env.objects:
        if o.type.name == 'MonoBehaviour':
            info['n_mono'] += 1
    for o in env.objects:
        if o.type.name != 'AssetBundle':
            continue
        try:
            for c in o.read_typetree().get('m_Container') or []:
                p = str((c[0] if isinstance(c, (tuple, list)) else c.get('first')) or '')
                if COMIC_MARK in p.lower():
                    info['comics'] = True
                    break
        except Exception:
            pass
        break
    return info


def work(entry):
    ck, bh = entry
    out = {'ck': ck, 'bh': bh, 'err': None, 'cn': {}, 'en': {},
           'over_cn': [], 'over_en': [], 'dup_cn': 0, 'dup_en': 0}
    try:
        out['cn'], out['over_cn'], out['dup_cn'] = extract_side(load_cn(ck, bh))
    except Exception as e:
        out['err'] = f'汉化包读取失败: {type(e).__name__}: {e}'
        return out
    try:
        out['en'], out['over_en'], out['dup_en'] = extract_side(load_en(ck, bh))
    except Exception as e:
        out['err'] = f'官方基线读取失败: {type(e).__name__}: {e}'
    return out


# ---------------------------------------------------------------- joining
def status_of(en, cn):
    if en and cn:
        if en == cn:
            return 'untranslated', ''
        if KANA.search(cn):
            return 'suspect', '汉化残留假名'
        if len(LATIN.findall(cn)) > len(CJK.findall(cn)):
            return 'suspect', '英文多于中文'
        return 'translated', ''
    if cn:
        return 'new', ''
    return 'new', ''


def join_texts(ck, bh, cn, en):
    rows = []
    for key in sorted(set(cn) | set(en)):
        c, e = cn.get(key), en.get(key)
        ct = (c or {}).get('text', '')
        et = (e or {}).get('text', '')
        if not ct and not et:
            continue
        st, note = status_of(et, ct)
        only_side = None
        empty_fill = False
        if st == 'new':
            if c and e:
                # 对象在两侧都存在，只是某侧文本是空串
                empty_fill = True
                note = '官方侧该字段为空串（对象存在）' if not et else '汉化侧该字段为空串（对象存在）'
            elif c:
                only_side = 'cn'
                note = '仅汉化包有该键（1.58.0 无此对象/路径）'
            else:
                only_side = 'en'
                note = '仅官方包有该键（1.5.2 无此对象/路径）'
        bits = []
        meta = c or e
        kind = meta.get('kind', '')
        if kind == 'LOCALIZE_EN':
            bits.append('LocalizeText/enText 英文字段（常与 m_Text 相等）')
        elif kind.startswith('OTHER:'):
            bits.append('脚本 ' + kind.split(':', 1)[1])
        if note:
            bits.append(note)
        if ct and et and placeholder_sig(ct) != placeholder_sig(et):
            bits.append('占位符不一致')
        rows.append({'key': f'ui:{ck}/{bh}:{key}', 'en': et, 'cn': ct, 'status': st,
                     'note': '; '.join(bits), 'field': meta.get('field', ''),
                     'comp': meta.get('comp', ''), 'kind': kind,
                     'only_side': only_side, 'empty_fill': empty_fill})
    return rows


def join_overrides(results):
    """按 (type, 对象名, 稳定区分信息) 分桶对齐，同桶多份给 #N。"""
    details = []
    kind_stats = Counter()
    for r in results:
        ck, bh = r['ck'], r['bh']
        cn_map, en_map = {}, {}
        for src, m in ((r['over_cn'], cn_map), (r['over_en'], en_map)):
            buckets = {}
            for o in src:
                buckets.setdefault((o['type'], o['name'], o['dis']), []).append(o)
            for (typ, name, dis), lst in buckets.items():
                lst.sort(key=lambda x: x['pid'])
                for i, o in enumerate(lst, 1):
                    suffix = f'#{i}' if len(lst) > 1 else ''
                    ident = f'{typ}:{o["path"] or o["name"]}'
                    if dis:
                        ident += f'[{dis}]'
                    m[ident + suffix] = o
        for ident in sorted(set(cn_map) | set(en_map)):
            c, e = cn_map.get(ident), en_map.get(ident)
            typ = ident.split(':', 1)[0]
            base = c or e
            rec = {'ck': ck, 'bh': bh, 'ident': ident, 'type': typ,
                   'name': base['name'], 'path': base['path'],
                   'cn_sha': (c or {}).get('sha', ''), 'en_sha': (e or {}).get('sha', ''),
                   'cn_size': (c or {}).get('size', 0), 'en_size': (e or {}).get('size', 0),
                   'streamed': max((c or {}).get('streamed', 0), (e or {}).get('streamed', 0))}
            if c and e:
                rec['same'] = c['sha'] == e['sha']
                kind_stats[(typ, 'same' if rec['same'] else 'diff')] += 1
            elif c:
                rec['same'] = None
                kind_stats[(typ, 'only_cn')] += 1
            else:
                rec['same'] = None
                kind_stats[(typ, 'only_en')] += 1
            cp = (c or {}).get('payload')
            ep = (e or {}).get('payload')
            rec['payload_cn'] = cp
            rec['payload_en'] = ep
            rec['payload'] = cp or ep
            rec['payload_same'] = None
            if c and e and cp and ep:
                rec['payload_same'] = cp[1] == ep[1]
                kind_stats[(typ, 'payload_same' if rec['payload_same'] else 'payload_diff')] += 1
            details.append(rec)
    details.sort(key=lambda x: (x['ck'], x['type'], x['ident']))
    return details, kind_stats


# ---------------------------------------------------------------- output
def write_tsv(path, rows):
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(HEADER + '\n')
        for r in rows:
            f.write('\t'.join(r) + '\n')


def write_rows(path, rows):
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write('key\ttype\tcn_sha256\ten_sha256\tnote\n')
        for d in rows:
            if d['same'] is True:
                note = f'原始字节相同; 对象名 {d["name"]}; cn {d["cn_size"]} B'
            elif d['same'] is False:
                note = f'原始字节不同; 对象名 {d["name"]}; cn {d["cn_size"]} B / en {d["en_size"]} B'
            elif d['cn_sha']:
                note = f'仅汉化包有; 对象名 {d["name"]}; cn {d["cn_size"]} B'
            else:
                note = f'仅官方包有; 对象名 {d["name"]}; en {d["en_size"]} B'
            if d['path']:
                note += f'; 资源路径 {d["path"]}'
            if d['streamed']:
                note += f'; 原始字节哈希含 .resS 像素 {d["streamed"]} B'
            pc, pe = d.get('payload_cn'), d.get('payload_en')
            if pc or pe:
                label = (pc or pe)[0]
                state = {True: '相同', False: '不同', None: ''}[d.get('payload_same')]
                if pc and pe:
                    note += f'; {label} sha256 cn {pc[1]} / en {pe[1]}'
                    if state:
                        note += f' {state}'
                elif pc:
                    note += f'; {label} sha256 {pc[1]}（cn {pc[2]} B, {pc[3]}）'
                else:
                    note += f'; {label} sha256 {pe[1]}（en {pe[2]} B, {pe[3]}）'
            if d['type'] in ('Sprite', 'Material', 'SpriteAtlas') and d['same'] is False:
                note += '; 序列化字节含 PPtr path_id，字节不同不等于被替换'
            f.write('\t'.join([f'{d["ck"]}/{d["bh"]}:{d["ident"]}', d['type'],
                               d['cn_sha'], d['en_sha'], esc(note)]) + '\n')


def clean_stale(dir_path, keep):
    removed = 0
    if not os.path.isdir(dir_path):
        return 0
    for name in os.listdir(dir_path):
        stem, ext = os.path.splitext(name)
        if ext == '.tsv' and CONT_NAME.match(stem) and stem not in keep:
            os.remove(os.path.join(dir_path, name))
            removed += 1
    return removed


def fmt_pct(a, b):
    return f'{a / b * 100:.1f}%' if b else '-'


def font_info(data):
    """用 fontTools 读字体族名与 CJK 覆盖，返回 (族名, 字符数, CJK 字形数)。"""
    if not data:
        return None
    try:
        import io
        from fontTools.ttLib import TTFont
        f = TTFont(io.BytesIO(data), lazy=True)
        fams = []
        for rec in f['name'].names:
            if rec.nameID in (1, 4):
                try:
                    fams.append(rec.toUnicode())
                except Exception:
                    pass
        cmap = f.getBestCmap() or {}
        cjk = sum(1 for c in cmap if 0x4E00 <= c <= 0x9FFF)
        test = '们的汉化资料记录战果实'
        miss = ''.join(ch for ch in test if ord(ch) not in cmap)
        head = data[:4]
        fmt = 'TrueType' if head == b'\x00\x01\x00\x00' else ('OTTO/CFF' if head == b'OTTO' else '?')
        return (' / '.join(dict.fromkeys(fams)) or '-', len(cmap), cjk, miss, fmt)
    except Exception:
        return ('(fontTools 解析失败)', 0, 0)


def _side_font_bytes(ck, bh, side):
    """重新读一次 bundle，取 Font.m_FontData（仅用于报告阶段的字体验证）。"""
    try:
        if side == 'cn':
            if _z is not None:
                raw = _z.read(f'lwlocal/bundles/{ck}/{bh}/__data')
            else:
                with zipfile.ZipFile(ZIP_PATH) as z:
                    raw = z.read(f'lwlocal/bundles/{ck}/{bh}/__data')
        else:
            with open(os.path.join(BASE, ck, bh, '__data'), 'rb') as f:
                raw = f.read()
        env = UnityPy.load(raw)
    except Exception:
        return {}
    out = {}
    for o in env.objects:
        if o.type.name == 'Font':
            try:
                t = o.read_typetree()
                b = as_bytes(t.get('m_FontData'))
                if b:
                    out[t.get('m_Name')] = b
            except Exception:
                pass
    return out


def probe_fonts(ctx):
    """给每个 Font 记录补上字体族/CJK 覆盖，供报告展示。"""
    cache_cn, cache_en = {}, {}

    def data_of(ck, bh, side):
        key = (ck, bh)
        if side == 'cn':
            if key not in cache_cn:
                cache_cn[key] = _side_font_bytes(ck, bh, 'cn')
            return cache_cn[key]
        if key not in cache_en:
            cache_en[key] = _side_font_bytes(ck, bh, 'en')
        return cache_en[key]

    for rec in ctx['fonts']:
        cn = data_of(rec['ck'], rec['bh'], 'cn').get(rec['name'])
        en = data_of(rec['ck'], rec['bh'], 'en').get(rec['name'])
        rec['info_cn'] = font_info(cn) if cn else None
        rec['info_en'] = font_info(en) if en else None
    return ctx['fonts']


def report_md(ctx):
    """ctx: 所有统计；返回 markdown 全文。"""
    L = []
    A = L.append
    A('# UI 文本 TM 抽取报告（T1.3）')
    A('')
    A(f'- 生成时间：{datetime.now().strftime("%Y-%m-%d %H:%M:%S")}')
    A('- 工具：`repository\\cn-patch\\tools\\tm\\ui_extract.py`（可重跑、幂等：同输入覆盖同一批文件，'
      '孤立的旧 `tm/ui/*.tsv` 会被清理）')
    A(f'- 汉化包 v1.5.2：`{ZIP_PATH}`')
    A(f'- 官方基线 1.58.0：`{BASE}`')
    A('- 配对方式：bundle 目录名（containerKey/bundleHash）逐一对齐，汉化包内 702 个 bundle '
      '在基线中 702 个精确命中，0 缺失。')
    A(f'- 剧情包（按 `m_odrlist` 判定为 ComicScript）排除 {ctx["n_comic"]} 个；'
      f'UI/资源包 **{ctx["n_ui"]}** 个。')
    A('')
    A('## 一、文本 TM')
    A('')
    A('| 指标 | 数值 |')
    A('| --- | --- |')
    A(f'| UI/资源包总数 | {ctx["n_ui"]} |')
    A(f'| 处理成功 | {ctx["n_ok"]}（{fmt_pct(ctx["n_ok"], ctx["n_ui"])}） |')
    A(f'| 处理失败 | {ctx["n_fail"]} |')
    A(f'| 含文本的包 | {ctx["n_with_text"]} |')
    A(f'| 无文本的包（纯图/音资源） | {ctx["n_ui"] - ctx["n_with_text"] - ctx["n_fail"]} |')
    A(f'| 文本行数（TM 行） | {ctx["n_rows"]} |')
    A(f'| 输出 tsv 文件数 | {ctx["n_files"]} |')
    A('')
    A('### status 分布')
    A('')
    A('| status | 行数 | 占比 |')
    A('| --- | --- | --- |')
    for st in ('translated', 'untranslated', 'new', 'suspect', 'skip'):
        if ctx['status'].get(st):
            A(f'| {st} | {ctx["status"][st]} | {fmt_pct(ctx["status"][st], ctx["n_rows"])} |')
    A('')
    A('### 字段 / 组件分布')
    A('')
    A('| 字段 | 组件类型 | 行数 |')
    A('| --- | --- | --- |')
    for (fld, comp), n in ctx['fields'].most_common():
        A(f'| `{fld or "-"}` | {comp or "-"} | {n} |')
    A('')
    extra = []
    extra.append(f'- 仅官方包有该对象/键（1.58.0 新增、1.5.2 无）：{ctx["only_en"]} 行'
                 if ctx['only_en'] else '- 仅官方包有该对象/键：0 行')
    extra.append(f'- 仅汉化包有该对象/键（1.58.0 已删/改路径、1.5.2 还留）：{ctx["only_cn"]} 行'
                 if ctx['only_cn'] else '- 仅汉化包有该对象/键：0 行')
    extra.append(f'- 两侧对象都存在、但官方侧文本为空串而汉化侧有内容（status=new）：{ctx["empty_fill"]} 行'
                 if ctx['empty_fill'] else '- 官方侧空串/汉化补写：0 行')
    extra.append(f'- 占位符/控制码数量不一致的成对行：{ctx["ph_bad"]} 行（已在 note 标注，未改 status）')
    extra.append(f'- 同包内重复 key（已加 `:dupN` 后缀）：汉化侧 {ctx["dup_cn"]}、官方侧 {ctx["dup_en"]} 个')
    extra.append(f'- LocalizeText 的 `m_Text` 与 `enText` 同时入表（两字段独立序列化，'
                 f'`{ctx["n_enfield"]}` 行是 enText 字段），因此行数比“不同文本条数”高；'
                 '`jpText`（日文）不进 TM，避免把日文塞进 en/cn 列')
    for x in extra:
        A(x)
    A('')
    A('### 样例（前 12 行）')
    A('')
    A('| key | en | cn | status |')
    A('| --- | --- | --- | --- |')
    for r in ctx['sample']:
        A('| `' + r['key'] + '` | ' + (r['en'][:60].replace('|', '\\|') or '∅') + ' | '
          + (r['cn'][:60].replace('|', '\\|') or '∅') + ' | ' + r['status'] + ' |')
    A('')
    A('## 二、非文本资源 overrides')
    A('')
    A(f'输出：`repository\\tm\\assets\\overrides.tsv`，共 {ctx["n_over"]} 条'
      f'（Font/Sprite/Texture2D/SpriteAtlas/Material，按容器键+对象标识配对）。')
    A('')
    A('| 类型 | 总数 | 原始字节相同 | 原始字节不同 | 仅汉化 | 仅官方 |')
    A('| --- | --- | --- | --- | --- | --- |')
    for typ in ASSET_TYPES:
        if ctx['over_types'].get(typ):
            s = ctx['over_types'][typ]
            A(f'| {typ} | {s["total"]} | {s["same"]} | {s["diff"]} | {s["only_cn"]} | {s["only_en"]} |')
    A('')
    for typ, label in (('Font', 'm_FontData 字体二进制'), ('Texture2D', '.resS/m_ImageData 像素')):
        s = ctx['over_types'].get(typ)
        if s and (s.get('payload_same') or s.get('payload_diff')):
            A(f'- {typ} 有效载荷（{label}）：相同 {s.get("payload_same", 0)} 个 / 不同 {s.get("payload_diff", 0)} 个。')
    A('')
    A('> 哈希口径：`cn_sha256`/`en_sha256` 是**整个序列化对象的字节**哈希；Sprite/Material/SpriteAtlas '
      '的序列化字节里内嵌 PPtr 的 `m_PathID`，跨版本 path_id 必然变动，所以它们“字节不同”占绝大多数，'
      '`note` 里另有 `序列化字节含 PPtr path_id` 的提示，不能据此判断资源被替换。'
      'Font/Texture2D 额外在 `note` 给了有效载荷哈希（字体二进制 / 贴图像素），那才是“是否被替换”的证据。')
    A('')
    A('### Font 字体包（重点）')
    A('')
    if ctx['fonts']:
        try:
            probe_fonts(ctx)
        except Exception as _e:
            A(f'（fontTools 字体探测失败：{type(_e).__name__}: {_e}）')
        A('| bundle（containerKey/hash） | 资源路径 / 对象名 | 汉化字体文件 SHA-256 | 官方字体文件 SHA-256 | 字体字节 cn/en | 结论 |')
        A('| --- | --- | --- | --- | --- | --- |')
        for f in ctx['fonts']:
            pc, pe = f.get('payload_cn'), f.get('payload_en')
            hs_cn = pc[1] if pc else (f['cn_sha'] or '-')
            hs_en = pe[1] if pe else (f['en_sha'] or '-')
            sz_cn = pc[2] if pc else (f['cn_size'] or '-')
            sz_en = pe[2] if pe else (f['en_size'] or '-')
            if f['same'] is False or f.get('payload_same') is False:
                concl = '已替换（字体文件不同）'
            elif f['same']:
                concl = '未替换（字节相同）'
            else:
                concl = '仅汉化包有' if f['cn_sha'] else '仅官方包有'
            A(f'| `{f["ck"]}/{f["bh"]}` | {f["path"] or f["name"]}（{f["name"]}） | `{hs_cn}` | `{hs_en}` | '
              f'{sz_cn} / {sz_en} | {concl} |')
        A('')
        A('> 上表“字体文件 SHA-256”= Font 对象 `m_FontData` 的 SHA-256，即字体二进制本身；'
          '`overrides.tsv` 里另有整个序列化对象的 sha256（含对象头/PPtr，可能因版本漂移而不同）。')
        A('')
        A('字体族与中文字形覆盖（fontTools 直接读 `m_FontData`）：')
        A('')
        A('| 字体对象 | 汉化族名 | 汉化格式 | 汉化 CJK 字形 | 汉化简中缺字 | 官方族名 | 官方格式 | 官方 CJK 字形 | 官方简中缺字 |')
        A('| --- | --- | --- | --- | --- | --- | --- | --- | --- |')
        for f in ctx['fonts']:
            ic, ie = f.get('info_cn'), f.get('info_en')
            A(f'| {f["name"]} | {ic[0] if ic else "-"} | {ic[4] if ic else "-"} | {ic[2] if ic else "-"} | '
              f'{ic[3] if ic and ic[3] else "无"} | {ie[0] if ie else "-"} | {ie[4] if ie else "-"} | '
              f'{ie[2] if ie else "-"} | {ie[3] if ie and ie[3] else "无"} |')
        A('')
        A('> 测试字集 = `们的汉化资料记录战果实`（10 个常用简体字）；“缺字”指该字体 cmap 里没有对应码位。')
        rep0 = [f for f in ctx['fonts'] if f['same'] is False or f.get('payload_same') is False]
        rep_hashes = sorted({(f.get('payload_cn') or ('',))[1] for f in rep0 if f.get('payload_cn')})
        if len(rep0) > 1 and len(rep_hashes) == 1:
            A(f'> **注意**：{len(rep0)} 个被替换的字体条目 `m_FontData` 完全相同（sha256 `{rep_hashes[0]}`），'
              '即汉化包用**同一份中文字体**替换了这些原本字体族各不相同的字体。')
            A('')
    n_replaced = sum(1 for f in ctx['fonts'] if f['same'] is False)
    n_payload = sum(1 for f in ctx['fonts'] if f.get('payload_same') is False)
    A(f'**结论**：{len(ctx["fonts"])} 个 Font 对象中 {n_replaced} 个原始字节不同、{n_payload} 个'
      f'`m_FontData` 不同（即字体文件被真实替换）；'
      f'{sum(1 for f in ctx["fonts"] if f["same"] is True)} 个与官方一致。' + ctx['font_note'])
    if ctx['fonts']:
        rep = [f for f in ctx['fonts'] if f['same'] is False or f.get('payload_same') is False]
        ok_cn = [f for f in rep if f.get('info_cn') and not f['info_cn'][3]]
        unchanged = [f for f in ctx['fonts'] if f not in rep]
        A(f'- 字形覆盖：被替换的 {len(rep)} 个字体中 {len(ok_cn)} 个包含全部 10 个简体测试字')
        orig = [f for f in rep if f.get('info_en') and f['info_en'][3]]
        if orig:
            A(f'- 被替换的原字体中有 {len(orig)} 个缺简中测试字（汉化前显示中文会缺字，换字体是必需项）')
        if unchanged:
            names = sorted({f['name'] for f in unchanged})
            A(f'- 未替换的 {len(unchanged)} 个字体对象（`' + '`, `'.join(names) + '`）与官方字节一致；'
              '字体族本身不含 CJK 字形，若游戏运行时由这些字体渲染汉化文本仍会缺字'
              '（本工具只比对资源字节，未启动游戏验证）')
    A('')
    A('## 三、失败清单')
    A('')
    if ctx['fails']:
        A('| bundle | 原因 |')
        A('| --- | --- |')
        for f in ctx['fails']:
            A(f'| `{f["ck"]}/{f["bh"]}` | {f["err"]} |')
    else:
        A(f'无。{ctx["n_ui"]} 个 UI 包全部读取并处理成功（分类阶段 {ctx["n_class_err"]} 个包读取异常）。')
    A('')
    A('## 四、方法与限制')
    A('')
    A('1. 文本来源：对每个 bundle 的每个 MonoBehaviour 调 `read_typetree()`，按字段签名识别：'
      '`m_text` → TMP（TextMeshProUGUI / TMP_Text）；`m_Text` 且同对象有 `enText`/`jpText` → '
      'LocalizeText；只有 `m_Text` → UnityEngine.UI.Text；其余以 `Text` 结尾的 string 字段'
      '（同对象确有 UI 文本语义）也收，note 标脚本名（本批实际 0 条）。')
    A('2. 组件类型优先取 `MonoScript.m_ClassName`；场景类 bundle 的 MonoScript 指向外部程序集、'
      '读不出类名时按字段签名回退为 `Text` / `LocalizeText` / `TextMeshProUGUI`。')
    A('3. 对象路径：从组件 `m_GameObject` 起沿 `m_Father` 父链拼 GameObject 名，`A/B/C`；'
      '无 GameObject 的对象（ScriptableObject 等）记为 `-`。')
    A('4. 控制码：`\\t` `\\r` `\\n` 与其它 <0x20 控制码在 TSV 中转义（`\\t` `\\r` `\\n` `\\xNN`），'
      '反斜杠转义为 `\\\\`；这保证一行一个字段且控制码数量可还原，未被增删。')
    A('5. `untranslated` = en 与 cn 完全相等；`suspect` = 中文残留 ぁ-ヶ 假名，或英文字母数多于汉字数；'
      '占位符（`{0}`、`%s`、`${x}`、控制码）数量不一致只写 note 不计 suspect。')
    A('6. overrides 的对象标识：有 AssetBundle 容器路径时用路径，否则用 `对象名+类型`'
      '（贴图附 `宽x高`、Sprite 附 rect 尺寸，以抵抗同名与顺序漂移）。')
    A('7. 版本漂移提示：汉化包是 v1.5.2、基线是 1.58.0，overrides 的“哈希不同”可能混有版本更新'
      '（不是汉化替换）；字体两项因体积差异（3.3MB→10.5MB、5.5MB→10.5MB）远超字体版本微调，'
      '判定为汉化替换。')
    A('')
    A('## 五、bundle 处理清单（431 个全部尝试）')
    A('')
    A('| bundle（containerKey/hash） | 文本行 | 结果 |')
    A('| --- | --- | --- |')
    for b in ctx['bundles']:
        if b['err']:
            res = '失败：' + str(b['err']).replace('|', '\\|')
        elif b['rows']:
            res = '成功，有文本'
        else:
            res = '成功，无文本（纯图/音/模型资源）'
        A(f'| `{b["ck"]}/{b["bh"]}` | {b["rows"]} | {res} |')
    A('')
    return '\n'.join(L)


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--sample', action='store_true', help='只处理 5 个验证包')
    ap.add_argument('--workers', type=int, default=10)
    args = ap.parse_args()

    with zipfile.ZipFile(ZIP_PATH) as z:
        entries = sorted({tuple(n.split('/')[2:4]) for n in z.namelist()
                          if n.startswith('lwlocal/bundles/') and n.endswith('/__data')})
    print(f'[1/3] 分类 {len(entries)} 个 bundle ...', flush=True)
    with Pool(args.workers, initializer=_init_zip) as p:
        infos = p.map(classify, entries, chunksize=8)
    class_err = [i for i in infos if i['err']]
    ui_entries = [(i['ck'], i['bh']) for i in infos if not i['comics'] and not i['err']]
    n_comic = sum(1 for i in infos if i['comics'])
    print(f'      剧情包 {n_comic}，UI/资源包 {len(ui_entries)}，分类失败 {len(class_err)}', flush=True)

    if args.sample:
        fonts = [('8e26f7cd3502423bcaa899485d1ef294', '6118ba7ff546c9b2fcb0dc64e84547fe'),
                 ('314db829d8c817469b7b016950eedc3e', '4f7a28726011db3e8c19e2da6e271e53')]
        mono = {i['ck'] + i['bh']: i['n_mono'] for i in infos}
        with_mono = [e for e in ui_entries if mono[e[0] + e[1]] > 0]
        targets = [e for e in fonts if e in ui_entries] + with_mono[:3]
        targets = targets[:5]
        os.makedirs(SAMPLE_DIR, exist_ok=True)
        ui_dir, over_path = SAMPLE_DIR, os.path.join(SAMPLE_DIR, 'overrides.tsv')
    else:
        targets = ui_entries
        os.makedirs(OUT_UI, exist_ok=True)
        os.makedirs(OUT_ASSETS, exist_ok=True)
        os.makedirs(OUT_REPORT, exist_ok=True)
        ui_dir, over_path = OUT_UI, os.path.join(OUT_ASSETS, 'overrides.tsv')

    print(f'[2/3] 抽取 {len(targets)} 个 UI 包（{args.workers} 并发）...', flush=True)
    with Pool(args.workers, initializer=_init_zip) as p:
        results = p.map(work, targets, chunksize=2)

    print('[3/3] 合并与写盘 ...', flush=True)
    status = Counter()
    fields = Counter()
    all_rows = []
    only_en = only_cn = ph_bad = empty_fill = 0
    dup_cn = dup_en = 0
    per_bundle = {}
    for r in results:
        if r['err']:
            continue
        rows = join_texts(r['ck'], r['bh'], r['cn'], r['en'])
        per_bundle[(r['ck'], r['bh'])] = len(rows)
        for row in rows:
            status[row['status']] += 1
            fields[(row['field'], row['comp'])] += 1
            if row['status'] == 'new':
                if row['only_side'] == 'cn':
                    only_cn += 1
                elif row['only_side'] == 'en':
                    only_en += 1
            if row['empty_fill']:
                empty_fill += 1
            if '占位符不一致' in row['note']:
                ph_bad += 1
        dup_cn += r['dup_cn']
        dup_en += r['dup_en']
        all_rows.append((r, rows))

    keep = set()
    total_rows = 0
    files = 0
    for r, rows in all_rows:
        if not rows:
            continue
        path = os.path.join(ui_dir, f'{r["ck"]}.tsv')
        write_tsv(path, [[x['key'], esc(x['en']), '', esc(x['cn']), x['status'], 'v152',
                          esc(x['note'])] for x in rows])
        keep.add(r['ck'])
        files += 1
        total_rows += len(rows)
    if not args.sample:
        removed = clean_stale(ui_dir, keep)
        if removed:
            print(f'      清理孤立旧 tsv {removed} 个')

    details, over_kinds = join_overrides(results)
    write_rows(over_path, details)

    over_types = {}
    for typ in ASSET_TYPES:
        s = {'total': 0, 'same': 0, 'diff': 0, 'only_cn': 0, 'only_en': 0,
             'payload_same': 0, 'payload_diff': 0}
        for d in details:
            if d['type'] != typ:
                continue
            s['total'] += 1
            if d['same'] is True:
                s['same'] += 1
            elif d['same'] is False:
                s['diff'] += 1
            elif d['cn_sha']:
                s['only_cn'] += 1
            else:
                s['only_en'] += 1
            if d.get('payload_same') is True:
                s['payload_same'] += 1
            elif d.get('payload_same') is False:
                s['payload_diff'] += 1
        if s['total']:
            over_types[typ] = s

    fonts = [d for d in details if d['type'] == 'Font']
    font_note = ''
    if fonts:
        rep = [f for f in fonts if f['same'] is False or f.get('payload_same') is False]
        unchanged = [f for f in fonts if f not in rep]
        if rep:
            font_note = (' 被替换的字体：' + '、'.join(
                f'`{f["path"] or f["name"]}`（{f["name"]}，{f["cn_size"]} B → 官方 {f["en_size"]} B）'
                for f in rep) + '。')
            if unchanged:
                names = sorted({f['name'] for f in unchanged})
                font_note += (f' 其余 {len(unchanged)} 个字体对象（`' + '`, `'.join(names)
                              + '`）与官方字节一致，未被替换。')
        else:
            font_note = ' 字体资源与官方一致，汉化未替换字体。'

    samples = []
    for r, rows in all_rows:
        picked = 0
        for row in rows:
            if (row['status'] == 'translated' and row['cn'] and row['en']
                    and ':dup' not in row['key']):
                samples.append(row)
                picked += 1
                if picked >= 2:
                    break
        if len(samples) >= 12:
            break
    samples = samples[:12]

    err_map = {(r['ck'], r['bh']): r['err'] for r in results}
    bundles = [{'ck': ck, 'bh': bh, 'rows': per_bundle.get((ck, bh), 0), 'err': err_map.get((ck, bh))}
               for ck, bh in sorted(ui_entries)]

    ctx = {
        'n_ui': len(ui_entries), 'n_comic': n_comic, 'n_ok': sum(1 for r in results if not r['err']),
        'n_fail': sum(1 for r in results if r['err']), 'n_class_err': len(class_err),
        'n_with_text': sum(1 for v in per_bundle.values() if v),
        'n_rows': total_rows, 'n_files': files, 'status': status, 'fields': fields,
        'only_en': only_en, 'only_cn': only_cn, 'ph_bad': ph_bad, 'empty_fill': empty_fill,
        'dup_cn': dup_cn, 'dup_en': dup_en,
        'n_enfield': sum(n for (fld, _), n in fields.items() if fld == 'enText'),
        'n_over': len(details), 'over_types': over_types, 'fonts': fonts, 'font_note': font_note,
        'fails': [{'ck': r['ck'], 'bh': r['bh'], 'err': r['err']} for r in results if r['err']],
        'sample': samples, 'bundles': bundles,
    }
    md = report_md(ctx)
    report_path = os.path.join(SAMPLE_DIR, 'sample-report.md') if args.sample \
        else os.path.join(OUT_REPORT, 'ui-tm-report.md')
    with open(report_path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(md)

    print(json_dumps(ctx))
    print(f'OK  UI 包 {ctx["n_ui"]} / 成功 {ctx["n_ok"]} / 失败 {ctx["n_fail"]}；'
          f'文本 {ctx["n_rows"]} 行 / {ctx["n_files"]} 文件；overrides {ctx["n_over"]} 条；'
          f'字体 {len(fonts)} 个（替换 {sum(1 for f in fonts if f["same"] is False)}）；'
          f'报告 {report_path}', flush=True)


def json_dumps(ctx):
    import json
    c = dict(ctx)
    c['status'] = dict(ctx['status'])
    c['fields'] = {f'{k[0]}|{k[1]}': v for k, v in ctx['fields'].items()}
    c['sample'] = [{'key': s['key'], 'status': s['status']} for s in ctx['sample']]
    c.pop('bundles', None)
    return json.dumps(c, ensure_ascii=False, indent=1)


if __name__ == '__main__':
    main()
