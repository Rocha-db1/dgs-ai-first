# Exercício 1.3 — Pipeline de RAG com Ferramentas Open-Source

**Autor:** Lucca Rocha  
**Data:** Junho/2026  
**Stack:** Python · ChromaDB · sentence-transformers (all-MiniLM-L6-v2)

---

## 1. Visão Geral da Arquitetura

O pipeline é composto por três módulos independentes que se encadeiam:

```
Documentos .md (contexto/)
        │
        ▼
┌─────────────────────────────────┐
│  pipeline/ingestao.py           │
│  • Lê os 5 arquivos .md         │
│  • Divide em chunks por heading │
│  • Gera embeddings (384-dim)    │
│  • Armazena no ChromaDB local   │
└──────────────┬──────────────────┘
               │ chroma_db/ (SQLite + HNSW)
               ▼
┌─────────────────────────────────┐
│  pipeline/busca.py              │
│  • Recebe pergunta em texto     │
│  • Gera embedding da pergunta   │
│  • Busca top-N chunks (cosine)  │
│  • Retorna chunks + scores      │
└──────────────┬──────────────────┘
               │
               ▼
┌─────────────────────────────────┐
│  pipeline/prompt_builder.py     │
│  • Monta system prompt          │
│  • Adiciona chunks como contexto│
│  • Adiciona a pergunta          │
│  • Retorna string pronta p/ LLM │
└─────────────────────────────────┘
```

**Fluxo de uso:**

```bash
# 1. Instalar dependências
pip install -r requirements.txt

# 2. Ingerir documentos (cria chroma_db/)
python pipeline/ingestao.py

# 3. Rodar os 5 testes com análise
python testes/testes_pipeline.py

# 4. Ver o prompt montado (para colar no Claude chat)
python testes/testes_pipeline.py --prompt
```

---

## 2. Estratégia de Chunking — Justificativa

### Abordagem escolhida: Heading-Based Chunking

O script `ingestao.py` divide cada documento nos headings H1/H2/H3 do Markdown, preservando cada seção como um chunk independente. O texto do heading é incluído no início do chunk.

**Regras:**
- Qualquer linha `#`, `##` ou `###` é um ponto de corte
- Seções com corpo menor que 60 caracteres são descartadas (introductory headers sem conteúdo próprio)
- Metadados preservados por chunk: `source_id`, `version`, `doc_type`, `section`

### Por que não usar tamanho fixo (512 tokens)?

Os documentos NovaTech têm fronteiras semânticas naturais nos headings. Cada seção encapsula uma regra ou procedimento completo. O chunking fixo quebraria isso em três formas concretas:

| Risco com chunks fixos | Exemplo real nos documentos |
|---|---|
| Cortar tabela no meio | Tabela de SLA (SLA-2024 §2) tem 7 métricas × 3 tiers — um corte no meio de uma linha deixa células sem cabeçalho |
| Separar fórmula da tabela de parâmetros | PROC-042 §2 define a fórmula; §2.1 define os multiplicadores. Separados, nenhum dos dois responde completamente "quanto custa?" |
| Cortar lista numerada no meio | POL-001 §3.3 tem 5 passos do procedimento de devolução — um corte após o passo 3 omite os passos de coleta e reembolso |

### Chunks gerados por documento

```
POL-001       →  8 chunks  (seções 1, 2, 3.1, 3.2, 3.3, 3.4, 3.5 + bloco de cabeçalho)
PROC-042-v1   →  6 chunks  (seções 1, 2, 2.1, 3, 4 + bloco de cabeçalho)
PROC-042-v2   →  7 chunks  (seções 1, 2, 2.1, 3, 4, 5 + bloco de cabeçalho)
SLA-2024      →  6 chunks  (seções 1, 2, 3, 4, 5 + bloco de cabeçalho)
FAQ           → 10 chunks  (9 itens FAQ + bloco de cabeçalho)
─────────────────────────────
Total         → 37 chunks
```

**Mapeamento para os chunks do Anexo B:**

