# -*- coding: utf-8 -*-
"""原卷排版報讀：PDF 每頁當底圖，自動抓出每一句的位置，疊上可點的報讀區。
用法：python layout_tts.py 考卷.pdf 輸出.html --title "考卷名稱" [--config 設定.json] [--check 檢查圖資料夾] [--embed]
需要：pip install pymupdf pillow
設定檔（都可省略）：
{ "pages": [2, 16],            只有這幾頁找題號（其餘頁歸「說明」）；不寫＝全部
  "columns": 2,                雙欄考卷寫 2
  "skip": ["正規式"],           不要唸的句子
  "say": [["正規式", "唸法"]],   改唸法
  "regions": [                 圖片裡的字、算式、整格選項：自己框、自己寫唸法
    {"page": 3, "box": [176,1178,582,1324], "say": "A，……", "k": "o0", "q": "7"} ] }
box 的單位是檢查圖上的像素 [左,上,右,下]；k：p 引文、q 題幹、o0～o3 選項（預設 p）；q 可省略（依位置判斷）。
框內原本自動抓到的句子會被取代；要保留就加 "keep": true。
"""
import argparse, base64, io, json, os, re, sys, unicodedata
import fitz
from PIL import Image, ImageDraw

Z = 140 / 72
END, TAIL = '。？！…，?!', '。？！…，?!」』）)”"'

PUN = {'，': '逗號', '。': '句號', '、': '頓號', '；': '分號', '：': '冒號', '！': '驚嘆號', '？': '問號', '…': '刪節號', '―': '破折號', '—': '破折號', '─': '破折號', '「': '上引號', '」': '下引號'}


def speech(s, rules):
    for a, b in rules: s = re.sub(a, b, s)
    m = re.match(r'\s*[(（]([A-Ea-e])[)）]([\s，。、；：！？…―—─「」]+)$', s)  # 選項全是標點：唸標點名稱
    if m: return m[1] + '，' + '、'.join(PUN[x] for x in re.sub(r'(.)\1+', r'\1\1', re.sub(r'\s', '', m[2]).replace('……', '…').replace('――', '―').replace('——', '―').replace('──', '―')) if x in PUN)
    s = re.sub(r'\^([^^]+)\^', lambda m: {'2': '平方', '3': '立方'}.get(m[1]) or (' ' + m[1] + ' ' if not re.fullmatch(r'[\da-z+\-−－＋]+', m[1]) or re.fullmatch(r'[+＋\-−－]{2,}', m[1]) else None) or (re.sub(r'[+＋]', '正', re.sub(r'[-−－]', '負', m[1])) if re.fullmatch(r'\d?[+＋\-−－]', m[1]) else '的%s次方' % re.sub(r'^[-−－]', '負', m[1])), s)
    s = re.sub(r'\([\s　]*\)|（[\s　]*）|□+|[_＿]{2,}', '，空格，', s)
    s = re.sub(r'「[\s　]*」', '引號', s)
    s = re.sub(r'^\s*[①-⑳]', lambda m: '註%d，' % (ord(m[0].strip()) - 0x245f), s); s = re.sub(r'[①-⑳]', '', s)
    s = re.sub(r'^\s*[(（]([A-Ea-e])[)）]\s*', r'\1，', s); s = re.sub(r'^\s*(\d{1,2})[.、．](?!\d)\s*', r'第\1題，', s)
    s = re.sub(r'(\d),(?=\d{3})', r'\1', s); s = re.sub(r'(\d+(?:\.\d+)?)[%％]', r'百分之\1', s)
    s = re.sub(r'(\d{1,2})[:：]00(?!\d)', r'\1點', s); s = re.sub(r'(\d{1,2})[:：]([0-5]\d)(?!\d)', r'\1點\2分', s)
    s = re.sub(r'(^|[，。：＝=（(、\s])[－−](?=\d)', r'\1負', s)
    for a, b in {'×': '乘以', '÷': '除以', '＝': '等於', '=': '等於', '＋': '加', '－': '減', '−': '減', '＞': '大於', '＜': '小於', '≥': '大於或等於', '≤': '小於或等於', '±': '正負', '∠': '角', '△': '三角形', '°': '度', '℃': '度C', '～': '到', '~': '到', '∼': '到'}.items(): s = s.replace(a, b)
    s = re.sub(r'[―—─]+|[／※•˙·●【】　]|\.{3,}', '，', s)
    s = re.sub(r'\b[A-Z]{2,5}\b', lambda m: ' '.join(m[0]), s)
    return re.sub(r'，(?:\s*，)+', '，', s).strip('， \n')


