#!/usr/bin/env python3
"""Публикация сайта на GitHub: туда уходит ТОЛЬКО готовый сайт.

Рабочая папка site/ (заготовки src/, скрипты tools/, история правок, пометки в коде) остаётся
только на этом компьютере. На GitHub отправляется чистая копия из папки ../_публикация:
  • готовые страницы, стили, скрипты и только те картинки, которые реально используются;
  • без комментариев в HTML, CSS и JS (служебные пометки не видны никому);
  • файлы для Google, Яндекса и IndexNow, sitemap.xml, robots.txt;
  • одна нейтральная подпись «Обновление сайта», без описания, что и зачем меняли.

Запуск:  python3 -I tools/publish.py            — собрать чистую копию и показать, что изменится
         python3 -I tools/publish.py --push     — то же + отправить на GitHub
"""
import json, os, re, shutil, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(os.path.dirname(ROOT), '_публикация')
REMOTE = 'https://github.com/barvashin/barvashin.github.io.git'
MESSAGE = 'Обновление сайта'

ESBUILD_CANDIDATES = [
    os.path.expanduser('~/Downloads/Reels/работа/remotion/node_modules/.bin/esbuild'),
]


def esbuild_bin():
    for p in ESBUILD_CANDIDATES:
        if os.path.exists(p):
            return [p]
    found = shutil.which('esbuild')
    if found:
        return [found]
    sys.exit('Нет esbuild: он нужен, чтобы убрать комментарии из CSS и JS. Установи: npm i -g esbuild')


