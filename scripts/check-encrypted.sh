#!/usr/bin/env bash
set -euo pipefail

errors=0

for file in "$@"; do
  [ -f "$file" ] || continue

  # 1. Pliki Ansible Vault (*vault*.yml / *vault*.yaml)
  if [[ "$file" =~ vault.*\.ya?ml$ ]]; then
    if ! head -n 1 "$file" | grep -q '^\$ANSIBLE_VAULT;'; then
      echo "BŁĄD: $file nie jest zaszyfrowany przez Ansible Vault!"
      errors=1
    fi
  fi

  # 2. Pliki SOPS (*.sops.*, np. *.sops.yaml, *.sops.env, *.sops.secret oraz secrets.env)
  if [[ "$file" =~ ([^/]\.sops(\.|$)|(^|/)secrets\.env$) ]]; then
    if ! grep -q 'ENC\[AES256_GCM,' "$file"; then
      echo "BŁĄD: $file nie jest zaszyfrowany przez SOPS!"
      errors=1
    fi
  fi
done

exit "$errors"