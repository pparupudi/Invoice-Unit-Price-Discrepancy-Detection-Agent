"""Embed the contract chunks and store them in a local Qdrant database.

Run:  uv run python ingest_contracts.py

Safe to run many times: every chunk gets a fixed ID (e.g. "nimbus-s06"),
and upsert replaces a record with the same ID instead of adding a copy.
"""

import uuid
from pathlib import Path

from fastembed import TextEmbedding
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, PointStruct, VectorParams

from read_pdf import load_all_chunks

PROJECT_DIR = Path(__file__).parent
QDRANT_PATH = PROJECT_DIR / "qdrant_data"          # persistent database folder
MODEL_CACHE = PROJECT_DIR / ".fastembed_cache"     # downloaded model files
COLLECTION = "contracts"

# Small, fast English model that runs on CPU. Produces 384-number vectors.
EMBEDDING_MODEL = "BAAI/bge-small-en-v1.5"
VECTOR_SIZE = 384


def chunk_id(chunk: dict) -> str:
    """Readable ID such as 'nimbus-s06' (first word of the carrier + section number)."""
    carrier_key = chunk["carrier"].split()[0].lower()
    return f"{carrier_key}-s{chunk['section_number']:02d}"


def to_uuid(readable_id: str) -> str:
    """Qdrant needs a number or a UUID as ID. uuid5 always gives the same UUID for the same text."""
    return str(uuid.uuid5(uuid.NAMESPACE_URL, readable_id))


def get_embedder() -> TextEmbedding:
    return TextEmbedding(model_name=EMBEDDING_MODEL, cache_dir=str(MODEL_CACHE))


def ingest() -> None:
    chunks = load_all_chunks()
    print(f"Loaded {len(chunks)} chunks from the PDFs")

    embedder = get_embedder()
    # passage_embed is FastEmbed's call for documents; queries use query_embed.
    vectors = list(embedder.passage_embed([c["text"] for c in chunks]))

    client = QdrantClient(path=str(QDRANT_PATH))
    if not client.collection_exists(COLLECTION):
        client.create_collection(
            collection_name=COLLECTION,
            vectors_config=VectorParams(size=VECTOR_SIZE, distance=Distance.COSINE),
        )
        print(f"Created collection '{COLLECTION}'")

    points = []
    for chunk, vector in zip(chunks, vectors):
        readable_id = chunk_id(chunk)
        points.append(
            PointStruct(
                id=to_uuid(readable_id),
                vector=vector.tolist(),
                payload={"chunk_id": readable_id, **chunk},  # metadata + original text
            )
        )

    client.upsert(collection_name=COLLECTION, points=points)
    total = client.count(collection_name=COLLECTION).count
    print(f"Upserted {len(points)} chunks. Records in '{COLLECTION}': {total}")
    client.close()


if __name__ == "__main__":
    ingest()
