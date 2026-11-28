# -*- coding: utf-8 -*-
"""生成首页「今日一题」的题库，并写回 index.html 里的 `var DAILY = [...]`。

为什么要有这个脚本：
  题库原来是 38 题、只有「配方 / 售价 / 温区」三类 —— 一天一题，一个月就开始重复。
  素材其实都在站里（养护速查 29 种花材 + 9 急救 + 14 误区、在售图鉴 627 款、套餐 379 个），
  白白没用上。

⭐ 硬规则（写进代码里，不靠人记）：
  1. 四个选项**必须互不相同**（踩过：同品类两件恰好同价 ⇒ 两个"正确答案"）；
  2. `a` 必须指向正确项，且 0..3；
  3. 题面全局唯一（同一天不会撞题）；
  4. 选项里**不能有 `**`** —— 选项是纯文本渲染的，`**` 会原样显示；
  5. 正确答案的位置要**打散**（有种子、可重现，但不是"永远第一个"）；
  6. 不写"停售商品专用"这种占位名（管家婆的占位项，27 个套餐用到）。
  任何一条不满足 ⇒ 直接退出，不写文件。

用法：
  python _daily-build.py           # 生成并写回 index.html + _daily.json
  python _daily-build.py --check   # 只体检现有题库
"""
import io, json, math, os, random, re, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
SEED = 20261018
TARGET = 130
PLACEHOLDER = ('停售商品专用', '不要盘点!', '不要盘点！')


def read_data(fn, marker='const DATA = '):
    s = io.open(os.path.join(HERE, fn), encoding='utf-8').read()
    i = s.index(marker) + len(marker)
    d, _ = json.JSONDecoder().raw_decode(s[i:])
    return d, s


def clean(t):
    """去掉 markdown 加粗与多余空白（选项是纯文本渲染）。"""
    return re.sub(r'\s+', ' ', str(t).replace('**', '')).strip()


def fmt_price(p):
    n = float(p)
    return ('¥%d' % n) if abs(n - round(n)) < 1e-9 else ('¥%s' % ('%.2f' % n).rstrip('0').rstrip('.'))


def is_placeholder(name):
    return any(x in str(name) for x in PLACEHOLDER)



def price_step(p):
    """步长跟量级走：便宜跳 10、几百跳 50、上千跳 100。
    贵的东西差价本来就大 —— 「299 / 399 / 499」这种才够迷惑。"""
    if p < 100:
        return 10
    if p < 300:
        return 20
    if p < 1000:
        return 50
    if p < 3000:
        return 100
    return 500


def decimals(p):
    s = ('%.2f' % p).rstrip('0').rstrip('.')
    return len(s.split('.')[1]) if '.' in s else 0


def is_shop_price(p):
    """店里的标价：整数以 9 结尾，或以 .9 结尾（实测库里 64% 的价如此）。"""
    s = ('%.2f' % p).rstrip('0').rstrip('.')
    return s.endswith('9')


def near_prices(p, rnd, k=3):
    """干扰价取在**店里真会出现的那条价格线**上。

    ⚠️ 上一版是"真价 ± 小步长"，于是 ¥99 会配出 ¥93 / ¥96 / ¥101 ——
       用户原话：「93、96、101 这些都不可能的」。那种价一看就不是标价，等于送答案。
    ⇒ 只在尾数 9 的格点上取：¥99 → 89 / 109 / 119 / 129；
       ¥499 → 449 / 549 / 399 / 599（步长 50，差价大才够迷惑）。
    """
    step = price_step(p)
    dec = decimals(p)
    out = []
    for o in (1, -1, 2, -2, 3, -3, 4, -4):
        v = round(p + o * step, dec)
        if v <= 0 or abs(v - p) < 1e-9:
            continue
        if v not in out:
            out.append(v)
        if len(out) >= k:
            break
    return out


# ⭐ 选项用**短名**：用户原话「黄玫瑰 康乃馨粉边白 这样可以看懂就行」
#   花材全名是"品类 品种 花商名"三段（黄玫瑰 月光漫步 金枝玉叶），四个选项放手机上一行放不下。
#   ⚠️ 但**绝不能撞名**：两个都叫「黄玫瑰」就成了两个正确答案 ⇒ 撞了就自动多带一段。
_CODE = re.compile(r'^([A-Za-z]{1,4}\d|\d)')


