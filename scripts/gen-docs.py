#!/usr/bin/env python3
from __future__ import annotations

import argparse
from pathlib import Path
import re
import sys
import yaml

ROOT = Path(".").resolve()
SCAN_DIRS = [ROOT / "stacks", ROOT / "doco-cd"]
OUTPUT_FILE = ROOT / "BACKUPS.md"

ALLOWED_XBACKUP_KEYS = {
    "strategy",
    "schedule",
    "target",
    "includes",
    "excludes",
    "retention",
    "restore",
    "note",
}
ALLOWED_STRATEGIES = {
    "builtin-gui",
    "builtin-env",
    "ofelia",
    "sidecar",
    "backrest",
    "none",
}
ENV_PREFIXES = ("ND_BACKUP_", "BACKUP_")
OFELIA_JOB_RE = re.compile(r"^ofelia\.(job-(?:exec|run|service-run|local))\.([^.]+)\.(.+)$")


def to_str(val: object) -> str:
    if val is None:
        return ""
    if isinstance(val, bool):
        return "true" if val else "false"
    return str(val).strip()


def esc_cell(text: str) -> str:
    return text.replace("|", r"\|").replace("\r\n", " ").replace("\n", "<br>")


def md_code(text: str) -> str:
    clean = esc_cell(text)
    if "`" in clean:
        return f"`` {clean} ``"
    return f"`{clean}`"


def normalize_kv_block(raw: object) -> dict[str, str]:
    out: dict[str, str] = {}
    if isinstance(raw, dict):
        for k, v in raw.items():
            out[str(k).strip()] = to_str(v)
    elif isinstance(raw, list):
        for item in raw:
            s = to_str(item)
            if not s:
                continue
            if "=" in s:
                k, v = s.split("=", 1)
                out[k.strip()] = v.strip()
            else:
                out[s] = ""
    return out


def load_plain_env_file(path: Path) -> dict[str, str]:
    name = path.name.lower()
    if name == "secrets.env" or ".sops." in name or not path.is_file():
        return {}
    if not path.is_relative_to(ROOT):
        return {}

    content = path.read_text(encoding="utf-8", errors="replace")
    if "ENC[AES256_GCM" in content or "sops_version=" in content or "sops_mac=" in content:
        return {}

    out: dict[str, str] = {}
    for raw_line in content.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[7:].strip()
        if "=" not in line:
            continue
        k, v = line.split("=", 1)
        k = k.strip()
        v = v.strip()
        if len(v) >= 2 and v[0] == v[-1] and v[0] in ("'", '"'):
            v = v[1:-1]
        if not k.startswith(ENV_PREFIXES) or "ENC[" in v:
            continue
        out[k] = v
    return out


