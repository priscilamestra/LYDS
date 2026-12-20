#!/usr/bin/env python3
"""Reproducible Google Sheets API v4 payload generator for official LYDS templates.

Uses Python standard library only (zero external dependencies). Produces
official `spreadsheets.create` and `spreadsheets.batchUpdate` payloads from
the sanitized declarative template specs, plus a parametrizable Drive folder
blueprint (`Leads/`). Contains no private spreadsheet IDs, accounts, emails,
or URLs.
"""

from __future__ import annotations

import argparse
import copy
import json
import sys
from pathlib import Path
from typing import Any

SPEC_FILES = {
    "central": "sheets-spec-central.json",
    "lista": "sheets-spec-lista.json",
}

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


def template_base() -> Path:
    here = Path(__file__).resolve().parent
    for base in (
        here.parent / "templates",
        here / "templates",
        Path(sys.prefix) / "templates",
        Path.cwd() / "templates",
    ):
        if (base / SPEC_FILES["central"]).is_file() or (base / SPEC_FILES["lista"]).is_file():
            return base
    return here.parent / "templates"


def load_spec(kind: str, spec_path: str | None = None) -> dict[str, Any]:
    if kind not in SPEC_FILES:
        raise ValueError(f"Tipo de template inválido: {kind}")
    path = Path(spec_path) if spec_path else template_base() / SPEC_FILES[kind]
    if not path.is_file():
        raise ValueError(f"Especificação de template ausente: {path}")
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("schema") != "lyds-sheets-template-spec" or data.get("kind") != kind:
        raise ValueError(f"Especificação incompatível para '{kind}': {path}")
    return data


