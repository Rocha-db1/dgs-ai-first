# Revisão Crítica — Código TASK-001 gerado com Copilot

## Contexto

O código gerado em `exercicio-2.2-query-handler.ts` é funcional e segue os padrões do plan (TypeScript, Azure Functions v4, Zod, pino). Antes de abrir um code review real, dois pontos precisam de ajuste.

---

## Ponto 1 — `authLevel: 'function'` é inadequado para este contexto

**Trecho problemático:**
```typescript
app.http('query', {
  methods: ['POST'],
  authLevel: 'function',   // <-- problema aqui
  route: 'query',
  handler: queryHandler,
});
```

**O que o Copilot fez:** Usou `authLevel: 'function'`, que é o padrão mais simples do Azure Functions. Nesse modo, o chamador precisa enviar uma *function key* como query string (`?code=xxx`) ou no header `x-functions-key`.

**Por que está errado aqui:** Os dois consumidores deste endpoint são o Teams Bot e o painel web interno — ambos rodam dentro do ecossistema Azure da NovaTech. Function keys têm três problemas para esse cenário:

1. São credenciais de longa duração sem rotação automática — se vazar em um log ou em uma configuração do Teams, fica exposta indefinidamente.
2. Não há rastreabilidade de caller — qualquer pessoa com a key chama o endpoint como se fosse o bot legítimo.
3. São armazenadas em texto claro nas configurações do Azure Function App.

**Ajuste proposto:** Usar `authLevel: 'anonymous'` e delegar a autenticação para o Azure API Management ou o App Service Authentication (Easy Auth) com Azure AD. O bot e o painel autenticam via Managed Identity — sem secrets, com rastreabilidade de caller, e com revogação instantânea por política.

```typescript
app.http('query', {
  methods: ['POST'],
  authLevel: 'anonymous',  // authn delegada ao APIM/Easy Auth
  route: 'query',
  handler: queryHandler,
});
```

Isso também é consistente com o `infra/main.bicep` do projeto, que provisiona o Function App dentro de uma VNet e com Easy Auth configurado.

---

## Ponto 2 — Logger criado localmente em vez de importado do shared

**Trecho problemático:**
```typescript
// no topo do handler.ts
const logger = pino({
  level: process.env.LOG_LEVEL ?? 'info',
  base: { service: 'novatech-assistant', function: 'query' },
});
```

**O que o Copilot fez:** Criou uma instância local de pino diretamente no handler, lendo `LOG_LEVEL` do ambiente e configurando os campos base inline.

**Por que está errado aqui:** O plan.md define "Structured logging com pino" como decisão técnica do projeto — isso pressupõe um logger centralizado. Criar instâncias locais por arquivo significa que:

1. Quando precisarmos adicionar um transporte (ex: enviar logs para Azure Monitor), teremos que alterar todos os arquivos que criaram seu próprio `pino({...})`.
2. A configuração (`level`, `base`, formatação) fica duplicada — a do handler e a que será criada nos serviços `embedder.ts`, `search.ts`, `completion.ts`.
3. Campos globais como `correlationId` de uma request não fluem naturalmente entre módulos se cada um tem seu próprio logger raiz.

**Ajuste proposto:** A TASK-002 criará `src/shared/logger.ts`. O handler deve importar dali:

```typescript
// src/shared/logger.ts
import pino from 'pino';

export const logger = pino({
  level: process.env.LOG_LEVEL ?? 'info',
  base: { service: 'novatech-assistant' },
});
```

```typescript
// src/functions/query/handler.ts — corrigido
import { logger } from '../../shared/logger';

export async function queryHandler(req, context) {
  const log = logger.child({ invocationId: context.invocationId, function: 'query' });
  // ...
}
```

Assim, todos os módulos partem do mesmo logger raiz e herdam qualquer configuração adicionada em `shared/logger.ts` sem precisar de mudanças em cascata.

---

## Pontos secundários (não bloqueantes, mas vale registrar)

**Mensagens de erro expostas ao cliente:** O `issue.message` retornado no `details[]` vem do Zod em inglês (ex: `"String must contain at most 1000 character(s)"`). Para uma API que atende atendentes da NovaTech, convém customizar as mensagens no schema Zod para português e fraseado mais claro:

```typescript
question: z
  .string()
  .min(1, { message: 'Pergunta é obrigatória' })
  .max(1000, { message: 'Pergunta não pode exceder 1000 caracteres' }),
```

**Ausência de Content-Length check:** `req.json()` lê o corpo inteiro antes de deserializar. Payloads muito grandes passam pelo `req.json()` sem erro e só são rejeitados pelo Zod no `max(1000)` da `question`. Para uma API interna com callers conhecidos isso é baixo risco, mas vale documentar como limitação se o endpoint for exposto externamente.
