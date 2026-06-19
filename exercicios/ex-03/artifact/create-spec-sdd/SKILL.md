# SKILL: create-spec-sdd

> **Nível:** Artifact
> **Depende de:** `adr-documentation`
> **Consumida por:** todos os papéis

---

## Contexto

Receita para criar os três artefatos SDD de um novo módulo: `requirements.md` (Product Specialist), `plan.md` (Tech Lead), `tasks.md` (Dev). Os três vivem em `specs/<slug-do-modulo>/`. A progressão é linear: requirements → plan → tasks. Nenhum artefato é criado sem o anterior estar aprovado.

---

## Estrutura dos artefatos

```
specs/<slug>/
├── requirements.md   ← O QUÊ e POR QUÊ (PS escreve, TL aprova)
├── plan.md           ← COMO tecnicamente (TL escreve, PS + Dev Sênior aprovam)
└── tasks.md          ← QUANTO e O QUÊ atomicamente (Dev gera com Copilot, TL aprova)
```

---

## Template: requirements.md

```markdown
# Requirements — [Nome do Módulo]

**Status:** [Rascunho | Em revisão | Aprovado]
**Autor:** [Product Specialist]
**Aprovado por:** [Tech Lead] em [data]

## Objetivo
[Uma frase: o que este módulo entrega e para quem.]

## Contexto
[Por que este módulo é necessário agora? Qual dor resolve?]

## Requisitos Funcionais
- RF-01: [o sistema deve...]
- RF-02: [o sistema deve...]

## Requisitos Não Funcionais
- RNF-01: Latência: [ex: P95 < 3s para queries]
- RNF-02: Disponibilidade: [ex: 99,5% seguindo SLA-2024]

## Critérios de Aceite (alto nível)
- [ ] Dado X, quando Y, então Z
- [ ] Dado X, quando Y, então Z

## Fora do escopo
- [o que explicitamente NÃO faz parte deste módulo]

## Referências
- [documentos da NovaTech relevantes, ADRs, etc.]
```

---

## Template: plan.md

```markdown
# Plan — [Nome do Módulo]

**Status:** [Rascunho | Em revisão | Aprovado]
**Autor:** [Tech Lead]
**Aprovado por:** [PS + Dev Sênior] em [data]

## Approach
[Descrição técnica da solução em parágrafos ou lista numerada de passos.]

## Technical Decisions
- [Decisão 1 e justificativa breve]
- [Decisão 2 e justificativa breve]

## Prior Decisions (referências a ADRs)
- [ADR-XXXX]: [decisão relevante]

## Componentes e arquivos
- `src/...` — [responsabilidade]
- `src/...` — [responsabilidade]

## Dependencies
- [O que precisa estar pronto antes deste módulo]
```

---

## Template: tasks.md

Ver skill `azure-functions-endpoint` + exercício 2.2 como referência de tasks atômicas.

Cada task tem: **ID**, **descrição**, **critérios de aceite verificáveis**, **dependências** (IDs de tasks), **estimativa** (P/M/G).

---

## Regras Prescritivas

- `requirements.md` não menciona tecnologia — é o QUÊ, não o COMO.
- `plan.md` referencia ADRs para decisões arquiteturais — não reinventa decisões já tomadas.
- `tasks.md` tem tasks atomicas: cada uma pode ser implementada e testada de forma independente.
- Critérios de aceite em `tasks.md` são verificáveis: especificam input, ação e output esperado.
- `"funcionar corretamente"` não é critério de aceite — especificar o comportamento exato.

---

## Anti-padrões

| Anti-padrão | Problema |
|---|---|
| Requirements com detalhes de implementação | Limita a solução técnica prematuramente |
| Plan sem referência a ADRs | Repete raciocínio já documentado ou contradiz decisões anteriores |
| Task com critério "validar que funciona" | Não verificável — por quem? Como? Em qual condição? |
| Criar tasks.md sem plan.md aprovado | Dev implementa sem saber o approach técnico decidido |
| Uma task de "implementar o módulo inteiro" | Não é atômica — impossível fazer code review incremental |
