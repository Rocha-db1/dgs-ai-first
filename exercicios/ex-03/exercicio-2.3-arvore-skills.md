# Exercício 2.3 — Estratégia de Skills do Projeto NovaTech

## 1. Árvore de Skills (Foundation → Domain → Artifact)

```
skills/
│
├── foundation/                        ← convenções globais, base de tudo
│   ├── typescript-conventions.md      ★ skill raiz — todas as outras dependem desta
│   ├── error-handling.md
│   ├── logging-patterns.md
│   └── env-config.md
│
├── domain/                            ← padrões por camada da arquitetura
│   ├── azure-functions-endpoint.md
│   ├── azure-ai-search-integration.md
│   ├── testing-patterns.md
│   ├── react-components.md
│   └── adr-documentation.md
│
└── artifact/                          ← receitas de geração de artefatos completos
    ├── create-rag-endpoint.md
    ├── create-integration-test.md
    ├── create-react-card.md
    └── create-spec-sdd.md
```

> **★ Skill raiz:** `typescript-conventions` é a skill que todas as outras referenciam.
> Todo código gerado por Copilot ou Claude Code neste projeto parte das regras definidas ali.
> O SKILL.md desta skill está em [`typescript-conventions.md`](./typescript-conventions.md).

---

## 2. Mapeamento Detalhado: Criação, Consumo e Frequência

### FOUNDATION

---

#### `typescript-conventions`
**Descrição:** Convenções TypeScript do projeto — strict mode, nomenclatura, padrões de import, quando usar `type` vs `interface`, proibição de `any` e `enum`.

**Frases-ativação para agentes:**
- "gere código TypeScript para este projeto"
- "crie um novo arquivo TypeScript seguindo os padrões do projeto"
- "refatore este código para seguir os padrões TypeScript do projeto"

**Quem cria:** Tech Lead
**Quem consome:**

| Papel | Agente | Como usa |
|---|---|---|
| Dev Sênior | Copilot, Claude Code | Base para todo código gerado |
| Dev Pleno | Copilot | Referência ao gerar novos arquivos |
| QA | Claude Code | Verificar conformidade no code review |
| Tech Lead | Copilot | Template para code review checklist |

**Frequência:** Máxima — toda task que gera código ativa esta skill implicitamente.

---

#### `error-handling`
**Descrição:** Como erros são criados, tipados, propagados e logados no projeto. Define a hierarquia de custom errors, quando relançar vs engolir, e que informação expor ao caller vs ao log.

**Frases-ativação:**
- "adicione tratamento de erro a esta função"
- "como devo tratar a falha da chamada Azure?"
- "o endpoint precisa retornar 500 corretamente"

**Quem cria:** Dev Sênior (com revisão do Tech Lead)
**Quem consome:**

| Papel | Agente | Como usa |
|---|---|---|
| Dev Sênior | Copilot | Ao implementar services que chamam Azure |
| Dev Pleno | Copilot | Ao implementar handlers e componentes |
| QA | Claude Code | Ao escrever testes de cenários de falha |

**Frequência:** Alta — toda função que chama Azure OpenAI, Azure AI Search ou lê disco ativa esta skill.

---

#### `logging-patterns`
**Descrição:** Como usar o logger pino neste projeto: como obter instância, como criar child loggers com contexto de request, quais campos são obrigatórios em cada nível, e o que NÃO logar (dados do usuário, conteúdo de chunks sensíveis da NovaTech).

**Frases-ativação:**
- "adicione logs estruturados a esta função"
- "instrumente esta pipeline com logging"
- "o que devo logar neste serviço?"

**Quem cria:** Dev Sênior
**Quem consome:**

| Papel | Agente | Como usa |
|---|---|---|
| Dev Sênior | Copilot | Ao instrumentar services |
| Dev Pleno | Copilot | Ao adicionar logs em handlers |
| QA | Claude Code | Ao verificar que logs de teste não expõem dados reais |
| Delivery Manager | Claude | Ao definir dashboards de observabilidade |

**Frequência:** Alta — toda task que cria ou modifica um serviço.

---

#### `env-config`
**Descrição:** Como variáveis de ambiente são lidas, validadas e expostas no projeto. Define que toda config é validada com Zod no startup (fail-fast), nunca lida inline com `process.env.X as string`.

**Frases-ativação:**
- "leia a configuração de conexão do Azure"
- "adicione uma nova variável de ambiente"
- "como configuro o endpoint do Azure AI Search?"

**Quem cria:** Tech Lead
**Quem consome:**

| Papel | Agente | Como usa |
|---|---|---|
| Dev Sênior | Copilot | Ao criar novos serviços com conexões Azure |
| Dev Pleno | Copilot | Ao configurar componentes web com variáveis Vite |
| Tech Lead | Claude Code | Ao revisar PRs que adicionam novas variáveis |

