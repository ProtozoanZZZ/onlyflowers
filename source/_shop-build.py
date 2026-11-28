#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
生成「鲜花图鉴」单文件页面（数据内嵌，双击即用）。
------------------------------------------------------------
数据源：管家婆网关取下来的 `_shop-data/products.json`（1082 条全量商品）
分类规则：**照抄** `inventory-app/src/services/gjpTransform.ts` 的
          `inferMainCategory` / `SUBCAT_RULES`（不自己重推 —— 技能里的硬纪律）。
图片：管家婆 `picUrl`（七牛 CDN，无防盗链）。
      实测可用尺寸：`!200x200`（10.5 KB）/ `?imageView2/0/w/400`（23 KB）/ 原图 340 KB
      ⇒ 列表用 `!200x200`，点开看大图才取 `?imageView2/0/w/1000`。
"""
import json, io, os, re, time
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
D = os.path.join(HERE, '_shop-data')
OUT = os.path.join(HERE, '鲜花图鉴.html')


# ══════════════════════════════════════════════════════════
# 分类规则（逐字照抄真源，别改）
# ══════════════════════════════════════════════════════════
def infer_main(type_id, name=''):
    t = type_id or ''
    if t.startswith('0116'):
        return '鲜花'
    if t.startswith('013180'):
        return '绿植'
    if t.startswith('013190'):
        return '资材耗材'
    n = name or ''
    if re.search('盆栽|多肉|绿植|植物|树', n):
        return '绿植'
    if re.search('花泥|剪刀|包装|丝带|胶带|花瓶|花器|贺卡|喷漆|纸|盒|袋|桶|绳|罐|瓶|胶', n):
        return '资材耗材'
    if re.search('玫瑰|百合|绣球|康乃馨|洋桔梗|向日葵|菊花|芍药|满天星|蕾丝|牡丹|郁金香|花|叶|枝|束|扎', n):
        return '鲜花'
    return '其他'


SUB_FLOWER = [
    ('果子', '果子|玫瑰果|蔷薇果|火龙珠|千日红|黄金球|风车果|桔叶|松果'),
    ('进口玫瑰', '^进口玫瑰|^进口'),
    ('非洲菊', '非洲菊|扶郎'),
    ('康乃馨', '康乃馨'),
    ('玫瑰', '玫瑰'),
    ('洋桔梗', '洋桔梗'),
    ('向日葵', '向日葵'),
    ('绣球', '绣球'),
    ('艺菊', '菊'),
    ('百合', '百合'),
    ('芍药', '芍药'),
    ('球根', '球根|种球|水仙|郁金香|风信子|银柳|朱顶红'),
    ('配花', '配花|满天星|蕾丝|情人草|洋甘菊|小米花|福禄考|土人参|勿忘我|石竹|飞燕|小雏菊|蓝星球|尤加利'),
    ('枝叶', '叶$|叶 |枝叶|竹芋|万年青|散尾葵|排草|春兰叶|蕨'),
]


def infer_sub(cat1, name):
    if cat1 != '鲜花':
        return ''
    n = name or ''
    for sub, pat in SUB_FLOWER:
        if re.search(pat, n):
            return sub
    return ''


# ══════════════════════════════════════════════════════════
# 图片 URL 规整（两件事都必须做，否则要么裂、要么爆流量）
# ══════════════════════════════════════════════════════════
# ══════════════════════════════════════════════════════════
# 名字里的"状态词"过滤（2026-10-07 加）
# ------------------------------------------------------------
# ⚠️⚠️ 实测：管家婆里**有的商品靠名字标状态，`stopped` 字段根本不标**——
#    库里 5 条带「（停用）」的商品，`stopped` 全是 false（等于没停用标记）。
#    ⇒ 只在 `stopped` 上过滤是漏的，必须**同时看名字**。
# ⚠️ 别把「【不要盘点!】」这类误伤 —— 那是"盘点时跳过"，商品是正常在卖的。
#    ⇒ 只按明确的停用词匹配。
# ⚠️ 本函数在 `_shop-build.py` / `_shop-build-combo.py` / `_game-build.py`
#    **三处各有一份**（三个脚本各自独立跑）—— 改这里就要三处一起改。
# ══════════════════════════════════════════════════════════
STOP_WORDS = ('停用', '已停用', '下架', '作废', '废弃', '不卖了')


def is_stopped(name):
    """名字里带停用词的 ⇒ 当成停用（哪怕 stopped 字段是 false）。"""
    n = name or ''
    return any(w in n for w in STOP_WORDS)


def norm_img(u):
    """① `http://` → `https://`：管家婆老账号的图是 http 的（264 条），
          页面现在跑在 file:// 下没事，但**一旦上线（https）就会被浏览器
          当混合内容拦掉**，图全裂 ⇒ 现在就统一成 https（实测同一张图 https 可取）。
       ② 补缩略图参数：有些 URL 不带参数 ⇒ 直接取**原图**（实测 135 KB 一张，
          442 张 = 60 MB）⇒ 必须补成缩略图（11 KB）。

    ⚠️⚠️ **两种 CDN 的参数不是同一套**（实测踩过，21 张图裂）：
        · `erp.qiniu.wsgjp.com`（1246 条）⇒ `!200x200` —— 这是七牛后台**配好的样式名**
        · `img01.yzcdn.cn`（106 条）⇒ 加 `!200x200` **直接 404**
          （它不认七牛样式名），要用 `?imageView2/1/w/200/h/200`（实测 11.5 KB）
        ⇒ 别想当然给"所有图"贴同一个后缀。"""
    if not u:
        return ''
    if u.startswith('http://'):
        u = 'https://' + u[7:]
    if '!' in u or '?' in u:      # 已经带处理参数了，别重复加
        return u
    if 'qiniu' in u:
        return u + '!200x200'
    return u + '?imageView2/1/w/200/h/200'


# ══════════════════════════════════════════════════════════
# 组数据
# ══════════════════════════════════════════════════════════
def num2(v):
    try:
        return round(float(v), 2)
    except Exception:
        return 0.0


# ⚠️ 绿植在**真源规则里没有二级分类** —— `SUBCAT_RULES` 的注释写得很明白：
#    「绿植：子分类是档位（轻松/慵懒/限量花卉/走心），名称里没有任何线索 ⇒ 一律返回 ''」。
#    ⇒ 不硬编一套"看着像"的品类（那会与线上口径不一致），改用**客观的价位档**当筛选维度。
GREEN_BANDS = [(0, 50, '50 元以下'), (50, 100, '50–100 元'),
               (100, 300, '100–300 元'), (300, 1 << 30, '300 元以上')]


def green_band(p):
    if p <= 0:
        return '未标价'
    for lo, hi, name in GREEN_BANDS:
        if lo <= p < hi:
            return name
    return '300 元以上'


def load(kind='flower'):
    products = json.loads(io.open(os.path.join(D, 'products.json'), encoding='utf-8').read())
    want = '鲜花' if kind == 'flower' else '绿植'
    rows = []
    for p in products:
        if p.get('deleted') or p.get('stopped'):
            continue
        name = p.get('fullName') or ''
        if infer_main(p.get('typeId'), name) != want:
            continue
        if is_stopped(name):
            continue                    # ⚠️ 名字里写"（停用）"的也剔（stopped 字段不可靠）
        pr = (p.get('prices') or [{}])[0]
        price = num2(pr.get('retailPrice'))
        rows.append({
            'n': name,
            'c': p.get('userCode') or '',
            's': p.get('standard') or '',
            'p': price,                                 # 零售价（给客人看的）
            'm': num2(pr.get('minSalePrice')),          # 最低价（折扣底线）
            'i': norm_img(p.get('picUrl') or ''),
            'k': (infer_sub('鲜花', name) or '其他') if kind == 'flower' else green_band(price),
        })
    if kind == 'flower':
        rows.sort(key=lambda x: (x['k'] == '其他', x['k'], x['n']))
    else:
        order = [b[2] for b in GREEN_BANDS] + ['未标价']
        rows.sort(key=lambda x: (order.index(x['k']) if x['k'] in order else 99, x['n']))
    return rows


UIS = {
    'flower': {
        'title': '鲜花图鉴', 'h1': '鲜花<em>图鉴</em>', 'subkind': '门店花材目录',
        'unit': '种', 'catword': '品种', 'file': '鲜花图鉴.html',
        'ph': '搜花名 / 编码，例如 玫瑰、康乃馨、ZHHMG',
        'empty': '没找到这样的花', 'icon': '花朵图标',
    },
    'green': {
        'title': '绿植图鉴', 'h1': '绿植<em>图鉴</em>', 'subkind': '绿植盆栽目录',
        'unit': '款', 'catword': '价位', 'file': '绿植图鉴.html',
        'ph': '搜绿植名 / 编码，例如 龟背竹、仙人柱、MHTXRZ',
        'empty': '没找到这样的绿植', 'icon': '叶片图标',
    },
}


def build_html(rows, kind='flower'):
    ui = UIS[kind]
    pics = sum(1 for r in rows if r['i'])
    stat = {
        'total': len(rows),
        'pics': pics,
        'cats': sorted(set(r['k'] for r in rows), key=lambda k: (k == '其他', k)),
        'pricelo': min((r['p'] for r in rows if r['p'] > 0), default=0),
        'pricehi': max((r['p'] for r in rows), default=0),
        'built': time.strftime('%Y-%m-%d %H:%M'),
        'ui': ui,
    }
    payload = json.dumps({'rows': rows, 'meta': stat}, ensure_ascii=False, separators=(',', ':'))
    tpl = io.open(os.path.join(HERE, '_shop-tpl.html'), encoding='utf-8').read()
    for k, v in (('__TITLE__', ui['title']), ('__H1__', ui['h1']), ('__PH__', ui['ph']),
                 ('__EMPTY__', ui['empty']), ('__ICONWORD__', ui['icon']),
                 ('__FOOTPIC__', '没有商品图的（有图的约占')):
        tpl = tpl.replace(k, v)
    html = tpl.replace('/*__DATA__*/null', payload)
    out = os.path.join(HERE, ui['file'])
    io.open(out, 'wb').write(html.encode('utf-8'))
    return stat, out


if __name__ == '__main__':
    import sys
    for kind in (sys.argv[1:] or ['flower']):
        rows = load(kind)
        st, out = build_html(rows, kind)
        print('%s %d 条 / 有图 %d（%.1f%%）/ 分组 %d 个'
              % (UIS[kind]['title'], st['total'], st['pics'],
                 100.0 * st['pics'] / max(1, st['total']), len(st['cats'])))
        print('  分组：', ' / '.join(st['cats']))
        print('  价格：%.1f ~ %.1f' % (st['pricelo'], st['pricehi']))
        print('  产物：%s  (%.1f KB)' % (out, os.path.getsize(out) / 1024.0))
