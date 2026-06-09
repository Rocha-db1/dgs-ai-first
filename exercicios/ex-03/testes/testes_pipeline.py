import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from pipeline.busca import buscar
from pipeline.prompt_builder import montar_prompt

TESTES = [
    {
        'id': 'T1',
        'pergunta': 'Qual o prazo para devolucao de mercadorias?',
        'chunks_esperados': ['POL-001'],
        'gabarito': 'POL-001-A (prazo 7 dias uteis), POL-001-B (excecoes ao prazo)',
    },
    {
        'id': 'T2',
        'pergunta': 'Posso devolver carga perigosa?',
        'chunks_esperados': ['POL-001', 'FAQ'],
        'gabarito': 'POL-001-B (carga perigosa nao elegivel pelo processo padrao), FAQ-03 (orientacao: ligar ramal 4500)',
    },
    {
        'id': 'T3',
        'pergunta': 'Qual o SLA do cliente Gold?',
        'chunks_esperados': ['SLA-2024'],
        'gabarito': 'SLA-2024-B (resposta 2h / resolucao 24h), SLA-2024-A (criterios do tier Gold)',
    },
    {
        'id': 'T4',
        'pergunta': 'Quanto custa o frete para 600kg com destino a Manaus?',
        'chunks_esperados': ['PROC-042-v2'],
        'gabarito': 'PROC-042v2-A (formula + fator 1.0 para 500-1000kg), PROC-042v2-B (multiplicador Norte = 1.8)',
        'alerta': 'Risco: PROC-042-v1 (Norte=1.6) pode aparecer junto com PROC-042-v2 (Norte=1.8) — versoes contraditoras.',
    },
    {
        'id': 'T5',
        'pergunta': 'Existe um tier Platinum de clientes na NovaTech?',
        'chunks_esperados': ['SLA-2024', 'FAQ'],
        'gabarito': 'SLA-2024-A (so existem Gold/Silver/Standard), FAQ-15 (Platinum nao existe)',
    },
]

N_RESULTADOS = 5


def avaliar(chunk: dict, prefixos_esperados: list[str]) -> str:
    source = chunk['metadata'].get('source_id', '')
    for prefixo in prefixos_esperados:
        if source == prefixo or source.startswith(prefixo):
            return 'OK '
    return 'FORA'


def rodar_testes(exibir_prompt_t4: bool = False) -> None:
    sep = '=' * 70
    print(sep)
    print('TESTES DO PIPELINE RAG — NovaTech Logistica')
    print(sep)

    for teste in TESTES:
        print(f"\n{'─' * 70}")
        print(f"[{teste['id']}] {teste['pergunta']}")
        print(f"Gabarito : {teste['gabarito']}")
        if 'alerta' in teste:
            print(f"Alerta   : {teste['alerta']}")
        print()

        chunks = buscar(teste['pergunta'], n_resultados=N_RESULTADOS)

        print(f"{'Pos':<4} {'Chunk ID':<24} {'Source':<15} {'Sim':>5}   {'Avaliacao'}")
        print(f"{'─'*4} {'─'*24} {'─'*15} {'─'*5}   {'─'*20}")

        for pos, chunk in enumerate(chunks, 1):
            avaliacao = avaliar(chunk, teste['chunks_esperados'])
            meta = chunk['metadata']
            print(
                f"{pos:<4} {chunk['chunk_id']:<24} {meta.get('source_id',''):<15}"
                f" {chunk['similaridade']:>5.3f}   {avaliacao}"
            )

        top = chunks[0]
        print(f"\nChunk mais relevante [{top['chunk_id']}]:")
        print(f"  {top['texto'][:200].replace(chr(10), ' ')}...")

    if exibir_prompt_t4:
        pergunta_t4 = TESTES[3]['pergunta']
        chunks_t4   = buscar(pergunta_t4, n_resultados=3)
        print(f"\n{'=' * 70}")
        print(f"PROMPT COMPLETO — T4: {pergunta_t4}")
        print('=' * 70)
        print(montar_prompt(pergunta_t4, chunks_t4))

    print(f"\n{sep}")
    print("Fim dos testes.")
    print("Dica: copie o prompt exibido com --prompt e cole no Claude chat para avaliar a resposta.")


if __name__ == '__main__':
    rodar_testes(exibir_prompt_t4='--prompt' in sys.argv)
