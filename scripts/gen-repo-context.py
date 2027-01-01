#!/usr/bin/env python3
"""Generuje zbiorczy plik REPO_CONTEXT.md z jawnych plików konfiguracji repozytorium."""

from pathlib import Path
import re

OUTPUT_FILE = Path("REPO_CONTEXT.md")

# Dozwolone rozszerzenia plików tekstowych / konfiguracyjnych
ALLOWED_EXTENSIONS = {
    ".yaml", ".yml", ".env", ".json", ".toml", ".ini", ".conf", ".sh", ".py"
}

# Nazwy plików w katalogu głównym, które warto dołączyć
ROOT_FILES = {
    ".doco-cd.yaml",
    ".doco-cd.yml",
    ".pre-commit-config.yaml",
    ".gitleaks.toml",
    ".sops.yaml",
}

# Katalogi do skanowania (rekurencyjnie)
TARGET_DIRS = ["stacks", "doco-cd", ".github"]

# Wzorce nazw plików bezwzględnie pomijanych (sekrety / zaszyfrowane)
EXCLUDED_NAME_RE = re.compile(
    r"(\.sops(\.|$)|^secrets\.env$|vault.*\.ya?ml$|\.secret$|\.key$|\.pem$)",
    re.IGNORECASE,
)

# Sygnatury szyfrowania — dodatkowe zabezpieczenie przed przypadkowym dołączeniem
ENCRYPTED_MARKERS = ("ENC[AES256_GCM,", "$ANSIBLE_VAULT;")

LANG_MAP = {
    ".yaml": "yaml",
    ".yml": "yaml",
    ".env": "dotenv",
    ".json": "json",
    ".toml": "toml",
    ".ini": "ini",
    ".conf": "conf",
    ".sh": "bash",
    ".py": "python",
}


def should_include(path: Path) -> bool:
    if not path.is_file():
        return False
    if path.name == OUTPUT_FILE.name:
        return False
    if EXCLUDED_NAME_RE.search(path.name):
        return False
    if path.suffix.lower() not in ALLOWED_EXTENSIONS:
        return False
    # Pomiń pliki będące dowiązaniami symbolicznymi
    if path.is_symlink():
        return False
    return True


def collect_files() -> list[Path]:
    files: set[Path] = set()

    for root_name in ROOT_FILES:
        p = Path(root_name)
        if should_include(p):
            files.add(p)

    for dir_name in TARGET_DIRS:
        base = Path(dir_name)
        if not base.is_dir():
            continue
        for p in base.rglob("*"):
            if ".git" in p.parts:
                continue
            if should_include(p):
                files.add(p)

    return sorted(files, key=lambda x: x.as_posix())


def main() -> None:
    files = collect_files()
    sections: list[str] = [
        "# Repo Context Snapshot",
        "",
        "Automatycznie generowany plik zbiorczy ze wszystkimi jawnymi konfiguracjami stacków.",
        "Pliki zaszyfrowane (SOPS / Ansible Vault) oraz sekrety są celowo pomijane.",
        "",
    ]

    included_paths: list[str] = []

    for path in files:
        try:
            content = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue

        # Dodatkowy bezpiecznik na wypadek niestandardowej nazwy zaszyfrowanego pliku
        if any(marker in content for marker in ENCRYPTED_MARKERS):
            continue

        rel_path = path.as_posix()
        included_paths.append(rel_path)
        lang = LANG_MAP.get(path.suffix.lower(), "")

        # Użyj dłuższych backticków, jeśli w treści występują potrójne ```
        fence = "````" if "```" in content else "```"
        sections.append(f"## `{rel_path}`")
        sections.append("")
        sections.append(f"{fence}{lang}")
        sections.append(content.rstrip("\n"))
        sections.append(fence)
        sections.append("")

    # Wstaw spis treści zaraz po nagłówku
    toc = ["## Spis plików", ""] + [f"- `{p}`" for p in included_paths] + [""]
    final_output = "\n".join(sections[:5] + toc + sections[5:])

    OUTPUT_FILE.write_text(final_output, encoding="utf-8")
    print(f"Wygenerowano {OUTPUT_FILE} ({len(included_paths)} plików).")


if __name__ == "__main__":
    main()