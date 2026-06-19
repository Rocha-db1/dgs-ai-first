# SKILL: logging-patterns

> **Nível:** Foundation
> **Depende de:** `typescript-conventions`

---

## Contexto

Todos os serviços do projeto rodam no Azure Functions e os logs são coletados pelo Azure Monitor / Application Insights. Para que logs sejam pesquisáveis e correlacionáveis, precisam ser JSON estruturado com campos consistentes. O pino produz JSON de linha única — formato nativo para Azure Monitor. O `invocationId` do Azure Functions é o campo de correlação que une todos os logs de um único request.

**O que NÃO logar:** conteúdo de chunks recuperados da base NovaTech (podem conter dados contratuais), perguntas completas dos atendentes (PII potencial), e respostas completas do GPT-4o. Logar apenas metadados (tamanho, duração, quantidade).

---

## Regras Prescritivas

- O singleton `logger` de `src/shared/logger.ts` é a única forma de criar loggers no projeto — nunca instanciar `pino()` diretamente em outros módulos.
- Todo handler cria um `child logger` com `{ invocationId }` no início da função e passa para os serviços chamados.
- O nível de log é controlado pela variável de ambiente `LOG_LEVEL` (default `info`).
- Campos obrigatórios em logs de operação: `durationMs`, nome da operação.
- Nunca logar `question` (texto da pergunta), `answer` (resposta do LLM), nem `content` de chunks.
- Erros são logados com o campo `err` (objeto), não `err.message` (string) — o pino serializa `Error` automaticamente.

---

## Singleton do logger

```typescript
// src/shared/logger.ts
import pino from 'pino';

export const logger = pino({
  level: process.env.LOG_LEVEL ?? 'info',
  base: { service: 'novatech-assistant' },
});
```

---

## Exemplos: DO / DON'T

```typescript
// ❌ DON'T — logger local, sem invocationId, loga conteúdo sensível
async function queryHandler(req, context) {
  console.log('Received question:', req.body.question);  // PII
  const result = await runPipeline(req.body.question);
  console.log('Answer:', result.answer);                 // resposta do LLM
}

// ✅ DO — child logger com contexto, sem conteúdo sensível
import { logger } from '../../shared/logger';

async function queryHandler(req: HttpRequest, context: InvocationContext) {
  const log = logger.child({ invocationId: context.invocationId });
  log.info({ questionLength: req.body.question.length }, 'Request received');

  const start = Date.now();
  const result = await runPipeline(req.body.question, log);
  log.info({ durationMs: Date.now() - start, sourceCount: result.sourceDocuments.length }, 'Pipeline complete');
}
```

```typescript
// ❌ DON'T — loga detalhes do erro interno como string
} catch (e) {
  log.error('Search failed: ' + e.message);
}

// ✅ DO — passa o objeto Error para o pino serializar corretamente
} catch (e) {
  log.error({ err: e, durationMs: Date.now() - start }, 'Search failed');
  throw e;
}
```

```typescript
// ❌ DON'T — não mede duração, não indica qual operação falhou
log.info('Calling Azure OpenAI');
const response = await client.chat(...);
log.info('Done');

// ✅ DO — mede duração, loga metadados úteis (sem conteúdo)
const start = Date.now();
log.debug({ model: deploymentName, messageCount: messages.length }, 'Calling completion');
const response = await client.chat(...);
log.info({ durationMs: Date.now() - start, totalTokens: response.usage?.total_tokens }, 'Completion done');
```

---

## Anti-padrões

| Anti-padrão | Problema |
|---|---|
| `console.log/error` em qualquer arquivo | Não produz JSON estruturado; não carrega contexto |
| `pino({ ... })` instanciado em cada módulo | Configuração fragmentada; mudança de transporte requer editar N arquivos |
| Logar `question` ou `answer` | Potencial PII; viola diretrizes de dados do cliente NovaTech |
| `log.error(e.message)` em vez de `log.error({ err: e })` | Perde stack trace e campos customizados do `AppError` |
| Não criar child logger com `invocationId` no handler | Impossível correlacionar logs de um mesmo request no Azure Monitor |
