#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.8"
# dependencies = ["pillow>=10"]
# ///
"""
Generate the published gallery photos from the originals.

The (high resolution) originals are not versioned: they are kept as a local
backup in ``web/galleries-originals/``, which is in ``.gitignore``. This
script generates a lightweight WebP version of each photo in
``web/galleries/`` (by default, at most 1280px, which is Nikola's
``MAX_IMAGE_SIZE``), keeping the EXIF data so ``GALLERY_SORT_BY_DATE`` keeps
working. Those are the photos that get committed and that Nikola publishes.

Usage:

    uv run tools/optimize_images.py web/galleries-originals --web web/galleries

Each gallery's ``index.txt`` is versioned separately in ``web/galleries/``;
its ``previewimage`` must point to the ``.webp`` file. Videos and other
non-image files are ignored.

The script is incremental: it does not process a photo again if the
destination is newer than the original. At the end it prints the size of
the originals and of the lightweight versions.

uv installs Pillow (with WebP support) automatically.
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
        # Rotate the pixels according to the EXIF orientation and reset it,
        # so neither Nikola nor the browser apply it again.
        im = ImageOps.exif_transpose(im)
        if EXIF_ORIENTATION in exif:
            exif[EXIF_ORIENTATION] = 1
        if im.mode not in ('RGB', 'RGBA'):
            im = im.convert('RGB')
        im.thumbnail((max_size, max_size), Image.LANCZOS)
        # Write to a temporary file and rename it, so an interrupted run does
        # not leave a broken .webp behind that would be skipped later.
        tmp = dst + '.tmp'
        im.save(tmp, 'WEBP', quality=quality, method=6, exif=exif.tobytes())
        os.replace(tmp, dst)


def process(src, dst, max_size, quality):
    if not is_fresh(src, dst):
        make_web_version(src, dst, max_size, quality)
    return os.path.getsize(src), os.path.getsize(dst)


def main():
    parser = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    parser.add_argument('source', help='folder with one subfolder per gallery, containing the originals')
    parser.add_argument('--web', required=True, help='destination of the lightweight versions (WebP)')
    parser.add_argument('--max-size', type=int, default=1280, help='longest side of the lightweight version (default: 1280)')
    parser.add_argument('--quality', type=int, default=85,
                        help='WebP quality (default: 85; Nikola saves it again at 80)')
    parser.add_argument('-j', '--jobs', type=int, default=os.cpu_count(),
                        help='parallel processes (default: number of CPUs)')
    args = parser.parse_args()

    if not features.check('webp'):
        sys.exit('Pillow has no WebP support.')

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
                print('WARNING: {} and {} produce the same name; skipping the second one'.format(seen[key], src))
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
                print('ERROR processing {}: {}'.format(futures[future], exc))
                continue
            count += 1
            total_src += src_size
            total_web += web_size
            if count % 100 == 0:
                print('{}/{} photos'.format(count, len(tasks)), flush=True)

    print('{} photos'.format(count))
    print('Originals:              {}'.format(human(total_src)))
    print('Lightweight versions:   {} ({:.0%} of the original)'.format(
        human(total_web), total_web / total_src if total_src else 0))


if __name__ == '__main__':
    main()
