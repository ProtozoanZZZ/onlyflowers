# -*- coding: utf-8 -*-
"""把 `_pub/` 导出一份**完全自包含**的静态站到 `_gh/`（给 GitHub Pages 用）。

为什么要它：
  线上版把商品图托管在 `img.yzcdn.cn` / `erp.qiniu.wsgjp.com` —— 那是门店商品库的图床。
  一旦那边停了（或者只是换了域名），图鉴/小游戏/识花训练会变成一片裂图。
  GitHub 版必须自己带图，才能真正"脱钩也能用"。

它做什么：
  ① 复制 `_pub/` 的全部页面与 chars/
  ② 扫出所有外链图片 → 并发下载到 `img/<sha1>.<ext>`（带 600px 缩略参数，省体积）
  ③ 把 HTML/JSON 里的图片地址改写成相对路径 `img/xxx.jpg`
  ④ 补 `.nojekyll`（GitHub Pages 别用 Jekyll 处理）、`404.html`

用法：
  python _gh-export.py            # 全量（图已下过就跳过）
  python _gh-export.py --clean    # 先清空 _gh/img 再下
"""
import concurrent.futures as cf
import hashlib, io, json, os, re, shutil, sys, time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, '_pub')
DST = os.path.join(HERE, '_gh')
IMG = os.path.join(DST, 'img')

# 图床 → 缩略参数（不补参数会下原图，单张动辄 2~3MB）
THUMB = {
    'img.yzcdn.cn': '?imageView2/2/w/600/h/600/q/78/format/jpg',
    'img01.yzcdn.cn': '?imageView2/2/w/600/h/600/q/78/format/jpg',
    'img02.yzcdn.cn': '?imageView2/2/w/600/h/600/q/78/format/jpg',
    'erp.qiniu.wsgjp.com': '?imageView2/2/w/600/h/600/q/78/format/jpg',
}
URL_RE = re.compile(r'https?://(?:img\d*\.yzcdn\.cn|erp\.qiniu\.wsgjp\.com)/[^"\'\s<>)]+')
# ⭐ 小游戏页为了省体积，图不写全 URL，写 `"y:2026/10/22/xxx.jpg"`，
#    运行时靠 `MG_PRE = { 'y:': 'https://img.yzcdn.cn/upload_files/' }` 拼出来。
#    ⇒ 这些图**不在**上面的 URL_RE 里，得单独按前缀码下载；前缀本身也不能被改写掉。
CODE_RE = re.compile(r'"([yq]):([^"]+)"')
MG_RE = re.compile(r"MG_PRE\s*=\s*\{[^}]*\}")
MG_NEW = ("MG_PRE = { 'y:': 'img/y/', 'q:': 'img/q/' }")
CODE_HOST = {'y': 'https://img.yzcdn.cn/upload_files/', 'q': 'https://erp.qiniu.wsgjp.com/'}
UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/120 Safari/537.36')


def host_of(u):
    m = re.match(r'https?://([^/]+)/', u)
    return m.group(1) if m else ''


def local_name(u):
    """稳定的本地文件名：同一个 URL 永远同一个名字，重跑不会重复下。"""
    base = u.split('?')[0]
    ext = os.path.splitext(base)[1].lower()
    if ext not in ('.jpg', '.jpeg', '.png', '.webp', '.gif'):
        ext = '.jpg'
    h = hashlib.sha1(u.encode('utf-8')).hexdigest()[:16]
    return h + ext


def fetch(u):
    """下一张图；返回 (url, 文件名 或 None)。"""
    name = local_name(u)
    out = os.path.join(IMG, name)
    if os.path.exists(out) and os.path.getsize(out) > 800:
        return u, name
    url = u
    # ⚠️ 七牛的样式后缀是 `!200x200`（不是查询参数）—— 给它硬拼 `?imageView2` 会 404。
    if '?' not in url and '!' not in url:
        url += THUMB.get(host_of(u), '')
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': UA})
            with urllib.request.urlopen(req, timeout=30) as r:
                data = r.read()
            if len(data) < 800:          # 404 页 / 空白图
                raise ValueError('too small %d' % len(data))
            with io.open(out, 'wb') as f:
                f.write(data)
            return u, name
        except Exception:
            if attempt == 2:
                return u, None
            time.sleep(0.6 * (attempt + 1))


def fetch_code(kind, code):
    """按 `y:2026/10/22/xxx.jpg` 这种前缀码下缩略图，落到 `img/y/2026/10/22/xxx.jpg`。"""
    out = os.path.join(IMG, kind, code.replace('\\', '/'))
    if os.path.exists(out) and os.path.getsize(out) > 800:
        return code, os.path.join(kind, code)
    url = CODE_HOST[kind] + code
    if '?' not in url and '!' not in url:
        url += THUMB.get(host_of(url), '')
    try:
        os.makedirs(os.path.dirname(out), exist_ok=True)
        req = urllib.request.Request(url, headers={'User-Agent': UA})
        with urllib.request.urlopen(req, timeout=30) as r:
            data = r.read()
        if len(data) < 800:
            return code, None
        with io.open(out, 'wb') as f:
            f.write(data)
        return code, os.path.join(kind, code)
    except Exception:
        return code, None


