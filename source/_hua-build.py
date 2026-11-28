# -*- coding: utf-8 -*-
"""生成「花材点名」—— 所有花材的全录 + 回忆式记忆。

用户口径（2026-11-04 原话）：
  「有很多花艺师不清楚花材是不行的，需要设计所有花材有哪些，让花艺师记住。」
  「不要那种先看，然后就选的」
⇒ 这页没有四选一：**点名**（只给名字想图 / 只给图想名）→ 翻面 → 自己判"记住了没"。
  认出≠记住，写不出/想不起都算没过 —— 这是回忆（recall），不是再认（recognition）。
"""
import io, json, os, re

HERE = os.path.dirname(os.path.abspath(__file__))
D = os.path.join(HERE, '_shop-data')
OUT = os.path.join(HERE, '花材点名.html')

# 花材种类词表：从商品名里认出"这是什么花材"。
# ⚠️ 顺序就是优先级（先长的、先具体的）：「尤加利叶」先于「叶」，「洋桔梗」先于「桔梗」。
GROUPS = [
    ('玫瑰', '玫瑰'), ('进口玫瑰', '进口'), ('洋桔梗', '洋桔梗|桔梗'),
    ('百合', '百合'), ('绣球', '绣球'), ('向日葵', '向日葵|太阳花'),
    ('康乃馨', '康乃馨|香石竹'), ('非洲菊', '非洲菊|扶郎'), ('郁金香', '郁金香'),
    ('满天星', '满天星|丝石竹'), ('菊花', '菊|小雏|乒乓|纽扣'), ('芍药', '芍药'),
    ('紫罗兰', '紫罗兰'), ('马蹄莲', '马蹄莲|海芋'), ('大飞燕', '飞燕'),
    ('洋牡丹', '洋牡丹|花毛茛'), ('虞美人', '虞美人'), ('银莲花', '银莲花'),
    ('风铃草', '风铃'), ('翠珠', '翠珠|蕾丝花'), ('桔叶', '叶|桉|尤加利|尤佳利|银叶菊|龟背|春羽|散尾|天门|山苏|苏铁'),
    ('果子', '果|火龙珠|千日红|黄金球|风车果|蔷薇果|南天竹|红豆'),
    ('配草', '配草|水仙百合|六出|石斛|水竹|龙柳|银芽|柳|冬青|木兰|胡椒|木贼|猫眼|新娘花|蜡花'),
]


def group_of(s, n):
    if s and s != '鲜花' and s != '其他鲜花':
        return s
    n = n or ''
    for g, pat in GROUPS:
        if re.search(pat, n):
            return g
    return '其他鲜花'


def main():
    items = json.loads(io.open(os.path.join(D, 'game-items.json'), encoding='utf-8').read())
    # ⭐ 养护信息（温区）：认识一种花材，顺手要知道它放几度 —— 数据同源养护速查
    try:
        temp = {x['n']: x['t'] for x in json.loads(
            io.open(os.path.join(D, 'flower-temp.json'), encoding='utf-8').read())}
    except Exception:
        temp = {}
    rows, seen = [], set()
    for x in items:
        # ⭐ 花材点名收两类：鲜花（271）+ 绿植（62）—— 花艺师两样都得认识
        if x.get('c') not in ('鲜花', '绿植') or not x.get('i'):
            continue
        if x['n'] in seen:
            continue
        seen.add(x['n'])
        g = '绿植' if x.get('c') == '绿植' else group_of(x.get('s', ''), x['n'])
        r = {'n': x['n'], 'i': x['i'], 'g': g}
        for tn, tv in temp.items():
            # ⚠️ 只带**已验证**的温区（含 °C 的才算数）：表里还有「待验证 / —」，
            #    拿它们当知识展示就是教错（教材那页的老规矩：拆不出来不猜）
            if tn in x['n'] and '°C' in (tv or ''):
                r['care'] = '养护 ' + tv   # 例：养护 0‒2°C
                r['cq'] = tn               # 匹配到的花材名：深链养护速查用
                break
        rows.append(r)
    rows.sort(key=lambda r: (r['g'], r['n']))
    # ⭐ 本周高频组（orders-snap 花材榜 → 组名聚合）：给组 chips/标题打 🔥 徽章
    hotw = {}
    try:
        om = json.loads(io.open(os.path.join(D, 'orders-snap.json'), encoding='utf-8').read()).get('mats') or []
        for m in om:
            g2 = group_of('', m['w'])
            if g2:
                hotw[g2] = hotw.get(g2, 0) + m['n']
    except Exception:
        hotw = {}
    data = json.dumps(rows, ensure_ascii=False, separators=(',', ':'))
    hot = json.dumps(hotw, ensure_ascii=False, separators=(',', ':'))
    tpl = io.open(os.path.join(HERE, '_hua-tpl.html'), encoding='utf-8').read()
    assert '/*__HUA__*/null' in tpl, '模板里找不到数据占位'
    html = tpl.replace('/*__HUA__*/null', data).replace('/*__HOT__*/null', hot)
    io.open(OUT, 'w', encoding='utf-8').write(html)
    from collections import Counter
    print('花材点名：%d 种（%s）' % (len(rows), Counter(r['g'] for r in rows).most_common(8)))


if __name__ == '__main__':
    main()
