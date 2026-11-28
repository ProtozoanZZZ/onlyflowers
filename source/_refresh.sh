#!/usr/bin/env bash
# 一条命令刷新全站商品数据
# ------------------------------------------------------------
# 2026-11-24：**一切与有赞云对接的服务已下线**（用户要求）——
#   拉取脚本、凭据、浏览器登录态全部移出仓库（归档在 `_retired/`）。
#   ⇒ 商品/价格来自 `_shop-data/goods-snap.json`，那是 **2026-10-24 的最后一份快照**，
#     只读、不会自己更新。所以本脚本现在**全程离线**：不联网、不会让数据变新。
#   ⇒ 想让价格变新，只能手工把新的商品清单放进 `goods-snap.json`（mtime 变了，
#     页面上的"抓价时间"就会跟着变 —— 那是唯一的时间来源，别去改构建时间）。
#
# 为什么顺序不能错：
#   · `_game2-build.py` 会**重写** game-items.json —— 任何改题库的步骤都要排在它后面，
#     否则被冲掉（历史上踩过：合并完价格还没来得及生成页面就被覆盖）。
#   · `_clean-items.py` 必须在题库建好之后：有些款的价只有快照里有，早筛会误删。
#
# 用法： bash _refresh.sh            # 全跑（重建 → 自检）
#        bash _refresh.sh --no-pull  # 兼容旧习惯，参数已无作用
set -e
cd "$(dirname "$0")"
PY="C:/Users/WY/.workbuddy/binaries/python/versions/3.13.12/python.exe"
NODE="C:/Users/WY/.workbuddy/binaries/node/versions/22.22.2-6/node.exe"
export NODE_PATH="C:/Users/WY/.workbuddy/binaries/node/workspace/node_modules"

step() { printf '\n\033[1m▸ %s\033[0m\n' "$1"; }

step "① 用管家婆 + 冻结快照重建题库"
"$PY" _game2-build.py | tail -3

step "② 收尾清理（占位价套餐 / 跨来源重复）"
# ⚠️ 必须在题库建好**之后**：有些款的价只来自快照，早筛会误删。
"$PY" _clean-items.py --apply | tail -6

step "③ 重建在售图鉴 + 查价索引"
"$PY" _instock-build.py | tail -2

step "④ 渲染小游戏"
"$PY" _puz-build.py | head -2
"$PY" _game2-html.py | tail -2
# ⭐ 到货登记 → 大厅的「新货到了」（_fresh-add.py 登记的）
"$PY" _fresh-build.py | tail -1

step "⑤ 渲染识花训练（读 _learn-tpl.html）"
"$PY" _game-build.py | tail -2
# ⭐ 花材点名（271 种全录，回忆式）
"$PY" _hua-build.py | tail -1

step "⑥ 重建今日一题（题库跟着数据走，否则新货永远考不到）"
# ⚠️ 必须放在 `_clean-items` **之后**：它读的是清洗后的题库。
#    上一次漏了这一步，10-24 建的题库里 5 个最新款一个都没有。
"$PY" _daily-build.py | tail -2
# ⭐ 本周热卖快照（真实订单聚合，拉取失败保留旧文件）
"$PY" _orders-snap.py | tail -1
# ⭐ 制作规范快照（photos-api guides，店里审核通过的）
"$PY" _guides-snap.py | tail -1
"$PY" _live-snap.py | tail -1

# ⑥.9 统一底部导航（builder 重建会抹掉，注入器幂等补回）
"$PY" _nav-build.py | tail -1
"$PY" _mini-build.py | tail -1   # 弹窗候选图缩略图（图片换了要跟着重建）

step "⑦ 自检"
for t in _data.cjs _gamecount.cjs _puz.cjs _pack.cjs _credit.cjs _ach.cjs _home.cjs _profile.cjs _party.cjs _partydouble.cjs _partytypes.cjs _partyach.cjs _imgdec.cjs _kind.cjs _priceage.cjs _math.cjs _dailycheck.cjs _consist.cjs _orders.cjs _introtext.cjs _challenge.cjs _upload.cjs _deeplink.cjs _backpos.cjs _hero.cjs _levels.cjs _shopsys.cjs _flow.cjs _wall.cjs _review.cjs _review2.cjs _review3.cjs _review4.cjs _wrongbook.cjs _lobby.cjs _counter.cjs _hua.cjs _freshadd.cjs _skeet.cjs _learnloop.cjs _caregame.cjs _cash.cjs _temp.cjs _quick.cjs _drillimg.cjs _ownimg.cjs _smoke15.cjs _gamefunc.cjs _cut2.cjs _freshcheck.cjs _counterplay.cjs _perf.cjs _journey.cjs _share.cjs; do
  printf '  %-14s ' "$t"
  "$NODE" "$t" 2>&1 | tail -1
done

step "⑧ 全站体检"
"$NODE" _audit-all.cjs 2>&1 | tail -4

printf '\n\033[1m✓ 数据已刷新。要发布再跑：bash _ship.sh 然后 deploy\033[0m\n'
