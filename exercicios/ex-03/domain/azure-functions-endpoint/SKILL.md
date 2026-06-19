# SKILL: azure-functions-endpoint

> **Nível:** Domain
> **Depende de:** `typescript-conventions`, `error-handling`, `logging-patterns`, `env-config`

---

## Contexto

Todos os endpoints do projeto usam Azure Functions v4 com o novo model de programação (`app.http`). O v4 difere do v3: não usa `function.json`, registra rotas diretamente em TypeScript, e o handler é uma função assíncrona exportada que recebe `HttpRequest` e `InvocationContext`. Este padrão deve ser idêntico em todos os endpoints do projeto para que code review e onboarding sejam previsíveis.

---

## Estrutura canônica de um endpoint

```
src/functions/<nome>/
├── handler.ts       ← registro da rota + orquestração
└── validator.ts     ← schema Zod de input e output
```

Para endpoints com mais lógica de montagem de resposta:
```
src/functions/<nome>/
├── handler.ts
├── validator.ts
└── response-builder.ts
```

---

## Template do handler

```typescript
// src/functions/<nome>/handler.ts
import { app, HttpRequest, HttpResponseInit, InvocationContext } from '@azure/functions';
import { logger } from '../../shared/logger';
import { InputSchema } from './validator';

export async function <nome>Handler(
  req: HttpRequest,
  context: InvocationContext,
): Promise<HttpResponseInit> {
  const log = logger.child({ invocationId: context.invocationId, function: '<nome>' });

  // 1. Parse e validação do body
  let raw: unknown;
  try { raw = await req.json(); }
  catch { return { status: 400, jsonBody: { error: 'Request body must be valid JSON' } }; }

  const parsed = InputSchema.safeParse(raw);
  if (!parsed.success) {
    log.warn({ issues: parsed.error.issues }, 'Validation failed');
    return {
      status: 400,
      jsonBody: {
        error: 'Invalid request',
        details: parsed.error.issues.map(i => ({ field: i.path.join('.'), message: i.message })),
      },
    };
  }

  // 2. Pipeline de negócio
  try {
    const result = await runBusinessLogic(parsed.data, log);
    return { status: 200, jsonBody: result };
  } catch (e) {
    log.error({ err: e }, 'Handler failed');
    return { status: 500, jsonBody: { error: 'Internal server error' } };
  }
}

app.http('<nome>', {
  methods: ['POST'],
  authLevel: 'anonymous',   // authn delegada ao Easy Auth / APIM
  route: '<nome>',
  handler: <nome>Handler,
});
```

---

## Regras Prescritivas

- `authLevel: 'anonymous'` em todos os endpoints — autenticação gerenciada pelo Azure API Management ou Easy Auth, não por function keys.
- O handler nunca importa services diretamente em seu corpo — chama uma função `runBusinessLogic` (ou similar) que encapsula a pipeline. Isso mantém o handler testável.
- Um único `try/catch` no nível da pipeline; não wrapping individual de cada chamada no handler.
- Response de erro 400 sempre contém `{ error, details[] }` com campo e mensagem por violação.
- Response de erro 500 sempre retorna `{ error: "Internal server error" }` — sem detalhes internos.
- `Content-Type` da resposta é implicitamente `application/json` ao usar `jsonBody` — não setar header manualmente.

---

## Anti-padrões

| Anti-padrão | Problema |
|---|---|
| `authLevel: 'function'` | Exige function key no caller; não funciona com Managed Identity |
| `try/catch` em cada `await` do handler | Handler vira uma pilha de try/catch; centralizar na pipeline |
| `return { status: 500, jsonBody: { error: err.message } }` | Expõe detalhes internos ao cliente |
| Lógica de negócio diretamente no handler | Impossível testar sem inicializar o runtime do Azure Functions |
| Importar `config` diretamente no handler | Config deve ser lida pelos services, não pelo handler |
