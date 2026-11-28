# 生成链快照（只和花）

这个目录是**站点是怎么做出来的**，不是站点本身。站点在上一层。

> ⚠️ 先说实话：这里**不是一份能独立跑起来的工程**。
> 它保留了「模板 + 生成器 + 数据」三样关键东西，你能看懂每个页面从哪来、数据长什么样、
> 改完该怎么重建；但完整重建还需要工作区里的其他页面源文件、测试脚本和已经下线的抓取器。
> 所以：**看 + 改数据 + 局部重建可以，从零 clone 一台新机器跑全套不行。**

## 一图流

```
_shop-data/goods-snap.json   ← 门店 631 款商品快照（2026-10-24，只读）
        │
        ├─ _instock-build.py  + _instock-tpl.html  → 在售图鉴.html + instock-index.json（查价索引）
        ├─ _game2-build.py    + _game2-html.py     → 题库 game-items.json（727 条）→ 小游戏.html
        ├─ _combo-build.py    + _combo-tpl.html    → 套餐配花.html
        ├─ _shop-build.py                          → 鲜花/绿植/套餐图鉴.html
        └─ _daily-build.py                         → 今日一题题池（写进 index.html）

花材：  _hua-build.py  + _hua-tpl.html            → 花材点名.html（333 种）
养护：  _care-build.py + _care-tpl.html           → 养护百科.html
速查：  _quick-build.py + _quick-tpl.html         → 养护速查.html（并把 care-flowers.json 写到根目录）
订单：  _orders-snap.py / _live-snap.py           → orders-snap.json / live-snap.json（大厅用）
到货：  _fresh-add.py → _fresh-build.py           → fresh-index.json（大厅「新货到了」）
```

## 重建顺序（顺序错了会被覆盖）

```bash
python _game2-build.py        # ① 题库（会重写 game-items.json）
python _clean-items.py        # ② 清洗（必须在①之后：有些款的价只有快照里有）
python _instock-build.py      # ③ 图鉴 + 查价索引（同一次生成，别手改 instock-index.json）
python _game2-html.py         # ④ 小游戏页
python _game-build.py         # ⑤ 识花训练
python _hua-build.py          # ⑥ 花材点名
python _daily-build.py        # ⑦ 今日一题（内嵌进 index.html）
python _fresh-build.py        # ⑧ 到货索引
bash  _pub-sync.sh            # ⑨ 同步到 ../（本仓库根）
python _gh-export.py          # ⑩ 重新本地化图片（已下过的图会跳过）
```

⚠️ **`_game2-build.py` 会重写 `game-items.json`** —— 任何改题库的步骤都必须排在它之后，
否则被冲掉（历史上踩过）。同理 `_instock-build.py` 生成 `instock-index.json`，
和 `在售图鉴.html` 必须同一次生成，手改索引会让查价和页面打架。

## 数据文件

| 文件 | 说明 |
|---|---|
| `_shop-data/goods-snap.json` | 631 款快照。**页面上的"抓价时间"取它的 mtime** —— 想让时间变新，只能真的换一份新数据，别去改构建时间 |
| `_shop-data/game-items.json` | 题库 727 条（款号 / 名 / 价 / 图 / 分类） |
| `_shop-data/game-combos.json` | 310 条套餐配方（独立于题库） |
| `_shop-data/combos.json` | 套餐成分原始数据 |
| `_shop-data/sales.json` / `snap.json` | 销量与商品原始抓取结果 |
| `_shop-data/flower-temp.json` | 花材温区（**只对切花有效**——多肉/百合竹≠玫瑰/百合，配错=教错） |

## 硬规矩（踩出来的，别推翻）

1. **教错比不做更糟**：没验证过的温区 / 价格 / 配方，宁可写「—」，不猜。
2. **数据旧了必须说出来**：≥3 天算旧、≥30 天写「自动同步已停用 · 报价以小程序为准」。
   任何显示价格的地方都要带这句话（图鉴 / 首页 / 后台 / 今日一题）。
3. **兜底不换图**：按款号精确命中才允许用快照图；按名字模糊命中的只用于套餐，
   而且不许换图（19 粉 ≠ 19 红）。
4. **别把旧数据说成现价**：`built` 是唯一的时效来源，前端只读不算。

## 没包含在这里的

- 已下线的有赞云对接（拉货/合并/凭据）：已从仓库移除，不在本快照里。
- 完整测试套件（40+ 个 `.cjs` 断言）：只带了 `_audit-all` / `_squeeze` / `_priceage` / `_stale` / `_data` 五个。
- 工作区里的临时诊断脚本、截图、备份：不带。
