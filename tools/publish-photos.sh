#!/bin/bash
#
# Publica las fotos de las galerías en el bucket.
#
# Uso: tools/publish-photos.sh ~/fotos/galleries
#
# 1. Genera las versiones livianas (WebP) y la copia de originales con
#    tools/optimize_images.py, en build/photos/.
# 2. Sube los originales a  $BUCKET/originales/galeria/<galería>/<foto>.jpg
#    (lo que la galería enlaza como "Ver original en alta").
# 3. Sube build/photos/galleries-web.tar, que el build de Read the Docs
#    descarga y descomprime en web/galleries/ (ver tools/fetch-galleries.sh).
#
# Las credenciales se sacan de Bitwarden igual que en web/deploy-aws.sh.

set -e

SOURCE="${1:?Uso: $0 <carpeta con las galerías originales>}"
BUCKET="${BUCKET:-s3://humitos-sites/apps/argentinaenpython}"
CLOUDFRONT_DISTRIBUTION="${CLOUDFRONT_DISTRIBUTION:-EKTBPXJN42478}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
BUILD="$ROOT/build/photos"

python3 "$ROOT/tools/optimize_images.py" "$SOURCE" \
    --web "$BUILD/galleries-web" \
    --originals "$BUILD/originales/galeria"

tar -C "$BUILD/galleries-web" -cf "$BUILD/galleries-web.tar" .
echo "galleries-web.tar: $(du -h "$BUILD/galleries-web.tar" | cut -f1)"

export BW_SESSION=`bw unlock --raw`
export AWS_ACCESS_KEY_ID=`bw get item 2de9857c-c7d7-45d3-b7f4-ae5500daf50c | jq --raw-output ".fields[0].value"`
export AWS_SECRET_ACCESS_KEY=`bw get item 2de9857c-c7d7-45d3-b7f4-ae5500daf50c | jq --raw-output ".fields[1].value"`

aws s3 sync --acl public-read "$BUILD/originales/" "$BUCKET/originales/"
aws s3 cp --acl public-read "$BUILD/galleries-web.tar" "$BUCKET/build/galleries-web.tar"
aws cloudfront create-invalidation --distribution-id "$CLOUDFRONT_DISTRIBUTION" --paths "/build/*"

unset BW_SESSION
unset AWS_ACCESS_KEY_ID
unset AWS_SECRET_ACCESS_KEY
