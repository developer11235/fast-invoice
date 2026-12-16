from decimal import Decimal

import invoice


def test_compute_and_amount_in_words():
    calc = invoice.compute([{"name": "Service", "quantity": 1, "net_price": "128.04", "vat_rate": 23}])
    assert calc["net"] == Decimal("128.04")
    assert calc["vat"] == Decimal("29.45")
    assert calc["gross"] == Decimal("157.49")
    assert invoice.amount_in_words(calc["gross"]) == "one hundred fifty-seven and 49/100 EUR"


def test_amount_in_words_scales():
    assert invoice.amount_in_words(Decimal("1000")) == "one thousand and 00/100 EUR"
    assert invoice.amount_in_words(Decimal("2000")) == "two thousand and 00/100 EUR"
    assert invoice.amount_in_words(Decimal("0")) == "zero and 00/100 EUR"
