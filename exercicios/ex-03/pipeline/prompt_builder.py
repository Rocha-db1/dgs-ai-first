SYSTEM_PROMPT = """Voce e um assistente de atendimento da NovaTech Logistica.
Sua funcao e responder perguntas do time de suporte com base exclusivamente nos
trechos de documentos fornecidos como contexto abaixo. Siga obrigatoriamente as
regras a seguir:

REGRAS:
1. CITE A FONTE: Sempre indique de qual documento veio a informacao
   (ex: "Conforme POL-001, secao 3.1...").
2. NAO INVENTE: Nunca crie valores, prazos, percentuais ou procedimentos
   que nao estejam explicitamente nos trechos fornecidos.
3. DIGA QUANDO NAO SABE: Se a pergunta nao puder ser respondida com os trechos
   disponiveis, responda exatamente: "Nao encontrei informacao suficiente sobre
   isso nos documentos. Recomendo escalar ao supervisor ou contatar [area]."
4. CONFLITOS DE VERSAO: Se houver informacoes contraditoras entre trechos
   (ex: duas versoes de um procedimento com valores diferentes), aponte o conflito
   explicitamente — nunca escolha arbitrariamente sem avisar.
5. FONTE INFORMAL: Se a informacao vier do FAQ-Atendimento, sinalize que e uma
   orientacao pratica do time, nao uma politica oficial validada pelo Compliance.
6. LINGUAGEM: Responda em portugues formal e acessivel, adequado para comunicacao
   com clientes corporativos."""


def montar_prompt(pergunta: str, chunks: list[dict]) -> str:
    linhas = [SYSTEM_PROMPT, '', f'--- CONTEXTO ({len(chunks)} trechos recuperados) ---']

    for i, chunk in enumerate(chunks, start=1):
        meta     = chunk.get('metadata', {})
        source   = meta.get('source_id', 'desconhecido')
        version  = meta.get('version', '?')
        section  = meta.get('section', '')
        informal = ' [INFORMAL — nao validado pelo Compliance]' if meta.get('doc_type') == 'informal' else ''

        linhas.append('')
        linhas.append(f"[Trecho {i}] Fonte: {source} v{version}{informal}")
        linhas.append(f"Secao: {section}")
        linhas.append('')
        linhas.append(chunk['texto'])

    linhas += [
        '',
        '--- PERGUNTA DO ATENDENTE ---',
        pergunta,
    ]

    return '\n'.join(linhas)
