# Backup i zadania cykliczne

> Plik generowany automatycznie przez GitHub Actions z `x-backup:`, `labels:` oraz `environment:` / jawnych `env_file:` w plikach `compose.yaml`. Nie edytuj ręcznie.

Usługi z backupem: **11** | `strategy: none`: **17** | Bez deklaracji: **0**

| Stack / Usługa | Strategia | Harmonogram | Cel / Zakres | Retencja | Odtwarzanie | Uwagi |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| [`audiobookshelf`](stacks/audiobookshelf/compose.yaml)<br>`audiobookshelf` | `builtin-gui` | `0 3 * * *` | cel: `/backups`<br>dane: `config`, `metadata` | — | UI: Settings -> Backups | Retencja i harmonogram siedzą w SQLite (/config) |
| [`couchdb`](stacks/couchdb/compose.yaml)<br>`couchdb` | `sidecar` | `0 3 * * *` | cel: `backups`<br>dane: `couchdb_data` | 7 dni | — | prefix: `couchdb-data-` |
| [`forgejo`](stacks/forgejo/compose.yaml)<br>`forgejo` | `sidecar` | `0 3 * * *` | cel: `backups`<br>dane: `data` | 7 dni | — | prefix: `forgejo-data-` |
| [`hermes`](stacks/hermes/compose.yaml)<br>`hermes-agent` | `sidecar` | `0 3 * * *` | cel: `backups`<br>dane: `hermes_data`<br>pomiń: `^/backup/data/(installs/[^/]+/(environments\|pm-runtime)\|cache/(uv\|scratch))/` | 7 dni | — | prefix: `hermes-data-` |
| [`immich`](stacks/immich/compose.yaml)<br>`immich-server` | `builtin-gui` | `0 3 * * *` | cel: `/data/backups`<br>dane: `postgres_data` | — | UI: Restore | Retencja 7 dni |
| [`jellyfin`](stacks/jellyfin/compose.yaml)<br>`jellyfin` | `sidecar` | `0 3 * * *` | cel: `backups`<br>dane: `config` | 7 dni | — | prefix: `jellyfin-config-` |
| [`karakeep`](stacks/karakeep/compose.yaml)<br>`web` | `sidecar` | `0 3 * * *` | cel: `backups`<br>dane: `data` | 7 dni | — | prefix: `karakeep-data-` |
| [`navidrome`](stacks/navidrome/compose.yaml)<br>`navidrome` | `builtin-env` | `0 3 * * *` | cel: `/backups` | 7 kopii | navidrome backup restore --backup-file <plik.db> | — |
| [`paperless`](stacks/paperless/compose.yaml)<br>`webserver` | `ofelia` | `0 0 3 * * *` | cel: `/export` | — | document_importer ../export | paperless-export: `document_exporter ../export -d -p` |
| [`seerr`](stacks/seerr/compose.yaml)<br>`seerr` | `sidecar` | `0 3 * * *` | cel: `backups`<br>dane: `config` | 7 dni | Zatrzymaj kontener seerr i rozpakuj zawartość /backup/config z archiwum tar.gz do wolumenu seerr_config | prefix: `seerr-config-` |
| [`wallos`](stacks/wallos/compose.yaml)<br>`wallos` | `sidecar` | `0 3 * * *` | cel: `backups`<br>dane: `db`, `logos` | 7 dni | — | prefix: `wallos-data-` |

## Pozostałe zadania cykliczne (Ofelia)

| Stack / Usługa | Harmonogram | Polecenie |
| :--- | :--- | :--- |
| [`seedbox-sync`](stacks/seedbox-sync/compose.yaml)<br>`seedbox-sync` | `0 */10 * * * *` | — |

<details><summary>Usługi bez backupu (<code>strategy: none</code>) — 17</summary>

| Stack / Usługa | Uwagi |
| :--- | :--- |
| [`audiobookshelf`](stacks/audiobookshelf/compose.yaml) — `abs-agg` | — |
| [`audiobookshelf`](stacks/audiobookshelf/compose.yaml) — `lubimyczytac-abs` | — |
| [`doco-cd`](doco-cd/compose.yaml) — `doco-cd` | — |
| [`dozzle`](stacks/dozzle/compose.yaml) — `dozzle` | — |
| [`hermes`](stacks/hermes/compose.yaml) — `docker-proxy` | — |
| [`homepage`](stacks/homepage/compose.yaml) — `homepage` | — |
| [`immich`](stacks/immich/compose.yaml) — `database` | — |
| [`immich`](stacks/immich/compose.yaml) — `immich-machine-learning` | — |
| [`immich`](stacks/immich/compose.yaml) — `redis` | — |
| [`karakeep`](stacks/karakeep/compose.yaml) — `chrome` | — |
| [`karakeep`](stacks/karakeep/compose.yaml) — `meilisearch` | — |
| [`ofelia`](stacks/ofelia/compose.yaml) — `ofelia` | — |
| [`paperless`](stacks/paperless/compose.yaml) — `broker` | — |
| [`paperless`](stacks/paperless/compose.yaml) — `db` | — |
| [`seedbox-sync`](stacks/seedbox-sync/compose.yaml) — `seedbox-sync` | — |
| [`traefik`](stacks/traefik/compose.yaml) — `traefik` | — |
| [`twingate`](stacks/twingate/compose.yaml) — `connector` | — |

</details>
