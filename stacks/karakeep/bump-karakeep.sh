#!/usr/bin/env bash
set -euo pipefail

if [[ $# -lt 1 ]]; then
  echo "Użycie: $0 <wersja> [ścieżka_do_compose]"
  echo "Przykład: $0 0.35.0 ./compose.yml"
  exit 1
fi

VERSION="${1#v}" # usuwa ewentualne początkowe "v"
TARGET_FILE="${2:-karakeep/compose.yml}"
TMP_FILE="$(mktemp)"
trap 'rm -f "$TMP_FILE"' EXIT

UPSTREAM_URL="https://raw.githubusercontent.com/karakeep-app/karakeep/refs/tags/v${VERSION}/docker/docker-compose.yml"

echo "==> Pobieranie compose dla Karakeep v${VERSION}..."
curl -fsSL "$UPSTREAM_URL" -o "$TMP_FILE"

echo "==> Przypinanie wersji karakeep -> ${VERSION}..."
sed -i "s|\${KARAKEEP_VERSION:-release}|${VERSION}|g" "$TMP_FILE"

echo "==> Pobieranie aktualnego digestu ghcr.io/karakeep-app/karakeep-chrome:release..."
TOKEN="$(curl -fsSL "https://ghcr.io/token?scope=repository:karakeep-app/karakeep-chrome:pull" \
  | sed -n 's/.*"token":"\([^"]*\)".*/\1/p')"

CHROME_DIGEST="$(curl -fsSI \
  -H "Authorization: Bearer ${TOKEN}" \
  -H "Accept: application/vnd.oci.image.index.v1+json, application/vnd.docker.distribution.manifest.list.v2+json, application/vnd.docker.distribution.manifest.v2+json" \
  "https://ghcr.io/v2/karakeep-app/karakeep-chrome/manifests/release" \
  | awk -F': ' 'tolower($1)=="docker-content-digest"{gsub(/\r/,"",$2); print $2}')"

if [[ -z "$CHROME_DIGEST" ]]; then
  echo "BŁĄD: Nie udało się pobrać digestu dla karakeep-chrome." >&2
  exit 1
fi

echo "==> Przypinanie karakeep-chrome -> release@${CHROME_DIGEST}..."
sed -i "s|karakeep-chrome:release|karakeep-chrome:release@${CHROME_DIGEST}|g" "$TMP_FILE"

mkdir -p "$(dirname "$TARGET_FILE")"

if [[ -f "$TARGET_FILE" ]]; then
  echo "==> Różnice (diff):"
  diff -u "$TARGET_FILE" "$TMP_FILE" || true
fi

mv "$TMP_FILE" "$TARGET_FILE"
echo "==> Gotowe! Zaktualizowano ${TARGET_FILE}."