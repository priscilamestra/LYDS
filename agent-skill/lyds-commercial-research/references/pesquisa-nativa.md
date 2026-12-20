# Pesquisa com as ferramentas nativas do agente

Este playbook cobre a etapa de descoberta e enriquecimento. O agente pesquisa com busca web, leitura de páginas, navegador autorizado e APIs públicas gratuitas; o processador local só projeta a pesquisa recebida. Nada aqui exige conta paga, credencial de terceiro, servidor ou instalação extra.

## Regras de evidência

1. Registre para cada campo: URL exata, data de acesso, tipo de fonte e escopo (organização, unidade, pessoa).
2. Aceite como confirmado apenas o que a própria fonte publica. Nome, cargo, canal e especialidade precisam aparecer na fonte vinculada.
3. Não derive um campo de outro por semelhança. Perfil de rede social não prova autoridade na filial; página institucional não prova contato individual.
4. `WhatsApp` só é registrado quando a página rotula explicitamente o número como WhatsApp ou usa link `wa.me`/`api.whatsapp.com` com o número.
5. A ausência após busca limitada vira `not_found` com o escopo pesquisado, nunca exclusão nem invenção.
6. Não infira dor, orçamento, intenção de compra, diagnóstico interno ou tecnologia a partir de aparência.
7. Deduplicate por domínio, endereço e telefone; unidades diferentes da mesma marca são organizações separadas.

## Transformar evidência em oportunidade e abordagem

- `Oportunidade` resume fatos específicos do negócio e do escopo da linha, com fonte registrada. Separe esse resumo da oferta do cliente; se não houver fato ou fonte suficiente, declare a lacuna em vez de preencher com uma hipótese.
- Na abordagem, conecte um sinal público a um ganho potencial específico e explique a capacidade ofertada como algo que pode ser apresentado ou demonstrado. Trate o ganho como possibilidade, nunca como promessa.
- Não atribua dor, interesse, demora no atendimento, abandono, carga da equipe, resultado, urgência ou métricas sem evidência direta. Um formulário, teste ou WhatsApp publicado não prova que alguém o usou nem que perdeu retorno; não prometa resposta imediata ou qualificação automática.
- Varie abertura, ganho, mecanismo e convite conforme cada negócio. A mensagem deve continuar específica se encaminhada pela recepção; sem decisor e canal direto confirmados, peça indicação de quem cuida do tema. Use CTA simples e de baixo atrito.
- Antes de entregar 2+ abordagens, execute auditoria determinística de repetição e arquive a saída antes/depois: 4-gramas compartilhados entre mensagens, aberturas, mecanismos e CTAs repetidos e padrões proibidos por lista; se duas mensagens compartilham a frase de mecanismo, reescreva ao menos uma (swap test). Texto aprovado pelo cliente é preservado literalmente e sinalizado como exceção; sem gancho ou oferta sustentados, deixe a abordagem vazia com motivo. A Oportunidade é factual e independe da oferta.
- Sem oferta documentada ou sinal que sustente um ganho crível, deixe a abordagem vazia e registre o motivo. Antes de escrever, faça backup integral; atualize apenas as células autorizadas e confira cada linha por readback. Nunca envie as mensagens.

## Fidelidade ao template e limpeza antes de entregar

- O template portátil aprovado é `templates/lista-individual.xlsx` (com alias idêntico `templates/template-oficial-portatil.xlsx`) para todas as modalidades (26 colunas; `Leads` visível, `Evidências e dados internos` oculta). Os presets `pre-qualificacao`, `enriquecimento` e `pesquisa-completa` usam esse template e seus respectivos mapas de cabeçalho. Central (`templates/central-de-leads.xlsx`, com 1000 linhas em `Janeiro`–`Novembro` e 999 em `Dezembro`) é registro separado e não é modelo de lista. Não use planilha reprovada como referência.
- **Google Sheets:** gerencie os IDs da conta do usuário fora do pacote com `lyds-workspace` (`scripts/lyds_workspace_config.py`, padrão `~/.config/lyds/workspace.json`, modo `0600`), gere os templates nativos com `lyds-templates` (`scripts/lyds_sheets_templates.py`, que padroniza as 12 abas da Central em 1000 linhas) e copie-os nativamente (`files.copy`) para cada nova lista; em planilhas existentes, preserve ID e links e nunca duplique documentos em falta de acesso. Mantenha dimensões `Leads` 100x26 e `Evidências e dados internos` oculta 100x1, ordem, cabeçalhos, estilos, larguras, alturas, filtro `$A$1:$Z$100`, congelamento A2, checkboxes `BOOLEAN` `FALSE` em `A2:A100`, validação `M2:M100` (com `dropdownStyle` e formatação condicional) e `wrapStrategy=CLIP` em toda a grade de `Leads`. Ao acrescentar linhas além do limite atual (999 em `Dezembro` da Central exportada, 1000 nos demais meses ou 100 na Lista Individual), aplique `lyds-templates --target extend-central` / `extend-lista` antes de preencher somente valores autorizados.
- **Nunca recrie layout por decisão própria** (cores, fontes, larguras, alturas, bordas, validações, filtros, abas). Se alguma propriedade visual/estrutural não puder ser preservada pela integração, pare antes de mutar a lista final e reporte o bloqueio com evidência.
- **Limpeza do visível:** sem `a confirmar`, travessões (`—`/`–`; usar hífen ASCII), `[confirmado; matriz]`, tags de evidência/estado, razão social junto ao CNPJ, quebras de linha ou duplicidades. CNPJ visível: apenas número formatado. Contato/rede parcial fica vazio no visível. Telefone/e-mail/URL múltiplos: primário em linha única no visível; demais na oculta. `Fontes` com URLs únicas separadas por `; `. Preserve o sentido de `Oportunidade`/`Abordagem` e a copy aprovada, removendo só travessão/quebra de linha.
- **Evidência:** aba oculta em coluna única expansível, um JSON por linha, preservando pesquisa, fontes, escopos, proveniência, entrada importada e tudo que saiu do visível; sem `a confirmar`/travessões (use `partial`/`nao_confirmado`). Amplie linhas conforme necessário; se exceder 32767 caracteres por célula, reporte bloqueio.
- **Títulos:** nomenclatura oficial (`Pré-qualificação`, `Enriquecimento`, `Pesquisa Completa`); nunca `Prospecção`/`Prospec Completa`/`prospeccao`.

