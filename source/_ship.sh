#!/usr/bin/env bash
# 发布前一键自检：同步 → 校验 _pub 里文件齐不齐 → 390/320 体检 → 查"被挤扁"
# ------------------------------------------------------------
# ⚠️ 为什么要有这个脚本：
#   今天踩过两次「改完以为发了，其实没发/发坏了」——
#   ① 新页面忘了加进 `_pub-sync.sh` 的清单（同步后 `_pub/` 里根本没有）
#   ② 发布前只量了高度、没量宽度，4 个分组被挤成 4 列还"体检通过"
#   ⇒ 凡是"我认为应该没问题"的检查都不算，**必须让脚本给出通过/不通过**。
#
# 用法：
#   bash _ship.sh          # 跑完给结论（不发布）
#   通过后再用发布工具发布。
set -u
cd "$(dirname "$0")"

NODE="C:/Users/WY/.workbuddy/binaries/node/versions/22.22.2-6/node.exe"
export NODE_PATH="C:/Users/WY/.workbuddy/binaries/node/workspace/node_modules"

echo "① 同步到 _pub/"
bash _pub-sync.sh > /tmp/_ship_sync.log 2>&1
rc=$?
tail -2 /tmp/_ship_sync.log
if [ $rc -ne 0 ]; then echo "✗ 同步失败，先看 /tmp/_ship_sync.log"; exit 1; fi

echo
echo "② 核对 _pub 里的页面（防『清单漏加』）"
missing=0
for f in *.html; do
  case "$f" in _*|flower-craft-studio.html|花艺小镇.html|只和花-整体演示-播放.html|二月天-包法拆解.html) continue;; esac
  if [ ! -f "_pub/$f" ]; then echo "  ✗ _pub 里缺：$f"; missing=1; fi
done
if [ $missing -eq 1 ]; then echo "  ⇒ 把他们加进 _pub-sync.sh 的 FILES 再跑"; else echo "  OK 所有上线页面都在 _pub 里"; fi

echo
echo "③ 体检 390 / 320"
fail=0
for W in 390 320; do
  VW=$W "$NODE" _audit-all.cjs > "/tmp/_ship_$W.log" 2>&1
  if [ $? -eq 0 ]; then echo "  OK  ${W}px"; else echo "  ✗   ${W}px 有问题："; grep -E "^  !!" "/tmp/_ship_$W.log" | head -5; fail=1; fi
done

echo
echo "④ 查『被挤扁』（截断 / 过窄）"
VW=320 "$NODE" _squeeze.cjs > /tmp/_ship_sq.log 2>&1
if grep -q "截断 0 处 ｜ 过窄 0 处" /tmp/_ship_sq.log; then echo "  OK  320px 无截断、无过窄"; else echo "  ✗   有被挤扁的元素："; grep -E "断 |窄 " /tmp/_ship_sq.log | head -5; fail=1; fi

echo
echo "──────────────────────────────"
if [ $missing -eq 1 ] || [ $fail -eq 1 ]; then
  echo "结论：**先别发布**（上面标 ✗ 的先修）"
  exit 1
fi
echo "结论：可以发布 ✓"
exit 0