def read_chars(doc, notes):
    out = []
    for n, pg in enumerate(doc, 1):
        H, cnt, fonts = pg.rect.height, 0, set()
        for b in pg.get_text('rawdict')['blocks']:
            for l in b.get('lines', []):
                if abs(l['dir'][1]) > .1: continue
                t = ''.join(c['c'] for s in l['spans'] for c in s['chars']).strip()
                y = l['bbox'][3]
                if re.fullmatch(r'[\s【〔]*試題結束[\s】〕]*', t): continue
                if y > H * .88 and re.fullmatch(r'[-－\s]*第?\s*\d{1,3}\s*頁?[-－\s]*|.*(請翻頁|試題結束|背面還有).*', t): continue
                for s in l['spans']:
                    if re.search(r'Math|MT-?Extra|Symbol', s['font'], re.I): fonts.add(s['font'])
                    for c in s['chars']:
                        x0, _, x1, _ = c['bbox']; cy = c['origin'][1] - s['size'] * .36; h = s['size'] * 1.18
                        out.append(dict(c=c['c'], p=n, x0=x0, x1=x1, y=cy, h=h, z=s['size'])); cnt += 1
        if cnt < 20: notes.append(f'第 {n} 頁幾乎沒有文字層（掃描或整頁圖片），要用 regions 自己框')
        if fonts: notes.append(f'第 {n} 頁有算式字型，算式唸法多半不對，請核對並用 regions 覆蓋')
        for im in pg.get_image_info():
            x0, y0, x1, y1 = [v * Z for v in im['bbox']]
            if x1 - x0 > 90 and y1 - y0 > 45: notes.append(f'第 {n} 頁有圖片 [{x0:.0f},{y0:.0f},{x1:.0f},{y1:.0f}]，圖裡有字才需要 regions')
    # ○＋小數字疊成的註號，合成 ①
    res = []
    for c in out:
        d = unicodedata.normalize('NFKC', c['c']); q = res[-1] if res else None
        if q and q['c'] in '○◯' and d in '123456789' and c['p'] == q['p'] and c['x0'] < q['x1'] - 1: q['c'] = chr(0x245f + int(d)); continue
        # 次方：字小、位置高、緊跟在字母數字或括號後
        b = q and (q.get('base') if q.get('sup') else q)
        if b and c['p'] == b['p'] and c['c'].strip() and c['z'] < .75 * b['z'] and 2 < b['y'] - c['y'] < b['h'] and -.7 * q['z'] < c['x0'] - q['x1'] < 3 and re.match(r'[A-Za-z0-9)）]', b['c']) and re.match(r'[\w+\-−－＋]', c['c']) and not re.match(r'[ㄅ-ㄩ]', c['c']): c['sup'] = True; c['base'] = b
        res.append(c)
    return res


