# -*- coding: utf-8 -*-
"""把「到货登记」变成大厅能读的轻量清单 `_pub/fresh-index.json`。

职责只有匹配和汇总，不做判断：
  · 登记条目能对上题库（有图）→ `learnable`，大厅说「能直接认」；
  · 对不上题库 → `pending`（多半是管家婆还没录/没有图），大厅如实说「还没进题库」。
⚠️ 没登记条目时不产出文件 —— 大厅那边读不到就整块不显示（"空"和"没有"分开）。
"""
import io, json, os

HERE = os.path.dirname(os.path.abspath(__file__))
D = os.path.join(HERE, '_shop-data')
OUT = os.path.join(HERE, '_pub', 'fresh-index.json')


def main():
    try:
        fresh = json.loads(io.open(os.path.join(D, 'fresh.json'), encoding='utf-8').read())
    except Exception:
        # ⚠️ fresh.json 不存在（从没登记过到货）也要写出 total:0 ——
        #    大厅会 fetch 这个文件，缺了就是 404（空 ≠ 文件不存在）
        fresh = []
    empty = not (isinstance(fresh, list) and fresh)
    items = json.loads(io.open(os.path.join(D, 'game-items.json'), encoding='utf-8').read())
    by = {}
    for x in items:
        if x.get('i'):
            by[x['n']] = x
    learn, pend = [], []
    seen = set()
    for f in fresh:
        code = (f.get('code') or '').strip()
        n = (f.get('n') or '').strip()
        hit = None
        for x in items:
            uc = (x.get('uc') or '')
            if (code and code == uc) or (n and n == x['n']):
                hit = x
                break
        key = code or n
        if key in seen:
            continue
        seen.add(key)
        if hit and hit.get('i'):
            learn.append({'n': hit['n'], 'img': hit['i'], 'at': f.get('at', '')})
        else:
            pend.append({'n': n or code, 'at': f.get('at', '')})
    if empty:
        # ⚠️ 空的时候也要落一个 total:0 —— 否则大厅的 fetch 每次都 404（看着像坏了）
        io.open(OUT, 'wb').write(b'{"total":0,"learnable":0,"pending":0}')
        print('fresh-index：空（未登记到货）')
        return
    out = {
        'at': max([x.get('at', '') for x in fresh] or ['']),
        'total': len(learn) + len(pend),
        'learnable': len(learn),
        'pending': len(pend),
        'items': learn[:6],
        'pendingNames': [x['n'] for x in pend][:6],
    }
    io.open(OUT, 'wb').write(
        json.dumps(out, ensure_ascii=False, separators=(',', ':')).encode('utf-8'))
    print('fresh-index：共 %d（能认 %d / 待进题库 %d）' % (out['total'], out['learnable'], out['pending']))


if __name__ == '__main__':
    main()
