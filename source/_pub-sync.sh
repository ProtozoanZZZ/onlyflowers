#!/usr/bin/env bash
# 把根目录的页面同步到 `_pub/`（= 线上发布源），然后重新发布。
# ------------------------------------------------------------
# ⚠️ 为什么要这个脚本：**线上发布的是 `_pub/` 目录，不是你正在编辑的文件**。
#    改了根目录的 `识花训练.html` 却忘了拷过去就发布 ⇒ 线上还是旧的
#    （这个坑很隐蔽：本地打开是对的，线上打开是旧的）。
#
# 用法：
#   bash _pub-sync.sh          # 只同步（不发布）
#   bash _pub-sync.sh deploy   # 同步 + 提示去发布
set -e
cd "$(dirname "$0")"

FILES=(
  index.html
  积分商城.html
  鲜花图鉴.html
  绿植图鉴.html
  套餐图鉴.html
  在售图鉴.html
  instock-index.json
  # ⚠️ fresh-index.json 也不在这里：`_fresh-build.py` 直接写 `_pub/`
  #    （根目录那份只在本地测试时临时用，列在这儿每次都会报"缺文件"）。
  # ⚠️ orders-snap.json 同理：`_orders-snap.py` 直接写 `_pub/`（拉取失败要保留旧文件）。
  guides-snap.json
  live-snap.json
  newin.json
  care-flowers.json
  花店漫游.html
  养护百科.html
  养护速查.html
  打包方法.html
  视频学习.html
  裁纸练习.html
  套餐配花.html
  小游戏.html
  图片共建.html
  管理后台.html
  经验.html
  学习档案.html
  识花训练.html
  新人指南.html
  教学关卡.html
  店铺.html
  大厅.html
  柜台问答.html
  花材点名.html
)

# ⭐ 角色立绘（index.html 的"创建角色"要用）—— 别忘了带上
mkdir -p _pub/chars
if [ -d chars ]; then cp -f chars/*.webp _pub/chars/ 2>/dev/null || true; fi
# ⚠️⚠️ 2026-10-18：**云 SDK 也要拷**（`chars/wbcloud.js`，70KB）。
#   原来这里只拷 `*.webp`，SDK 放在 chars/ 下会被漏掉 ⇒ 线上 404 ⇒ 登录/传图/视频全挂。
#   踩过：CDN 挂了之后把 SDK 落本地，结果同步脚本没带上，线上照样坏。
if [ -f chars/wbcloud.js ]; then cp -f chars/wbcloud.js _pub/chars/ 2>/dev/null || true; fi

mkdir -p _pub
for f in "${FILES[@]}"; do
  if [ -f "$f" ]; then cp -f "$f" _pub/; else echo "  ⚠️ 缺文件：$f"; fi
done

echo "已同步到 _pub/："
ls -1 _pub/ | sed 's/^/    /'
echo
echo "共 $(ls -1 _pub/ | wc -l) 个文件 / $(du -sh _pub/ | cut -f1)"
if [ "$1" = "deploy" ]; then
  echo
  echo "▶ 下一步：发布 _pub/ 这个目录（用发布能力，不要直接发根目录 —— 根目录有 _shots/ _shop-data/ 等一堆临时文件）"
fi