def segment(ch, W, PH, cols, first, last):
    """依標點、換行、題號、選項代號切句"""
    N = lambda c: unicodedata.normalize('NFKC', c)
    ink = [i for i, c in enumerate(ch) if c['c'].strip()]
    if not ink: return [], []
    col = lambda c: int(cols == 2 and c['x0'] > W / 2)
    # 行首與行尾
    start, prev = set(), None
    lines = []
    for i in ink:
        c, q = ch[i], ch[prev] if prev is not None else None
        if q is None or c['p'] != q['p'] or abs(c['y'] - q['y']) > .5 * c['h'] or c['x0'] < q['x0'] - 2: start.add(i); lines.append([i, i])
        lines[-1][1] = i; prev = i
    edge, head = {}, {}
    for j, (a, b) in enumerate(lines):
        head[b] = a
        near = [ch[e]['x1'] for s, e in lines if ch[s]['p'] == ch[a]['p'] and abs(ch[s]['x0'] - ch[a]['x0']) < 3 * ch[a]['z'] and abs(ch[s]['y'] - ch[a]['y']) < 9 * ch[a]['h'] and col(ch[s]) == col(ch[a])]
        beside = any(ch[lines[k][0]]['p'] == ch[a]['p'] and abs(ch[lines[k][1]]['x1'] - ch[b]['x1']) < 1.5 * ch[a]['z'] for k in (j - 1, j + 1) if 0 <= k < len(lines))
        edge[b] = 9e9 if b - a < 7 else ch[b]['x1'] if beside else max(near)
    text = lambda i, n: N(''.join(c['c'] for c in ch[i:i + n]))
    left = {}
    for a, _ in lines:
        k = (ch[a]['p'], col(ch[a])); left[k] = min(left.get(k, 9e9), ch[a]['x0'])
    marks, want = {}, 1
    order = sorted((a for a, _ in lines if first <= ch[a]['p'] <= last), key=lambda a: (ch[a]['p'], col(ch[a]), ch[a]['y']))
    for a in order:
        m = re.match(r'(?:[(（]\s*[)）]\s*)?(\d{1,3})\s*[.、．]', text(a, 14))
        if m and int(m[1]) == want and ch[a]['x0'] < left[ch[a]['p'], col(ch[a])] + 3 * ch[a]['z']: marks[a] = want; want += 1
    segs, cur, prev, numend = [], None, None, 0
    for i, c in enumerate(ch):
        if not c['c'].strip():
            if cur: cur['i'].append(i)
            continue
        q = ch[prev] if prev is not None else None; t = text(i, 6); new = cur is None
        opt = re.match(r'\(([A-E])\)', t)
        if q:
            gap = c['x0'] - q['x1']
            if i in start:
                same = c['p'] == q['p']; dy = c['y'] - q['y']
                full = q['x1'] > edge.get(prev, 0) - 2.2 * q['z']
                over = not same and c['p'] == q['p'] + 1 and q['y'] > PH * .8 and c['y'] < PH * .25 and not (cur and cur['o'])
                new = new or not full or (same and not 0 < dy < 2.4 * c['h']) or not (same or over) or ch[head[prev]]['x0'] - c['x0'] > 4 * c['z'] or (cur and ch[cur['i'][0]]['c'] in '―—─') or text(i, 3) in ('請閱讀', '閱讀下', '閱讀以') or bool(re.match(r'[•˙·※【①-⑳]|[一二三四五六七八九十]+、', c['c'] + ''.join(x['c'] for x in ch[i + 1:i + 3])))
            elif gap > 2.6 * c['z'] and c['c'] not in TAIL: new = True
            if opt and (i in start or gap > .3 * c['z'] or not ch[i - 1]['c'].strip() or cur and cur['o']): new = True
            if cur and cur['end'] and c['c'] not in TAIL and not cur['o']: new = True
        if i in marks: new = True; numend = i + len(re.match(r'\D*\d+\s*\D', text(i, 14))[0]) - 1
        if cur and cur['n'] and i > numend: new = True
        if new: cur = dict(i=[], o=opt and 'o%d' % (ord(opt[1]) - 65), end=False, n=marks.get(i)); segs.append(cur)
        cur['i'].append(i); prev = i
        if c['c'] in END: cur['end'] = True
        elif c['c'] not in TAIL: cur['end'] = False
    return segs, marks


