#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
生成「在售图鉴.html」—— 顾客端在售清单 + 顾客看到的主价
=======================================================
与另外三个图鉴的区别（这是用户 2026-10-18 要的"多出来一个在售图鉴"）：
  · 鲜花/绿植/套餐图鉴 → 来源**管家婆**，含库里的老品、花材、资材
  · **在售图鉴**       → 来源门店商品库快照，只有"上架卖着的"，价格是**顾客看到的主价**

数据：`_shop-data/goods-snap.json`（2026-10-24 抓的门店商品库快照）
  ⚠️⚠️ **这份是冻结快照，站上已没有任何东西会去更新它**（2026-11-24 用户要求
     停掉一切与有赞云对接的服务）。因此：
       · 页面上的"抓价时间"必须取自**文件 mtime**，不是构建时间；
       · 超过 3 天就必须在页面/首页/后台明说"已经是 N 天前的价"——
         店员拿它报价，错一个字就是赔钱。
"""
import io, json, os, re, time

HERE = os.path.dirname(os.path.abspath(__file__))
D = os.path.join(HERE, '_shop-data')
OUT = os.path.join(HERE, '在售图鉴.html')
TPL = os.path.join(HERE, '_instock-tpl.html')
# ⚠️ 冻结快照（2026-10-24 之后不再更新，站上没有任何东西会去拉它）
SNAP = os.path.join(D, 'goods-snap.json')


def price_stamp():
    """价格**真正被抓的时间**（= goods-snap.json 的修改时间）。

    ⚠️⚠️ 这里原来用的是 `time.strftime()`（**生成这一页的时间**）——
       于是脚本一跑，"价格是 0 天前抓的"就刷新成当天，而价格其实还是几天前的。
       页面上那句"超过 3 天必须说出来"的告警**永远不会触发**。
       ⇒ 报价的诚实性靠的是这个时间，必须是数据的时间，不是构建的时间。
    """
    src = SNAP
    try:
        t = time.localtime(os.path.getmtime(src))
        return time.strftime('%Y-%m-%d %H:%M', t)
    except Exception:
        return ''


def main():
    # ⭐ 题库里的鲜花名单/分类映射（切花判定 + 查价养护卡用）—— 必须在行循环之前
    _ALLGI = json.loads(
        io.open(os.path.join(D, 'game-items.json'), encoding='utf-8').read())
    # ⭐ 制作规范快照（photos-api production-guides，店里审核通过的）—— 款号命中就挂
    GUIDE = {}
    try:
        _gs = json.loads(io.open(os.path.join(D, 'guides-snap.json'), encoding='utf-8').read())
        GUIDE = _gs.get('guides') or {}
    except Exception:
        GUIDE = {}
    FLOWER_NAMES = set(x['n'] for x in _ALLGI if x.get('c') == '鲜花')
    CATMAP = dict((x['n'], x.get('c') or '') for x in _ALLGI)   # 名字 → 分类（查价卡判定切花用）

    yz = json.loads(io.open(SNAP, encoding='utf-8').read())
    BUILT = price_stamp()          # 价格抓取时间（不是构建时间）
    rows = []
    for x in yz:
        try:
            p = round(float(x.get('price') or 0) / 100.0, 2)
        except Exception:
            p = 0
        # ⚠️ 低于 1 元的是赠品/测试品，不进图鉴（否则会看到"¥0.01 的花束"）
        if p < 1:
            continue
        # ⚠️ 「订金 / 定金 / 运费 / 补差价」是**下单用的占位条目**，不是拿出来卖的花。
        #    挂在图鉴里，店员查价会查到一个"¥1 的订金"，非常误导。
        _t = str(x.get('title') or '')
        if any(k in _t for k in ('订金', '定金', '预定金', '运费', '补差价', '改价', '邮费')):
            continue
        imgs = [im.get('thumbnail') or im.get('image') or '' for im in (x.get('item_imgs') or [])]
        imgs = [u for u in imgs if u]
        # 主图换成 400 宽（列表里 240 太糊、原图太大）
        main_img = imgs[0].replace('/w/240/h/240', '/w/400/h/400') if imgs else ''
        rows.append({
            'n': str(x.get('title') or '').strip(),
            'c': str(x.get('item_no') or '').strip(),
            'p': p,
            'sub': str(x.get('sub_title') or '').strip(),
            # ⚠️ 「其他」是商品库的占位分组，等于没信息 —— 挂在卡上只是噪音
            'g': [g for g in (x.get('group_names') or []) if g and g.strip() not in ('其他', '其它')][:3],
            't': str(x.get('created_time') or '')[:10],
            'i': main_img,
            'u': str(x.get('detail_url') or ''),
            'cat': CATMAP.get(str(x.get('title') or '').strip(), ''),
            'guide': GUIDE.get(str(x.get('item_no') or '').strip()),
        })
    # ⭐ 养护行：详情灯箱里"放几度"（同源养护速查 29 种；只带已验证的，工作区根的 care-flowers.json）
    try:
        CARE = {x['n']: x for x in json.loads(
            io.open(os.path.join(HERE, 'care-flowers.json'), encoding='utf-8').read())}
    except Exception:
        CARE = {}
    # ⭐ 切花温区只挂**鲜花**：绿植盆栽（山地玫瑰/百合竹）和包装资材套切花温区是教错
    # 切花的**首段**集合（"红玫瑰 娜欧米"→"红玫瑰"）：图鉴 title 与题库名不完全一致，
    # 首段命中也算切花。"小山地玫瑰 咖啡"首段"小山地玫瑰"不在 ⇒ 多肉不误挂。
    FIRST_SEG = set(n.split(' ')[0] for n in FLOWER_NAMES)
    # 排除词：名字里带这些的不是切花（盆栽/多肉/花器……）—— 温区表管不到它们
    NOT_CUT = ('盆栽', '盘栽', '多肉', '山地玫瑰', '百合竹', '苔藓', '花盆', '花器', '花瓶', '包装')
    def is_cut(r):
        if any(k in r['n'] for k in NOT_CUT):
            return False
        return r['n'] in FLOWER_NAMES or r['n'].split(' ')[0] in FIRST_SEG
    for r in rows:
        if not is_cut(r):
            continue
        for tn, tv in CARE.items():
            if tn in r['n'] and '°C' in (tv.get('t') or ''):
                r['care'] = tv['t'] + ' · 水位 ' + (tv.get('w') or '—') + ' · 乙烯 ' + (tv.get('e') or '—')
                r['careQ'] = tn
                break

    rows.sort(key=lambda r: r['t'], reverse=True)

    payload = json.dumps({
        'rows': rows,
        'meta': {'built': BUILT, 'gen': time.strftime('%Y-%m-%d %H:%M'), 'total': len(rows)},
    }, ensure_ascii=False, separators=(',', ':'))

    tpl = io.open(TPL, encoding='utf-8').read()
    if '/*__DATA__*/null' not in tpl:
        raise SystemExit('模板里找不到 /*__DATA__*/null')
    import re as _re
    html = tpl.replace('/*__DATA__*/null', payload)
    html = _re.sub(r'/\*.*?\*/', '', html, flags=_re.S)
    io.open(OUT, 'wb').write(html.encode('utf-8'))

    # ⭐ 另外产出一份**极小索引**给首页查价用（只有 款号/名字/价）
    # ⚠️ 为什么单独一份：首页每次打开都要下载，塞 255KB 的整页数据不现实；
    #    而"查价"只需要 3 个字段（实测 ~27KB）。
    # ⚠️ 它必须和页面**同一次生成**，否则首页报的价和图鉴里的对不上。
    # ⚠️ 第 4 个字段是**系列**（"秋季精选 / 美拉德风 孟冬"）——
    #    顾客常说"有没有秋天的"，只搜花名会漏。代价：索引 40KB → 约 60KB。
    # ⭐ 第 5 位 = 分类（鲜花/绿植/资材/套餐）—— 查价的养护卡要靠它确认"这行是切花"
    #    （追加在尾部，向后兼容：老代码只读 [0..3] 不受影响）
    idx = [[r['c'], r['n'], r['p'], ' / '.join(r.get('g') or []), r.get('cat') or ''] for r in rows]
    ipath = os.path.join(HERE, 'instock-index.json')
    io.open(ipath, 'wb').write(json.dumps(
        {'built': BUILT, 'rows': idx},
        ensure_ascii=False, separators=(',', ':')).encode('utf-8'))
    print('✓ instock-index.json  %.0f KB  （首页查价用）' % (os.path.getsize(ipath) / 1024))

    # ⭐ 首页「最近上新」小卡
    #    ⚠️ 单独一个 1KB 文件，别塞进 60KB 的查价索引：首页为了一个角标
    #       把 60KB 提前拉一遍不值得（索引是"交互后才预取"的）。
    import datetime as _dt
    cut = (_dt.date.today() - _dt.timedelta(days=14)).isoformat()
    fresh = [r for r in rows if (r.get('t') or '') >= cut]
    fresh.sort(key=lambda r: r.get('t') or '', reverse=True)
    npath = os.path.join(HERE, 'newin.json')
    io.open(npath, 'wb').write(json.dumps({
        'built': BUILT,
        'days': 14, 'cut': cut, 'n': len(fresh),
        # 在售总款数：首页那张「在售图鉴」卡片要用（原来写死 627，会过时）
        'total': len(rows),
        # ⚠️ 这里存**全部**名字（不是前 8 个）：首页要拿它和"认过的"对一下，
        #    才能说出"还剩几款没认过"。名字都很短，14 条也只有几百字节。
        'names': [r['n'] for r in fresh],
    }, ensure_ascii=False, separators=(',', ':')).encode('utf-8'))
    print('✓ newin.json  %d 款近 14 天上新' % len(fresh))
    print('✓ 在售图鉴.html  %.0f KB  （%d 款在售）' % (os.path.getsize(OUT) / 1024, len(rows)))
    print('  最近上架 5 款：')
    for r in rows[:5]:
        print('    %-10s ¥%-9.2f %-10s %s' % (r['c'], r['p'], r['t'], r['n'][:26]))


if __name__ == '__main__':
    main()
