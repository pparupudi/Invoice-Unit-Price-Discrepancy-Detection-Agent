"""Run the "Check your work (Part A)" searches from the assignment and report pass/fail.

Run:  uv run python verify_part_a.py

It also runs the ingestion again and checks that the record count does not change.
Exits with status 1 if any check fails.
"""

import sys

from qdrant_client import QdrantClient

from ingest_contracts import COLLECTION, QDRANT_PATH, ingest
from search_contracts import search_contracts

# (query, carrier filter, expected carrier or None for any, section, page_start, page_end or None for any)
CHECKS = [
    ("early termination fee per line", "Nimbus", "Nimbus", 6, 2, 2),
    ("network availability target and service credits", "Vertex", "Vertex", 4, 1, 1),
    ("which state's law governs the agreement", None, None, 9, None, None),
    ("late payment interest", "Quillon", "Quillon", 5, 1, 2),
]


def record_count() -> int:
    client = QdrantClient(path=str(QDRANT_PATH))
    try:
        return client.count(collection_name=COLLECTION).count
    finally:
        client.close()


def check_search(query, carrier, want_carrier, want_section, want_start, want_end) -> bool:
    top = search_contracts(query, carrier=carrier, limit=1)[0]
    ok = (
        (want_carrier is None or top["carrier"].startswith(want_carrier))
        and top["section_number"] == want_section
        and (want_start is None or top["page_start"] == want_start)
        and (want_end is None or top["page_end"] == want_end)
    )
    pages = f"{top['page_start']}" if top["page_start"] == top["page_end"] else f"{top['page_start']}-{top['page_end']}"
    print(
        f"{'PASS' if ok else 'FAIL'}  {query!r} (filter: {carrier or 'none'})\n"
        f"      top result: {top['carrier']}, Section {top['section_number']} "
        f"{top['section_title']}, page {pages}"
    )
    return ok


def main() -> int:
    results = []

    print("Search checks")
    for check in CHECKS:
        results.append(check_search(*check))

    print("\nRe-run check")
    before = record_count()
    ingest()
    after = record_count()
    ok = before == after
    print(f"{'PASS' if ok else 'FAIL'}  records before re-run: {before}, after: {after}")
    results.append(ok)

    passed = sum(results)
    print(f"\n{passed}/{len(results)} checks passed")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
