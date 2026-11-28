# -*- coding: utf-8 -*-
"""登记「今天到了什么货」—— 到货信号文件 `_shop-data/fresh.json` 的唯一写入口。

为什么要有它：题库的"有货"判定来自管家婆快照（两周才更新一次），
今天刚到的货在快照里还是 0 ⇒ 按老逻辑根本进不了学习题库。
登记之后：题库放行 + 大厅出现「新货到了」提醒。

用法：
  python _fresh-add.py "B1460" "B1461 温润如兰"          # 只给款号/名字（数量默认 0）
  python _fresh-add.py --qty 20 "B1460" --qty 5 "B1461"  # 带数量
  python _fresh-add.py --list                            # 看现在登记了什么
  python _fresh-add.py --clear B1460                     # 删掉一条（卖完/录错了）
⚠️ 麦芽田的采集端以后直接往 fresh.json 里追加同一条结构，不用改这里。
"""
import io, json, os, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
F = os.path.join(HERE, '_shop-data', 'fresh.json')


def load():
    try:
        d = json.loads(io.open(F, encoding='utf-8').read())
        return d if isinstance(d, list) else []
    except Exception:
        return []


def save(d):
    io.open(F, 'w', encoding='utf-8').write(
        json.dumps(d, ensure_ascii=False, indent=1))


def main():
    a = sys.argv[1:]
    d = load()
    if not a or a[0] in ('-h', '--help'):
        print(__doc__)
        return
    if a[0] == '--list':
        for x in d:
            print('%s  %s  ×%s  %s' % (x.get('at', ''), x.get('code', ''), x.get('qty', ''), x.get('n', '')))
        print('共 %d 条' % len(d))
        return
    if a[0] == '--clear':
        k = a[1]
        d2 = [x for x in d if k not in (x.get('code'), x.get('n'))]
        save(d2)
        print('删掉 %d 条' % (len(d) - len(d2)))
        return
    qty = 0
    added = 0
    have = {(x.get('code'), x.get('n')) for x in d}
    i = 0
    while i < len(a):
        if a[i] == '--qty' and i + 1 < len(a):
            try:
                qty = float(a[i + 1])
            except Exception:
                qty = 0
            i += 2
            continue
        k = a[i].strip()
        if k:
            code = k if k[0].isascii() and any(ch.isdigit() for ch in k) else ''
            n = '' if code else k
            if (code, n) not in have:
                d.append({'code': code, 'n': n, 'qty': qty, 'at': time.strftime('%Y-%m-%d')})
                have.add((code, n))
                added += 1
        i += 1
    save(d)
    print('登记 %d 条，现共 %d 条' % (added, len(d)))


if __name__ == '__main__':
    main()
