"""
Economic Regime classification engine.

Evaluates growth and inflation trends to classify the macro environment
into one of four quadrants using a 2×2 matrix:

                  │  Inflation DOWN   │  Inflation UP
    ──────────────┼───────────────────┼────────────────
    Growth UP     │  GOLDILOCKS       │  REFLATION
    Growth DOWN   │  DEFLATION        │  STAGFLATION

Each regime maps to recommended and disfavoured asset classes based on
historical intermarket relationships, plus conditional anomaly alerts.

For the MVP, growth/inflation trends are provided by a mock function.
This will be replaced by live FRED data (CPI, GDP, Copper/Gold ratio,
Oil) in a future iteration.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import date
from enum import Enum
from typing import Any

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────────────────────────────
# Enums & Data Structures
# ─────────────────────────────────────────────────────────────────────

class EconomicRegime(str, Enum):
    """The four macro regime quadrants."""

    GOLDILOCKS = "GOLDILOCKS"
    REFLATION = "REFLATION"
    STAGFLATION = "STAGFLATION"
    DEFLATION = "DEFLATION"


REGIME_LABELS = {
    EconomicRegime.GOLDILOCKS: "Goldilocks",
    EconomicRegime.REFLATION: "Reflation",
    EconomicRegime.STAGFLATION: "Stagflation",
    EconomicRegime.DEFLATION: "Deflation",
}


@dataclass(frozen=True)
class TrendReading:
    """A single macro dimension's trend assessment."""

    name: str          # e.g. "GDP Growth", "CPI Inflation"
    direction: int     # +1 = rising, -1 = falling
    detail: str        # Rationale

    @property
    def trend_label(self) -> str:
        return "rising" if self.direction == 1 else "falling"


@dataclass(frozen=True)
class AssetRecommendation:
    """Asset class guidance for a given regime."""

    best: list[str]
    worst: list[str]
    rationale: str


@dataclass(frozen=True)
class EconomicRegimeResult:
    """Complete output of the Economic Regime classification."""

    regime: EconomicRegime
    growth: TrendReading
    inflation: TrendReading
    assets: AssetRecommendation
    alerts: list[str]
    as_of_date: str
    data_source: str
    description: str

    @property
    def regime_label(self) -> str:
        return REGIME_LABELS[self.regime]

    @property
    def quadrant(self) -> str:
        g = "UP" if self.growth.direction == 1 else "DOWN"
        i = "UP" if self.inflation.direction == 1 else "DOWN"
        return f"Growth {g} × Inflation {i}"

    def to_dict(self) -> dict[str, Any]:
        """Serialize to a JSON-compatible dictionary."""
        return {
            "regime": self.regime.value,
            "regime_label": self.regime_label,
            "quadrant": self.quadrant,
            "description": self.description,
            "as_of_date": self.as_of_date,
            "data_source": self.data_source,
            "indicators": {
                "growth": {
                    "name": self.growth.name,
                    "current_trend": self.growth.trend_label,
                    "direction": self.growth.direction,
                    "detail": self.growth.detail,
                },
                "inflation": {
                    "name": self.inflation.name,
                    "current_trend": self.inflation.trend_label,
                    "direction": self.inflation.direction,
                    "detail": self.inflation.detail,
                },
            },
            "assets": {
                "best": self.assets.best,
                "worst": self.assets.worst,
                "rationale": self.assets.rationale,
            },
            "intermarket_alerts": self.alerts,
        }


# ─────────────────────────────────────────────────────────────────────
# 2×2 Classification Matrix
# ─────────────────────────────────────────────────────────────────────

# Key: (growth_direction, inflation_direction) → EconomicRegime
_REGIME_MATRIX: dict[tuple[int, int], EconomicRegime] = {
    (+1, -1): EconomicRegime.GOLDILOCKS,
    (+1, +1): EconomicRegime.REFLATION,
    (-1, +1): EconomicRegime.STAGFLATION,
    (-1, -1): EconomicRegime.DEFLATION,
}

# ─────────────────────────────────────────────────────────────────────
# Asset Class Mappings per Regime
# ─────────────────────────────────────────────────────────────────────

