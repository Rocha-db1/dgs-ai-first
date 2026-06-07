# Análise de Viabilidade Técnica — Assistente Corporativo RAG NovaTech

**Autor:** Arquitetura de IA  
**Data:** 06/06/2026  
**Versão:** 1.0  
**Status:** Rascunho para revisão

---

## Sumário Executivo

A NovaTech apresenta um cenário **viável, mas tecnicamente exigente** para implementação de um assistente corporativo baseado em RAG. A heterogeneidade das fontes de dados (SharePoint, Confluence, Excel, PDFs textuais e digitalizados), combinada com a presença de documentos conflitantes (como os dois PROC-042 coexistentes) e lacunas de cobertura documentacional, torna a arquitetura de ingestão e recuperação o principal fator crítico de sucesso — não o modelo de linguagem em si.

A análise a seguir estima que a base completa de 1.250 documentos represente entre **15 e 60 milhões de tokens**, tornando a abordagem de "context stuffing" inviável e o RAG com recuperação seletiva a única estratégia sustentável.

---

## 1. Desafios Técnicos por Tipo de Fonte

### 1.1 SharePoint

| Desafio | Descrição | Impacto |
|---------|-----------|---------|
| Versionamento implícito | Múltiplas versões de um mesmo documento coexistem sem marcação de obsolescência (caso PROC-042 v1 e v2) | Alto — risco de contradições no retrieval |
| Permissões granulares | Documentos com ACL por grupo/usuário exigem filtros de segurança no retrieval | Alto — vazamento de dados sensíveis |
| Formatos heterogêneos | `.docx`, `.pptx`, `.xlsx`, `.pdf` e páginas Wiki convivem no mesmo repositório | Médio — necessidade de parsers distintos |
| Metadados ausentes | Campos como "vigente/obsoleto" frequentemente não preenchidos | Alto — ambiguidade documental |

**Estratégia:** Usar Microsoft Graph API para extração incremental com delta tokens. Mapear metadados de modified_date, author e content_type como campos indexáveis no banco vetorial.

### 1.2 Confluence

| Desafio | Descrição | Impacto |
|---------|-----------|---------|
| Estrutura de páginas aninhadas | Hierarquias pai/filho que carregam contexto implícito | Médio — chunks filhos perdem contexto sem referência ao pai |
| Conteúdo dinâmico e macros | Tabelas geradas por macros Confluence não são texto estático | Alto — invisíveis para parsers padrão |
| Links internos | Referências cruzadas entre páginas criam dependências de recuperação | Médio — necessário grafo de dependências |
| Comentários e versões antigas | O histórico de edições pode contaminar o índice com informações revogadas | Médio — extrair apenas a versão atual |

**Estratégia:** Exportar via REST API do Confluence, extraindo apenas a versão atual (`version.when` mais recente). Preservar o breadcrumb de navegação (Space > Parent > Página) como metadado para enriquecer o chunk.

### 1.3 Planilhas Excel

Este é o **tipo de fonte mais complexo** do conjunto. Planilhas apresentam desafios únicos que parsers de texto padrão não tratam adequadamente.

| Desafio | Descrição | Impacto |
|---------|-----------|---------|
| Contexto relacional de células | O significado de uma célula depende de cabeçalhos de linha E coluna | Alto — chunking linear destrói o contexto tabular |
| Fórmulas sem valor calculado | Células com `=VLOOKUP(...)` precisam ser resolvidas antes da ingestão | Alto — o LLM não resolve fórmulas |
| Múltiplas abas | Uma planilha pode ter 15 abas com dados relacionados entre si | Médio — cada aba requer tratamento independente |
| Tabelas de tarifas (caso NovaTech) | Tabelas como a de multiplicadores de frete exigem serialização estruturada | Crítico — erro aqui causa cálculos incorretos |

**Estratégia de serialização para tabelas:**

Em vez de converter células em texto linear, serializar em formato estruturado que preserve relações bidimensionais:

