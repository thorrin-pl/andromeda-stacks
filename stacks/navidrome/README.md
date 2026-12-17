# Navidrome (`andromeda`)

Serwer muzyczny kompatybilny z API Subsonic/OpenSubsonic, wdrażany w modelu GitOps przez **Doco-CD** na hoście `andromeda`.

* **Obraz:** `navidrome/navidrome:latest`
* **Adres publiczny:** `https://navidrome.${DOMAIN_NAME}`
* **Dane aplikacji (`/data`):** lokalny wolumen na SSD (baza SQLite + cache)
* **Biblioteka muzyczna (`/music`):** udział NFS z NAS `hyperion` (tylko do odczytu)
* **Kopie zapasowe (`/backups`):** udział NFS z NAS `hyperion`

---

## Konfiguracja zmiennych środowiskowych

### 1. Zmienne w obecnym `compose.yaml`

| Zmienna | Aktualna wartość | Opis |
| :--- | :--- | :--- |
| `TZ` | `Europe/Warsaw` | Strefa czasowa kontenera (wpływa na znaczniki czasu w logach oraz harmonogram cron kopii zapasowych). |
| `ND_LOGLEVEL` | `info` | Poziom szczegółowości logów (`error`, `warn`, `info`, `debug`, `trace`). |
| `ND_BASEURL` *(zakomentowana)* | `/navidrome` | Bazowy adres URL, gdy Navidrome działa za reverse proxy w podkatalogu (np. `/navidrome`) lub pod pełną domeną (`https://navidrome.${DOMAIN_NAME}`). |
| `ND_PUBLISHED_SERVER_URL` | `https://navidrome.${DOMAIN_NAME}` | **Uwaga:** patrz sekcja poniżej — nie jest to natywna zmienna Navidrome. |
| `ND_ENABLETRANSCODINGCONFIG` | `true` | Odblokowuje zakładkę **Settings → Transcoding** w panelu WWW, umożliwiającą dodawanie i edycję profili FFmpeg. Domyślnie wyłączone ze względów bezpieczeństwa. |
| `ND_CONFIGFILE` | `/data/navidrome.toml` | Ścieżka do opcjonalnego pliku konfiguracyjnego TOML. Jeśli plik nie istnieje, Navidrome korzysta wyłącznie ze zmiennych środowiskowych i wartości domyślnych. |
| `ND_TRANSCODING_MPNORM192_COMMAND` | `ffmpeg -i %s ...` | **Uwaga:** patrz sekcja poniżej — profile transkodowania konfiguruje się w UI, nie przez zmienne `ND_TRANSCODING_*`. |
| `ND_TRANSCODING_MPNORM192_MIMETYPE` | `audio/mpeg` | Docelowy typ MIME dla profilu transkodowania MP3 (patrz uwaga poniżej). |
| `ND_TRANSCODING_MPNORM192_FILEEXTENSION` | `mp3` | Docelowe rozszerzenie pliku dla profilu transkodowania (patrz uwaga poniżej). |
| `ND_BACKUP_PATH` | `/backups` | Katalog wewnątrz kontenera, do którego zapisywane są kopie zapasowe bazy SQLite (zamontowany udział NFS). |
| `ND_BACKUP_SCHEDULE` | `0 3 * * *` | Harmonogram automatycznych kopii w formacie cron (codziennie o 3:00 w nocy). |
| `ND_BACKUP_COUNT` | `7` | Retencja kopii zapasowych — liczba ostatnich plików bazy przechowywanych w `/backups`. |

> **Ważne uwagi do obecnej konfiguracji:**
> 1. **`ND_PUBLISHED_SERVER_URL`** — Navidrome nie rozpoznaje tej zmiennej (pochodzi z konfiguracji Jellyfina) i po prostu ją ignoruje. Jeśli chcesz wskazać publiczny adres instancji (np. dla linków udostępniania lub odkrywania serwera), użyj `ND_BASEURL: "https://navidrome.${DOMAIN_NAME}"` albo `ND_SHAREURL: "https://navidrome.${DOMAIN_NAME}"`.
> 2. **`ND_TRANSCODING_MPNORM192_*`** — Navidrome nie wczytuje własnych profili transkodowania ze zmiennych środowiskowych. Profile FFmpeg są zapisywane **w bazie SQLite** (dzięki czemu trafiają również do kopii zapasowych!). Aby aktywować swój profil z normalizacją głośności dla radia samochodowego:
>    * Zostaw `ND_ENABLETRANSCODINGCONFIG: "true"`.
>    * W panelu WWW wejdź w **Settings → Transcoding → Add** i wpisz:
>      * **Name:** `mpnorm192`
>      * **Target Format:** `mp3`
>      * **Default Bit Rate:** `192`
>      * **Command:**
>        ```text
>        ffmpeg -i %s -ss %t -map 0:a:0 -af "loudnorm=I=-14:TP=-1.5:LRA=11,acompressor=threshold=-20dB:ratio=3:attack=5:release=250" -c:a libmp3lame -b:a %bk -v 0 -f mp3 -
>        ```
>    * Następnie w **Settings → Players** wybierz klienta używanego w samochodzie i przypisz mu profil `mpnorm192`.
>    * Po zapisaniu profilu możesz opcjonalnie zmienić `ND_ENABLETRANSCODINGCONFIG` z powrotem na `false` (profil w bazie nadal będzie działał, a zablokujesz jego przypadkową edycję z UI).

