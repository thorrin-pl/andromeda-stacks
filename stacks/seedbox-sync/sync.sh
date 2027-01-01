#!/bin/sh
set -eu

# Nazwy muszą się zgadzać między ~/nas-sync/<kat> na seedboxie
# oraz /volume1/video/downloads/staging/<kat> i /volume1/video/library/<kat> na hyperionie
CATEGORIES="movies movies_kids tv_series tv_series_kids"
REMOTE_BASE="nas-sync"
STAGING_BASE="/video/downloads/staging"
LIBRARY_BASE="/video/library"
JELLYFIN_URL="http://jellyfin:8096"

JELLYFIN_API_KEY="$(tr -d '\r\n' < /run/secrets/jellyfin_api_key)"

export RCLONE_CONFIG_SEEDBOX_TYPE="sftp"
export RCLONE_CONFIG_SEEDBOX_HOST="${SEEDBOX_HOST}"
export RCLONE_CONFIG_SEEDBOX_USER="${SEEDBOX_USER}"
export RCLONE_CONFIG_SEEDBOX_PORT="${SEEDBOX_PORT:-22}"
export RCLONE_CONFIG_SEEDBOX_KEY_FILE="/run/secrets/seedbox_ssh_key"
export RCLONE_CONFIG_SEEDBOX_KNOWN_HOSTS_FILE="/run/secrets/seedbox_known_hosts"

MOVED_COUNT=0
FINAL_RC=0

FILE_LIST="$(mktemp)"
trap 'rm -f "$FILE_LIST"' EXIT

for cat in $CATEGORIES; do
  SRC_SUBDIR="${REMOTE_BASE}/${cat}"
  STAGING_DIR="${STAGING_BASE}/${cat}"
  LIBRARY_DIR="${LIBRARY_BASE}/${cat}"

  if [ ! -d "$STAGING_DIR" ] || [ ! -d "$LIBRARY_DIR" ]; then
    echo "BLAD: Brak katalogow docelowych ($STAGING_DIR lub $LIBRARY_DIR)" >&2
    FINAL_RC=1
    continue
  fi

  echo "=== Start synchronizacji: seedbox:${SRC_SUBDIR} -> ${STAGING_DIR} ==="

  RCLONE_RC=0
  rclone move "seedbox:${SRC_SUBDIR}" "$STAGING_DIR" \
    --transfers 2 \
    --multi-thread-streams 4 \
    --min-age 1m \
    --exclude '.keep' \
    --delete-empty-src-dirs \
    --stats 1m \
    --stats-one-line \
    --log-level INFO || RCLONE_RC=$?

  if [ "$RCLONE_RC" -ne 0 ]; then
    echo "OSTRZEZENIE: rclone dla '${cat}' zakonczyl sie kodem ${RCLONE_RC} — przenosze tylko zakonczone pliki" >&2
    FINAL_RC="$RCLONE_RC"
  fi

  : > "$FILE_LIST"
  find "$STAGING_DIR" -type f ! -name '*.partial' | sort > "$FILE_LIST"

  if [ -s "$FILE_LIST" ]; then
    while IFS= read -r src; do
      rel="${src#${STAGING_DIR}/}"
      dst="${LIBRARY_DIR}/${rel}"
      mkdir -p "$(dirname "$dst")"
      mv "$src" "$dst"
      echo "Zaimportowano [${cat}]: ${rel}"
      MOVED_COUNT=$((MOVED_COUNT + 1))
    done < "$FILE_LIST"

    # Usuwa wylacznie puste podkatalogi wewnatrz STAGING_DIR (zostawia sam STAGING_DIR)
    find "$STAGING_DIR" -depth -type d | while IFS= read -r d; do
      [ "$d" = "$STAGING_DIR" ] || rmdir "$d" 2>/dev/null || true
    done
  fi
done

if [ "$MOVED_COUNT" -gt 0 ]; then
  echo "Przeniesiono ${MOVED_COUNT} plik(ow) — zlecam skan bibliotek w Jellyfinie..."
  if wget -qO- \
    --post-data="" \
    --header="Authorization: MediaBrowser Token=\"${JELLYFIN_API_KEY}\"" \
    "${JELLYFIN_URL}/Library/Refresh" > /dev/null; then
    echo "Skan Jellyfina zlecony."
  else
    echo "OSTRZEZENIE: Nie udalo sie wywolac /Library/Refresh w Jellyfinie." >&2
  fi
else
  echo "Brak nowych plikow do zaimportowania."
fi

exit "$FINAL_RC"