def extract_backup_env(svc: dict, compose_dir: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    env_files = svc.get("env_file")
    if isinstance(env_files, str):
        env_files = [env_files]
    if isinstance(env_files, list):
        for entry in env_files:
            rel = entry if isinstance(entry, str) else (
                entry.get("path") if isinstance(entry, dict) else None
            )
            if isinstance(rel, str) and rel.strip():
                candidate = (compose_dir / rel.strip()).resolve()
                out.update(load_plain_env_file(candidate))

    for k, v in normalize_kv_block(svc.get("environment")).items():
        if k.startswith(ENV_PREFIXES) and "ENC[" not in v:
            out[k] = v
    return out


def extract_volumes(svc: dict) -> list[tuple[str, str, str]]:
    vols: list[tuple[str, str, str]] = []
    raw = svc.get("volumes")
    if not isinstance(raw, list):
        return vols
    for item in raw:
        if isinstance(item, str):
            parts = item.split(":")
            if len(parts) >= 2:
                vols.append((parts[0].strip(), parts[1].strip(), ""))
        elif isinstance(item, dict):
            src = to_str(item.get("source"))
            tgt = to_str(item.get("target"))
            vol_opts = item.get("volume")
            subpath = to_str(vol_opts.get("subpath")) if isinstance(vol_opts, dict) else ""
            if tgt:
                vols.append((src, tgt, subpath))
    return vols


def parse_ofelia_jobs(labels: dict[str, str]) -> dict[str, dict[str, str]]:
    jobs: dict[str, dict[str, str]] = {}
    for k, v in labels.items():
        m = OFELIA_JOB_RE.match(k)
        if not m:
            continue
        job_id = f"{m.group(1)}:{m.group(2)}"
        jobs.setdefault(job_id, {})[m.group(3)] = v
    return jobs


def as_str_list(val: object) -> list[str]:
    if val is None:
        return []
    if isinstance(val, str):
        return [val.strip()] if val.strip() else []
    if isinstance(val, list):
        return [to_str(x) for x in val if to_str(x)]
    return []


def validate_xbackup(raw: object, rel_path: str, svc_name: str, errors: list[str]) -> dict:
    if raw is None:
        return {}
    if not isinstance(raw, dict):
        errors.append(f"{rel_path} [{svc_name}]: 'x-backup' musi być mapą YAML.")
        return {}

    unknown = sorted(set(raw.keys()) - ALLOWED_XBACKUP_KEYS)
    if unknown:
        errors.append(
            f"{rel_path} [{svc_name}]: nieznane klucze w 'x-backup': {', '.join(unknown)}."
        )

    strategy = raw.get("strategy")
    if strategy is not None:
        s_val = to_str(strategy)
        if not isinstance(strategy, str) or s_val not in ALLOWED_STRATEGIES:
            allowed = ", ".join(sorted(ALLOWED_STRATEGIES))
            errors.append(
                f"{rel_path} [{svc_name}]: niepoprawna wartość 'strategy: {strategy}' "
                f"(dozwolone: {allowed})."
            )

    for list_key in ("includes", "excludes"):
        if list_key in raw and raw[list_key] is not None:
            lv = raw[list_key]
            if not (
                isinstance(lv, str)
                or (isinstance(lv, list) and all(isinstance(x, (str, int, float)) for x in lv))
            ):
                errors.append(
                    f"{rel_path} [{svc_name}]: '{list_key}' musi być tekstem lub listą."
                )

    for scalar_key in ("schedule", "target", "retention", "restore", "note"):
        if scalar_key in raw and raw[scalar_key] is not None:
            if isinstance(raw[scalar_key], (dict, list)):
                errors.append(
                    f"{rel_path} [{svc_name}]: '{scalar_key}' musi być pojedynczą wartością."
                )
    return raw


def discover_compose_files() -> list[tuple[str, Path]]:
    found: list[tuple[str, Path]] = []
    for base in SCAN_DIRS:
        if not base.exists():
            continue
        direct = base / "compose.yaml"
        if direct.is_file():
            found.append((base.name, direct))
        for child in sorted(p for p in base.iterdir() if p.is_dir()):
            cf = child / "compose.yaml"
            if cf.is_file():
                found.append((child.name, cf))
    return found


def format_ofelia_fields(jobs: dict[str, dict[str, str]]) -> tuple[list[str], list[str]]:
    schedules: list[str] = []
    commands: list[str] = []
    multi = len(jobs) > 1
    for job_id in sorted(jobs):
        meta = jobs[job_id]
        name = job_id.split(":", 1)[1]
        if meta.get("schedule"):
            sched = md_code(meta["schedule"])
            schedules.append(f"{esc_cell(name)}: {sched}" if multi else sched)
        cmd = meta.get("command") or meta.get("image") or ""
        if cmd:
            commands.append(f"{esc_cell(name)}: {md_code(cmd)}")
    return schedules, commands


def parse_stack(stack_name: str, cf: Path, errors: list[str], warnings: list[str]) -> dict:
    rel_path = cf.relative_to(ROOT).as_posix()
    result = {
        "backups": [],
        "none": [],
        "missing": [],
        "other_ofelia": [],
    }

    try:
        doc = yaml.safe_load(cf.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        errors.append(f"{rel_path}: błąd składni YAML: {exc}")
        return result

    if not isinstance(doc, dict):
        return result
    services = doc.get("services")
    if not isinstance(services, dict):
        return result

    labels_map: dict[str, dict[str, str]] = {}
    envs_map: dict[str, dict[str, str]] = {}
    xbackup_map: dict[str, dict] = {}
    ofelia_map: dict[str, dict[str, dict[str, str]]] = {}

    for svc_name, svc in services.items():
        if not isinstance(svc, dict):
            continue
        labels = normalize_kv_block(svc.get("labels"))
        labels_map[svc_name] = labels
        envs_map[svc_name] = extract_backup_env(svc, cf.parent)
        ofelia_map[svc_name] = parse_ofelia_jobs(labels)
        if "x-backup" in svc:
            xbackup_map[svc_name] = validate_xbackup(svc.get("x-backup"), rel_path, svc_name, errors)
        else:
            xbackup_map[svc_name] = {}

    attached_sidecars: dict[str, list[dict]] = {}
    consumed_sidecars: set[str] = set()

    for svc_name, svc in services.items():
        if not isinstance(svc, dict):
            continue
        image = to_str(svc.get("image"))
        if "offen/docker-volume-backup" not in image:
            continue

        env = envs_map[svc_name]
        stop_label = env.get("BACKUP_STOP_DURING_BACKUP_LABEL") or "true"
        vols = extract_volumes(svc)
        includes = [src or Path(tgt).name for src, tgt, _ in vols if tgt.startswith("/backup/")]
        archives = [f"{src}/{sp}" if sp else src for src, tgt, sp in vols if tgt == "/archive" and src]
        note_parts: list[str] = []
        if env.get("BACKUP_PRUNING_PREFIX"):
            note_parts.append(f"prefix: {md_code(env['BACKUP_PRUNING_PREFIX'])}")
        elif env.get("BACKUP_FILENAME"):
            note_parts.append(f"plik: {md_code(env['BACKUP_FILENAME'])}")

        info = {
            "sidecar": svc_name,
            "schedule": env.get("BACKUP_CRON_EXPRESSION", ""),
            "target": ", ".join(archives) or "/archive",
            "includes": includes,
            "excludes": [env["BACKUP_EXCLUDE_REGEXP"]] if env.get("BACKUP_EXCLUDE_REGEXP") else [],
            "retention": f"{env['BACKUP_RETENTION_DAYS']} dni" if env.get("BACKUP_RETENTION_DAYS") else "",
            "note": "; ".join(note_parts),
        }

        matched = [
            target_name
            for target_name, t_labels in labels_map.items()
            if target_name != svc_name
            and t_labels.get("docker-volume-backup.stop-during-backup") == stop_label
        ]
        if matched:
            for target_name in matched:
                attached_sidecars.setdefault(target_name, []).append(info)
            if not xbackup_map.get(svc_name):
                consumed_sidecars.add(svc_name)
        else:
            attached_sidecars.setdefault(svc_name, []).append(info)

    for svc_name, svc in services.items():
        if not isinstance(svc, dict):
            continue
        xb = xbackup_map[svc_name]
        env = envs_map[svc_name]
        labels = labels_map[svc_name]
        ofelia_jobs = ofelia_map[svc_name]
        sidecars = attached_sidecars.get(svc_name, [])
        has_nd_env = any(k in env for k in ("ND_BACKUP_PATH", "ND_BACKUP_SCHEDULE", "ND_BACKUP_COUNT"))
        has_backrest = labels.get("backrest.stop") == "true"

        strategy = to_str(xb.get("strategy"))
        if not strategy:
            if ofelia_jobs:
                strategy = "ofelia"
            elif sidecars:
                strategy = "sidecar"
            elif has_nd_env:
                strategy = "builtin-env"
            elif has_backrest:
                strategy = "backrest"

        if strategy == "none":
            result["none"].append((stack_name, svc_name, rel_path, to_str(xb.get("note"))))
            if ofelia_jobs:
                scheds, cmds = format_ofelia_fields(ofelia_jobs)
                result["other_ofelia"].append({
                    "stack": stack_name,
                    "service": svc_name,
                    "file": rel_path,
                    "schedule": "<br>".join(scheds) or "—",
                    "command": "<br>".join(cmds) or "—",
                })
            continue

        if not strategy:
            if svc_name in consumed_sidecars:
                continue
            warnings.append(
                f"{rel_path} [{svc_name}]: brak 'x-backup' oraz brak wykrytych etykiet/zmiennych backupu."
            )
            result["missing"].append((stack_name, svc_name, rel_path))
            continue

        ofelia_scheds, ofelia_cmds = format_ofelia_fields(ofelia_jobs)

        schedule_cell = md_code(to_str(xb["schedule"])) if xb.get("schedule") else ""
        if not schedule_cell:
            if sidecars and any(s["schedule"] for s in sidecars):
                schedule_cell = "<br>".join(md_code(s["schedule"]) for s in sidecars if s["schedule"])
            elif env.get("ND_BACKUP_SCHEDULE"):
                schedule_cell = md_code(env["ND_BACKUP_SCHEDULE"])
            elif ofelia_scheds:
                schedule_cell = "<br>".join(ofelia_scheds)

        target = to_str(xb.get("target"))
        if not target:
            if sidecars:
                target = ", ".join(dict.fromkeys(s["target"] for s in sidecars if s["target"]))
            elif env.get("ND_BACKUP_PATH"):
                target = env["ND_BACKUP_PATH"]

        includes = as_str_list(xb.get("includes")) if "includes" in xb else (
            [x for s in sidecars for x in s["includes"]] if sidecars else []
        )
        includes = list(dict.fromkeys(includes))

        excludes = as_str_list(xb.get("excludes")) if "excludes" in xb else (
            [x for s in sidecars for x in s["excludes"]] if sidecars else []
        )
        excludes = list(dict.fromkeys(excludes))

        retention = to_str(xb.get("retention"))
        if not retention:
            if sidecars and any(s["retention"] for s in sidecars):
                retention = "; ".join(dict.fromkeys(s["retention"] for s in sidecars if s["retention"]))
            elif env.get("ND_BACKUP_COUNT"):
                retention = f"{env['ND_BACKUP_COUNT']} kopii"

        restore = to_str(xb.get("restore"))
        if not restore:
            warnings.append(f"{rel_path} [{svc_name}]: brak pola 'x-backup.restore'.")

        scope_parts: list[str] = []
        if target:
            scope_parts.append(f"cel: {md_code(target)}")
        if includes:
            scope_parts.append("dane: " + ", ".join(md_code(x) for x in includes))
        if excludes:
            scope_parts.append("pomiń: " + ", ".join(md_code(x) for x in excludes))

        note_parts: list[str] = []
        if ofelia_cmds:
            note_parts.extend(ofelia_cmds)
        if sidecars:
            for s in sidecars:
                if s["note"]:
                    note_parts.append(s["note"])
        if xb.get("note"):
            note_parts.append(esc_cell(to_str(xb["note"])))

        result["backups"].append({
            "stack": stack_name,
            "service": svc_name,
            "file": rel_path,
            "strategy": strategy,
            "schedule": schedule_cell or "—",
            "scope": "<br>".join(scope_parts) or "—",
            "retention": esc_cell(retention) or "—",
            "restore": esc_cell(restore) or "—",
            "note": "<br>".join(note_parts) or "—",
        })

    return result


def render_markdown(backups: list[dict], none_list: list[tuple], missing: list[tuple], other_ofelia: list[dict]) -> str:
    backups.sort(key=lambda r: (r["stack"].lower(), r["service"].lower()))
    none_list.sort(key=lambda r: (r[0].lower(), r[1].lower()))
    missing.sort(key=lambda r: (r[0].lower(), r[1].lower()))
    other_ofelia.sort(key=lambda r: (r["stack"].lower(), r["service"].lower()))

    lines = [
        "# Backup i zadania cykliczne",
        "",
        "> Plik generowany automatycznie przez GitHub Actions z `x-backup:`, `labels:` oraz `environment:` / jawnych `env_file:` w plikach `compose.yaml`. Nie edytuj ręcznie.",
        "",
        f"Usługi z backupem: **{len(backups)}** | `strategy: none`: **{len(none_list)}** | Bez deklaracji: **{len(missing)}**",
        "",
        "| Stack / Usługa | Strategia | Harmonogram | Cel / Zakres | Retencja | Odtwarzanie | Uwagi |",
        "| :--- | :--- | :--- | :--- | :--- | :--- | :--- |",
    ]
    for r in backups:
        head = f"[`{r['stack']}`]({r['file']})<br>`{r['service']}`"
        lines.append(
            f"| {head} | `{r['strategy']}` | {r['schedule']} | {r['scope']} | {r['retention']} | {r['restore']} | {r['note']} |"
        )
    if not backups:
        lines.append("| — | — | Brak wykrytych backupów | — | — | — | — |")

    if other_ofelia:
        lines.extend([
            "",
            "## Pozostałe zadania cykliczne (Ofelia)",
            "",
            "| Stack / Usługa | Harmonogram | Polecenie |",
            "| :--- | :--- | :--- |",
        ])
        for o in other_ofelia:
            head = f"[`{o['stack']}`]({o['file']})<br>`{o['service']}`"
            lines.append(f"| {head} | {o['schedule']} | {o['command']} |")

    if missing:
        lines.extend([
            "",
            "## Usługi bez deklaracji ani wykrytego backupu",
            "",
        ])
        for stack, svc, rel in missing:
            lines.append(f"- [`{stack}`]({rel}) — `{svc}`")

    if none_list:
        lines.extend([
            "",
            f"<details><summary>Usługi bez backupu (<code>strategy: none</code>) — {len(none_list)}</summary>",
            "",
            "| Stack / Usługa | Uwagi |",
            "| :--- | :--- |",
        ])
        for stack, svc, rel, note in none_list:
            lines.append(f"| [`{stack}`]({rel}) — `{svc}` | {esc_cell(note) or '—'} |")
        lines.extend(["", "</details>"])

    lines.append("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Generuje BACKUPS.md z plików compose.yaml.")
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Zakończ błędem, jeśli jakaś usługa nie ma deklaracji backupu lub pola restore.",
    )
    parser.add_argument(
        "--check-only",
        action="store_true",
        help="Tylko waliduj schemat i wypisz ostrzeżenia bez zapisu BACKUPS.md.",
    )
    args = parser.parse_args()

    errors: list[str] = []
    warnings: list[str] = []
    all_backups: list[dict] = []
    all_none: list[tuple] = []
    all_missing: list[tuple] = []
    all_other_ofelia: list[dict] = []

    for stack_name, cf in discover_compose_files():
        parsed = parse_stack(stack_name, cf, errors, warnings)
        all_backups.extend(parsed["backups"])
        all_none.extend(parsed["none"])
        all_missing.extend(parsed["missing"])
        all_other_ofelia.extend(parsed["other_ofelia"])

    for w in warnings:
        print(f"::warning::{w}", file=sys.stderr)
    for e in errors:
        print(f"::error::{e}", file=sys.stderr)

    if errors:
        return 1
    if args.strict and warnings:
        return 1

    if not args.check_only:
        OUTPUT_FILE.write_text(
            render_markdown(all_backups, all_none, all_missing, all_other_ofelia),
            encoding="utf-8",
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())