# -*- coding: utf-8 -*-
"""生成「今天要做的」实时快照：photos-api 待认领队列（orders-live）聚合。

⚠️ 隐私：只落 款名 × 数量 + 总单数 + 仓数 —— 顾客/地址/电话/留言一个字段不进快照。
桌面包不在/拉取失败 ⇒ 保留旧快照（大厅卡上带生成时间说真话）。
"""
import io, json, os, sys, importlib.util, collections, datetime

HERE = os.path.dirname(os.path.abspath(__file__))
API = r'C:/Users/WY/Desktop/只和花-接口复用包/onlyflowers_api.py'
OUTD = os.path.join(HERE, '_shop-data')
OUTP = os.path.join(HERE, '_pub', 'live-snap.json')

def main():
    if not os.path.exists(API):
        print('live-snap：桌面包不在，保留旧快照')
        return
    spec = importlib.util.spec_from_file_location('ofapi', API)
    ofmod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ofmod)
    of = ofmod.OnlyFlowers('张绍宗', '7972')
    ps = (of._get('/api/orders-live?queueMode=store_dispatch') or {}).get('orders', [])
    st = collections.Counter()
    for o in ps:
        b = (o.get('bouquet_summary') or '').strip()
        if not b:
            continue
        seg = b.split(';')[0].strip()
        parts = seg.split('×')
        cn = parts[0].strip()
        try:
            q = int(parts[1]) if len(parts) > 1 else 1
        except Exception:
            q = 1
        if cn:
            st[cn] += q
    guides = {}
    try:
        guides = (json.loads(io.open(os.path.join(OUTD, 'guides-snap.json'), encoding='utf-8').read()) or {}).get('guides') or {}
    except Exception:
        pass
    styles = [{'n': k, 'c': (k.split(' ')[0] if ' ' in k else k), 'q': v,
               'g': 1 if k in guides or (k.split(' ')[0] if ' ' in k else '') in guides else 0}
              for k, v in st.most_common(12)]
    wh = set(o.get('warehouse_names') for o in ps)
    out = {'built': datetime.datetime.now().strftime('%Y-%m-%d %H:%M'),
           'total': sum(st.values()), 'orders': len(ps), 'wh': len(wh),
           'styles': styles}
    io.open(os.path.join(OUTD, 'live-snap.json'), 'w', encoding='utf-8').write(
        json.dumps(out, ensure_ascii=False))
    io.open(OUTP, 'w', encoding='utf-8').write(json.dumps(out, ensure_ascii=False))
    print('live-snap：%d 单 / %d 款 / %d 仓' % (out['orders'], len(styles), out['wh']))

if __name__ == '__main__':
    main()
