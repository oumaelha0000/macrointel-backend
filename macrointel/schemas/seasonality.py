"""
Pydantic schemas for the Seasonality Engine API.

Defines the JSON contract for ``GET /api/v1/seasonality``.
"""

from __future__ import annotations

from pydantic import BaseModel, Field


class MonthlyStats(BaseModel):
    """Historical statistics for a specific calendar month."""

    month_name: str = Field(..., description="Full month name (e.g. 'July')")
    win_rate_percentage: float = Field(
        ...,
        ge=0.0,
        le=100.0,
        description="Percentage of times this month closed positive",
    )
    average_return_percentage: float = Field(
        ...,
        description="Average percentage return for this month across all years",
    )
    years_analysed: int = Field(
        ...,
        description="Number of years of historical data used",
    )


class SeasonalityResponse(BaseModel):
    """
    Full Seasonality Engine response for a given asset.

    Example
    -------
    .. code-block:: json

        {
          "asset": "Gold",
          "as_of_date": "2026-07-30",
          "data_source": "mock",
          "current_month_stats": {
            "month_name": "July",
            "win_rate_percentage": 70.0,
            "average_return_percentage": 2.5,
            "years_analysed": 20
          },
          "actionable_insight": "Historically Bullish...",
          "bias": "Bullish"
        }
    """

    asset: str = Field(..., description="Asset name (e.g. 'Gold', 'USD')")
    as_of_date: str = Field(..., description="ISO date of the assessment")
    data_source: str = Field(
        ...,
        description="'mock' for placeholder data, 'historical' when live data is wired",
    )
    current_month_stats: MonthlyStats = Field(
        ...,
        description="Statistics for the requested or current calendar month",
    )
    bias: str = Field(
        ...,
        description="Statistical bias: 'Bullish', 'Bearish', or 'Neutral'",
    )
    actionable_insight: str = Field(
        ...,
        description="Human-readable narrative of the seasonality signal",
    )
