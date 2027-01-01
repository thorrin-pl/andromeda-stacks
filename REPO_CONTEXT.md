# Repo Context Snapshot

Automatycznie generowany plik zbiorczy ze wszystkimi jawnymi konfiguracjami stacków.
Pliki zaszyfrowane (SOPS / Ansible Vault) oraz sekrety są celowo pomijane.

## Spis plików

- `.doco-cd.yaml`
- `.github/dependabot.yaml`
- `.github/workflows/dependabot-ai-review.yml`
- `.github/workflows/update-context.yml`
- `.github/workflows/update-docs.yml`
- `.gitleaks.toml`
- `.pre-commit-config.yaml`
- `doco-cd/compose.yaml`
- `stacks/audiobookshelf/compose.yaml`
- `stacks/cloudflared/compose.yml`
- `stacks/couchdb/10-livesync.ini`
- `stacks/couchdb/compose.yaml`
- `stacks/dozzle/compose.yaml`
- `stacks/forgejo/compose.yaml`
- `stacks/hermes/compose.yaml`
- `stacks/hermes/hermes.env`
- `stacks/homepage/compose.yaml`
- `stacks/homepage/config/bookmarks.yaml`
- `stacks/homepage/config/docker.yaml`
- `stacks/homepage/config/services.yaml`
- `stacks/homepage/config/settings.yaml`
- `stacks/homepage/config/widgets.yaml`
- `stacks/immich/compose.yaml`
- `stacks/jellyfin/compose.yaml`
- `stacks/karakeep/compose.yaml`
- `stacks/navidrome/compose.yaml`
- `stacks/ofelia/compose.yaml`
- `stacks/paperless/compose.yaml`
- `stacks/seedbox-sync/compose.yaml`
- `stacks/seedbox-sync/sync.sh`
- `stacks/seerr/compose.yaml`
- `stacks/traefik/compose.yaml`
- `stacks/twingate/compose.yaml`
- `stacks/wallos/compose.yaml`

## `.doco-cd.yaml`

```yaml
# yaml-language-server: $schema=https://doco.cd/latest/schemas/deploy.schema.json
name: doco-cd
working_dir: doco-cd
webhook_filter: "^refs/heads/main$"
compose_files:
  - compose.yaml
---
working_dir: stacks/
webhook_filter: "^refs/heads/main$"
prune_images: true      # Prune images that are no longer in use after a deployment. If the image is still used by any other container, it won't get deleted.
remove_orphans: true    # Remove/Prune containers/services that are not (or no longer) defined in the Compose file.
auto_discovery:
  enabled: true
  depth: 1
  delete: true          # Auto-remove obsolete auto-discovered deployments that are no longer present in the working directory
  remove_images: true   # Remove images of auto-discovered deployments when they are deleted
  remove_volumes: false # Remove volumes of auto-discovered deployments when they are deleted
env_files:
  - ../global.sops.env
  - .env
```

## `.github/dependabot.yaml`

```yaml
version: 2
updates:
  - package-ecosystem: "docker-compose"
    directories:
      - "/stacks/*"
      - "/doco-cd"
    schedule:
      interval: "daily"
      time: "18:00"
      timezone: "Europe/Warsaw"
    open-pull-requests-limit: 10
    commit-message:
      prefix: "chore(deps)"
    groups:
      immich:
        patterns:
          - "ghcr.io/immich-app/immich-*"
    ignore:
      - dependency-name: "*postgres*"
      - dependency-name: "*pgvecto*"
      - dependency-name: "*vectorchord*"
      - dependency-name: "*redis*"
      - dependency-name: "*valkey*"
      - dependency-name: "*meilisearch*"
      - dependency-name: "*karakeep-chrome*"
```

## `.github/workflows/dependabot-ai-review.yml`

````yaml
name: AI Breaking Changes Review

on:
  pull_request:
    types: [opened, synchronize, reopened]

permissions:
  contents: read
  pull-requests: write

