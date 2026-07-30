"""
Unit tests for the COT Scanner analysis engine.

Tests alignment detection logic, signal strength classification,
contrarian alerts, edge cases, and serialization.
"""

from __future__ import annotations

import pytest

from macrointel.analysis.cot_scanner import (
    AssetPositioning,
    COTScanResult,
    COTSignal,
    PositionBreakdown,
    get_mock_positioning,
    scan_cot,
)


# ─────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────

def _pos(
    asset: str,
    sm_long: int, sm_short: int,
    rt_long: int, rt_short: int,
) -> AssetPositioning:
    return AssetPositioning(
        asset=asset,
        cftc_code="000000",
        smart_money=PositionBreakdown(long_contracts=sm_long, short_contracts=sm_short),
        retail=PositionBreakdown(long_contracts=rt_long, short_contracts=rt_short),
    )


# ─────────────────────────────────────────────────────────────────────
# Tests: PositionBreakdown
# ─────────────────────────────────────────────────────────────────────

class TestPositionBreakdown:
    """Test the PositionBreakdown dataclass properties."""

    def test_net_long(self):
        p = PositionBreakdown(long_contracts=100, short_contracts=30)
        assert p.net_position == 70
        assert p.bias == "Net Long"

    def test_net_short(self):
        p = PositionBreakdown(long_contracts=20, short_contracts=80)
        assert p.net_position == -60
        assert p.bias == "Net Short"

    def test_flat(self):
        p = PositionBreakdown(long_contracts=50, short_contracts=50)
        assert p.net_position == 0
        assert p.bias == "Flat"


# ─────────────────────────────────────────────────────────────────────
# Tests: Mock Data
# ─────────────────────────────────────────────────────────────────────

class TestMockData:
    """Verify the mock data provider."""

    def test_mock_returns_four_assets(self):
        positions = get_mock_positioning()
        assert len(positions) == 4

    def test_mock_asset_names(self):
        positions = get_mock_positioning()
        names = {p.asset for p in positions}
        assert "Gold" in names
        assert "USD Index" in names
        assert "S&P 500 E-Mini" in names

    def test_mock_contracts_positive(self):
        for p in get_mock_positioning():
            assert p.smart_money.long_contracts >= 0
            assert p.smart_money.short_contracts >= 0
            assert p.retail.long_contracts >= 0
            assert p.retail.short_contracts >= 0


# ─────────────────────────────────────────────────────────────────────
# Tests: Alignment Signal Logic
# ─────────────────────────────────────────────────────────────────────

class TestAlignmentSignals:
    """Test the core Smart Money vs Retail alignment logic."""

    def test_strong_accumulation(self):
        """SM heavily long + Retail short → Strong Accumulation."""
        positions = [_pos("TestAsset", 200_000, 50_000, 10_000, 60_000)]
        result = scan_cot(positions)

        assert len(result.signals) == 1
        sig = result.signals[0]
        assert sig.alignment_signal == "Smart Money Accumulation: Long Bias"
        assert sig.signal_strength == "Strong"

    def test_moderate_accumulation(self):
        """SM moderately long + Retail short → Moderate Accumulation."""
        positions = [_pos("TestAsset", 30_000, 8_000, 5_000, 15_000)]
        result = scan_cot(positions)

        sig = result.signals[0]
        assert sig.alignment_signal == "Smart Money Accumulation: Long Bias"
        assert sig.signal_strength == "Moderate"

    def test_weak_accumulation(self):
        """SM slightly long + Retail short → Weak Accumulation."""
        positions = [_pos("TestAsset", 15_000, 5_000, 3_000, 8_000)]
        result = scan_cot(positions)

        sig = result.signals[0]
        assert sig.alignment_signal == "Smart Money Accumulation: Long Bias"
        assert sig.signal_strength == "Weak"

    def test_strong_distribution(self):
        """SM heavily short + Retail long → Strong Distribution."""
        positions = [_pos("TestAsset", 50_000, 200_000, 60_000, 10_000)]
        result = scan_cot(positions)

        sig = result.signals[0]
        assert sig.alignment_signal == "Smart Money Distribution: Short Bias"
        assert sig.signal_strength == "Strong"

    def test_moderate_distribution(self):
        """SM moderately short + Retail long → Moderate Distribution."""
        positions = [_pos("TestAsset", 8_000, 30_000, 15_000, 5_000)]
        result = scan_cot(positions)

        sig = result.signals[0]
        assert sig.alignment_signal == "Smart Money Distribution: Short Bias"
        assert sig.signal_strength == "Moderate"

    def test_no_alignment_small_positions(self):
        """Small positions on same side → No Alignment."""
        positions = [_pos("TestAsset", 10_000, 8_000, 6_000, 5_000)]
        result = scan_cot(positions)

        sig = result.signals[0]
        assert sig.alignment_signal == "No Alignment"

    def test_contrarian_alert_both_long(self):
        """Both sides heavily long → Contrarian Alert."""
        positions = [_pos("TestAsset", 200_000, 50_000, 80_000, 20_000)]
        result = scan_cot(positions)

        sig = result.signals[0]
        assert sig.alignment_signal == "Contrarian Alert"
        assert "crowding" in sig.commentary.lower() or "reversal" in sig.commentary.lower()


