# Tasks — Query Endpoint

> Gerado a partir do `plan.md` do query endpoint com apoio do Claude.
> Cada task é atômica: pode ser implementada e testada de forma independente.

---

## Legenda

- **Estimativa:** P = até 2h | M = meio dia | G = um dia inteiro
- **Dependências:** IDs das tasks que precisam estar prontas antes de iniciar

---

## TASK-001 — HTTP trigger skeleton + validação de input

**Descrição:** Criar o Azure Function HTTP trigger do endpoint `POST /api/query` com validação de input via Zod. O handler retorna 400 para payloads inválidos e 501 (Not Implemented) para payloads válidos — a pipeline completa será conectada na TASK-009.

**Arquivos:**
- `src/functions/query/handler.ts`
- `src/functions/query/validator.ts`

**Critérios de aceite:**
- `POST /api/query` com `{ "question": "texto válido" }` retorna HTTP 200 ou 501 (nunca 400 ou 500)
- `POST /api/query` com body vazio retorna HTTP 400 com `error` e `details[]` no JSON
- `POST /api/query` com `question` vazia (`""`) retorna HTTP 400
- `POST /api/query` com `question` acima de 1000 caracteres retorna HTTP 400
- `POST /api/query` com `sessionId` que não é UUID retorna HTTP 400
- Campos extras no body são ignorados (não rejeitados)
- A resposta de erro 400 contém `{ field, message }` por violação, sem expor stack trace

**Estimativa:** P
**Dependências:** nenhuma

---

## TASK-002 — Logger compartilhado (pino)

**Descrição:** Criar o singleton de logger usando pino em `src/shared/logger.ts`. Todos os demais módulos importam daqui — nenhum módulo cria sua própria instância de pino.

**Arquivos:**
- `src/shared/logger.ts`

**Critérios de aceite:**
- `logger.info/warn/error()` produzem JSON estruturado no stdout
- O nível de log é controlado pela variável de ambiente `LOG_LEVEL` (default: `info`)
- Todo log contém o campo `service: "novatech-assistant"`
- `logger.child({ invocationId })` cria instância com campos adicionais sem alterar o pai

**Estimativa:** P
**Dependências:** nenhuma

---

## TASK-003 — Tipos TypeScript do domínio

**Descrição:** Criar os tipos compartilhados do domínio em `src/shared/types.ts`. Nenhuma lógica — apenas interfaces e tipos que outras tasks precisarão importar.

**Arquivos:**
- `src/shared/types.ts`

**Critérios de aceite:**
- Tipo `Chunk` contém: `id: string`, `content: string`, `sourceDocument: string`, `vigencyDate: string`, `score: number`
- Tipo `QueryResponse` contém: `answer: string`, `sourceDocuments: SourceDocument[]`
- Tipo `SourceDocument` contém: `title: string`, `vigencyDate: string`
- Todos os tipos compilam com `strict: true` no tsconfig
- Nenhum tipo usa `any`

**Estimativa:** P
**Dependências:** nenhuma

---

## TASK-004 — Serviço de embedding (Azure OpenAI)

**Descrição:** Criar `src/services/embedder.ts` que converte uma string em vetor de embedding via Azure OpenAI. Inclui retry com exponential backoff para erros 429 e 503.

**Arquivos:**
- `src/services/embedder.ts`

**Critérios de aceite:**
- Dada uma string não vazia, retorna `number[]` com tamanho 1536 (modelo `text-embedding-ada-002`)
- Em resposta 429 (rate limit), tenta novamente até 3 vezes com backoff de 1s, 2s, 4s antes de lançar erro
- Em resposta 503, aplica o mesmo retry
- Em erro permanente (4xx exceto 429), lança `EmbeddingError` sem retry
- A conexão usa `AZURE_OPENAI_ENDPOINT` e `AZURE_OPENAI_API_KEY` do ambiente — nunca hardcoded
- Logs de cada tentativa com `logger` da TASK-002 (duração e número de tentativa)

**Estimativa:** P
**Dependências:** TASK-002, TASK-003

---

## TASK-005 — Serviço de busca (Azure AI Search)

**Descrição:** Criar `src/services/search.ts` que recebe um vetor de embedding e retorna os top-5 chunks do índice Azure AI Search. Inclui retry para erros transientes.

**Arquivos:**
- `src/services/search.ts`

**Critérios de aceite:**
- Dado um vetor `number[]`, retorna `Chunk[]` com no máximo 5 elementos ordenados por score decrescente
- Retorna array vazio (não lança erro) quando o índice não possui resultados para a query
- Cada `Chunk` retornado tem todos os campos de `TASK-003` preenchidos
- Em resposta 503 do Azure AI Search, aplica retry (até 3x, mesmo backoff de TASK-004)
- Usa `AZURE_SEARCH_ENDPOINT`, `AZURE_SEARCH_API_KEY` e `AZURE_SEARCH_INDEX_NAME` do ambiente
- Logs com duração da busca e quantidade de resultados retornados

**Estimativa:** M
**Dependências:** TASK-002, TASK-003

---

## TASK-006 — Prompt builder (context budget + ADR-0003)

**Descrição:** Criar `src/services/prompt-builder.ts` que monta o array de mensagens para o GPT-4o respeitando o context budget definido na ADR-0002 (~2K tokens system + ~8K tokens chunks + pergunta) e priorizando a versão mais recente de documentos contraditórios (ADR-0003).

**Arquivos:**
- `src/services/prompt-builder.ts`

