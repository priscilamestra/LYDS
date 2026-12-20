#!/usr/bin/env python3
"""Private Google Workspace configuration manager for LYDS (stdlib Python only).

Stores user-specific Google Drive folder IDs, template spreadsheet IDs, annual
Lead Central IDs, and individual list registrations outside any public skill or
plugin package (default: $LYDS_WORKSPACE_CONFIG or ~/.config/lyds/workspace.json,
mode 0600, atomic write). Refuses to write inside a skill/plugin tree.
"""

from __future__ import annotations

import argparse
import copy
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

SCHEMA_NAME = "lyds-google-workspace-config"
SCHEMA_VERSION = "1.0"
STORAGE_SCOPE = "private_local_only"

DEFAULT_MONTHS = [
    "Janeiro",
    "Fevereiro",
    "Março",
    "Abril",
    "Maio",
    "Junho",
    "Julho",
    "Agosto",
    "Setembro",
    "Outubro",
    "Novembro",
    "Dezembro",
]

VALID_MODES = ("pre-qualificacao", "enriquecimento", "pesquisa-completa")
ACCESS_STATUSES = ("ok", "auth_required", "access_denied", "not_found")
DRIVE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{10,}$")
PLACEHOLDER_TOKENS = ("placeholder", "example", "changeme", "your_", "seu_", "template_id", "folder_id")
PACKAGE_MARKERS = ("SKILL.md", "plugin.json", ".claude-plugin")


def default_config_path() -> Path:
    env_path = os.environ.get("LYDS_WORKSPACE_CONFIG", "").strip()
    if env_path:
        return Path(env_path).expanduser()
    return Path.home() / ".config" / "lyds" / "workspace.json"


def resolve_config_path(path_arg: str | None = None) -> Path:
    if path_arg and path_arg.strip():
        return Path(path_arg).expanduser()
    return default_config_path()


def empty_config(root_folder_name: str = "Leads") -> dict[str, Any]:
    return {
        "schema": SCHEMA_NAME,
        "schema_version": SCHEMA_VERSION,
        "storage_scope": STORAGE_SCOPE,
        "drive": {
            "root_folder_id": None,
            "root_folder_name": root_folder_name.strip() or "Leads",
            "templates_folder_id": None,
            "central_root_folder_id": None,
            "years": {},
        },
        "templates": {
            "central_spreadsheet_id": None,
            "lista_individual_spreadsheet_id": None,
        },
        "lists": [],
        "conventions": {
            "annual_central_title_pattern": "Central de Leads - {year}",
            "individual_list_title_pattern": "Lista {theme} / {month_num:02d}-{year}",
            "months": list(DEFAULT_MONTHS),
            "extend_rows_policy": (
                "Use lyds-templates --target extend-central or extend-lista "
                "before appending rows beyond the current grid capacity."
            ),
        },
    }


def validate_drive_id(value: Any, label: str) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{label} deve ser texto")
    cleaned = value.strip()
    if not cleaned:
        raise ValueError(f"{label} não pode ser vazio")
    if "://" in cleaned or "/" in cleaned or " " in cleaned:
        raise ValueError(f"{label} deve conter apenas o ID, nunca URL completa ou caminho")
    if not DRIVE_ID_RE.fullmatch(cleaned):
        raise ValueError(
            f"{label} inválido: esperado ID com mínimo de 10 caracteres [A-Za-z0-9_-]+"
        )
    low = cleaned.lower()
    if any(tok in low for tok in PLACEHOLDER_TOKENS):
        raise ValueError(f"{label} parece um placeholder, não um ID real")
    return cleaned


def validate_year(value: Any) -> str:
    s = str(value).strip()
    if not re.fullmatch(r"\d{4}", s):
        raise ValueError(f"Ano inválido: {value!r} (esperado YYYY)")
    yr = int(s)
    if yr < 2000 or yr > 2100:
        raise ValueError(f"Ano fora do intervalo permitido (2000..2100): {yr}")
    return s


def validate_month(value: str) -> str:
    cleaned = value.strip()
    for m in DEFAULT_MONTHS:
        if m.casefold() == cleaned.casefold():
            return m
    raise ValueError(f"Mês inválido: {value!r} (esperado um de: {', '.join(DEFAULT_MONTHS)})")


def assert_outside_package_tree(target: Path) -> None:
    resolved = target.resolve()
    for ancestor in (resolved.parent, *resolved.parent.parents):
        for marker in PACKAGE_MARKERS:
            if (ancestor / marker).exists():
                raise ValueError(
                    f"Destino recusado por segurança: '{target}' está dentro de árvore de pacote/skill/plugin "
                    f"(marcador '{marker}' detectado em '{ancestor}'). Use um caminho privado fora do pacote."
                )
        if (ancestor / "distributions" / "SHA256SUMS.txt").exists():
            raise ValueError(
                f"Destino recusado por segurança: '{target}' está dentro de árvore de distribuição pública "
                f"(marcador 'distributions/SHA256SUMS.txt' detectado em '{ancestor}'). Use um caminho privado fora do pacote."
            )


