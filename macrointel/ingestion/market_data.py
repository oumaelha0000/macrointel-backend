"""
Market data ingestion layer.

Pulls daily close data for VIX, DXY, and US 10-Year Treasury Yield
from yfinance.  All functions return cleaned pandas Series
indexed by date with no NaN gaps (forward-filled).
"""

from __future__ import annotations

import logging
from datetime import date, timedelta

import pandas as pd
import yfinance as yf

from macrointel.config import get_settings

logger = logging.getLogger(__name__)

# ── yfinance tickers ────────────────────────────────────────────────
TICKER_VIX = "^VIX"
TICKER_DXY = "DX-Y.NYB"
TICKER_US10Y = "^TNX"


def _download_ticker(ticker: str, start: str) -> pd.DataFrame:
    """
    Download data from yfinance with robust error handling.

    Handles the MultiIndex column format returned by yfinance ≥0.2.40,
    which uses ``(Price, Ticker)`` tuples as column names when downloading
    a single ticker.

    Parameters
    ----------
    ticker : str
        The yfinance ticker symbol (e.g. "^VIX").
    start : str
        Start date as ISO string (e.g. "2026-05-01").

    Returns
    -------
    pd.DataFrame
        DataFrame with flat column names: ["Open", "High", "Low", "Close", "Volume"].

    Raises
    ------
    ValueError
        If the download returns no data.
    """
    logger.info("Downloading %s from yfinance (since %s)…", ticker, start)
    try:
        df = yf.download(ticker, start=start, progress=False, auto_adjust=True)
    except Exception as e:
        logger.error("yfinance download FAILED for %s: %s: %s", ticker, type(e).__name__, e)
        raise ValueError(f"yfinance download failed for {ticker}: {e}") from e

    if df is None or df.empty:
        logger.error("yfinance returned EMPTY DataFrame for %s (start=%s)", ticker, start)
        raise ValueError(f"No data returned from yfinance for ticker '{ticker}'")

    # ── Flatten MultiIndex columns ───────────────────────────────────
    # yfinance ≥0.2.40 returns columns like ('Close', '^VIX').
    # We drop the ticker level to get flat names: 'Close', 'High', etc.
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.droplevel(1)  # drop the Ticker level
        logger.info("Flattened MultiIndex columns for %s → %s", ticker, df.columns.tolist())

    logger.info(
        "%s download OK: %d rows, columns=%s",
        ticker,
        len(df),
        df.columns.tolist(),
    )
    return df


def _clean_series(df: pd.DataFrame, name: str) -> pd.Series:
    """
    Extract the 'Close' column, drop NaNs, forward-fill small gaps,
    and return a named Series indexed by date.

    Parameters
    ----------
    df : pd.DataFrame
        Raw DataFrame from ``_download_ticker`` (must have a 'Close' column).
    name : str
        Name to assign to the resulting Series (e.g. "VIX").

    Returns
    -------
    pd.Series
        Clean daily close series.
    """
    if "Close" not in df.columns:
        available = df.columns.tolist()
        logger.error("%s: 'Close' column not found. Available columns: %s", name, available)
        raise ValueError(f"No 'Close' column in data for {name}. Got: {available}")

    series = df["Close"].copy()
    series.name = name

    # If it's still a DataFrame (shouldn't be after flattening, but safety check)
    if isinstance(series, pd.DataFrame):
        series = series.iloc[:, 0]

    # Ensure the index is a DatetimeIndex (date only, no tz)
    series.index = pd.to_datetime(series.index).normalize().tz_localize(None)
    series = series.sort_index()

    # Drop exact-duplicate dates (keep last)
    series = series[~series.index.duplicated(keep="last")]

    # Forward-fill gaps up to 5 business days (e.g. holidays)
    series = series.ffill(limit=5)

    # Drop any remaining NaNs at the start
    series = series.dropna()

    if len(series) == 0:
        logger.error("%s: series is empty after cleaning", name)
        raise ValueError(f"No valid data points for {name} after cleaning")

    logger.info(
        "%s: cleaned to %d data points (%s → %s)",
        name,
        len(series),
        series.index[0].date(),
        series.index[-1].date(),
    )
    return series


