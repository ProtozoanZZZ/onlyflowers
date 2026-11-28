/* 查"被挤扁"：①文字被省略号截断 ②可点元素窄得按不准
   ⚠️ 上一轮漏掉的就是这类 —— 只量高度和横滑，量不到"内容被裁"。
*/
const { chromium } = require('playwright-core');
const fs = require('fs'), path = require('path');
const EXEC = ['C:/Program Files/Google/Chrome/Application/chrome.exe'].find(p => fs.existsSync(p));
const PAGES = ['index.html','花店漫游.html','养护百科.html','养护速查.html','打包方法.html',
  '视频学习.html','裁纸练习.html','在售图鉴.html','鲜花图鉴.html','绿植图鉴.html','套餐图鉴.html',
  '套餐配花.html','小游戏.html','经验.html','图片共建.html','管理后台.html','积分商城.html'];

(async () => {
  const b = await chromium.launch({ executablePath: EXEC, args: ['--no-sandbox', '--no-proxy-server'] });
  const VW = +(process.env.VW || 390);
  let totalCut = 0, totalNarrow = 0;
  for (const f of PAGES) {
    const p = await b.newPage({ viewport: { width: VW, height: 780 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true });
    p.setDefaultTimeout(9000);
    await p.goto('file:///' + path.join(process.cwd(), f).replace(/\\/g, '/'), { waitUntil: 'load' }).catch(() => { });
    await p.waitForTimeout(900);
    const r = await p.evaluate(() => {
      const cut = [], narrow = [];
      document.querySelectorAll('body *').forEach(el => {
        const cs = getComputedStyle(el);
        if (cs.display === 'none' || cs.visibility === 'hidden' || +cs.opacity === 0) return;
        const rc = el.getBoundingClientRect();
        if (rc.width <= 0 || rc.height <= 0) return;
        // ① 自己的文字被裁（只看有直接文本的元素，避免父节点重复报）
        const own = [...el.childNodes].some(n => n.nodeType === 3 && n.textContent.trim().length > 1);
        const clipped = (cs.overflow !== 'visible' || cs.textOverflow === 'ellipsis');
        /* ⭐ -webkit-line-clamp 元素豁免横向判定：CJK 禁则（行尾括号悬挂）会让
           scrollWidth 虚高 5~8px（视觉上文字其实全可见）——真裁切是竖向的行数问题，
           由 line-clamp 行数控制，横向 scrollWidth 语义失真（11-16 实测假阳性）。 */
        const isClamp = +cs.webkitLineClamp > 0;
        if (own && clipped && !isClamp && el.scrollWidth > el.clientWidth + 2) {
          cut.push(el.tagName.toLowerCase() + '.' + (el.className || '').toString().split(' ')[0]
            + ' «' + el.textContent.trim().slice(0, 12) + '» ' + el.clientWidth + '/' + el.scrollWidth);
        }
        // ② 可点元素太窄（高够了但宽度不够按）
        if (/^(BUTTON|A)$/.test(el.tagName) && rc.height >= 30 && rc.width < 40) {
          narrow.push(el.tagName.toLowerCase() + ' ' + Math.round(rc.width) + 'x' + Math.round(rc.height)
            + ' «' + el.textContent.trim().slice(0, 10) + '»');
        }
      });
      return { cut: cut.slice(0, 6), cutN: cut.length, narrow: narrow.slice(0, 5), narrowN: narrow.length };
    });
    totalCut += r.cutN; totalNarrow += r.narrowN;
    const flag = (r.cutN || r.narrowN) ? '  ' : '  ';
    console.log(flag + f.padEnd(16) + ' 截断 ' + String(r.cutN).padStart(2) + ' ｜ 过窄 ' + String(r.narrowN).padStart(2));
    r.cut.forEach(x => console.log('        断 ' + x));
    r.narrow.forEach(x => console.log('        窄 ' + x));
    await p.close();
  }
  console.log('\n' + VW + 'px 合计：截断 ' + totalCut + ' 处 ｜ 过窄 ' + totalNarrow + ' 处');
  await b.close().catch(() => { }); process.exit(0);
})();
