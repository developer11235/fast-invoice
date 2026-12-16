#!/usr/bin/env python3
"""Fast invoice and correction tool.

Local-only invoice and correction generator. No network access; all data stays on disk.
"""
import argparse
import json
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from reportlab.platypus.flowables import HRFlowable

BASE = Path(__file__).resolve().parent
DATA = BASE / "data"
OUT = BASE / "invoices"

ACCENT = colors.HexColor("#D95CE0")
GREY = colors.HexColor("#D9D9D9")
LINE = colors.HexColor("#BBBBBB")
DASH = (1, 2)


def money(v) -> Decimal:
    return Decimal(str(v)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def compute(items: list[dict]) -> dict:
    rows = []
    for i in items:
        qty = Decimal(str(i["quantity"]))
        price = Decimal(str(i["net_price"]))
        rate = Decimal(str(i["vat_rate"]))
        net = money(qty * price)
        vat = money(net * rate / 100)
        rows.append({"name": i["name"], "unit": i.get("unit", "pcs"), "quantity": qty,
                     "net_price": price, "vat_rate": rate, "net": net, "vat": vat, "gross": net + vat})
    by_rate = {}
    for r in rows:
        b = by_rate.setdefault(r["vat_rate"], {"net": Decimal("0"), "vat": Decimal("0"), "gross": Decimal("0")})
        b["net"] += r["net"]
        b["vat"] += r["vat"]
        b["gross"] += r["gross"]
    net = sum((r["net"] for r in rows), Decimal("0"))
    vat = sum((r["vat"] for r in rows), Decimal("0"))
    return {"rows": rows, "by_rate": by_rate, "net": net, "vat": vat, "gross": net + vat}


_ONES = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine",
         "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen",
         "seventeen", "eighteen", "nineteen"]
_TENS = ["", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]


