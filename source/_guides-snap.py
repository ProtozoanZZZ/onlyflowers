# -*- coding: utf-8 -*-
"""生成「制作规范」快照：photos-api 的 production-guides（店里审核通过的制作规范）。

⚠️ 只取 review_status=approved 的；只落 摘要/强提醒/验收清单 —— 不落完整口播稿（segments）。
桌面包不在/拉取失败 ⇒ 保留旧快照。
"""
import io, json, os, sys, importlib.util

HERE = os.path.dirname(os.path.abspath(__file__))
API = r'C:/Users/WY/Desktop/只和花-接口复用包/onlyflowers_api.py'
OUTD = os.path.join(HERE, '_shop-data')
OUTP = os.path.join(HERE, '_pub', 'guides-snap.json')

def main():
    if not os.path.exists(API):
        print('guides-snap：桌面包不在，保留旧快照')
        return
    spec = importlib.util.spec_from_file_location('ofapi', API)
    ofmod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ofmod)
    of = ofmod.OnlyFlowers('张绍宗', '7972')
    gs = (of._get('/api/production-guides') or {}).get('guides', [])
    m = {}
    for g in gs:
        if (g.get('review_status') or '') != 'approved':
            continue
        m[g.get('style_code') or ''] = {
            't': (g.get('title') or '').replace('制作规范', '').strip(),
            's': g.get('summary') or '',
            'r': [x.get('text') for x in (g.get('strong_reminders') or [])
                  if x.get('text') and x.get('level') == 'blocker'],
            'c': [x.get('label') for x in (g.get('checklist') or []) if x.get('label')],
            'v': g.get('version') or '',
        }
    m.pop('', None)
    out = {'built': datetime_today(), 'n': len(m), 'guides': m}
    io.open(os.path.join(OUTD, 'guides-snap.json'), 'w', encoding='utf-8').write(
        json.dumps(out, ensure_ascii=False))
    io.open(OUTP, 'w', encoding='utf-8').write(json.dumps(out, ensure_ascii=False))
    print('guides-snap：%d 份已审核规范' % len(m))

def datetime_today():
    import datetime
    return datetime.date.today().isoformat()

if __name__ == '__main__':
    main()
