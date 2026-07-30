"""
COT (Commitments of Traders) Scanner engine.

Analyses "Smart Money" (Non-Commercial / Institutional) positioning
versus "Dumb Money" (Non-Reportable / Retail) positioning to detect
extreme sentiment and potential reversals.

Alignment Logic
---------------
- **Smart Money Accumulation (Long Bias)**: Hedge Funds heavily Net Long
  AND Retail heavily Net Short. Historically bullish.
- **Smart Money Distribution (Short Bias)**: Hedge Funds heavily Net Short
  AND Retail heavily Net Long. Historically bearish.
- **Contrarian Alert**: Both groups on the same side but at extremes —
  signals potential crowding / reversal risk.
- **No Alignment**: No extreme positioning detected.

For the MVP, positioning data is provided by a mock function.
This will be replaced by CFTC flat-file parsing in a future iteration.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────────────────────────────
# Data Structures
# ─────────────────────────────────────────────────────────────────────

@dataclass(frozen=True)
class PositionBreakdown:
    """Raw positioning for one participant category."""

    long_contracts: int
    short_contracts: int

    @property
    def net_position(self) -> int:
        return self.long_contracts - self.short_contracts

    @property
    def bias(self) -> str:
        net = self.net_position
        if net > 0:
            return "Net Long"
        elif net < 0:
            return "Net Short"
        return "Flat"


@dataclass(frozen=True)
class AssetPositioning:
    """COT positioning for a single futures contract / asset."""

    asset: str           # e.g. "Gold"
    cftc_code: str       # e.g. "088691"
    smart_money: PositionBreakdown   # Non-Commercial
    retail: PositionBreakdown        # Non-Reportable


@dataclass(frozen=True)
class COTSignal:
    """Analysed COT signal for a single asset."""

    asset: str
    cftc_code: str
    smart_money: PositionBreakdown
    retail: PositionBreakdown
    alignment_signal: str
    signal_strength: str
    commentary: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "asset": self.asset,
            "cftc_code": self.cftc_code,
            "smart_money": {
                "long_contracts": self.smart_money.long_contracts,
                "short_contracts": self.smart_money.short_contracts,
                "net_position": self.smart_money.net_position,
                "bias": self.smart_money.bias,
            },
            "retail": {
                "long_contracts": self.retail.long_contracts,
                "short_contracts": self.retail.short_contracts,
                "net_position": self.retail.net_position,
                "bias": self.retail.bias,
            },
            "alignment_signal": self.alignment_signal,
            "signal_strength": self.signal_strength,
            "commentary": self.commentary,
        }


@dataclass(frozen=True)
class COTScanResult:
    """Complete output of the COT Scanner."""

    signals: list[COTSignal]
    top_signal: COTSignal | None
    report_date: str
    as_of_date: str
    data_source: str
    summary: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "as_of_date": self.as_of_date,
            "report_date": self.report_date,
            "data_source": self.data_source,
            "assets": [s.to_dict() for s in self.signals],
            "top_signal": self.top_signal.to_dict() if self.top_signal else None,
            "summary": self.summary,
        }


# ─────────────────────────────────────────────────────────────────────
# Signal Strength Thresholds
# ─────────────────────────────────────────────────────────────────────

# Net position thresholds to consider "extreme"
# These are absolute contract counts — in production they'd be replaced
# by z-score percentiles against historical ranges.
EXTREME_THRESHOLD = 30_000
MODERATE_THRESHOLD = 15_000


# ─────────────────────────────────────────────────────────────────────
# Mock Data Provider
# ─────────────────────────────────────────────────────────────────────

def get_mock_positioning() -> list[AssetPositioning]:
    """
    Return hardcoded COT positioning for testing the architecture.

    Mock scenario:
    - Gold: Hedge Funds extremely long, Retail short → Bullish alignment
    - USD Index: Hedge Funds extremely long, Retail short → Bullish alignment
    - S&P 500: Hedge Funds moderately short, Retail long → Bearish alignment
    - Crude Oil: Both sides moderate → No clear alignment

    These will be replaced by CFTC flat-file parsing in a future iteration.
    """
    return [
        AssetPositioning(
            asset="Gold",
            cftc_code="088691",
            smart_money=PositionBreakdown(long_contracts=285_000, short_contracts=52_000),
            retail=PositionBreakdown(long_contracts=35_000, short_contracts=78_000),
        ),
        AssetPositioning(
            asset="USD Index",
            cftc_code="098662",
            smart_money=PositionBreakdown(long_contracts=48_000, short_contracts=12_000),
            retail=PositionBreakdown(long_contracts=8_000, short_contracts=29_000),
        ),
        AssetPositioning(
            asset="S&P 500 E-Mini",
            cftc_code="13874A",
            smart_money=PositionBreakdown(long_contracts=120_000, short_contracts=195_000),
            retail=PositionBreakdown(long_contracts=92_000, short_contracts=41_000),
        ),
        AssetPositioning(
            asset="Crude Oil WTI",
            cftc_code="067651",
            smart_money=PositionBreakdown(long_contracts=310_000, short_contracts=295_000),
            retail=PositionBreakdown(long_contracts=45_000, short_contracts=52_000),
        ),
    ]


# ─────────────────────────────────────────────────────────────────────
# Core Analysis Logic
# ─────────────────────────────────────────────────────────────────────

def _classify_signal(
    smart: PositionBreakdown, retail: PositionBreakdown
) -> tuple[str, str, str]:
    """
    Classify the alignment signal between Smart Money and Retail.

    Returns
    -------
    tuple of (alignment_signal, signal_strength, commentary)
    """
    sm_net = smart.net_position
    rt_net = retail.net_position
    sm_abs = abs(sm_net)

    # ── Case 1: Smart Money Long + Retail Short → Accumulation ────
    if sm_net > 0 and rt_net < 0:
        if sm_abs >= EXTREME_THRESHOLD:
            return (
                "Smart Money Accumulation: Long Bias",
                "Strong",
                f"Institutions are heavily net long ({sm_net:+,} contracts) while "
                f"retail is net short ({rt_net:+,}). This divergence historically "
                f"precedes bullish moves. Smart money is accumulating.",
            )
        elif sm_abs >= MODERATE_THRESHOLD:
            return (
                "Smart Money Accumulation: Long Bias",
                "Moderate",
                f"Institutions are moderately net long ({sm_net:+,}) with retail "
                f"positioned short ({rt_net:+,}). Mild bullish alignment.",
            )
        else:
            return (
                "Smart Money Accumulation: Long Bias",
                "Weak",
                f"Slight institutional long bias ({sm_net:+,}) vs retail short "
                f"({rt_net:+,}). Signal is present but not extreme.",
            )

    # ── Case 2: Smart Money Short + Retail Long → Distribution ───
    if sm_net < 0 and rt_net > 0:
        if sm_abs >= EXTREME_THRESHOLD:
            return (
                "Smart Money Distribution: Short Bias",
                "Strong",
                f"Institutions are heavily net short ({sm_net:+,} contracts) while "
                f"retail is net long ({rt_net:+,}). This divergence historically "
                f"precedes bearish moves. Smart money is distributing.",
            )
        elif sm_abs >= MODERATE_THRESHOLD:
            return (
                "Smart Money Distribution: Short Bias",
                "Moderate",
                f"Institutions are moderately net short ({sm_net:+,}) with retail "
                f"positioned long ({rt_net:+,}). Mild bearish alignment.",
            )
        else:
            return (
                "Smart Money Distribution: Short Bias",
                "Weak",
                f"Slight institutional short bias ({sm_net:+,}) vs retail long "
                f"({rt_net:+,}). Signal is present but not extreme.",
            )

    # ── Case 3: Both same side at extremes → Crowding risk ────────
    if sm_abs >= EXTREME_THRESHOLD and abs(rt_net) >= MODERATE_THRESHOLD:
        if (sm_net > 0 and rt_net > 0) or (sm_net < 0 and rt_net < 0):
            side = "long" if sm_net > 0 else "short"
            return (
                "Contrarian Alert",
                "Moderate",
                f"Both institutions ({sm_net:+,}) and retail ({rt_net:+,}) are "
                f"positioned net {side}. Extreme crowding on one side increases "
                f"the risk of a sharp reversal.",
            )

    # ── Case 4: No clear signal ──────────────────────────────────
    return (
        "No Alignment",
        "Weak",
        f"No extreme positioning detected. Institutions at {sm_net:+,}, "
        f"retail at {rt_net:+,}. No actionable divergence.",
    )


def _build_summary(signals: list[COTSignal], top: COTSignal | None) -> str:
    """Generate a high-level narrative of the Smart Money landscape."""
    strong = [s for s in signals if s.signal_strength == "Strong"]
    moderate = [s for s in signals if s.signal_strength == "Moderate"]

    parts = [
        f"Scanned {len(signals)} major futures contracts. "
        f"Found {len(strong)} strong and {len(moderate)} moderate alignment signals."
    ]

    if top:
        parts.append(
            f"Top signal: {top.asset} — {top.alignment_signal} "
            f"(strength: {top.signal_strength})."
        )

    for s in strong:
        if s != top:
            parts.append(f"{s.asset}: {s.alignment_signal}.")

    return " ".join(parts)


# ─────────────────────────────────────────────────────────────────────
# Public API
# ─────────────────────────────────────────────────────────────────────

# Signal strength ordering for ranking
_STRENGTH_ORDER = {"Strong": 3, "Moderate": 2, "Weak": 1}


def scan_cot(
    positions: list[AssetPositioning] | None = None,
) -> COTScanResult:
    """
    Analyse COT positioning data and generate alignment signals.

    Parameters
    ----------
    positions : list[AssetPositioning], optional
        Pre-loaded positioning data. If None, uses mock data.

    Returns
    -------
    COTScanResult
        Full scan result with per-asset signals and top signal highlight.

    Raises
    ------
    ValueError
        If no positions are provided.
    """
    if positions is None:
        positions = get_mock_positioning()
        data_source = "mock"
    else:
        data_source = "cftc"

    if not positions:
        raise ValueError("At least one asset position is required")

    # Analyse each asset
    signals: list[COTSignal] = []
    for pos in positions:
        alignment, strength, commentary = _classify_signal(pos.smart_money, pos.retail)
        signals.append(COTSignal(
            asset=pos.asset,
            cftc_code=pos.cftc_code,
            smart_money=pos.smart_money,
            retail=pos.retail,
            alignment_signal=alignment,
            signal_strength=strength,
            commentary=commentary,
        ))

    # Find the top signal (strongest alignment, excluding "No Alignment")
    actionable = [s for s in signals if s.alignment_signal != "No Alignment"]
    top_signal = None
    if actionable:
        top_signal = max(actionable, key=lambda s: _STRENGTH_ORDER.get(s.signal_strength, 0))

    # COT reports are released Fridays for the prior Tuesday
    today = date.today()
    days_since_tuesday = (today.weekday() - 1) % 7
    report_date = str(today - timedelta(days=days_since_tuesday))

    summary = _build_summary(signals, top_signal)

    result = COTScanResult(
        signals=signals,
        top_signal=top_signal,
        report_date=report_date,
        as_of_date=str(today),
        data_source=data_source,
        summary=summary,
    )

    logger.info(
        "COT Scan: %d assets, %d actionable signals, top=%s (source=%s)",
        len(signals),
        len(actionable),
        top_signal.asset if top_signal else "None",
        data_source,
    )
    return result