jobs:
  ai-review:
    if: github.actor == 'dependabot[bot]'
    runs-on: ubuntu-latest

    steps:
      - name: Checkout repository
        uses: actions/checkout@v4
        with:
          fetch-depth: 0

      - name: Analyze PR with DeepSeek
        id: review
        env:
          DEEPSEEK_API_KEY: ${{ secrets.DEEPSEEK_API_KEY }}
          GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}
          PR_TITLE: ${{ github.event.pull_request.title }}
          PR_BODY: ${{ github.event.pull_request.body }}
          BASE_REF: ${{ github.base_ref }}
        run: |
          python3 - << 'EOF'
          import difflib, json, os, re, subprocess, sys, urllib.request
          from pathlib import Path

          api_key = os.environ.get("DEEPSEEK_API_KEY", "").strip()
          if not api_key:
              print("BŁĄD: Brak DEEPSEEK_API_KEY (dodaj go w Settings -> Secrets -> Dependabot).")
              sys.exit(1)

          base_ref = os.environ["BASE_REF"]
          diff = subprocess.check_output(
              ["git", "diff", f"origin/{base_ref}...HEAD"], text=True
          )
          changed_files = subprocess.check_output(
              ["git", "diff", "--name-only", f"origin/{base_ref}...HEAD"], text=True
          ).splitlines()

          # Mapa wyjątków: obraz Docker -> repozytorium GitHub (gdy nazwa nie jest 1:1)
          IMAGE_TO_GITHUB_REPO = {
              "traefik": "traefik/traefik",
              "restic/rest-server": "restic/rest-server",
              "cloudflare/cloudflared": "cloudflare/cloudflared",
              "offen/docker-volume-backup": "offen/docker-volume-backup",
          }

          # Mapa aplikacji wymagających porównania oficjalnego compose upstream
          UPSTREAM_APPS = {
              "immich": {
                  "image": "ghcr.io/immich-app/immich-server",
                  "url": "https://github.com/immich-app/immich/releases/download/v{ver}/docker-compose.yml",
              },
              "karakeep": {
                  "image": "ghcr.io/karakeep-app/karakeep",
                  "url": "https://raw.githubusercontent.com/karakeep-app/karakeep/refs/tags/v{ver}/docker/docker-compose.yml",
              },
              "paperless": {
                  "image": "ghcr.io/paperless-ngx/paperless-ngx",
                  "url": "https://raw.githubusercontent.com/paperless-ngx/paperless-ngx/refs/tags/v{ver}/docker/compose/docker-compose.postgres.yml",
              },
          }

          def fetch_text(url):
              req = urllib.request.Request(url, headers={"User-Agent": "github-actions-ai-review"})
              with urllib.request.urlopen(req, timeout=30) as r:
                  return r.read().decode("utf-8", errors="ignore")

          def _ver_tuple(v: str):
              core = re.split(r"[-+]", v.lstrip("v"), maxsplit=1)[0]
              nums = re.findall(r"\d+", core)
              return tuple(int(x) for x in nums)

          def resolve_github_repo(image: str):
              clean = re.sub(r"^(ghcr\.io|docker\.io|quay\.io)/", "", image)
              if image in IMAGE_TO_GITHUB_REPO:
                  return IMAGE_TO_GITHUB_REPO[image]
              if clean in IMAGE_TO_GITHUB_REPO:
                  return IMAGE_TO_GITHUB_REPO[clean]
              if clean.count("/") == 1:
                  return clean
              return None

          def fetch_missing_release_notes(pr_title: str, pr_body: str):
              if any(k in pr_body for k in ("<summary>Release notes</summary>", "<summary>Changelog</summary>")):
                  return "", ""

              m = re.search(r"Bumps\s+(\S+)\s+from\s+(\S+)\s+to\s+(\S+)", pr_title)
              if not m:
                  return "", ""

              image = m.group(1)
              old_ver = m.group(2).rstrip(".")
              new_ver = m.group(3).rstrip(".")
              gh_repo = resolve_github_repo(image)
              if not gh_repo:
                  return "", ""

              url = f"https://api.github.com/repos/{gh_repo}/releases?per_page=30"
              headers = {
                  "Accept": "application/vnd.github+json",
                  "User-Agent": "github-actions-ai-review",
              }
              if gh_token := os.environ.get("GITHUB_TOKEN"):
                  headers["Authorization"] = f"Bearer {gh_token}"

              try:
                  req = urllib.request.Request(url, headers=headers)
                  with urllib.request.urlopen(req, timeout=20) as resp:
                      releases = json.loads(resp.read().decode("utf-8"))
              except Exception:
                  return "", ""

              old_t, new_t = _ver_tuple(old_ver), _ver_tuple(new_ver)
              if not old_t or not new_t:
                  return "", ""

              notes = []
              for rel in releases:
                  if rel.get("draft") or rel.get("prerelease"):
                      continue
                  tag = rel.get("tag_name", "")
                  tag_t = _ver_tuple(tag)
                  if tag_t and old_t < tag_t <= new_t:
                      body = (rel.get("body") or "").strip()
                      notes.append(f"### {tag}\n{body}")

              if not notes:
                  return "", ""

              return "\n\n".join(reversed(notes)), gh_repo

          pr_title = os.environ["PR_TITLE"]
          pr_body = os.environ.get("PR_BODY", "")
          extra_notes, extra_notes_repo = fetch_missing_release_notes(pr_title, pr_body)
          if extra_notes:
              pr_body = f"## Release Notes pobrane z GitHub API ({extra_notes_repo})\n\n{extra_notes}\n\n---\n\n{pr_body}"

          upstream_diff_text = ""
          upstream_note = ""

          for app, cfg in UPSTREAM_APPS.items():
              if any(f.startswith(f"stacks/{app}/") for f in changed_files):
                  img_esc = re.escape(cfg["image"])
                  old_m = re.search(rf"^-.*{img_esc}:v?([0-9][^\s\"'@]*)", diff, re.M)
                  new_m = re.search(rf"^\+.*{img_esc}:v?([0-9][^\s\"'@]*)", diff, re.M)
                  if old_m and new_m:
                      old_v, new_v = old_m.group(1), new_m.group(1)
                      try:
                          old_yml = fetch_text(cfg["url"].format(ver=old_v)).splitlines(keepends=True)
                          new_yml = fetch_text(cfg["url"].format(ver=new_v)).splitlines(keepends=True)
                          udiff = "".join(difflib.unified_diff(
                              old_yml, new_yml,
                              fromfile=f"upstream/{app}-v{old_v}.yml",
                              tofile=f"upstream/{app}-v{new_v}.yml",
                          ))
                          if udiff.strip():
                              upstream_diff_text = udiff[:10000]
                              upstream_note = f"UWAGA: Oficjalny compose upstream dla {app} ZMIENIŁ SIĘ między v{old_v} a v{new_v}."
                          else:
                              upstream_note = f"Oficjalny compose upstream dla {app} NIE uległ żadnym zmianom między v{old_v} a v{new_v}."
                      except Exception as e:
                          upstream_note = f"Nie udało się pobrać oficjalnego compose upstream dla {app} (v{old_v} -> v{new_v}): {e}"

          # Zbierz jawne pliki z katalogów dotkniętych przez PR
          stack_dirs = {Path(f).parent for f in changed_files if Path(f).parent != Path(".")}
          context_files = []
          for d in sorted(stack_dirs):
              if not d.exists():
                  continue
              for p in sorted(d.iterdir()):
                  if not p.is_file():
                      continue
                  name = p.name.lower()
                  if "sops" in name or "secret" in name:
                      continue
                  if name.endswith((".yml", ".yaml", ".env")):
                      content = p.read_text(errors="ignore")[:8000]
                      context_files.append(f"### Plik: {p}\n```yaml\n{content}\n```")

          prompt = f"""Jesteś inżynierem DevOps sprawdzającym Pull Request z aktualizacją obrazu Docker w homelabie GitOps (Docker Compose + Doco-CD).
          Przeanalizuj poniższy diff, opis PR (Release Notes), aktualne pliki stacka oraz ewentualny diff oficjalnego compose z repozytorium twórców.

          TYTUŁ PR: {pr_title}

          OPIS PR / RELEASE NOTES:
          {pr_body[:14000]}

          DIFF PR:
          {diff[:6000]}

          STATUS OFICJALNEGO COMPOSE UPSTREAM:
          {upstream_note or "Nie dotyczy (prosty stack)."}

          DIFF OFICJALNEGO COMPOSE UPSTREAM:
          {upstream_diff_text or "Brak zmian."}

          KONTEKST STACKA:
          {"".join(context_files)[:12000]}

          Zwróć WYŁĄCZNIE poprawny obiekt JSON w strukturze:
          {{
            "safe_to_merge": true/false,
            "risk_level": "LOW" | "MEDIUM" | "HIGH",
            "summary": "Krótkie podsumowanie zmian po polsku (2-3 zdania)",
            "breaking_changes": ["lista wykrytych breaking changes lub pusta lista"],
            "required_actions": ["konkretne zmiany do dopisania w compose.yaml/.env lub kroki migracji, albo pusta lista"]
          }}
          Zasady:
          - Jeśli oficjalny compose upstream zmienił obrazy pomocnicze (Postgres, VectorChord, Valkey/Redis, Meilisearch), wolumeny, porty lub zmienne środowiskowe -> opisz to w required_actions i ustaw safe_to_merge: false.
          - Jeśli aktualizacja to major version lub w Release Notes są breaking changes / migracje bazy -> ustaw safe_to_merge: false.
          - Jeśli brakuje Release Notes dla dużej zmiany (minor/major) -> ustaw risk_level: MEDIUM i safe_to_merge: false.
          """

          req = urllib.request.Request(
              "https://api.deepseek.com/chat/completions",
              data=json.dumps({
                  "model": "deepseek-chat",
                  "response_format": {"type": "json_object"},
                  "temperature": 0.1,
                  "messages": [{"role": "user", "content": prompt}],
              }).encode("utf-8"),
              headers={
                  "Authorization": f"Bearer {api_key}",
                  "Content-Type": "application/json",
              },
          )

          with urllib.request.urlopen(req, timeout=60) as resp:
              data = json.loads(resp.read().decode("utf-8"))

          result = json.loads(data["choices"][0]["message"]["content"])
          safe = result.get("safe_to_merge", False)
          risk = result.get("risk_level", "HIGH")
          icon = "✅" if safe else "⚠️"

          lines = [
              f"## {icon} DeepSeek AI Review — Ryzyko: `{risk}`",
              "",
              result.get("summary", ""),
          ]
          if extra_notes_repo:
              lines += ["", f"> **Release Notes:** Pobrano automatycznie z GitHub API (`{extra_notes_repo}`)."]
          if upstream_note:
              lines += ["", f"> **Upstream Compose:** {upstream_note}"]
          if result.get("breaking_changes"):
              lines += ["", "### 🚨 Wykryte Breaking Changes"] + [f"- {x}" for x in result["breaking_changes"]]
          if result.get("required_actions"):
              lines += ["", "### 🛠️ Wymagane działania"] + [f"- {x}" for x in result["required_actions"]]
          if upstream_diff_text:
              lines += [
                  "",
                  "<details><summary>📄 Zobacz diff oficjalnego compose upstream</summary>",
                  "",
                  "```diff",
                  upstream_diff_text,
                  "```",
                  "</details>",
              ]

          Path("ai_comment.md").write_text("\n".join(lines), encoding="utf-8")
          with open(os.environ["GITHUB_OUTPUT"], "a") as out:
              out.write(f"safe={'true' if safe else 'false'}\n")
          EOF

      - name: Post PR comment
        if: always() && hashFiles('ai_comment.md') != ''
        env:
          GH_TOKEN: ${{ secrets.GITHUB_TOKEN }}
          PR_URL: ${{ github.event.pull_request.html_url }}
        run: gh pr comment "$PR_URL" --body-file ai_comment.md

      - name: Enforce safety gate
        if: steps.review.outputs.safe != 'true'
        run: |
          echo "AI oznaczyło aktualizację jako wymagającą ręcznej weryfikacji."
          exit 1
````

## `.github/workflows/update-context.yml`

```yaml
name: Update REPO_CONTEXT.md

on:
  push:
    branches:
      - main
    paths:
      - "stacks/**"
      - "doco-cd/**"
      - ".doco-cd.yaml"
      - ".doco-cd.yml"
      - ".github/dependabot.yml"
      - "scripts/gen-repo-context.py"
  workflow_dispatch:

permissions:
  contents: write

jobs:
  update-context:
    runs-on: ubuntu-latest
    steps:
      - name: Pobierz repozytorium
        uses: actions/checkout@v4

      - name: Uruchom generator REPO_CONTEXT.md
        run: python3 scripts/gen-repo-context.py

      - name: Zatwierdź i wypchnij zmiany (jeśli plik się zmienił)
        run: |
          if git diff --quiet -- REPO_CONTEXT.md && [ -z "$(git status --porcelain REPO_CONTEXT.md)" ]; then
            echo "Brak zmian w REPO_CONTEXT.md — pomijam commit."
            exit 0
          fi

          git config user.name "github-actions[bot]"
          git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
          git add REPO_CONTEXT.md
          git commit -m "chore(docs): update REPO_CONTEXT.md [skip ci]"
          git push
```

## `.github/workflows/update-docs.yml`

```yaml
name: Update Backup Docs

on:
  push:
    branches: [main]
    paths:
      - "stacks/*/compose.yaml"
      - "stacks/*/*.env"
      - "doco-cd/compose.yaml"
      - "scripts/gen-docs.py"
      - ".github/workflows/update-docs.yml"
  pull_request:
    branches: [main]
    paths:
      - "stacks/*/compose.yaml"
      - "stacks/*/*.env"
      - "doco-cd/compose.yaml"
      - "scripts/gen-docs.py"
      - ".github/workflows/update-docs.yml"
  workflow_dispatch:

permissions:
  contents: read

concurrency:
  group: update-docs-${{ github.ref }}
  cancel-in-progress: false

jobs:
  docs:
    runs-on: ubuntu-latest
    permissions:
      contents: write
    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"

      - name: Install PyYAML
        run: pip install --quiet pyyaml

      - name: Generate and validate BACKUPS.md
        run: python3 scripts/gen-docs.py

      - name: Commit updated BACKUPS.md
        if: github.event_name != 'pull_request' && github.ref == 'refs/heads/main'
        run: |
          git add BACKUPS.md
          if git diff --cached --quiet; then
            echo "Brak zmian w BACKUPS.md"
            exit 0
          fi
          git config user.name "github-actions[bot]"
          git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
          git commit -m "docs: regenerate BACKUPS.md [skip ci]"
          git push
```

## `.gitleaks.toml`

```toml
[extend]
useDefault = true

[[allowlists]]
description = "Ignoruj wyłącznie poprawne szyfrogramy SOPS, ale nadal skanuj pliki"
regexes = [
  '''ENC\[AES256_GCM,data:[^\]]+\]'''
]
```

## `.pre-commit-config.yaml`

