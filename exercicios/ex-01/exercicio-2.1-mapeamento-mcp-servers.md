# Exercício 2.1 — Configuração de MCP Servers para o Projeto NovaTech

## 1. Mapeamento de MCP Servers

O projeto precisa de acesso a cinco serviços distintos: repositório de código, base vetorial de documentos, modelo de geração, board de tarefas e documentação de negócio. A tabela abaixo mapeia cada necessidade para um MCP server, indicando o que expõe, quem consome e se existe como server público ou precisaria ser construído.

---

### 1.1 `filesystem` — Acesso ao repositório local

**Pacote:** `@modelcontextprotocol/server-filesystem` (reference server oficial)
**Status:** ✅ Existe como server público — roda localmente via `npx`, sem dependências externas

| # | Tools expostas | Quem consome |
|---|----------------|--------------|
| 1 | `read_file` — lê arquivo por caminho absoluto | Devs (Claude Code, Copilot), Tech Lead |
| 2 | `write_file` — escreve ou cria arquivo | Devs (Claude Code, Copilot) |
| 3 | `list_directory` — lista conteúdo de diretório | Todos os papéis |
| 4 | `search_files` — busca por nome/glob nos caminhos configurados | Devs, QA |
| 5 | `move_file` — renomeia ou move arquivo | Devs |

**Resources expostos:** Árvore de diretórios e conteúdo dos arquivos dentro dos caminhos configurados.

**Configuração de escopo (least privilege):**
- Instância `filesystem-code`: `./src`, `./tests`, `./specs`, `./skills`, `./prompts` — leitura e escrita para desenvolvimento.
- Instância `filesystem-docs`: `./docs/novatech/`, `./data/retrieval-corpus/` — **somente leitura** para documentação de negócio (substitui Confluence nesta fase).

**Substitui (nesta fase):** GitHub (acesso local ao repositório) + Confluence da NovaTech (docs de negócio como arquivos locais do Anexo A/B).

---

### 1.2 `git` — Histórico e controle de versão

**Pacote:** `mcp-server-git` (reference server oficial)
**Status:** ✅ Existe como server público — roda via `uvx`, sem conta externa necessária

| # | Tools expostas | Quem consome |
|---|----------------|--------------|
| 1 | `git_status` — estado atual da working tree | Devs, Tech Lead |
| 2 | `git_diff` — diferenças entre commits/branches | Devs, Tech Lead (code review) |
| 3 | `git_log` — histórico de commits | Todos |
| 4 | `git_show` — conteúdo de um commit específico | Devs |
| 5 | `git_branch` — lista e cria branches | Devs |

**Resources expostos:** Histórico de commits, branches, tags.

**Permissões mínimas:** Read-only para os demais papéis; escrita (`git_commit`, `git_branch`) restrita a devs. O server deve apontar apenas para o repositório local (`.`), nunca para remoto.

**Substitui:** GitHub (histórico, diffs para revisão de código) — sem push nem autenticação nesta fase.

---

### 1.3 `memory` — Glossário e decisões persistentes

**Pacote:** `@modelcontextprotocol/server-memory` (reference server oficial)
**Status:** ✅ Existe como server público — grafo de conhecimento local (sem nuvem)

| # | Tools expostas | Quem consome |
|---|----------------|--------------|
| 1 | `create_entities` — adiciona entidades ao grafo (ex: termos do domínio) | Tech Lead, Devs |
| 2 | `create_relations` — relaciona entidades | Tech Lead |
| 3 | `search_nodes` — busca semântica no grafo | Todos (leitura) |
| 4 | `add_observations` — enriquece entidade com novas informações | Devs, QA |
| 5 | `open_nodes` — lê nós específicos | Todos |

**Resources expostos:** Grafo de conhecimento com linguagem ubíqua do domínio, decisões do AGENTS.md, ADRs resumidos.

