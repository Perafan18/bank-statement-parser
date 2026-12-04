"""Tests for the CLI interface."""

from __future__ import annotations

import csv
from datetime import date
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from click.testing import CliRunner

from bankparser.cli import get_db, main
from bankparser.models import (
    ParseResult,
    ReconciliationCheck,
    StatementInfo,
    Transaction,
    TransactionType,
)
from bankparser.parsers.bbva import BBVAParser


@pytest.fixture
def runner() -> CliRunner:
    return CliRunner()


@pytest.fixture
def mock_parse_result() -> ParseResult:
    """A minimal ParseResult for mocking registry.parse()."""
    info = StatementInfo(bank="amex")
    txs = [
        Transaction(
            date=date(2026, 1, 15),
            description="OXXO TONALA",
            amount=48.50,
            bank="amex",
            tx_type=TransactionType.CHARGE,
        ),
        Transaction(
            date=date(2026, 1, 16),
            description="GRACIAS POR SU PAGO",
            amount=-10000.00,
            bank="amex",
            tx_type=TransactionType.PAYMENT,
        ),
        Transaction(
            date=date(2026, 1, 17),
            description="INTERÉS FINANCIERO",
            amount=500.00,
            bank="amex",
            tx_type=TransactionType.INTEREST,
        ),
        Transaction(
            date=date(2026, 1, 18),
            description="IVA APLICABLE",
            amount=80.00,
            bank="amex",
            tx_type=TransactionType.TAX,
        ),
        Transaction(
            date=date(2026, 1, 19),
            description="MACSTORE MSI",
            amount=1000.00,
            bank="amex",
            tx_type=TransactionType.MSI,
            installment="01 DE 12",
        ),
    ]
    txs.extend(
        [
            Transaction(
                date=date(2026, 1, 20),
                description="COMISION ANUAL",
                amount=125.00,
                bank="amex",
                tx_type=TransactionType.FEE,
            ),
            Transaction(
                date=date(2026, 1, 21),
                description="OXXO DEVOLUCION",
                amount=-20.00,
                bank="amex",
                tx_type=TransactionType.CREDIT,
            ),
            Transaction(
                date=date(2026, 1, 22),
                description="AJUSTE MSI",
                amount=-1000.00,
                bank="amex",
                tx_type=TransactionType.MSI_ADJUSTMENT,
            ),
            Transaction(
                date=date(2026, 1, 23),
                description="TIENDA SIN REGLA",
                amount=25.00,
                bank="amex",
                tx_type=TransactionType.CHARGE,
            ),
        ]
    )
    for index, tx in enumerate(txs):
        tx.cardholder = "JUAN GARCIA" if index in {0, 2, 3, 6, 7} else "MARIA LOPEZ"
    return ParseResult(info=info, transactions=txs, warnings=["Test warning"])


class TestMainGroup:
    def test_version(self, runner):
        result = runner.invoke(main, ["--version"])
        assert result.exit_code == 0
        assert "bankparse" in result.output

    def test_help(self, runner):
        result = runner.invoke(main, ["--help"])
        assert result.exit_code == 0
        assert "Parse Mexican bank statement PDFs" in result.output


