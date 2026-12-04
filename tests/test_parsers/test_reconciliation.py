"""Statement totals detect missing or misread transactions without changing them."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest

from bankparser.parsers.amex import AmexParser
from bankparser.parsers.bbva import BBVAParser
from bankparser.parsers.hsbc import HSBCParser


@pytest.mark.parametrize("printed, matches", [("100.30", True), ("120.30", False)])
def test_bbva_regular_totals_exclude_msi_tables(printed: str, matches: bool) -> None:
    text = f"""CARGOS,COMPRAS Y ABONOS REGULARES(NO A MESES)
10-ene-2026 11-ene-2026 COMPRA + $100.10
10-ene-2026 11-ene-2026 OTRA COMPRA + $0.20
10-ene-2026 11-ene-2026 PAGO - $40.00
TOTAL CARGOS ${printed}
TOTAL ABONOS -$40.00
COMPRAS Y CARGOS DIFERIDOS A MESES SIN INTERESES
10-ene-2026 TIENDA MSI $900.00 $600.00 $300.00 1 de 3 0.00%
"""
    parser = BBVAParser()
    with patch.object(parser, "extract_text_from_pdf", return_value=[text]):
        result = parser.parse(Path("statement.pdf"))

    assert [tx.amount for tx in result.transactions] == [100.10, 0.20, -40.00]
    assert len(result.installment_plans) == 1
    assert result.installment_plans[0].original_amount == 900.00
    assert [(c.label, c.expected, c.actual) for c in result.checks] == [
        ("BBVA total cargos", float(printed), 100.30),
        ("BBVA total abonos", 40.00, 40.00),
    ]
    assert result.checks[0].ok is matches
    assert result.checks[1].ok
    assert result.warnings == (
        []
        if matches
        else [
            "Reconciliation mismatch (BBVA total cargos): statement 120.30, "
            "parsed 100.30, difference 20.00"
        ]
    )


def test_bbva_sums_totals_for_titular_and_additional_card() -> None:
    text = """10-ene-2026 12-ene-2026 OXXO TONALA + $100.00
11-ene-2026 12-ene-2026 BMOVIL.PAGO TDC - $50.00
TOTAL CARGOS $100.00
TOTAL ABONOS -$50.00
10-feb-2026 12-feb-2026 TIENDA ADICIONAL + $30.00
TOTAL CARGOS $30.00
TOTAL ABONOS -$0.00"""
    parser = BBVAParser()
    with patch.object(parser, "extract_text_from_pdf", return_value=[text]):
        result = parser.parse(Path("statement.pdf"))

    assert [tx.amount for tx in result.transactions] == [100.00, -50.00, 30.00]
    assert [(c.label, c.expected, c.actual) for c in result.checks] == [
        ("BBVA total cargos", 130.00, 130.00),
        ("BBVA total abonos", 50.00, 50.00),
    ]
    assert all(c.ok for c in result.checks)
    assert result.warnings == []


@pytest.mark.parametrize("printed, matches", [("60.20", True), ("80.20", False)])
def test_hsbc_sums_repeated_totals_with_ocr_artifacts(printed: str, matches: bool) -> None:
    pages = [
        """CARGOS, ABONOS Y COMPRAS REGULARES
10-Ene-2026 11-Ene-2026 COMPRA $40.10
10-Ene-2026 11-Ene-2026 SUPAGO GRACIAS || $10.00
Total cargos |+| $40.10
Total abonos |- | $10.00""",
        f"""CARGOS, ABONOS Y COMPRAS REGULARES
12-Ene-2026 13-Ene-2026 OTRA COMPRA $60.20
12-Ene-2026 13-Ene-2026 SUPAGO GRACIAS || $30.00
Total cargos |+| ${printed}
Total abonos |- | $30.00""",
    ]
    parser = HSBCParser()
    with (
        patch("bankparser.parsers.hsbc._OCR_AVAILABLE", True),
        patch.object(parser, "extract_text_with_ocr", return_value=pages),
    ):
        result = parser.parse(Path("statement.pdf"))

    assert [tx.amount for tx in result.transactions] == [40.10, -10.00, 60.20, -30.00]
    assert [(c.label, c.expected, c.actual) for c in result.checks] == [
        ("HSBC total cargos", 100.30 if matches else 120.30, 100.30),
        ("HSBC total abonos", 40.00, 40.00),
    ]
    assert result.checks[0].ok is matches
    assert result.checks[1].ok
    assert result.warnings == (
        []
        if matches
        else [
            "Reconciliation mismatch (HSBC total cargos): statement 120.30, "
            "parsed 100.30, difference 20.00"
        ]
    )


@pytest.mark.parametrize("printed, matches", [("60.30", True), ("80.30", False)])
def test_amex_totals_use_absolute_net_per_block(printed: str, matches: bool) -> None:
    pages = [
        "Tarjetahabiente 3717\nJUAN GARCIA\n",
        "15 deEnero COMPRA 100.10\n16 deEnero OTRA COMPRA 0.20",
        f"""17 deEnero GRACIAS POR SU PAGO 40.00
CR
Total de las transacciones en $ de JUAN GARCIA {printed}
18 deEnero COMPRA ADICIONAL 10.00
19 deEnero DEVOLUCION 30.00
CR
Total de las transacciones en $ de MARIA GARCIA 20.00
20 deEnero COMPRA SIN TOTAL 5.00""",
    ]
    parser = AmexParser()
    with patch.object(parser, "extract_text_from_pdf", return_value=pages):
        result = parser.parse(Path("statement.pdf"))

    assert [tx.amount for tx in result.transactions] == [100.10, 0.20, -40.00, 10, -30, 5]
    assert [(c.label, c.expected, c.actual) for c in result.checks] == [
        ("Amex total JUAN GARCIA", float(printed), 60.30),
        ("Amex total MARIA GARCIA", 20.00, 20.00),
    ]
    assert result.checks[0].ok is matches
    assert result.checks[1].ok
    assert result.warnings == (
        []
        if matches
        else [
            "Reconciliation mismatch (Amex total JUAN GARCIA): statement 80.30, "
            "parsed 60.30, difference 20.00"
        ]
    )


@pytest.mark.parametrize("bank", ["bbva", "hsbc", "amex"])
def test_missing_totals_do_not_create_checks_or_warnings(bank: str) -> None:
    if bank == "amex":
        parser = AmexParser()
        pages = ["", "15 deEnero COMPRA 100.00"]
        method = "extract_text_from_pdf"
    elif bank == "bbva":
        parser = BBVAParser()
        pages = ["10-ene-2026 11-ene-2026 COMPRA + $100.00"]
        method = "extract_text_from_pdf"
    else:
        parser = HSBCParser()
        pages = ["CARGOS, ABONOS Y COMPRAS REGULARES\n10-Ene-2026 11-Ene-2026 COMPRA $100.00"]
        method = "extract_text_with_ocr"
    with (
        patch("bankparser.parsers.hsbc._OCR_AVAILABLE", True),
        patch.object(parser, method, return_value=pages),
    ):
        result = parser.parse(Path("statement.pdf"))
    assert result.transaction_count == 1
    assert result.checks == []
    assert result.warnings == []
