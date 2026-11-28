#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
生成「套餐图鉴」单文件页面。
------------------------------------------------------------
⚠️⚠️ **2026-10-16 更正**：这份注释原本写"套餐自己没有图（picUrl 0 条有）"——
   **那是错的，而且错在"我拉数据时把字段丢了"**。
   用户指出："套装的图片要放套餐的，可以参考下只和花助手的怎么调用套餐商品图片"，
   照 `desk-buddy/src/main/rules.js` 那句注释去查，才发现套餐行**本来就带 picUrl**
   （"原始套餐行里本来就有 picUrl（178/200 有图），接上就行"）。
   重新拉了一遍：**564 / 639 = 88% 有图**。
   ⇒ **现在的规则：套餐优先用【自己的图】；只有真没图的才退回成分拼贴。**
   ⇒ 封面用**成分里第一张有图的图**，并且做 **2×2 拼贴**（2~4 张）
      —— 因为"套餐 = 几种花的组合"，单张主花图会让人以为它就是那一种花。
   实测：能用成分图当封面的套餐 **557 / 628 = 88.7%**。
⚠️ 只有 11 条带 `mainPtype` 标记 ⇒ 不能靠它找主花，按成分顺序取即可。
"""
import json, io, os, time

HERE = os.path.dirname(os.path.abspath(__file__))
D = os.path.join(HERE, '_shop-data')
OUT = os.path.join(HERE, '套餐图鉴.html')


def num(v):
    try:
        return round(float(v), 2)
    except Exception:
        return 0.0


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
    """同 `_shop-build.py`：http→https + 补缩略图参数。
    ⚠️ 两种 CDN 参数不同（踩过）：七牛 `!200x200` / yzcdn `?imageView2/1/w/200/h/200`。"""
    if not u:
        return ''
    if u.startswith('http://'):
        u = 'https://' + u[7:]
    if '!' in u or '?' in u:
        return u
    # ⚠️⚠️ **ONLY 两个 CDN 才加参数**（2026-10-16 修）：
    #    原来的写法是"不是七牛就一律当 yzcdn"，结果给**淘宝/美团/小红书/抖音**的图
    #    也硬加了 `?imageView2/…` —— 那些站不认这个参数，
    #    实测淘宝那张直接返回 **1×1 的空图**（用户："很多图片都不对"）。
    #    ⇒ 只对认识的域名加，其余**原样返回**，让对方的 CDN 自己决定。
    if 'erp.qiniu' in u:
        return u + '!200x200'
    if 'yzcdn.cn' in u:                      # yzcdn（img01 / img 都算）
        return u + '?imageView2/1/w/200/h/200'
    return u


def load():
    combos = json.loads(io.open(os.path.join(D, 'combos.json'), encoding='utf-8').read())
    products = json.loads(io.open(os.path.join(D, 'products.json'), encoding='utf-8').read())
    pm = {str(p.get('id')): p for p in products}

    rows = []
    for c in combos:
        if c.get('deleted') or c.get('stopped'):
            continue
        det = []
        cover = []
        for d in (c.get('comboDetails') or []):
            p = pm.get(str(d.get('ptypeId')))
            nm = (p.get('fullName') if p else '') or d.get('ptypeName') or '(缺商品)'
            if is_stopped(nm):
                continue                # ⚠️ 成分里带"（停用）"的不显示（实测 8 个套餐用到停用花瓶）
            img = norm_img((p.get('picUrl') if p else '') or '')
            det.append([nm, num(d.get('qty')), num(d.get('price')), img])
            if img and len(cover) < 4:
                cover.append(img)
        if not det:
            continue
        # ⭐ 优先用**套餐自己的图**（用户 2026-10-16：「套装的图片要放套餐的」）——
        #    只有自己没图的才退回"成分图拼贴"。
        #    ⚠️ 单张 vs 拼贴是靠 `cv` 的**长度**区分的（模板里 .cv.n1 单张 / .n2~.n4 拼贴），
        #       所以这里返回 [own] 就会自动走单张布局，不用额外加标记。
        own = norm_img(c.get('picUrl') or '')
        # ⚠️⚠️ 2026-10-16 实测：**外站图不可靠** ——
        #    `img.alicdn.com`（淘宝）那张**真的 404**（线上实测 404 O1CN018ypunc1XKXNQ…），
        #    用户原话就是"很多图片都不对"。这些是运营从淘宝/小红书扒下来贴进商品档案的图，
        #    会**过期、被防盗链、或直接删**，而我们**没办法知道哪一张明天会失效**。
        #    ⇒ 只信**自家图床**（`erp.qiniu.wsgjp.com`）；外站的一律退回成分拼贴
        #      （成分图也是自家图床的，稳）。
        SAFE = ('erp.qiniu.wsgjp.com',)
        if own and any(d in own for d in SAFE):
            cv = [own]
        else:
            cv = cover[:4]
        rows.append({
            'n': c.get('fullName') or '',
            'c': c.get('userCode') or '',
            'g': c.get('parFullname') or '未分类',
            'p': num((c.get('ptypeCombo') or {}).get('total')),
            'd': det,
            'cv': cv,             # 套餐自己的图（1 张）；没有才用成分拼贴（2~4 张）
        })
    # 有封面的排前面（同分类内）
    # ⭐ 真实使用（orders 聚合，recipes-snap）：详情里对照"标准 vs 实际"
    try:
        recs = json.loads(io.open(os.path.join(HERE, '_shop-data', 'recipes-snap.json'), encoding='utf-8').read())
        rmap = {x['c']: x for x in (recs.get('styles') or [])}
        for r in rows:
            rl = rmap.get(r.get('c') or '')
            if rl:
                r['real'] = rl
    except Exception:
        pass
    rows.sort(key=lambda r: (r['g'], 0 if r['cv'] else 1, r['n']))
    return rows


def build(rows):
    withcover = sum(1 for r in rows if r['cv'])
    items = sum(len(r['d']) for r in rows)
    cats = sorted(set(r['g'] for r in rows))
    stat = {
        'total': len(rows), 'cover': withcover, 'items': items, 'cats': cats,
        'built': time.strftime('%Y-%m-%d %H:%M'),
    }
    # ⭐ **URL 字典化**（2026-10-16）：实测封面 URL 只出现在 2706 处、却只有 132 个不同的
    #    ⇒ **重复率 95%**，光这一项占整页 217 KB。
    #    收进 `u` 数组、行里只留索引 ⇒ **省 207 KB（整页的 45%）**。
    #    ⚠️ 改这里必须同步改模板的 `coverHtml`（它现在要拿索引去 PIC 里取）。
    urls, ix, seen = [], {}, 0
    for r in rows:
        cv = r.get('cv') or []
        out = []
        for u in cv:
            if u not in ix:
                ix[u] = len(urls)
                urls.append(u)
            out.append(ix[u])
        r['cv'] = out
        if out: seen += 1
    stat['cover'] = seen
    # ⭐ 成分明细字典化：4750 条明细里花名只有 480 种、图片 URL 重复更多。
    #   名字 + 图片各收一张表，明细只留索引 ⇒ 实测 345 → 180 KB。
    #   ⚠️ 图片 URL 可能是空串 ⇒ 空串用 -1 表示，别和"字典第 0 项"混掉。
    # 先留一份原样，编码完再解码回来比 —— 这是唯一靠得住的判据
    orig = [[list(x) for x in (r.get('d') or [])] for r in rows]
    names, nix = [], {}
    dimgs, dix = [], {}
    for r in rows:
        out = []
        for it in (r.get('d') or []):
            n = it[0]
            if n not in nix:
                nix[n] = len(names); names.append(n)
            img = it[3] if len(it) > 3 else ''
            if img:
                if img not in dix:
                    dix[img] = len(dimgs); dimgs.append(img)
                iimg = dix[img]
            else:
                iimg = -1
            out.append([nix[n], it[1], it[2], iimg])
        r['d'] = out

    payload = json.dumps({'u': urls, 'nm': names, 'di': dimgs, 'rows': rows, 'meta': stat},
                         ensure_ascii=False, separators=(',', ':'))
    # 往返自检：解码后必须和原来的明细一字不差
    def dec(rs):
        return [[[names[x[0]], x[1], x[2], ('' if x[3] < 0 else dimgs[x[3]])] for x in r['d']] for r in rs]
    rt = dec(rows)
    if rt != orig:
        raise SystemExit('❌ 成分明细往返不一致（编码后再解码 != 原始），拒绝生成')
    print('  往返自检：OK（%d 条明细逐条相同）' % sum(len(x) for x in orig))
    stat['urls'] = len(urls)
    print('  成分字典：名字 %d 种 / 图片 %d 个' % (len(names), len(dimgs)))
    tpl = io.open(os.path.join(HERE, '_shop-tpl-combo.html'), encoding='utf-8').read()
    io.open(OUT, 'wb').write(tpl.replace('/*__DATA__*/null', payload).encode('utf-8'))
    return stat


if __name__ == '__main__':
    rows = load()
    st = build(rows)
    print('套餐 %d 个 / 有封面 %d（%.1f%%）/ 成分明细 %d 条 / 分类 %d 个'
          % (st['total'], st['cover'], 100.0 * st['cover'] / max(1, st['total']),
             st['items'], len(st['cats'])))
    print('分类：', ' / '.join(st['cats']))
    print('产物：%s  (%.1f KB)' % (OUT, os.path.getsize(OUT) / 1024.0))
