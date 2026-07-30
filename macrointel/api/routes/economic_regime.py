"""
Economic Regime Tracker API route.

Endpoint: GET /api/v1/economic-regime
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, HTTPException

from macrointel.analysis.economic_regime import classify_economic_regime
from macrointel.schemas.economic_regime import EconomicRegimeResponse

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1", tags=["Economic Regime"])


@router.get(
    "/economic-regime",
    response_model=EconomicRegimeResponse,
    summary="Get the current Economic Regime classification",
    description=(
        "Evaluates growth and inflation trends to classify the macro "
        "environment into one of four regimes: Goldilocks, Reflation, "
        "Stagflation, or Deflation. Returns asset class recommendations "
        "and intermarket anomaly alerts. Currently uses mock trend data — "
        "live FRED indicators will be integrated in a future iteration."
    ),
)
async def get_economic_regime():
    """
    Classify the current economic regime and return the full analysis.

    Returns the 2×2 matrix classification, growth/inflation indicators,
    best/worst asset classes, and intermarket anomaly alerts.
    """
    try:
        result = classify_economic_regime()
        return EconomicRegimeResponse(**result.to_dict())

    except ValueError as e:
        logger.error("Economic regime validation error: %s", e)
        raise HTTPException(status_code=422, detail=str(e))
    except Exception as e:
        logger.exception("Unexpected error computing economic regime")
        raise HTTPException(
            status_code=500,
            detail=f"Internal error: {type(e).__name__}: {e}",
        )