# ─────────────────────────────────────────────────────────────────────
# Public API
# ─────────────────────────────────────────────────────────────────────

def fetch_vix(lookback_days: int | None = None) -> pd.Series:
    """
    Fetch VIX daily close from yfinance (ticker: ^VIX).

    Parameters
    ----------
    lookback_days : int, optional
        Number of calendar days of history to pull.
        Defaults to ``settings.REGIME_LOOKBACK_DAYS``.

    Returns
    -------
    pd.Series
        Named "VIX", indexed by date.
    """
    settings = get_settings()
    lookback = lookback_days or settings.REGIME_LOOKBACK_DAYS
    start = str(date.today() - timedelta(days=lookback))

    df = _download_ticker(TICKER_VIX, start)
    return _clean_series(df, "VIX")


def fetch_dxy(lookback_days: int | None = None) -> pd.Series:
    """
    Fetch DXY (US Dollar Index) daily close from yfinance (ticker: DX-Y.NYB).

    Parameters
    ----------
    lookback_days : int, optional
        Number of calendar days of history to pull.

    Returns
    -------
    pd.Series
        Named "DXY", indexed by date.
    """
    settings = get_settings()
    lookback = lookback_days or settings.REGIME_LOOKBACK_DAYS
    start = str(date.today() - timedelta(days=lookback))

    df = _download_ticker(TICKER_DXY, start)
    return _clean_series(df, "DXY")


def fetch_us10y(lookback_days: int | None = None) -> pd.Series:
    """
    Fetch US 10-Year Treasury Yield from yfinance (ticker: ^TNX).

    Parameters
    ----------
    lookback_days : int, optional
        Number of calendar days of history to pull.

    Returns
    -------
    pd.Series
        Named "US10Y", indexed by date.
    """
    settings = get_settings()
    lookback = lookback_days or settings.REGIME_LOOKBACK_DAYS
    start = str(date.today() - timedelta(days=lookback))

    df = _download_ticker(TICKER_US10Y, start)
    return _clean_series(df, "US10Y")


def fetch_all_risk_indicators(
    lookback_days: int | None = None,
) -> pd.DataFrame:
    """
    Fetch VIX, DXY, and US10Y and merge into a single DataFrame.

    Each indicator is fetched independently. If any single fetch fails,
    the error is logged and re-raised with a clear message.

    Returns
    -------
    pd.DataFrame
        Columns: ["VIX", "DXY", "US10Y"], indexed by date.
        Rows are the intersection of all three series' dates.
    """
    errors: list[str] = []

    # ── Fetch each indicator ─────────────────────────────────────────
    vix = dxy = us10y = None

    try:
        vix = fetch_vix(lookback_days)
    except Exception as e:
        logger.error("FAILED to fetch VIX: %s", e)
        errors.append(f"VIX: {e}")

    try:
        dxy = fetch_dxy(lookback_days)
    except Exception as e:
        logger.error("FAILED to fetch DXY: %s", e)
        errors.append(f"DXY: {e}")

    try:
        us10y = fetch_us10y(lookback_days)
    except Exception as e:
        logger.error("FAILED to fetch US10Y: %s", e)
        errors.append(f"US10Y: {e}")

    # ── Report any failures ──────────────────────────────────────────
    if errors:
        error_msg = "Data ingestion errors:\n" + "\n".join(f"  • {e}" for e in errors)
        logger.error(error_msg)
        raise ValueError(error_msg)

    # ── Merge on common dates ────────────────────────────────────────
    df = pd.concat([vix, dxy, us10y], axis=1, join="inner")
    df = df.sort_index()

    if df.empty:
        raise ValueError("No overlapping dates after merging VIX, DXY, and US10Y")

    logger.info(
        "Merged risk indicators: %d rows (%s → %s)",
        len(df),
        df.index[0].date(),
        df.index[-1].date(),
    )
    return df