_ASSET_MAP: dict[EconomicRegime, AssetRecommendation] = {
    EconomicRegime.GOLDILOCKS: AssetRecommendation(
        best=["Equities", "Corporate Bonds", "Growth Stocks", "EM Assets"],
        worst=["Gold", "Commodities", "Cash"],
        rationale=(
            "Goldilocks is the ideal environment for risk assets. Growth is "
            "expanding while inflation remains contained, allowing central banks "
            "to maintain accommodative or neutral policy. Equities and credit "
            "thrive; defensive hedges like gold underperform."
        ),
    ),
    EconomicRegime.REFLATION: AssetRecommendation(
        best=["Commodities", "Value Stocks", "TIPS", "Cyclicals"],
        worst=["Long-Duration Bonds", "Growth Stocks", "Cash"],
        rationale=(
            "Reflation rewards real assets and cyclical sectors. Both growth and "
            "inflation are rising, benefiting commodity producers and value plays. "
            "Long-duration bonds suffer as yields rise; growth stocks face "
            "multiple compression from higher discount rates."
        ),
    ),
    EconomicRegime.STAGFLATION: AssetRecommendation(
        best=["Cash", "Gold", "Commodities", "Short-Duration Bonds"],
        worst=["Tech Stocks", "Growth Stocks", "Long-Duration Bonds", "EM Assets"],
        rationale=(
            "Stagflation is the worst regime for traditional portfolios. Growth "
            "is stalling while inflation erodes purchasing power. Gold and "
            "commodities act as inflation hedges; cash preserves optionality. "
            "Tech and growth stocks suffer from both slowing earnings and "
            "rising discount rates."
        ),
    ),
    EconomicRegime.DEFLATION: AssetRecommendation(
        best=["Long-Duration Bonds", "US Dollar", "Defensive Equities", "Cash"],
        worst=["Commodities", "Cyclicals", "EM Assets", "High-Yield Bonds"],
        rationale=(
            "Deflation favours safe-haven assets and duration. Falling growth "
            "and inflation push yields lower, boosting bond prices. The dollar "
            "strengthens on risk aversion. Commodities and cyclicals collapse "
            "on demand destruction."
        ),
    ),
}


# ─────────────────────────────────────────────────────────────────────
# Descriptions per Regime
# ─────────────────────────────────────────────────────────────────────

def _build_description(
    regime: EconomicRegime,
    growth: TrendReading,
    inflation: TrendReading,
) -> str:
    """Generate a human-readable narrative for the classified regime."""
    templates = {
        EconomicRegime.GOLDILOCKS: (
            "The economy is in a Goldilocks regime — the sweet spot. "
            "Growth is expanding ({g_detail}) while inflation is falling "
            "({i_detail}). This is historically the most favourable "
            "environment for equities and risk assets."
        ),
        EconomicRegime.REFLATION: (
            "The economy is in a Reflation regime. Both growth ({g_detail}) "
            "and inflation ({i_detail}) are rising. This typically favours "
            "commodities, value stocks, and real assets over long-duration bonds."
        ),
        EconomicRegime.STAGFLATION: (
            "WARNING: Stagflation detected. Growth is declining ({g_detail}) "
            "while inflation is rising ({i_detail}). This is the most "
            "challenging regime for portfolios — favour gold, cash, and "
            "short-duration instruments."
        ),
        EconomicRegime.DEFLATION: (
            "Deflationary environment detected. Both growth ({g_detail}) "
            "and inflation ({i_detail}) are falling. This favours safe havens: "
            "long-duration bonds, the US Dollar, and defensive equity sectors."
        ),
    }
    return templates[regime].format(
        g_detail=growth.detail,
        i_detail=inflation.detail,
    )


# ─────────────────────────────────────────────────────────────────────
# Intermarket Anomaly Alerts
# ─────────────────────────────────────────────────────────────────────

