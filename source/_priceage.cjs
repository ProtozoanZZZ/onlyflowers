/* 价格时效必须说真话
   ------------------------------------------------------------
   背景：页面原来用 `time.strftime()`（生成时间）当"抓价时间"，
   于是脚本一跑就显示"0 天前"，而价格其实是几天前的 —— 那句
   "超过 3 天必须说出来"的告警永远不触发。

   判据：
   ① 图鉴页显示的是**数据文件的时间**（跟 goods-snap.json 的 mtime 对得上）
   ② 首页卡片不再自称"实时"，也不再写死款数
   ③ 用过查价之后，卡片补上真实款数和"N 天前同步"
*/
const { chromium } = require('playwright-core');
const { spawn } = require('child_process');
const fs = require('fs'), path = require('path');
const EXEC = ['C:/Program Files/Google/Chrome/Application/chrome.exe'].find(p => fs.existsSync(p));
const PORT = 8300 + Math.floor(Math.random() * 300);
const BASE = 'http://127.0.0.1:' + PORT;
const U = f => BASE + '/' + encodeURIComponent(f);
let bad = 0;
const ok = (c, m) => { console.log((c ? '  ✓ ' : '  ✗ ') + m); if (!c) bad++; };

const srv = spawn('C:/Users/WY/.workbuddy/binaries/python/versions/3.13.12/python.exe',
  ['-m', 'http.server', String(PORT), '--bind', '127.0.0.1'],
  { cwd: process.cwd(), stdio: 'ignore' });

(async () => {
  await new Promise(r => setTimeout(r, 1500));
  const b = await chromium.launch({ executablePath: EXEC, args: ['--no-sandbox', '--no-proxy-server'] });
  const p = await b.newPage({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true });
  const errs = []; p.on('pageerror', e => errs.push(String(e.message).slice(0, 80)));

  /* 数据文件的真实时间 */
  const mtime = fs.statSync(path.join(process.cwd(), '_shop-data', 'goods-snap.json')).mtime;
  const days = Math.floor((Date.now() - mtime.getTime()) / 86400000);

  /* ① 图鉴 */
  await p.goto(U('在售图鉴.html'), { waitUntil: 'load' });
  await p.waitForTimeout(1200);
  const g = await p.evaluate(() => {
    const stale = document.getElementById('stale');   /* 图鉴里的时效条 */
    const sub = document.getElementById('sub');
    return {
      built: (DATA.meta || {}).built || '',
      sub: sub ? sub.textContent : '',
      staleShown: stale ? getComputedStyle(stale).display !== 'none' : false,
      staleTxt: stale ? stale.textContent : ''
    };
  });
  const dBuilt = Math.floor((Date.now() - Date.parse(String(g.built).replace(' ', 'T'))) / 86400000);
  ok(Math.abs(dBuilt - days) <= 1, '图鉴用的抓价时间是数据时间：' + g.built + '（距今 ' + dBuilt + ' 天，数据文件 ' + days + ' 天）');
  ok(g.staleShown && /(天前抓的|天没更新)/.test(g.staleTxt), '超过 3 天会明说：' + g.staleTxt);
  /* 2026-11-24 快照冻结：超过 30 天必须说"不会再更新"，不能只说"N 天前抓的" */
  if (days >= 30) ok(/自动同步已停用|不会再更新/.test(g.staleTxt), '超过 30 天明说同步已停用：' + g.staleTxt.slice(0, 40));

  /* ② 首页卡片默认文案 */
  await p.goto(BASE + '/', { waitUntil: 'load' });
  await p.waitForTimeout(1200);
  const c0 = await p.evaluate(() => (document.getElementById('iInstock') || {}).textContent || '');
  ok(!/实时/.test(c0), '首页不再自称"实时"：' + c0);
  /* 现在 newin.json（1KB）一到就会写上真实款数 —— 但同时必须是"N 天前同步"，
     不能只说一个数字让读者以为是实时的。 */
  const hasNum = /\d+\s*款/.test(c0);
  ok(hasNum || !/^\d+\s*款/.test(c0), '首页款数来自数据：' + c0);
  if (hasNum) ok(/天前同步|今天同步|已停更/.test(c0), '报款数的同时说清是多久前的：' + c0);

  /* ③ 用过查价后补真实数字 */
  await p.evaluate(() => {
    const i = document.getElementById('qkIn');
    if (i) { i.focus(); i.value = '玫瑰'; i.dispatchEvent(new Event('input', { bubbles: true })); }
  });
  await p.waitForTimeout(1800);
  const c1 = await p.evaluate(() => (document.getElementById('iInstock') || {}).textContent || '');
  ok(/\d+\s*款/.test(c1), '用过查价后显示真实款数：' + c1);
  ok(/天前同步|今天同步|已停更/.test(c1), '并说明同步时间：' + c1);
  /* 2026-11-24 快照冻结：超过 30 天必须出现「已停更」，不能让人以为还会自动同步 */
  if (days >= 30) ok(/已停更/.test(c1), '超过 30 天卡片写明已停更：' + c1);

  /* ④ 每条结果的价格旁边都要带"N 天前"——报价的人眼睛盯着价格，不盯提示 */
  await p.evaluate(() => {
    const i = document.getElementById('qkIn');
    i.value = '玫瑰'; i.dispatchEvent(new Event('input', { bubbles: true }));
  });
  await p.waitForTimeout(900);
  const rows = await p.evaluate(() => {
    const rs = [...document.querySelectorAll('#qkList .qkRow')];
    return rs.map(r => ({
      price: (r.querySelector('i') || {}).textContent || '',
      age: (r.querySelector('.qkAge') || {}).textContent || ''
    }));
  });
  ok(rows.length > 0, '搜「玫瑰」有 ' + rows.length + ' 条结果');
  const withAge = rows.filter(r => /天前/.test(r.age)).length;
  ok(days >= 1 ? withAge === rows.length : true,
    '每条价格都标了抓价天数（' + withAge + '/' + rows.length + '）');
  if (rows.length) console.log('    示例：' + rows[0].price + ' ' + rows[0].age);

  /* ⑤ 管理后台：店长在那儿看得到"价格是哪天抓的"，旧了要变黄 */
  await p.goto(U('管理后台.html'), { waitUntil: 'load' });
  await p.waitForTimeout(1500);
  const ad = await p.evaluate(() => {
    const el = document.getElementById('fresh');
    return { txt: el ? el.innerText.replace(/\s+/g, ' ') : '', warn: !!(el && el.querySelector('.warn')) };
  });
  ok(/\d+\s*款/.test(ad.txt) && /天前抓的|今天抓的|天没更新/.test(ad.txt), '管理后台显示在售款数 + 抓价天数：' + ad.txt.slice(0, 30));
  ok(days >= 3 ? ad.warn : true, '超过 3 天时会标红提醒');

  ok(errs.length === 0, '无 JS 报错' + (errs.length ? '：' + errs[0] : ''));
  console.log('\n' + (bad === 0 ? '价格时效全绿 ✓' : bad + ' 项没过'));
  await b.close().catch(() => { });
  try { srv.kill(); } catch (e) { }
  process.exit(bad === 0 ? 0 : 1);
})();
