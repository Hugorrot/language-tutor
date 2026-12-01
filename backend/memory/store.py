"""The vector database (Chroma). Owner: memory.

SQLite stays the source of truth. Chroma only keeps an embedding for some rows, so we can ask
"what is *similar* to this?" instead of "what is *equal* to this?".

Two collections, both filtered by learner_id:
- "errors":   one entry per row of the errors table (id = error id)
- "memories": what the learner said (kind "utterance", id "u<message id>")
              and session summaries (kind "summary", id "s<session id>")
"""
from pathlib import Path
from contextlib import closing
import json

import config
from request_provider import current_provider

_client = None
_path: Path | None = None


def collection_name(name: str) -> str:
    """Keep OpenAI and local 256-dimensional vectors in different collections."""
    selected = current_provider.get()
    default_local = config.FAKE_LLM or config.TEXT_ONLY
    use_local = selected.name == "openrouter" if selected else default_local
    if use_local == default_local:
        return name  # existing collections keep their original names and data
    return f"{name}_{'local' if use_local else 'openai'}"


def use_path(path: Path | str) -> None:
    """Point the store at another folder (the evaluation uses a temporary one)."""
    global _client, _path
    _client, _path = None, Path(path)


def collection(name: str):
    global _client
    if _client is None:
        import chromadb
        from chromadb.config import Settings

        path = _path or config.CHROMA_DIR
        path.mkdir(parents=True, exist_ok=True)
        _client = chromadb.PersistentClient(path=str(path), settings=Settings(anonymized_telemetry=False))
    # embedding_function=None: we always pass our own vectors (computed by tutor/llm.py).
    return _client.get_or_create_collection(
        collection_name(name), configuration={"hnsw": {"space": "cosine"}}, embedding_function=None)


def add(name: str, ids: list[str], embeddings: list[list[float]], documents: list[str],
        metadatas: list[dict]) -> None:
    if config.DATABASE_URL:
        if not ids:
            return
        from data.db import _pg_connect
        from psycopg2.extras import Json

        with closing(_pg_connect()) as conn, conn:
            with conn.cursor() as cur:
                for id_, vector, document, metadata in zip(ids, embeddings, documents, metadatas):
                    cur.execute("""INSERT INTO public.tutor_vectors (collection, id, embedding, document, metadata)
                                   VALUES (%s, %s, %s::extensions.vector, %s, %s)
                                   ON CONFLICT (collection, id) DO UPDATE SET
                                   embedding = EXCLUDED.embedding, document = EXCLUDED.document,
                                   metadata = EXCLUDED.metadata""",
                                (collection_name(name), id_, json.dumps(vector), document, Json(metadata)))
        return
    if ids:
        collection(name).upsert(ids=ids, embeddings=embeddings, documents=documents, metadatas=metadatas)


def search(name: str, embedding: list[float], where: dict, k: int) -> list[dict]:
    """Nearest neighbours, most similar first. similarity = cosine similarity (1 = identical)."""
    if config.DATABASE_URL:
        from data.db import _pg_connect
        from psycopg2.extras import RealDictCursor

        terms = where.get("$and", [where])
        allowed = {"learner_id", "language", "session_id", "concept_id", "kind"}
        if not terms or any(len(term) != 1 or next(iter(term)) not in allowed for term in terms):
            raise ValueError("Unsupported vector search filter")
        filters = " AND ".join("metadata ->> %s = %s" for _ in terms)
        values = [value for term in terms for key, raw in term.items() for value in (key, str(raw))]
        vector = json.dumps(embedding)
        sql = f"""SELECT id, document, metadata,
                         1 - (embedding OPERATOR(extensions.<=>) %s::extensions.vector) AS similarity
                  FROM public.tutor_vectors
                  WHERE collection = %s AND extensions.vector_dims(embedding) = %s AND {filters}
                  ORDER BY embedding OPERATOR(extensions.<=>) %s::extensions.vector LIMIT %s"""
        with closing(_pg_connect()) as conn, conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(sql, (vector, collection_name(name), len(embedding), *values, vector, k))
                return [{"id": row["id"], "text": row["document"],
                         "similarity": float(row["similarity"]), **row["metadata"]}
                        for row in cur.fetchall()]
    res = collection(name).query(query_embeddings=[embedding], n_results=k, where=where)
    return [
        {"id": i, "text": doc, "similarity": 1.0 - dist, **meta}
        for i, doc, dist, meta in zip(res["ids"][0], res["documents"][0], res["distances"][0], res["metadatas"][0])
    ]


def update_metadata(name: str, ids: list[str], metadatas: list[dict]) -> None:
    if config.DATABASE_URL:
        if not ids:
            return
        from data.db import _pg_connect
        from psycopg2.extras import Json

        with closing(_pg_connect()) as conn, conn:
            with conn.cursor() as cur:
                for id_, metadata in zip(ids, metadatas):
                    cur.execute("""UPDATE public.tutor_vectors SET metadata = %s
                                   WHERE collection = %s AND id = %s""",
                                (Json(metadata), collection_name(name), id_))
        return
    if ids:
        collection(name).update(ids=ids, metadatas=metadatas)
