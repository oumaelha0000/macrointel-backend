"""
Unit tests for the Central Bank Divergence analysis engine.

Tests the divergence logic, signal generation, and edge cases
using both mock data and custom synthetic inputs.
"""

from __future__ import annotations

import pytest

from macrointel.analysis.cb_divergence import (
    BankSentiment,
    CentralBankProfile,
    DivergenceResult,
    compute_divergence,
    get_mock_sentiments,
)


# ─────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────

def _make_bank(code: str, currency: str, name: str = "") -> CentralBankProfile:
    return CentralBankProfile(name=name or f"Bank of {code}", code=code, currency=currency)


def _make_sentiment(
    code: str, currency: str, score: float, rate: float = 1.0
) -> BankSentiment:
    return BankSentiment(
        bank=_make_bank(code, currency),
        current_rate=rate,
        hawkish_score=score,
        summary=f"Test sentiment for {code}",
    )


# ─────────────────────────────────────────────────────────────────────
# Tests
# ─────────────────────────────────────────────────────────────────────

class TestMockSentiments:
    """Verify the mock data provider returns valid data."""

    def test_mock_returns_three_banks(self):
        sentiments = get_mock_sentiments()
        assert len(sentiments) == 3

    def test_mock_codes_are_correct(self):
        sentiments = get_mock_sentiments()
        codes = {s.bank.code for s in sentiments}
        assert codes == {"FED", "ECB", "BOJ"}

    def test_mock_scores_in_range(self):
        sentiments = get_mock_sentiments()
        for s in sentiments:
            assert 1.0 <= s.hawkish_score <= 10.0

    def test_mock_has_summaries(self):
        sentiments = get_mock_sentiments()
        for s in sentiments:
            assert len(s.summary) > 20


class TestStanceLabels:
    """Verify the stance label mapping from numeric scores."""

    @pytest.mark.parametrize(
        "score, expected_label",
        [
            (1.0, "Ultra-Dovish"),
            (2.0, "Ultra-Dovish"),
            (3.0, "Dovish"),
            (4.0, "Dovish"),
            (5.0, "Neutral"),
            (6.0, "Neutral"),
            (7.0, "Hawkish"),
            (8.0, "Hawkish"),
            (9.0, "Ultra-Hawkish"),
            (10.0, "Ultra-Hawkish"),
        ],
    )
    def test_stance_label_mapping(self, score, expected_label):
        s = _make_sentiment("TEST", "TST", score=score)
        assert s.stance_label == expected_label


class TestDivergenceComputation:
    """Test the core divergence calculation logic."""

    def test_default_mock_divergence(self):
        """Default mock data: FED=8.0, BOJ=2.0 → Long USD/JPY, delta=6.0."""
        result = compute_divergence()

        assert isinstance(result, DivergenceResult)
        assert result.hawkish_bank.bank.code == "FED"
        assert result.dovish_bank.bank.code == "BOJ"
        assert result.delta == 6.0
        assert result.signal == "Top Divergence: Long USD/JPY"
        assert result.data_source == "mock"

    def test_custom_sentiments_picks_extremes(self):
        """Should always pick the max and min score banks."""
        sentiments = [
            _make_sentiment("A", "AAA", score=3.0),
            _make_sentiment("B", "BBB", score=9.0),
            _make_sentiment("C", "CCC", score=6.0),
        ]
        result = compute_divergence(sentiments)

        assert result.hawkish_bank.bank.code == "B"
        assert result.dovish_bank.bank.code == "A"
        assert result.delta == 6.0
        assert result.signal == "Top Divergence: Long BBB/AAA"
        assert result.data_source == "nlp"

    def test_strength_strong(self):
        """Delta ≥ 5.0 → Strong."""
        sentiments = [
            _make_sentiment("H", "HHH", score=10.0),
            _make_sentiment("D", "DDD", score=1.0),
        ]
        result = compute_divergence(sentiments)
        assert result.strength == "Strong"
        assert result.delta == 9.0

    def test_strength_moderate(self):
        """3.0 ≤ delta < 5.0 → Moderate."""
        sentiments = [
            _make_sentiment("H", "HHH", score=7.0),
            _make_sentiment("D", "DDD", score=4.0),
        ]
        result = compute_divergence(sentiments)
        assert result.strength == "Moderate"

    def test_strength_weak(self):
        """Delta < 3.0 → Weak."""
        sentiments = [
            _make_sentiment("H", "HHH", score=5.5),
            _make_sentiment("D", "DDD", score=4.5),
        ]
        result = compute_divergence(sentiments)
        assert result.strength == "Weak"
        assert result.delta == 1.0

    def test_equal_scores_zero_delta(self):
        """When all banks have the same score, delta = 0."""
        sentiments = [
            _make_sentiment("A", "AAA", score=5.0),
            _make_sentiment("B", "BBB", score=5.0),
        ]
        result = compute_divergence(sentiments)
        assert result.delta == 0.0
        assert result.strength == "Weak"

    def test_fewer_than_two_banks_raises(self):
        """Should raise ValueError with only 1 bank."""
        sentiments = [_make_sentiment("A", "AAA", score=5.0)]
        with pytest.raises(ValueError, match="at least 2"):
            compute_divergence(sentiments)

    def test_to_dict_serialization(self):
        """Verify to_dict produces a complete, JSON-safe dictionary."""
        result = compute_divergence()
        d = result.to_dict()

        assert isinstance(d, dict)
        assert d["data_source"] == "mock"
        assert len(d["banks"]) == 3
        assert d["top_divergence"]["delta"] == 6.0
        assert "Long USD/JPY" in d["top_divergence"]["signal"]
        assert "matrix_summary" in d

        # Banks should be sorted hawkish → dovish
        scores = [b["hawkish_score"] for b in d["banks"]]
        assert scores == sorted(scores, reverse=True)

    def test_summary_mentions_all_key_info(self):
        """The narrative summary should mention the divergence pair."""
        result = compute_divergence()
        assert "Federal Reserve" in result.matrix_summary
        assert "Bank of Japan" in result.matrix_summary
        assert "6.0" in result.matrix_summary