def load_config(path: Path, *, allow_missing: bool = True) -> tuple[dict[str, Any], bool]:
    if not path.exists():
        if allow_missing:
            return empty_config(), False
        raise FileNotFoundError(f"Arquivo de configuração privada ausente: {path}")
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError("Configuração privada inválida: raiz JSON deve ser objeto")
    if raw.get("schema") != SCHEMA_NAME or raw.get("schema_version") != SCHEMA_VERSION:
        raise ValueError(
            f"Schema incompatível: esperado {SCHEMA_NAME} v{SCHEMA_VERSION}"
        )
    cfg = copy.deepcopy(raw)
    defaults = empty_config()
    for key, value in defaults.items():
        if key not in cfg:
            cfg[key] = copy.deepcopy(value)
    for key in ("drive", "templates", "conventions"):
        if not isinstance(cfg[key], dict):
            raise ValueError(f"Configuração privada inválida: {key} deve ser objeto")
        for field, value in defaults[key].items():
            cfg[key].setdefault(field, copy.deepcopy(value))
    if not isinstance(cfg["lists"], list):
        raise ValueError("Configuração privada inválida: lists deve ser lista")
    return cfg, True


def save_config(path: Path, cfg: dict[str, Any]) -> Path:
    assert_outside_package_tree(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    payload = json.dumps(cfg, ensure_ascii=False, indent=2) + "\n"
    fd = os.open(tmp_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(payload)
            fh.flush()
            os.fsync(fh.fileno())
        os.chmod(tmp_path, 0o600)
        os.replace(tmp_path, path)
        os.chmod(path, 0o600)
    except Exception:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
        raise
    return path


def resolve_scope(
    cfg: dict[str, Any], *, year: str | None = None, month: str | None = None
) -> tuple[dict[str, Any], list[str]]:
    drive = cfg.get("drive", {})
    tpl = cfg.get("templates", {})
    needs: list[str] = []

    if not drive.get("root_folder_id"):
        needs.append("drive.root_folder_id")
    if not drive.get("templates_folder_id"):
        needs.append("drive.templates_folder_id")
    if not drive.get("central_root_folder_id"):
        needs.append("drive.central_root_folder_id")
    if not tpl.get("central_spreadsheet_id"):
        needs.append("templates.central_spreadsheet_id")
    if not tpl.get("lista_individual_spreadsheet_id"):
        needs.append("templates.lista_individual_spreadsheet_id")

    resolved: dict[str, Any] = {
        "root_folder_id": drive.get("root_folder_id"),
        "root_folder_name": drive.get("root_folder_name", "Leads"),
        "templates_folder_id": drive.get("templates_folder_id"),
        "central_root_folder_id": drive.get("central_root_folder_id"),
        "template_central_spreadsheet_id": tpl.get("central_spreadsheet_id"),
        "template_lista_individual_spreadsheet_id": tpl.get("lista_individual_spreadsheet_id"),
    }

    if month is not None and year is None:
        raise ValueError("Informe --year junto com --month")
    if year is not None:
        yr = validate_year(year)
        year_entry = (drive.get("years") or {}).get(yr) or {}
        resolved["year"] = yr
        resolved["year_folder_id"] = year_entry.get("folder_id")
        resolved["central_spreadsheet_id"] = year_entry.get("central_spreadsheet_id")
        resolved["central_title"] = year_entry.get("central_title") or f"Central de Leads - {yr}"
        if not year_entry.get("folder_id"):
            needs.append(f"drive.years.{yr}.folder_id")
        if not year_entry.get("central_spreadsheet_id"):
            needs.append(f"drive.years.{yr}.central_spreadsheet_id")
        if month is not None:
            m = validate_month(month)
            months_map = year_entry.get("months") or {}
            month_entry = months_map.get(m) or {}
            if month_entry.get("folder_id") and month_entry.get("folder_id") == year_entry.get("folder_id"):
                raise ValueError("A pasta mensal não pode ser a própria pasta anual")
            resolved["month"] = m
            resolved["month_folder_id"] = month_entry.get("folder_id")
            resolved["target_list_folder_id"] = month_entry.get("folder_id")
            if not month_entry.get("folder_id"):
                needs.append(f"drive.years.{yr}.months.{m}.folder_id")
            resolved["existing_lists_in_month"] = [
                item
                for item in cfg.get("lists", [])
                if str(item.get("year")) == yr and item.get("month") == m
            ]
        else:
            resolved["target_list_folder_id"] = None

    return resolved, needs


def build_plan(
    cfg: dict[str, Any],
    *,
    config_path: Path,
    exists: bool,
    year: str | None = None,
    month: str | None = None,
    root_folder_id: str | None = None,
    root_folder_name: str | None = None,
    access_status: str = "ok",
    failed_resource: str | None = None,
) -> tuple[dict[str, Any], int]:
    if access_status != "ok":
        messages = {
            "auth_required": (
                "Autorização do Google Workspace ausente ou expirada. Solicite ao usuário "
                "que autorize a integração Google Drive/Sheets antes de prosseguir."
            ),
            "access_denied": (
                "Sem permissão de acesso ao recurso configurado no Google Drive/Sheets. "
                "Solicite ao usuário que conceda permissão ou informe outro destino."
            ),
            "not_found": (
                "Recurso configurado não encontrado no Google Drive/Sheets (pode ter sido "
                "movido ou removido). Solicite confirmação ou correção do destino ao usuário."
            ),
        }
        return (
            {
                "ok": False,
                "status": access_status,
                "action": "request_user_action",
                "do_not_duplicate": True,
                "failed_resource": failed_resource,
                "config_path": str(config_path),
                "message": messages[access_status],
                "next_steps": [
                    "Não recrie pastas, templates nem planilhas automaticamente para evitar duplicação.",
                    "Solicite ao usuário autorização do Google Workspace ou correção do ID/destino.",
                    "Após confirmação do usuário, atualize o ID com `lyds-workspace set` e reexecute `lyds-workspace plan`.",
                ],
            },
            2,
        )

    eff_cfg = copy.deepcopy(cfg)
    if root_folder_name and root_folder_name.strip():
        eff_cfg["drive"]["root_folder_name"] = root_folder_name.strip()
    supplied_root_id = validate_drive_id(root_folder_id, "root_folder_id") if root_folder_id else None

    yr = validate_year(year) if year else None
    mo = validate_month(month) if month else None
    resolved, needs = resolve_scope(eff_cfg, year=yr, month=mo)
    eff_root_name = eff_cfg["drive"]["root_folder_name"]

    if not needs:
        steps = [
            {
                "step": 1,
                "action": "reuse",
                "resource": "root_folder",
                "id": resolved["root_folder_id"],
                "detail": f"Reutilizar pasta principal '{eff_root_name}' existente sem duplicar.",
            },
            {
                "step": 2,
                "action": "reuse",
                "resource": "templates",
                "central_spreadsheet_id": resolved["template_central_spreadsheet_id"],
                "lista_individual_spreadsheet_id": resolved["template_lista_individual_spreadsheet_id"],
                "detail": "Reutilizar templates oficiais já registrados na conta do usuário.",
            },
        ]
        if yr:
            steps.append(
                {
                    "step": 3,
                    "action": "reuse",
                    "resource": "annual_central",
                    "year": yr,
                    "spreadsheet_id": resolved["central_spreadsheet_id"],
                    "folder_id": resolved["year_folder_id"],
                    "detail": f"Reutilizar '{resolved['central_title']}' para o ano {yr} sem recriar.",
                }
            )
        if yr and mo:
            steps.append({
                "step": 4,
                "action": "verify",
                "resource": "month_folder",
                "id": resolved["month_folder_id"],
                "parent": resolved["year_folder_id"],
                "detail": "Confirme acesso, tipo pasta, nome, ausência da lixeira e parent anual exato; bloqueie se houver divergência ou ambiguidade.",
            })
            list_step: dict[str, Any] = {
                "step": 5,
                "action": "copy",
                "resource": "new_individual_list",
                "source_template_id": resolved["template_lista_individual_spreadsheet_id"],
                "destination_folder_id": resolved.get("target_list_folder_id"),
                "detail": (
                    "Para cada nova lista individual, copiar nativamente o Template Lista Individual "
                    "(Drive files.copy) na pasta mensal somente após verificar acesso e parent. Confira o parent da cópia, preencha, registre localmente e na aba mensal da Central anual, com readback; Status é manual. Se o registro falhar, reconcilie antes de repetir."
                ),
            }
            list_step["month"] = mo
            list_step["month_folder_id"] = resolved["month_folder_id"]
            steps.append(list_step)
        return (
            {
                "ok": True,
                "mode": "reuse_existing",
                "config_exists": exists,
                "config_path": str(config_path),
                "duplicate_prevention": True,
                "needs_setup": [],
                "resolved": resolved,
                "steps": steps,
            },
            0,
        )

    # First use or incomplete setup: build deterministic ordered plan
    steps = []
    n = 1
    if resolved["root_folder_id"]:
        steps.append(
            {
                "step": n,
                "action": "reuse",
                "resource": "root_folder",
                "id": resolved["root_folder_id"],
                "detail": f"Reutilizar pasta raiz já registrada ({resolved['root_folder_id']}).",
            }
        )
        n += 1
    elif supplied_root_id:
        steps.append(
            {
                "step": n,
                "action": "reuse",
                "resource": "root_folder",
                "id": supplied_root_id,
                "detail": f"Reutilizar pasta raiz indicada pelo usuário ({supplied_root_id}) sem criar nova pasta.",
            }
        )
        n += 1
    else:
        steps.append(
            {
                "step": n,
                "action": "create",
                "resource": "root_folder",
                "name": eff_root_name,
                "detail": f"Criar pasta raiz '{eff_root_name}' na conta Google Drive autorizada do usuário.",
            }
        )
        n += 1

    if not resolved["templates_folder_id"]:
        steps.append(
            {
                "step": n,
                "action": "create",
                "resource": "templates_folder",
                "name": "Templates",
                "parent": supplied_root_id or resolved["root_folder_id"] or "<root_folder_id>",
                "detail": "Criar subpasta 'Templates' dentro da pasta principal.",
            }
        )
        n += 1
    else:
        steps.append(
            {
                "step": n,
                "action": "reuse",
                "resource": "templates_folder",
                "id": resolved["templates_folder_id"],
                "detail": "Reutilizar pasta 'Templates' existente.",
            }
        )
        n += 1

    if not resolved["central_root_folder_id"]:
        steps.append(
            {
                "step": n,
                "action": "create",
                "resource": "central_root_folder",
                "name": "Central de Leads",
                "parent": supplied_root_id or resolved["root_folder_id"] or "<root_folder_id>",
                "detail": "Criar subpasta 'Central de Leads' dentro da pasta principal.",
            }
        )
        n += 1
    else:
        steps.append(
            {
                "step": n,
                "action": "reuse",
                "resource": "central_root_folder",
                "id": resolved["central_root_folder_id"],
                "detail": "Reutilizar pasta 'Central de Leads' existente.",
            }
        )
        n += 1

    if not resolved["template_central_spreadsheet_id"]:
        steps.append(
            {
                "step": n,
                "action": "create",
                "resource": "template_central",
                "generator": "lyds-templates --target central",
                "parent": resolved["templates_folder_id"] or "<templates_folder_id>",
                "detail": "Criar Template Central de Leads via `lyds-templates --target central` (create + batchUpdate) na conta do usuário.",
            }
        )
        n += 1
    if not resolved["template_lista_individual_spreadsheet_id"]:
        steps.append(
            {
                "step": n,
                "action": "create",
                "resource": "template_lista_individual",
                "generator": "lyds-templates --target lista",
                "parent": resolved["templates_folder_id"] or "<templates_folder_id>",
                "detail": "Criar Template Lista Individual via `lyds-templates --target lista` (create + batchUpdate) na conta do usuário.",
            }
        )
        n += 1

    base_flags: list[str] = []
    if not resolved["root_folder_id"]:
        if supplied_root_id:
            base_flags.append(f"--root-folder-id {supplied_root_id}")
            base_flags.append(f'--root-folder-name "{eff_root_name}"')
        else:
            base_flags.append("--root-folder-id <root_id>")
    if not resolved["templates_folder_id"]:
        base_flags.append("--templates-folder-id <tpl_dir_id>")
    if not resolved["central_root_folder_id"]:
        base_flags.append("--central-root-folder-id <central_dir_id>")
    if not resolved["template_central_spreadsheet_id"]:
        base_flags.append("--template-central-id <tpl_central_id>")
    if not resolved["template_lista_individual_spreadsheet_id"]:
        base_flags.append("--template-lista-id <tpl_lista_id>")

    if base_flags:
        steps.append(
            {
                "step": n,
                "action": "persist",
                "command": f"lyds-workspace set --config {config_path} " + " ".join(base_flags),
                "detail": "Salvar os IDs base na configuração privada local (modo 0600) fora do pacote.",
            }
        )
        n += 1

    if yr:
        if not resolved.get("year_folder_id"):
            steps.append(
                {
                    "step": n,
                    "action": "create",
                    "resource": "year_folder",
                    "name": yr,
                    "parent": resolved["central_root_folder_id"] or "<central_root_folder_id>",
                    "detail": f"Criar pasta do ano '{yr}' dentro de 'Central de Leads'.",
                }
            )
            n += 1
        if not resolved.get("central_spreadsheet_id"):
            steps.append(
                {
                    "step": n,
                    "action": "copy",
                    "resource": "annual_central",
                    "title": f"Central de Leads - {yr}",
                    "source_template_id": resolved["template_central_spreadsheet_id"] or "<template_central_id>",
                    "destination_folder_id": resolved.get("year_folder_id") or "<year_folder_id>",
                    "detail": f"Copiar nativamente Template Central de Leads (Drive files.copy) como 'Central de Leads - {yr}'.",
                }
            )
            n += 1
        if not resolved.get("year_folder_id") or not resolved.get("central_spreadsheet_id"):
            year_flags = []
            if not resolved.get("year_folder_id"):
                year_flags.append("--year-folder-id <year_folder_id>")
            if not resolved.get("central_spreadsheet_id"):
                year_flags.append("--central-id <annual_central_id>")
            steps.append(
                {
                    "step": n,
                    "action": "persist",
                    "command": f"lyds-workspace set --config {config_path} --year {yr} " + " ".join(year_flags),
                    "detail": f"Persistir os IDs anuais ainda não registrados de {yr} na configuração privada.",
                }
            )
            n += 1
        if mo and not resolved.get("month_folder_id"):
            steps.append({
                "step": n, "action": "locate_or_create", "resource": "month_folder",
                "name": mo, "parent": resolved.get("year_folder_id") or "<year_folder_id>",
                "detail": "Após registrar o ano e a Central, busque pastas filhas diretas com nome exato, fora da lixeira. Reutilize resultado único; crie somente após busca bem-sucedida vazia e com permissão. Em ambiguidade, erro ou criação incerta, bloqueie e reconcilie antes de repetir.",
            })
            steps.append({
                "step": n + 1, "action": "persist_and_replan", "resource": "month_folder",
                "command": f"lyds-workspace set --config {config_path} --year {yr} --month {mo} --month-folder-id <id>",
                "detail": "Confirme o parent anual, registre o ID, releia a configuração e execute o plano novamente antes de copiar qualquer lista.",
            })

    return (
        {
            "ok": True,
            "mode": "initial_setup" if not exists else "partial_setup",
            "config_exists": exists,
            "config_path": str(config_path),
            "duplicate_prevention": True,
            "needs_setup": needs,
            "resolved": resolved,
            "steps": steps,
        },
        0,
    )


def _collect_all_ids(obj: Any) -> set[str]:
    found: set[str] = set()
    if isinstance(obj, dict):
        for k, v in obj.items():
            if isinstance(v, str) and (k.endswith("_id") or k == "spreadsheet_id"):
                found.add(v)
            else:
                found.update(_collect_all_ids(v))
    elif isinstance(obj, list):
        for item in obj:
            found.update(_collect_all_ids(item))
    return found


def validate_config_obj(
    cfg: dict[str, Any], *, year: str | None = None, forbid_ids: list[str] | None = None
) -> list[str]:
    errors: list[str] = []
    if cfg.get("schema") != SCHEMA_NAME:
        errors.append(f"schema inválido: {cfg.get('schema')!r}")
    if cfg.get("schema_version") != SCHEMA_VERSION:
        errors.append(f"schema_version inválido: {cfg.get('schema_version')!r}")
    if cfg.get("storage_scope") != STORAGE_SCOPE:
        errors.append(f"storage_scope inválido: {cfg.get('storage_scope')!r}")

    drive = cfg.get("drive") or {}
    tpl = cfg.get("templates") or {}

    required_ids = [
        ("drive.root_folder_id", drive.get("root_folder_id")),
        ("drive.templates_folder_id", drive.get("templates_folder_id")),
        ("drive.central_root_folder_id", drive.get("central_root_folder_id")),
        ("templates.central_spreadsheet_id", tpl.get("central_spreadsheet_id")),
        ("templates.lista_individual_spreadsheet_id", tpl.get("lista_individual_spreadsheet_id")),
    ]
    for label, val in required_ids:
        if not val:
            errors.append(f"Campo obrigatório ausente: {label}")
        else:
            try:
                validate_drive_id(val, label)
            except ValueError as exc:
                errors.append(str(exc))

    c_tpl = tpl.get("central_spreadsheet_id")
    l_tpl = tpl.get("lista_individual_spreadsheet_id")
    if c_tpl and l_tpl and c_tpl == l_tpl:
        errors.append("Colisão: templates.central_spreadsheet_id e lista_individual_spreadsheet_id não podem ser iguais")

    years = drive.get("years") or {}
    for yr_key, ydata in years.items():
        try:
            validate_year(yr_key)
        except ValueError as exc:
            errors.append(str(exc))
            continue
        if not isinstance(ydata, dict):
            errors.append(f"drive.years.{yr_key} deve ser objeto")
            continue
        for field in ("folder_id", "central_spreadsheet_id"):
            val = ydata.get(field)
            if val:
                try:
                    validate_drive_id(val, f"drive.years.{yr_key}.{field}")
                except ValueError as exc:
                    errors.append(str(exc))
        if ydata.get("central_spreadsheet_id") in (c_tpl, l_tpl) and ydata.get("central_spreadsheet_id"):
            errors.append(f"Colisão: Central anual de {yr_key} usa o mesmo ID de um template")
        for m_name, m_data in (ydata.get("months") or {}).items():
            try:
                validate_month(m_name)
            except ValueError as exc:
                errors.append(str(exc))
            if isinstance(m_data, dict) and m_data.get("folder_id"):
                try:
                    validate_drive_id(m_data["folder_id"], f"drive.years.{yr_key}.months.{m_name}.folder_id")
                except ValueError as exc:
                    errors.append(str(exc))

    if year is not None:
        yr = validate_year(year)
        ydata = years.get(yr) or {}
        if not ydata.get("folder_id"):
            errors.append(f"drive.years.{yr}.folder_id ausente")
        if not ydata.get("central_spreadsheet_id"):
            errors.append(f"drive.years.{yr}.central_spreadsheet_id ausente")

    seen_list_ids: set[str] = set()
    for idx, item in enumerate(cfg.get("lists") or []):
        sid = item.get("spreadsheet_id")
        try:
            validate_drive_id(sid, f"lists[{idx}].spreadsheet_id")
        except ValueError as exc:
            errors.append(str(exc))
        else:
            if sid in seen_list_ids:
                errors.append(f"lists[{idx}].spreadsheet_id duplicado: {sid}")
            seen_list_ids.add(sid)
            if sid in (c_tpl, l_tpl):
                errors.append(f"Colisão: lists[{idx}] usa o mesmo ID de um template")
        if item.get("folder_id"):
            try:
                validate_drive_id(item["folder_id"], f"lists[{idx}].folder_id")
            except ValueError as exc:
                errors.append(str(exc))

    if forbid_ids:
        all_ids = _collect_all_ids(cfg)
        raw_text = json.dumps(cfg, ensure_ascii=False)
        for fid in forbid_ids:
            if fid in all_ids or fid in raw_text:
                errors.append(f"ID proibido/obsoleto encontrado na configuração: {fid}")

    return errors


def _emit(payload: dict[str, Any], code: int = 0) -> int:
    sys.stdout.write(json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
    return code


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="lyds-workspace",
        description=(
            "Gerencia a configuração privada local do Google Workspace para o LYDS "
            "(fora do pacote público, gravação atômica 0600, prevenção de duplicação)."
        ),
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # plan
    p_plan = sub.add_parser("plan", help="Planeja setup inicial ou reutilização de recursos existentes.")
    p_plan.add_argument("--config", help="Caminho do arquivo privado JSON (padrão: $LYDS_WORKSPACE_CONFIG ou ~/.config/lyds/workspace.json).")
    p_plan.add_argument("--year", help="Ano alvo (YYYY).")
    p_plan.add_argument("--month", help="Mês alvo (Janeiro..Dezembro).")
    p_plan.add_argument("--root-folder-id", help="ID de pasta principal já existente informada pelo usuário.")
    p_plan.add_argument("--root-folder-name", help="Nome desejado para a pasta principal (padrão: Leads).")
    p_plan.add_argument("--access-status", choices=ACCESS_STATUSES, default="ok", help="Estado de acesso reportado pela integração Google.")
    p_plan.add_argument("--failed-resource", help="Recurso que falhou quando --access-status != ok.")

    # set
    p_set = sub.add_parser("set", help="Atualiza parcialmente IDs na configuração privada local (idempotente).")
    p_set.add_argument("--config", help="Caminho do arquivo privado JSON.")
    p_set.add_argument("--root-folder-id")
    p_set.add_argument("--root-folder-name")
    p_set.add_argument("--templates-folder-id")
    p_set.add_argument("--central-root-folder-id")
    p_set.add_argument("--template-central-id")
    p_set.add_argument("--template-lista-id")
    p_set.add_argument("--year")
    p_set.add_argument("--year-folder-id")
    p_set.add_argument("--central-id", help="ID da Central de Leads anual do ano informado em --year.")
    p_set.add_argument("--central-title", help="Título da Central anual (padrão: Central de Leads - <year>).")
    p_set.add_argument("--month", help="Mês dentro de --year (Janeiro..Dezembro).")
    p_set.add_argument("--month-folder-id", help="ID da subpasta mensal dentro de --year.")

    # register-list
    p_reg = sub.add_parser("register-list", help="Registra ou atualiza (upsert por spreadsheet_id) uma lista individual.")
    p_reg.add_argument("--config", help="Caminho do arquivo privado JSON.")
    p_reg.add_argument("--spreadsheet-id", required=True)
    p_reg.add_argument("--title", required=True)
    p_reg.add_argument("--year", required=True)
    p_reg.add_argument("--month", required=True)
    p_reg.add_argument("--mode", required=True, choices=VALID_MODES)
    p_reg.add_argument("--central-id", help="Código na Central (ex.: LYDS-000001).")
    p_reg.add_argument("--folder-id", help="ID da pasta no Drive onde a lista reside.")
    p_reg.add_argument("--allow-duplicate-title", action="store_true", help="Permite título duplicado no mesmo ano/mês.")

    # show
    p_show = sub.add_parser("show", help="Exibe configuração privada atual e resolução para ano/mês.")
    p_show.add_argument("--config", help="Caminho do arquivo privado JSON.")
    p_show.add_argument("--year")
    p_show.add_argument("--month")

    # validate
    p_val = sub.add_parser("validate", help="Valida schema, IDs obrigatórios, colisões e ausência de IDs proibidos.")
    p_val.add_argument("--config", help="Caminho do arquivo privado JSON.")
    p_val.add_argument("--year")
    p_val.add_argument("--forbid-id", action="append", default=[], help="ID antigo/obsoleto proibido (repetível).")

    args = parser.parse_args(argv)
    try:
        cfg_path = resolve_config_path(getattr(args, "config", None))

        if args.command == "plan":
            cfg, exists = load_config(cfg_path, allow_missing=True)
            payload, code = build_plan(
                cfg,
                config_path=cfg_path,
                exists=exists,
                year=args.year,
                month=args.month,
                root_folder_id=args.root_folder_id,
                root_folder_name=args.root_folder_name,
                access_status=args.access_status,
                failed_resource=args.failed_resource,
            )
            return _emit(payload, code)

        if args.command == "set":
            assert_outside_package_tree(cfg_path)
            cfg, _ = load_config(cfg_path, allow_missing=True)
            if args.root_folder_id is not None:
                cfg["drive"]["root_folder_id"] = validate_drive_id(args.root_folder_id, "root_folder_id")
            if args.root_folder_name is not None:
                name = args.root_folder_name.strip()
                if not name:
                    raise ValueError("root_folder_name não pode ser vazio")
                cfg["drive"]["root_folder_name"] = name
            if args.templates_folder_id is not None:
                cfg["drive"]["templates_folder_id"] = validate_drive_id(args.templates_folder_id, "templates_folder_id")
            if args.central_root_folder_id is not None:
                cfg["drive"]["central_root_folder_id"] = validate_drive_id(args.central_root_folder_id, "central_root_folder_id")
            if args.template_central_id is not None:
                cfg["templates"]["central_spreadsheet_id"] = validate_drive_id(args.template_central_id, "template_central_id")
            if args.template_lista_id is not None:
                cfg["templates"]["lista_individual_spreadsheet_id"] = validate_drive_id(args.template_lista_id, "template_lista_id")

            c_tpl = cfg["templates"].get("central_spreadsheet_id")
            l_tpl = cfg["templates"].get("lista_individual_spreadsheet_id")
            if c_tpl and l_tpl and c_tpl == l_tpl:
                raise ValueError("template_central_id e template_lista_id não podem ser iguais")

            if any(x is not None for x in (args.year_folder_id, args.central_id, args.central_title, args.month, args.month_folder_id)) and not args.year:
                raise ValueError("Informe --year ao configurar pasta anual, Central anual ou pasta mensal")
            if args.year is not None:
                yr = validate_year(args.year)
                yentry = cfg["drive"].setdefault("years", {}).setdefault(
                    yr,
                    {
                        "folder_id": None,
                        "central_spreadsheet_id": None,
                        "central_title": f"Central de Leads - {yr}",
                        "months": {},
                    },
                )
                if args.year_folder_id is not None:
                    yentry["folder_id"] = validate_drive_id(args.year_folder_id, "year_folder_id")
                if args.central_id is not None:
                    yentry["central_spreadsheet_id"] = validate_drive_id(args.central_id, "central_id")
                if args.central_title is not None:
                    t = args.central_title.strip()
                    if not t:
                        raise ValueError("central_title não pode ser vazio")
                    yentry["central_title"] = t
                if args.month_folder_id is not None and not args.month:
                    raise ValueError("Informe --month junto com --month-folder-id")
                if args.month is not None:
                    mo = validate_month(args.month)
                    mentry = yentry.setdefault("months", {}).setdefault(mo, {"folder_id": None})
                    if args.month_folder_id is not None:
                        mentry["folder_id"] = validate_drive_id(args.month_folder_id, "month_folder_id")
                        if mentry["folder_id"] == yentry.get("folder_id"):
                            raise ValueError("A pasta mensal não pode ser a própria pasta anual")

            saved = save_config(cfg_path, cfg)
            resolved, needs = resolve_scope(cfg, year=args.year, month=args.month)
            return _emit(
                {
                    "ok": True,
                    "config_path": str(saved),
                    "mode": oct(saved.stat().st_mode & 0o777),
                    "needs_setup": needs,
                    "resolved": resolved,
                },
                0,
            )

        if args.command == "register-list":
            assert_outside_package_tree(cfg_path)
            cfg, _ = load_config(cfg_path, allow_missing=True)
            sid = validate_drive_id(args.spreadsheet_id, "spreadsheet_id")
            title = args.title.strip()
            if not title:
                raise ValueError("title não pode ser vazio")
            yr = validate_year(args.year)
            mo = validate_month(args.month)
            folder_id = validate_drive_id(args.folder_id, "folder_id") if args.folder_id else None
            central_code = args.central_id.strip() if isinstance(args.central_id, str) and args.central_id.strip() else None

            lists = cfg.setdefault("lists", [])
            existing_idx = None
            for i, item in enumerate(lists):
                if item.get("spreadsheet_id") == sid:
                    existing_idx = i
                elif (
                    not args.allow_duplicate_title
                    and str(item.get("year")) == yr
                    and str(item.get("month")) == mo
                    and str(item.get("title", "")).strip().casefold() == title.casefold()
                ):
                    return _emit(
                        {
                            "ok": False,
                            "error": "Já existe outra planilha registrada com o mesmo (year, month, title)",
                            "duplicate_prevention": True,
                            "existing": item,
                        },
                        2,
                    )

            record = {
                "central_id": central_code,
                "title": title,
                "spreadsheet_id": sid,
                "year": yr,
                "month": mo,
                "mode": args.mode,
                "folder_id": folder_id,
            }
            if existing_idx is not None:
                previous = lists[existing_idx]
                if str(previous.get("year")) != yr or previous.get("month") != mo:
                    raise ValueError("Não altere ano ou mês de um cadastro existente automaticamente")
                if folder_id is not None and folder_id != previous.get("folder_id"):
                    raise ValueError("Não altere a pasta de um cadastro existente automaticamente")
                record = {**previous, **record, "folder_id": previous.get("folder_id"),
                          "central_id": central_code if central_code is not None else previous.get("central_id")}
                lists[existing_idx] = record
                action = "updated"
            else:
                yentry = (cfg.get("drive", {}).get("years") or {}).get(yr) or {}
                mentry = (yentry.get("months") or {}).get(mo) or {}
                if not yentry.get("folder_id") or not yentry.get("central_spreadsheet_id"):
                    raise ValueError("Cadastre a pasta e a Central anual antes de registrar uma nova lista")
                if not mentry.get("folder_id") or folder_id != mentry.get("folder_id"):
                    raise ValueError("A pasta da nova lista deve ser a pasta mensal registrada")
                if folder_id == yentry.get("folder_id"):
                    raise ValueError("A pasta mensal não pode ser a própria pasta anual")
                lists.append(record)
                action = "registered"
            saved = save_config(cfg_path, cfg)
            return _emit(
                {
                    "ok": True,
                    "action": action,
                    "config_path": str(saved),
                    "record": record,
                    "total_lists": len(lists),
                },
                0,
            )

        if args.command == "show":
            cfg, exists = load_config(cfg_path, allow_missing=True)
            resolved, needs = resolve_scope(cfg, year=args.year, month=args.month)
            return _emit(
                {
                    "ok": True,
                    "config_exists": exists,
                    "config_path": str(cfg_path),
                    "needs_setup": needs,
                    "resolved": resolved,
                    "config": cfg,
                },
                0,
            )

        if args.command == "validate":
            cfg, _ = load_config(cfg_path, allow_missing=False)
            errors = validate_config_obj(cfg, year=args.year, forbid_ids=args.forbid_id)
            if errors:
                return _emit({"ok": False, "config_path": str(cfg_path), "errors": errors}, 2)
            resolved, needs = resolve_scope(cfg, year=args.year)
            return _emit(
                {
                    "ok": True,
                    "config_path": str(cfg_path),
                    "checked_forbid_ids": len(args.forbid_id),
                    "needs_setup": needs,
                    "resolved": resolved,
                },
                0,
            )

        raise ValueError(f"Comando desconhecido: {args.command}")
    except (OSError, ValueError, KeyError, TypeError) as exc:
        return _emit({"ok": False, "error": str(exc)}, 2)


if __name__ == "__main__":
    sys.exit(main())