---

### 2. Dodatkowe przydatne zmienne środowiskowe

Poniższe zmienne można dopisać w sekcji `environment:` pliku `compose.yaml` według potrzeb:

#### Skanowanie i biblioteka
| Zmienna | Przykładowa wartość | Opis |
| :--- | :--- | :--- |
| `ND_SCANSCHEDULE` | `@every 1h` | Częstotliwość automatycznego skanowania `/music` (np. `@every 1h`, `0 4 * * *` lub `0`, aby wyłączyć auto-skan). |
| `ND_AUTOIMPORTPLAYLISTS` | `true` | Automatyczny import plików playlist `.m3u` / `.m3u8` znalezionych w katalogu z muzyką. |
| `ND_DEFAULTPLAYLISTPUBLICVISIBILITY` | `false` | Czy zaimportowane playlisty mają być domyślnie widoczne dla wszystkich użytkowników. |

#### Transkodowanie i pamięć podręczna (Cache)
| Zmienna | Przykładowa wartość | Opis |
| :--- | :--- | :--- |
| `ND_TRANSCODINGCACHESIZE` | `500MB` | Maksymalny rozmiar cache dla transkodowanych plików (domyślnie `100MB`, `0` wyłącza cache). Przydatne przy transkodowaniu pod radio samochodowe. |
| `ND_IMAGECACHESIZE` | `200MB` | Maksymalny rozmiar cache dla przeskalowanych okładek albumów (domyślnie `100MB`). |
| `ND_COVERARTQUALITY` | `80` | Jakość kompresji JPEG/WebP dla okładek w procentach (domyślnie `75`). |
| `ND_DEFAULTDOWNSAMPLINGFORMAT` | `opus` | Domyślny format transkodowania, gdy klient prosi o ograniczenie bitrate'u bez podania kodeka. |
| `ND_AUTOTRANSCODEDOWNLOAD` | `false` | Jeśli `true`, pobierane utwory używają ustawień transkodowania klienta zamiast oryginalnych plików (np. FLAC). |

#### Interfejs użytkownika i udostępnianie
| Zmienna | Przykładowa wartość | Opis |
| :--- | :--- | :--- |
| `ND_DEFAULTLANGUAGE` | `pl` | Domyślny język interfejsu WWW przy pierwszym logowaniu w nowej przeglądarce. |
| `ND_DEFAULTTHEME` | `Dark` | Domyślny motyw interfejsu (np. `Dark`, `Light`, `Spotify-ish`, `Nord`). |
| `ND_SESSIONTIMEOUT` | `24h` | Czas ważności sesji w interfejsie WWW (np. `24h`, `72h`). |
| `ND_ENABLESHARING` | `true` | Włącza możliwość generowania publicznych linków do utworów/albumów/playlist. |
| `ND_SHAREURL` | `https://navidrome.${DOMAIN_NAME}` | Bazowy adres URL dla linków udostępniania (przydatne za reverse proxy). |
| `ND_DEFAULTSHAREEXPIRATION` | `168h` | Domyślny czas wygasania nowych linków udostępniania (domyślnie `8760h` = 1 rok). |
| `ND_ENABLEDOWNLOADS` | `true` | Zezwala użytkownikom na pobieranie plików muzycznych (domyślnie `true`). |
| `ND_ENABLEGRAVATAR` | `false` | Włącza pobieranie awatarów użytkowników z serwisu Gravatar. |

