"""
Unit tests for the Seasonality Engine analysis logic.
"""

from __future__ import annotations

import pytest
from datetime import date

from macrointel.analysis.seasonality import (
    SeasonalityResult,
    evaluate_seasonality,
    _determine_bias,
    _generate_insight
)


class TestBiasLogic:
    def test_bullish_bias(self):
        assert _determine_bias(66.0) == "Bullish"
        assert _determine_bias(100.0) == "Bullish"

    def test_bearish_bias(self):
        assert _determine_bias(34.0) == "Bearish"
        assert _determine_bias(0.0) == "Bearish"

    def test_neutral_bias(self):
        assert _determine_bias(65.0) == "Neutral"
        assert _determine_bias(35.0) == "Neutral"
        assert _determine_bias(50.0) == "Neutral"


class TestInsightGeneration:
    def test_bullish_insight(self):
        insight = _generate_insight("Gold", "July", 70.0, 2.5, "Bullish", 20)
        assert "historically Bullish seasonal tailwind" in insight
        assert "70.0%" in insight
        assert "+2.50%" in insight

    def test_bearish_insight(self):
        insight = _generate_insight("USD", "July", 30.0, -1.2, "Bearish", 20)
        assert "historically Bearish seasonal headwind" in insight
        assert "30.0%" in insight
        assert "-1.20%" in insight

    def test_neutral_insight(self):
        insight = _generate_insight("S&P 500", "July", 50.0, 0.5, "Neutral", 20)
        assert "no strong seasonal bias (Neutral)" in insight
        assert "50.0%" in insight
        assert "+0.50%" in insight


class TestEvaluationLogic:
    def test_gold_evaluation_july(self):
        # We know mock data for Gold in July has 70% win rate
        result = evaluate_seasonality("Gold", target_month=7)
        assert isinstance(result, SeasonalityResult)
        assert result.asset == "Gold"
        assert result.month_name == "July"
        assert result.bias == "Bullish"
        assert result.win_rate == 70.0
        assert result.average_return == 2.5

    def test_usd_evaluation_july(self):
        result = evaluate_seasonality("USD", target_month=7)
        assert result.bias == "Bearish"
        assert result.win_rate == 30.0
        assert result.average_return == -1.2

    def test_case_insensitive_asset_lookup(self):
        result_lower = evaluate_seasonality("gold", target_month=7)
        assert result_lower.bias == "Bullish"
        result_upper = evaluate_seasonality("GOLD", target_month=7)
        assert result_upper.bias == "Bullish"

    def test_invalid_asset(self):
        with pytest.raises(ValueError, match="Asset 'Bitcoin' not found"):
            evaluate_seasonality("Bitcoin", target_month=7)

    def test_no_data_for_month(self):
        # Mock DB currently only has data for July (7)
        with pytest.raises(ValueError, match="No historical data available"):
            evaluate_seasonality("Gold", target_month=1)

    def test_to_dict_serialization(self):
        result = evaluate_seasonality("Gold", target_month=7)
        d = result.to_dict()
        assert isinstance(d, dict)
        assert d["asset"] == "Gold"
        assert "current_month_stats" in d
        assert d["current_month_stats"]["month_name"] == "July"
        assert d["bias"] == "Bullish"
        assert "actionable_insight" in d
