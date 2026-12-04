"""Integration tests for HSBCParser using generated PDF fixture (OCR-based)."""

from __future__ import annotations

from collections import Counter
from datetime import date
from pathlib import Path
from shutil import which

import pytest

from bankparser.models import ParseResult, TransactionType
from bankparser.parsers.hsbc import HSBCParser

# Keep collection working without the optional OCR extra or system executable.
try:
    import pdf2image  # noqa: F401
    import pytesseract  # noqa: F401
except ImportError as exc:
    pytestmark = pytest.mark.skip(reason=f"OCR Python package missing: {exc.name}")
else:
    pytestmark = pytest.mark.skipif(
        which("tesseract") is None, reason="OCR executable missing: tesseract"
    )


@pytest.fixture(scope="module")
def result(hsbc_pdf: Path) -> ParseResult:
    return HSBCParser().parse(hsbc_pdf)


def test_bank_is_hsbc(result: ParseResult) -> None:
    assert result.info.bank == "hsbc"


def test_account_number(result: ParseResult) -> None:
    assert result.info.account_number == "4524123456789012"


def test_period_dates(result: ParseResult) -> None:
    assert result.info.period_start == date(2025, 12, 15)
    assert result.info.period_end == date(2026, 1, 12)


def test_cut_date(result: ParseResult) -> None:
    assert result.info.cut_date == date(2026, 1, 12)


def test_previous_balance(result: ParseResult) -> None:
    assert round(result.info.previous_balance * 100) == 2909355


def test_transaction_count(result: ParseResult) -> None:
    assert len(result.transactions) == 46


def test_no_warnings(result: ParseResult) -> None:
    assert len(result.warnings) == 0


def test_has_payments(result: ParseResult) -> None:
    payments = [tx for tx in result.transactions if tx.tx_type == TransactionType.PAYMENT]
    assert len(payments) == 3
    assert all(tx.amount < 0 for tx in payments)


def test_has_charges(result: ParseResult) -> None:
    charges = [tx for tx in result.transactions if tx.tx_type == TransactionType.CHARGE]
    assert len(charges) == 38
    assert all(tx.amount > 0 for tx in charges)


def test_has_credits(result: ParseResult) -> None:
    credits = [tx for tx in result.transactions if tx.tx_type == TransactionType.CREDIT]
    assert len(credits) == 2


def test_has_fee(result: ParseResult) -> None:
    fees = [tx for tx in result.transactions if tx.tx_type == TransactionType.FEE]
    assert len(fees) == 1


def test_has_interest(result: ParseResult) -> None:
    interest = [tx for tx in result.transactions if tx.tx_type == TransactionType.INTEREST]
    assert len(interest) == 1


def test_charges_are_positive(result: ParseResult) -> None:
    charges = [tx for tx in result.transactions if tx.tx_type == TransactionType.CHARGE]
    assert len(charges) == 38
    assert all(tx.amount > 0 for tx in charges)


def test_uses_ocr(hsbc_pdf: Path) -> None:
    """Verify the PDF is image-based (no extractable text)."""
    import pdfplumber

    with pdfplumber.open(hsbc_pdf) as pdf:
        text = "".join(p.extract_text() or "" for p in pdf.pages)
    assert text.strip() == "", "PDF should be image-based with no extractable text"


def test_statement_totals_reconcile(result: ParseResult) -> None:
    assert [(c.label, round(c.expected * 100), round(c.actual * 100)) for c in result.checks] == [
        ("HSBC total cargos", 6082277, 6082277),
        ("HSBC total abonos", 3460690, 3460690),
    ]
    assert all(c.ok for c in result.checks)


def test_foreign_currency_count(result: ParseResult) -> None:
    assert sum(tx.is_foreign for tx in result.transactions) == 3


def test_transaction_types(result: ParseResult) -> None:
    assert Counter(tx.tx_type.value for tx in result.transactions) == {
        "charge": 38,
        "credit": 2,
        "fee": 1,
        "interest": 1,
        "payment": 3,
        "tax": 1,
    }


def test_amount_totals_in_cents(result: ParseResult) -> None:
    assert sum(round(tx.amount * 100) for tx in result.transactions if tx.amount > 0) == 6082277
    assert sum(round(tx.amount * 100) for tx in result.transactions if tx.amount < 0) == -3460690
