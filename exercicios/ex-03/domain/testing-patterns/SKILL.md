# SKILL: testing-patterns

> **Nível:** Domain
> **Depende de:** `typescript-conventions`, `error-handling`

---

## Contexto

O projeto usa vitest como test runner. A divisão de testes segue a estrutura de `tests/unit/`, `tests/integration/`, `tests/e2e/`. Testes de integração usam `msw` para interceptar chamadas HTTP aos serviços Azure — nunca chamam APIs reais. Testes e2e são limitados (consomem tokens reais) e rodam apenas em pipeline de staging.

---

## Quando usar cada tipo

| Tipo | O que testa | Mocks | Quando rodar |
|---|---|---|---|
| `unit/` | Função isolada sem I/O | Tudo externo | `vitest run` local e CI |
| `integration/` | Fluxo entre módulos internos + HTTP mockado | APIs externas (msw) | `vitest run` local e CI |
| `e2e/` | Fluxo completo com Azure real | Nenhum | Pipeline staging apenas |

---

## Estrutura de um teste de integração de endpoint

```typescript
// tests/integration/query.test.ts
import { setupServer } from 'msw/node';
import { http, HttpResponse } from 'msw';
import { describe, it, expect, beforeAll, afterAll } from 'vitest';
import { queryHandler } from '../../src/functions/query/handler';
import { mockChunks } from '../fixtures/chunks';

const server = setupServer(
  // mock Azure OpenAI embeddings
  http.post('*/openai/deployments/*/embeddings*', () =>
    HttpResponse.json({ data: [{ embedding: new Array(1536).fill(0.1) }] }),
  ),
  // mock Azure AI Search
  http.post('*/indexes/*/docs/search*', () =>
    HttpResponse.json({ value: mockChunks.slice(0, 3) }),
  ),
  // mock Azure OpenAI chat completion
  http.post('*/openai/deployments/*/chat/completions*', () =>
    HttpResponse.json({
      choices: [{ message: { content: 'O prazo é 7 dias úteis.' }, finish_reason: 'stop' }],
      usage: { prompt_tokens: 100, completion_tokens: 20, total_tokens: 120 },
    }),
  ),
);

beforeAll(() => server.listen({ onUnhandledRequest: 'error' }));
afterAll(() => server.close());

describe('POST /api/query', () => {
  it('returns 200 with answer and sources on valid input', async () => {
    const req = makeRequest({ question: 'Qual é o prazo de devolução?' });
    const res = await queryHandler(req, makeContext());

    expect(res.status).toBe(200);
    expect(res.jsonBody).toMatchObject({
      answer: expect.any(String),
      sourceDocuments: expect.arrayContaining([
        expect.objectContaining({ title: expect.any(String) }),
      ]),
    });
  });

  it('returns 400 when question is missing', async () => {
    const req = makeRequest({});
    const res = await queryHandler(req, makeContext());
    expect(res.status).toBe(400);
    expect(res.jsonBody.details[0].field).toBe('question');
  });

  it('returns 200 with empty sources when search returns nothing', async () => {
    server.use(http.post('*/indexes/*/docs/search*', () => HttpResponse.json({ value: [] })));
    const req = makeRequest({ question: 'Pergunta sem resultado' });
    const res = await queryHandler(req, makeContext());
    expect(res.status).toBe(200);
    expect(res.jsonBody.sourceDocuments).toHaveLength(0);
  });

  it('returns 500 when embedding service fails', async () => {
    server.use(http.post('*/embeddings*', () => HttpResponse.json({}, { status: 500 })));
    const req = makeRequest({ question: 'Pergunta qualquer' });
    const res = await queryHandler(req, makeContext());
    expect(res.status).toBe(500);
    expect(res.jsonBody.error).toBe('Internal server error');
  });
});
```

---

## Fixtures obrigatórias

```typescript
// tests/fixtures/chunks.ts — dados realistas baseados no Anexo B
export const mockChunks = [
  {
    id: 'pol-001-chunk-1',
    content: 'O cliente pode solicitar devolução em até 7 dias úteis...',
    sourceDocument: 'POL-001-politica-devolucao',
    vigencyDate: '2024-01-15',
    score: 0.92,
  },
  // ...
];
```

---

## Regras Prescritivas

- `onUnhandledRequest: 'error'` no `setupServer` — qualquer chamada não mockada falha o teste, evitando chamadas acidentais a APIs reais.
- Fixtures em `tests/fixtures/` usam dados realistas dos Anexos A e B — não `foo`, `bar`, `test`.
- Testes unitários não importam nada de `@azure/functions` — testam funções puras.
- Um teste por cenário; nomes descrevem o comportamento esperado, não o que o código faz.
- Nenhum `setTimeout` em testes — usar `vi.useFakeTimers()` se testar retry/backoff.

---

## Anti-padrões

| Anti-padrão | Problema |
|---|---|
| Chamar API Azure real em teste de integração | Consome tokens, é flaky, depende de credenciais no CI |
| `expect(res).toBeTruthy()` | Não verifica nada útil — especificar campo e valor |
| Fixture com `question: 'test'` | Não representa o domínio; dificulta rastrear falhas semânticas |
| `beforeEach(() => server.resetHandlers())` sem `afterAll(server.close)` | Leak de mock entre suites |
| Testar implementação em vez de comportamento | `expect(embedder).toHaveBeenCalledWith(...)` acopla o teste ao internals |
