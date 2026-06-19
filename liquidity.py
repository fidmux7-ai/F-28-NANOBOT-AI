#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
================================================================================
LIQUIDITY.py — TJR Master Liquidity Analyzer (Institutional Grade Ultimate)
================================================================================
Toleo: 4.0 (Ultimate Master)
Mwandishi: TJR Team
Tarehe: 2025-03-15

MAELEZO YA JUMLA (Kiswahili):
    Moduli hii ni injini kamili ya uchambuzi wa ukwasi (liquidity) kwa kiwango
    cha taasisi za fedha. Inajumuisha nadharia zote za kisasa za SMT (Smart Money
    Techniques), ICT (Inner Circle Trader), na uchambuzi wa masoko ya kisasa.

    Vipengele vikuu:
        1. Volume Profile na POC (Point of Control)
        2. Liquidity Pools na Clusters
        3. Order Flow Shift Analysis (Institutional)
        4. Sweeps na Stop Runs Detection
        5. Internal vs External Liquidity Probes
        6. Absorption na Exhaustion Patterns
        7. VWAP na Standard Deviation Bands
        8. Session-based Liquidity Analysis
        9. Volatility Regime Classification
        10. Imbalance Zones (wick-based)
        11. Manipulation Detection
        12. Iceberg Orders na Spoofing
        13. Premium/Discount Bands
        14. Liquidity Gradient (kiwango cha ukwasi kwa maeneo)
        15. Multi-timeframe Liquidity Fusion
        16. Snapshot kamili kwa SIGNALS.py

GENERAL DESCRIPTION (English):
    This module provides an institutional-grade liquidity analysis engine for
    the TJR Smart Money trading system. It implements comprehensive heuristics
    for detecting liquidity behavior, order flow, and market structure from
    price and volume data.

USAGE (Matumizi):
    >>> from LIQUIDITY import LiquidityAnalyzer
    >>> analyzer = LiquidityAnalyzer(default_lookback=100, verbose=True)
    >>> snapshot = analyzer.get_liquidity_snapshot(df)
    >>> print(snapshot['order_flow_shift']['direction'])
    >>> print(snapshot['liquidity_score'])

REQUIREMENTS (Mahitaji):
    - pandas >= 1.3.0
    - numpy >= 1.20.0
    - Python >= 3.8

COLUMNS EXPECTED (Kolamu zinazohitajika):
    ['time', 'open', 'high', 'low', 'close', 'tick_volume', 'spread']

NOTE (Kumbuka):
    Msimbo huu unatumia heuristics (kanuni za kiutaalamu) ili kuchambua data.
    Matokeo hayapaswi kuchukuliwa kama ushauri wa kifedha. Tumia kwa hatari yako.
