# -*- coding: utf-8 -*-
"""题库收尾清理（必须跑在 `_game2-build.py` **之后**）

为什么单独一步：
  ① 占位价（¥0 / ¥1 的套餐）只有在**快照价格并进题库之后**才分辨得出来 ——
     在 `_game2-build.py` 里筛会误删 38 条"价格只来自快照"的正常款。
  ② 快照独有的款可能和管家婆里的是**同一款**（标题不同、没有款号可对），
     会造成"两个选项都对"。

用法：
  python _clean-items.py          # 只看，不写
  python _clean-items.py --apply  # 写回 game-items.json
"""
import io, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
PATH = os.path.join(HERE, '_shop-data', 'game-items.json')
MIN_COMBO_PRICE = 5.0          # 套餐低于 5 元基本是占位/预售，不是真在卖


def norm(name):
    """归一化：去款号、【系列】、竖线副标题、标点大小写 —— 只用来比"是不是同一款"。"""
    n = re.sub(r'^[A-Za-z]\d{3,4}(-\d+)?\s*', '', name or '')
    n = re.sub(r'[【\[].*?[】\]]', '', n)
    n = re.sub(r'[|｜].*$', '', n)
    n = re.sub(r'[^\u4e00-\u9fa5A-Za-z]', '', n).lower()
    return n


def _months(t):
    """上架时间距今几个月；解析不出来就当作"很老"（宁可少留，别滥竽充数）。"""
    import datetime as _dt
    try:
        d = _dt.datetime.strptime(str(t or '')[:10], '%Y-%m-%d')
    except Exception:
        return 999
    return (_dt.datetime.now() - d).days / 30.4


def main(apply):
    items = json.load(io.open(PATH, encoding='utf-8'))
    before = len(items)

    # ① 占位价套餐
    junk = [x for x in items if x.get('c') == '套餐' and (x.get('p') or 0) < MIN_COMBO_PRICE]
    keep = [x for x in items if not (x.get('c') == '套餐' and (x.get('p') or 0) < MIN_COMBO_PRICE)]

    # ② 套餐没有"自己的图"、也没有有赞图 ⇒ 会被迫拿成分图冒充成品图
    #    （B1076「温暖相伴」¥178 就显示成了一支玫瑰）
    #    ⚠️ 不拿成分图充数是底线：宁可不出现，也不能让人认错。
    #   ⚠️ 补录款（`yz`）的图**本身就是有赞的**，别当成"没有自图"给删了 ——
    #      第一版就删光了 59 条补录。
    def _no_selfpic(x):
        return x.get('c') == '套餐' and not x.get('selfpic') and not x.get('gi') and not x.get('yz')
    noimg = [x for x in keep if _no_selfpic(x)]
    keep = [x for x in keep if not _no_selfpic(x)]

    # ③ 老款：24 个月以前建的、**又没铺到有赞**（有赞 API 只返回在售款）⇒ 基本是下架/停售
    #   ⚠️ 补录款（`yz`）是**从有赞在售列表**里拿的，上架时间旧不代表停售 —— 同样豁免。
    def _is_old(x):
        return (not (x.get('url') or x.get('gi') or x.get('yz'))) and _months(x.get('t')) > 24
    olditems = [x for x in keep if _is_old(x)]
    keep = [x for x in keep if not _is_old(x)]

    # ④ 补录款和管家婆撞同一款（只删补录的那条，管家婆的带款号、更权威）
    by_norm = {}
    for x in keep:
        if not x.get('yz'):
            by_norm.setdefault(norm(x['n']), x)
    dup = []
    final = []
    for x in keep:
        if x.get('yz'):
            hit = by_norm.get(norm(x['n']))
            if hit:
                dup.append((x['n'], hit['n']))
                continue
        final.append(x)

    print('原始 %d 条' % before)
    if junk:
        print('\n① 占位价的套餐 %d 条（< ¥%g）：' % (len(junk), MIN_COMBO_PRICE))
        for x in junk:
            print('   %-30s ¥%g' % (x['n'][:28], x.get('p') or 0))
    else:
        print('\n① 占位价套餐：无 ✓')
    if noimg:
        print('\n② 套餐没有自己的图（只有成分图）%d 条：' % len(noimg))
        for x in noimg[:8]:
            print('   %-30s ¥%g' % (x['n'][:28], x.get('p') or 0))
    else:
        print('\n② 无自图的套餐：无 ✓')

    if olditems:
        print('\n③ 老款（24 个月以上且未上有赞）%d 条：' % len(olditems))
        for x in olditems[:8]:
            print('   %-28s 上架 %s' % (x['n'][:26], str(x.get('t'))[:10]))
    else:
        print('\n③ 老款：无 ✓')

    if dup:
        print('\n④ 补录撞管家婆 %d 条：' % len(dup))
        for a, b in dup:
            print('   删「%s」 — 已有「%s」' % (a[:26], b[:26]))
    else:
        print('\n② 跨来源重复：无 ✓')

    print('\n→ %d 条（少 %d）' % (len(final), before - len(final)))
    if apply:
        io.open(PATH, 'wb').write(json.dumps(final, ensure_ascii=False, separators=(',', ':')).encode('utf-8'))
        print('✓ 已写入 game-items.json')
    else:
        print('（只是预览，加 --apply 才写）')


if __name__ == '__main__':
    main('--apply' in sys.argv)
