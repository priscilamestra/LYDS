#!/usr/bin/env python3
"""B2B research exchange: local artifacts and Google Sheets requests."""
import argparse
import csv
import hashlib
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlparse

import b2b_local as base


def original(raw, target):
    target = Path(target)
    target.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256(raw).hexdigest()
    path = target / (digest + '.xlsx')
    try:
        with path.open('xb') as f:
            f.write(raw)
    except FileExistsError:
        if path.read_bytes() != raw:
            raise ValueError('Original existente com hash inconsistente')
    return digest, str(path)


def import_workbook(path, sheet, mapping, original_dir):
    if not isinstance(mapping, dict) or not mapping or any(not isinstance(k, str) or not isinstance(v, str) or not v for k, v in mapping.items()) or len(set(mapping.values())) != len(mapping):
        raise ValueError('Mapeamento deve conter cabeçalhos e destinos únicos')
    raw = Path(path).read_bytes()
    lines = base.import_xlsx(path, sheet)
    if not lines:
        raise ValueError('Aba vazia')
    headers = [c['value'] for c in lines[0]['cells']]
    if any(not isinstance(x, str) or not x for x in headers) or len(headers) != len(set(headers)) or set(mapping) - set(headers):
        raise ValueError('Cabeçalhos ausentes, duplicados ou mapeamento inválido')
    result = []
    for row in lines[1:]:
        cells = row['cells']
        values = {headers[i]: cells[i]['value'] for i in range(len(headers))}
        result.append({'row': row['row'], 'fields': {dst: values[src] for src, dst in mapping.items()}, 'cells': cells, 'state': 'input_unconfirmed'})
    digest, ref = original(raw, original_dir)
    return {'schema_version': 1, 'mode': 'B2B', 'input_sha256': digest, 'original': ref, 'sheet': sheet, 'mapping': mapping, 'headers': headers, 'records': result}


def workbook(records, filename):
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    from openpyxl.worksheet.datavalidation import DataValidation
    if Path(filename).exists():
        raise FileExistsError('Destino já existe')
    if not records:
        raise ValueError('Sem registros')
    wb = Workbook(); ws = wb.active; ws.title = 'Visão integrada'
    fields = list(records[0]); ws.append(fields)
    for cell in ws[1]:
        cell.font = Font(bold=True, color='FFFFFF'); cell.fill = PatternFill('solid', fgColor='345E70')
    for record in records:
        ws.append([base.stringify(record[k]) for k in fields])
        for cell in ws[ws.max_row]:
            cell.data_type = 's'
    ws.freeze_panes = 'A2'; ws.auto_filter.ref = ws.dimensions
    wb.save(filename)


