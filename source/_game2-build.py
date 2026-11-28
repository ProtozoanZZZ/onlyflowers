#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
益智小游戏的数据准备 —— 从真实商品里抽出「图 + 短名 + 分类」。

用户原话：「参考各个程序，总结生成一些**有趣的简单益智类游戏**，
用于学习套餐的花材等，或认识**鲜花、绿植、器材**等」

三个游戏共用这一份数据：
  ① 翻牌配对：图 ↔ 名字
  ② 分类归位：把商品丢进对的筐（鲜花 / 绿植 / 资材 / 套餐）
  ③ 拼图：把图切块拼回

⚠️ **名字必须变短**：真实商品名中位数 17 字（「进口玫瑰 蓝色沙子 Sweet Sand Blue」），
   牌面根本放不下。⇒ 这里做一套"短名"规则，**但只去装饰性的部分**
   （英文、规格、括号），**保留能区分品种的关键词** —— 削太狠两张牌就一样了。
"""
import json, io, os, re
from datetime import date, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
D = os.path.join(HERE, '_shop-data')

STOP = ('停用', '已停用', '下架', '作废', '废弃', '不卖了')


def is_stopped(n):
    return any(w in (n or '') for w in STOP)


def infer_main(type_id, name=''):
    """主分类 —— 跟 _shop-build.py 里那份保持同源（真源是 gjpTransform.ts）"""
    t = type_id or ''
    if t.startswith('0116'):
        return '鲜花'
    if t.startswith('013180'):
        return '绿植'
    if t.startswith('013190'):
        return '资材'
    n = name or ''
    if re.search('盆栽|多肉|绿植|植物|树', n):
        return '绿植'
    if re.search('花泥|剪刀|包装|丝带|胶带|花瓶|花器|贺卡|喷漆|纸|盒|袋|桶|绳|罐|瓶|胶', n):
        return '资材'
    if re.search('玫瑰|百合|绣球|康乃馨|洋桔梗|向日葵|菊花|芍药|满天星|蕾丝|牡丹|郁金香|花|叶|枝|束|扎', n):
        return '鲜花'
    return '其他'


# 鲜花的子品类桶（跟 _shop-build.py 同源）—— 认名字游戏的干扰项要从**同一个桶**里挑
SUB_FLOWER = [
    ('果子', '果子|玫瑰果|蔷薇果|火龙珠|千日红|黄金球|风车果|桔叶|松果'),
    ('进口玫瑰', '^进口玫瑰|^进口'),
    ('非洲菊', '非洲菊|扶郎'),
    ('康乃馨', '康乃馨'),
    ('玫瑰', '玫瑰'),
    ('洋桔梗', '洋桔梗'),
    ('向日葵', '向日葵'),
    ('绣球', '绣球'),
    ('百合', '百合'),
    ('芍药', '芍药|牡丹'),
    ('满天星', '满天星|蕾丝'),
    ('郁金香', '郁金香'),
    ('菊花', '菊花|菊$|小雏菊|玛格丽特'),
    ('叶材', '尤加利|叶|草|蕨|竹|枝$'),
]


def sub_cat(name):
    n = name or ''
    for nm, pat in SUB_FLOWER:
        import re as _re
        if _re.search(pat, n):
            return nm
    return '其他鲜花'


def short_name(n):
    """长名 → 短名。只削装饰，不削品种。

    ⚠️ 两道容易漏的：
      ① 竖线**有全角「｜」也有半角「|」** —— 只写半角会留下「…多肉｜约」这种半截尾巴；
      ② 削完还是可能超长（实测最长 41 字）⇒ **最后必须硬截**，
         否则牌面直接溢出。截断可能撞车，但下面的 `seen` 去重会兜住。
    """
    s = (n or '').strip()
    s = re.sub(r'[|｜].*$', '', s)                         # 竖线后面是规格
    s = re.sub(r'[（(][^）)]*[）)]', '', s)                 # 括号里的补充说明
    s = re.sub(r'\s+[A-Za-z][A-Za-z\s\.\'\-]*$', '', s)    # 尾部英文
    s = re.sub(r'\s*\d+\s*(cm|CM|厘米).*$', '', s)         # 尺寸
    s = re.sub(r'\s*(盆栽|桌面盆栽|多头|单头|进口|染色)\s*$', '', s)
    s = re.sub(r'\s+', ' ', s).strip(' -·|/｜')
    if not s:
        s = (n or '')[:12]
    return s[:13]                                          # ⚠️ 硬上限，牌面放得下


def norm_img(u, size='200x200'):
    if not u:
        return ''
    if u.startswith('http://'):
        u = 'https://' + u[7:]
    if '!' in u or '?' in u:
        return u
    return u + ('!' + size if 'qiniu' in u else '?imageView2/1/w/%s/h/%s' % (size.split('x')[0], size.split('x')[1]))


def guess_cat_from_title(t):
    """快照独有款（管家婆里没有）按标题判类。
    ⚠️ 顺序不能乱：先判"成品花礼"（花束/花桶…），再绿植、再资材，最后才当鲜花。
       「瓶插花礼」是套餐而「花瓶」是资材，靠顺序和词表区分。"""
    t = t or ''
    if any(k in t for k in ('花束', '花桶', '抱抱桶', '花礼', '桌花', '花盒', '花篮', '瓶插', '花艺装置')):
        return '套餐'
    if any(k in t for k in ('盆栽', '多肉', '绿植', '植物', '发财树', '龟背竹', '竹子', '蕨', '苔')):
        return '绿植'
    if any(k in t for k in ('花泥', '剪刀', '包装', '丝带', '胶带', '花瓶', '花器', '贺卡', '纸',
                            '盒', '袋', '桶', '绳', '罐', '瓶', '胶')):
        return '资材'
    return '鲜花'


IMG_HOSTS = ('img.yzcdn.cn', 'img01.yzcdn.cn', 'erp.qiniu.wsgjp.com')


def img_ok(u):
    return bool(u) and any(h in u for h in IMG_HOSTS)


def load():
    pr = json.loads(io.open(os.path.join(D, 'products.json'), encoding='utf-8').read())
    cb = json.loads(io.open(os.path.join(D, 'combos.json'), encoding='utf-8').read())
    pm = {str(x.get('id')): x for x in pr}

    # ⭐⭐ 2026-10-16（用户："停用了不要出现，**库存为0的不参与游戏**"）
    #    ⚠️ 关键事实：管家婆**商品的 `stopped` 字段全是 False**（实测 1082 条里 0 条标了），
    #       名字里也只有 5 条带停用词 ⇒ **光靠这两个字段判不出"停用"**。
    #       ⇒ 游戏的素材用**有库存**来兜底：没货的商品不进游戏
    #         （这也正好是用户那句"库存为0的不参与"）。
    #    ⚠️ 库存表是**分仓**的（一个商品多行），只要**任一仓 > 0**就算有货。
    #       数据来自 `snap.json` 的 `stock`（只和花助手每 5 分钟采一次）。
    instock = set()
    try:
        _sn = json.loads(io.open(os.path.join(D, 'snap.json'), encoding='utf-8').read())
        for r in (_sn.get('stock') or []):
            try:
                if float(r.get('qty') or 0) > 0:
                    instock.add(str(r.get('ptypeId')))
            except Exception:
                pass
    except Exception:
        print('  ⚠️ 没读到 snap.json —— 这次不过滤库存（把 _shop-data/snap.json 放好）')
    print('  有库存的商品：%d 个' % len(instock))

    # ⭐ 到货登记（_fresh-add.py 写的 / 以后由麦芽田采集回填）：
    #    里面登记的款**视为有货**——管家婆快照两周才更新一次，
    #    "今天刚到的货"在快照里还是 0，按老逻辑会被整个刷掉。
    #    ⚠️ 只认 款号 或 完整名；没图的款照旧不进题库（用户 2026-10-31 口径）。
    fresh = {}
    try:
        for f in json.loads(io.open(os.path.join(D, 'fresh.json'), encoding='utf-8').read()):
            if f.get('code'): fresh[str(f['code']).strip()] = f
            if f.get('n'):    fresh[str(f['n']).strip()] = f
        if fresh:
            print('  到货登记：%d 条' % len(set(str(f.get('code') or f.get('n')) for f in fresh.values())))
    except Exception:
        pass

    items, seen, name_taken = [], set(), set()
    combos_out = []          # ⭐ 套餐成分（找卧底 + 备货计算）

    # ⚠️⚠️ 2026-11-24：这条数据源**已经冻结**。用户要求停掉一切与有赞云对接的服务，
    #   拉取脚本 / 凭据 / 浏览器登录态全部移出（归档在 `_retired/`，不再有任何联网路径）。
    #   `goods-snap.json` 是 2026-10-24 抓的**最后一份**门店商品库快照，只读不再更新。
    #   它仍然是真货真价（照片/售价/上架时间都是店里的），所以继续用它当素材覆盖；
    #   但"最近上新""本周"这类跟时间有关的说法会慢慢失真 —— 页面必须自己说清日期。
    #
    # ⭐⭐⭐ 2026-10-18：把门店商品库的数据并进来（用户："图片/售价/上架等等能用上的都更新"）。
    #   它的素材比管家婆丰富得多：
    #     · `title`      —— 完整好读的名字（"温润如兰 Gentle 铜橙大花蕙兰艺术花束"）
    #     · `sub_title`  —— **文案**（"以兰为礼，敬你温雅有度。"）540 条
    #     · `group_names`—— **系列**（"秋季精选 / 美拉德风 孟冬"）628 条
    #     · `item_imgs`  —— **每个 6 张图**（主图之外还有细节图）
    #     · `price`      —— **真实售价（分）**，页面实测与之一致
    #     · `created_time` —— **真实上架时间**
    #   ⚠️ 匹配键用 **款号**（有赞 `item_no` == 管家婆 `userCode`，逐字一致），
    #      名字两边差太远没法用（"B1460温润如兰" vs "温润如兰 Gentle 铜橙大花蕙兰艺术花束"）。
    yz = {}
    try:
        for y in json.loads(io.open(os.path.join(D, 'goods-snap.json'), encoding='utf-8').read()):
            code = str(y.get('item_no') or '').strip()
            if not code:
                continue
            imgs = []
            for im in (y.get('item_imgs') or []):
                u = im.get('thumbnail') or im.get('image') or ''
                if u:
                    imgs.append(u.replace('/w/290/h/290', '/w/400/h/400'))
            # ⚠️ 变量名别用 pr —— 那是上面的"商品列表"，覆盖了会让 for p in pr 直接崩
            try:
                _yp = round(float(y.get('price') or 0) / 100.0, 2)
            except Exception:
                _yp = 0
            yz[code] = {
                'title': (y.get('title') or '').strip(),
                'sub':   (y.get('sub_title') or '').strip(),
                'grp':   [g for g in (y.get('group_names') or []) if g][:3],
                'imgs':  imgs[:6],
                'price': _yp if _yp >= 1 else 0,
                't':     (y.get('created_time') or '')[:10],
                'url':   (y.get('detail_url') or ''),
            }
        print('  门店商品库素材：%d 个（款号索引）' % len(yz))
    except Exception as e:
        print('  ⚠️ 没读到 goods-snap.json（%s）—— 这轮用管家婆的数据' % str(e)[:50])
    # ⭐⭐⭐ 2026-10-31（用户："不要以管家婆中的内容为主，而要以门店在售的内容为主"）
    #   管家婆 1082 条里有大量**已经不在卖**的绿植/旧款（快照两周才更新一次），
    #   而快照里的 633 条商品才是"现在店里的货"，且**每条都有图**。
    #   ⇒ 遍历对象换成快照：两边都有的，用管家婆那条（分类/进价/库存齐全）；
    #     快照独有的（实测 389 条），造一条最小记录，分类从标题判断。
    #   ⚠️ 2026-11-24 后这份名单**不再增长**（快照冻结）—— 新上的款只能靠到货登记补。
    if yz:
        _g = {str(x.get('userCode') or '').strip(): x for x in pr}
        _synth = []
        for _code, _y in yz.items():
            if _y['price'] <= 0:            # ¥0.01 的赠品、¥0 的占位不进题库
                continue
            _y['imgs'] = [u for u in _y['imgs'] if img_ok(u)]
            if not _y['imgs']:              # 没（可用的）图就不进题库（用户："没有图就不要作为出题内容"）
                continue
            _m = _g.get(_code)
            if _m:
                _synth.append(_m)
            else:
                _synth.append({
                    'id': 'yz:' + _code, 'userCode': _code,
                    'fullName': _y['title'] or _code, 'picUrl': _y['imgs'][0],
                    'parTypeId': '', 'typeId': '',
                    'prices': [{'retailPrice': _y['price']}],
                    'createTime': _y['t'], '_yzonly': True,
                })
        pr = _synth
        print('  在售快照 %d 款（管家婆同款 %d / 只在上架的 %d）'
              % (len(pr), len(pr) - sum(1 for x in pr if x.get('_yzonly')),
                 sum(1 for x in pr if x.get('_yzonly'))))

    _FB = {'code': 0, 'name': 0}
    # 名字兜底要跟 633 条标题逐个比 ⇒ 归一化只做一次（否则每次调用重算 633 次 re.sub）
    _YNT = [(v, re.sub(r'[\s\-_·・,，。/、|｜]+', '', v['title'].lower())) for v in yz.values()]

    def snap_same(uc, name, allow_name=False):
        """在快照里找"同一款"：精确款号 → 全名开头的款号 → 名字（仅套餐）。

        ⚠️ 为什么必须有两级兜底（2026-11-24 实测）：
           快照款号是**主款**（B1314 / B1057 / 20260521），而管家婆那边常是**变体**
           （B1314-XL / B1057-19pink / 20260521B）⇒ 精确匹配挂掉，价格就掉回管家婆的
           套餐合计价（B1314XL ¥344、20260521B ¥12 —— 都不是售价）。
        ⚠️ 按名字兜底只给**套餐**开：鲜花「甜蜜欧若拉」是单枝（¥39.9），按名字会抓到
           「…甜蜜欧若拉…花束」（¥299）⇒ 价格翻 7 倍，教错。
        ⚠️ 返回的 `how` 决定要不要用它的图：变体颜色/规格不同（19粉 vs 19红），
           拿主款图会把颜色教错 ⇒ **只有精确款号才换图**。
        """
        y = yz.get(str(uc or '').strip())
        if y:
            return y, '款号'
        m = re.match(r'^\s*([A-Za-z]{0,3}\d{2,})', str(name or ''))
        if m:
            y = yz.get(m.group(1))
            if y:
                _FB['code'] += 1
                return y, '款号前缀'
        if allow_name:
            nk = re.sub(r'[（(][^）)]*[）)]', '', str(name or '')).lower()
            nk = re.sub(r'[\s\-_·・,，。/、|｜]+', '', nk)
            if len(nk) >= 3:
                for v, t2 in _YNT:
                    if len(t2) >= 4 and (t2 in nk or nk in t2):
                        _FB['name'] += 1
                        return v, '名字'
        return None, ''

    for p in pr:
        nm = (p.get('fullName') or '').strip()
        pic = (p.get('picUrl') or '').strip()
        if not nm or not pic or is_stopped(nm) or p.get('stopped'):
            continue
        # ⭐ 没库存的不进游戏（instock 为空时跳过这条，避免数据没备好就全被过滤掉）
        _f = fresh.get(str(p.get('userCode') or '').strip()) or fresh.get(nm)
        # ⚠️ 快照独有的款没有管家婆 id，用库存表过滤会把它们全刷掉 —— 它们"还在上架"本身就是有货
        # ⚠️ 到货登记里的款同样放行（快照还没跟上，但货真的到了）
        if instock and not p.get('_yzonly') and not _f and str(p.get('id')) not in instock:
            continue
        cat = guess_cat_from_title(nm) if p.get('_yzonly') \
              else infer_main(p.get('parTypeId') or p.get('typeId') or '', nm)
        if cat == '其他':
            continue
        # 零售价（猜售价游戏要用）—— 没定价的直接跳过，不然会出"¥0"这种怪题
        ps = p.get('prices') or []
        try:
            rp = float((ps[0] if ps else {}).get('retailPrice') or 0)
        except Exception:
            rp = 0
        if rp <= 0:
            continue
        sn = short_name(nm)
        key = sn + '|' + cat
        if key in seen:
            continue                      # ⚠️ 短名撞车就丢后一个（两张一样的牌没法玩）
        seen.add(key)
        # ⭐ `t` = 上架时间，给"优先学新的"用（1082 条全都有 createTime）
        # ⭐ `b` = 进价（毛利计算用）。实测 488/1082 条"进价>0 且 售价>进价"能出题。
        try:
            _pr = (p.get('prices') or [{}])[0]
            _buy = float(_pr.get('lastBuyDpPrice') or _pr.get('lastBuyPrice') or 0)
        except Exception:
            _buy = 0
        it = {'n': sn, 'i': norm_img(pic), 'c': cat, 'p': round(rp, 1),
              'b': round(_buy, 2), 't': (p.get('createTime') or ''),
              'uc': str(p.get('userCode') or '')}   # 款号：麦芽田/到货登记按它对上
        # ⭐ 快照素材覆盖（图更好、名更全、价更真、时间更准）
        _zc = str(p.get('userCode') or '').strip()
        _y = yz.get(_zc)
        _how = '款号' if _y else ''
        # ⚠️⚠️ 2026-11-24：快照款号是**主款**、管家婆这边常是**变体** —— 精确匹配对不上
        #   ⇒ 交给 `snap_same()` 做两级兜底（细节见函数上方注释）。
        #   ⚠️ 兜底**不覆盖图**：变体颜色不同（19粉 vs 19红），拿主款图会教错颜色。
        _y, _how = snap_same(_zc, nm, allow_name=False)
        if _y:
            if _how == '款号' and _y['imgs']:
                it['i'] = _y['imgs'][0]          # 主图用快照的（更清晰）
                it['gi'] = _y['imgs']            # 全部图（细节题用）
            if _y['price'] > 0:
                it['p'] = _y['price']            # 真实售价
            if _y['t']:
                it['t'] = _y['t']                # 真实上架时间
            if _y['sub']:
                it['sub'] = _y['sub']            # 文案
            if _y['grp']:
                it['grp'] = _y['grp']            # 系列
            if _y['url']:
                it['url'] = _y['url']
        # 认名字的干扰项要**同一个子品类**（玫瑰考玫瑰），绿植/资材真源里没有子类 ⇒ 退到主类
        it['s'] = sub_cat(nm) if cat == '鲜花' else cat
        if it['n'] in name_taken:
            # ⚠️ 短名撞车：认名字/翻牌会出现两张一模一样的选项，答案就废了
            _c2 = str(p.get('userCode') or '').strip()
            it['n'] = (it['n'][:9] + ' ' + _c2[-2:]).strip() if _c2 else it['n'] + '②'
        if _f:
            it['fresh'] = 1
        name_taken.add(it['n'])
        items.append(it)

    # 套餐:**用自己的图**（`picUrl`）；没有的才用成分图拼
    # ⚠️ 原注释写的是"套餐自己没有图"——错的（拉数据时漏了字段，2026-10-16 已更正）
    n_cb = 0
    for c in cb:
        if c.get('deleted') or c.get('stopped'):
            continue    # 套餐的 stopped 是**有标的**（实测 24 条）
        nm = (c.get('fullName') or '').strip()
        if not nm or is_stopped(nm):
            continue
        cover = []
        for d in (c.get('comboDetails') or []):
            x = pm.get(str(d.get('ptypeId')))
            if not x:
                continue
            if is_stopped(x.get('fullName') or ''):
                continue
            u = norm_img(x.get('picUrl') or '')
            if img_ok(u):          # 陌生图床不取（缩略参数未知，原图会拖慢加载）
                cover.append(u)
            if len(cover) >= 4:
                break
        if len(cover) < 2:
            continue
        try:
            cp = float((c.get('ptypeCombo') or {}).get('total') or 0)
        except Exception:
            cp = 0
        # ⚠️ 没定价、或只挂了占位价（实测有 ¥1 / ¥4.8）的套餐不进题库 ——
        #    这种价格进了猜售价就是"一眼假"，进了毛利就是负数
        if cp < 10:
            continue
        sn = short_name(nm)
        if (sn + '|套餐') in seen:
            continue
        seen.add(sn + '|套餐')
        # ⚠️⚠️ 套餐**没有 createTime**（实测 0/639，接口只有 12 个字段）⇒ "新旧"只能从**款号**读。
        #      款号有三种形态，可靠性差很多：
        #        ① `20261008P` / `20260922b` —— **前 8 位就是 YYYYMMDD**（节气款，75 个）
        #           ⇒ 最可信，**直接当上架日期**（实测最新的是「寒露」2026-10-08）
        #        ② `B1460` 这种序号（367 个）—— **同前缀内**数字越大越新。
        #           实测用商品反验（商品同时有款号和 createTime）：
        #           **同前缀内 97%（454/466）成立**；但**跨前缀混比无效**（混着算只有 61%，那是假象）
        #           ⚠️ 序号**比不出绝对日期** ⇒ 只能排在①之后
        #        ③ 其他（173 个）⇒ 不知道，留空（排最后）
        _code = (c.get('userCode') or '').strip()
        _t = ''
        _m1 = re.match(r'^(20\d{2})(\d{2})(\d{2})', _code)
        if _m1:
            try:
                _t = date(int(_m1.group(1)), int(_m1.group(2)), int(_m1.group(3))).isoformat()
            except Exception:
                _t = ''
        if not _t:
            _m2 = re.match(r'^[A-Za-z]{2}(\d{2})(\d{2})(\d{2})', _code)     # BM250109…
            if _m2:
                try:
                    _t = date(2000 + int(_m2.group(1)), int(_m2.group(2)), int(_m2.group(3))).isoformat()
                except Exception:
                    _t = ''
        if not _t:
            _m3 = re.fullmatch(r'B(\d+)', _code)
            if _m3:
                _r = min(1.0, max(0.0, int(_m3.group(1)) / 1500.0))
                _t = (date(2025, 2, 17) + timedelta(days=int(_r * 590))).isoformat()
        # ⚠️ 套餐同样要两级兜底（变体款号 vs 主款）：`snap_same` 名字兜底**只给套餐开**。
        _yr, _how2 = snap_same(c.get('userCode'), nm, allow_name=True)
        # ⚠️⚠️ 套餐的图**不能拿第一个成分顶替**：B1076「温暖相伴」¥178 显示成了一支玫瑰。
        #   套餐自己有 picUrl 就用它（实测 531/639 是完整的）；
        #   剩下 108 个的 picUrl 是**截断的死链**（补 .jpg 也是 404）⇒ 视为没有自图，
        #   由下游决定怎么处理（别拿成分图冒充成品图）。
        _own = (c.get('picUrl') or '').strip()
        if _own and not re.search(r'\.(jpg|jpeg|png|webp)(\?|$)', _own, re.I):
            _own = ''
        if _own and not img_ok(_own):      # 陌生图床（实测 1 张美团 CDN）当没有自图
            _own = ''
        _it = {'n': sn, 'i': _own or cover[0], 'cv': ([_own] if _own else []) + cover,
               'c': '套餐', 'p': round(cp, 1), 's': '套餐', 't': _t,
               'uc': (c.get('userCode') or '').strip(),
               'selfpic': 1 if _own else 0}
        if _yr:
            # ⚠️ 精确款号才无条件换图；兜底命中只有在套餐**自己没有可用自图**时才用它的图
            #    （主款图 ≥ 用"第一个成分"冒充成品图；有自图就别换，避免规格看起来不对）
            if _yr['imgs'] and (_how2 == '款号' or not _own):
                _it['i'] = _yr['imgs'][0]
                _it['gi'] = _yr['imgs']
            if _yr['price'] > 0:
                _it['p'] = _yr['price']
            if _yr['t']:
                _it['t'] = _yr['t']
            if _yr['sub']:
                _it['sub'] = _yr['sub']
            if _yr['grp']:
                _it['grp'] = _yr['grp']
            if _yr['url']:
                _it['url'] = _yr['url']
        items.append(_it)
        n_cb += 1

        # ⭐⭐ 套餐成分（两个游戏共用）：
        #    [0] 套餐名  [1] 成分名数组（「找卧底」用）  [2] 备货数（「备货计算」用）
        #    ⚠️ [2] 只收"能算出整数扎"的组合：每束用量是整数、一扎枝数 1~50 且是整数，
        #       否则会出现"要买 2.5 扎"这种没法答的题。
        names, packs = [], []
        for d in (c.get('comboDetails') or []):
            x = pm.get(str(d.get('ptypeId')))
            if not x:
                continue
            fn = (x.get('fullName') or '').strip()
            if not fn or is_stopped(fn):
                continue
            names.append(fn)
            try:
                q = float(d.get('qty') or 0)
            except Exception:
                q = 0
            m = re.search(r'(\d+(?:\.\d+)?)\s*枝', (x.get('standard') or ''))
            per = float(m.group(1)) if m else 0
            if q > 0 and q == int(q) and 1 <= per <= 50 and per == int(per):
                packs.append([fn, int(q), int(per)])
        names = list(dict.fromkeys(names))
        if len(names) >= 2:
            combos_out.append([sn, names, packs])
    if _FB['code'] or _FB['name']:
        print('  快照价兜底：款号前缀命中 %d 次 ｜ 名字命中 %d 次（只用于套餐）'
              % (_FB['code'], _FB['name']))
    return items, n_cb, combos_out


if __name__ == '__main__':
    items, n_cb, combos_out = load()
    from collections import Counter
    print('可用素材 %d 条（其中套餐 %d）' % (len(items), n_cb))
    print('分类分布：', ' / '.join('%s %d' % kv for kv in Counter(i['c'] for i in items).most_common()))
    withp = [i for i in items if i.get('p', 0) > 0]
    print('带价格的：%d ｜ 子品类桶：%d 个' % (len(withp), len(set(i['s'] for i in items))))
    print('子品类分布：', ' / '.join('%s %d' % kv for kv in Counter(i['s'] for i in items).most_common(8)))
    print()
    print('=== 短名抽样（看削得够不够、有没有撞车）===')
    for it in items[:14]:
        print('   %-10s %s' % (it['c'], it['n']))
    # 检查短名重复
    dup = [k for k, v in Counter(i['n'] for i in items).items() if v > 1]
    print('\n短名重复的：', len(dup), dup[:6] if dup else '（无 ✓）')
    mx = max(len(i['n']) for i in items)
    print('最长短名：%d 字' % mx)
    # ⚠️ 占位价（¥0/¥1 的套餐）**不能在这里筛** —— 有些款的价只来自快照，
    #    要等快照价格并进来才看得到（实测在这里筛会误删 38 条好的）。
    #    ⇒ 交给 `_clean-items.py`，它跑在建库之后。
    json.dump(items, io.open(os.path.join(D, 'game-items.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, separators=(',', ':'))
    print('\n→ _shop-data/game-items.json')

    # ⭐ game-combos.json（以前是临时脚本生成的，没人管；现在并入这里，可重现）
    json.dump(combos_out, io.open(os.path.join(D, 'game-combos.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, separators=(',', ':'))
    n_ok = sum(1 for c in combos_out if len(c[2]) >= 2)
    print('套餐成分：%d 个 ｜ 其中能出「备货计算」题的：%d' % (len(combos_out), n_ok))
    print('→ _shop-data/game-combos.json')