class TestParseCommand:
    @pytest.fixture(autouse=True)
    def seed_parse_rules(self, isolated_home: None) -> None:
        db = get_db()
        try:
            db.add_rule("OXXO", "Shopping")
        finally:
            db.close()

    @pytest.mark.parametrize("charges_only", [False, True])
    @pytest.mark.parametrize(
        "fmt, expected_amount", [("generic", "-100.00"), ("sure", "100.00"), ("monarch", "100.00")]
    )
    def test_bbva_refund_survives_charges_only_and_plans_are_not_exported(
        self, runner, tmp_path, tmp_db, fmt, expected_amount, charges_only
    ):
        pdf = tmp_path / "statement.pdf"
        pdf.write_bytes(b"%PDF-1.4 fake")
        text = """10-ene-2026 11-ene-2026 DEVOLUCION TIENDA - $100.00
10-ene-2026 11-ene-2026 BMOVIL.PAGO TDC - $200.00
COMPRAS Y CARGOS DIFERIDOS A MESES SIN INTERESES
10-ene-2026 PLAN TIENDA $900.00 $600.00 $300.00 1 de 3 0.00%"""
        output = tmp_path / "out.csv"
        args = ["parse", str(pdf), "--bank", "bbva", "--no-ask", "-f", fmt, "-o", str(output)]
        if charges_only:
            args.append("--charges-only")
        with (
            patch.object(BBVAParser, "extract_text_from_pdf", return_value=[text]),
            patch("bankparser.cli.get_db", return_value=tmp_db),
        ):
            result = runner.invoke(main, args)
        assert result.exit_code == 0, result.output
        with output.open(newline="", encoding="utf-8") as stream:
            rows = list(csv.DictReader(stream))
        assert len(rows) == (1 if charges_only else 2)
        refund = next(row for row in rows if "DEVOLUCION TIENDA" in row.values())
        assert expected_amount in refund.values()
        assert "Payment" not in refund.values()

    @pytest.mark.parametrize("checks_ok", [[], [True, True], [True, False]])
    def test_parse_reports_only_all_passing_totals(
        self, runner, tmp_path, mock_parse_result, checks_ok
    ):
        mock_parse_result.checks = [
            ReconciliationCheck("test total", 10.0, 10.0 if ok else 9.0) for ok in checks_ok
        ]
        pdf = tmp_path / "statement.pdf"
        pdf.write_bytes(b"%PDF-1.4 fake")
        with patch("bankparser.cli.create_default_registry") as registry:
            registry.return_value.parse.return_value = mock_parse_result
            result = runner.invoke(
                main, ["parse", str(pdf), "--no-ask", "-o", str(tmp_path / "out.csv")]
            )
        assert result.exit_code == 0
        if checks_ok == [True, True]:
            assert "Totals match the statement (2 checks)" in result.output
            assert result.output.index("9 transactions") < result.output.index("Totals match")
        else:
            assert "Totals match the statement" not in result.output

    def test_parse_file_not_found(self, runner, tmp_path):
        result = runner.invoke(main, ["parse", str(tmp_path / "nonexistent.pdf")])
        assert result.exit_code != 0
        assert "File not found" in result.output

    def test_parse_non_pdf(self, runner, tmp_path):
        txt_file = tmp_path / "file.txt"
        txt_file.write_text("hello")
        result = runner.invoke(main, ["parse", str(txt_file)])
        assert result.exit_code != 0
        assert "Skipping non-PDF" in result.output

    @pytest.mark.parametrize(
        "options, expected_indices",
        [
            ([], [0, 1, 2, 3, 4, 5, 6, 7, 8]),
            (["--no-fees"], [0, 1, 4, 6, 8]),
            (["--no-msi"], [0, 1, 2, 3, 5, 6, 7, 8]),
            (["--charges-only"], [0, 6, 8]),
            (["--cardholder", "jUaN"], [0, 2, 3, 6, 7]),
        ],
        ids=["all", "no-fees", "no-msi", "charges-only", "cardholder"],
    )
    def test_parse_csv_content_and_filters(
        self,
        runner: CliRunner,
        tmp_path: Path,
        mock_parse_result: ParseResult,
        options: list[str],
        expected_indices: list[int],
    ) -> None:
        pdf = tmp_path / "statement.pdf"
        pdf.write_bytes(b"%PDF-1.4 fake")
        output = tmp_path / "out.csv"
        with patch("bankparser.cli.create_default_registry") as registry:
            registry.return_value.parse.return_value = mock_parse_result
            result = runner.invoke(
                main, ["parse", str(pdf), "--no-ask", "-o", str(output), *options]
            )
        assert result.exit_code == 0, result.output
        with output.open(newline="", encoding="utf-8") as stream:
            rows = list(csv.DictReader(stream))
        expected = [
            ("OXXO TONALA", "48.50", "charge", "Shopping", "JUAN GARCIA"),
            ("GRACIAS POR SU PAGO", "-10000.00", "payment", "Payment", "MARIA LOPEZ"),
            ("INTERÉS FINANCIERO", "500.00", "interest", "Interest", "JUAN GARCIA"),
            ("IVA APLICABLE", "80.00", "tax", "Tax", "JUAN GARCIA"),
            ("MACSTORE MSI", "1000.00", "msi", "MSI Installment", "MARIA LOPEZ"),
            ("COMISION ANUAL", "125.00", "fee", "Fees", "MARIA LOPEZ"),
            ("OXXO DEVOLUCION", "-20.00", "credit", "Shopping", "JUAN GARCIA"),
            ("AJUSTE MSI", "-1000.00", "msi_adjustment", "MSI Adjustment", "JUAN GARCIA"),
            ("TIENDA SIN REGLA", "25.00", "charge", "Uncategorized", "MARIA LOPEZ"),
        ]
        assert [
            (row["description"], row["amount"], row["type"], row["category"], row["cardholder"])
            for row in rows
        ] == [expected[index] for index in expected_indices]
        assert "MagicMock" not in output.read_text(encoding="utf-8")

    def test_parse_with_format(
        self, runner: CliRunner, tmp_path: Path, mock_parse_result: ParseResult
    ) -> None:
        pdf = tmp_path / "stmt.pdf"
        pdf.write_bytes(b"%PDF-1.4 fake")
        output = tmp_path / "out.csv"
        with patch("bankparser.cli.create_default_registry") as registry:
            registry.return_value.parse.return_value = mock_parse_result
            result = runner.invoke(
                main, ["parse", str(pdf), "--no-ask", "-f", "sure", "-o", str(output)]
            )
        assert result.exit_code == 0, result.output
        with output.open(newline="", encoding="utf-8") as stream:
            reader = csv.DictReader(stream)
            assert reader.fieldnames == [
                "date",
                "name",
                "amount",
                "currency",
                "category",
                "tags",
                "account",
                "notes",
            ]
            rows = list(reader)
        assert [(row["name"], row["amount"], row["category"]) for row in rows] == [
            ("OXXO TONALA", "-48.50", "Shopping"),
            ("GRACIAS POR SU PAGO", "10000.00", "Payment"),
            ("INTERÉS FINANCIERO", "-500.00", "Interest"),
            ("IVA APLICABLE", "-80.00", "Tax"),
            ("MACSTORE MSI", "-1000.00", "MSI Installment"),
            ("COMISION ANUAL", "-125.00", "Fees"),
            ("OXXO DEVOLUCION", "20.00", "Shopping"),
            ("AJUSTE MSI", "1000.00", "MSI Adjustment"),
            ("TIENDA SIN REGLA", "-25.00", "Uncategorized"),
        ]
        assert "MagicMock" not in output.read_text(encoding="utf-8")

    def test_parse_error_in_parser(self, runner: CliRunner, tmp_path: Path) -> None:
        pdf = tmp_path / "bad.pdf"
        pdf.write_bytes(b"%PDF-1.4 fake")
        with patch("bankparser.cli.create_default_registry") as registry:
            registry.return_value.parse.side_effect = ValueError("Cannot detect bank")
            result = runner.invoke(main, ["parse", str(pdf)])
        assert result.exit_code != 0
        assert "Cannot detect bank" in result.output

    def test_parse_no_ask(
        self, runner: CliRunner, tmp_path: Path, mock_parse_result: ParseResult
    ) -> None:
        pdf = tmp_path / "stmt.pdf"
        pdf.write_bytes(b"%PDF-1.4 fake")
        output = tmp_path / "out.csv"
        with (
            patch("bankparser.cli.create_default_registry") as registry,
            patch("bankparser.cli.prompt_categorize") as prompt,
        ):
            registry.return_value.parse.return_value = mock_parse_result
            result = runner.invoke(main, ["parse", str(pdf), "--no-ask", "-o", str(output)])
        assert result.exit_code == 0, result.output
        prompt.assert_not_called()
        with output.open(newline="", encoding="utf-8") as stream:
            rows = list(csv.DictReader(stream))
        assert len(rows) == 9
        assert rows[-1]["category"] == "Uncategorized"

    def test_parse_multiple_files(
        self, runner: CliRunner, tmp_path: Path, mock_parse_result: ParseResult
    ) -> None:
        pdf1 = tmp_path / "a.pdf"
        pdf2 = tmp_path / "b.pdf"
        pdf1.write_bytes(b"%PDF-1.4 fake")
        pdf2.write_bytes(b"%PDF-1.4 fake")
        output = tmp_path / "all.csv"
        with patch("bankparser.cli.create_default_registry") as registry:
            registry.return_value.parse.return_value = mock_parse_result
            result = runner.invoke(
                main, ["parse", str(pdf1), str(pdf2), "--no-ask", "-o", str(output)]
            )
        assert result.exit_code == 0, result.output
        with output.open(newline="", encoding="utf-8") as stream:
            rows = list(csv.DictReader(stream))
        assert len(rows) == 18
        assert [row["description"] for row in rows] == [
            description
            for description in [
                "OXXO TONALA",
                "GRACIAS POR SU PAGO",
                "INTERÉS FINANCIERO",
                "IVA APLICABLE",
                "MACSTORE MSI",
                "COMISION ANUAL",
                "OXXO DEVOLUCION",
                "AJUSTE MSI",
                "TIENDA SIN REGLA",
            ]
            for _ in range(2)
        ]
        assert {row["category"] for row in rows} == {
            "Shopping",
            "Payment",
            "Interest",
            "Tax",
            "MSI Installment",
            "Fees",
            "MSI Adjustment",
            "Uncategorized",
        }


