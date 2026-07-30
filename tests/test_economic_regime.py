"""
Unit tests for the Economic Regime classification engine.

Tests all four quadrants of the 2×2 matrix, asset mappings,
intermarket alerts, edge cases, and serialization.
"""

from __future__ import annotations

import pytest

from macrointel.analysis.economic_regime import (
    EconomicRegime,
    EconomicRegimeResult,
    TrendReading,
    classify_economic_regime,
    get_mock_trends,
)


# ─────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────

def _trend(name: str, direction: int) -> TrendReading:
    return TrendReading(name=name, direction=direction, detail=f"Test {name}")


# ─────────────────────────────────────────────────────────────────────
# Tests: 2×2 Matrix Classification
# ─────────────────────────────────────────────────────────────────────

class TestRegimeMatrix:
    """Verify that all four quadrants classify correctly."""

    def test_goldilocks(self):
        """Growth UP + Inflation DOWN → GOLDILOCKS."""
        result = classify_economic_regime(
            growth=_trend("GDP", +1),
            inflation=_trend("CPI", -1),
        )
        assert result.regime == EconomicRegime.GOLDILOCKS
        assert result.quadrant == "Growth UP × Inflation DOWN"

    def test_reflation(self):
        """Growth UP + Inflation UP → REFLATION."""
        result = classify_economic_regime(
            growth=_trend("GDP", +1),
            inflation=_trend("CPI", +1),
        )
        assert result.regime == EconomicRegime.REFLATION
        assert result.quadrant == "Growth UP × Inflation UP"

    def test_stagflation(self):
        """Growth DOWN + Inflation UP → STAGFLATION."""
        result = classify_economic_regime(
            growth=_trend("GDP", -1),
            inflation=_trend("CPI", +1),
        )
        assert result.regime == EconomicRegime.STAGFLATION
        assert result.quadrant == "Growth DOWN × Inflation UP"

    def test_deflation(self):
        """Growth DOWN + Inflation DOWN → DEFLATION."""
        result = classify_economic_regime(
            growth=_trend("GDP", -1),
            inflation=_trend("CPI", -1),
        )
        assert result.regime == EconomicRegime.DEFLATION
        assert result.quadrant == "Growth DOWN × Inflation DOWN"


class TestMockDefaults:
    """Verify the mock data provider and default behaviour."""

    def test_mock_trends_are_valid(self):
        growth, inflation = get_mock_trends()
        assert growth.direction in (+1, -1)
        assert inflation.direction in (+1, -1)
        assert len(growth.detail) > 10
        assert len(inflation.detail) > 10

    def test_default_mock_is_stagflation(self):
        """Default mock: Growth DOWN + Inflation UP → STAGFLATION."""
        result = classify_economic_regime()
        assert result.regime == EconomicRegime.STAGFLATION
        assert result.data_source == "mock"

    def test_custom_inputs_mark_as_live(self):
        """Providing both custom inputs should set data_source='live'."""
        result = classify_economic_regime(
            growth=_trend("GDP", +1),
            inflation=_trend("CPI", -1),
        )
        assert result.data_source == "live"


class TestAssetRecommendations:
    """Verify that each regime returns appropriate asset guidance."""

    @pytest.mark.parametrize(
        "g_dir, i_dir, regime, expected_best_contains, expected_worst_contains",
        [
            (+1, -1, EconomicRegime.GOLDILOCKS, "Equities", "Gold"),
            (+1, +1, EconomicRegime.REFLATION, "Commodities", "Long-Duration Bonds"),
            (-1, +1, EconomicRegime.STAGFLATION, "Gold", "Tech Stocks"),
            (-1, -1, EconomicRegime.DEFLATION, "Long-Duration Bonds", "Commodities"),
        ],
    )
    def test_asset_mapping(
        self, g_dir, i_dir, regime, expected_best_contains, expected_worst_contains
    ):
        result = classify_economic_regime(
            growth=_trend("GDP", g_dir),
            inflation=_trend("CPI", i_dir),
        )
        assert result.regime == regime
        assert expected_best_contains in result.assets.best
        assert expected_worst_contains in result.assets.worst
        assert len(result.assets.rationale) > 20


class TestIntermarketAlerts:
    """Verify that regime-specific alerts are generated."""

    def test_stagflation_has_alerts(self):
        result = classify_economic_regime(
            growth=_trend("GDP", -1),
            inflation=_trend("CPI", +1),
        )
        assert len(result.alerts) >= 1
        assert any("Stagflation" in a for a in result.alerts)

    def test_deflation_has_alerts(self):
        result = classify_economic_regime(
            growth=_trend("GDP", -1),
            inflation=_trend("CPI", -1),
        )
        assert len(result.alerts) >= 1
        assert any("Deflation" in a for a in result.alerts)

    def test_reflation_has_alerts(self):
        result = classify_economic_regime(
            growth=_trend("GDP", +1),
            inflation=_trend("CPI", +1),
        )
        assert len(result.alerts) >= 1
        assert any("Reflation" in a for a in result.alerts)

    def test_goldilocks_has_alerts(self):
        result = classify_economic_regime(
            growth=_trend("GDP", +1),
            inflation=_trend("CPI", -1),
        )
        assert len(result.alerts) >= 1
        assert any("Goldilocks" in a for a in result.alerts)


class TestEdgeCasesAndSerialization:
    """Test validation, serialization, and edge cases."""

    def test_invalid_direction_raises(self):
        """Directions must be +1 or -1, not 0."""
        with pytest.raises(ValueError, match="must be \\+1 or -1"):
            classify_economic_regime(
                growth=_trend("GDP", 0),
                inflation=_trend("CPI", +1),
            )

    def test_to_dict_complete(self):
        """Verify to_dict produces all expected keys."""
        result = classify_economic_regime()
        d = result.to_dict()

        assert isinstance(d, dict)
        assert d["regime"] in ("GOLDILOCKS", "REFLATION", "STAGFLATION", "DEFLATION")
        assert "regime_label" in d
        assert "quadrant" in d
        assert "description" in d
        assert "as_of_date" in d
        assert "indicators" in d
        assert "growth" in d["indicators"]
        assert "inflation" in d["indicators"]
        assert "assets" in d
        assert "best" in d["assets"]
        assert "worst" in d["assets"]
        assert "intermarket_alerts" in d

    def test_description_is_contextual(self):
        """Description should reference the correct regime."""
        result = classify_economic_regime(
            growth=_trend("GDP", +1),
            inflation=_trend("CPI", -1),
        )
        assert "Goldilocks" in result.description

    def test_regime_label_matches_enum(self):
        """regime_label should be the human-readable form."""
        result = classify_economic_regime(
            growth=_trend("GDP", -1),
            inflation=_trend("CPI", +1),
        )
        assert result.regime_label == "Stagflation"
        assert result.regime == EconomicRegime.STAGFLATION