def minify(code, loader):
    """Убирает комментарии и лишние пробелы, смысл кода не меняется (esbuild --minify-whitespace)."""
    r = subprocess.run(esbuild_bin() + [f'--loader={loader}', '--minify-whitespace', '--legal-comments=none',
                                        '--log-level=error', '--charset=utf8'],
                       input=code, capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit(f'esbuild не смог обработать {loader}:\n{r.stderr[-800:]}')
    return r.stdout.rstrip('\n')


def clean_html(html):
    # Встроенные скрипты и стили — через esbuild; JSON-LD и прочие данные не трогаем
    def script(m):
        attrs, body = m.group(1), m.group(2)
        if re.search(r'\bsrc=', attrs) or re.search(r'type=["\'](?!text/javascript|module)', attrs) or not body.strip():
            return m.group(0)
        return f'<script{attrs}>{minify(body, "js")}</script>'
    html = re.sub(r'<script([^>]*)>(.*?)</script>', script, html, flags=re.S | re.I)
    html = re.sub(r'<style([^>]*)>(.*?)</style>', lambda m: f'<style{m.group(1)}>{minify(m.group(2), "css")}</style>',
                  html, flags=re.S | re.I)
    # HTML-комментарии (вне <script>, там они уже убраны)
    parts = re.split(r'(<script[^>]*>.*?</script>)', html, flags=re.S | re.I)
    parts = [p if p.lower().startswith('<script') else re.sub(r'<!--(?!\[if).*?-->\n?', '', p, flags=re.S) for p in parts]
    html = ''.join(parts)
    return re.sub(r'\n[ \t]*\n+', '\n', html)


def public_pages():
    pages = [p['out'] for p in json.load(open(os.path.join(ROOT, 'tools', 'pages.json'), encoding='utf-8'))]
    extra = [f for f in os.listdir(ROOT)
             if re.fullmatch(r'google[0-9a-f]+\.html|yandex_[0-9a-f]+\.html|[0-9a-f]{32}\.txt', f)]
    extra += [f for f in ('robots.txt', 'sitemap.xml', '.nojekyll') if os.path.exists(os.path.join(ROOT, f))]
    return [p for p in pages if os.path.exists(os.path.join(ROOT, p))], extra


def used_assets(texts):
    """Только те файлы из assets/, на которые есть ссылка в страницах, стилях или скриптах."""
    all_assets = []
    for base, _, names in os.walk(os.path.join(ROOT, 'assets')):
        for n in names:
            if n != '.DS_Store':
                all_assets.append(os.path.relpath(os.path.join(base, n), ROOT))
    blob = '\n'.join(texts)
    used, changed = set(), True
    while changed:  # стили ссылаются на шрифты и картинки — проходим, пока список растёт
        changed = False
        for a in all_assets:
            if a in used:
                continue
            if a in blob or os.path.basename(a) in blob:
                used.add(a)
                changed = True
                if a.endswith(('.css', '.js', '.svg')):
                    blob += '\n' + open(os.path.join(ROOT, a), encoding='utf-8', errors='ignore').read()
    return sorted(used), sorted(set(all_assets) - used)


def main():
    push = '--push' in sys.argv
    subprocess.run([sys.executable, '-I', os.path.join(ROOT, 'tools', 'build.py')], check=True)
    pages, extra = public_pages()
    texts = [open(os.path.join(ROOT, p), encoding='utf-8').read() for p in pages]
    assets, skipped = used_assets(texts)

    os.makedirs(OUT, exist_ok=True)
    for entry in os.listdir(OUT):  # очищаем всё, кроме истории git
        if entry != '.git':
            p = os.path.join(OUT, entry)
            shutil.rmtree(p) if os.path.isdir(p) else os.remove(p)

    for rel in pages + extra + assets:
        src, dst = os.path.join(ROOT, rel), os.path.join(OUT, rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        if rel.endswith('.html') and rel in pages:
            open(dst, 'w', encoding='utf-8').write(clean_html(open(src, encoding='utf-8').read()))
        elif rel.endswith('.css'):
            open(dst, 'w', encoding='utf-8').write(minify(open(src, encoding='utf-8').read(), 'css'))
        elif rel.endswith('.js'):
            open(dst, 'w', encoding='utf-8').write(minify(open(src, encoding='utf-8').read(), 'js'))
        else:
            shutil.copy2(src, dst)

    # Проверка: в чистой копии не должно остаться комментариев и заготовок
    bad = []
    for base, _, names in os.walk(OUT):
        if '/.git' in base:
            continue
        for n in names:
            if n.endswith(('.html', '.css', '.js')):
                t = open(os.path.join(base, n), encoding='utf-8').read()
                if re.search(r'<!--(?!\[if)|/\*|\{\{', t):
                    bad.append(os.path.relpath(os.path.join(base, n), OUT))
    if bad:
        sys.exit('В чистой копии остались комментарии или заготовки: ' + ', '.join(bad))

    print(f'чистая копия: {len(pages)} страниц, {len(extra)} служебных файлов, {len(assets)} файлов assets')
    if skipped:
        print(f'не используются на сайте и не публикуются: {len(skipped)} файлов assets')

    if not os.path.isdir(os.path.join(OUT, '.git')):
        subprocess.run(['git', 'init', '-q', '-b', 'main'], cwd=OUT, check=True)
        subprocess.run(['git', 'remote', 'add', 'origin', REMOTE], cwd=OUT, check=True)
    subprocess.run(['git', 'config', 'user.name', 'barvashin'], cwd=OUT, check=True)
    subprocess.run(['git', 'config', 'user.email', '355919025+barvashin@users.noreply.github.com'], cwd=OUT, check=True)
    subprocess.run(['git', 'add', '-A'], cwd=OUT, check=True)
    st = subprocess.run(['git', 'status', '--short'], cwd=OUT, capture_output=True, text=True).stdout
    if not st.strip():
        print('изменений нет')
        return
    print(f'изменится файлов: {len(st.splitlines())}')
    if not push:
        print('на GitHub не отправлено (запусти с --push)')
        return
    subprocess.run(['git', 'commit', '-q', '-m', MESSAGE], cwd=OUT, check=True)
    subprocess.run(['git', 'push', '-q', 'origin', 'main'], cwd=OUT, check=True)
    print('отправлено на GitHub')


if __name__ == '__main__':
    main()
