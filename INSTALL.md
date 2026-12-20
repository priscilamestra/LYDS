# LYDS: instalação e uso

Pacote da skill de pesquisa comercial B2B: pré-qualificação, enriquecimento e pesquisa completa com evidências, entrega em Google Sheets (padrão) e CSV/XLSX (alternativas).

## Conteúdo

```text
lyds-commercial-research/
  SKILL.md                 instruções da skill
  INSTALL.md               este arquivo
  LICENSE                  licença PolyForm Noncommercial 1.0.0
  pyproject.toml           instalação da CLI
  scripts/                 processador local (lyds, lyds-commercial, lyds-templates, lyds-workspace, lyds-integrated, lyds-b2b, lyds-fetch)
  references/              cobertura de campos e playbook de pesquisa nativa
  templates/               specs Google Sheets API v4 + schema workspace + modelos oficiais XLSX + mapas de cabeçalho
```

## Requisitos

- Python 3.10 ou superior.
- `openpyxl` 3.1.x, usado só para ler e gravar XLSX. Instale com `python -m pip install "openpyxl>=3.1,<4"` se ainda não existir no ambiente. Os geradores `lyds-templates` e `lyds-workspace` usam apenas a biblioteca padrão do Python (zero dependências externas).
- Nada de servidor dedicado, banco de dados ou infraestrutura própria. Não é preciso rede para exportar: a pesquisa é feita pelo agente com as ferramentas dele.

## Opção 1: rodar direto da pasta extraída

```sh
cd /caminho/lyds-commercial-research
python scripts/lyds_commercial_view.py --research pesquisa.json --config config.json \
  --format xlsx --output leads.xlsx --template enriquecimento
```

O nome `pre-qualificacao`, `enriquecimento` ou `pesquisa-completa` resolve para `templates/lista-individual.xlsx` (fallback `templates/template-oficial-portatil.xlsx`) e para o mapa de cabeçalho correspondente (`templates/header-map-enriquecimento.json` ou `templates/header-map-pesquisa-completa.json`). Sem `--template`, o XLSX usa automaticamente o modelo da modalidade quando os templates empacotados são encontrados (pasta da skill ou do projeto); se eles não forem encontrados, o comando informa erro.

Para planejar/configurar o Google Workspace privado (fora do pacote, padrão `~/.config/lyds/workspace.json` ou `$LYDS_WORKSPACE_CONFIG`, modo `0600` em sistemas POSIX; no Windows, configure as ACLs), gerar os payloads Google Sheets API v4 dos dois templates nativos e estender linhas preservando validações e formatação:

```sh
python scripts/lyds_workspace_config.py plan --year 2027
python scripts/lyds_sheets_templates.py --target central --output central-payload.json
python scripts/lyds_sheets_templates.py --target lista --output lista-payload.json
python scripts/lyds_sheets_templates.py --target extend-central --sheet-id 1001 --current-rows 999 --target-rows 1050 --output extend-central.json
python scripts/lyds_sheets_templates.py --target extend-lista --sheet-id 1001 --current-rows 100 --target-rows 150 --hidden-sheet-id 1002 --hidden-current-rows 100 --hidden-target-rows 160 --output extend-lista.json
python scripts/lyds_sheets_templates.py --target folders --year 2027 --output folders-blueprint.json
```

## Opção 2: instalar a CLI

```sh
python -m pip install /caminho/lyds-commercial-research
lyds-commercial --help
lyds-templates --help
lyds-workspace --help
lyds --help
```

Para instalar em pasta isolada e sem rede, como em ambientes restritos:

```sh
python -m pip install --no-index --no-deps --no-build-isolation --target /tmp/lyds-installed /caminho/lyds-commercial-research
PYTHONPATH=/tmp/lyds-installed /tmp/lyds-installed/bin/lyds-commercial --help
PYTHONPATH=/tmp/lyds-installed /tmp/lyds-installed/bin/lyds-templates --help
PYTHONPATH=/tmp/lyds-installed /tmp/lyds-installed/bin/lyds-workspace --help
PYTHONPATH=/tmp/lyds-installed /tmp/lyds-installed/bin/lyds --help
```

Com `--target`, os templates e especificações são instalados na pasta de destino; também é possível informar caminhos explícitos:

```sh
lyds-commercial --research pesquisa.json --config config.json --format xlsx --output leads.xlsx \
  --template /caminho/lyds-commercial-research/templates/lista-individual.xlsx \
  --header-map /caminho/lyds-commercial-research/templates/header-map-enriquecimento.json
```

## Opção 3: instalar como skill do agente

Copie a pasta `lyds-commercial-research` inteira, com `templates/`, para o diretório de skills do agente:

- Claude Code: `~/.claude/skills/lyds-commercial-research/` (pessoal) ou `.claude/skills/lyds-commercial-research/` (projeto).
- Codex: `~/.agents/skills/lyds-commercial-research/`; instalações antigas também leem `~/.codex/skills/lyds-commercial-research/`.
- Outros agentes compatíveis com Agent Skills: siga o procedimento documentado do aplicativo hospedeiro para importar a pasta da skill.