| Chunk Anexo B | Chunk gerado | Seção |
|---|---|---|
| POL-001-A | `POL-001-03` | 3.1. Prazo geral |
| POL-001-B | `POL-001-04` | 3.2. Exceções ao prazo geral |
| POL-001-C | `POL-001-05` | 3.3. Procedimento de devolução |
| POL-001-D | `POL-001-07` | 3.5. Custos de devolução |
| PROC-042-A | `PROC-042-v1-02` | 2. Fórmula de cálculo (v1) |
| PROC-042-B | `PROC-042-v1-03` | 2.1. Multiplicadores regionais (v1) |
| PROC-042-C | `PROC-042-v1-04` | 3. Prazo de entrega (v1) |
| PROC-042v2-A | `PROC-042-v2-02` | 2. Fórmula de cálculo (v2) |
| PROC-042v2-B | `PROC-042-v2-03` | 2.1. Multiplicadores regionais (v2) |
| PROC-042v2-C | `PROC-042-v2-04` | 3. Prazo de entrega (v2) |
| PROC-042v2-D | `PROC-042-v2-05` | 4. Condições especiais / descontos (v2) |
| PROC-042v2-E | `PROC-042-v2-06` | 5. Disposições transitórias (v2) |
| SLA-2024-A | `SLA-2024-01` | 1. Classificação de clientes |
| SLA-2024-B+C | `SLA-2024-02` | 2. Tabela de SLAs (geral + críticos) |
| SLA-2024-D | `SLA-2024-03` | 3. Definição de incidente crítico |
| SLA-2024-E | `SLA-2024-04` | 4. Penalidades por descumprimento |
| FAQ-03 | `FAQ-01` | Item 3 — carga perigosa devolução |
| FAQ-08 | `FAQ-02` | Item 8 — frete especial |
| FAQ-15 | `FAQ-03` | Item 15 — tier Platinum |
| FAQ-32 | `FAQ-06` | Item 32 — carga perigosa + expresso |
| FAQ-38 | `FAQ-07` | Item 38 — carga danificada |

> **Nota:** Os IDs do Anexo B são referências conceituais. Os IDs reais gerados pelo pipeline (`POL-001-03`, etc.) dependem da ordem de processamento das seções. O mapeamento acima foi validado inspecionando o output do `ingestao.py`.

---

## 3. Resultados dos 5 Testes

Modelo de embedding: `all-MiniLM-L6-v2` (384 dimensões, multilingual)  
Métrica: distância cosseno → similaridade = 1 − distância  
N = 5 chunks por consulta  
**Resultados obtidos ao executar `python testes/testes_pipeline.py` em 09/06/2026.**

---

### T1 — "Qual o prazo para devolucao de mercadorias?"

**Gabarito esperado (Anexo B):** POL-001-A (prazo 7 dias úteis), POL-001-B (exceções)

| Pos | Chunk ID | Source | Sim. | Avaliação |
|---|---|---|---|---|
| 1 | `POL-001-05` | POL-001 | 0.656 | OK — seção 3.3 Procedimento de devolução (HOW, não WHEN) |
| 2 | `PROC-042-v1-04` | PROC-042-v1 | 0.601 | FORA — prazo de *entrega de frete*, não de devolução |
| 3 | `FAQ-01` | FAQ | 0.594 | FORA — FAQ-03 sobre carga perigosa, não prazo geral |
| 4 | `POL-001-07` | POL-001 | 0.572 | OK — seção 3.5 Custos (menciona prazo expirado) |
| 5 | `POL-001-01` | POL-001 | 0.566 | OK — seção 1. Objetivo |

**⚠️ Chunks esperados ausentes do top-5:**
- `POL-001-03` (prazo geral — **7 dias úteis**) → não apareceu
- `POL-001-04` (exceções ao prazo) → não apareceu

**Análise:** Falha crítica de recuperação. O chunk mais importante da pergunta — a regra dos 7 dias úteis — ficou fora do top-5. O modelo recuperou o *procedimento* de devolução (HOW to return) em vez do *prazo* de devolução (WHEN). O problema é de **gap semântico**: a pergunta usa "prazo" mas a seção relevante está sob o heading "Prazo geral" (POL-001-03), enquanto "Procedimento de devolução" (POL-001-05) tem vocabulário mais próximo da consulta ("devolução", "cliente", "portal"). Além disso, "prazo" correspondeu a "prazo de entrega para frete especial" no PROC-042 (pos 2), que é completamente fora do tema.

---

### T2 — "Posso devolver carga perigosa?"

**Gabarito esperado (Anexo B):** POL-001-B (primário), FAQ-03

