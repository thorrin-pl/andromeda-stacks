#!/bin/sh
set -eu

REPO="$1"
FILE="$2"
IMAGE="$3"
VERSION="$4"

wget -qO- \
  --header="Accept: application/vnd.github+json" \
  --header="Authorization: Bearer ${GITHUB_TOKEN}" \
  --header="X-GitHub-Api-Version: 2022-11-28" \
  --header="Content-Type: application/json" \
  --post-data="{\"ref\":\"main\",\"inputs\":{\"file\":\"${FILE}\",\"image\":\"${IMAGE}\",\"version\":\"${VERSION}\"}}" \
  "https://api.github.com/repos/${REPO}/actions/workflows/bump-version.yml/dispatches"