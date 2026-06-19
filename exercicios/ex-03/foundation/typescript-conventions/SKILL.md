# SKILL: typescript-conventions

> **Nível:** Foundation
> **Gerado com:** GitHub Copilot (adaptado e revisado pelo Dev Sênior)
> **Referenciado por:** todas as skills de Domain e Artifact deste projeto

---

## Contexto

Este projeto usa TypeScript com `strict: true` em todos os pacotes (backend Azure Functions, bot Teams, painel React). A escolha de TypeScript foi feita precisamente para eliminar uma categoria de bugs de runtime — isso só funciona se `strict` for respeitado em todo o código gerado.

O GitHub Copilot, sem orientação, tende a gerar código TypeScript válido mas que derrota o propósito do strict mode: usa `any` como atalho, casta com `as` em vez de validar, e cria enums onde `const` objects são mais seguros. Este arquivo define o que é aceito e o que é rejeitado em code review.

**Stack de referência:**
- TypeScript 5.x, `strict: true`, `noUncheckedIndexedAccess: true`
- Azure Functions v4 (`@azure/functions`)
- Zod 3.x para validação de dados externos
- pino para logging (ver `logging-patterns.md`)
- vitest para testes

---

## Regras Prescritivas

### R1 — `strict: true` é inegociável

O `tsconfig.json` tem `"strict": true` e `"noUncheckedIndexedAccess": true`. Nenhum arquivo usa `// @ts-ignore` ou `// @ts-nocheck`. Se o compilador reclamar, corrija o código — não silencie o compilador.

### R2 — Nunca use `any`; use `unknown` para dados externos

`any` desativa a checagem de tipos silenciosamente. Para dados de origem externa (body HTTP, resposta de API, resultado de parse de JSON), use `unknown` e estreite com Zod ou type guards explícitos.

### R3 — Dados externos são validados com Zod antes de qualquer uso

Toda entrada de dados de fora do sistema (HTTP request body, resposta de API Azure, variáveis de ambiente) passa por um schema Zod antes de ser usada. O tipo TypeScript é derivado do schema com `z.infer<>` — nunca declarado separadamente.

### R4 — Use `type` para unions e intersections; `interface` para shapes que serão estendidas

```
type Status = 'pending' | 'done' | 'failed'        // union → type
type ChunkWithMeta = Chunk & { rank: number }       // intersection → type
interface SearchOptions { topK: number; ... }       // shape extensível → interface
```

### R5 — Proibido `enum`; use `const` object com `as const`

Enums TypeScript compilam para objetos JavaScript em runtime e têm semântica confusa com string enums. Use o padrão `const` + `as const`.

### R6 — Apenas named exports; sem `export default` (exceto React pages)

Named exports facilitam refactoring, tree-shaking e rastreabilidade. `export default` obriga o importador a inventar um nome, levando a inconsistências. Exceção: componentes de página React que frameworks (React Router, Next.js) exigem como default.

### R7 — Use `import type` para importações de tipo puro

Elimina o risco de importações circulares e reduz o bundle quando o tipo não existe em runtime.

### R8 — Nunca use `process.env.X as string`

Ler variável de ambiente e castar como string assume que ela existe e está correta. Isso falha silenciosamente em produção. Toda config de ambiente é lida via `src/shared/config.ts` (validado com Zod no startup).

### R9 — Nunca use `console.log`; use o logger do projeto

`console.log` não produz JSON estruturado, não tem nível de log e não carrega campos de contexto (invocationId, service). Use sempre `logger` de `src/shared/logger.ts`.

### R10 — Erros de boundaries externos são wrapped em custom errors

Ao chamar Azure OpenAI, Azure AI Search ou qualquer serviço externo, o erro original é capturado e relançado como um custom error tipado (ver `error-handling.md`). O handler HTTP nunca recebe o `AxiosError` ou `RestError` diretamente — recebe um `SearchError`, `EmbeddingError`, `CompletionError`.

---

## Exemplos: DO / DON'T

### Dados externos: validar com Zod, não castar