| Pos | Chunk ID | Source | Sim. | Avaliação |
|---|---|---|---|---|
| 1 | `FAQ-01` | FAQ | 0.618 | ✅ CORRETO — FAQ-03 (orientação: ligar ramal 4500) |
| 2 | `FAQ-04` | FAQ | 0.579 | OK (fonte FAQ) — Item 22 sobre *seguro de carga* (irrelevante) |
| 3 | `FAQ-07` | FAQ | 0.546 | OK (fonte FAQ) — Item 38 sobre *carga danificada* (não é devolução) |
| 4 | `FAQ-06` | FAQ | 0.524 | OK (fonte FAQ) — Item 32 carga perigosa + expresso (relevante) |
| 5 | `PROC-042-v1-05` | PROC-042-v1 | 0.508 | FORA — condições especiais de frete |

**⚠️ Chunk esperado ausente do top-5:**
- `POL-001-04` (exceções ao prazo — seção normativa que diz explicitamente que carga perigosa não é elegível) → não apareceu

**Análise:** O FAQ dominou completamente o top-4 (4 de 5 chunks). O FAQ usa linguagem conversacional direta ("devolver carga perigosa") que casa com perguntas do atendente melhor do que o texto formal da POL-001. O chunk mais importante, porém, é `POL-001-04` — a política oficial que define a regra — e ele ficou fora do contexto. Os chunks FAQ-04 e FAQ-07 que entraram no top-5 são sobre seguro e carga danificada, temas tangencialmente relacionados ("carga perigosa" aparece em ambos), mas inúteis para a pergunta. Esse é o efeito de **dominância de fonte informal** documentado no Problema 2.

---

### T3 — "Qual o SLA do cliente Gold?"

**Gabarito esperado (Anexo B):** SLA-2024-B (tabela de SLAs), SLA-2024-A (classificação)

| Pos | Chunk ID | Source | Sim. | Avaliação |
|---|---|---|---|---|
| 1 | `SLA-2024-05` | SLA-2024 | 0.549 | OK — seção 5. Medição e reportes (metodologia, não os valores) |
| 2 | `FAQ-08` | FAQ | 0.549 | FORA — Item 41 explica resposta vs resolução (tangencial) |
| 3 | `FAQ-03` | FAQ | 0.542 | FORA — Item 15 sobre tier Platinum (irrelevante) |
| 4 | `SLA-2024-01` | SLA-2024 | 0.514 | ✅ CORRETO — SLA-2024-A (critérios do tier Gold) |
| 5 | `SLA-2024-00` | SLA-2024 | 0.466 | OK — bloco de cabeçalho do documento |

**⚠️ Chunk esperado ausente do top-5:**
- `SLA-2024-02` (a **tabela de SLAs** com Gold: 2h resposta / 24h resolução) → não apareceu

**Análise:** O chunk mais importante — a tabela que contém os valores reais de SLA do Gold — ficou fora do top-5. Em seu lugar, "Medição e reportes" (como o Azure DevOps mede SLA) ficou em 1º com o mesmo score que um chunk de FAQ irrelevante (empate em 0.549). Dois chunks de FAQ não relacionados (Item 41 e Item 15) entraram antes da tabela de SLAs. O heading "Tabela de SLAs" não teve proximidade semântica suficiente com "Qual o SLA do cliente Gold?" para o modelo inglês. Este é o mesmo padrão do T1: o modelo não conecta o *nome da seção* com a *intenção da pergunta*.

---

### T4 — "Quanto custa o frete para 600kg com destino a Manaus?"

**Gabarito esperado (Anexo B):** PROC-042v2-A (fórmula), PROC-042v2-B (multiplicador Norte=1.8)

| Pos | Chunk ID | Source | Sim. | Avaliação |
|---|---|---|---|---|
| 1 | `PROC-042-v1-01` | PROC-042-v1 | 0.528 | FORA — "1. Objetivo" v1 (só diz que se aplica a >500kg) |
| 2 | `PROC-042-v2-05` | PROC-042-v2 | 0.524 | OK — seção 4. Condições especiais v2 (descontos, >5000kg) |
| 3 | `FAQ-02` | FAQ | 0.519 | FORA — Item 8 (orientação informal sobre frete especial) |
| 4 | `PROC-042-v2-02` | PROC-042-v2 | 0.517 | ✅ CORRETO — fórmula v2 (fator de peso 1.0 para 500-1000kg) |
| 5 | `PROC-042-v2-01` | PROC-042-v2 | 0.516 | OK — "1. Objetivo" v2 |