```
# Tabela: Multiplicadores Regionais (PROC-042-v2, nov/2023)
Região: Sul | Multiplicador: 1.3
Região: Sudeste | Multiplicador: 1.1
Região: Centro-Oeste | Multiplicador: 1.4
Região: Nordeste | Multiplicador: 1.5
Região: Norte | Multiplicador: 1.8
```

Este formato é mais recuperável semanticamente do que CSV puro ou representação matricial.

### 1.4 PDFs Textuais (com tabelas complexas)

| Desafio | Descrição | Impacto |
|---------|-----------|---------|
| Extração de tabelas | Bibliotecas como PyMuPDF extraem texto linearizado, quebrando estrutura tabular | Alto |
| Cabeçalhos e rodapés repetidos | Numerações de página, logos e rodapés são ingeridos como conteúdo | Baixo-Médio — ruído no retrieval |
| Multi-coluna | Layouts de duas colunas são lidos em sequência incorreta | Médio |
| Quebras de parágrafo artificiais | Hifenizações e quebras mid-sentence introduzem ruído | Baixo |

**Ferramentas recomendadas:** `pdfplumber` para extração de tabelas (detecta bounding boxes), `unstructured.io` com estratégia `hi_res` para documentos com layouts complexos, ou `Azure Document Intelligence` para casos críticos.

### 1.5 PDFs Digitalizados por OCR

Este é o **maior risco de qualidade** do pipeline.

| Desafio | Descrição | Impacto |
|---------|-----------|---------|
| Qualidade variável do OCR | Erros de reconhecimento introduzem tokens inválidos que fragmentam o retrieval semântico | Crítico |
| Documentos inclinados ou com baixa resolução | Degradam a qualidade do OCR de forma não-uniforme | Alto |
| Tabelas em documentos escaneados | Praticamente irrecuperáveis com OCR padrão sem modelo de layout | Alto |
| Idioma e fontes especiais | Documentos com siglas técnicas (CT-e, ANTT) podem ser lidos incorretamente | Médio |

**Estratégia:** Implementar um pipeline de pré-processamento com:
1. Detecção de qualidade da imagem (DPI, inclinação) antes do OCR
2. Uso de `Azure Document Intelligence` ou `Google Document AI` com modelo específico para documentos logísticos
3. Score de confiança OCR por página — chunks com confiança < 80% recebem flag `low_confidence: true` e são excluídos de respostas críticas
4. Human-in-the-loop para documentos com score médio < 70%

---

## 2. Estimativa de Volume em Tokens

### 2.1 Premissas

| Parâmetro | Valor adotado | Justificativa |
|-----------|---------------|---------------|
| Total de documentos | 1.250 | Dado fornecido |
| Distribuição estimada de tipos | 40% SharePoint/Confluence (textuais), 25% Excel, 20% PDFs textuais, 15% PDFs OCR | Estimativa conservadora para empresa de logística |
| Tokens por página (texto corrido) | 400–600 tokens | Padrão BPE para português técnico |
| Páginas médias por documento textual | 8–15 páginas | Variação entre POLs, PROCs e FAQs |
| Overhead de metadados por chunk | ~50 tokens | Título, fonte, versão, data, IDs |

### 2.2 Cálculo por Categoria

**Documentos textuais (SharePoint, Confluence, PDFs textuais) — 750 documentos:**
```
750 docs × 12 páginas médias × 500 tokens/página = 4.500.000 tokens
Faixa: 2,7M – 6,75M tokens
```

**Planilhas Excel — 312 documentos:**
```
Planilhas simples: 200 docs × 1.000 tokens médios = 200.000 tokens
Planilhas complexas (tabelas de tarifas, relatórios): 112 docs × 5.000 tokens = 560.000 tokens
Subtotal Excel: ~760.000 tokens
Faixa: 500K – 2M tokens (alta variância — planilhas podem ter 100K tokens sozinhas)
```

