#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
生成「识花训练」—— 用**真实商品图**做的认花游戏。
------------------------------------------------------------
用户的方向（原话）：
  「商品实物与图片效果应该可以做成游戏类的来进行学习使用，可以快速进行查询。
    鲜花，绿植，包装等等知识都应该可以用来学习，这才是元宇宙花艺」

⚠️ 上一轮养护四关栽在"不好玩"上，复盘结论是：**判据选错了** ——
   那些探针量的都是"机制在不在"，没有一条量"人愿不愿意玩第二局"。
   这一轮**天然不一样的地方**：有 502 张真实商品图。
   ⇒ 所以游戏的核心必须是**看图**（这是唯一有图像资产的地方），
     而不是再去做一套文字问答（那就是养护四关的老路）。

⚠️ 干扰项的选择 = 这个游戏有没有学习价值的分水岭：
   如果干扰项是随机品类（玫瑰 vs 仙人掌），一眼就能分，**学不到东西**。
   ⇒ 优先选**同子品类**（玫瑰 vs 玫瑰），这才是花艺学徒真正的难点。
   鲜花有真源子品类（`SUBCAT_RULES`）；绿植/资材真源里没有 ⇒ 退到同品类。
"""
import json, io, os, re, time
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
D = os.path.join(HERE, '_shop-data')
OUT = os.path.join(HERE, '识花训练.html')


def infer_main(type_id, name=''):
    t = type_id or ''
    if t.startswith('0116'):
        return '鲜花'
    if t.startswith('013180'):
        return '绿植'
    if t.startswith('013190'):
        return '资材'
    n = name or ''
    if re.search('盆栽|多肉|绿植|植物|树', n):
        return '绿植'
    if re.search('花泥|剪刀|包装|丝带|胶带|花瓶|花器|贺卡|喷漆|纸|盒|袋|桶|绳|罐|瓶|胶', n):
        return '资材'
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
SUB_MAT = [
    ('包装纸', '包装|牛皮|欧雅|雪梨|玻璃纸'),
    ('花瓶花器', '花瓶|花器|瓶|罐|缸|托盘|架'),
    ('耗材', '喷漆|丝带|胶带|胶|绳|剪刀|花泥|保鲜|保水|竹签|手套|吸管|铁丝|扎带'),
]


# ⚠️⚠️ 绿植的「学习分组」：**这不是管家婆的官方分类**。
#    真源（`SUBCAT_RULES`）明确写着"绿植：子分类是档位，名称里没有任何线索 ⇒ 一律返回 ''"。
#    但**学习不能一坨 306 条**（用户原话：「今天认识玫瑰，明天认识康乃馨」——
#    要的是"分块推进"）⇒ 这里按**名称关键词**分几个块，只为"分块学得动"。
#    ⚠️ 所以它只进**识花训练**的数据；图鉴页仍用"价位档"（那边要对齐线上口径）。
GREEN_GROUPS = [
    ('多肉 · 仙人掌', '多肉|仙人|球属|龙舌兰|块根|芦荟|十二卷|生石花|虎尾兰|玉露|景天|法师|瓦苇|空气凤梨'),
    ('观叶', '榕|竹|蕨|万年青|龟背|绿萝|橡皮树|琴叶|散尾葵|发财树|朱蕉|龙血|竹芋|蔓绿绒|合果芋|冷水花|网纹草|豆瓣绿|椒草'),
    ('开花植物', '兰|菊|绣球|茉莉|栀子|海棠|凤梨|百合|月季|牡丹|茶花|红掌|白掌|仙客来|杜鹃|石斛|蟹爪'),
    ('树 · 大型', '树|棕|椰|幸福|平安|巴西木|鸭脚木|鹅掌柴|千年木|龙血树'),
    ('草 · 小盆栽', '草|苔|迷你|桌面|小盆栽'),
]


def infer_sub(k, name):
    n = name or ''
    if k == '鲜花':
        for s, p in SUB_FLOWER:
            if re.search(p, n):
                return s
        # ⚠️ 真源规则推不出品种的（约 54 条）给个**正经名字**：
        #    留空的话模块卡上会显示"鲜花/鲜花"这种怪东西（品类和品种同名）。
        return '鲜花 · 综合'
    if k == '资材':
        for s, p in SUB_MAT:
            if re.search(p, n):
                return s
        return ''
    if k == '绿植':
        for s, p in GREEN_GROUPS:
            if re.search(p, n):
                return s
        return '绿植 · 综合'      # 名字里没线索的归这儿（约 95 条）
    return ''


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
    if not u:
        return ''
    if u.startswith('http://'):
        u = 'https://' + u[7:]
    if '!' in u or '?' in u:
        return u
    return u + ('!200x200' if 'qiniu' in u else '?imageView2/1/w/200/h/200')


def big(u):
    return re.sub(r'(!|\?).*$', '', u) + '?imageView2/0/w/800' if u else ''


def num2(v):
    try:
        return round(float(v), 2)
    except Exception:
        return 0.0


def load_sales():
    """真实销量（近 30 天销售出库单统计）—— 用户原话：
    「**一般常卖的才会显示，不常卖的知识不用一直讲**」。
    ⚠️ 没有销量数据就只能拍脑袋定"常卖"，所以这个文件是那句话的依据。
    ⚠️ 里面混着"定金 Z"这种非商品条目（qty 43166），**必须排除**
      —— 它是收款科目，不是货。"""
    fp = os.path.join(D, 'sales.json')
    if not os.path.exists(fp):
        print('  ⚠️ 没有 sales.json ⇒ 这一轮**不带销量**（先跑 _shop-sales.py）')
        return {}
    raw = json.loads(io.open(fp, encoding='utf-8').read())
    BAD = ('定金', '运费', '手工费', '差价', '补差', '测试', '赠品', '邮费')
    out = {}
    for k, v in raw.items():
        nm = v.get('nm') or ''
        if any(w in nm for w in BAD):
            continue
        out[k] = v
    return out


def qty_of(sales, code, name):
    """按编码优先、名字兜底取销量。"""
    for k in ((code or '').strip(), (name or '').strip()):
        if k and k in sales:
            return float(sales[k].get('qty') or 0)
    return 0.0


def load_combos():
    """套餐单独一类（用户原话：「套餐可以单独分一类」）。
    ⚠️ 套餐**自己没有图**（628 条 picUrl 全为 0）⇒ 封面用**成分花材的图拼**（实测 88.9% 拼得出）。
    ⚠️ 干扰项用同**系列**（`parFullname`，如"罗曼蒂克"）—— 跟鲜花"玫瑰考玫瑰"一个道理。
    """
    cb = json.loads(io.open(os.path.join(D, 'combos.json'), encoding='utf-8').read())
    prods = json.loads(io.open(os.path.join(D, 'products.json'), encoding='utf-8').read())
    pm = {str(x.get('id')): x for x in prods}
    rows, seen = [], set()
    for c in cb:
        if c.get('deleted') or c.get('stopped'):
            continue
        name = (c.get('fullName') or '').strip()
        if not name or name in seen or is_stopped(name):
            continue
        # ⭐ 2026-11-10 精准化（同 load() 的排除）：模糊源不进题池——
        #    名字带"花瓶/瓶插/带花瓶"的套餐（处暑花瓶/寒露瓶插…）：图是花、名是瓶；
        #    资材类套餐（器皿/耗材）同理。图鉴/套餐配花里有名字对照，保留那边。
        if re.search('花瓶|瓶插|带花瓶', name) or infer_main(c.get('typeId') or '', name) == '资材':
            continue
        cover, price, ing = [], 0.0, []
        for d in (c.get('comboDetails') or []):
            x = pm.get(str(d.get('ptypeId')))
            if not x:
                continue
            nm2 = x.get('fullName') or ''
            if is_stopped(nm2):
                continue
            if nm2 and nm2 not in ing:
                ing.append(nm2)          # ⚠️ 成分**名字**也要存：学习卡要标"由这些组成"
            img = norm_img(x.get('picUrl') or '')
            if img and len(cover) < 4:
                cover.append(img)
        if len(cover) < 2:          # 少于 2 张拼不出"组合"的感觉，不出题
            continue
        seen.add(name)
        try:
            price = round(float((c.get('ptypeCombo') or {}).get('total') or 0), 2)
        except Exception:
            price = 0.0
        series = (c.get('parFullname') or '').strip() or '未分类'
        if '未分类' in series:
            series = '套餐 · 其他'
        rows.append({
            'n': name, 'c': c.get('userCode') or '', 'k': '套餐', 'sc': series,
            's': c.get('standard') or '', 'p': price, 'i': cover[0], 'cv': cover,
            'ing': ing[:8],               # 成分名（最多 8 个，够说明"由什么组成"）
            'q': round(qty_of(SALES, c.get('userCode'), name), 1),
        })
    return rows


SALES = load_sales()


TEMP = {}
try:
    import io as _io
    # ⚠️ 用 care-flowers.json（温区+水位+乙烯+手法全），不是 flower-temp.json（只有温区）
    TEMP = {x['n']: x for x in json.loads(_io.open(os.path.join(HERE, 'care-flowers.json'), encoding='utf-8').read())}   # ⚠️ 它在工作区根（_quick-build 写的），不在 _shop-data
except Exception:
    TEMP = {}   # 养护数据缺了就不显示该行，别的照旧


def load():
    prods = json.loads(io.open(os.path.join(D, 'products.json'), encoding='utf-8').read())
    base, seen = {}, set()
    for p in prods:
        if p.get('deleted') or p.get('stopped'):
            continue
        img = norm_img(p.get('picUrl') or '')
        if not img:
            continue                    # ⚠️ 没图的不能进这个游戏（游戏就是"看图"）
        name = (p.get('fullName') or '').strip()
        if not name or name in seen:
            continue                    # ⚠️ 重名的会变成歧义题（两个选项都对），直接剔
        if is_stopped(name):
            continue                    # ⚠️ 名字里写着"（停用）"的也别出题（stopped 字段不可靠）
        k = infer_main(p.get('typeId'), name)
        if k == '其他':
            continue
        seen.add(name)
        pr = (p.get('prices') or [{}])[0]
        base[name] = {
            'n': name, 'c': p.get('userCode') or '', 'k': k,
            'sc': infer_sub(k, name), 's': p.get('standard') or '',
            'p': num2(pr.get('retailPrice')), 'i': img,
            'q': round(qty_of(SALES, p.get('userCode'), name), 1),   # 近 30 天卖了多少
        }

    # ⭐⭐⭐ 2026-10-31：**以 game-items.json（在售快照）为准**。
    #   原来这页是按管家婆遍历的，而小游戏已经改成快照为准 ⇒ 两边名字对不上
    #   （实测 810 vs 944，只有 328 同款）：小游戏里认过的花，
    #   识花训练的复习队列**有一半不认识**。
    #   ⇒ 这里也按 game-items.json 出题，管家婆那份只用来补"子类 / 销量"。
    gi = json.loads(io.open(os.path.join(D, 'game-items.json'), encoding='utf-8').read())
    rows, used = [], set()
    for x in gi:
        n = (x.get('n') or '').strip()
        if not n or n in used or not x.get('i'):
            continue
        used.add(n)
        r = dict(base.get(n) or {})
        r.update({
            'n': n,
            'c': r.get('c') or '',
            'k': x.get('c') or r.get('k') or '鲜花',
            # 快照独有款没有管家婆子类 ⇒ 从名字推（不然"玫瑰考玫瑰"会退化成随便考） */
            'sc': r.get('sc') or infer_sub(x.get('c') or '鲜花', n),
            's': r.get('s') or '',
            'p': x.get('p') or r.get('p') or 0,
            'i': x['i'],                       # 图统一用题库里的（快照主图）
            'q': r.get('q') or 0,
        })
        if x.get('cv'):
            r['cv'] = (x.get('cv') or [])[:4]
        # ⭐ 2026-11-10（用户："不要弄得太模糊，要精准一些"）：识花训练是**认花**——
        #    资材（琥珀花瓶/云朵瓶/包装纸…）整类排除：商品图里常带着花、名字却是器皿/耗材，
        #    和小游戏「认名字」同一类模糊（分门别类游戏里才专门练它们）。
        if r['k'] == '资材':
            continue
        # ⭐ 2026-11-10 用户确认的第二类模糊：节气"瓶插"套餐（处暑花瓶/夏至花瓶/立夏带花瓶…）——
        #    商品图 = 花插在瓶里，名字以"花瓶"结尾 ⇒ 图是花、名是瓶。名字含"瓶"的套餐排除
        #    （酒瓶兰是绿植真名，不受影响；图鉴/套餐配花里有名字对照，保留）。
        if re.search('花瓶|瓶插|带花瓶', n):
            continue
        # ⭐ 养护行：认识一种花材，卡上就该有"放几度"（同源养护速查的 29 种；只带已验证的）
        if r['k'] in ('鲜花', '绿植'):
            for tn, tv in TEMP.items():
                if tn in n and '°C' in (tv.get('t') or ''):
                    r['care'] = tv['t'] + ' · 水位 ' + (tv.get('w') or '—') + ' · 乙烯 ' + (tv.get('e') or '—')
                    r['careQ'] = tn
                    break
        rows.append(r)
    print('  识花训练题库：%d 条（以在售快照为准）' % len(rows))
    return rows

    return rows


def build(rows):
    from collections import Counter as C
    kinds = C(r['k'] for r in rows)
    subs = C(r['sc'] or '(无子类)' for r in rows if r['k'] == '鲜花')
    stat = {
        'total': len(rows), 'kinds': dict(kinds),
        'built': time.strftime('%Y-%m-%d %H:%M'),
    }
    payload = json.dumps({'rows': rows, 'meta': stat}, ensure_ascii=False, separators=(',', ':'))
    tpl = io.open(os.path.join(HERE, '_learn-tpl.html'), encoding='utf-8').read()
    # ⭐ 注释不进产物（模板里的 /* */ 是给维护者看的，别让门店手机为它付流量）
    #   ⚠️ 必须在替数据**之后**再裁：占位符本身就是 /*__DATA__*/ 这种注释写法。
    import re as _re
    html = tpl.replace('/*__DATA__*/null', payload)
    _b = len(html.encode('utf-8'))
    html = _re.sub(r'/\*.*?\*/', '', html, flags=_re.S)
    io.open(OUT, 'wb').write(html.encode('utf-8'))
    print('   裁注释 %.0f → %.0f KB' % (_b / 1024, len(html.encode('utf-8')) / 1024))
    return stat, kinds, subs


if __name__ == '__main__':
    rows = load() + load_combos()   # ⭐ 套餐单独一类，走同一套出题逻辑
    st, kinds, subs = build(rows)
    hot = [r for r in rows if (r.get('q') or 0) > 0]
    print('可出题商品 %d 个（有图 + 名字唯一）；其中**近 30 天真卖过**的 %d 个（%.0f%%）'
          % (st['total'], len(hot), 100.0 * len(hot) / max(1, st['total'])))
    print('  按品类：', ' / '.join('%s %d' % (k, v) for k, v in kinds.most_common()))
    print('  鲜花子品类：', ' / '.join('%s %d' % (k, v) for k, v in subs.most_common()))
    # 干扰项来源够不够（同子类要有 ≥3 个，否则退到同品类）
    thin = [k for k, v in subs.items() if k != '(无子类)' and v < 4]
    print('  ⚠️ 子类不足 4 个的（只能退到同品类做干扰）：', ' / '.join(thin) if thin else '无')
    print('产物：%s  (%.1f KB)' % (OUT, os.path.getsize(OUT) / 1024.0))