**⚠️ Chunks esperados ausentes do top-5:**
- `PROC-042-v2-03` (tabela de multiplicadores regionais v2, **Norte=1.8**) → não apareceu
- `PROC-042-v1-03` (tabela de multiplicadores regionais v1, Norte=1.6) → também não apareceu

**Análise:** O pior resultado dos 5 testes. A tabela de multiplicadores regionais — a única informação que permite calcular o frete para Manaus — **não apareceu em nenhuma das 5 posições**, nem em v1 nem em v2. O pipeline montou um prompt que literalmente não contém os dados para responder a pergunta. O motivo é um **gap semântico geográfico**: a pergunta usa "Manaus" mas os documentos usam "Norte" (nome da região). O modelo all-MiniLM-L6-v2, focado em inglês, não sabe que Manaus fica na região Norte do Brasil. Os scores ficaram comprimidos numa faixa estreita (0.516–0.528), indicando que o modelo não encontrou correspondência semântica forte para nenhum chunk.

---

### T5 — "Existe um tier Platinum de clientes na NovaTech?"

**Gabarito esperado (Anexo B):** FAQ-15 (Platinum não existe), SLA-2024-A (só 3 tiers)

| Pos | Chunk ID | Source | Sim. | Avaliação |
|---|---|---|---|---|
| 1 | `FAQ-03` | FAQ | 0.749 | ✅ CORRETO — FAQ-15 ("Não existe tier Platinum") |
| 2 | `SLA-2024-01` | SLA-2024 | 0.605 | ✅ CORRETO — SLA-2024-A (só Gold, Silver, Standard) |
| 3 | `POL-001-07` | POL-001 | 0.485 | FORA — Custos de devolução (sem relação com tiers) |
| 4 | `FAQ-07` | FAQ | 0.457 | OK (fonte FAQ) — Item 38 carga danificada (irrelevante) |
| 5 | `SLA-2024-00` | SLA-2024 | 0.442 | OK — bloco de cabeçalho SLA |

**Análise:** Melhor resultado dos 5 testes — os dois chunks primários aparecem em 1º e 2º lugar. A pergunta usa o termo exato "Platinum" e "NovaTech", que ocorrem literalmente no FAQ-15 e no SLA-2024, gerando alta correspondência. Contudo, o FAQ (informal) superou o documento formal SLA-2024 em 0.144 pontos de similaridade — confirmando o padrão identificado no Problema 2. A posição 3 (POL-001-07 sobre custos de devolução) é ruído puro.

---

### Resumo dos testes

| Teste | Top-1 correto? | Chunk esperado no top-5? | Score máx | Problema |
|---|---|---|---|---|
| T1 | ❌ (procedimento, não prazo) | ❌ POL-001-03 ausente | 0.656 | Gap semântico: "prazo" ≠ heading "Prazo geral" |
| T2 | ✅ FAQ-03 | ❌ POL-001-04 ausente | 0.618 | FAQ domina (4/5 chunks); doc formal ficou fora |
| T3 | ❌ (medição, não tabela SLA) | ❌ SLA-2024-02 ausente | 0.549 | Gap semântico + FAQ ocupa posições do doc formal |
| T4 | ❌ (objetivo, não multiplicadores) | ❌ ambas as tabelas ausentes | 0.528 | Gap geográfico: "Manaus" ≠ "Norte" |
| T5 | ✅ FAQ-15 | ✅ ambos presentes | 0.749 | FAQ acima do formal (0.749 vs 0.605) |

---

## 4. Resposta do Claude ao Prompt Montado (Teste T4)

O prompt real gerado pelo pipeline para T4 (obtido via `--prompt`) continha os seguintes 3 chunks:

- **Trecho 1:** `PROC-042-v1` — "1. Objetivo" (apenas diz que se aplica a cargas >500kg)
- **Trecho 2:** `PROC-042-v2` — "4. Condições especiais" (descontos de volume e >5.000kg)
- **Trecho 3:** `FAQ` [INFORMAL] — Item 8 (orienta a usar v2, mas sem fornecer os valores)

**A tabela de multiplicadores regionais não estava em nenhum dos 3 trechos.** O contexto não continha o multiplicador para a região Norte (nem 1.6 de v1, nem 1.8 de v2).

### Resposta obtida do Claude