**Frequência:** Média — ativada quando novos serviços ou integrações são criados.

---

### DOMAIN

---

#### `azure-functions-endpoint`
**Descrição:** Estrutura canônica de um HTTP trigger neste projeto: como registrar no `app.http`, estrutura do handler, validação de input com Zod, shape da resposta de erro 400/500, e como injetar o logger.

**Frases-ativação:**
- "crie um novo endpoint Azure Function"
- "implemente um HTTP trigger para"
- "adicione um novo endpoint na pasta functions/"

**Quem cria:** Dev Sênior
**Quem consome:**

| Papel | Agente | Como usa |
|---|---|---|
| Dev Sênior | Copilot | Ao criar novos endpoints (feedback, health) |
| Dev Pleno | Copilot | Ao implementar endpoints auxiliares |
| QA | Claude Code | Como referência para saber o que testar em cada endpoint |

**Frequência:** Alta — o projeto tem 4+ endpoints (query, feedback, health, ingestão trigger).

---

#### `azure-ai-search-integration`
**Descrição:** Como chamar o Azure AI Search neste projeto: cliente SDK, estrutura da query vetorial, mapeamento dos campos do índice para o tipo `Chunk`, tratamento de 0 resultados, e retry.

**Frases-ativação:**
- "integre com o Azure AI Search"
- "faça busca semântica/híbrida nos documentos"
- "implemente o serviço de busca"

**Quem cria:** Dev Sênior
**Quem consome:**

| Papel | Agente | Como usa |
|---|---|---|
| Dev Sênior | Copilot | Ao implementar `search.ts` e variações |
| QA | Claude Code | Ao criar mocks msw para o Azure AI Search |

**Frequência:** Média-alta — poucos pontos de integração, mas todos críticos.

---

#### `testing-patterns`
**Descrição:** Como escrever testes neste projeto: estrutura de arquivos por tipo (unit/integration/e2e), quando usar mocks vs fixtures, como configurar o msw para mockar Azure OpenAI e Azure AI Search, e o que NÃO mockar (lógica de negócio interna).

**Frases-ativação:**
- "escreva testes para esta função"
- "adicione testes de integração para este endpoint"
- "como devo mockar o Azure OpenAI nos testes?"

**Quem cria:** QA + Dev Sênior
**Quem consome:**

| Papel | Agente | Como usa |
|---|---|---|
| Dev Sênior | Copilot | Ao escrever testes de services |
| Dev Pleno | Copilot | Ao escrever testes de handlers e componentes |
| QA | Claude Code | Ao criar cenários de falha e testes e2e |

**Frequência:** Alta — toda task de implementação tem uma task de teste correspondente.

---

#### `react-components`
**Descrição:** Convenções de componentes React para o painel web: functional components com TypeScript, quando usar `useState` vs `useReducer`, estrutura de props tipadas, padrão de loading/error/data states, e organização de arquivos em `src/web/src/components/`.

**Frases-ativação:**
- "crie um componente React para"
- "implemente o painel web"
- "adicione um card de exibição de resposta"

**Quem cria:** Dev Pleno
**Quem consome:**

| Papel | Agente | Como usa |
|---|---|---|
| Dev Pleno | Copilot | Ao implementar toda a camada web |
| Product Specialist | Claude Design | Ao revisar mockups vs implementação |

**Frequência:** Média — concentrada na fase de desenvolvimento do painel web.

---

#### `adr-documentation`
**Descrição:** Formato e critérios de um ADR neste projeto: quando escrever, estrutura (Contexto → Decisão → Consequências → Alternativas), como referenciar outros ADRs, e quando uma mudança de decisão exige novo ADR vs atualização.

**Frases-ativação:**
- "documente esta decisão arquitetural"
- "escreva um ADR para"
- "precisamos registrar a decisão sobre"

**Quem cria:** Tech Lead
**Quem consome:**

| Papel | Agente | Como usa |
|---|---|---|
| Tech Lead | Claude (chat) | Ao escrever ADRs de novas decisões |
| Product Specialist | Claude (chat) | Ao revisar se a decisão está alinhada com requisitos |
| Delivery Manager | Claude Cowork | Ao comunicar decisões para stakeholders |
| QA | Claude Code | Ao verificar se a implementação segue o ADR |

**Frequência:** Baixa-média — ativada apenas para decisões arquiteturais relevantes.

---

### ARTIFACT

---

#### `create-rag-endpoint`
**Descrição:** Receita completa para criar um novo endpoint RAG neste projeto: combina `azure-functions-endpoint` + `azure-ai-search-integration` + prompt builder + completion service. Inclui o scaffolding de arquivos, a sequência da pipeline, e os critérios de aceite padrão.