Reinicie a sessão do agente depois de copiar. A skill é descoberta pela `description` do `SKILL.md` e carregada quando o pedido for de qualificar, enriquecer ou prospectar lista B2B.

## Opção 4: instalar como plugin

O pacote de distribuição traz dois manifestos oficiais sobre a mesma pasta `skills/lyds-commercial-research/`, que permanece a fonte única:

- `claude-plugin/`: plugin do Claude Code, com `.claude-plugin/plugin.json` e `skills/`.
- `plugin/`: pacote portátil Agent Plugins/Codex, com `plugin.json` na raiz e `skills/`.

Claude Code, a partir da pasta do plugin:

```sh
claude --plugin-dir /caminho/lyds-plugin-claude
```

Codex/ChatGPT, copiando o pacote portátil para o diretório de plugins:

```sh
mkdir -p ~/.codex/plugins
cp -R /caminho/lyds-plugin ~/.codex/plugins/lyds-commercial-research
```

Registre o plugin no marketplace local (`~/.agents/plugins/marketplace.json`) conforme a documentação da sua instalação. A skill isolada continua disponível em `~/.agents/skills/lyds-commercial-research/`. A compatibilidade depende do suporte do aplicativo hospedeiro. Nenhum dos dois formatos exige servidor, conta paga ou serviço externo.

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

A Central é anual e contém 12 abas mensais (`Janeiro` a `Dezembro`); as listas individuais são organizadas por ano e mês. O status geral da Central permanece sob controle manual do usuário. Nenhuma data, ID, e-mail ou caminho particular é fixado no pacote distribuído.

## Entrega e configuração privada do Google Workspace

Para uma nova lista, busque a pasta do mês pelo nome exato entre os filhos diretos da pasta anual, com tipo pasta e fora da lixeira. Se houver exatamente uma, confira parent e acesso; se a busca bem-sucedida retornar nenhuma, crie-a com permissão e confirme o resultado. Se houver ambiguidade, falha de busca, acesso negado, recurso registrado ausente ou parent incorreto, pare e informe o bloqueio. Reconcilie uma criação incerta antes de tentar novamente. Não use a pasta anual como alternativa.

Registre o ID com `lyds-workspace set --year <ano> --month <mês> --month-folder-id <id>`, releia e execute o plano novamente. Após copiar o template, confirme o parent e preencha a lista. `register-list` registra apenas a configuração local; também registre ID, título/link, quantidade e modalidade na aba mensal da Central do mesmo ano, verificando antes se já existe e conferindo o resultado. O Status geral continua manual. Se alguma etapa falhar, informe o resultado parcial e reconcilie antes de repetir. Listas anteriores permanecem em suas pastas atuais. O planejador não acessa o Google; a integração autorizada executa e verifica as operações.

- **Configuração privada fora do pacote (`lyds-workspace`):** armazene os IDs de pastas, templates, Central anual e listas da sua conta Google em `~/.config/lyds/workspace.json` (ou `$LYDS_WORKSPACE_CONFIG`, permissão `0600` em sistemas POSIX; no Windows, configure as ACLs; referência de schema em `templates/workspace-config.example.json`). A CLI recusa gravar dentro da árvore de qualquer skill ou plugin.
  - **Primeira utilização:** `lyds-workspace plan` orienta reutilizar a pasta informada (`--root-folder-id`) ou criar a estrutura `Leads/`, criar os dois templates oficiais com `lyds-templates` e registrar os IDs com `lyds-workspace set`.
  - **Utilizações seguintes:** `lyds-workspace plan --year <ano> --month <mês>` planeja a reutilização dos IDs registrados. A integração do agente deve verificar acesso, unicidade e parent antes da cópia.
  - **Falta de acesso:** em erro de autenticação, permissão ou recurso ausente (`--access-status auth_required|access_denied|not_found`), o comando bloqueia criação de duplicatas (`do_not_duplicate: true`) e solicita autorização ou correção do destino ao usuário.
- **Google Sheets (padrão):** crie os dois templates nativos na conta Google autorizada do usuário com `lyds-templates` (schema oficial Google Sheets API v4 `create` + `batchUpdate`, padronizando as 12 abas mensais da Central em 1000 linhas), depois copie-os nativamente (`files.copy`) para cada nova lista ou Central anual. O comando `--format sheets` (com `--workspace-config` opcional para resolver IDs privados) produz o JSON de projeção por ID com evidências e inclui `row_extension` quando a lista excede 99 leads (linha 100); ao acrescentar linhas além da capacidade inicial (999 em `Dezembro` da Central exportada, 1000 nos demais meses ou 100 na Lista Individual), aplique `lyds-templates --target extend-central` ou `extend-lista` antes de gravar.
- **XLSX (alternativa):** usa automaticamente o modelo oficial sanitizado de 26 colunas (`templates/lista-individual.xlsx`) e estende automaticamente grade, estilos, checkboxes, validação, formatação condicional e filtro quando há mais de 99 leads; para forçar uma modalidade, use:

