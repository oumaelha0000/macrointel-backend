"""
MacroIntel — FastAPI application entry point.

Run with:
    uvicorn macrointel.main:app --reload
"""

from __future__ import annotations

import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from macrointel.api.routes.cb_divergence import router as cb_divergence_router
from macrointel.api.routes.cot_scanner import router as cot_scanner_router
from macrointel.api.routes.economic_regime import router as economic_regime_router
from macrointel.api.routes.risk_regime import router as risk_regime_router
from macrointel.api.routes.seasonality import router as seasonality_router
from macrointel.config import get_settings
from macrointel.db.engine import engine
from macrointel.db.models import Base
from macrointel.schemas.risk_regime import HealthResponse

# ── Logging ──────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s │ %(name)-30s │ %(levelname)-7s │ %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)

# ── App ──────────────────────────────────────────────────────────────
settings = get_settings()

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description=(
        "Institutional Macro Analysis Dashboard API. "
        "Aggregates and analyses global macroeconomic data, "
        "intermarket correlations, and central bank sentiment."
    ),
    docs_url="/docs",
    redoc_url="/redoc",
)

# ── CORS (allow Next.js frontend in dev) ─────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Create tables on startup ─────────────────────────────────────────
@app.on_event("startup")
def _startup():
    logger.info("Creating database tables…")
    Base.metadata.create_all(bind=engine)
    logger.info("MacroIntel API v%s ready.", settings.APP_VERSION)


# ── Routes ───────────────────────────────────────────────────────────
app.include_router(risk_regime_router)
app.include_router(cb_divergence_router)
app.include_router(economic_regime_router)
app.include_router(cot_scanner_router)
app.include_router(seasonality_router)


@app.get("/health", response_model=HealthResponse, tags=["System"])
async def health_check():
    """Basic health check endpoint."""
    return HealthResponse(status="ok", version=settings.APP_VERSION)
