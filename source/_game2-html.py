# -*- coding: utf-8 -*-
"""从 `_game2-tpl.html` + `_shop-data/*.json` 生成 `小游戏.html`。

⚠️ 为什么要有这个脚本：
   模板里有 `/*__DATA__*/[]`（商品行）和 `/*__COMBOS__*/[]`（套餐配方）两个占位，
   但**之前没有任何脚本替换它们** —— 页面是某次手工拼出来的。
   后果很具体：改了模板里的游戏逻辑，如果不重新生成，`小游戏.html` 根本不会变
   （而且**不会有任何报错**，打开看起来一切正常，只是玩的是旧代码）。

⚠️ ROWS 的字段顺序必须和模板里那句注释严格一致：
   0 名字 1 主图 2 分类 3 售价 4 子类 5 进价 6 上架时间 7 文案 8 细节图 9 系列 10 链接
   （json 里是对象，key 一样但顺序不同 ⇒ 必须显式按这个顺序摊平，
    否则售价会跑到子类那一栏，且页面不会报错。）

用法：
  python _game2-html.py          # 生成并自检
  python _game2-html.py --check  # 只比对数据是否与现有页面一致（不写文件）
"""
import io, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
D = os.path.join(HERE, '_shop-data')
TPL = os.path.join(HERE, '_game2-tpl.html')
OUT = os.path.join(HERE, '小游戏.html')
ORDER = ['n', 'i', 'c', 'p', 's', 'b', 't', 'sub', 'gi', 'grp', 'url']


# ⭐ 图片地址压缩：1048 张图的前缀/后缀写法完全固定，光这两段就 70KB。
#   页面里由 imgDecode() 还原（模板中同名函数，规则必须一致）。
#   ⚠️ 只压缩"前缀 + 预期后缀"都对得上的；对不上就原样留着，**绝不猜**。
_IMG = [('https://img.yzcdn.cn/upload_files/', 'y:', '?imageView2/2/w/400/h/400/q/75/format/jpg'),
        ('https://erp.qiniu.wsgjp.com/', 'q:', '!200x200')]


def img_encode(u):
    if not isinstance(u, str) or not u:
        return u
    for pre, tag, suf in _IMG:
        if u.startswith(pre):
            body = u[len(pre):]
            if suf:
                if not body.endswith(suf):
                    return u            # 后缀不一样 ⇒ 不压
                body = body[:-len(suf)]
            return tag + body
    return u


def img_decode(u):
    if not isinstance(u, str) or len(u) < 2:
        return u
    for pre, tag, suf in _IMG:
        if u.startswith(tag):
            return pre + u[len(tag):] + suf
    return u


def load():
    items = json.loads(io.open(os.path.join(D, 'game-items.json'), encoding='utf-8').read())
    combos = json.loads(io.open(os.path.join(D, 'game-combos.json'), encoding='utf-8').read())
    rows = []
    for x in items:
        r = [x.get(k) for k in ORDER]
        if not r[4]:
            r[4] = r[2]              # 子类缺省 = 分类
        if r[3] is None:
            r[3] = 0
        if r[5] is None:
            r[5] = 0
        for k in (1, 6, 7, 10):
            if r[k] is None:
                r[k] = ''
        if not isinstance(r[8], list):
            r[8] = []
        else:
            # ⚠️ 只留前 2 张：json 里每款有 3~6 张细节图，而「细节找花」只用第 2 张，
            #    全带上纯属把页面撑大（实测 567 款会多出几百 KB）。
            r[8] = r[8][:2]
        if not isinstance(r[9], list):
            r[9] = []
        else:
            r[9] = r[9][:2]          # 系列同理，游戏里最多显示 2 个
        rows.append(r)
    return rows, combos


