/* 子路径体检：模拟 GitHub Pages 的 `https://<user>.github.io/<repo>/` 部署
   ------------------------------------------------------------
   为什么单拎出来：`_ghcheck.cjs` 是把 `_gh/` 当站点根目录服务的（`/index.html`），
   但 GitHub Pages 一定带一层子路径（`/onlyflowers/index.html`）。凡是写成绝对路径
   （`/img/x.jpg`、`/api`）的地方，根目录体检全绿、上线照样 404。
   做法：在 `_ghtest/onlyflowers` 建一个目录联接（junction）指向 `_gh`，从 `_ghtest` 起服务。

   用法：node _ghpath.cjs
*/
const { chromium } = require('playwright-core');
const { spawn, spawnSync } = require('child_process');
const fs = require('fs'), path = require('path');

/* ⚠️ 解释器/浏览器路径别写死版本号：WorkBuddy 升级后 `versions/22.22.2-6` 这种目录会消失，
   脚本就报 "No such file or directory"（2026-12-06 实测踩过）。这里按「先找候选，再退回 PATH」。 */
function pickPy() {
  const cands = [
    'C:/Users/WY/.workbuddy/binaries/python/versions/current/python.exe',
    'C:/Users/WY/.workbuddy/binaries/python/versions/3.13.12/python.exe',
    'C:/Users/WY/.workbuddy/binaries/python/versions/3.13.14/python.exe',
  ];
  for (const c of cands) if (fs.existsSync(c)) return c;
  return 'python';
}
const PY = pickPy();

const W = process.cwd();
const GH = path.join(W, '_gh');
const T = path.join(W, '_ghtest');
const LINK = path.join(T, 'onlyflowers');
const SLUG = 'onlyflowers';
const PORT = 8200 + Math.floor(Math.random() * 300);
const BASE = 'http://127.0.0.1:' + PORT + '/' + SLUG + '/';
const PAGES = ['index.html', '大厅.html', '在售图鉴.html', '小游戏.html', '花材点名.html',
  '养护速查.html', '识花训练.html', '学习档案.html', '新人指南.html', '管理后台.html'];

if (!fs.existsSync(GH)) { console.error('❌ 没有 _gh/ —— 先跑 python _gh-export.py'); process.exit(1); }
fs.mkdirSync(T, { recursive: true });
if (!fs.existsSync(LINK)) {
  spawnSync('cmd', ['/c', 'mklink', '/J', LINK, GH], { stdio: 'ignore' });
}
if (!fs.existsSync(LINK)) { console.error('❌ 建不了目录联接：' + LINK); process.exit(1); }

const srv = spawn(PY,
  ['-m', 'http.server', String(PORT), '--bind', '127.0.0.1'], { cwd: T, stdio: 'ignore' });

(async () => {
  await new Promise(r => setTimeout(r, 1200));
  const b = await chromium.launch({
    executablePath: 'C:/Program Files/Google/Chrome/Application/chrome.exe',
    args: ['--no-sandbox', '--no-proxy-server']
  });
  const ctx = await b.newContext({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true });
  const bad = [];
  await ctx.route('**/*', r => {
    const u = r.request().url();
    if (u.startsWith(BASE) || /^(data|blob):/.test(u)) return r.continue();
    /* 云端接口本来就没后端，给它一个 404 让它快速失败，不算子路径问题 */
    if (/\/\.cloud\/|workbuddy\.(cn|host)/.test(u)) return r.fulfill({ status: 404, body: '' });
    bad.push('外链 ' + u);
    return r.abort();
  });
  const p = await ctx.newPage();
  p.on('response', r => {
    const u = r.url();
    if (r.status() >= 400 && u.startsWith(BASE)) bad.push(r.status() + ' ' + u.replace(BASE, ''));
  });

  let n = 0;
  for (const f of PAGES) {
    await p.goto(BASE + f, { waitUntil: 'load', timeout: 30000 });
    await p.waitForTimeout(900);
    const r = await p.evaluate(() => ({
      t: document.body.innerText.trim().length,
      br: [...document.images].filter(i => (i.getAttribute('src') || '').trim() && i.complete && i.naturalWidth === 0).length,
      sw: document.documentElement.scrollWidth - document.documentElement.clientWidth
    }));
    const okrow = r.t > 30 && r.br === 0 && r.sw <= 1;
    if (!okrow) n++;
    console.log((okrow ? '  ✓ ' : '  ✗ ') + f.padEnd(16) + ' 文本 ' + String(r.t).padStart(5)
      + ' 字 ｜ 裂图 ' + r.br + ' ｜ 溢出 +' + r.sw);
  }

  const uniq = [...new Set(bad)];
  console.log(uniq.length ? '  ✗ ' + uniq.length + ' 个 404/外链：' + uniq.slice(0, 8).join(' | ')
    : '  ✓ 子路径下无 404、无外链');
  if (uniq.length) n += uniq.length;

  console.log('\n' + (n === 0 ? '子路径部署体检通过 ✓' : n + ' 项没过'));
  await b.close().catch(() => { });
  try { srv.kill(); } catch (e) { }
  process.exit(n === 0 ? 0 : 1);
})();
