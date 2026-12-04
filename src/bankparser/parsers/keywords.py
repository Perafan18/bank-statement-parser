"""Shared BBVA/HSBC description keywords, matched as complete words."""

from __future__ import annotations

import re

CARD_PAYMENT_RE = re.compile(r"^\s*(?:SU\s*)?PAGO\b|\bBMOVIL\.PAGO\s+TDC\b", re.IGNORECASE)
TAX_RE = re.compile(r"\bIVA\b", re.IGNORECASE)
INTEREST_RE = re.compile(
    r"\b(?:(?P<interest_free>SIN\s+|S/\s*))?INTER[EÉ]S(?:ES)?\b", re.IGNORECASE
)


def is_card_payment(description: str) -> bool:
    """Recognize card payments without matching merchant payment processors."""
    return bool(CARD_PAYMENT_RE.search(description))


def is_tax(description: str) -> bool:
    """Recognize the IVA keyword without matching names such as IVAN."""
    return bool(TAX_RE.search(description))


def is_interest(description: str) -> bool:
    """Recognize interest keywords, excluding SIN INTERESES and S/INTERESES."""
    return any(match.group("interest_free") is None for match in INTEREST_RE.finditer(description))
