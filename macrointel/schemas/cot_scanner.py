"""
Pydantic schemas for the COT (Commitments of Traders) Scanner API.

Defines the JSON contract for ``GET /api/v1/cot-scanner``.
"""

from __future__ import annotations

from pydantic import BaseModel, Field


class PositionData(BaseModel):
    """Raw positioning breakdown for one participant category."""

    long_contracts: int = Field(..., description="Number of long contracts held")
    short_contracts: int = Field(..., description="Number of short contracts held")
    net_position: int = Field(..., description="Net position (longs − shorts)")
    bias: str = Field(
        ...,
        description="'Net Long', 'Net Short', or 'Flat'",
    )


class AssetCOT(BaseModel):
    """COT analysis for a single asset/market."""

    asset: str = Field(..., description="Asset name (e.g. 'Gold', 'USD Index')")
    cftc_code: str = Field(..., description="CFTC contract code")
    smart_money: PositionData = Field(
        ...,
        description="Non-Commercial (Hedge Fund / Institutional) positioning",
    )
    retail: PositionData = Field(
        ...,
        description="Non-Reportable (Retail) positioning",
    )
    alignment_signal: str = Field(
        ...,
        description=(
            "Alignment reading: 'Smart Money Accumulation: Long Bias', "
            "'Smart Money Distribution: Short Bias', "
            "'No Alignment', or 'Contrarian Alert'"
        ),
    )
    signal_strength: str = Field(
        ...,
        description="'Strong', 'Moderate', or 'Weak'",
    )
    commentary: str = Field(..., description="Human-readable narrative")


class COTScannerResponse(BaseModel):
    """
    Full COT Scanner response covering multiple assets.

    Example
    -------
    .. code-block:: json

        {
          "as_of_date": "2026-07-30",
          "report_date": "2026-07-25",
          "data_source": "mock",
          "assets": [ ... ],
          "top_signal": { ... },
          "summary": "..."
        }
    """

    as_of_date: str = Field(..., description="ISO date of this analysis")
    report_date: str = Field(
        ...,
        description="Date of the COT report being analysed (typically prior Tuesday)",
    )
    data_source: str = Field(
        ...,
        description="'mock' for placeholder data, 'cftc' when live parsing is wired",
    )
    assets: list[AssetCOT] = Field(
        ...,
        description="Per-asset COT positioning analysis",
    )
    top_signal: AssetCOT | None = Field(
        None,
        description="The asset with the strongest alignment signal, if any",
    )
    summary: str = Field(
        ...,
        description="High-level narrative of the Smart Money landscape",
    )
