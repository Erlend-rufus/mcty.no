#!/bin/bash
# Henter ferdige resultater inn i Higgsfield-sandkassen, gjør dem om til JPEG og pakker dem i én fil.
# Resultatverten er sperret fra byggemaskinen, så bildene må ut via sandkassen (se README.md).
#
#   HF_PREFIKS=https://<resultatvert>/<brukermappe> Q=92 ./hent.sh b1 b1.lst
#
# b1.lst har én linje per bilde: "<navn> <siste del av result_url fra jobs_wait>".
# Skriver b1/<navn>.jpg og b1.tar. Arkivet lastes opp med en adresse fra media_upload (filnavn b1.tar):
#   curl -f -X PUT -H 'Content-Type: application/octet-stream' --upload-file b1.tar '<upload_url>'
# Hver adresse kan bare brukes én gang.
set -u
m=$1
mkdir -p "$m"
while read -r n u; do
  [ -z "$n" ] && continue
  ( curl -sf -m 100 -o "$m/$n.png" "$HF_PREFIKS/$u" && python3 -c "
from PIL import Image
im = Image.open('$m/$n.png').convert('RGB'); print('$n', im.size); im.save('$m/$n.jpg', quality=${Q:-93})" && rm "$m/$n.png" ) &
done < "$2"
wait
tar cf "$m.tar" "$m"/*.jpg
ls -la "$m.tar"
