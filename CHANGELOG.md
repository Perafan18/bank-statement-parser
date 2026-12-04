# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/).

## [Unreleased]

### Documentation

- Corrected the claim that categorization rules are pre-seeded, including the 0.1.0 entry: a fresh database has 23 categories and no rules. Create rules from the interactive prompt during `bankparse parse` or with `bankparse rules add`.

### Added

- `InstallmentPlan` and `ParseResult.installment_plans` (empty by default) expose BBVA deferred purchase dates, descriptions, original amounts, pending balances, required payments, installment numbers, annual rates, and period interest/tax when present. Plans are not exported to CSV.
- Statement reconciliation checks for BBVA regular-section charges/credits (excluding MSI tables), HSBC charges/credits (summing repeated OCR totals), and Amex totals per cardholder block. Mismatches add warnings without changing transactions; missing totals create no checks.
- `ParseResult.checks` exposes expected/actual totals, cent-based differences, and pass status. The CLI confirms when all checks for a file pass.
- Amex totals use the absolute net of each block, based on the fixture generator; validation against a real statement is still needed.

### Changed

- **BBVA output change:** Deferred purchase table rows (sin/con intereses) no longer create transactions for the original purchase amount. Posted monthly installments remain in the regular transactions. Existing CSV consumers will see fewer rows and lower charge totals without the duplicated plan amounts.
- **Behavior change:** `sure` and `monarch` CSV outputs now negate internal amounts: charges are negative, and payments and refunds/credits are positive. Sure's default `inflows_positive` import setting works as-is. The `generic` sign convention is unchanged.
- Zero amounts are exported as `0.00`, never `-0.00`, in all formats. Original foreign-currency amounts in notes remain unsigned.
- BBVA and HSBC PDF fixture generators now calculate printed totals from their transaction data.

### Fixed

- PDF integration tests generate fresh temporary fixtures per bank and session, validate exact cent totals and reconciliation, and skip HSBC only for missing OCR Python packages or Tesseract. CI installs OCR dependencies and tests Python 3.14. CLI tests isolate the default database and verify CSV categories and filters; obsolete private-file Amex tests were removed.
- HSBC description cleanup preserves merchant names ending in A and removes only a separate trailing A OCR token, in both regular and split-amount transactions.
- BBVA and HSBC purchases marked SIN INTERESES or S/INTERESES remain charges, so `--no-fees` keeps interest-free promotions.
- BBVA refunds are classified as credits; only card payments receive the Payment category and are excluded by `--charges-only`. MSI adjustments retain their type.
- BBVA and HSBC match IVA and INTERES/INTERESES as whole words, avoiding merchant-name false positives. Positive transactions cannot be classified as payments.
- HSBC split-amount transactions use the same card-payment test as classification, preserving positive MERPAGO charges. Foreign refunds retain a negative credit amount, and zero expected foreign amounts skip the exchange-rate sanity check.

## [0.1.0] - 2026-03-01

### Added

- **Parsers:** Amex Mexico, BBVA Mexico TDC, HSBC Mexico TDC (OCR-based)
- **Export formats:** Generic (all fields), Sure/Maybe Finance, Monarch Money
- **Categorization:** SQLite-backed with 23 seeded categories and no pre-seeded rules; create rules from the interactive prompt during `bankparse parse` or with `bankparse rules add`
- **CLI:** `bankparse parse`, `categories`, `rules`, `info` commands
- **OCR support:** HSBC CID-encoded PDFs via pytesseract + pdf2image
- **Multi-cardholder:** Amex statements distinguish titular vs additional
- **Foreign currency:** Original amount, currency code, and exchange rate preserved
- **MSI tracking:** Installment info for both "sin intereses" and "con intereses"
- **Filtering:** By cardholder, transaction type, fees, MSI, charges-only
