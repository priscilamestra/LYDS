#!/usr/bin/env python3
"""Commercial list view over supplied research; no discovery or outreach."""
import argparse,csv,json,re,sys,io,zipfile,copy
from xml.etree import ElementTree as ET
from pathlib import Path
from urllib.parse import urlparse
import b2b_local
import lyds_b2b
import lyds_integrated
import lyds_sheets_templates
import lyds_workspace_config

MODES={'pre-qualificacao','enriquecimento','pesquisa-completa'}
MODE_LABELS={'pre-qualificacao':'Pré-qualificação','enriquecimento':'Enriquecimento','pesquisa-completa':'Pesquisa Completa'}
HEADERS=['Selecionar','Empresa','Endereço','Segmento','Cadastro','Telefone','E-mail','WhatsApp','Site','Redes sociais','Decisores','Cargos','Perfis profissionais','Contatos profissionais','Diagnóstico digital','Tecnologia','ICP','Pontuação','Justificativa','Status','Inteligência comercial','Oportunidade','Argumentos','Abordagem','Fontes','LinkedIn','Instagram','Outras redes sociais','Notas','Decisor 1','Cargo 1','Contato 1','Decisor 2','Cargo 2','Contato 2','Decisor 3','Cargo 3','Contato 3']
EMAIL=re.compile(r'[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}')
PHONE=re.compile(r'(?<![\w@])\+?(?:\(\d{1,4}\)|\d)[\d(). -]{5,}\d(?![\w@])')
LINK=re.compile(r'https?://[^\s]+|'+EMAIL.pattern+'|'+PHONE.pattern)

def link_uri(value, whatsapp=False, country_code=None):
    if value.startswith(('http://','https://')): return value
    if '@' in value: return 'mailto:'+value
    digits=re.sub(r'\D','',value)
    if whatsapp and (value.startswith('+') or (country_code and str(country_code).isdigit())):
        return 'https://wa.me/'+('' if value.startswith('+') else str(country_code))+digits
    return 'tel:'+('+' if value.startswith('+') else '')+digits

def link_runs(text, whatsapp=False, country_code=None):
    runs=[]
    def utf16(index): return len(text[:index].encode('utf-16-le'))//2
    for match in LINK.finditer(text):
        value=match.group(0).rstrip('.,;')
        end=match.start()+len(value)
        runs.append({'startIndex':utf16(match.start()),'format':{'link':{'uri':link_uri(value,whatsapp,country_code)}}})
        if end<len(text): runs.append({'startIndex':utf16(end),'format':{}})
    return runs

def urls(values):
    return list(dict.fromkeys(v for v in values if isinstance(v,str) and urlparse(v).scheme in ('http','https') and urlparse(v).netloc))

# ---------------------------------------------------------------------------
# Visible-value sanitization and template evidence (template fidelity contract)
# ---------------------------------------------------------------------------
CNPJ_RE=re.compile(r'\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2}')
DASH_RE=re.compile(r'\s*[\u2014\u2013]\s*')
EVIDENCE_NOTE_RE=re.compile(r'\s*\((?:[^)]*(?:publicly described|network-level|sources use|company LinkedIn post|a confirmar|parcial)[^)]*)\)',re.I)
PARTIAL_RE=re.compile(r'a confirmar|\(parcial\)|\[parcial',re.I)
# Tags de fonte/estado a remover do visível e registrar na evidência oculta
SOURCE_EVIDENCE_TAG_RE=re.compile(r'\s*\(\s*S\d+(?:[^)]*)?\s*\)',re.I)
ROLE_CONFIRMED_TAG_RE=re.compile(r'\s*\(\s*(?:LinkedIn\s+)?confirmad[oa]\s+como\s+([^)]+?)\s*\)',re.I)
STATE_EVIDENCE_TAG_RE=re.compile(r'\s*\((?=[^)]*(?:\bparcial\b|\bfonte\b|a\s+confirmar|linkedin\s+confirmad[oa]|confirmad[oa]\s+como))[^)]*\)',re.I)
CONTACT_HEADERS={'Telefone','WhatsApp','E-mail','Site','LinkedIn','Instagram','Outras redes sociais','Contato 1','Contato 2','Contato 3'}
NAME_ROLE_HEADERS={'Empresa','Cargo 1','Cargo 2','Cargo 3','Decisor 1','Decisor 2','Decisor 3','Cargos','Decisores'}

def _sanitize_hidden_text(s):
    s=s.replace('\r\n','\n').replace('\r','\n')
    s=s.replace('\u2014','-').replace('\u2013','-')
    s=re.sub(r'\(a confirmar\)','(parcial)',s,flags=re.I)
    s=re.sub(r'a confirmar','parcial',s,flags=re.I)
    return s

def _sanitize_hidden_obj(obj):
    if isinstance(obj,str): return _sanitize_hidden_text(obj)
    if isinstance(obj,list): return [_sanitize_hidden_obj(x) for x in obj]
    if isinstance(obj,dict): return {k:_sanitize_hidden_obj(v) for k,v in obj.items()}
    return obj

def _clean_visible(s):
    s=s.replace('\r\n','\n').replace('\r','\n')
    s=re.sub(r'(?<=\d)[\u2013\u2014](?=\d)','-',s)
    s=DASH_RE.sub(' - ',s)
    s=re.sub(r'[ \t]{2,}',' ',s)
    return s.strip()