def _generate_alerts(
    regime: EconomicRegime,
    growth: TrendReading,
    inflation: TrendReading,
) -> list[str]:
    """
    Generate intermarket anomaly alerts based on the regime.

    These rules encode key macro-to-FX/commodity relationships:
    - Stagflation + Oil spiking → Bullish CAD, Bearish JPY
    - Deflation → Bearish AUD (commodity currency)
    - Reflation → Bullish AUD, Bullish copper miners
    - Goldilocks → Risk-On, bullish EM FX
    """
    alerts: list[str] = []

    if regime == EconomicRegime.STAGFLATION:
        alerts.append(
            "⚠ Stagflation alert: Rising inflation with slowing growth. "
            "Oil-sensitive currencies (CAD, NOK) may benefit if energy "
            "prices are driving the inflation component."
        )
        alerts.append(
            "⚠ Stagflation alert: Growth-sensitive EM assets (ZAR, BRL) "
            "face headwinds from both slowing demand and tighter policy."
        )

    elif regime == EconomicRegime.DEFLATION:
        alerts.append(
            "📉 Deflation alert: Commodity currencies (AUD, NZD, CAD) face "
            "headwinds from falling commodity demand and risk aversion."
        )
        alerts.append(
            "📉 Deflation alert: Copper/Gold ratio declining — confirms "
            "growth pessimism. Historically bearish for equities."
        )

    elif regime == EconomicRegime.REFLATION:
        alerts.append(
            "📈 Reflation alert: AUD and commodity currencies may benefit "
            "from rising global demand and commodity prices."
        )
        alerts.append(
            "📈 Reflation alert: Copper/Gold ratio rising — confirms "
            "growth optimism. Historically bullish for cyclical sectors."
        )

    elif regime == EconomicRegime.GOLDILOCKS:
        alerts.append(
            "✅ Goldilocks alert: EM FX (MXN, BRL, INR) may benefit from "
            "carry trades as growth supports risk appetite and falling "
            "inflation keeps central banks accommodative."
        )

    return alerts


# ─────────────────────────────────────────────────────────────────────
# Mock Trend Provider (to be replaced by live FRED data)
# ─────────────────────────────────────────────────────────────────────

def get_mock_trends() -> tuple[TrendReading, TrendReading]:
    """
    Return hardcoded trend readings for testing the architecture.

    Mock scenario: Stagflation (Growth DOWN, Inflation UP).
    This will be replaced by live indicator analysis from FRED
    (CPI, GDP, Copper/Gold ratio, Oil) in a future iteration.
    """
    growth = TrendReading(
        name="GDP Growth",
        direction=-1,
        detail=(
            "US GDP growth decelerating to 1.2% annualised (Q2 2026). "
            "ISM Manufacturing PMI at 48.7, below the 50 expansion threshold. "
            "Consumer spending slowing as excess savings are depleted."
        ),
    )
    inflation = TrendReading(
        name="CPI Inflation",
        direction=+1,
        detail=(
            "Core CPI sticky at 3.8% YoY, above the Fed's 2% target. "
            "Shelter and services inflation remain elevated. Energy prices "
            "rising on OPEC+ supply constraints."
        ),
    )
    return growth, inflation


# ─────────────────────────────────────────────────────────────────────
# Public API
# ─────────────────────────────────────────────────────────────────────

def classify_economic_regime(
    growth: TrendReading | None = None,
    inflation: TrendReading | None = None,
) -> EconomicRegimeResult:
    """
    Classify the current economic regime using the 2×2 matrix.

    Parameters
    ----------
    growth : TrendReading, optional
        Growth trend reading. If None, uses mock data.
    inflation : TrendReading, optional
        Inflation trend reading. If None, uses mock data.

    Returns
    -------
    EconomicRegimeResult
        Full classification with regime, indicators, asset guidance,
        and intermarket alerts.

    Raises
    ------
    ValueError
        If direction values are not +1 or -1.
    """
    if growth is None or inflation is None:
        mock_g, mock_i = get_mock_trends()
        growth = growth or mock_g
        inflation = inflation or mock_i
        data_source = "mock"
    else:
        data_source = "live"

    # Validate directions
    for reading in (growth, inflation):
        if reading.direction not in (1, -1):
            raise ValueError(
                f"{reading.name}: direction must be +1 or -1, got {reading.direction}"
            )

    # Classify via the 2×2 matrix
    key = (growth.direction, inflation.direction)
    regime = _REGIME_MATRIX[key]

    # Build outputs
    assets = _ASSET_MAP[regime]
    description = _build_description(regime, growth, inflation)
    alerts = _generate_alerts(regime, growth, inflation)

    result = EconomicRegimeResult(
        regime=regime,
        growth=growth,
        inflation=inflation,
        assets=assets,
        alerts=alerts,
        as_of_date=str(date.today()),
        data_source=data_source,
        description=description,
    )

    logger.info(
        "Economic Regime: %s (%s, source=%s)",
        regime.value,
        result.quadrant,
        data_source,
    )
    return result