def rects(ch, idx):
    L = []
    for i in idx:
        c = ch[i]
        if not c['c'].strip(): continue
        r = L[-1] if L else None
        if r and r[0] == c['p'] and abs(r[5] - c['y']) < .5 * c['h'] and c['x0'] >= r[1] - 2: r[3] = max(r[3], c['x1']); r[2] = min(r[2], c['y'] - c['h'] / 2); r[4] = max(r[4], c['y'] + c['h'] / 2)
        else: L.append([c['p'], c['x0'], c['y'] - c['h'] / 2, c['x1'], c['y'] + c['h'] / 2, c['y']])
    return [r[:5] for r in L]


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('pdf'); ap.add_argument('out'); ap.add_argument('--title', required=True)
    ap.add_argument('--config'); ap.add_argument('--check'); ap.add_argument('--embed', action='store_true', help='圖片包進 HTML，變成單一檔'); ap.add_argument('--dump', action='store_true', help='印出每句唸法')
    a = ap.parse_args(); sys.stdout.reconfigure(encoding='utf-8')
    cfg = json.load(open(a.config, encoding='utf-8')) if a.config else {}
    doc = fitz.open(a.pdf); W, H = doc[0].rect.width, doc[0].rect.height; notes = []
    cols = cfg.get('columns', 1); first, last = cfg.get('pages', [1, len(doc)])
    ch = read_chars(doc, notes); raw, marks = segment(ch, W, H, cols, first, last)
    key = lambda p, x, y: (p, int(cols == 2 and x > W / 2), y)
    # 題號、大題標題、題組引言是分界；標題與引言算進下一題
    bounds = [(key(ch[i]['p'], ch[i]['x0'], ch[i]['y'] - .7 * ch[i]['h']), n) for i, n in marks.items()]; groups = []
    total = max(marks.values(), default=0); nxt = lambda k: min((n for b, n in bounds if b > k and n), default=None)
    segs = []
    for s in raw:
        t = unicodedata.normalize('NFC', re.sub(r'\^\^', '', ''.join('^' + ch[i]['c'] + '^' if ch[i].get('sup') else ch[i]['c'] for i in s['i']))).strip('\xa0 \u3000')
        if t: r = rects(ch, s['i']); segs.append(dict(t=t, r=r, o=s['o'], n=s['n'], at=key(r[0][0], r[0][1], (r[0][2] + r[0][4]) / 2)))
    qb = list(bounds)
    for s in segs:
        head = re.match(r'[一二三四五六七八九十]+、\s*([^:：（(，。]{0,8}(?:題|選擇|填充|閱讀|配合|測驗)[^:：（(，。]{0,6})', s['t']); intro = re.match(r'(請)?(閱讀|根據|依據).{0,14}(文|圖|表|資料|短文|詩).{0,30}|.{0,12}\d+\s*[~～∼-]\s*\d+\s*題', s['t'])
        if s['o'] or s['n'] or s['at'][0] < first: continue
        n = nxt(s['at'])
        if not n: continue
        hard = head or (intro and re.search(r'回答|題組|\d+\s*[~～∼-]\s*\d+', s['t'] + ''.join(x['t'] for x in segs if x['at'][:2] == s['at'][:2] and abs(x['at'][2] - s['at'][2]) < 4)))
        if hard:
            qb.append(((s['at'][0], s['at'][1], s['at'][2] - 8), n))
            if head: groups.append([head[1].strip(), n])
    qb.sort()
    def where(k):
        n = 0
        for b, v in qb:
            if b <= k: n = v
        return str(n) if n else '說明'
    for s in segs:
        s['q'] = where(s['at']); s['k'] = s['o'] or 'p'
        if s['q'] == '說明': s['k'] = 'p'
    out = [dict(q=s['q'], k=s['k'], s=speech(s['t'], cfg.get('say', [])), t=s['t'], r=s['r'], at=s['at']) for s in segs if not any(re.search(p, x) for p in cfg.get('skip', []) for x in (s['t'], re.sub(r'\s', '', s['t'])))]
    out = [s for s in out if re.search(r'\w', s['s']) or s['k'][0] == 'o']
    before = None
    for g in cfg.get('regions', []):
        bx = [v / Z for v in g['box']]; k = key(g['page'], bx[0], (bx[1] + bx[3]) / 2)
        if not g.get('keep'):
            out = [s for s in out if not any(r[0] == g['page'] and bx[0] <= (r[1] + r[3]) / 2 <= bx[2] and bx[1] <= (r[2] + r[4]) / 2 <= bx[3] for r in s['r'])]
        if not g.get('say'): continue
        n = dict(q=str(g.get('q') or where(k)), k=g.get('k', 'p'), s=g['say'], t=g['say'], r=[[g['page'], *bx]], at=key(g['page'], bx[0], bx[3] - 6))
        # 照設定檔的順序唸：同一題同一頁就接在上一個框後面
        j = next((i + 1 for i, s in enumerate(out) if s is before), None) if before and before['q'] == n['q'] and before['r'][0][0] == g['page'] and before['k'][0] != 'o' and n['k'][0] != 'o' else None
        if j is None: j = next((i for i, s in enumerate(out) if s['q'] == n['q'] and s['k'] != 'x' and s['at'] > n['at']), None)
        if j is None: j = max((i + 1 for i, s in enumerate(out) if s['q'] == n['q']), default=len(out))
        out.insert(j, n); before = n
    num = lambda q: 0 if q == '說明' else int(q)
    out.sort(key=lambda s: (num(s['q']), s['k'] if s['k'][0] == 'o' else ''))
    # 報告
    print(f'共 {len(doc)} 頁、{total} 題、{len(out)} 句')
    for n in range(1, total + 1):
        o = [s for s in out if s['q'] == str(n) and s['k'][0] == 'o']; ks = [s['k'] for s in o]
        if ks and ks != ['o0', 'o1', 'o2', 'o3']: print(f'⚠ 第 {n} 題選項是 {ks}')
        if not ks: print(f'⚠ 第 {n} 題沒有選項（非選擇題可忽略）')
        for s in o:
            if len(s['s']) < 2 or not re.search(r'\w', s['s'][1:]): print(f'⚠ 第 {n} 題 {s["k"]} 只有代號，內容可能在圖裡：{s["t"]!r}')
    frac = {}
    for s in out:
        if s['k'] == 'p' and not s.get('say') and re.fullmatch(r'[\d\sA-Za-z+\-−＋－.√]{1,8}', s['t']) and not re.fullmatch(r'\s*\d+[.．、]\s*', s['t']): frac.setdefault(s['r'][0][0], []).append(s['t'].strip())
    for p, v in frac.items(): print(f'⚠ 第 {p} 頁有零散的數字或字母 {v[:12]}，多半是分數、根號或圖上標示，要用 regions 蓋掉重寫唸法')
    for x in notes: print('・' + x)
    if a.dump:
        for s in out: print(s['q'], s['k'], s['s'], sep='\t')
    pc = lambda r: [r[0]] + [round(max(0, min(100, v / w * 100)), 2) for v, w in zip((r[1] - .5, r[2], r[3] + .5, r[4]), (W, H, W, H))]
    data = [dict(q=s['q'], k=s['k'], s=s['s'], r=[pc(r) for r in s['r']]) for s in out]
    nums = [[n] + pc(rects(ch, range(i, i + len(str(n)) + 1))[0]) for i, n in marks.items()]
    # 底圖
    d = os.path.splitext(a.out)[0]; imgs = []
    if not a.embed: os.makedirs(d, exist_ok=True)
    if a.check: os.makedirs(a.check, exist_ok=True)
    for i, pg in enumerate(doc, 1):
        pm = pg.get_pixmap(dpi=180); im = Image.frombytes('RGB', (pm.width, pm.height), pm.samples)
        colour = any(max(p) - min(p) > 24 for p in im.resize((120, 170)).getdata()); buf = io.BytesIO(); (im if colour else im.convert('L')).save(buf, 'WEBP', quality=80, method=4)
        if a.embed: imgs.append('data:image/webp;base64,' + base64.b64encode(buf.getvalue()).decode())
        else: open(f'{d}/p{i:02d}.webp', 'wb').write(buf.getvalue()); imgs.append(f'{os.path.basename(d)}/p{i:02d}.webp')
        if a.check:
            ov = im.resize((round(W * Z), round(H * Z))).convert('RGBA'); la = Image.new('RGBA', ov.size, (0, 0, 0, 0)); dr = ImageDraw.Draw(la)
            for j, s in enumerate(out):
                for r in s['r']:
                    if r[0] == i: dr.rectangle([v * Z for v in r[1:]], fill=('#ff000050', '#0060ff50', '#00a00050', '#ff900060')[j % 4])
            ov.alpha_composite(la); ov.convert('RGB').save(f'{a.check}/p{i:02d}.png')
    h = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'template_layout.html'), encoding='utf-8').read()
    dump = lambda v: json.dumps(v, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
    for k, v in {'{{考卷名稱}}': a.title.replace('<', '&lt;'), '{{SEGS}}': dump(data).replace('},{', '},\n{'), '{{NUMS}}': dump(nums), '{{IMGS}}': dump(imgs), '{{GROUPS}}': dump(sorted(groups, key=lambda g: g[1])), '{{RATIO}}': f'{W:.0f}/{H:.0f}'}.items(): h = h.replace(k, v)
    open(a.out, 'w', encoding='utf-8', newline='\n').write(h); print('已輸出', a.out)


if __name__ == '__main__': main()