def sheets_payload(records, month, list_url):
    if not re.fullmatch(r'\d{4}-(0[1-9]|1[0-2])', month):
        raise ValueError('Mês inválido')
    u = urlparse(list_url)
    if u.scheme != 'https' or u.hostname != 'docs.google.com' or not u.path.startswith('/spreadsheets/d/'):
        raise ValueError('Link deve apontar a planilha Google')
    if not records:
        raise ValueError('Sem registros')
    fields = list(records[0]); data = [[base.stringify(r[k]) for k in fields] for r in records]
    # All values are strings using userEnteredValue.stringValue, never formulas.
    rows = [{'values': [{'userEnteredValue': {'stringValue': str(v)}} for v in row]} for row in [fields] + data]
    index = [['Selecionar', 'Lista', 'Quantidade de organizações', 'Link'], ['', 'B2B', str(len({r['organization_id'] for r in records})), list_url]]
    index_rows = [{'values': [{'userEnteredValue': {'stringValue': str(v)}} for v in row]} for row in index]
    index_rows[1]['values'][0] = {'userEnteredValue': {'boolValue': False}}
    index_rows[1]['values'][3]['userEnteredFormat'] = {'textFormat': {'link': {'uri': list_url}}}
    sid, mid = 100, 101
    requests = [
        {'addSheet': {'properties': {'sheetId': sid, 'title': 'Visão integrada', 'gridProperties': {'frozenRowCount': 1}}}},
        {'addSheet': {'properties': {'sheetId': mid, 'title': month, 'gridProperties': {'frozenRowCount': 1}}}},
        {'updateCells': {'start': {'sheetId': sid, 'rowIndex': 0, 'columnIndex': 0}, 'rows': rows, 'fields': 'userEnteredValue'}},
        {'updateCells': {'start': {'sheetId': mid, 'rowIndex': 0, 'columnIndex': 0}, 'rows': index_rows, 'fields': 'userEnteredValue,userEnteredFormat.textFormat.link'}},
        {'setBasicFilter': {'filter': {'range': {'sheetId': sid, 'startRowIndex': 0, 'endRowIndex': len(rows), 'startColumnIndex': 0, 'endColumnIndex': len(fields)}}}},
        {'setBasicFilter': {'filter': {'range': {'sheetId': mid, 'startRowIndex': 0, 'endRowIndex': 2, 'startColumnIndex': 0, 'endColumnIndex': 4}}}},
        {'setDataValidation': {'range': {'sheetId': mid, 'startRowIndex': 1, 'endRowIndex': 2, 'startColumnIndex': 0, 'endColumnIndex': 1}, 'rule': {'condition': {'type': 'BOOLEAN'}, 'strict': True, 'showCustomUi': True}}},
        {'setDataValidation': {'range': {'sheetId': sid, 'startRowIndex': 1, 'endRowIndex': len(rows), 'startColumnIndex': fields.index('commercial_fit'), 'endColumnIndex': fields.index('commercial_fit') + 1}, 'rule': {'condition': {'type': 'ONE_OF_LIST', 'values': [{'userEnteredValue': x} for x in ['qualificado', 'nao_qualificado', 'revisao']]}, 'strict': True, 'showCustomUi': True}}},
        {'repeatCell': {'range': {'sheetId': sid, 'startRowIndex': 0, 'endRowIndex': 1}, 'cell': {'userEnteredFormat': {'backgroundColor': {'red': 0.2, 'green': 0.37, 'blue': 0.44}, 'textFormat': {'bold': True, 'foregroundColor': {'red': 1, 'green': 1, 'blue': 1}}}}, 'fields': 'userEnteredFormat(backgroundColor,textFormat)'}}]
    col = fields.index('commercial_fit')
    for i, (value, color) in enumerate([('qualificado', {'red': 0.8, 'green': 0.93, 'blue': 0.82}), ('nao_qualificado', {'red': 0.97, 'green': 0.8, 'blue': 0.8}), ('revisao', {'red': 1, 'green': 0.93, 'blue': 0.7})]):
        requests.append({'addConditionalFormatRule': {'index': i, 'rule': {'ranges': [{'sheetId': sid, 'startRowIndex': 1, 'endRowIndex': len(rows), 'startColumnIndex': col, 'endColumnIndex': col + 1}], 'booleanRule': {'condition': {'type': 'TEXT_EQ', 'values': [{'userEnteredValue': value}]}, 'format': {'backgroundColor': color}}}}})
    return {'requests': requests}


def load(research, rules):
    raw, doc, sources = base.read_document(research)
    rs = json.loads(Path(rules).read_text(encoding='utf-8'))
    return raw, doc, base.rows(doc, sources, rs)


def main():
    p = argparse.ArgumentParser(); sub = p.add_subparsers(dest='cmd', required=True)
    imp = sub.add_parser('import-xlsx'); imp.add_argument('--file', required=True); imp.add_argument('--sheet', required=True); imp.add_argument('--mapping', required=True); imp.add_argument('--original-dir', required=True); imp.add_argument('--output', required=True)
    for name in ('export-xlsx', 'sheets-payload'):
        q = sub.add_parser(name); q.add_argument('--research', required=True); q.add_argument('--rules', required=True); q.add_argument('--output', required=True)
        if name == 'sheets-payload': q.add_argument('--month', required=True); q.add_argument('--list-url', required=True)
    a = p.parse_args()
    try:
        if a.cmd == 'import-xlsx':
            obj = import_workbook(a.file, a.sheet, json.loads(Path(a.mapping).read_text()), a.original_dir)
            with Path(a.output).open('x', encoding='utf-8') as f: json.dump(obj, f, ensure_ascii=False, default=str, indent=2)
            result = {'records': len(obj['records']), 'original_sha256': obj['input_sha256']}
        else:
            raw, doc, records = load(a.research, a.rules)
            if a.cmd == 'export-xlsx': workbook(records, a.output)
            else:
                payload = sheets_payload(records, a.month, a.list_url)
                with Path(a.output).open('x', encoding='utf-8') as f: json.dump(payload, f, ensure_ascii=False, indent=2)
            result = {'records': len(records), 'organizations': len(doc['organizations']), 'input_sha256': hashlib.sha256(raw).hexdigest()}
        print(json.dumps({'ok': True, **result}, ensure_ascii=False)); return 0
    except (OSError, ValueError, KeyError, TypeError, ImportError) as e:
        print(json.dumps({'ok': False, 'error': str(e)}, ensure_ascii=False)); return 2

if __name__ == '__main__': sys.exit(main())