**PDFs digitalizados por OCR — 188 documentos:**
```
188 docs × 10 páginas médias × 450 tokens/página = 846.000 tokens
Overhead de qualidade de OCR: +20% de tokens ruidosos
Faixa efetiva: 700K – 2M tokens
```

### 2.3 Volume Total Estimado

| Cenário | Tokens |
|---------|--------|
| **Mínimo** (documentos curtos, poucos Excel complexos) | ~15 milhões |
| **Médio** (premissas centrais) | ~30 milhões |
| **Máximo** (documentos longos, muitos Excel densos, PDFs extensos) | ~60 milhões |

> **Conclusão:** A base da NovaTech representa entre **15M e 60M tokens** — 117 a 468 vezes maior do que a janela de contexto de um modelo de 128k tokens. Ingestão total na janela é estruturalmente inviável.

---

## 3. Avaliação da Janela de Contexto de 128K Tokens

### 3.1 Por que 128K não é suficiente

Modelos como GPT-4o, Claude 3.5 Sonnet ou Gemini 1.5 Pro oferecem janelas de 128K a 1M tokens. Mesmo no caso extremo de 1M tokens:

```
60.000.000 tokens da base NovaTech
÷ 1.000.000 tokens (janela máxima hipotética)
= 60 chamadas de contexto completo

Custo estimado (GPT-4o, $2.50/1M input tokens):
60M tokens × $2.50 = $150 por consulta com base completa
```

Além do custo proibitivo, há **problemas qualitativos** estruturais:

### 3.2 Conceito de Orçamento de Contexto

O orçamento de contexto é a **alocação planejada de tokens** dentro da janela disponível para cada componente da requisição:

```
Janela total disponível: 128.000 tokens
├── System prompt (instruções, persona, regras): 2.000 tokens (~1,6%)
├── Chunks recuperados pelo RAG: 8.000–12.000 tokens (~6–9%)
├── Histórico de conversa (últimos N turnos): 4.000 tokens (~3%)
├── Query do usuário: 200 tokens (~0,2%)
└── Reserva para output (geração): 2.000–4.000 tokens (~2–3%)
                                    ─────────────────────
Total consumido: ~16.200–22.200 tokens (13–17% da janela)
```

**Insight crítico:** Mesmo tendo 128K disponíveis, usar mais de 16–20K de contexto raramente melhora a qualidade da resposta e frequentemente a degrada (ver seção 6 — Lost in the Middle). O orçamento deve ser respeitado como limite operacional, não como teto teórico.

### 3.3 Limitações Práticas da Janela Grande

| Limitação | Descrição |
|-----------|-----------|
| **Latência** | Processar 100K tokens aumenta latência de ~1s para 8–15s (inaceitável em atendimento ao cliente) |
| **Custo** | Input tokens têm custo linear — contexto 10× maior = custo 10× maior |
| **Lost in the middle** | Informações no meio da janela são sistematicamente sub-ponderadas pelo attention mechanism |
| **Foco degradado** | LLMs com contexto muito grande tendem a "distrair-se" com informação irrelevante |
| **Cache miss** | Contextos variáveis por query inviabilizam prompt caching (que exige prefixo estático) |

---

## 4. Context Engineering Aplicado ao Cenário NovaTech

Context Engineering é a disciplina de **projetar deliberadamente o que entra na janela de contexto**, na ordem certa, no volume certo, para maximizar a qualidade da geração.

### 4.1 Princípios Aplicados

**Princípio 1 — Relevância sobre completude**

Não recuperar tudo que existe sobre um tópico. Recuperar apenas o que é necessário para responder esta pergunta específica.

*Aplicação NovaTech:* Uma pergunta sobre prazo de devolução não deve trazer chunks sobre cálculo de frete especial, mesmo que ambos existam na base.

**Princípio 2 — Hierarquia de confiança de fontes**

Documentos formais (POL, PROC, SLA) têm precedência sobre informações informais (FAQ). Isso deve ser codificado como metadado e como instrução no system prompt.

