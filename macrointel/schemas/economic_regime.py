"""
Pydantic schemas for the Economic Regime Tracker API.

Defines the JSON contract for ``GET /api/v1/economic-regime``.
"""

from __future__ import annotations

from pydantic import BaseModel, Field


class RegimeIndicator(BaseModel):
    """A single macro indicator's trend assessment."""

    name: str = Field(..., description="Indicator name (e.g. 'GDP Growth')")
    current_trend: str = Field(..., description="'rising' or 'falling'")
    direction: int = Field(..., description="+1 = rising, -1 = falling")
    detail: str = Field(..., description="Brief rationale for the trend reading")


class RegimeAssets(BaseModel):
    """Asset class recommendations for the current regime."""

    best: list[str] = Field(..., description="Asset classes that historically outperform")
    worst: list[str] = Field(..., description="Asset classes that historically underperform")
    rationale: str = Field(..., description="Why these assets are favoured/disfavoured")


class EconomicRegimeResponse(BaseModel):
    """
    Full Economic Regime Tracker response.

    Example
    -------
    .. code-block:: json

        {
          "regime": "STAGFLATION",
          "regime_label": "Stagflation",
          "quadrant": "Growth DOWN × Inflation UP",
          "description": "...",
          "as_of_date": "2026-07-30",
          "data_source": "mock",
          "indicators": { "growth": {...}, "inflation": {...} },
          "assets": { "best": [...], "worst": [...] },
          "intermarket_alerts": [...]
        }
    """

    regime: str = Field(
        ...,
        description="GOLDILOCKS | REFLATION | STAGFLATION | DEFLATION",
        examples=["STAGFLATION"],
    )
    regime_label: str = Field(
        ...,
        description="Human-readable regime name",
        examples=["Stagflation"],
    )
    quadrant: str = Field(
        ...,
        description="2×2 matrix position, e.g. 'Growth DOWN × Inflation UP'",
    )
    description: str = Field(..., description="Narrative summary of the regime")
    as_of_date: str = Field(..., description="ISO date of the assessment")
    data_source: str = Field(
        ...,
        description="'mock' for placeholder data, 'live' when real indicators are wired",
    )
    indicators: dict[str, RegimeIndicator] = Field(
        ...,
        description="Growth and inflation trend readings",
    )
    assets: RegimeAssets = Field(
        ...,
        description="Best/worst asset class recommendations for the current regime",
    )
    intermarket_alerts: list[str] = Field(
        default_factory=list,
        description="Intermarket anomaly alerts (e.g. 'Oil spiking → Bullish CAD')",
    )
