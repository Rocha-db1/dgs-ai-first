import os
import re
import sys

import chromadb
from sentence_transformers import SentenceTransformer

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DOCS_DIR   = os.path.normpath(os.path.join(SCRIPT_DIR, '..', '..', '..', 'contexto'))
CHROMA_DIR = os.path.normpath(os.path.join(SCRIPT_DIR, '..', 'chroma_db'))
COLLECTION_NAME = 'novatech_docs'
EMBED_MODEL     = 'all-MiniLM-L6-v2'

DOCUMENTS = [
    {
        'file':      'POL-001-politica-devolucao.md',
        'source_id': 'POL-001',
        'version':   '3.1',
        'doc_type':  'formal',
    },
    {
        'file':      'PROC-042-frete-especial-v1.md',
        'source_id': 'PROC-042-v1',
        'version':   '1.0',
        'doc_type':  'formal',
    },
    {
        'file':      'PROC-042-v2-frete-especial-revisado.md',
        'source_id': 'PROC-042-v2',
        'version':   '2.0',
        'doc_type':  'formal',
    },
    {
        'file':      'SLA-2024-tabela-sla-clientes.md',
        'source_id': 'SLA-2024',
        'version':   '2024.1',
        'doc_type':  'formal',
    },
    {
        'file':      'FAQ-atendimento.md',
        'source_id': 'FAQ',
        'version':   'nao-controlada',
        'doc_type':  'informal',
    },
]

MIN_CHUNK_CHARS = 60


def chunk_document(text: str, source_id: str, version: str, doc_type: str) -> list[dict]:
    chunks: list[dict] = []
    chunk_idx = 0
    current_heading = ''
    current_lines: list[str] = []

    def flush() -> None:
        nonlocal chunk_idx
        body = '\n'.join(current_lines).strip()
        if not body or len(body) < MIN_CHUNK_CHARS:
            return
        content = f"{current_heading}\n\n{body}" if current_heading else body
        chunks.append({
            'id':        f"{source_id}-{chunk_idx:02d}",
            'text':      content.strip(),
            'source_id': source_id,
            'version':   version,
            'doc_type':  doc_type,
            'section':   current_heading.lstrip('#').strip(),
        })
        chunk_idx += 1

    for line in text.split('\n'):
        if re.match(r'^#{1,3} ', line):
            flush()
            current_heading = line
            current_lines = []
        else:
            current_lines.append(line)

    flush()
    return chunks


def ingerir(reset: bool = False) -> None:
    print(f"Carregando modelo de embeddings: {EMBED_MODEL}")
    model = SentenceTransformer(EMBED_MODEL)

    client = chromadb.PersistentClient(path=CHROMA_DIR)

    if reset:
        try:
            client.delete_collection(COLLECTION_NAME)
            print("Colecao anterior removida.")
        except Exception:
            pass

    collection = client.get_or_create_collection(
        name=COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"},
    )

    total = 0
    for doc_meta in DOCUMENTS:
        file_path = os.path.join(DOCS_DIR, doc_meta['file'])
        with open(file_path, encoding='utf-8') as f:
            text = f.read()

        chunks = chunk_document(
            text,
            source_id=doc_meta['source_id'],
            version=doc_meta['version'],
            doc_type=doc_meta['doc_type'],
        )

        if not chunks:
            print(f"  [!] Nenhum chunk gerado para {doc_meta['file']}")
            continue

        embeddings = model.encode([c['text'] for c in chunks], show_progress_bar=False).tolist()

        collection.upsert(
            ids=[c['id'] for c in chunks],
            documents=[c['text'] for c in chunks],
            embeddings=embeddings,
            metadatas=[{
                'source_id': c['source_id'],
                'version':   c['version'],
                'doc_type':  c['doc_type'],
                'section':   c['section'],
            } for c in chunks],
        )

        print(f"\n  {doc_meta['source_id']} ({doc_meta['doc_type']}) — {len(chunks)} chunks:")
        for c in chunks:
            print(f"    [{c['id']}] {c['section'][:65]}")
        total += len(chunks)

    print(f"\nTotal: {total} chunks armazenados em '{CHROMA_DIR}'")
    print("Ingestao concluida.")


if __name__ == '__main__':
    ingerir(reset='--reset' in sys.argv)
