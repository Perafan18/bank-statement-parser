"""Exercise real PDF parsing, categorization, and CSV export through the CLI."""

from __future__ import annotations

import csv
from collections import Counter
from decimal import Decimal
from pathlib import Path

import pytest
from click.testing import CliRunner

from bankparser.cli import main


@pytest.mark.parametrize(
    ("fmt", "positive_cents", "negative_cents"),
    [
        ("generic", 15_321_801, -9_163_565),
        ("sure", 9_163_565, -15_321_801),
        ("monarch", 9_163_565, -15_321_801),
    ],
)
def test_parse_pdfs_to_csv(
    bbva_pdf: Path,
    amex_pdf: Path,
    tmp_path: Path,
    fmt: str,
    positive_cents: int,
    negative_cents: int,
) -> None:
    output = tmp_path / f"transactions-{fmt}.csv"
    result = CliRunner().invoke(
        main,
        ["parse", str(bbva_pdf), str(amex_pdf), "--no-ask", "--format", fmt, "-o", str(output)],
    )

    assert result.exit_code == 0, result.output
    sections = result.output.split("Parsing: ")[1:]
    assert len(sections) == 2
    for section, pdf in zip(sections, (bbva_pdf, amex_pdf), strict=True):
        assert section.startswith(pdf.name)
        assert section.count("Totals match the statement (2 checks)") == 1

    with output.open(encoding="utf-8-sig", newline="") as csv_file:
        rows = [
            {key.lower(): value for key, value in row.items()} for row in csv.DictReader(csv_file)
        ]

    assert len(rows) == 112
    banks = Counter(
        (row["bank"] if fmt == "generic" else row["account"].split(" - ", 1)[0]).lower()
        for row in rows
    )
    assert banks == {"bbva": 51, "amex": 61}
    amounts = [Decimal(row["amount"]) * 100 for row in rows]
    assert all(amount == amount.to_integral_value() for amount in amounts)
    cents = [int(amount) for amount in amounts]
    assert sum(amount for amount in cents if amount > 0) == positive_cents
    assert sum(amount for amount in cents if amount < 0) == negative_cents
    assert all(row["category"].strip() for row in rows)

    description_key = {"generic": "description", "sure": "name", "monarch": "merchant"}[fmt]
    payments = [
        row
        for row in rows
        if row[description_key].startswith(
            ("GRACIAS POR SU PAGO", "BMOVIL.PAGO TDC", "PAGO EN SUCURSAL BANCARIA")
        )
    ]
    assert len(payments) == 6
    assert all(row["category"] == "Payment" for row in payments)


def test_parse_bbva_charges_only(bbva_pdf: Path, tmp_path: Path) -> None:
    output = tmp_path / "bbva-charges.csv"
    result = CliRunner().invoke(
        main,
        ["parse", str(bbva_pdf), "--no-ask", "--charges-only", "-o", str(output)],
    )

    assert result.exit_code == 0, result.output
    with output.open(encoding="utf-8-sig", newline="") as csv_file:
        rows = list(csv.DictReader(csv_file))

    assert len(rows) == 40
    assert Counter(row["type"] for row in rows) == {"charge": 38, "credit": 2}
