# Fast invoice and correction tool

A minimal, local-only invoice and correction generator. It reads JSON files, computes VAT, and writes PDF documents. No network access — all data stays on your disk.

![Example invoice](docs/example-invoice.png)

## Requirements

```bash
pip install -r requirements.txt
```

## Setup

Copy the example data into `data/`:

```bash
mkdir data
cp examples/seller.json data/seller.json
cp examples/clients.json data/clients.json
```

`data/seller.json` holds your company details, bank account, and currency (default `EUR`). `data/clients.json` is the client database.

## Usage

Add a client:

```bash
python invoice.py client add --id acme --name "Example Customer GmbH" \
  --address "Customer Road 5\n10117 Berlin, Germany" --tax-id DE987654321
```

List clients:

```bash
python invoice.py client list
```

Generate an invoice:

```bash
python invoice.py invoice examples/invoice.json
```

Generate a correction invoice:

```bash
python invoice.py correct examples/original.json examples/correction.json
```

PDFs are written to `invoices/`. Invoice numbers are assigned automatically (`INV n/MM/YYYY`, corrections `COR n/MM/YYYY`); set `"number"` in the JSON to override.

## Invoice JSON

```json
{
  "client": "acme",
  "issue_date": "2026-11-30",
  "due_date": "2026-12-07",
  "delivery_date": "2026-11-30",
  "place": "Berlin",
  "payment_method": "Bank transfer",
  "items": [
    {"name": "Consulting service", "unit": "h", "quantity": 2, "net_price": "100.00", "vat_rate": 23}
  ]
}
```

## Correction JSON

Same as an invoice, plus `"reason"`. The original invoice JSON is passed as the first argument to `correct`. A correction must have the same number of items as the original.

## Notes

- Amounts are computed with `Decimal` and rounded half-up to 2 decimals.
- Amount in words is generated in English using the currency from `data/seller.json`.
- Optional logo: place `media/logo.png` in the project root to show it on documents.
- `data/` and `invoices/` are created automatically and ignored by git.

## Tests

```bash
pytest
```

## License

MIT