```sh
lyds-commercial --research pesquisa.json --config config.json --format xlsx \
  --output leads.xlsx --template pesquisa-completa
```

- **CSV (alternativa):** gera dois arquivos, o principal e `<saída>.evidencias.csv`; mantenha os dois juntos.

## Antes de usar

- Configure público/ICP, território, fontes permitidas, idioma e, se houver, oferta e critérios. Sem critérios não há qualificação; sem oferta a abordagem fica vazia.
- Não envie mensagens, não publique e não use fontes pagas, login ou contorno de restrições sem autorização.
- B2C identificável não é aceito pelo processador; exige governança e finalidade definidas.

## Limites conhecidos

- Decisores, cargos, contatos profissionais, diagnóstico, tecnologia, ICP, pontuação e justificativa não têm coluna 1:1 nos modelos oficiais; ficam na aba oculta `Evidências e dados internos` e na via Sheets. `Decisor 1..3`, `Cargo 1..3`, `Contato 1..3` são preenchidos nas colunas dedicadas da projeção quando há evidência confirmada.
- `Notas` é campo editável do usuário e não é sobrescrita.
- Os modelos oficiais não incluem abas `Links` ou `Evidências LYDS`; estas foram adicionadas sem autorização e foram eliminadas para manter fidelidade ao template.
- No Google Sheets, use os payloads de `lyds-templates` + cópia nativa (`files.copy`) para preservar `Leads` 100x26, `Evidências e dados internos` oculta 100x1, checkboxes `BOOLEAN` `FALSE` em `A2:A100`, validação `M2:M100` com `dropdownStyle`, formatação condicional e `wrapStrategy: CLIP`. Os valores visíveis não usam `a confirmar`, travessões, tags de evidência/estado (incluindo `(S\d+...)`, `(S\d+, parcial)`, `(LinkedIn confirmado como...)`, `(confirmado como...)`, `(parcial)`, `(fonte)`), quebras de linha ou CNPJ sujo; estado parcial e valores excedentes ficam na aba oculta em coluna única (um JSON por linha, com expansão de linhas conforme necessário).
- **Cores dos menus:** na criação nativa via `lyds-templates` (Google Sheets API v4), as validações `ONE_OF_LIST` incluem `dropdownStyle` e `customUiMode`, além das regras condicionais. Na conversão/exportação XLSX, cores nativas de chips não sobrevivem e a coloração de status depende da formatação condicional.
- **Integração:** os comandos geram planos e payloads; o agente deve executar as operações e verificar acesso com suas integrações autorizadas. O planejador não verifica permissões por conta própria.
- Compatibilidade com Excel desktop, Windows e macOS não foi testada; os testes usam openpyxl no Linux.

## Modelos oficiais locais em branco

- Especificações Google Sheets API v4 e schema privado: `templates/sheets-spec-central.json`, `templates/sheets-spec-lista.json` (usadas por `lyds-templates`, que padroniza as 12 abas mensais da Central com 1000 linhas) e `templates/workspace-config.example.json` (referência do arquivo privado `0600` gerenciado por `lyds-workspace`).
- Central (XLSX portátil): `templates/central-de-leads.xlsx`, SHA-256 `84c901e802bceb75dd371afc97b2af8a73fc0b3ac3d10652a8d955867794a65c`. Cópia fiel sanitizada com 12 abas mensais (`Janeiro`..`Dezembro`), colunas `A–F`: 1000 linhas em `Janeiro`–`Novembro` (`A2:A1000`, `E2:E1000`, `F2:F1000`, filtro `A1:Z1000`) e 999 linhas em `Dezembro` (`A2:A999`, `E2:E999`, `F2:F999`, filtro `A1:Z999`), checkboxes `FALSE`, validações em `E` e `F`, formatação condicional em `E`.
- Lista Individual (XLSX portátil): `templates/lista-individual.xlsx`, SHA-256 `25f582ad844a799076660be9c96f044c4f98c02e309f4fe319904a5de6bdd224`; `templates/template-oficial-portatil.xlsx` é um alias byte a byte idêntico. `Leads` 100x26 e `Evidências e dados internos` oculta 100x1; validação e formatação condicional em `M2:M100`, checkboxes `FALSE` em `A2:A100` (estendidos automaticamente quando há mais de 99 leads).

São cópias locais sanitizadas, sem dados pessoais, links externos, metadados de autoria, `docProps`, `person.xml`, VBA ou componentes ocultos particulares. A aba de evidências é intencionalmente oculta e vazia. Novos usuários podem usá-las sem depender de conta Google, infraestrutura ou planilhas de terceiros.

O XLSX original não possui atributo separado para a cor interna do checkbox. Preservam-se o estilo da célula, fundo `#EAD1DC` e fonte Arial/tema 1. A cor do checkbox depende do renderizador ou Google Sheets e não pode ser ajustada separadamente neste XLSX; aparência visual não verificada.