def _short(name, n):
    # ⚠️ 没有空格的名字（【万圣节限定】丑南瓜…）按"第一段"取等于没减：先去掉方括号里的系列名
    base = re.sub(r'【[^】]*】', ' ', name)
    base = re.sub(r'[|｜].*$', ' ', base).strip() or name
    parts = base.split()
    if not parts:
        return name
    # 款号开头的（B1458 蓝海之恋）保留 款号+名字，别只剩个款号
    # 款号 或 **纯英文前缀**（Warm/Amber）都不算名字，至少带两段
    if _CODE.match(parts[0]) or re.match(r"^[A-Za-z][A-Za-z.'\-]*$", parts[0]):
        return ' '.join(parts[:max(2, n)])
    return ' '.join(parts[:n])


def short_opts(opts):
    """取最短且互不相同的写法。返回 None 表示怎么取都会撞（那条题就别出）。"""
    take = [1] * len(opts)
    for _ in range(8):
        cur = [_short(o, take[i]) for i, o in enumerate(opts)]
        seen, dup = {}, []
        for i, c in enumerate(cur):
            if c in seen:
                dup.append(seen[c]); dup.append(i)
            else:
                seen[c] = i
        if not dup:
            return cur
        moved = False
        for i in set(dup):
            if take[i] < len(opts[i].split()):
                take[i] += 1; moved = True
        if not moved:
            return None
    return None


def mk(k, q, options, tip, rnd):
    """给定正确项 + [干扰项…]，洗牌并返回标准题。选项不足 4 个或重复返回 None。"""
    opts = [clean(o) for o in options]
    if len(opts) != 4 or len(set(opts)) != 4 or any(not o for o in opts):
        return None
    if any('**' in o for o in opts):
        return None
    # ⚠️ 缩短之后**不能再拿原名字去 index**（找不到 ⇒ 每题都被丢）
    #    ⇒ 用 (标签, 是不是对的) 成对洗牌，答案下标跟着走。
    short = short_opts(opts)
    if not short:
        return None
    pairs = [(short[i], i == 0) for i in range(4)]
    rnd.shuffle(pairs)
    return {'k': k, 'q': clean(q), 'o': [p[0] for p in pairs],
            'a': [p[1] for p in pairs].index(True), 'tip': tip}