```
Hierarquia NovaTech:
1. Documentos normativos (POL-XXX) — fonte primária
2. Procedimentos operacionais (PROC-XXX) — fonte primária
3. SLAs contratuais (SLA-XXXX) — fonte primária
4. FAQs internos — fonte secundária, apenas quando não há cobertura formal
```

**Princípio 3 — Conflito explícito é melhor do que silêncio**

Quando o retrieval trouxer o PROC-042 v1 e v2 simultaneamente, o assistente deve **reconhecer explicitamente o conflito** e acionar o protocolo de escalação — não escolher um dos valores silenciosamente.

*Implementação:* Detectar chunks com o mesmo `doc_id_base` mas `version` diferente. Quando presentes juntos no contexto, inserir instrução dinâmica: `"Atenção: foram encontradas versões conflitantes do documento PROC-042. Apresente ambas ao atendente e solicite confirmação."`.

**Princípio 4 — Conteúdo ausente deve ser declarado**

Quando o retrieval não retorna nenhum chunk relevante (ex: frete padrão < 500kg), o assistente deve dizer explicitamente que a informação não está disponível na base documentada — não inferir ou aluci nar.

**Princípio 5 — Ordenação posicional dos chunks**

Chunks de maior relevância semântica devem ser posicionados no início e no fim do bloco de contexto, nunca no meio (mitigação de lost in the middle).

### 4.2 Template de Contexto Estruturado

```
[SYSTEM]
Você é o assistente de suporte da NovaTech. Responda com base EXCLUSIVAMENTE 
nos documentos abaixo. Se a informação não estiver disponível, diga explicitamente.
Hierarquia de fontes: POL > PROC > SLA > FAQ. Documentos FAQ são secundários.

[DOCUMENTOS RECUPERADOS]
--- DOCUMENTO 1 (relevância: 0.94) ---
Fonte: POL-001, Seção 3.1 | Tipo: Normativo | Versão: 3.1 | Data: 15/01/2024
Conteúdo: O cliente pode solicitar a devolução em até 7 dias úteis...

--- DOCUMENTO 2 (relevância: 0.87) ---
Fonte: POL-001, Seção 3.2 | Tipo: Normativo | Versão: 3.1
⚠️ ATENÇÃO: Este chunk contém exceções à regra geral acima.
Conteúdo: Cargas perigosas NÃO são elegíveis para devolução padrão...

[HISTÓRICO RECENTE]
Atendente: O cliente quer devolver uma carga de gás.

[PERGUNTA]
Qual o procedimento correto para devolução desta carga?
```

---

## 5. Estratégia de Chunking Recomendada

### 5.1 Parâmetros de Chunking

| Parâmetro | Valor recomendado | Justificativa |
|-----------|-------------------|---------------|
| Tamanho do chunk | 400–600 tokens | Equilibrio entre especificidade (retrieval preciso) e contexto suficiente para o LLM |
| Overlap | 15–20% (~80–100 tokens) | Evita quebrar regras de negócio em fronteiras de chunk |
| Chunk mínimo | 100 tokens | Evitar chunks de cabeçalho ou rodapé sem conteúdo útil |
| Chunk máximo | 800 tokens | Para seções excepcionalmente densas (ex: tabelas completas) |

### 5.2 Técnica Hierárquica (Parent-Child Chunking)

Para o caso NovaTech, recomenda-se uma abordagem em dois níveis:

```
Documento: POL-001 (Política de Devolução)
│
├── Parent chunk: Seção 3 — Regras de Devolução (1.200 tokens)
│   Usado para: contexto amplo quando o LLM precisa entender a seção completa
│
├── Child chunk A: Seção 3.1 — Prazo geral (120 tokens)
│   Usado para: retrieval preciso sobre "qual o prazo?"
│
├── Child chunk B: Seção 3.2 — Exceções (280 tokens)
│   Usado para: retrieval preciso sobre "posso devolver carga perigosa?"
│
└── Child chunk C: Seção 3.3 — Procedimento (340 tokens)
    Usado para: retrieval preciso sobre "como abrir chamado de devolução?"
```