## Fontes por plataforma

| Necessidade | Fonte nativa | Limite conhecido |
|---|---|---|
| Descobrir organizações | Busca web, sitemaps, diretórios setoriais, páginas oficiais | Diretório pode estar desatualizado; confirme na página da organização |
| Serviços e especialidades | Site oficial, páginas de serviço, Google Business Profile público | Não há garantia de que a página liste tudo |
| Endereço e telefone | Site oficial, rodapé, página de contato, GBP público | Telefone institucional não é contato pessoal |
| Redes sociais | Links publicados no site oficial; perfil público indexado | Login wall limita posts recentes; não contorne |
| LinkedIn | Página pública indexada da empresa/pessoa | Sem login, cobertura parcial; não automatize convites |
| Instagram | Perfil e posts públicos indexados, `site:instagram.com` | Login wall após poucos itens; sem API gratuita de descoberta |
| Facebook | Página pública indexada | Cobertura variável; sem Graph API sem conta/app |
| TikTok | Busca web e páginas públicas de tag/perfil | Anti-bot forte; cobertura baixa; opcional |
| Twitter/X | Busca web, Nitter/RSS quando disponível | Rate limit e login wall; cobertura parcial |
| Reddit | API oficial gratuita (OAuth) e páginas públicas | 60 req/min; histórico instável |
| Notícias e eventos | Busca web, RSS, releases oficiais | Data e contexto obrigatórios |

Para vagas, licitações, registros profissionais e dados abertos, use a fonte oficial correspondente (portal da transparência, conselho profissional, diário oficial) e cite o documento.

## Pesquisa progressiva de links públicos indexados

1. **Primeira passada (ampla):** busque por segmento + cidade/UF + termos genéricos; colete URLs oficiais (site, GBP, perfis públicos indexados).
2. **Segunda passada (focada):** para cada candidato, abra a página de serviços/equipe/contato; extraia especialidades, pessoas nomeadas, canais publicados.
3. **Terceira passada (complementar):** se campos críticos faltarem (decisor, telefone direto, WhatsApp), busque o nome da organização + "diretor", "gerente", "responsável", "contato" + cidade; busque o nome da pessoa em `site:linkedin.com` ou no site institucional; registre apenas o que a fonte publica.
4. **Pare quando:** todos os campos do modelo estiverem preenchidos ou confirmados como `not_found`/`partial` com busca documentada; não force mais passadas.

## Controle de concorrência e respeito aos limites das plataformas

- **Busca web:** uma consulta por vez por agente; não dispare buscas paralelas massivas no mesmo domínio.
- **Leitura de páginas:** limite a 2–3 páginas abertas simultaneamente do mesmo domínio; aguarde carregamento antes da próxima.
- **APIs públicas gratuitas (ex.: Reddit OAuth):** respeite o rate limit publicado (ex.: 60 req/min); implemente backoff exponencial automático.
- **Nitter/RSS, sitemaps:** trate como fontes leves; não faça polling agressivo.
- **Sinais de limite:** HTTP 429, `Retry-After`, mensagens de "rate limit", "too many requests", desafio de CAPTCHA, lentidão progressiva.
- **Ao detectar limite:** pare novas requisições para aquele domínio/API; aguarde o tempo indicado ou 60s se não houver `Retry-After`; registre a pausa e retome a fila pendente.

## Tratamento de erros 429 e estratégias alternativas