================================================================================
"""

from __future__ import annotations

# Uingizaji wa maktaba (imports)
import pandas as pd
import numpy as np
import logging
import math
import json
import warnings
from datetime import datetime, timedelta
from typing import Optional, Dict, Any, List, Tuple, Union, Callable

# Jaribu kuimport scipy kwa ajili ya kazi za hali ya juu
try:
    from scipy import stats as sp_stats
    from scipy.signal import argrelextrema, find_peaks
    SCIPY_AVAILABLE = True
except ImportError:
    SCIPY_AVAILABLE = False
    warnings.warn("scipy haipatikani; baadhi ya kazi zitatumia njia za polepole.", ImportWarning)

# ==============================================================================
# SANIDI ZA MSINGI (CONSTANTS)
# ==============================================================================

DEFAULT_LOOKBACK: int = 80
ATR_PERIOD: int = 14
VOLUME_BINS: int = 80
IMBALANCE_GRID: int = 50
MIN_DATA_BARS: int = 30

# ==============================================================================
# KAZI ZA MSAADA (UTILITY FUNCTIONS)
# ==============================================================================

def _ensure_length(df: pd.DataFrame, n: int, label: str = "") -> bool:
    """
    Hakikisha DataFrame ina angalau n safu.

    MAELEZO:
        Kazi hii inakagua kama DataFrame ina data ya kutosha. Kama haipo,
        inarudi False bila kusimamisha programu.

    PARAMETERS:
        df (pd.DataFrame): DataFrame ya kukagua
        n (int): Idadi ya chini ya safu inayohitajika
        label (str): Jina la kazi (kwa ajili ya debug messages)

    RETURNS:
        bool: True ikiwa ina angalau n safu, vinginevyo False
    """
    if df is None:
        return False
    if len(df) < n:
        if label:
            logger.debug("[%s] Data haitoshi: inahitaji %d, ina %d", label, n, len(df))
        return False
    return True


def _safe_div(a: float, b: float, default: float = 0.0) -> float:
    """
    Gawanya kwa usalama — epuka division by zero.

    PARAMETERS:
        a: Numerator
        b: Denominator
        default: Thamani ya kurudi ikiwa b ≈ 0

    RETURNS:
        float: a/b au default
    """
    if abs(b) < 1e-12:
        return default
    return float(a / b)


def _clip(value: float, low: float, high: float) -> float:
    """
    Punguza thamani kuwa kati ya low na high.

    PARAMETERS:
        value: Thamani ya kukata
        low: Kiwango cha chini
        high: Kiwango cha juu

    RETURNS:
        float: Thamani iliyokatwa
    """
    return float(max(low, min(high, value)))


def _sigmoid(x: float, k: float = 6.0) -> float:
    """
    Sigmoid function — inageuza thamani kuwa kati ya 0 na 1.

    NADHARIA:
        sigmoid(x) = 1 / (1 + e^(-kx))
        k kubwa = gradient mkali zaidi

    PARAMETERS:
        x: Thamani ya kuingiza
        k: Mteremko (steepness)

    RETURNS:
        float: Thamani kati ya 0 na 1
    """
    try:
        return 1.0 / (1.0 + math.exp(-k * x))
    except OverflowError:
        return 0.0 if x < 0 else 1.0


def _validate_columns(df: pd.DataFrame, required: List[str]) -> bool:
    """
    Hakikisha DataFrame ina kolamu zote zinazohitajika.

    PARAMETERS:
        df: DataFrame ya kukagua
        required: Orodha ya majina ya kolamu

    RETURNS:
        bool: True ikiwa zote zipo, vinginevyo False
    """
    if df is None:
        return False
    missing = [col for col in required if col not in df.columns]
    if missing:
        logger.warning("Kolamu zinazokosekana: %s", missing)
        return False
    return True


def normalize_df(df: pd.DataFrame) -> pd.DataFrame:
    """
    Rekebisha majina ya kolamu na aina za data.

    MAELEZO:
        Hubadilisha majina kama 'Open' -> 'open', 'Time' -> 'time', n.k.
        Pia inashughulikia kolamu ya wakati (time).

    PARAMETERS:
        df: DataFrame ya kusafisha

    RETURNS:
        pd.DataFrame: DataFrame iliyosafishwa
    """
    if df is None:
        return pd.DataFrame()
    df = df.copy()
    expected = ['time', 'open', 'high', 'low', 'close', 'tick_volume', 'spread']
    mapping = {}
    for exp in expected:
        for col in df.columns:
            if col.lower() == exp and col != exp:
                mapping[col] = exp
                break
    if mapping:
        df = df.rename(columns=mapping)
    # Rekebisha kolamu ya time
    if 'time' in df.columns:
        if not np.issubdtype(df['time'].dtype, np.datetime64):
            try:
                df['time'] = pd.to_datetime(df['time'])
            except Exception as e:
                logger.debug("Kosa la kubadilisha time: %s", e)
    # Hakikisha aina za namba
    for col in ['open', 'high', 'low', 'close']:
        if col in df.columns:
            try:
                df[col] = pd.to_numeric(df[col], errors='coerce')
            except Exception:
                pass
    return df


# ==============================================================================
# KAZI ZA HESABU ZA KINA (ADVANCED MATH)
# ==============================================================================

def _linear_regression_slope(y: np.ndarray) -> float:
    """
    Kokotoa mteremko wa regression ya mstari.

    NADHARIA:
        slope = (n*Σxy - Σx*Σy) / (n*Σx² - (Σx)²)

    PARAMETERS:
        y: Safu ya thamani

    RETURNS:
        float: Mteremko (slope)
    """
    n = len(y)
    if n < 2:
        return 0.0
    x = np.arange(n, dtype=float)
    denom = n * np.sum(x * x) - np.sum(x) ** 2
    if abs(denom) < 1e-9:
        return 0.0
    slope = (n * np.sum(x * y) - np.sum(x) * np.sum(y)) / denom
    return float(slope)


def _rolling_zscore(series: pd.Series, window: int) -> pd.Series:
    """
    Kokotoa z-score ya rolling.

    NADHARIA:
        z = (x - μ) / σ
        Inaonyesha kwa vitengo vya standard deviation kutoka wastani

    PARAMETERS:
        series: Mfululizo wa data
        window: Ukubwa wa dirisha

    RETURNS:
        pd.Series: Mfululizo wa z-scores
    """
    rolling_mean = series.rolling(window).mean()
    rolling_std = series.rolling(window).std()
    return (series - rolling_mean) / (rolling_std + 1e-9)


def _exponential_smoothing(data: np.ndarray, alpha: float = 0.3) -> np.ndarray:
    """
    Laini data kwa kutumia exponential smoothing.

    NADHARIA:
        s_t = α*x_t + (1-α)*s_{t-1}
        alpha kubwa = responsive zaidi kwa mabadiliko ya hivi karibuni

    PARAMETERS:
        data: Safu ya data
        alpha: Smoothing factor (0 < alpha < 1)

    RETURNS:
        np.ndarray: Data iliyolainishwa
    """
    if len(data) == 0:
        return data
    smoothed = np.zeros_like(data, dtype=float)
    smoothed[0] = data[0]
    for i in range(1, len(data)):
        smoothed[i] = alpha * data[i] + (1 - alpha) * smoothed[i - 1]
    return smoothed


def _percentile_rank(series: pd.Series, value: float) -> float:
    """
    Pata asilimia ya thamani katika mfululizo.

    PARAMETERS:
        series: Mfululizo wa data
        value: Thamani ya kupata asilimia yake

    RETURNS:
        float: Asilimia (0-100)
    """
    valid = series.dropna().values
    if len(valid) == 0:
        return 50.0
    rank = np.sum(valid <= value) / len(valid) * 100
    return float(rank)


def _detect_peaks_valleys(series: np.ndarray, prominence: float = 0.0) -> Tuple[List[int], List[int]]:
    """
    Tambua vilele (peaks) na mabonde (valleys) katika mfululizo.

    PARAMETERS:
        series: Safu ya data
        prominence: Umaarufu wa chini wa kilele

    RETURNS:
        (list ya peaks indices, list ya valleys indices)
    """
    if SCIPY_AVAILABLE:
        peaks, _ = find_peaks(series, prominence=prominence)
        valleys, _ = find_peaks(-series, prominence=prominence)
        return list(peaks), list(valleys)
    else:
        # Fallback: njia rahisi
        peaks = []
        valleys = []
        n = len(series)
        for i in range(1, n - 1):
            if series[i] > series[i-1] and series[i] > series[i+1]:
                peaks.append(i)
            if series[i] < series[i-1] and series[i] < series[i+1]:
                valleys.append(i)
        return peaks, valleys


# ==============================================================================
# SETUP YA LOGGER
# ==============================================================================

logger = logging.getLogger("TJR_LIQUIDITY")
if not logger.handlers:
    _handler = logging.StreamHandler()
    _formatter = logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")
    _handler.setFormatter(_formatter)
    logger.addHandler(_handler)
logger.setLevel(logging.INFO)


# ==============================================================================
# DARASA KUU: LIQUIDITYANALYZER
# ==============================================================================

class LiquidityAnalyzer:
    """
    ============================================================================
    LiquidityAnalyzer — Darasa kuu la uchambuzi wa ukwasi (Ultimate Master)
    ============================================================================

    DESCRIPTION (English):
        Institutional-grade liquidity analyzer implementing the full spectrum
        of Smart Money Techniques (SMT), ICT concepts, and modern market
        microstructure theory. This class provides stateless methods that
        operate on OHLCV DataFrames and return structured analysis results.

    MAELEZO (Kiswahili):
        Darasa la kina la kuchambua ukwasi kwa kiwango cha taasisi za fedha.
        Linatekeleza dhana zote za kisasa za SMT (Smart Money Techniques),
        ICT, na nadharia za muundo wa soko. Darasa hili linatoa njia zisizo na
        hali (stateless) zinazofanya kazi kwenye DataFrames za OHLCV na
        kurejesha matokeo yaliyopangwa vizuri.

    PARAMETERS (Vigezo):
        default_lookback (int):
            Kipindi cha default cha kuangalia (mishumaa). Default: 80
        atr_period (int):
            Kipindi cha ATR (Average True Range). Default: 14
        volume_bins (int):
            Idadi ya vipande vya bei kwa volume profile. Default: 80
        imbalance_grid (int):
            Idadi ya grid kwa imbalance zones. Default: 50
        verbose (bool):
            Ikiwa True, logi za kina zitaonyeshwa. Default: False

    EXAMPLE (Mfano wa Matumizi):
        >>> analyzer = LiquidityAnalyzer(default_lookback=100, verbose=True)
        >>> df = fetch_data('EURUSD', 'M5', 500)
        >>> snapshot = analyzer.get_liquidity_snapshot(df)
        >>> print(f"Score ya Ukwasi: {snapshot['liquidity_score']:.2f}")
        >>> print(f"Mwelekeo wa Order Flow: {snapshot['order_flow_shift']['direction']}")

    NOTES (Maelezo ya Ziada):
        - Kazi zote zinashughulikia makosa kwa njia ya log na kutoa thamani za
          default badala ya kusimamisha programu.
        - Darasa hili hahifadhi hali ya ndani — unaweza kutumia mfano mmoja
          kwa symbols na timeframes tofauti.
        - Kwa matokeo bora, toa data ya mishumaa angalau 150+.
    """

    def __init__(self,
                 default_lookback: int = DEFAULT_LOOKBACK,
                 atr_period: int = ATR_PERIOD,
                 volume_bins: int = VOLUME_BINS,
                 imbalance_grid: int = IMBALANCE_GRID,
                 verbose: bool = False):
        """
        Constructor ya LiquidityAnalyzer.

        PARAMETERS:
            default_lookback: Kipindi cha default (mishumaa)
            atr_period: Kipindi cha ATR
            volume_bins: Bins kwa volume profile
            imbalance_grid: Grid kwa imbalance zones
            verbose: Onyesha logi za kina
        """
        self.default_lookback = default_lookback
        self.atr_period = atr_period
        self.volume_bins = volume_bins
        self.imbalance_grid = imbalance_grid
        self.verbose = verbose
        if verbose:
            logger.setLevel(logging.DEBUG)
            logger.debug(
                "LiquidityAnalyzer imeanzishwa: lookback=%d, atr=%d, bins=%d",
                default_lookback, atr_period, volume_bins
            )

    # ==========================================================================
    # SEHEMU 1: VIASHIRIA VYA MSINGI (CORE INDICATORS)
    # ==========================================================================

    def compute_atr(self, df: pd.DataFrame, period: Optional[int] = None) -> float:
        """
        ============================================================================
        compute_atr — Average True Range (Kipimo cha Tete la Bei)
        ============================================================================

        DESCRIPTION:
            Computes the Average True Range (ATR), a measure of market volatility.
            Uses the standard Wilder ATR formula based on True Range.

        MAELEZO:
            Inakokotoa ATR — kipimo cha tete la bei. ATR inatuambia kwa wastani
            bei inasogea kiasi gani katika kipindi kimoja.

        THEORY (Nadharia):
            True Range (TR) = max(high-low, |high-prev_close|, |low-prev_close|)
            ATR = Exponential Moving Average ya TR kwa 'period' vipindi
            ATR kubwa = soko la tete zaidi
            ATR ndogo = soko la utulivu

        PARAMETERS:
            df: DataFrame yenye kolamu 'high', 'low', 'close'
            period: Kipindi cha ATR. Default: self.atr_period

        RETURNS:
            float: Thamani ya ATR

        EXAMPLE:
            >>> atr = analyzer.compute_atr(df, period=14)
            >>> print(f"ATR ya sasa: {atr:.5f}")
        """
        if period is None:
            period = self.atr_period
        if not _ensure_length(df, period + 2, "compute_atr"):
            return float((df['high'] - df['low']).mean()) if len(df) > 0 else 0.0
        try:
            high = df['high']
            low = df['low']
            close = df['close']
            tr = pd.concat([
                high - low,
                (high - close.shift()).abs(),
                (low - close.shift()).abs()
            ], axis=1).max(axis=1)
            return float(tr.rolling(period, min_periods=1).mean().iloc[-1])
        except Exception as e:
            logger.error("Kosa kwenye compute_atr: %s", e)
            return float((df['high'] - df['low']).mean())

    def compute_atr_series(self, df: pd.DataFrame, period: Optional[int] = None) -> pd.Series:
        """
        Kokotoa mfululizo kamili wa ATR (si thamani moja tu).

        PARAMETERS:
            df: DataFrame
            period: Kipindi cha ATR

        RETURNS:
            pd.Series: Mfululizo wa ATR
        """
        if period is None:
            period = self.atr_period
        if not _ensure_length(df, period + 2, "compute_atr_series"):
            return pd.Series(dtype=float)
        try:
            high = df['high']
            low = df['low']
            close = df['close']
            tr = pd.concat([
                high - low,
                (high - close.shift()).abs(),
                (low - close.shift()).abs()
            ], axis=1).max(axis=1)
            return tr.rolling(period, min_periods=1).mean()
        except Exception as e:
            logger.error("Kosa kwenye compute_atr_series: %s", e)
            return pd.Series(dtype=float)

    def compute_rsi(self, df: pd.DataFrame, period: int = 14) -> float:
        """
        ============================================================================
        compute_rsi — Relative Strength Index (Nguvu ya Mwelekeo)
        ============================================================================

        DESCRIPTION:
            Calculates RSI momentum oscillator using standard Wilder method.

        MAELEZO:
            Inakokotoa RSI — kiashiria cha kasi ya mabadiliko ya bei.
            RSI > 70 = bei ghali sana (overbought)
            RSI < 30 = bei nafuu sana (oversold)

        THEORY:
            RSI = 100 - 100/(1 + RS)
            RS = wastani wa mwendo wa juu / wastani wa mwendo wa chini

        PARAMETERS:
            df: DataFrame yenye kolamu 'close'
            period: Kipindi cha kuhesabu (default 14)

        RETURNS:
            float: Thamani ya RSI (0-100)
        """
        if not _ensure_length(df, period + 2, "compute_rsi"):
            return 50.0
        try:
            delta = df['close'].diff()
            gain = delta.clip(lower=0).rolling(period, min_periods=1).mean()
            loss = (-delta).clip(lower=0).rolling(period, min_periods=1).mean()
            last_gain = float(gain.iloc[-1])
            last_loss = float(loss.iloc[-1])
            if last_loss < 1e-12:
                return 100.0 if last_gain > 0 else 50.0
            rs = last_gain / last_loss
            return float(100.0 - (100.0 / (1.0 + rs)))
        except Exception as e:
            logger.error("Kosa kwenye compute_rsi: %s", e)
            return 50.0

    def compute_vwap(self, df: pd.DataFrame, session_reset: bool = True) -> Dict[str, Any]:
        """
        ============================================================================
        compute_vwap — Volume Weighted Average Price na Bands
        ============================================================================

        DESCRIPTION:
            Computes VWAP (Volume Weighted Average Price) with standard deviation
            bands (+1SD, +2SD, +3SD, -1SD, -2SD, -3SD).

        MAELEZO:
            Inakokotoa VWAP — bei ya wastani iliyopimwa kwa volume. Hii ni mstari
            muhimu sana ambao taasisi zinautumia. Bei juu ya VWAP = bulls wana nguvu;
            chini ya VWAP = bears wana nguvu.

        THEORY:
            VWAP = Σ(typical_price * volume) / Σ(volume)
            typical_price = (high + low + close) / 3
            Bands = VWAP ± n * std_dev ya typical_price

        PARAMETERS:
            df: DataFrame
            session_reset: Ikiwa True, anza upya kila siku

        RETURNS:
            dict: vwap, upper_bands, lower_bands, std

        EXAMPLE:
            >>> vwap_data = analyzer.compute_vwap(df)
            >>> print(f"VWAP: {vwap_data['vwap']:.5f}")
        """
        result = {
            'vwap': None,
            'upper_1sd': None,
            'upper_2sd': None,
            'upper_3sd': None,
            'lower_1sd': None,
            'lower_2sd': None,
            'lower_3sd': None,
            'std': None,
            'price_relative_to_vwap': 'ABOVE',
        }
        if not _ensure_length(df, 10, "compute_vwap"):
            return result
        if 'tick_volume' not in df.columns:
            return result
        try:
            df_vwap = df.copy()
            df_vwap['typical'] = (df_vwap['high'] + df_vwap['low'] + df_vwap['close']) / 3.0
            if session_reset and 'time' in df_vwap.columns:
                try:
                    df_vwap['date'] = pd.to_datetime(df_vwap['time']).dt.date
                    # Chagua siku ya mwisho tu
                    last_date = df_vwap['date'].iloc[-1]
                    df_session = df_vwap[df_vwap['date'] == last_date].copy()
                    if len(df_session) < 3:
                        df_session = df_vwap.copy()
                except Exception:
                    df_session = df_vwap.copy()
            else:
                df_session = df_vwap.copy()
            vol = df_session['tick_volume'].values.astype(float)
            tp = df_session['typical'].values.astype(float)
            cum_vp = np.cumsum(tp * vol)
            cum_v = np.cumsum(vol)
            vwap_series = cum_vp / (cum_v + 1e-9)
            vwap = float(vwap_series[-1])
            # Standard deviation
            variance_series = np.cumsum(vol * (tp - vwap_series) ** 2) / (cum_v + 1e-9)
            std = float(np.sqrt(variance_series[-1]))
            last_price = float(df['close'].iloc[-1])
            result.update({
                'vwap': vwap,
                'upper_1sd': vwap + 1 * std,
                'upper_2sd': vwap + 2 * std,
                'upper_3sd': vwap + 3 * std,
                'lower_1sd': vwap - 1 * std,
                'lower_2sd': vwap - 2 * std,
                'lower_3sd': vwap - 3 * std,
                'std': std,
                'price_relative_to_vwap': 'ABOVE' if last_price > vwap else 'BELOW',
            })
            return result
        except Exception as e:
            logger.error("Kosa kwenye compute_vwap: %s", e)
            return result

    def compute_cvd(self, df: pd.DataFrame, lookback: Optional[int] = None) -> Dict[str, Any]:
        """
        ============================================================================
        compute_cvd — Cumulative Volume Delta (CVD)
        ============================================================================

        DESCRIPTION:
            Computes Cumulative Volume Delta (CVD) — the running sum of buy
            minus sell volume. CVD rising = buying pressure; falling = selling.

        MAELEZO:
            Inakokotoa CVD — jumla inayoendelea ya volume ya ununuzi minus uuzaji.
            CVD inayopanda = shinikizo la ununuzi; inayoshuka = shinikizo la uuzaji.

        THEORY:
            Delta per bar = buy_volume - sell_volume
            Approximation: ikiwa close > open, buy dominant; kinyume chake sell
            CVD = Σ(delta)

        PARAMETERS:
            df: DataFrame
            lookback: Kipindi cha kuangalia

        RETURNS:
            dict: cvd_current, cvd_trend, divergence
        """
        if lookback is None:
            lookback = self.default_lookback
        result = {'cvd_current': 0.0, 'cvd_trend': 'FLAT', 'divergence': False, 'cvd_series': []}
        if not _ensure_length(df, 20, "compute_cvd") or 'tick_volume' not in df.columns:
            return result
        try:
            window = df.iloc[-lookback:].copy()
            # Approximation ya buy/sell volume
            price_change = window['close'] - window['open']
            window['delta'] = np.where(price_change > 0, window['tick_volume'],
                              np.where(price_change < 0, -window['tick_volume'], 0.0))
            cvd = window['delta'].cumsum()
            cvd_current = float(cvd.iloc[-1])
            # Mwelekeo wa CVD
            if len(cvd) >= 5:
                slope = _linear_regression_slope(cvd.values[-5:])
                if slope > 0.1:
                    cvd_trend = 'RISING'
                elif slope < -0.1:
                    cvd_trend = 'FALLING'
                else:
                    cvd_trend = 'FLAT'
            else:
                cvd_trend = 'FLAT'
            # Divergence: bei inashuka lakini CVD inapanda (au kinyume)
            price_trend = float(window['close'].iloc[-1] - window['close'].iloc[-5])
            divergence = False
            if cvd_current > 0 and price_trend < 0:
                divergence = True  # Bullish divergence
            elif cvd_current < 0 and price_trend > 0:
                divergence = True  # Bearish divergence
            result.update({
                'cvd_current': cvd_current,
                'cvd_trend': cvd_trend,
                'divergence': divergence,
                'cvd_series': cvd.values.tolist()[-20:],
            })
            return result
        except Exception as e:
            logger.error("Kosa kwenye compute_cvd: %s", e)
            return result

    # ==========================================================================
    # SEHEMU 2: VOLUME PROFILE NA POC
    # ==========================================================================

    def compute_volume_profile(self, df: pd.DataFrame,
                               bins: Optional[int] = None,
                               lookback: Optional[int] = None) -> Dict[str, Any]:
        """
        ============================================================================
        compute_volume_profile — Volume Profile na POC/Value Area
        ============================================================================

        DESCRIPTION:
            Computes a complete volume profile including POC, Value Area High,
            Value Area Low, High Volume Nodes (HVN), and Low Volume Nodes (LVN).
            This is a fundamental institutional tool.

        MAELEZO:
            Inaunda profaili kamili ya volume ikijumuisha:
            - POC (Point of Control): bei yenye volume kubwa zaidi
            - Value Area High/Low: maeneo ya 70% ya volume
            - HVN (High Volume Nodes): maeneo yenye volume zaidi ya wastani
            - LVN (Low Volume Nodes): maeneo yenye volume ndogo (gaps za ukwasi)
            - Top zones: bins 6 zenye volume kubwa zaidi

        THEORY:
            Taasisi mara nyingi zinaingiza na kutoka kwenye masoko kwenye maeneo
            yenye volume kubwa (HVN). Bei mara nyingi inarudi kwenye POC baada
            ya kusogea mbali nazo. LVN ni "gaps za ukwasi" ambapo bei inasogea
            haraka zaidi.

        PARAMETERS:
            df: DataFrame
            bins: Idadi ya vipande vya bei (default self.volume_bins)
            lookback: Kipindi cha kuangalia (default self.default_lookback)

        RETURNS:
            dict yenye:
                - 'poc': float (Point of Control price)
                - 'value_area_low': float
                - 'value_area_high': float
                - 'top_zones': List[dict]
                - 'hvn': List[dict] (High Volume Nodes)
                - 'lvn': List[dict] (Low Volume Nodes)
                - 'edges': List[float]
                - 'volumes': List[float]
                - 'poc_strength': float (volume za poc / jumla)

        EXAMPLE:
            >>> vp = analyzer.compute_volume_profile(df, bins=50)
            >>> print(f"POC: {vp['poc']:.2f}")
            >>> print(f"VA: {vp['value_area_low']:.2f} - {vp['value_area_high']:.2f}")
        """
        if bins is None:
            bins = self.volume_bins
        if lookback is None:
            lookback = self.default_lookback
        empty = {
            'poc': None, 'value_area_low': None, 'value_area_high': None,
            'top_zones': [], 'hvn': [], 'lvn': [], 'edges': [], 'volumes': [],
            'poc_strength': 0.0
        }
        if not _ensure_length(df, lookback + 2, "compute_volume_profile"):
            return empty
        try:
            window = df.iloc[-(lookback + 1):-1].copy()
            h = float(window['high'].max())
            l = float(window['low'].min())
            if h <= l:
                return empty
            # Tumia numpy histogram kwa kasi
            prices = window['close'].values.astype(float)
            vols = window.get('tick_volume', pd.Series(np.ones(len(window)))).values.astype(float)
            hist, edges = np.histogram(prices, bins=bins, range=(l, h), weights=vols)
            total_vol = hist.sum()
            if total_vol <= 0:
                return empty
            # POC — bin yenye volume kubwa zaidi
            poc_idx = int(np.argmax(hist))
            poc_price = float((edges[poc_idx] + edges[poc_idx + 1]) / 2)
            # Value Area (70% ya volume) — anza na POC, ongeza bins za karibu
            target = total_vol * 0.70
            cum = 0.0
            va_bins = [poc_idx]
            left, right = poc_idx - 1, poc_idx + 1
            while cum < target:
                cum = sum(hist[i] for i in va_bins)
                if cum >= target:
                    break
                can_left = hist[left] if left >= 0 else 0
                can_right = hist[right] if right < bins else 0
                if can_left >= can_right and left >= 0:
                    va_bins.append(left)
                    left -= 1
                elif can_right > 0 and right < bins:
                    va_bins.append(right)
                    right += 1
                else:
                    break
            va_bins_sorted = sorted(va_bins)
            va_low = float(edges[va_bins_sorted[0]])
            va_high = float(edges[va_bins_sorted[-1] + 1])
            # HVN na LVN
            mean_vol = hist.mean()
            std_vol = hist.std()
            hvn = []
            lvn = []
            for i in range(len(hist)):
                p_low = float(edges[i])
                p_high = float(edges[i + 1])
                v = float(hist[i])
                if v > mean_vol + std_vol:
                    hvn.append({'price_low': p_low, 'price_high': p_high, 'volume': v})
                elif v < mean_vol * 0.5:
                    lvn.append({'price_low': p_low, 'price_high': p_high, 'volume': v})
            # Top zones (bins 6 za juu)
            top_idx = np.argsort(hist)[-6:][::-1]
            top_zones = [{
                'price_low': float(edges[i]),
                'price_high': float(edges[i + 1]),
                'volume': float(hist[i])
            } for i in top_idx]
            poc_strength = float(hist[poc_idx] / total_vol)
            return {
                'poc': poc_price,
                'value_area_low': va_low,
                'value_area_high': va_high,
                'top_zones': top_zones,
                'hvn': hvn,
                'lvn': lvn,
                'edges': edges.tolist(),
                'volumes': hist.tolist(),
                'poc_strength': poc_strength
            }
        except Exception as e:
            logger.error("Kosa kwenye compute_volume_profile: %s", e)
            return empty

    def detect_poc_magnetism(self, df: pd.DataFrame, poc: Optional[float] = None) -> Dict[str, Any]:
        """
        ============================================================================
        detect_poc_magnetism — Mvuto wa POC (Point of Control)
        ============================================================================

        DESCRIPTION:
            Analyzes whether price is being 'magnetized' toward the POC.
            When price is far from POC with low volume, it often reverts.

        MAELEZO:
            Inachambua kama bei inavutiwa kuelekea POC. Wakati bei iko mbali
            na POC kwa volume ndogo, mara nyingi inarudi.

        PARAMETERS:
            df: DataFrame
            poc: POC iliyohesabiwa mapema (optional)

        RETURNS:
            dict: distance_from_poc, magnetism_strength, direction
        """
        result = {'distance_from_poc': 0.0, 'magnetism_strength': 0.0, 'direction': 'NONE'}
        if not _ensure_length(df, 30, "detect_poc_magnetism"):
            return result
        try:
            if poc is None:
                vp = self.compute_volume_profile(df)
                poc = vp.get('poc')
            if poc is None:
                return result
            last_price = float(df['close'].iloc[-1])
            atr = self.compute_atr(df)
            distance = abs(last_price - poc)
            atr_units = _safe_div(distance, atr)
            # Nguvu ya mvuto: kubwa zaidi distance = magnetism zaidi
            magnetism = _clip(atr_units / 3.0, 0.0, 1.0)
            direction = 'DOWN_TO_POC' if last_price > poc else 'UP_TO_POC'
            result.update({
                'distance_from_poc': float(distance),
                'magnetism_strength': float(magnetism),
                'direction': direction,
                'poc': float(poc),
                'atr_units': float(atr_units)
            })
            return result
        except Exception as e:
            logger.error("Kosa kwenye detect_poc_magnetism: %s", e)
            return result

    # ==========================================================================
    # SEHEMU 3: IMBALANCE ZONES
    # ==========================================================================

    def detect_imbalance_zones(self, df: pd.DataFrame,
                               lookback: Optional[int] = None,
                               grid_bins: Optional[int] = None) -> List[Dict[str, Any]]:
        """
        ============================================================================
        detect_imbalance_zones — Maeneo ya Usawa (Imbalance Zones)
        ============================================================================

        DESCRIPTION:
            Identifies price zones with significant buying/selling imbalance,
            indicated by long wicks relative to candle bodies. These zones often
            attract price back for 'rebalancing'.

        MAELEZO:
            Inatambua maeneo ambapo kuna kutokuwa sawa kwa ununuzi na uuzaji,
            inayoonyeshwa na utepe mrefu ukilinganisha na mwili wa mshumaa.
            Maeneo haya mara nyingi huvutia bei kurudi 'kurekebisha'.

        THEORY (Nadharia):
            Imbalance = wick_length - body_length
            Wakati imbalance ni kubwa katika eneo moja, inamaanisha nguvu moja
            ilishinda haraka sana bila kukubaliana kwa bei. Hii inaunda "deni"
            la bei ambalo mara nyingi linalipwa baadaye.

        PARAMETERS:
            df: DataFrame
            lookback: Kipindi cha kuangalia
            grid_bins: Idadi ya grid kwa uchambuzi

        RETURNS:
            List[dict]: Orodha ya maeneo ya imbalance yaliyopangwa kwa nguvu
        """
        if lookback is None:
            lookback = self.default_lookback
        if grid_bins is None:
            grid_bins = self.imbalance_grid
        if not _ensure_length(df, lookback + 2, "detect_imbalance_zones"):
            return []
        try:
            window = df.iloc[-(lookback + 1):-1].copy()
            h = float(window['high'].max())
            l = float(window['low'].min())
            if h <= l:
                return []
            bins = np.linspace(l, h, grid_bins + 1)
            # Kokotoa sifa za kila mshumaa
            window = window.copy()
            window['body'] = (window['close'] - window['open']).abs()
            window['total_range'] = window['high'] - window['low']
            window['wick'] = window['total_range'] - window['body']
            window['imbalance'] = (window['wick'] - window['body']).clip(lower=0)
            window['mid'] = (window['high'] + window['low']) / 2.0
            window['bin_idx'] = np.digitize(window['mid'].values, bins) - 1
            window['bin_idx'] = window['bin_idx'].clip(0, grid_bins - 1)
            # Group by bin
            grouped = window.groupby('bin_idx').agg(
                visits=('total_range', 'count'),
                imbalance_score=('imbalance', 'sum'),
                avg_body=('body', 'mean'),
                avg_wick=('wick', 'mean'),
                volume=('tick_volume', 'sum') if 'tick_volume' in window.columns else ('total_range', 'count')
            ).reset_index()
            zones = []
            for _, row in grouped.iterrows():
                if row['visits'] <= 2 and row['imbalance_score'] > 0:
                    bi = int(row['bin_idx'])
                    if bi >= len(bins) - 1:
                        continue
                    zones.append({
                        'price_low': float(bins[bi]),
                        'price_high': float(bins[bi + 1]),
                        'visits': int(row['visits']),
                        'imbalance_score': float(row['imbalance_score']),
                        'avg_wick_body_ratio': float(_safe_div(row['avg_wick'], row['avg_body'] + 1e-9)),
                    })
            zones.sort(key=lambda z: z['imbalance_score'], reverse=True)
            return zones
        except Exception as e:
            logger.error("Kosa kwenye detect_imbalance_zones: %s", e)
            return []

    # ==========================================================================
    # SEHEMU 4: SHINIKIZO LA UKWASI (LIQUIDITY PRESSURE)
    # ==========================================================================

    def detect_liquidity_pressure(self, df: pd.DataFrame,
                                  lookback: Optional[int] = None) -> Dict[str, Any]:
        """
        ============================================================================
        detect_liquidity_pressure — Shinikizo la Ukwasi (Buy/Sell Dominance)
        ============================================================================

        DESCRIPTION:
            Estimates directional liquidity pressure by comparing buying volume
            (candles where close > open) with selling volume (close < open).
            Returns a normalized pressure score from -1 (pure sell) to +1 (pure buy).

        MAELEZO:
            Inakadiria shinikizo la ukwasi kwa kulinganisha volume ya ununuzi
            (mishumaa inayofunga juu) na uuzaji (inayofunga chini). Inarudi
            alama ya shinikizo kutoka -1 (uuzaji kamili) hadi +1 (ununuzi kamili).

        THEORY:
            Pressure = (buy_vol - sell_vol) / (buy_vol + sell_vol)
            Pressure > 0.25: ununuzi unashinda kwa kiasi kikubwa
            Pressure < -0.25: uuzaji unashinda kwa kiasi kikubwa

        PARAMETERS:
            df: DataFrame
            lookback: Kipindi cha kuangalia

        RETURNS:
            dict: pressure (-1 hadi +1), buy_volume, sell_volume, dominant_side

        EXAMPLE:
            >>> press = analyzer.detect_liquidity_pressure(df)
            >>> print(f"Shinikizo: {press['pressure']:.3f}")
        """
        if lookback is None:
            lookback = self.default_lookback
        default = {'pressure': 0.0, 'buy_volume': 0.0, 'sell_volume': 0.0,
                   'dominant_side': 'NEUTRAL', 'pressure_zscore': 0.0}
        if not _ensure_length(df, lookback + 2, "detect_liquidity_pressure"):
            return default
        if 'tick_volume' not in df.columns:
            return default
        try:
            window = df.iloc[-(lookback + 1):-1].copy()
            price_change = window['close'] - window['open']
            window['buy_vol'] = np.where(price_change > 0, window['tick_volume'].values, 0.0)
            window['sell_vol'] = np.where(price_change < 0, window['tick_volume'].values, 0.0)
            buy_vol = float(window['buy_vol'].sum())
            sell_vol = float(window['sell_vol'].sum())
            total = buy_vol + sell_vol
            if total < 1e-9:
                return default
            pressure = (buy_vol - sell_vol) / total
            # Z-score ya pressure kwa kipindi kifupi
            if len(window) >= 10:
                buy_roll = window['buy_vol'].rolling(5).sum()
                sell_roll = window['sell_vol'].rolling(5).sum()
                total_roll = buy_roll + sell_roll
                press_roll = (buy_roll - sell_roll) / (total_roll + 1e-9)
                press_z = float(_rolling_zscore(press_roll, 10).iloc[-1])
            else:
                press_z = 0.0
            if pressure > 0.25:
                dominant = 'BUY'
            elif pressure < -0.25:
                dominant = 'SELL'
            else:
                dominant = 'NEUTRAL'
            return {
                'pressure': float(pressure),
                'buy_volume': buy_vol,
                'sell_volume': sell_vol,
                'dominant_side': dominant,
                'pressure_zscore': press_z,
                'buy_pct': float(buy_vol / total * 100),
                'sell_pct': float(sell_vol / total * 100),
            }
        except Exception as e:
            logger.error("Kosa kwenye detect_liquidity_pressure: %s", e)
            return default

    # ==========================================================================
    # SEHEMU 5: KUFAGIA UKWASI (SWEEPS) NA STOP RUNS
    # ==========================================================================

    def detect_sweeps(self, df: pd.DataFrame,
                      lookback: Optional[int] = None,
                      wick_threshold: float = 0.5) -> Dict[str, Any]:
        """
        ============================================================================
        detect_sweeps — Kufagia Ukwasi (Liquidity Sweeps)
        ============================================================================

        DESCRIPTION:
            Detects liquidity sweeps — when price breaks above swing highs or
            below swing lows with a long wick (exceeding the level then closing
            back inside). This is a core ICT/SMT concept showing institutional
            activity.

        MAELEZO:
            Inatambua kufagia ukwasi — wakati bei inavunja viwango vya juu au
            chini vya swing kwa utepe mrefu kisha inafunga ndani. Hii ni dhana
            ya msingi ya ICT/SMT inayoonyesha shughuli za taasisi.

        THEORY:
            Sweeps = taasisi inafagia stop loss za wafanyabiashara wadogo.
            Kama bei inafanya sweep ya lows, taasisi ilikuwa ikinunua kwa bei
            ndogo (kuwinda stops za wauzaji).
            Kama bei inafanya sweep ya highs, taasisi ilikuwa ikiuza kwa bei
            juu (kuwinda stops za wanunuzi).

        PARAMETERS:
            df: DataFrame
            lookback: Kipindi cha kutafuta swing points
            wick_threshold: Urefu wa chini wa wick kwa sweep (x ATR)

        RETURNS:
            dict: 'BUY' (bullish sweep spotted), 'SELL' (bearish), 'details'

        EXAMPLE:
            >>> sweeps = analyzer.detect_sweeps(df)
            >>> if sweeps['BUY']:
            ...     print("Bullish sweep - taasisi ilinunua!")
        """
        if lookback is None:
            lookback = self.default_lookback
        result = {'BUY': False, 'SELL': False, 'details': [], 'sweep_count': 0}
        if not _ensure_length(df, lookback + 5, "detect_sweeps"):
            return result
        try:
            window = df.iloc[-(lookback + 1):-1].copy()
            swing_highs_idx, swing_lows_idx = self._find_swings(window, left=3, right=3)
            atr = self.compute_atr(df)
            last = df.iloc[-1]
            for idx in swing_highs_idx:
                if idx >= len(window):
                    continue
                swing_h = float(window.iloc[idx]['high'])
                if last['high'] > swing_h:
                    wick_up = float(last['high'] - max(last['close'], last['open']))
                    if wick_up > wick_threshold * atr:
                        result['SELL'] = True
                        result['details'].append({
                            'type': 'SELL_SWEEP',
                            'swept_level': swing_h,
                            'wick_size': wick_up,
                            'wick_atr_ratio': _safe_div(wick_up, atr),
                            'idx': int(idx)
                        })
            for idx in swing_lows_idx:
                if idx >= len(window):
                    continue
                swing_l = float(window.iloc[idx]['low'])
                if last['low'] < swing_l:
                    wick_down = float(min(last['close'], last['open']) - last['low'])
                    if wick_down > wick_threshold * atr:
                        result['BUY'] = True
                        result['details'].append({
                            'type': 'BUY_SWEEP',
                            'swept_level': swing_l,
                            'wick_size': wick_down,
                            'wick_atr_ratio': _safe_div(wick_down, atr),
                            'idx': int(idx)
                        })
            result['sweep_count'] = len(result['details'])
            return result
        except Exception as e:
            logger.error("Kosa kwenye detect_sweeps: %s", e)
            return result

    def _find_swings(self, df: pd.DataFrame, left: int = 3, right: int = 3) -> Tuple[List[int], List[int]]:
        """
        Mbinu ya ndani ya kutafuta swing highs na lows.

        PARAMETERS:
            df: DataFrame
            left: Mishumaa ya kushoto kwa swing detection
            right: Mishumaa ya kulia kwa swing detection

        RETURNS:
            (swing_highs_indices, swing_lows_indices)
        """
        if not _ensure_length(df, left + right + 1, "_find_swings"):
            return [], []
        highs = df['high'].values.astype(float)
        lows = df['low'].values.astype(float)
        n = len(df)
        if SCIPY_AVAILABLE:
            order = max(left, right)
            sh = list(argrelextrema(highs, np.greater, order=order)[0])
            sl = list(argrelextrema(lows, np.less, order=order)[0])
            sh = [i for i in sh if left <= i < n - right]
            sl = [i for i in sl if left <= i < n - right]
            return sh, sl
        else:
            sh, sl = [], []
            for i in range(left, n - right):
                if all(highs[i] >= highs[j] for j in range(i - left, i + right + 1)):
                    sh.append(i)
                if all(lows[i] <= lows[j] for j in range(i - left, i + right + 1)):
                    sl.append(i)
            return sh, sl

    def detect_stop_runs(self, df: pd.DataFrame,
                         lookback: int = 20,
                         volume_mult: float = 1.5) -> Dict[str, Any]:
        """
        ============================================================================
        detect_stop_runs — Kuwinda Stop Loss (Stop Runs)
        ============================================================================

        DESCRIPTION:
            Identifies stop run events — sudden price spikes through a level
            with high volume, stopping out retail traders, then quickly reversing.

        MAELEZO:
            Inatambua matukio ya kuwinda stop loss — mwendo wa ghafla wa bei
            kupitia kiwango kwa volume kubwa, kisha kurudi haraka.

        THEORY:
            Taasisi mara nyingi zinasababisha stop runs ili kupata likwidi ya
            kutosha kwa ajili ya amri zao kubwa. Baada ya kuwinda stops,
            bei inarudi kwenye mwelekeo wa kweli.

        PARAMETERS:
            df: DataFrame
            lookback: Kipindi cha kuangalia wastani wa volume
            volume_mult: Volume lazima iwe > wastani x hii

        RETURNS:
            dict: bullish_stop_run, bearish_stop_run, na maelezo
        """
        result = {
            'bullish_stop_run': False,
            'bearish_stop_run': False,
            'details': []
        }
        if not _ensure_length(df, lookback + 5, "detect_stop_runs"):
            return result
        if 'tick_volume' not in df.columns:
            return result
        try:
            window = df.iloc[-lookback - 1:-1].copy()
            avg_vol = float(window['tick_volume'].mean())
            last = df.iloc[-1]
            prev = df.iloc[-2]
            # Bullish stop run: bei inashuka kwa nguvu kisha inapanda juu (wick chini)
            wick_down = float(min(last['close'], last['open']) - last['low'])
            wick_up = float(last['high'] - max(last['close'], last['open']))
            atr = self.compute_atr(df)
            if (last['low'] < prev['low'] * 0.998 and
                    last['close'] > last['open'] and
                    wick_down > 0.3 * atr and
                    float(last['tick_volume']) > avg_vol * volume_mult):
                result['bullish_stop_run'] = True
                result['details'].append({
                    'type': 'BULLISH',
                    'stop_level': float(last['low']),
                    'recovery': float(last['close']),
                    'wick_size': wick_down,
                    'volume': float(last['tick_volume']),
                    'vol_ratio': _safe_div(float(last['tick_volume']), avg_vol)
                })
            # Bearish stop run: bei inapanda kwa nguvu kisha inashuka chini
            if (last['high'] > prev['high'] * 1.002 and
                    last['close'] < last['open'] and
                    wick_up > 0.3 * atr and
                    float(last['tick_volume']) > avg_vol * volume_mult):
                result['bearish_stop_run'] = True
                result['details'].append({
                    'type': 'BEARISH',
                    'stop_level': float(last['high']),
                    'recovery': float(last['close']),
                    'wick_size': wick_up,
                    'volume': float(last['tick_volume']),
                    'vol_ratio': _safe_div(float(last['tick_volume']), avg_vol)
                })
            return result
        except Exception as e:
            logger.error("Kosa kwenye detect_stop_runs: %s", e)
            return result

    def detect_external_sweep_confirmation(self, df: pd.DataFrame,
                                           lookback: int = 50) -> Dict[str, Any]:
        """
        ============================================================================
        detect_external_sweep_confirmation — Uthibitisho wa Sweep ya Nje
        ============================================================================

        DESCRIPTION:
            Checks if a recent external liquidity sweep has been followed by
            displacement (strong move away), which confirms institutional activity.

        MAELEZO:
            Inakagua kama sweep ya ukwasi wa nje imefuatiwa na mwendo mkali
            (displacement) ambao unathibitisha shughuli za taasisi.

        PARAMETERS:
            df: DataFrame
            lookback: Kipindi cha kutafuta sweps

        RETURNS:
            dict: confirmed, direction, displacement_strength
        """
        result = {'confirmed': False, 'direction': 'NONE', 'displacement_strength': 0.0}
        if not _ensure_length(df, lookback + 5, "external_sweep_confirmation"):
            return result
        try:
            sweep = self.detect_sweeps(df, lookback=lookback)
            if not sweep['BUY'] and not sweep['SELL']:
                return result
            # Angalia mwendo baada ya sweep
            atr = self.compute_atr(df)
            last = df.iloc[-1]
            prev3 = df.iloc[-4:-1]
            recent_move = abs(float(last['close']) - float(prev3['close'].iloc[0]))
            displacement = _safe_div(recent_move, atr)
            if displacement > 0.5:
                direction = 'UP' if sweep['BUY'] else 'DOWN'
                result.update({
                    'confirmed': True,
                    'direction': direction,
                    'displacement_strength': float(displacement),
                    'sweep_type': 'BUY' if sweep['BUY'] else 'SELL'
                })
            return result
        except Exception as e:
            logger.error("Kosa kwenye external_sweep_confirmation: %s", e)
            return result

    # ==========================================================================
    # SEHEMU 6: ORDER FLOW SHIFT YA KINA
    # ==========================================================================

    def detect_order_flow_shift(self, df: pd.DataFrame, lookback: int = 20) -> Dict[str, Any]:
        """
        ============================================================================
        detect_order_flow_shift — Mabadiliko ya Mtiririko wa Amri (Institutional)
        ============================================================================

        DESCRIPTION:
            Advanced order flow shift detection analyzing:
            1. Volume Delta: change in buy/sell balance
            2. Absorption: high volume but limited price movement
            3. Exhaustion: declining volume on continued price move
            4. Displacement: strong move with aligned volume

        MAELEZO:
            Inatambua mabadiliko ya kina ya mtiririko wa amri kwa kuchambua:
            1. Volume Delta: mabadiliko ya usawa wa ununuzi/uuzaji
            2. Absorption: volume kubwa lakini mwendo mdogo wa bei
            3. Exhaustion: volume inayopungua kwenye mwendo unaoendelea
            4. Displacement: mwendo mkali na volume inayolingana

        THEORY (Nadharia ya Kina):
            Absorption: Taasisi inanyonya ukwasi wa wadogo bila kusogeza bei
                       sana. Hii inaashiria ukusanyaji/usambazaji wa siri.
            Exhaustion: Volume inapungua wakati mwelekeo unaendelea — ishara
                       ya udhaifu wa mwelekeo.
            Displacement: Mwendo mkali wa bei na volume kubwa — ishara ya
                         nguvu ya mwelekeo mpya.

        PARAMETERS:
            df: DataFrame
            lookback: Kipindi cha kuhesabu shift

        RETURNS:
            dict yenye fields zote za uchambuzi
        """
        default = {
            'direction': 'NONE', 'strength': 0.0, 'valid': False,
            'absorption': False, 'exhaustion': False, 'displacement': False,
            'displacement_strength': 0.0, 'delta_change': 0.0,
            'volume_trend': 'stable', 'curr_delta': 0.0, 'prev_delta': 0.0,
            'shift': False, 'from': 'NONE', 'to': 'NONE',
        }
        if not _ensure_length(df, lookback * 2 + 5, "detect_order_flow_shift"):
            return default
        if 'tick_volume' not in df.columns:
            return default
        try:
            window = df.iloc[-(lookback * 2):].copy()
            pc = window['close'].diff()
            window['buy_vol'] = np.where(pc > 0, window['tick_volume'].values, 0.0)
            window['sell_vol'] = np.where(pc < 0, window['tick_volume'].values, 0.0)
            curr = window.iloc[-lookback:]
            prev = window.iloc[-2 * lookback:-lookback]
            curr_buy = float(curr['buy_vol'].sum())
            curr_sell = float(curr['sell_vol'].sum())
            prev_buy = float(prev['buy_vol'].sum())
            prev_sell = float(prev['sell_vol'].sum())
            curr_delta = curr_buy - curr_sell
            prev_delta = prev_buy - prev_sell
            delta_change = curr_delta - prev_delta
            # Displacement strength
            price_change = abs(float(curr['close'].iloc[-1]) - float(curr['close'].iloc[0]))
            price_vol_range = max(float(curr['high'].max() - curr['low'].min()), 1e-9)
            atr = self.compute_atr(df)
            displacement_strength = float(_safe_div(price_change, atr))
            # Absorption: volume kubwa lakini range ndogo
            vol_curr_avg = float(curr['tick_volume'].mean())
            vol_prev_avg = float(prev['tick_volume'].mean())
            price_range_curr = float(curr['high'].max() - curr['low'].min())
            price_range_prev = max(float(prev['high'].max() - prev['low'].min()), 1e-9)
            absorption = (vol_curr_avg > vol_prev_avg * 1.5) and (price_range_curr < price_range_prev * 0.8)
            # Exhaustion: volume inapungua lakini bei inaendelea
            exhaustion = (vol_curr_avg < vol_prev_avg * 0.7) and (abs(curr_delta) > abs(prev_delta) * 0.5)
            # Volume trend
            vol_5 = window['tick_volume'].values[-5:]
            vol_slope = _linear_regression_slope(vol_5.astype(float))
            if vol_slope > 0.5:
                volume_trend = 'rising'
            elif vol_slope < -0.5:
                volume_trend = 'falling'
            else:
                volume_trend = 'stable'
            # Mwelekeo wa shift
            direction = 'NONE'
            from_side = 'NONE'
            to_side = 'NONE'
            if prev_delta < 0 and curr_delta > 0:
                direction = 'BULLISH'
                from_side = 'SELL'
                to_side = 'BUY'
            elif prev_delta > 0 and curr_delta < 0:
                direction = 'BEARISH'
                from_side = 'BUY'
                to_side = 'SELL'
            # Hesabu nguvu
            total_curr_vol = float(curr['tick_volume'].sum()) + 1e-9
            strength = abs(curr_delta) / total_curr_vol
            if absorption:
                strength += 0.3
            if displacement_strength > 0.5:
                strength += displacement_strength * 0.3
            if exhaustion:
                strength += 0.2
            strength = min(float(strength), 2.0)
            displacement = displacement_strength > 1.0
            shift_occurred = direction != 'NONE'
            return {
                'direction': direction,
                'strength': round(strength, 3),
                'valid': shift_occurred,
                'shift': shift_occurred,
                'from': from_side,
                'to': to_side,
                'absorption': bool(absorption),
                'exhaustion': bool(exhaustion),
                'displacement': bool(displacement),
                'displacement_strength': round(displacement_strength, 3),
                'delta_change': float(delta_change),
                'curr_delta': float(curr_delta),
                'prev_delta': float(prev_delta),
                'volume_trend': volume_trend,
            }
        except Exception as e:
            logger.error("Kosa kwenye detect_order_flow_shift: %s", e)
            return default

    def detect_absorption(self, df: pd.DataFrame, window: int = 10) -> Dict[str, Any]:
        """
        ============================================================================
        detect_absorption — Kunyonya Ukwasi (Absorption Analysis)
        ============================================================================

        DESCRIPTION:
            Deep analysis of absorption events — when institutional orders
            absorb retail orders without significant price movement.

        MAELEZO:
            Uchambuzi wa kina wa matukio ya kunyonya — wakati amri za taasisi
            zinanyonya amri za wadogo bila mwendo mkubwa wa bei.

        PARAMETERS:
            df: DataFrame
            window: Dirisha la kuangalia

        RETURNS:
            dict: absorption_detected, side, strength, bars_of_absorption
        """
        result = {
            'absorption_detected': False,
            'side': 'NONE',
            'strength': 0.0,
            'bars_of_absorption': 0
        }
        if not _ensure_length(df, window + 5, "detect_absorption") or 'tick_volume' not in df.columns:
            return result
        try:
            sub = df.iloc[-window:].copy()
            avg_vol = float(sub['tick_volume'].mean())
            atr = self.compute_atr(df)
            high_vol_bars = sub[sub['tick_volume'] > avg_vol * 1.5]
            if len(high_vol_bars) < 2:
                return result
            # Angalia kama bei haikuhamia sana licha ya volume kubwa
            vol_bar_range = float(high_vol_bars['high'].max() - high_vol_bars['low'].min())
            if vol_bar_range < atr * 0.5:
                # Absorption imetokea
                result['absorption_detected'] = True
                result['bars_of_absorption'] = len(high_vol_bars)
                # Upande wa absorption
                pc_sum = float((high_vol_bars['close'] - high_vol_bars['open']).sum())
                result['side'] = 'BUY' if pc_sum > 0 else 'SELL'
                result['strength'] = float(_safe_div(len(high_vol_bars), window))
            return result
        except Exception as e:
            logger.error("Kosa kwenye detect_absorption: %s", e)
            return result

    # ==========================================================================
    # SEHEMU 7: UKANDA WA TETE (VOLATILITY REGIME)
    # ==========================================================================

    def volatility_regime(self, df: pd.DataFrame,
                          lookback: Optional[int] = None) -> str:
        """
        ============================================================================
        volatility_regime — Ukanda wa Tete (Volatility Classification)
        ============================================================================

        DESCRIPTION:
            Classifies market volatility state as 'LOW', 'NORMAL', or 'HIGH'
            by comparing current ATR percentile against historical ATR.

        MAELEZO:
            Inagawanya hali ya tete la soko kama 'LOW', 'NORMAL', au 'HIGH'
            kwa kulinganisha ATR ya sasa na ATR ya kihistoria.

        THEORY:
            ATR ratio = ATR_current / ATR_historical_average
            < 0.7 = LOW (soko linatafuta mwelekeo, trading ranges ndogo)
            0.7-1.3 = NORMAL (tete la kawaida)
            > 1.3 = HIGH (habari/matukio makubwa, spreads kubwa)

        PARAMETERS:
            df: DataFrame
            lookback: Kipindi cha kihistoria

        RETURNS:
            str: 'LOW', 'NORMAL', au 'HIGH'
        """
        if lookback is None:
            lookback = self.default_lookback
        if not _ensure_length(df, lookback * 2, "volatility_regime"):
            return 'NORMAL'
        try:
            atr_short = self.compute_atr(df, self.atr_period)
            atr_series = self.compute_atr_series(df, self.atr_period)
            atr_long = float(atr_series.rolling(lookback, min_periods=lookback // 2).mean().iloc[-1])
            if atr_long < 1e-12:
                return 'NORMAL'
            ratio = _safe_div(atr_short, atr_long)
            if ratio < 0.70:
                return 'LOW'
            elif ratio < 1.30:
                return 'NORMAL'
            else:
                return 'HIGH'
        except Exception as e:
            logger.error("Kosa kwenye volatility_regime: %s", e)
            return 'NORMAL'

    def compute_volatility_percentile(self, df: pd.DataFrame, period: int = 20) -> float:
        """
        Kokotoa asilimia ya tete la sasa ikilinganishwa na historia.

        PARAMETERS:
            df: DataFrame
            period: Kipindi cha ATR

        RETURNS:
            float: Asilimia (0-100)
        """
        if not _ensure_length(df, period * 3, "compute_volatility_percentile"):
            return 50.0
        try:
            atr_series = self.compute_atr_series(df, period).dropna()
            current_atr = float(atr_series.iloc[-1])
            return float(_percentile_rank(atr_series.iloc[:-1], current_atr))
        except Exception:
            return 50.0

    # ==========================================================================
    # SEHEMU 8: UCHUNGUZI WA NDANI NA NJE (PROBES)
    # ==========================================================================

    def detect_internal_external_probes(self, df: pd.DataFrame,
                                        lookback: Optional[int] = None) -> Dict[str, Any]:
        """
        ============================================================================
        detect_internal_external_probes — Uchunguzi wa Ukwasi wa Ndani na Nje
        ============================================================================

        DESCRIPTION:
            Determines whether price is probing internal liquidity (within the
            established range) or external liquidity (beyond previous swing points).

        MAELEZO:
            Inatambua kama bei inachunguza ukwasi wa ndani (ndani ya range iliyowekwa)
            au nje (nje ya swing points za awali).

        THEORY:
            Internal liquidity: maeneo kama FVGs, OBs, BPRs ndani ya range
            External liquidity: swing highs na lows, equal highs/lows
            Taasisi mara nyingi hufagia external kwanza kisha kurudi ndani

        PARAMETERS:
            df: DataFrame
            lookback: Kipindi cha kuangalia

        RETURNS:
            dict: internal, external, probe_direction, details
        """
        if lookback is None:
            lookback = self.default_lookback
        result = {
            'internal': False, 'external': False,
            'probe_direction': 'NONE', 'details': {},
            'internal_zone': None, 'external_level': None
        }
        if not _ensure_length(df, lookback + 5, "detect_internal_external_probes"):
            return result
        try:
            window = df.iloc[-(lookback + 1):-1]
            recent = df.iloc[-5:]
            range_high = float(window['high'].max())
            range_low = float(window['low'].min())
            range_mid = (range_high + range_low) / 2
            recent_high = float(recent['high'].max())
            recent_low = float(recent['low'].min())
            atr = self.compute_atr(df)
            tolerance = atr * 0.1
            # External probes
            if recent_high >= range_high - tolerance:
                result['external'] = True
                result['probe_direction'] = 'UP'
                result['external_level'] = range_high
                result['details']['type'] = 'BEARISH_EXTERNAL'
            if recent_low <= range_low + tolerance:
                result['external'] = True
                result['probe_direction'] = 'DOWN'
                result['external_level'] = range_low
                result['details']['type'] = 'BULLISH_EXTERNAL'
            # Internal probes (cerca del mid o equilibrium)
            last_close = float(df['close'].iloc[-1])
            if not result['external']:
                if abs(last_close - range_mid) < atr:
                    result['internal'] = True
                    result['internal_zone'] = range_mid
                    result['probe_direction'] = 'UP' if last_close > range_mid else 'DOWN'
            result['details'].update({
                'range_high': range_high,
                'range_low': range_low,
                'range_mid': range_mid,
            })
            return result
        except Exception as e:
            logger.error("Kosa kwenye detect_internal_external_probes: %s", e)
            return result

    # ==========================================================================
    # SEHEMU 9: LIQUIDITY CLUSTERS
    # ==========================================================================

    def detect_liquidity_clusters(self, df: pd.DataFrame,
                                   lookback: Optional[int] = None,
                                   bins: int = 50,
                                   min_cluster_volume: float = 0.08) -> List[Dict[str, Any]]:
        """
        ============================================================================
        detect_liquidity_clusters — Makundi ya Ukwasi (Liquidity Clusters)
        ============================================================================

        DESCRIPTION:
            Identifies price zones where significant liquidity is concentrated,
            creating 'clusters'. These are areas where institutional orders
            likely rest and where price tends to return.

        MAELEZO:
            Inatambua maeneo ya bei ambapo ukwasi mkubwa umekusanyika,
            ukiunda 'makundi'. Hizi ni maeneo ambako amri za taasisi zinapumzika
            na bei huwa inayarudi.

        THEORY:
            Clusters huundwa pale wafanyabiashara wakubwa haweka amri zao.
            Volume kubwa katika eneo fulani = liquidity cluster.
            Support clusters (chini) = wanunuzi wanasubiri
            Resistance clusters (juu) = wauzaji wanasubiri

        PARAMETERS:
            df: DataFrame
            lookback: Kipindi cha kuangalia
            bins: Idadi ya vipande vya bei
            min_cluster_volume: Volume ya chini ya cluster (% ya jumla)

        RETURNS:
            List[dict]: Orodha ya clusters zilizopangwa kwa nguvu
        """
        if lookback is None:
            lookback = self.default_lookback
        if not _ensure_length(df, lookback + 2, "detect_liquidity_clusters"):
            return []
        try:
            window = df.iloc[-(lookback + 1):-1].copy()
            h = float(window['high'].max())
            l = float(window['low'].min())
            if h <= l:
                return []
            prices = window['close'].values.astype(float)
            vols = window['tick_volume'].values.astype(float) if 'tick_volume' in window.columns else np.ones(len(window))
            hist, edges = np.histogram(prices, bins=bins, range=(l, h), weights=vols)
            total_vol = hist.sum()
            if total_vol <= 0:
                return []
            threshold = total_vol * min_cluster_volume
            clusters = []
            in_cluster = False
            start_idx = 0
            cluster_vol = 0.0
            for i, v in enumerate(hist):
                if v >= threshold and not in_cluster:
                    in_cluster = True
                    start_idx = i
                    cluster_vol = v
                elif v >= threshold and in_cluster:
                    cluster_vol += v
                elif v < threshold and in_cluster:
                    in_cluster = False
                    p_low = float(edges[start_idx])
                    p_high = float(edges[i])
                    mask = (window['close'] >= p_low) & (window['close'] <= p_high)
                    touches = int(mask.sum())
                    mid_price = (p_low + p_high) / 2
                    range_mid = (h + l) / 2
                    ctype = 'resistance' if mid_price > range_mid else 'support'
                    clusters.append({
                        'price_low': p_low,
                        'price_high': p_high,
                        'volume': float(cluster_vol),
                        'strength': float(cluster_vol / total_vol),
                        'touches': touches,
                        'type': ctype,
                        'mid_price': mid_price,
                    })
                    cluster_vol = 0.0
            clusters.sort(key=lambda x: x['volume'], reverse=True)
            return clusters
        except Exception as e:
            logger.error("Kosa kwenye detect_liquidity_clusters: %s", e)
            return []

    def detect_equal_highs_lows(self, df: pd.DataFrame,
                                lookback: int = 50,
                                tolerance_pct: float = 0.001) -> Dict[str, Any]:
        """
        ============================================================================
        detect_equal_highs_lows — Viwango Sawa (Equal Highs/Lows)
        ============================================================================

        DESCRIPTION:
            Identifies equal highs and equal lows — multiple swing points at
            approximately the same price level, representing clustered stop
            orders and strong liquidity zones.

        MAELEZO:
            Inatambua viwango sawa (equal highs/lows) — swing points nyingi
            kwenye bei karibu karibu, zinazowakilisha amri nyingi za stop na
            maeneo mazuri ya ukwasi.

        PARAMETERS:
            df: DataFrame
            lookback: Kipindi cha kutafuta
            tolerance_pct: Asilimia ya uvumilivu (% ya bei)

        RETURNS:
            dict: equal_highs, equal_lows na viwango vyao
        """
        result = {'equal_highs': [], 'equal_lows': [], 'has_equal_high': False, 'has_equal_low': False}
        if not _ensure_length(df, lookback + 5, "detect_equal_highs_lows"):
            return result
        try:
            window = df.iloc[-(lookback + 1):-1]
            sh_idx, sl_idx = self._find_swings(window, left=3, right=3)
            # Equal highs
            sh_prices = [float(window.iloc[i]['high']) for i in sh_idx]
            eq_highs = []
            for i in range(len(sh_prices)):
                cluster_group = [sh_prices[i]]
                for j in range(i + 1, len(sh_prices)):
                    if abs(sh_prices[i] - sh_prices[j]) / (sh_prices[i] + 1e-9) < tolerance_pct:
                        cluster_group.append(sh_prices[j])
                if len(cluster_group) >= 2:
                    eq_highs.append({
                        'price': float(np.mean(cluster_group)),
                        'count': len(cluster_group),
                        'strength': len(cluster_group) * 0.5
                    })
            # Equal lows
            sl_prices = [float(window.iloc[i]['low']) for i in sl_idx]
            eq_lows = []
            for i in range(len(sl_prices)):
                cluster_group = [sl_prices[i]]
                for j in range(i + 1, len(sl_prices)):
                    if abs(sl_prices[i] - sl_prices[j]) / (sl_prices[i] + 1e-9) < tolerance_pct:
                        cluster_group.append(sl_prices[j])
                if len(cluster_group) >= 2:
                    eq_lows.append({
                        'price': float(np.mean(cluster_group)),
                        'count': len(cluster_group),
                        'strength': len(cluster_group) * 0.5
                    })
            # Kuzuia nakala
            seen_highs = set()
            unique_eq_highs = []
            for eh in eq_highs:
                key = round(eh['price'], 5)
                if key not in seen_highs:
                    seen_highs.add(key)
                    unique_eq_highs.append(eh)
            seen_lows = set()
            unique_eq_lows = []
            for el in eq_lows:
                key = round(el['price'], 5)
                if key not in seen_lows:
                    seen_lows.add(key)
                    unique_eq_lows.append(el)
            result['equal_highs'] = sorted(unique_eq_highs, key=lambda x: x['strength'], reverse=True)
            result['equal_lows'] = sorted(unique_eq_lows, key=lambda x: x['strength'], reverse=True)
            result['has_equal_high'] = len(unique_eq_highs) > 0
            result['has_equal_low'] = len(unique_eq_lows) > 0
            return result
        except Exception as e:
            logger.error("Kosa kwenye detect_equal_highs_lows: %s", e)
            return result

    # ==========================================================================
    # SEHEMU 10: ICEBERG ORDERS NA SPOOFING
    # ==========================================================================

    def detect_iceberg_orders(self, df: pd.DataFrame,
                              window: int = 20,
                              volume_spike_threshold: float = 2.0) -> List[Dict[str, Any]]:
        """
        ============================================================================
        detect_iceberg_orders — Amri za Iceberg (Hidden Large Orders)
        ============================================================================

        DESCRIPTION:
            Attempts to detect iceberg orders by identifying repeated volume
            spikes at similar price levels without significant price movement.
            True iceberg detection requires order book data, but this provides
            a price/volume proxy.

        MAELEZO:
            Inajaribu kutambua amri za iceberg kwa kutambua mwendo wa volume
            mara kwa mara kwenye viwango sawa vya bei. Iceberg ni amri kubwa
            zilizogawanywa sehemu ndogo ndogo ili kuficha ukubwa wao.

        PARAMETERS:
            df: DataFrame
            window: Dirisha la kuangalia
            volume_spike_threshold: Kizidishi cha volume

        RETURNS:
            List[dict]: Orodha ya matukio ya iceberg
        """
        if not _ensure_length(df, window * 2, "detect_iceberg_orders") or 'tick_volume' not in df.columns:
            return []
        try:
            sub = df.iloc[-window * 2:].copy()
            vol_ma = sub['tick_volume'].rolling(window, min_periods=1).mean()
            sub['vol_ratio'] = sub['tick_volume'] / (vol_ma + 1e-9)
            spikes = sub[sub['vol_ratio'] > volume_spike_threshold].copy()
            if len(spikes) < 2:
                return []
            # Tafuta makundi ya spikes kwenye bei karibu
            results = []
            range_h = float(sub['high'].max())
            range_l = float(sub['low'].min())
            price_range = range_h - range_l
            if price_range < 1e-9:
                return []
            try:
                price_groups = spikes.groupby(pd.cut(spikes['close'], bins=20))
                for name, group in price_groups:
                    if len(group) >= 3:
                        results.append({
                            'price_range': str(name),
                            'count': int(len(group)),
                            'avg_volume': float(group['tick_volume'].mean()),
                            'price_level': float(group['close'].mean()),
                            'max_vol_ratio': float(group['vol_ratio'].max()),
                            'confidence': min(1.0, len(group) / 5.0)
                        })
            except Exception:
                pass
            return sorted(results, key=lambda x: x['confidence'], reverse=True)
        except Exception as e:
            logger.error("Kosa kwenye detect_iceberg_orders: %s", e)
            return []

    def detect_spoofing(self, df: pd.DataFrame, lookback: int = 30) -> List[Dict[str, Any]]:
        """
        ============================================================================
        detect_spoofing — Dalili za Spoofing (Order Manipulation)
        ============================================================================

        DESCRIPTION:
            Identifies potential spoofing patterns — sudden price moves with
            high volume that immediately reverse, suggesting fake orders.

        MAELEZO:
            Inatambua dalili za spoofing — mwendo wa ghafla wa bei kwa volume
            kubwa unaorudi haraka, ukiashiria amri bandia.

        PARAMETERS:
            df: DataFrame
            lookback: Kipindi cha kuangalia

        RETURNS:
            List[dict]: Orodha ya matukio ya spoofing
        """
        results = []
        if not _ensure_length(df, lookback + 5, "detect_spoofing"):
            return results
        try:
            window = df.iloc[-lookback - 1:-1].copy().reset_index(drop=True)
            total_range = float(window['high'].max() - window['low'].min())
            if total_range < 1e-9:
                return results
            avg_vol = float(window['tick_volume'].mean()) if 'tick_volume' in window.columns else 1.0
            for i in range(1, len(window) - 1):
                curr = window.iloc[i]
                prev = window.iloc[i - 1]
                nxt = window.iloc[i + 1]
                move_size = abs(float(curr['close']) - float(prev['close']))
                if move_size < 0.3 * total_range:
                    continue
                reverse_size = abs(float(nxt['close']) - float(curr['close']))
                if reverse_size > 0.6 * move_size:
                    vol_ratio = _safe_div(float(curr.get('tick_volume', avg_vol)), avg_vol)
                    if vol_ratio > 1.5:
                        results.append({
                            'index': i,
                            'price': float(curr['close']),
                            'move_size': float(move_size),
                            'reverse_size': float(reverse_size),
                            'reversal_ratio': float(_safe_div(reverse_size, move_size)),
                            'volume_ratio': float(vol_ratio),
                        })
            return results
        except Exception as e:
            logger.error("Kosa kwenye detect_spoofing: %s", e)
            return results

    # ==========================================================================
    # SEHEMU 11: SESSION-BASED LIQUIDITY
    # ==========================================================================

    def detect_session_highs_lows(self, df: pd.DataFrame) -> Dict[str, Any]:
        """
        ============================================================================
        detect_session_highs_lows — Viwango vya Juu na Chini vya Vikao
        ============================================================================

        DESCRIPTION:
            Identifies the highs and lows of the current and previous trading
            sessions (Asian, London, NY). These levels are critical liquidity
            targets for institutional players.

        MAELEZO:
            Inatambua viwango vya juu na chini vya vikao vya biashara (Asian,
            London, NY). Viwango hivi ni muhimu sana kwa taasisi za fedha.

        THEORY:
            Asian session high/low = ukwasi wa kwanza wa siku
            London sweeps Asian H/L mara nyingi
            NY often sweeps London H/L au kuendelea na mwelekeo wake

        PARAMETERS:
            df: DataFrame yenye kolamu ya 'time'

        RETURNS:
            dict: session highs/lows kwa kila kikao
        """
        result = {
            'asian_high': None, 'asian_low': None,
            'london_high': None, 'london_low': None,
            'ny_high': None, 'ny_low': None,
            'midnight_open': None,
        }
        if not _ensure_length(df, 50, "detect_session_highs_lows") or 'time' not in df.columns:
            return result
        try:
            df_t = df.copy()
            df_t['time'] = pd.to_datetime(df_t['time'])
            df_t['hour'] = df_t['time'].dt.hour
            # Angalia siku ya leo tu
            last_date = df_t['time'].iloc[-1].date()
            today = df_t[df_t['time'].dt.date == last_date].copy()
            if len(today) < 5:
                # Jaribu siku ya awali
                unique_dates = sorted(df_t['time'].dt.date.unique())
                if len(unique_dates) >= 2:
                    today = df_t[df_t['time'].dt.date == unique_dates[-1]]
            # Asian (00-09 UTC)
            asian = today[today['hour'].between(0, 8)]
            if len(asian) > 0:
                result['asian_high'] = float(asian['high'].max())
                result['asian_low'] = float(asian['low'].min())
            # London (07-16 UTC)
            london = today[today['hour'].between(7, 15)]
            if len(london) > 0:
                result['london_high'] = float(london['high'].max())
                result['london_low'] = float(london['low'].min())
            # NY (13-22 UTC)
            ny = today[today['hour'].between(13, 21)]
            if len(ny) > 0:
                result['ny_high'] = float(ny['high'].max())
                result['ny_low'] = float(ny['low'].min())
            # Midnight open (candle ya kwanza)
            midnight = today[today['hour'] == 0]
            if len(midnight) > 0:
                result['midnight_open'] = float(midnight['open'].iloc[0])
            return result
        except Exception as e:
            logger.error("Kosa kwenye detect_session_highs_lows: %s", e)
            return result

    def detect_kill_zone_activity(self, df: pd.DataFrame) -> Dict[str, Any]:
        """
        ============================================================================
        detect_kill_zone_activity — Shughuli za Kill Zone
        ============================================================================

        DESCRIPTION:
            Analyzes price activity within ICT kill zones (London KZ, NY AM KZ,
            NY PM KZ) to determine if we're in a high-probability trading window.

        MAELEZO:
            Inachambua shughuli ya bei ndani ya kill zones za ICT ili kuamua
            kama tuko katika dirisha la biashara la uwezekano wa juu.

        PARAMETERS:
            df: DataFrame yenye kolamu ya 'time'

        RETURNS:
            dict: current_kill_zone, active, session_type
        """
        result = {
            'current_kill_zone': None,
            'active': False,
            'session_type': 'NONE',
            'hours_in_kz': 0
        }
        if 'time' not in df.columns:
            return result
        try:
            last_time = pd.to_datetime(df['time'].iloc[-1])
            hour = last_time.hour
            minute = last_time.minute
            # Kill zones (UTC)
            kill_zones = {
                'asian_kz': (0, 4),
                'london_kz': (7, 11),
                'ny_am_kz': (13, 16),
                'ny_pm_kz': (18, 20),
            }
            for kz_name, (start, end) in kill_zones.items():
                if start <= hour < end:
                    result['current_kill_zone'] = kz_name
                    result['active'] = True
                    result['session_type'] = kz_name
                    result['hours_in_kz'] = hour - start
                    break
            return result
        except Exception as e:
            logger.error("Kosa kwenye detect_kill_zone_activity: %s", e)
            return result

    # ==========================================================================
    # SEHEMU 12: MANIPULATION DETECTION
    # ==========================================================================

    def detect_manipulation(self, df: pd.DataFrame,
                            vol_mult: float = 2.5,
                            reverse_pct: float = 0.5,
                            lookback: int = 10) -> Dict[str, Any]:
        """
        ============================================================================
        detect_manipulation — Kugundua Udanganyifu wa Bei (Manipulation)
        ============================================================================

        DESCRIPTION:
            Detects potential market manipulation by identifying sudden large
            price moves that immediately reverse with high volume.

        MAELEZO:
            Inatambua udanganyifu unaowezekana wa soko kwa kutambua mwendo mkali
            wa bei unaorudi haraka kwa volume kubwa.

        PARAMETERS:
            df: DataFrame
            vol_mult: Volume multiplier kwa manipulation
            reverse_pct: % ya kurudi inayohitajika
            lookback: Kipindi cha kuangalia

        RETURNS:
            dict: Manipulation, direction, strength, details
        """
        result = {
            'Manipulation': False,
            'direction': 'NONE',
            'strength': 0.0,
            'details': {}
        }
        if not _ensure_length(df, lookback + 5, "detect_manipulation"):
            return result
        if 'tick_volume' not in df.columns:
            return result
        try:
            window = df.iloc[-lookback - 5:-1]
            avg_vol = float(window['tick_volume'].mean())
            last = df.iloc[-1]
            prev = df.iloc[-2]
            pprev = df.iloc[-3]
            # Angalia mwendo mkali kisha kurudi
            move_up = float(prev['high']) - float(pprev['close'])
            move_down = float(pprev['close']) - float(prev['low'])
            reverse_down = float(prev['high']) - float(last['close'])
            reverse_up = float(last['close']) - float(prev['low'])
            atr = self.compute_atr(df)
            high_vol = float(prev.get('tick_volume', avg_vol)) > avg_vol * vol_mult
            # Bearish manipulation: spike juu kisha kurudi
            if move_up > atr and high_vol and reverse_down > move_up * reverse_pct:
                result['Manipulation'] = True
                result['direction'] = 'BEARISH'
                result['strength'] = float(_safe_div(reverse_down, move_up))
                result['details'] = {'type': 'PUMP_AND_DUMP', 'spike_size': move_up}
            # Bullish manipulation: spike chini kisha kurudi
            elif move_down > atr and high_vol and reverse_up > move_down * reverse_pct:
                result['Manipulation'] = True
                result['direction'] = 'BULLISH'
                result['strength'] = float(_safe_div(reverse_up, move_down))
                result['details'] = {'type': 'STOP_HUNT_REVERSAL', 'spike_size': move_down}
            return result
        except Exception as e:
            logger.error("Kosa kwenye detect_manipulation: %s", e)
            return result

    # ==========================================================================
    # SEHEMU 13: PREMIUM/DISCOUNT BANDS
    # ==========================================================================

    def detect_premium_discount(self, df: pd.DataFrame,
                                lookback: Optional[int] = None) -> Dict[str, float]:
        """
        ============================================================================
        detect_premium_discount — Kanda za Premium na Discount
        ============================================================================

        DESCRIPTION:
            Calculates premium (expensive) and discount (cheap) price zones
            based on the recent high-low range. These are foundational ICT concepts
            for determining trade direction.

        MAELEZO:
            Inakokotoa kanda za premium (ghali) na discount (nafuu) kulingana
            na range ya bei ya karibu. Hizi ni dhana za msingi za ICT.

        THEORY:
            Premium = bei zaidi ya 80% ya range = bei ghali (uza hapa)
            Discount = bei chini ya 20% ya range = bei nafuu (nunua hapa)
            Equilibrium = 50% ya range = katikati
            Wanunuzi lazima wanunue kwa discount; wauzaji wauze kwa premium.

        PARAMETERS:
            df: DataFrame
            lookback: Kipindi cha kuangalia

        RETURNS:
            dict: premium_level, discount_level, equilibrium, range, current_zone
        """
        if lookback is None:
            lookback = self.default_lookback
        empty = {'premium_level': None, 'discount_level': None, 'equilibrium': None,
                 'range': None, 'current_zone': 'UNKNOWN', 'pd_ratio': 0.5}
        if not _ensure_length(df, lookback + 2, "detect_premium_discount"):
            return empty
        try:
            recent = df.iloc[-(lookback + 1):-1]
            r_high = float(recent['high'].max())
            r_low = float(recent['low'].min())
            rng = r_high - r_low
            if rng < 1e-9:
                return empty
            premium = r_high - rng * 0.20
            discount = r_low + rng * 0.20
            equil = r_low + rng * 0.50
            last_price = float(df['close'].iloc[-1])
            # Gawanya kanda
            if last_price >= premium:
                current_zone = 'PREMIUM'
            elif last_price <= discount:
                current_zone = 'DISCOUNT'
            elif abs(last_price - equil) < rng * 0.10:
                current_zone = 'EQUILIBRIUM'
            elif last_price > equil:
                current_zone = 'UPPER_HALF'
            else:
                current_zone = 'LOWER_HALF'
            pd_ratio = float(_safe_div(last_price - r_low, rng))
            return {
                'premium_level': float(premium),
                'discount_level': float(discount),
                'equilibrium': float(equil),
                'range_high': float(r_high),
                'range_low': float(r_low),
                'range': float(rng),
                'current_zone': current_zone,
                'pd_ratio': float(pd_ratio),
                'price': float(last_price),
            }
        except Exception as e:
            logger.error("Kosa kwenye detect_premium_discount: %s", e)
            return empty

    # ==========================================================================
    # SEHEMU 14: ALAMA YA JUMLA YA UKWASI (LIQUIDITY SCORE)
    # ==========================================================================

    def liquidity_score(self, df: pd.DataFrame) -> float:
        """
        ============================================================================
        liquidity_score — Alama ya Jumla ya Ukwasi (Composite Score)
        ============================================================================

        DESCRIPTION:
            Computes a composite liquidity score (0-100) aggregating multiple
            liquidity metrics into a single actionable number. Higher scores
            indicate higher liquidity and institutional activity.

        MAELEZO:
            Inakokotoa alama ya jumla ya ukwasi (0-100) kwa kuchanganya vipimo
            vingi vya ukwasi. Alama kubwa = ukwasi zaidi na shughuli za taasisi.

        COMPONENTS (Vipengele):
            - Volume Profile (20 pts): Nguvu ya POC na value area
            - Order Flow (25 pts): Nguvu ya shift na absorption
            - Sweeps (20 pts): Uwepo wa sweeps
            - Clusters (15 pts): Nguvu ya liquidity clusters
            - Volatility (10 pts): Hali ya tete
            - Manipulation (10 pts): Alama ya ulinzi

        RETURNS:
            float: Alama kati ya 0 na 100
        """
        try:
            score = 40.0  # Alama ya msingi (base score)
            # Volume Profile
            vp = self.compute_volume_profile(df, lookback=self.default_lookback)
            if vp and vp.get('poc') is not None:
                score += len(vp.get('top_zones', [])) * 2.0  # hadi +12
                score += vp.get('poc_strength', 0) * 15.0     # hadi +15
            # Order Flow
            shift = self.detect_order_flow_shift(df)
            if shift['valid']:
                score += min(shift['strength'] * 15, 15.0)  # hadi +15
            if shift['absorption']:
                score += 5.0
            # Sweeps
            sweeps = self.detect_sweeps(df)
            if sweeps['BUY'] or sweeps['SELL']:
                score += 10.0
            if sweeps['sweep_count'] > 1:
                score += 5.0
            # Volatility
            regime = self.volatility_regime(df)
            if regime == 'HIGH':
                score += 8.0
            elif regime == 'LOW':
                score -= 8.0
            # Pressure
            press = self.detect_liquidity_pressure(df)
            score += abs(press.get('pressure', 0)) * 10.0  # hadi +10
            # Stop runs
            stop_runs = self.detect_stop_runs(df)
            if stop_runs['bullish_stop_run'] or stop_runs['bearish_stop_run']:
                score += 8.0
            return float(_clip(score, 0.0, 100.0))
        except Exception as e:
            logger.error("Kosa kwenye liquidity_score: %s", e)
            return 50.0

    # ==========================================================================
    # SEHEMU 15: GRADIENT YA UKWASI
    # ==========================================================================

    def compute_liquidity_gradient(self, df: pd.DataFrame,
                                   bins: int = 30) -> Dict[str, Any]:
        """
        ============================================================================
        compute_liquidity_gradient — Gradient ya Ukwasi
        ============================================================================

        DESCRIPTION:
            Computes liquidity gradient across price levels — showing how
            liquidity density changes from low to high price. This helps
            identify price 'highways' (low liquidity, fast moves) and
            'walls' (high liquidity, slow moves).

        MAELEZO:
            Inakokotoa gradient ya ukwasi kwa ngazi za bei — inaonyesha jinsi
            msongamano wa ukwasi unavyobadilika kutoka bei ndogo hadi kubwa.
            Husaidia kutambua 'barabara' za bei (ukwasi mdogo, mwendo wa haraka)
            na 'kuta' (ukwasi mkubwa, mwendo wa polepole).

        PARAMETERS:
            df: DataFrame
            bins: Idadi ya vipande vya bei

        RETURNS:
            dict: gradient data, fast_lanes, slow_zones
        """
        result = {'gradient': [], 'fast_lanes': [], 'slow_zones': []}
        if not _ensure_length(df, self.default_lookback + 2, "compute_liquidity_gradient"):
            return result
        try:
            vp = self.compute_volume_profile(df, bins=bins)
            if not vp or not vp.get('volumes'):
                return result
            edges = vp['edges']
            volumes = np.array(vp['volumes'], dtype=float)
            mean_vol = volumes.mean()
            std_vol = volumes.std()
            fast_lanes = []
            slow_zones = []
            gradient = []
            for i in range(len(volumes)):
                p_low = float(edges[i])
                p_high = float(edges[i + 1]) if i + 1 < len(edges) else float(edges[i])
                v = float(volumes[i])
                gradient.append({'price_low': p_low, 'price_high': p_high, 'volume': v})
                if v < mean_vol * 0.5:
                    fast_lanes.append({'price_low': p_low, 'price_high': p_high,
                                       'speed_factor': float(_safe_div(mean_vol, v + 1e-9))})
                elif v > mean_vol + std_vol:
                    slow_zones.append({'price_low': p_low, 'price_high': p_high,
                                       'resistance_factor': float(_safe_div(v, mean_vol))})
            result['gradient'] = gradient
            result['fast_lanes'] = sorted(fast_lanes, key=lambda x: x['speed_factor'], reverse=True)[:5]
            result['slow_zones'] = sorted(slow_zones, key=lambda x: x['resistance_factor'], reverse=True)[:5]
            return result
        except Exception as e:
            logger.error("Kosa kwenye compute_liquidity_gradient: %s", e)
            return result

    # ==========================================================================
    # SEHEMU 16: ACCUMULATION / DISTRIBUTION
    # ==========================================================================

    def detect_accumulation_distribution(self, df: pd.DataFrame,
                                         lookback: Optional[int] = None) -> Dict[str, Any]:
        """
        ============================================================================
        detect_accumulation_distribution — Ukusanyaji na Usambazaji (Wyckoff)
        ============================================================================

        DESCRIPTION:
            Identifies Wyckoff accumulation and distribution phases using
            volume and price range analysis.

        MAELEZO:
            Inatambua awamu za ukusanyaji na usambazaji za Wyckoff kwa kutumia
            uchambuzi wa volume na range ya bei.

        THEORY (Wyckoff Theory):
            Accumulation: taasisi inanunua kimya kimya wakati bei iko chini.
                Sifa: range ndogo ya bei, volume ya wastani, swing lows zinalingana.
            Distribution: taasisi inausalimisha wakati bei iko juu.
                Sifa: range ndogo, volume inayopanda, swing highs zinalingana.
            Manipulation: Spring (Acc) au Upthrust (Dist) kabla ya mwendo mkubwa.

        PARAMETERS:
            df: DataFrame
            lookback: Kipindi cha kuangalia

        RETURNS:
            dict: phase, confidence, manipulation_detected
        """
        if lookback is None:
            lookback = self.default_lookback
        result = {
            'phase': 'TRENDING',
            'confidence': 0.0,
            'manipulation_detected': False,
            'acc_dist': 'NONE',
            'Manipulation': False,
        }
        if not _ensure_length(df, lookback + 10, "detect_accumulation_distribution"):
            return result
        try:
            window = df.iloc[-(lookback + 1):-1].copy()
            # Hesabu range
            total_range = float(window['high'].max() - window['low'].min())
            atr = self.compute_atr(df)
            # Rangi ya wastani ya mfululizo
            range_series = window['high'] - window['low']
            avg_range = float(range_series.mean())
            # Mwelekeo wa bei
            price_trend = float(window['close'].iloc[-1] - window['close'].iloc[0])
            # Mwelekeo wa volume
            if 'tick_volume' in window.columns:
                vol_trend_slope = _linear_regression_slope(window['tick_volume'].values[-10:].astype(float))
                vol_avg = float(window['tick_volume'].mean())
                vol_current = float(window['tick_volume'].iloc[-1])
            else:
                vol_trend_slope = 0.0
                vol_avg = 1.0
                vol_current = 1.0
            # Sifa za accumulation
            range_narrow = avg_range < atr * 1.2
            price_flat = abs(price_trend) < total_range * 0.2
            # Accumulation: bei iko chini, range ndogo, volume inayopanda kidogo
            sh_idx, sl_idx = self._find_swings(window, left=3, right=3)
            equal_lows_count = 0
            if len(sl_idx) >= 2:
                sl_prices = [float(window.iloc[i]['low']) for i in sl_idx[-3:]]
                for i in range(len(sl_prices) - 1):
                    if abs(sl_prices[i] - sl_prices[i + 1]) / (max(sl_prices[i], 1e-9)) < 0.005:
                        equal_lows_count += 1
            equal_highs_count = 0
            if len(sh_idx) >= 2:
                sh_prices = [float(window.iloc[i]['high']) for i in sh_idx[-3:]]
                for i in range(len(sh_prices) - 1):
                    if abs(sh_prices[i] - sh_prices[i + 1]) / (max(sh_prices[i], 1e-9)) < 0.005:
                        equal_highs_count += 1
            # Amua awamu
            conf = 0.0
            if range_narrow and price_flat:
                if vol_trend_slope > 0 and equal_lows_count >= 1:
                    result['phase'] = 'ACCUMULATION'
                    result['acc_dist'] = 'ACCUMULATION'
                    conf = 0.6 + equal_lows_count * 0.1
                elif vol_trend_slope > 0 and equal_highs_count >= 1:
                    result['phase'] = 'DISTRIBUTION'
                    result['acc_dist'] = 'DISTRIBUTION'
                    conf = 0.6 + equal_highs_count * 0.1
                else:
                    result['phase'] = 'RANGING'
                    conf = 0.4
            # Manipulation (Spring / Upthrust)
            manip = self.detect_manipulation(df)
            if manip['Manipulation']:
                result['manipulation_detected'] = True
                result['Manipulation'] = True
                conf += 0.2
            result['confidence'] = float(min(conf, 1.0))
            return result
        except Exception as e:
            logger.error("Kosa kwenye detect_accumulation_distribution: %s", e)
            return result

    # ==========================================================================
    # SEHEMU 17: RECENT HIGH/LOW
    # ==========================================================================

    def recent_high_low(self, df: pd.DataFrame,
                        lookback: Optional[int] = None) -> Tuple[float, float]:
        """
        Pata high ya juu na low ya chini kutoka kipindi cha karibu.

        PARAMETERS:
            df: DataFrame
            lookback: Kipindi cha kuangalia

        RETURNS:
            (high, low)
        """
        if lookback is None:
            lookback = self.default_lookback
        if not _ensure_length(df, lookback + 2, "recent_high_low"):
            if len(df) > 0:
                return float(df['high'].max()), float(df['low'].min())
            return 0.0, 0.0
        chunk = df.iloc[-(lookback + 1):-1]
        return float(chunk['high'].max()), float(chunk['low'].min())

    def compute_swing_levels(self, df: pd.DataFrame,
                             lookback: Optional[int] = None) -> Dict[str, Any]:
        """
        ============================================================================
        compute_swing_levels — Viwango vya Swing (Swing Points)
        ============================================================================

        DESCRIPTION:
            Computes all key swing levels (major and minor) for use as
            liquidity targets and structure reference points.

        PARAMETERS:
            df: DataFrame
            lookback: Kipindi cha kuangalia

        RETURNS:
            dict: major_highs, major_lows, minor_highs, minor_lows
        """
        if lookback is None:
            lookback = self.default_lookback
        result = {
            'major_highs': [], 'major_lows': [],
            'minor_highs': [], 'minor_lows': [],
            'last_major_high': None, 'last_major_low': None,
        }
        if not _ensure_length(df, lookback + 10, "compute_swing_levels"):
            return result
        try:
            window = df.iloc[-(lookback + 1):-1].copy()
            # Major swings (lookback=5)
            maj_sh, maj_sl = self._find_swings(window, left=5, right=5)
            # Minor swings (lookback=2)
            min_sh, min_sl = self._find_swings(window, left=2, right=2)
            for idx in maj_sh:
                result['major_highs'].append({
                    'price': float(window.iloc[idx]['high']),
                    'index': idx,
                    'age': len(window) - idx
                })
            for idx in maj_sl:
                result['major_lows'].append({
                    'price': float(window.iloc[idx]['low']),
                    'index': idx,
                    'age': len(window) - idx
                })
            for idx in min_sh:
                result['minor_highs'].append({
                    'price': float(window.iloc[idx]['high']),
                    'index': idx,
                    'age': len(window) - idx
                })
            for idx in min_sl:
                result['minor_lows'].append({
                    'price': float(window.iloc[idx]['low']),
                    'index': idx,
                    'age': len(window) - idx
                })
            if result['major_highs']:
                result['last_major_high'] = max(result['major_highs'], key=lambda x: x['price'])['price']
            if result['major_lows']:
                result['last_major_low'] = min(result['major_lows'], key=lambda x: x['price'])['price']
            return result
        except Exception as e:
            logger.error("Kosa kwenye compute_swing_levels: %s", e)
            return result

    # ==========================================================================
    # SEHEMU 18: MULTI-TIMEFRAME LIQUIDITY FUSION
    # ==========================================================================

    def compute_mtf_liquidity(self, df_ltf: pd.DataFrame,
                              df_htf: Optional[pd.DataFrame] = None,
                              df_mtf: Optional[pd.DataFrame] = None) -> Dict[str, Any]:
        """
        ============================================================================
        compute_mtf_liquidity — Fusion ya Ukwasi wa Multi-Timeframe
        ============================================================================

        DESCRIPTION:
            Combines liquidity analysis from multiple timeframes (HTF, MTF, LTF)
            into a unified picture. Provides alignment score and fused signals.

        MAELEZO:
            Inachanganya uchambuzi wa ukwasi kutoka timeframes nyingi (HTF, MTF, LTF)
            kuunda picha moja ya ukwasi. Inatoa alama ya ulinganifu na ishara
            zilizounganishwa.

        PARAMETERS:
            df_ltf: DataFrame ya Lower Timeframe (M5/M15)
            df_htf: DataFrame ya Higher Timeframe (H1/H4) — optional
            df_mtf: DataFrame ya Medium Timeframe (M15/H1) — optional

        RETURNS:
            dict: mtf_alignment, fused_bias, key_levels
        """
        result = {
            'mtf_alignment': 0.5,
            'fused_bias': 'NEUTRAL',
            'ltf_snapshot': {},
            'htf_snapshot': {},
            'mtf_snapshot': {},
            'key_levels': [],
            'alignment_score': 0.5,
        }
        try:
            ltf_snap = self.get_liquidity_snapshot(df_ltf)
            result['ltf_snapshot'] = ltf_snap
            htf_snap = {}
            mtf_snap = {}
            if df_htf is not None and _ensure_length(df_htf, 50, "mtf_htf"):
                htf_snap = self.get_liquidity_snapshot(df_htf)
                result['htf_snapshot'] = htf_snap
            if df_mtf is not None and _ensure_length(df_mtf, 50, "mtf_mtf"):
                mtf_snap = self.get_liquidity_snapshot(df_mtf)
                result['mtf_snapshot'] = mtf_snap
            # Hesabu ulinganifu
            ltf_dir = ltf_snap.get('order_flow_shift', {}).get('to', 'NONE')
            htf_dir = htf_snap.get('order_flow_shift', {}).get('to', 'NONE') if htf_snap else 'NONE'
            mtf_dir = mtf_snap.get('order_flow_shift', {}).get('to', 'NONE') if mtf_snap else 'NONE'
            directions = [d for d in [ltf_dir, htf_dir, mtf_dir] if d != 'NONE']
            if directions:
                buy_count = directions.count('BUY')
                sell_count = directions.count('SELL')
                if buy_count > sell_count:
                    result['fused_bias'] = 'BUY'
                    result['alignment_score'] = buy_count / len(directions)
                elif sell_count > buy_count:
                    result['fused_bias'] = 'SELL'
                    result['alignment_score'] = sell_count / len(directions)
                else:
                    result['fused_bias'] = 'NEUTRAL'
                    result['alignment_score'] = 0.5
            result['mtf_alignment'] = float(result['alignment_score'])
            # Viwango muhimu kutoka timeframes zote
            key_levels = []
            for snap in [ltf_snap, htf_snap, mtf_snap]:
                if not snap:
                    continue
                pd_data = snap.get('premium_discount', {})
                if pd_data.get('premium_level'):
                    key_levels.append({'level': pd_data['premium_level'], 'type': 'premium'})
                if pd_data.get('discount_level'):
                    key_levels.append({'level': pd_data['discount_level'], 'type': 'discount'})
                if snap.get('volume_profile', {}).get('poc'):
                    key_levels.append({'level': snap['volume_profile']['poc'], 'type': 'poc'})
            result['key_levels'] = key_levels
            return result
        except Exception as e:
            logger.error("Kosa kwenye compute_mtf_liquidity: %s", e)
            return result

    # ==========================================================================
    # SEHEMU 19: FIBONACCI LIQUIDITY LEVELS
    # ==========================================================================

    def compute_fibonacci_levels(self, df: pd.DataFrame,
                                 lookback: Optional[int] = None) -> Dict[str, Any]:
        """
        ============================================================================
        compute_fibonacci_levels — Viwango vya Fibonacci vya Ukwasi
        ============================================================================

        DESCRIPTION:
            Computes Fibonacci retracement and extension levels based on the
            most recent significant swing. These levels often align with
            liquidity zones.

        MAELEZO:
            Inakokotoa viwango vya retracement na extension za Fibonacci
            kulingana na swing ya hivi karibuni muhimu. Viwango hivi mara nyingi
            vinalingana na maeneo ya ukwasi.

        THEORY:
            Fibonacci retracements (0.236, 0.382, 0.5, 0.618, 0.786):
            Bei mara nyingi inageuka kwenye viwango hivi baada ya mwendo mkubwa.
            OTE (Optimal Trade Entry) = 0.618 - 0.786 (golden pocket)

        PARAMETERS:
            df: DataFrame
            lookback: Kipindi cha kutafuta swing

        RETURNS:
            dict: levels, ote_zone, swing_direction
        """
        if lookback is None:
            lookback = self.default_lookback
        result = {'levels': {}, 'ote_zone': None, 'swing_direction': 'NONE', 'swing_high': None, 'swing_low': None}
        if not _ensure_length(df, lookback + 5, "compute_fibonacci_levels"):
            return result
        try:
            window = df.iloc[-(lookback + 1):-1]
            sh_idx, sl_idx = self._find_swings(window, left=4, right=4)
            if not sh_idx or not sl_idx:
                return result
            # Chagua swing ya hivi karibuni
            last_sh = max(sh_idx) if sh_idx else None
            last_sl = max(sl_idx) if sl_idx else None
            if last_sh is None or last_sl is None:
                return result
            sh_price = float(window.iloc[last_sh]['high'])
            sl_price = float(window.iloc[last_sl]['low'])
            # Amua mwelekeo kulingana na mpangilio wa swings
            if last_sh > last_sl:
                # Bearish: high iliyofika baadaye kuliko low
                swing_dir = 'BEARISH'
                high = sh_price
                low = sl_price
            else:
                swing_dir = 'BULLISH'
                high = sh_price
                low = sl_price
            rng = high - low
            if rng < 1e-9:
                return result
            # Viwango vya Fibonacci
            fib_ratios = [0.0, 0.236, 0.382, 0.5, 0.618, 0.786, 1.0, 1.272, 1.618]
            fib_labels = ['0%', '23.6%', '38.2%', '50%', '61.8%', '78.6%', '100%', '127.2%', '161.8%']
            levels = {}
            if swing_dir == 'BULLISH':
                for ratio, label in zip(fib_ratios, fib_labels):
                    levels[label] = float(high - ratio * rng)
            else:
                for ratio, label in zip(fib_ratios, fib_labels):
                    levels[label] = float(low + ratio * rng)
            # OTE (Optimal Trade Entry) zone
            ote_zone = None
            if '61.8%' in levels and '78.6%' in levels:
                ote_low = min(levels['61.8%'], levels['78.6%'])
                ote_high = max(levels['61.8%'], levels['78.6%'])
                ote_zone = {'low': ote_low, 'high': ote_high, 'label': 'OTE (Golden Pocket)'}
            result.update({
                'levels': levels,
                'ote_zone': ote_zone,
                'swing_direction': swing_dir,
                'swing_high': float(high),
                'swing_low': float(low),
                'range': float(rng),
            })
            return result
        except Exception as e:
            logger.error("Kosa kwenye compute_fibonacci_levels: %s", e)
            return result

    # ==========================================================================
    # SEHEMU 20: SNAPSHOT KAMILI (MAIN INTEGRATION POINT)
    # ==========================================================================

    def get_liquidity_snapshot(self, df: pd.DataFrame,
                               lookback: Optional[int] = None) -> Dict[str, Any]:
        """
        ============================================================================
        get_liquidity_snapshot — Snapshot Kamili ya Ukwasi (ENTRY POINT KUU)
        ============================================================================

        DESCRIPTION:
            Returns a comprehensive liquidity snapshot containing ALL key
            metrics in a single dictionary. This is the primary method called
            by SIGNALS.py and TRADE_EXECUTOR.py for liquidity context.

        MAELEZO:
            Inarudi snapshot kamili ya ukwasi yenye vipimo VYOTE muhimu katika
            kamusi moja. Hii ndiyo njia kuu inayoitwa na SIGNALS.py na
            TRADE_EXECUTOR.py kwa muktadha wa ukwasi.

        PARAMETERS:
            df: DataFrame iliyosafishwa (au mbichi — itasafishwa hapa)
            lookback: Kipindi cha kuangalia (default self.default_lookback)

        RETURNS:
            dict: Kamusi kamili yenye:
                - 'pressure': Shinikizo la ukwasi
                - 'sweep': Matokeo ya kufagia
                - 'order_flow_shift': Mabadiliko ya order flow
                - 'imbalance_zones': Maeneo ya imbalance
                - 'pools_top_zones': Maeneo ya juu ya volume
                - 'volume_profile': Profaili kamili ya volume
                - 'volatility_regime': Ukanda wa tete
                - 'probes': Uchunguzi wa ndani/nje
                - 'premium_discount': Kanda za premium/discount
                - 'liquidity_clusters': Makundi ya ukwasi
                - 'stop_runs': Stop runs zilizotambuliwa
                - 'equal_highs_lows': Viwango sawa
                - 'fibonacci': Viwango vya Fibonacci
                - 'session_levels': Viwango vya vikao
                - 'kill_zone': Shughuli za kill zone
                - 'vwap': VWAP na bands
                - 'cvd': Cumulative Volume Delta
                - 'acc_dist': Ukusanyaji/Usambazaji
                - 'swing_levels': Viwango vya swing
                - 'gradient': Gradient ya ukwasi
                - 'liquidity_score': Alama ya jumla
                - 'timestamp': Wakati wa mwisho
                - 'regime': Hali ya jumla ya soko

        EXAMPLE:
            >>> snap = analyzer.get_liquidity_snapshot(df)
            >>> print(f"Score: {snap['liquidity_score']:.2f}")
            >>> print(f"Regime: {snap['volatility_regime']}")
        """
        if lookback is None:
            lookback = self.default_lookback
        # Safisha data kwanza
        df = normalize_df(df)
        if not _validate_columns(df, ['open', 'high', 'low', 'close']):
            logger.error("get_liquidity_snapshot: kolamu muhimu hazipo")
            return {}
        if not _ensure_length(df, MIN_DATA_BARS + 5, "get_liquidity_snapshot"):
            logger.warning("get_liquidity_snapshot: data haitoshi")
            return {}
        try:
            # Kokotoa vipengele vyote
            vp = self.compute_volume_profile(df, lookback=lookback)
            pressure = self.detect_liquidity_pressure(df, lookback)
            sweep = self.detect_sweeps(df, lookback)
            ofs = self.detect_order_flow_shift(df, lookback // 2)
            imbalance = self.detect_imbalance_zones(df, lookback)
            volatility = self.volatility_regime(df, lookback)
            probes = self.detect_internal_external_probes(df, lookback)
            pd_bands = self.detect_premium_discount(df, lookback)
            clusters = self.detect_liquidity_clusters(df, lookback)
            stop_runs = self.detect_stop_runs(df)
            eq_hl = self.detect_equal_highs_lows(df, lookback)
            fib = self.compute_fibonacci_levels(df, lookback)
            session = self.detect_session_highs_lows(df)
            kz = self.detect_kill_zone_activity(df)
            vwap = self.compute_vwap(df)
            cvd = self.compute_cvd(df, lookback)
            acc_dist = self.detect_accumulation_distribution(df, lookback)
            swing_lvls = self.compute_swing_levels(df, lookback)
            gradient = self.compute_liquidity_gradient(df)
            absorption = self.detect_absorption(df)
            sweep_conf = self.detect_external_sweep_confirmation(df)
            poc_mag = self.detect_poc_magnetism(df, vp.get('poc'))
            vol_pct = self.compute_volatility_percentile(df)
            score = self.liquidity_score(df)
            # Tambua hali ya jumla ya soko
            regime = self._classify_market_regime(df, ofs, acc_dist, volatility)
            timestamp = None
            if 'time' in df.columns and len(df) > 0:
                try:
                    timestamp = str(df['time'].iloc[-1])
                except Exception:
                    pass
            snapshot = {
                'pressure': pressure,
                'sweep': sweep,
                'order_flow_shift': ofs,
                'imbalance_zones': imbalance,
                'pools_top_zones': vp.get('top_zones', []),
                'volume_profile': vp,
                'volatility_regime': volatility,
                'volatility_percentile': vol_pct,
                'probes': probes,
                'premium_discount': pd_bands,
                'liquidity_clusters': clusters,
                'stop_runs': stop_runs,
                'equal_highs_lows': eq_hl,
                'fibonacci': fib,
                'session_levels': session,
                'kill_zone': kz,
                'vwap': vwap,
                'cvd': cvd,
                'acc_dist': acc_dist,
                'swing_levels': swing_lvls,
                'gradient': gradient,
                'absorption': absorption,
                'sweep_confirmation': sweep_conf,
                'poc_magnetism': poc_mag,
                'liquidity_score': float(score),
                'timestamp': timestamp,
                'regime': regime,
            }
            if self.verbose:
                logger.debug("Snapshot imetengenezwa: score=%.2f, regime=%s, shift=%s",
                             score, regime, ofs.get('direction', 'NONE'))
            return snapshot
        except Exception as e:
            logger.error("Kosa kubwa kwenye get_liquidity_snapshot: %s", e)
            return {}

    def _classify_market_regime(self, df: pd.DataFrame,
                                ofs: Dict, acc_dist: Dict,
                                volatility: str) -> str:
        """
        Classify hali ya jumla ya soko.

        RETURNS:
            str: 'TRENDING_UP', 'TRENDING_DOWN', 'RANGING', 'ACCUMULATION',
                 'DISTRIBUTION', 'HIGH_VOLATILITY', 'REVERSAL_ZONE'
        """
        try:
            phase = acc_dist.get('phase', 'TRENDING')
            if phase == 'ACCUMULATION':
                return 'ACCUMULATION'
            if phase == 'DISTRIBUTION':
                return 'DISTRIBUTION'
            if volatility == 'HIGH':
                return 'HIGH_VOLATILITY'
            if phase == 'RANGING':
                return 'RANGING'
            # Angalia mwelekeo wa order flow
            of_dir = ofs.get('direction', 'NONE')
            if of_dir == 'BULLISH' and ofs.get('strength', 0) > 0.5:
                return 'TRENDING_UP'
            if of_dir == 'BEARISH' and ofs.get('strength', 0) > 0.5:
                return 'TRENDING_DOWN'
            return 'RANGING'
        except Exception:
            return 'UNKNOWN'

    # ==========================================================================
    # SEHEMU 21: FUNCTIONS ZA HIFADHI YA JIBU (HELPERS FOR SIGNALS.PY)
    # ==========================================================================

    def get_pressure_value(self, snapshot: Optional[Dict[str, Any]] = None,
                           df: Optional[pd.DataFrame] = None) -> float:
        """
        Pata thamani ya shinikizo kutoka snapshot au df moja kwa moja.

        PARAMETERS:
            snapshot: Liquidity snapshot iliyohesabiwa mapema
            df: DataFrame (ikiwa snapshot haipo)

        RETURNS:
            float: Shinikizo (-1 hadi +1)
        """
        if snapshot is not None:
            return float(snapshot.get('pressure', {}).get('pressure', 0.0))
        if df is not None:
            return float(self.detect_liquidity_pressure(df).get('pressure', 0.0))
        return 0.0

    def get_orderflow_shift(self, snapshot: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        Pata taarifa za order flow shift kutoka snapshot.

        PARAMETERS:
            snapshot: Liquidity snapshot

        RETURNS:
            dict: shift, from, to, direction, strength
        """
        default = {'shift': False, 'from': 'NONE', 'to': 'NONE', 'direction': 'NONE', 'strength': 0.0}
        if snapshot is None:
            return default
        ofs = snapshot.get('order_flow_shift', default)
        return {
            'shift': bool(ofs.get('shift', ofs.get('valid', False))),
            'from': str(ofs.get('from', 'NONE')),
            'to': str(ofs.get('to', 'NONE')),
            'direction': str(ofs.get('direction', 'NONE')),
            'strength': float(ofs.get('strength', 0.0)),
        }


