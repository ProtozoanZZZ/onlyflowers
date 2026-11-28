/* 全站体检：20 个页面 × 4 项硬指标
   ⚠️ 只量"客观能证伪"的东西，不量"好不好看"：
      ① 打不开 / JS 报错          ② 横向溢出（手机上左右晃）
      ③ 触控目标 < 40px（点三次中一次）  ④ 404（资源缺了）
   ⚠️ 两类别排除掉（否则全是假红）：
      · `overflow-x:auto` 的横滚条（tab 栏、筛选条 —— 它本来就能滑）
      · 含 <img> 的容器（object-fit:cover 本来就该"图比框大"）
*/
const { chromium } = require('playwright-core');
const fs = require('fs'), path = require('path');
const EXEC = ['C:/Program Files/Google/Chrome/Application/chrome.exe'].find(p => fs.existsSync(p));

const PAGES = process.env.PAGES ? process.env.PAGES.split(',')
  : ['index.html','新人指南.html','花店漫游.html','养护百科.html','养护速查.html','打包方法.html',
  '视频学习.html','裁纸练习.html','在售图鉴.html','鲜花图鉴.html','绿植图鉴.html','套餐图鉴.html',
  '套餐配花.html','小游戏.html','识花训练.html','教学关卡.html','店铺.html','大厅.html','柜台问答.html',
'花材点名.html','学习档案.html','经验.html','图片共建.html',
  '管理后台.html','积分商城.html'];

