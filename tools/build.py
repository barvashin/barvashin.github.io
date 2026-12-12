#!/usr/bin/env python3
"""Собирает HTML-страницы сайта из шаблона и кусочков содержимого.

Шапка, мобильное меню и подвал лежат один раз в tools/TEMPLATE.html.
Содержимое каждой страницы — в src/<slug>.html (только то, что внутри <main>).
Список страниц — в tools/pages.json.

Запуск:  python3 -I tools/build.py            — собрать все страницы
         python3 -I tools/build.py index cases — собрать только эти
"""
import hashlib, json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TPL = open(os.path.join(ROOT, 'tools', 'TEMPLATE.html'), encoding='utf-8').read()
# Общий финальный призыв: в src страницы пишется {{CTA}} или {{CTA|свой заголовок}}
CTA = open(os.path.join(ROOT, 'tools', 'CTA.html'), encoding='utf-8').read()
# Куда ведёт «Написать в Telegram» — меняется в одном месте
TG_WRITE = 'https://t.me/barvashin_work'
TG_HANDLE = '@barvashin_work'
# Кнопка «Купить» на лендинге интенсива. Когда будет ссылка lava.top — вставить её сюда
from urllib.parse import quote as _q
VORONKA_BUY = TG_WRITE + '?text=' + _q('Здравствуйте! Хочу купить интенсив «Воронка с нуля»')
# Оплата мини-курса «SMM на миллион» на lava.top (оффер из Web-Widget, домен barvashin.github.io подтверждён в кабинете)
MINI_BUY = ('https://app.lava.top/products/a365ba55-03e0-4016-96af-f8dc17cfeddd/661ed1ab-5778-426d-a74b-bcd7c8864c74'
            '?currency=RUB')  # без domainId/domainName: с ними lava прячет выбор валюты (USD/EUR/RUB)
# Юридические страницы: тексты в tools/legal/*.md, реквизиты и адреса в tools/legal.py
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import legal as LEGAL
def legal(p):
    def a(url, name):
        return f'<a href="{{{{ROOT}}}}legal/{url}">{name}</a>'
    out = [a('privacy.html', 'Политика конфиденциальности')]
    out += [a(f'{u}.html', n) for u, n in p.get('offers', [])]
    return ''.join(out)
def buy_note(doc, ty=False):
    """Строка под кнопкой «Купить» со ссылкой на оферту."""
    offer = f'<a href="{{{{ROOT}}}}legal/{doc}.html" target="_blank">'
    if ty:
        return f'<p class="buy-note">Оплачивая курс, ты принимаешь {offer}оферту</a>.</p>'
    return f'<p class="buy-note">Оплачивая интенсив, вы принимаете {offer}оферту</a>.</p>'
CTA_DEFAULT = 'Нужен SMM, который даёт <b>заявки?</b>'
PAGES = json.load(open(os.path.join(ROOT, 'tools', 'pages.json'), encoding='utf-8'))

NAV = {
    'about': 'index.html#about', 'cases': 'cases.html', 'articles': 'articles.html',
    'mentorship': 'mentorship.html', 'contacts': 'contacts.html',
}


def version(rel):
    """Короткая метка по содержимому файла (и файлов из его @import).
    Меняется при каждой правке — браузер видит новый адрес и берёт свежий файл, а не старый из кэша."""
    path = os.path.join(ROOT, rel)
    data = open(path, 'rb').read()
    for imp in re.findall(rb'@import url\("([^"]+)"\)', data):
        if imp.startswith(b'http'):
            continue
        data += open(os.path.join(os.path.dirname(path), imp.decode()), 'rb').read()
    return hashlib.md5(data).hexdigest()[:8]


def stamp(html, root):
    def repl(m):
        rel = m.group(2)
        return f'{m.group(1)}{root}{rel}?v={version(rel)}"'
    return re.sub(r'((?:href|src)=")' + re.escape(root) + r'(assets/(?:css|js)/[^"?]+\.(?:css|js))"', repl, html)


