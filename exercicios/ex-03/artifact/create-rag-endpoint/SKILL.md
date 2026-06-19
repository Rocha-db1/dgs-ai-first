# SKILL: create-rag-endpoint

> **Nível:** Artifact
> **Depende de:** `azure-functions-endpoint`, `azure-ai-search-integration`, `error-handling`, `logging-patterns`

---

## Contexto

Receita completa para criar um novo endpoint RAG no projeto. Combina: HTTP trigger (Azure Functions v4) → embedding → busca vetorial (Azure AI Search) → prompt builder → completion (GPT-4o) → response. Use esta skill quando precisar criar um endpoint que responde a perguntas com base nos documentos da NovaTech.

---

## Scaffolding de arquivos

```
src/functions/<nome>/
├── handler.ts          ← trigger + validação + orquestração
├── validator.ts        ← Zod schema de input/output
└── response-builder.ts ← monta QueryResponse com dedup de sources

src/services/ (reutilizados — NÃO duplicar):
├── embedder.ts         ← embedding via Azure OpenAI
├── search.ts           ← busca vetorial via Azure AI Search
├── prompt-builder.ts   ← monta messages[] respeitando context budget
└── completion.ts       ← GPT-4o call com retry
```

---

## Pipeline canônica

```typescript
// handler.ts — função de orquestração
async function runRagPipeline(input: QueryInput, log: pino.Logger): Promise<QueryResponse> {
  // 1. Embedding
  const vector = await createEmbedding(input.question, log);

  // 2. Busca vetorial
  const chunks = await searchDocuments(vector, 5, log);

  // 3. Prompt (respeitando context budget da ADR-0002)
  const systemPrompt = await readSystemPrompt();                // lê /prompts/system-prompt.md
  const messages = buildPrompt(systemPrompt, chunks, input.question);

  // 4. Completion
  const completion = await generateCompletion(messages, log);

  // 5. Response
  return buildResponse(completion.content, chunks);
}
```

---

## Critérios de aceite mínimos para qualquer endpoint RAG

- `POST /<rota>` com question válida → 200 com `{ answer, sourceDocuments }`
- `POST /<rota>` com body inválido → 400 com `{ error, details[] }`
- Falha no embedding → 500 com `{ error: "Internal server error" }` (sem detalhe interno)
- Busca com 0 resultados → 200 com `sourceDocuments: []`
- `sourceDocuments` sem duplicatas (deduplicado por `sourceDocument`)
- Context budget respeitado: prompt total ≤ 12K tokens

---

## Checklist antes de abrir PR

- [ ] `validator.ts` tem schema Zod para input e o tipo é derivado com `z.infer<>`
- [ ] Handler usa `authLevel: 'anonymous'`
- [ ] Pipeline envolve serviços reutilizados de `src/services/` — não duplicou lógica
- [ ] Logs com `invocationId` e duração em cada etapa
- [ ] Erro 500 não expõe mensagem interna
- [ ] Teste de integração criado com os 4 cenários obrigatórios (ver `create-integration-test`)
