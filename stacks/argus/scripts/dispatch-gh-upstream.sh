#!/bin/sh
set -eu

REPO="$1"
APP="$2"
VERSION="$3"

wget -qO- \
  --header="Accept: application/vnd.github+json" \
  --header="Authorization: Bearer ${GH_DISPATCH_TOKEN}" \
  --header="X-GitHub-Api-Version: 2022-11-28" \
  --header="Content-Type: application/json" \
  --post-data="{\"ref\":\"main\",\"inputs\":{\"app\":\"${APP}\",\"version\":\"${VERSION}\"}}" \
  "https://api.github.com/repos/${REPO}/actions/workflows/sync-upstream-compose.yml/dispatches"