def main():
    rows, combos = load()
    # ⚠️ `url`（门店商品链接）在模板里**一次都没用过** —— 实测占 17KB，
    #    纯属把链接发给每个访客。这里置空（ORDER 下标保持不变，别动结构）。
    for r in rows:
        r[10] = ''
        # 图片地址压缩 + **逐条往返校验**（还原不出来就说明规则对不上，宁可不压）
        for idx in (1,):
            orig = r[idx]
            enc = img_encode(orig)
            assert img_decode(enc) == orig, '图片地址还原不一致：%r' % orig
            r[idx] = enc
        for k, gi_u in enumerate(r[8]):
            enc = img_encode(gi_u)
            assert img_decode(enc) == gi_u, '细节图还原不一致：%r' % gi_u
            r[8][k] = enc
    pay_rows = json.dumps(rows, ensure_ascii=False, separators=(',', ':'))

    # ⭐ 套餐成分名去重：3900 次出现只有 444 种不同的名字。
    #   直接存名字要 217KB，存"名字表 + 索引"只要 30KB 左右 —— 页面总量省下约三分之一。
    #   ⚠️⚠️ 每条套餐有**三个**字段：[套餐名, [成分名…], [[成分名, 用量, 用量]…]]，
    #        第三个字段是「备货计算」要用的用量表，**同样按名字表编码**。
    #        第一版只编码了前两个字段、把第三个整个丢了 —— 是"解码后比对"把它抓出来的。
    #   ⚠️ 页面里还原成原来的形状，下游代码一个字都不用改。
    names = sorted({n for c in combos for n in c[1]} |
                   {q[0] for c in combos for q in (c[2] or [])})
    pos = {n: i for i, n in enumerate(names)}
    combo_idx = [
        [c[0],
         [pos[n] for n in c[1]],
         [[pos[q[0]]] + list(q[1:]) for q in (c[2] or [])]]
        for c in combos
    ]
    pay_names = json.dumps(names, ensure_ascii=False, separators=(',', ':'))
    pay_combs = json.dumps(combo_idx, ensure_ascii=False, separators=(',', ':'))

    tpl = io.open(TPL, encoding='utf-8').read()
    if '/*__DATA__*/[]' not in tpl:
        raise SystemExit('❌ 模板里找不到 /*__DATA__*/[]')
    if '/*__COMBOS__*/[]' not in tpl:
        raise SystemExit('❌ 模板里找不到 /*__COMBOS__*/[]')
    if '/*__NAMES__*/[]' not in tpl:
        raise SystemExit('❌ 模板里找不到 /*__NAMES__*/[]')

    # 数据不变性的证据：把现有页面里的两个 payload 原样抠出来比对
    # ⚠️ 套餐现在存的是**索引**，所以比对要"解码后比语义"，不能比字符串；
    #    而且要能认**两种**旧页面：老格式（直接存名字）和新格式（名字表 + 索引）。
    old_same = None
    if os.path.exists(OUT):
        s = io.open(OUT, encoding='utf-8').read()
        try:
            i = s.index('const ROWS = ') + len('const ROWS = ')
            _, e = json.JSONDecoder().raw_decode(s[i:])
            old_rows = s[i:i + e]
            j = s.index('const COMBOS = ') + len('const COMBOS = ')
            old_combs, e2 = json.JSONDecoder().raw_decode(s[j:])
            if 'const COMBO_NM = ' in s:
                k = s.index('const COMBO_NM = ') + len('const COMBO_NM = ')
                old_names, _ = json.JSONDecoder().raw_decode(s[k:])
                old_combs = [[c[0],
                              [old_names[n] for n in c[1]],
                              [[old_names[q[0]]] + list(q[1:]) for q in (c[2] if len(c) > 2 else [])]]
                             for c in old_combs]
            old_same = (old_rows == pay_rows, old_combs == combos)
        except Exception as ex:
            old_same = ('解析不出旧数据：%s' % ex, False)

    if '--check' in sys.argv:
        print('商品行 %d ｜ 套餐 %d ｜ 成分名 %d 种' % (len(rows), len(combos), len(names)))
        print('与现有页面数据一致：', old_same)
        return

    # ⚠️ 真正要证的是**往返**：编码 → 页面里那段解码 → 必须与源数据一字不差。
    #    拿"和旧页面比"当判据是不行的：旧页面本身可能就是坏的（第一版就丢了用量表）。
    def decode_combos(arr):
        return [[c[0],
                 [names[n] for n in c[1]],
                 [[names[q[0]]] + list(q[1:]) for q in (c[2] if len(c) > 2 else [])]]
                for c in arr]
    rt = decode_combos(json.loads(pay_combs)) == combos
    print('往返自检（编码后再解码 == 源数据）：', 'OK' if rt else '❌ 不一致')
    if not rt:
        raise SystemExit('❌ 套餐数据往返不一致，拒绝生成')

    # 温区数据（养护速查同源；没有文件就注入空数组，游戏会提示"没加载到"）
    _tp = os.path.join(D, 'flower-temp.json')
    temps_json = io.open(_tp, encoding='utf-8').read().strip() if os.path.exists(_tp) else '[]'

    # 拼图素材（可能不存在 —— 不存在就注入空数组，页面自动退回商品图）
    _puz_path = os.path.join(D, 'puz-items.json')
    puz_json = '[]'
    if os.path.exists(_puz_path):
        puz_json = io.open(_puz_path, encoding='utf-8').read().strip() or '[]'

    html = (tpl.replace('/*__DATA__*/[]', pay_rows)
               .replace('/*__NAMES__*/[]', pay_names)
               .replace('/*__COMBOS__*/[]', pay_combs)
               .replace('/*__PUZ__*/[]', puz_json)
               .replace('/*__TEMPS__*/[]', temps_json))
    # ⭐ 注释只在**源码**里有价值：模板 257KB 里 67KB 是 /* */ 说明，
    #    发到门店手机上纯属白占流量（4G 下这一页要 2.2 秒）。
    #    ⚠️ 必须在**占位符替换之后**再裁：占位符本身就是 `/*__DATA__*/[]` 这种注释写法，
    #       提前裁会把注入点一起删掉（那样页面会静默变成空数据）。
    import re as _re
    before_kb = len(html.encode('utf-8')) / 1024
    html = _re.sub(r'/\*.*?\*/', '', html, flags=_re.S)
    after_kb = len(html.encode('utf-8')) / 1024
    io.open(OUT, 'wb').write(html.encode('utf-8'))
    print('裁注释：%.0f KB → %.0f KB（省 %.0f KB）' % (before_kb, after_kb, before_kb - after_kb))
    print('商品行 %d ｜ 套餐 %d ｜ 成分名 %d 种' % (len(rows), len(combos), len(names)))
    if old_same:
        print('数据与旧页面一致（套餐按"解码后"比对）：行=%s 套餐=%s' % old_same)
    print('→ 小游戏.html  %.1f KB  （套餐数据 %.0f → %.0f KB）'
          % (len(html.encode('utf-8')) / 1024,
             len(json.dumps(combos, ensure_ascii=False, separators=(',', ':')).encode()) / 1024,
             (len(pay_names) + len(pay_combs)) / 1024))


if __name__ == '__main__':
    main()