def main():
    clean = '--clean' in sys.argv
    if not os.path.isdir(SRC):
        sys.exit('❌ 没有 %s —— 先跑 bash _pub-sync.sh' % SRC)
    os.makedirs(IMG, exist_ok=True)
    if clean:
        shutil.rmtree(IMG, ignore_errors=True)
        os.makedirs(IMG, exist_ok=True)

    # ① 复制页面（chars 一起带上；chars/mini-* 是弹窗缩略图）
    for name in os.listdir(SRC):
        s = os.path.join(SRC, name)
        if os.path.isdir(s):
            continue
        shutil.copy2(s, os.path.join(DST, name))
    shutil.copytree(os.path.join(SRC, 'chars'), os.path.join(DST, 'chars'),
                    dirs_exist_ok=True)

    # ② 收集所有外链图（⚠️ 结尾是 `/` 的是 MG_PRE 里的**前缀**，不是一张图，别下也别改）
    files = [f for f in os.listdir(DST) if f.endswith(('.html', '.json'))]
    text = {}
    urls = set()
    codes = set()
    for f in files:
        p = os.path.join(DST, f)
        s = io.open(p, encoding='utf-8', errors='ignore').read()
        text[f] = s
        urls.update(u for u in URL_RE.findall(s) if not u.endswith('/'))
        codes.update(CODE_RE.findall(s))
    print('待处理图片：%d 张 + 前缀码 %d 个（页面 %d 个）' % (len(urls), len(codes), len(files)))

    # ③ 并发下载（12 路；图床对单 IP 友好，别开太猛）
    done, failed = {}, []
    with cf.ThreadPoolExecutor(max_workers=12) as ex:
        for i, (u, name) in enumerate(ex.map(fetch, sorted(urls)), 1):
            if name:
                done[u] = name
            else:
                failed.append(u)
            if i % 100 == 0:
                print('  已下 %d / %d' % (i, len(urls)))

    # ③-2 前缀码（小游戏页的 `y:` 图）也下下来
    code_ok = 0
    if codes:
        with cf.ThreadPoolExecutor(max_workers=12) as ex:
            for i, (code, rel) in enumerate(ex.map(lambda kc: fetch_code(kc[0], kc[1]), sorted(codes)), 1):
                if rel:
                    code_ok += 1
                if i % 200 == 0:
                    print('  前缀码 %d / %d' % (i, len(codes)))
        print('  前缀码图片：%d / %d 张' % (code_ok, len(codes)))

    # ④ 改写成本地相对路径
    DEAD = 'img/_dead.svg'
    changed = 0
    for f, s in text.items():
        o = s
        # ⭐ 先把前缀表指向本地目录（必须在通用替换之前 —— 否则前缀会被当成一张图改掉）
        s = MG_RE.sub(MG_NEW, s)
        # 长的先替换，避免前缀相同的 URL 被截断替换
        for u in sorted(done, key=len, reverse=True):
            if u in s:
                s = s.replace(u, 'img/' + done[u])
        # 原图床自己就 404 的（实测 6 张）⇒ 换成"原图已失效"占位卡，
        # 别留一个裂图图标 / 也别指向一个随时会关的外链
        for u in sorted(failed, key=len, reverse=True):
            if u in s:
                s = s.replace(u, DEAD)
        if s != o:
            io.open(os.path.join(DST, f), 'w', encoding='utf-8').write(s)
            changed += 1

    svg = ('<svg xmlns="http://www.w3.org/2000/svg" width="600" height="600" viewBox="0 0 600 600">'
           '<rect width="600" height="600" fill="#f2f0ee"/>'
           '<text x="300" y="290" font-size="34" fill="#b9b2ad" text-anchor="middle" '
           'font-family="sans-serif">原图已失效</text>'
           '<text x="300" y="336" font-size="22" fill="#cfc9c4" text-anchor="middle" '
           'font-family="sans-serif">source image unavailable</text></svg>')
    io.open(os.path.join(IMG, '_dead.svg'), 'w', encoding='utf-8').write(svg)

    # ⑤ GitHub Pages 杂项
    io.open(os.path.join(DST, '.nojekyll'), 'w').write('')
    io.open(os.path.join(DST, '404.html'), 'w', encoding='utf-8').write(
        '<!doctype html><meta charset="utf-8">'
        '<meta http-equiv="refresh" content="0;url=./">'
        '<title>跳转中…</title><p>页面不存在，<a href="./">回首页</a>。</p>')

    total = sum(os.path.getsize(os.path.join(IMG, n)) for n in os.listdir(IMG))
    print('✓ 本地化 %d 张 / %.1f MB ｜ 改写 %d 个文件' % (len(done), total / 1048576, changed))
    if failed:
        print('⚠️ 失败 %d 张（这些仍指向原图床）：' % len(failed))
        for u in failed[:8]:
            print('   ' + u[:100])
    print('→ %s' % DST)


if __name__ == '__main__':
    main()
