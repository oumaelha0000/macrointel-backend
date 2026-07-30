"""
Seasonality Engine API route.

Endpoint: GET /api/v1/seasonality
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, HTTPException, Query

from macrointel.analysis.seasonality import evaluate_seasonality
from macrointel.schemas.seasonality import SeasonalityResponse

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1", tags=["Seasonality Engine"])


@router.get(
    "/seasonality",
    response_model=SeasonalityResponse,
    summary="Get historical seasonality statistics for an asset",
    description=(
        "Evaluates historical monthly performance for a requested asset "
        "to determine if the current calendar month has a strong statistical "
        "probability of being bullish or bearish. "
        "Currently uses mock data for MVP (valid options: 'Gold', 'USD', 'S&P 500')."
    ),
)
async def get_seasonality(
    asset: str = Query(
        "Gold", 
        description="The asset to evaluate (e.g. 'Gold', 'USD', 'S&P 500')"
    ),
):
    """
    Calculate and return seasonality statistics.
    """
    try:
        result = evaluate_seasonality(asset=asset)
        return SeasonalityResponse(**result.to_dict())

    except ValueError as e:
        logger.error("Seasonality validation error: %s", e)
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.exception("Unexpected error in Seasonality Engine")
        raise HTTPException(
            status_code=500,
            detail=f"Internal error: {type(e).__name__}: {e}",
        )
