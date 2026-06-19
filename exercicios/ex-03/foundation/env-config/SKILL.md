# SKILL: env-config

> **Nível:** Foundation
> **Depende de:** `typescript-conventions`

---

## Contexto

O projeto conecta a três serviços Azure (OpenAI, AI Search, Functions runtime) e um bot do Teams. Cada ambiente (dev local, staging, produção) tem endpoints e keys diferentes. Se `process.env.AZURE_SEARCH_ENDPOINT` não estiver definida e o código usa `as string`, o erro só aparece quando a rota de busca é chamada — não no startup. Com validação Zod no startup, a aplicação falha imediatamente com uma mensagem clara: "Missing required env: AZURE_SEARCH_ENDPOINT".

---

## Regras Prescritivas

- Toda variável de ambiente é lida **uma única vez** em `src/shared/config.ts`, validada com Zod, e exportada como objeto tipado.
- Nenhum outro arquivo usa `process.env` diretamente — apenas importa `config`.
- A validação usa `z.object({...}).parse(process.env)` — lança no startup se variável ausente.
- Segredos (API keys) nunca são logados, nem como parte de `config` em `log.debug`.
- Variáveis de ambiente locais ficam em `.env.local` (gitignored); `.env.example` documenta todas as variáveis necessárias com valores placeholder.

---

## Arquivo de configuração

```typescript
// src/shared/config.ts
import { z } from 'zod';

const ConfigSchema = z.object({
  AZURE_OPENAI_ENDPOINT:       z.string().url(),
  AZURE_OPENAI_API_KEY:        z.string().min(1),
  AZURE_OPENAI_DEPLOYMENT:     z.string().min(1),
  AZURE_SEARCH_ENDPOINT:       z.string().url(),
  AZURE_SEARCH_API_KEY:        z.string().min(1),
  AZURE_SEARCH_INDEX_NAME:     z.string().min(1),
  LOG_LEVEL:                   z.enum(['trace','debug','info','warn','error']).default('info'),
});

const parsed = ConfigSchema.safeParse(process.env);
if (!parsed.success) {
  // falha rápida com campo exato faltando
  throw new Error(`Missing required env vars: ${parsed.error.issues.map(i => i.path.join('.')).join(', ')}`);
}

export const config = {
  azure: {
    openai: {
      endpoint:   parsed.data.AZURE_OPENAI_ENDPOINT,
      apiKey:     parsed.data.AZURE_OPENAI_API_KEY,
      deployment: parsed.data.AZURE_OPENAI_DEPLOYMENT,
    },
    search: {
      endpoint:  parsed.data.AZURE_SEARCH_ENDPOINT,
      apiKey:    parsed.data.AZURE_SEARCH_API_KEY,
      indexName: parsed.data.AZURE_SEARCH_INDEX_NAME,
    },
  },
  logLevel: parsed.data.LOG_LEVEL,
} as const;
```

---

## Exemplos: DO / DON'T

```typescript
// ❌ DON'T — Copilot gera isso: leitura inline com cast
const client = new SearchClient(
  process.env.AZURE_SEARCH_ENDPOINT as string,
  process.env.AZURE_SEARCH_INDEX_NAME as string,
  new AzureKeyCredential(process.env.AZURE_SEARCH_API_KEY as string),
);
// falha em runtime com "Cannot read properties of undefined" se variável ausente

// ✅ DO — lê do config validado
import { config } from '../../shared/config';

const client = new SearchClient(
  config.azure.search.endpoint,
  config.azure.search.indexName,
  new AzureKeyCredential(config.azure.search.apiKey),
);
// se variável ausente, app não sobe e o erro mostra exatamente qual falta
```

```typescript
// ❌ DON'T — loga o objeto config inteiro (expõe API keys)
log.debug({ config }, 'App started');

// ✅ DO — loga apenas campos não-sensíveis
log.info({
  searchIndex: config.azure.search.indexName,
  openaiDeployment: config.azure.openai.deployment,
  logLevel: config.logLevel,
}, 'App started');
```

---

## Anti-padrões

| Anti-padrão | Problema |
|---|---|
| `process.env.X as string` | Falha em runtime sem mensagem clara |
| `process.env.X \|\| 'default'` para segredos | Silencia a ausência de credencial real; app sobe sem autenticar |
| Variáveis de ambiente em múltiplos arquivos | Mudança de nome requer busca global |
| `.env` commitado com valores reais | Exposição de segredos no histórico Git |
| Logar `config` completo | API keys aparecem em logs e potencialmente no Azure Monitor |