**Funcionamento:** O retrieval ocorre nos child chunks (mais específicos). Quando um child chunk é selecionado, o sistema busca o parent chunk correspondente e o inclui no contexto com marcação especial `[CONTEXTO AMPLIADO]`. Isso reduz falsos negativos por fragmentação.

### 5.3 Metadados Obrigatórios por Chunk

```json
{
  "chunk_id": "POL-001-SEC3.2-001",
  "doc_id": "POL-001",
  "doc_id_base": "POL-001",
  "version": "3.1",
  "doc_type": "normativo",
  "source_system": "sharepoint",
  "section_path": "3 > 3.2",
  "section_title": "Exceções ao prazo geral",
  "last_updated": "2024-01-15",
  "author_org": "Diretoria de Operações",
  "tags": ["devolução", "carga perigosa", "exceção"],
  "is_latest_version": true,
  "superseded_by": null,
  "confidence_score": null,
  "parent_chunk_id": "POL-001-SEC3-000"
}
```

### 5.4 Estratégias Especiais por Tipo de Conteúdo

**Tabelas de multiplicadores (Excel/PROC-042):**
Serializar cada linha como um chunk próprio com referência cruzada à versão do documento:
```
chunk: "Multiplicador regional Sudeste = 1.1 [PROC-042-v2, nov/2023]"
chunk: "Multiplicador regional Sudeste = 1.0 [PROC-042-v1, mar/2023] ⚠️ VERSÃO ANTERIOR"
```

**SLAs por tier:**
Criar chunks compostos que agrupam métricas de um tier completo:
```
chunk: "SLA Gold: resposta geral 2h, resolução geral 24h, resposta crítico 30min, resolução crítico 4h"
```
Evitar fragmentar em chunks menores que separem "resposta" de "resolução" — perde-se a completude do SLA.

**Documentos FAQ:**
Cada item do FAQ = um chunk, com metadado explícito `doc_type: "faq-informal"` e `validation_status: "not_validated"`.

---

## 6. O Fenômeno "Lost in the Middle" e Suas Implicações

### 6.1 O que é

Pesquisas de Stanford e outros grupos demonstraram que LLMs baseados em attention têm desempenho sistematicamente inferior ao recuperar informações posicionadas no **meio** de contextos longos, em comparação com informações no início ou no fim da janela.

Curva típica de desempenho por posição (recuperação de fato específico):
```
Início do contexto (tokens 0–2K):      ~90% de acurácia
Meio do contexto (tokens 4K–8K):       ~60–70% de acurácia  ← perda significativa
Final do contexto (tokens 10K–12K):    ~85% de acurácia
```

### 6.2 Impacto Direto no Cenário NovaTech

**Cenário crítico:** Uma query sobre "prazo de devolução de carga perigosa" retorna 5 chunks. Se o chunk com a regra de exceção (POL-001-B: "cargas perigosas NÃO são elegíveis") for posicionado no meio do bloco de contexto, o LLM tem ~30% de chance de ignorá-lo e responder com a regra geral de 7 dias úteis — uma resposta tecnicamente incorreta com alto impacto operacional.

### 6.3 Estratégias de Mitigação

**Estratégia 1 — Reranking com posicionamento estratégico**

Após o retrieval inicial, aplicar um reranker (ex: Cohere Rerank, BGE-Reranker) e então organizar os chunks com:
- Chunks de **maior relevância** no início e no final do bloco de contexto
- Chunks de **contexto de suporte** no meio
- Chunks com **flags de exceção ou contradição** sempre no início

**Estratégia 2 — Número máximo de chunks**

Limitar o retrieval a **3–5 chunks** por query. Mais chunks aumentam o risco de lost in the middle sem melhorar a qualidade proporcional. Para queries multi-domínio (ex: "prazo de devolução + frete especial + SLA"), usar retrieval em múltiplas rodadas com fusão controlada.