def build():
    rnd = random.Random(SEED)          # 固定种子：同样的数据永远生成同样的题库，可重现

    care, _ = read_data('养护速查.html')
    # ⭐ ⑩ 规范验收题的数据源（店里审核过的制作规范；文件不在就跳过该题型）
    try:
        guides = (json.loads(io.open(os.path.join(HERE, '_shop-data', 'guides-snap.json'),
                                     encoding='utf-8').read()) or {}).get('guides') or {}
    except Exception:
        guides = {}
    combos = json.load(io.open(os.path.join(HERE, '_shop-data', 'game-combos.json'), encoding='utf-8'))
    # ⚠️ 售价/系列 要用 `game-items.json`（带**分类** `c` 和**系列** `grp`）。
    #    在售图鉴的行只有 名字/款号/价/系列，**没有品类** —— 拿 `c`（款号）当品类
    #    会让每件商品自成一类，干扰项永远凑不满 3 个（第一次就翻在这上面）。
    goods = json.load(io.open(os.path.join(HERE, '_shop-data', 'game-items.json'), encoding='utf-8'))
    # ⚠️ 售价题只出**标价**商品（以 9 结尾）：否则真价 ¥281、干扰 269/299/309 里
    #    那个"不像标价"的反而是答案，等于把答案标出来。
    goods = [g for g in goods if (g.get('p') or 0) > 1 and g.get('n')
             and not is_placeholder(g['n']) and is_shop_price(float(g['p']))]

    flowers = [f for f in care['flowers'] if f.get('n')]
    rows = goods
    # ⚠️ 售价题的价来自**冻结快照**（2026-11-24 起不再自动同步）⇒ 答案里必须带上
    #    快照日期，否则"顾客看到的就是这个价"会慢慢变成假话（教错比不教更糟）。
    try:
        SNAP_DAY = time.strftime('%Y-%m-%d', time.localtime(
            os.path.getmtime(os.path.join(HERE, '_shop-data', 'goods-snap.json'))))
    except Exception:
        SNAP_DAY = ''

    out = []

    # ① 售价：干扰项取**同品类**的不同价格（跨品类动不动差 10 倍，是送分）
    by_cat = {}
    for r in rows:
        by_cat.setdefault(r.get('c') or '其他', []).append(r)
    # ⭐ **最新上的先考**：新货是店员最认不出来的（用户原话："很多新上的款式都不清楚"）。
    #   原来整份题库随机抽，10-24 建的那版里 7 个最新款**一个都没考到**。
    #   规则：先取最新 8 款（占售价题的前 8 题），剩下的随机补。
    fresh = sorted(rows, key=lambda r: (r.get('t') or ''), reverse=True)[:8]
    rest = [r for r in rows if r not in fresh]
    rnd.shuffle(rest)
    picks = fresh + rest
    for r in picks:
        if len([x for x in out if x['k'] == '售价']) >= 30:
            break
        cat = r.get('c') or '其他'
        dis = near_prices(float(r['p']), rnd, 3)
        if len(dis) < 3:
            continue
        t = mk('售价', '「%s」卖多少钱？' % r['n'],
               [fmt_price(r['p'])] + [fmt_price(x) for x in dis],
               '%s（%s）%s —— 门店快照价%s，报价前核对小程序现价' % (
                   r['n'], cat, fmt_price(r['p']),
                   ('（' + SNAP_DAY + '）') if SNAP_DAY else ''), rnd)
        if t:
            out.append(t)

    # ② 温区 / ③ 水位 / ④ 乙烯 —— 都来自教材那张表
    # ⚠️⚠️ 干扰项不能和答案"是同一个值"：教材里 `0‒2°C` 和 `0‒2°C*`
    #   只差一个星号（* = 经验范围），但玩家看到的就是同一个温度 ——
    #   选哪条都算对，却只有一条判对。实测 7 道题踩了这个坑。
    def _v(x):
        x = str(x).replace('°C', '').replace('℃', '').replace('‒', '–').replace('~', '–')
        x = x.replace('*', '')
        return ''.join(x.split())

    def _lo(x):
        m = re.search(r'([\d.]+)\s*[‒\-–~]\s*([\d.]+)', str(x))
        return float(m.group(1)) if m else None

    def _contains(a, b):
        """两个温度区间是否互相包含"""
        ra, rb = _range(a), _range(b)
        if not ra or not rb:
            return False
        return (rb[0] <= ra[0] and ra[1] <= rb[1]) or (ra[0] <= rb[0] and rb[1] <= ra[1])

    def _range(x):
        m = re.search(r'([\d.]+)\s*[‒\-–~]\s*([\d.]+)', str(x))
        return (float(m.group(1)), float(m.group(2))) if m else None

    def _diff(pool, mine):
        seen = {_v(mine)}
        out2 = []
        for x in pool:
            if _v(x) in seen:
                continue
            seen.add(_v(x))
            out2.append(x)
        return out2
    temps = sorted({f['t'] for f in flowers if f.get('t') and f['t'] not in ('待验证', '不详', '按供应商')})
    waters = sorted({f['w'] for f in flowers if f.get('w') and f['w'] != '—'})
    eths = sorted({f['e'] for f in flowers if f.get('e') and f['e'] != '—'})
    for f in flowers:
        if f.get('t') in temps and len([x for x in out if x['k'] == '温区']) < 20:
            # ⚠️ 温区光"值不同"不够：`0.6‒1.7°C` 落在 `0‒2°C` 里面，
            #    选哪个都不算错。这里要求**下限差 ≥1.5°C 且互不包含**
            #    （花店漫游的冷柜题一直是这么做的，我这边漏了）。
            _alo = _lo(f['t'])
            dis = [x for x in _diff(temps, f['t'])
                   if (_alo is None or _lo(x) is None or abs(_lo(x) - _alo) >= 1.5)
                   # 也不能和**答案**互相包含：`2‒4°C` 落在 `0‒5°C` 里，
                   # 选它不算错 —— 只是出题人主观更爱 0‒5。
                   and not _contains(x, f['t'])]
            # ⚠️ 干扰项**彼此之间**也不能互相包含（`0‒2°C` ⊂ `0‒5°C`）：
            #    虽然不影响判对，但两个都能涵盖对方时，人会在它们之间犹豫 ——
            #    那不是"考知识"，是"猜出题人"。
            _picked, _clean = [], []
            for x in dis:
                if any(_contains(x, y) for y in _picked):
                    continue
                _picked.append(x); _clean.append(x)
            dis = _clean
            if len(dis) >= 3:
                t = mk('温区', '「%s」该放几度？' % f['n'], [f['t']] + rnd.sample(dis, 3),
                       '%s %s　水位 %s · 乙烯 %s' % (f['n'], f['t'], f.get('w', '—'), f.get('e', '—')), rnd)
                if t:
                    out.append(t)
        if f.get('w') in waters and len([x for x in out if x['k'] == '水位']) < 18:
            dis = _diff(waters, f['w'])
            if len(dis) >= 3:
                t = mk('水位', '「%s」水位该到什么程度？' % f['n'], [f['w']] + rnd.sample(dis, 3),
                       '%s 水位 %s　温区 %s · 乙烯 %s' % (f['n'], f['w'], f.get('t', '—'), f.get('e', '—')), rnd)
                if t:
                    out.append(t)
        if f.get('e') in eths and len([x for x in out if x['k'] == '乙烯']) < 18:
            # ⚠️ 乙烯数据里混着两套写法：`低/中/高/低‒中` 和 `1级/2级`。
            #    放同一张选项里，人就不知道该拿"1级"跟"低"比什么。
            #    ⇒ 干扰项必须和答案**同一种写法**。
            _lv = bool(re.search(r'级\s*$', str(f['e'])))
            dis = [x for x in _diff(eths, f['e']) if bool(re.search(r'级\s*$', str(x))) == _lv]
            if len(dis) >= 3:
                t = mk('乙烯', '「%s」对乙烯的敏感度是？' % f['n'], [f['e']] + rnd.sample(dis, 3),
                       '%s 乙烯 %s　温区 %s · 水位 %s' % (f['n'], f['e'], f.get('t', '—'), f.get('w', '—')), rnd)
                if t:
                    out.append(t)

    # ⑤ 系列：这件商品属于哪个系列
    # ⚠️ 「其他」是商品库的占位分组，不是系列 —— 当选项等于送分/送错
    NOISE = {'其他', '其它'}
    series = sorted({g for r in rows for g in (r.get('grp') or []) if g and g.strip() not in NOISE})
    sr_all = [r for r in rows if r.get('grp')]
    sr_fresh = sorted(sr_all, key=lambda r: (r.get('t') or ''), reverse=True)[:6]
    sr = sr_fresh + rnd.sample([r for r in sr_all if r not in sr_fresh],
                               min(len(sr_all) - len(sr_fresh), max(0, len(sr_all) - len(sr_fresh))))
    for r in sr:
        if len([x for x in out if x['k'] == '系列']) >= 16:
            break
        mine = [g for g in r['grp'] if g and g.strip() not in NOISE]
        if not mine:
            continue
        dis = [g for g in series if g not in r['grp'] and g.strip() not in NOISE]
        if len(dis) < 3:
            continue
        t = mk('系列', '「%s」属于哪个系列？' % r['n'], [mine[0]] + rnd.sample(dis, 3),
               '%s 属于「%s」系列%s' % (r['n'], mine[0], ('（也在 ' + '、'.join(mine[1:]) + '）') if len(mine) > 1 else ''), rnd)
        if t:
            out.append(t)

    # ⑥ 配方：这一味是不是这个套餐里的
    all_ing = sorted({n for c in combos for n in c[1] if not is_placeholder(n)})
    cb = [c for c in combos if len(c[1]) >= 2 and not is_placeholder(c[0])]
    rnd.shuffle(cb)
    for c in cb:
        if len([x for x in out if x['k'] == '配方']) >= 20:
            break
        ing = [n for n in c[1] if not is_placeholder(n)]
        if not ing:
            continue
        dis = [n for n in rnd.sample(all_ing, min(60, len(all_ing))) if n not in c[1]]
        if len(dis) < 3:
            continue
        t = mk('配方', '「%s」的成分里有哪一个？' % c[0], [ing[0]] + dis[:3],
               '配方：%s 等 %d 种' % ('、'.join(ing[:5]), len(ing)), rnd)
        if t:
            out.append(t)

    # ⑦ 急救：出现症状先做什么
    aids = [a for a in care['aid'] if len(a) >= 2]
    for a in aids:
        # ⚠️ 干扰项不能和答案**互相包含**：处置文字粗细不一，
        #    AID 里既有"重剪"，也有"重剪，深水或合适水位复水" ——
        #    两个放一起时，"重剪"看着也对（它就在长句子里）。
        #    另外句子太短的（≤3 字，如"重剪"）不单独做干扰项：没有信息量。
        # ⚠️⚠️ 关键：选项最终会被 `_short()` **按空格截断**
        #    （`重剪 + 深水醒花 2‒3 小时` → `重剪`），所以过滤必须对**截断后**的文字做，
        #    否则原文不包含、截断后却撞上（实测「通用脱水」那题就是这样：
        #    答案截成"重剪，深水或合适水位复水"，干扰项截成"重剪"）。
        def _head(x):
            parts = str(x).split()
            return parts[0] if parts else str(x)
        _ahead = _head(a[1])
        dis = [x[1] for x in aids
               if x[1] != a[1] and len(_head(x[1])) > 3
               and _head(x[1]) not in _ahead and _ahead not in _head(x[1])]
        if len(dis) >= 3:
            t = mk('急救', '「%s」的时候，第一步做什么？' % a[0], [a[1]] + rnd.sample(dis, 3),
                   '补充：%s' % (a[2] if len(a) > 2 else a[1]), rnd)
            if t:
                out.append(t)

    # ⑧ 误区：这句话错在哪
    myths = [m for m in care['myths'] if len(m) >= 2]
    for m in myths:
        dis = [x[1] for x in myths if x[1] != m[1]]
        if len(dis) >= 3:
            t = mk('误区', '「%s」—— 这个说法错在哪？' % m[0], [m[1]] + rnd.sample(dis, 3),
                   '正解：%s' % m[1], rnd)
            if t:
                out.append(t)

    # ⑩ 规范验收题（店里审核过的制作规范）：「这款的验收要求，哪条在列？」
    #    干扰项 = **其他款的真实验收条目**（看着都像真的，只有真做过才知道哪款是哪条）
    #    ⚠️ 条目必须 ≥3 条才能出题（凑不满 4 个选项直接跳过）
    gs3 = [(k, v) for k, v in (guides or {}).items()
           if isinstance(v, dict) and len(v.get('c') or []) >= 3]
    allitems = []
    for k, v in gs3:
        allitems.extend(v['c'])
    allitems = list(dict.fromkeys(allitems))   # 去重：同一句话可能多款通用
    if len(allitems) >= 8:
        for k, v in gs3:
            cs = [clean(x) for x in v['c']]
            cs = [x for x in cs if x in allitems]
            if len(cs) < 3:
                continue
            a2 = cs[0]
            dis2 = [x for x in allitems if x not in cs]
            if len(dis2) < 3:
                continue
            nm = (v.get('t') or k)
            t2 = mk('规范', '「%s」的验收要求，下面哪一条在列？' % nm,
                    [a2] + rnd.sample([x for x in dis2 if x != a2], 3),
                    '店里审核过的验收清单：' + '；'.join(cs[:2]) + '……', rnd)
            if t2:
                out.append(t2)

    # ⑨ 教材原理题（11-14 题源扩容）：《鲜切花养护科学》原话出题——
    #    保鲜剂三成分 / 诊断顺序 / 症状反推 / 光照 / 脉冲安全。只出教材写了的，不改事实。
    PRINCIPLES = [
        ('保鲜液里「抑菌」成分的作用是什么？',
         '降低细菌酵母和生物膜，避免堵塞导管', ['补充呼吸底物，帮助花蕾开放', '把溶液调偏酸，帮助吸水', '让花色更鲜艳']),
        ('保鲜液里「糖」的作用是什么？',
         '补充呼吸底物，帮助花蕾开放与花色表现', ['降低细菌避免堵导管', '把溶液调偏酸', '让茎秆更硬挺']),
        ('保鲜液里「酸化」的作用是什么？',
         '把溶液调偏酸，改善水分吸收并帮助抑菌', ['补充呼吸底物', '降低细菌酵母', '防止花瓣透明']),
        ('花出了问题，教材建议的诊断顺序，第一步先查什么？',
         '温度与风', ['先换保鲜剂', '先加糖', '先查虫害']),
        ('花「上午正常、下午蔫」，应该优先查什么？',
         '日晒、射灯、风口、水温与叶面积', ['先加糖', '先换保鲜剂', '先喷水保湿']),
        ('花从冷库拿出来之后花瓣出现褐斑，应该怎么判断？',
         '查花瓣结露、灰霉、冷害与机械伤', ['一定就是冻坏了', '先加糖补救', '马上整批丢弃']),
        ('切花「茎基黏滑」提示什么？',
         '微生物污染', ['失水', '能量不足', '正常现象不用管']),
        ('切花「花头软垂」提示什么？',
         '失水（吸水赶不上蒸腾）', ['能量不足', '微生物污染', '缺肥']),
        ('普通室内散射光下陈列切花，正确的做法是？',
         '风险较低，无需刻意黑暗陈列', ['必须放进黑屋子保存', '光照会让花立刻枯萎', '要完全避光处理']),
        ('「脉冲处理」（短时高浓度处理）的安全底线是什么？',
         '没有量具、标签和废液方案时，不执行', ['凭经验加浓即可', '浓度越高效果越好', '店里可以随时自配']),
    ]
    for q2, a2, dis2 in PRINCIPLES:
        t2 = mk('原理', q2, [a2] + dis2, '出处：《鲜切花养护科学》原话', rnd)
        if t2:
            out.append(t2)

    # 去重（题面唯一）+ 截断
    seen, uniq = set(), []
    for t in out:
        if t['q'] in seen:
            continue
        seen.add(t['q'])
        uniq.append(t)
    rnd.shuffle(uniq)
    return uniq[:TARGET]