```yaml
repos:
  - repo: local
    hooks:
      - id: gitleaks
        name: Gitleaks (wykrywanie jawnych sekretów)
        entry: bash -c 'cfg=".gitleaks.toml"; [ -f "$HOME/.config/gitleaks/personal.toml" ] && cfg="$HOME/.config/gitleaks/personal.toml"; exec gitleaks git --pre-commit --redact --staged --verbose --config "$cfg"'
        language: system
        pass_filenames: false

      - id: check-encrypted
        name: Weryfikacja szyfrowania (SOPS / Ansible Vault)
        entry: scripts/check-encrypted.sh
        language: script
```

## `doco-cd/compose.yaml`

```yaml
services:
  doco-cd:
    image: ghcr.io/kimdre/doco-cd:0.146.0
    container_name: doco-cd
    restart: unless-stopped
    
    x-backup: { strategy: none }

    environment:
      TZ: "Europe/Warsaw"
      LOG_LEVEL: "info"
      SELF_UPDATE_ENABLED: "true"
      SELF_UPDATE_STRATEGY: auto
      POLL_CONFIG: |
        - url: https://github.com/thorrin-pl/andromeda-stacks.git
          reference: refs/heads/main
          interval: 30m
      SOPS_AGE_KEY_FILE: "/secrets/age.key"
      WEBHOOK_SECRET_FILE: /run/secrets/webhook_secret
    
    secrets:
      - webhook_secret
          
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock
      - doco_cd_data:/data
      - /etc/doco-cd:/secrets:ro
    
    healthcheck:
      interval: 10s
      timeout: 5s
      start_period: 15s
      retries: 3

    networks:
      tunnel:
        aliases:
          - doco-cd

secrets:
  webhook_secret:
    file: ./webhook_secret.sops.secret

volumes:
  doco_cd_data:

networks:
  tunnel:
    external: true
```

## `stacks/audiobookshelf/compose.yaml`

```yaml
name: audiobookshelf

services:
  audiobookshelf:
    container_name: audiobookshelf
    image: ghcr.io/advplyr/audiobookshelf:3.0.1
    restart: unless-stopped
    security_opt: [ no-new-privileges:true ]
    networks: [ default, proxy ]
    # ports:
    #   - 8078:80

    x-backup:
      strategy: builtin-gui          # builtin-gui | builtin-env | ofelia | sidecar | none
      schedule: "0 3 * * *"          # tylko dla GUI, bo nie ma tego w ENV ani labels
      target: /backups
      includes: [config, metadata]
      restore: "UI: Settings -> Backups"
      note: "Retencja i harmonogram siedzą w SQLite (/config)"

    environment:
      TZ: ${TZ:-Europe/Warsaw}
      ROUTER_BASE_PATH: ""

    volumes:
      - config:/config
      - metadata:/metadata

      - type: volume
        source: backups
        target: /backups
        volume:
          nocopy: true  # Zapobiega kopiowaniu plików startowych z obrazu na NFS

      - type: volume
        source: audiobooks
        target: /audiobooks
        volume:
          nocopy: true  # Zapobiega kopiowaniu plików startowych z obrazu na NFS

      - type: volume
        source: ebooks
        target: /ebooks
        read_only: true
        volume:
          nocopy: true

      - type: volume
        source: comics
        target: /comics
        # read_only: true
        volume:
          nocopy: true
    
    labels:
      traefik.enable: "true"
      traefik.docker.network: proxy
      traefik.http.routers.audiobookshelf.rule: Host(`audiobookshelf.${DOMAIN_NAME}`)
      traefik.http.routers.audiobookshelf.entrypoints: websecure
      traefik.http.routers.audiobookshelf.tls.certresolver: letsencrypt
      traefik.http.services.audiobookshelf.loadbalancer.server.port: 80
    
      homepage.group: multimedia
      homepage.name: audiobookshelf
      homepage.icon: sh-audiobookshelf
      homepage.href: https://audiobookshelf.${DOMAIN_NAME}
      homepage.description: Audiobooks, ebooks, comics

  # audioteka-abs:
  #   image: lakafior/audioteka-abs:latest
  #   restart: unless-stopped
  #   security_opt: [ no-new-privileges:true ]
  #   environment:
  #     - LANGUAGE=pl
  #     - ADD_AUDIOTEKA_LINK_TO_DESCRIPTION=true
  #     - METADATA_CONCURRENCY=5
  #   # ports:
  #   #   - "3001:3001"
  #   volumes:
  #     - audioteka-abs:/app # tymczasowa naprawa aplikacji

  abs-agg:
    image: ghcr.io/vito0912/abs-agg:latest
    restart: unless-stopped
    security_opt: [ no-new-privileges:true ]
    environment:
      PORT: 3000
      PROVIDER_WHITELIST: "audioteka,storytel"
      ENABLE_CROSS_PROVIDER_ENRICHMENT: "true" # Opcjonalnie: uzupełnianie brakujących pól (np. serii, czasu trwania) między providerami z cache
      # AUTH_TOKEN: "jakis_sekret" # Opcjonalnie: token autoryzacji (nie jest konieczny w zamkniętej sieci default)
    volumes:
      - abs-agg-data:/app/data
    x-backup: { strategy: none }

  lubimyczytac-abs:
    image: lakafior/lubimyczytac-abs:latest
    restart: unless-stopped
    security_opt: [ no-new-privileges:true ]
    # ports:
    #   - "3000:3000"
    x-backup: { strategy: none }

networks:
  default:
  proxy:
    external: true

volumes:
  abs-agg-data:
  config:
  metadata:
  backups:
    driver: local
    driver_opts:
      type: "nfs"
      o: "addr=10.10.10.1,rw,nfsvers=4.2,noatime,nodiratime,nconnect=8,hard"
      device: ":/volume1/Backup/apps-docker/audiobookshelf"
  audiobooks:
    driver: local
    driver_opts:
      type: "nfs"
      o: "addr=10.10.10.1,rw,nfsvers=4.2,noatime,nodiratime,nconnect=8,hard"
      device: ":/volume1/audiobooks"
  ebooks:
    driver: local
    driver_opts:
      type: "nfs"
      o: "addr=10.10.10.1,rw,nfsvers=4.2,noatime,nodiratime,nconnect=8,hard"
      device: ":/volume1/ebooks"
  comics:
    driver: local
    driver_opts:
      type: "nfs"
      o: "addr=10.10.10.1,rw,nfsvers=4.2,noatime,nodiratime,nconnect=8,hard"
      device: ":/volume1/comics"
```

## `stacks/cloudflared/compose.yml`

```yaml
name: cloudflared

services:
  cloudflared:
    image: cloudflare/cloudflared:2026.12.2 # przypnij aktualny tag z Docker Hub
    container_name: cloudflared
    restart: unless-stopped
    x-backup: { strategy: none }
    
    security_opt:
      - no-new-privileges:true
    
    command: tunnel --no-autoupdate run
    
    environment:
      TUNNEL_TOKEN_FILE: /run/secrets/tunnel_token
    
    secrets:
      - tunnel_token
    
    networks:
      - tunnel
    
    mem_limit: 64m

secrets:
  tunnel_token:
    file: ./tunnel_token.sops.secret

networks:
  tunnel:
    external: true
```

## `stacks/couchdb/10-livesync.ini`

```ini
[couchdb]
single_node = true
max_document_size = 50000000

[chttpd]
require_valid_user = true
max_http_request_size = 4294967296
enable_cors = true

[chttpd_auth]
require_valid_user = true
authentication_redirect = /_utils/session.html

[httpd]
WWW-Authenticate = Basic realm="couchdb"

[cors]
origins = app://obsidian.md,capacitor://localhost,http://localhost
credentials = true
headers = accept, authorization, content-type, origin, referer
methods = GET, PUT, POST, HEAD, DELETE
```

## `stacks/couchdb/compose.yaml`

```yaml
name: couchdb

services:
  couchdb:
    image: couchdb:3.5.4
    container_name: couchdb
    restart: unless-stopped
    security_opt:
      - no-new-privileges:true
    entrypoint:
      - /bin/sh
      - -c
      - |
        cp /tmp/10-livesync.ini /opt/couchdb/etc/local.d/10-livesync.ini
        export COUCHDB_PASSWORD="$$(cat /run/secrets/couchdb_password)"
        exec tini -- /docker-entrypoint.sh "$$@"
      - --
    command: ["/opt/couchdb/bin/couchdb"]
    environment:
      TZ: ${TZ:-Europe/Warsaw}
      COUCHDB_USER: thorrin
    secrets:
      - couchdb_password
    volumes:
      - couchdb_data:/opt/couchdb/data
      - ./10-livesync.ini:/tmp/10-livesync.ini:ro
    networks:
      - proxy
    labels:
      traefik.enable: "true"
      traefik.docker.network: proxy
      traefik.http.routers.couchdb.rule: Host(`couchdb.${DOMAIN_NAME}`)
      traefik.http.routers.couchdb.entrypoints: websecure
      traefik.http.routers.couchdb.tls.certresolver: letsencrypt
      traefik.http.routers.couchdb.middlewares: default-chain@docker
      traefik.http.services.couchdb.loadbalancer.server.port: "5984"

      homepage.group: docs
      homepage.name: CouchDB
      homepage.icon: sh-couchdb
      homepage.href: https://couchdb.${DOMAIN_NAME}/_utils
      homepage.description: Obsidian LiveSync backend

      docker-volume-backup.stop-during-backup: "couchdb"

  backup:
    image: offen/docker-volume-backup:v2
    container_name: couchdb-backup
    restart: unless-stopped
    security_opt:
      - no-new-privileges:true
    environment:
      TZ: ${TZ:-Europe/Warsaw}
      BACKUP_CRON_EXPRESSION: "0 3 * * *"
      BACKUP_FILENAME: "couchdb-data-%Y-%m-%dT%H-%M-%S.tar.gz"
      BACKUP_PRUNING_PREFIX: "couchdb-data-"
      BACKUP_RETENTION_DAYS: "7"
      BACKUP_STOP_DURING_BACKUP_LABEL: "couchdb"
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock:ro
      - couchdb_data:/backup/data:ro
      - type: volume
        source: backups
        target: /archive
        volume:
          nocopy: true

networks:
  proxy:
    external: true

volumes:
  couchdb_data:
  backups:
    driver: local
    driver_opts:
      type: "nfs"
      o: "addr=10.10.10.1,rw,nfsvers=4.2,noatime,nodiratime,nconnect=8,hard"
      device: ":/volume1/Backup/apps-docker/couchdb"

secrets:
  couchdb_password:
    file: ./couchdb_password.sops.secret
```

