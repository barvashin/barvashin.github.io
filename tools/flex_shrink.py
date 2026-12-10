#!/usr/bin/env python3
"""Блоки с жёсткой шириной (width: N px; flex: none) не умели сжиматься: когда окно уже макета,
они вылезали за край или наезжали на соседей. Скрипт разрешает им сжиматься (flex: 0 1 auto; min-width: 0)
— только в десктопных правилах (вне @media) и только для ширин от 280 px. Карусели не трогаются.
Повторный запуск безопасен."""
import os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKIP = re.compile(r'mt-persons li|carousel|slider|track|marquee|ticker|polaroids|collage|mj-visual|ss-hero__media|st-circle|tr-phone-wrap')

def apply(css):
    res, pos, n = [], 0, 0
    depth = 0
    tok = re.compile(r'/\*.*?\*/|@media[^{]*\{|\{|\}', re.S)
    stack = []
    for m in tok.finditer(css):
        s = m.group(0)
        if s.startswith('/*'): continue
        if s.startswith('@media'): stack.append('m'); continue
        if s == '{':
            stack.append('r')
            if stack.count('m') == 0:
                start = max(css.rfind('}', 0, m.start()), css.rfind('*/', 0, m.start()) + 1) + 1
                end = css.find('}', m.end())
                sel, body = css[start:m.start()], css[m.end():end]
                w = re.search(r'(?<![-\w])width:\s*(\d+)px', body)
                if w and int(w.group(1)) >= 280 and re.search(r'(?<![-\w])flex:\s*none\s*;', body) and not SKIP.search(sel):
                    nb = re.sub(r'(?<![-\w])flex:\s*none\s*;', 'flex: 0 1 auto; min-width: 0;', body, count=1)
                    res.append(css[pos:m.end()]); res.append(nb); pos = end; n += 1
            continue
        if s == '}':
            if stack: stack.pop()
    res.append(css[pos:])
    return ''.join(res), n

if __name__ == '__main__':
    total = 0
    for dp, _, fs in os.walk(os.path.join(ROOT, 'assets', 'css')):
        for f in sorted(fs):
            if not f.endswith('.css'): continue
            p = os.path.join(dp, f); src = open(p, encoding='utf-8').read()
            new, n = apply(src)
            if n:
                open(p, 'w', encoding='utf-8').write(new); total += n
                print(f, n)
    print('блоков теперь сжимаются:', total)
