# -*- coding: utf-8 -*-
"""生成弹窗候选图缩略图（chars/mini-*.webp）。
为什么：原立绘 320×480 / 饰品 240×240，弹窗里只显示约 90px / 74×46，
首屏一次性拉 14 张共约 620KB ⇒ 手机上明显卡。缩略图长边 160（≈2x 显示），
正式头像（首页 me 卡 / 大厅同事 / 花力榜）仍用原图，不受影响。
可重复执行：只处理非 mini- 的 .webp，输出固定质量。
"""
from PIL import Image
import glob, os

HERE = os.path.dirname(os.path.abspath(__file__))
D = os.path.join(HERE, 'chars')
n = 0
before = after = 0
for p in sorted(glob.glob(os.path.join(D, '*.webp'))):
    name = os.path.basename(p)
    if name.startswith('mini-'):
        continue
    out = os.path.join(D, 'mini-' + name)
    im = Image.open(p)
    im.thumbnail((160, 240), Image.LANCZOS)
    im.save(out, 'WEBP', quality=76, method=6)
    before += os.path.getsize(p)
    after += os.path.getsize(out)
    n += 1
print('mini 图：%d 张  ｜ 原 %.0f KB → 缩略 %.0f KB（省 %.0f%%）'
      % (n, before/1024, after/1024, 100*(1-after/max(before,1))))
