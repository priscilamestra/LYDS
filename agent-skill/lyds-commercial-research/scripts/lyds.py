#!/usr/bin/env python3
"""Local, read-only validation slice. Does not perform research or write data."""
import argparse
import json
import sys
from pathlib import Path

STATUSES = {'confirmed', 'not_found', 'not_researched', 'partial', 'blocked', 'error'}
PRIVACY_FIELDS = ('purpose', 'legal_basis', 'minimization', 'retention', 'rights_opt_out')


def present(value):
    return value is not None and not (isinstance(value, str) and not value.strip()) and value != [] and value != {}


def validate_claim(claim):
    if not isinstance(claim, dict):
        return 'CONFIG_INVALID', 'A afirmação deve ser um objeto.'
    if not isinstance(claim.get('status'), str) or claim['status'] not in STATUSES:
        return 'CONFIG_INVALID', 'Estado de afirmação inválido.'
    if claim['status'] == 'confirmed':
        if 'value' not in claim or not present(claim['value']):
            return 'CONFIG_INVALID', 'confirmed exige valor.'
        refs = claim.get('evidence_refs')
        if not isinstance(refs, list) or not refs or not all(isinstance(x, str) and x.strip() for x in refs):
            return 'CONFIG_INVALID', 'confirmed exige referências de evidência não vazias.'
    if claim['status'] == 'not_found':
        scope = claim.get('scope')
        if not isinstance(scope, dict) or not isinstance(scope.get('id'), str) or not scope['id'].strip() or scope.get('completed') is not True:
            return 'CONFIG_INVALID', 'not_found exige escopo identificado e concluído.'
    return None


def validate_research(request):
    if not isinstance(request, dict):
        return 'CONFIG_INVALID', 'A solicitação deve ser um objeto.'
    if request.get('mode') not in ('B2B', 'B2C') or request.get('subject') not in ('individual', 'aggregate') or type(request.get('synthetic')) is not bool:
        return 'CONFIG_INVALID', 'Informe mode, subject e synthetic válidos.'
    if request['mode'] == 'B2C' and request['subject'] == 'individual' and not request['synthetic']:
        privacy = request.get('privacy')
        if not isinstance(privacy, dict) or any(not isinstance(privacy.get(k), str) or not privacy[k].strip() for k in PRIVACY_FIELDS):
            return 'PRIVACY_CONFIG_REQUIRED', 'Pesquisa individual real B2C exige finalidade, base legal, minimização, retenção e direitos/opt-out.'
    return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('operation', choices=('validate-claim', 'check-research'))
    parser.add_argument('file', help='Arquivo JSON de entrada; não é alterado')
    args = parser.parse_args()
    try:
        with Path(args.file).open(encoding='utf-8') as source:
            data = json.load(source)
    except (OSError, UnicodeError, json.JSONDecodeError):
        print(json.dumps({'ok': False, 'code': 'CONFIG_INVALID', 'message': 'Não foi possível ler JSON válido.'}, ensure_ascii=False))
        return 2
    error = validate_claim(data) if args.operation == 'validate-claim' else validate_research(data)
    if error:
        print(json.dumps({'ok': False, 'code': error[0], 'message': error[1]}, ensure_ascii=False))
        return 2
    print(json.dumps({'ok': True, 'operation': args.operation, 'message': 'Validação local concluída; nenhuma pesquisa foi realizada.'}, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    sys.exit(main())