```typescript
// ❌ DON'T — Copilot gera isso
const body = await req.json() as QueryInput;
const question = body.question; // pode ser undefined em runtime, sem erro em compilação

// ✅ DO
const raw: unknown = await req.json();
const parsed = QueryInputSchema.safeParse(raw);
if (!parsed.success) {
  return { status: 400, jsonBody: { error: 'Invalid input' } };
}
const { question } = parsed.data; // tipado corretamente, sem cast
```

---

### Tipo derivado do schema, não declarado duas vezes

```typescript
// ❌ DON'T — tipo duplicado, pode divergir do schema
const QueryInputSchema = z.object({ question: z.string() });
type QueryInput = { question: string }; // redundante e frágil

// ✅ DO
const QueryInputSchema = z.object({ question: z.string().min(1).max(1000) });
type QueryInput = z.infer<typeof QueryInputSchema>; // derivado automaticamente
```

---

### `unknown` em vez de `any` para catch

```typescript
// ❌ DON'T — Copilot gera catch(e: any) ou catch(e) com acesso direto a e.message
try {
  await callAzure();
} catch (e: any) {
  logger.error(e.message); // falha se e não for um Error
}

// ✅ DO
try {
  await callAzure();
} catch (e) {
  const message = e instanceof Error ? e.message : String(e);
  logger.error({ err: e }, message);
}
```

---

### `const` object em vez de `enum`

```typescript
// ❌ DON'T — enum compila para objeto JS com reverse mapping desnecessário
enum DocumentStatus {
  Active = 'active',
  Obsolete = 'obsolete',
}

// ✅ DO
const DOCUMENT_STATUS = {
  Active: 'active',
  Obsolete: 'obsolete',
} as const;

type DocumentStatus = typeof DOCUMENT_STATUS[keyof typeof DOCUMENT_STATUS];
// resultado: type DocumentStatus = 'active' | 'obsolete'
```

---

### Named exports

```typescript
// ❌ DON'T
export default function validateQueryInput(data: unknown) { ... }

// ✅ DO
export function validateQueryInput(data: unknown) { ... }
```

---

### Variáveis de ambiente via config centralizado

```typescript
// ❌ DON'T — leitura direta com cast, falha silenciosamente se não definida
const endpoint = process.env.AZURE_SEARCH_ENDPOINT as string;

// ✅ DO — src/shared/config.ts valida tudo no startup
import { config } from '../../shared/config';
const endpoint = config.azure.searchEndpoint; // string garantida, ou app não sobe
```

---

### Import type para tipos puros

```typescript
// ❌ DON'T — importa o módulo inteiro só para usar o tipo
import { Chunk } from '../shared/types';

// ✅ DO
import type { Chunk } from '../shared/types';
```

---

### Logger com contexto, nunca console

```typescript
// ❌ DON'T
console.log('Searching documents for:', question);
console.error('Search failed:', error);

// ✅ DO
log.info({ questionLength: question.length }, 'Searching documents');
log.error({ err: error }, 'Search failed');
```

---

## Anti-padrões — o que o Copilot gera e não deve entrar em review

| Anti-padrão | Por que é problema | Como corrigir |
|---|---|---|
| `catch (e: any)` | Desativa checagem no catch, `e.message` pode lançar se `e` não for `Error` | `catch (e) { const msg = e instanceof Error ? e.message : String(e) }` |
| `process.env.X!` (non-null assertion) | Assume que a variável existe — falha silenciosamente em ambiente sem `.env` | Ler via `config.ts` com validação Zod |
| `as SomeType` em dados externos | Mascara erros de schema em runtime como erros de lógica difíceis de depurar | Usar `safeParse` do Zod |
| `enum` com string values | Comportamento de reverse mapping surpreende, não é compatível com `satisfies` | `const OBJ = { ... } as const` + type derivado |
| `export default` em services | Importador inventa nome, dois devs importam como `searchService` e `search` respectivamente | Named export obrigatório em `src/services/` e `src/functions/` |
| `interface Foo { bar: any }` | Derrota o propósito de tipar a interface | Definir o tipo real ou usar `unknown` com narrowing |
| `logger = console` como fallback | Mistura dois formatos de log, quebra parsing no Azure Monitor | Nunca criar fallback para console; o logger do projeto sempre está disponível |
| Tipo duplicado ao lado do schema Zod | Divergência entre schema e type quando um é atualizado e o outro não | Usar exclusivamente `z.infer<typeof Schema>` |
