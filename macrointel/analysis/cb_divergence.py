"""
Central Bank Divergence analysis engine.

Tracks the "Big Three" central banks (Fed, ECB, BOJ), assigns each a
hawkish/dovish score (1–10), and identifies the highest-divergence pair
to generate a directional currency trade signal.

For the MVP, scores are provided by a mock function. This will be
replaced by an LLM-based NLP pipeline in a future iteration that
parses actual central bank press releases and minutes.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import date
from typing import Any

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────────────────────────────
# Data Structures
# ─────────────────────────────────────────────────────────────────────

@dataclass(frozen=True)
class CentralBankProfile:
    """Static profile for a tracked central bank."""

    name: str        # e.g. "Federal Reserve"
    code: str        # e.g. "FED"
    currency: str    # e.g. "USD"


@dataclass(frozen=True)
class BankSentiment:
    """Scored sentiment assessment for a single central bank."""

    bank: CentralBankProfile
    current_rate: float     # Benchmark rate in %
    hawkish_score: float    # 1 (Ultra-Dovish) → 10 (Ultra-Hawkish)
    summary: str            # Rationale for the score

    @property
    def stance_label(self) -> str:
        """Map numeric score to a human-readable stance label."""
        if self.hawkish_score <= 2.0:
            return "Ultra-Dovish"
        elif self.hawkish_score <= 4.0:
            return "Dovish"
        elif self.hawkish_score <= 6.0:
            return "Neutral"
        elif self.hawkish_score <= 8.0:
            return "Hawkish"
        else:
            return "Ultra-Hawkish"


@dataclass(frozen=True)
class DivergenceResult:
    """Complete output of the divergence analysis."""

    sentiments: list[BankSentiment]
    hawkish_bank: BankSentiment
    dovish_bank: BankSentiment
    delta: float
    signal: str
    strength: str
    as_of_date: str
    data_source: str
    matrix_summary: str

    def to_dict(self) -> dict[str, Any]:
        """Serialize to a JSON-compatible dictionary."""
        sorted_banks = sorted(
            self.sentiments, key=lambda s: s.hawkish_score, reverse=True
        )
        return {
            "as_of_date": self.as_of_date,
            "data_source": self.data_source,
            "banks": [
                {
                    "name": s.bank.name,
                    "code": s.bank.code,
                    "currency": s.bank.currency,
                    "current_rate": round(s.current_rate, 2),
                    "hawkish_score": round(s.hawkish_score, 1),
                    "stance_label": s.stance_label,
                    "summary": s.summary,
                }
                for s in sorted_banks
            ],
            "top_divergence": {
                "hawkish_bank": self.hawkish_bank.bank.code,
                "hawkish_currency": self.hawkish_bank.bank.currency,
                "hawkish_score": round(self.hawkish_bank.hawkish_score, 1),
                "dovish_bank": self.dovish_bank.bank.code,
                "dovish_currency": self.dovish_bank.bank.currency,
                "dovish_score": round(self.dovish_bank.hawkish_score, 1),
                "delta": round(self.delta, 1),
                "signal": self.signal,
                "strength": self.strength,
            },
            "matrix_summary": self.matrix_summary,
        }


# ─────────────────────────────────────────────────────────────────────
# Central Bank Registry
# ─────────────────────────────────────────────────────────────────────

TRACKED_BANKS = [
    CentralBankProfile(name="Federal Reserve", code="FED", currency="USD"),
    CentralBankProfile(name="European Central Bank", code="ECB", currency="EUR"),
    CentralBankProfile(name="Bank of Japan", code="BOJ", currency="JPY"),
]


# ─────────────────────────────────────────────────────────────────────
# Mock Sentiment Provider (to be replaced by LLM pipeline)
# ─────────────────────────────────────────────────────────────────────

def get_mock_sentiments() -> list[BankSentiment]:
    """
    Return hardcoded sentiment scores for testing the architecture.

    These mock values reflect a plausible mid-2026 scenario:
    - Fed: Hawkish (holding rates high, inflation sticky)
    - ECB: Neutral-to-Dovish (cutting cycle underway)
    - BOJ: Ultra-Dovish (still near-zero rates, cautious normalisation)

    This function will be replaced by ``get_live_sentiments()`` once
    the LLM-based NLP pipeline is integrated.
    """
    bank_map = {b.code: b for b in TRACKED_BANKS}

    return [
        BankSentiment(
            bank=bank_map["FED"],
            current_rate=5.25,
            hawkish_score=8.0,
            summary=(
                "The Fed has maintained its benchmark rate at 5.25–5.50% since "
                "July 2023. Recent FOMC minutes emphasise 'higher for longer' "
                "with no rate cuts signalled until inflation returns to 2%. "
                "Chair Powell's language remains firmly restrictive."
            ),
        ),
        BankSentiment(
            bank=bank_map["ECB"],
            current_rate=3.75,
            hawkish_score=5.5,
            summary=(
                "The ECB cut rates by 25bps in June 2024 and has signalled "
                "a gradual easing path. However, services inflation remains "
                "elevated at 4.1%, keeping the Governing Council cautious. "
                "Stance is balanced between growth concerns and price stability."
            ),
        ),
        BankSentiment(
            bank=bank_map["BOJ"],
            current_rate=0.10,
            hawkish_score=2.0,
            summary=(
                "The BOJ ended its negative interest rate policy in March 2024 "
                "but remains the most accommodative major central bank. Governor "
                "Ueda has signalled extreme caution on further hikes. Yield Curve "
                "Control has been loosened but not abolished."
            ),
        ),
    ]


# ─────────────────────────────────────────────────────────────────────
# Core Divergence Logic
# ─────────────────────────────────────────────────────────────────────

def _classify_strength(delta: float) -> str:
    """Map the divergence delta to a signal strength label."""
    if delta >= 5.0:
        return "Strong"
    elif delta >= 3.0:
        return "Moderate"
    else:
        return "Weak"


def _build_signal(hawkish: BankSentiment, dovish: BankSentiment) -> str:
    """Generate the trade signal string from the divergence pair."""
    return (
        f"Top Divergence: Long {hawkish.bank.currency}/{dovish.bank.currency}"
    )


def _build_summary(
    sentiments: list[BankSentiment],
    hawkish: BankSentiment,
    dovish: BankSentiment,
    delta: float,
    strength: str,
) -> str:
    """Generate a human-readable narrative of the divergence landscape."""
    ranked = sorted(sentiments, key=lambda s: s.hawkish_score, reverse=True)
    ranking_str = ", ".join(
        f"{s.bank.code} ({s.hawkish_score:.1f} — {s.stance_label})"
        for s in ranked
    )

    return (
        f"Central Bank Hawkishness Ranking: {ranking_str}. "
        f"The widest policy divergence is between {hawkish.bank.name} "
        f"(score {hawkish.hawkish_score:.1f}) and {dovish.bank.name} "
        f"(score {dovish.hawkish_score:.1f}), a delta of {delta:.1f} points. "
        f"Signal strength: {strength}. "
        f"This divergence favours {hawkish.bank.currency} strength vs "
        f"{dovish.bank.currency} weakness."
    )


def compute_divergence(
    sentiments: list[BankSentiment] | None = None,
) -> DivergenceResult:
    """
    Compute the central bank divergence matrix and top trade signal.

    Parameters
    ----------
    sentiments : list[BankSentiment], optional
        Pre-scored bank sentiments. If None, uses mock data.

    Returns
    -------
    DivergenceResult
        Full divergence analysis including per-bank scores, the top
        divergence pair, trade signal, and narrative summary.

    Raises
    ------
    ValueError
        If fewer than 2 banks are provided.
    """
    # Determine data source
    if sentiments is None:
        sentiments = get_mock_sentiments()
        data_source = "mock"
    else:
        data_source = "nlp"

    if len(sentiments) < 2:
        raise ValueError("Need at least 2 central banks to compute divergence")

    # Find extremes
    most_hawkish = max(sentiments, key=lambda s: s.hawkish_score)
    most_dovish = min(sentiments, key=lambda s: s.hawkish_score)

    delta = most_hawkish.hawkish_score - most_dovish.hawkish_score
    strength = _classify_strength(delta)
    signal = _build_signal(most_hawkish, most_dovish)
    summary = _build_summary(sentiments, most_hawkish, most_dovish, delta, strength)

    result = DivergenceResult(
        sentiments=sentiments,
        hawkish_bank=most_hawkish,
        dovish_bank=most_dovish,
        delta=delta,
        signal=signal,
        strength=strength,
        as_of_date=str(date.today()),
        data_source=data_source,
        matrix_summary=summary,
    )

    logger.info(
        "CB Divergence: %s (delta=%.1f, strength=%s, source=%s)",
        signal,
        delta,
        strength,
        data_source,
    )
    return result