def _build_sheet_requests(sheet_id: int, sheet_spec: dict[str, Any]) -> list[dict[str, Any]]:
    reqs: list[dict[str, Any]] = []
    grid = sheet_spec["gridProperties"]
    row_count = int(grid["rowCount"])

    # 1. Row heights (header row 0 and body rows 1..rowCount)
    header_height = sheet_spec.get("headerRowHeight")
    if header_height:
        reqs.append(
            {
                "updateDimensionProperties": {
                    "range": {
                        "sheetId": sheet_id,
                        "dimension": "ROWS",
                        "startIndex": 0,
                        "endIndex": 1,
                    },
                    "properties": {"pixelSize": int(header_height)},
                    "fields": "pixelSize",
                }
            }
        )
    body_height = sheet_spec.get("bodyRowHeight")
    if body_height and row_count > 1:
        reqs.append(
            {
                "updateDimensionProperties": {
                    "range": {
                        "sheetId": sheet_id,
                        "dimension": "ROWS",
                        "startIndex": 1,
                        "endIndex": row_count,
                    },
                    "properties": {"pixelSize": int(body_height)},
                    "fields": "pixelSize",
                }
            }
        )

    # 2. Column widths
    for col in sheet_spec.get("columnWidths", []):
        idx = int(col["columnIndex"])
        reqs.append(
            {
                "updateDimensionProperties": {
                    "range": {
                        "sheetId": sheet_id,
                        "dimension": "COLUMNS",
                        "startIndex": idx,
                        "endIndex": idx + 1,
                    },
                    "properties": {"pixelSize": int(col["pixelSize"])},
                    "fields": "pixelSize",
                }
            }
        )

    # 3. Header row (row 0) values and formats
    headers = sheet_spec.get("headers", [])
    if headers:
        max_col = max(int(h["columnIndex"]) for h in headers) + 1
        by_col = {int(h["columnIndex"]): h for h in headers}
        row_values: list[dict[str, Any]] = []
        for c in range(max_col):
            h = by_col.get(c)
            if not h:
                row_values.append({})
                continue
            cell: dict[str, Any] = {}
            val = h.get("value", "")
            if val != "":
                cell["userEnteredValue"] = {"stringValue": val}
            fmt = h.get("format")
            if fmt:
                cell["userEnteredFormat"] = copy.deepcopy(fmt)
            row_values.append(cell)
        reqs.append(
            {
                "updateCells": {
                    "start": {"sheetId": sheet_id, "rowIndex": 0, "columnIndex": 0},
                    "rows": [{"values": row_values}],
                    "fields": "userEnteredValue,userEnteredFormat",
                }
            }
        )

    # 4. Body column formats (rows 1..rowCount, including wrapStrategy: CLIP & colors)
    for col_fmt in sheet_spec.get("bodyColumnFormats", []):
        fmt = col_fmt.get("format")
        if not fmt or row_count <= 1:
            continue
        idx = int(col_fmt["columnIndex"])
        reqs.append(
            {
                "repeatCell": {
                    "range": {
                        "sheetId": sheet_id,
                        "startRowIndex": 1,
                        "endRowIndex": row_count,
                        "startColumnIndex": idx,
                        "endColumnIndex": idx + 1,
                    },
                    "cell": {"userEnteredFormat": copy.deepcopy(fmt)},
                    "fields": "userEnteredFormat",
                }
            }
        )

    # 5. Checkbox column (BOOLEAN strict validation + default FALSE value)
    cb = sheet_spec.get("checkboxColumn")
    if cb:
        col_idx = int(cb["columnIndex"])
        start_r = int(cb["startRowIndex"])
        end_r = int(cb["endRowIndex"])
        cb_range = {
            "sheetId": sheet_id,
            "startRowIndex": start_r,
            "endRowIndex": end_r,
            "startColumnIndex": col_idx,
            "endColumnIndex": col_idx + 1,
        }
        reqs.append(
            {
                "setDataValidation": {
                    "range": copy.deepcopy(cb_range),
                    "rule": {
                        "condition": {"type": "BOOLEAN"},
                        "strict": bool(cb.get("strict", True)),
                    },
                }
            }
        )
        reqs.append(
            {
                "repeatCell": {
                    "range": cb_range,
                    "cell": {"userEnteredValue": {"boolValue": bool(cb.get("defaultValue", False))}},
                    "fields": "userEnteredValue",
                }
            }
        )

    # 6. Dropdown data validations (preserving dropdownStyle & customUiMode)
    for dv in sheet_spec.get("dataValidations", []):
        col_idx = int(dv["columnIndex"])
        reqs.append(
            {
                "setDataValidation": {
                    "range": {
                        "sheetId": sheet_id,
                        "startRowIndex": int(dv["startRowIndex"]),
                        "endRowIndex": int(dv["endRowIndex"]),
                        "startColumnIndex": col_idx,
                        "endColumnIndex": col_idx + 1,
                    },
                    "rule": copy.deepcopy(dv["rule"]),
                }
            }
        )

    # 7. Conditional formatting rules
    for cf_idx, cf in enumerate(sheet_spec.get("conditionalFormats", [])):
        rng = copy.deepcopy(cf["range"])
        rng["sheetId"] = sheet_id
        reqs.append(
            {
                "addConditionalFormatRule": {
                    "rule": {
                        "ranges": [rng],
                        "booleanRule": copy.deepcopy(cf["booleanRule"]),
                    },
                    "index": cf_idx,
                }
            }
        )

    # 8. Basic filter
    bf = sheet_spec.get("basicFilter")
    if bf:
        bf_range = copy.deepcopy(bf)
        bf_range["sheetId"] = sheet_id
        reqs.append({"setBasicFilter": {"filter": {"range": bf_range}}})

    return reqs