def _sanitize_cell(header,value):
    """Return (visible_value, notes). Removes banned tokens/newlines from the
    visible cell and records everything removed for the hidden evidence tab."""
    if not isinstance(value,str): return value,[]
    s=value.replace('\r\n','\n').replace('\r','\n').strip()
    notes=[]
    def add(kind,**kw): notes.append(dict(tipo=kind,coluna=header,**{k:_sanitize_hidden_obj(v) for k,v in kw.items()}))
    if header in ('CNPJ','Cadastro'):
        lines=[x.strip() for x in s.split('\n') if x.strip()]
        found=list(dict.fromkeys(CNPJ_RE.findall(s)))
        out=found[0] if found else ''
        razao=[]; tags=[]
        for ln in lines:
            tags+=re.findall(r'\[([^\]]+)\]',ln)
            body=re.sub(r'\s*\[[^\]]+\]\s*','',ln).strip()
            if not body: continue
            if CNPJ_RE.fullmatch(body): continue
            if CNPJ_RE.search(body): body=CNPJ_RE.sub('',body).strip(' -;')
            if body: razao.append(body)
        if found or razao or tags:
            estados=['partial' if 'parcial' in t.lower() else 'confirmed' for t in tags]
            add('cadastro_limpo',cnpj=out,outros_cnpjs=found[1:],razao_social='; '.join(razao) if razao else None,
                tags_origem=tags,estado=estados[0] if estados else ('confirmed' if out else None))
        return out,notes
    if header=='Fontes':
        lines=[x.strip() for x in s.split('\n') if x.strip()]
        urls_out=[]; seen=set()
        for ln in lines:
            m=re.match(r'^(https?://\S+?)(?:\s+\((.*)\))?$',ln)
            url=m.group(1) if m else ln
            ann=m.group(2) if m else None
            if url in seen:
                add('url_duplicada_removida',url=url,anotacao=ann)
                continue
            seen.add(url); urls_out.append(url)
            if ann: add('anotacao_de_fonte_movida_para_evidencia',url=url,anotacao=ann)
        out='; '.join(urls_out)
        if '\n' in s and not notes: add('quebras_de_linha_removidas_em_fontes',quantidade_urls=len(urls_out))
        return out,notes
    if header in CONTACT_HEADERS:
        parts=[x.strip() for x in re.split(r'[\n;]+',s) if x.strip()]
        kept=[]; partial=[]
        for p in parts:
            if PARTIAL_RE.search(p):
                partial.append(p); continue
            if p not in kept: kept.append(p)
        if partial: add('valores_parciais_ocultados_no_visivel',valores=partial,estado='partial')
        if kept:
            out=kept[0]
            if kept[1:]: add('valores_secundarios_movidos_para_evidencia',valor_primario=out,valores_secundarios=kept[1:])
        else: out=''
        return _clean_visible(out),notes
    original=s
    new=s
    if header in NAME_ROLE_HEADERS:
        stripped=EVIDENCE_NOTE_RE.sub('',new)
        if stripped!=new:
            add('nota_de_evidencia_removida_do_visivel',trecho=original)
            new=stripped
    # Remove source evidence tags (S15), (S25, parcial) etc. from ALL visible cells
    def drop_source(m):
        trecho=m.group(0).strip()
        add('tag_de_evidencia_ou_estado_removida_do_visivel',trecho_removido=trecho,motivo='tag de fonte removida do visível; fonte preservada na evidência oculta')
        return ''
    new=SOURCE_EVIDENCE_TAG_RE.sub(drop_source,new)
    # Convert LinkedIn confirmado como X to neutral prose ", X," in ALL visible cells
    def replace_role(m):
        trecho=m.group(0)
        role=m.group(1).strip()
        add('tag_de_evidencia_ou_estado_removida_do_visivel',trecho_removido=trecho.strip(),texto_preservado_no_visivel=role,motivo='tag de estado de LinkedIn convertida em redação neutra; informação preservada na evidência')
        return ', '+role+','
    new=ROLE_CONFIRMED_TAG_RE.sub(replace_role,new)
    # Remove state tags (parcial, fonte, LinkedIn confirmado, confirmado como) from ALL visible cells
    def drop_state(m):
        trecho=m.group(0).strip()
        add('tag_de_evidencia_ou_estado_removida_do_visivel',trecho_removido=trecho,motivo='tag de estado/fonte removida do visível; estado preservado na evidência oculta')
        return ''
    new=STATE_EVIDENCE_TAG_RE.sub(drop_state,new)
    if PARTIAL_RE.search(new):
        add('estado_parcial_normalizado',valor_original=new)
        new=re.sub(r'\s*\(a confirmar\)','',new,flags=re.I)
        new=re.sub(r'a confirmar','parcial',new,flags=re.I)
    had_newline='\n' in new
    new=_clean_visible(new)
    # Cleanup punctuation/spaces after tag removal/conversion
    new=re.sub(r',\s*,+',',',new)
    new=re.sub(r',\s*([.;!?])',r'\1',new)
    new=re.sub(r'^\s*,\s*','',new)
    new=re.sub(r',\s*$','',new)
    if had_newline or header in ('Abordagem','Oportunidade'):
        new=re.sub(r'\s*\n+\s*',' ',new).strip()
        new=re.sub(r' {2,}',' ',new)
        if had_newline: add('quebras_de_linha_removidas_do_visivel')
    if new!=original and not notes:
        add('travessao_ou_espacos_normalizados',valor_antes=original,valor_depois=new)
    return new,notes

def sanitize_rows(rows):
    """Sanitize visible values in place and store hidden notes per row."""
    for row in rows:
        notes=[]
        new_values=[]
        for header,value in zip(HEADERS,row.get('values',[])):
            clean,cell_notes=_sanitize_cell(header,value)
            new_values.append(clean); notes.extend(cell_notes)
        row['values']=new_values
        row['visible_hidden_notes']=notes
    return rows

def evidence_rows_from_rows(rows):
    """Single-column JSON-lines evidence for the template hidden tab (100x1)."""
    lines=[json.dumps({'schema':'lyds-evidence-v1','note':'Evidencias e dados internos; estados explicitos; termos proibidos substituidos por equivalentes legiveis.'},ensure_ascii=False,separators=(',',':'))]
    for row in rows:
        oid=row.get('organization_id')
        sections=[('id_organizacao',oid),('pesquisa',row.get('research_record')),
                  ('fontes_e_escopos',row.get('source_details',[])),
                  ('entrada_nao_confirmada',row.get('input_records',[])),
                  ('origem_da_entrada',row.get('input_origin')),
                  ('verificacoes_de_identidade',row.get('identity_checks',[])),
                  ('campos_removidos_ou_sanitizados_do_visivel',row.get('visible_hidden_notes',[]))]
        for section,content in sections:
            lines.append(json.dumps({'organization_id':oid,'section':section,'content':_sanitize_hidden_obj(content)},ensure_ascii=False,separators=(',',':')))
    return validate_xlsx(lines)

