#!/usr/bin/env python3
"""B2B review projection: explicit input linkage, no evidence promotion."""
import argparse
import json
import unicodedata
from pathlib import Path
from urllib.parse import urlparse
import b2b_local as base
import lyds_b2b as exchange

# Contract categories are explicit even where the source has no value.
COLUMNS = [
 ('company','Empresa','Company','organization'),('company','ID da organização','Organization ID','organization_id'),('company','Escopo da unidade','Unit scope','unit_scope'),('company','Segmento','Segment','segment'),('company','Localização','Location','location'),('company','Estado da localização','Location status','location_status'),
 ('registration','Cadastro','Registration','registration'),('registration','Site','Website','website'),
 ('contact','Contato profissional','Professional contact','professional_contact'),('contact','Estado do contato','Contact status','contact_status'),('contact','Contatos da empresa','Company contacts','business_contacts'),
 ('decision','Decisor','Decision maker','person'),('decision','Cargo','Role','role'),('decision','Estado do cargo','Role status','role_status'),('decision','Escopo do vínculo','Relationship scope','relationship_scope'),('decision','Perfil','Profile','profile_url'),('decision','Estado do perfil','Profile status','profile_status'),
 ('diagnosis','Diagnóstico digital','Digital diagnosis','diagnosis'),('diagnosis','Tecnologia','Technology','technology'),('diagnosis','Sinais','Signals','signals'),
 ('qualification','Filtro configurado','Configured filter','configured_filter'),('qualification','Fit comercial','Commercial fit','commercial_fit'),('qualification','Qualificação original','Original qualification','original_qualification'),
 ('intelligence','Inteligência comercial','Commercial intelligence','commercial_intelligence'),('intelligence','Oportunidade','Opportunity','opportunity'),('approach','Argumentos','Arguments','arguments'),('approach','Rascunho de abordagem','Approach draft','approach'),
 ('sources','Fontes da organização','Organization sources','organization_sources'),('sources','Fontes da pessoa','Person sources','person_sources'),('sources','Detalhes das fontes','Source details','source_details'),('sources','Granularidade das fontes','Source granularity','source_granularity'),
 ('input','Entrada não confirmada','Unconfirmed input','input_fields'),('input','Origem da entrada','Input origin','input_origin'),('input','Estado da entrada','Input status','input_status'),('input','Identidade da entrada','Input identity','identity_status')]
GROUPS={'pt':{'company':'Empresarial','registration':'Cadastral','contact':'Contatos','decision':'Decisores','diagnosis':'Diagnóstico','qualification':'Qualificação','intelligence':'Inteligência comercial','approach':'Abordagem','sources':'Fontes','input':'Entrada'},'en':{'company':'Company','registration':'Registration','contact':'Contacts','decision':'Decision makers','diagnosis':'Diagnosis','qualification':'Qualification','intelligence':'Commercial intelligence','approach':'Approach','sources':'Sources','input':'Input'}}

def identity_check(fields, researched_name):
    # These destinations are explicit mappings, never guessed from source headers.
    names = [fields[k] for k in ('input_name', 'organization', 'name') if k in fields]
    if not names or all(v is None or (isinstance(v, str) and not v.strip()) for v in names):
        return 'nome_ausente'
    if not isinstance(researched_name, str) or not researched_name.strip():
        return 'nome_pesquisado_ausente_revisao'
    def norm(value):
        return ' '.join(unicodedata.normalize('NFC', value).split()).casefold()
    present = [v for v in names if v is not None and not (isinstance(v, str) and not v.strip())]
    if any(not isinstance(v, str) or norm(v) != norm(researched_name) for v in present):
        return 'nome_divergente_revisao'
    if len(present) != len(names):
        return 'nome_ausente'
    return 'nome_coerente_nao_confirmado'

def model(research, rules, imported):
    raw, doc, source_map = base.read_document(research)
    records = base.rows(doc, source_map, rules)
    names = {o['organization_id']: o.get('name') for o in doc['organizations']}
    mapped = {}
    for row in imported['records']:
        fields = row['fields']; key = fields.get('organization_id')
        if not isinstance(key, str) or key not in names:
            raise ValueError('ID importado ausente ou não encontrado; revisão manual necessária')
        mapped.setdefault(key, []).append({'row': row['row'], 'fields': fields, 'cells': row['cells'], 'identity_status': identity_check(fields, names[key])})
    for r in records:
        items = mapped.get(r['organization_id'], [])
        r['input_fields'] = items
        r['input_origin'] = {'sha256': imported['input_sha256'], 'sheet': imported['sheet'], 'original': imported['original']} if items else None
        r['input_status'] = 'input_unconfirmed' if items else 'not_imported'
        states = {item['identity_status'] for item in items}
        r['identity_status'] = next((s for s in ('nome_divergente_revisao', 'nome_pesquisado_ausente_revisao', 'nome_ausente', 'nome_coerente_nao_confirmado') if s in states), 'sem_entrada')
        if r['identity_status'] in ('nome_divergente_revisao', 'nome_pesquisado_ausente_revisao'):
            r['configured_filter'] = 'revisao'
    return records

