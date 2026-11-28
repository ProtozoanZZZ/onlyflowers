#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
「养护速查」页 —— 29 种花材 / 急救 / 误区，全从教材抽
=======================================================
用户 2026-10-18：「给学习知识的添加一些**背景故事或者说法**」

⚠️ **我把"背景故事"理解成"为什么"**：
   教材里没有故事，但有**原理**（为什么软茎要浅水、为什么热带花不能进冷库）。
   硬编故事 = 编造，不可取。⇒ 这一页给的是**"为什么这么做"**，而且**全部出自教材原句**。

⚠️ 抽样方式（29 种花材那张表）：
   PDF 把表格压成了一行，格式是
     `玫瑰 | 重剪、酸化水合、防灰霉 | 中深 | 0‒2°C | 中`
   ⇒ 用 `温度°C` 做锚点切：**前面那截 = 水位**，**后面那截 = 乙烯敏感度**。
   ⚠️ 拆不出来就**跳过这条**，不猜（宁可少一条，不能张冠李戴）。
"""
import io, json, os, re, unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, '_教材-全文.txt')
OUT = os.path.join(HERE, '养护速查.html')

# 29 种花材（教材附录 A 的名单，按出现顺序）
FLOWERS = ['玫瑰','康乃馨','百合','郁金香','满天星','菊花','唐菖蒲','红掌','鹤望兰','情人草',
           '尤加利','洋牡丹','银莲花','风信子','芍药','非洲菊','向日葵','绣球','马蹄莲','大丽花',
           '荷花','洋桔梗','茉莉','蝴蝶兰','睡莲','商陆','瓶子草','水仙','小苍兰']

# ⭐ 店里在卖、但教材附录没收录的花材
#   用途：店员搜"牡丹"搜不到，会以为页坏了 —— 得给个说法和出路。
#   ⚠️ 只列名字和"出现在几款商品里"，**不编水位/温区**（教材没有就是没有）。
#   ⚠️ 只收**真在卖**的。踩过两次：
#     · "牡丹" 命中的是 牡丹菊 / 荷包牡丹 / 洋牡丹 —— 全都不是牡丹
#     · "樱花""薰衣草" 是玫瑰品种名里的颜色词（"樱花粉""蓝薰衣草"）
#     ⇒ 这些不算"店里在卖牡丹"，写进清单就是骗人。
CAND_MISSING = ['雪柳','木绣球','帝王花','针垫','冬青','鸢尾',
                '洋甘菊','雏菊','飞燕草','风铃草','勿忘我','紫罗兰','金鱼草','六出花',
                '腊梅','玉兰','丁香','结香','连翘','山茶','茶花','铃兰','朱顶红','石竹']

# 「搜 A 出来的是 B，但不是同一种」——最容易被误认的几种
#   ⚠️ 只写**确定**的：洋牡丹 = 花毛茛（教材把它单列一条，说明不是牡丹）
CONFUSE = {'牡丹': '洋牡丹'}

# 急救速查（教材第六篇，原句照抄）
FIRST_AID = [
    ('通用脱水', '重剪，深水或合适水位复水 15‒20 分钟，降温', '查导管、叶面积、风口。'),
    ('绣球脱水', '深水重剪，湿纸巾包花头', '整朵泡水约 2 小时**有争议**，须甩干。'),
    ('非洲菊弯头', '剪除软段、浅水、窄口瓶支撑', '养水管；热水烫根**小试**。'),
    ('大丽花垂头', '低温复水、洁净液', '24 号铁丝固定；烫根**经验法**。'),
    ('马蹄莲弯头', '浅水、洁净、窄口瓶', '穿铁丝至花头下，或半内半外。'),
    ('荷花脱水', '茎内注水 + 高身瓶深水', '缩短离水时间。'),
    ('向日葵垂头', '重剪 + 深水醒花 2‒3 小时', '沸水烫根**仅作经验小试**。'),
    ('玫瑰折颈', '低温、重剪、酸化水合', '**严重折颈多不可逆**。'),
    ('水仙混插', '水仙单独水养 12‒24 小时排黏液', '之后**不再重剪**水仙再混插。'),
]

# 误区（教材第六篇，原句照抄）
MYTHS = [
    ('斜剪角度越大越好', '45° 主要防切口贴底；关键是**锋利、平整**与剪后立即入液。'),
    ('砸碎木本茎更吸水', '**会压碎导管**。用斜剪 + 浅十字或纵剖。'),
    ('热水烫对所有花都好', '只对**少数花材**有经验用法；多数先用合适温度水合液。'),
    ('花瓶水越深越好', '非洲菊、马蹄莲、洋牡丹等**软茎宜浅**；玫瑰、荷花等按需深。'),
    ('所有花都喜欢冰水', '球根花偏冷凉；**热带花忌低温**。'),
    ('铜钱能杀菌', '现代硬币难释放有效铜离子，**无可靠效果**。'),
    ('阿司匹林万能', '证据不足、剂量不可控，**不推荐**。'),
    ('汽水直接倒瓶就行', '糖过高会促菌；兑水也不能替代抑菌与卫生。'),
    ('鲜花放家用冰箱即可', '蔬果乙烯、温度波动、低湿与混放污染都有风险；**热带花会冷害**。'),
    ('水仙能直接和玫瑰混插', '先单独排黏液 12‒24 小时；混插后**不再重剪水仙**。'),
    ('花泥可反复使用', '孔壁破坏、接触不良且细菌污染，**不重复用**。'),
    ('换水不用洗瓶', '**瓶壁生物膜是细菌库**，必须刷洗。'),
    ('去刺去叶越多越好', '去水线下叶和必要刺即可；**额外伤口增加感染**。'),
    ('保鲜剂配一次用一周', '按标签与水质更换；浑浊、异味、黏液**立即处理**。'),
]


def clean(t):
    t = unicodedata.normalize('NFKC', t)
    for a, b in {'⺠':'民','⻅':'见','⻥':'鱼','⻋':'车','⻬':'齐','⻦':'鸟','⻝':'食','⻧':'卤',
                 '⻆':'角','⺟':'母','⻔':'门','⻓':'长','⻛':'风','⻢':'马','⻩':'黄','⻄':'西',
                 '⻘':'青','⻮':'齿','⻁':'虎','⻉':'贝','⻒':'镸','⻖':'阜'}.items():
        t = t.replace(a, b)
    t = re.sub(r'鲜切花养护科学教材\s*\d*', '', t)
    t = re.sub(r'=====\s*第\s*\d+\s*页\s*=====', ' ', t)
    t = re.sub(r'(?<=[\u4e00-\u9fa5])\s+(?=[\u4e00-\u9fa5])', '', t)
    t = re.sub(r'[ \t\n]+', '', t)
    return t


def parse_table(s):
    """从"花材关键手法水位温区乙烯"那一大段里拆出 29 条。
    锚点：`温度°C`（含 `0‒2°C` / `12.5‒18°C` / `待验证` 这类）。"""
    got = {}
    # 每条以花材名开头
    for i, name in enumerate(FLOWERS):
        p = s.find(name)
        if p < 0:
            continue
        # 到下一种花材（或 800 字）为止
        nxt = len(s)
        for other in FLOWERS:
            q = s.find(other, p + len(name))
            if q > 0:
                nxt = min(nxt, q)
        chunk = s[p + len(name): min(nxt, p + 120)]
        if len(chunk) < 6:
            continue
        # 找温度锚点
        m = re.search(r'(\d+(?:\.\d+)?(?:\s*[‒\-~]\s*\d+(?:\.\d+)?)?\s*°C\*?|按供应商|待验证|不详)', chunk)
        if not m:
            continue
        before = chunk[:m.start()]
        after = chunk[m.end():]
        temp = m.group(1).replace(' ', '')
        # 水位：before 的最后一段（中深 / 深 / 中 / 浅‒中 / 低 / 常规 / 1/4瓶 / 5‒7cm …）
        wm = re.findall(r'(中深|浅‒中|低‒中|中|深|浅|常规|低|\d+/\d+瓶|\d+\s*[‒\-]\d+\s*cm)', before)
        water = wm[-1] if wm else ''
        method = before[:before.rfind(water)] if water and before.rfind(water) > 0 else before
        # 乙烯：after 的前几个字
        em = re.match(r'\s*(高\*?|低‒中\*?|低\*?|中\*?|1级|2级|可能敏感\*?|不详|待验证)', after)
        eth = em.group(1).replace('*','') if em else ''
        got[name] = {
            'n': name,
            'm': method.strip('、,，。 ') or '—',
            'w': water or '—',
            't': temp,
            'e': eth or '—',
        }
    return [got[n] for n in FLOWERS if n in got]


def main():
    raw = io.open(SRC, encoding='utf-8').read()
    s = clean(raw)
    i = s.find('花材养护总速查')
    blk = s[i:i+3000] if i > 0 else s
    rows = parse_table(blk)
    print('花材解析：%d / %d' % (len(rows), len(FLOWERS)))
    for r in rows:
        print('   %-5s 手法 %-18s 水位 %-5s 温区 %-10s 乙烯 %s' % (r['n'], r['m'][:16], r['w'], r['t'], r['e']))
    if len(rows) < 20:
        raise SystemExit('❌ 解析出的太少（%d），先别生成，检查锚点' % len(rows))

    # 店里在用、教材没写到的（按出现次数排，≥2 才列）
    items = json.loads(io.open(os.path.join(HERE, '_shop-data', 'game-items.json'), encoding='utf-8').read())
    names = [x['n'] for x in items]
    ALLNM = FLOWERS + CAND_MISSING
    def count_of(nm):
        # ⚠️ 名字里"含"不算：洋牡丹 里含 牡丹、木绣球 里含 绣球 —— 那是另一种花
        longer = [o for o in ALLNM if o != nm and nm in o]
        return sum(1 for n in names if nm in n and not any(o in n for o in longer))
    missing = []
    for nm in CAND_MISSING:
        if nm in FLOWERS:
            continue
        c = count_of(nm)
        if c >= 1:
            missing.append({'n': nm, 'c': c})
    missing.sort(key=lambda x: -x['c'])
    print('教材没收录、店里在用的：%d 种 → %s' % (len(missing), '、'.join(m['n'] for m in missing[:8])))

    payload = json.dumps({
        'flowers': rows, 'aid': FIRST_AID, 'myths': MYTHS, 'missing': missing, 'confuse': CONFUSE,
    }, ensure_ascii=False, separators=(',', ':'))

    tpl = io.open(os.path.join(HERE, '_quick-tpl.html'), encoding='utf-8').read()
    if '/*__DATA__*/null' not in tpl:
        raise SystemExit('❌ 模板缺占位')
    io.open(OUT, 'wb').write(tpl.replace('/*__DATA__*/null', payload).encode('utf-8'))

    # ⭐ 顺手给小游戏「温区速判」导一份：花名 + 教材原文温区（只有真解析出来的那种）
    #   ⚠️ 不换算、不合并区间 —— 教材写 0–2℃ 就是 0–2℃，别替它归档。
    temps = [{'n': r['n'], 't': r['t']} for r in rows if r.get('t') and r['t'] != '—']
    io.open(os.path.join(HERE, '_shop-data', 'flower-temp.json'), 'wb').write(
        json.dumps(temps, ensure_ascii=False, separators=(',', ':')).encode('utf-8'))
    print('温区数据：%d 种 → _shop-data/flower-temp.json' % len(temps))

    # ⭐ 首页「今日一花」用：一条完整的花材资料（名字/手法/温区/水位/乙烯）
    #   ⚠️ 单独一个 ~2KB 的文件，别让首页为了这张卡去拉 29KB 的养护速查。
    #   ⚠️ 和养护速查**同一次生成**（同一个 rows），不会两边不一致。
    day = [{'n': r['n'], 'm': r.get('m', ''), 't': r.get('t', '—'),
            'w': r.get('w', '—'), 'e': r.get('e', '—')} for r in rows]
    dp = os.path.join(HERE, 'care-flowers.json')
    io.open(dp, 'wb').write(json.dumps(day, ensure_ascii=False, separators=(',', ':')).encode('utf-8'))
    print('今日一花数据：%d 种 → care-flowers.json  %.1f KB' % (len(day), os.path.getsize(dp)/1024))
    print('\n✓ 养护速查.html  %.0f KB' % (os.path.getsize(OUT) / 1024))


if __name__ == '__main__':
    main()