# ---------- Типографика: никаких висячих предлогов, союзов и частиц ----------
# После коротких слов (предлоги, союзы, местоимения) и чисел ставим неразрывный пробел,
# перед тире и частицами «же/ли/бы» — тоже. Работает только в тексте, теги и скрипты не трогает.
NBSP = '\u00a0'
SHORT3 = ('без|для|над|под|при|про|обо|изо|ото|что|как|или|где|кто|чем|так|уже|ещё|еще|все|всё|его|её|'
          'это|мой|моя|моё|мои|наш|ваш|они|она|оно|тем|нас|вас|вам|нам|ней|них|вся|чтобы|если|либо|через|'
          'перед|после|около|между|когда|даже|только|the|and|for|with')
RE_SHORT = re.compile(r'(?<![\w\-\u00a0.])((?:[A-Za-zА-Яа-яЁё]{1,2})|(?:' + SHORT3 + r'))[ \t\n]+(?=[^\s<])', re.I)
RE_SHORT_AFTER_NBSP = re.compile(r'(?<=\u00a0)((?:[A-Za-zА-Яа-яЁё]{1,2})|(?:' + SHORT3 + r'))[ \t\n]+(?=[^\s<])', re.I)
RE_DASH = re.compile(r'[ \t\n]+([—–])')
RE_NUM = re.compile(r'(?<![A-Za-zА-Яа-яЁё\d\-])(\d[\d.,]*)[ \t\n]+(?=[^\s<—–])')  # только отдельное число, не «Формулу-1»
RE_PART = re.compile(r'[ \t\n]+(же|ли|бы)(?![\wА-Яа-яЁё])')
# «уроке 9», «бонус 2», «шаг 3»: номер не отрывается от слова перед ним
RE_NUMWORD = re.compile(r'(?<![\wА-Яа-яЁё])(урок[а-яё]{0,2}|модул[а-яё]{1,2}|бонус[а-яё]{0,2}|шаг[а-яё]{0,2}|день|дня|глав[а-яё]{1,2}|част[а-яё]{1,2}|№)[ \t\n]+(?=\d)', re.I)
# короткие слова через дефис («лид-магнит», «чек-лист», «мини-курс») не рвутся на две строки
RE_HYPH = re.compile(r'(?<![\wА-Яа-яЁё\-.])((?=[A-Za-zА-Яа-яЁё0-9\-]{5,20}(?![\wА-Яа-яЁё\-]))[A-Za-zА-Яа-яЁё0-9]{1,12}-[A-Za-zА-Яа-яЁё]{2,12})(?![\wА-Яа-яЁё\-])')


def typograph_text(t):
    if not t.strip():
        return t
    t = RE_DASH.sub(NBSP + r'\1', t)
    t = re.sub(r'(\d)([–—-])(?=[$€₽]?\d)', '\\1\\2\u2060', t)  # диапазон «100–500» не рвётся
    t = RE_PART.sub(NBSP + r'\1', t)
    t = RE_NUM.sub(r'\1' + NBSP, t)
    for _ in range(3):
        t = RE_SHORT.sub(r'\1' + NBSP, t)
        t = RE_SHORT_AFTER_NBSP.sub(r'\1' + NBSP, t)
    t = RE_NUMWORD.sub(r'\1' + NBSP, t)
    t = RE_HYPH.sub(lambda m: m.group(1).replace('-', '-\u2060', 1), t)
    t = re.sub(r'[ \t\n\u00a0]+([→←])[ \t\n]+', ' \\1' + NBSP, t)   # стрелка не висит в конце строки: «задача → что»
    t = re.sub(r'[ \t\n]+·[ \t\n]+', NBSP + '· ', t)   # точка-разделитель держится за предыдущее слово, как запятая (строку не начинает)
    t = re.sub(r'(?<=[А-Яа-яЁёA-Za-z])/(?=[А-Яа-яЁёA-Za-z])', '/\u2060', t)       # «до/после» не рвётся по косой
    t = re.sub(r'«([^«»\s]{1,12})[ \t\n]+([^«»\s]{1,12})»', '«\\1' + NBSP + '\\2»', t)  # «мест нет» — короткая фраза в кавычках целиком
    return t


RE_SHORT_END = re.compile(r'(?<![\wА-Яа-яЁё\-])((?:[A-Za-zА-Яа-яЁё]{1,2})|(?:' + SHORT3 + r'))[ \t\n]+$', re.I)
INLINE = re.compile(r'<(b|strong|em|i|span|a|mark|u|nobr)\b', re.I)


