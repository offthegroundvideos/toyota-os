"""
Tests for calculate_payment_quote and calculate_payment_matrix (server.py:584-668).
These functions are customer-facing financial math with no I/O dependencies.
"""
import math
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "ui"))
import server


# ---------------------------------------------------------------------------
# calculate_payment_quote
# ---------------------------------------------------------------------------

class TestCalculatePaymentQuoteStandardLoan:
    """Standard 72-month loan, no tax, explicit APR."""

    BASE = {
        "selling_price": 30_000,
        "down_payment": 3_000,
        "trade_in_credit": 0,
        "fees": 0,
        "tax_rate": 0,
        "term_months": 72,
        "apr": 6.9,
    }

    def test_amount_financed(self):
        r = server.calculate_payment_quote(self.BASE)
        assert r["amount_financed"] == 27_000.0

    def test_monthly_payment(self):
        r = server.calculate_payment_quote(self.BASE)
        assert r["monthly_payment"] == 459.03

    def test_total_paid_equals_payments_plus_down(self):
        r = server.calculate_payment_quote(self.BASE)
        expected = round(r["monthly_payment"] * r["term_months"] + r["down_payment"], 2)
        assert r["total_paid"] == expected

    def test_total_interest_is_non_negative(self):
        r = server.calculate_payment_quote(self.BASE)
        assert r["total_interest"] >= 0

    def test_total_interest_equals_payments_minus_financed(self):
        r = server.calculate_payment_quote(self.BASE)
        expected = round(r["monthly_payment"] * r["term_months"] - r["amount_financed"], 2)
        assert r["total_interest"] == expected

    def test_all_required_keys_present(self):
        r = server.calculate_payment_quote(self.BASE)
        for key in (
            "selling_price", "down_payment", "trade_in_credit", "fees",
            "tax_rate", "sales_tax", "amount_financed", "term_months",
            "apr", "monthly_payment", "total_paid", "total_interest",
            "credit_tier", "disclaimer",
        ):
            assert key in r, f"Missing key: {key}"


class TestCalculatePaymentQuoteZeroFinancing:
    """Down payment covers the full price — nothing to finance."""

    def test_monthly_payment_is_zero(self):
        r = server.calculate_payment_quote({
            "selling_price": 15_000,
            "down_payment": 20_000,
            "tax_rate": 0,
            "term_months": 60,
            "apr": 6.9,
        })
        assert r["amount_financed"] == 0
        assert r["monthly_payment"] == 0.0

    def test_total_interest_is_zero_when_nothing_financed(self):
        r = server.calculate_payment_quote({
            "selling_price": 15_000,
            "down_payment": 20_000,
            "tax_rate": 0,
            "term_months": 60,
            "apr": 6.9,
        })
        assert r["total_interest"] == 0.0


class TestCalculatePaymentQuoteTaxAndTradeIn:
    """Sales tax is applied to (price - trade_in_credit), not price alone."""

    def test_trade_in_reduces_taxable_amount(self):
        r = server.calculate_payment_quote({
            "selling_price": 30_000,
            "down_payment": 0,
            "trade_in_credit": 10_000,
            "tax_rate": 10.0,
            "term_months": 60,
            "apr": 6.9,
        })
        # taxable = 30000 - 10000 = 20000; sales_tax = 20000 * 0.10 = 2000
        assert r["sales_tax"] == 2_000.0

    def test_amount_financed_includes_sales_tax(self):
        r = server.calculate_payment_quote({
            "selling_price": 30_000,
            "down_payment": 0,
            "trade_in_credit": 10_000,
            "tax_rate": 10.0,
            "term_months": 60,
            "apr": 6.9,
        })
        # price + tax - trade_in - down = 30000 + 2000 - 10000 - 0
        assert r["amount_financed"] == 22_000.0

    def test_zero_tax_rate_produces_no_sales_tax(self):
        r = server.calculate_payment_quote({
            "selling_price": 25_000,
            "down_payment": 0,
            "tax_rate": 0,
            "apr": 6.9,
        })
        assert r["sales_tax"] == 0.0


class TestCalculatePaymentQuoteCreditTier:
    """Credit score and band drive APR when no explicit APR is provided."""

    def test_score_720_plus_maps_to_excellent_tier(self):
        r = server.calculate_payment_quote({
            "selling_price": 25_000,
            "down_payment": 0,
            "tax_rate": 0,
            "term_months": 60,
            "credit_score": 750,
        })
        assert r["credit_tier"]["band"] == "EXCELLENT"
        assert r["apr"] == 5.9

    def test_score_680_to_719_maps_to_good_tier(self):
        r = server.calculate_payment_quote({
            "selling_price": 25_000,
            "down_payment": 0,
            "tax_rate": 0,
            "term_months": 60,
            "credit_score": 700,
        })
        assert r["credit_tier"]["band"] == "GOOD"
        assert r["apr"] == 7.9

    def test_band_string_resolves_directly(self):
        r = server.calculate_payment_quote({
            "selling_price": 25_000,
            "down_payment": 0,
            "tax_rate": 0,
            "term_months": 60,
            "credit_band": "CHALLENGED",
        })
        assert r["credit_tier"]["band"] == "CHALLENGED"
        assert r["apr"] == 17.9

    def test_explicit_apr_overrides_credit_tier(self):
        # score 750 would normally give 5.9%; explicit APR of 3.9 wins
        r = server.calculate_payment_quote({
            "selling_price": 25_000,
            "down_payment": 0,
            "tax_rate": 0,
            "term_months": 60,
            "credit_score": 750,
            "apr": 3.9,
        })
        assert r["apr"] == 3.9

    def test_apr_zero_is_falsy_so_credit_tier_wins(self):
        # Passing apr=0 does NOT produce a zero-APR loan because `0 or tier_apr`
        # treats 0 as falsy. The credit tier's default APR is used instead.
        r = server.calculate_payment_quote({
            "selling_price": 20_000,
            "down_payment": 2_000,
            "tax_rate": 0,
            "term_months": 60,
            "apr": 0,
        })
        # APR comes from the first (highest-score) credit tier, not 0
        assert r["apr"] > 0


