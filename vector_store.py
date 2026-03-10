import chromadb
from chromadb.config import Settings
import ollama
from typing import List, Optional
from config import VECTOR_DB_DIR, OLLAMA_EMBED_MODEL, CHUNK_SIZE, CHUNK_OVERLAP

# ─── Initialize ChromaDB (fully local, no internet) ───────────
chroma_client = chromadb.PersistentClient(
    path=str(VECTOR_DB_DIR),
    settings=Settings(anonymized_telemetry=False)
)

# ─── Collections (like tables in vector DB) ───────────────────
doc_collection = chroma_client.get_or_create_collection(
    name="documents",
    metadata={"hnsw:space": "cosine"}
)
meeting_collection = chroma_client.get_or_create_collection(
    name="meetings",
    metadata={"hnsw:space": "cosine"}
)
constituency_collection = chroma_client.get_or_create_collection(
    name="constituency",
    metadata={"hnsw:space": "cosine"}
)


# ─── Embedding using Ollama (local, no internet) ──────────────
def get_embedding(text: str) -> List[float]:
    """Generate embedding vector using local Ollama model."""
    try:
        response = ollama.embeddings(
            model=OLLAMA_EMBED_MODEL,
            prompt=text
        )
        return response["embedding"]
    except Exception as e:
        print(f"[VectorStore] Embedding error: {e}")
        return []


# ─── Text Chunking ────────────────────────────────────────────
def chunk_text(text: str) -> List[str]:
    """
    Split large text into overlapping chunks.
    This helps retrieve more accurate context.
    """
    chunks = []
    start = 0
    while start < len(text):
        end = min(start + CHUNK_SIZE, len(text))
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        start += CHUNK_SIZE - CHUNK_OVERLAP
    return chunks


# ─── Add Document ─────────────────────────────────────────────
def add_document_to_vectordb(
    doc_id: int,
    text: str,
    metadata: dict = {}
):
    """Chunk and embed a document then store in ChromaDB."""
    chunks = chunk_text(text)
    added = 0
    for i, chunk in enumerate(chunks):
        embedding = get_embedding(chunk)
        if embedding:
            doc_collection.add(
                ids=[f"doc_{doc_id}_chunk_{i}"],
                embeddings=[embedding],
                documents=[chunk],
                metadatas=[{"doc_id": doc_id, "chunk": i, **metadata}]
            )
            added += 1
    print(f"[VectorStore] Document {doc_id} added with {added} chunks")


# ─── Add Meeting ──────────────────────────────────────────────
def add_meeting_to_vectordb(
    meeting_id: int,
    text: str,
    metadata: dict = {}
):
    """Chunk and embed a meeting transcript."""
    chunks = chunk_text(text)
    for i, chunk in enumerate(chunks):
        embedding = get_embedding(chunk)
        if embedding:
            meeting_collection.add(
                ids=[f"meeting_{meeting_id}_chunk_{i}"],
                embeddings=[embedding],
                documents=[chunk],
                metadatas=[{"meeting_id": meeting_id, "chunk": i, **metadata}]
            )
    print(f"[VectorStore] Meeting {meeting_id} added")


# ─── Add Constituency Data ────────────────────────────────────
def add_constituency_to_vectordb(
    item_id: int,
    text: str,
    metadata: dict = {}
):
    """Embed a constituency issue."""
    embedding = get_embedding(text)
    if embedding:
        constituency_collection.add(
            ids=[f"const_{item_id}"],
            embeddings=[embedding],
            documents=[text],
            metadatas=[{"item_id": item_id, **metadata}]
        )
    print(f"[VectorStore] Constituency item {item_id} added")


# ─── Semantic Search ──────────────────────────────────────────
def search_vectordb(
    query: str,
    context_type: str = "all",
    n_results: int = 5
) -> List[dict]:
    """
    Search across vector DB collections.
    context_type: all, documents, meetings, constituency
    """
    query_embedding = get_embedding(query)
    if not query_embedding:
        return []

    results = []

    def search_collection(collection, label):
        try:
            count = collection.count()
            if count == 0:
                return
            res = collection.query(
                query_embeddings=[query_embedding],
                n_results=min(n_results, count)
            )
            for doc, meta in zip(
                res["documents"][0],
                res["metadatas"][0]
            ):
                results.append({
                    "source": label,
                    "content": doc,
                    "metadata": meta
                })
        except Exception as e:
            print(f"[VectorStore] Search error in {label}: {e}")

    if context_type in ["all", "documents"]:
        search_collection(doc_collection, "document")
    if context_type in ["all", "meetings"]:
        search_collection(meeting_collection, "meeting")
    if context_type in ["all", "constituency"]:
        search_collection(constituency_collection, "constituency")

    return results


# ─── Delete Document ──────────────────────────────────────────
def delete_document_from_vectordb(doc_id: int):
    """Delete all chunks of a document from vector DB."""
    try:
        all_ids = doc_collection.get()["ids"]
        to_delete = [i for i in all_ids if i.startswith(f"doc_{doc_id}_")]
        if to_delete:
            doc_collection.delete(ids=to_delete)
            print(f"[VectorStore] Deleted {len(to_delete)} chunks for doc {doc_id}")
    except Exception as e:
        print(f"[VectorStore] Delete error: {e}")
