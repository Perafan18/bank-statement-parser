"""Integration tests for AmexParser using generated PDF fixture."""

from __future__ import annotations

from collections import Counter
from datetime import date
from pathlib import Path

import pytest

from bankparser.models import ParseResult, TransactionType
from bankparser.parsers.amex import AmexParser


@pytest.fixture(scope="module")
def result(amex_pdf: Path) -> ParseResult:
    return AmexParser().parse(amex_pdf)


def test_bank_is_amex(result: ParseResult) -> None:
    assert result.info.bank == "amex"


def test_account_number(result: ParseResult) -> None:
    assert result.info.account_number.startswith("3717")


def test_period_crosses_year(result: ParseResult) -> None:
    assert result.info.period_start is not None
    assert result.info.period_end is not None
    assert result.info.period_start.month == 12
    assert result.info.period_start.year == 2025
    assert result.info.period_end.month == 1
    assert result.info.period_end.year == 2026


def test_cut_date(result: ParseResult) -> None:
    assert result.info.cut_date == date(2026, 1, 8)


def test_cardholder(result: ParseResult) -> None:
    assert result.info.cardholder == "PEDRO MARTINEZ GONZALEZ"


def test_transaction_count(result: ParseResult) -> None:
    assert len(result.transactions) == 61


def test_no_warnings(result: ParseResult) -> None:
    assert len(result.warnings) == 0


def test_cardholder_totals_reconcile(result: ParseResult) -> None:
    assert [(c.label, round(c.expected * 100), round(c.actual * 100)) for c in result.checks] == [
        ("Amex total PEDRO MARTINEZ GONZALEZ", 2999954, 2999954),
        ("Amex total MARIA LOPEZ HERNANDEZ", 929670, 929670),
    ]
    assert all(c.ok and c.difference == 0 for c in result.checks)


def test_december_dates_are_2025(result: ParseResult) -> None:
    dec_txs = [tx for tx in result.transactions if tx.date.month == 12]
    assert len(dec_txs) > 0
    assert all(tx.date.year == 2025 for tx in dec_txs)


def test_january_dates_are_2026(result: ParseResult) -> None:
    jan_txs = [tx for tx in result.transactions if tx.date.month == 1]
    assert len(jan_txs) > 0
    assert all(tx.date.year == 2026 for tx in jan_txs)


def test_has_payments(result: ParseResult) -> None:
    payments = [tx for tx in result.transactions if tx.tx_type == TransactionType.PAYMENT]
    assert len(payments) == 3
    assert all(tx.amount < 0 for tx in payments)


def test_has_credits(result: ParseResult) -> None:
    credits = [tx for tx in result.transactions if tx.tx_type == TransactionType.CREDIT]
    assert len(credits) == 3
    assert all(tx.amount < 0 for tx in credits)


def test_has_foreign_currency(result: ParseResult) -> None:
    foreign = [tx for tx in result.transactions if tx.original_currency == "USD"]
    assert len(foreign) == 3


def test_has_installments(result: ParseResult) -> None:
    with_installment = [tx for tx in result.transactions if tx.installment]
    assert len(with_installment) == 3


def test_has_fee(result: ParseResult) -> None:
    fees = [tx for tx in result.transactions if tx.tx_type == TransactionType.FEE]
    assert len(fees) == 1


def test_has_tax(result: ParseResult) -> None:
    taxes = [tx for tx in result.transactions if tx.tx_type == TransactionType.TAX]
    assert len(taxes) == 1


def test_has_interest(result: ParseResult) -> None:
    interest = [tx for tx in result.transactions if tx.tx_type == TransactionType.INTEREST]
    assert len(interest) == 2


def test_has_multiple_cardholders(result: ParseResult) -> None:
    cardholders = {tx.cardholder for tx in result.transactions}
    assert cardholders == {"MARIA LOPEZ HERNANDEZ", "PEDRO MARTINEZ GONZALEZ"}


def test_charges_are_positive(result: ParseResult) -> None:
    charges = [tx for tx in result.transactions if tx.tx_type == TransactionType.CHARGE]
    assert len(charges) == 49
    assert all(tx.amount > 0 for tx in charges)


def test_no_installment_plans(result: ParseResult) -> None:
    assert result.installment_plans == []


def test_transaction_types(result: ParseResult) -> None:
    assert Counter(tx.tx_type.value for tx in result.transactions) == {
        "charge": 49,
        "credit": 3,
        "fee": 1,
        "interest": 2,
        "msi": 1,
        "msi_adjustment": 1,
        "payment": 3,
        "tax": 1,
    }


def test_amount_totals_in_cents(result: ParseResult) -> None:
    assert sum(round(tx.amount * 100) for tx in result.transactions if tx.amount > 0) == 7780141
    assert sum(round(tx.amount * 100) for tx in result.transactions if tx.amount < 0) == -3850517
