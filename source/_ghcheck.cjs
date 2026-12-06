/* GitHub 版（_gh）自包含体检
   ------------------------------------------------------------
   为什么单独一套：线上版允许外链图床和云服务，GitHub 版要能**断网也像样**。
   ① 每页在**屏蔽全部外网**的情况下仍能打开、无 JS 报错、有内容
   ② 没有裂图（有 src 但 naturalWidth === 0）—— ⚠️ 空 src 不算，页面上很多
      `<img id="meImg" alt="">` 是登录后才有地址的占位，别把它判成裂图
   ③ 图片/脚本/样式/字体 **零外链**（云数据接口单独归类：GitHub 版没有后端，属已知不可用）
   ④ 320 / 390 都没有横向溢出
   ⑤ 自有资源零 404；`.nojekyll` / `404.html` 在
   用法：node _ghcheck.cjs  [-v]
*/
const { chromium } = require('playwright-core');
const { spawn } = require('child_process');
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

const EXEC = ['C:/Program Files/Google/Chrome/Application/chrome.exe'].find(p => fs.existsSync(p));
const ROOT = path.join(process.cwd(), '_gh');
const PORT = 8600 + Math.floor(Math.random() * 300);
const BASE = 'http://127.0.0.1:' + PORT;
const VERBOSE = process.argv.includes('-v');
let bad = 0, warn = 0;
const ok = (c, m) => { console.log((c ? '  ✓ ' : '  ✗ ') + m); if (!c) bad++; };
const note = m => { console.log('  · ' + m); warn++; };

/* 跳转页（meta refresh）单独处理：goto 之后量到的是跳过去的那个页面，
   拿它当本页指标会同时冤枉两页（实测 星图.html 曾报 +467px，其实是 大厅）。 */