1. **Backoff exponencial:** 1s → 2s → 4s → 8s → 16s (máx. 60s) entre tentativas no mesmo endpoint.
2. **Troca de fonte:** se a busca web falhar consistentemente, tente Nitter/RSS para X, API oficial para Reddit, sitemap + busca no site para organização.
3. **Redução de escopo:** diminua termos da consulta, remova operadores avançados, busque apenas o domínio principal.
4. **Diferimento:** marque o campo como `partial` com "rate limited — retomar" e continue outros leads; não trave a pesquisa inteira.
5. **Registro:** documente no campo de evidência: URL tentada, código HTTP, horário, ação tomada (backoff, troca, diferimento).

## Estratégias alternativas de pesquisa de decisores

- **Sem LinkedIn direto:** use o site institucional (página "Equipe", "Liderança", "Sobre", "Governança", blog de liderança) e GBP (perguntas/respostas, posts do proprietário).
- **Busca por cargo + organização:** `"diretor" + "nome da empresa" + site:dominio.com` ou `"gerente" + "nome da empresa" + cidade`.
- **Fontes secundárias indexadas:** releases de imprensa, entrevistas, webinars, palestras, conselhos consultivos, associações setoriais, diários oficiais, licitações.
- **Validação obrigatória:** o nome + cargo + organização devem aparecer juntos na fonte citada; perfil de rede social sozinho não basta.
- **Se não houver fonte pública:** marque `not_found` com o escopo pesquisado (ex.: "decisor comercial — buscado em site oficial, GBP, notícias, associações"); não invente, não use contato genérico como decisor.

## Fluxo mínimo

1. Defina termos por segmento + cidade/UF e colete candidatos com URL oficial.
2. Confirme segmento, endereço e vínculo da unidade na fonte primária.
3. Abra a página de serviços/equipe e registre especialidades, pessoas e canais publicados.
4. Procure o mesmo nome em redes e diretórios apenas para completar campos ausentes, sempre com URL.
5. Marque cada campo como confirmado, parcial ou não encontrado; registre a busca feita.
6. Deduplicate e só então monte a pesquisa estruturada.
7. Não envie mensagem, não preencha formulário e não interaja com as organizações.

## Limites e proibições

- Não use login, cookie de sessão, conta paga, API key de terceiro, proxy residencial ou qualquer contorno de bloqueio.
- Não raspe áreas autenticadas nem contorne paywall/login wall; registre a lacuna.
- Não instale scraper ou dependência para "tentar melhorar" a coleta sem autorização explícita.
- Scrapling ou equivalente só entra como extra opcional autorizado para Instagram/TikTok quando o scraper simples falhar de forma consistente; nunca para contornar controle de acesso.
- Busca web não prova existência nem completude: sempre confirme na fonte citada.
- Quando a coleta automática for bloqueada, entregue o que foi comprovado e explique a lacuna; não complete por inferência.

## Protocolo obrigatório de execução e encerramento

Ao receber pedido em linguagem natural, determine modalidade, ICP, território, lista de entrada e campos permitidos; use as ferramentas de busca e leitura disponíveis no ambiente. Descubra skills especializadas aplicáveis no catálogo do agente, carregue e aplique as disponíveis conforme suas instruções, registrando nome, etapa e evidência de carregamento; se indisponíveis, registre a limitação e use as ferramentas nativas autorizadas. Não afirme que uma skill foi usada apenas por estar instalada.

Para cada organização, investigue identidade e unidade, serviços, equipe e liderança, contatos institucionais e profissionais, perfis e fontes alternativas. Para decisores, confirme nome, cargo, organização e escopo na fonte; vínculo societário não prova poder de compra. Para contatos, confirme o canal e seu titular na fonte; não atribua contato geral a uma pessoa nem prometa caixa ativa. Registre URL, data, estado, conflitos e tentativas. Perfil pessoal não é perfil empresarial.

Pré-qualificação termina após conferir cada registro contra critérios configurados e registrar conflitos e lacunas; enriquecimento após investigar cada campo permitido em fontes relevantes e documentar limites; pesquisa completa inclui ambas, descoberta por buscas e diretórios complementares, deduplicação e lista de candidatas excluídas com motivo. Para qualquer lacuna, registre consultas, fontes alternativas, escopo concluído ou motivo de interrupção. Cota atingida não comprova exaustão; ausência não prova inexistência. Se ferramenta ou fonte estiver indisponível, encerre como incompleto no escopo afetado, sem inventar.

Controle no ambiente que executa a coleta: respeite limites publicados e serialização por domínio; reutilize resultados públicos já obtidos quando atuais e adequados, preservando data e escopo. Em 429 respeite Retry-After e pause o domínio; sem prazo, aguarde ao menos 60 segundos e aplique backoff exponencial limitado. Em 403, 999, bloqueio de IP, login ou CAPTCHA, interrompa acesso à origem e use buscas indexadas, sites oficiais, fontes setoriais e registros públicos acessíveis; não troque IP, identidade ou credenciais para contornar restrições. Registre origem, horário, status e alternativa. Estas regras orientam o agente; ferramentas externas podem não expor controles de cache, frequência ou retentativa, e o processador LYDS não os implementa. Declare essa limitação em vez de afirmar execução automática.