def build_spreadsheet_payload(
    kind: str,
    *,
    title: str | None = None,
    year: int | None = None,
    locale: str | None = None,
    timezone: str | None = None,
    spec_path: str | None = None,
) -> dict[str, Any]:
    spec = load_spec(kind, spec_path)
    defaults = spec["defaults"]

    resolved_title = title.strip() if isinstance(title, str) and title.strip() else None
    if not resolved_title:
        if kind == "central" and year is not None:
            pattern = defaults.get("annual_title_pattern", "Central de Leads - {year}")
            resolved_title = pattern.format(year=year)
        else:
            resolved_title = defaults["title"]

    resolved_locale = locale or defaults.get("locale", "pt_BR")
    resolved_tz = timezone or defaults.get("timeZone", "America/Sao_Paulo")
    auto_recalc = defaults.get("autoRecalc", "ON_CHANGE")

    sheets_create: list[dict[str, Any]] = []
    batch_requests: list[dict[str, Any]] = []

    if kind == "central":
        monthly_tpl = spec["monthly_sheet_template"]
        months = spec.get("months") or DEFAULT_MONTHS
        for idx, month_name in enumerate(months):
            sheet_id = 1001 + idx
            sheets_create.append(
                {
                    "properties": {
                        "sheetId": sheet_id,
                        "title": month_name,
                        "index": idx,
                        "sheetType": "GRID",
                        "gridProperties": copy.deepcopy(monthly_tpl["gridProperties"]),
                    }
                }
            )
            batch_requests.extend(_build_sheet_requests(sheet_id, monthly_tpl))
    else:
        for idx, sh in enumerate(spec["sheets"]):
            sheet_id = 1001 + idx
            props: dict[str, Any] = {
                "sheetId": sheet_id,
                "title": sh["title"],
                "index": idx,
                "sheetType": "GRID",
                "gridProperties": copy.deepcopy(sh["gridProperties"]),
            }
            if sh.get("hidden"):
                props["hidden"] = True
            sheets_create.append({"properties": props})
            batch_requests.extend(_build_sheet_requests(sheet_id, sh))

    return {
        "schema": "lyds-sheets-api-v4-payload",
        "schema_version": "1.0",
        "template_kind": kind,
        "parameters": {
            "title": resolved_title,
            "year": year,
            "locale": resolved_locale,
            "timeZone": resolved_tz,
        },
        "create": {
            "properties": {
                "title": resolved_title,
                "locale": resolved_locale,
                "timeZone": resolved_tz,
                "autoRecalc": auto_recalc,
            },
            "sheets": sheets_create,
        },
        "batchUpdate": {
            "requests": batch_requests,
        },
        "usage": (
            "1. Crie a planilha na conta Google autorizada do usuário com o objeto `create` "
            "(Google Sheets API v4 spreadsheets.create ou ferramenta MCP equivalente). "
            "2. Aplique `batchUpdate` ao `spreadsheetId` retornado para configurar dimensões, "
            "cabeçalhos, cores, wrapStrategy CLIP, checkboxes BOOLEAN, dropdowns ONE_OF_LIST "
            "com dropdownStyle, formatação condicional e filtros. "
            "3. Armazene o resultado na pasta de Templates configurada pelo usuário e use "
            "cópia nativa (Drive files.copy) para cada nova lista ou Central anual."
        ),
    }


def build_folder_blueprint(
    *,
    root_folder: str = "Leads",
    year: int | None = None,
    months: list[str] | None = None,
) -> dict[str, Any]:
    root = root_folder.strip() or "Leads"
    year_label = str(year) if year is not None else "<Ano>"
    selected_months = months if months else list(DEFAULT_MONTHS)
    central_title = f"Central de Leads - {year_label}"
    return {
        "schema": "lyds-drive-folder-blueprint",
        "schema_version": "1.0",
        "parametrizable": True,
        "root_folder": root,
        "year": year_label,
        "structure": {
            "root": root,
            "templates_dir": f"{root}/Templates",
            "templates": [
                f"{root}/Templates/Template Central de Leads",
                f"{root}/Templates/Template Lista Individual",
            ],
            "central_root": f"{root}/Central de Leads",
            "year_dir": f"{root}/Central de Leads/{year_label}",
            "annual_central_file": f"{root}/Central de Leads/{year_label}/{central_title}",
            "monthly_dirs": [
                f"{root}/Central de Leads/{year_label}/{m}" for m in selected_months
            ],
            "individual_list_pattern": f"{root}/Central de Leads/{year_label}/<Mês>/Lista <Tema> - <MM>-{year_label}",
        },
        "notes": [
            "A Central de Leads é anual e contém 12 abas mensais (Janeiro a Dezembro).",
            "As listas individuais são organizadas por ano e mês na conta Google Drive do usuário.",
            "Nenhum ID, e-mail, conta ou caminho particular é fixado neste blueprint.",
        ],
    }