RAW_BLOCK = re.compile(r'(<(script|style|textarea)\b[^>]*>.*?</\2\s*>)', re.S | re.I)


def typograph(html):
    # содержимое <script>/<style> не трогаем и не разбираем: знак «<» в коде (a < b) сбивал разбор,
    # и всё ниже скрипта оставалось без типографики
    chunks = RAW_BLOCK.split(html)
    if len(chunks) > 1:
        out, i = [], 0
        while i < len(chunks):
            out.append(typograph_html(chunks[i]))
            if i + 1 < len(chunks):
                out.append(chunks[i + 1])
            i += 3
        return ''.join(out)
    return typograph_html(html)


def typograph_html(html):
    parts = re.split(r'(<[^>]+>)', html)
    skip = 0
    out = []
    for i, part in enumerate(parts):
        if part.startswith('<'):
            tag = re.match(r'</?\s*([a-zA-Z0-9]+)', part)
            name = tag.group(1).lower() if tag else ''
            if name in ('script', 'style', 'textarea', 'title', 'svg'):
                if part.startswith('</'):
                    skip = max(0, skip - 1)
                elif not part.endswith('/>'):
                    skip += 1
            out.append(part)
        else:
            t = part if skip else typograph_text(part)
            # «сафари в <b>Дубае</b>»: короткое слово перед выделенным словом тоже не висит в конце строки
            if not skip and i + 1 < len(parts) and INLINE.match(parts[i + 1]):
                t = RE_SHORT_END.sub(r'\1' + NBSP, t)
            out.append(t)
    return ''.join(out)


def og_image(p):
    """Картинка для превью ссылки в Telegram/Instagram: assets/og/<slug>.jpg, если есть в pages.json."""
    if not p.get('og'):
        return ''
    url = 'https://barvashin.github.io/assets/og/' + p['og']
    return (f'<meta property="og:image" content="{url}">\n<meta property="og:image:width" content="1200">\n'
            f'<meta property="og:image:height" content="630">\n<meta name="twitter:card" content="summary_large_image">\n')


SITE = 'https://barvashin.github.io/'
# Коды подтверждения Google Search Console и Яндекс Вебмастера (это публичные метки, не пароли)
VERIFY = {'google-site-verification': '', 'yandex-verification': ''}
# Кто такой Рахим — для поисковиков (Google, Яндекс): имя, фото, соцсети
PERSON = {
    '@context': 'https://schema.org',
    '@graph': [
        {'@type': 'Person', '@id': SITE + '#rakhim', 'name': 'Рахим Барвашин', 'alternateName': ['Rakhim Barvashin', 'Барвашин'],
         'url': SITE, 'image': SITE + 'assets/img/1cf5b11188a0db.jpg',
         'jobTitle': 'SMM-специалист и маркетолог',
         'description': 'SMM-специалист и маркетолог: стратегия, Reels, таргет и воронки в директ. Кейсы в США, ОАЭ, Азербайджане и России.',
         'sameAs': ['https://instagram.com/rakhimbarvashin', 'https://youtube.com/@rakhimbarvashin',
                    'https://www.tiktok.com/@rakhimbarvashin', 'https://t.me/rakhimbarvashin']},
        {'@type': 'WebSite', '@id': SITE + '#site', 'url': SITE, 'name': 'Рахим Барвашин', 'inLanguage': 'ru',
         'publisher': {'@id': SITE + '#rakhim'}},
    ]}


def url_of(p):
    return SITE + ('' if p['out'] == 'index.html' else p['out'])


def head_extra(p):
    h = ''
    if p.get('noindex'):
        h += '<meta name="robots" content="noindex, follow">\n'
    if p['out'] == 'index.html':
        for k, v in VERIFY.items():
            if v:
                h += f'<meta name="{k}" content="{v}">\n'
        h += '<script type="application/ld+json">' + json.dumps(PERSON, ensure_ascii=False) + '</script>\n'
    return h


