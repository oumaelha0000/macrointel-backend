"""
Seasonality Engine analysis logic.

Evaluates historical monthly performance for major assets to determine
statistical probabilities for the current calendar month.

Logic
-----
- If historical win rate > 65%, flag as Bearish? No, > 65% is Bullish.
- If historical win rate < 35%, flag as Bearish.
- Otherwise, Neutral.

For the MVP, this uses a hardcoded dataset of monthly statistics.
A future iteration will dynamically compute this by downloading 20+ years
of historical OHLC data and calculating the actual returns per month.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import date
from typing import Any

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────────────────────────────
# Data Structures
# ─────────────────────────────────────────────────────────────────────

@dataclass(frozen=True)
class MonthlyStatRecord:
    """Raw historical stats for an asset in a specific month."""

    asset: str
    month_number: int       # 1=Jan ... 12=Dec
    month_name: str
    win_rate: float         # 0.0 to 100.0
    average_return: float   # Percentage (e.g. 2.5 for +2.5%)
    years: int              # Number of years analysed


@dataclass(frozen=True)
class SeasonalityResult:
    """Output of the seasonality analysis."""

    asset: str
    month_name: str
    win_rate: float
    average_return: float
    years: int
    bias: str
    actionable_insight: str
    as_of_date: str
    data_source: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "asset": self.asset,
            "as_of_date": self.as_of_date,
            "data_source": self.data_source,
            "current_month_stats": {
                "month_name": self.month_name,
                "win_rate_percentage": round(self.win_rate, 1),
                "average_return_percentage": round(self.average_return, 2),
                "years_analysed": self.years,
            },
            "bias": self.bias,
            "actionable_insight": self.actionable_insight,
        }


# ─────────────────────────────────────────────────────────────────────
# Mock Data Provider
# ─────────────────────────────────────────────────────────────────────

def get_mock_seasonality_db() -> dict[str, dict[int, MonthlyStatRecord]]:
    """
    Return a mock database of historical monthly performance.
    Format: { "Asset Name": { month_integer: MonthlyStatRecord } }
    
    Provides mock data for July (month 7) to match current testing context.
    """
    return {
        "Gold": {
            7: MonthlyStatRecord(
                asset="Gold",
                month_number=7,
                month_name="July",
                win_rate=70.0,
                average_return=2.5,
                years=20,
            )
        },
        "USD": {
            7: MonthlyStatRecord(
                asset="USD",
                month_number=7,
                month_name="July",
                win_rate=30.0,
                average_return=-1.2,
                years=20,
            )
        },
        "S&P 500": {
            7: MonthlyStatRecord(
                asset="S&P 500",
                month_number=7,
                month_name="July",
                win_rate=55.0,
                average_return=0.8,
                years=20,
            )
        },
    }


# ─────────────────────────────────────────────────────────────────────
# Core Analysis Logic
# ─────────────────────────────────────────────────────────────────────

def _determine_bias(win_rate: float) -> str:
    """Determine statistical bias based on win rate thresholds."""
    if win_rate > 65.0:
        return "Bullish"
    elif win_rate < 35.0:
        return "Bearish"
    else:
        return "Neutral"


def _generate_insight(
    asset: str, month: str, win_rate: float, avg_return: float, bias: str, years: int
) -> str:
    """Generate a human-readable narrative of the seasonality stats."""
    base = f"Over the last {years} years, {asset} in {month} has closed positive {win_rate:.1f}% of the time, with an average return of {avg_return:+.2f}%."
    
    if bias == "Bullish":
        return f"{base} This indicates a strong historically Bullish seasonal tailwind."
    elif bias == "Bearish":
        return f"{base} This indicates a strong historically Bearish seasonal headwind."
    else:
        return f"{base} There is no strong seasonal bias (Neutral) for this month."


# ─────────────────────────────────────────────────────────────────────
# Public API
# ─────────────────────────────────────────────────────────────────────

def evaluate_seasonality(
    asset: str, target_month: int | None = None
) -> SeasonalityResult:
    """
    Evaluate the seasonal performance of an asset for a specific month.

    Parameters
    ----------
    asset : str
        The asset to evaluate (e.g. "Gold", "USD", "S&P 500").
    target_month : int, optional
        The month integer (1-12) to evaluate. Defaults to current calendar month.

    Returns
    -------
    SeasonalityResult
        The seasonality analysis and insight.

    Raises
    ------
    ValueError
        If the asset is not found in the database.
    """
    today = date.today()
    month_to_check = target_month if target_month is not None else today.month

    db = get_mock_seasonality_db()
    
    # Case-insensitive lookup
    asset_key = next((k for k in db.keys() if k.lower() == asset.lower()), None)
    
    if not asset_key:
        available = list(db.keys())
        raise ValueError(f"Asset '{asset}' not found. Available assets: {available}")
        
    stats = db[asset_key].get(month_to_check)
    if not stats:
        # Fallback if we don't have mock data for that month
        raise ValueError(f"No historical data available for {asset} in month {month_to_check}")

    bias = _determine_bias(stats.win_rate)
    insight = _generate_insight(
        asset=stats.asset,
        month=stats.month_name,
        win_rate=stats.win_rate,
        avg_return=stats.average_return,
        bias=bias,
        years=stats.years
    )

    result = SeasonalityResult(
        asset=stats.asset,
        month_name=stats.month_name,
        win_rate=stats.win_rate,
        average_return=stats.average_return,
        years=stats.years,
        bias=bias,
        actionable_insight=insight,
        as_of_date=str(today),
        data_source="mock",
    )

    logger.info("Seasonality evaluated: %s in %s -> %s (%.1f%% win rate)", 
                stats.asset, stats.month_name, bias, stats.win_rate)
    return result