## `stacks/dozzle/compose.yaml`

```yaml
name: dozzle

services:
  
  dozzle:
    image: amir20/dozzle:v11.6.7
    container_name: dozzle
    restart: unless-stopped
    x-backup: { strategy: none }
    
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock:ro
      - data:/data
    networks:
      - proxy
    ports:
      - 8080:8080
    environment:
      TZ: ${TZ:-Europe/Warsaw}
      DOZZLE_ENABLE_SHELL: false
      DOZZLE_ENABLE_ACTIONS: true
    
    labels:
      traefik.enable: "true"
      traefik.docker.network: proxy
      traefik.http.routers.dozzle.rule: Host(`dozzle.${DOMAIN_NAME}`)
      traefik.http.routers.dozzle.entrypoints: websecure
      traefik.http.routers.dozzle.tls.certresolver: letsencrypt
      traefik.http.services.dozzle.loadbalancer.server.port: 8080
    
      homepage.group: core
      homepage.name: dozzle
      homepage.icon: dozzle
      homepage.href: https://dozzle.${DOMAIN_NAME}
      homepage.description: Loging tool


networks:
  proxy:
    external: true

volumes:
  data:
```

## `stacks/forgejo/compose.yaml`

```yaml
name: forgejo

services:
  forgejo:
    image: codeberg.org/forgejo/forgejo:17.0.5
    container_name: forgejo
    restart: unless-stopped
    security_opt:
      - no-new-privileges:true
    environment:
      USER_UID: 1000
      USER_GID: 1000
      TZ: ${TZ:-Europe/Warsaw}
      FORGEJO__database__DB_TYPE: sqlite3
      FORGEJO__server__DOMAIN: git.${DOMAIN_NAME}
      FORGEJO__server__ROOT_URL: https://git.${DOMAIN_NAME}/
      FORGEJO__server__SSH_DOMAIN: git.${DOMAIN_NAME}
      FORGEJO__server__SSH_PORT: 2222
      FORGEJO__service__DISABLE_REGISTRATION: true
      FORGEJO__security__INSTALL_LOCK: true
      FORGEJO__migrations__ALLOW_LOCALNETWORKS: true # tylko do migracji z gitea
    ports:
      - "2222:22"
    volumes:
      - data:/data
    networks:
      - proxy
    labels:
      traefik.enable: "true"
      traefik.docker.network: proxy
      traefik.http.routers.forgejo.rule: Host(`git.${DOMAIN_NAME}`)
      traefik.http.routers.forgejo.entrypoints: websecure
      traefik.http.routers.forgejo.tls.certresolver: letsencrypt
      traefik.http.services.forgejo.loadbalancer.server.port: 3000

      homepage.group: core
      homepage.name: Forgejo
      homepage.icon: sh-forgejo
      homepage.href: https://git.${DOMAIN_NAME}
      homepage.description: Lokalny serwer Git

      docker-volume-backup.stop-during-backup: "forgejo"

  backup:
    image: offen/docker-volume-backup:v2
    container_name: forgejo-backup
    restart: unless-stopped
    security_opt:
      - no-new-privileges:true
    environment:
      TZ: ${TZ:-Europe/Warsaw}
      BACKUP_CRON_EXPRESSION: "0 3 * * *"
      BACKUP_FILENAME: "forgejo-data-%Y-%m-%dT%H-%M-%S.tar.gz"
      BACKUP_PRUNING_PREFIX: "forgejo-data-"
      BACKUP_RETENTION_DAYS: "7"
      BACKUP_STOP_DURING_BACKUP_LABEL: "forgejo"
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock:ro
      - data:/backup/data:ro
      - type: volume
        source: backups
        target: /archive
        volume:
          nocopy: true

networks:
  proxy:
    external: true

volumes:
  data:
  backups:
    driver: local
    driver_opts:
      type: "nfs"
      o: "addr=10.10.10.1,rw,nfsvers=4.2,noatime,nodiratime,nconnect=8,hard"
      device: ":/volume1/Backup/apps-docker/forgejo"
```

## `stacks/hermes/compose.yaml`

```yaml
name: hermes

services:
  # Bezpieczna bramka do Dockera (tylko odczyt stanu, logów i statystyk CPU/RAM)
  docker-proxy:
    image: lscr.io/linuxserver/socket-proxy:latest
    container_name: hermes-docker-proxy
    restart: unless-stopped
    security_opt:
      - no-new-privileges:true
    x-backup: { strategy: none }
    environment:
      - CONTAINERS=1
      - LOGS=1
      - ALLOW_LOGS=1
      - INFO=1
      - IMAGES=1
      - NETWORKS=1
      - VOLUMES=1
      - STATS=1
      - TOP=1
      - POST=0 # Całkowita blokada restartowania, zatrzymywania i usuwania kontenerów
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock:ro
    mem_limit: 64m
    cpus: 0.2

  # Główny kontener Hermes Agent
  hermes-agent:
    image: nousresearch/hermes-agent:v1.1.2
    container_name: hermes
    restart: unless-stopped
    depends_on:
      - docker-proxy
    command: ["gateway"]
    pid: "host" # Udostępnienie tablicy procesów hosta (tylko odczyt 'ps'/'top' dla UID 1000)
    security_opt:
      - no-new-privileges:true
    entrypoint:
      - /bin/sh
      - -c
      - |
        export DISCORD_BOT_TOKEN="$$(cat /run/secrets/discord_bot_token)"
        export GEMINI_API_KEY="$$(cat /run/secrets/gemini_api_key)"
        export DEEPSEEK_API_KEY="$$(cat /run/secrets/deepseek_api_key)"
        usermod -aG adm hermes
        exec /opt/hermes/docker/entrypoint-dispatch.sh "$$@"
      - --
    environment:
      - TZ=${TZ:-Europe/Warsaw}
      - DOCKER_HOST=tcp://docker-proxy:2375
    env_file:
      - hermes.env
    secrets:
      - discord_bot_token
      - gemini_api_key
      - deepseek_api_key
    group_add:
      - "4" # grupa 'adm' — właściciel /var/log/syslog i auth.log na Debianie
    volumes:
      - hermes_data:/opt/data # Dane Hermesa (MEMORY.md, skille, skrypty, baza SQLite) na lokalnym SSD
      - /var/log:/host/var/log:ro # Logi systemowe Debiana (tylko do odczytu)
    # Bezpieczne limity pod VM andromeda (4 vCPU / 12 GB RAM)
    cpus: 2.0
    mem_limit: 2048m
    labels:
      docker-volume-backup.stop-during-backup: "hermes"

  backup:
    image: offen/docker-volume-backup:v2
    container_name: hermes-backup
    restart: unless-stopped
    security_opt:
      - no-new-privileges:true
    environment:
      TZ: ${TZ:-Europe/Warsaw}
      BACKUP_CRON_EXPRESSION: "0 3 * * *"
      BACKUP_FILENAME: "hermes-data-%Y-%m-%dT%H-%M-%S.tar.gz"
      BACKUP_PRUNING_PREFIX: "hermes-data-"
      BACKUP_RETENTION_DAYS: "7"
      BACKUP_STOP_DURING_BACKUP_LABEL: "hermes"
      BACKUP_EXCLUDE_REGEXP: '^/backup/data/(installs/[^/]+/(environments|pm-runtime)|cache/(uv|scratch))/' # wykluczenie z backupu doinstalowanych pakietów, runtime i cache
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock:ro
      - hermes_data:/backup/data:ro
      - type: volume
        source: backups
        target: /archive
        volume:
          nocopy: true

volumes:
  hermes_data:
  backups:
    driver: local
    driver_opts:
      type: "nfs"
      o: "addr=10.10.10.1,rw,nfsvers=4.2,noatime,nodiratime,nconnect=8,hard"
      device: ":/volume1/Backup/apps-docker/hermes-andromeda"

secrets:
  discord_bot_token:
    file: ./discord_bot_token.sops.secret
  gemini_api_key:
    file: ./gemini_api_key.sops.secret
  deepseek_api_key:
    file: ./deepseek_api_key.sops.secret
```

## `stacks/hermes/hermes.env`

```dotenv
# Twoje numeryczne ID użytkownika Discord (autoryzacja dostępu do agenta)
DISCORD_ALLOWED_USERS=821783744083656704,1576027366923178187

# Opcjonalnie: domyślny kanał do powiadomień
DISCORD_HOME_CHANNEL=1576026482730344578

# ID kanałów, na których bot odpowiada bez oznaczania @ (kilka kanałów oddziel przecinkiem bez spacji)
DISCORD_FREE_RESPONSE_CHANNELS=1576026482730344578

# Pozwól Hermesowi czytać wiadomości od autoryzowanych webhooków/botów
DISCORD_ALLOW_BOTS=all
DISCORD_BOTS_REQUIRE_INLINE_MENTION=false
```

