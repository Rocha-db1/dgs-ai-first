/**
 * TASK-001 — HTTP trigger skeleton + validação de input
 *
 * Gerado com apoio do GitHub Copilot a partir do plan.md do query endpoint.
 * Cobre: Azure Functions v4, Zod, pino logging.
 * Pipeline completa será conectada na TASK-009.
 */

// src/functions/query/validator.ts
// ─────────────────────────────────────────────────────────────────────────────

import { z } from 'zod';

export const QueryInputSchema = z.object({
  question: z
    .string()
    .min(1, 'question is required')
    .max(1000, 'question must not exceed 1000 characters'),
  sessionId: z.string().uuid('sessionId must be a valid UUID').optional(),
});

export type QueryInput = z.infer<typeof QueryInputSchema>;

// src/functions/query/handler.ts
// ─────────────────────────────────────────────────────────────────────────────

import { app, HttpRequest, HttpResponseInit, InvocationContext } from '@azure/functions';
import pino from 'pino';

const logger = pino({
  level: process.env.LOG_LEVEL ?? 'info',
  base: { service: 'novatech-assistant', function: 'query' },
});

export async function queryHandler(
  req: HttpRequest,
  context: InvocationContext,
): Promise<HttpResponseInit> {
  const log = logger.child({ invocationId: context.invocationId });

  let rawBody: unknown;
  try {
    rawBody = await req.json();
  } catch {
    log.warn('Request body is not valid JSON');
    return {
      status: 400,
      jsonBody: { error: 'Request body must be valid JSON' },
    };
  }

  const parsed = QueryInputSchema.safeParse(rawBody);
  if (!parsed.success) {
    log.warn({ validationErrors: parsed.error.issues }, 'Request validation failed');
    return {
      status: 400,
      jsonBody: {
        error: 'Invalid request',
        details: parsed.error.issues.map((issue) => ({
          field: issue.path.join('.'),
          message: issue.message,
        })),
      },
    };
  }

  const { question, sessionId } = parsed.data;
  log.info({ questionLength: question.length, hasSession: !!sessionId }, 'Request validated');

  // TODO (TASK-009): conectar pipeline
  // const embedding = await createEmbedding(question);
  // const chunks = await searchDocuments(embedding);
  // const messages = buildPrompt(chunks, question);
  // const completion = await generateCompletion(messages);
  // const response = buildResponse(completion, chunks);
  // return { status: 200, jsonBody: response };

  return { status: 501, jsonBody: { error: 'Not yet implemented' } };
}

app.http('query', {
  methods: ['POST'],
  authLevel: 'function',
  route: 'query',
  handler: queryHandler,
});