# ==============================================================================
# FUNCTIONS ZA NGAZI YA MODULI (MODULE-LEVEL CONVENIENCE FUNCTIONS)
# ==============================================================================

def get_liquidity_snapshot(df: pd.DataFrame,
                           lookback: int = DEFAULT_LOOKBACK,
                           **kwargs) -> Dict[str, Any]:
    """
    Toleo rahisi la kiwango cha moduli — inaunda analyzer na kutoa snapshot.

    PARAMETERS:
        df: DataFrame yenye data ya bei
        lookback: Kipindi cha kuangalia
        **kwargs: Vigezo vingine vya LiquidityAnalyzer

    RETURNS:
        dict: Snapshot kamili ya ukwasi

    EXAMPLE:
        >>> from LIQUIDITY import get_liquidity_snapshot
        >>> snap = get_liquidity_snapshot(df, lookback=100)
        >>> print(snap['liquidity_score'])
    """
    analyzer = LiquidityAnalyzer(default_lookback=lookback, **kwargs)
    return analyzer.get_liquidity_snapshot(df)


def quick_pressure_check(df: pd.DataFrame, lookback: int = 50) -> float:
    """
    Ukaguzi wa haraka wa shinikizo la ukwasi.

    PARAMETERS:
        df: DataFrame
        lookback: Kipindi cha kuangalia

    RETURNS:
        float: Shinikizo (-1 hadi +1)
    """
    analyzer = LiquidityAnalyzer(default_lookback=lookback)
    return analyzer.get_pressure_value(df=df)