def presentation(records, lang):
    if lang not in GROUPS: raise ValueError('Idioma suportado: pt ou en')
    headers = [x[1 if lang == 'pt' else 2] for x in COLUMNS]
    out=[]
    for r in records:
        vals=[]
        for _, _, _, k in COLUMNS:
            v=r.get(k)
            if lang == 'en' and k in ('configured_filter','commercial_fit'):
                v={'revisao':'review','qualificado':'qualified','nao_qualificado':'not qualified'}.get(v,v)
            if lang == 'en' and k == 'identity_status':
                v={'nome_divergente_revisao':'name_conflict_review','nome_pesquisado_ausente_revisao':'researched_name_missing_review','nome_ausente':'name_missing','nome_coerente_nao_confirmado':'name_consistent_unconfirmed','sem_entrada':'no_input'}.get(v,v)
            vals.append(base.stringify(v))
        out.append(vals)
    return headers,out

def write_xlsx(records, path, lang):
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    from openpyxl.worksheet.datavalidation import DataValidation
    if Path(path).exists(): raise FileExistsError('Destino já existe')
    headers,rows=presentation(records,lang); wb=Workbook(); ws=wb.active; ws.title='Visão integrada' if lang=='pt' else 'Integrated view'
    ws.append([GROUPS[lang][x[0]] for x in COLUMNS]); ws.append(headers)
    for row in rows:
        ws.append(row)
        for c in ws[ws.max_row]: c.data_type='s'
    for row in ws.iter_rows(min_row=1,max_row=2):
        for c in row: c.font=Font(bold=True,color='FFFFFF'); c.fill=PatternFill('solid',fgColor='345E70')
    ws.freeze_panes='A3'; ws.auto_filter.ref=f'A2:{ws.cell(ws.max_row,len(headers)).coordinate}'
    for i,(_,_,_,key) in enumerate(COLUMNS,1):
        if key=='commercial_fit':
            d=DataValidation(type='list',formula1='"revisao,qualificado,nao_qualificado"' if lang=='pt' else '"review,qualified,not qualified"'); ws.add_data_validation(d); d.add(f'{ws.cell(3,i).column_letter}3:{ws.cell(max(3,ws.max_row),i).coordinate}')
        if key=='profile_url':
            for row in range(3,ws.max_row+1):
                c=ws.cell(row,i); u=urlparse(c.value or '')
                if u.scheme in ('http','https') and u.netloc: c.hyperlink=c.value
    wb.save(path)

