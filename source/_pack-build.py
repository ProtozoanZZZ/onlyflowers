#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
「打包方法」页 —— 从教材**第五篇**抽成场景卡
=======================================================
用户 2026-10-18：「以及**打包方法**，可以上传视频啊，**包装裁纸**啊这些」

⚠️ 做法：**从原文抽结构，不手抄**
   教材里每一步都写成「1 … 2 … 3 …」的编号句，禁忌写成「注意/禁忌/为什么不能…」，
   检查写成「无漏水 → 包装干燥 → …」。这些**用正则可以稳定抽出来**，
   比我手打一遍可靠（手打会漏、会改词，那就不是"教材说的"了）。

⚠️ 抽不到就**不编**：某个场景没抽到步骤，就只显示原文，不给它硬凑 4 步。
"""
import io, json, os, re, unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, '_教材-全文.txt')
OUT = os.path.join(HERE, '打包方法.html')

# 第五篇的场景（原文标题里就是这个写法）
# ⚠️ 用**关键词**匹配，不用全名 —— 原文标题和我的写法差一个字就 find() 不到（踩过）
SCENES = [
    ('螺旋花束加水', '把水送到花束**内部**茎部，不是倒在包装纸上'),
    ('保水管', '易脱水花材（蝴蝶兰、绣球）先插保水管再打包'),
    ('手捧花', '交付前 6 项检查：不漏水、干燥、花头不碰壁…'),
    ('花泥', '**不能按压、不能重复用** —— 每个动作都说清为什么'),
    ('其他资材', '保水管 / 液袋 / 花筒 / 铁丝 / 干花泥 —— 用错会伤花'),
    ('作品质量控制', '制作前 → 中 → 装袋 → 装车 → 交付，五个节点各查什么'),
    ('急救速查', '脱水 / 垂头 / 折颈，先做什么、什么只是经验'),
    ('误区辨析', '斜剪越大越好？砸茎更吸水？热水对所有花都好？—— 逐条纠'),
]


def clean(t):
    t = unicodedata.normalize('NFKC', t)
    # ⚠️ U+2E80–U+2EFF（部首补遗区）NFKC **不管**，剩下这 20 个要手补。
    #    踩过：原文是「螺旋花束加⽔」，场景名写「加水」⇒ find() 永远找不到。
    for a, b in {'⺠':'民','⻅':'见','⻥':'鱼','⻋':'车','⻬':'齐','⻦':'鸟','⻝':'食','⻧':'卤',
                 '⻆':'角','⺟':'母','⻔':'门','⻓':'长','⻛':'风','⻢':'马','⻩':'黄','⻄':'西',
                 '⻘':'青','⻮':'齿','⻁':'虎','⻉':'贝','⻒':'镸','⻖':'阜'}.items():
        t = t.replace(a, b)
    t = re.sub(r'鲜切花养护科学教材\s*\d*', '', t)
    t = re.sub(r'=====\s*第\s*\d+\s*页\s*=====', '\n', t)
    t = re.sub(r'第\s*[一二三四五六七八九十]{1,3}\s*[章节]\s*', '', t)   # 去掉"第十二章"
    t = re.sub(r'(?<=[\u4e00-\u9fa5])\s+(?=[\u4e00-\u9fa5])', '', t)     # 汉字间空格
    t = re.sub(r'[ \t]+', ' ', t)
    t = re.sub(r'\n{2,}', '\n', t)
    return t.strip()


def find_block(txt, name):
    """在原文里找某个场景那一段（到下一个「第五篇 ·」或「第六篇 ·」为止）"""
    idx = txt.find(name)
    if idx < 0:
        return ''
    # 往前一点（标题可能在 name 之前）
    start = max(0, idx - 30)
    ends = []
    for pat in ['第五篇 ·', '第六篇 ·', '第五篇·', '第六篇·']:
        p = txt.find(pat, idx + len(name))
        if p > 0:
            ends.append(p)
    end = min(ends) if ends else min(len(txt), idx + 1600)
    return clean(txt[start:end])


def parse(block):
    """从一段原文里分出：编号步骤 / 警示句 / 其余正文"""
    steps, warns, rest = [], [], []
    # 编号步骤：句首是 1 2 3 4（PDF 里编号常单独一行，或紧跟句子）
    for m in re.finditer(r'(?m)^\s*(\d)\s*([^\n]{3,120})', block):
        s = m.group(2).strip()
        if s and not s.startswith(('鲜切花', '页')):
            # ⚠️ PDF 里编号和句子常被换行拆开（`4\n擦干包装…`）⇒ 抽出来会变成
            #    "擦干包装内外明水。4" 这种**句尾粘着编号**。清掉尾部孤立数字。
            s = re.sub(r'[。，,;；\s]*\d\s*$', '', s).strip()
            if len(s) >= 4:
                steps.append(s)
    # 警示 / 禁忌 / 为什么
    for line in re.split(r'[\n。]', block):
        l = line.strip()
        if any(w in l for w in ['注意', '禁忌', '不能', '避免', '不要', '为什么', '失败', '风险']) and 6 <= len(l) <= 90:
            warns.append(l)
    # 其余（去掉已抽走的）
    for line in re.split(r'\n', block):
        l = line.strip()
        if not l:
            continue
        if re.match(r'^\d\s', l):
            continue
        if any(w in l for w in ['注意', '禁忌', '为什么', '失败']):
            continue
        rest.append(l)
    return steps[:6], list(dict.fromkeys(warns))[:6], rest[:8]


def main():
    raw = clean(io.open(SRC, encoding='utf-8').read())   # ⚠️ 先归一化再找，否则 ⽔≠水
    cards = []
    for name, sub in SCENES:
        blk = find_block(raw, name)
        if not blk:
            print('  ⚠️ 没找到场景：%s' % name)
            continue
        steps, warns, rest = parse(blk)
        cards.append({'t': name, 'sub': sub, 'steps': steps, 'warns': warns, 'rest': rest})
        print('  %-10s 步骤 %d ｜ 警示 %d ｜ 正文 %d' % (name, len(steps), len(warns), len(rest)))

    # 消费者养护卡（原文里那条 5 步，单独提出来做成"可以发顾客"的卡）
    care = [
        '拆除底部液袋，使用洁净花瓶。',
        '重剪 1‒2cm，去除水线以下叶片。',
        '按水量整袋加入瓶插保鲜剂。',
        '置于阴凉散射光处，远离水果、热源和风口。',
        '2‒3 天换液、洗瓶、重剪；浑水立即处理。',
    ]

    payload = json.dumps({'cards': cards, 'care': care}, ensure_ascii=False, separators=(',', ':'))
    tpl = io.open(os.path.join(HERE, '_pack-tpl.html'), encoding='utf-8').read()
    if '/*__DATA__*/null' not in tpl:
        raise SystemExit('❌ 模板缺 /*__DATA__*/null')
    # ⭐ 店里的包装纸：和拼图共用 `_puz-build.py` 那份（没有文件就注入空数组，页面自动隐藏整块）
    _puz = os.path.join(HERE, '_shop-data', 'puz-items.json')
    papers = '[]'
    if os.path.exists(_puz):
        papers = io.open(_puz, encoding='utf-8').read().strip() or '[]'

    html = (tpl.replace('/*__DATA__*/null', payload)
               .replace('/*__PAPERS__*/[]', papers))
    io.open(OUT, 'wb').write(html.encode('utf-8'))
    print('\n✓ 打包方法.html  %.0f KB（%d 张卡）' % (os.path.getsize(OUT) / 1024, len(cards)))


if __name__ == '__main__':
    main()