def build(doc, config, imported=None, insights=None, complement=None):
    if doc.get('schema')!='lyds-research-enrichment' or doc.get('schema_version')!='1.0' or doc.get('configuration',{}).get('b2c_identifiable_research')!='out_of_scope': raise ValueError('Pesquisa B2B autorizada e versão 1.0 obrigatórias')
    if config.get('mode') not in MODES or config.get('language')!='pt-BR': raise ValueError('Modalidade ou idioma não suportado')
    legacy_criteria = 'segments' in config or 'territory' in config
    if legacy_criteria and (not isinstance(config.get('segments'),list) or not config['segments'] or not all(isinstance(x,str) and x.strip() for x in config['segments']) or not isinstance(config.get('territory'),str) or not config['territory'].strip()): raise ValueError('Critérios ICP inválidos')
    if 'criteria' in config:
        rules=config['criteria']
        if not isinstance(rules,list) or not rules: raise ValueError('Critérios configurados inválidos')
        for rule in rules:
            if not isinstance(rule,dict): raise ValueError('Critério configurado inválido')
            field,op,target=rule.get('field'),rule.get('op'),rule.get('value')
            if field not in ('segment','location','geography_status','location_status') or op not in ('equals','contains','one_of'): raise ValueError('Critério não suportado')
            if op=='one_of' and (not isinstance(target,list) or not target or not all(isinstance(x,str) and x.strip() for x in target)): raise ValueError('one_of exige lista de textos')
            if op!='one_of' and (not isinstance(target,str) or not target.strip()): raise ValueError('Critério exige texto')
    names=config.get('commercial_names',{})
    if not isinstance(names,dict): raise ValueError('Nomes comerciais inválidos')
    for ident, entry in names.items():
        if not isinstance(ident,str) or not isinstance(entry,dict) or entry.get('unambiguous') is not True or not isinstance(entry.get('name'),str) or not entry['name'].strip() or not isinstance(entry.get('source'),str) or not entry['source'].strip(): raise ValueError('Nome comercial exige nome, fonte e confirmação inequívoca')
    sources={s['source_id']:s for s in doc['sources']}; output=[]
    insights=insights or {}
    if len(sources)!=len(doc['sources']): raise ValueError('Fontes duplicadas')
    identifiers=[o['organization_id'] for o in doc['organizations']]
    if len(set(identifiers))!=len(identifiers): raise ValueError('Organizações duplicadas')
    if set(names)-set(identifiers): raise ValueError('ID de nome comercial desconhecido')
    inputs={}
    if imported is not None:
        if config['mode']=='pesquisa-completa': raise ValueError('Pesquisa Completa não recebe XLSX de lista existente')
        for row in imported['records']:
            fields=row['fields']; ident=fields.get('organization_id')
            if not isinstance(ident,str) or ident not in identifiers: raise ValueError('ID importado ausente ou desconhecido')
            inputs.setdefault(ident,[]).append(row)
    for org in doc['organizations']:
        if imported is not None and org['organization_id'] not in inputs: continue
        refs=[sources[s] for s in org.get('sources',[]) if s in sources]
        people=org.get('decision_makers') or []
        referenced=set(org.get('sources',[]))
        for part in people+org.get('business_contacts',[])+org.get('signals',[]): referenced.update(part.get('sources',part.get('source_ids',[])))
        if referenced - sources.keys(): raise ValueError('Referência de fonte inexistente')
        links=urls([sources[s].get('url') for s in sorted(referenced)])
        official=urls([x.get('url') for x in refs if any(s in (x.get('source_type') or '').lower() for s in ('primary','official','school website','school-hosted')) and 'linkedin.com' not in urlparse(x.get('url') or '').netloc])
        social=urls([x.get('url') for x in refs if 'linkedin.com/company/' in (x.get('url') or '') and 'official' in (x.get('source_type') or '').lower()])
        profiles=[p['name']+': '+p['profile_url'] for p in people if p.get('name') and p.get('profile_status')=='confirmed' and urls([p.get('profile_url')])]
        contacts='; '.join(str(x.get('value') or '') for x in org.get('business_contacts',[]) if x.get('status') in ('confirmed','partial'))
        phones=list(dict.fromkeys(PHONE.findall(contacts))); emails=list(dict.fromkeys(EMAIL.findall(contacts)))
        person_contacts=[]
        for p in people:
            raw=p.get('professional_contact')
            if isinstance(raw,str) and p.get('contact_status') in ('confirmed','partial'):
                found=EMAIL.findall(raw)+PHONE.findall(raw)
                if found:
                    label=p.get('name') or 'Pessoa não identificada'
                    if p.get('contact_status')=='partial': label+=' (a confirmar)'
                    person_contacts.extend(label+': '+value for value in found)
        segment=org.get('segment'); geo=org.get('geography_status'); loc=org.get('location_status')
        location=org.get('location') or ''
        territory=config.get('territory')
        territory_found=bool(re.search(r'(?<!\w)'+re.escape(territory)+r'(?!\w)',location,re.IGNORECASE)) if territory else True
        status=''; reason=''
        if 'criteria' not in config and legacy_criteria:
            if not refs or not segment or not geo or not loc or geo!='confirmed' or loc!='confirmed' or not territory_found: status='Em revisão'; reason='Segmento, localização ou fonte requer confirmação.'
            elif segment not in config['segments']: status='Não qualificado'; reason='Segmento fora dos critérios configurados.'
            else: status='Qualificado'; reason='Segmento e território atendem ao filtro configurado; não avalia intenção de compra.'
        if 'criteria' in config:
            outcomes=[]; descriptions=[]
            if not isinstance(config['criteria'],list) or not config['criteria']: raise ValueError('Critérios configurados inválidos')
            for rule in config['criteria']:
                field=rule.get('field'); op=rule.get('op'); target=rule.get('value')
                if field not in ('segment','location','geography_status','location_status') or op not in ('equals','contains','one_of'): raise ValueError('Critério não suportado')
                val=org.get(field)
                if op=='one_of' and not isinstance(target,list): raise ValueError('one_of exige lista')
                if op=='contains' and not isinstance(target,str): raise ValueError('contains exige texto')
                known=isinstance(val,str) and bool(val.strip()) and bool(refs)
                if field=='location' and loc!='confirmed': known=False
                if field=='segment' and geo!='confirmed': known=False
                result=None if not known else (val==target if op=='equals' else target.casefold() in val.casefold() if op=='contains' else val in target)
                outcomes.append(result); descriptions.append(field+': '+('sem evidência suficiente' if result is None else 'atende' if result else 'não atende'))
            status='Em revisão' if None in outcomes else 'Não qualificado' if False in outcomes else 'Qualificado'
            reason='; '.join(descriptions)+'. Critérios configurados; não infere intenção.'
        identity=[]
        if imported is not None:
            identity=[lyds_integrated.identity_check(r['fields'],org.get('name')) for r in inputs[org['organization_id']]]
            if any(s in ('nome_divergente_revisao','nome_pesquisado_ausente_revisao') for s in identity):
                if status: status='Em revisão'; reason+=' Identidade importada divergente ou não verificável.'
        people_names='\n'.join(str(p['name']) + ('' if p.get('status')=='confirmed' else ' (a confirmar)') for p in people if p.get('name'))
        roles='\n'.join((p['name']+': '+p['title']+('' if p.get('status')=='confirmed' else ' (a confirmar)')) for p in people if p.get('name') and p.get('title'))
        if people and reason:
            reason += ' Autoridade na unidade não confirmada.'
        # WhatsApp is only extracted where the public record explicitly labels it.
        whats=[]
        for c in org.get('business_contacts',[]):
            value=c.get('value') or ''
            if isinstance(value,str) and c.get('status') in ('confirmed','partial') and 'whatsapp' in value.lower():
                matches=PHONE.findall(value)
                whats.extend(matches)
        display_location=location if territory_found else ''
        extra=insights.get(org['organization_id'],{})
        commercial_name=names.get(org['organization_id'])
        
        # Split decision makers into separate columns (up to 3)
        decisors = []
        cargos = []
        contatos = []
        linkedin_urls = []
        instagram_urls = []
        outras_redes = []
        
        for p in people:
            if p.get('name'):
                decisors.append(p['name'])
                if p.get('title'):
                    cargos.append(p['title'])
                else:
                    cargos.append('')
                # Professional contact
                raw = p.get('professional_contact')
                if isinstance(raw, str) and p.get('contact_status') in ('confirmed','partial'):
                    found = EMAIL.findall(raw) + PHONE.findall(raw)
                    contatos.append(('; '.join(found) + (' (a confirmar)' if p.get('contact_status') == 'partial' else '')) if found else '')
                else:
                    contatos.append('')
                # Social profiles
                if p.get('profile_url') and p.get('profile_status') == 'confirmed':
                    url = p['profile_url']
                    if 'linkedin.com' in url:
                        linkedin_urls.append(url)
                    elif 'instagram.com' in url:
                        instagram_urls.append(url)
                    else:
                        outras_redes.append(url)
        
        # Limit to 3 decision makers
        decisor_1 = decisors[0] if len(decisors) > 0 else ''
        cargo_1 = cargos[0] if len(cargos) > 0 else ''
        contato_1 = contatos[0] if len(contatos) > 0 else ''
        decisor_2 = decisors[1] if len(decisors) > 1 else ''
        cargo_2 = cargos[1] if len(cargos) > 1 else ''
        contato_2 = contatos[1] if len(contatos) > 1 else ''
        decisor_3 = decisors[2] if len(decisors) > 2 else ''
        cargo_3 = cargos[2] if len(cargos) > 2 else ''
        contato_3 = contatos[2] if len(contatos) > 2 else ''
        
        linkedin = linkedin_urls[0] if linkedin_urls else ''
        instagram = instagram_urls[0] if instagram_urls else ''
        outras_redes_str = '\n'.join(outras_redes) if outras_redes else ''
        
        # Social profiles from business contacts (company-level)
        company_social = urls([s.get('url') for s in refs if any(x in (s.get('source_type') or '').lower() for x in ('social','instagram','facebook','linkedin')) and 'official' in (s.get('source_type') or '').lower()])
        company_linkedin = [u for u in urls([s.get('url') for s in refs if 'official' in (s.get('source_type') or '').lower()]) if 'linkedin.com/company/' in u.lower()]
        company_instagram = [u for u in company_social if 'instagram.com' in u]
        company_outras = [u for u in company_social if 'linkedin.com' not in u and 'instagram.com' not in u]
        
        values=[False,
                commercial_name['name'] if commercial_name else (org.get('name') or ''),
                display_location,
                'Ensino de idiomas' if segment=='Language education' else (segment or ''),
                extra.get('cadastro',''),
                '\n'.join(phones),
                '\n'.join(emails),
                '\n'.join(dict.fromkeys(whats)),
                official[0] if official else '',
                '\n'.join(social),
                people_names,
                roles,
                '\n'.join(profiles),
                '\n'.join(dict.fromkeys(person_contacts)),
                extra.get('diagnostico',''),
                extra.get('tecnologia',''),
                config.get('icp_label',''),
                '',
                reason,
                status,
                extra.get('inteligencia',''),
                extra.get('oportunidade',''),
                extra.get('argumentos',''),
                extra.get('abordagem','') if isinstance(config.get('offer'),str) and config['offer'].strip() else '',
                '\n'.join(links),
                company_linkedin[0] if company_linkedin else '',
                company_instagram[0] if company_instagram else '',
                '\n'.join(company_outras),
                '',
                decisor_1, cargo_1, contato_1,
                decisor_2, cargo_2, contato_2,
                decisor_3, cargo_3, contato_3]
        output.append({'values':values,'source_ids':org.get('sources',[]),'organization_id':org.get('organization_id'),'research_record':org,'identity_checks':identity,'source_details':[sources[s] for s in sorted(referenced) if s in sources]+[{'commercial_name':commercial_name,'insight_provenance':{k:v for k,v in extra.items() if k in ('fontes','revisao_factual','origem_copy')},'identity_checks':identity}],'input_records':inputs.get(org['organization_id'],[]),'input_origin':{k:imported.get(k) for k in ('input_sha256','sheet','original','mapping','headers')} if imported is not None else None})
    if complement is not None: apply_complement(output,complement)
    return sanitize_rows(output)