def is_in_kill_zone(df: pd.DataFrame) -> bool:
    """
    Angalia kama tuko ndani ya kill zone.

    RETURNS:
        bool: True ikiwa tuko kwenye kill zone
    """
    analyzer = LiquidityAnalyzer()
    kz = analyzer.detect_kill_zone_activity(df)
    return bool(kz.get('active', False))


def compute_session_context(df: pd.DataFrame) -> Dict[str, Any]:
    """
    Pata muktadha wa kikao cha biashara.

    RETURNS:
        dict: session_levels, kill_zone, vwap
    """
    analyzer = LiquidityAnalyzer()
    return {
        'session_levels': analyzer.detect_session_highs_lows(df),
        'kill_zone': analyzer.detect_kill_zone_activity(df),
        'vwap': analyzer.compute_vwap(df),
        'premium_discount': analyzer.detect_premium_discount(df),
    }


# ==============================================================================
# SELF-TEST KAMILI
# ==============================================================================

if __name__ == '__main__':
    print("=" * 80)
    print("LIQUIDITY.py v4.0 — Master Liquidity Analyzer — Self Test")
    print("=" * 80)
    logger.setLevel(logging.DEBUG)

    # Tengeneza data bandia ya kutosha
    np.random.seed(42)
    n = 2000
    price = 1000.0 + np.cumsum(np.random.randn(n) * 0.5)
    noise = np.random.randn(n) * 0.2
    df_test = pd.DataFrame({
        'time': pd.date_range(end=pd.Timestamp('2025-03-15 16:00'), periods=n, freq='5min'),
        'open':  price + noise,
        'high':  price + np.abs(np.random.randn(n) * 0.5) + 0.3,
        'low':   price - np.abs(np.random.randn(n) * 0.5) - 0.3,
        'close': price + noise * 0.8,
        'tick_volume': np.random.randint(100, 2000, size=n).astype(float),
        'spread': np.random.uniform(0.1, 0.5, size=n),
    })
    # Hakikisha high >= open, close na low <= open, close
    df_test['high'] = df_test[['open', 'high', 'close']].max(axis=1)
    df_test['low'] = df_test[['open', 'low', 'close']].min(axis=1)

    analyzer = LiquidityAnalyzer(default_lookback=100, verbose=True)

    tests = [
        ("compute_atr",           lambda: analyzer.compute_atr(df_test)),
        ("compute_rsi",           lambda: analyzer.compute_rsi(df_test)),
        ("compute_vwap",          lambda: analyzer.compute_vwap(df_test)),
        ("compute_cvd",           lambda: analyzer.compute_cvd(df_test)),
        ("compute_volume_profile",lambda: analyzer.compute_volume_profile(df_test)),
        ("detect_imbalance_zones",lambda: analyzer.detect_imbalance_zones(df_test)),
        ("detect_liquidity_pressure", lambda: analyzer.detect_liquidity_pressure(df_test)),
        ("detect_sweeps",         lambda: analyzer.detect_sweeps(df_test)),
        ("detect_stop_runs",      lambda: analyzer.detect_stop_runs(df_test)),
        ("detect_order_flow_shift", lambda: analyzer.detect_order_flow_shift(df_test)),
        ("volatility_regime",     lambda: analyzer.volatility_regime(df_test)),
        ("detect_internal_external_probes", lambda: analyzer.detect_internal_external_probes(df_test)),
        ("detect_liquidity_clusters", lambda: analyzer.detect_liquidity_clusters(df_test)),
        ("detect_equal_highs_lows", lambda: analyzer.detect_equal_highs_lows(df_test)),
        ("detect_session_highs_lows", lambda: analyzer.detect_session_highs_lows(df_test)),
        ("detect_kill_zone_activity", lambda: analyzer.detect_kill_zone_activity(df_test)),
        ("detect_manipulation",   lambda: analyzer.detect_manipulation(df_test)),
        ("detect_premium_discount", lambda: analyzer.detect_premium_discount(df_test)),
        ("compute_fibonacci_levels", lambda: analyzer.compute_fibonacci_levels(df_test)),
        ("detect_accumulation_distribution", lambda: analyzer.detect_accumulation_distribution(df_test)),
        ("compute_swing_levels",  lambda: analyzer.compute_swing_levels(df_test)),
        ("compute_liquidity_gradient", lambda: analyzer.compute_liquidity_gradient(df_test)),
        ("detect_iceberg_orders", lambda: analyzer.detect_iceberg_orders(df_test)),
        ("detect_spoofing",       lambda: analyzer.detect_spoofing(df_test)),
        ("detect_absorption",     lambda: analyzer.detect_absorption(df_test)),
        ("detect_poc_magnetism",  lambda: analyzer.detect_poc_magnetism(df_test)),
        ("compute_volatility_percentile", lambda: analyzer.compute_volatility_percentile(df_test)),
        ("liquidity_score",       lambda: analyzer.liquidity_score(df_test)),
        ("get_liquidity_snapshot", lambda: analyzer.get_liquidity_snapshot(df_test)),
    ]

    all_passed = True
    for name, func in tests:
        try:
            result = func()
            status = "PASS ✓"
            info = ""
            if isinstance(result, dict):
                info = f"keys={list(result.keys())[:4]}..."
            elif isinstance(result, list):
                info = f"count={len(result)}"
            elif isinstance(result, float):
                info = f"value={result:.4f}"
            elif isinstance(result, str):
                info = f"value={result}"
        except Exception as e:
            status = f"FAIL ✗ ({e})"
            all_passed = False
        print(f"  {name:<45} {status}  {info}")

    print("=" * 80)
    if all_passed:
        print("Majaribio YOTE yamepita! ✓")
    else:
        print("BAADHI ya majaribio hayakupita!")
    print(f"Urefu wa faili: {__import__('os').path.getsize(__file__)//1024}KB")
    print("=" * 80)

# ==============================================================================
# MWISHO WA LIQUIDITY.PY
# ==============================================================================
