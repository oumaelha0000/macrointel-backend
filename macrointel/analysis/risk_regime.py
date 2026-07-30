"""
Risk Regime classification engine.

Determines whether the current macro environment is Risk-On, Neutral,
or Risk-Off by analysing the 30-day rolling trend and z-scores of
VIX, DXY, and US 10-Year Treasury Yield.

Algorithm
---------
1. For each indicator, compute a 30-day Simple Moving Average (SMA).
2. Compute a z-score: (current - SMA) / rolling_std.
3. Derive a directional signal:
   - current < SMA  →  -1  (falling → Risk-On contribution)
   - current > SMA  →  +1  (rising  → Risk-Off contribution)
4. Compute a weighted composite score:
   composite = w_dxy * signal_dxy + w_vix * signal_vix + w_us10y * signal_us10y
5. Classify the regime:
   - composite < -0.33  →  RISK_ON
   - composite >  0.33  →  RISK_OFF
   - else               →  NEUTRAL

The z-scores are also exposed for gauge needle positioning on the
frontend (they capture *magnitude*, not just direction).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from enum import Enum
from typing import Any

import numpy as np
import pandas as pd

from macrointel.config import get_settings

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────────────────────────────
# Enums & Data Structures
# ─────────────────────────────────────────────────────────────────────

class Regime(str, Enum):
    """Macro risk regime classification."""

    RISK_ON = "RISK_ON"
    NEUTRAL = "NEUTRAL"
    RISK_OFF = "RISK_OFF"


@dataclass(frozen=True)
class IndicatorSignal:
    """Analysis result for a single risk indicator."""

    name: str
    current_value: float
    sma_30: float
    z_score: float
    direction: int  # -1 = falling (Risk-On), +1 = rising (Risk-Off)
    trend_label: str  # "falling" or "rising"


@dataclass(frozen=True)
class RiskRegimeResult:
    """Complete output of the Risk Regime classification engine."""

    regime: Regime
    composite_score: float  # [-1.0, +1.0]
    confidence_label: str  # "Strong", "Moderate", "Weak"
    indicators: dict[str, IndicatorSignal]
    as_of_date: str  # ISO-format date string
    description: str  # Human-readable summary

    def to_dict(self) -> dict[str, Any]:
        """Serialize to a JSON-compatible dictionary."""
        return {
            "regime": self.regime.value,
            "composite_score": round(self.composite_score, 4),
            "confidence_label": self.confidence_label,
            "as_of_date": self.as_of_date,
            "description": self.description,
            "indicators": {
                name: {
                    "current_value": round(sig.current_value, 4),
                    "sma_30": round(sig.sma_30, 4),
                    "z_score": round(sig.z_score, 4),
                    "direction": sig.direction,
                    "trend_label": sig.trend_label,
                }
                for name, sig in self.indicators.items()
            },
        }


# ─────────────────────────────────────────────────────────────────────
# Core Analytics
# ─────────────────────────────────────────────────────────────────────

def _analyse_indicator(series: pd.Series, window: int) -> IndicatorSignal:
    """
    Compute the SMA, z-score, and directional signal for one indicator.

    Parameters
    ----------
    series : pd.Series
        Daily close values, sorted by date.
    window : int
        Rolling window size in trading days.

    Returns
    -------
    IndicatorSignal
    """
    if len(series) < window:
        raise ValueError(
            f"{series.name}: need ≥{window} data points, got {len(series)}"
        )

    sma = series.rolling(window=window).mean()
    std = series.rolling(window=window).std(ddof=1)

    current = float(series.iloc[-1])
    sma_val = float(sma.iloc[-1])
    std_val = float(std.iloc[-1])

    # Z-score: how many std devs the current value is from the SMA
    z = (current - sma_val) / std_val if std_val > 0 else 0.0

    # Directional signal
    direction = -1 if current < sma_val else 1
    trend = "falling" if direction == -1 else "rising"

    return IndicatorSignal(
        name=series.name,
        current_value=current,
        sma_30=sma_val,
        z_score=z,
        direction=direction,
        trend_label=trend,
    )


def _compute_confidence(composite: float) -> str:
    """Map absolute composite score magnitude to a confidence label."""
    mag = abs(composite)
    if mag >= 0.80:
        return "Strong"
    elif mag >= 0.50:
        return "Moderate"
    else:
        return "Weak"


def _build_description(regime: Regime, indicators: dict[str, IndicatorSignal]) -> str:
    """Generate a human-readable summary of the regime reading."""
    parts = []
    for sig in indicators.values():
        parts.append(f"{sig.name} is {sig.trend_label} (z={sig.z_score:+.2f})")

    trend_text = ", ".join(parts)

    if regime == Regime.RISK_ON:
        return (
            f"Risk-On environment detected. {trend_text}. "
            "Fear gauges and safe-haven demand are declining, "
            "suggesting risk appetite is expanding."
        )
    elif regime == Regime.RISK_OFF:
        return (
            f"Risk-Off environment detected. {trend_text}. "
            "Volatility, the dollar, and yields are rising, "
            "signalling a flight to safety."
        )
    else:
        return (
            f"Neutral / mixed regime. {trend_text}. "
            "Indicators are not aligned — no clear risk bias."
        )


# ─────────────────────────────────────────────────────────────────────
# Public API
# ─────────────────────────────────────────────────────────────────────

def classify_risk_regime(df: pd.DataFrame) -> RiskRegimeResult:
    """
    Classify the current macro risk regime from a DataFrame of
    VIX, DXY, and US10Y daily closes.

    Parameters
    ----------
    df : pd.DataFrame
        Must have columns ``["VIX", "DXY", "US10Y"]`` indexed by date,
        with at least ``REGIME_ROLLING_WINDOW`` rows.

    Returns
    -------
    RiskRegimeResult
        Full classification output with per-indicator breakdowns.

    Raises
    ------
    ValueError
        If required columns are missing or data is insufficient.
    """
    settings = get_settings()
    window = settings.REGIME_ROLLING_WINDOW

    required = {"VIX", "DXY", "US10Y"}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"Missing columns: {missing}")

    # Analyse each indicator
    sig_vix = _analyse_indicator(df["VIX"], window)
    sig_dxy = _analyse_indicator(df["DXY"], window)
    sig_us10y = _analyse_indicator(df["US10Y"], window)

    indicators = {
        "VIX": sig_vix,
        "DXY": sig_dxy,
        "US10Y": sig_us10y,
    }

    # Weighted composite score: [-1, +1]
    composite = (
        settings.WEIGHT_DXY * sig_dxy.direction
        + settings.WEIGHT_VIX * sig_vix.direction
        + settings.WEIGHT_US10Y * sig_us10y.direction
    )

    # Clamp to [-1, 1] (should already be within range given weights sum to 1)
    composite = float(np.clip(composite, -1.0, 1.0))

    # Classify
    if composite <= settings.REGIME_RISK_ON_THRESHOLD:
        regime = Regime.RISK_ON
    elif composite >= settings.REGIME_RISK_OFF_THRESHOLD:
        regime = Regime.RISK_OFF
    else:
        regime = Regime.NEUTRAL

    confidence = _compute_confidence(composite)
    description = _build_description(regime, indicators)
    as_of = str(df.index[-1].date())

    result = RiskRegimeResult(
        regime=regime,
        composite_score=composite,
        confidence_label=confidence,
        indicators=indicators,
        as_of_date=as_of,
        description=description,
    )

    logger.info(
        "Risk Regime: %s (score=%.4f, confidence=%s) as of %s",
        regime.value,
        composite,
        confidence,
        as_of,
    )
    return result
