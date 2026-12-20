"""Semantic search over the contract chunks stored by ingest_contracts.py.

Run the sample searches:  uv run python search_contracts.py
Use in code:              from search_contracts import search_contracts
"""

from qdrant_client import QdrantClient
from qdrant_client.models import FieldCondition, Filter, MatchValue

from ingest_contracts import COLLECTION, QDRANT_PATH, get_embedder
from read_pdf import AGREEMENT_FILES

_embedder = None  # the model loads once, on first search


def _resolve_carrier(carrier: str) -> str:
    """Accept 'nimbus', 'Nimbus' or 'Nimbus Wireless' and return the stored name."""
    for name in AGREEMENT_FILES:
        if name.lower().startswith(carrier.strip().lower()):
            return name
    raise ValueError(f"Unknown carrier {carrier!r}. Choose from: {', '.join(AGREEMENT_FILES)}")


def search_contracts(query: str, carrier: str | None = None, limit: int = 5) -> list[dict]:
    """Return the chunks closest in meaning to `query`, best first.

    Each result is the chunk's metadata and text plus a similarity `score`.
    Pass `carrier` to search only one carrier's contract.
    """
    global _embedder
    if _embedder is None:
        _embedder = get_embedder()
    query_vector = next(iter(_embedder.query_embed(query))).tolist()

    query_filter = None
    if carrier:
        query_filter = Filter(
            must=[FieldCondition(key="carrier", match=MatchValue(value=_resolve_carrier(carrier)))]
        )

    client = QdrantClient(path=str(QDRANT_PATH))
    try:
        hits = client.query_points(
            collection_name=COLLECTION,
            query=query_vector,
            query_filter=query_filter,
            limit=limit,
            with_payload=True,
        ).points
    finally:
        client.close()

    return [{"score": round(hit.score, 4), **hit.payload} for hit in hits]


def print_results(query: str, carrier: str | None = None, limit: int = 5) -> list[dict]:
    label = f" (carrier={carrier})" if carrier else ""
    print(f"\nQuery: {query!r}{label}")
    results = search_contracts(query, carrier=carrier, limit=limit)
    for rank, r in enumerate(results, start=1):
        print(
            f"  {rank}. {r['score']:.4f}  {r['chunk_id']:<16} {r['carrier']} | "
            f"Section {r['section_number']}: {r['section_title']} | pages {r['page_start']}-{r['page_end']}"
        )
    return results


if __name__ == "__main__":
    print_results("What is the monthly price per line?", limit=4)
    print_results("late payment interest on overdue invoices", carrier="Nimbus", limit=3)
    print_results("fee for cancelling a line early", carrier="Vertex", limit=3)
    print_results("service credit when network availability falls below target", limit=4)