**Frases-ativação:**
- "crie um endpoint RAG para"
- "implemente um endpoint que busca nos documentos e gera resposta"
- "adicione um novo endpoint no padrão do query endpoint"

**Quem cria:** Dev Sênior (com revisão do Tech Lead)
**Quem consome:**

| Papel | Agente | Como usa |
|---|---|---|
| Dev Sênior | Copilot, Claude Code | Ao criar variações do endpoint (ex: endpoint de feedback, endpoint de busca direta) |
| Dev Pleno | Copilot | Com supervisão do sênior |

**Frequência:** Média — 2-4 endpoints RAG ao longo do projeto.

---

#### `create-integration-test`
**Descrição:** Receita para criar um teste de integração de endpoint com msw: como configurar o servidor msw, quais cenários são obrigatórios (happy path, falha de embedding, busca vazia, payload inválido), e como usar os fixtures de `tests/fixtures/`.

**Frases-ativação:**
- "crie teste de integração para este endpoint"
- "adicione cobertura de integração"
- "escreva os testes de integração seguindo o padrão do projeto"

**Quem cria:** QA + Dev Pleno
**Quem consome:**

| Papel | Agente | Como usa |
|---|---|---|
| Dev Pleno | Copilot | Ao escrever testes de cada endpoint implementado |
| QA | Claude Code | Ao criar cenários de falha adicionais |
| Dev Sênior | Copilot | Ao revisar cobertura antes de merge |

**Frequência:** Alta — uma instância por endpoint (mínimo 4 ao longo do projeto).

---

#### `create-react-card`
**Descrição:** Receita para criar um componente de card no painel web: estrutura do card de resposta com `answer` + `sourceDocuments`, card de feedback (thumbs up/down), e integração com o hook de query.

**Frases-ativação:**
- "crie o card de resposta do assistente"
- "implemente o componente de exibição de resposta com fontes"
- "adicione o formulário de feedback"

**Quem cria:** Dev Pleno
**Quem consome:**

| Papel | Agente | Como usa |
|---|---|---|
| Dev Pleno | Copilot | Ao implementar toda a UI do painel |
| Product Specialist | Claude Design | Ao validar fidelidade ao mockup |

**Frequência:** Baixa — concentrada em sprint específica de desenvolvimento do painel.

---

#### `create-spec-sdd`
**Descrição:** Receita para criar os três artefatos SDD de um novo módulo: `requirements.md` (Product Specialist), `plan.md` (Tech Lead), e `tasks.md` (Dev). Inclui templates, perguntas-guia por papel, e critérios de qualidade de cada artefato.

**Frases-ativação:**
- "escreva o requirements.md para este módulo"
- "converta este requirements em um plan.md"
- "quebre este plan em tasks atômicas"

**Quem cria:** Product Specialist (requirements) + Tech Lead (plan) + Dev Sênior (tasks)
**Quem consome:**

| Papel | Agente | Como usa |
|---|---|---|
| Product Specialist | Claude Cowork | Ao escrever requirements de novos módulos |
| Tech Lead | Claude (chat) | Ao converter requirements em plan técnico |
| Dev Sênior / Pleno | Copilot, Claude Code | Ao decompor plan em tasks atômicas |
| QA | Claude Cowork | Ao extrair critérios de aceite dos requirements |
| Delivery Manager | Claude Cowork | Ao acompanhar status de specs por módulo |

**Frequência:** Média — 5 módulos no projeto, cada um passa por este ciclo.

---

## 3. Visão de time — quem cria vs. quem consome

| Skill | Cria | Consome |
|---|---|---|
| typescript-conventions | Tech Lead | Devs, QA |
| error-handling | Dev Sênior | Devs, QA |
| logging-patterns | Dev Sênior | Devs, QA, DM |
| env-config | Tech Lead | Devs |
| azure-functions-endpoint | Dev Sênior | Devs, QA |
| azure-ai-search-integration | Dev Sênior | Devs, QA |
| testing-patterns | QA + Dev Sênior | Devs, QA |
| react-components | Dev Pleno | Dev Pleno, PS |
| adr-documentation | Tech Lead | TL, PS, DM, QA |
| create-rag-endpoint | Dev Sênior + TL | Devs |
| create-integration-test | QA + Dev Pleno | Devs, QA |
| create-react-card | Dev Pleno | Dev Pleno, PS |
| create-spec-sdd | PS + TL + Dev Sênior | Todos os papéis |

> **Observação:** A skill `create-spec-sdd` é a única consumida por todos os papéis, incluindo Product Specialist e Delivery Manager — ela é o ponto de entrada do ciclo SDD para cada módulo.
> A skill `adr-documentation` é consumida pelo Delivery Manager e Product Specialist via Claude chat, não apenas por devs — o que garante que decisões arquiteturais sejam comunicadas e rastreadas fora do código.