def apply_complement(rows, complement):
    if complement.get('schema')!='lyds-research-complement' or complement.get('schema_version')!='1.0': raise ValueError('Complemento inválido')
    records=complement.get('registros',[]); by_id={r['organization_id']:r for r in records}
    if len(by_id)!=len(records): raise ValueError('IDs duplicados no complemento')
    # Column 4 is Cadastro - avoid duplicating CNPJ/razão_social if already present from insights
    cols={'endereco':2,'endereco_alternativo':2,'cnpj':4,'cnpj_alternativo':4,'cnpj_candidato':4,'razao_social':4,'telefone':5,'email':6,'whatsapp':7,'website_candidato':8,'rede_social':9}
    for row in rows:
        rec=by_id.get(row['organization_id'])
        if rec is None: raise ValueError('ID sem complemento: '+str(row['organization_id']))
        values=row['values']
        def add(col,value):
            if value and value not in str(values[col]).splitlines(): values[col]='\n'.join(filter(None,[str(values[col]),value]))
        for claim in rec.get('afirmacoes_complementares',[]):
            if claim.get('campo') in cols:
                col=cols[claim['campo']]; raw=claim['valor']
                if col in (5,6,7):
                    found=(EMAIL if col==6 else PHONE).findall(raw) if isinstance(raw,str) else []
                    for value in found: add(col,value)
                else:
                    # For Cadastro column (4), avoid duplicating CNPJ/razão_social if already present
                    if col == 4:
                        existing = str(values[col]).strip()
                        # Check if the CNPJ or razão_social is already in the Cadastro column
                        if raw and raw not in existing:
                            add(col,f"{raw} [{claim['estado']}; {claim['escopo']}"+(f"; revisão: {claim['ressalva']}" if claim.get('ressalva') else '')+']')
                    else:
                        add(col,f"{raw} [{claim['estado']}; {claim['escopo']}"+(f"; revisão: {claim['ressalva']}" if claim.get('ressalva') else '')+']')
            add(HEADERS.index('Fontes'),claim.get('url',''))
        for person in rec.get('pessoas_complementares',[]):
            name=person['nome']['valor']; add(HEADERS.index('Decisores'),name+' (a confirmar)'); add(HEADERS.index('Cargos'),name+': '+person['cargo']['valor']+' (a confirmar; '+person['vinculo_escopo']+')')
            slots=[HEADERS.index('Decisor '+str(n)) for n in range(1,4)]
            slot=next((i for i in slots if values[i] == name),None)
            if slot is None: slot=next((i for i in slots if not values[i]),None)
            if slot is not None:
                if not values[slot]: values[slot]=name+' (a confirmar)'
                if not values[slot+1]: values[slot+1]=person['cargo']['valor']+' (a confirmar)'
                contact=person.get('contato_profissional_individual',{})
                raw=contact.get('valor')
                if not values[slot+2] and isinstance(raw,str) and contact.get('estado') in ('confirmado','parcial'):
                    found=EMAIL.findall(raw)+PHONE.findall(raw)
                    if found: values[slot+2]='; '.join(found)+(' (a confirmar)' if contact['estado']=='parcial' else '')
            for key,col in [('perfil',HEADERS.index('Perfis profissionais')),('contato_profissional_individual',HEADERS.index('Contatos profissionais'))]:
                field=person.get(key,{})
                if field.get('valor') and field.get('estado') in ('confirmado','parcial'):
                    raw=field['valor']; values_found=(EMAIL.findall(raw)+PHONE.findall(raw)) if key=='contato_profissional_individual' else [raw]
                    for value in values_found: add(col,name+': '+value+(' (a confirmar)' if field['estado']=='parcial' else ''))
            for key in ('nome','cargo','perfil','contato_profissional_individual'): add(HEADERS.index('Fontes'),person.get(key,{}).get('url',''))
        row['source_details'].append({'complemento':rec})
    return rows