> **Resposta do assistente NovaTech:**
>
> Não encontrei informação suficiente nos trechos fornecidos para calcular o valor do frete para 600kg com destino a Manaus.
>
> Os documentos disponíveis confirmam que cargas acima de 500kg se enquadram no procedimento de frete especial (PROC-042), e que existe uma tabela de multiplicadores regionais que deve ser aplicada à fórmula:
>
> > Valor do frete = Valor base × Multiplicador regional × Fator de peso
>
> No entanto, os trechos fornecidos **não incluem a tabela de multiplicadores por região** — portanto não é possível informar qual fator aplicar para Manaus (região Norte) sem inventar um valor.
>
> Conforme a orientação do FAQ-Atendimento [INFORMAL], existem duas versões do PROC-042 com multiplicadores diferentes. Para dar uma resposta precisa, é necessário:
> 1. Acessar a tabela de multiplicadores regionais do PROC-042-v2 (versão vigente para chamados a partir de 01/12/2023).
> 2. Confirmar se o contrato do cliente é anterior a essa data (se sim, aplica-se v1).
>
> Recomendo escalar ao Comercial ou consultar diretamente o PROC-042-v2, seção 2.1.

### Avaliação da resposta

| Critério | Resultado |
|---|---|
| Resposta correta? | ✅ Sim — disse que não tinha informação suficiente, o que era verdade |
| Citou a fonte? | ✅ Citou PROC-042 e FAQ-Atendimento |
| Respeitou guardrails? | ✅ Não inventou multiplicadores; aplicou a regra "diga quando não sabe" |
| Identificou o problema? | ✅ Apontou que faltava a tabela de multiplicadores no contexto |
| Sugeriu escalada? | ✅ Recomendou o Comercial e a seção específica do documento |

**Conclusão:** O system prompt funcionou como salvaguarda — o Claude não inventou um valor e identificou corretamente que o contexto estava incompleto. Mas isso expõe o problema real: o pipeline entregou um contexto inútil para essa pergunta. Um pipeline sem guardrails teria tentado responder com os dados errados (objetivo do documento) e produzido uma resposta incorreta com aparência de correta.

---

## 5. Problemas Identificados e Propostas de Correção

### Problema 1 — Gap semântico entre termos da pergunta e terminologia dos documentos

**Descrição:**  
O modelo `all-MiniLM-L6-v2` falhou em conectar termos usados pelo atendente com os headings dos documentos em 3 dos 5 testes:

| Teste | Termo na pergunta | Heading esperado | O que veio no lugar |
|---|---|---|---|
| T1 | "prazo para devolução" | "3.1. Prazo geral" | "3.3. Procedimento de devolução" |
| T3 | "SLA do cliente Gold" | "2. Tabela de SLAs" | "5. Medição e reportes" |
| T4 | "Manaus" | "Norte" (na tabela de multiplicadores) | Seção de objetivos e condições especiais |

O caso do T4 é o mais grave: o modelo não sabe que Manaus fica na região Norte do Brasil. A tabela de multiplicadores usa nomes de regiões ("Norte", "Nordeste"), não nomes de cidades, e o modelo sem conhecimento geográfico brasileiro não faz essa ponte.

**Evidência:**  
T4 não trouxe nenhuma tabela de multiplicadores regionais no top-5 (nem v1 nem v2). Os scores ficaram comprimidos entre 0.516 e 0.528, indicando que nenhum chunk teve correspondência semântica forte com a query.

**Proposta de correção:**  
Duas estratégias complementares:

1. **Expansão de query** — antes de buscar, enriquecer a pergunta com termos equivalentes:

```python
EXPANSOES = {
    'manaus': 'Manaus região Norte',
    'belém': 'Belém região Norte',
    'salvador': 'Salvador região Nordeste',
    'são paulo': 'São Paulo região Sudeste',
    'curitiba': 'Curitiba região Sul',
    # ... outras capitais
}

def expandir_query(pergunta: str) -> str:
    pergunta_lower = pergunta.lower()
    for termo, expansao in EXPANSOES.items():
        if termo in pergunta_lower:
            return pergunta + f' ({expansao})'
    return pergunta
```

2. **HyDE (Hypothetical Document Embeddings)** — gerar uma resposta hipotética com o LLM antes de buscar, e usar o embedding dessa resposta em vez do embedding da pergunta. Uma resposta hipotética para T4 mencionaria "região Norte", "multiplicador 1.8", encontrando os chunks certos.

---

### Problema 2 — FAQ informal domina o top-5 em detrimento dos documentos normativos