**Estratégia 3 — Sumarização prévia (Map-Reduce)**

Para queries que genuinamente exigem mais de 5 chunks, implementar um estágio de sumarização intermediário:
1. Cada chunk é processado individualmente: "Que informação relevante este trecho contém para a pergunta X?"
2. As sumarizações parciais (menores, ~100 tokens cada) são concatenadas para geração final
3. Isso reduz o contexto final em 60–70% sem perda crítica de informação

**Estratégia 4 — Self-RAG / Verificação pós-geração**

Após gerar a resposta, um segundo prompt verifica: "A resposta contradiz algum dos documentos fornecidos? Há informações ausentes que foram omitidas?" Se sim, regenerar com instrução explícita sobre o ponto falho.

---

## 7. Arquitetura RAG Recomendada

### 7.1 Visão Geral

```
┌─────────────────────────────────────────────────────────────────┐
│                    PIPELINE DE INGESTÃO                         │
│                                                                 │
│  SharePoint  Confluence  Excel  PDFs textuais  PDFs OCR        │
│      │           │         │          │              │          │
│      └───────────┴─────────┴──────────┴──────────────┘         │
│                            │                                    │
│                   Document Extractors                           │
│            (Graph API, Confluence REST, openpyxl,              │
│             pdfplumber, Azure Document Intelligence)            │
│                            │                                    │
│                   Pre-processing Layer                          │
│         (limpeza, remoção de ruído, detecção de conflitos,     │
│          serialização de tabelas, detecção de versões)          │
│                            │                                    │
│                    Chunking Engine                              │
│         (parent-child, 400–600 tokens, 15% overlap,            │
│          metadados enriquecidos, validação de chunk mínimo)     │
│                            │                                    │
│                   Embedding Model                               │
│       (text-embedding-3-large ou multilingual-e5-large)         │
│                            │                                    │
│            ┌───────────────┴───────────────┐                   │
│            │                               │                   │
│      Vetorial Store              Keyword Index                  │
│   (Azure AI Search /          (BM25 / Azure Cognitive           │
│    pgvector / Qdrant)           Search full-text)               │
└─────────────────────────────────────────────────────────────────┘
                              │
┌─────────────────────────────────────────────────────────────────┐
│                    PIPELINE DE RECUPERAÇÃO                      │
│                                                                 │
│  Query do Atendente                                             │
│       │                                                         │
│  Query Analysis                                                 │
│  (classificação de domínio, detecção de entidades:             │
│   tipo de cliente, tipo de carga, operação solicitada)          │
│       │                                                         │
│  ┌────┴───────────────────────────────┐                        │
│  │         Retrieval Híbrido          │                        │
│  │                                   │                        │
│  │  Semantic Search    BM25 Search   │                        │
│  │  (embeddings)       (keywords)    │                        │
│  │       └──────────────┘            │                        │
│  │         Fusion (RRF)              │                        │
│  └────────────────────────────────────┘                        │
│       │                                                         │
│  Metadata Filtering                                             │
│  (filtrar por doc_type, version, is_latest_version)             │
│       │                                                         │
│  Reranker                                                       │
│  (Cohere Rerank ou cross-encoder local)                         │
│       │                                                         │
│  Conflict Detection                                             │
│  (verificar se chunks retornados têm versões conflitantes)      │
│       │                                                         │
│  Context Assembly                                               │
│  (ordenação estratégica: maior relevância início+fim,           │
│   inserção de parent chunks quando necessário,                  │
│   injeção de warnings de conflito)                              │
└─────────────────────────────────────────────────────────────────┘
                              │
┌─────────────────────────────────────────────────────────────────┐
│                    PIPELINE DE GERAÇÃO                          │
│                                                                 │
│  Context Budget Manager                                         │
│  (garantir que system + chunks + histórico + query ≤ 16K tokens)│
│       │                                                         │
│  LLM (GPT-4o / Claude 3.5 Sonnet)                             │
│       │                                                         │
│  Post-generation Validation                                     │
│  (verificar se resposta cita fonte, detectar alucinação,        │
│   verificar se contradição documentada foi tratada)             │
│       │                                                         │
│  Response Formatting                                            │
│  (resposta estruturada: ação recomendada + fonte citada +       │
│   avisos de limitação quando aplicável)                         │
└─────────────────────────────────────────────────────────────────┘
```