class TestCategoriesCommands:
    def test_categories_list(self, runner, tmp_path):
        with patch("bankparser.cli.get_db") as mock_get_db:
            mock_db = MagicMock()
            mock_db.list_categories.return_value = [
                {"name": "Shopping", "parent_name": None, "icon": "🛍️"},
                {"name": "Food", "parent_name": None, "icon": "🍔"},
            ]
            mock_get_db.return_value = mock_db

            result = runner.invoke(main, ["categories", "list"])
            assert result.exit_code == 0
            assert "Shopping" in result.output
            assert "2 categories total" in result.output

    def test_categories_add(self, runner):
        with patch("bankparser.cli.get_db") as mock_get_db:
            mock_db = MagicMock()
            mock_get_db.return_value = mock_db

            result = runner.invoke(main, ["categories", "add", "Pets", "--icon", "🐕"])
            assert result.exit_code == 0
            assert "Added category" in result.output
            mock_db.add_category.assert_called_once_with("Pets", None, "🐕")

    def test_categories_add_with_parent(self, runner):
        with patch("bankparser.cli.get_db") as mock_get_db:
            mock_db = MagicMock()
            mock_get_db.return_value = mock_db

            result = runner.invoke(main, ["categories", "add", "Fast Food", "--parent", "Food"])
            assert result.exit_code == 0
            mock_db.add_category.assert_called_once_with("Fast Food", "Food", "")

    def test_categories_add_error(self, runner):
        with patch("bankparser.cli.get_db") as mock_get_db:
            mock_db = MagicMock()
            mock_db.add_category.side_effect = Exception("duplicate")
            mock_get_db.return_value = mock_db

            result = runner.invoke(main, ["categories", "add", "Shopping"])
            assert "duplicate" in result.output

    def test_categories_remove(self, runner):
        with patch("bankparser.cli.get_db") as mock_get_db:
            mock_db = MagicMock()
            mock_get_db.return_value = mock_db

            result = runner.invoke(main, ["categories", "remove", "Pets", "--yes"])
            assert result.exit_code == 0
            assert "Removed category" in result.output