## `stacks/homepage/compose.yaml`

```yaml
services:
  homepage:
    image: ghcr.io/gethomepage/homepage:v2.11.0
    container_name: homepage
    restart: unless-stopped
    x-backup: { strategy: none }
    
    environment:
      TZ: ${TZ:-Europe/Warsaw}
      HOMEPAGE_ALLOWED_HOSTS: "*"
      HOMEPAGE_VAR_DOMAIN_NAME: ${DOMAIN_NAME}
    #   PUID: 1000 -- optional, your user id
    #   PGID: 1000 -- optional, your group id
    
    networks: [ proxy ]
    # ports:
    #   - 3000:3000
    
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock:ro # optional, for docker integrations
      - ./config:/app/config
      - ./images:/app/public/images
      # - /opt/docker/homepage/lib:/app/public/icons # uncomment for local icons
    
    labels:
      traefik.enable: "true"
      traefik.docker.network: proxy
      traefik.http.routers.homepage.rule: Host(`${DOMAIN_NAME}`)
      traefik.http.routers.homepage.entrypoints: websecure
      traefik.http.routers.homepage.tls.certresolver: letsencrypt
      traefik.http.services.homepage.loadbalancer.server.port: 3000

networks:
  proxy:
    external: true
```

## `stacks/homepage/config/bookmarks.yaml`

```yaml
---
# For configuration options and examples, please see:
# https://gethomepage.dev/configs/bookmarks/

- Developer:
    - Proxmox Helper Scripts:
        - abbr: CS
          href: https://community-scripts.github.io/ProxmoxVE/
          icon: helper-scripts
    - healthcheck:
        - abbr: hc
          href: https://healthcheck.io
          icon: healthchecks
    - ntfy:
        - abbr: nt
          href: https://ntfy.sh/app
          icon: ntfy

- Network:
    - Cloudflare:
        - abbr: CF
          href: https://dash.cloudflare.com/
          icon: cloudflare
    - Backblazde B2:
        - abbr: B2
          href: https://secure.backblaze.com/b2_buckets.htm
          icon: backblaze

- Icons:
    - homepage-icons:
        - abbr: HPI
          href: https://gethomepage.dev/configs/services/#icons
          icon: si-homepage
    - dashboard-icons:
        - abbr: DI
          href: https://dashboardicons.com/
          icon: homarr
    - material-icons:
        - abbr: MDI
          href: https://pictogrammers.com/library/mdi/
          icon: mdi-vector-square-#ffffff
    - simpleicons:
        - abbr: SI
          href: https://simpleicons.org/
          icon: si-simpleicons-#ffffff
    - selfh-st-icons:
        - abbr: SHI
          href: https://selfh.st/icons/
          icon: sh-selfh-st
```

## `stacks/homepage/config/docker.yaml`

```yaml
---
# For configuration options and examples, please see:
# https://gethomepage.dev/latest/configs/docker/

# my-docker:
#   host: 127.0.0.1
#   port: 2375

andromeda:
  socket: /var/run/docker.sock

hyperion:
  host: 10.10.10.1
  port: 2375
```

## `stacks/homepage/config/services.yaml`

```yaml
---
# For configuration options and examples, please see:
# https://gethomepage.dev/latest/configs/services

- base:
    - nexus:
        href: https://nexus.{{HOMEPAGE_VAR_DOMAIN_NAME}}
        siteMonitor: https://nexus.{{HOMEPAGE_VAR_DOMAIN_NAME}}
        description: Wincor i5-7500
        icon: proxmox # https://nextpertise.net/proxmox.png
    - hyperion:
        href: https://hyperion.{{HOMEPAGE_VAR_DOMAIN_NAME}}
        icon: sh-asustor
        description: Asustor NAS
        siteMonitor: https://hyperion.{{HOMEPAGE_VAR_DOMAIN_NAME}}
    - pbs:
        href: https://pbs.{{HOMEPAGE_VAR_DOMAIN_NAME}}
        icon: proxmox-backup-server
        description: Proxmox backup software
        siteMonitor: https://pbs.{{HOMEPAGE_VAR_DOMAIN_NAME}}
    - GL.iNet:
        href: https://10.0.1.1
        icon: openwrt
        description: GL.iNet web panel
        # siteMonitor: https://10.0.1.1:8080
    - adguard:
        href: http://10.0.1.1:3000
        icon: adguard-home
        description: DNS
        # siteMonitor: http://10.0.1.1:3000
    - tempest:
        href: https://tempest.{{HOMEPAGE_VAR_DOMAIN_NAME}}
        siteMonitor: https://tempest.{{HOMEPAGE_VAR_DOMAIN_NAME}}
        description: Lenovo m73 tiny
        icon: proxmox # https://nextpertise.net/proxmox.png
    # - OpenWRT:
    #     href: http://10.0.1.1:8080
    #     icon: openwrt
    #     description: LuCI web panel
    #     siteMonitor: http://10.0.1.1:8080
    # - homeassistant:
    #     href: https://ha.{{HOMEPAGE_VAR_DOMAIN_NAME}}
    #     icon: sh-home-assistant
    #     description: Home assistant
    #     siteMonitor: https://ha.{{HOMEPAGE_VAR_DOMAIN_NAME}}
```

## `stacks/homepage/config/settings.yaml`

```yaml
---
# For configuration options and examples, please see:
# https://gethomepage.dev/latest/configs/settings

# providers:
  # openweathermap: openweathermapapikey
  # weatherapi: weatherapiapikey

background:
  image: /images/background.jpg
  # image: https://images.unsplash.com/photo-1502790671504-542ad42d5189?auto=format&fit=crop&w=2560&q=80
  # image: https://unsplash.com/photos/LI748t0BK8w/download?ixid=M3wxMjA3fDB8MXxhbGx8fHx8fHx8fHwxNzAyNzYxNDU3fA&force=true&w=1920
  blur: sm

cardBlur: sm # sm, "", md, etc... see https://tailwindcss.com/docs/backdrop-blur

theme: dark # or light

color: slate

statusStyle: "dot" # "" | dot | basic

bookmarksStyle: icons

headerStyle: boxed

# Hide the visible API error messages either globally in settings.yaml:
hideErrors: true

# By default the release version is displayed at the bottom of the page.
# To hide this, use the hideVersion setting, like so:
hideVersion: true

useEqualHeights: true

# Wspólny szablon dla grup (dowolna nazwa klucza ignorowana przez Homepage)
x-group-defaults: &group_defaults
  header: false
  style: row
  columns: 3

layout:
  base:
    <<: *group_defaults
  core:
    <<: *group_defaults
  multimedia:
    <<: *group_defaults
  docs:
    <<: *group_defaults
  tools:
    <<: *group_defaults
```

## `stacks/homepage/config/widgets.yaml`

```yaml
---
# For configuration options and examples, please see:
# https://gethomepage.dev/latest/configs/service-widgets

- resources:
    cpu: true
    memory: true
    disk: /

# - search:
#     provider: custom
#     url: https://search.{{HOMEPAGE_VAR_DOMAIN_NAME}}/search?category_general=1&language=auto&time_range=&safesearch=0&theme=simple&q=
#     target: _blank
#     suggestionUrl: https://ac.ecosia.org/autocomplete?type=list&q= # Optional
#     showSearchSuggestions: true # Optional

- datetime:
    text_size: sm # 4xl, 3xl, 2xl, xl, md, sm, xs
    locale: pl
    format:
        dateStyle: short
        timeStyle: short
        hourCycle: h23
```

## `stacks/immich/compose.yaml`