(async () => {
  const b = await chromium.launch({ executablePath: EXEC, args: ['--no-sandbox'] });
  const rows = [];
  let bad = 0;

  for (const f of PAGES) {
    /* ⚠️ 宽度从环境变量读（默认 390）—— 之前只在 390 测过，
       而 iPhone SE 只有 **320**，那是"窄到会挤坏"的那档。 */
    const VW = +(process.env.VW || 390);
    const p = await b.newPage({ viewport: { width: VW, height: 780 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true,
      userAgent: 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1' });
    p.setDefaultTimeout(12000);
    const errs = [], miss = [];
    p.on('pageerror', e => errs.push(String(e.message).slice(0, 60)));
    p.on('response', r => { if (r.status() >= 400) miss.push(r.status() + ':' + r.url().split('/').pop().slice(0, 18)); });

    const r = { file: f, ok: false, ov: false, small: 0, err: '', miss: '', chars: 0 };
    try {
      await p.goto('file:///' + path.join(process.cwd(), f).replace(/\\/g, '/'), { waitUntil: 'load', timeout: 40000 });
      await p.waitForTimeout(2000);
      const m = await p.evaluate(() => {
        const vw = window.innerWidth;
        // ② 横向溢出：只看**不能滚**的元素
        let ov = false, ovEl = '';
        const all = document.querySelectorAll('body *');
        for (const el of all) {
          const cs = getComputedStyle(el);
          if (cs.display === 'none' || cs.visibility === 'hidden') continue;
          if (cs.position === 'fixed' && el.id === 'stick') continue;
          const canScrollX = cs.overflowX === 'auto' || cs.overflowX === 'scroll';
          if (canScrollX) continue;
          if (el.tagName === 'IMG' || el.querySelector && el.querySelector('img')) continue;
          const rc = el.getBoundingClientRect();
          if (rc.width > 0 && (rc.right > vw + 2 || rc.left < -2)) {
            // 祖先里有能横滚的也放过
            let anc = el.parentElement, scrolled = false;
            while (anc) {
              const acs = getComputedStyle(anc);
              /* ⚠️ `overflow:hidden` 也算"被裁掉"——元素**视觉上不会让页面能左右晃**。
                 上一版只认 auto/scroll ⇒ 首页那个故意伸出卡片的 .deco（父级已 hidden）
                 一直被误报成"横向溢出"，修了也报红。 */
              if (acs.overflowX === 'auto' || acs.overflowX === 'scroll' || acs.overflow === 'hidden') { scrolled = true; break; }
              anc = anc.parentElement;
            }
            if (scrolled) continue;
            ov = true; ovEl = el.tagName + '.' + (el.className || '').toString().split(' ')[0];
            break;
          }
        }
        // ③ 触控目标 < 40px
        /* ⭐ 必须把「正文里的行内链接」和「按钮」分开数。
           以前混在一起 ⇒ 报告永远挂着一串页面、结论却写"通过"，等于没数。
           行内链接（句子里的「→」）本来就不该撑到 40px —— 撑了会把行高和排版全毁掉。
           ⚠️ 判据不能用 display:inline：flex 容器里的 `<a>` 会被 blockify 成 block，
              实测 `去兑换 →`、`去店里多玩几局 →` 就这么被误判成按钮了。
           ⇒ 用**看起来是不是个盒子**：有边框或底色才算按钮，否则算文字链接。
              （`.topnav a` 那种导航链接虽然也没边框，但它已经被撑到 42px，不走这条分支。） */
        let small = 0, inline = 0, inlineEx = '';
        document.querySelectorAll('button, a, [role=button], input[type=button], .chip, .tab, .tool, .gt').forEach(el => {
          const cs = getComputedStyle(el);
          if (cs.display === 'none' || cs.visibility === 'hidden') return;
          const rc = el.getBoundingClientRect();
          if (rc.width <= 0 || rc.height <= 0) return;
          if (rc.height >= 40) return;
          const boxed = cs.borderTopWidth !== '0px' || cs.borderBottomWidth !== '0px'
            || !/(rgba?\(\s*0,\s*0,\s*0,\s*0\)|transparent)/.test(cs.backgroundColor);
          /* ⭐ "句子里的链接"才是真判据：同一个容器里还有别的字 ⇒ 它是句中的「→」。
             ⚠️ 不能只看"没边框"：`.topnav a`（← 首页）也没边框，但它是导航控件，
                整改前只有 31px，**必须照样被抓出来**，否则这次改造等于把检测能力弄丢了。
             ⚠️⚠️ 必须用 textContent，**不能用 innerText**：折叠的问答块里那几个链接
                innerText 返回空串（没渲染）⇒ 判据失效 ⇒ 又被当成按钮，报假红。
                实测新人指南的 4 个链接就是这么复发的。 */
          const pEl = el.parentElement;
          const pTxt = pEl ? (pEl.textContent || '').replace(/\s+/g, ' ').trim() : '';
          const tTxt = (el.textContent || '').replace(/\s+/g, ' ').trim();
          const padY = parseFloat(cs.paddingTop) || 0;
          const textLink = el.tagName === 'A' && !boxed && padY < 4 && !el.matches('.chip,.tab,.tool,.gt')
            && pTxt.length >= tTxt.length + 8;
          if (textLink) {
            inline++;
            if (!inlineEx) inlineEx = tTxt.slice(0, 12);
          } else small++;
        });
        return { ov, ovEl, small, inline, inlineEx, chars: (document.body.innerText || '').trim().length };
      });
      r.ov = m.ov; r.ovEl = m.ovEl; r.small = m.small; r.inline = m.inline; r.inlineEx = m.inlineEx; r.chars = m.chars;
      /* ⭐ 小按钮现在算不合格：不合格就不该说"通过"。
         行内链接不算（它撑大了排版就坏了）。 */
      r.ok = !m.ov && !errs.length && !miss.length && m.small === 0;
    } catch (e) {
      r.err = String(e.message).slice(0, 60);
    }
    r.err = r.err || (errs[0] || '');
    r.miss = miss.slice(0, 2).join(',');
    if (!r.ok) bad++;
    rows.push(r);
    console.log(
      (r.ok ? '  OK  ' : '  !!  ') + r.file.padEnd(16)
      + (r.ov ? ('溢出[' + r.ovEl + '] ') : '溢出- ')
      + '小按钮 ' + String(r.small).padStart(2)
      + ' ｜ ' + String(r.chars).padStart(5) + ' 字'
      + (r.err ? (' ｜ 报错:' + r.err) : '')
      + (r.miss ? (' ｜ 404:' + r.miss) : '')
    );
    await p.close();
  }

  console.log('\n' + '─'.repeat(70));
  const ovs = rows.filter(r => r.ov);
  const smalls = rows.filter(r => r.small > 0);
  console.log('横向溢出：' + (ovs.length ? ovs.map(r => r.file + '(' + r.ovEl + ')').join(' ') : '无 ✓'));
  console.log('触控目标 <40px 的页面：' + (smalls.length ? smalls.map(r => r.file + '×' + r.small).join(' ') : '无 ✓'));
  const inls = rows.filter(r => r.inline > 0);
  console.log('正文行内链接 <40px（不算按钮）：'
    + (inls.length ? (inls.reduce((n, r) => n + r.inline, 0) + ' 处 · '
        + inls.map(r => r.file + '×' + r.inline).join(' ')) : '无'));
  console.log('有报错/404 的：' + (rows.filter(r => r.err || r.miss).map(r => r.file).join(' ') || '无 ✓'));
  console.log(bad === 0 ? ('\n全站 ' + rows.length + ' 页体检通过 ✓') : ('\n' + bad + ' 个页面有问题（见上）'));
  await b.close().catch(() => {});
  /* ⚠️ 以前无论好坏都 exit(0) —— 这样接到发布流程里等于没接。
     ⇒ 有问题返回 1，脚本才能拦下来。 */
  process.exit(bad === 0 ? 0 : 1);
})();
