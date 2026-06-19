# SKILL: adr-documentation

> **Nível:** Domain
> **Depende de:** nenhuma skill de código

---

## Contexto

O projeto já tem 4 ADRs do cenário 1 (ADR-0001 a ADR-0004). Novos ADRs são escritos quando uma decisão arquitetural significativa precisa ser registrada e rastreada. A diferença entre "decisão que merece ADR" e "escolha de implementação" é: se a decisão afetar mais de um módulo, tiver alternativas viáveis descartadas, ou impactar SLA/segurança/custo, merece ADR.

**Nomenclatura:** `NNNN-titulo-em-kebab-case.md` em `docs/adr/`

---

## Template

```markdown
# ADR-NNNN — [Título da Decisão]

**Status:** [Proposto | Aceito | Substituído por ADR-XXXX | Depreciado]
**Data:** YYYY-MM-DD
**Autores:** [nomes]

## Contexto

[Qual é o problema ou força que motivou esta decisão? Qual é o estado atual? Qual é a pressão (técnica, negócio, prazo)?]

## Decisão

[A decisão tomada, em voz ativa. "Vamos usar X." "Adotamos Y."]

## Consequências

**Positivas:**
- [consequência boa]

**Negativas / trade-offs:**
- [o que perdemos ou complicamos com esta escolha]

**Neutras:**
- [mudanças que acontecem mas não são claramente boas ou ruins]

## Alternativas Consideradas

### Alternativa A — [nome]
[Descrição breve.] **Descartada porque:** [razão específica].

### Alternativa B — [nome]
[Descrição breve.] **Descartada porque:** [razão específica].

## Referências
- [link ou nome de documento relevante]
```

---

## Quando NÃO escrever um ADR

- Escolha de biblioteca utilitária sem impacto arquitetural (ex: qual lib de formatação de data usar).
- Mudança de implementação dentro de um módulo que não afeta contratos externos.
- Decisões temporárias de curto prazo que serão revistas em até 1 sprint.

---

## Regras Prescritivas

- Status `Aceito` requer revisão do Tech Lead **e** Product Specialist.
- Quando uma decisão muda, o ADR antigo recebe `Status: Substituído por ADR-XXXX` — nunca é editado retroativamente.
- A seção "Alternativas Consideradas" tem no mínimo 2 alternativas reais — não "fazer nada" como alternativa.
- A seção "Consequências Negativas" não pode estar vazia — toda decisão tem trade-offs.

---

## Anti-padrões

| Anti-padrão | Problema |
|---|---|
| ADR sem alternativas consideradas | Parece que só havia uma opção; perde a memória do raciocínio |
| Editar ADR aceito para mudar a decisão | Perde histórico; criar novo ADR que substitui o anterior |
| "Decidimos usar TypeScript porque é melhor" | Sem contexto de por que foi melhor *para este projeto* — referencia a ADR-0001 |
| Status "Proposto" por mais de 1 sprint | ADR em limbo; definir prazo para decisão ou descartar |
