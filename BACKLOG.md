# Backlog

Ordered by value vs. effort. Keep it small — this is a minimal tool.

## Next

1. **Minimal UI (Streamlit)** — one `app.py`: form for client, items, dates → Generate → preview/download PDF. Also list clients and create corrections.
2. **JSON validation** — readable errors instead of `KeyError` (missing fields, bad dates, negative quantities).
3. **Tests for PDF generation** — cover `generate_invoice` and `generate_correction` (currently only `compute` and `amount_in_words` are tested).
4. **`pyproject.toml`** — `pip install -e .` and a `fast-invoice` entry point.
5. **CI (GitHub Actions)** — run `pytest` on push/PR.

## Later

6. **Data backup/export** — export/import `data/` (clients, numbering).
7. **Multiple currencies / VAT rates** — currency already comes from `seller.json`; extend if needed.
8. **PDF templates** — optional layout selection.

## Not planned

- Database (JSON files are enough)
- Authentication / cloud sync
- QR codes
