# SKILL: create-react-card

> **Nível:** Artifact
> **Depende de:** `react-components`, `typescript-conventions`

---

## Contexto

Receita para criar os componentes de card do painel web: o card de resposta do assistente (exibe `answer` + `sourceDocuments`) e o card de feedback (thumbs up/down). Ambos recebem dados como props — não fazem fetch internamente.

---

## Scaffolding

```
src/web/src/components/
├── QueryResultCard/
│   ├── QueryResultCard.tsx     ← card principal de resposta
│   ├── SourceList.tsx          ← lista de fontes documentais
│   └── QueryResultCard.module.css
└── FeedbackCard/
    ├── FeedbackCard.tsx        ← thumbs up/down + comentário opcional
    └── FeedbackCard.module.css
```

---

## Template: QueryResultCard

```tsx
// src/web/src/components/QueryResultCard/QueryResultCard.tsx
import type { QueryResponse } from '../../../../shared/types';
import { SourceList } from './SourceList';
import styles from './QueryResultCard.module.css';

interface QueryResultCardProps {
  response: QueryResponse;
}

export function QueryResultCard({ response }: QueryResultCardProps) {
  return (
    <div className={styles.card}>
      <p className={styles.answer}>{response.answer}</p>
      {response.sourceDocuments.length > 0 && (
        <SourceList sources={response.sourceDocuments} />
      )}
    </div>
  );
}
```

```tsx
// src/web/src/components/QueryResultCard/SourceList.tsx
import type { SourceDocument } from '../../../../shared/types';
import styles from './QueryResultCard.module.css';

interface SourceListProps {
  sources: SourceDocument[];
}

export function SourceList({ sources }: SourceListProps) {
  return (
    <ul className={styles.sourceList}>
      {sources.map((src) => (
        <li key={src.title} className={styles.sourceItem}>
          <span className={styles.sourceTitle}>{src.title}</span>
          <span className={styles.sourceDate}>{src.vigencyDate}</span>
        </li>
      ))}
    </ul>
  );
}
```

---

## Template: FeedbackCard

```tsx
// src/web/src/components/FeedbackCard/FeedbackCard.tsx
interface FeedbackCardProps {
  onFeedback: (rating: 'positive' | 'negative', comment?: string) => void;
  isSubmitting: boolean;
}

export function FeedbackCard({ onFeedback, isSubmitting }: FeedbackCardProps) {
  return (
    <div className={styles.card}>
      <button
        onClick={() => onFeedback('positive')}
        disabled={isSubmitting}
        aria-label="Resposta útil"
      >
        👍
      </button>
      <button
        onClick={() => onFeedback('negative')}
        disabled={isSubmitting}
        aria-label="Resposta não útil"
      >
        👎
      </button>
    </div>
  );
}
```

---

## Regras específicas destes componentes

- `QueryResultCard` nunca faz fetch — recebe `response` como prop. O componente pai gerencia estado de loading/error.
- `SourceList` usa `src.title` como `key` — o título é único por response (já deduplicado pela API).
- `FeedbackCard` recebe callback `onFeedback` — não chama a API diretamente. Isso permite reusar em contextos diferentes (painel web, modal).
- Componentes sem estado interno não usam `useState` — se tiver só props e render, é um componente puro.

---

## Anti-padrões

| Anti-padrão | Problema |
|---|---|
| `fetch` dentro do `QueryResultCard` | Componente de apresentação não deve gerenciar I/O |
| `key={index}` na lista de fontes | Index muda com reordenação; usar `src.title` que é estável |
| `onClick={() => callApi(feedback)}` no botão | Acopla o card à API; usar callback prop |
| Não desabilitar botões durante `isSubmitting` | Double-click envia dois feedbacks |