def _below_1000(n: int) -> str:
    parts = []
    if n >= 100:
        parts.append(_ONES[n // 100] + " hundred")
        n %= 100
    if n >= 20:
        parts.append(_TENS[n // 10] + (f"-{_ONES[n % 10]}" if n % 10 else ""))
    elif n:
        parts.append(_ONES[n])
    return " ".join(parts)


def amount_in_words(amount: Decimal, currency: str = "EUR") -> str:
    amount = money(amount)
    whole = int(amount)
    cents = int((amount - whole) * 100)
    if whole == 0:
        text = "zero"
    else:
        parts, n = [], whole
        for div, name in [(1_000_000_000, "billion"), (1_000_000, "million"), (1_000, "thousand")]:
            if n >= div:
                cnt, n = n // div, n % div
                parts.append(f"{_below_1000(cnt)} {name}")
        if n:
            parts.append(_below_1000(n))
        text = " ".join(parts)
    return f"{text} and {cents:02d}/100 {currency}"


def _load(path: Path, default):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def _save(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def _seller() -> dict:
    return _load(DATA / "seller.json", {})


def _currency() -> str:
    return _seller().get("currency", "EUR")


def next_number(d: date, prefix: str = "INV") -> str:
    path = DATA / "numbering.json"
    counters = _load(path, {})
    key = f"{prefix}-{d.year}-{d.month:02d}"
    counters[key] = counters.get(key, 0) + 1
    _save(path, counters)
    return f"{prefix} {counters[key]}/{d.month:02d}/{d.year}"


def _font() -> tuple[str, str]:
    for reg, bold in [(Path(r"C:\Windows\Fonts\arial.ttf"), Path(r"C:\Windows\Fonts\arialbd.ttf")),
                      (Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
                       Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"))]:
        if reg.exists() and bold.exists():
            pdfmetrics.registerFont(TTFont("Doc", str(reg)))
            pdfmetrics.registerFont(TTFont("Doc-Bold", str(bold)))
            return "Doc", "Doc-Bold"
    return "Helvetica", "Helvetica-Bold"


def _styles():
    font, bold = _font()
    return {
        "font": font, "bold": bold,
        "normal": ParagraphStyle("n", fontName=font, fontSize=8.5, leading=11),
        "bold": ParagraphStyle("b", fontName=bold, fontSize=8.5, leading=11),
        "center": ParagraphStyle("c", fontName=bold, fontSize=8.5, leading=11, alignment=1),
        "title": ParagraphStyle("t", fontName=bold, fontSize=14, leading=17),
        "right": ParagraphStyle("r", fontName=bold, fontSize=14, leading=17, alignment=2),
    }


def _dotted():
    return HRFlowable(width="100%", thickness=0.6, color=LINE, dash=DASH, spaceBefore=1, spaceAfter=1)


def _logo():
    path = BASE / "media" / "logo.png"
    if not path.exists():
        return []
    img = Image(str(path), width=30 * mm, height=30 * mm)
    img.hAlign = "LEFT"
    return [img]


def _box(label, content, width, st):
    t = Table([[Paragraph(label, st["center"])], [content]], colWidths=[width])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, 0), GREY),
        ("BOX", (0, 0), (-1, -1), 0.5, LINE),
        ("LINEBELOW", (0, 0), (0, 0), 0.5, LINE),
        ("LEFTPADDING", (0, 1), (0, 1), 4), ("RIGHTPADDING", (0, 1), (0, 1), 4),
        ("TOPPADDING", (0, 1), (0, 1), 4), ("BOTTOMPADDING", (0, 1), (0, 1), 4),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    return t


def _party_content(p, st):
    lines = [Paragraph(f"<b>{p['name']}</b>", st["normal"])]
    lines += [Paragraph(x, st["normal"]) for x in p.get("address", "").split("\n")]
    if p.get("tax_id"):
        lines.append(Paragraph(f"Tax ID {p['tax_id']}", st["normal"]))
    return lines


def _parties(seller, buyer, st):
    t = Table([[_box("SELLER", _party_content(seller, st), 84 * mm, st), "",
                _box("BUYER", _party_content(buyer, st), 84 * mm, st)]],
              colWidths=[84 * mm, 2 * mm, 84 * mm])
    t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"),
                           ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0)]))
    return t


def _meta_table(rows, st):
    data = []
    for left, right in rows:
        data.append([Paragraph(left[0], st["normal"]), Paragraph(f"<b>{left[1]}</b>", st["normal"]),
                     Paragraph(right[0], st["normal"]) if right else "",
                     Paragraph(f"<b>{right[1]}</b>", st["normal"]) if right else ""])
    t = Table(data, colWidths=[38 * mm, 47 * mm, 45 * mm, 40 * mm])
    t.setStyle(TableStyle([("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                           ("TOPPADDING", (0, 0), (-1, -1), 1), ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
                           ("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
    return t


def _table(rows, widths, st, bold_rows=()):
    cell = ParagraphStyle("cell", fontName=st["font"], fontSize=8, leading=10)
    head = ParagraphStyle("head", fontName=st["bold"].fontName, fontSize=8, leading=10, alignment=1)
    data = [[Paragraph(str(c), head if r == 0 else cell) for c in row] for r, row in enumerate(rows)]
    t = Table(data, colWidths=widths, repeatRows=1)
    style = [("ALIGN", (0, 0), (-1, -1), "LEFT"),
             ("GRID", (0, 0), (-1, -1), 0.5, LINE),
             ("BACKGROUND", (0, 0), (-1, 0), GREY),
             ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
             ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2)]
    style += [("FONTNAME", (0, r), (-1, r), st["bold"].fontName) for r in bold_rows]
    t.setStyle(TableStyle(style))
    return t


def _items_table(rows, st, extra=(), bold_rows=(), correction=False):
    if correction:
        data = [["No.", "Item / Service", "Code", "Unit", "Qty", "Net price", "VAT", "Gross price", "Net value", "Gross value"]]
        widths = [10 * mm, 42 * mm, 12 * mm, 14 * mm, 12 * mm, 16 * mm, 10 * mm, 16 * mm, 19 * mm, 19 * mm]
    else:
        data = [["No.", "Item / Service", "Unit", "Qty", "Net price", "VAT", "Gross price", "Net value", "Gross value"]]
        widths = [10 * mm, 50 * mm, 12 * mm, 14 * mm, 18 * mm, 12 * mm, 18 * mm, 18 * mm, 18 * mm]
    for i, r in enumerate(rows, 1):
        if correction:
            data.append([str(i), r["name"], "", r["unit"], f"{r['quantity']:.2f}", f"{r['net_price']:.2f}",
                         f"{r['vat_rate']:g}%", f"{r['gross']:.2f}", f"{r['net']:.2f}", f"{r['gross']:.2f}"])
        else:
            data.append([str(i), r["name"], r["unit"], f"{r['quantity']:.2f}", f"{r['net_price']:.2f}",
                         f"{r['vat_rate']:g}%", f"{r['gross']:.2f}", f"{r['net']:.2f}", f"{r['gross']:.2f}"])
    data += list(extra)
    return _table(data, widths, st, bold_rows)


def _vat_summary(header, rows, total, st, title="VAT SUMMARY"):
    n = len(header)
    data = [[Paragraph(title, st["center"])] + [""] * (n - 1)]
    data.append([Paragraph(h, st["center"]) for h in header])
    for r in rows:
        data.append([Paragraph(str(c), st["normal"]) for c in r])
    data.append([Paragraph(f"<b>{c}</b>", st["normal"]) for c in total])
    t = Table(data, colWidths=[30 * mm] + [21 * mm] * (n - 1))
    t.setStyle(TableStyle([
        ("SPAN", (0, 0), (-1, 0)),
        ("BACKGROUND", (0, 1), (-1, 1), GREY),
        ("GRID", (0, 0), (-1, -1), 0.5, LINE),
        ("ALIGN", (0, 0), (-1, -1), "LEFT"),
        ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
    ]))
    t.hAlign = "RIGHT"
    return t


def _pay_boxes(cells, st):
    data = [[Paragraph(l, st["center"]) for l, _ in cells],
            [Paragraph(f"<b>{v}</b>", st["center"]) for _, v in cells]]
    t = Table(data, colWidths=[38 * mm] * len(cells))
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), GREY),
        ("GRID", (0, 0), (-1, -1), 0.5, LINE),
        ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    t.hAlign = "RIGHT"
    return t


def _account_box(seller, st):
    lines = [Paragraph(f"<b>{line}</b>", st["center"]) for line in seller.get("bank_account", "").split("\n")]
    t = _box("BANK TRANSFER", lines, 114 * mm, st)
    t.hAlign = "RIGHT"
    return t


def _footer(st):
    label = ParagraphStyle("f", parent=st["normal"], alignment=1)
    left = [HRFlowable(width="100%", thickness=0.6, color=LINE, dash=DASH), Paragraph("issued by", label)]
    right = [HRFlowable(width="100%", thickness=0.6, color=LINE, dash=DASH), Paragraph("received by", label)]
    t = Table([[left, "", right]], colWidths=[70 * mm, 30 * mm, 70 * mm])
    t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"),
                           ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0)]))
    return [Spacer(1, 10 * mm), t, Spacer(1, 2 * mm),
            Paragraph("Page 1/1", ParagraphStyle("p", parent=st["normal"], alignment=1))]


