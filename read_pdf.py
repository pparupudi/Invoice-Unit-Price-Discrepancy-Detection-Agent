"""Extract the four carrier agreements and split them into section chunks.

Each chunk is one top-level section of a contract (e.g. "5. Billing and Payment"),
with all of its sub-clauses (5.1, 5.2, ...) and table rows kept together, even
when the section runs across a page break. The text before Section 1 becomes
"Section 0: Parties". Section 10 (Signatures) is dropped.
"""

import json
import re
import sys
from datetime import datetime
from pathlib import Path

import pymupdf

PDF_DIR = Path(__file__).parent / "pdf_docs"

# Only these four agreements are processed; invoices and the assignment PDF are ignored.
AGREEMENT_FILES = {
    "Harborline Wireless": "Harborline_Wireless_Acme_Agreement.pdf",
    "Nimbus Wireless": "Nimbus_Wireless_Acme_Agreement.pdf",
    "Quillon Wireless": "Quillon_Wireless_Acme_Agreement.pdf",
    "Vertex Mobile": "Vertex_Mobile_Acme_Agreement.pdf",
}

EXCLUDED_SECTIONS = {10}  # 10. Signatures

# Boilerplate repeated on every page.
DISCLAIMER_RE = re.compile(r"^Fictional sample contract for training use only\b")
PAGE_HEADER_RE = re.compile(r"^[A-Z]{2}-[A-Z0-9-]+\s*\|\s*Page\s+\d+$")  # "NW-BSA-2027-0418  |  Page 2"

# Top-level section header: "5. Billing and Payment".
# "\d+\.\s" requires whitespace right after the dot, so sub-clauses like
# "5.1 Invoices." never match. The title must start with a capital letter
# and must not end with a period (rules out wrapped sentences).
SECTION_HEADER_RE = re.compile(r"^(?P<num>\d{1,2})\.\s+(?P<title>[A-Z][A-Za-z ,&/'-]*[A-Za-z])$")

# "Agreement No. NW-BSA-2027-0418  ·  Effective Date: January 1, 2027"
AGREEMENT_LINE_RE = re.compile(
    r"Agreement No\.\s*(?P<agreement_no>[A-Z0-9-]+).*?Effective Date:\s*(?P<date>[A-Z][a-z]+ \d{1,2}, \d{4})"
)


def find_agreement_info(lines: list[tuple[int, str]]) -> tuple[str, str]:
    """Return (agreement_no, effective_date as YYYY-MM-DD) from the contract's opening lines."""
    for _, text in lines:
        match = AGREEMENT_LINE_RE.search(text)
        if match:
            date = datetime.strptime(match["date"], "%B %d, %Y").date().isoformat()
            return match["agreement_no"], date
    raise ValueError("Could not find the 'Agreement No. ... Effective Date: ...' line")


def read_lines(pdf_path: Path) -> list[tuple[int, str]]:
    """Return every non-boilerplate line of the PDF as (page_number, text), pages 1-based."""
    lines = []
    with pymupdf.open(pdf_path) as doc:
        for page_number, page in enumerate(doc, start=1):
            for line in page.get_text().splitlines():
                line = line.strip()
                if not line or DISCLAIMER_RE.match(line) or PAGE_HEADER_RE.match(line):
                    continue
                lines.append((page_number, line))
    return lines


def split_sections(lines: list[tuple[int, str]]) -> list[dict]:
    """Group lines into sections, splitting only at top-level numbered headers.

    Headers must appear in order (1, 2, 3, ...), so a stray line that happens
    to look like "12. Something" inside a section can't start a new chunk.
    """
    first_page = lines[0][0] if lines else 1
    sections = [{"number": 0, "title": "Parties", "header_page": first_page, "lines": []}]
    expected = 1
    for page, text in lines:
        match = SECTION_HEADER_RE.match(text)
        if match and int(match["num"]) == expected:
            sections.append({"number": expected, "title": match["title"], "header_page": page, "lines": []})
            expected += 1
            continue
        sections[-1]["lines"].append((page, text))
    return sections


def chunk_contract(carrier: str, pdf_path: Path) -> list[dict]:
    """Return the section chunks of one contract, Signatures excluded."""
    lines = read_lines(pdf_path)
    agreement_no, effective_date = find_agreement_info(lines)
    chunks = []
    for section in split_sections(lines):
        if section["number"] in EXCLUDED_SECTIONS or not section["lines"]:
            continue
        # Include the header's page: a header can sit at the bottom of one page
        # with all of its clauses on the next (Quillon Section 5).
        pages = sorted({section["header_page"]} | {page for page, _ in section["lines"]})
        body = "\n".join(text for _, text in section["lines"])
        prefix = f"Carrier: {carrier} | Section {section['number']}: {section['title']}"
        chunks.append(
            {
                "carrier": carrier,
                "agreement_no": agreement_no,
                "effective_date": effective_date,
                "file": pdf_path.name,
                "section_number": section["number"],
                "section_title": section["title"],
                "page_start": pages[0],
                "page_end": pages[-1],
                "text": f"{prefix}\n{body}",
            }
        )
    return chunks


def load_all_chunks() -> list[dict]:
    chunks = []
    for carrier, filename in AGREEMENT_FILES.items():
        chunks.extend(chunk_contract(carrier, PDF_DIR / filename))
    return chunks


if __name__ == "__main__":
    all_chunks = load_all_chunks()

    if "--json" in sys.argv:
        out = Path(__file__).parent / "contract_chunks.json"
        out.write_text(json.dumps(all_chunks, indent=2))
        print(f"Wrote {len(all_chunks)} chunks to {out.name}")
    else:
        for chunk in all_chunks:
            print(f"===== {chunk['file']} | pages {chunk['page_start']}-{chunk['page_end']}")
            print(chunk["text"])
            print()