**Critérios de aceite:**
- O total estimado de tokens das mensagens geradas é ≤ 12.000 (2K + 8K + ~2K para pergunta e histórico)
- Quando os chunks excedem o budget de 8K tokens, os de menor score são descartados primeiro
- Quando dois chunks têm o mesmo `sourceDocument` mas `vigencyDate` diferentes, apenas o mais recente é incluído
- O system prompt é lido de `prompts/system-prompt.md` em runtime (não hardcoded)
- A saída é um array `ChatCompletionMessageParam[]` compatível com o SDK da Azure OpenAI
- A função não faz chamadas de rede (testável sem mocks de HTTP)

**Estimativa:** M
**Dependências:** TASK-003

---

## TASK-007 — Serviço de completion (Azure OpenAI GPT-4o)

**Descrição:** Criar `src/services/completion.ts` que envia o array de mensagens ao GPT-4o e retorna o conteúdo da resposta com metadados de uso de tokens. Inclui retry.

**Arquivos:**
- `src/services/completion.ts`

**Critérios de aceite:**
- Dado `messages: ChatCompletionMessageParam[]`, retorna `{ content: string, usage: { promptTokens, completionTokens, totalTokens } }`
- Em 429, aplica retry até 3x (mesmo backoff)
- Nunca retorna `content` nulo — lança `CompletionError` se a API retornar `finish_reason: "content_filter"` ou ausência de conteúdo
- Usa `AZURE_OPENAI_ENDPOINT`, `AZURE_OPENAI_API_KEY` e `AZURE_OPENAI_DEPLOYMENT_NAME` do ambiente
- Logs com `invocationId`, duração total e tokens consumidos

**Estimativa:** M
**Dependências:** TASK-002, TASK-003

---

## TASK-008 — Response builder

**Descrição:** Criar `src/functions/query/response-builder.ts` que monta a `QueryResponse` a partir do conteúdo do completion e dos chunks usados na montagem do prompt.

**Arquivos:**
- `src/functions/query/response-builder.ts`

**Critérios de aceite:**
- Dado `content: string` e `chunks: Chunk[]`, retorna `QueryResponse` com `answer` e `sourceDocuments`
- `sourceDocuments` não contém entradas duplicadas (deduplicadas por `sourceDocument`)
- `sourceDocuments` mantém somente campos públicos (`title`, `vigencyDate`) — não expõe `score` nem `content` dos chunks
- A função não faz chamadas de rede (testável sem mocks)

**Estimativa:** P
**Dependências:** TASK-003

---

## TASK-009 — Orquestração do handler (pipeline completa)

**Descrição:** Conectar todos os serviços no `handler.ts` da TASK-001: embedding → busca → prompt builder → completion → response builder. Remover o retorno 501. Adicionar logging de duração em cada etapa.

**Arquivos:**
- `src/functions/query/handler.ts` (atualização)

**Critérios de aceite:**
- `POST /api/query` com question válida retorna HTTP 200 com `{ answer, sourceDocuments }`
- Erros dos serviços Azure retornam HTTP 500 com `{ error: "Internal server error" }` — sem stack trace no response body
- Cada etapa da pipeline tem log com duração em ms e identificador da etapa
- O `invocationId` do Azure Functions aparece em todos os logs do request
- Quando `sourceDocuments` é vazio (busca sem resultado), a resposta retorna HTTP 200 com `sourceDocuments: []`

**Estimativa:** P
**Dependências:** TASK-001, TASK-004, TASK-005, TASK-006, TASK-007, TASK-008

---

## TASK-010 — Testes unitários do validador

**Descrição:** Criar testes unitários para `validator.ts` cobrindo todos os casos do schema Zod.

**Arquivos:**
- `tests/unit/query/validator.test.ts`

**Critérios de aceite:**
- Testa: payload válido completo, payload só com `question`, `question` vazia, `question` > 1000 chars, `sessionId` inválido (não UUID), `sessionId` ausente, campos extras (ignorados)
- Cobertura de `validator.ts` ≥ 90%
- Nenhuma chamada de rede nos testes
- Todos os testes passam com `vitest run`

**Estimativa:** P
**Dependências:** TASK-001

---

## TASK-011 — Testes unitários do prompt builder

**Descrição:** Criar testes unitários para `prompt-builder.ts` cobrindo budget, deduplicação por vigência e ausência de chunks.

**Arquivos:**
- `tests/unit/services/prompt-builder.test.ts`
- `tests/fixtures/chunks.ts` (dados de teste)

**Critérios de aceite:**
- Testa: budget respeitado com muitos chunks, descarte do menos relevante quando excede 8K, priorização do chunk mais recente quando há dois do mesmo `sourceDocument`, ausência de chunks retorna mensagens sem contexto
- Nenhuma chamada de rede
- Usa dados de teste realistas do Anexo B (FAQ, POL-001, PROC-042)

**Estimativa:** M
**Dependências:** TASK-006

---

## TASK-012 — Teste de integração do handler

**Descrição:** Criar teste de integração que exercita o handler completo com mocks HTTP para Azure OpenAI e Azure AI Search (usando `msw`).

**Arquivos:**
- `tests/integration/query.test.ts`

**Critérios de aceite:**
- Testa: happy path retorna 200 com answer e sources; falha no embedding retorna 500; busca sem resultado retorna 200 com `sourceDocuments: []`; payload inválido retorna 400
- Nenhuma chamada real de rede (msw intercepta tudo)
- Usa fixtures de `tests/fixtures/`

**Estimativa:** M
**Dependências:** TASK-009, TASK-011
