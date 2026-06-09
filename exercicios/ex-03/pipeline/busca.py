import os
import sys

import chromadb
from sentence_transformers import SentenceTransformer

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
CHROMA_DIR = os.path.normpath(os.path.join(SCRIPT_DIR, '..', 'chroma_db'))
COLLECTION_NAME = 'novatech_docs'
EMBED_MODEL     = 'all-MiniLM-L6-v2'

_model: SentenceTransformer | None = None
_collection = None


def _get_model() -> SentenceTransformer:
    global _model
    if _model is None:
        _model = SentenceTransformer(EMBED_MODEL)
    return _model


def _get_collection():
    global _collection
    if _collection is None:
        client = chromadb.PersistentClient(path=CHROMA_DIR)
        _collection = client.get_collection(COLLECTION_NAME)
    return _collection


def buscar(pergunta: str, n_resultados: int = 5) -> list[dict]:
    model = _get_model()
    collection = _get_collection()

    embedding = model.encode([pergunta]).tolist()
    results = collection.query(
        query_embeddings=embedding,
        n_results=n_resultados,
        include=['documents', 'distances', 'metadatas'],
    )

    chunks = []
    for i, chunk_id in enumerate(results['ids'][0]):
        dist = results['distances'][0][i]
        chunks.append({
            'chunk_id':     chunk_id,
            'texto':        results['documents'][0][i],
            'distancia':    round(dist, 4),
            'similaridade': round(1 - dist, 4),
            'metadata':     results['metadatas'][0][i],
        })

    return chunks


if __name__ == '__main__':
    pergunta = ' '.join(sys.argv[1:]) if len(sys.argv) > 1 else 'Qual o prazo de devolucao?'
    print(f"Buscando: {pergunta!r}\n")
    for r in buscar(pergunta):
        meta = r['metadata']
        print(f"[{r['chunk_id']}] sim={r['similaridade']:.3f}  {meta['source_id']} — {meta['section']}")
        print(f"  {r['texto'][:120]}...\n")
