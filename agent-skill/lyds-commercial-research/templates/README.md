# Modelos oficiais LYDS

Esta pasta reúne as especificações declarativas para criação nativa no Google Sheets (padrão) e os modelos portáteis XLSX (alternativa) do projeto LYDS.

## Criação nativa no Google Sheets (padrão)

Para reproduzir os dois templates oficiais diretamente na conta Google autorizada do usuário — sem reconstrução manual e sem depender de planilhas ou conta de terceiros — use o gerador em Python puro (stdlib, zero dependências extras) `scripts/lyds_sheets_templates.py` (CLI `lyds-templates`) com as especificações sanitizadas:

- `templates/sheets-spec-central.json`: Central de Leads anual padronizada na criação nativa com 12 abas mensais (`Janeiro`..`Dezembro`) de 1000 linhas (`A2:A1000`, `E2:E1000`, `F2:F1000`, filtro `A1:Z1000`), cabeçalhos `A–F` em `#4C1130`, checkboxes `BOOLEAN` `FALSE` com fundo `#EAD1DC`, dropdowns `ONE_OF_LIST` com `dropdownStyle` e `customUiMode` em `E` e `F`, formatação condicional em `E`, congelamento na linha 1 e `wrapStrategy: CLIP`.
- `templates/sheets-spec-lista.json`: Lista Individual (`Leads` 100x26 com cabeçalhos vinho/azul/lilás/salmão, checkboxes `BOOLEAN` `FALSE` em `A2:A100` com fundo `#EAD1DC`, dropdown `ONE_OF_LIST` com `dropdownStyle` e `customUiMode` em `M2:M100`, 3 regras condicionais em `M2:M100`, filtro `A1:Z100`, congelamento na linha 1, `wrapStrategy: CLIP`, e aba oculta `Evidências e dados internos` 100x1 congelada).
- `templates/workspace-config.example.json`: schema de referência sanitizado para a configuração privada local do Google Workspace gerenciada fora do pacote por `lyds-workspace` (`scripts/lyds_workspace_config.py`, padrão `~/.config/lyds/workspace.json` ou `$LYDS_WORKSPACE_CONFIG`, modo `0600`).

Exemplo de uso (criação nativa, extensão de linhas e configuração privada):

```sh
python scripts/lyds_workspace_config.py plan --year 2027
python scripts/lyds_sheets_templates.py --target central --output central-payload.json
python scripts/lyds_sheets_templates.py --target lista --output lista-payload.json
python scripts/lyds_sheets_templates.py --target extend-central --sheet-id 1001 --current-rows 999 --target-rows 1050 --output extend-central.json
python scripts/lyds_sheets_templates.py --target extend-lista --sheet-id 1001 --current-rows 100 --target-rows 150 --hidden-sheet-id 1002 --hidden-current-rows 100 --hidden-target-rows 160 --output extend-lista.json
python scripts/lyds_sheets_templates.py --target folders --year 2027 --output folders-blueprint.json
```

Os arquivos gerados seguem o schema oficial da Google Sheets API v4 (`create` + `batchUpdate`), compatível com clientes da API e integrações MCP de Sheets. Crie os templates na conta do usuário, persista seus IDs fora do pacote com `lyds-workspace set` e use cópia nativa (`files.copy`) para cada nova lista ou Central anual. Ao acrescentar linhas além da capacidade inicial (999 em `Dezembro` da Central exportada, 1000 nos demais meses ou 100 na Lista Individual), use `extend-central` / `extend-lista` para estender grade, formatação, checkboxes, validações, formatação condicional e filtro.

## Organização parametrizável de documentos (Google Drive)

```text
Leads/
  Central de Leads/
    <Ano>/                        # ex.: 2026 ou 2027
      Central de Leads - <Ano>    # planilha anual com 12 abas mensais
      <Mês>/                      # ex.: Janeiro/, Fevereiro/, ... conforme utilização
        Lista <Tema> - <MM>-<Ano>
  Templates/
    Template Central de Leads
    Template Lista Individual
```

A Central de Leads é anual (12 abas mensais) e o status geral de cada lista permanece sob controle manual do usuário. Nenhuma data, ID, e-mail ou caminho particular é fixado nos arquivos distribuídos.

## Modelos portáteis locais em branco (XLSX)

- Central: `templates/central-de-leads.xlsx`, SHA-256 `84c901e802bceb75dd371afc97b2af8a73fc0b3ac3d10652a8d955867794a65c`. Cópia fiel sanitizada com 12 abas mensais (`Janeiro`..`Dezembro`), colunas `A–F`: 1000 linhas em `Janeiro`–`Novembro` (`A2:A1000`, `E2:E1000`, `F2:F1000`, filtro `A1:Z1000`) e 999 linhas em `Dezembro` (`A2:A999`, `E2:E999`, `F2:F999`, filtro `A1:Z999`), checkboxes `FALSE`, validações em `E` e `F`, formatação condicional em `E`.
- Lista Individual: `templates/lista-individual.xlsx`, SHA-256 `25f582ad844a799076660be9c96f044c4f98c02e309f4fe319904a5de6bdd224`; `templates/template-oficial-portatil.xlsx` é uma cópia byte a byte idêntica mantida por compatibilidade. Contém `Leads` (100x26) e aba oculta `Evidências e dados internos` (100x1), validação `M2:M100`, formatação condicional `M2:M100` e checkboxes `FALSE` em `A2:A100` (estendidos automaticamente por `lyds-commercial --format xlsx` quando há mais de 99 leads).
- Mapas de cabeçalho: `templates/header-map-enriquecimento.json` (usado por `pre-qualificacao` e `enriquecimento`) e `templates/header-map-pesquisa-completa.json` (usado por `pesquisa-completa`).

São cópias locais sanitizadas, sem dados pessoais, links externos, metadados de autoria, `docProps`, `person.xml`, VBA ou componentes ocultos particulares. A aba de evidências é intencionalmente oculta e vazia.

Na conversão/exportação XLSX, cores nativas de chips não sobrevivem (a coloração de status é preservada via formatação condicional) e o XLSX não possui atributo separado para a cor interna do checkbox (preserva-se o estilo da célula com fundo `#EAD1DC`). A aparência visual final depende do aplicativo utilizado e não foi verificada em Excel desktop.
