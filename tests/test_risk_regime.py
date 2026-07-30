"""
Unit tests for the Risk Regime classification engine.

Tests the analytical logic with synthetic data to verify that
the regime classifier produces correct outputs for known scenarios.
"""

from __future__ import annotations

from datetime import datetime, timedelta

import numpy as np
import pandas as pd
import pytest

from macrointel.analysis.risk_regime import (
    Regime,
    RiskRegimeResult,
    classify_risk_regime,
)


# ─────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────

def _make_df(
    vix_trend: str,
    dxy_trend: str,
    us10y_trend: str,
    n_days: int = 60,
) -> pd.DataFrame:
    """
    Generate a synthetic DataFrame where each indicator either
    trends "up" or "down" over ``n_days`` trading days.

    A "down" trend starts high and linearly decreases.
    An "up" trend starts low and linearly increases.
    """
    dates = pd.bdate_range(end=datetime.today(), periods=n_days)

    def _series(name: str, trend: str, base: float, amplitude: float) -> pd.Series:
        if trend == "down":
            # Start high, end low → current < SMA → falling → Risk-On
            values = np.linspace(base + amplitude, base - amplitude, n_days)
        elif trend == "up":
            # Start low, end high → current > SMA → rising → Risk-Off
            values = np.linspace(base - amplitude, base + amplitude, n_days)
        else:  # "flat"
            values = np.full(n_days, base)
        return pd.Series(values, index=dates, name=name)

    vix = _series("VIX", vix_trend, base=20.0, amplitude=5.0)
    dxy = _series("DXY", dxy_trend, base=100.0, amplitude=3.0)
    us10y = _series("US10Y", us10y_trend, base=4.0, amplitude=0.5)

    return pd.concat([vix, dxy, us10y], axis=1)


# ─────────────────────────────────────────────────────────────────────
# Tests
# ─────────────────────────────────────────────────────────────────────

class TestRiskRegimeClassification:
    """Test the regime classification logic with controlled synthetic data."""

    def test_all_falling_is_risk_on(self):
        """When VIX, DXY, and US10Y are all falling → RISK_ON."""
        df = _make_df(vix_trend="down", dxy_trend="down", us10y_trend="down")
        result = classify_risk_regime(df)

        assert isinstance(result, RiskRegimeResult)
        assert result.regime == Regime.RISK_ON
        assert result.composite_score < 0
        assert result.indicators["VIX"].direction == -1
        assert result.indicators["DXY"].direction == -1
        assert result.indicators["US10Y"].direction == -1

    def test_all_rising_is_risk_off(self):
        """When VIX, DXY, and US10Y are all rising → RISK_OFF."""
        df = _make_df(vix_trend="up", dxy_trend="up", us10y_trend="up")
        result = classify_risk_regime(df)

        assert result.regime == Regime.RISK_OFF
        assert result.composite_score > 0
        assert result.indicators["VIX"].direction == 1
        assert result.indicators["DXY"].direction == 1
        assert result.indicators["US10Y"].direction == 1

    def test_mixed_signals_is_neutral(self):
        """
        When VIX is rising but DXY and US10Y are falling → mixed.

        composite = 0.30 * (-1) + 0.40 * (+1) + 0.30 * (-1)
                  = -0.30 + 0.40 - 0.30 = -0.20  →  NEUTRAL
        """
        df = _make_df(vix_trend="up", dxy_trend="down", us10y_trend="down")
        result = classify_risk_regime(df)

        assert result.regime == Regime.NEUTRAL
        assert -0.33 < result.composite_score < 0.33

    def test_vix_dominance_risk_off(self):
        """
        VIX rising + DXY rising + US10Y falling:
        composite = 0.30*(+1) + 0.40*(+1) + 0.30*(-1) = +0.40  →  RISK_OFF

        VIX's higher weight (0.40) should tip the balance.
        """
        df = _make_df(vix_trend="up", dxy_trend="up", us10y_trend="down")
        result = classify_risk_regime(df)

        assert result.regime == Regime.RISK_OFF
        assert result.composite_score >= 0.33

    def test_composite_score_bounds(self):
        """Composite score should always be in [-1.0, 1.0]."""
        for vix in ("up", "down"):
            for dxy in ("up", "down"):
                for us10y in ("up", "down"):
                    df = _make_df(vix_trend=vix, dxy_trend=dxy, us10y_trend=us10y)
                    result = classify_risk_regime(df)
                    assert -1.0 <= result.composite_score <= 1.0

    def test_to_dict_serialization(self):
        """Verify that to_dict() produces a JSON-serializable dictionary."""
        df = _make_df(vix_trend="down", dxy_trend="down", us10y_trend="down")
        result = classify_risk_regime(df)
        d = result.to_dict()

        assert isinstance(d, dict)
        assert d["regime"] in ("RISK_ON", "NEUTRAL", "RISK_OFF")
        assert "indicators" in d
        assert set(d["indicators"].keys()) == {"VIX", "DXY", "US10Y"}
        for sig in d["indicators"].values():
            assert "z_score" in sig
            assert "current_value" in sig

    def test_insufficient_data_raises(self):
        """Should raise ValueError if fewer than 30 data points."""
        dates = pd.bdate_range(end=datetime.today(), periods=10)
        df = pd.DataFrame(
            {
                "VIX": np.full(10, 20.0),
                "DXY": np.full(10, 100.0),
                "US10Y": np.full(10, 4.0),
            },
            index=dates,
        )
        with pytest.raises(ValueError, match="need ≥30"):
            classify_risk_regime(df)

    def test_missing_column_raises(self):
        """Should raise ValueError if a required column is missing."""
        dates = pd.bdate_range(end=datetime.today(), periods=60)
        df = pd.DataFrame(
            {
                "VIX": np.full(60, 20.0),
                "DXY": np.full(60, 100.0),
                # Missing US10Y
            },
            index=dates,
        )
        with pytest.raises(ValueError, match="Missing columns"):
            classify_risk_regime(df)

    def test_as_of_date_is_last_date(self):
        """The as_of_date should be the last date in the DataFrame."""
        df = _make_df(vix_trend="down", dxy_trend="down", us10y_trend="down")
        result = classify_risk_regime(df)

        expected_date = str(df.index[-1].date())
        assert result.as_of_date == expected_date

    def test_description_contains_indicator_names(self):
        """The human-readable description should mention all indicators."""
        df = _make_df(vix_trend="down", dxy_trend="down", us10y_trend="down")
        result = classify_risk_regime(df)

        assert "VIX" in result.description
        assert "DXY" in result.description
        assert "US10Y" in result.description

    def test_confidence_labels(self):
        """Verify confidence label mapping based on composite magnitude."""
        # All same direction → |composite| = 1.0 → "Strong"
        df = _make_df(vix_trend="down", dxy_trend="down", us10y_trend="down")
        result = classify_risk_regime(df)
        assert result.confidence_label == "Strong"