### 7.2 Escolha de Embeddings

| Modelo | Dimensões | Custo | Suporte PT-BR | Recomendação |
|--------|-----------|-------|---------------|--------------|
| `text-embedding-3-large` (OpenAI) | 3.072 | $0.13/1M tokens | Bom | ✅ Para produção com Azure OpenAI |
| `multilingual-e5-large` (Microsoft) | 1.024 | Gratuito (self-hosted) | Excelente | ✅ Para redução de custo com qualidade |
| `voyage-multilingual-2` (Voyage AI) | 1.024 | $0.06/1M tokens | Muito bom | ✅ Melhor custo-benefício |
| `text-embedding-ada-002` (OpenAI) | 1.536 | $0.10/1M tokens | Razoável | ❌ Geração anterior, evitar |

**Recomendação para NovaTech:** `multilingual-e5-large` hospedado no Azure ML, com fallback para `text-embedding-3-large` via API. Documentos de logística com jargão técnico (CT-e, ANTT, tiering) se beneficiam de modelos fine-tunados em domínio, o que é uma evolução planejável para fase 2.

### 7.3 Banco Vetorial

| Opção | Retrieval Híbrido | Filtros de Metadados | Custo | Recomendação |
|-------|-------------------|----------------------|-------|--------------|
| Azure AI Search | Nativo (semântico + BM25) | Avançados | Médio | ✅ Melhor integração com stack Microsoft |
| pgvector (PostgreSQL) | Via extensão + full-text | SQL padrão | Baixo | ✅ Se já existe infraestrutura PG |
| Qdrant | Nativo + payload filters | Muito bom | Baixo (self-hosted) | ✅ Para equipes DevOps-first |
| Pinecone | Nativo | Básico | Alto | ❌ Vendor lock-in sem vantagem clara |

**Recomendação:** Azure AI Search — dado que a NovaTech já usa SharePoint (ecossistema Microsoft), a integração de permissões e autenticação via Azure AD simplifica significativamente o controle de acesso aos documentos.

### 7.4 Recuperação Híbrida com RRF

Implementar Reciprocal Rank Fusion (RRF) para combinar os resultados semânticos e BM25:

O RRF é especialmente eficaz para queries com termos técnicos específicos (ex: "CT-e", "ANTT classe 3") que o BM25 recupera com precisão, enquanto o semântico encontra paráfrases e sinônimos.

### 7.5 Tratamento de Casos Especiais (Específicos NovaTech)

**Caso 1 — Conflito de versões (PROC-042 v1 vs v2):**
```
IF chunks_retornados contém doc_id_base = "PROC-042" AND count(distinct version) > 1:
    → Inserir no contexto: [AVISO DE CONFLITO]
    → Incluir disposição transitória (Seção 5 do PROC-042-v2)
    → Instruir LLM a apresentar ambos os valores e solicitar confirmação da data do chamado
```

**Caso 2 — Pergunta sobre tier inexistente (ex: "Platinum"):**
```
Chunk SLA-2024-A inclui explicitamente: "Não existem outros tiers além dos três listados"
→ O assistente deve citar esta afirmação e orientar verificação do contrato
→ NUNCA gerar SLAs para tiers não documentados
```

**Caso 3 — Ausência de cobertura (ex: frete < 500kg):**
```
IF similarity_score(top_chunk) < 0.75 AND max_chunks_returned = 0:
    → Resposta padrão: "Não encontrei documentação específica para este caso.
      Verifique com o time Comercial ou consulte a tabela de fretes padrão 
      não indexada no sistema."
```

