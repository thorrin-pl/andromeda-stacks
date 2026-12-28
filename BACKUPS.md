# Backup i zadania cykliczne

> Plik generowany automatycznie przez GitHub Actions z `x-backup:`, `labels:` oraz `environment:` / jawnych `env_file:` w plikach `compose.yaml`. Nie edytuj ręcznie.

Usługi z backupem: **9** | `strategy: none`: **9** | Bez deklaracji: **11**

| Stack / Usługa | Strategia | Harmonogram | Cel / Zakres | Retencja | Odtwarzanie | Uwagi |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| [`audiobookshelf`](stacks/audiobookshelf/compose.yaml)<br>`audiobookshelf` | `builtin-gui` | `0 3 * * *` | cel: `/backups`<br>dane: `config`, `metadata` | — | UI: Settings -> Backups | Retencja i harmonogram siedzą w SQLite (/config) |
| [`couchdb`](stacks/couchdb/compose.yaml)<br>`couchdb` | `sidecar` | `0 3 * * *` | cel: `backups`<br>dane: `couchdb_data` | 7 dni | — | prefix: `couchdb-data-` |
| [`hermes`](stacks/hermes/compose.yaml)<br>`hermes-agent` | `sidecar` | `0 3 * * *` | cel: `backups`<br>dane: `hermes_data`<br>pomiń: `^/backup/data/(installs/[^/]+/(environments\|pm-runtime)\|cache/(uv\|scratch))/` | 7 dni | — | prefix: `hermes-data-` |
| [`jellyfin`](stacks/jellyfin/compose.yaml)<br>`jellyfin` | `sidecar` | `0 3 * * *` | cel: `backups`<br>dane: `config` | 7 dni | — | prefix: `jellyfin-config-` |
| [`karakeep`](stacks/karakeep/compose.yaml)<br>`meilisearch` | `sidecar` | `0 3 * * *` | cel: `backups`<br>dane: `data`, `meilisearch` | 7 dni | — | prefix: `karakeep-data-` |
| [`karakeep`](stacks/karakeep/compose.yaml)<br>`web` | `sidecar` | `0 3 * * *` | cel: `backups`<br>dane: `data`, `meilisearch` | 7 dni | — | prefix: `karakeep-data-` |
| [`navidrome`](stacks/navidrome/compose.yaml)<br>`navidrome` | `builtin-env` | `0 3 * * *` | cel: `/backups` | 7 kopii | navidrome backup restore --backup-file <plik.db> | — |
| [`paperless`](stacks/paperless/compose.yaml)<br>`webserver` | `ofelia` | `0 0 3 * * *` | cel: `/export` | — | document_importer ../export | paperless-export: `document_exporter ../export -d -p` |
| [`wallos`](stacks/wallos/compose.yaml)<br>`wallos` | `sidecar` | `0 3 * * *` | cel: `backups`<br>dane: `db`, `logos` | 7 dni | — | prefix: `wallos-data-` |

## Usługi bez deklaracji ani wykrytego backupu

- [`backrest`](stacks/backrest/compose.yaml) — `backrest`
- [`backrest-test`](stacks/backrest-test/compose.yaml) — `backrest-test`
- [`forgejo`](stacks/forgejo/compose.yaml) — `forgejo`
- [`hermes`](stacks/hermes/compose.yaml) — `docker-proxy`
- [`immich`](stacks/immich/compose.yaml) — `database`
- [`immich`](stacks/immich/compose.yaml) — `immich-machine-learning`
- [`immich`](stacks/immich/compose.yaml) — `immich-server`
- [`immich`](stacks/immich/compose.yaml) — `redis`
- [`karakeep`](stacks/karakeep/compose.yaml) — `chrome`
- [`paperless`](stacks/paperless/compose.yaml) — `broker`
- [`paperless`](stacks/paperless/compose.yaml) — `db`

<details><summary>Usługi bez backupu (<code>strategy: none</code>) — 9</summary>

| Stack / Usługa | Uwagi |
| :--- | :--- |
| [`audiobookshelf`](stacks/audiobookshelf/compose.yaml) — `abs-agg` | — |
| [`audiobookshelf`](stacks/audiobookshelf/compose.yaml) — `lubimyczytac-abs` | — |
| [`doco-cd`](doco-cd/compose.yaml) — `doco-cd` | — |
| [`dozzle`](stacks/dozzle/compose.yaml) — `dozzle` | — |
| [`homepage`](stacks/homepage/compose.yaml) — `homepage` | — |
| [`ofelia`](stacks/ofelia/compose.yaml) — `ofelia` | — |
| [`ps3netsrv`](stacks/ps3netsrv/compose.yaml) — `ps3netsrv` | — |
| [`traefik`](stacks/traefik/compose.yaml) — `traefik` | — |
| [`twingate`](stacks/twingate/compose.yaml) — `connector` | — |

</details>
