#!/bin/bash
#
# Descarga las versiones livianas de las fotos de las galerías y las pone en
# web/galleries/, junto a los index.txt que sí están en el repositorio.
# Lo usa el build de Read the Docs (ver .readthedocs.yaml); el .tar lo genera
# y sube tools/publish-photos.sh.

set -e

GALLERIES_TARBALL_URL="${GALLERIES_TARBALL_URL:-https://fotos.argentinaenpython.com/build/galleries-web.tar}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"

echo "Descargando $GALLERIES_TARBALL_URL"
curl --fail --silent --show-error --location "$GALLERIES_TARBALL_URL" \
    | tar -x --no-same-owner -C "$ROOT/web/galleries"
echo "Fotos en web/galleries: $(find "$ROOT/web/galleries" -name '*.webp' | wc -l)"
