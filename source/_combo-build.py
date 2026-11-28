#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
「套餐配花」—— 学每个套餐**由什么组成、各用几枝**。
------------------------------------------------------------
用户原话：「可以做一个套餐的游戏，让用户学到每个套餐的**数量**，是什么」

数据来源：`_shop-data/combos.json` 的 `comboDetails[]`
  ⭐ 成分行自带：`qty`（字符串，**每套用几枝，可为小数**）+ `ptypeId` + 明细里的名字/规格
  ⇒ 不用回查商品目录就能出题（skill 实测：「单位 unitName='枝'、unitRate=1」）

⚠️⚠️ **2026-10-16 更正**：这里原本写"套餐没有自己的商品图"——**那是错的**，
   错在**我拉数据时漏了 `picUrl` 字段**（不是数据里没有）。
   用户指路（"参考只和花助手怎么调套餐图"）后重拉：**564/639 有图**。
   ⇒ **套餐优先用【自己的图】**；只有自家图床没有的，才退回成分图拼。

⚠️⚠️ **图只用自家图床**（`erp.qiniu.wsgjp.com`）：
   档案里混着**淘宝 / 小红书 / 美团 / 抖音**的外链图（运营扒下来贴的），
   它们会**过期、被防盗链、被删** —— 线上实测就抓到过一张淘宝图 **404**。
   外站图一律**不用**（退回成分拼贴，成分图也是自家图床的）。

⭐⭐ **排序：新上的款式排前面**（用户 2026-10-16："**优先推新上的款式**"）

**怎么判"新"**（实测过三种，只有一种靠得住）：
  · `createTime` / `updateTime` —— **套餐数据里根本没有这个字段**（0/639）✗
  · `id`（雪花）—— 看着能还原时间，但**和款号的顺序只有 61% 一致** ✗
    （B1374 的 id 换算出来是 2013 年，明显不对 —— 老数据被重新导入过）
  · ⭐ **`userCode` 里自带款号** —— **B1460 → B1459 → B1458** 一路递减，
    而实测 **B1460 = 2025-11-18**、B1455 = 2025-11-11 ⇒ **款号大 = 新** ✓
⇒ **按款号排**。两种形态分开处理：
  · `B\d+`（自有款号，379 个）⇒ **按数字倒序**，**排在前面**
  · `BM…`（另一套编号，260 个）⇒ 取里面的**日期段**倒序，排在后面
  ⚠️ 两套编号**不能混着比数字**（BM250109 的 250109 和 B1460 的 1460 不是一个量纲）。
