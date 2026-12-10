#!/usr/bin/env python3
"""Делает крупный текст (заголовки, большие цифры) «резиновым»: он плавно уменьшается вместе с окном
и никогда не становится больше размера из макета.

Было:  font-size: 64px
Стало: font-size: clamp(38px, 4.44vw, 64px)

Как считается: размер из макета N px остаётся точным на верхней границе своего диапазона ширин
(десктоп — 1440 px, планшетный блок @media (max-width: X) — X px, мобилка — 390 px)
и уменьшается пропорционально ширине окна ниже неё, но не меньше «пола» (60% на десктопе
и планшете, 75% на мобилке). Трогается только текст от 30 px и только px-значения.

Запуск:  python3 -I tools/fluid_type.py            — все CSS в assets/css
         python3 -I tools/fluid_type.py файл.css   — только эти
Повторный запуск безопасен: уже резиновые значения не трогаются.
"""
import os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MIN_PX = 30


def ref_for(stack):
    """Ширина, при которой размер из макета точный, и нижний «пол» в долях."""
    mx = None
    for q in stack:
        for v in re.findall(r'max-width:\s*(\d+)px', q):
            mx = int(v) if mx is None else min(mx, int(v))
    if mx is None or mx >= 1440:
        return 1440, 0.6
    if mx <= 760:
        return min(mx, 390), 0.75
    return mx, 0.6


def fluid(n, stack):
    ref, floor = ref_for(stack)
    vw = round(n / ref * 100, 2)
    if n < 44 and floor < 0.7:
        floor = 0.7  # подзаголовки 30–43 px не мельче 70%
    lo = round(n * floor)
    return f'clamp({lo}px, {vw:g}vw, {n:g}px)'


MARK = '/*fluid*/'


def is_mobile(stack):
    return any(int(v) <= 760 for q in stack for v in re.findall(r'max-width:\s*(\d+)px', q))


def transform(css):
    """Мобильные правила (@media max-width ≤ 760) меняются на месте.
    Десктопные и планшетные НЕ трогаются: сразу после правила добавляется его копия только с
    резиновым размером, которая действует от 761 px. Так на телефоне всё остаётся как было,
    а более поздние планшетные правила по-прежнему перекрывают десктопные."""
    if MARK in css:
        return css
    out, i, stack, blocks = [], 0, [], []
    last_end, prelude, big = 0, '', None
    tok = re.compile(r'/\*.*?\*/|@media[^{]*\{|@[a-z-]*keyframes[^{]*\{|\{|\}|'
                     r'font-size:\s*(\d+(?:\.\d+)?)px\s*(!important)?(?=\s*[;}])', re.S)
    for m in tok.finditer(css):
        out.append(css[i:m.start()])
        s = m.group(0)
        if s.startswith('/*'):
            out.append(s)
        elif s.startswith('@media'):
            stack.append(s); blocks.append('m'); out.append(s)
        elif s.startswith('@') and 'keyframes' in s:
            blocks.append('k'); out.append(s)
        elif s == '{':
            prelude = css[last_end:m.start()]
            prelude = re.sub(r'/\*.*?\*/', '', prelude, flags=re.S).strip()
            blocks.append('k' if 'k' in blocks else 'r'); big = None; out.append(s)
        elif s == '}':
            kind = blocks.pop() if blocks else 'r'
            out.append(s)
            if kind == 'm':
                stack.pop()
            elif kind == 'r' and big and not prelude.startswith('@'):
                n, imp = big
                out.append(f'\n@media (min-width: 761px) {{ {MARK} {prelude} {{ font-size: {fluid(n, stack)}{imp}; }} }}')
                big = None
        else:
            n, imp = float(m.group(1)), (' !important' if m.group(2) else '')
            if n >= MIN_PX and 'k' not in blocks:
                if is_mobile(stack):
                    out.append(f'font-size: {fluid(n, stack)}{imp}')
                    i = m.end(); last_end = i
                    continue
                big = (n, imp)
            out.append(s)
        i = m.end()
        if s in ('{', '}') or s.startswith('@') or s.startswith('/*'):
            last_end = i
    out.append(css[i:])
    res = ''.join(out)
    return res if res == css else MARK + '\n' + res


# ---- второй проход: средний текст (18–29 px) в мобильных правилах тоже плавный ----
MARK_M = '/*fluid-m*/'


def transform_mobile_small(css):
    """В @media (max-width ≤ 760) размеры 18–29 px → clamp(80%, N/3.9vw, N): на 390 как в макете,
    на узких телефонах (320–360) чуть меньше, чтобы цифры и заголовки помещались в плитки."""
    if MARK_M in css:
        return css
    out, i, stack, blocks = [], 0, [], []
    tok = re.compile(r'/\*.*?\*/|@media[^{]*\{|@[a-z-]*keyframes[^{]*\{|\{|\}|font-size:\s*(\d+(?:\.\d+)?)px(?=\s*[;}!])', re.S)
    for m in tok.finditer(css):
        out.append(css[i:m.start()]); s = m.group(0)
        if s.startswith('@media'):
            stack.append(s); blocks.append('m')
        elif s.startswith('@') and 'keyframes' in s:
            blocks.append('k')
        elif s == '{':
            blocks.append('k' if 'k' in blocks else 'r')
        elif s == '}':
            if blocks and blocks.pop() == 'm':
                stack.pop()
        elif not s.startswith('/*'):
            n = float(m.group(1))
            if 18 <= n < 30 and is_mobile(stack) and 'k' not in blocks:
                ref = min([int(v) for q in stack for v in re.findall(r'max-width:\s*(\d+)px', q)] + [390])
                s = f'font-size: clamp({round(n * .8)}px, {round(n / ref * 100, 2):g}vw, {n:g}px)'
        out.append(s); i = m.end()
    out.append(css[i:])
    res = ''.join(out)
    return res if res == css else MARK_M + '\n' + res


if __name__ == '__main__':
    small = '--mobile-small' in sys.argv
    args = [x for x in sys.argv[1:] if not x.startswith('--')]
    files = args or [os.path.join(dp, f) for dp, _, fs in os.walk(os.path.join(ROOT, 'assets', 'css')) for f in fs if f.endswith('.css')]
    total = 0
    for f in sorted(files):
        src = open(f, encoding='utf-8').read()
        new = transform_mobile_small(src) if small else transform(src)
        if new != src:
            k = len(re.findall(r'clamp\(', new)) - len(re.findall(r'clamp\(', src))
            total += k
            open(f, 'w', encoding='utf-8').write(new)
            print(f'{os.path.relpath(f, ROOT)}: {k}')
    print('всего резиновых размеров:', total)
