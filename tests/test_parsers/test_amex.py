"""Tests for the Amex Mexico parser."""

from datetime import date

import pytest

from bankparser.parsers.base import BaseParser


class TestBaseParserHelpers:
    """Test shared helper methods from BaseParser."""

    def test_parse_spanish_date(self):
        d = BaseParser.parse_spanish_date(15, "Enero", 2026)
        assert d == date(2026, 1, 15)

    def test_parse_spanish_date_lowercase(self):
        d = BaseParser.parse_spanish_date(8, "febrero", 2026)
        assert d == date(2026, 2, 8)

    def test_parse_spanish_date_invalid_month(self):
        with pytest.raises(ValueError):
            BaseParser.parse_spanish_date(1, "Foobar", 2026)

    def test_parse_mx_amount(self):
        assert BaseParser.parse_mx_amount("1,234.56") == 1234.56
        assert BaseParser.parse_mx_amount("99.00") == 99.0
        assert BaseParser.parse_mx_amount("10,972.15") == 10972.15

    def test_parse_mx_amount_with_dollar_sign(self):
        assert BaseParser.parse_mx_amount("$1,500.00") == 1500.0

    def test_parse_mx_amount_bad_input(self):
        """OCR artifacts or empty strings should raise ValueError with context."""
        with pytest.raises(ValueError, match="Cannot parse amount"):
            BaseParser.parse_mx_amount("")

    def test_parse_mx_amount_ocr_artifact(self):
        """Letter O instead of digit 0 should raise ValueError with context."""
        with pytest.raises(ValueError, match="Cannot parse amount"):
            BaseParser.parse_mx_amount("1O4.50")