def auxiliary_rows(rows):
    headers=['ID da organização','Pesquisa','Fontes e escopos','Entrada não confirmada','Origem da entrada','Campos removidos ou sanitizados do visível']
    data=[[r.get('organization_id',''),json.dumps(r.get('research_record'),ensure_ascii=False,default=str),json.dumps(r.get('source_details',[]),ensure_ascii=False,default=str),json.dumps(r.get('input_records',[]),ensure_ascii=False,default=str),json.dumps(r.get('input_origin'),ensure_ascii=False,default=str),json.dumps(r.get('visible_hidden_notes',[]),ensure_ascii=False,default=str)] for r in rows]
    return headers,data

def write_csv(path,rows):
    aux_path=Path(str(path)+'.evidencias.csv')
    if Path(path).exists() or aux_path.exists(): raise FileExistsError('Destino ou arquivo auxiliar já existe')
    with Path(path).open('x',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f); w.writerow(HEADERS)
        for row in rows: w.writerow([b2b_local.safe(v) for v in row['values']])
    headers,data=auxiliary_rows(rows)
    with aux_path.open('x',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f); w.writerow(headers)
        for row in data: w.writerow([b2b_local.safe(v) for v in row])

def validate_xlsx(values):
    for value in values:
        if not isinstance(value,str): continue
        if len(value)>32767: raise ValueError('Texto excede limite de célula XLSX (32767 caracteres)')
        if any(not (c in (9,10,13) or 0x20 <= c <= 0xD7FF or 0xE000 <= c <= 0xFFFD or 0x10000 <= c <= 0x10FFFF) for c in map(ord,value)):
            raise ValueError('Texto contém caractere proibido no XML do XLSX')
    return values

def _append_table(wb,name,headers,data,check,alt):
    """Append table to existing sheet or create new one. If sheet exists with matching headers, use it (preserve template)."""
    if name in wb.sheetnames:
        ws = wb[name]
        # Check if headers match (first row)
        existing_headers = [c.value for c in ws[1]][:len(headers)]
        if existing_headers == headers:
            skip = True
        elif all(c.value is None for row in ws.iter_rows() for c in row):
            # An approved template can contain an already-created, empty sheet.
            # Fill it in place; deleting or replacing it would lose its metadata.
            skip = False
        else:
            raise ValueError('Cabeçalhos da aba de evidências incompatíveis com o modelo')
    else:
        ws = wb.create_sheet(name)
        skip = False
    if not skip:
        for col, value in enumerate(check(list(headers)), 1):
            ws.cell(1, col, value)
    for row in data:
        ws.append(check(list(row)))
    for r in ws.iter_rows(min_row=2):
        for cell in r:
            if isinstance(cell.value, str):
                cell.data_type = 's'
    return ws

TEMPLATE_PRESETS=('pre-qualificacao','enriquecimento','pesquisa-completa')