def sitemap():
    """sitemap.xml и robots.txt — чтобы Google и Яндекс нашли все страницы."""
    import datetime
    rows = []
    for p in PAGES:
        src = os.path.join(ROOT, 'src', p['slug'] + '.html')
        if p.get('noindex') or not os.path.exists(src):
            continue
        d = datetime.date.fromtimestamp(os.path.getmtime(src)).isoformat()
        pr = '1.0' if p['out'] == 'index.html' else ('0.6' if '/' in p['out'] else '0.8')
        rows.append(f'  <url><loc>{url_of(p)}</loc><lastmod>{d}</lastmod><priority>{pr}</priority></url>')
    open(os.path.join(ROOT, 'sitemap.xml'), 'w', encoding='utf-8').write(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + '\n'.join(rows) + '\n</urlset>\n')
    open(os.path.join(ROOT, 'robots.txt'), 'w', encoding='utf-8').write(
        'User-agent: *\nAllow: /\n\nSitemap: ' + SITE + 'sitemap.xml\n')


def build_redirect(p):
    """Старый адрес страницы: сразу открывает новую (метки после «?» и «#» сохраняются)."""
    to = p['redirect']
    open(os.path.join(ROOT, p['out']), 'w', encoding='utf-8').write(
        '<!doctype html>\n<html lang="ru">\n<head>\n<meta charset="utf-8">\n<title>Рахим Барвашин</title>\n'
        f'<link rel="canonical" href="{SITE}{to}">\n'
        f'<script>location.replace("{to}" + location.search + location.hash)</script>\n'
        f'<meta http-equiv="refresh" content="0; url={to}">\n</head>\n<body><a href="{to}">Открыть страницу</a></body>\n</html>\n')
    return p['out']


def build(p):
    if p.get('redirect'):
        return build_redirect(p)
    src = os.path.join(ROOT, 'src', p['slug'] + '.html')
    if not os.path.exists(src):
        return None
    root = '../' * p['out'].count('/')
    content = open(src, encoding='utf-8').read()
    content = re.sub(r'\{\{CTA(?:\|([^}]*))?\}\}', lambda m: CTA.replace('{{CTA_TITLE}}', m.group(1) or CTA_DEFAULT), content)
    content = content.replace('{{MINI_NOTE}}', buy_note('oferta', ty=True)).replace('{{VORONKA_NOTE}}', buy_note('voronka'))
    content = content.replace('{{MINI_BUY}}', MINI_BUY.replace('&', '&amp;')).replace('{{VORONKA_BUY}}', VORONKA_BUY).replace('{{TG_WRITE}}', TG_WRITE).replace('{{TG_HANDLE}}', TG_HANDLE).replace('{{ROOT}}', root)
    html = (TPL.replace('{{LEGAL}}', legal(p)).replace('{{EMAIL}}', LEGAL.EMAIL).replace('{{TG_WRITE}}', TG_WRITE).replace('{{TG_HANDLE}}', TG_HANDLE).replace('{{CONTENT}}', content)
               .replace('{{URL}}', url_of(p)).replace('{{HEADX}}', head_extra(p))
               .replace('{{OGIMG}}', og_image(p))
               .replace('{{TITLE}}', p['title'])
               .replace('{{DESC}}', p['desc'])
               .replace('{{PAGE}}', p['css'])
               .replace('{{ROOT}}', root))
    act = p.get('active')
    if act in NAV:
        href = root + NAV[act]
        html = html.replace(f'<a href="{href}">', f'<a class="is-active" href="{href}" aria-current="page">', 1)
        if act == 'mentorship':
            html = html.replace(f'<a class="nav-drop__btn" href="{href}">', f'<a class="nav-drop__btn is-active" href="{href}" aria-current="page">', 1)
    html = stamp(html, root)
    i = html.find('<body')
    html = html[:i] + typograph(html[i:]) if i != -1 else typograph(html)
    out = os.path.join(ROOT, p['out'])
    os.makedirs(os.path.dirname(out), exist_ok=True)
    open(out, 'w', encoding='utf-8').write(html)
    return p['out']


if __name__ == '__main__':
    # Сначала стираем из картинок GPS, модель телефона и дату съёмки — на сайт они не попадают
    import subprocess
    subprocess.run([sys.executable, '-I', os.path.join(ROOT, 'tools', 'strip_meta.py')], check=True)
    LEGAL.write_src()
    only = set(sys.argv[1:])
    sitemap()
    done = [build(p) for p in PAGES if not only or p['slug'] in only]
    print('собрано:', ', '.join(d for d in done if d) or 'ничего')