**Uso típico:** Agente consulta `search_nodes("bounded context")` antes de gerar código; Dev persiste "CT-e = Conhecimento de Transporte Eletrônico" para evitar que agentes usem termos errados.

---

### 1.4 `azure-ai-search` — Base vetorial de documentos (custom)

**Status:** ❌ Não existe server público oficial — **precisa ser construído** pela equipe

**Justificativa:** O Azure AI Search tem uma API REST própria (autenticação por API key + endpoint), e nenhum reference server do protocolo MCP cobre essa integração. É necessário um server custom em TypeScript usando o SDK `@modelcontextprotocol/sdk`.

| # | Tools expostas | Quem consome |
|---|----------------|--------------|
| 1 | `search_documents(query, top_k)` — busca semântica/híbrida no índice | Devs (testes de queries), QA (validação de recall) |
| 2 | `get_document(id)` — recupera chunk por ID | Devs |
| 3 | `list_index_stats` — estatísticas do índice (total de docs, tamanho) | Tech Lead, DM |

**Resources expostos:** Esquema do índice, campos disponíveis (id, content, source_document, vigency_date).

**Permissões mínimas:** API key com escopo `Search Index Data Reader` apenas — sem permissão de escrita no índice pelo agente. O server **não deve expor** a connection string completa; deve ler de variável de ambiente `AZURE_SEARCH_API_KEY`.

---

### 1.5 `azure-devops` — Boards e tracking de tarefas

**Status:** ⚠️ Existe server comunitário (`mcp-server-azure-devops`) — **não oficial**, requer avaliação antes de adotar em produção

| # | Tools expostas | Quem consome |
|---|----------------|--------------|
| 1 | `list_work_items(sprint)` — lista work items da sprint | DM, Tech Lead |
| 2 | `create_work_item(type, title, description)` — cria task/bug/user story | Devs, QA |
| 3 | `update_work_item(id, status)` — atualiza estado | Devs, QA |
| 4 | `list_iterations` — lista sprints disponíveis | Todos |

**Resources expostos:** Board da sprint atual, backlog, capacidade do time.

**Permissões mínimas:** PAT (Personal Access Token) com escopo `Work Items: Read & Write` apenas — sem acesso a pipelines, repositórios ou configurações de projeto pelo mesmo token.

---

### 1.6 Resumo: mapa de serviços × MCP servers

| Serviço original | MCP server | Tipo | Status |
|---|---|---|---|
| GitHub (`db1/novatech-assistant`) | `filesystem` + `git` | Reference server | ✅ Público |
| Confluence NovaTech (docs negócio) | `filesystem-docs` (read-only) | Reference server | ✅ Público |
| Azure AI Search | `azure-ai-search` | Custom | ❌ A construir |
| Azure OpenAI | *(sem MCP nesta fase — chamado direto pelo código)* | — | — |
| Azure DevOps | `azure-devops` | Comunitário | ⚠️ Avaliar |
| Linguagem ubíqua / decisões | `memory` | Reference server | ✅ Público |

**Nota sobre Azure OpenAI:** O modelo não precisa de MCP para ser consumido — ele é chamado pelo próprio código da aplicação (serviço `completion.ts`). Um agente de IA que usa o endpoint do projeto já tem acesso indireto via tool. Um MCP server de OpenAI faria sentido apenas para cenários de comparação de modelos ou geração de embeddings ad-hoc por agentes de desenvolvimento, o que não é prioritário nesta fase.

---

## 2. Arquivo de Configuração (`.mcp/mcp.json`)

> Gerado com apoio do GitHub Copilot, partindo do exemplo mínimo do Anexo C e adaptando os escopos por princípio de least privilege.

Ver arquivo: [`mcp.json`](./mcp.json)

---

## 3. Análise de Riscos de Segurança

### Risco 1 — Credenciais expostas no arquivo de configuração MCP

