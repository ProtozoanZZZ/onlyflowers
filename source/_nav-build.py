# -*- coding: utf-8 -*-
"""给全站除首页外的每个页面注入统一底部导航（2026-11-10 用户："界面要做好，功能更齐全"）。

- 5 入口：🏠 首页 · 🌷 认花 · 🔎 查价 · 🛒 图鉴 · 🎮 游戏（查价=首页顶部搜索聚焦）
- 当前页高亮；safe-area；z=70（压在内容上、让位灯箱/弹层）
- 自动删除页内冗余的 #goHome 回首页悬浮钮（底栏已覆盖）
- 幂等：已有 bnav 的页跳过；builder 重建页面后重跑本脚本即可恢复
"""
import io, os, re

HERE = os.path.dirname(os.path.abspath(__file__))
SKIP = {'index.html', '裁纸练习.html'}   # 首页；裁纸=全屏工具，固定底栏会盖住它自己的工具条
NAV_ITEMS = [
    ('index.html', '🏠', '首页'),
    ('识花训练.html', '🌷', '认花'),
    ('index.html#qk', '🔎', '查价'),
    ('在售图鉴.html', '🛒', '图鉴'),
    ('小游戏.html', '🎮', '游戏'),
]

CSS = """
/* ⭐ 统一底部导航（_nav-build.py 注入） */
.bnav{position:fixed; left:0; right:0; bottom:0; z-index:70; display:flex;
  max-width:720px; margin:0 auto;
  background:rgba(255,255,255,.96); backdrop-filter:blur(6px);
  border-top:1px solid var(--line,#eee); padding-bottom:env(safe-area-inset-bottom)}
.bnav a{flex:1; display:flex; flex-direction:column; align-items:center; gap:1px;
  padding:7px 0 5px; text-decoration:none; color:var(--ink3,#999); font-size:10.5px; min-height:44px}
.bnav a .bi{font-size:17px; line-height:1}
.bnav a.on{color:var(--rose,#d66073); font-weight:600}
body.hasbnav{padding-bottom:calc(62px + env(safe-area-inset-bottom))}
"""

def build_nav(cur):
    items = []
    for href, ic, label in NAV_ITEMS:
        on = ' on' if cur == href else ''   # ⭐ #qk 深链不算当前页
        items.append('<a class="bn%s" href="%s"><span class="bi">%s</span>%s</a>'
                     % (on, href, ic, label))
    return '<nav class="bnav">%s</nav>' % ''.join(items)

def main():
    done = skipped = 0
    for f in sorted(os.listdir(HERE)):
        if not f.endswith('.html') or f.startswith('_'):
            continue  # _ 开头 = 测试/演示页，不注导航
        if f in SKIP:          # ⚠️ SKIP 定义了不算数，循环里必须真的检查（11-21 修）
            skipped += 1
            continue
        p = os.path.join(HERE, f)
        s = io.open(p, encoding='utf-8').read()
        if 'class="bnav"' in s:
            skipped += 1
            continue
        nav = build_nav(f)
        inject = '<style>%s</style>%s\n<script>(function(){document.body.classList.add("hasbnav");' \
                 'var gh=document.getElementById("goHome");if(gh)gh.remove();' \
                 'var b=document.querySelector(".bnav a[href=\'%s\']");if(b)b.classList.add("on");})();</script>' \
                 % (CSS, nav, f)
        if '</body>' not in s:
            continue
        s = s.replace('</body>', inject + '</body>', 1)
        tmp = p + '.tmp'
        io.open(tmp, 'w', encoding='utf-8').write(s)
        os.replace(tmp, p)
        done += 1
    print('bnav：注入 %d 页，已有 %d 页跳过' % (done, skipped))

if __name__ == '__main__':
    main()
