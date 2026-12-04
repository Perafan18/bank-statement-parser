"""Integration tests for BBVAParser using generated PDF fixture."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from bankparser.models import TransactionType
from bankparser.parsers.bbva import BBVAParser

FIXTURE = Path(__file__).parent.parent / "fixtures" / "pdfs" / "bbva_jan_2026.pdf"

pytestmark = pytest.mark.skipif(not FIXTURE.exists(), reason="BBVA PDF fixture not generated")


@pytest.fixture(scope="module")
def result():
    parser = BBVAParser()
    return parser.parse(FIXTURE)


def test_bank_is_bbva(result):
    assert result.info.bank == "bbva"


def test_account_number(result):
    assert result.info.account_number == "4152313800123456"


def test_period_dates(result):
    assert result.info.period_start == date(2026, 1, 8)
    assert result.info.period_end == date(2026, 2, 7)


def test_cut_date(result):
    assert result.info.cut_date == date(2026, 2, 7)


def test_cardholder(result):
    assert result.info.cardholder == "PEDRO MARTINEZ GONZALEZ"


def test_previous_balance(result):
    assert result.info.previous_balance == 45000.0


def test_transaction_count(result):
    assert len(result.transactions) == 51
    assert result.total_charges == pytest.approx(75416.60)
    assert result.total_credits == pytest.approx(-53130.48)
    assert all(tx.date >= date(2026, 1, 7) for tx in result.transactions)


def test_no_warnings(result):
    assert len(result.warnings) == 0


def test_statement_totals_reconcile(result):
    assert [(c.label, c.expected, c.actual) for c in result.checks] == [
        ("BBVA total cargos", 75416.60, 75416.60),
        ("BBVA total abonos", 53130.48, 53130.48),
    ]
    assert all(c.ok for c in result.checks)


def test_has_payments(result):
    payments = [tx for tx in result.transactions if tx.tx_type == TransactionType.PAYMENT]
    assert len(payments) == 3
    assert all(tx.amount < 0 for tx in payments)


def test_has_charges(result):
    charges = [tx for tx in result.transactions if tx.tx_type == TransactionType.CHARGE]
    assert len(charges) == 38
    assert all(tx.amount > 0 for tx in charges)


def test_has_foreign_currency(result):
    foreign = [tx for tx in result.transactions if tx.original_currency == "USD"]
    assert len(foreign) == 3


def test_has_msi(result):
    msi = [tx for tx in result.transactions if tx.tx_type == TransactionType.MSI]
    assert len(msi) == 3
    assert len(result.installment_plans) == 7
    assert sum(plan.with_interest for plan in result.installment_plans) == 3
    assert result.installment_plans[0].original_amount == 11770.00
    assert result.installment_plans[4].date == date(2023, 11, 16)


def test_refunds_are_credits(result):
    credits = [tx for tx in result.transactions if tx.tx_type == TransactionType.CREDIT]
    assert [(tx.description, tx.amount) for tx in credits] == [
        ("DEVOLUCION LIVERPOOL", -1200.00),
        ("DEVOLUCION AMAZON MX", -350.00),
    ]


def test_has_msi_adjustments(result):
    adjustments = [tx for tx in result.transactions if tx.tx_type == TransactionType.MSI_ADJUSTMENT]
    assert len(adjustments) == 2


def test_has_fee(result):
    fees = [tx for tx in result.transactions if tx.tx_type == TransactionType.FEE]
    assert len(fees) == 1


def test_has_tax(result):
    taxes = [tx for tx in result.transactions if tx.tx_type == TransactionType.TAX]
    assert len(taxes) == 1


def test_has_interest(result):
    interest = [tx for tx in result.transactions if tx.tx_type == TransactionType.INTEREST]
    assert len(interest) == 1


def test_charges_are_positive(result):
    charges = [tx for tx in result.transactions if tx.tx_type == TransactionType.CHARGE]
    assert len(charges) > 0
    assert all(tx.amount > 0 for tx in charges)
