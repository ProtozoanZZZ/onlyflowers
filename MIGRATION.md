# 账号迁移用 · 个人记忆文件

（仅记已确认事实；不含密钥。）

## 一、身份与背景

- 门店：只和花（花店），工作区做店里用的花艺工具。
- 数据来源：管家婆（商品、售价、配方、销售单）。
- GitHub：ProtozoanZZZ（显示名 AWY）；系统 Windows。
- 姓名、城市、职位：未记录。

## 二、工作偏好

- 学习功能不要"四选一"，要回忆式自评（2026-11-04 要求）。
- 要下线一切有赞云对接。
- 数据旧了必须自己说，旧价不能说成现价。
- 宁可少功能也不教错；验证不了写"—"。
- 做减法：不要就整段删，不留隐藏开关。
- 移动端优先；触控不小于 40px；320/390 不溢出。
- 交付要能直接发布，不留半成品。

## 三、当前在做的项目

- 只和花工具站：25 页静态站。进度：自包含版已上 GitHub Pages，体检通过。
- 商品数据：有赞云已下线，价格冻结于 2026-10-24；题库 727、花材 333、在售 631，只读。
- 云端功能（登录、头像、经验墙、图片共建、花力榜）无后端，静默降级。

## 四、常用工具与路径

（.workbuddy 均在 C:\Users\WY\ 下）

- 工作区：C:\Users\WY\WorkBuddy\2026-09-26-11-44-24
- 发布源 _pub/；GitHub 版 _gh/（仓库根）
- Python：.workbuddy\binaries\python\versions\current\python.exe
- Node：.workbuddy\binaries\node\versions\current\node.exe；NODE_PATH 指 …\node\workspace\node_modules
- 浏览器：playwright-core + C:\Program Files\Google\Chrome\Application\chrome.exe
- gh：C:\Users\WY\gh-cli\bin\gh.exe（登录态在 keyring）
- 脚本：_refresh.sh、_pub-sync.sh、_ship.sh、_gh-export.py、_ghcheck.cjs、_ghpath.cjs

## 五、近期跟进事项

- github.com:443 被代理挡（502），git push 不通；改用 GitHub API，恢复后 git reset --hard origin/main。
- 本地 git 与远端 hash 不同但内容一致。
- 价格要变只能替换 _shop-data/goods-snap.json，别改构建时间。
- 6 张原图本就 404，显示占位卡。
- 微信内置浏览器 403，二维码用系统相机扫。

## 六、需要新账号知道的关键约定

- 报价以门店小程序现价为准；站点价是 2026-10-24 快照。
- "抓价时间"取 goods-snap.json 的文件时间，换数据才变。
- 切花温区只适用鲜花；多肉、百合竹、包装纸、花器不套用。
- "选择商品"是未选款哨兵，不是商品，显示"（柜台还没选款）"。
- 按名字兜底只用于套餐，且不换图。
- 发布顺序：生成 → _pub-sync.sh → _ship.sh → 发 _pub/，别发工作区根。
- 称呼：未记录。

【本文件生成于 2026-12-06，来自账号 ProtozoanZZZ 的记忆】