def _title_row(left, right, st):
    t = Table([[Paragraph(left, st["title"]), Paragraph(right, st["right"])]], colWidths=[85 * mm, 85 * mm])
    t.setStyle(TableStyle([("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0)]))
    return t


def _build(path: Path, story: list) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    SimpleDocTemplate(str(path), pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm,
                      topMargin=15 * mm, bottomMargin=15 * mm).build(story)


def _buyer(client_id: str) -> dict:
    clients = _load(DATA / "clients.json", [])
    buyer = next((c for c in clients if c["id"] == client_id), None)
    if buyer is None:
        raise SystemExit(f"Client not found: {client_id}")
    return buyer


def _fmt(d: str) -> str:
    return date.fromisoformat(d).strftime("%d-%m-%Y")


def generate_invoice(data: dict, out_dir: Path = OUT) -> Path:
    buyer = _buyer(data["client"])
    d = date.fromisoformat(data["issue_date"])
    number = data.get("number") or next_number(d)
    calc = compute(data["items"])
    currency = _currency()
    st = _styles()

    story = _logo() + [_dotted(), Spacer(1, 2 * mm),
                       _title_row("INVOICE", f"No: {number}", st), _dotted(), Spacer(1, 2 * mm),
                       _parties(_seller(), buyer, st), Spacer(1, 3 * mm),
                       _meta_table([
                           (("Place of issue:", data.get("place", "")), ("Issue date:", _fmt(data["issue_date"]))),
                           (("Due date:", _fmt(data["due_date"])),
                            ("Delivery/service date:", _fmt(data.get("delivery_date", data["issue_date"])))),
                           (("Payment method:", data.get("payment_method", "Bank transfer")), None),
                       ], st),
                       Spacer(1, 2 * mm), _items_table(calc["rows"], st), Spacer(1, 1 * mm)]

    total = Table([[Paragraph(f"Total in words: {amount_in_words(calc['gross'], currency)}", st["normal"]),
                    Paragraph(f"Total in {currency}: <b>{calc['net']:.2f} | {calc['gross']:.2f}</b>", st["normal"])]],
                  colWidths=[100 * mm, 70 * mm])
    total.setStyle(TableStyle([("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0)]))
    story += [total, Spacer(1, 3 * mm)]

    vat_rows = [["", f"{b['net']:.2f}", f"{rate:g}%", f"{b['vat']:.2f}", f"{b['gross']:.2f}"]
                for rate, b in sorted(calc["by_rate"].items())]
    story += [_vat_summary(["", "Net", "VAT", "VAT amount", "Gross"], vat_rows,
                           ["Total", f"{calc['net']:.2f}", "", f"{calc['vat']:.2f}", f"{calc['gross']:.2f}"], st),
              Spacer(1, 3 * mm),
              _pay_boxes([("PAID", "0.00"), ("AMOUNT DUE", f"{calc['gross']:.2f}"), ("CURRENCY", currency)], st),
              Spacer(1, 3 * mm), _account_box(_seller(), st)]
    story += _footer(st)

    path = out_dir / f"Invoice_{number.replace('/', '_').replace(' ', '_')}.pdf"
    _build(path, story)
    return path


def generate_correction(original: dict, correction: dict, out_dir: Path = OUT) -> Path:
    buyer = _buyer(correction.get("client", original["client"]))
    d = date.fromisoformat(correction["issue_date"])
    number = correction.get("number") or next_number(d, "COR")
    before = compute(original["items"])
    after = compute(correction["items"])
    diff_net = after["net"] - before["net"]
    diff_vat = after["vat"] - before["vat"]
    diff_gross = after["gross"] - before["gross"]
    currency = _currency()
    st = _styles()

    story = _logo() + [_dotted(), Spacer(1, 2 * mm),
                       _title_row("CORRECTION INVOICE", f"No: {number}", st), _dotted(), Spacer(1, 2 * mm),
                       _meta_table([
                           (("Corrected invoice:", f"{original.get('number', '')} dated {_fmt(original['issue_date'])}"), None),
                           (("Reason:", correction.get("reason", "")), None),
                       ], st),
                       Spacer(1, 2 * mm), _parties(_seller(), buyer, st), Spacer(1, 3 * mm),
                       _meta_table([
                           (("Place of issue:", correction.get("place", "")), ("Issue date:", _fmt(correction["issue_date"]))),
                           (("Due date:", _fmt(correction["due_date"])),
                            ("Delivery/service date:", _fmt(correction.get("delivery_date", correction["issue_date"])))),
                           (("Payment method:", correction.get("payment_method", "Bank transfer")), None),
                       ], st),
                       Spacer(1, 2 * mm)]

    if len(before["rows"]) != len(after["rows"]):
        raise SystemExit("Correction must have the same number of items as the original invoice")
    extra = []
    for b, a in zip(before["rows"], after["rows"]):
        qty_before = b["quantity"] or Decimal("1")
        extra.append(["", "correction", "", "", "0.00", f"{diff_net / qty_before:.2f}", f"{a['vat_rate']:g}%",
                      f"{diff_gross / qty_before:.2f}", f"{diff_net:.2f}", f"{diff_gross:.2f}"])
        price = a["net_price"] if a["quantity"] else Decimal("0")
        extra.append(["", "after correction", "", "", f"{a['quantity']:.2f}", f"{price:.2f}", f"{a['vat_rate']:g}%",
                      f"{a['gross']:.2f}", f"{a['net']:.2f}", f"{a['gross']:.2f}"])
    bold_rows = tuple(len(before["rows"]) + 1 + i * 2 for i in range(len(before["rows"])))
    story += [_items_table(before["rows"], st, extra=extra, bold_rows=bold_rows, correction=True), Spacer(1, 1 * mm)]

    label = "Total refund" if diff_gross < 0 else "Total due"
    story += [Paragraph(f"{label}: {amount_in_words(abs(diff_gross), currency)}", st["normal"]), Spacer(1, 3 * mm)]

    vat_rows = [["before correction", f"{before['net']:.2f}", "", f"{before['vat']:.2f}", f"{before['gross']:.2f}"],
                ["correction", f"{diff_net:.2f}", "", f"{diff_vat:.2f}", f"{diff_gross:.2f}"],
                ["after correction", f"{after['net']:.2f}", "", f"{after['vat']:.2f}", f"{after['gross']:.2f}"]]
    story += [_vat_summary(["", "Net", "VAT rate", "VAT amount", "Gross"], vat_rows,
                           ["Total:", f"{diff_net:.2f}", "", f"{diff_vat:.2f}", f"{diff_gross:.2f}"], st),
              Spacer(1, 3 * mm)]
    if diff_gross < 0:
        story.append(_pay_boxes([("REFUND DUE", f"{abs(diff_gross):.2f}"), ("CURRENCY", currency)], st))
    else:
        story.append(_pay_boxes([("AMOUNT DUE", f"{diff_gross:.2f}"), ("CURRENCY", currency)], st))
    story += _footer(st)

    path = out_dir / f"Correction_{number.replace('/', '_').replace(' ', '_')}.pdf"
    _build(path, story)
    return path


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Fast invoice and correction tool")
    sub = p.add_subparsers(dest="cmd", required=True)

    c = sub.add_parser("client", help="client database")
    csub = c.add_subparsers(dest="subcmd", required=True)
    ca = csub.add_parser("add")
    ca.add_argument("--id", required=True)
    ca.add_argument("--name", required=True)
    ca.add_argument("--address", required=True, help="lines separated by \\n")
    ca.add_argument("--tax-id")
    csub.add_parser("list")

    inv = sub.add_parser("invoice", help="generate an invoice from a JSON file")
    inv.add_argument("file")

    cor = sub.add_parser("correct", help="generate a correction invoice")
    cor.add_argument("original", help="original invoice JSON")
    cor.add_argument("correction", help="correction JSON")

    args = p.parse_args(argv)
    if args.cmd == "client":
        clients = _load(DATA / "clients.json", [])
        if args.subcmd == "add":
            if any(x["id"] == args.id for x in clients):
                raise SystemExit(f"Client '{args.id}' already exists")
            clients.append({"id": args.id, "name": args.name,
                            "address": args.address.replace("\\n", "\n"), "tax_id": args.tax_id or ""})
            _save(DATA / "clients.json", clients)
            print(f"Client added: {args.id}")
        else:
            for x in clients:
                print(f"{x['id']}: {x['name']} | {x['address'].replace(chr(10), ', ')} | Tax ID {x.get('tax_id', '')}")
    elif args.cmd == "invoice":
        print(generate_invoice(json.loads(Path(args.file).read_text(encoding="utf-8"))))
    else:
        original = json.loads(Path(args.original).read_text(encoding="utf-8"))
        correction = json.loads(Path(args.correction).read_text(encoding="utf-8"))
        print(generate_correction(original, correction))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