#### Metadane, okładki i integracje zewnętrzne
| Zmienna | Przykładowa wartość | Opis |
| :--- | :--- | :--- |
| `ND_AGENTS` | `deezer,lastfm,listenbrainz` | Kolejność źródeł metadanych (biografie i zdjęcia artystów). |
| `ND_DEEZER_ENABLED` | `true` | Włącza/wyłącza pobieranie metadanych z Deezera. |
| `ND_DEEZER_LANGUAGE` | `pl,en` | Preferowana kolejność języków dla biografii artystów z Deezera. |
| `ND_LASTFM_APIKEY` | `...` *(SOPS)* | Klucz API Last.fm (do scrobblingu i metadanych). |
| `ND_LASTFM_SECRET` | `...` *(SOPS)* | Sekret API Last.fm. |

#### Bezpieczeństwo
| Zmienna | Przykładowa wartość | Opis |
| :--- | :--- | :--- |
| `ND_AUTHREQUESTLIMIT` | `5` | Maksymalna liczba prób logowania z jednego IP w oknie czasowym (ochrona przed brute-force). |
| `ND_AUTHWINDOWLENGTH` | `20s` | Długość okna czasowego dla limitu prób logowania. |

---

## Kopie zapasowe (Backup & Restore)

### Co jest zabezpieczane?
* **W kopii zapasowej (SQLite):** konta użytkowników, playlisty, polubienia, oceny, historia i statystyki odsłuchań, przypisane odtwarzacze oraz własne profile transkodowania.
* **Poza kopią zapasową:** pliki muzyczne (leżą na NAS `hyperion`) oraz zmienne środowiskowe `compose.yaml` (trzymane w repozytorium Git / Doco-CD).

### Ręczne wykonanie i czyszczenie kopii (SSH na `andromeda`)
Można wykonać na działającym kontenerze (Navidrome robi spójny zrzut bazy w locie):

```bash
# Wymuszenie natychmiastowej kopii zapasowej do /backups
docker exec navidrome navidrome backup create

# Ręczne usunięcie starych kopii zgodnie z ND_BACKUP_COUNT
docker exec navidrome navidrome backup prune
```

---

### Procedura odtwarzania kopii zapasowej (Doco-CD)

> **Uwaga krytyczna:** Podczas odtwarzania bazy główny kontener `navidrome` **musi być zatrzymany**. Równoczesny dostęp do pliku SQLite spowoduje uszkodzenie bazy.
>
> Odtwarzanie działa zarówno na **istniejącej instalacji** (nadpisze aktualną bazę), jak i na **czystym wolumenie** po awarii.

#### Krok 1: Zatrzymaj kontener Navidrome
Zaloguj się po SSH na `andromedę` i zatrzymaj usługę (Doco-CD nie uruchomi jej z powrotem, dopóki nie pojawi się nowy commit w Git):

```bash
docker stop navidrome
```

#### Krok 2: Sprawdź dostępny plik kopii w `/backups`
```bash
docker run --rm --volumes-from navidrome --entrypoint ls navidrome/navidrome:latest -lh /backups
```

#### Krok 3: Odtwórz bazę jednorazowym kontenerem
Podmień `<nazwa_pliku.db>` na wybraną kopię z poprzedniego kroku:

```bash
docker run --rm -it \
  --volumes-from navidrome \
  navidrome/navidrome:latest \
  backup restore --backup-file /backups/<nazwa_pliku.db>
```

*(Jeśli w `compose.yaml` używasz parametru `user: 1000:100`, dodaj tu flagę `--user 1000:100`, aby odtworzony plik bazy zachował właściwego właściciela).*

Gdy Navidrome poprosi o potwierdzenie nadpisania bazy, wpisz **`YES`** i zatwierdź klawiszem Enter.

#### Krok 4: Uruchom Navidrome ponownie
```bash
docker start navidrome
```

#### Krok 5: Weryfikacja
Sprawdź logi kontenera, aby upewnić się, że baza uruchomiła się bez błędów:

```bash
docker logs navidrome --tail 50
```

### Odtwarzanie po awarii (na czystej maszynie)
1. Pozwól **Doco-CD** normalnie wdrożyć stack `navidrome` (utworzy kontener, lokalny wolumen `data` oraz zamontuje udziały NFS `music` i `backups`).
2. Wykonaj **Kroki 1–5** z powyższej procedury.

---

## Przydatne polecenia diagnostyczne (CLI)

```bash
# Podgląd logów na żywo
docker logs -f navidrome

# Wymuszenie pełnego skanowania biblioteki muzycznej
docker exec navidrome navidrome scan -f

# Sprawdzenie integralności bazy danych
docker exec navidrome navidrome doctor

# Lista brakujących plików w bazie
docker exec navidrome navidrome missing list
```