def _template_base():
    here=Path(__file__).resolve().parent
    for base in (here.parent/'templates',here/'templates',Path(sys.prefix)/'templates',Path.cwd()/'templates'):
        if (base/'lista-individual.xlsx').is_file() or (base/'template-oficial-portatil.xlsx').is_file(): return base
    return here.parent/'templates'

def resolve_template(template, header_map_path):
    """A packaged model name resolves to its file and ready header map."""
    if template in TEMPLATE_PRESETS:
        base=_template_base()
        model=base/'lista-individual.xlsx'
        if not model.is_file(): model=base/'template-oficial-portatil.xlsx'
        if not model.is_file(): raise ValueError('Modelo empacotado ausente: '+str(model))
        map_preset='enriquecimento' if template=='pre-qualificacao' else template
        mapping=base/('header-map-'+map_preset+'.json')
        if header_map_path: return str(model),json.loads(Path(header_map_path).read_text())
        if not mapping.is_file(): raise ValueError('Mapa empacotado ausente: '+str(mapping))
        return str(model),json.loads(mapping.read_text())
    if not header_map_path: raise ValueError('Informe --template e --header-map juntos')
    return template,json.loads(Path(header_map_path).read_text())

def _restore_alignments(template, wb, output):
    """Restore explicit alignment XML lost by openpyxl; fail on ambiguous mappings."""
    ns = '{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
    with zipfile.ZipFile(template) as original:
        source = ET.fromstring(original.read('xl/styles.xml')).find(ns+'cellXfs')
        mapping = {}
        coordinates = {}
        columns = {}
        row_styles = {}
        for number, ws in enumerate(wb.worksheets, 1):
            name = 'xl/worksheets/sheet%d.xml' % number
            if name not in original.namelist(): raise ValueError('Estrutura de abas não suportada')
            sheet = ET.fromstring(original.read(name))
            columns[name] = copy.deepcopy(sheet.find(ns+'cols'))
            row_styles[name] = {r.get('r'): r.get('s') for r in sheet.iter(ns+'row')}
            for cell in sheet.iter(ns+'c'):
                coord = cell.get('r')
                old_id = int(cell.get('s', '0'))
                new_id = ws[coord].style_id
                alignment = source[old_id].find(ns+'alignment')
                raw = ET.tostring(alignment) if alignment is not None else None
                key = (new_id, raw, old_id)
                mapping[key] = alignment
                coordinates[(name, coord)] = key
    output.seek(0)
    with zipfile.ZipFile(output) as generated:
        root = ET.fromstring(generated.read('xl/styles.xml'))
        dest = root.find(ns+'cellXfs')
        position = list(root).index(dest)
        combined = copy.deepcopy(source)
        combined.set('count', str(len(combined)))
        root.remove(dest)
        root.insert(position, combined)
        result = io.BytesIO()
        with zipfile.ZipFile(result, 'w') as target:
            for entry in generated.infolist():
                data = generated.read(entry.filename)
                if entry.filename == 'xl/styles.xml':
                    data = ET.tostring(root, encoding='utf-8', xml_declaration=True)
                elif entry.filename.startswith('xl/worksheets/sheet') and entry.filename.endswith('.xml'):
                    sheet = ET.fromstring(data)
                    for cell in sheet.iter(ns+'c'):
                        key = coordinates.get((entry.filename, cell.get('r')))
                        if key is None and entry.filename == 'xl/worksheets/sheet1.xml':
                            match = re.fullmatch(r'([A-Z]+)(\d+)', cell.get('r', ''))
                            if match and int(match.group(2)) > 100:
                                key = coordinates.get((entry.filename, match.group(1)+'100'))
                        elif key is None and entry.filename == 'xl/worksheets/sheet2.xml':
                            key = coordinates.get((entry.filename, 'A1'))
                        if key is not None: cell.set('s', str(key[2]))
                        elif int(cell.get('s', '0')) != 0: raise ValueError('Estilo novo fora do modelo original')
                    for row in sheet.iter(ns+'row'):
                        rnum = row.get('r')
                        original_style = row_styles.get(entry.filename, {}).get(rnum)
                        if original_style is None and entry.filename == 'xl/worksheets/sheet1.xml' and rnum and rnum.isdigit() and int(rnum) > 100:
                            original_style = row_styles.get(entry.filename, {}).get('100')
                        if original_style is None: row.attrib.pop('s', None)
                        else: row.set('s', original_style)
                    existing_cols = sheet.find(ns+'cols')
                    if existing_cols is not None and columns.get(entry.filename) is not None:
                        position = list(sheet).index(existing_cols)
                        sheet.remove(existing_cols)
                        sheet.insert(position, columns[entry.filename])
                    data = ET.tostring(sheet, encoding='utf-8', xml_declaration=True)
                target.writestr(entry, data)
    return result.getvalue()