---

## 8. Resumo das Decisões Arquiteturais

| Decisão | Escolha | Motivo Principal |
|---------|---------|-----------------|
| Estratégia de chunking | Parent-Child hierárquico | Preservar contexto de seções sem inflar o retrieval |
| Tamanho de chunk | 400–600 tokens | Equilíbrio especificidade / contexto |
| Embedding | multilingual-e5-large | Custo + qualidade PT-BR |
| Banco vetorial | Azure AI Search | Integração nativa com SharePoint/AD |
| Retrieval | Híbrido semântico + BM25 com RRF | Robusto para termos técnicos e semântica |
| Reranker | Cross-encoder (Cohere ou BGE) | Melhorar ranking pós-fusão |
| Contexto por query | ≤ 16K tokens (3–5 chunks) | Mitigar lost in the middle, custo e latência |
| Posicionamento de chunks | Maior relevância início+fim | Mitigação de lost in the middle |
| Conflito de versões | Detecção explícita + warning | Integridade operacional |
| Ausência de cobertura | Declaração explícita | Prevenção de alucinação |
| Fontes informais (FAQ) | Hierarquia de confiança explícita | FAQ não sobrescreve documentos formais |


*Documento gerado com base nos documentos simulados da NovaTech (POL-001, PROC-042, PROC-042-v2, SLA-2024, FAQ-Atendimento) e nos princípios de Context Engineering e RAG Architecture.*

---

## Apêndice — Prompt Utilizado para Geração deste Documento

> O documento acima foi gerado a partir do seguinte prompt, submetido a um assistente de IA com papel de arquiteto de IA especializado em RAG e Context Engineering, com os documentos da NovaTech (Anexo A) e os chunks de referência (Anexo B) como contexto:

```
Assuma o papel de um arquiteto de IA especializado em Retrieval-Augmented Generation (RAG)
e Context Engineering.

Analise a viabilidade técnica de implementar um assistente corporativo de RAG para a empresa
fictícia NovaTech, uma organização do setor de logística que possui aproximadamente 1.250
documentos distribuídos entre SharePoint, Confluence, planilhas Excel e PDFs (incluindo PDFs
com tabelas complexas e documentos digitalizados por OCR).

Sua análise deve abordar:

1. Os principais desafios técnicos de ingestão, processamento e recuperação para cada tipo
   de fonte de dados (SharePoint, Confluence, Excel, PDFs textuais e PDFs escaneados).

2. Uma estimativa fundamentada do volume total da base em tokens, apresentando premissas,
   cálculos e possíveis faixas de variação.

3. A avaliação da viabilidade de utilizar modelos com janela de contexto de 128 mil tokens
   (como GPT-4o), explicando limitações práticas e o conceito de orçamento de contexto.

4. Como os princípios de Context Engineering podem ser aplicados para selecionar, priorizar
   e organizar informações relevantes antes da geração da resposta.

5. Uma estratégia de chunking recomendada, justificando tamanho dos chunks, overlap, uso
   de metadados e técnicas hierárquicas.

6. A influência do fenômeno "lost in the middle" nas decisões de arquitetura do sistema
   e como mitigá-lo.

7. Uma arquitetura RAG recomendada para esse cenário, incluindo pipeline de ingestão,
   embeddings, banco vetorial, recuperação híbrida e etapa de geração.

Apresente a resposta de forma técnica, utilizando estimativas quantitativas quando necessário
e justificando todas as decisões arquiteturais.

Gere um .md para documentarmos.
```

**Contexto fornecido junto ao prompt:**
- `@contexto/anexo-a-documentacao-simulada-novatech.md` — documentação simulada da NovaTech (POL-001, PROC-042 v1 e v2, SLA-2024, FAQ-Atendimento)
- `@contexto/anexo-b-chunks-referencia-rag.md` — chunks de referência do pipeline de RAG com mapa de cobertura e armadilhas para avaliação
