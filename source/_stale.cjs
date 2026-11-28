/* 「价格不是实时的」提示
   ------------------------------------------------------------
   ⚠️ 数据旧了必须有迹象：店员拿一周前的价报给顾客，页面上却一切正常，
      这是**不会报错、只会赔钱**的那一类问题。
   ⚠️ 阈值 3 天；两页（在售图鉴 / 首页查价）用同一套 builtAge。
*/
const { chromium } = require('playwright-core');
const fs = require('fs'), path = require('path');
const EXEC = ['C:/Program Files/Google/Chrome/Application/chrome.exe'].find(p => fs.existsSync(p));
const U = f => 'file:///' + path.join(process.cwd(), f).replace(/\\/g, '/');
let bad = 0;
const ok = (c, m) => { console.log((c ? '  ✓ ' : '  ✗ ') + m); if (!c) bad++; };

/* 造一个"10 天前"的时间串（不写死日期，免得测试过期） */
const daysAgo = n => {
  const d = new Date(Date.now() - n * 86400000);
  const p = x => (x < 10 ? '0' : '') + x;
  return d.getFullYear() + '-' + p(d.getMonth() + 1) + '-' + p(d.getDate()) + ' 10:00';
};

(async () => {
  const b = await chromium.launch({ executablePath: EXEC, args: ['--no-sandbox', '--no-proxy-server'] });
  const p = await b.newPage({ viewport: { width: 390, height: 800 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true });
  const errs = [];
  p.on('pageerror', e => errs.push(String(e.message).slice(0, 80)));

  /* ── 在售图鉴 ── */
  await p.goto(U('在售图鉴.html'), { waitUntil: 'load' });
  await p.waitForTimeout(700);

  const fresh = await p.evaluate(() => ({
    disp: getComputedStyle(document.getElementById('stale')).display,
    built: DATA.meta && DATA.meta.built
  }));
  /* 2026-11-24 快照冻结：数据不再每天变新 ⇒ 不能写死"今天就不显示"。
     改成按真实天数判断：3 天以内不打扰；超过 3 天必须显示（否则过期也不会提醒）。 */
  const freshDays = await p.evaluate(d => builtAge(d), fresh.built);
  ok(freshDays != null && freshDays >= 3 ? fresh.disp === 'block' : fresh.disp === 'none',
    '按数据真实天数决定显示（built=' + fresh.built + '，' + freshDays + ' 天 ⇒ ' + fresh.disp + '）');

  const age = await p.evaluate(d => builtAge(d), daysAgo(10));
  ok(age === 10 || age === 9, 'builtAge 算得对（10 天前 → ' + age + '）');
  ok(await p.evaluate(() => builtAge('') === null), '空值返回 null（不硬编 0）');
  ok(await p.evaluate(() => builtAge('不是日期') === null), '乱码返回 null');

  const shown = await p.evaluate(d => {
    DATA.meta.built = d;
    paintStale();
    const el = document.getElementById('stale');
    return { disp: getComputedStyle(el).display, txt: el.innerText.replace(/\s+/g, ' ').trim() };
  }, daysAgo(10));
  ok(shown.disp === 'block', '数据是 10 天前 ⇒ 显示提示');
  ok(/天前/.test(shown.txt) && /核对/.test(shown.txt), '文案说清了：' + shown.txt);

  const back = await p.evaluate(() => {
    paintStale();   /* 恢复用：把 built 改回昨天 */
    DATA.meta.built = (function(){
      const d = new Date(Date.now() - 86400000), p = x => (x < 10 ? '0' : '') + x;
      return d.getFullYear() + '-' + p(d.getMonth() + 1) + '-' + p(d.getDate()) + ' 10:00';
    })();
    paintStale();
    return getComputedStyle(document.getElementById('stale')).display;
  });
  ok(back === 'none', '1 天前（没到 3 天）⇒ 不打扰');

  /* ── 首页查价 ── */
  await p.goto(U('index.html'), { waitUntil: 'load' });
  await p.waitForTimeout(900);
  const h0 = await p.evaluate(() => getComputedStyle(document.getElementById('qkStale')).display);
  ok(h0 === 'none', '首页默认不显示（数据是新的）');

  const h1 = await p.evaluate(d => {
    paintQkStale(d);
    const el = document.getElementById('qkStale');
    return { disp: getComputedStyle(el).display, txt: el.innerText.replace(/\s+/g, ' ').trim() };
  }, daysAgo(12));
  ok(h1.disp === 'block', '首页：数据 12 天前 ⇒ 显示提示');
  ok(/12 天前/.test(h1.txt), '写明了几天前：' + h1.txt);

  const h2 = await p.evaluate(() => { paintQkStale(''); return getComputedStyle(document.getElementById('qkStale')).display; });
  ok(h2 === 'none', '清空后自动收起（不会留个空盒子）');

  ok(errs.length === 0, '无 JS 报错' + (errs.length ? '：' + errs[0] : ''));
  console.log('\n' + (bad === 0 ? '数据新鲜度提示全绿 ✓' : bad + ' 项没过'));
  await b.close().catch(() => { });
  process.exit(bad === 0 ? 0 : 1);
})();