```yaml
name: immich

services:
  immich-server:
    container_name: immich_server
    image: ghcr.io/immich-app/immich-server:v4.0.0
    restart: always
    security_opt:
      - no-new-privileges:true

    x-backup:
      strategy: builtin-gui          # builtin-gui | builtin-env | ofelia | sidecar | none
      schedule: "0 3 * * *"          # tylko dla GUI, bo nie ma tego w ENV ani labels
      target: /data/backups
      includes: [postgres_data]
      restore: "UI: Restore"
      note: "Retencja 7 dni"

    devices:
      - /dev/dri:/dev/dri

    secrets:
      - db_password
    
    volumes:
      # Główny folder immich na NAS po NFS:
      - type: volume
        source: immich_library
        target: /data
        volume:
          nocopy: true
      # Foldery wyłączone z NFS zachowane na SSD (dla wydajności)
      - thumbs:/data/thumbs
      - encoded_video:/data/encoded-video
      - cache:/cache
      # Zrzuty bazy PostgreSQL (wbudowany mechanizm Immicha) prosto na NAS po NFS:
      - type: volume
        source: backups
        target: /data/backups
        volume:
          nocopy: true

    env_file:
      - .env
    environment:
      TZ: ${TZ:-Europe/Warsaw}
      DB_PASSWORD_FILE: /run/secrets/db_password
    
    networks:
      - proxy
      - default
    # ports:
    #   - '2283:2283'
    
    depends_on:
      - redis
      - database

    healthcheck:
      disable: false

    labels:
      traefik.enable: "true"
      traefik.docker.network: proxy
      traefik.http.routers.immich.rule: Host(`immich.${DOMAIN_NAME}`)
      traefik.http.routers.immich.entrypoints: websecure
      traefik.http.routers.immich.tls.certresolver: letsencrypt
      traefik.http.routers.immich.middlewares: default-chain@docker
      traefik.http.services.immich.loadbalancer.server.port: 2283

      homepage.group: multimedia
      homepage.name: immich
      homepage.icon: sh-immich
      homepage.href: https://immich.${DOMAIN_NAME}
      homepage.description: Photos manager


  immich-machine-learning:
    container_name: immich_machine_learning
    image: ghcr.io/immich-app/immich-machine-learning:v4.0.0-openvino
    restart: always
    security_opt:
      - no-new-privileges:true
    x-backup: { strategy: none }
    devices:
      - /dev/dri:/dev/dri
    volumes:
      - model-cache:/cache
    env_file:
      - .env
    healthcheck:
      disable: false

  redis:
    container_name: immich_redis
    image: docker.io/valkey/valkey:9@sha256:3add1a336a920ea54770a001ab6feb3da5fceea96a40373a3a2cd469b815f0b7
    restart: always
    security_opt:
      - no-new-privileges:true
    x-backup: { strategy: none }
    healthcheck:
      test: redis-cli ping | grep -q PONG || exit 1

  database:
    container_name: immich_postgres
    image: ghcr.io/immich-app/postgres:19-vectorchord1.5.0
    restart: always
    security_opt:
      - no-new-privileges:true
    x-backup: { strategy: none }
    environment:
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
      POSTGRES_USER: ${DB_USERNAME:-postgres}
      POSTGRES_DB: ${DB_DATABASE_NAME:-immich}
      POSTGRES_INITDB_ARGS: "--data-checksums"
      DB_STORAGE_TYPE: SSD
    secrets:
      - db_password
    volumes:
      - postgres_data:/var/lib/postgresql/data
    shm_size: 128mb
    healthcheck:
      disable: false

networks:
  proxy:
    external: true

secrets:
  db_password:
    file: ./db_password.sops.secret

volumes:
  model-cache:
  postgres_data:
  thumbs:
  encoded_video:
  cache:

  # Udziały NFSv4.2 na NAS hyperion po łączu P2P
  immich_library:
    driver: local
    driver_opts:
      type: "nfs"
      o: "addr=10.10.10.1,rw,nfsvers=4.2,noatime,nodiratime,nconnect=8,hard"
      device: ":/volume1/photos/immich"

  backups:
    driver: local
    driver_opts:
      type: "nfs"
      o: "addr=10.10.10.1,rw,nfsvers=4.2,noatime,nodiratime,nconnect=8,hard"
      device: ":/volume1/Backup/apps-docker/immich"
```

## `stacks/jellyfin/compose.yaml`

```yaml
name: jellyfin

services:
  jellyfin:
    image: jellyfin/jellyfin:12.4
    container_name: jellyfin
    restart: unless-stopped
    security_opt:
      - no-new-privileges:true
    devices:
      - /dev/dri:/dev/dri
    environment:
      TZ: ${TZ:-Europe/Warsaw}
      JELLYFIN_PublishedServerUrl: https://jellyfin.${DOMAIN_NAME}
    volumes:
      - config:/config
      - cache:/cache
      - type: volume
        source: video
        target: /video
        read_only: true
        volume:
          nocopy: true
          subpath: "library"
    # Porty opcjonalne — ruch HTTPS obsługuje Traefik; UDP tylko dla autodiscovery/DLNA w LAN
    ports:
      # - "8096:8096"
      - "7359:7359/udp"
      - "1900:1900/udp"
    networks:
      - proxy
    labels:
      traefik.enable: "true"
      traefik.docker.network: proxy
      traefik.http.routers.jellyfin.rule: Host(`jellyfin.${DOMAIN_NAME}`)
      traefik.http.routers.jellyfin.entrypoints: websecure
      traefik.http.routers.jellyfin.tls.certresolver: letsencrypt
      traefik.http.services.jellyfin.loadbalancer.server.port: 8096

      homepage.group: multimedia
      homepage.name: Jellyfin
      homepage.icon: sh-jellyfin
      homepage.href: https://jellyfin.${DOMAIN_NAME}
      homepage.description: Multimedia manager

      docker-volume-backup.stop-during-backup: "jellyfin"

  backup:
    image: offen/docker-volume-backup:v2
    container_name: jellyfin-backup
    restart: unless-stopped
    security_opt:
      - no-new-privileges:true
    environment:
      TZ: ${TZ:-Europe/Warsaw}
      BACKUP_CRON_EXPRESSION: "0 3 * * *"
      BACKUP_FILENAME: "jellyfin-config-%Y-%m-%dT%H-%M-%S.tar.gz"
      BACKUP_PRUNING_PREFIX: "jellyfin-config-"
      BACKUP_RETENTION_DAYS: "7"
      BACKUP_STOP_DURING_BACKUP_LABEL: "jellyfin"
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock:ro
      - config:/backup/config:ro
      - type: volume
        source: backups
        target: /archive
        volume:
          nocopy: true

networks:
  proxy:
    external: true

volumes:
  config:
  cache:
  video:
    driver: local
    driver_opts:
      type: "nfs"
      o: "addr=10.10.10.1,rw,nfsvers=4.2,noatime,nodiratime,nconnect=8,hard"
      device: ":/volume1/video" # dopasuj do dokładnej ścieżki eksportu na hyperionie
  backups:
    driver: local
    driver_opts:
      type: "nfs"
      o: "addr=10.10.10.1,rw,nfsvers=4.2,noatime,nodiratime,nconnect=8,hard"
      device: ":/volume1/Backup/apps-docker/jellyfin"
```

## `stacks/karakeep/compose.yaml`

```yaml
name: karakeep

services:
  web:
    container_name: karakeep
    image: ghcr.io/karakeep-app/karakeep:0.36.0
    restart: unless-stopped
    security_opt:
      - no-new-privileges:true
    entrypoint: # wczytanie klucza OpenAI z pliku sekretu
      - /bin/sh
      - -lc
      - |
        export OPENAI_API_KEY="$$(cat /run/secrets/gemini_api_key)"
        exec /init
    secrets:
      - gemini_api_key
    volumes:
      - data:/data
    env_file:
      - .env
      - secrets.sops.env
    environment:
      TZ: ${TZ:-Europe/Warsaw}
      NEXTAUTH_URL: https://karakeep.${DOMAIN_NAME}
      MEILI_ADDR: http://meilisearch:7700
      BROWSER_WEB_URL: http://chrome:9222
      DATA_DIR: /data # DON'T CHANGE THIS
    networks:
      - default
      - proxy
    # ports:
    #   - 3000:3000
    labels:
      traefik.enable: "true"
      traefik.docker.network: proxy
      traefik.http.routers.karakeep.rule: Host(`karakeep.${DOMAIN_NAME}`)
      traefik.http.routers.karakeep.entrypoints: websecure
      traefik.http.routers.karakeep.tls.certresolver: letsencrypt
      traefik.http.services.karakeep.loadbalancer.server.port: "3000"

      homepage.group: docs
      homepage.name: Karakeep
      homepage.icon: sh-karakeep
      homepage.href: https://karakeep.${DOMAIN_NAME}
      homepage.description: Bookmarks and web archivization

      docker-volume-backup.stop-during-backup: "karakeep"

  chrome:
    container_name: karakeep-chrome
    image: ghcr.io/karakeep-app/karakeep-chrome:release
    security_opt:
      - no-new-privileges:true
    x-backup: { strategy: none }
    restart: unless-stopped
    init: true
    command:
      - --disable-gpu
      - --disable-dev-shm-usage
      - --hide-scrollbars
      - --disable-blink-features=AutomationControlled
      - --window-size=1440,900
  
  meilisearch:
    container_name: karakeep-meilisearch
    image: getmeili/meilisearch:v1.55.0
    security_opt:
      - no-new-privileges:true
    x-backup: { strategy: none }
    restart: unless-stopped
    env_file:
      - .env
      - secrets.sops.env
    environment:
      MEILI_NO_ANALYTICS: "true"
      #   MEILI_UPGRADE_DB: "true" # tylko na czas podbicia wersji
    volumes:
      - meilisearch:/meili_data

  backup:
    container_name: karakeep-backup
    image: offen/docker-volume-backup:v2
    restart: unless-stopped
    security_opt:
      - no-new-privileges:true
    environment:
      TZ: ${TZ:-Europe/Warsaw}
      BACKUP_CRON_EXPRESSION: "0 3 * * *"
      BACKUP_FILENAME: "karakeep-data-%Y-%m-%dT%H-%M-%S.tar.gz"
      BACKUP_PRUNING_PREFIX: "karakeep-data-"
      BACKUP_RETENTION_DAYS: "7"
      BACKUP_STOP_DURING_BACKUP_LABEL: "karakeep"
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock:ro
      - data:/backup/data:ro
      - type: volume
        source: backups
        target: /archive
        volume:
          nocopy: true

secrets:
  gemini_api_key:
    file: ./gemini_api_key.sops.secret

networks:
  default:
  proxy:
    external: true

volumes:
  data:
  meilisearch:

  backups:
    driver: local
    driver_opts:
      type: "nfs"
      o: "addr=10.10.10.1,rw,nfsvers=4.2,noatime,nodiratime,nconnect=8,hard"
      device: ":/volume1/Backup/apps-docker/karakeep"
```

## `stacks/navidrome/compose.yaml`

