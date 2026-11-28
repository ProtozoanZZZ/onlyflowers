# -*- coding: utf-8 -*-
"""生成大厅「本周店里最常卖」：真实订单按花束聚合（近 7 天 Top 20）。

数据源：桌面包 onlyflowers_api.py（photos-api，只读 GET orders）。
⚠️ 只落**聚合结果**（花束名 + 单数）—— 顾客姓名/电话/地址一个字段都不进快照。
桌面包不在/拉取失败 ⇒ 保留旧快照（大厅显示上一次的，卡上带 built 日期说真话）。
"""
import io, json, os, re, sys, collections, datetime, importlib.util

HERE = os.path.dirname(os.path.abspath(__file__))
API = r'C:/Users/WY/Desktop/只和花-接口复用包/onlyflowers_api.py'
CSV = os.path.join(HERE, 'tmp', '_orders_snap.csv')
OUTD = os.path.join(HERE, '_shop-data')
OUTP = os.path.join(HERE, '_pub', 'orders-snap.json')

# 花材词表（材料级）：从真实 bouquet_summary 里数"本周上桌最多的花材"
MATS = ['玫瑰','洋桔梗','百合','绣球','向日葵','康乃馨','非洲菊','郁金香','满天星','菊花',
        '芍药','紫罗兰','马蹄莲','大飞燕','洋牡丹','尤加利','银莲花','风铃','翠珠','唐菖蒲',
        '情人草','红掌','鹤望兰','蝴蝶兰','虞美人']
NOT_CUT = ('山地', '多肉', '盆栽')   # ⚠️ 切花口径：山地玫瑰是多肉，别算进玫瑰

def main():
    if not os.path.exists(API):
        print('orders-snap：桌面包不在，保留旧快照')
        return
    # 全字段客户端（113 字段，含 bouquet_summary 花材清单；CSV 导出只有 15 列没有它）
    spec = importlib.util.spec_from_file_location('ofapi', API)
    ofmod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ofmod)
    of = ofmod.OnlyFlowers('张绍宗', '7972')
    rows = of.orders(limit=2000)
    rec = {}
    # ⭐ 点名组映射提前加载（真实配方的成分深链要用，花材榜也用）
    hb = importlib.util.spec_from_file_location('huabuild', os.path.join(HERE, '_hua-build.py'))
    hmod = importlib.util.module_from_spec(hb); hb.loader.exec_module(hmod)
    today = datetime.date.today()
    week = collections.Counter()
    mats = collections.Counter()
    for x in rows:
        d = (x.get('expected_delivery_date') or '')[:10]
        try:
            dd = datetime.date.fromisoformat(d)
        except Exception:
            continue
        if (today - dd).days <= 7 and (x.get('bouquet_name') or '').strip():
            week[(x.get('bouquet_code', '').strip(), x['bouquet_name'].strip())] += 1
        # 花材榜：bouquet_summary 里的材料词频（每单每种只记一次；切花口径排除）
        s = (x.get('bouquet_summary') or '')
        if not s or (today - dd).days > 7 or any(k in s for k in NOT_CUT):
            continue
        seen = set()
        for w in MATS:
            if w in s and w not in seen:
                seen.add(w); mats[w] += 1
        # ⭐ 真实配方（30 天窗口，按款聚合）：最近一单的实际成分清单 + 单数
        if (today - dd).days > 30:
            continue
        code = (x.get('bouquet_code') or '').strip()
        nm = (x.get('bouquet_name') or '').strip()
        if not code or not nm:
            continue
        rc = rec.setdefault(code, {'n30': 0, 'name': nm, 'last': '', 'ings': [], 'more': 0})
        rc['n30'] += 1
        if d >= rc['last']:
            rc['last'] = d
            # ⚠️ summary 分隔符两种都有（orders=逗号，orders-live=分号）+ 长清单被服务端
            #    截断成「…等 N 项」——截断标记要如实保留（宁可少读不能瞎补全）。
            segs = [t.strip() for t in re.split('[,;，；]', s) if t.strip()]
            ings, tail = [], ''
            for seg in segs[1:]:
                m2 = re.match(r'^等\s*(\d+)\s*项$', seg)
                if m2:
                    tail = '…等 ' + m2.group(1) + ' 项'
                    continue
                # ⚠️ 截断标记也可能粘在段尾：「多头玫瑰 果汁阳台 等 13 项」——剥离之
                m3 = re.search(r'等\s*\d+\s*项$', seg)
                if m3:
                    tail = '…' + m3.group(0)
                    seg = seg[:m3.start()].strip()
                if '×' in seg:
                    w, _, q = seg.rpartition('×')
                    w = w.strip()
                    try:
                        q = float(q)
                    except Exception:
                        w = seg.strip(); q = 1.0
                else:
                    w, q = seg.strip(), 1.0
                if w:
                    g2 = ''
                    for wmat in MATS:
                        if wmat in w:
                            g2 = hmod.group_of('', wmat)
                            break
                    ings.append({'w': w, 'q': int(q) if q == int(q) else q, 'g': g2})
            rc['ings'] = ings[:8]
            rc['more'] = tail or (str(max(0, len(ings) - 8)) + ' 项' if len(ings) > 8 else '')
    top = [{'code': c, 'name': n, 'n': k} for (c, n), k in week.most_common(20)]
    # 花材榜 → 点名组（g 用花材点名页的真实组名，前端深链 ?g=）
    mlist = [{'w': w, 'n': k, 'g': hmod.group_of('', w)} for w, k in mats.most_common(10)]
    # ⭐ 花材榜周环比：对比上一份快照的 mats（构建时读旧文件，写前读完 = 上期值）
    prev = {}
    try:
        po = json.loads(io.open(os.path.join(OUTD, 'orders-snap.json'), encoding='utf-8').read())
        prev = {m['w']: m['n'] for m in (po.get('mats') or [])}
    except Exception:
        prev = {}
    for m in mlist:
        if m['w'] in prev:
            m['pd'] = m['n'] - prev[m['w']]
        else:
            m['pd'] = None
    styles = sorted(rec.items(), key=lambda kv: -kv[1]['n30'])[:120]
    rlist = [{'c': k, 'name': v['name'], 'n30': v['n30'], 'last': v['last'][5:],
              'ings': v['ings'], 'more': v['more']} for k, v in styles]
    json.dump({'built': today.isoformat(), 'styles': rlist},
              io.open(os.path.join(OUTD, 'recipes-snap.json'), 'w', encoding='utf-8'), ensure_ascii=False)
    json.dump({'built': today.isoformat(), 'styles': rlist},
              io.open(os.path.join(HERE, '_pub', 'recipes-snap.json'), 'w', encoding='utf-8'), ensure_ascii=False)
    print('recipes-snap：%d 款带真实配方（30 天窗口）' % len(rlist))
    out = {'built': today.isoformat(), 'orders': len(rows), 'week': sum(week.values()),
           'top': top, 'mats': mlist}
    json.dump(out, io.open(os.path.join(OUTD, 'orders-snap.json'), 'w', encoding='utf-8'), ensure_ascii=False)
    # 同步进 _pub（_pub-sync 也会拷，这里直接写一份保证最新）
    json.dump(out, io.open(OUTP, 'w', encoding='utf-8'), ensure_ascii=False)
    print('orders-snap：近 7 天 %d 单 → Top %d' % (out['week'], min(len(top), 20)))

if __name__ == '__main__':
    main()
