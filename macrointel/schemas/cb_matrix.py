"""
Pydantic schemas for the Central Bank Divergence Matrix API.

Defines the JSON contract for ``GET /api/v1/cb-divergence``.
"""

from __future__ import annotations

from pydantic import BaseModel, Field


class CentralBankScore(BaseModel):
    """A single central bank's stance assessment."""

    name: str = Field(..., description="Central bank name (e.g. 'Federal Reserve')")
    code: str = Field(..., description="Short code (e.g. 'FED')")
    currency: str = Field(..., description="Primary currency (e.g. 'USD')")
    current_rate: float = Field(..., description="Current benchmark interest rate (%)")
    hawkish_score: float = Field(
        ...,
        ge=1.0,
        le=10.0,
        description="Hawkish score: 1 = Ultra-Dovish, 10 = Ultra-Hawkish",
    )
    stance_label: str = Field(
        ...,
        description="Human label: 'Ultra-Dovish', 'Dovish', 'Neutral', 'Hawkish', 'Ultra-Hawkish'",
    )
    summary: str = Field(..., description="Brief rationale for the score")


class DivergencePair(BaseModel):
    """The highest-divergence central bank pairing and trade signal."""

    hawkish_bank: str = Field(..., description="Code of the most hawkish bank (e.g. 'FED')")
    hawkish_currency: str = Field(..., description="Currency of the hawkish bank (e.g. 'USD')")
    hawkish_score: float = Field(..., description="Score of the hawkish bank")

    dovish_bank: str = Field(..., description="Code of the most dovish bank (e.g. 'BOJ')")
    dovish_currency: str = Field(..., description="Currency of the dovish bank (e.g. 'JPY')")
    dovish_score: float = Field(..., description="Score of the dovish bank")

    delta: float = Field(..., description="Score difference (hawkish - dovish)")
    signal: str = Field(
        ...,
        description="Trade signal, e.g. 'Top Divergence: Long USD/JPY'",
    )
    strength: str = Field(
        ...,
        description="Signal strength: 'Strong', 'Moderate', 'Weak'",
    )


class CBDivergenceResponse(BaseModel):
    """
    Full Central Bank Divergence Matrix response.

    Contains per-bank scores, the top divergence pair, and metadata.

    Example
    -------
    .. code-block:: json

        {
          "as_of_date": "2026-07-30",
          "data_source": "mock",
          "banks": [ ... ],
          "top_divergence": { ... },
          "matrix_summary": "..."
        }
    """

    as_of_date: str = Field(..., description="ISO date of the assessment")
    data_source: str = Field(
        ...,
        description="'mock' for placeholder data, 'nlp' when LLM pipeline is live",
    )
    banks: list[CentralBankScore] = Field(
        ...,
        description="Scored list of all tracked central banks, sorted hawkish → dovish",
    )
    top_divergence: DivergencePair = Field(
        ...,
        description="The highest-divergence pair and its trade signal",
    )
    matrix_summary: str = Field(
        ...,
        description="Human-readable narrative of the current divergence landscape",
    )
