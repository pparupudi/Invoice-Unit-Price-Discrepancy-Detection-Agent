# Invoice Unit Price Discrepancy Detection Agent: contracts in a vector store

Puts four carrier contracts (Harborline, Nimbus, Quillon and Vertex) into a Qdrant vector store, so the agent can look up contract terms and compare them with invoices.

## Architecture

```mermaid
flowchart LR
    PDF["4 contract PDFs<br/>pdf_docs/"] --> READ["read_pdf.py<br/>remove page boilerplate<br/>split at section headers"]
    READ --> JSON["contract_chunks.json<br/>40 chunks + metadata"]
    JSON --> INGEST["ingest_contracts.py<br/>fastembed embeddings<br/>uuid5 IDs, upsert"]
    INGEST --> QD[("Qdrant<br/>qdrant_data/")]
    Q["query + optional carrier filter"] --> SEARCH["search_contracts.py"]
    SEARCH --> QD
    QD --> RES["matching section with citation<br/>carrier, section, pages"]
```

Each chunk is one whole contract section and stores `carrier`, `agreement_no`, `effective_date`, `file`, `section_number`, `section_title`, `page_start`, `page_end` and `text`. Chunk IDs are fixed (for example `nimbus-s06`), so running the ingestion again updates the same records.

## Project structure

```
read_pdf.py           split the contract PDFs into one chunk per section
ingest_contracts.py   embed the chunks and store them in Qdrant
search_contracts.py   semantic search with an optional carrier filter
verify_part_a.py      the assignment's checks
pdf_docs/             contract PDFs
```

## How to run

Requires [uv](https://docs.astral.sh/uv/). No API key is needed; embeddings are created locally.

```bash
uv run python read_pdf.py           # build contract_chunks.json
uv run python ingest_contracts.py   # load into Qdrant (re-runnable)
uv run python search_contracts.py   # sample searches
uv run python verify_part_a.py      # assignment checks: 4 searches + re-run count
```

## Results

`verify_part_a.py` passes 5/5 checks. There are 40 chunks, and running the ingestion again keeps 40.

| Query | Filter | First result |
|---|---|---|
| early termination fee per line | Nimbus | Nimbus, Section 6, page 2 |
| network availability target and service credits | Vertex | Vertex, Section 4, page 1 |
| which state's law governs the agreement | none | Section 9 General Terms |
| late payment interest | Quillon | Quillon, Section 5, pages 1–2 |
