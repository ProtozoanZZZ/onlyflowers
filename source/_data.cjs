/* 题库数据体检（纯 Node，不开浏览器 —— 跑得快，可以每次都跑）
   ------------------------------------------------------------
   1. 套餐里不能有占位价（¥0 / ¥1 / ¥3，那些是预售或占位，不是真在卖）
   2. 补录的有赞款不能和管家婆里的是同一款（否则选项里两个都对）
   3. 不能有重名、不能有没图的
*/
const fs = require('fs'), path = require('path');
const D = JSON.parse(fs.readFileSync(path.join(process.cwd(), '_shop-data/game-items.json'), 'utf8'));
let bad = 0;
const ok = (c, m) => { console.log((c ? '  ✓ ' : '  ✗ ') + m); if (!c) bad++; };

const norm = n => String(n || '')
  .replace(/^[A-Za-z]\d{3,4}(-\d+)?\s*/, '')
  .replace(/[【\[].*?[】\]]/g, '')
  .replace(/[|｜].*$/, '')
  .replace(/[^\u4e00-\u9fa5A-Za-z]/g, '').toLowerCase();

const cheap = D.filter(x => x.c === '套餐' && (x.p || 0) < 5);
ok(cheap.length === 0, '套餐没有占位价（' + cheap.length + ' 条' + (cheap.length ? '：' + cheap.slice(0,3).map(x=>x.n+'¥'+x.p).join('、') : '') + '）');

const byNorm = {};
D.forEach(x => { if (!x.yz) byNorm[norm(x.n)] = x; });
const dup = D.filter(x => x.yz && byNorm[norm(x.n)]);
ok(dup.length === 0, '补录款不和管家婆重复（' + dup.length + ' 条）');

const names = D.map(x => x.n);
ok(new Set(names).size === names.length, '没有重名（' + (names.length - new Set(names).size) + ' 组）');
ok(D.every(x => x.i), '每款都有图');
ok(D.every(x => (x.p || 0) > 0), '每款都有价');

/* 首页查价索引 / 图鉴里不能出现"订金 / 运费"这种下单占位条目 */
const IDX = JSON.parse(fs.readFileSync(path.join(process.cwd(), 'instock-index.json'), 'utf8').replace(/^\uFEFF/, ''));
const junk = (IDX.rows || []).filter(r => /订金|定金|预定金|运费|补差价|改价|邮费/.test(r[1] || ''));
ok(junk.length === 0, '查价索引里没有订金/运费类占位（' + junk.length + ' 条）');

/* 今日一题的选项里不能有"同一个值"的两条 ——
   教材里 `0‒2°C` 和 `0‒2°C*` 只差一个星号（* = 经验范围），
   玩家看到的是同一个温度：选哪条都算对，却只有一条判对。实测踩过 7 道。 */
try{
  const DAILY = JSON.parse(fs.readFileSync(path.join(process.cwd(), '_daily.json'), 'utf8'));
  const v = s => String(s).replace(/°C|℃/g, '').replace(/[‒~]/g, '–').replace(/\*/g, '').replace(/\s+/g, '');
  const dup = DAILY.filter(q => new Set(q.o.map(v)).size !== q.o.length);
  ok(dup.length === 0, '今日一题没有"两个选项同值"（' + dup.length + ' 道' +
    (dup.length ? '：' + dup.slice(0,2).map(q => q.q.slice(0,14)).join('、') : '') + '）');

  /* 温区：两个区间不能互相包含（2‒4°C 落在 0‒5°C 里，选哪个都不算错） */
  const rng = x => { const m = String(x).match(/([\d.]+)\s*[‒\-–~]\s*([\d.]+)/);
    return m ? [parseFloat(m[1]), parseFloat(m[2])] : null; };
  const inside = (a, b) => { const ra = rng(a), rb = rng(b);
    return !!(ra && rb) && ((rb[0] <= ra[0] && ra[1] <= rb[1]) || (ra[0] <= rb[0] && rb[1] <= ra[1])); };
  const nest = DAILY.filter(q => q.k === '温区' && q.o.some((a, i) => q.o.some((b, j) => i < j && inside(a, b))));
  ok(nest.length === 0, '温区选项没有互相包含（' + nest.length + ' 道' +
    (nest.length ? '：' + nest[0].q.slice(0,14) : '') + '）');

  /* 急救：选项之间不能互相包含。
     ⚠️ 只查急救：配方里「绣球 / 永生绣球」是真·两种东西，包含是对的。
        而急救的处置文字粗细不一（"重剪" vs "重剪，深水或合适水位复水"），
        短的包含在长的里面时，选短的那条看着也没错。 */
  const aidNest = DAILY.filter(q => q.k === '急救' && q.o.some((a, i) =>
    q.o.some((b, j) => i !== j && a && a !== b && String(b).indexOf(a) >= 0)));
  ok(aidNest.length === 0, '急救选项没有互相包含（' + aidNest.length + ' 道' +
    (aidNest.length ? '：' + aidNest[0].q.slice(0, 14) : '') + '）');

  /* 乙烯：不能把"1级/2级"和"低/中/高"混在一张选项里 —— 两套量纲没法比 */
  const lvl = x => /级\s*$/.test(String(x));
  const mixed = DAILY.filter(q => q.k === '乙烯' && new Set(q.o.map(lvl)).size > 1);
  ok(mixed.length === 0, '乙烯选项没有混用两套写法（' + mixed.length + ' 道）');
}catch(e){ ok(false, '读不到 _daily.json：' + e.message); }

console.log('\n共 ' + D.length + ' 条（补录 ' + D.filter(x=>x.yz).length + '）｜ ' + (bad === 0 ? '数据干净 ✓' : bad + ' 项没过'));
process.exit(bad === 0 ? 0 : 1);
