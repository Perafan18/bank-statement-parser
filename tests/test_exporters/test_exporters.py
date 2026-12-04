"""Tests for CSV exporters."""

import csv
from datetime import date
from pathlib import Path

import pytest

from bankparser.exporters import available_formats, get_exporter
from bankparser.exporters.generic import GenericExporter
from bankparser.exporters.monarch import MonarchExporter
from bankparser.exporters.sure import SureExporter
from bankparser.models import Transaction, TransactionType


class TestAmountConventions:
    @pytest.mark.parametrize(
        ("format_name", "amount_header", "expected_amounts"),
        [
            ("generic", "amount", ["499.00", "-10000.00", "-125.50"]),
            ("sure", "amount", ["-499.00", "10000.00", "125.50"]),
            ("monarch", "Amount", ["-499.00", "10000.00", "125.50"]),
        ],
    )
    def test_charge_payment_and_refund(
        self,
        format_name: str,
        amount_header: str,
        expected_amounts: list[str],
        tmp_path: Path,
    ) -> None:
        transactions = [
            Transaction(date(2026, 1, 15), "Purchase", 499.00, tx_type=TransactionType.CHARGE),
            Transaction(date(2026, 1, 16), "Payment", -10000.00, tx_type=TransactionType.PAYMENT),
            Transaction(date(2026, 1, 17), "Refund", -125.50, tx_type=TransactionType.CREDIT),
        ]
        output = tmp_path / "amounts.csv"
        get_exporter(format_name).export(transactions, output)

        with open(output) as f:
            rows = list(csv.DictReader(f))
        assert [row[amount_header] for row in rows] == expected_amounts
        assert [tx.amount for tx in transactions] == [499.00, -10000.00, -125.50]

    @pytest.mark.parametrize(
        ("format_name", "amount_header"),
        [("generic", "amount"), ("sure", "amount"), ("monarch", "Amount")],
    )
    @pytest.mark.parametrize("amount", [0.0, -0.0, 0.004, -0.004])
    def test_zero_has_no_negative_sign(
        self, format_name: str, amount_header: str, amount: float, tmp_path: Path
    ) -> None:
        output = tmp_path / "zero.csv"
        tx = Transaction(date(2026, 1, 15), "Zero", amount)
        get_exporter(format_name).export([tx], output)

        with open(output) as f:
            row = next(csv.DictReader(f))
        assert row[amount_header] == "0.00"

    @pytest.mark.parametrize(
        ("format_name", "notes_header", "expected_notes"),
        [
            ("sure", "notes", "USD 35.45 @ 17.76559"),
            ("monarch", "Notes", "USD 35.45"),
        ],
    )
    @pytest.mark.parametrize(
        ("amount", "tx_type"),
        [(629.79, TransactionType.CHARGE), (-629.79, TransactionType.CREDIT)],
    )
    def test_original_foreign_amount_stays_unsigned(
        self,
        format_name: str,
        notes_header: str,
        expected_notes: str,
        amount: float,
        tx_type: TransactionType,
        tmp_path: Path,
    ) -> None:
        tx = Transaction(
            date=date(2026, 1, 15),
            description="Foreign transaction",
            amount=amount,
            tx_type=tx_type,
            original_amount=35.45,
            original_currency="USD",
            exchange_rate=17.76559,
        )
        output = tmp_path / "foreign.csv"
        get_exporter(format_name).export([tx], output)

        with open(output) as f:
            row = next(csv.DictReader(f))
        assert row[notes_header] == expected_notes


class TestExporterRegistry:
    def test_available_formats(self):
        formats = available_formats()
        assert "generic" in formats
        assert "sure" in formats
        assert "monarch" in formats

    def test_get_exporter(self):
        assert isinstance(get_exporter("generic"), GenericExporter)
        assert isinstance(get_exporter("sure"), SureExporter)

    def test_get_unknown_exporter(self):
        with pytest.raises(ValueError):
            get_exporter("nonexistent")


class TestGenericExporter:
    def test_headers(self):
        exp = GenericExporter()
        headers = exp.get_headers()
        assert "date" in headers
        assert "amount" in headers
        assert "description" in headers

    def test_export_creates_file(self, sample_transactions, tmp_path):
        exp = GenericExporter()
        output = tmp_path / "test.csv"
        exp.export(sample_transactions, output)

        assert output.exists()
        with open(output) as f:
            reader = csv.DictReader(f)
            rows = list(reader)
            assert len(rows) == 7

    def test_export_amounts_correct(self, sample_transactions, tmp_path):
        exp = GenericExporter()
        output = tmp_path / "test.csv"
        exp.export(sample_transactions, output)

        with open(output) as f:
            reader = csv.DictReader(f)
            rows = list(reader)
            # Payment should be negative
            payment_row = [r for r in rows if "PAGO" in r["description"]][0]
            assert float(payment_row["amount"]) < 0


