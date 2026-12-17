#!/usr/bin/env bash
# Lataa karttapohjan (OpenStreetMap-aineisto, Protomaps-muoto) omalle palvelimelle.
# Ajetaan kerran palvelimella. Tämän jälkeen kartta ei hae mitään ulkopuolelta.
#
# Käyttö: scripts/hae_kartta.sh [BBOX] [MAXZOOM]
#   BBOX oletuksena Suomi ja lähialueet: 19.0,59.3,32.0,70.2 (lon_min,lat_min,lon_max,lat_max)
#   MAXZOOM oletuksena 14 (n. 1–2 Gt). 12 riittää usein ja on selvästi pienempi.
set -euo pipefail

BBOX="${1:-19.0,59.3,32.0,70.2}"
MAXZOOM="${2:-14}"
KOHDE="${KARTTA_DIR:-$(dirname "$0")/../data/kartta}"
PMTILES_VERSIO="1.28.0"

mkdir -p "$KOHDE"
cd "$KOHDE"

case "$(uname -m)" in
  x86_64) ARCH=x86_64 ;;
  aarch64|arm64) ARCH=arm64 ;;
  *) echo "Tuntematon arkkitehtuuri $(uname -m)"; exit 1 ;;
esac

if [ ! -x ./pmtiles ]; then
  echo "Ladataan pmtiles-työkalu..."
  curl -fsSL -o pmtiles.tar.gz \
    "https://github.com/protomaps/go-pmtiles/releases/download/v${PMTILES_VERSIO}/go-pmtiles_${PMTILES_VERSIO}_Linux_${ARCH}.tar.gz"
  tar xzf pmtiles.tar.gz pmtiles && rm pmtiles.tar.gz
fi

# Uusin päivittäinen koko maailman koonti; siitä irrotetaan vain rajattu alue.
PVM="${KARTTA_PVM:-$(date -u -d 'yesterday' +%Y%m%d)}"
echo "Irrotetaan alue $BBOX, zoom 0-$MAXZOOM koonnista $PVM..."
./pmtiles extract "https://build.protomaps.com/${PVM}.pmtiles" kartta.uusi.pmtiles --bbox="$BBOX" --maxzoom="$MAXZOOM"
mv kartta.uusi.pmtiles kartta.pmtiles

if [ ! -d fonts ]; then
  echo "Ladataan fontit ja symbolit..."
  curl -fsSL -o assets.tar.gz https://github.com/protomaps/basemaps-assets/archive/refs/heads/main.tar.gz
  tar xzf assets.tar.gz
  mv basemaps-assets-main/fonts basemaps-assets-main/sprites .
  rm -rf basemaps-assets-main assets.tar.gz
fi

ls -lh kartta.pmtiles
echo "Valmis. Käynnistä palvelu uudelleen, jos kartta ei näy."