const ALL = fs.readdirSync(ROOT).filter(f => f.endsWith('.html'));
const REDIR = [], PAGES = [];
for (const f of ALL) {
  const s = fs.readFileSync(path.join(ROOT, f), 'utf8').slice(0, 4000);
  (/http-equiv=["']?refresh/i.test(s) ? REDIR : PAGES).push(f);
}

const isAsset = u => /\.(png|jpe?g|webp|gif|svg|avif|ico|css|js|mjs|woff2?|ttf|otf|mp4|webm|json)(\?|$)/i.test(u)
  || /\/(img|chars)\//.test(u);

const srv = spawn(PY,
  ['-m', 'http.server', String(PORT), '--bind', '127.0.0.1'],
  { cwd: ROOT, stdio: 'ignore' });

(async () => {
  await new Promise(r => setTimeout(r, 1500));
  const b = await chromium.launch({ executablePath: EXEC, args: ['--no-sandbox', '--no-proxy-server'] });

  const extAsset = new Map();   // url -> 页面
  const extCloud = new Set();
  const bad404 = [];

  for (const width of [390, 320]) {
    const ctx = await b.newContext({ viewport: { width, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true });
    let cur = '';
    /* ⚠️ 把一切非本机请求掐掉：这才是"图床/云服务都没了"的真实处境 */
    await ctx.route('**/*', route => {
      const u = route.request().url().split('?')[0];
      if (u.startsWith(BASE) || /^(data|blob):/.test(u)) return route.continue();
      if (/\/\.cloud\/|workbuddy\.cn|workbuddy\.host/.test(u)) extCloud.add(u);
      else extAsset.set(u, cur);
      return route.abort();
    });
    const p = await ctx.newPage();
    const errs = [];
    p.on('pageerror', e => errs.push(cur + ' → ' + String(e.message).slice(0, 80)));
    p.on('response', r => {
      if (r.status() >= 400 && r.url().startsWith(BASE)) {
        const rel = decodeURIComponent(r.url().replace(BASE, ''));
        if (!bad404.includes(rel)) bad404.push(rel);
      }
    });

    for (const f of PAGES) {
      cur = f;
      await p.goto(BASE + '/' + encodeURIComponent(f), { waitUntil: 'load', timeout: 30000 });
      await p.waitForTimeout(width === 390 ? 800 : 300);
      const r = await p.evaluate(() => {
        const imgs = [...document.images];
        const broken = imgs.filter(i => {
          const src = (i.getAttribute('src') || '').trim();
          if (!src || src === 'about:blank') return false;   // 占位图，地址是登录后才填的
          return i.complete && i.naturalWidth === 0;
        }).map(i => i.getAttribute('src').slice(-40));
        const de = document.documentElement, cw = de.clientWidth;
        /* 逐元素找"右边界越界且祖先不裁剪"的最外层，比只看 scrollWidth 更能指认元凶 */
        let guilt = '';
        for (const el of document.querySelectorAll('body *')) {
          const cs = getComputedStyle(el);
          if (cs.position === 'fixed') continue;
          const rr = el.getBoundingClientRect();
          if (rr.width > cw + 1 && cs.overflowX === 'visible') {
            guilt = el.tagName.toLowerCase() + (el.className ? '.' + String(el.className).split(' ')[0] : '')
              + ' ' + Math.round(rr.width) + 'px';
            break;
          }
        }
        return {
          n: imgs.length, broken: broken.slice(0, 3), nbroken: broken.length,
          over: Math.max(0, de.scrollWidth - cw), guilt,
          text: document.body ? document.body.innerText.trim().length : 0
        };
      });
      if (width === 390) {
        ok(r.text > 30, f + ' 有内容（' + r.text + ' 字）');
        ok(r.nbroken === 0, f + ' 无裂图（' + r.n + ' 图）' + (r.nbroken ? '：' + r.broken.join(' , ') : ''));
      }
      ok(r.over <= 1, f + ' ' + width + 'px 无横向溢出（+' + r.over + 'px）' + (r.over > 1 && r.guilt ? ' ← ' + r.guilt : ''));
    }
    ok(errs.length === 0, width + 'px 无 JS 报错' + (errs.length ? '（' + errs.length + '）' + errs[0] : ''));
    if (VERBOSE && errs.length) errs.slice(1, 8).forEach(e => note(e));
    await ctx.close();
  }

  ok(bad404.length === 0, '自有资源 404：' + (bad404.length ? bad404.slice(0, 4).join(' | ') : '无 ✓'));

  const a = [...extAsset.keys()];
  ok(a.length === 0, '外链资源（图/脚本/样式）：' + (a.length ? a.slice(0, 4).join(' , ') : '0 个 ✓'));
  if (a.length) {
    const byPage = {};
    for (const [u, pg] of extAsset) (byPage[pg] = byPage[pg] || []).push(u);
    Object.keys(byPage).slice(0, 6).forEach(pg => note(pg + ' 引用外链 ' + byPage[pg].length + ' 个：' + byPage[pg][0]));
  }

  /* 云接口：GitHub 版**没有后端**，这些请求必然失败。不算错，但必须说清楚是哪些页。 */
  if (extCloud.size) {
    const kinds = { '数据库/接口': 0, 'oauth': 0 };
    for (const u of extCloud) (/oauth/.test(u) ? kinds['oauth']++ : kinds['数据库/接口']++);
    note('云端接口引用 ' + extCloud.size + ' 个（GitHub 版无后端 ⇒ 登录/上传/经验墙/花力榜 不可用）：'
      + Object.keys(kinds).map(k => k + ' ' + kinds[k]).join(' · '));
  } else ok(true, '云端接口引用：0 个');

  ok(fs.existsSync(path.join(ROOT, '.nojekyll')), '.nojekyll 在（GitHub Pages 不跑 Jekyll）');
  ok(fs.existsSync(path.join(ROOT, '404.html')), '404.html 在');
  if (REDIR.length) note('跳转页不参与体检：' + REDIR.join(' , '));

  const imgN = fs.readdirSync(path.join(ROOT, 'img')).filter(f => /\.(jpg|jpeg|png|webp|svg)$/i.test(f)).length;
  note('本地图片 ' + imgN + ' 张（img/ 根目录）+ img/y/ 前缀码图（' + PAGES.length + ' 页参与体检）');

  console.log('\n' + (bad === 0 ? 'GitHub 版自包含体检通过 ✓' : bad + ' 项没过') + (warn ? '（' + warn + ' 条提示）' : ''));
  await b.close().catch(() => { });
  try { srv.kill(); } catch (e) { }
  process.exit(bad === 0 ? 0 : 1);
})();
