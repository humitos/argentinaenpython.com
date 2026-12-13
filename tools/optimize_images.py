#!/usr/bin/env python3
"""
Prepara las fotos de las galerías para publicar el sitio en Read the Docs.

Las fotos originales (en alta) NO están en el repositorio: viven en tu disco
y en el bucket. Este script toma esa carpeta de originales y genera dos cosas:

1. ``--web``: versiones livianas en WebP (por defecto, máximo 1280px, que es
   el ``MAX_IMAGE_SIZE`` de Nikola) con los datos EXIF conservados, para que
   ``GALLERY_SORT_BY_DATE`` siga funcionando. Esta carpeta se empaqueta en un
   ``.tar`` que el build de Read the Docs descarga en ``web/galleries/``.

2. ``--originals``: una copia de los originales con nombres normalizados a
   ``<nombre>.jpg``, que es lo que se sube al bucket. La galería enlaza cada
   foto a ``ORIGINALS_URL/galeria/<galería>/<nombre>.jpg``. Los JPEG se copian
   tal cual (byte a byte); otros formatos se convierten a JPEG de calidad 95.

Uso:

    python3 tools/optimize_images.py ~/fotos/galleries \\
        --web build/galleries-web --originals build/originales/galeria

El script es incremental: no vuelve a procesar una foto si el destino es más
nuevo que el original. Al final imprime cuánto ocupaban los originales y
cuánto ocupan las versiones livianas.

Requiere Pillow con soporte WebP (``python3 -c "from PIL import features;
print(features.check('webp'))"``).
"""

import argparse
import os
import shutil
import sys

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
        im.save(dst, 'WEBP', quality=quality, method=6, exif=exif.tobytes())


def make_original_copy(src, dst):
    ext = os.path.splitext(src)[1].lower()
    if ext in ('.jpg', '.jpeg'):
        shutil.copy2(src, dst)
    else:
        with Image.open(src) as im:
            exif = im.getexif()
            im.convert('RGB').save(dst, 'JPEG', quality=95, exif=exif.tobytes())


def main():
    parser = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    parser.add_argument('source', help='carpeta con una subcarpeta por galería, con los originales')
    parser.add_argument('--web', required=True, help='destino de las versiones livianas (WebP)')
    parser.add_argument('--originals', help='destino de los originales normalizados a .jpg para subir al bucket')
    parser.add_argument('--max-size', type=int, default=1280, help='lado mayor de la versión liviana (default: 1280)')
    parser.add_argument('--quality', type=int, default=85,
                        help='calidad WebP (default: 85; Nikola la vuelve a guardar a 80)')
    args = parser.parse_args()

    if not features.check('webp'):
        sys.exit('Pillow no tiene soporte WebP.')

    total_src = total_web = count = 0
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
            web_dst = os.path.join(web_dir, stem + '.webp')
            if not is_fresh(src, web_dst):
                try:
                    make_web_version(src, web_dst, args.max_size, args.quality)
                except OSError as exc:
                    print('ERROR procesando {}: {}'.format(src, exc))
                    continue

            if args.originals:
                orig_dir = os.path.join(args.originals, rel_dir)
                os.makedirs(orig_dir, exist_ok=True)
                orig_dst = os.path.join(orig_dir, stem + '.jpg')
                if not is_fresh(src, orig_dst):
                    make_original_copy(src, orig_dst)

            count += 1
            total_src += os.path.getsize(src)
            total_web += os.path.getsize(web_dst)

    print('{} fotos'.format(count))
    print('Originales:        {}'.format(human(total_src)))
    print('Versiones livianas: {} ({:.0%} del original)'.format(
        human(total_web), total_web / total_src if total_src else 0))


if __name__ == '__main__':
    main()
