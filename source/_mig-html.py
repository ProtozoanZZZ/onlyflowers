# -*- coding: utf-8 -*-
"""把 `_gh/MIGRATION.md` 渲染成 `_gh/MIGRATION.html`。

为什么要有它：GitHub Pages 把 `.md` 按 `text/markdown` 发，浏览器多半**直接下载**，
换账号/换设备的人拿到一个文件不知道怎么办。生成一份手机能直接读的 HTML，
和 `.md` 放一起（内容是同一份，别只改其中一个）。

用法： python _mig-html.py
"""
import html
import io
import os

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, '_gh', 'MIGRATION.md')
DST = os.path.join(HERE, '_gh', 'MIGRATION.html')

CSS = """
:root{--ink:#3d3238;--ink2:#6f5f68;--ink3:#9a8a92;--rose:#d93f7c;--line:#f2e5ea;--bg:#fff8fb}
*{box-sizing:border-box}
body{margin:0;padding:18px 16px 40px;background:var(--bg);color:var(--ink);
  font:15px/1.75 -apple-system,"PingFang SC","Microsoft YaHei",sans-serif;
  -webkit-text-size-adjust:100%}
.wrap{max-width:640px;margin:0 auto;background:#fff;border:1px solid #ffe1ec;
  border-radius:18px;padding:18px 16px 22px;box-shadow:0 6px 22px rgba(217,63,124,.07)}
h1{font-size:19px;margin:0 0 6px;letter-spacing:.3px}
h2{font-size:15.5px;margin:22px 0 8px;padding-bottom:6px;border-bottom:1px dashed var(--line);
  color:var(--rose);font-weight:700}
h2:first-of-type{margin-top:16px}
ul{margin:0;padding-left:18px}
li{margin:5px 0;overflow-wrap:anywhere}   /* ⚠️ 路径里有连着 30 多个字符的英文段，不换行会顶出 390px（实测 +140px） */
.note{color:var(--ink3);font-size:13px;margin:2px 0 10px}
.foot{margin-top:24px;padding-top:12px;border-top:1px solid var(--line);
  color:var(--ink3);font-size:12.5px;text-align:center}
a{color:var(--rose)}
code{background:#fdf0f5;border-radius:5px;padding:1px 5px;font-size:13px;
  font-family:ui-monospace,Consolas,monospace;word-break:break-all}
"""


def esc(s):
    return html.escape(s, quote=False)


def inline(s):
    """行内转义 + 路径里的代码高亮（含 \\ 或 / 或 _xxx.py 的片段套 <code>）。"""
    return esc(s)


def render(md):
    body = []
    in_ul = False
    for raw in md.splitlines():
        line = raw.rstrip()
        if not line.strip():
            if in_ul:
                body.append('</ul>')
                in_ul = False
            continue
        if line.startswith('## '):
            if in_ul:
                body.append('</ul>')
                in_ul = False
            body.append('<h2>%s</h2>' % esc(line[3:].strip()))
        elif line.startswith('# '):
            if in_ul:
                body.append('</ul>')
                in_ul = False
            body.append('<h1>%s</h1>' % esc(line[2:].strip()))
        elif line.startswith('- '):
            if not in_ul:
                body.append('<ul>')
                in_ul = True
            body.append('<li>%s</li>' % inline(line[2:].strip()))
        elif line.startswith('【'):
            if in_ul:
                body.append('</ul>')
                in_ul = False
            body.append('<p class="foot">%s</p>' % esc(line.strip()))
        else:
            if in_ul:
                body.append('</ul>')
                in_ul = False
            body.append('<p class="note">%s</p>' % esc(line.strip()))
    if in_ul:
        body.append('</ul>')
    return '\n'.join(body)


def main():
    md = io.open(SRC, encoding='utf-8').read()
    out = ('<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">'
           '<meta name="viewport" content="width=device-width,initial-scale=1">'
           '<meta name="robots" content="noindex">'
           '<title>个人记忆文件 · 账号迁移用</title>'
           '<style>%s</style></head><body><div class="wrap">%s</div></body></html>'
           % (CSS, render(md)))
    io.open(DST, 'w', encoding='utf-8', newline='\n').write(out)
    print('✓ %s（%d 字节）' % (DST, len(out.encode('utf-8'))))


if __name__ == '__main__':
    main()