def verify(pool):
    """硬规则自检。返回问题列表（空 = 通过）。"""
    errs = []
    qs = set()
    for i, t in enumerate(pool):
        tag = '第%d题（%s）' % (i + 1, t.get('q', '?')[:16])
        o = t.get('o') or []
        if len(o) != 4:
            errs.append(tag + ' 选项数不是 4')
        if len(set(o)) != 4:
            errs.append(tag + ' 选项有重复：' + str(o))
        if not (0 <= t.get('a', -1) < 4):
            errs.append(tag + ' 答案下标越界')
        if any('**' in str(x) for x in o):
            errs.append(tag + ' 选项里有 ** （纯文本渲染会原样显示）')
        if t.get('q') in qs:
            errs.append(tag + ' 题面重复')
        qs.add(t.get('q'))
        if not str(t.get('tip', '')).strip():
            errs.append(tag + ' 没有解释')
    from collections import Counter
    c = Counter(t['a'] for t in pool)
    n = len(pool)
    if n >= 20 and max(c.values()) > n * 0.45:
        errs.append('正确答案过于集中：%s' % dict(c))
    return errs, c


def main():
    if '--check' in sys.argv:
        pool = json.load(io.open(os.path.join(HERE, '_daily.json'), encoding='utf-8'))
        errs, c = verify(pool)
        print('现有题库 %d 题 ｜ 类型 %s ｜ 答案位置 %s'
              % (len(pool), dict(__import__('collections').Counter(t['k'] for t in pool)), dict(sorted(c.items()))))
        print('问题：' + ('无 ✓' if not errs else '\n  ' + '\n  '.join(errs)))
        return

    pool = build()
    errs, c = verify(pool)
    print('生成 %d 题' % len(pool))
    print('类型：', dict(__import__('collections').Counter(t['k'] for t in pool)))
    print('答案位置：', dict(sorted(c.items())))
    if errs:
        print('❌ 自检不过，不写文件：')
        for e in errs[:10]:
            print('   -', e)
        raise SystemExit(1)
    if len(pool) < 80:
        raise SystemExit('❌ 只生成出 %d 题（<80），素材不够，先别覆盖' % len(pool))

    payload = json.dumps(pool, ensure_ascii=False, separators=(',', ':'))
    io.open(os.path.join(HERE, '_daily.json'), 'w', encoding='utf-8').write(payload)

    idx = os.path.join(HERE, 'index.html')
    s = io.open(idx, encoding='utf-8').read()
    m = re.search(r'var DAILY = \[.*?\];', s, re.S)
    if not m:
        raise SystemExit('❌ index.html 里找不到 `var DAILY = [...];`')
    s2 = s[:m.start()] + 'var DAILY = ' + payload + ';' + s[m.end():]
    io.open(idx, 'wb').write(s2.encode('utf-8'))
    print('→ _daily.json 与 index.html 已更新（%.0f KB）' % (len(payload.encode()) / 1024))


if __name__ == '__main__':
    main()