def write_xlsx(path,rows,country_code=None,template=None,header_map=None):
    from openpyxl import Workbook,load_workbook
    from openpyxl.styles import Font,PatternFill
    from openpyxl.worksheet.datavalidation import DataValidation
    if Path(path).exists(): raise FileExistsError('Destino já existe')
    if template:
        if not isinstance(header_map,dict) or not header_map or any(not isinstance(k,str) or not isinstance(v,str) for k,v in header_map.items()): raise ValueError('Modelo XLSX exige mapa cabeçalho→campo')
        if any(field not in HEADERS for field in header_map.values()): raise ValueError('Campo desconhecido no mapa do modelo')
        try: wb=load_workbook(template)
        except Exception as e: raise ValueError('Modelo XLSX inválido: '+type(e).__name__)
        if 'Evidências e dados internos' not in wb.sheetnames or wb['Evidências e dados internos'].sheet_state != 'hidden':
            raise ValueError('Modelo XLSX exige a aba oculta Evidências e dados internos')
        ws=next((s for s in wb.worksheets if s.sheet_state!='hidden'),None)
        if ws is None: raise ValueError('Modelo XLSX sem aba visível')
        index={}
        for i,cell in enumerate(ws[1]):
            if isinstance(cell.value,str) and cell.value.strip():
                if cell.value in index: raise ValueError('Cabeçalho duplicado no modelo: '+cell.value)
                index[cell.value]=i
        missing=[h for h in header_map if h not in index]
        if missing: raise ValueError('Cabeçalho ausente no modelo: '+', '.join(missing))
        end_row=max(100,len(rows)+1)
        if end_row>100:
            from copy import copy as copy_style
            for rr in range(101,end_row+1):
                ws.row_dimensions[rr].height=ws.row_dimensions[100].height
                for cc in range(1,ws.max_column+1): ws.cell(rr,cc)._style=copy_style(ws.cell(100,cc)._style)
            ws.auto_filter.ref=f'A1:Z{end_row}'
        for dv in ws.data_validations.dataValidation:
            sq=str(dv.sqref)
            if dv.type=='list' and 'M2' in sq: dv.sqref=f'M2:M{end_row}'
            elif end_row>100 and re.search(r':([A-Z]+)100\b',sq):
                dv.sqref=re.sub(r':([A-Z]+)100\b',rf':\g<1>{end_row}',sq)
        for r,item in enumerate(rows,2):
            fields=dict(zip(HEADERS,item['values']))
            for h,field in header_map.items():
                value=validate_xlsx([fields[field]])[0]; cell=ws.cell(r,index[h]+1); cell.value=value
                if isinstance(value,str):
                    cell.data_type='s'
                    if value.startswith(('http://','https://')) and not re.search(r'\s',value): cell.hyperlink=value
            # Checkbox column state matches the approved source model (FALSE in A2:A{end_row}).
            ws.cell(r,1).value=False
        # Preserve FALSE in remaining checkbox rows A2:A{end_row}.
        for r in range(len(rows)+2, end_row+1):
            ws.cell(r,1).value=False
        # Hidden evidence tab is one column (template 100x1): single JSON per row.
        aux=wb['Evidências e dados internos']
        if aux.max_column>1: raise ValueError('Aba oculta do modelo deve ter 1 coluna')
        erows=evidence_rows_from_rows(rows)
        for i,line in enumerate(erows,1):
            cell=aux.cell(i,1); cell.value=line; cell.data_type='s'
        # Preserve existing conditional formatting rules on Status; extend range if >100 rows or add only if absent.
        from openpyxl.formatting.rule import CellIsRule
        status_col=index.get('Status')
        if status_col is not None:
            from openpyxl.utils import get_column_letter
            col=get_column_letter(status_col+1)
            existing_status_cfs=[cf for cf in ws.conditional_formatting if f'{col}2' in str(cf.sqref)]
            if existing_status_cfs:
                if end_row>100:
                    saved_rules=[(str(cf.sqref),list(cf.rules)) for cf in existing_status_cfs]
                    for old_sqref,_ in saved_rules:
                        del ws.conditional_formatting[old_sqref]
                    for _,rules in saved_rules:
                        for rule in rules:
                            ws.conditional_formatting.add(f'{col}2:{col}{end_row}',rule)
            else:
                for value,color in (('Qualificado','D9EAD3'),('Não qualificado','F4CCCC'),('Em revisão','FFF2CC')):
                    ws.conditional_formatting.add(f'{col}2:{col}{end_row}',CellIsRule(operator='equal',formula=['"'+value+'"'],fill=PatternFill('solid',fgColor=color)))
        output = io.BytesIO()
        wb.save(output)
        restored = _restore_alignments(template, wb, output)
        with Path(path).open('xb') as destination: destination.write(restored)
        return
    wb=Workbook(); ws=wb.active; ws.title='Leads'; ws.append(validate_xlsx(HEADERS))
    for item in rows:
        ws.append(validate_xlsx(item['values']))
        for c in ws[ws.max_row]:
            if isinstance(c.value,str): c.data_type='s'
        for idx in (9,10,11,12,13,24):
            c=ws.cell(ws.max_row,idx); match=LINK.match(c.value or '')
            if match and match.group().startswith(('http://','https://')): c.hyperlink=match.group().rstrip('.,;')
    for c in ws[1]: c.font=Font(bold=True,color='FFFFFF'); c.fill=PatternFill('solid',fgColor='264F62')
    for n in range(1,ws.max_row+1): ws.row_dimensions[n].height=24
    ws.freeze_panes='B2'; ws.auto_filter.ref=ws.dimensions
    dv=DataValidation(type='list',formula1='"Qualificado,Não qualificado,Em revisão"'); ws.add_data_validation(dv); dv.add('T2:T'+str(max(2,ws.max_row)))
    # Only create the hidden auxiliary sheet - no Links or Evidências LYDS
    headers,data=auxiliary_rows(rows); _append_table(wb,'Evidências e dados internos',headers,data,validate_xlsx,'Evidências e dados internos').sheet_state='hidden'
    # Apply after every sheet is populated, including future auxiliary sheets.
    # Force text type instead of adding an apostrophe, preserving exact values.
    for sheet in wb:
        for row in sheet.iter_rows():
            for cell in row:
                if isinstance(cell.value,str): cell.data_type='s'
    with Path(path).open('xb') as output: wb.save(output)

