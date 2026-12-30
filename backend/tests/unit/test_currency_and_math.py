"""Unit tests for Indonesian currency/date parsing and deterministic Decimal financial math."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from app.tools.sandbox import (
    analyze_income_expense_trend,
    parse_currency_idr,
    parse_transaction_date,
)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Rp 1.250rb", Decimal("1250000.00")),
        ("Rp 1.250 rb", Decimal("1250000.00")),
        ("500k", Decimal("500000.00")),
        ("500rb", Decimal("500000.00")),
        ("Rp 1,5jt", Decimal("1500000.00")),
        ("1.5 juta", Decimal("1500000.00")),
        ("2,5 miliar", Decimal("2500000000.00")),
        ("1,250,000.00", Decimal("1250000.00")),
        ("1.250.000,50", Decimal("1250000.50")),
        ("Rp. 1.250.000,-", Decimal("1250000.00")),
        ("1250000", Decimal("1250000.00")),
        ("IDR 45.000", Decimal("45000.00")),
        (Decimal("98765.43"), Decimal("98765.43")),
        (250000, Decimal("250000.00")),
    ],
)
def test_parse_currency_idr_valid_formats(raw, expected: Decimal) -> None:
    assert parse_currency_idr(raw) == expected


@pytest.mark.parametrize("raw", [None, "", "   ", "Rp", "TBD", "belum jelas", "abc123", True])
def test_parse_currency_idr_ambiguous_returns_none(raw) -> None:
    assert parse_currency_idr(raw) is None


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("2026-12-30", date(2026, 12, 30)),
        ("30/12/2026", date(2026, 12, 30)),
        ("15 Des 2026", date(2026, 12, 15)),
        ("12 Agustus 2026", date(2026, 8, 12)),
        ("invalid-date", None),
        ("", None),
    ],
)
def test_parse_transaction_date(raw, expected: date | None) -> None:
    assert parse_transaction_date(raw) == expected


def test_analyze_income_expense_trend_exact_decimal_and_causal_drivers() -> None:
    records = [
        # November 2026: income 50,000,000; expense 30,000,000; net profit 20,000,000
        {
            "transaction_date": "2026-11-10",
            "transaction_type": "income",
            "category": "Penjualan Grosir",
            "amount": "50000000.00",
        },
        {
            "transaction_date": "2026-11-15",
            "transaction_type": "expense",
            "category": "BBM & Transportasi",
            "amount": "10000000.00",
        },
        {
            "transaction_date": "2026-11-20",
            "transaction_type": "expense",
            "category": "Gaji Staf",
            "amount": "20000000.00",
        },
        # December 2026: income 46,000,000 (-4M); expense 36,000,000 (+6M BBM); net profit 10,000,000 (-50%)
        {
            "transaction_date": "2026-12-10",
            "transaction_type": "income",
            "category": "Penjualan Grosir",
            "amount": "46000000.00",
        },
        {
            "transaction_date": "2026-12-15",
            "transaction_type": "expense",
            "category": "BBM & Transportasi",
            "amount": "16000000.00",
        },
        {
            "transaction_date": "2026-12-20",
            "transaction_type": "expense",
            "category": "Gaji Staf",
            "amount": "20000000.00",
        },
    ]

    result = analyze_income_expense_trend(records)
    assert len(result["periods"]) == 2

    latest = result["latest_period"]
    assert latest["period_label"] == "2026-12"
    assert latest["total_income"] == "46000000.00"
    assert latest["total_expense"] == "36000000.00"
    assert latest["net_profit"] == "10000000.00"
    assert latest["growth_rate_pct"] == "-50.00"
    assert latest["trend_status"] == "downturn"

    drivers = result["top_drivers"]
    assert len(drivers) == 2
    assert drivers[0]["category"] == "BBM & Transportasi"
    assert drivers[0]["delta_amount"] == "6000000.00"
    assert drivers[0]["profit_impact"] == "-6000000.00"
    assert drivers[1]["category"] == "Penjualan Grosir"
    assert drivers[1]["profit_impact"] == "-4000000.00"


def test_analyze_income_expense_trend_zero_previous_profit_safe() -> None:
    records = [
        {
            "transaction_date": "2026-11-05",
            "transaction_type": "income",
            "category": "Penjualan",
            "amount": "1000000.00",
        },
        {
            "transaction_date": "2026-11-06",
            "transaction_type": "expense",
            "category": "Operasional",
            "amount": "1000000.00",
        },
        {
            "transaction_date": "2026-12-05",
            "transaction_type": "income",
            "category": "Penjualan",
            "amount": "2000000.00",
        },
    ]
    result = analyze_income_expense_trend(records)
    assert result["latest_period"]["growth_rate_pct"] is None
    assert result["latest_period"]["trend_status"] == "growth"
