#!/usr/bin/env python3
"""Local, review-oriented view of an authorized B2B research document."""
import argparse
import csv
import hashlib
import json
from pathlib import Path


def read_document(path):
    raw = Path(path).read_bytes()
    doc = json.loads(raw)
    if doc.get('schema') != 'lyds-research-enrichment' or doc.get('schema_version') != '1.0':
        raise ValueError('Esquema de pesquisa não suportado')
    if doc.get('configuration', {}).get('b2c_identifiable_research') != 'out_of_scope':
        raise ValueError('Entrada deve declarar B2C identificável fora do escopo')
    orgs, sources = doc.get('organizations'), doc.get('sources')
    if not isinstance(orgs, list) or not isinstance(sources, list):
        raise ValueError('Organizações e fontes devem ser listas')
    source_map = {s['source_id']: s for s in sources}
    if len(source_map) != len(sources):
        raise ValueError('Fontes duplicadas')
    ids = [o['organization_id'] for o in orgs]
    if len(set(ids)) != len(ids):
        raise ValueError('Organizações duplicadas')
    return raw, doc, source_map


def rows(doc, source_map, rules):
    if not isinstance(rules, list):
        raise ValueError('Regras devem ser lista')
    for r in rules:
        if not isinstance(r, dict) or r.get('field') not in ('segment', 'geography_status', 'location_status') or 'equals' not in r:
            raise ValueError('Regra inválida')
    output = []
    for org in doc['organizations']:
        people = org.get('decision_makers') or [None]
        for person in people:
            refs = set(org.get('sources', []))
            if person:
                refs.update(person.get('sources', []))
            for signal in org.get('signals', []):
                refs.update(signal.get('source_ids', []))
            for contact in org.get('business_contacts', []):
                refs.update(contact.get('source_ids', []))
            if refs - source_map.keys():
                raise ValueError('Referência de fonte inexistente')
            # Research file cites source sets at organization/person level, not per field.
            # Never upgrade those group-level citations to independently verified field evidence.
            outcomes = []
            for rule in rules:
                v = org.get(rule['field'])
                outcomes.append(None if v is None or not org.get('sources') else v == rule['equals'])
            qualification = 'revisao' if not rules or None in outcomes else ('nao_qualificado' if False in outcomes else 'qualificado')
            output.append({'organization_id': org['organization_id'], 'organization': org.get('name'),
                'unit_scope': org.get('unit_scope'), 'segment': org.get('segment'),
                'location': org.get('location'), 'location_status': org.get('location_status'),
                'person': person.get('name') if person else None,
                'role': person.get('title') if person else None,
                'role_status': person.get('status') if person else 'not_researched',
                'relationship_scope': person.get('relationship_scope') if person else None,
                'profile_url': person.get('profile_url') if person else None,
                'profile_status': person.get('profile_status') if person else 'not_researched',
                'professional_contact': person.get('professional_contact') if person else None,
                'contact_status': person.get('contact_status') if person else 'not_researched',
                'signals': org.get('signals', []), 'business_contacts': org.get('business_contacts', []),
                'diagnosis': org.get('diagnosis'), 'original_qualification': org.get('qualification'),
                'configured_filter': qualification, 'commercial_fit': 'revisao',
                'organization_sources': org.get('sources', []), 'person_sources': person.get('sources', []) if person else [],
                'source_details': [source_map[s] for s in sorted(refs)],
                'source_granularity': 'referências declaradas por organização/pessoa; associação por campo não comprovada'})
    return output


def stringify(value):
    if value is None:
        return ''
    return json.dumps(value, ensure_ascii=False, sort_keys=True) if isinstance(value, (list, dict)) else str(value)


def safe(value):
    value = stringify(value)
    return "'" + value if value.lstrip().startswith(('=', '+', '-', '@', '\t', '\r')) else value


def write_csv(path, records):
    if not records:
        raise ValueError('Nenhum registro')
    with Path(path).open('x', encoding='utf-8-sig', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows({k: safe(v) for k, v in row.items()} for row in records)


def import_xlsx(path, sheet):
    try:
        import openpyxl
    except ImportError as e:
        raise ValueError('DEPENDENCY_MISSING: openpyxl necessário para XLSX') from e
    wb = openpyxl.load_workbook(path, read_only=True, data_only=False)
    try:
        if sheet not in wb.sheetnames:
            raise ValueError('Aba não encontrada')
        ws = wb[sheet]
        records = []
        for row_number, line in enumerate(ws.iter_rows(), start=1):
            if any(c.data_type == 'f' for c in line):
                raise ValueError('Fórmulas não são aceitas na importação')
            records.append({'row': row_number, 'cells': [{'column': column, 'value': c.value} for column, c in enumerate(line, start=1)]})
        return records
    finally:
        wb.close()


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest='cmd', required=True)
    q = sub.add_parser('export-csv')
    q.add_argument('--research', required=True); q.add_argument('--rules', required=True); q.add_argument('--output', required=True)
    x = sub.add_parser('inspect-xlsx')
    x.add_argument('--file', required=True); x.add_argument('--sheet', required=True)
    args = p.parse_args()
    try:
        if args.cmd == 'inspect-xlsx':
            path = Path(args.file); data = path.read_bytes()
            result = {'sha256': hashlib.sha256(data).hexdigest(), 'sheet': args.sheet, 'rows': import_xlsx(path, args.sheet)}
        else:
            raw, doc, source_map = read_document(args.research)
            rules = json.loads(Path(args.rules).read_text(encoding='utf-8'))
            records = rows(doc, source_map, rules)
            write_csv(args.output, records)
            result = {'rows': len(records), 'organizations': len(doc['organizations']), 'original_sha256': hashlib.sha256(raw).hexdigest(), 'output': args.output}
        print(json.dumps({'ok': True, **result}, ensure_ascii=False, default=str))
    except (OSError, ValueError, KeyError, TypeError) as e:
        print(json.dumps({'ok': False, 'error': str(e)}, ensure_ascii=False))
        return 2
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