def sheets(records, lang, month, lists, spreadsheet_id, sheet_id, index_id):
    import re
    if not re.fullmatch(r'\d{4}-(0[1-9]|1[0-2])',month): raise ValueError('Mês inválido')
    if not spreadsheet_id or sheet_id == index_id or not lists: raise ValueError('IDs e listas são obrigatórios')
    headers, rows=presentation(records,lang)
    labels=['Selecionar','Lista','Leads','Link'] if lang=='pt' else ['Select','List','Leads','Link']
    for item in lists:
        u=urlparse(item['url'])
        if u.scheme!='https' or u.hostname!='docs.google.com' or not u.path.startswith('/spreadsheets/d/') or not isinstance(item['count'],int) or item['count']<0: raise ValueError('Lista inválida')
    def cells(row): return {'values':[{'userEnteredValue':{'stringValue':str(v)}} for v in row]}
    group_row=[GROUPS[lang][x[0]] for x in COLUMNS]
    index=[cells(labels)]
    for item in lists:
        row=cells(['',item['name'],item['count'],item['url']]); row['values'][0]={'userEnteredValue':{'boolValue':False}}; row['values'][3]['userEnteredFormat']={'textFormat':{'link':{'uri':item['url']}}}; index.append(row)
    title='Visão integrada' if lang=='pt' else 'Integrated view'
    req=[{'addSheet':{'properties':{'sheetId':sheet_id,'title':title,'gridProperties':{'rowCount':max(100,len(rows)+2),'columnCount':len(headers),'frozenRowCount':2}}}}, {'addSheet':{'properties':{'sheetId':index_id,'title':month,'gridProperties':{'rowCount':max(100,len(index)),'columnCount':4,'frozenRowCount':1}}}},
      {'updateCells':{'start':{'sheetId':sheet_id},'rows':[cells(group_row),cells(headers)]+[cells(x) for x in rows],'fields':'userEnteredValue'}},
      {'updateCells':{'start':{'sheetId':index_id},'rows':index,'fields':'userEnteredValue,userEnteredFormat.textFormat.link'}},
      {'setBasicFilter':{'filter':{'range':{'sheetId':sheet_id,'startRowIndex':1,'endRowIndex':len(rows)+2,'startColumnIndex':0,'endColumnIndex':len(headers)}}}},
      {'setBasicFilter':{'filter':{'range':{'sheetId':index_id,'startRowIndex':0,'endRowIndex':len(index),'startColumnIndex':0,'endColumnIndex':4}}}},
      {'setDataValidation':{'range':{'sheetId':index_id,'startRowIndex':1,'endRowIndex':len(index),'startColumnIndex':0,'endColumnIndex':1},'rule':{'condition':{'type':'BOOLEAN'},'strict':True,'showCustomUi':True}}}]
    col=next(i for i,x in enumerate(COLUMNS) if x[3]=='commercial_fit'); statuses=['revisao','qualificado','nao_qualificado'] if lang=='pt' else ['review','qualified','not qualified']
    if rows:
        rg={'sheetId':sheet_id,'startRowIndex':2,'endRowIndex':len(rows)+2,'startColumnIndex':col,'endColumnIndex':col+1}
        req.append({'setDataValidation':{'range':rg,'rule':{'condition':{'type':'ONE_OF_LIST','values':[{'userEnteredValue':v} for v in statuses]},'strict':True,'showCustomUi':True}}})
        for i,(status,color) in enumerate(zip(statuses,[{'red':1,'green':.93,'blue':.7},{'red':.8,'green':.93,'blue':.82},{'red':.97,'green':.8,'blue':.8}])):
            req.append({'addConditionalFormatRule':{'index':i,'rule':{'ranges':[rg],'booleanRule':{'condition':{'type':'TEXT_EQ','values':[{'userEnteredValue':status}]},'format':{'backgroundColor':color}}}}})
    for sid,end in [(sheet_id,2),(index_id,1)]:
        req.append({'repeatCell':{'range':{'sheetId':sid,'startRowIndex':0,'endRowIndex':end},'cell':{'userEnteredFormat':{'backgroundColor':{'red':.2,'green':.37,'blue':.44},'textFormat':{'bold':True,'foregroundColor':{'red':1,'green':1,'blue':1}}}},'fields':'userEnteredFormat(backgroundColor,textFormat)'}})
    for i,row in enumerate(rows,2):
        for j,(_,_,_,key) in enumerate(COLUMNS):
            if key=='profile_url':
                u=urlparse(row[j]);
                if u.scheme in ('http','https') and u.netloc: req.append({'repeatCell':{'range':{'sheetId':sheet_id,'startRowIndex':i,'endRowIndex':i+1,'startColumnIndex':j,'endColumnIndex':j+1},'cell':{'userEnteredFormat':{'textFormat':{'link':{'uri':row[j]}}}},'fields':'userEnteredFormat.textFormat.link'}})
    return {'spreadsheetId':spreadsheet_id,'requests':req}

def main():
    p=argparse.ArgumentParser(); p.add_argument('--research',required=True); p.add_argument('--rules',required=True); p.add_argument('--imported',required=True); p.add_argument('--output',required=True); p.add_argument('--format',choices=['xlsx','csv','sheets'],required=True); p.add_argument('--language',choices=['pt','en'],default='pt'); p.add_argument('--month'); p.add_argument('--lists'); p.add_argument('--spreadsheet-id'); p.add_argument('--sheet-id',type=int,default=100); p.add_argument('--index-id',type=int,default=101); a=p.parse_args()
    try:
        records=model(a.research,json.loads(Path(a.rules).read_text()),json.loads(Path(a.imported).read_text()))
        if a.format=='xlsx': write_xlsx(records,a.output,a.language)
        elif a.format=='csv':
            headers, rows=presentation(records,a.language); base.write_csv(a.output,[dict(zip(headers,row)) for row in rows])
        else:
            payload=sheets(records,a.language,a.month,json.loads(Path(a.lists).read_text()),a.spreadsheet_id,a.sheet_id,a.index_id)
            with Path(a.output).open('x',encoding='utf-8') as f: json.dump(payload,f,ensure_ascii=False,indent=2)
        print(json.dumps({'ok':True,'rows':len(records),'organizations':len({r['organization_id'] for r in records})}))
        return 0
    except (ValueError,KeyError,TypeError,OSError,ImportError) as e:
        print(json.dumps({'ok':False,'error':str(e)},ensure_ascii=False)); return 2
if __name__=='__main__': raise SystemExit(main())
