"""
COT Scanner API route.

Endpoint: GET /api/v1/cot-scanner
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, HTTPException

from macrointel.analysis.cot_scanner import scan_cot
from macrointel.schemas.cot_scanner import COTScannerResponse

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1", tags=["COT Scanner"])


@router.get(
    "/cot-scanner",
    response_model=COTScannerResponse,
    summary="Get the COT (Commitments of Traders) positioning scan",
    description=(
        "Analyses Smart Money (Non-Commercial / Institutional) positioning "
        "versus Retail (Non-Reportable) positioning across major futures "
        "contracts. Detects accumulation, distribution, and contrarian "
        "crowding signals. Currently uses mock positioning data — CFTC "
        "flat-file parsing will be integrated in a future iteration."
    ),
)
async def get_cot_scanner():
    """
    Scan COT positioning data and return alignment signals.

    Returns per-asset positioning breakdowns, alignment signals,
    the strongest signal highlight, and a narrative summary.
    """
    try:
        result = scan_cot()
        return COTScannerResponse(**result.to_dict())

    except ValueError as e:
        logger.error("COT scanner validation error: %s", e)
        raise HTTPException(status_code=422, detail=str(e))
    except Exception as e:
        logger.exception("Unexpected error in COT scanner")
        raise HTTPException(
            status_code=500,
            detail=f"Internal error: {type(e).__name__}: {e}",
        )
