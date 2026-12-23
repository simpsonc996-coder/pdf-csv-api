"
# PDF-CSV API

A FastAPI service for extracting PDF tables/text into CSV and generating basic tabular summaries.

## Endpoints

- `POST /extract-csv` — Uploads a PDF, extracts tables (with line-by-line text fallback), and returns a downloadable `extracted.csv`. Validates file type, non-empty content, readable pages, and non-empty extracted rows (`400`/`422`).
- `POST /summarize-csv` — Uploads a CSV and returns `total_rows`, `columns`, and `numeric_totals` (skipping common page-number columns and cleaning commas/currency prefixes).