"""
import json, io, os, re, time
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
D = os.path.join(HERE, '_shop-data')
OUT = os.path.join(HERE, '套餐配花.html')

STOP_WORDS = ('停用', '已停用', '下架', '作废', '废弃', '不卖了')


def short_name(n):
    """削短花材名，**只用于显示**（最长 30 字的名字在手机上会把一行撑爆）。
    ⚠️ 原名 `d[0]` 不动 —— 题目比对（"哪个是它用的"）用的还是原名，
       削短后可能出现两个不同的花撞成同一个短名 ⇒ 判对判错就乱了。
    ⇒ 数据里多存一个 `d[3]` 专门给显示用。"""
    s = (n or '').strip()
    s = re.sub(r'[|｜].*$', '', s)
    s = re.sub(r'[（(][^）)]*[）)]', '', s)
    s = re.sub(r"\s+[A-Za-z][A-Za-z\s\.'\-]*$", '', s)
    s = re.sub(r'\s*\d+\s*(cm|CM|厘米|CM高).*$', '', s)
    s = re.sub(r'\s*(盆栽|桌面盆栽|多头|单头|进口|染色)\s*$', '', s)
    s = re.sub(r'\s+', ' ', s).strip(' -·|/｜')
    return (s or (n or '')[:12])[:13]


def is_stopped(name):
    n = name or ''
    return any(w in n for w in STOP_WORDS)


def norm_img(u):
    """⚠️ **只对认识的两个 CDN 加参数**（2026-10-16 修，和 `_shop-build*.py` 同源）：
    原来写的是"不是七牛就一律当有赞"，结果给淘宝/美团/小红书的图也加了
    `?imageView2/…` —— 它们不认 ⇒ 实测淘宝那张返回 **1×1 空图**。"""
    if not u:
        return ''
    if u.startswith('http://'):
        u = 'https://' + u[7:]
    if '!' in u or '?' in u:
        return u
    if 'erp.qiniu' in u:
        return u + '!200x200'
    if 'yzcdn.cn' in u:
        return u + '?imageView2/1/w/200/h/200'
    return u


def safe_pic(u):
    """**只用自家图床**：外站图（淘宝/小红书/美团/抖音）一概不要 —— 它们会 404。"""
    n = norm_img(u)
    return n if ('erp.qiniu.wsgjp.com' in n or 'yzcdn.cn' in n) else ''


def load():
    cb = json.loads(io.open(os.path.join(D, 'combos.json'), encoding='utf-8').read())
    prods = json.loads(io.open(os.path.join(D, 'products.json'), encoding='utf-8').read())
    pm = {str(x.get('id')): x for x in prods}

    rows = []
    for c in cb:
        if c.get('deleted') or c.get('stopped'):
            continue
        name = (c.get('fullName') or '').strip()
        if not name or is_stopped(name):
            continue
        # ⭐ 成分：名字 + 几枝 + 图
        items = []
        for d in (c.get('comboDetails') or []):
            nm = (d.get('pFullName') or '').strip()
            pic = ''
            x = pm.get(str(d.get('ptypeId')))
            if not nm and x:
                nm = (x.get('fullName') or '').strip()
            if not nm or is_stopped(nm):
                continue
            if x:
                pic = safe_pic(x.get('picUrl') or '')
            try:
                qty = float(d.get('qty') or 0)
            except Exception:
                qty = 0
            if qty <= 0:
                continue
            items.append({'n': nm, 'q': round(qty, 1), 'i': pic})
        # 去重（同名合并数量）
        merged = {}
        for it in items:
            k = it['n']
            if k in merged:
                merged[k]['q'] = round(merged[k]['q'] + it['q'], 1)
            else:
                merged[k] = dict(it)
        items = list(merged.values())
        # ⚠️ 至少 3 种成分、且**至少一种用了 ≥2 枝**才有得考"数量"
        if len(items) < 3 or not any(i['q'] >= 2 for i in items):
            continue
        # ⭐ 套餐自己的图优先（单张）；没有才退回成分图拼贴
        own = safe_pic(c.get('picUrl') or '')
        cover = [own] if own else [i['i'] for i in items if i['i']][:4]
        series = (c.get('parFullname') or '').strip() or ''
        if not series or '未分类' in series:
            series = '其他'
        rows.append({
            'n': name, 'c': c.get('userCode') or '', 'sc': series,
            # d = [原名, 数量, 图, 短名] —— 短名只给显示用（原名要留着比对）
            'd': [[i['n'], i['q'], i['i'], short_name(i['n'])] for i in items],
            'cv': cover,
        })
    # ⭐ 真实使用（orders-snap 聚合的最近一单实际成分，30 天窗口）：按款号挂
    #    （标准配方管"应该怎么配"，真实使用管"实际用了什么"——两个都对学习有用）
    try:
        recs = json.loads(io.open(os.path.join(D, 'recipes-snap.json'), encoding='utf-8').read())
        rmap = {x['c']: x for x in (recs.get('styles') or [])}
        for r in rows:
            if r.get('c') in rmap:
                r['real'] = rmap[r['c']]
    except Exception:
        pass
    # ⭐ 新上的排前面：自有款按款号倒序在前，BM 那套按日期倒序在后
    rows.sort(key=newkey, reverse=True)
    return rows


def newkey(r):
    """排序键：**款号大的算新**（见文件头那段实测）。
    ⚠️ 返回元组 `(是不是自有款, 数字)` ——
       第一维让**自有款(B\d+)整体排在 BM 之前**，
       第二维才是各自体系内的"新"（倒序 ⇒ 数字大的在前）。
       两套编号**不能直接比数字**（量纲不同）。"""
    import re as _re
    c = r.get('c') or ''
    m = _re.fullmatch(r'B(\d+)', c)
    if m:
        return (1, int(m.group(1)))
    m2 = _re.match(r'BM(\d{6})', c)
    if m2:
        return (0, int(m2.group(1)))          # BM250109 → 250109（日期段）
    m3 = _re.search(r'(\d+)', c)
    return (-1, int(m3.group(1)) if m3 else 0)


def build(rows):
    stat = {
        'total': len(rows),
        'items': sum(len(r['d']) for r in rows),
        'series': len(Counter(r['sc'] for r in rows)),
        'built': time.strftime('%Y-%m-%d %H:%M'),
    }
    # ⭐ 字典化（同上）：花名 / 显示名 / 图片 URL 各收一张表，明细只留索引。
    # ⚠️ 样本要在**编码前**取：编码后明细里存的是索引，再按 `d[0][:12]` 切片会抛
    #    `'int' object is not subscriptable`（第一次就翻在这上面，页面还因此没写成）。
    if rows and rows[0].get('d'):
        stat['sample'] = '、'.join('%s ×%g' % (d[0][:12], d[1]) for d in rows[0]['d'][:4])
    orig = [[list(x) for x in (r.get('d') or [])] for r in rows]
    orig_cv = [[u for u in (r.get('cv') or [])] for r in rows]
    names, nix, imgs, iix = [], {}, [], {}
    def ni(n):
        if n not in nix:
            nix[n] = len(names); names.append(n)
        return nix[n]
    def ii(u):
        if u not in iix:
            iix[u] = len(imgs); imgs.append(u)
        return iix[u]

    for r in rows:
        out = []
        for it in (r.get('d') or []):
            n = it[0]
            url = it[2] if len(it) > 2 else ''
            lab = it[3] if len(it) > 3 else n
            out.append([ni(n), it[1], (ii(url) if url else -1), (-1 if lab == n else ni(lab))])
        r['d'] = out
        r['cv'] = [ii(u) for u in (r.get('cv') or [])]

    payload = json.dumps({'nm': names, 'di': imgs, 'rows': rows, 'meta': stat},
                         ensure_ascii=False, separators=(',', ':'))

    # 往返自检：解码后必须与原始逐条相同（改结构时唯一靠得住的判据）
    for idx, r in enumerate(rows):
        back = [[names[x[0]], x[1], ('' if x[2] < 0 else imgs[x[2]]), (names[x[0]] if x[3] < 0 else names[x[3]])]
                for x in r['d']]
        if back != orig[idx]:
            raise SystemExit('❌ 第 %d 个套餐的明细往返不一致，拒绝生成' % idx)
        if [imgs[u] for u in r['cv']] != orig_cv[idx]:
            raise SystemExit('❌ 第 %d 个套餐的封面往返不一致，拒绝生成' % idx)
    print('  往返自检：OK（%d 条明细 + 封面逐条相同）｜ 花名 %d 种 / 图片 %d 个'
          % (sum(len(x) for x in orig), len(names), len(imgs)))
    tpl = io.open(os.path.join(HERE, '_combo-tpl.html'), encoding='utf-8').read()
    io.open(OUT, 'wb').write(tpl.replace('/*__DATA__*/null', payload).encode('utf-8'))
    return stat


if __name__ == '__main__':
    rows = load()
    st = build(rows)
    print('可出题套餐 %d 个（≥3 种成分、且至少一种 ≥2 枝）' % st['total'])
    print('  成分明细共 %d 行 · 系列 %d 个' % (st['items'], st['series']))
    print('  系列分布：', ' / '.join('%s %d' % (k, v) for k, v in Counter(r['sc'] for r in rows).most_common(6)))
    if rows:
        r0 = rows[0]
        print('  举例「%s」：%s' % (r0['n'], st.get('sample', '')))
    print('产物：%s  (%.1f KB)' % (OUT, os.path.getsize(OUT) / 1024.0))
