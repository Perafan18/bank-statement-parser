"""Merchant names must not be mistaken for payment, tax or interest keywords."""

from __future__ import annotations

import pytest

from bankparser.models import TransactionType
from bankparser.parsers.bbva import BBVAParser
from bankparser.parsers.hsbc import HSBCParser


@pytest.mark.parametrize("bank", ["bbva", "hsbc"])
@pytest.mark.parametrize(
    "description, indicator, amount, tx_type",
    [
        ("IVAN TACOS Y MAS", "+", 100.0, TransactionType.CHARGE),
        ("IVANNA BOUTIQUE", "+", 100.0, TransactionType.CHARGE),
        ("COOPERATIVA LA CRUZ AZUL", "+", 100.0, TransactionType.CHARGE),
        ("DEPORTIVA MARTI GDL", "+", 100.0, TransactionType.CHARGE),
        ("INTERESTELAR CAFE", "+", 100.0, TransactionType.CHARGE),
        ("COMPRA A MESES SIN INTERESES", "+", 100.0, TransactionType.CHARGE),
        ("TIENDA MESES S/INTERESES", "+", 100.0, TransactionType.CHARGE),
        ("MERCADO PAGO*ZAPATERIA", "+", 100.0, TransactionType.CHARGE),
        ("MERPAGO*TIENDA", "+", 100.0, TransactionType.CHARGE),
        ("BMOVIL.PAGO TDC", "+", 100.0, TransactionType.CHARGE),
        ("PAGO TDC", "+", 100.0, TransactionType.CHARGE),
        ("SU PAGO", "+", 100.0, TransactionType.CHARGE),
        ("SUPAGO GRACIAS", "+", 100.0, TransactionType.CHARGE),
        ("* INTERESES EFI *", "+", 100.0, TransactionType.INTEREST),
        ("INTERES DEL PERIODO", "+", 100.0, TransactionType.INTEREST),
        ("INTERÉS DEL PERIODO", "+", 100.0, TransactionType.INTEREST),
        ("IVA DE INTERESES", "+", 100.0, TransactionType.TAX),
        ("IVA APLICABLE", "+", 100.0, TransactionType.TAX),
        ("DEVOLUCION TIENDA", "-", -100.0, TransactionType.CREDIT),
        ("MERPAGO*TIENDA", "-", -100.0, TransactionType.CREDIT),
        ("MERCADO PAGO*TIENDA", "-", -100.0, TransactionType.CREDIT),
        ("TIENDA PAGO", "-", -100.0, TransactionType.CREDIT),
        ("BMOVIL.PAGO TDC", "-", -100.0, TransactionType.PAYMENT),
        ("PAGO TDC", "-", -100.0, TransactionType.PAYMENT),
        ("SU PAGO", "-", -100.0, TransactionType.PAYMENT),
        ("SUPAGO GRACIAS", "-", -100.0, TransactionType.PAYMENT),
    ],
)
def test_parsed_keyword_type_and_sign(
    bank: str, description: str, indicator: str, amount: float, tx_type: TransactionType
) -> None:
    if bank == "bbva":
        txs = BBVAParser()._parse_regular_section(
            [f"10-ene-2026 11-ene-2026 {description} {indicator} $100.00"]
        )
    else:
        txs = HSBCParser()._parse_transactions(
            [
                "CARGOS, ABONOS Y COMPRAS REGULARES",
                f"10-Ene-2026 11-Ene-2026 {description} |{indicator}| $100.00",
            ],
            [],
        )
    assert len(txs) == 1
    assert (txs[0].tx_type, txs[0].amount) == (tx_type, amount)


@pytest.mark.parametrize("parser", [BBVAParser(), HSBCParser()])
@pytest.mark.parametrize(
    "description", ["BMOVIL.PAGO TDC", "PAGO TDC", "SU PAGO", "SUPAGO GRACIAS", "ABONO"]
)
def test_positive_amount_never_classified_as_payment(
    parser: BBVAParser | HSBCParser, description: str
) -> None:
    assert parser._classify(description, False) == TransactionType.CHARGE
