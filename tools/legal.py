"""Юридические страницы: тексты лежат в tools/legal/*.md, отсюда собираются заготовки src/legal-*.html.
Запускается из build.py."""
import html, os, re

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
EMAIL = 'rakhimbarvashin@gmail.com'
VARS = {
    'EMAIL': f'[{EMAIL}](mailto:{EMAIL})',
    'TG': '[@barvashin_work](https://t.me/barvashin_work)',
    'OFFER': '{{ROOT}}legal/oferta.html', 'OFFER_V': '{{ROOT}}legal/voronka.html', 'KANAL': '{{ROOT}}legal/kanal.html', 'PRIVACY': '{{ROOT}}legal/privacy.html',
    'CONSENT': '{{ROOT}}legal/consent.html', 'GE': '{{ROOT}}legal/ge.html',
}
DOCS = ['oferta', 'voronka', 'kanal', 'privacy', 'consent', 'ge']
NAV = [('oferta', 'Оферта: мини-курс'), ('voronka', 'Оферта: интенсив'), ('kanal', 'Оферта: канал'), ('privacy', 'Политика конфиденциальности'),
       ('consent', 'Согласие на обработку данных')]


def fill(s):
    for k, v in VARS.items():
        s = s.replace('{{' + k + '}}', v)
    return re.sub(r'(\b(?:ст|ч|п)\.|\b[Пп]ункт[а-я]*|\bраздел[а-я]*) (?=[\d«])', '\\1\u00a0', s)


def inline(s):
    s = html.escape(s, quote=False)
    s = re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', s)

    def link(m):
        url = m.group(2)
        ext = ' target="_blank" rel="noopener"' if url.startswith('http') else ''
        return f'<a href="{url}"{ext}>{m.group(1)}</a>'
    return re.sub(r'\[([^\]]+)\]\(([^)]+)\)', link, s)


def parse(name):
    raw = open(os.path.join(HERE, 'legal', name + '.md'), encoding='utf-8').read()
    head, body = raw.split('\n\n', 1)
    meta = dict(l.split(': ', 1) for l in head.split('\n'))
    return meta, fill(body)


def blocks(text):
    out, L, i = [], text.strip().split('\n'), 0
    while i < len(L):
        l = L[i].rstrip()
        if not l:
            i += 1
        elif l.startswith('- '):
            items = []
            while i < len(L) and L[i].startswith('- '):
                items.append(f'<li>{inline(L[i][2:])}</li>'); i += 1
            out.append('<ul class="lg-list">' + ''.join(items) + '</ul>')
        elif l.startswith('|'):
            rows = []
            while i < len(L) and L[i].startswith('|'):
                c = [x.strip() for x in L[i].strip().strip('|').split('|')]
                if not all(re.fullmatch(r'-{2,}', x) for x in c):
                    rows.append(c)
                i += 1
            th = rows[0]
            out.append('<div class="lg-table"><table><thead><tr>' + ''.join(f'<th>{inline(x)}</th>' for x in th) + '</tr></thead><tbody>'
                       + ''.join('<tr>' + ''.join(f'<td data-th="{html.escape(th[k])}">{inline(x)}</td>' for k, x in enumerate(r)) + '</tr>' for r in rows[1:])
                       + '</tbody></table></div>')
        else:
            m = re.match(r'^(\d+\.\d+\.)\s+(.*)', l)
            out.append(f'<p class="lg-p"><span class="lg-n">{m.group(1)}</span><span>{inline(m.group(2))}</span></p>' if m else f'<p class="lg-p">{inline(l)}</p>')
            i += 1
    return '\n        '.join(out)


def page(name):
    meta, body = parse(name)
    secs = re.split(r'^## ', body, flags=re.M)[1:]
    toc, arts = [], []
    ka = meta.get('lang') == 'ka'
    for s in secs:
        title, text = s.split('\n', 1)
        m = re.match(r'^(\d+)\.\s+(.*)', title)
        num, label = (m.group(1).zfill(2), m.group(2)) if m else ('—', title)
        sid = 's' + num if m else ('short' if label == 'Коротко' else 'form')
        cls = ' lg-sec--short' if sid == 'short' else ''
        toc.append(f'<li><a href="#{sid}"><span class="ar-toc__num">{num}</span><span class="ar-toc__txt">{label}</span></a></li>')
        arts.append(f'''      <article class="ar-sec lg-sec{cls}" id="{sid}">
        <div class="ar-sec__head">{'<span class="ar-sec__num">' + num + '</span>' if m else ''}<h2 class="ar-h2">{label}</h2></div>
        {blocks(text)}
      </article>''')
    docs = ''.join(f'<a href="{{{{ROOT}}}}legal/{n}.html"' + (' class="is-here" aria-current="page"' if n == name else '') + f'>{t}</a>' for n, t in NAV)
    dt = f"რედაქცია № {meta['ver']}, {meta['date']}" if ka else f"Редакция № {meta['ver']} от {meta['date']}"
    geo = '' if ka else '\n      <p class="lg-geo"><a href="{{ROOT}}legal/ge.html" lang="ka">ქართულად</a></p>'
    return f'''<section class="ar-hero lg-hero"{' lang="ka"' if ka else ''}>
  <div class="container">
    <nav class="ar-crumbs" aria-label="Хлебные крошки"><a href="{{{{ROOT}}}}index.html">Главная</a><span>/</span><span aria-current="page">{meta['title']}</span></nav>
    <h1 class="ar-title lg-title">{meta['h1']}</h1>
    <p class="lg-lead">{meta['lead']}</p>
    <p class="lg-date">{dt} <button type="button" class="lg-print" onclick="window.print()">{'ამობეჭდვა / PDF' if ka else 'Скачать или распечатать'}</button></p>
    <nav class="lg-docs" aria-label="Документы">{docs}</nav>
  </div>
</section>

<section class="ar-body ar-body--top lg-body" data-article{' lang="ka"' if ka else ''}>
  <div class="container ar-body__grid">
    <aside class="ar-aside lg-aside">
      <nav class="ar-toc" aria-label="Содержание">
        <div class="ar-toc__head"><span>{'სარჩევი' if ka else 'Содержание'}</span></div>
        <ol>{''.join(toc)}</ol>
        <div class="ar-progress" aria-hidden="true"><i></i></div>
      </nav>
    </aside>
    <div class="ar-text lg-text">
{chr(10).join(arts)}{geo}
    </div>
  </div>
</section>
'''


def write_src():
    for n in DOCS:
        open(os.path.join(ROOT, 'src', f'legal-{n}.html'), 'w', encoding='utf-8').write(page(n))


if __name__ == '__main__':
    write_src(); print('ok')
