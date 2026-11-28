# -*- coding: utf-8 -*-
"""拼图用图：门店商品库里「包装纸」分组的图案

为什么要单独一份：
  拼图看的是**图案**，不是"哪一束花"。包装纸是平铺的花纸，九宫格拼起来最好看，
  也顺带让人记住店里有哪些包装纸。
  ⚠️ 这些款**不在** game-items.json 里（那是"卖的花/套餐"），所以单独建一份。

⚠️⚠️ 为什么还要按像素筛：
  组里有一款「透明色 BOPP 环保塑包装纸」——照片就是**纯白**的。
  名字完全看不出来，拼图九块全是白的，等于这局没图。
  ⇒ 下载小图算亮度和方差：太白（mean>232）或几乎没有变化（std<10）的一律剔掉。

用法：python _puz-build.py
产物：_shop-data/puz-items.json → 由 `_game2-html.py` 注入（`const PUZ`）
"""
import io, json, os, re, urllib.request

try:
    from PIL import Image, ImageStat
except Exception:                      # 没装 PIL 就跳过像素筛选，但要说出来
    Image = None

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, '_shop-data', 'goods-snap.json')
OUT = os.path.join(HERE, '_shop-data', 'puz-items.json')

JUNK = ('门票', 'VIP', '兑换', '订金', '定金', '预定金', '运费', '补差价', '改价', '邮费', '测试')
MEAN_MAX = 232      # 平均亮度超过它 ⇒ 整张近白
STD_MIN = 10        # 亮度标准差低于它 ⇒ 几乎没有图案


def big(u):
    """1000 宽大图（九宫格放大后 600 会糊）"""
    if not u:
        return ''
    return u.split('?')[0].split('!')[0] + '?imageView2/2/w/1000/h/0/q/80/format/jpg'


def small(u):
    return u.split('?')[0].split('!')[0] + '?imageView2/2/w/290/h/0/q/70/format/jpg'


def looks_blank(url):
    """返回 (是否空白, 说明)。取不到图也算"不能用"，但要单独说明。"""
    if Image is None:
        return False, '没装 PIL，跳过'
    try:
        req = urllib.request.Request(small(url), headers={'User-Agent': 'Mozilla/5.0'})
        raw = urllib.request.urlopen(req, timeout=12).read()
        im = Image.open(io.BytesIO(raw)).convert('L')
        st = ImageStat.Stat(im)
        mean, std = st.mean[0], st.stddev[0]
        if mean > MEAN_MAX:
            return True, '太亮 mean=%.0f' % mean
        if std < STD_MIN:
            return True, '没图案 std=%.1f' % std
        return False, 'mean=%.0f std=%.1f' % (mean, std)
    except Exception as e:
        return True, '取不到图（%s）' % str(e)[:40]


def main():
    data = json.load(io.open(SRC, encoding='utf-8'))
    rows, seen, dropped = [], set(), []
    for x in data:
        if '包装纸' not in (x.get('group_names') or []):
            continue
        nm = str(x.get('title') or '').strip()
        if not nm or any(k in nm for k in JUNK):
            continue
        imgs = x.get('item_imgs') or []
        if not imgs:
            continue
        first = imgs[0]
        u = first.get('medium') or first.get('thumbnail') or first.get('url') or ''
        key = re.sub(r'[^\u4e00-\u9fa5A-Za-z]', '', nm).lower()
        if not u or key in seen:
            continue
        seen.add(key)
        blank, why = looks_blank(u)
        if blank:
            dropped.append((nm, why))
            continue
        rows.append({'n': nm[:17] + '…' if len(nm) > 18 else nm, 'i': big(u)})

    io.open(OUT, 'wb').write(json.dumps(rows, ensure_ascii=False, separators=(',', ':')).encode('utf-8'))
    print('包装纸拼图素材：%d 款（剔掉 %d 款）' % (len(rows), len(dropped)))
    for nm, why in dropped:
        print('   ✗ %-20s %s' % (nm[:20], why))
    for r in rows[:4]:
        print('   ✓', r['n'])


if __name__ == '__main__':
    main()
