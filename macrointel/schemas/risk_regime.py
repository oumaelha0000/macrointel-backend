"""
Pydantic schemas for the Risk Regime API responses.

These define the exact shape of the JSON returned by
``GET /api/v1/risk-regime``.
"""

from __future__ import annotations

from pydantic import BaseModel, Field


class IndicatorDetail(BaseModel):
    """Per-indicator breakdown within a regime reading."""

    current_value: float = Field(..., description="Latest close value")
    sma_30: float = Field(..., description="30-day simple moving average")
    z_score: float = Field(..., description="Z-score vs. 30-day window")
    direction: int = Field(..., description="-1 = falling (Risk-On), +1 = rising (Risk-Off)")
    trend_label: str = Field(..., description="'falling' or 'rising'")


class RiskRegimeResponse(BaseModel):
    """
    Complete Risk Regime reading returned by the API.

    Example
    -------
    .. code-block:: json

        {
          "regime": "RISK_ON",
          "composite_score": -0.7,
          "confidence_label": "Moderate",
          "as_of_date": "2026-07-29",
          "description": "Risk-On environment detected. ...",
          "indicators": {
            "VIX": { ... },
            "DXY": { ... },
            "US10Y": { ... }
          }
        }
    """

    regime: str = Field(
        ...,
        description="RISK_ON | NEUTRAL | RISK_OFF",
        examples=["RISK_ON"],
    )
    composite_score: float = Field(
        ...,
        ge=-1.0,
        le=1.0,
        description="Weighted composite score from -1 (full Risk-On) to +1 (full Risk-Off)",
    )
    confidence_label: str = Field(
        ...,
        description="Strong | Moderate | Weak",
        examples=["Moderate"],
    )
    as_of_date: str = Field(
        ...,
        description="ISO date of the most recent data point",
        examples=["2026-07-29"],
    )
    description: str = Field(
        ...,
        description="Human-readable narrative summary of the current regime",
    )
    indicators: dict[str, IndicatorDetail] = Field(
        ...,
        description="Per-indicator analysis breakdown (VIX, DXY, US10Y)",
    )


class HealthResponse(BaseModel):
    """Health check response."""

    status: str = "ok"
    version: str
