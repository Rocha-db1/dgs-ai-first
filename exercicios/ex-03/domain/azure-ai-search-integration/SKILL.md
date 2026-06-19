# SKILL: azure-ai-search-integration

> **Nível:** Domain
> **Depende de:** `typescript-conventions`, `error-handling`, `env-config`

---

## Contexto

O Azure AI Search é a base vetorial do projeto. O índice contém os chunks dos 847 documentos da NovaTech. O serviço `search.ts` recebe um vetor de embedding e retorna os top-5 chunks mais relevantes. O índice foi configurado com busca híbrida (vetorial + keyword) para melhorar recall em queries curtas.

**Campos do índice:**
- `id` — identificador único do chunk
- `content` — texto do chunk (até ~1.500 tokens)
- `sourceDocument` — nome do documento de origem (ex: `POL-001-politica-devolucao`)
- `vigencyDate` — data de vigência do documento (`YYYY-MM-DD`)
- `contentVector` — embedding (1536 dimensões)

---

## Estrutura do serviço

```typescript
// src/services/search.ts
import { SearchClient, AzureKeyCredential } from '@azure/search-documents';
import { config } from '../shared/config';
import { SearchError } from '../shared/errors';
import type { Chunk } from '../shared/types';

const client = new SearchClient<IndexDocument>(
  config.azure.search.endpoint,
  config.azure.search.indexName,
  new AzureKeyCredential(config.azure.search.apiKey),
);

interface IndexDocument {
  id: string;
  content: string;
  sourceDocument: string;
  vigencyDate: string;
}

export async function searchDocuments(
  vector: number[],
  topK = 5,
  log: pino.Logger,
): Promise<Chunk[]> {
  const start = Date.now();
  try {
    const results = await client.search('*', {
      vectorSearchOptions: {
        queries: [{ kind: 'vector', vector, fields: ['contentVector'], kNearestNeighborsCount: topK }],
      },
      select: ['id', 'content', 'sourceDocument', 'vigencyDate'],
      top: topK,
    });

    const chunks: Chunk[] = [];
    for await (const result of results.results) {
      chunks.push({
        id: result.document.id,
        content: result.document.content,
        sourceDocument: result.document.sourceDocument,
        vigencyDate: result.document.vigencyDate,
        score: result.score ?? 0,
      });
    }

    log.info({ durationMs: Date.now() - start, resultCount: chunks.length }, 'Search complete');
    return chunks;
  } catch (e) {
    const retryable = e instanceof RestError && [429, 503].includes(e.statusCode ?? 0);
    throw new SearchError('Document search failed', retryable ? 'search_rate_limit' : 'search_error', retryable, e);
  }
}
```

---

## Regras Prescritivas

- O cliente `SearchClient` é instanciado uma vez no módulo (singleton), nunca dentro da função de busca.
- A função retorna `Chunk[]` vazio — nunca lança — quando o índice não tem resultados.
- Nunca iterar `results.results` com `.toArray()` — usar `for await` para não carregar todos em memória.
- O campo `contentVector` nunca é incluído no `select` — apenas os campos de texto e metadados.
- Score abaixo de 0.5 indica baixa relevância; em futuras versões filtrar com `minimumScore`.

---

## Anti-padrões

| Anti-padrão | Problema |
|---|---|
| `new SearchClient(...)` dentro da função de busca | Cria um novo cliente TCP por chamada; custo desnecessário |
| `select: ['*']` | Retorna `contentVector` (array de 1536 floats) — desperdiça memória e bandwidth |
| Lançar erro quando resultado é vazio | Resultado vazio é válido; handler deve responder com `sourceDocuments: []` |
| Acessar `result.document` sem checar `undefined` | Com `noUncheckedIndexedAccess`, o compilador força a checagem |
