"""
SQLAlchemy ORM models for MacroIntel.

Phase 1 models:
- MarketDataPoint: cached daily close values for any indicator.
- RiskRegimeSnapshot: persisted regime classification results.

Phase 2 models:
- CentralBankSnapshot: persisted central bank sentiment assessments.
"""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import (
    Column,
    Date,
    DateTime,
    Float,
    Index,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Base class for all ORM models."""

    pass


class MarketDataPoint(Base):
    """
    A single daily close value for a named indicator.

    Used to cache fetched data and avoid redundant API calls.
    """

    __tablename__ = "market_data"

    id: int = Column(Integer, primary_key=True, autoincrement=True)
    indicator: str = Column(String(32), nullable=False)  # e.g. "VIX", "DXY", "US10Y"
    trade_date: date = Column(Date, nullable=False)
    close_value: float = Column(Float, nullable=False)
    source: str = Column(String(32), nullable=False)  # e.g. "yfinance", "fred"
    fetched_at: datetime = Column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        UniqueConstraint("indicator", "trade_date", name="uq_indicator_date"),
        Index("ix_indicator_date", "indicator", "trade_date"),
    )

    def __repr__(self) -> str:
        return (
            f"<MarketDataPoint({self.indicator}, {self.trade_date}, "
            f"{self.close_value})>"
        )


class RiskRegimeSnapshot(Base):
    """
    A persisted regime classification result.

    Stored each time the regime is computed so we can track
    regime changes over time.
    """

    __tablename__ = "risk_regime_snapshots"

    id: int = Column(Integer, primary_key=True, autoincrement=True)
    as_of_date: date = Column(Date, nullable=False)
    regime: str = Column(String(16), nullable=False)  # "RISK_ON", "NEUTRAL", "RISK_OFF"
    composite_score: float = Column(Float, nullable=False)
    confidence_label: str = Column(String(16), nullable=False)
    description: str = Column(String(512), nullable=True)

    # Per-indicator details (denormalized for query simplicity)
    vix_value: float = Column(Float, nullable=True)
    vix_z_score: float = Column(Float, nullable=True)
    dxy_value: float = Column(Float, nullable=True)
    dxy_z_score: float = Column(Float, nullable=True)
    us10y_value: float = Column(Float, nullable=True)
    us10y_z_score: float = Column(Float, nullable=True)

    computed_at: datetime = Column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        Index("ix_regime_date", "as_of_date"),
    )

    def __repr__(self) -> str:
        return (
            f"<RiskRegimeSnapshot({self.as_of_date}, {self.regime}, "
            f"score={self.composite_score})>"
        )


class CentralBankSnapshot(Base):
    """
    A persisted central bank sentiment assessment.

    One row per bank per assessment date, capturing the hawkish score,
    stance label, rate, and summary text.
    """

    __tablename__ = "central_bank_snapshots"

    id: int = Column(Integer, primary_key=True, autoincrement=True)
    as_of_date: date = Column(Date, nullable=False)
    bank_code: str = Column(String(8), nullable=False)   # "FED", "ECB", "BOJ"
    bank_name: str = Column(String(64), nullable=False)
    currency: str = Column(String(8), nullable=False)     # "USD", "EUR", "JPY"
    current_rate: float = Column(Float, nullable=False)
    hawkish_score: float = Column(Float, nullable=False)  # 1–10
    stance_label: str = Column(String(20), nullable=False)
    summary: str = Column(String(1024), nullable=True)
    data_source: str = Column(String(16), nullable=False)  # "mock" or "nlp"
    computed_at: datetime = Column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        UniqueConstraint("bank_code", "as_of_date", name="uq_bank_date"),
        Index("ix_cb_date", "as_of_date"),
    )

    def __repr__(self) -> str:
        return (
            f"<CentralBankSnapshot({self.bank_code}, {self.as_of_date}, "
            f"score={self.hawkish_score})>"
        )