def build_extend_rows_payload(
    kind: str,
    *,
    sheet_id: int,
    current_rows: int,
    target_rows: int,
    hidden_sheet_id: int | None = None,
    hidden_current_rows: int | None = None,
    hidden_target_rows: int | None = None,
    spec_path: str | None = None,
) -> dict[str, Any]:
    if kind not in SPEC_FILES:
        raise ValueError(f"Tipo de template inválido para extensão: {kind}")
    if current_rows < 2:
        raise ValueError("current_rows deve ser >= 2 (linha 1 é cabeçalho)")
    if target_rows < current_rows:
        raise ValueError("target_rows deve ser >= current_rows")

    spec = load_spec(kind, spec_path)
    sheet_spec = spec["monthly_sheet_template"] if kind == "central" else spec["sheets"][0]
    hidden_spec = spec["sheets"][1] if kind == "lista" and len(spec.get("sheets", [])) > 1 else None

    hidden_needed = False
    if kind == "lista" and hidden_sheet_id is not None and hidden_current_rows is not None and hidden_target_rows is not None:
        if hidden_current_rows < 1:
            raise ValueError("hidden_current_rows deve ser >= 1")
        if hidden_target_rows < hidden_current_rows:
            raise ValueError("hidden_target_rows deve ser >= hidden_current_rows")
        hidden_needed = hidden_target_rows > hidden_current_rows

    main_needed = target_rows > current_rows
    if not main_needed and not hidden_needed:
        return {
            "schema": "lyds-sheets-extend-rows-payload",
            "schema_version": "1.0",
            "template_kind": kind,
            "needed": False,
            "parameters": {
                "sheet_id": sheet_id,
                "current_rows": current_rows,
                "target_rows": target_rows,
                "hidden_sheet_id": hidden_sheet_id,
                "hidden_current_rows": hidden_current_rows,
                "hidden_target_rows": hidden_target_rows,
            },
            "batchUpdate": {"requests": []},
        }

    reqs: list[dict[str, Any]] = []
    if main_needed:
        # 1. appendDimension
        reqs.append(
            {
                "appendDimension": {
                    "sheetId": sheet_id,
                    "dimension": "ROWS",
                    "length": target_rows - current_rows,
                }
            }
        )
        # 2. updateDimensionProperties (bodyRowHeight on new rows only)
        body_height = sheet_spec.get("bodyRowHeight")
        if body_height:
            reqs.append(
                {
                    "updateDimensionProperties": {
                        "range": {
                            "sheetId": sheet_id,
                            "dimension": "ROWS",
                            "startIndex": current_rows,
                            "endIndex": target_rows,
                        },
                        "properties": {"pixelSize": int(body_height)},
                        "fields": "pixelSize",
                    }
                }
            )
        # 3. repeatCell userEnteredFormat for each column in bodyColumnFormats on new rows
        for col_fmt in sheet_spec.get("bodyColumnFormats", []):
            fmt = col_fmt.get("format")
            if not fmt:
                continue
            idx = int(col_fmt["columnIndex"])
            reqs.append(
                {
                    "repeatCell": {
                        "range": {
                            "sheetId": sheet_id,
                            "startRowIndex": current_rows,
                            "endRowIndex": target_rows,
                            "startColumnIndex": idx,
                            "endColumnIndex": idx + 1,
                        },
                        "cell": {"userEnteredFormat": copy.deepcopy(fmt)},
                        "fields": "userEnteredFormat",
                    }
                }
            )
        # 4 & 5. Checkbox BOOLEAN validation + default FALSE restricted strictly to new rows
        cb = sheet_spec.get("checkboxColumn")
        if cb:
            col_idx = int(cb["columnIndex"])
            cb_range = {
                "sheetId": sheet_id,
                "startRowIndex": current_rows,
                "endRowIndex": target_rows,
                "startColumnIndex": col_idx,
                "endColumnIndex": col_idx + 1,
            }
            reqs.append(
                {
                    "setDataValidation": {
                        "range": copy.deepcopy(cb_range),
                        "rule": {
                            "condition": {"type": "BOOLEAN"},
                            "strict": bool(cb.get("strict", True)),
                        },
                    }
                }
            )
            reqs.append(
                {
                    "repeatCell": {
                        "range": cb_range,
                        "cell": {"userEnteredValue": {"boolValue": bool(cb.get("defaultValue", False))}},
                        "fields": "userEnteredValue",
                    }
                }
            )
        # 6. Dropdown validations covering startRowIndex: 1 .. endRowIndex: target_rows
        for dv in sheet_spec.get("dataValidations", []):
            col_idx = int(dv["columnIndex"])
            reqs.append(
                {
                    "setDataValidation": {
                        "range": {
                            "sheetId": sheet_id,
                            "startRowIndex": 1,
                            "endRowIndex": target_rows,
                            "startColumnIndex": col_idx,
                            "endColumnIndex": col_idx + 1,
                        },
                        "rule": copy.deepcopy(dv["rule"]),
                    }
                }
            )
        # 7. updateConditionalFormatRule preserving index 0..N-1 (no duplicates)
        for cf_idx, cf in enumerate(sheet_spec.get("conditionalFormats", [])):
            rng = copy.deepcopy(cf["range"])
            rng["sheetId"] = sheet_id
            rng["endRowIndex"] = target_rows
            reqs.append(
                {
                    "updateConditionalFormatRule": {
                        "index": cf_idx,
                        "sheetId": sheet_id,
                        "rule": {
                            "ranges": [rng],
                            "booleanRule": copy.deepcopy(cf["booleanRule"]),
                        },
                    }
                }
            )
        # 8. setBasicFilter updating range.endRowIndex = target_rows
        bf = sheet_spec.get("basicFilter")
        if bf:
            bf_range = copy.deepcopy(bf)
            bf_range["sheetId"] = sheet_id
            bf_range["endRowIndex"] = target_rows
            reqs.append({"setBasicFilter": {"filter": {"range": bf_range}}})

    # 9. Hidden sheet extension for lista
    if hidden_needed and hidden_sheet_id is not None and hidden_current_rows is not None and hidden_target_rows is not None:
        reqs.append(
            {
                "appendDimension": {
                    "sheetId": hidden_sheet_id,
                    "dimension": "ROWS",
                    "length": hidden_target_rows - hidden_current_rows,
                }
            }
        )
        h_height = hidden_spec.get("bodyRowHeight") if hidden_spec else 21
        if h_height:
            reqs.append(
                {
                    "updateDimensionProperties": {
                        "range": {
                            "sheetId": hidden_sheet_id,
                            "dimension": "ROWS",
                            "startIndex": hidden_current_rows,
                            "endIndex": hidden_target_rows,
                        },
                        "properties": {"pixelSize": int(h_height)},
                        "fields": "pixelSize",
                    }
                }
            )

    return {
        "schema": "lyds-sheets-extend-rows-payload",
        "schema_version": "1.0",
        "template_kind": kind,
        "needed": True,
        "parameters": {
            "sheet_id": sheet_id,
            "current_rows": current_rows,
            "target_rows": target_rows,
            "hidden_sheet_id": hidden_sheet_id,
            "hidden_current_rows": hidden_current_rows,
            "hidden_target_rows": hidden_target_rows,
        },
        "batchUpdate": {"requests": reqs},
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="lyds-templates",
        description=(
            "Gera payloads Google Sheets API v4 reproduzíveis para os templates nativos LYDS "
            "(Central de Leads e Lista Individual), extensão de linhas e blueprint parametrizável de pastas."
        ),
    )
    parser.add_argument(
        "--target",
        choices=["central", "lista", "folders", "all", "extend-central", "extend-lista"],
        default="all",
        help="Alvo a gerar: central, lista, folders, all, extend-central ou extend-lista (padrão: all).",
    )
    parser.add_argument("--title", help="Título customizado da planilha (para central ou lista).")
    parser.add_argument("--year", type=int, help="Ano parametrizável (ex.: 2026 ou 2027).")
    parser.add_argument("--locale", help="Locale da planilha (padrão da spec: pt_BR).")
    parser.add_argument("--timezone", help="Fuso horário IANA (padrão da spec: America/Sao_Paulo).")
    parser.add_argument("--root-folder", default="Leads", help="Pasta raiz no blueprint (padrão: Leads).")
    parser.add_argument(
        "--months",
        help="Lista de meses separados por vírgula para o blueprint de pastas (padrão: Janeiro..Dezembro).",
    )
    parser.add_argument("--sheet-id", type=int, help="sheetId da aba a estender (obrigatório em extend-central/extend-lista).")
    parser.add_argument("--current-rows", type=int, help="Total atual de linhas na aba (ex.: 999, 1000 ou 100).")
    parser.add_argument("--target-rows", type=int, help="Total desejado de linhas na aba (>= current-rows).")
    parser.add_argument("--hidden-sheet-id", type=int, help="sheetId da aba oculta (opcional em extend-lista).")
    parser.add_argument("--hidden-current-rows", type=int, help="Total atual de linhas da aba oculta.")
    parser.add_argument("--hidden-target-rows", type=int, help="Total desejado de linhas da aba oculta.")
    parser.add_argument("--spec", help="Caminho explícito para JSON de especificação (somente central, lista ou extend-*).")
    parser.add_argument("--output", help="Arquivo JSON de saída (se omitido, imprime em stdout).")
    parser.add_argument("--overwrite", action="store_true", help="Sobrescreve --output se já existir.")
    args = parser.parse_args(argv)

    try:
        if args.spec and args.target not in ("central", "lista", "extend-central", "extend-lista"):
            raise ValueError("--spec exige --target central, lista, extend-central ou extend-lista")
        if args.year is not None and (args.year < 2000 or args.year > 2100):
            raise ValueError("Ano fora do intervalo permitido (2000..2100)")
        months = [m.strip() for m in args.months.split(",") if m.strip()] if args.months else None

        if args.target in ("extend-central", "extend-lista"):
            if args.sheet_id is None or args.current_rows is None or args.target_rows is None:
                raise ValueError(f"--target {args.target} exige --sheet-id, --current-rows e --target-rows")
            kind = "central" if args.target == "extend-central" else "lista"
            result: dict[str, Any] = build_extend_rows_payload(
                kind,
                sheet_id=args.sheet_id,
                current_rows=args.current_rows,
                target_rows=args.target_rows,
                hidden_sheet_id=args.hidden_sheet_id,
                hidden_current_rows=args.hidden_current_rows,
                hidden_target_rows=args.hidden_target_rows,
                spec_path=args.spec,
            )
        elif args.target == "central":
            result: dict[str, Any] = build_spreadsheet_payload(
                "central",
                title=args.title,
                year=args.year,
                locale=args.locale,
                timezone=args.timezone,
                spec_path=args.spec,
            )
        elif args.target == "lista":
            result = build_spreadsheet_payload(
                "lista",
                title=args.title,
                year=args.year,
                locale=args.locale,
                timezone=args.timezone,
                spec_path=args.spec,
            )
        elif args.target == "folders":
            result = build_folder_blueprint(
                root_folder=args.root_folder,
                year=args.year,
                months=months,
            )
        else:
            result = {
                "schema": "lyds-native-templates-bundle",
                "schema_version": "1.0",
                "central": build_spreadsheet_payload(
                    "central",
                    year=args.year,
                    locale=args.locale,
                    timezone=args.timezone,
                ),
                "lista": build_spreadsheet_payload(
                    "lista",
                    locale=args.locale,
                    timezone=args.timezone,
                ),
                "folders": build_folder_blueprint(
                    root_folder=args.root_folder,
                    year=args.year,
                    months=months,
                ),
            }

        serialized = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
        if args.output:
            out_path = Path(args.output)
            if out_path.exists() and not args.overwrite:
                raise FileExistsError(f"Arquivo de saída já existe: {out_path}")
            out_path.write_text(serialized, encoding="utf-8")
            print(json.dumps({"ok": True, "target": args.target, "output": str(out_path)}, ensure_ascii=False))
        else:
            sys.stdout.write(serialized)
        return 0
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False))
        return 2


if __name__ == "__main__":
    sys.exit(main())
