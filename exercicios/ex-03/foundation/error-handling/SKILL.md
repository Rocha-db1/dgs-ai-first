# SKILL: error-handling

> **Nível:** Foundation
> **Depende de:** `typescript-conventions`

---

## Contexto

O projeto chama três serviços externos (Azure OpenAI, Azure AI Search, sistema de arquivos para o system prompt). Cada um pode falhar de formas distintas: rate limit (429), timeout, erro de autenticação (401/403), resposta malformada. Sem uma estratégia de erros consistente, handlers recebem `AxiosError`, `RestError` e `Error` genéricos misturados — o que torna impossible distinguir "bug no código" de "Azure fora do ar" nos logs.

---

## Regras Prescritivas

- Todo serviço externo (`embedder.ts`, `search.ts`, `completion.ts`) captura os erros da SDK e relança como custom errors tipados.
- Custom errors estendem `Error`, têm um campo `code: string` (snake_case) e um campo `retryable: boolean`.
- O handler HTTP (`handler.ts`) não conhece `RestError` nem `AxiosError` — só conhece os custom errors do projeto.
- Erros retryable (429, 503) não são logados como `error` — são logados como `warn` com o número da tentativa.
- Erros não retryable (401, 400, schema inválido) são logados como `error` imediatamente.
- O response body de erro HTTP nunca inclui stack trace ou mensagem de erro interno — retorna `{ error: "Internal server error" }` para o cliente; os detalhes ficam no log.

---

## Hierarquia de Custom Errors

```typescript
// src/shared/errors.ts

export class AppError extends Error {
  constructor(
    message: string,
    public readonly code: string,
    public readonly retryable: boolean,
    public readonly cause?: unknown,
  ) {
    super(message);
    this.name = this.constructor.name;
  }
}

export class EmbeddingError extends AppError {}
export class SearchError extends AppError {}
export class CompletionError extends AppError {}
export class ConfigError extends AppError {
  constructor(message: string) {
    super(message, 'config_error', false);
  }
}
```

---

## Exemplos: DO / DON'T

```typescript
// ❌ DON'T — erro interno vaza para o cliente, tipo any no catch
export async function queryHandler(req, context) {
  try {
    const result = await runPipeline(req);
    return { status: 200, jsonBody: result };
  } catch (e: any) {
    return { status: 500, jsonBody: { error: e.message } }; // expõe detalhes internos
  }
}

// ✅ DO — erro interno fica no log, cliente recebe mensagem genérica
export async function queryHandler(req: HttpRequest, context: InvocationContext) {
  try {
    const result = await runPipeline(req);
    return { status: 200, jsonBody: result };
  } catch (e) {
    log.error({ err: e }, 'Pipeline failed');
    return { status: 500, jsonBody: { error: 'Internal server error' } };
  }
}
```

```typescript
// ❌ DON'T — relança o erro cru do SDK Azure
async function searchDocuments(vector: number[]): Promise<Chunk[]> {
  const result = await client.search(...);  // lança RestError diretamente
  return mapChunks(result);
}

// ✅ DO — wrapping no custom error com classificação de retryable
async function searchDocuments(vector: number[]): Promise<Chunk[]> {
  try {
    const result = await client.search(...);
    return mapChunks(result);
  } catch (e) {
    const retryable = e instanceof RestError && (e.statusCode === 429 || e.statusCode === 503);
    throw new SearchError(
      'Failed to search documents',
      retryable ? 'search_rate_limit' : 'search_error',
      retryable,
      e,
    );
  }
}
```

---

## Anti-padrões

| Anti-padrão | Problema |
|---|---|
| `catch (e: any)` nos services | `e.message` pode lançar se `e` não for `Error` |
| Retornar `null` em falha em vez de lançar | O caller não sabe distinguir "não encontrou" de "falhou" |
| `console.error(e)` em vez de `log.error({ err: e })` | Perde campos estruturados; `err` como objeto é parseado pelo pino automaticamente |
| Lançar `new Error("Azure falhou")` genérico | Impossível filtrar por tipo de falha nos logs ou no retry logic |
| `try/catch` em toda chamada no handler | Centralizar no serviço; o handler tem um único try/catch no nível da pipeline |
