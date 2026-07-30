"""
Central Bank Divergence Matrix API route.

Endpoint: GET /api/v1/cb-divergence
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, HTTPException

from macrointel.analysis.cb_divergence import compute_divergence
from macrointel.schemas.cb_matrix import CBDivergenceResponse

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1", tags=["Central Bank Divergence"])


@router.get(
    "/cb-divergence",
    response_model=CBDivergenceResponse,
    summary="Get the Central Bank Divergence Matrix",
    description=(
        "Returns hawkish/dovish scores (1–10) for the Fed, ECB, and BOJ, "
        "identifies the highest-divergence pair, and outputs a directional "
        "currency trade signal. Currently uses mock scores — the LLM-based "
        "NLP pipeline will be integrated in a future iteration."
    ),
)
async def get_cb_divergence():
    """
    Compute and return the central bank divergence matrix.

    Returns the full matrix of per-bank hawkish scores, the top
    divergence pair with its trade signal, and a narrative summary.
    """
    try:
        result = compute_divergence()
        return CBDivergenceResponse(**result.to_dict())

    except ValueError as e:
        logger.error("CB divergence validation error: %s", e)
        raise HTTPException(status_code=422, detail=str(e))
    except Exception as e:
        logger.exception("Unexpected error computing CB divergence")
        raise HTTPException(
            status_code=500,
            detail=f"Internal error: {type(e).__name__}: {e}",
        )
