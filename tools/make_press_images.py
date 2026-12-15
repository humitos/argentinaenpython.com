#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.8"
# dependencies = ["pillow>=10"]
# ///
"""
Genera las imágenes completas (sin recortar) de la página de prensa.

La página de prensa (``web/stories/historia-prensa.rst``) muestra miniaturas
``<nombre>-340x255.webp`` y promete que quitando el ``-340x255`` del nombre se
obtiene la imagen completa en su tamaño real. Los originales están en
``web/originals/historia/prensa/`` (PNG/JPG, ~210MB, no se publican); este
script genera en ``web/files/historia/prensa/`` una versión liviana de cada uno
con el mismo tamaño en pixeles:

- ``<nombre>.webp`` en general;
- ``<nombre>.jpg`` (y su miniatura ``<nombre>-340x255.jpg``) para las capturas
  más altas que 16383px, que es el máximo que admite WebP.

``2018_enero_0.jpg`` se publica como ``2018_enero_0b`` para no pisarse con la
PNG del mismo nombre (igual que su miniatura).

Uso:

    uv run tools/make_press_images.py

El script es incremental: no vuelve a procesar una imagen si el destino es más
nuevo que el original.
"""

import argparse
import os
import sys
from concurrent.futures import ProcessPoolExecutor

from PIL import Image

Image.MAX_IMAGE_PIXELS = None

WEBP_MAX_SIZE = 16383
THUMBNAIL_SIZE = (340, 255)
RENAMES = {'2018_enero_0.jpg': '2018_enero_0b'}


def output_name(filename):
    if filename in RENAMES:
        return RENAMES[filename]
    return os.path.splitext(filename)[0]


def is_fresh(src, dst):
    return os.path.exists(dst) and os.path.getmtime(dst) >= os.path.getmtime(src)


def make_thumbnail(im):
    # Igual que el ``convert -resize 340x -crop 340x255+0`` original.
    width, height = THUMBNAIL_SIZE
    resized = im.resize((width, round(im.height * width / im.width)), Image.LANCZOS)
    return resized.crop((0, 0, width, min(height, resized.height)))


def process(src, output_dir, quality):
    name = output_name(os.path.basename(src))
    with Image.open(src) as im:
        too_big = max(im.size) > WEBP_MAX_SIZE
        ext = '.jpg' if too_big else '.webp'
        dst = os.path.join(output_dir, name + ext)
        if is_fresh(src, dst):
            return dst, False
        has_alpha = im.mode in ('RGBA', 'LA', 'P')
        im = im.convert('RGBA' if has_alpha and not too_big else 'RGB')
        if too_big:
            im.save(dst, 'JPEG', quality=quality, optimize=True, progressive=True)
            thumbnail = os.path.join(output_dir, name + '-340x255.jpg')
            make_thumbnail(im).save(thumbnail, 'JPEG', quality=quality, optimize=True)
        else:
            im.save(dst, 'WEBP', quality=quality, method=6)
    return dst, True


def main():
    parser = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    parser.add_argument('--originals', default='web/originals/historia/prensa')
    parser.add_argument('--output', default='web/files/historia/prensa')
    parser.add_argument('--quality', type=int, default=85)
    args = parser.parse_args()

    sources = sorted(
        os.path.join(args.originals, f)
        for f in os.listdir(args.originals)
        if f.lower().endswith(('.png', '.jpg', '.jpeg'))
    )
    with ProcessPoolExecutor() as executor:
        futures = [executor.submit(process, s, args.output, args.quality) for s in sources]
        results = [f.result() for f in futures]

    created = [dst for dst, done in results if done]
    total = sum(os.path.getsize(dst) for dst, _ in results)
    print('{} imágenes ({} nuevas), {:.1f}MB'.format(len(results), len(created), total / 2**20))
    for dst, _ in results:
        if dst.endswith('.jpg'):
            print('  en JPEG por ser más alta que {}px: {}'.format(WEBP_MAX_SIZE, dst))
    return 0


if __name__ == '__main__':
    sys.exit(main())
