#!/usr/bin/env python3
"""Стирает из картинок скрытые данные: GPS-координаты, модель телефона, дату съёмки, XMP, комментарии.

Использование:  python3 -I tools/strip_meta.py            — все картинки в assets/
                python3 -I tools/strip_meta.py файл ...    — только эти файлы
Без потери качества: пиксели не пересжимаются. Цветовой профиль (ICC) остаётся.
Если у JPEG в скрытых данных записан поворот, картинка сначала поворачивается по-настоящему
(sips), иначе после очистки она легла бы боком.
Запускается автоматически из tools/build.py, так что на сайт метаданные не попадают.
"""
import os, struct, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROT = {3: '180', 6: '90', 8: '270'}


def jpeg_orientation(d):
    i = 2
    while i < len(d) - 4 and d[i] == 0xFF:
        m = d[i + 1]
        L = struct.unpack('>H', d[i + 2:i + 4])[0]
        if m == 0xE1 and d[i + 4:i + 10] == b'Exif\0\0':
            b = d[i + 10:i + 2 + L]
            e = '<' if b[:2] == b'II' else '>'
            try:
                off = struct.unpack(e + 'I', b[4:8])[0]
                n = struct.unpack(e + 'H', b[off:off + 2])[0]
                for k in range(n):
                    p = off + 2 + 12 * k
                    if struct.unpack(e + 'H', b[p:p + 2])[0] == 0x0112:
                        return struct.unpack(e + 'H', b[p + 8:p + 10])[0]
            except Exception:
                return None
        if m == 0xDA:
            break
        i += 2 + L
    return None


def strip_jpeg(d):
    out = bytearray(d[:2])
    i = 2
    while i < len(d) - 4 and d[i] == 0xFF:
        m = d[i + 1]
        if m == 0xDA:  # дальше сами пиксели — копируем как есть
            out += d[i:]
            return bytes(out)
        L = struct.unpack('>H', d[i + 2:i + 4])[0]
        seg = d[i:i + 2 + L]
        drop = (m == 0xE1) or (m == 0xED) or (m == 0xFE) or (0xE3 <= m <= 0xEF and m != 0xEE)
        if not drop:
            out += seg
        i += 2 + L
    out += d[i:]
    return bytes(out)


def strip_png(d):
    out = bytearray(d[:8])
    i = 8
    while i < len(d):
        L = struct.unpack('>I', d[i:i + 4])[0]
        t = d[i + 4:i + 8]
        if t not in (b'eXIf', b'tEXt', b'iTXt', b'zTXt', b'tIME'):
            out += d[i:i + 12 + L]
        i += 12 + L
    return bytes(out)


def strip_webp(d):
    chunks = []
    i = 12
    while i < len(d) - 8:
        t = d[i:i + 4]
        L = struct.unpack('<I', d[i + 4:i + 8])[0]
        chunks.append((t, d[i + 8:i + 8 + L]))
        i += 8 + L + (L & 1)
    keep = []
    for t, c in chunks:
        if t in (b'EXIF', b'XMP '):
            continue
        if t == b'VP8X':
            c = bytes([c[0] & ~0x0C]) + c[1:]  # снять флаги EXIF и XMP
        keep.append((t, c))
    body = b''.join(t + struct.pack('<I', len(c)) + c + (b'\0' if len(c) & 1 else b'') for t, c in keep)
    return b'RIFF' + struct.pack('<I', 4 + len(body)) + b'WEBP' + body


def clean(path):
    d = open(path, 'rb').read()
    if d[:3] == b'\xff\xd8\xff':
        o = jpeg_orientation(d)
        if o in ROT:
            subprocess.run(['sips', '-r', ROT[o], '-s', 'formatOptions', '92', path], capture_output=True)
            d = open(path, 'rb').read()
        new = strip_jpeg(d)
    elif d[:8] == b'\x89PNG\r\n\x1a\n':
        new = strip_png(d)
    elif d[:4] == b'RIFF' and d[8:12] == b'WEBP':
        new = strip_webp(d)
    else:
        return False
    if new != d:
        open(path, 'wb').write(new)
        return True
    return False


if __name__ == '__main__':
    files = sys.argv[1:]
    if not files:
        for base, _, names in os.walk(os.path.join(ROOT, 'assets')):
            for n in names:
                if n.lower().endswith(('.jpg', '.jpeg', '.png', '.webp')):
                    files.append(os.path.join(base, n))
    changed = [f for f in files if clean(f)]
    if changed:
        print('метаданные стёрты:', len(changed))