class TestExchangeRateFormat:
    """Exchange rate should not have trailing zeros."""

    def test_generic_no_trailing_zeros(self, tmp_path):
        from datetime import date

        from bankparser.models import Transaction

        tx = Transaction(
            date=date(2026, 1, 12),
            description="STORE ABROAD",
            amount=179.51,
            bank="hsbc",
            original_amount=9.98,
            original_currency="USD",
            exchange_rate=18.06,
        )
        exp = GenericExporter()
        output = tmp_path / "test.csv"
        exp.export([tx], output)

        with open(output) as f:
            reader = csv.DictReader(f)
            row = list(reader)[0]
            assert row["exchange_rate"] == "18.06"

    def test_generic_preserves_significant_digits(self, tmp_path):
        from datetime import date

        from bankparser.models import Transaction

        tx = Transaction(
            date=date(2026, 1, 12),
            description="STORE ABROAD",
            amount=179.51,
            bank="hsbc",
            original_amount=9.98,
            original_currency="USD",
            exchange_rate=17.99699,
        )
        exp = GenericExporter()
        output = tmp_path / "test.csv"
        exp.export([tx], output)

        with open(output) as f:
            reader = csv.DictReader(f)
            row = list(reader)[0]
            assert row["exchange_rate"] == "17.99699"

    def test_sure_no_trailing_zeros(self, tmp_path):
        from datetime import date

        from bankparser.models import Transaction

        tx = Transaction(
            date=date(2026, 1, 12),
            description="STORE ABROAD",
            amount=179.51,
            bank="hsbc",
            original_amount=9.98,
            original_currency="USD",
            exchange_rate=18.06,
        )
        exp = SureExporter()
        output = tmp_path / "sure.csv"
        exp.export([tx], output)

        with open(output) as f:
            reader = csv.DictReader(f)
            row = list(reader)[0]
            assert "18.06" in row["notes"]
            assert "18.06000" not in row["notes"]


class TestSureExporter:
    def test_headers(self):
        exp = SureExporter()
        assert "name" in exp.get_headers()
        assert "account" in exp.get_headers()

    def test_foreign_in_notes(self, sample_transactions, tmp_path):
        exp = SureExporter()
        output = tmp_path / "sure.csv"
        exp.export(sample_transactions, output)

        with open(output) as f:
            reader = csv.DictReader(f)
            rows = list(reader)
            do_row = [r for r in rows if "DIGITALOCEAN" in r["name"]][0]
            assert "USD" in do_row["notes"]
            assert "35.45" in do_row["notes"]

    def test_installment_in_tags(self, sample_transactions, tmp_path):
        exp = SureExporter()
        output = tmp_path / "sure.csv"
        exp.export(sample_transactions, output)

        with open(output) as f:
            reader = csv.DictReader(f)
            rows = list(reader)
            mac_row = [r for r in rows if "Macstore" in r["name"]][0]
            assert "msi:" in mac_row["tags"]


class TestMonarchExporter:
    def test_headers(self):
        exp = MonarchExporter()
        assert "Merchant" in exp.get_headers()
        assert "Original Currency" in exp.get_headers()

    def test_export(self, sample_transactions, tmp_path):
        exp = MonarchExporter()
        output = tmp_path / "monarch.csv"
        exp.export(sample_transactions, output)

        with open(output) as f:
            reader = csv.DictReader(f)
            rows = list(reader)
            assert len(rows) == 7

    def test_tags_column_uses_tags_not_cardholder(self, tmp_path):
        """Tags column should contain tx.tags, not tx.cardholder."""
        from datetime import date

        from bankparser.models import Transaction

        txs = [
            Transaction(
                date=date(2026, 1, 15),
                description="TEST MERCHANT",
                amount=100.00,
                bank="bbva",
                cardholder="JUAN GARCIA",
                tags=["msi:03/12", "foreign"],
            ),
        ]
        exp = MonarchExporter()
        output = tmp_path / "monarch_tags.csv"
        exp.export(txs, output)

        with open(output) as f:
            reader = csv.DictReader(f)
            row = list(reader)[0]
            assert row["Tags"] == "msi:03/12, foreign"
            assert "JUAN GARCIA" not in row["Tags"]