class TestCalculatePaymentQuoteDefaults:
    """Missing optional fields use safe defaults."""

    def test_term_months_defaults_to_72(self):
        r = server.calculate_payment_quote({
            "selling_price": 25_000,
            "tax_rate": 0,
            "apr": 6.9,
        })
        assert r["term_months"] == 72

    def test_monthly_payment_pmt_formula(self):
        """Verify the amortization formula directly for a clean case."""
        selling_price = 24_000
        down = 0
        apr = 6.0
        term = 60
        r = server.calculate_payment_quote({
            "selling_price": selling_price,
            "down_payment": down,
            "tax_rate": 0,
            "apr": apr,
            "term_months": term,
        })
        monthly_rate = apr / 100.0 / 12.0
        amount_financed = selling_price  # no tax, no fees, no trade-in, no down
        expected = amount_financed * monthly_rate / (1 - math.pow(1 + monthly_rate, -term))
        assert abs(r["monthly_payment"] - round(expected, 2)) < 0.01


# ---------------------------------------------------------------------------
# calculate_payment_matrix
# ---------------------------------------------------------------------------

class TestCalculatePaymentMatrix:
    """Matrix generates scenarios across terms and down payment amounts."""

    BASE = {
        "selling_price": 30_000,
        "down_payment": 5_000,
        "tax_rate": 0,
        "apr": 6.9,
    }

    def _get_matrix(self):
        return server.calculate_payment_matrix(self.BASE)

    def test_returns_ok_status(self):
        assert self._get_matrix()["status"] == "ok"

    def test_contains_exactly_three_term_scenarios(self):
        term_scenarios = [s for s in self._get_matrix()["scenarios"] if "months" in s["label"]]
        assert len(term_scenarios) == 3
        assert {s["term_months"] for s in term_scenarios} == {60, 72, 84}

    def test_term_scenarios_use_base_down_payment(self):
        term_scenarios = [s for s in self._get_matrix()["scenarios"] if "months" in s["label"]]
        for s in term_scenarios:
            assert s["down_payment"] == 5_000.0

    def test_contains_down_payment_scenarios(self):
        down_scenarios = [s for s in self._get_matrix()["scenarios"] if "down" in s["label"]]
        assert len(down_scenarios) == 3

    def test_down_scenarios_use_consistent_term(self):
        down_scenarios = [s for s in self._get_matrix()["scenarios"] if "down" in s["label"]]
        terms = {s["term_months"] for s in down_scenarios}
        assert len(terms) == 1  # all down scenarios share the same term

    def test_each_scenario_has_a_valid_quote(self):
        for scenario in self._get_matrix()["scenarios"]:
            q = scenario["quote"]
            assert q["monthly_payment"] >= 0
            assert q["amount_financed"] >= 0
            assert q["total_interest"] >= 0

    def test_no_duplicate_down_payment_values_when_base_matches_default(self):
        """When base_down == 3000 (already a default option), no duplicates appear."""
        m = server.calculate_payment_matrix({
            "selling_price": 30_000,
            "down_payment": 3_000,
            "tax_rate": 0,
            "apr": 6.9,
        })
        down_scenarios = [s for s in m["scenarios"] if "down" in s["label"]]
        down_values = [s["down_payment"] for s in down_scenarios]
        assert len(down_values) == len(set(down_values)), "Duplicate down values detected"

    def test_no_duplicate_down_payment_values_when_base_is_zero(self):
        """When base_down == 0 (another default option), no duplicates appear."""
        m = server.calculate_payment_matrix({
            "selling_price": 30_000,
            "down_payment": 0,
            "tax_rate": 0,
            "apr": 6.9,
        })
        down_scenarios = [s for s in m["scenarios"] if "down" in s["label"]]
        down_values = [s["down_payment"] for s in down_scenarios]
        assert len(down_values) == len(set(down_values)), "Duplicate down values detected"

    def test_higher_down_payment_lowers_monthly_payment(self):
        """More money down → smaller monthly payment (same term, same APR)."""
        m = server.calculate_payment_matrix({
            "selling_price": 40_000,
            "down_payment": 0,
            "tax_rate": 0,
            "apr": 6.9,
        })
        down_scenarios = sorted(
            [s for s in m["scenarios"] if "down" in s["label"]],
            key=lambda s: s["down_payment"],
        )
        payments = [s["quote"]["monthly_payment"] for s in down_scenarios]
        assert payments == sorted(payments, reverse=True), (
            "Higher down payment should produce lower monthly payment"
        )

    def test_longer_term_lowers_monthly_payment(self):
        """Longer loan term → smaller monthly payment."""
        m = server.calculate_payment_matrix({
            "selling_price": 30_000,
            "down_payment": 0,
            "tax_rate": 0,
            "apr": 6.9,
        })
        term_scenarios = sorted(
            [s for s in m["scenarios"] if "months" in s["label"]],
            key=lambda s: s["term_months"],
        )
        payments = [s["quote"]["monthly_payment"] for s in term_scenarios]
        assert payments == sorted(payments, reverse=True), (
            "Longer term should produce lower monthly payment"
        )
