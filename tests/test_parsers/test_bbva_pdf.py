"""Integration tests for BBVAParser using generated PDF fixture."""

from __future__ import annotations

from collections import Counter
from datetime import date
from pathlib import Path

import pytest

from bankparser.models import ParseResult, TransactionType
from bankparser.parsers.bbva import BBVAParser


@pytest.fixture(scope="module")
def result(bbva_pdf: Path) -> ParseResult:
    return BBVAParser().parse(bbva_pdf)


def test_bank_is_bbva(result: ParseResult) -> None:
    assert result.info.bank == "bbva"


def test_account_number(result: ParseResult) -> None:
    assert result.info.account_number == "4152313800123456"


def test_period_dates(result: ParseResult) -> None:
    assert result.info.period_start == date(2026, 1, 8)
    assert result.info.period_end == date(2026, 2, 7)


def test_cut_date(result: ParseResult) -> None:
    assert result.info.cut_date == date(2026, 2, 7)


def test_cardholder(result: ParseResult) -> None:
    assert result.info.cardholder == "PEDRO MARTINEZ GONZALEZ"


def test_previous_balance(result: ParseResult) -> None:
    assert round(result.info.previous_balance * 100) == 4500000


def test_transaction_count(result: ParseResult) -> None:
    assert len(result.transactions) == 51
    assert all(tx.date >= date(2026, 1, 7) for tx in result.transactions)


def test_no_warnings(result: ParseResult) -> None:
    assert len(result.warnings) == 0


def test_statement_totals_reconcile(result: ParseResult) -> None:
    assert [(c.label, round(c.expected * 100), round(c.actual * 100)) for c in result.checks] == [
        ("BBVA total cargos", 7541660, 7541660),
        ("BBVA total abonos", 5313048, 5313048),
    ]
    assert all(c.ok for c in result.checks)


def test_has_payments(result: ParseResult) -> None:
    payments = [tx for tx in result.transactions if tx.tx_type == TransactionType.PAYMENT]
    assert len(payments) == 3
    assert all(tx.amount < 0 for tx in payments)


def test_has_charges(result: ParseResult) -> None:
    charges = [tx for tx in result.transactions if tx.tx_type == TransactionType.CHARGE]
    assert len(charges) == 38
    assert all(tx.amount > 0 for tx in charges)


def test_has_foreign_currency(result: ParseResult) -> None:
    foreign = [tx for tx in result.transactions if tx.original_currency == "USD"]
    assert len(foreign) == 3


def test_has_msi(result: ParseResult) -> None:
    msi = [tx for tx in result.transactions if tx.tx_type == TransactionType.MSI]
    assert len(msi) == 3
    assert len(result.installment_plans) == 7
    assert sum(plan.with_interest for plan in result.installment_plans) == 3
    assert round(result.installment_plans[0].original_amount * 100) == 1177000
    assert result.installment_plans[4].date == date(2023, 11, 16)


def test_refunds_are_credits(result: ParseResult) -> None:
    credits = [tx for tx in result.transactions if tx.tx_type == TransactionType.CREDIT]
    assert [(tx.description, round(tx.amount * 100)) for tx in credits] == [
        ("DEVOLUCION LIVERPOOL", -120000),
        ("DEVOLUCION AMAZON MX", -35000),
    ]


def test_has_msi_adjustments(result: ParseResult) -> None:
    adjustments = [tx for tx in result.transactions if tx.tx_type == TransactionType.MSI_ADJUSTMENT]
    assert len(adjustments) == 2


def test_has_fee(result: ParseResult) -> None:
    fees = [tx for tx in result.transactions if tx.tx_type == TransactionType.FEE]
    assert len(fees) == 1


def test_has_tax(result: ParseResult) -> None:
    taxes = [tx for tx in result.transactions if tx.tx_type == TransactionType.TAX]
    assert len(taxes) == 1


def test_has_interest(result: ParseResult) -> None:
    interest = [tx for tx in result.transactions if tx.tx_type == TransactionType.INTEREST]
    assert len(interest) == 1


def test_charges_are_positive(result: ParseResult) -> None:
    charges = [tx for tx in result.transactions if tx.tx_type == TransactionType.CHARGE]
    assert len(charges) == 38
    assert all(tx.amount > 0 for tx in charges)


def test_installment_count(result: ParseResult) -> None:
    assert sum(bool(tx.installment) for tx in result.transactions) == 3


def test_transaction_types(result: ParseResult) -> None:
    assert Counter(tx.tx_type.value for tx in result.transactions) == {
        "charge": 38,
        "credit": 2,
        "fee": 1,
        "interest": 1,
        "msi": 3,
        "msi_adjustment": 2,
        "payment": 3,
        "tax": 1,
    }


def test_amount_totals_in_cents(result: ParseResult) -> None:
    assert sum(round(tx.amount * 100) for tx in result.transactions if tx.amount > 0) == 7541660
    assert sum(round(tx.amount * 100) for tx in result.transactions if tx.amount < 0) == -5313048