```yaml
name: navidrome

services:
  navidrome:
    container_name: navidrome
    image: navidrome/navidrome:0.66.0
    restart: unless-stopped
    security_opt: [ no-new-privileges:true ]
    
    x-backup:
      restore: "navidrome backup restore --backup-file <plik.db>"

    environment:
      TZ: ${TZ:-Europe/Warsaw}
      ND_LOGLEVEL: info
      ND_CONFIGFILE: /data/navidrome.toml
      ND_BASEURL: https://navidrome.${DOMAIN_NAME}  # Base URL to configure Navidrome behind a proxy
      ND_SHAREURL: https://navidrome.${DOMAIN_NAME} # Base URL for shared links. Useful when your server address is not a public (ex: Tailscale)
      ND_ENABLETRANSCODINGCONFIG: false # włącza możliwość konfiguracji transkodowania
      ND_BACKUP_PATH: "/backups"        # folder kopii zapasowej
      ND_BACKUP_SCHEDULE: "0 3 * * *"   # codziennie o 3:00 w nocy
      ND_BACKUP_COUNT: 7                # retencja: trzyma 7 ostatnich kopii
      ND_SCANNER_SCHEDULE: "@every 1h"   # lub np. "*/30 * * * *" albo "0 */2 * * *"
      ND_SCANNER_WATCHERWAIT: "0"        # opcjonalnie: wyłącza inotify watcher
    
    volumes:
      - data:/data

      - type: volume
        source: backups
        target: /backups
        volume:
          nocopy: true  # Zapobiega kopiowaniu plików startowych z obrazu na NFS

      - type: volume
        source: music
        target: /music
        read_only: true
        volume:
          nocopy: true  # Zapobiega kopiowaniu plików startowych z obrazu na NFS
      
      - type: volume
        source: mornye_inbox
        target: /mornye
        read_only: true
        volume:
          nocopy: true  # Zapobiega kopiowaniu plików startowych z obrazu na NFS
    
    networks: [ proxy ]
    # ports:
      # - "4533:4533"   # Web UI / API (może być zamknięty w LAN jeśli tylko reverse proxy)
      # - "4534:4534"   # DLNA/UPnP
      # - "1900:1900/udp"   # SSDP discovery
    
    
    labels:
      traefik.enable: "true"
      traefik.docker.network: proxy
      traefik.http.routers.navidrome.rule: Host(`navidrome.${DOMAIN_NAME}`)
      traefik.http.routers.navidrome.entrypoints: websecure
      traefik.http.routers.navidrome.tls.certresolver: letsencrypt
      traefik.http.services.navidrome.loadbalancer.server.port: 4533
    
      homepage.group: multimedia
      homepage.name: navidrome
      homepage.icon: sh-navidrome
      homepage.href: https://navidrome.${DOMAIN_NAME}
      homepage.description: Music server

networks:
  proxy:
    external: true

volumes:
  data:
  backups:
    driver: local
    driver_opts:
      type: "nfs"
      o: "addr=10.10.10.1,rw,nfsvers=4.2,noatime,nodiratime,nconnect=8,hard"
      device: ":/volume1/Backup/apps-docker/navidrome"
  music:
    driver: local
    driver_opts:
      type: "nfs"
      o: "addr=10.10.10.1,rw,nfsvers=4.2,noatime,nodiratime,nconnect=8,hard"
      device: ":/volume1/music"
  mornye_inbox:
    driver: local
    driver_opts:
      type: "nfs"
      o: "addr=10.10.10.1,rw,nfsvers=4.2,noatime,nodiratime,nconnect=8,hard"
      device: ":/volume1/mornye_inbox"
```

## `stacks/ofelia/compose.yaml`

```yaml
name: ofelia

services:
  ofelia:
    image: mcuadros/ofelia:0.3.23
    container_name: ofelia
    restart: unless-stopped
    x-backup: { strategy: none }

    security_opt:
      - no-new-privileges:true
    
    command: daemon --docker
    
    environment:
      TZ: ${TZ:-Europe/Warsaw}
    
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock:ro
```

## `stacks/paperless/compose.yaml`

```yaml
# base on https://github.com/paperless-ngx/paperless-ngx/blob/dev/docker/compose/docker-compose.postgres.yml
name: paperless

services:
  broker:
    container_name: paperless_broker
    image: docker.io/valkey/valkey:9-alpine
    security_opt:
      - no-new-privileges:true
    x-backup: { strategy: none }
    restart: unless-stopped
    volumes:
      - redisdata:/data

  db:
    container_name: paperless_db
    image: docker.io/library/postgres:18
    security_opt:
      - no-new-privileges:true
    x-backup: { strategy: none }
    restart: unless-stopped
    volumes:
      - pgdata:/var/lib/postgresql
    environment:
      POSTGRES_DB: paperless
      POSTGRES_USER: paperless
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password

  webserver:
    container_name: paperless
    image: ghcr.io/paperless-ngx/paperless-ngx:3.6.3
    restart: unless-stopped
    security_opt:
      - no-new-privileges:true
    depends_on:
      - db
      - broker
    networks:
      default:
      proxy:
        gw_priority: 1
    # ports:
    #   - "8000:8000"

    volumes:
      - data:/usr/src/paperless/data
      - media:/usr/src/paperless/media
      - type: volume
        source: backups
        target: /usr/src/paperless/export
        volume:
          nocopy: true
      - type: volume
        source: consume
        target: /usr/src/paperless/consume
        volume:
          nocopy: true
    
    environment:
      PAPERLESS_REDIS: redis://broker:6379
      PAPERLESS_DBHOST: db
      PAPERLESS_DBENGINE: postgresql
      PAPERLESS_TIME_ZONE: ${TZ:-Europe/Warsaw}
      PAPERLESS_URL: https://paperless.${DOMAIN_NAME}
      PAPERLESS_TRUSTED_PROXIES: traefik
      PAPERLESS_COOKIE_SECURE: true
      PAPERLESS_DBPASS_FILE: /run/secrets/db_password
      PAPERLESS_SECRET_KEY_FILE: /run/secrets/secret_key
      PAPERLESS_OCR_LANGUAGE: pol+eng
      PAPERLESS_OCR_LANGUAGES: pol
    
    secrets:
      - db_password
      - secret_key
    
    x-backup:
      target: /export
      restore: "document_importer ../export"
    
    labels:
      traefik.enable: "true"
      traefik.docker.network: proxy
      traefik.http.routers.paperless.rule: Host(`paperless.${DOMAIN_NAME}`)
      traefik.http.routers.paperless.entrypoints: websecure
      traefik.http.routers.paperless.tls.certresolver: letsencrypt
      traefik.http.services.paperless.loadbalancer.server.port: "8000"

      homepage.group: docs
      homepage.name: paperless
      homepage.icon: sh-paperless-ngx
      homepage.href: https://paperless.${DOMAIN_NAME}
      homepage.description: Documents manager

      ofelia.enabled: "true"
      ofelia.job-exec.paperless-export.schedule: "0 0 3 * * *"
      ofelia.job-exec.paperless-export.command: "document_exporter ../export -d -p"
      ofelia.job-exec.paperless-export.no-overlap: "true"

secrets:
  db_password:
    file: ./db_password.sops.secret
  secret_key:
    file: ./secret_key.sops.secret

networks:
  default:
    internal: true
  proxy:
    external: true

volumes:
  data:
  media:
  pgdata:
  redisdata:

  backups:
    driver: local
    driver_opts:
      type: "nfs"
      o: "addr=10.10.10.1,rw,nfsvers=4.2,noatime,nodiratime,nconnect=8,hard"
      device: ":/volume1/Backup/apps-docker/paperless"
  consume:
    driver: local
    driver_opts:
      type: "nfs"
      o: "addr=10.10.10.1,rw,nfsvers=4.2,noatime,nodiratime,nconnect=8,hard"
      device: ":/volume1/consume/documents"
```

## `stacks/seedbox-sync/compose.yaml`

```yaml
name: seedbox-sync

services:
  seedbox-sync:
    image: rclone/rclone:1.76
    container_name: seedbox-sync
    restart: "no"
    security_opt: [ no-new-privileges:true ]
    env_file: [ secrets.sops.env ]
    entrypoint: ["/bin/sh", "/usr/local/bin/sync.sh"]
    
    x-backup:
      strategy: none
    
    environment:
      TZ: ${TZ:-Europe/Warsaw}
    
    volumes:
      - ./sync.sh:/usr/local/bin/sync.sh:ro
      - type: volume
        source: video
        target: /video
        volume:
          nocopy: true
    
    secrets:
      - seedbox_ssh_key
      - seedbox_known_hosts
      - jellyfin_api_key
    
    networks:
      - default   # wyjście SFTP do Ultra.cc
      - proxy     # lokalny POST http://jellyfin:8096/Library/Refresh
    
    labels:
      ofelia.enabled: "true"
      ofelia.job-run.seedbox-sync.schedule: "0 */10 * * * *"
      ofelia.job-run.seedbox-sync.container: "seedbox-sync"
      ofelia.job-run.seedbox-sync.no-overlap: "true"

secrets:
  seedbox_ssh_key:
    file: ./seedbox_ssh_key.sops.secret
  seedbox_known_hosts:
    file: ./known_hosts.sops.secret
  jellyfin_api_key:
    file: ./jellyfin_api_key.sops.secret

networks:
  default:
  proxy:
    external: true

volumes:
  video:
    driver: local
    driver_opts:
      type: "nfs"
      o: "addr=10.10.10.1,rw,nfsvers=4.2,noatime,nodiratime,nconnect=8,hard"
      device: ":/volume1/video"
```

## `stacks/seedbox-sync/sync.sh`

```bash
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
```

## `stacks/seerr/compose.yaml`

