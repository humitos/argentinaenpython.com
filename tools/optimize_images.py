#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.8"
# dependencies = ["pillow>=10"]
# ///
"""
Genera las fotos de las galerías que se publican, a partir de los originales.

Los originales (en alta) no se versionan: quedan como backup local en
``web/galleries-originals/``, que está en el ``.gitignore``. Este script
genera en ``web/galleries/`` una versión liviana de cada foto en WebP (por
defecto, máximo 1280px, que es el ``MAX_IMAGE_SIZE`` de Nikola), conservando
los datos EXIF para que ``GALLERY_SORT_BY_DATE`` siga funcionando. Esas son
las fotos que se commitean y que Nikola publica.

Uso:

    uv run tools/optimize_images.py web/galleries-originals --web web/galleries

Los ``index.txt`` de cada galería se versionan aparte en ``web/galleries/``;
el ``previewimage`` tiene que apuntar al ``.webp``. Los videos y otros
archivos que no son imágenes se ignoran.

El script es incremental: no vuelve a procesar una foto si el destino es más
nuevo que el original. Al final imprime cuánto ocupaban los originales y
cuánto ocupan las versiones livianas.

uv instala Pillow (con soporte WebP) automáticamente.
"""

import argparse
import os
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed

from PIL import Image, ImageOps, features

IMAGE_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.tif', '.tiff', '.bmp'}
EXIF_ORIENTATION = 0x0112


def human(size):
    for unit in ('B', 'KB', 'MB', 'GB'):
        if size < 1024 or unit == 'GB':
            return '{:.1f}{}'.format(size, unit)
        size /= 1024.0


def is_fresh(src, dst):
    return os.path.exists(dst) and os.path.getmtime(dst) >= os.path.getmtime(src)


def make_web_version(src, dst, max_size, quality):
    with Image.open(src) as im:
        exif = im.getexif()
        # Rotamos los pixeles según la orientación EXIF y la reseteamos, para
        # que ni Nikola ni el navegador la vuelvan a aplicar.
        im = ImageOps.exif_transpose(im)
        if EXIF_ORIENTATION in exif:
            exif[EXIF_ORIENTATION] = 1
        if im.mode not in ('RGB', 'RGBA'):
            im = im.convert('RGB')
        im.thumbnail((max_size, max_size), Image.LANCZOS)
        # Escribimos a un temporal y lo renombramos, para que una ejecución
        # cortada a la mitad no deje un .webp roto que después se saltee.
        tmp = dst + '.tmp'
        im.save(tmp, 'WEBP', quality=quality, method=6, exif=exif.tobytes())
        os.replace(tmp, dst)


def process(src, dst, max_size, quality):
    if not is_fresh(src, dst):
        make_web_version(src, dst, max_size, quality)
    return os.path.getsize(src), os.path.getsize(dst)


def main():
    parser = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    parser.add_argument('source', help='carpeta con una subcarpeta por galería, con los originales')
    parser.add_argument('--web', required=True, help='destino de las versiones livianas (WebP)')
    parser.add_argument('--max-size', type=int, default=1280, help='lado mayor de la versión liviana (default: 1280)')
    parser.add_argument('--quality', type=int, default=85,
                        help='calidad WebP (default: 85; Nikola la vuelve a guardar a 80)')
    parser.add_argument('-j', '--jobs', type=int, default=os.cpu_count(),
                        help='procesos en paralelo (default: cantidad de CPUs)')
    args = parser.parse_args()

    if not features.check('webp'):
        sys.exit('Pillow no tiene soporte WebP.')

    tasks = []
    seen = {}
    for root, _, files in os.walk(args.source):
        for name in sorted(files):
            stem, ext = os.path.splitext(name)
            if ext.lower() not in IMAGE_EXTENSIONS:
                continue
            src = os.path.join(root, name)
            rel_dir = os.path.relpath(root, args.source)

            key = os.path.join(rel_dir, stem)
            if key in seen:
                print('AVISO: {} y {} generan el mismo nombre; salteo el segundo'.format(seen[key], src))
                continue
            seen[key] = src

            web_dir = os.path.join(args.web, rel_dir)
            os.makedirs(web_dir, exist_ok=True)
            tasks.append((src, os.path.join(web_dir, stem + '.webp')))

    total_src = total_web = count = 0
    with ProcessPoolExecutor(max_workers=args.jobs) as executor:
        futures = {
            executor.submit(process, src, dst, args.max_size, args.quality): src
            for src, dst in tasks
        }
        for future in as_completed(futures):
            try:
                src_size, web_size = future.result()
            except Exception as exc:
                print('ERROR procesando {}: {}'.format(futures[future], exc))
                continue
            count += 1
            total_src += src_size
            total_web += web_size
            if count % 100 == 0:
                print('{}/{} fotos'.format(count, len(tasks)), flush=True)

    print('{} fotos'.format(count))
    print('Originales:        {}'.format(human(total_src)))
    print('Versiones livianas: {} ({:.0%} del original)'.format(
        human(total_web), total_web / total_src if total_src else 0))


if __name__ == '__main__':
    main()