class TestRulesCommands:
    def test_rules_list(self, runner):
        with patch("bankparser.cli.get_db") as mock_get_db:
            mock_db = MagicMock()
            mock_db.list_rules.return_value = [
                {
                    "id": 1,
                    "priority": 10,
                    "bank": "*",
                    "pattern": "OXXO",
                    "category_name": "Shopping",
                },
            ]
            mock_get_db.return_value = mock_db

            result = runner.invoke(main, ["rules", "list"])
            assert result.exit_code == 0
            assert "OXXO" in result.output
            assert "1 rules total" in result.output

    def test_rules_list_by_bank(self, runner):
        with patch("bankparser.cli.get_db") as mock_get_db:
            mock_db = MagicMock()
            mock_db.list_rules.return_value = []
            mock_get_db.return_value = mock_db

            result = runner.invoke(main, ["rules", "list", "--bank", "bbva"])
            assert result.exit_code == 0
            mock_db.list_rules.assert_called_once_with("bbva")

    def test_rules_add(self, runner):
        with patch("bankparser.cli.get_db") as mock_get_db:
            mock_db = MagicMock()
            mock_get_db.return_value = mock_db

            result = runner.invoke(main, ["rules", "add", "COSTCO", "Groceries"])
            assert result.exit_code == 0
            assert "COSTCO" in result.output
            mock_db.add_rule.assert_called_once_with("COSTCO", "Groceries", "*", 10)

    def test_rules_add_with_options(self, runner):
        with patch("bankparser.cli.get_db") as mock_get_db:
            mock_db = MagicMock()
            mock_get_db.return_value = mock_db

            result = runner.invoke(
                main,
                ["rules", "add", "VET", "Pets", "--bank", "amex", "--priority", "20"],
            )
            assert result.exit_code == 0
            mock_db.add_rule.assert_called_once_with("VET", "Pets", "amex", 20)

    def test_rules_remove(self, runner):
        with patch("bankparser.cli.get_db") as mock_get_db:
            mock_db = MagicMock()
            mock_get_db.return_value = mock_db

            result = runner.invoke(main, ["rules", "remove", "42"])
            assert result.exit_code == 0
            assert "Removed rule #42" in result.output
            mock_db.remove_rule.assert_called_once_with(42)


class TestInfoCommand:
    def test_info(self, runner):
        with patch("bankparser.cli.get_db") as mock_get_db:
            mock_db = MagicMock()
            mock_db.db_path = "/tmp/test.db"
            mock_db.category_count.return_value = 22
            mock_db.rule_count.return_value = 80
            mock_get_db.return_value = mock_db

            result = runner.invoke(main, ["info"])
            assert result.exit_code == 0
            assert "22" in result.output
            assert "80" in result.output