```yaml
name: seerr

services:
  seerr:
    container_name: seerr
    image: ghcr.io/seerr-team/seerr:v3.5.2
    restart: unless-stopped
    init: true
    security_opt: [ no-new-privileges:true ]
    
    x-backup:
      strategy: sidecar
      includes: [config]
      restore: "Zatrzymaj kontener seerr i rozpakuj zawartość /backup/config z archiwum tar.gz do wolumenu seerr_config"
    
    environment:
      TZ: ${TZ:-Europe/Warsaw}
      LOG_LEVEL: info
    
    volumes:
      - config:/app/config
    
    networks:
      - default   # wyjście HTTPS na API Radarr/Sonarr na seedboxie
      - proxy     # Traefik oraz lokalne API http://jellyfin:8096
    
    labels:
      traefik.enable: "true"
      traefik.docker.network: proxy
      traefik.http.routers.seerr.rule: Host(`seerr.${DOMAIN_NAME}`)
      traefik.http.routers.seerr.entrypoints: websecure
      traefik.http.routers.seerr.tls.certresolver: letsencrypt
      traefik.http.services.seerr.loadbalancer.server.port: 5055

      homepage.group: multimedia
      homepage.name: Seerr
      homepage.icon: sh-seerr
      homepage.href: https://seerr.${DOMAIN_NAME}
      homepage.description: Media requests

      docker-volume-backup.stop-during-backup: "seerr"

  backup:
    image: offen/docker-volume-backup:v2
    container_name: seerr-backup
    restart: unless-stopped
    security_opt: [ no-new-privileges:true ]
    environment:
      TZ: ${TZ:-Europe/Warsaw}
      BACKUP_CRON_EXPRESSION: "0 3 * * *"
      BACKUP_FILENAME: "seerr-config-%Y-%m-%dT%H-%M-%S.tar.gz"
      BACKUP_PRUNING_PREFIX: "seerr-config-"
      BACKUP_RETENTION_DAYS: "7"
      BACKUP_STOP_DURING_BACKUP_LABEL: "seerr"
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock:ro
      - config:/backup/config:ro
      - type: volume
        source: backups
        target: /archive
        volume:
          nocopy: true

networks:
  default:
  proxy:
    external: true

volumes:
  config:
  backups:
    driver: local
    driver_opts:
      type: "nfs"
      o: "addr=10.10.10.1,rw,nfsvers=4.2,noatime,nodiratime,nconnect=8,hard"
      device: ":/volume1/Backup/apps-docker/seerr"
```

## `stacks/traefik/compose.yaml`

```yaml
name: traefik

services:
  traefik:
    image: traefik:v3.8.3
    container_name: traefik
    restart: always
    x-backup: { strategy: none }

    security_opt:
      - no-new-privileges:true

    environment:
      TZ: ${TZ:-Europe/Warsaw}
      CF_DNS_API_TOKEN_FILE: /run/secrets/cf_dns_api_token

    secrets:
      - cf_dns_api_token

    ports:
      - "80:80"
      - "443:443/tcp"   # HTTP/1.1 i HTTP/2
      - "443:443/udp"   # wymagane przez HTTP/3 (QUIC)
      # - "8880:8880"   # potrzebne tylko, jeśli cloudflared działa poza siecią Dockera

    volumes:
      - /var/run/docker.sock:/var/run/docker.sock:ro
      - certs:/var/traefik/certs

    configs:
      - source: traefik_static
        target: /etc/traefik/traefik.yml

    healthcheck:
      test: ["CMD", "traefik", "healthcheck", "--ping"]
      interval: 30s
      timeout: 5s
      retries: 3
      start_period: 10s
      start_interval: 2s

    networks:
      - proxy
      - tunnel

    labels:
      traefik.enable: "true"
      traefik.docker.network: proxy

      # Middleware: headers
      traefik.http.middlewares.headers.headers.browserXssFilter: "true"
      traefik.http.middlewares.headers.headers.contentTypeNosniff: "true"
      traefik.http.middlewares.headers.headers.forceSTSHeader: "true"
      traefik.http.middlewares.headers.headers.stsSeconds: "15552000"
      traefik.http.middlewares.headers.headers.stsIncludeSubdomains: "true"
      traefik.http.middlewares.headers.headers.stsPreload: "true"
      traefik.http.middlewares.headers.headers.referrerPolicy: "strict-origin-when-cross-origin"
      traefik.http.middlewares.headers.headers.permissionsPolicy: "camera=(), microphone=(), geolocation=()"
      traefik.http.middlewares.headers.headers.frameDeny: "true"

      # Middleware: compression
      traefik.http.middlewares.compression.compress: "true"

      # Middleware: default-chain
      traefik.http.middlewares.default-chain.chain.middlewares: "headers@docker,compression@docker"

      # Dashboard
      traefik.http.routers.traefik.rule: Host(`traefik.${DOMAIN_NAME}`)
      traefik.http.routers.traefik.entrypoints: websecure
      traefik.http.routers.traefik.service: api@internal
      traefik.http.routers.traefik.tls: "true"
      traefik.http.routers.traefik.tls.certresolver: letsencrypt
      traefik.http.routers.traefik.tls.domains[0].main: ${DOMAIN_NAME}
      traefik.http.routers.traefik.tls.domains[0].sans: "*.${DOMAIN_NAME},*.andromeda.${DOMAIN_NAME}"

      # Homepage
      homepage.group: core
      homepage.name: Traefik (andromeda)
      homepage.icon: traefik
      homepage.href: https://traefik.${DOMAIN_NAME}
      homepage.description: Reverse Proxy

networks:
  proxy:
    external: true
  tunnel:
    external: true

volumes:
  certs:

secrets:
  cf_dns_api_token:
    file: ./cf_dns_api_token.sops.secret

configs:
  traefik_static:
    content: |
      global:
        checkNewVersion: false
        sendAnonymousUsage: false

      api:
        dashboard: true
        insecure: false
        debug: false
        disableDashboardAd: true

      ping: {}

      log:
        level: INFO

      accessLog:
        bufferingSize: 100

      entryPoints:
        web:
          address: ":80"
          http:
            redirections:
              entryPoint:
                to: websecure
                scheme: https
                permanent: true
        websecure:
          address: ":443"
          http3: {}
          http:
            aliasHeadersStrategy: delete
            middlewares:
              - default-chain@docker
        cloudflared:
          address: ":8880"

      providers:
        docker:
          endpoint: "unix:///var/run/docker.sock"
          exposedByDefault: false
          network: proxy

      serversTransport:
        insecureSkipVerify: true

      certificatesResolvers:
        letsencrypt:
          acme:
            email: ${EMAIL}
            storage: /var/traefik/certs/acme.json
            keyType: EC256
            dnsChallenge:
              provider: cloudflare
              resolvers:
                - "1.1.1.1:53"
                - "8.8.8.8:53"
```

## `stacks/twingate/compose.yaml`

```yaml
name: twingate

services:
  connector:
    container_name: twingate-connector
    image: twingate/connector:1.98.0
    restart: unless-stopped
    x-backup: { strategy: none }
    
    security_opt:
      - no-new-privileges:true
    
    env_file:
      - secrets.sops.env
    
    environment:
      TZ: ${TZ:-Europe/Warsaw}
      TWINGATE_LOG_LEVEL: "3"
      TWINGATE_LOG_ANALYTICS: "v3"
      TWINGATE_LABEL_HOSTNAME: "andromeda"
      TWINGATE_LABEL_DEPLOYED_BY: "docker"

    sysctls:
      net.ipv4.ping_group_range: "0 2147483647"
    mem_limit: 128m
```

## `stacks/wallos/compose.yaml`

```yaml
name: wallos

services:
  wallos:
    image: bellamy/wallos:6.2.1
    container_name: wallos
    restart: unless-stopped
    security_opt:
      - no-new-privileges:true
    environment:
      TZ: ${TZ:-Europe/Warsaw}
    volumes:
      - db:/var/www/html/db
      - logos:/var/www/html/images/uploads/logos
    networks:
      - proxy
    labels:
      traefik.enable: "true"
      traefik.docker.network: proxy
      traefik.http.routers.wallos.rule: Host(`wallos.${DOMAIN_NAME}`)
      traefik.http.routers.wallos.entrypoints: websecure
      traefik.http.routers.wallos.tls.certresolver: letsencrypt
      traefik.http.services.wallos.loadbalancer.server.port: 80

      homepage.group: tools # dostosuj do nazw grup w swoim Homepage
      homepage.name: Wallos
      homepage.icon: sh-wallos
      homepage.href: https://wallos.${DOMAIN_NAME}
      homepage.description: Subscription manager

      docker-volume-backup.stop-during-backup: "wallos"

  backup:
    image: offen/docker-volume-backup:v2
    container_name: wallos-backup
    restart: unless-stopped
    security_opt:
      - no-new-privileges:true
    environment:
      TZ: ${TZ:-Europe/Warsaw}
      BACKUP_CRON_EXPRESSION: "0 3 * * *"
      BACKUP_FILENAME: "wallos-data-%Y-%m-%dT%H-%M-%S.tar.gz"
      BACKUP_PRUNING_PREFIX: "wallos-data-"
      BACKUP_RETENTION_DAYS: "7"
      BACKUP_STOP_DURING_BACKUP_LABEL: "wallos"
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock:ro
      - db:/backup/db:ro
      - logos:/backup/logos:ro
      - type: volume
        source: backups
        target: /archive
        volume:
          nocopy: true

networks:
  proxy:
    external: true

volumes:
  db:
  logos:
  backups:
    driver: local
    driver_opts:
      type: "nfs"
      o: "addr=10.10.10.1,rw,nfsvers=4.2,noatime,nodiratime,nconnect=8,hard"
      device: ":/volume1/Backup/apps-docker/wallos"
```
