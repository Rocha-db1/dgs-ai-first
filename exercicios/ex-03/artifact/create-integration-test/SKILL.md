# SKILL: create-integration-test

> **Nível:** Artifact
> **Depende de:** `testing-patterns`, `typescript-conventions`

---

## Contexto

Receita para criar o teste de integração de qualquer endpoint do projeto. Todos os endpoints seguem o mesmo padrão de mock com `msw`. O objetivo é cobrir o comportamento observável pelo cliente HTTP — não a implementação interna.

---

## Scaffolding

```
tests/integration/<nome>.test.ts
tests/fixtures/chunks.ts          ← reutilizado entre testes (já existe)
tests/fixtures/queries.ts         ← perguntas de teste realistas
```

---

## Os 4 cenários obrigatórios

Todo endpoint RAG deve ter estes 4 testes antes de merge:

| # | Cenário | Status esperado |
|---|---|---|
| 1 | Happy path — pergunta válida, Azure responde OK | 200 com `answer` e `sourceDocuments` |
| 2 | Payload inválido (campo obrigatório ausente) | 400 com `details[0].field` correto |
| 3 | Serviço Azure falha (embedding ou search retorna 5xx) | 500 com `error: "Internal server error"` |
| 4 | Busca retorna 0 resultados | 200 com `sourceDocuments: []` |

---

## Template completo

```typescript
// tests/integration/<nome>.test.ts
import { setupServer } from 'msw/node';
import { http, HttpResponse } from 'msw';
import { describe, it, expect, beforeAll, afterAll, afterEach } from 'vitest';
import { <nome>Handler } from '../../src/functions/<nome>/handler';
import { mockChunks } from '../fixtures/chunks';

// ── helpers ──────────────────────────────────────────────────────────────────

function makeRequest(body: unknown) {
  return {
    json: async () => body,
    method: 'POST',
  } as any; // simplificado para testes — ver nota abaixo
}

function makeContext() {
  return { invocationId: 'test-invocation-id' } as any;
}

// ── mocks MSW ────────────────────────────────────────────────────────────────

const EMBEDDING_MOCK = http.post('*/openai/deployments/*/embeddings*', () =>
  HttpResponse.json({ data: [{ embedding: new Array(1536).fill(0.1) }] }),
);

const SEARCH_MOCK = http.post('*/indexes/*/docs/search*', () =>
  HttpResponse.json({ value: mockChunks.slice(0, 3) }),
);

const COMPLETION_MOCK = http.post('*/openai/deployments/*/chat/completions*', () =>
  HttpResponse.json({
    choices: [{ message: { content: 'Resposta simulada.' }, finish_reason: 'stop' }],
    usage: { prompt_tokens: 200, completion_tokens: 30, total_tokens: 230 },
  }),
);

const server = setupServer(EMBEDDING_MOCK, SEARCH_MOCK, COMPLETION_MOCK);

beforeAll(() => server.listen({ onUnhandledRequest: 'error' }));
afterEach(() => server.resetHandlers());
afterAll(() => server.close());

// ── testes ───────────────────────────────────────────────────────────────────

describe('POST /api/<nome>', () => {
  it('cenário 1: retorna 200 com answer e sourceDocuments em happy path', async () => {
    const res = await <nome>Handler(makeRequest({ question: 'Qual é o prazo de devolução?' }), makeContext());

    expect(res.status).toBe(200);
    expect(res.jsonBody).toMatchObject({
      answer: expect.any(String),
      sourceDocuments: expect.arrayContaining([
        expect.objectContaining({ title: expect.any(String), vigencyDate: expect.any(String) }),
      ]),
    });
  });

  it('cenário 2: retorna 400 quando question está ausente', async () => {
    const res = await <nome>Handler(makeRequest({}), makeContext());
    expect(res.status).toBe(400);
    expect(res.jsonBody.details[0].field).toBe('question');
  });

  it('cenário 3: retorna 500 quando embedding falha', async () => {
    server.use(http.post('*/embeddings*', () => HttpResponse.json({}, { status: 500 })));
    const res = await <nome>Handler(makeRequest({ question: 'Pergunta qualquer' }), makeContext());
    expect(res.status).toBe(500);
    expect(res.jsonBody.error).toBe('Internal server error');
  });

  it('cenário 4: retorna 200 com sourceDocuments vazio quando busca retorna 0 resultados', async () => {
    server.use(http.post('*/indexes/*/docs/search*', () => HttpResponse.json({ value: [] })));
    const res = await <nome>Handler(makeRequest({ question: 'Pergunta sem resultado' }), makeContext());
    expect(res.status).toBe(200);
    expect(res.jsonBody.sourceDocuments).toHaveLength(0);
  });
});
```

> **Nota sobre `makeRequest` / `makeContext`:** Estes helpers simulam o objeto `HttpRequest` e `InvocationContext` do Azure Functions. Para testes que precisam de headers ou query params, estender o helper — não usar `as any` em produção.

---

## Anti-padrões

| Anti-padrão | Problema |
|---|---|
| Omitir `afterEach(() => server.resetHandlers())` | Handlers do cenário 3/4 vazam para outros testes |
| `expect(res.jsonBody).toBeTruthy()` | Não verifica shape do contrato |
| Fixture `{ question: 'test' }` | Não representa domínio; falhas semânticas não aparecem |
| Testar 1 único cenário | Cenários de falha descobrem bugs que o happy path esconde |
