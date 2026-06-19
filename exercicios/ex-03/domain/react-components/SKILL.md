# SKILL: react-components

> **Nível:** Domain
> **Depende de:** `typescript-conventions`

---

## Contexto

O painel web (`src/web/`) é uma aplicação React com TypeScript. Exibe as respostas do assistente com as fontes documentais, e coleta feedback dos atendentes (thumbs up/down). Os componentes devem ser funcionais, com props tipadas, e seguir o padrão de loading/error/data para chamadas assíncronas.

---

## Regras Prescritivas

- Componentes são `export function` (named) — exceto páginas que o React Router requer como default.
- Props são tipadas com `interface` (shape extensível), nunca `any` ou `React.FC<{}>`.
- Componentes que fazem fetch usam o padrão `{ data, isLoading, error }` — nunca retornam `null` silenciosamente em loading.
- Nenhum `console.log` — estados de debug usam `useEffect` com flag `DEBUG` ou React DevTools.
- Estilos inline (`style={{}}`) apenas para valores dinâmicos; classes fixas ficam no CSS module.

---

## Template de componente com estado assíncrono

```tsx
// src/web/src/components/QueryResult/QueryResult.tsx
import type { QueryResponse } from '../../../../shared/types';

interface QueryResultProps {
  response: QueryResponse | null;
  isLoading: boolean;
  error: string | null;
}

export function QueryResult({ response, isLoading, error }: QueryResultProps) {
  if (isLoading) return <div className={styles.loading}>Buscando resposta...</div>;
  if (error)     return <div className={styles.error}>{error}</div>;
  if (!response) return null;

  return (
    <div className={styles.container}>
      <p className={styles.answer}>{response.answer}</p>
      {response.sourceDocuments.length > 0 && (
        <SourceList sources={response.sourceDocuments} />
      )}
    </div>
  );
}
```

---

## Exemplos: DO / DON'T

```tsx
// ❌ DON'T — prop tipada com any, sem estado de loading
const QueryResult = ({ response }: { response: any }) => {
  return <div>{response.answer}</div>;  // lança se response for null
};

// ✅ DO — props tipadas, três estados cobertos
export function QueryResult({ response, isLoading, error }: QueryResultProps) {
  if (isLoading) return <LoadingSpinner />;
  if (error) return <ErrorMessage message={error} />;
  if (!response) return null;
  return <div>{response.answer}</div>;
}
```

```tsx
// ❌ DON'T — export default dificulta refactoring e tree-shaking
export default function SourceList({ sources }) { ... }

// ✅ DO — named export
export function SourceList({ sources }: SourceListProps) { ... }
```

---

## Anti-padrões

| Anti-padrão | Problema |
|---|---|
| `React.FC<Props>` como tipo do componente | Adiciona `children` implícito; preferir `(props: Props) => JSX.Element` |
| `useEffect` para buscar dados sem cleanup | Memory leak se componente desmontar antes da resposta |
| Estado de loading como `null` (vs boolean) | `if (!data)` não distingue "loading" de "sem dados" |
| `export default` em componentes reutilizáveis | Importador inventa nome arbitrário |