**Descrição:** O arquivo `.mcp/mcp.json` pode ser editado por um dev para incluir diretamente valores de variáveis sensíveis (API keys do Azure, PATs do Azure DevOps) como argumentos ou variáveis de ambiente inline. Se esse arquivo for commitado no repositório, as credenciais ficam expostas no histórico do Git — inclusive após remoção posterior, pois o histórico persiste.

**Vetor concreto:** Um desenvolvedor configura o MCP server do Azure DevOps adicionando `"AZURE_DEVOPS_TOKEN": "ghp_xxxx"` diretamente no JSON para testar localmente. Commita junto com outras mudanças sem perceber.

**Impacto:** Comprometimento do PAT permite que um atacante leia/escreva work items, acesse backlog do projeto e possivelmente faça pivoting para pipelines de CI/CD se o token tiver escopos excessivos.

**Mitigações:**
- Adicionar `.mcp/mcp.json` ao `.gitignore` e commitar apenas um `.mcp/mcp.json.example` sem valores reais.
- Usar variáveis de ambiente referenciadas (`"env": { "AZURE_DEVOPS_TOKEN": "${AZURE_DEVOPS_TOKEN}" }`), nunca valores literais.
- Configurar secret scanning no repositório (GitHub Advanced Security ou equivalente) para bloquear commits com padrões de API key.
- Documentar no AGENTS.md: "nunca inclua credenciais em `.mcp/mcp.json`".

---

### Risco 2 — Vazamento de documentação sensível da NovaTech via modelo cloud

**Descrição:** O MCP server `filesystem-docs` expõe `./docs/novatech/` — que contém documentos da NovaTech com informações sobre SLAs contratuais, política de devoluções, tabelas de frete e possivelmente dados de clientes. Quando um agente local (Claude Code ou Copilot) usa esse server para responder a uma pergunta do desenvolvedor, os chunks relevantes são enviados ao modelo cloud (Anthropic API ou Azure OpenAI). Isso ocorre sem que o dev necessariamente perceba que está transmitindo conteúdo classificado.

**Vetor concreto:** Um dev pede ao Claude Code: *"explique como funciona o cálculo de frete especial para o Norte"*. O agente usa `read_file` no `filesystem-docs` para obter o conteúdo do PROC-042-v2 (com multiplicadores regionais e regras contratuais) e envia esse conteúdo junto com o prompt para a API cloud da Anthropic — fora do perímetro de segurança da NovaTech.

**Impacto:** Violação contratual de confidencialidade com o cliente NovaTech; potencial infração de LGPD se os documentos contiverem dados pessoais de usuários finais; risco reputacional para a DB1.

**Mitigações:**
- Classificar os documentos em `./docs/novatech/` com metadados de confidencialidade antes de ligar o MCP server.
- Restringir o `filesystem-docs` a ser acessível apenas por agentes que rodam on-premises ou via Azure OpenAI (dentro do perímetro do cliente), nunca via API cloud pública.
- Adicionar no AGENTS.md uma guardrail explícita: *"Não envie conteúdo de `./docs/novatech/` a modelos fora do perímetro Azure da NovaTech."*
- Avaliar se a necessidade de consultar esses docs via agente é real nesta fase — se for apenas referência para o dev, um README com links é suficiente e não acopla o agente à documentação sensível.

---

### Risco 3 (bônus) — Filesystem MCP sem escopo restrito permite leitura de secrets locais

**Descrição:** Se o MCP server `filesystem` for configurado apontando para a raiz do repositório (`.`) em vez de subdiretórios específicos, um agente pode ler arquivos como `.env`, `.env.local`, `infra/parameters/dev.bicepparam` (que pode conter connection strings de staging) ou `~/.azure/credentials`.

**Mitigação:** Configurar `filesystem` sempre com caminhos explícitos e restritos (`./src`, `./specs`, `./skills`), nunca com `.` ou `./` sozinhos. Validar a configuração em code review antes de merge.