# ─────────────────────────────────────────────────────────────────────
# Tests: Full Scan
# ─────────────────────────────────────────────────────────────────────

class TestFullScan:
    """Test the complete scan pipeline."""

    def test_default_mock_scan(self):
        """Default mock data should produce actionable signals."""
        result = scan_cot()

        assert isinstance(result, COTScanResult)
        assert result.data_source == "mock"
        assert len(result.signals) == 4
        assert result.top_signal is not None

    def test_top_signal_is_strongest(self):
        """Top signal should be the strongest actionable signal."""
        positions = [
            _pos("Weak", 15_000, 5_000, 3_000, 8_000),   # Weak
            _pos("Strong", 200_000, 50_000, 10_000, 60_000),  # Strong
            _pos("Moderate", 30_000, 8_000, 5_000, 15_000),   # Moderate
        ]
        result = scan_cot(positions)

        assert result.top_signal is not None
        assert result.top_signal.asset == "Strong"
        assert result.top_signal.signal_strength == "Strong"

    def test_no_top_signal_when_all_unaligned(self):
        """If no actionable signals, top_signal should be None."""
        positions = [
            _pos("Flat1", 10_000, 10_000, 5_000, 5_000),
            _pos("Flat2", 8_000, 8_000, 4_000, 4_000),
        ]
        result = scan_cot(positions)

        assert result.top_signal is None

    def test_custom_positions_mark_as_cftc(self):
        """Providing custom positions sets data_source='cftc'."""
        positions = [_pos("Test", 100, 50, 30, 80)]
        result = scan_cot(positions)
        assert result.data_source == "cftc"

    def test_empty_positions_raises(self):
        """Empty list should raise ValueError."""
        with pytest.raises(ValueError, match="At least one"):
            scan_cot([])

    def test_to_dict_complete(self):
        """Verify to_dict produces all expected keys."""
        result = scan_cot()
        d = result.to_dict()

        assert isinstance(d, dict)
        assert "as_of_date" in d
        assert "report_date" in d
        assert "data_source" in d
        assert "assets" in d
        assert "top_signal" in d
        assert "summary" in d
        assert len(d["assets"]) == 4

        # Check asset structure
        asset = d["assets"][0]
        assert "smart_money" in asset
        assert "retail" in asset
        assert "net_position" in asset["smart_money"]
        assert "alignment_signal" in asset

    def test_summary_contains_counts(self):
        """Summary should mention the number of assets scanned."""
        result = scan_cot()
        assert "4" in result.summary  # 4 assets in mock data