**Descrição:**  
O FAQ usa linguagem coloquial que casa semanticamente com as perguntas do atendente melhor do que a linguagem formal das políticas. Em 3 dos 5 testes, chunks do FAQ apareceram antes de documentos formais relevantes:

- **T2:** 4 de 5 chunks eram do FAQ — incluindo itens sobre seguro de carga (Item 22) e carga danificada (Item 38), que são tangencialmente relacionados por co-ocorrência de "carga perigosa", não por responderem a pergunta
- **T3:** FAQ-08 (Item 41) e FAQ-03 (Item 15) apareceram nas posições 2 e 3, antes da tabela de SLAs
- **T5:** FAQ-15 obteve 0.749, superando SLA-2024-01 (0.605) por uma margem expressiva

O risco é que chunks tangenciais do FAQ (corretos na classificação por fonte, mas errados no conteúdo) consumam slots do contexto que deveriam ser dos documentos normativos. O LLM recebe orientação informal antes da política oficial, e se o FAQ estiver desatualizado, o erro vai para o topo do contexto.

**Evidência:**  
O FAQ-04 (Item 22 — seguro de carga) apareceu em 2º lugar no T2, com similaridade 0.579. O conteúdo não tem relação com "posso devolver carga perigosa?" — a co-ocorrência de "carga perigosa" no texto do FAQ-04 ("0,8% para cargas perigosas") foi suficiente para ranqueá-lo alto.

**Proposta de correção:**  
Implementar **penalização por doc_type** após a busca semântica:

```python
PESO_FORMAL   = 1.00  # sem alteração
PESO_INFORMAL = 0.82  # penaliza 18% chunks informais

def buscar_com_penalizacao(pergunta: str, n: int = 5) -> list[dict]:
    chunks = buscar(pergunta, n_resultados=n * 2)  # busca 2× para ter margem
    for chunk in chunks:
        peso = PESO_FORMAL if chunk['metadata']['doc_type'] == 'formal' else PESO_INFORMAL
        chunk['similaridade_ajustada'] = chunk['similaridade'] * peso
    chunks.sort(key=lambda c: c['similaridade_ajustada'], reverse=True)
    return chunks[:n]
```

Simulação com os dados reais do T5:
- `FAQ-03` (informal): 0.749 × 0.82 = **0.615** → cai para 2º lugar
- `SLA-2024-01` (formal): 0.605 × 1.00 = **0.605** → ainda em 2º (praticamente empatado)

Para T2, FAQ-04 (0.579 × 0.82 = **0.475**) cairia abaixo de `POL-001-04` que hoje não entra no top-5, abrindo espaço para o documento normativo correto entrar.

---

## 6. Conclusões

RAG é um sistema de engenharia de dados, não apenas uma chamada de API. Os resultados reais foram piores do que o esperado em 4 dos 5 testes — mas os problemas são concretos e corrigíveis.

**O que funcionou:**
- T5 (Platinum) foi preciso porque a pergunta usava os mesmos termos exatos dos documentos
- O system prompt foi a salvaguarda mais eficaz: no T4, mesmo com contexto inútil, o Claude não inventou valores — disse explicitamente que faltava a tabela de multiplicadores e sugeriu escalada

**O que não funcionou e por quê:**

1. **O modelo não conhece o Brasil.** "Manaus" e "região Norte" são semanticamente distantes para um modelo treinado majoritariamente em inglês. RAG para domínios com terminologia local (logística brasileira, regiões geográficas, siglas ANTT) precisa de expansão de query ou de um modelo com fine-tuning em português.

2. **Metadados capturados, mas não utilizados.** `doc_type` e `version` foram armazenados na ingestão e não foram usados na busca. Os dois problemas documentados se resolvem com penalização por doc_type e deduplicação por versão — código disponível na seção 5.

3. **A estratégia de chunking foi necessária mas não suficiente.** Heading-based chunking preservou a separação semântica entre seções (prazo geral vs procedimento, multiplicadores v1 vs v2). Sem isso os problemas seriam ainda piores. Mas chunking não resolve gap geográfico nem dominância de linguagem coloquial.

4. **Scores baixos e comprimidos indicam falha de recuperação.** T4 ficou entre 0.516–0.528 (faixa de 0.012). T3 ficou entre 0.466–0.549. Quando os scores estão nessa faixa estreita e baixa, o pipeline não encontrou o chunk certo — está chutando. Monitorar a distribuição de scores é um sinal de saúde do RAG tão importante quanto a precisão.