def projection_json(rows, config, workspace_target=None, sheet_id=1001, hidden_sheet_id=1002):
    """Data only: the caller copies the approved template natively and writes
    only authorized values; never recreate layout or add sheets."""
    label=MODE_LABELS.get(config.get('mode'),'Pesquisa Completa')
    title='LYDS | Lista individual | '+label
    list_name=config.get('list_name') if isinstance(config.get('list_name'),str) else None
    if list_name and list_name.strip():
        title+=' | '+_sanitize_hidden_text(list_name.strip())
    title=title.replace('Prospecção','Pesquisa Completa').replace('Prospec Completa','Pesquisa Completa')
    target_rows=max(100,len(rows)+1)
    hidden_target_rows=max(100,len(evidence_rows_from_rows(rows)))
    row_extension=lyds_sheets_templates.build_extend_rows_payload(
        'lista',
        sheet_id=sheet_id,
        current_rows=100,
        target_rows=target_rows,
        hidden_sheet_id=hidden_sheet_id,
        hidden_current_rows=100,
        hidden_target_rows=hidden_target_rows,
    )
    payload={'schema':'lyds-commercial-projection','schema_version':'1.0',
            'mode':config['mode'],'language':config['language'],
            'recommended_title':title,
            'template_strategy':'native_template_copy_only',
            'instructions':'Para Google Sheets (padrão), crie os templates nativos na conta Google do usuário com `lyds-templates` e registre seus IDs fora do pacote com `lyds-workspace` (armazenamento privado 0600). Use cópia nativa (Drive files.copy) para cada nova lista e preencha exclusivamente valores autorizados sem recriar layout. Se a lista exceder 99 leads (linha 100), aplique `row_extension` (`lyds-templates --target extend-lista`) antes de gravar para estender grade, formatação, checkboxes, validações, formatação condicional e filtro. Preservar abas, dimensões Leads 100x26 (ou estendidas) e oculta 100x1, checkbox BOOLEAN A2:A100+, validação M2:M100+ e wrapStrategy CLIP no Google; sem "a confirmar", travessões, tags de evidência/estado (incluindo (S\\d+...), (S\\d+, parcial), (LinkedIn confirmado como...), (confirmado como...), (parcial), (fonte)) ou quebras de linha em células visíveis. Sem propriedade preservável, parar e informar bloqueio.',
            'known_limitations':[
                'A criação nativa via Google Sheets API v4 (`lyds-templates`) inclui `dropdownStyle` e `customUiMode` nas validações `ONE_OF_LIST`; já na conversão/exportação XLSX, cores nativas de chips não sobrevivem e a coloração de status depende da formatação condicional.',
                'Skin visual do checkbox BOOLEAN, renderização de fonte/overflow em pixels e aparência final no Excel desktop ou UI autenticada do Google Sheets não são observáveis pela API e permanecem sem verificação visual automatizada.'
            ],
            'row_extension':row_extension,
            'records':[{'organization_id':row['organization_id'],
                        'fields':dict(zip(HEADERS,row['values'])),
                        'links':{HEADERS[col]:[{'text':match.group().rstrip('.,;'),'uri':link_uri(match.group().rstrip('.,;'),col==7,config.get('country_code'))} for match in LINK.finditer(str(row['values'][col] or ''))] for col in (5,6,7,8,9,12,13,24,25,26,27)},
                        'evidence':{'research_record':_sanitize_hidden_obj(row['research_record']),
                                    'source_ids':row['source_ids'],
                                    'source_details':_sanitize_hidden_obj(row['source_details']),
                                    'identity_checks':row['identity_checks'],
                                    'input_records':_sanitize_hidden_obj(row['input_records']),
                                    'input_origin':row['input_origin'],
                                    'visible_hidden_notes':row.get('visible_hidden_notes',[])}}
                       for row in rows]}
    if workspace_target is not None:
        payload['workspace_target']=workspace_target
    return payload

def main():
    p=argparse.ArgumentParser(); p.add_argument('--research',required=True); p.add_argument('--config',required=True); p.add_argument('--output',required=True); p.add_argument('--format',choices=['csv','xlsx','sheets'],required=True); p.add_argument('--sheet-id',type=int,default=1001); p.add_argument('--hidden-sheet-id',type=int,default=1002); p.add_argument('--insights'); p.add_argument('--complement'); p.add_argument('--xlsx'); p.add_argument('--sheet'); p.add_argument('--mapping'); p.add_argument('--original-dir'); p.add_argument('--template'); p.add_argument('--header-map'); p.add_argument('--workspace-config'); p.add_argument('--year'); p.add_argument('--month'); a=p.parse_args()
    try:
        doc=json.loads(Path(a.research).read_text()); config=json.loads(Path(a.config).read_text())
        if a.xlsx and not all((a.sheet,a.mapping,a.original_dir)): raise ValueError('XLSX exige aba, mapeamento e diretório de originais')
        if not a.xlsx and any((a.sheet,a.mapping,a.original_dir)): raise ValueError('Informe XLSX junto com aba, mapeamento e diretório')
        if a.header_map and not a.template: raise ValueError('Informe --template e --header-map juntos')
        if a.template and a.format!='xlsx': raise ValueError('Modelo XLSX exige --format xlsx')
        if a.workspace_config and a.format!='sheets': raise ValueError('--workspace-config exige --format sheets')
        if config.get('mode') in ('pre-qualificacao','enriquecimento') and not a.xlsx and config.get('input_scope')!='research_is_list': raise ValueError('Lista existente exige XLSX ou declaração explícita research_is_list')
        workspace_target=None
        if a.workspace_config:
            if not a.year or not a.month: raise ValueError('--workspace-config exige --year e --month para resolver o destino mensal')
            ws_path=lyds_workspace_config.resolve_config_path(a.workspace_config)
            ws_cfg,_=lyds_workspace_config.load_config(ws_path,allow_missing=False)
            resolved,needs=lyds_workspace_config.resolve_scope(ws_cfg,year=a.year,month=a.month)
            if needs:
                print(json.dumps({'ok':False,'error':'Configuração privada do Google Workspace incompleta','needs_setup':needs},ensure_ascii=False))
                return 2
            workspace_target={'config_path':str(ws_path),'resolved':resolved}
        imported=lyds_b2b.import_workbook(a.xlsx,a.sheet,json.loads(Path(a.mapping).read_text()),a.original_dir) if a.xlsx else None
        rows=build(doc,config,imported,json.loads(Path(a.insights).read_text(encoding='utf-8')) if a.insights else None,json.loads(Path(a.complement).read_text(encoding='utf-8')) if a.complement else None)
        if not rows: raise ValueError('Lista vazia')
        if a.format=='csv': write_csv(a.output,rows)
        elif a.format=='xlsx':
            if a.template: tpl,hmap=resolve_template(a.template,a.header_map)
            else:
                preset='pesquisa-completa' if config.get('mode')=='pesquisa-completa' else 'enriquecimento'
                tpl,hmap=resolve_template(preset,None)
            write_xlsx(a.output,rows,config.get('country_code'),tpl,hmap)
        else:
            with Path(a.output).open('x',encoding='utf-8') as f: json.dump(projection_json(rows,config,workspace_target=workspace_target,sheet_id=a.sheet_id,hidden_sheet_id=a.hidden_sheet_id),f,ensure_ascii=False,indent=2)
        print(json.dumps({'ok':True,'mode':config['mode'],'organizations':len(rows)})); return 0
    except (OSError,ValueError,KeyError,TypeError,ImportError) as e: print(json.dumps({'ok':False,'error':str(e)},ensure_ascii=False)); return 2
if __name__=='__main__': sys.exit(main())
