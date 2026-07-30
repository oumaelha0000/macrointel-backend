"""
Risk Regime API route.

Endpoint: GET /api/v1/risk-regime
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, HTTPException

from macrointel.analysis.risk_regime import classify_risk_regime
from macrointel.ingestion.market_data import fetch_all_risk_indicators
from macrointel.schemas.risk_regime import RiskRegimeResponse

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1", tags=["Risk Regime"])


@router.get(
    "/risk-regime",
    response_model=RiskRegimeResponse,
    summary="Get the current Risk Regime classification",
    description=(
        "Fetches live VIX, DXY, and US 10-Year Treasury Yield data, "
        "computes the 30-day rolling trend analysis, and classifies the "
        "current macro environment as Risk-On, Neutral, or Risk-Off."
    ),
)
async def get_risk_regime():
    """
    Fetch market data and compute the current risk regime.

    Returns a full breakdown including per-indicator z-scores,
    directional signals, composite score, and a human-readable
    narrative description.
    """
    try:
        # Step 1: Fetch fresh data
        df = fetch_all_risk_indicators()

        # Step 2: Run the classification engine
        result = classify_risk_regime(df)

        # Step 3: Return the serialized result
        return RiskRegimeResponse(**result.to_dict())

    except ValueError as e:
        logger.error("Data validation error: %s", e)
        raise HTTPException(
            status_code=503,
            detail=f"Insufficient market data to compute regime: {e}",
        )
    except Exception as e:
        logger.exception("Unexpected error computing risk regime")
        raise HTTPException(
            status_code=500,
            detail=f"Internal error: {type(e).__name__}: {e}",
        )
