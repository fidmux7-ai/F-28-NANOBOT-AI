#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
================================================================================
SIGNALS.PY — TJR Master Signal Engine (Ultimate Institutional Grade v4.0)
================================================================================
Toleo: 4.0 | Mwandishi: TJR Trading Team | Tarehe: 2025-03-15

MAELEZO YA JUMLA:
    Moduli hii ni injini kamili ya kutoa signals za biashara kwa kutumia
    mbinu za kisasa za SMT (Smart Money Techniques), ICT (Inner Circle Trader),
    Wyckoff, na nadharia nyingine za muundo wa soko.

    Vipengele vikuu:
        01. Candle Patterns        — zaidi ya 25 aina
        02. Market Structure       — MSS, BOS, CHoCH, HH/HL/LH/LL
        03. ICT Concepts           — FVG, IFVG, BPR, OB (A/B/C), Breakers
        04. Wyckoff Analysis       — Acc/Dist, Spring, Upthrust, Schematic
        05. Supply & Demand Zones  — Base+Rally/Drop detection, freshness
        06. SMT Divergences        — Price/RSI, Price/Volume, Pair-to-Pair
        07. Fibonacci Confluence   — OTE (61.8-78.6%), Golden Pocket
        08. Multi-timeframe (MTF)  — HTF bias → LTF entry confluence
        09. Reversal Confluence Matrix (RCM) — score 0-100
        10. True Reversal Detector — Anti-fakeout with 5-condition gate
        11. VSA Patterns           — No Demand/Supply, Climax, Test
        12. PO3                    — Power of Three: Acc→Manip→Dist
        13. CISD                   — Change in State of Delivery
        14. Inducement & Turtle Soup
        15. Elliott Wave Basics    — impulse vs corrective count
        16. Kill Zone Filter       — London/NY/Asia session awareness
        17. Premium/Discount Bands — 80/20 range zones
        18. Momentum Suite         — DMR, RVI, MACD, Stoch, BB squeeze
        19. SL/TP Proposal Engine  — ATR-adaptive with RR ratios
        20. Confidence Fusion      — sigmoid-based score 0.0-1.0

MATUMIZI:
    >>> from SIGNALS import SignalEngine
    >>> engine = SignalEngine(default_lookback=150, verbose=False)
    >>> signal  = engine.generate_signal(df, liquidity_snapshot=snap)
    >>> if signal.is_strong():
    ...     print(signal['direction'], signal['confidence'])

MAHITAJI:
    pandas>=1.3, numpy>=1.20 (lazima)
    scipy>=1.7                (hiari — swing detection haraka)
    LIQUIDITY.py             (hiari — liquidity snapshot context)
================================================================================
"""

from __future__ import annotations

import json
import logging
import math
import warnings
from datetime import datetime, time as dtime
from typing import Any, Dict, List, Optional, Tuple, Union

import numpy as np
import pandas as pd

# ── scipy (optional) ──────────────────────────────────────────────────────────
try:
    from scipy.signal import argrelextrema
    _SCIPY = True
except ImportError:
    _SCIPY = False
    warnings.warn("scipy haipatikani — swing detection itatumia loop fallback.", ImportWarning)

# ==============================================================================
# LOGGER
# ==============================================================================

logger = logging.getLogger("TJR.SIGNALS")
if not logger.handlers:
    _h = logging.StreamHandler()
    _h.setFormatter(logging.Formatter("[%(asctime)s] %(levelname)-8s %(name)s: %(message)s"))
    logger.addHandler(_h)
logger.setLevel(logging.WARNING)


# ==============================================================================
# ZANA ZA USAIDIZI (UTILITY FUNCTIONS)
# ==============================================================================

def _ok(df, n: int) -> bool:
    """Angalia kama df ina safu angalau n."""
    return df is not None and len(df) >= n


def _div(a: float, b: float, default: float = 0.0) -> float:
    """Gawanya salama — ikiwa dhehebu ni karibu na sifuri, rudisha default."""
    return float(a / b) if abs(b) > 1e-12 else default


def _sig(x: float, k: float = 6.0) -> float:
    """Sigmoid function kwa confidence fusion."""
    try:
        return 1.0 / (1.0 + math.exp(-k * x))
    except OverflowError:
        return 0.0 if x < 0 else 1.0


def _clip(v: float, lo: float, hi: float) -> float:
    """Kata thamani kati ya lo na hi."""
    return float(max(lo, min(hi, v)))


def _has(df, *cols) -> bool:
    """Angalia kama kolamu zote zipo kwenye df."""
    if df is None:
        return False
    return all(c in df.columns for c in cols)


def normalize_ohlcv(df: pd.DataFrame) -> pd.DataFrame:
    """
    Rekebisha majina ya kolamu kuwa lowercase standard na ubadilishe time column.

    Kolamu inazotarajiwa baada ya normalize:
        time, open, high, low, close, tick_volume, spread
    """
    if df is None or df.empty:
        return pd.DataFrame()
    df = df.copy()
    mapping = {c: c.lower() for c in df.columns if c.lower() in
               ('time','open','high','low','close','tick_volume','volume','spread')}
    df = df.rename(columns=mapping)
    if 'volume' in df.columns and 'tick_volume' not in df.columns:
        df = df.rename(columns={'volume': 'tick_volume'})
    if 'time' in df.columns:
        try:
            df['time'] = pd.to_datetime(df['time'])
        except Exception:
            pass
    return df


# ==============================================================================
# SIGNAL RESULT — DARASA LA MATOKEO
# ==============================================================================

class SignalResult(dict):
    """
    SignalResult ni dict iliyopanuliwa — inarudisha matokeo ya signal kamili.

    Mfano wa matokeo:
        {
          'signal_type': 'ICT_OB_RETEST',
          'direction':   'BUY',
          'confidence':  0.73,
          'entry':       1.08542,
          'sl_tp': {
              'sl': 1.08300, 'tp1': 1.08800, 'tp2': 1.09100,
              'rr1': 1.19, 'rr2': 2.38
          },
          'reasons': ['PIN_BAR_BULL', 'OB_RETEST', 'FVG_VALID', 'RSI_OS'],
          'indicators': { ... },
          'liquidity_context': { ... },
          'timestamp': '2025-03-15T12:34:56'
        }

    Mbinu muhimu:
        is_valid()  → bool   : signal ina mwelekeo halisi
        is_strong() → bool   : confidence >= threshold
        to_json()   → str    : serialized JSON
    """

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        if 'timestamp' not in self:
            self['timestamp'] = datetime.utcnow().isoformat()

    def __repr__(self) -> str:
        return (f"SignalResult("
                f"type={self.get('signal_type','NONE')!r}, "
                f"dir={self.get('direction','NEUTRAL')!r}, "
                f"conf={self.get('confidence',0.0):.3f})")

    def is_valid(self) -> bool:
        """Angalia kama signal ina mwelekeo halisi (BUY au SELL)."""
        return self.get('direction') in ('BUY', 'SELL')

    def is_strong(self, threshold: float = 0.62) -> bool:
        """Angalia kama signal ina confidence kubwa ya kutosha."""
        return self.is_valid() and float(self.get('confidence', 0.0)) >= threshold

    def is_weak(self, lo: float = 0.50, hi: float = 0.62) -> bool:
        """Angalia kama signal iko kwenye kiwango cha kati."""
        c = float(self.get('confidence', 0.0))
        return self.is_valid() and lo <= c < hi

    def to_json(self) -> str:
        """Badilisha signal kuwa JSON string."""
        try:
            return json.dumps(dict(self), default=str, indent=2)
        except Exception:
            return str(dict(self))

    @classmethod
    def no_signal(cls, reason: str = 'NO_SETUP') -> 'SignalResult':
        """Unda SignalResult ya tupu (hakuna signal)."""
        return cls(signal_type='NONE', direction='NEUTRAL',
                   confidence=0.0, reasons=[reason])


# ==============================================================================
# SIGNAL ENGINE — DARASA KUU
# ==============================================================================

class SignalEngine:
    """
    ============================================================================
    SignalEngine — Injini Kuu ya Signal (TJR Ultimate v4.0)
    ============================================================================

    Inatekeleza zaidi ya mbinu 65 za uchambuzi wa soko.
    Inajumuisha ICT, Wyckoff, SMT, VSA, Fibonacci, Elliott Wave, na zaidi.

    Vipengele vya kina:
    ─────────────────────────────────────────────────────────────────
    PARAMETERS:
        default_lookback (int)   : Mishumaa ya uchambuzi (default=150)
        min_bars_required (int)  : Mishumaa minima yanayohitajika (80)
        rsi_period (int)         : Kipindi cha RSI (14)
        rsi_ob / rsi_os (float)  : Overbought / Oversold thresholds
        atr_period (int)         : Kipindi cha ATR (14)
        confidence_temp (float)  : Sigmoid steepness kwa fusion (6.0)
        reversal_rcm_threshold   : RCM score ya reversal (65.0)
        strong_confidence (float): Threshold ya signal kali (0.62)
        weak_confidence (float)  : Threshold ya signal dhaifu (0.50)
        ob_body_multiplier       : Kizidishi cha OB body vs average (1.6)
        fvg_min_gap_atr_mult     : Kizidishi cha ATR kwa FVG ndogo (0.10)
        fvg_visit_limit (int)    : Kiwango cha juu cha FVG visits (3)
        kill_zone_only (bool)    : Ruhusu signals kill zones tu (False)
        verbose (bool)           : Logi za kina (False)

    MATUMIZI YA MSINGI:
        >>> engine = SignalEngine(default_lookback=150, verbose=True)
        >>> signal = engine.generate_signal(df, liquidity_snapshot=snap)
        >>> print(signal)

    MATUMIZI YA JINA:
        >>> rsi = engine.compute_rsi(df)
        >>> obs = engine.detect_orderblock(df, lookback=80)
        >>> rcm = engine.reversal_confluence_matrix(df, snap)
    ============================================================================
    """

    # -- KILL ZONES (UTC hours) ------------------------------------------------
    _KILL_ZONES: Dict[str, Tuple[int, int]] = {
        'ASIAN':       (0,  6),
        'LONDON_OPEN': (7,  10),
        'NY_OPEN':     (13, 16),
        'NY_LUNCH':    (12, 14),
        'LONDON_NY':   (12, 16),
    }

    def __init__(self,
                 default_lookback: int = 150,
                 min_bars_required: int = 80,
                 rsi_period: int = 14,
                 rsi_ob: float = 70.0,
                 rsi_os: float = 30.0,
                 atr_period: int = 14,
                 confidence_temp: float = 6.0,
                 reversal_rcm_threshold: float = 65.0,
                 strong_confidence: float = 0.62,
                 weak_confidence: float = 0.50,
                 ob_body_multiplier: float = 1.6,
                 fvg_min_gap_atr_mult: float = 0.10,
                 fvg_visit_limit: int = 3,
                 kill_zone_only: bool = False,
                 verbose: bool = False):

        self.default_lookback        = default_lookback
        self.min_bars_required       = min_bars_required
        self.rsi_period              = rsi_period
        self.rsi_ob                  = rsi_ob
        self.rsi_os                  = rsi_os
        self.atr_period              = atr_period
        self.confidence_temp         = confidence_temp
        self.reversal_rcm_threshold  = reversal_rcm_threshold
        self.strong_confidence       = max(strong_confidence, weak_confidence)
        self.weak_confidence         = min(strong_confidence, weak_confidence)
        self.ob_body_multiplier      = ob_body_multiplier
        self.fvg_min_gap_atr_mult    = fvg_min_gap_atr_mult
        self.fvg_visit_limit         = fvg_visit_limit
        self.kill_zone_only          = kill_zone_only
        self.verbose                 = verbose

        if verbose:
            logger.setLevel(logging.DEBUG)

    # ==========================================================================
    # ██ SEHEMU 1 — VIASHIRIA VYA MSINGI (CORE INDICATORS)
    # ==========================================================================

    def compute_atr(self, df: pd.DataFrame, period: Optional[int] = None) -> float:
        """
        Average True Range (ATR) — kipimo cha tete cha soko.

        Fomula:
            TR  = max(High-Low, |High-PrevClose|, |Low-PrevClose|)
            ATR = EMA(TR, period)

        RETURNS:
            float: Thamani ya ATR ya sasa (au wastani wa H-L kama data haitoshi)
        """
        p = period or self.atr_period
        if not _ok(df, p + 2):
            return float((df['high'] - df['low']).mean()) if _ok(df, 1) else 0.0001
        try:
            hi  = df['high'].values.astype(float)
            lo  = df['low'].values.astype(float)
            pc  = df['close'].shift(1).values.astype(float)
            tr  = np.nanmax(np.column_stack([hi - lo,
                                             np.abs(hi - pc),
                                             np.abs(lo - pc)]), axis=1)
            s = pd.Series(tr).rolling(p, min_periods=1).mean()
            return float(s.iloc[-1])
        except Exception:
            return float((df['high'] - df['low']).mean())

    def compute_atr_series(self, df: pd.DataFrame, period: Optional[int] = None) -> pd.Series:
        """Mfululizo kamili wa ATR (kwa kila mshumaa)."""
        p = period or self.atr_period
        if not _ok(df, p + 2):
            return pd.Series(dtype=float)
        try:
            hi = df['high'].values.astype(float)
            lo = df['low'].values.astype(float)
            pc = df['close'].shift(1).values.astype(float)
            tr = np.nanmax(np.column_stack([hi - lo,
                                            np.abs(hi - pc),
                                            np.abs(lo - pc)]), axis=1)
            return pd.Series(tr, index=df.index).rolling(p, min_periods=1).mean()
        except Exception:
            return pd.Series(dtype=float)

    def compute_rsi(self, df: pd.DataFrame, period: Optional[int] = None) -> float:
        """
        Relative Strength Index (RSI).

        Fomula:
            delta = close.diff()
            RS    = avg_gain / avg_loss
            RSI   = 100 - (100 / (1 + RS))

        RETURNS:
            float: RSI ya sasa (0-100). 50.0 ikiwa data haitoshi.
        """
        p = period or self.rsi_period
        if not _ok(df, p + 2):
            return 50.0
        try:
            d  = df['close'].diff()
            up = d.clip(lower=0).rolling(p, min_periods=1).mean()
            dn = (-d).clip(lower=0).rolling(p, min_periods=1).mean()
            lu, ld = float(up.iloc[-1]), float(dn.iloc[-1])
            if ld < 1e-12:
                return 100.0 if lu > 0 else 50.0
            return float(100.0 - 100.0 / (1.0 + lu / ld))
        except Exception:
            return 50.0

    def compute_rsi_series(self, df: pd.DataFrame, period: Optional[int] = None) -> pd.Series:
        """Mfululizo kamili wa RSI (kwa kila mshumaa)."""
        p = period or self.rsi_period
        if not _ok(df, p + 2):
            return pd.Series(np.full(len(df), 50.0), index=df.index)
        try:
            d  = df['close'].diff()
            up = d.clip(lower=0).rolling(p, min_periods=1).mean()
            dn = (-d).clip(lower=0).rolling(p, min_periods=1).mean()
            return 100.0 - 100.0 / (1.0 + up / (dn + 1e-10))
        except Exception:
            return pd.Series(np.full(len(df), 50.0), index=df.index)

    def compute_ema(self, df: pd.DataFrame, period: int = 50) -> float:
        """Exponential Moving Average ya close."""
        if not _ok(df, max(period // 2, 3)):
            return float(df['close'].iloc[-1]) if _ok(df, 1) else 0.0
        return float(df['close'].ewm(span=period, adjust=False).mean().iloc[-1])

    def compute_sma(self, df: pd.DataFrame, period: int = 20) -> float:
        """Simple Moving Average ya close."""
        if not _ok(df, 3):
            return float(df['close'].iloc[-1]) if _ok(df, 1) else 0.0
        return float(df['close'].rolling(period, min_periods=1).mean().iloc[-1])

    def compute_macd(self, df: pd.DataFrame,
                     fast: int = 12, slow: int = 26,
                     sig_p: int = 9) -> Dict[str, Any]:
        """
        MACD — Moving Average Convergence Divergence.

        Vipengele:
            macd      : EMA(fast) - EMA(slow)
            signal    : EMA(macd, sig_p)
            histogram : macd - signal
            bullish_cross : bullish crossover (macd kupita signal kwa upande wa juu)
            bearish_cross : bearish crossover

        RETURNS:
            dict: macd, signal, histogram, bullish_cross, bearish_cross
        """
        res = {'macd': 0.0, 'signal': 0.0, 'histogram': 0.0,
               'bullish_cross': False, 'bearish_cross': False,
               'above_zero': False, 'below_zero': False}
        if not _ok(df, slow + sig_p + 5):
            return res
        try:
            ef   = df['close'].ewm(span=fast, adjust=False).mean()
            es   = df['close'].ewm(span=slow, adjust=False).mean()
            ml   = ef - es
            sl_  = ml.ewm(span=sig_p, adjust=False).mean()
            hist = ml - sl_
            cm, cs = float(ml.iloc[-1]), float(sl_.iloc[-1])
            pm, ps = float(ml.iloc[-2]), float(sl_.iloc[-2])
            res.update({
                'macd': cm, 'signal': cs,
                'histogram': float(hist.iloc[-1]),
                'bullish_cross': pm < ps and cm >= cs,
                'bearish_cross': pm > ps and cm <= cs,
                'above_zero': cm > 0, 'below_zero': cm < 0,
                'histogram_growing': float(hist.iloc[-1]) > float(hist.iloc[-2]),
            })
            return res
        except Exception:
            return res

    def compute_stochastic(self, df: pd.DataFrame,
                           k: int = 14, d: int = 3) -> Dict[str, Any]:
        """
        Stochastic Oscillator.

        %K = (close - lowest_low) / (highest_high - lowest_low) * 100
        %D = SMA(%K, d)

        RETURNS:
            dict: k, d, overbought, oversold, cross_up, cross_down
        """
        res = {'k': 50.0, 'd': 50.0, 'overbought': False, 'oversold': False,
               'cross_up': False, 'cross_down': False}
        if not _ok(df, k + d + 3):
            return res
        try:
            lo_  = df['low'].rolling(k, min_periods=1).min()
            hi_  = df['high'].rolling(k, min_periods=1).max()
            kv   = 100.0 * (df['close'] - lo_) / (hi_ - lo_ + 1e-9)
            dv   = kv.rolling(d, min_periods=1).mean()
            kc, dc = float(kv.iloc[-1]), float(dv.iloc[-1])
            kp, dp = float(kv.iloc[-2]), float(dv.iloc[-2])
            res.update({'k': kc, 'd': dc,
                        'overbought': kc > 80 and dc > 80,
                        'oversold':   kc < 20 and dc < 20,
                        'cross_up':   kp < dp and kc >= dc and kc < 40,
                        'cross_down': kp > dp and kc <= dc and kc > 60})
            return res
        except Exception:
            return res

    def compute_bollinger_bands(self, df: pd.DataFrame,
                                period: int = 20, mult: float = 2.0) -> Dict[str, Any]:
        """
        Bollinger Bands.

        middle = SMA(close, period)
        upper  = middle + mult * std
        lower  = middle - mult * std

        RETURNS:
            dict: upper, middle, lower, bandwidth, percent_b,
                  squeeze, price_above_upper, price_below_lower
        """
        res = {'upper': 0.0, 'middle': 0.0, 'lower': 0.0, 'bandwidth': 0.0,
               'percent_b': 0.5, 'squeeze': False,
               'price_above_upper': False, 'price_below_lower': False}
        if not _ok(df, period + 3):
            return res
        try:
            mid  = df['close'].rolling(period, min_periods=1).mean()
            std  = df['close'].rolling(period, min_periods=1).std()
            up   = mid + mult * std
            lo_  = mid - mult * std
            cu   = float(up.iloc[-1])
            cl   = float(lo_.iloc[-1])
            cm   = float(mid.iloc[-1])
            cc   = float(df['close'].iloc[-1])
            bw   = _div(cu - cl, cm)
            pct  = _div(cc - cl, cu - cl)
            # BB squeeze detection
            avg_bw = float(((up - lo_) / mid).rolling(period, min_periods=1).mean().iloc[-1])
            res.update({'upper': cu, 'middle': cm, 'lower': cl,
                        'bandwidth': bw, 'percent_b': pct,
                        'squeeze': bw < avg_bw * 0.5,
                        'price_above_upper': cc > cu,
                        'price_below_lower': cc < cl})
            return res
        except Exception:
            return res

    def compute_vwap(self, df: pd.DataFrame) -> float:
        """
        VWAP — Volume Weighted Average Price.
        Inahitaji tick_volume. Ikiwa haipo, inarudisha EMA(20).

        RETURNS:
            float: VWAP ya sasa
        """
        if not _has(df, 'tick_volume') or not _ok(df, 5):
            return self.compute_ema(df, 20)
        try:
            tp  = (df['high'] + df['low'] + df['close']) / 3.0
            vol = df['tick_volume'].replace(0, 1).astype(float)
            return float((tp * vol).cumsum().iloc[-1] / vol.cumsum().iloc[-1])
        except Exception:
            return self.compute_ema(df, 20)

    def compute_adr(self, df: pd.DataFrame, period: int = 10) -> float:
        """
        ADR — Average Daily Range.
        Wastani wa upeo wa bei kwa siku (high-low) katika kipindi kilichopita.

        RETURNS:
            float: ADR
        """
        if not _ok(df, period + 2):
            return self.compute_atr(df) * 2.5
        try:
            return float((df['high'] - df['low']).rolling(period, min_periods=1).mean().iloc[-1])
        except Exception:
            return self.compute_atr(df) * 2.5

    # ==========================================================================
    # ██ SEHEMU 2 — SWING DETECTION NA MUUNDO WA SOKO
    # ==========================================================================

    def detect_swings(self, df: pd.DataFrame,
                      left: int = 3, right: int = 3) -> Tuple[List[int], List[int]]:
        """
        Tambua Swing Highs na Swing Lows.

        Swing High: mshumaa ambao una high kubwa kuliko mishumaa 'left'
                    ya kushoto na mishumaa 'right' ya kulia.
        Swing Low:  mshumaa ambao una low ndogo kuliko mishumaa 'left'
                    ya kushoto na mishumaa 'right' ya kulia.

        Inatumia scipy.signal.argrelextrema kama inapatikana (haraka zaidi),
        vinginevyo inatekeleza loop rahisi ya Python.

        PARAMETERS:
            df    : DataFrame yenye high, low
            left  : Idadi ya mishumaa ya kushoto (default=3)
            right : Idadi ya mishumaa ya kulia (default=3)

        RETURNS:
            Tuple[List[int], List[int]]:
                swing_highs_idx, swing_lows_idx
        """
        if not _ok(df, left + right + 1):
            return [], []
        h = df['high'].values.astype(float)
        l = df['low'].values.astype(float)
        n = len(h)
        if _SCIPY:
            order = max(left, right)
            sh = [i for i in argrelextrema(h, np.greater_equal, order=order)[0]
                  if left <= i < n - right]
            sl = [i for i in argrelextrema(l, np.less_equal,    order=order)[0]
                  if left <= i < n - right]
            return sh, sl
        sh, sl = [], []
        for i in range(left, n - right):
            if all(h[i] >= h[j] for j in range(i - left, i + right + 1) if j != i):
                sh.append(i)
            if all(l[i] <= l[j] for j in range(i - left, i + right + 1) if j != i):
                sl.append(i)
        return sh, sl

    def detect_mss(self, df: pd.DataFrame, lookback: int = 6) -> Optional[str]:
        """
        Market Structure Shift (MSS) — mabadiliko ya muundo wa soko.

        BUY MSS : close inafunga juu ya swing high ya karibu → trend shift bullish
        SELL MSS: close inafunga chini ya swing low ya karibu → trend shift bearish

        RETURNS:
            'BUY', 'SELL', au None
        """
        if not _ok(df, lookback + 3):
            return None
        try:
            prior = df.iloc[-(lookback + 2): -1]
            ph    = float(prior['high'].max())
            pl    = float(prior['low'].min())
            lc, pc = float(df['close'].iloc[-1]), float(df['close'].iloc[-2])
            if lc > ph and pc <= ph:
                return 'BUY'
            if lc < pl and pc >= pl:
                return 'SELL'
            return None
        except Exception:
            return None

    def detect_bos(self, df: pd.DataFrame, lookback: int = 50) -> Optional[str]:
        """
        Break of Structure (BOS) — kuvunjwa kwa muundo wa soko.

        BOS_UP   : high ya sasa inapita high ya juu zaidi katika lookback.
        BOS_DOWN : low ya sasa inaangusha chini ya low ya chini zaidi.

        RETURNS:
            'BOS_UP', 'BOS_DOWN', au None
        """
        if not _ok(df, lookback + 2):
            return None
        try:
            prior = df.iloc[-(lookback + 1):-1]
            ph    = float(prior['high'].max())
            pl    = float(prior['low'].min())
            if float(df['high'].iloc[-1]) > ph:
                return 'BOS_UP'
            if float(df['low'].iloc[-1]) < pl:
                return 'BOS_DOWN'
            return None
        except Exception:
            return None

    def detect_choch(self, df: pd.DataFrame, lookback: int = 30) -> Optional[str]:
        """
        Change of Character (CHoCH) — ishara ya mapema ya reversal.

        Bearish CHoCH : HH imetokea lakini bei imeangusha swing low → reversal
        Bullish CHoCH : LL imetokea lakini bei imepanda swing high → reversal

        RETURNS:
            'BULLISH_CHOCH', 'BEARISH_CHOCH', au None
        """
        if not _ok(df, lookback + 5):
            return None
        try:
            w  = df.iloc[-(lookback + 2):-2].reset_index(drop=True)
            sh, sl = self.detect_swings(w, left=3, right=3)
            if len(sh) < 2 or len(sl) < 2:
                return None
            lsh, psh = float(w.iloc[sh[-1]]['high']), float(w.iloc[sh[-2]]['high'])
            lsl, psl = float(w.iloc[sl[-1]]['low']),  float(w.iloc[sl[-2]]['low'])
            lc = float(df['close'].iloc[-1])
            if lsh > psh and lc < lsl:
                return 'BEARISH_CHOCH'
            if lsl < psl and lc > lsh:
                return 'BULLISH_CHOCH'
            return None
        except Exception:
            return None

    def classify_trend(self, df: pd.DataFrame, lookback: int = 60) -> str:
        """
        Ainisha hali ya mwelekeo wa soko.

        Inajumuisha swing patterns (HH/HL au LH/LL) na
        EMA vs SMA kama uthibitisho wa ziada.

        RETURNS:
            'UPTREND', 'DOWNTREND', 'RANGING', au 'TRANSITIONING'
        """
        if not _ok(df, lookback + 5):
            return 'RANGING'
        try:
            w = df.iloc[-lookback:]
            sh, sl = self.detect_swings(w, left=3, right=3)
            if len(sh) >= 2 and len(sl) >= 2:
                lsh, psh = float(w.iloc[sh[-1]]['high']), float(w.iloc[sh[-2]]['high'])
                lsl, psl = float(w.iloc[sl[-1]]['low']),  float(w.iloc[sl[-2]]['low'])
                if lsh > psh and lsl > psl:
                    return 'UPTREND'
                if lsh < psh and lsl < psl:
                    return 'DOWNTREND'
            em = self.compute_ema(df, 50)
            sm = self.compute_sma(df, 100)
            if em > sm * 1.001:
                return 'UPTREND'
            if em < sm * 0.999:
                return 'DOWNTREND'
            return 'RANGING'
        except Exception:
            return 'RANGING'

    def detect_hhhl(self, df: pd.DataFrame, lookback: int = 60) -> Dict[str, Any]:
        """
        Tambua pattern ya HH/HL (Uptrend) au LH/LL (Downtrend).

        HH_HL : Higher Highs + Higher Lows = UPTREND confirmed
        LH_LL : Lower Highs  + Lower Lows  = DOWNTREND confirmed
        HH_LL : Mixed (transition)
        LH_HL : Mixed (transition)

        RETURNS:
            dict: pattern, last_sh, prev_sh, last_sl, prev_sl
        """
        out = {'pattern': 'NONE', 'last_sh': None, 'prev_sh': None,
               'last_sl': None, 'prev_sl': None}
        if not _ok(df, lookback + 5):
            return out
        try:
            w = df.iloc[-lookback:]
            sh, sl = self.detect_swings(w, left=3, right=3)
            if len(sh) < 2 or len(sl) < 2:
                return out
            lsh, psh = float(w.iloc[sh[-1]]['high']), float(w.iloc[sh[-2]]['high'])
            lsl, psl = float(w.iloc[sl[-1]]['low']),  float(w.iloc[sl[-2]]['low'])
            if   lsh > psh and lsl > psl: pat = 'HH_HL'
            elif lsh < psh and lsl < psl: pat = 'LH_LL'
            elif lsh > psh and lsl < psl: pat = 'HH_LL'
            else:                          pat = 'LH_HL'
            out.update({'pattern': pat, 'last_sh': lsh, 'prev_sh': psh,
                        'last_sl': lsl, 'prev_sl': psl})
            return out
        except Exception:
            return out

    def detect_hl_lh_sequence(self, df: pd.DataFrame, lookback: int = 80) -> Dict[str, Any]:
        """
        Hesabu idadi ya HH, HL, LH, LL kwa mfululizo wote wa swings.

        Hutoa muktadha kamili wa muundo wa soko badala ya kutazama swings 2 tu.

        RETURNS:
            dict: hh_count, hl_count, lh_count, ll_count, trend_score, trend
        """
        out = {'hh_count': 0, 'hl_count': 0, 'lh_count': 0, 'll_count': 0,
               'trend_score': 0, 'trend': 'RANGING'}
        if not _ok(df, lookback + 5):
            return out
        try:
            w = df.iloc[-lookback:]
            sh, sl = self.detect_swings(w, left=3, right=3)
            hh = hl = lh = ll = 0
            for i in range(1, len(sh)):
                curr_h = float(w.iloc[sh[i]]['high'])
                prev_h = float(w.iloc[sh[i - 1]]['high'])
                if curr_h > prev_h: hh += 1
                else:               lh += 1
            for i in range(1, len(sl)):
                curr_l = float(w.iloc[sl[i]]['low'])
                prev_l = float(w.iloc[sl[i - 1]]['low'])
                if curr_l > prev_l: hl += 1
                else:               ll += 1
            score = (hh + hl) - (lh + ll)
            if   score >= 2:  trend = 'UPTREND'
            elif score <= -2: trend = 'DOWNTREND'
            else:             trend = 'RANGING'
            out.update({'hh_count': hh, 'hl_count': hl, 'lh_count': lh,
                        'll_count': ll, 'trend_score': score, 'trend': trend})
            return out
        except Exception:
            return out

    # ==========================================================================
    # ██ SEHEMU 3 — CANDLE PATTERNS (25+)
    # ==========================================================================

    def detect_doji(self, df: pd.DataFrame,
                    body_pct: float = 0.05) -> Dict[str, Any]:
        """
        Doji — mwili mdogo (open ≈ close) unaashiria kusita.

        Aina 4:
            STANDARD     : mwili mdogo, wicks sawa
            GRAVESTONE   : wick ndefu juu, lw ndogo — bearish
            DRAGONFLY    : wick ndefu chini, uw ndogo — bullish
            LONG_LEGGED  : wicks ndefu pande zote mbili

        PARAMETERS:
            df        : DataFrame
            body_pct  : Uwiano wa juu wa mwili (default=0.05 = 5%)

        RETURNS:
            dict: is_doji, doji_type, strength (0-1)
        """
        out = {'is_doji': False, 'doji_type': 'NONE', 'strength': 0.0}
        if not _ok(df, 2):
            return out
        try:
            r    = df.iloc[-1]
            tr   = float(r['high'] - r['low'])
            if tr < 1e-9:
                return out
            body = abs(float(r['close'] - r['open']))
            br   = _div(body, tr)
            if br > body_pct:
                return out
            uw = float(r['high'] - max(r['close'], r['open']))
            lw = float(min(r['close'], r['open']) - r['low'])
            if   uw > tr * 0.70 and lw < tr * 0.10: dtype = 'GRAVESTONE'
            elif lw > tr * 0.70 and uw < tr * 0.10: dtype = 'DRAGONFLY'
            elif uw > tr * 0.35 and lw > tr * 0.35: dtype = 'LONG_LEGGED'
            else:                                    dtype = 'STANDARD'
            out.update({'is_doji': True, 'doji_type': dtype,
                        'strength': float(1.0 - br / max(body_pct, 0.001))})
            return out
        except Exception:
            return out

    def detect_hammer_star(self, df: pd.DataFrame) -> Dict[str, Any]:
        """
        Hammer / Shooting Star / Inverted Hammer / Hanging Man.

        Hammer (bullish):       wick ndefu chini, mwili juu, katika downtrend
        Shooting Star (bearish): wick ndefu juu, mwili chini, katika uptrend
        Inverted Hammer:        wick ndefu juu, downtrend (bullish reversal)
        Hanging Man:            wick ndefu chini, uptrend (bearish reversal)

        RETURNS:
            dict: pattern, direction, strength
        """
        out = {'pattern': 'NONE', 'direction': 'NONE', 'strength': 0.0}
        if not _ok(df, 4):
            return out
        try:
            r    = df.iloc[-1]
            tr   = float(r['high'] - r['low'])
            if tr < 1e-9:
                return out
            bt   = max(float(r['close']), float(r['open']))
            bb   = min(float(r['close']), float(r['open']))
            body = bt - bb
            uw   = float(r['high']) - bt
            lw   = bb - float(r['low'])
            br   = _div(body, tr)
            if br > 0.45:
                return out  # mwili mkubwa sana — si pattern
            trend = self.classify_trend(df, 20)
            # Hammer / Hanging Man (lw ndefu)
            if lw >= 2.0 * body and uw <= body * 0.4:
                if trend == 'DOWNTREND':
                    out.update({'pattern': 'HAMMER', 'direction': 'BUY',
                                'strength': min(1.0, float(lw / tr))})
                else:
                    out.update({'pattern': 'HANGING_MAN', 'direction': 'SELL',
                                'strength': min(1.0, float(lw / tr) * 0.75)})
            # Shooting Star / Inverted Hammer (uw ndefu)
            elif uw >= 2.0 * body and lw <= body * 0.4:
                if trend == 'UPTREND':
                    out.update({'pattern': 'SHOOTING_STAR', 'direction': 'SELL',
                                'strength': min(1.0, float(uw / tr))})
                else:
                    out.update({'pattern': 'INVERTED_HAMMER', 'direction': 'BUY',
                                'strength': min(1.0, float(uw / tr) * 0.75)})
            return out
        except Exception:
            return out

    def detect_engulfing(self, df: pd.DataFrame) -> Optional[str]:
        """
        Bullish / Bearish Engulfing.

        Bullish: mshumaa wa sasa (bullish) unafunika kabisa mwili wa uliotangulia (bearish).
        Bearish: kinyume.

        RETURNS:
            'BULL', 'BEAR', au None
        """
        if not _ok(df, 3):
            return None
        try:
            p, c = df.iloc[-2], df.iloc[-1]
            pbl  = min(float(p['open']), float(p['close']))
            pbh  = max(float(p['open']), float(p['close']))
            cbl  = min(float(c['open']), float(c['close']))
            cbh  = max(float(c['open']), float(c['close']))
            if p['close'] < p['open'] and c['close'] > c['open'] and cbl < pbl and cbh > pbh:
                return 'BULL'
            if p['close'] > p['open'] and c['close'] < c['open'] and cbl < pbl and cbh > pbh:
                return 'BEAR'
            return None
        except Exception:
            return None

    def detect_pin_bar(self, df: pd.DataFrame,
                       wick_ratio: float = 0.60) -> Dict[str, Any]:
        """
        Pin Bar (Pinocchio Bar) — wick ndefu upande mmoja.

        Criteria:
            - Wick moja >= wick_ratio * total_range
            - Wick hiyo ni angalau mara 2 ya wick upande mwingine
            - Mwili < 35% ya range

        RETURNS:
            dict: is_pin_bar, direction, strength
        """
        out = {'is_pin_bar': False, 'direction': 'NONE', 'strength': 0.0}
        if not _ok(df, 2):
            return out
        try:
            r  = df.iloc[-1]
            tr = float(r['high'] - r['low'])
            if tr < 1e-9:
                return out
            bt = max(float(r['close']), float(r['open']))
            bb = min(float(r['close']), float(r['open']))
            uw = float(r['high']) - bt
            lw = bb - float(r['low'])
            br = _div(bt - bb, tr)
            if br > 0.40:
                return out
            if lw / tr >= wick_ratio and lw >= uw * 2:
                out.update({'is_pin_bar': True, 'direction': 'BUY',
                            'strength': float(lw / tr)})
            elif uw / tr >= wick_ratio and uw >= lw * 2:
                out.update({'is_pin_bar': True, 'direction': 'SELL',
                            'strength': float(uw / tr)})
            return out
        except Exception:
            return out

    def detect_morning_evening_star(self, df: pd.DataFrame) -> Optional[str]:
        """
        Morning Star (bullish) / Evening Star (bearish) — pattern ya mishumaa 3.

        Morning Star: big bearish → small/doji → big bullish (close > mid ya c1)
        Evening Star: big bullish → small/doji → big bearish (close < mid ya c1)

        RETURNS:
            'MORNING_STAR', 'EVENING_STAR', au None
        """
        if not _ok(df, 5):
            return None
        try:
            c1, c2, c3 = df.iloc[-3], df.iloc[-2], df.iloc[-1]
            atr = self.compute_atr(df)
            th  = atr * 0.35
            b1  = abs(float(c1['close']) - float(c1['open']))
            b2  = abs(float(c2['close']) - float(c2['open']))
            b3  = abs(float(c3['close']) - float(c3['open']))
            mid1 = (float(c1['open']) + float(c1['close'])) / 2
            if (c1['close'] < c1['open'] and b1 >= th and b2 <= th * 0.5
                    and c3['close'] > c3['open'] and b3 >= th * 0.5
                    and float(c3['close']) > mid1):
                return 'MORNING_STAR'
            if (c1['close'] > c1['open'] and b1 >= th and b2 <= th * 0.5
                    and c3['close'] < c3['open'] and b3 >= th * 0.5
                    and float(c3['close']) < mid1):
                return 'EVENING_STAR'
            return None
        except Exception:
            return None

    def detect_three_candle_pattern(self, df: pd.DataFrame) -> Optional[str]:
        """
        Three White Soldiers / Three Black Crows.

        Soldiers  : mishumaa 3 mfululizo ya bullish, kila moja inafungua ndani
                    ya mwili wa iliyotangulia na kufunga juu zaidi.
        Black Crows: kinyume.

        RETURNS:
            'THREE_WHITE_SOLDIERS', 'THREE_BLACK_CROWS', au None
        """
        if not _ok(df, 5):
            return None
        try:
            c1, c2, c3 = df.iloc[-3], df.iloc[-2], df.iloc[-1]
            atr = self.compute_atr(df)
            th  = atr * 0.30
            b   = [abs(float(ci['close']) - float(ci['open'])) for ci in [c1, c2, c3]]
            if (c1['close'] > c1['open'] and c2['close'] > c2['open'] and c3['close'] > c3['open']
                    and all(bi > th for bi in b)
                    and float(c2['close']) > float(c1['close'])
                    and float(c3['close']) > float(c2['close'])):
                return 'THREE_WHITE_SOLDIERS'
            if (c1['close'] < c1['open'] and c2['close'] < c2['open'] and c3['close'] < c3['open']
                    and all(bi > th for bi in b)
                    and float(c2['close']) < float(c1['close'])
                    and float(c3['close']) < float(c2['close'])):
                return 'THREE_BLACK_CROWS'
            return None
        except Exception:
            return None

    def detect_inside_bar(self, df: pd.DataFrame) -> Dict[str, Any]:
        """
        Inside Bar — mshumaa wa ndani kabisa ya mama bar.

        Ishara ya kupungua kwa nguvu — mara nyingi hutangulia mwelekeo mkubwa.
        Muundo huu unafanya kazi vizuri zaidi katika soko lenye mwelekeo.

        RETURNS:
            dict: is_inside_bar, bias, strength (0-1)
        """
        out = {'is_inside_bar': False, 'bias': 'NONE', 'strength': 0.0}
        if not _ok(df, 3):
            return out
        try:
            m, ins = df.iloc[-2], df.iloc[-1]
            if float(ins['high']) <= float(m['high']) and float(ins['low']) >= float(m['low']):
                mr = float(m['high'] - m['low'])
                ir = float(ins['high'] - ins['low'])
                s  = float(1.0 - _div(ir, mr))
                b  = 'BUY' if float(m['close']) > float(m['open']) else 'SELL'
                out.update({'is_inside_bar': True, 'bias': b, 'strength': s})
            return out
        except Exception:
            return out

    def detect_harami(self, df: pd.DataFrame) -> Optional[str]:
        """
        Harami — mshumaa mdogo wa ndani una mwelekeo tofauti na mama.

        Bullish Harami: mama bearish, mtoto bullish
        Bearish Harami: mama bullish, mtoto bearish

        RETURNS:
            'BULLISH_HARAMI', 'BEARISH_HARAMI', au None
        """
        if not _ok(df, 3):
            return None
        try:
            p, c = df.iloc[-2], df.iloc[-1]
            pbl  = min(float(p['open']), float(p['close']))
            pbh  = max(float(p['open']), float(p['close']))
            cbl  = min(float(c['open']), float(c['close']))
            cbh  = max(float(c['open']), float(c['close']))
            if not (cbl >= pbl and cbh <= pbh):
                return None
            if p['close'] < p['open'] and c['close'] > c['open']:
                return 'BULLISH_HARAMI'
            if p['close'] > p['open'] and c['close'] < c['open']:
                return 'BEARISH_HARAMI'
            return None
        except Exception:
            return None

    def detect_tweezer(self, df: pd.DataFrame,
                       tol_pct: float = 0.0003) -> Optional[str]:
        """
        Tweezer Bottom (bullish) / Top (bearish).

        Lows / highs zinazofanana kwa mishumaa miwili mfululizo.
        Thamani 'tol_pct' ni uvumilivu wa tofauti ya asilimia (default 0.03%).

        RETURNS:
            'TWEEZER_BOTTOM', 'TWEEZER_TOP', au None
        """
        if not _ok(df, 3):
            return None
        try:
            p, c = df.iloc[-2], df.iloc[-1]
            mid  = (float(p['high']) + float(p['low'])) / 2
            tol  = mid * tol_pct
            if (abs(float(p['low']) - float(c['low'])) <= tol
                    and p['close'] < p['open'] and c['close'] > c['open']):
                return 'TWEEZER_BOTTOM'
            if (abs(float(p['high']) - float(c['high'])) <= tol
                    and p['close'] > p['open'] and c['close'] < c['open']):
                return 'TWEEZER_TOP'
            return None
        except Exception:
            return None

    def detect_marubozu(self, df: pd.DataFrame,
                        max_wick_pct: float = 0.05) -> Optional[str]:
        """
        Marubozu — mshumaa wenye mwili mkubwa, wicks ndogo/hazipo.

        Bullish Marubozu: nguvu safi ya ununuzi — hakuna udhaifu.
        Bearish Marubozu: nguvu safi ya uuzaji — hakuna wasiwasi.

        RETURNS:
            'BULLISH_MARUBOZU', 'BEARISH_MARUBOZU', au None
        """
        if not _ok(df, 2):
            return None
        try:
            r  = df.iloc[-1]
            tr = float(r['high'] - r['low'])
            if tr < 1e-9:
                return None
            uw = float(r['high'] - max(r['close'], r['open']))
            lw = float(min(r['close'], r['open']) - r['low'])
            if _div(uw + lw, tr) > max_wick_pct:
                return None
            return 'BULLISH_MARUBOZU' if r['close'] > r['open'] else 'BEARISH_MARUBOZU'
        except Exception:
            return None

    def detect_dark_cloud_piercing(self, df: pd.DataFrame) -> Optional[str]:
        """
        Dark Cloud Cover / Piercing Pattern — mishumaa miwili.

        Dark Cloud Cover (bearish): mshumaa mkubwa bullish, kisha bearish
                                    unaofunika > 50% ya mwili wa awali.
        Piercing Pattern (bullish): kinyume.

        RETURNS:
            'DARK_CLOUD_COVER', 'PIERCING_PATTERN', au None
        """
        if not _ok(df, 3):
            return None
        try:
            p, c = df.iloc[-2], df.iloc[-1]
            atr  = self.compute_atr(df)
            pb   = abs(float(p['close']) - float(p['open']))
            cb   = abs(float(c['close']) - float(c['open']))
            if pb < atr * 0.4 or cb < atr * 0.3:
                return None
            pmid = (float(p['open']) + float(p['close'])) / 2
            # Dark Cloud Cover
            if (p['close'] > p['open'] and c['close'] < c['open']
                    and float(c['open']) > float(p['high'])
                    and float(p['open']) < float(c['close']) < pmid):
                return 'DARK_CLOUD_COVER'
            # Piercing Pattern
            if (p['close'] < p['open'] and c['close'] > c['open']
                    and float(c['open']) < float(p['low'])
                    and pmid < float(c['close']) < float(p['open'])):
                return 'PIERCING_PATTERN'
            return None
        except Exception:
            return None

    def detect_abandoned_baby(self, df: pd.DataFrame) -> Optional[str]:
        """
        Abandoned Baby (bullish/bearish) — doji yenye gap pande zote mbili.

        Bullish: bearish candle → gap chini + doji → gap juu + bullish candle
        Bearish: bullish candle → gap juu + doji → gap chini + bearish candle

        RETURNS:
            'BULL_ABANDONED_BABY', 'BEAR_ABANDONED_BABY', au None
        """
        if not _ok(df, 5):
            return None
        try:
            c1, c2, c3 = df.iloc[-3], df.iloc[-2], df.iloc[-1]
            atr  = self.compute_atr(df)
            b2   = abs(float(c2['close']) - float(c2['open']))
            if b2 > atr * 0.2:
                return None  # c2 si doji
            # Bullish
            if (c1['close'] < c1['open']
                    and float(c2['high']) < float(c1['low'])
                    and float(c3['low']) > float(c2['high'])
                    and c3['close'] > c3['open']):
                return 'BULL_ABANDONED_BABY'
            # Bearish
            if (c1['close'] > c1['open']
                    and float(c2['low']) > float(c1['high'])
                    and float(c3['high']) < float(c2['low'])
                    and c3['close'] < c3['open']):
                return 'BEAR_ABANDONED_BABY'
            return None
        except Exception:
            return None

    def detect_spinning_top(self, df: pd.DataFrame) -> bool:
        """
        Spinning Top — mwili mdogo, wicks pande zote sawa.
        Inaashiria usawa wa nguvu — kutokuwa na mwelekeo wazi.

        RETURNS:
            bool
        """
        if not _ok(df, 2):
            return False
        try:
            r  = df.iloc[-1]
            tr = float(r['high'] - r['low'])
            if tr < 1e-9:
                return False
            bt = max(float(r['close']), float(r['open']))
            bb = min(float(r['close']), float(r['open']))
            uw = float(r['high']) - bt
            lw = bb - float(r['low'])
            body = bt - bb
            return (body < tr * 0.30 and
                    uw > tr * 0.20 and lw > tr * 0.20 and
                    abs(uw - lw) < tr * 0.20)
        except Exception:
            return False

    def detect_all_candle_patterns(self, df: pd.DataFrame) -> Dict[str, Any]:
        """
        Tambua PATTERNS ZOTE za mishumaa kwa wakati mmoja.

        Inarudi kamusi yenye matokeo ya kila pattern ili kuepuka
        kuhesabu mara nyingi wakati wa fusion.

        RETURNS:
            dict ya pattern_name → matokeo
        """
        return {
            'doji':           self.detect_doji(df),
            'hammer_star':    self.detect_hammer_star(df),
            'engulfing':      self.detect_engulfing(df),
            'pin_bar':        self.detect_pin_bar(df),
            'morning_evening':self.detect_morning_evening_star(df),
            'three_candle':   self.detect_three_candle_pattern(df),
            'inside_bar':     self.detect_inside_bar(df),
            'harami':         self.detect_harami(df),
            'tweezer':        self.detect_tweezer(df),
            'marubozu':       self.detect_marubozu(df),
            'dark_cloud':     self.detect_dark_cloud_piercing(df),
            'abandoned_baby': self.detect_abandoned_baby(df),
            'spinning_top':   self.detect_spinning_top(df),
        }

    def candle_pattern_score(self, df: pd.DataFrame) -> Tuple[float, float, List[str]]:
        """
        Fupisha alama za patterns zote kuwa (buy_score, sell_score, reasons).

        Kila pattern ina uzito wake kulingana na nguvu yake ya kihistoria.

        RETURNS:
            Tuple[float, float, List[str]]:
                buy_score, sell_score, orodha ya sababu
        """
        buy_sc, sell_sc = 0.0, 0.0
        reasons: List[str] = []
        try:
            p = self.detect_all_candle_patterns(df)
            # Doji
            doji = p.get('doji', {})
            if doji.get('is_doji'):
                if doji['doji_type'] == 'DRAGONFLY':
                    buy_sc += 5.0; reasons.append('DOJI_DRAGONFLY')
                elif doji['doji_type'] == 'GRAVESTONE':
                    sell_sc += 5.0; reasons.append('DOJI_GRAVESTONE')
                else:
                    buy_sc += 1.5; sell_sc += 1.5; reasons.append('DOJI')
            # Hammer/Star
            hs = p.get('hammer_star', {})
            if hs.get('direction') == 'BUY':
                w = 8.0 if hs.get('pattern') == 'HAMMER' else 5.0
                buy_sc += w * float(hs.get('strength', 0.5))
                reasons.append(f"CANDLE_{hs.get('pattern','HAMMER')}")
            elif hs.get('direction') == 'SELL':
                w = 8.0 if hs.get('pattern') == 'SHOOTING_STAR' else 5.0
                sell_sc += w * float(hs.get('strength', 0.5))
                reasons.append(f"CANDLE_{hs.get('pattern','STAR')}")
            # Engulfing
            eng = p.get('engulfing')
            if eng == 'BULL':   buy_sc  += 9.0; reasons.append('ENGULFING_BULL')
            elif eng == 'BEAR': sell_sc += 9.0; reasons.append('ENGULFING_BEAR')
            # Pin Bar
            pb = p.get('pin_bar', {})
            if pb.get('is_pin_bar'):
                v = 10.0 * float(pb.get('strength', 0.5))
                if pb['direction'] == 'BUY':   buy_sc  += v; reasons.append('PIN_BAR_BULL')
                else:                          sell_sc += v; reasons.append('PIN_BAR_BEAR')
            # Morning/Evening Star
            mes = p.get('morning_evening')
            if mes == 'MORNING_STAR': buy_sc  += 11.0; reasons.append('MORNING_STAR')
            elif mes == 'EVENING_STAR': sell_sc += 11.0; reasons.append('EVENING_STAR')
            # Three Candle
            tc = p.get('three_candle')
            if tc == 'THREE_WHITE_SOLDIERS': buy_sc  += 8.0; reasons.append('THREE_SOLDIERS')
            elif tc == 'THREE_BLACK_CROWS':  sell_sc += 8.0; reasons.append('THREE_CROWS')
            # Inside Bar
            ib = p.get('inside_bar', {})
            if ib.get('is_inside_bar'):
                if ib['bias'] == 'BUY':   buy_sc  += 4.0; reasons.append('INSIDE_BAR_BULL')
                else:                     sell_sc += 4.0; reasons.append('INSIDE_BAR_BEAR')
            # Harami
            har = p.get('harami')
            if har == 'BULLISH_HARAMI': buy_sc  += 6.0; reasons.append('HARAMI_BULL')
            elif har == 'BEARISH_HARAMI': sell_sc += 6.0; reasons.append('HARAMI_BEAR')
            # Tweezer
            tw = p.get('tweezer')
            if tw == 'TWEEZER_BOTTOM': buy_sc  += 7.0; reasons.append('TWEEZER_BOTTOM')
            elif tw == 'TWEEZER_TOP':  sell_sc += 7.0; reasons.append('TWEEZER_TOP')
            # Marubozu
            mar = p.get('marubozu')
            if mar == 'BULLISH_MARUBOZU': buy_sc  += 6.0; reasons.append('MARUBOZU_BULL')
            elif mar == 'BEARISH_MARUBOZU': sell_sc += 6.0; reasons.append('MARUBOZU_BEAR')
            # Dark Cloud / Piercing
            dc = p.get('dark_cloud')
            if dc == 'DARK_CLOUD_COVER':  sell_sc += 8.0; reasons.append('DARK_CLOUD')
            elif dc == 'PIERCING_PATTERN': buy_sc  += 8.0; reasons.append('PIERCING')
            # Abandoned Baby
            ab = p.get('abandoned_baby')
            if ab == 'BULL_ABANDONED_BABY': buy_sc  += 9.0; reasons.append('ABANDONED_BABY_BULL')
            elif ab == 'BEAR_ABANDONED_BABY': sell_sc += 9.0; reasons.append('ABANDONED_BABY_BEAR')
        except Exception as e:
            logger.debug("candle_pattern_score error: %s", e)
        return buy_sc, sell_sc, reasons

    # ==========================================================================
    # ██ SEHEMU 4 — ICT CONCEPTS (FVG, IFVG, BPR, OB, BREAKERS, PO3)
    # ==========================================================================

    def detect_fvg(self, df: pd.DataFrame,
                   depth: int = 3) -> Dict[str, Any]:
        """
        Fair Value Gap (FVG) — pengo la thamani halisi.

        Bullish FVG: high ya c(i-2) < low ya c(i)  — eneo la kununua
        Bearish FVG: low ya c(i-2) > high ya c(i)  — eneo la kuuza

        Inakagua pia idadi ya 'visits' (mara ngapi bei imerudia eneo),
        na inazingatia limit ya fvg_visit_limit.

        PARAMETERS:
            df    : DataFrame
            depth : Mshumaa wa middle (default=3 → a=i-4, b=i-3, c=i-2)

        RETURNS:
            dict:
                exists    (bool)  : FVG ipo
                type      (str)   : 'bull' au 'bear'
                valid     (bool)  : Bado haijatembelewa kupita kiasi
                range     (tuple) : (low, high) ya FVG
                visits    (int)   : Idadi ya kurudi
                gap_size  (float) : Ukubwa wa pengo
                atr_ratio (float) : gap / ATR
                fvg_class (str)   : 'A' (kubwa) au 'B' (ndogo)
        """
        empty = {'exists': False, 'type': None, 'valid': False, 'range': None,
                 'visits': 0, 'gap_size': 0.0, 'atr_ratio': 0.0, 'fvg_class': 'NONE'}
        if not _ok(df, depth + 3):
            return empty
        try:
            a  = df.iloc[-(depth + 2)]
            c  = df.iloc[-1]
            atr = self.compute_atr(df)
            min_gap = atr * self.fvg_min_gap_atr_mult
            # Body extremes ya mshumaa a
            aH = float(max(a['open'], a['close']))
            aL = float(min(a['open'], a['close']))
            cH = float(max(c['open'], c['close']))
            cL = float(min(c['open'], c['close']))
            # Bullish FVG
            if aH < cL and (cL - aH) > min_gap:
                gap   = cL - aH
                mask  = (df['low'] <= cL) & (df['high'] >= aH)
                vis   = int(mask.sum())
                valid = vis <= self.fvg_visit_limit
                cls   = 'A' if _div(gap, atr) >= 0.30 else 'B'
                return {'exists': True, 'type': 'bull', 'valid': valid,
                        'range': (aH, cL), 'visits': vis,
                        'gap_size': float(gap), 'atr_ratio': float(_div(gap, atr)),
                        'fvg_class': cls}
            # Bearish FVG
            if aL > cH and (aL - cH) > min_gap:
                gap   = aL - cH
                mask  = (df['low'] <= aL) & (df['high'] >= cH)
                vis   = int(mask.sum())
                valid = vis <= self.fvg_visit_limit
                cls   = 'A' if _div(gap, atr) >= 0.30 else 'B'
                return {'exists': True, 'type': 'bear', 'valid': valid,
                        'range': (cH, aL), 'visits': vis,
                        'gap_size': float(gap), 'atr_ratio': float(_div(gap, atr)),
                        'fvg_class': cls}
            return empty
        except Exception as e:
            logger.debug("FVG error: %s", e)
            return empty

    def detect_ifvg(self, df: pd.DataFrame, search_depth: int = 15) -> bool:
        """
        Inverted FVG (IFVG) — FVG iliyogeuzwa.

        Hutokea wakati bei inarudi ndani ya FVG iliyokuwepo, inafunga nje,
        kisha FVG hiyo sasa inafanya kazi kama kizuizi cha mwelekeo tofauti.

        RETURNS:
            bool: True kama IFVG ipo sasa
        """
        if not _ok(df, search_depth + 5):
            return False
        try:
            for i in range(3, search_depth):
                sub = df.iloc[:-(i)]
                if len(sub) < 5:
                    continue
                fvg = self.detect_fvg(sub)
                if not fvg['exists'] or fvg['visits'] == 0:
                    continue
                lc = float(df['close'].iloc[-1])
                if fvg['type'] == 'bull' and fvg['range'] and lc > fvg['range'][1]:
                    return True
                if fvg['type'] == 'bear' and fvg['range'] and lc < fvg['range'][0]:
                    return True
            return False
        except Exception:
            return False

    def detect_bpr(self, df: pd.DataFrame, window: int = 25) -> bool:
        """
        Balanced Price Range (BPR) — maeneo ya FVG zinazoingilia.

        Inaashiria eneo la usawa mkubwa wa taasisi ambapo wanunuzi
        na wauzaji wanakutana — mwelekeo mkali mara nyingi hutokea baadaye.

        RETURNS:
            bool: True kama BPR ipo
        """
        if not _ok(df, window + 5):
            return False
        try:
            ranges = []
            for i in range(3, window):
                if i + 2 >= len(df):
                    continue
                sub = df.iloc[:-(i)]
                fvg = self.detect_fvg(sub)
                if fvg['exists'] and fvg['range']:
                    ranges.append(fvg['range'])
            for i in range(len(ranges)):
                for j in range(i + 1, len(ranges)):
                    lo = max(ranges[i][0], ranges[j][0])
                    hi = min(ranges[i][1], ranges[j][1])
                    if lo < hi:
                        return True
            return False
        except Exception:
            return False

    def detect_orderblocks(self, df: pd.DataFrame,
                           lookback: int = 100) -> List[Dict[str, Any]]:
        """
        Tambua Order Blocks (OB) — maeneo ya amri za taasisi.

        Order Block ni mshumaa (au kundi) wenye mwili mkubwa sana
        unaotangulia mwendo mkali wa bei. Bei mara nyingi inarudi
        kujaribu OB kabla ya kuendelea (OB Retest).

        Uainishaji:
            Type A : strength > 3.5x average — nguvu ya juu kabisa
            Type B : strength 2.5-3.5x       — nguvu ya kati
            Type C : strength 1.6-2.5x       — nguvu ya chini

        PARAMETERS:
            df       : DataFrame
            lookback : Mishumaa ya nyuma (default=100)

        RETURNS:
            List[dict]: OBs zilizopangwa kwa nguvu (kubwa kwanza)
                        Kila OB ina: type, high, low, strength,
                        touches, age, ob_class
        """
        if not _ok(df, lookback + 5):
            return []
        try:
            w    = df.iloc[-(lookback + 1):-1].reset_index(drop=True)
            body = (w['close'] - w['open']).abs()
            avg  = body.rolling(20, min_periods=5).mean()
            obs  = []
            for i in range(5, len(w) - 2):
                bv = float(body.iloc[i])
                av = float(avg.iloc[i]) if not np.isnan(avg.iloc[i]) else 0.0
                if av <= 0 or bv < self.ob_body_multiplier * av:
                    continue
                otype    = 'bull' if float(w.loc[i, 'close']) > float(w.loc[i, 'open']) else 'bear'
                strength = _div(bv, av)
                ob_class = ('A' if strength > 3.5 else
                            'B' if strength > 2.5 else 'C')
                post     = w.iloc[i + 1:]
                touches  = int(((post['low'] <= w.loc[i, 'high']) &
                                (post['high'] >= w.loc[i, 'low'])).sum())
                obs.append({
                    'type':     otype,
                    'high':     float(w.loc[i, 'high']),
                    'low':      float(w.loc[i, 'low']),
                    'mid':      float((w.loc[i, 'high'] + w.loc[i, 'low']) / 2),
                    'body':     bv,
                    'strength': strength,
                    'touches':  touches,
                    'age':      len(w) - i,
                    'ob_class': ob_class,
                    'idx':      i,
                })
            obs.sort(key=lambda o: (o['strength'], -o['age']), reverse=True)
            return obs
        except Exception as e:
            logger.debug("OB error: %s", e)
            return []

    def is_ob_retest(self, df: pd.DataFrame, ob: Dict[str, Any]) -> bool:
        """
        Angalia kama bei inarejea kwenye OB (retest) kwa mwelekeo unaotarajiwa.

        Criteria:
        1. Bei iko ndani ya eneo la OB
        2. Kuna rejection candle (close upande wa nje ya OB)
        3. ATR rejection iko angalau 0.3 * ATR

        RETURNS:
            bool: True kama retest halisi imetokea
        """
        if not ob or not _ok(df, 4):
            return False
        try:
            last = df.iloc[-1]
            atr  = self.compute_atr(df)
            in_r = (float(last['low'])  <= float(ob['high']) and
                    float(last['high']) >= float(ob['low']))
            if not in_r:
                return False
            if ob['type'] == 'bull':
                return (float(last['close']) > float(ob['high']) * 0.998 and
                        float(last['close']) - float(last['low']) > 0.3 * atr)
            else:
                return (float(last['close']) < float(ob['low']) * 1.002 and
                        float(last['high']) - float(last['close']) > 0.3 * atr)
        except Exception:
            return False

    def detect_breaker_blocks(self, df: pd.DataFrame,
                              lookback: int = 80) -> List[Dict[str, Any]]:
        """
        Breaker Blocks — OB zilizovunjwa na kugeuzwa.

        Mchakato:
        1. OB inaundwa (mshumaa mkubwa)
        2. Bei inavunja OB kwa nguvu (flip)
        3. Bei inarudi tena eneo la OB (retest ya flip zone)
        4. OB sasa inafanya kazi kama kizuizi cha mwelekeo tofauti

        Breaker blocks ni signals kali sana za ICT kwa sababu
        zinaonyesha taasisi zilibadilisha mkakati wao.

        RETURNS:
            List[dict]: Breakers zilizotambuliwa
        """
        if not _ok(df, lookback + 5):
            return []
        try:
            obs      = self.detect_orderblocks(df, lookback=lookback)
            atr      = self.compute_atr(df)
            breakers = []
            for ob in obs:
                w    = df.iloc[-(lookback + 1):-1]
                idx  = ob.get('idx', 0)
                post = w.iloc[idx + 1:] if idx + 1 < len(w) else pd.DataFrame()
                if post.empty:
                    continue
                flipped = False
                if ob['type'] == 'bull' and float(post['high'].max()) > ob['high'] + ob['body'] * 0.1:
                    flipped = True
                if ob['type'] == 'bear' and float(post['low'].min()) < ob['low'] - ob['body'] * 0.1:
                    flipped = True
                if not flipped:
                    continue
                retests = int(((post['low'] <= ob['high']) & (post['high'] >= ob['low'])).sum())
                if retests >= 1:
                    b = ob.copy()
                    b.update({'breaker': True, 'retests': retests,
                              'flip_type': 'bear' if ob['type'] == 'bull' else 'bull'})
                    breakers.append(b)
            return breakers
        except Exception as e:
            logger.debug("Breaker error: %s", e)
            return []

    def detect_po3(self, df: pd.DataFrame,
                   lookback: int = 80) -> Dict[str, Any]:
        """
        Power of Three (PO3) — Accumulate → Manipulate → Distribute.

        Muundo wa PO3 ni moja ya dhana muhimu zaidi za ICT:

        1. ACCUMULATION: bei inakusanywa (range ndogo) — taasisi inajaza
        2. MANIPULATION: bei inasogezwa kwa njia ya uongo (stop hunt)
        3. DISTRIBUTION: bei inasambazwa kuelekea lengo halisi

        Ugunduzi: mishumaa 3 ya nguvu mfuatano ambapo c1 ≈ c3 (upande)
                  na c2 ina mwelekeo tofauti.

        RETURNS:
            dict: po3, type (UP/DOWN), confidence, indices
        """
        out = {'po3': False, 'type': None, 'confidence': 0.0, 'indices': []}
        if not _ok(df, lookback + 5):
            return out
        try:
            w      = df.iloc[-(lookback + 1):-1].reset_index(drop=True)
            body   = (w['close'] - w['open']).abs()
            avg_b  = body.rolling(10, min_periods=1).mean()
            impls  = [i for i in range(2, len(w) - 1)
                      if not np.isnan(avg_b.iloc[i]) and avg_b.iloc[i] > 0
                      and body.iloc[i] > self.ob_body_multiplier * float(avg_b.iloc[i])]
            if len(impls) >= 3:
                lt   = impls[-3:]
                dirs = ['UP' if float(w.loc[i, 'close']) > float(w.loc[i, 'open']) else 'DOWN'
                        for i in lt]
                if dirs[0] == dirs[2] != dirs[1]:
                    conf = min(1.0, float(len(impls)) / 6)
                    out.update({'po3': True, 'type': dirs[0],
                                'confidence': conf, 'indices': lt})
            return out
        except Exception:
            return out

    def detect_premium_discount(self, df: pd.DataFrame,
                                lookback: Optional[int] = None) -> Dict[str, Any]:
        """
        Premium / Discount Zone Detector.

        Premium  : bei iko juu ya 80% ya range ya sasa — taasisi inaelekea kuuza
        Discount : bei iko chini ya 20% ya range — taasisi inaelekea kununua
        Equilibrium: 50% — katikati ya range

        OTE (Optimal Trade Entry): 61.8% - 78.6% ya range

        RETURNS:
            dict: zone, pd_ratio, premium_level, discount_level,
                  equilibrium, range_high, range_low
        """
        lb = lookback or self.default_lookback
        empty = {'zone': 'UNKNOWN', 'pd_ratio': 0.5, 'premium_level': None,
                 'discount_level': None, 'equilibrium': None, 'ote_zone': None}
        if not _ok(df, lb + 2):
            return empty
        try:
            rec = df.iloc[-(lb + 1):-1]
            rh  = float(rec['high'].max())
            rl  = float(rec['low'].min())
            rng = rh - rl
            if rng < 1e-9:
                return empty
            lp  = float(df['close'].iloc[-1])
            pdr = _div(lp - rl, rng)
            if   pdr >= 0.80: zone = 'PREMIUM'
            elif pdr <= 0.20: zone = 'DISCOUNT'
            elif 0.45 <= pdr <= 0.55: zone = 'EQUILIBRIUM'
            elif pdr > 0.55:  zone = 'UPPER_HALF'
            else:             zone = 'LOWER_HALF'
            equil   = rl + rng * 0.50
            prem_lv = rl + rng * 0.80
            disc_lv = rl + rng * 0.20
            ote_lo  = rl + rng * 0.618
            ote_hi  = rl + rng * 0.786
            return {
                'zone':          zone,
                'pd_ratio':      float(pdr),
                'premium_level': float(prem_lv),
                'discount_level':float(disc_lv),
                'equilibrium':   float(equil),
                'range_high':    float(rh),
                'range_low':     float(rl),
                'ote_zone':      (float(ote_lo), float(ote_hi)),
                'ote_active':    bool(ote_lo <= lp <= ote_hi),
            }
        except Exception:
            return empty

    # ==========================================================================
    # ██ SEHEMU 5 — WYCKOFF ANALYSIS
    # ==========================================================================

    def detect_wyckoff_phase(self, df: pd.DataFrame,
                             lookback: int = 200) -> Dict[str, Any]:
        """
        Uchambuzi wa Awamu ya Wyckoff.

        Wyckoff (1930s) alibainisha kwamba taasisi zinafanya kazi
        kupitia awamu 4 zinazoweza kutabiriwa:

        ACCUMULATION : taasisi zinakusanya hisa kimya kimya
        MARKUP       : bei inapanda baada ya accumulation
        DISTRIBUTION : taasisi zinauza hisa kimya kimya
        MARKDOWN     : bei inashuka baada ya distribution

        Viashiria vya kina:
        - SC (Selling Climax) / BC (Buying Climax)
        - AR (Automatic Rally / Reaction)
        - ST (Secondary Test)
        - LPS (Last Point of Support) / LPSY (Last Point of Supply)
        - SOS (Sign of Strength) / SOW (Sign of Weakness)
        - Spring / Upthrust

        RETURNS:
            dict: phase, confidence, events, key_levels, spring_detected,
                  upthrust_detected, range_percent
        """
        out = {'phase': 'UNKNOWN', 'confidence': 0.0, 'events': [],
               'key_levels': {}, 'spring_detected': False, 'upthrust_detected': False}
        if not _ok(df, lookback + 10):
            return out
        try:
            w   = df.iloc[-lookback:].reset_index(drop=True)
            atr = self.compute_atr(df)
            n   = len(w)
            rh  = float(w['high'].max())
            rl  = float(w['low'].min())
            rng = rh - rl

            # --- Hesabu volume stats ---
            has_vol = 'tick_volume' in w.columns
            vol     = w['tick_volume'].astype(float) if has_vol else pd.Series(np.ones(n))
            avg_vol = float(vol.mean())

            # --- Tafuta climax bars (volume * 2 + big body) ---
            climaxes = []
            body = (w['close'] - w['open']).abs()
            for i in range(n):
                if float(vol.iloc[i]) > avg_vol * 1.8 and float(body.iloc[i]) > atr * 0.8:
                    d = 'BULL' if float(w.iloc[i]['close']) > float(w.iloc[i]['open']) else 'BEAR'
                    climaxes.append({'idx': i, 'direction': d,
                                     'price': float(w.iloc[i]['close'])})

            # --- Hesabu upeo wa mwendo ---
            price_ch   = float(w['close'].iloc[-1] - w['close'].iloc[0])
            atr_units  = _div(rng, atr)
            range_pct  = _div(abs(price_ch), rng)

            # --- Ainisha awamu ---
            conf = 0.0
            phase = 'UNKNOWN'
            events = []

            if atr_units < 5 and range_pct < 0.35:
                # Tunaweza kuwa accumulation au distribution
                first_half = w.iloc[:n // 2]
                fh_trend   = float(first_half['close'].iloc[-1] - first_half['close'].iloc[0])
                if fh_trend < -atr:
                    phase = 'ACCUMULATION'; conf = 0.62
                else:
                    phase = 'DISTRIBUTION'; conf = 0.62

                # SC / BC detection
                for cl in climaxes[:3]:
                    if phase == 'ACCUMULATION' and cl['direction'] == 'BEAR':
                        events.append('SELLING_CLIMAX'); conf = min(0.85, conf + 0.10)
                    elif phase == 'DISTRIBUTION' and cl['direction'] == 'BULL':
                        events.append('BUYING_CLIMAX'); conf = min(0.85, conf + 0.10)

            elif price_ch > atr * 3:
                phase = 'MARKUP'; conf = 0.72
                events.append('SOS')
            elif price_ch < -atr * 3:
                phase = 'MARKDOWN'; conf = 0.72
                events.append('SOW')

            # --- Spring / Upthrust ---
            spring = False; upthrust = False
            if _ok(df, 5):
                last_low  = float(df['low'].iloc[-1])
                last_high = float(df['high'].iloc[-1])
                last_close= float(df['close'].iloc[-1])
                if (last_low < rl and last_close > rl and
                        (last_close - last_low) > atr * 0.5):
                    spring = True; events.append('SPRING')
                    if phase == 'ACCUMULATION': conf = min(0.92, conf + 0.15)
                if (last_high > rh and last_close < rh and
                        (last_high - last_close) > atr * 0.5):
                    upthrust = True; events.append('UPTHRUST')
                    if phase == 'DISTRIBUTION': conf = min(0.92, conf + 0.15)

            out.update({
                'phase': phase, 'confidence': float(conf),
                'events': list(set(events)),
                'key_levels': {'range_high': float(rh), 'range_low': float(rl)},
                'spring_detected': spring, 'upthrust_detected': upthrust,
                'range_percent': float(range_pct), 'atr_units': float(atr_units),
            })
            return out
        except Exception as e:
            logger.debug("Wyckoff error: %s", e)
            return out

    # ==========================================================================
    # ██ SEHEMU 6 — SUPPLY & DEMAND ZONES
    # ==========================================================================

    def detect_supply_demand_zones(self, df: pd.DataFrame,
                                   lookback: int = 150) -> Dict[str, Any]:
        """
        Tambua Maeneo ya Supply na Demand.

        Supply Zone : maeneo ambapo bei ilisogea chini kwa nguvu (base + drop)
        Demand Zone : maeneo ambapo bei ilisogea juu kwa nguvu (base + rally)

        Mfumo wa kugundua:
        1. Pata impulse move (mshumaa mkubwa)
        2. Angalia kama kuna 'base' (mishumaa ndogo 2-5) kabla yake
        3. Hesabu strength (body ratio) na freshness (retouches)

        Sifa za Zone A (bora):
            - Strength > 2.5x
            - Retouches ≤ 1 (fresh)
            - Age < 50 mishumaa

        RETURNS:
            dict: supply_zones, demand_zones (kila zone ina high, low,
                  strength, retouches, age, zone_class)
        """
        out = {'supply_zones': [], 'demand_zones': []}
        if not _ok(df, lookback + 5):
            return out
        try:
            w    = df.iloc[-lookback:].reset_index(drop=True)
            body = (w['close'] - w['open']).abs()
            avg  = float(body.rolling(10, min_periods=1).mean().iloc[-1])
            atr  = self.compute_atr(df)

            for i in range(5, len(w) - 3):
                bv = float(body.iloc[i])
                if bv < avg * 1.5:
                    continue
                strength = _div(bv, avg)
                # Angalia base (mishumaa 2-5 kabla)
                base_s   = max(0, i - 5)
                base     = w.iloc[base_s:i]
                base_rng = float(base['high'].max() - base['low'].min())
                if base_rng > atr * 2.0:
                    continue  # base kubwa sana
                zh = float(base['high'].max())
                zl = float(base['low'].min())
                post     = w.iloc[i + 1:]
                touches  = int(((post['low'] <= zh) & (post['high'] >= zl)).sum())
                zclass   = ('A' if strength > 2.5 and touches <= 1 else
                            'B' if strength > 1.8 and touches <= 2 else 'C')
                entry    = {
                    'high': zh, 'low': zl, 'mid': (zh + zl) / 2,
                    'strength': float(strength), 'retouches': touches,
                    'age': len(w) - i, 'zone_class': zclass,
                }
                if float(w.iloc[i]['close']) > float(w.iloc[i]['open']):
                    out['demand_zones'].append(entry)
                else:
                    out['supply_zones'].append(entry)

            out['supply_zones'].sort(key=lambda z: (z['zone_class'],
                                                    -z['strength']), reverse=False)
            out['demand_zones'].sort(key=lambda z: (z['zone_class'],
                                                    -z['strength']), reverse=False)
            return out
        except Exception as e:
            logger.debug("SD zones error: %s", e)
            return out

    def sd_retest_check(self, df: pd.DataFrame,
                        zones: Dict[str, Any]) -> Dict[str, Any]:
        """
        Angalia kama bei iko karibu na Supply au Demand zone (potential retest).

        RETURNS:
            dict: near_zone (bool), zone_type, direction, zone_class, zone
        """
        out = {'near_zone': False, 'zone_type': 'NONE',
               'direction': 'NONE', 'zone_class': 'C', 'zone': None}
        if not zones:
            return out
        try:
            lp  = float(df['close'].iloc[-1])
            atr = self.compute_atr(df)
            tol = atr * 0.5
            for z in zones.get('demand_zones', [])[:5]:
                if z['low'] - tol <= lp <= z['high'] + tol:
                    out.update({'near_zone': True, 'zone_type': 'DEMAND',
                                'direction': 'BUY', 'zone_class': z.get('zone_class', 'C'),
                                'zone': z})
                    return out
            for z in zones.get('supply_zones', [])[:5]:
                if z['low'] - tol <= lp <= z['high'] + tol:
                    out.update({'near_zone': True, 'zone_type': 'SUPPLY',
                                'direction': 'SELL', 'zone_class': z.get('zone_class', 'C'),
                                'zone': z})
                    return out
            return out
        except Exception:
            return out

    # ==========================================================================
    # ██ SEHEMU 7 — SMT DIVERGENCES
    # ==========================================================================

    def detect_rsi_divergence(self, df: pd.DataFrame) -> Dict[str, bool]:
        """
        Divergence ya RSI dhidi ya Bei.

        Bullish Divergence (classic):
            Bei inaendelea kushuka (LL) lakini RSI inafanya HL
            → nguvu ya kushuka inapungua → uwezekano wa reversal bullish

        Bearish Divergence (classic):
            Bei inaendelea kupanda (HH) lakini RSI inafanya LH
            → nguvu ya kupanda inapungua → uwezekano wa reversal bearish

        RETURNS:
            dict: bull_div, bear_div
        """
        out = {'bull_div': False, 'bear_div': False}
        if not _ok(df, self.rsi_period + 20):
            return out
        try:
            sh, sl = self.detect_swings(df, left=5, right=3)
            rsi    = self.compute_rsi_series(df)
            if len(sl) >= 2:
                i1, i2 = sl[-1], sl[-2]
                if float(df['low'].iloc[i1]) < float(df['low'].iloc[i2]) and \
                   float(rsi.iloc[i1]) > float(rsi.iloc[i2]):
                    out['bull_div'] = True
            if len(sh) >= 2:
                i1, i2 = sh[-1], sh[-2]
                if float(df['high'].iloc[i1]) > float(df['high'].iloc[i2]) and \
                   float(rsi.iloc[i1]) < float(rsi.iloc[i2]):
                    out['bear_div'] = True
            return out
        except Exception:
            return out

    def detect_hidden_divergence(self, df: pd.DataFrame) -> Dict[str, bool]:
        """
        Hidden Divergence — ishara ya kuendelea kwa trend.

        Hidden Bullish: Bei inafanya HL, RSI inafanya LL
            → Uptrend inaendelea licha ya pullback

        Hidden Bearish: Bei inafanya LH, RSI inafanya HH
            → Downtrend inaendelea licha ya bounce

        RETURNS:
            dict: bull_hidden, bear_hidden
        """
        out = {'bull_hidden': False, 'bear_hidden': False}
        if not _ok(df, self.rsi_period + 20):
            return out
        try:
            sh, sl = self.detect_swings(df, left=5, right=3)
            rsi    = self.compute_rsi_series(df)
            if len(sl) >= 2:
                i1, i2 = sl[-1], sl[-2]
                if (float(df['low'].iloc[i1]) > float(df['low'].iloc[i2]) and
                        float(rsi.iloc[i1]) < float(rsi.iloc[i2])):
                    out['bull_hidden'] = True
            if len(sh) >= 2:
                i1, i2 = sh[-1], sh[-2]
                if (float(df['high'].iloc[i1]) < float(df['high'].iloc[i2]) and
                        float(rsi.iloc[i1]) > float(rsi.iloc[i2])):
                    out['bear_hidden'] = True
            return out
        except Exception:
            return out

    def detect_volume_divergence(self, df: pd.DataFrame) -> Dict[str, bool]:
        """
        Volume vs Price Divergence.

        Bear div : Bei inapanda lakini volume inashuka → nguvu haipo
        Bull div : Bei inashuka lakini volume inashuka → uuzaji umekwisha

        RETURNS:
            dict: bull_div, bear_div
        """
        out = {'bull_div': False, 'bear_div': False}
        if not _ok(df, 30) or not _has(df, 'tick_volume'):
            return out
        try:
            pc  = float(df['close'].diff().rolling(10).sum().iloc[-1])
            vol = df['tick_volume'].astype(float)
            v1  = float(vol.iloc[-10:].mean())
            v2  = float(vol.iloc[-20:-10].mean())
            if pc > 0 and v1 < v2 * 0.80:
                out['bear_div'] = True
            if pc < 0 and v1 < v2 * 0.80:
                out['bull_div'] = True
            return out
        except Exception:
            return out

    def detect_pair_smt(self, df_main: pd.DataFrame,
                        df_ref: pd.DataFrame) -> Dict[str, Any]:
        """
        SMT Divergence kati ya jozi mbili (pair-to-pair).

        Mfano: EURUSD inafanya LL lakini GBPUSD haifanyi LL
               → SMT bullish divergence kwa EURUSD

        PARAMETERS:
            df_main : DataFrame ya jozi ya msingi
            df_ref  : DataFrame ya jozi ya reference (mara nyingi USD pair)

        RETURNS:
            dict: divergence, direction, correlation, type
        """
        out = {'divergence': False, 'direction': 'NONE', 'correlation': 0.0}
        if not _ok(df_main, 40) or not _ok(df_ref, 40):
            return out
        try:
            r1 = float(df_main['close'].pct_change().rolling(30).sum().iloc[-1])
            r2 = float(df_ref['close'].pct_change().rolling(30).sum().iloc[-1])
            corr = float(df_main['close'].pct_change().tail(30).corr(
                         df_ref['close'].pct_change().tail(30)))
            if r1 * r2 < 0 and abs(r1) > 0.001 and abs(r2) > 0.001:
                out.update({'divergence': True, 'correlation': corr,
                            'direction': 'BUY' if r1 < 0 else 'SELL',
                            'type': 'SMT_PAIR'})
            out['correlation'] = corr
            return out
        except Exception:
            return out

    # ==========================================================================
    # ██ SEHEMU 8 — FIBONACCI CONFLUENCE
    # ==========================================================================

    def compute_fibonacci_levels(self, df: pd.DataFrame,
                                 lookback: int = 100) -> Dict[str, Any]:
        """
        Hesabu Viwango vya Fibonacci kutoka kwa swing ya hivi karibuni.

        Viwango muhimu:
            23.6%, 38.2%, 50%, 61.8% (Golden Ratio), 78.6%
            Extensions: 127.2%, 161.8%

        OTE (Optimal Trade Entry Zone) = 61.8% hadi 78.6%
        Hii ndiyo eneo bora la ICT kwa kuingia biashara baada ya pullback.

        RETURNS:
            dict: levels (dict), ote_zone, swing_direction,
                  swing_high, swing_low, range
        """
        out = {'levels': {}, 'ote_zone': None, 'swing_direction': 'NONE',
               'swing_high': None, 'swing_low': None, 'range': 0.0}
        if not _ok(df, lookback + 5):
            return out
        try:
            w  = df.iloc[-lookback:]
            sh, sl = self.detect_swings(w, left=4, right=4)
            if not sh or not sl:
                return out
            lsh_i = sh[-1]; lsl_i = sl[-1]
            H = float(w.iloc[lsh_i]['high'])
            L = float(w.iloc[lsl_i]['low'])
            rng = H - L
            if rng < 1e-9:
                return out
            swing_dir = 'BEARISH' if lsh_i > lsl_i else 'BULLISH'
            ratios = {
                '0%': 0.0, '23.6%': 0.236, '38.2%': 0.382,
                '50%': 0.5, '61.8%': 0.618, '78.6%': 0.786,
                '100%': 1.0, '127.2%': 1.272, '161.8%': 1.618,
            }
            levels = {}
            for lbl, r in ratios.items():
                if swing_dir == 'BULLISH':
                    levels[lbl] = float(H - r * rng)  # retracement chini
                else:
                    levels[lbl] = float(L + r * rng)  # retracement juu
            ote_lo = min(levels['61.8%'], levels['78.6%'])
            ote_hi = max(levels['61.8%'], levels['78.6%'])
            lp     = float(df['close'].iloc[-1])
            out.update({
                'levels': levels, 'swing_direction': swing_dir,
                'swing_high': float(H), 'swing_low': float(L),
                'range': float(rng),
                'ote_zone': {'low': ote_lo, 'high': ote_hi},
                'in_ote': bool(ote_lo <= lp <= ote_hi),
                'nearest_level': min(ratios.keys(),
                                     key=lambda k: abs(levels[k] - lp),
                                     default=None),
            })
            return out
        except Exception:
            return out

    def fib_confluence_check(self, df: pd.DataFrame) -> Dict[str, Any]:
        """
        Angalia kama bei iko karibu na viwango muhimu vya Fibonacci.

        KEY LEVELS: 38.2%, 50%, 61.8%, 78.6%
        OTE CHECK: 61.8%-78.6% range

        RETURNS:
            dict: at_fib, nearest_fib, in_ote, direction
        """
        out = {'at_fib': False, 'nearest_fib': None,
               'in_ote': False, 'direction': 'NONE'}
        if not _ok(df, 50):
            return out
        try:
            fib = self.compute_fibonacci_levels(df)
            if not fib['levels']:
                return out
            lp  = float(df['close'].iloc[-1])
            atr = self.compute_atr(df)
            tol = atr * 0.5
            key = ['38.2%', '50%', '61.8%', '78.6%']
            for lbl in key:
                lv = fib['levels'].get(lbl)
                if lv and abs(lp - lv) <= tol:
                    out.update({'at_fib': True, 'nearest_fib': (lbl, lv),
                                'direction': fib['swing_direction']})
                    break
            out['in_ote'] = bool(fib.get('in_ote', False))
            return out
        except Exception:
            return out

    # ==========================================================================
    # ██ SEHEMU 9 — VSA (VOLUME SPREAD ANALYSIS)
    # ==========================================================================

    def detect_vsa(self, df: pd.DataFrame) -> Dict[str, bool]:
        """
        VSA — Volume Spread Analysis.

        Uchambuzi wa uhusiano kati ya spread (range) ya mshumaa
        na volume yake ili kuelewa nguvu ya soka au udhaifu wake.

        Patterns 6:
        ─────────────────────────────────────────────────
        no_demand     : Bei inapanda lakini vol ndogo + close karibu low
                        → nguvu ya kupanda haipo (BUY haifai)
        no_supply     : Bei inashuka lakini vol ndogo + close karibu high
                        → nguvu ya kushuka haipo (SELL haifai)
        upthrust      : Wick kubwa juu, vol kubwa, close chini ya high
                        → wanunuzi wa fake wamekwama
        selling_climax: Spike chini, vol kubwa sana, kisha reversal juu
                        → uuzaji umekwisha (BUY setup)
        buying_climax : Spike juu, vol kubwa sana, kisha reversal chini
                        → ununuzi umekwisha (SELL setup)
        test          : Vol ndogo sana, mshumaa mdogo — supply test imefaulu
        ─────────────────────────────────────────────────

        RETURNS:
            dict: no_demand, no_supply, upthrust, selling_climax,
                  buying_climax, test
        """
        out = {'no_demand': False, 'no_supply': False, 'upthrust': False,
               'selling_climax': False, 'buying_climax': False, 'test': False}
        if not _ok(df, 5) or not _has(df, 'tick_volume'):
            return out
        try:
            r    = df.iloc[-1]
            p    = df.iloc[-2]
            vol  = df['tick_volume'].astype(float)
            avg  = float(vol.rolling(10, min_periods=1).mean().iloc[-1])
            cv   = float(r['tick_volume'])
            tr   = float(r['high'] - r['low'])
            mid  = (float(r['high']) + float(r['low'])) / 2
            body = abs(float(r['close']) - float(r['open']))
            atr  = self.compute_atr(df)
            # No Demand
            if (float(r['high']) > float(p['high']) and
                    cv < avg * 0.70 and float(r['close']) < mid):
                out['no_demand'] = True
            # No Supply
            if (float(r['low']) < float(p['low']) and
                    cv < avg * 0.70 and float(r['close']) > mid):
                out['no_supply'] = True
            # Upthrust
            if (float(r['high']) > float(p['high']) and
                    float(r['close']) < float(p['high']) and cv > avg * 1.5):
                out['upthrust'] = True
            # Selling Climax
            if (float(r['low']) < float(p['low']) * 0.998 and
                    r['close'] > r['open'] and cv > avg * 2.0):
                out['selling_climax'] = True
            # Buying Climax
            if (float(r['high']) > float(p['high']) * 1.002 and
                    r['close'] < r['open'] and cv > avg * 2.0 and
                    float(r['close']) < mid):
                out['buying_climax'] = True
            # Test
            if cv < avg * 0.40 and body < atr * 0.30:
                out['test'] = True
            return out
        except Exception:
            return out

    # ==========================================================================
    # ██ SEHEMU 10 — CISD, INDUCEMENT, TURTLE SOUP
    # ==========================================================================

    def detect_cisd(self, df: pd.DataFrame) -> Optional[str]:
        """
        CISD — Change in State of Delivery (ICT).

        Mshumaa mkubwa (delivery bar) unaofuatiwa na mishumaa ndogo
        inayobaki ndani ya mwili wake — ishara ya mabadiliko ya mwelekeo.

        RETURNS:
            'BULL', 'BEAR', au None
        """
        if not _ok(df, 5):
            return None
        try:
            big = df.iloc[-3]
            s1  = df.iloc[-2]
            s2  = df.iloc[-1]
            avg = float((df['close'] - df['open']).abs().rolling(10, min_periods=1).mean().iloc[-3])
            bb  = abs(float(big['close']) - float(big['open']))
            if bb < 1.4 * avg:
                return None
            in_big = (float(s1['high']) <= float(big['high']) and
                      float(s1['low'])  >= float(big['low'])  and
                      float(s2['high']) <= float(big['high']) and
                      float(s2['low'])  >= float(big['low']))
            if not in_big:
                return None
            return 'BULL' if float(big['close']) > float(big['open']) else 'BEAR'
        except Exception:
            return None

    def detect_inducement(self, df: pd.DataFrame,
                          lookback: int = 50) -> Dict[str, Any]:
        """
        Inducement — bei inayovutia wafanyabiashara wadogo kwenye positions
        kabla ya reversal ya taasisi.

        Dalili: swing ndogo zaidi (minor HH au minor LL) mara tu kabla ya mwelekeo mkali.
        Wafanyabiashara wadogo wanaingia na wanakwama pale taasisi wanapogeuka.

        RETURNS:
            dict: induced (bool), direction, strength (0-1)
        """
        out = {'induced': False, 'direction': 'NONE', 'strength': 0.0}
        if not _ok(df, lookback + 5):
            return out
        try:
            w   = df.iloc[-lookback:]
            sh, sl = self.detect_swings(w, left=3, right=3)
            atr = self.compute_atr(df)
            if len(sh) >= 3:
                l1 = float(w.iloc[sh[-1]]['high'])
                l2 = float(w.iloc[sh[-2]]['high'])
                l3 = float(w.iloc[sh[-3]]['high'])
                if 0 < (l1 - l2) < atr * 0.5 and l2 <= l3:
                    out.update({'induced': True, 'direction': 'SELL',
                                'strength': float(_div(l1 - l2, atr))})
            if len(sl) >= 3 and not out['induced']:
                l1 = float(w.iloc[sl[-1]]['low'])
                l2 = float(w.iloc[sl[-2]]['low'])
                l3 = float(w.iloc[sl[-3]]['low'])
                if 0 < (l2 - l1) < atr * 0.5 and l2 >= l3:
                    out.update({'induced': True, 'direction': 'BUY',
                                'strength': float(_div(l2 - l1, atr))})
            return out
        except Exception:
            return out

    def detect_turtle_soup(self, df: pd.DataFrame,
                           lookback: int = 20) -> Optional[str]:
        """
        Turtle Soup Pattern — reversal baada ya false breakout ya swing.

        Wafanyabiashara wa Turtle (1980s) walifuata breakouts.
        Taasisi mara nyingi zinasogeza bei kidogo nje ya swing
        ili kuwaangusha Turtles kisha zinaendelea mwelekeo tofauti.

        Hii inaitwa pia "Liquidity Grab" au "Stop Hunt" katika ICT.

        RETURNS:
            'BUY' (baada ya false breakdown) au 'SELL' au None
        """
        if not _ok(df, lookback + 5):
            return None
        try:
            prior = df.iloc[-(lookback + 1):-1]
            sh    = float(prior['high'].max())
            sl    = float(prior['low'].min())
            last  = df.iloc[-1]
            atr   = self.compute_atr(df)
            rej   = atr * 0.40
            # Turtle Soup BUY: false breakdown, kisha inarudi juu
            if (float(last['low']) < sl and float(last['close']) > sl
                    and (float(last['close']) - float(last['low'])) > rej):
                return 'BUY'
            # Turtle Soup SELL: false breakout, kisha inarudi chini
            if (float(last['high']) > sh and float(last['close']) < sh
                    and (float(last['high']) - float(last['close'])) > rej):
                return 'SELL'
            return None
        except Exception:
            return None

    # ==========================================================================
    # ██ SEHEMU 11 — ELLIOTT WAVE BASICS
    # ==========================================================================

    def detect_elliott_wave(self, df: pd.DataFrame,
                            lookback: int = 100) -> Dict[str, Any]:
        """
        Uchambuzi wa Msingi wa Elliott Wave.

        Nadharia ya Elliott Wave (1930s) inasema kwamba bei inasogea
        kwa mawimbi yanayoweza kutabiriwa:

        Impulse (5 waves): 1↑ 2↓ 3↑ 4↓ 5↑  (au kinyume kwa downtrend)
        Corrective (3 waves): A↓ B↑ C↓ (au kinyume)

        Mfumo huu wa msingi unahesabu:
        - Idadi ya swings zilizopita
        - Uwiano wa mwendo (Fibonacci ratios kati ya waves)
        - Uwezekano wa kuwa katika wave fulani

        KANUNI ZA MSINGI:
            - Wave 2 haizidi asili ya Wave 1
            - Wave 3 ni mara nyingi ndefu zaidi
            - Wave 4 haizidi eneo la top ya Wave 1
            - Wave 5 = wave 1 * 1.0 hadi 1.618 (kawaida)

        RETURNS:
            dict: wave_count, likely_wave, type, impulse_probability,
                  corrective_probability, next_bias
        """
        out = {'wave_count': 0, 'likely_wave': 'UNKNOWN', 'type': 'UNKNOWN',
               'impulse_prob': 0.0, 'corrective_prob': 0.0, 'next_bias': 'NEUTRAL'}
        if not _ok(df, lookback + 10):
            return out
        try:
            w = df.iloc[-lookback:]
            sh, sl = self.detect_swings(w, left=5, right=5)
            all_pivots = sorted([(i, 'H') for i in sh] + [(i, 'L') for i in sl])
            if len(all_pivots) < 3:
                return out
            wave_count = len(all_pivots)
            out['wave_count'] = wave_count
            # Hesabu mwendo kati ya pivots
            diffs = []
            for k in range(1, len(all_pivots)):
                i1, t1 = all_pivots[k - 1]
                i2, t2 = all_pivots[k]
                if t2 == 'H':
                    diffs.append(float(w.iloc[i2]['high'] - w.iloc[i1]['low']))
                else:
                    diffs.append(float(w.iloc[i2]['low'] - w.iloc[i1]['high']))
            if not diffs:
                return out
            # Wave identification kwa modular arithmetic
            pos = wave_count % 8  # 5 impulse + 3 corrective
            wave_map = {0: 'WAVE_1', 1: 'WAVE_2', 2: 'WAVE_3', 3: 'WAVE_4',
                        4: 'WAVE_5', 5: 'WAVE_A', 6: 'WAVE_B', 7: 'WAVE_C'}
            likely = wave_map.get(pos, 'UNKNOWN')
            # Hesabu uwezekano
            last_pivots = all_pivots[-5:] if len(all_pivots) >= 5 else all_pivots
            last_types  = [t for _, t in last_pivots]
            if last_types.count('H') != last_types.count('L'):
                imp = 0.70
            else:
                imp = 0.45
            corr = 1.0 - imp
            next_bias = 'NEUTRAL'
            if likely in ('WAVE_2', 'WAVE_4', 'WAVE_B'):
                next_bias = 'BUY' if all_pivots[-1][1] == 'L' else 'SELL'
            elif likely in ('WAVE_1', 'WAVE_3', 'WAVE_5'):
                next_bias = 'SELL' if all_pivots[-1][1] == 'H' else 'BUY'
            out.update({'likely_wave': likely, 'type': 'IMPULSE' if imp > 0.5 else 'CORRECTIVE',
                        'impulse_prob': float(imp), 'corrective_prob': float(corr),
                        'next_bias': next_bias})
            return out
        except Exception:
            return out

    # ==========================================================================
    # ██ SEHEMU 12 — MOMENTUM INDICATORS
    # ==========================================================================

    def displacement_momentum_ratio(self, df: pd.DataFrame,
                                    candles: int = 5) -> float:
        """
        DMR — Displacement Momentum Ratio.

        Uwiano wa mshumaa mkubwa zaidi na wastani wa mishumaa yote.
        DMR > 2.0 = msukumo mkali wa mwelekeo.

        RETURNS:
            float: DMR (0.0 → ∞)
        """
        if not _ok(df, candles + 5):
            return 0.0
        try:
            recent = df.iloc[-(candles + 1):-1]
            ranges = (recent['high'] - recent['low']).values
            max_r  = float(np.max(ranges))
            avg_r  = float(np.mean(ranges))
            return float(_div(max_r, avg_r))
        except Exception:
            return 0.0

    def reaction_velocity_index(self, df: pd.DataFrame,
                                lookback: int = 10) -> float:
        """
        RVI — Reaction Velocity Index.

        Kasi ya bei kurudi baada ya spike kubwa.
        RVI kubwa = rejection kali (bei ilirudi haraka).

        RETURNS:
            float: RVI (0.0 → ∞)
        """
        if not _ok(df, lookback + 5):
            return 0.0
        try:
            w = df.iloc[-(lookback + 1):-1].reset_index(drop=True)
            max_wick = 0.0
            max_idx  = None
            for i, row in w.iterrows():
                wick = float(row['high'] - row['low']) - abs(float(row['close'] - row['open']))
                if wick > max_wick:
                    max_wick = wick
                    max_idx  = i
            if max_idx is None or max_wick <= 0:
                return 0.0
            for j in range(max_idx + 1, len(w)):
                if float(w.loc[j, 'close']) > float(w.loc[j, 'open']):
                    rt = j - max_idx
                    return float(_div(max_wick, rt)) if rt > 0 else max_wick
            return float(_div(max_wick, len(w)))
        except Exception:
            return 0.0

    def momentum_suite(self, df: pd.DataFrame) -> Dict[str, Any]:
        """
        Mkusanyo wa viashiria vyote vya momentum.

        Inajumuisha DMR, RVI, MACD, Stochastic, BB squeeze,
        na RSI kwa picha kamili ya nguvu ya soko.

        RETURNS:
            dict: buy_momentum, sell_momentum, bias,
                  dmr, rvi, macd, stoch, bb, rsi
        """
        out = {'buy_momentum': 0.0, 'sell_momentum': 0.0, 'bias': 'NEUTRAL'}
        if not _ok(df, 30):
            return out
        try:
            rsi   = self.compute_rsi(df)
            macd  = self.compute_macd(df)
            stoch = self.compute_stochastic(df)
            bb    = self.compute_bollinger_bands(df)
            dmr   = self.displacement_momentum_ratio(df)
            rvi   = self.reaction_velocity_index(df)
            last  = df.iloc[-1]
            bull  = float(last['close']) > float(last['open'])
            bm = sm = 0.0
            # DMR
            bm += min(dmr, 5.0) if bull else 0
            sm += min(dmr, 5.0) if not bull else 0
            # RVI
            bm += min(rvi * 1.5, 5.0)
            sm += min(rvi * 1.5, 5.0)
            # MACD
            if macd['bullish_cross'] or (macd['above_zero'] and macd['histogram_growing']):
                bm += 3.0
            if macd['bearish_cross'] or (macd['below_zero'] and not macd['histogram_growing']):
                sm += 3.0
            # Stoch
            if stoch['cross_up']:   bm += 3.0
            if stoch['cross_down']: sm += 3.0
            if stoch['oversold']:   bm += 2.0
            if stoch['overbought']: sm += 2.0
            # RSI
            if rsi < self.rsi_os:   bm += 4.0
            if rsi > self.rsi_ob:   sm += 4.0
            # BB
            if bb['price_below_lower']: bm += 3.0
            if bb['price_above_upper']: sm += 3.0
            if bb['squeeze']:           bm += 1.0; sm += 1.0  # neutral squeeze
            bias = ('BUY'  if bm > sm * 1.15 else
                    'SELL' if sm > bm * 1.15 else 'NEUTRAL')
            out.update({'buy_momentum': bm, 'sell_momentum': sm, 'bias': bias,
                        'dmr': dmr, 'rvi': rvi, 'macd': macd,
                        'stoch': stoch, 'bb': bb, 'rsi': rsi})
            return out
        except Exception:
            return out

    # ==========================================================================
    # ██ SEHEMU 13 — KILL ZONE FILTER
    # ==========================================================================

    def is_in_kill_zone(self, df: pd.DataFrame,
                        zone: str = 'ANY') -> Dict[str, Any]:
        """
        Angalia kama sasa hivi tuko ndani ya Kill Zone ya ICT.

        Kill Zones za ICT:
        - ASIAN:       00:00 - 06:00 UTC
        - LONDON_OPEN: 07:00 - 10:00 UTC
        - NY_OPEN:     13:00 - 16:00 UTC
        - LONDON_NY:   12:00 - 16:00 UTC (overlap)

        Signals zilizotolewa ndani ya kill zone zina ubora mkubwa zaidi
        kwa sababu taasisi zina shughuli nyingi zaidi wakati huu.

        PARAMETERS:
            df   : DataFrame (inahitaji kolamu 'time')
            zone : 'ANY', 'LONDON_OPEN', 'NY_OPEN', nk.

        RETURNS:
            dict: in_zone, zone_name, hour_utc
        """
        out = {'in_zone': False, 'zone_name': 'NONE', 'hour_utc': -1}
        try:
            if 'time' in df.columns:
                t = df['time'].iloc[-1]
                if hasattr(t, 'hour'):
                    h = int(t.hour)
                    out['hour_utc'] = h
                    for name, (lo_, hi_) in self._KILL_ZONES.items():
                        if lo_ <= h < hi_:
                            if zone == 'ANY' or zone == name:
                                out.update({'in_zone': True, 'zone_name': name})
                                return out
            else:
                # Haina time column — acha kupita
                out['in_zone'] = True
                out['zone_name'] = 'UNKNOWN'
            return out
        except Exception:
            out['in_zone'] = True  # fallback — ruhusu
            return out

    # ==========================================================================
    # ██ SEHEMU 14 — REVERSAL CONFLUENCE MATRIX (RCM)
    # ==========================================================================

    def reversal_confluence_matrix(self, df: pd.DataFrame,
                                   snap: Optional[Dict] = None) -> Dict[str, Any]:
        """
        ============================================================================
        Reversal Confluence Matrix (RCM) — Alama ya Reversal 0-100
        ============================================================================

        Inaunganisha viashiria 10+ kwa alama moja ya uwezekano wa reversal.

        Vipengele na uzito wao:
        ────────────────────────────────────────────────────────
        MSS     (14 pts) : Market Structure Shift
        FVG     (18 pts) : Fair Value Gap (valid + class A)
        IFVG    ( 8 pts) : Inverted FVG
        Imbalance( 8 pts) : Zones kutoka liquidity snapshot
        RVI     (12 pts) : Reaction Velocity Index
        DMR     (12 pts) : Displacement Momentum Ratio
        Divergence(20 pts): RSI + Hidden divergence
        Pressure ( 6 pts) : Liquidity pressure (snap)
        PO3     (12 pts) : Power of Three structure
        CHoCH   (10 pts) : Change of Character
        ────────────────────────────────────────────────────────
        JUMLA   (120 pts max → normalized hadi 100)

        Maana ya alama:
            >= 65 : REVERSAL_LIKELY  (signal kali)
            >= 45 : WEAK             (signal dhaifu — angalia tu)
            <  45 : NONE

        PARAMETERS:
            df   : DataFrame ya biashara
            snap : Liquidity snapshot (hiari — kutoka LIQUIDITY.py)

        RETURNS:
            dict: score (0-100), components, decision_hint
        """
        comp  = {}
        raw   = 0.0
        MAX_PTS = 120.0
        try:
            # --- MSS (14) ---
            mss = self.detect_mss(df)
            comp['MSS'] = 1.0 if mss else 0.0
            raw += comp['MSS'] * 14

            # --- FVG (18) ---
            fvg = self.detect_fvg(df)
            fe  = 1.0 if fvg['exists']  else 0.0
            fv  = 1.0 if fvg['valid']   else 0.0
            fa  = 1.0 if fvg['fvg_class'] == 'A' else 0.0
            comp.update({'FVG_EXISTS': fe, 'FVG_VALID': fv, 'FVG_CLASS_A': fa})
            raw += fe * 6 + fv * 6 + fa * 6

            # --- IFVG (8) ---
            comp['IFVG'] = 1.0 if self.detect_ifvg(df) else 0.0
            raw += comp['IFVG'] * 8

            # --- Imbalance zones from snap (8) ---
            imb = 0.0
            if snap:
                zones = snap.get('imbalance_zones', [])
                imb   = _clip(len(zones) / 3.0, 0.0, 1.0)
            comp['IMB'] = imb
            raw += imb * 8

            # --- RVI (12) ---
            rvi = self.reaction_velocity_index(df)
            comp['RVI'] = _clip(_div(rvi, rvi + 0.5), 0.0, 1.0)
            raw += comp['RVI'] * 12

            # --- DMR (12) ---
            dmr = self.displacement_momentum_ratio(df)
            comp['DMR'] = _clip(_div(dmr - 1, dmr), 0.0, 1.0)
            raw += comp['DMR'] * 12

            # --- RSI Divergence (12) ---
            div  = self.detect_rsi_divergence(df)
            hid  = self.detect_hidden_divergence(df)
            comp['BULL_DIV'] = 1.0 if div['bull_div'] else 0.0
            comp['BEAR_DIV'] = 1.0 if div['bear_div'] else 0.0
            comp['BULL_HID'] = 0.5 if hid['bull_hidden'] else 0.0
            comp['BEAR_HID'] = 0.5 if hid['bear_hidden'] else 0.0
            raw += (comp['BULL_DIV'] + comp['BEAR_DIV']) * 8
            raw += (comp['BULL_HID'] + comp['BEAR_HID']) * 4

            # --- Liquidity Pressure (6) ---
            pres = 0.0
            if snap:
                pres = abs(float(snap.get('pressure', {}).get('pressure', 0.0)))
            comp['PRESSURE'] = _clip(pres, 0.0, 1.0)
            raw += comp['PRESSURE'] * 6

            # --- PO3 (12) ---
            po3 = self.detect_po3(df)
            comp['PO3'] = float(po3.get('confidence', 0.0)) if po3['po3'] else 0.0
            raw += comp['PO3'] * 12

            # --- CHoCH (10) ---
            comp['CHOCH'] = 1.0 if self.detect_choch(df) else 0.0
            raw += comp['CHOCH'] * 10

            # Normalize hadi 100
            score = _clip(raw / MAX_PTS * 100, 0.0, 100.0)
            hint  = ('REVERSAL_LIKELY' if score >= self.reversal_rcm_threshold else
                     'WEAK' if score >= 45 else 'NONE')

            return {'score': float(score), 'components': comp, 'decision_hint': hint,
                    'raw': float(raw)}
        except Exception as e:
            logger.debug("RCM error: %s", e)
            return {'score': 0.0, 'components': {}, 'decision_hint': 'NONE', 'raw': 0.0}

    # ==========================================================================
    # ██ SEHEMU 15 — TRUE REVERSAL DETECTOR
    # ==========================================================================

    def detect_true_reversal(self, df: pd.DataFrame,
                             snap: Optional[Dict] = None) -> Optional[str]:
        """
        ============================================================================
        True Reversal Detector — Anti-Fakeout Engine
        ============================================================================

        Gate 5 — masharti 5 lazima yatimizwe yote:
        ─────────────────────────────────────────────────────────────
        1. RCM score >= reversal_rcm_threshold (confidence ya juu)
        2. Wick ya kutosha (rejection wick > 0.55 * ATR)
        3. Close upande unaotarajiwa (bila kuanguka tena)
        4. Volume spike (> 1.5x wastani) — taasisi ziko ndani
        5. Liquidity context (OFS au pool proximity) au fallback conditions
        ─────────────────────────────────────────────────────────────

        RETURNS:
            'REVERSAL_BUY', 'REVERSAL_SELL', au None
        """
        try:
            rcm = self.reversal_confluence_matrix(df, snap)
            if rcm['decision_hint'] != 'REVERSAL_LIKELY':
                return None
            last = df.iloc[-1]
            atr  = self.compute_atr(df)
            bt   = max(float(last['close']), float(last['open']))
            bb   = min(float(last['close']), float(last['open']))
            uw   = float(last['high']) - bt
            lw   = bb - float(last['low'])
            rej  = 0.55 * atr
            # --- Volume gate ---
            vol_ok = True
            if _has(df, 'tick_volume'):
                av = float(df['tick_volume'].rolling(10, min_periods=1).mean().iloc[-1])
                cv = float(last['tick_volume'])
                vol_ok = cv >= 1.5 * av
            # --- Bullish Reversal ---
            if (lw >= rej and float(last['close']) > float(last['open']) and vol_ok):
                if snap:
                    ofs = snap.get('order_flow_shift', {})
                    if ofs.get('shift') and str(ofs.get('to', '')).upper() == 'BUY':
                        return 'REVERSAL_BUY'
                    pools = snap.get('pools_top_zones', [])
                    for z in pools:
                        if z.get('price_low', 0) <= float(last['low']) <= z.get('price_high', 0):
                            return 'REVERSAL_BUY'
                    # Fallback: snap ipo lakini OFS haijathibitisha
                    if rcm['score'] >= self.reversal_rcm_threshold + 5:
                        return 'REVERSAL_BUY'
                else:
                    return 'REVERSAL_BUY'
            # --- Bearish Reversal ---
            if (uw >= rej and float(last['close']) < float(last['open']) and vol_ok):
                if snap:
                    ofs = snap.get('order_flow_shift', {})
                    if ofs.get('shift') and str(ofs.get('to', '')).upper() == 'SELL':
                        return 'REVERSAL_SELL'
                    pools = snap.get('pools_top_zones', [])
                    for z in pools:
                        if z.get('price_low', 0) <= float(last['high']) <= z.get('price_high', 0):
                            return 'REVERSAL_SELL'
                    if rcm['score'] >= self.reversal_rcm_threshold + 5:
                        return 'REVERSAL_SELL'
                else:
                    return 'REVERSAL_SELL'
            return None
        except Exception as e:
            logger.debug("True reversal error: %s", e)
            return None

    # ==========================================================================
    # ██ SEHEMU 16 — SL/TP PROPOSAL ENGINE
    # ==========================================================================

    def propose_sl_tp(self, df: pd.DataFrame,
                      direction: str,
                      rr1: float = 1.5,
                      rr2: float = 3.0,
                      rr3: float = 5.0,
                      atr_sl_mult: float = 1.5,
                      snap: Optional[Dict] = None) -> Dict[str, Any]:
        """
        ============================================================================
        SL/TP Proposal Engine — Adaptive ATR-Based
        ============================================================================

        Inahesabu SL na TP targets 3 kulingana na:
        - ATR ya sasa (kupima volatility)
        - Swing high/low za karibu (structural SL)
        - Liquidity pools na POC (kutoka snap)
        - Risk:Reward ratios zilizopewa (rr1, rr2, rr3)

        Mantiki ya SL:
            BUY  SL = min(recent_swing_low, entry - atr * mult)
            SELL SL = max(recent_swing_high, entry + atr * mult)

        PARAMETERS:
            direction    : 'BUY' au 'SELL'
            rr1, rr2, rr3: Risk:Reward ratios kwa TP1, TP2, TP3
            atr_sl_mult  : Kizidishi cha ATR kwa SL (default=1.5)
            snap         : Liquidity snapshot (hiari)

        RETURNS:
            dict: entry, sl, tp1, tp2, tp3, rr1, rr2, rr3,
                  sl_pips, atr, structural_sl, confidence
        """
        empty = {'entry': 0.0, 'sl': 0.0, 'tp1': 0.0, 'tp2': 0.0, 'tp3': 0.0}
        if not _ok(df, 10) or direction not in ('BUY', 'SELL'):
            return empty
        try:
            entry = float(df['close'].iloc[-1])
            atr   = self.compute_atr(df)
            sh, sl = self.detect_swings(df, left=5, right=3)
            # Structural SL
            struct_sl = None
            if direction == 'BUY' and sl:
                struct_sl = float(df['low'].iloc[sl[-1]])
            elif direction == 'SELL' and sh:
                struct_sl = float(df['high'].iloc[sh[-1]])
            # ATR SL
            atr_sl = (entry - atr * atr_sl_mult if direction == 'BUY'
                      else entry + atr * atr_sl_mult)
            # Final SL
            if direction == 'BUY':
                sl_price = (min(struct_sl, atr_sl) if struct_sl else atr_sl)
            else:
                sl_price = (max(struct_sl, atr_sl) if struct_sl else atr_sl)
            risk = abs(entry - sl_price)
            if risk < 1e-9:
                risk = atr
            # TP targets
            if direction == 'BUY':
                tp1 = entry + risk * rr1
                tp2 = entry + risk * rr2
                tp3 = entry + risk * rr3
            else:
                tp1 = entry - risk * rr1
                tp2 = entry - risk * rr2
                tp3 = entry - risk * rr3
            # Refine TP using liquidity pools jika snap ipo
            if snap:
                pools = snap.get('pools_top_zones', [])
                poc   = snap.get('poc', {})
                if poc and 'price' in poc:
                    poc_p = float(poc['price'])
                    # Ikiwa POC iko kati ya entry na tp2, tumia kama TP1 target
                    if direction == 'BUY' and entry < poc_p < tp2:
                        tp1 = poc_p
                    elif direction == 'SELL' and tp2 < poc_p < entry:
                        tp1 = poc_p
            sl_pips = round(abs(entry - sl_price) / 0.0001) if entry < 10 else round(abs(entry - sl_price) / 0.01)
            return {
                'entry': float(entry), 'sl': float(sl_price),
                'tp1': float(tp1), 'tp2': float(tp2), 'tp3': float(tp3),
                'rr1': float(rr1), 'rr2': float(rr2), 'rr3': float(rr3),
                'risk': float(risk), 'atr': float(atr),
                'sl_pips': float(sl_pips),
                'structural_sl': float(struct_sl) if struct_sl else None,
            }
        except Exception as e:
            logger.debug("SL/TP error: %s", e)
            return empty

    # ==========================================================================
    # ██ SEHEMU 17 — CONFIDENCE FUSION ENGINE
    # ==========================================================================

    def compute_confidence(self,
                           buy_score: float,
                           sell_score: float,
                           direction: str,
                           rcm_score: float = 0.0,
                           kill_zone_bonus: float = 0.0,
                           extra_factors: Optional[Dict[str, float]] = None
                           ) -> float:
        """
        ============================================================================
        Confidence Fusion Engine — Sigmoid-Based Scoring
        ============================================================================

        Inaunganisha alama za buy/sell na viashiria vingine kwa
        kutumia sigmoid function kupata confidence halisi (0.0 - 1.0).

        Fomula:
            net_score = (dir_score - opp_score) / max(total, 1)
            adj_score = net_score + rcm_bonus + kz_bonus + extras
            confidence = sigmoid(adj_score * k)

        PARAMETERS:
            buy_score    : Alama ya ununuzi (0+)
            sell_score   : Alama ya uuzaji (0+)
            direction    : 'BUY' au 'SELL'
            rcm_score    : RCM score (0-100)
            kill_zone_bonus: Ziada kama tuko kill zone (0-0.1)
            extra_factors: Dict ya ziada {'reason': score_adjustment}

        RETURNS:
            float: Confidence (0.0 - 1.0)
        """
        try:
            if direction not in ('BUY', 'SELL'):
                return 0.0
            ds  = buy_score  if direction == 'BUY'  else sell_score
            ops = sell_score if direction == 'BUY'  else buy_score
            tot = max(ds + ops, 1.0)
            net = _div(ds - ops, tot)
            # RCM bonus (0-0.15)
            rcm_bonus = _clip(_div(rcm_score - 50, 100) * 0.25, -0.1, 0.15)
            # Kill zone bonus
            kz = _clip(kill_zone_bonus, 0.0, 0.10)
            # Extra factors
            ex = 0.0
            if extra_factors:
                ex = _clip(sum(extra_factors.values()), -0.2, 0.2)
            adj = net + rcm_bonus + kz + ex
            return _clip(_sig(adj, k=self.confidence_temp), 0.0, 1.0)
        except Exception:
            return 0.0

    # ==========================================================================
    # ██ SEHEMU 18 — MULTI-TIMEFRAME (MTF) ANALYSIS
    # ==========================================================================

    def mtf_bias(self, htf_df: pd.DataFrame,
                 mtf_df: pd.DataFrame) -> Dict[str, Any]:
        """
        Multi-Timeframe Bias Analysis.

        Mkakati wa Multi-Timeframe:
        - HTF (Higher Timeframe): tambua bias kuu (mwelekeo wa jumla)
        - MTF (Medium Timeframe): thibitisha na onyesha entry points
        - LTF (Lower Timeframe):  entry ya kina (inafanyika kwenye generate_signal)

        Kanuni: Biashara UKIENDANA tu na HTF bias.

        PARAMETERS:
            htf_df : DataFrame ya timeframe kubwa (mfano H4)
            mtf_df : DataFrame ya timeframe ya kati (mfano H1)

        RETURNS:
            dict: htf_trend, mtf_trend, aligned (bool), strength
        """
        out = {'htf_trend': 'UNKNOWN', 'mtf_trend': 'UNKNOWN',
               'aligned': False, 'strength': 0.0}
        try:
            ht = self.classify_trend(htf_df, lookback=80)
            mt = self.classify_trend(mtf_df, lookback=60)
            out['htf_trend'] = ht
            out['mtf_trend'] = mt
            aligned = (ht == mt) or (
                (ht == 'UPTREND'   and mt in ('UPTREND', 'RANGING')) or
                (ht == 'DOWNTREND' and mt in ('DOWNTREND', 'RANGING'))
            )
            strength = (1.0 if ht == mt else
                        0.6 if aligned else 0.2)
            out.update({'aligned': aligned, 'strength': strength})
            return out
        except Exception:
            return out

    def mtf_fvg_alignment(self, ltf_df: pd.DataFrame,
                          htf_df: pd.DataFrame) -> Dict[str, Any]:
        """
        Angalia kama LTF FVG iko ndani ya HTF FVG au eneo la OB.

        Alignment kamili = signal ya nguvu zaidi.

        RETURNS:
            dict: aligned, htf_fvg_type, ltf_fvg_type, double_fvg
        """
        out = {'aligned': False, 'htf_fvg_type': None,
               'ltf_fvg_type': None, 'double_fvg': False}
        try:
            hf = self.detect_fvg(htf_df)
            lf = self.detect_fvg(ltf_df)
            out.update({'htf_fvg_type': hf.get('type'),
                        'ltf_fvg_type': lf.get('type')})
            if hf['exists'] and lf['exists']:
                same_type = hf['type'] == lf['type']
                if same_type and hf['range'] and lf['range']:
                    lo = max(hf['range'][0], lf['range'][0])
                    hi = min(hf['range'][1], lf['range'][1])
                    if lo < hi:
                        out.update({'aligned': True, 'double_fvg': True})
            return out
        except Exception:
            return out

    # ==========================================================================
    # ██ SEHEMU 19 — GENERATE SIGNAL (INJINI KUU)
    # ==========================================================================

    def generate_signal(self,
                        df: pd.DataFrame,
                        liquidity_snapshot: Optional[Dict] = None,
                        htf_df: Optional[pd.DataFrame] = None,
                        ref_df: Optional[pd.DataFrame] = None,
                        rr1: float = 1.5,
                        rr2: float = 3.0,
                        rr3: float = 5.0) -> SignalResult:
        """
        ============================================================================
        generate_signal — Injini Kuu ya Kutoa Signal
        ============================================================================

        Inaunganisha VIASHIRIA VYOTE (20+) kwa signal moja iliyopangwa vizuri.

        Mchakato:
        ─────────────────────────────────────────────────────────────────
        1.  Validate & normalize input data
        2.  Compute core indicators (ATR, RSI, MACD, Stoch, BB)
        3.  Detect Market Structure (MSS, BOS, CHoCH, HH/HL)
        4.  Candle Pattern Score (buy/sell/reasons)
        5.  ICT Analysis (FVG, IFVG, BPR, OB, Breakers, PO3)
        6.  Wyckoff Phase Detection
        7.  Supply & Demand Zones
        8.  RSI + Hidden + Volume Divergence
        9.  Fibonacci Confluence (OTE check)
        10. Premium/Discount Zone Filter
        11. VSA Pattern Analysis
        12. CISD, Inducement, Turtle Soup
        13. Elliott Wave Basics
        14. Momentum Suite (DMR, RVI)
        15. Multi-Timeframe Bias (ikiwa htf_df ipo)
        16. Pair SMT (ikiwa ref_df ipo)
        17. Kill Zone Filter
        18. RCM Score (reversal confluence)
        19. True Reversal Detector (anti-fakeout gate)
        20. SL/TP Proposal (adaptive)
        21. Confidence Fusion (sigmoid)
        22. Assemble & return SignalResult
        ─────────────────────────────────────────────────────────────────

        PARAMETERS:
            df                  : DataFrame ya LTF (entry timeframe)
            liquidity_snapshot  : Snapshot ya LIQUIDITY.py (hiari lakini inazidisha ubora)
            htf_df              : DataFrame ya HTF kwa bias (hiari)
            ref_df              : DataFrame ya reference pair kwa SMT (hiari)
            rr1, rr2, rr3       : Risk:Reward ratios kwa TP1-TP3

        RETURNS:
            SignalResult: Kamusi iliyopanuliwa yenye signal kamili
        """
        # ── 1. Validate ──────────────────────────────────────────────────────
        if df is None or df.empty:
            return SignalResult.no_signal('EMPTY_DATAFRAME')
        df = normalize_ohlcv(df)
        if not _has(df, 'open', 'high', 'low', 'close'):
            return SignalResult.no_signal('MISSING_OHLC_COLUMNS')
        if len(df) < self.min_bars_required:
            return SignalResult.no_signal(f'INSUFFICIENT_BARS_{len(df)}')

        snap = liquidity_snapshot or {}
        reasons: List[str] = []
        buy_sc = sell_sc = 0.0

        # ── 2. Core indicators ───────────────────────────────────────────────
        atr    = self.compute_atr(df)
        rsi    = self.compute_rsi(df)
        macd   = self.compute_macd(df)
        stoch  = self.compute_stochastic(df)
        bb     = self.compute_bollinger_bands(df)
        vwap   = self.compute_vwap(df)
        lc     = float(df['close'].iloc[-1])

        # RSI extreme
        if rsi <= self.rsi_os:
            buy_sc  += 8; reasons.append('RSI_OVERSOLD')
        elif rsi >= self.rsi_ob:
            sell_sc += 8; reasons.append('RSI_OVERBOUGHT')

        # MACD signals
        if macd['bullish_cross']:
            buy_sc  += 5; reasons.append('MACD_BULLISH_CROSS')
        if macd['bearish_cross']:
            sell_sc += 5; reasons.append('MACD_BEARISH_CROSS')
        if macd['above_zero']:
            buy_sc  += 2
        else:
            sell_sc += 2

        # Stochastic
        if stoch['cross_up']:
            buy_sc  += 4; reasons.append('STOCH_CROSS_UP')
        if stoch['cross_down']:
            sell_sc += 4; reasons.append('STOCH_CROSS_DOWN')

        # BB
        if bb['price_below_lower']:
            buy_sc  += 4; reasons.append('BB_LOWER_TOUCH')
        if bb['price_above_upper']:
            sell_sc += 4; reasons.append('BB_UPPER_TOUCH')
        if bb['squeeze']:
            reasons.append('BB_SQUEEZE')

        # VWAP
        if lc > vwap:
            buy_sc  += 2
        else:
            sell_sc += 2

        # ── 3. Market Structure ──────────────────────────────────────────────
        trend = self.classify_trend(df)
        hhhl  = self.detect_hhhl(df)
        mss   = self.detect_mss(df)
        bos   = self.detect_bos(df)
        choch = self.detect_choch(df)

        if trend == 'UPTREND':
            buy_sc  += 5; reasons.append('UPTREND')
        elif trend == 'DOWNTREND':
            sell_sc += 5; reasons.append('DOWNTREND')

        if hhhl['pattern'] == 'HH_HL':
            buy_sc  += 4; reasons.append('HH_HL_PATTERN')
        elif hhhl['pattern'] == 'LH_LL':
            sell_sc += 4; reasons.append('LH_LL_PATTERN')

        if mss == 'BUY':
            buy_sc  += 7; reasons.append('MSS_BUY')
        elif mss == 'SELL':
            sell_sc += 7; reasons.append('MSS_SELL')

        if bos == 'BOS_UP':
            buy_sc  += 5; reasons.append('BOS_UP')
        elif bos == 'BOS_DOWN':
            sell_sc += 5; reasons.append('BOS_DOWN')

        if choch == 'BULLISH_CHOCH':
            buy_sc  += 8; reasons.append('BULLISH_CHOCH')
        elif choch == 'BEARISH_CHOCH':
            sell_sc += 8; reasons.append('BEARISH_CHOCH')

        # ── 4. Candle Patterns ───────────────────────────────────────────────
        cp_buy, cp_sell, cp_reasons = self.candle_pattern_score(df)
        buy_sc  += cp_buy
        sell_sc += cp_sell
        reasons.extend(cp_reasons)

        # ── 5. ICT Analysis ──────────────────────────────────────────────────
        fvg = self.detect_fvg(df)
        if fvg['exists'] and fvg['valid']:
            if fvg['type'] == 'bull':
                buy_sc  += (10 if fvg['fvg_class'] == 'A' else 6)
                reasons.append('FVG_BULL' + ('_A' if fvg['fvg_class'] == 'A' else ''))
            else:
                sell_sc += (10 if fvg['fvg_class'] == 'A' else 6)
                reasons.append('FVG_BEAR' + ('_A' if fvg['fvg_class'] == 'A' else ''))

        if self.detect_ifvg(df):
            reasons.append('IFVG_DETECTED')
            buy_sc += 3; sell_sc += 3  # neutral — context inahitajika

        if self.detect_bpr(df):
            reasons.append('BPR_DETECTED')
            buy_sc += 2; sell_sc += 2

        # Order Blocks
        obs = self.detect_orderblocks(df, lookback=100)
        for ob in obs[:3]:
            if self.is_ob_retest(df, ob):
                if ob['type'] == 'bull':
                    w = 12 if ob['ob_class'] == 'A' else 8
                    buy_sc  += w; reasons.append(f"OB_RETEST_BULL_{ob['ob_class']}")
                else:
                    w = 12 if ob['ob_class'] == 'A' else 8
                    sell_sc += w; reasons.append(f"OB_RETEST_BEAR_{ob['ob_class']}")
                break

        # Breaker Blocks
        bbs = self.detect_breaker_blocks(df)
        for bb_blk in bbs[:2]:
            if self.is_ob_retest(df, bb_blk):
                ft = bb_blk.get('flip_type', 'bull')
                if ft == 'bull':
                    buy_sc  += 10; reasons.append('BREAKER_BUY')
                else:
                    sell_sc += 10; reasons.append('BREAKER_SELL')

        # PO3
        po3 = self.detect_po3(df)
        if po3['po3']:
            if po3['type'] == 'UP':
                buy_sc  += 8; reasons.append('PO3_UP')
            else:
                sell_sc += 8; reasons.append('PO3_DOWN')

        # ── 6. Wyckoff ──────────────────────────────────────────────────────
        wyc = self.detect_wyckoff_phase(df, lookback=min(200, len(df) - 10))
        if wyc['spring_detected']:
            buy_sc  += 10; reasons.append('WYCKOFF_SPRING')
        if wyc['upthrust_detected']:
            sell_sc += 10; reasons.append('WYCKOFF_UPTHRUST')
        if wyc['phase'] == 'ACCUMULATION' and wyc['confidence'] > 0.6:
            buy_sc  += 5; reasons.append('WYCKOFF_ACC')
        elif wyc['phase'] == 'DISTRIBUTION' and wyc['confidence'] > 0.6:
            sell_sc += 5; reasons.append('WYCKOFF_DIST')
        if 'SPRING' in wyc.get('events', []):
            buy_sc  += 4
        if 'UPTHRUST' in wyc.get('events', []):
            sell_sc += 4

        # ── 7. Supply & Demand ───────────────────────────────────────────────
        sd = self.detect_supply_demand_zones(df)
        sd_ret = self.sd_retest_check(df, sd)
        if sd_ret['near_zone']:
            w = 12 if sd_ret['zone_class'] == 'A' else 7
            if sd_ret['direction'] == 'BUY':
                buy_sc  += w; reasons.append(f"DEMAND_ZONE_{sd_ret['zone_class']}")
            else:
                sell_sc += w; reasons.append(f"SUPPLY_ZONE_{sd_ret['zone_class']}")

        # ── 8. Divergence ────────────────────────────────────────────────────
        div = self.detect_rsi_divergence(df)
        hid = self.detect_hidden_divergence(df)
        vdiv= self.detect_volume_divergence(df)
        if div['bull_div']:
            buy_sc  += 10; reasons.append('RSI_BULL_DIV')
        if div['bear_div']:
            sell_sc += 10; reasons.append('RSI_BEAR_DIV')
        if hid['bull_hidden']:
            buy_sc  += 5; reasons.append('HIDDEN_BULL_DIV')
        if hid['bear_hidden']:
            sell_sc += 5; reasons.append('HIDDEN_BEAR_DIV')
        if vdiv['bull_div']:
            buy_sc  += 4; reasons.append('VOL_BULL_DIV')
        if vdiv['bear_div']:
            sell_sc += 4; reasons.append('VOL_BEAR_DIV')

        # ── 9. Fibonacci ──────────────────────────────────────────────────────
        fib_c = self.fib_confluence_check(df)
        if fib_c['at_fib']:
            if fib_c['in_ote']:
                buy_sc  += 8; sell_sc += 4; reasons.append('FIB_OTE')
            else:
                buy_sc += 4; sell_sc += 4; reasons.append('FIB_LEVEL')

        # ── 10. Premium/Discount ─────────────────────────────────────────────
        pd_z = self.detect_premium_discount(df)
        if pd_z['zone'] == 'DISCOUNT':
            buy_sc  += 7; reasons.append('DISCOUNT_ZONE')
        elif pd_z['zone'] == 'PREMIUM':
            sell_sc += 7; reasons.append('PREMIUM_ZONE')
        if pd_z.get('ote_active'):
            buy_sc += 4; reasons.append('OTE_ZONE_ACTIVE')

        # ── 11. VSA ───────────────────────────────────────────────────────────
        vsa = self.detect_vsa(df)
        if vsa['selling_climax']:
            buy_sc  += 9; reasons.append('VSA_SELL_CLIMAX')
        if vsa['buying_climax']:
            sell_sc += 9; reasons.append('VSA_BUY_CLIMAX')
        if vsa['no_demand']:
            sell_sc += 5; reasons.append('VSA_NO_DEMAND')
        if vsa['no_supply']:
            buy_sc  += 5; reasons.append('VSA_NO_SUPPLY')
        if vsa['upthrust']:
            sell_sc += 7; reasons.append('VSA_UPTHRUST')
        if vsa['test']:
            reasons.append('VSA_TEST')

        # ── 12. CISD / Inducement / Turtle Soup ──────────────────────────────
        cisd = self.detect_cisd(df)
        if cisd == 'BULL':
            buy_sc  += 5; reasons.append('CISD_BULL')
        elif cisd == 'BEAR':
            sell_sc += 5; reasons.append('CISD_BEAR')

        ind = self.detect_inducement(df)
        if ind['induced']:
            if ind['direction'] == 'BUY':
                buy_sc  += 6; reasons.append('INDUCEMENT_BUY')
            else:
                sell_sc += 6; reasons.append('INDUCEMENT_SELL')

        ts = self.detect_turtle_soup(df)
        if ts == 'BUY':
            buy_sc  += 9; reasons.append('TURTLE_SOUP_BUY')
        elif ts == 'SELL':
            sell_sc += 9; reasons.append('TURTLE_SOUP_SELL')

        # ── 13. Elliott Wave ──────────────────────────────────────────────────
        ew = self.detect_elliott_wave(df)
        if ew['next_bias'] == 'BUY':
            buy_sc  += 4; reasons.append(f"EW_{ew.get('likely_wave','')}_BULL")
        elif ew['next_bias'] == 'SELL':
            sell_sc += 4; reasons.append(f"EW_{ew.get('likely_wave','')}_BEAR")

        # ── 14. Momentum Suite ────────────────────────────────────────────────
        mom = self.momentum_suite(df)
        if mom['bias'] == 'BUY':
            buy_sc  += 6; reasons.append('MOMENTUM_BUY')
        elif mom['bias'] == 'SELL':
            sell_sc += 6; reasons.append('MOMENTUM_SELL')

        # ── 15. Multi-Timeframe (HTF) ─────────────────────────────────────────
        mtf = {'aligned': False, 'htf_trend': 'UNKNOWN', 'mtf_trend': 'UNKNOWN'}
        if htf_df is not None and not htf_df.empty:
            htf_df = normalize_ohlcv(htf_df)
            mtf    = self.mtf_bias(htf_df, df)
            if mtf['aligned']:
                if mtf['htf_trend'] == 'UPTREND':
                    buy_sc  += 8; reasons.append('MTF_ALIGNED_BULL')
                elif mtf['htf_trend'] == 'DOWNTREND':
                    sell_sc += 8; reasons.append('MTF_ALIGNED_BEAR')

        # ── 16. Pair SMT (hiari) ──────────────────────────────────────────────
        smt = {'divergence': False}
        if ref_df is not None and not ref_df.empty:
            ref_df = normalize_ohlcv(ref_df)
            smt    = self.detect_pair_smt(df, ref_df)
            if smt['divergence']:
                if smt['direction'] == 'BUY':
                    buy_sc  += 7; reasons.append('SMT_DIV_BUY')
                else:
                    sell_sc += 7; reasons.append('SMT_DIV_SELL')

        # ── 17. Kill Zone ─────────────────────────────────────────────────────
        kz     = self.is_in_kill_zone(df)
        kz_bon = 0.05 if kz['in_zone'] else 0.0
        if kz['in_zone']:
            reasons.append(f"KILL_ZONE_{kz['zone_name']}")
            buy_sc += 3; sell_sc += 3

        # ── 18. Liquidity Snapshot bonus ──────────────────────────────────────
        if snap:
            poc = snap.get('poc', {})
            if poc and 'price' in poc:
                poc_p = float(poc['price'])
                if lc < poc_p:
                    buy_sc  += 3; reasons.append('BELOW_POC')
                else:
                    sell_sc += 3; reasons.append('ABOVE_POC')
            liq_score = float(snap.get('liquidity_score', {}).get('score', 50))
            if liq_score > 70:
                buy_sc += 2; sell_sc += 2; reasons.append('HIGH_LIQUIDITY')
            sweeps = snap.get('sweeps', {})
            if sweeps.get('bear_sweep'):
                buy_sc  += 6; reasons.append('BEAR_SWEEP_DETECTED')
            if sweeps.get('bull_sweep'):
                sell_sc += 6; reasons.append('BULL_SWEEP_DETECTED')

        # ── 19. RCM + True Reversal ───────────────────────────────────────────
        rcm = self.reversal_confluence_matrix(df, snap)
        tr  = self.detect_true_reversal(df, snap)

        if tr == 'REVERSAL_BUY':
            buy_sc  += 15; reasons.append('TRUE_REVERSAL_BUY')
        elif tr == 'REVERSAL_SELL':
            sell_sc += 15; reasons.append('TRUE_REVERSAL_SELL')

        # ── 20. Determine Direction ───────────────────────────────────────────
        if buy_sc > sell_sc * 1.05:
            direction = 'BUY'
        elif sell_sc > buy_sc * 1.05:
            direction = 'SELL'
        else:
            direction = 'NEUTRAL'

        # Ikiwa hakuna mwelekeo wazi, rudisha no_signal
        if direction == 'NEUTRAL':
            return SignalResult.no_signal('INSUFFICIENT_CONFLUENCE')

        # ── 21. Kill zone filter (ikiwa kill_zone_only) ───────────────────────
        if self.kill_zone_only and not kz['in_zone']:
            return SignalResult.no_signal('OUTSIDE_KILL_ZONE')

        # ── 22. Confidence Fusion ─────────────────────────────────────────────
        confidence = self.compute_confidence(
            buy_score=buy_sc, sell_score=sell_sc, direction=direction,
            rcm_score=rcm['score'], kill_zone_bonus=kz_bon,
        )

        # ── 23. Angalia kiwango cha chini ──────────────────────────────────────
        if confidence < self.weak_confidence:
            return SignalResult.no_signal(f'LOW_CONFIDENCE_{confidence:.3f}')

        # ── 24. SL/TP Proposal ────────────────────────────────────────────────
        sl_tp = self.propose_sl_tp(df, direction, rr1=rr1, rr2=rr2, rr3=rr3, snap=snap)

        # ── 25. Signal Type Label ────────────────────────────────────────────
        signal_type = _infer_signal_type(reasons)

        # ── 26. Strength Rating ──────────────────────────────────────────────
        strength = ('STRONG' if confidence >= self.strong_confidence else
                    'WEAK'   if confidence >= self.weak_confidence else 'INVALID')

        # ── 27. Assemble & return ─────────────────────────────────────────────
        return SignalResult(
            signal_type      = signal_type,
            direction        = direction,
            confidence       = round(float(confidence), 4),
            strength         = strength,
            entry            = float(lc),
            sl_tp            = sl_tp,
            reasons          = list(set(reasons)),
            buy_score        = round(float(buy_sc), 2),
            sell_score       = round(float(sell_sc), 2),
            rcm              = rcm,
            indicators       = {
                'rsi': round(rsi, 2), 'atr': round(atr, 6),
                'macd': macd, 'stoch': stoch, 'vwap': round(vwap, 6),
                'trend': trend, 'hhhl': hhhl, 'wyckoff_phase': wyc['phase'],
                'ew_wave': ew.get('likely_wave', 'UNKNOWN'),
            },
            market_context   = {
                'premium_discount': pd_z,
                'fvg': fvg,
                'po3': po3,
                'mtf': mtf,
                'kill_zone': kz,
            },
            liquidity_context= {
                'has_snapshot': bool(snap),
                'poc': snap.get('poc'),
                'sweeps': snap.get('sweeps', {}),
                'pressure': snap.get('pressure', {}),
            } if snap else {},
        )

    # ==========================================================================
    # ██ SEHEMU 20 — BATCH SCANNER
    # ==========================================================================

    def scan_multiple(self, datasets: Dict[str, pd.DataFrame],
                      snapshots: Optional[Dict[str, Dict]] = None,
                      min_confidence: float = 0.0,
                      direction_filter: Optional[str] = None
                      ) -> List[Dict[str, Any]]:
        """
        Scan symbols nyingi kwa wakati mmoja.

        PARAMETERS:
            datasets   : {'EURUSD': df, 'GBPUSD': df, ...}
            snapshots  : {'EURUSD': snap, ...} (hiari)
            min_confidence: Kichujio cha chini cha confidence (0.0 = hakuna)
            direction_filter: 'BUY', 'SELL', au None (zote)

        RETURNS:
            List[dict]: Signals zilizopangwa kwa confidence (kubwa kwanza)
        """
        results = []
        for symbol, df in datasets.items():
            try:
                snap = (snapshots or {}).get(symbol)
                sig  = self.generate_signal(df, liquidity_snapshot=snap)
                if not sig.is_valid():
                    continue
                if float(sig.get('confidence', 0)) < min_confidence:
                    continue
                if direction_filter and sig.get('direction') != direction_filter:
                    continue
                results.append({'symbol': symbol, **sig})
            except Exception as e:
                logger.warning("Scan error for %s: %s", symbol, e)
        results.sort(key=lambda r: float(r.get('confidence', 0)), reverse=True)
        return results

    def summary_report(self, signals: List[Dict]) -> str:
        """
        Fanya muhtasari wa maandishi wa signals zilizotoka scan.

        RETURNS:
            str: Ripoti iliyoandikwa vizuri
        """
        if not signals:
            return "Hakuna signals zilizopatikana."
        lines = [f"{'='*64}", f"  TJR SIGNAL SCAN REPORT  ({datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')})",
                 f"{'='*64}"]
        for i, s in enumerate(signals, 1):
            sym  = s.get('symbol', 'N/A')
            d    = s.get('direction', '?')
            c    = float(s.get('confidence', 0))
            st   = s.get('strength', '?')
            tp   = s.get('sl_tp', {})
            lines.append(
                f"  {i:2}. {sym:<10} {d:<5} conf={c:.3f} [{st}]  "
                f"SL={tp.get('sl', 0):.5f}  TP1={tp.get('tp1', 0):.5f}"
            )
        lines.append(f"{'='*64}")
        lines.append(f"  Jumla: {len(signals)} signal(s)")
        lines.append(f"{'='*64}")
        return "\n".join(lines)


# ==============================================================================
# ZANA ZA ZIADA (HELPER FUNCTIONS)
# ==============================================================================

def _infer_signal_type(reasons: List[str]) -> str:
    """
    Tambua aina ya signal kutoka kwa orodha ya sababu.
    Itachagua tag ya muhimu zaidi (ICT dhidi ya classic).
    """
    priority = [
        ('TRUE_REVERSAL',   ['TRUE_REVERSAL_BUY', 'TRUE_REVERSAL_SELL']),
        ('WYCKOFF_SPRING',  ['WYCKOFF_SPRING', 'WYCKOFF_UPTHRUST']),
        ('TURTLE_SOUP',     ['TURTLE_SOUP_BUY', 'TURTLE_SOUP_SELL']),
        ('OB_RETEST',       ['OB_RETEST_BULL_A', 'OB_RETEST_BEAR_A', 'OB_RETEST_BULL_B', 'OB_RETEST_BEAR_B']),
        ('BREAKER',         ['BREAKER_BUY', 'BREAKER_SELL']),
        ('DEMAND_SUPPLY',   ['DEMAND_ZONE_A', 'SUPPLY_ZONE_A', 'DEMAND_ZONE_B', 'SUPPLY_ZONE_B']),
        ('FVG',             ['FVG_BULL_A', 'FVG_BEAR_A', 'FVG_BULL', 'FVG_BEAR']),
        ('PO3',             ['PO3_UP', 'PO3_DOWN']),
        ('CHOCH',           ['BULLISH_CHOCH', 'BEARISH_CHOCH']),
        ('MSS',             ['MSS_BUY', 'MSS_SELL']),
        ('VSA',             ['VSA_SELL_CLIMAX', 'VSA_BUY_CLIMAX', 'VSA_NO_DEMAND', 'VSA_NO_SUPPLY']),
        ('DIVERGENCE',      ['RSI_BULL_DIV', 'RSI_BEAR_DIV', 'HIDDEN_BULL_DIV', 'HIDDEN_BEAR_DIV']),
        ('PIN_BAR',         ['PIN_BAR_BULL', 'PIN_BAR_BEAR']),
        ('ENGULFING',       ['ENGULFING_BULL', 'ENGULFING_BEAR']),
        ('MOMENTUM',        ['MOMENTUM_BUY', 'MOMENTUM_SELL']),
    ]
    for sig_type, tags in priority:
        for tag in tags:
            if tag in reasons:
                return sig_type
    return 'CONFLUENCE'


def generate_signal(df: pd.DataFrame,
                    liquidity_snapshot: Optional[Dict] = None,
                    htf_df: Optional[pd.DataFrame] = None,
                    **kwargs) -> SignalResult:
    """
    Convenience function — unda engine na toa signal moja moja.

    PARAMETERS:
        df                 : DataFrame ya entry timeframe
        liquidity_snapshot : Snapshot ya LIQUIDITY.py (hiari)
        htf_df             : DataFrame ya HTF (hiari)
        **kwargs           : Vigezo vya SignalEngine (lookback, rsi_period, nk.)

    RETURNS:
        SignalResult

    MFANO:
        >>> sig = generate_signal(df, lookback=150, verbose=False)
        >>> print(sig['direction'], sig['confidence'])
    """
    engine = SignalEngine(**{k: v for k, v in kwargs.items()
                             if k in SignalEngine.__init__.__code__.co_varnames})
    return engine.generate_signal(df, liquidity_snapshot=liquidity_snapshot,
                                  htf_df=htf_df)


# ==============================================================================
# SELF-TEST
# ==============================================================================

def _self_test():
    """
    Test ya msingi ya SignalEngine na data ya bandia.
    Inaendesha majaribio ya haraka bila data halisi za soko.
    """
    print("\n" + "="*60)
    print("  TJR SIGNALS.PY — SELF TEST")
    print("="*60)
    np.random.seed(42)
    n = 250
    close = 1.08 + np.cumsum(np.random.randn(n) * 0.0008)
    high  = close + np.abs(np.random.randn(n) * 0.0004)
    low   = close - np.abs(np.random.randn(n) * 0.0004)
    vol   = np.random.randint(500, 3000, n)
    df    = pd.DataFrame({
        'time':        pd.date_range('2025-01-01', periods=n, freq='1h'),
        'open':        close - np.random.randn(n) * 0.0002,
        'high':        high, 'low': low, 'close': close,
        'tick_volume': vol,
    })
    engine = SignalEngine(default_lookback=150, verbose=False)
    print(f"[1/5] ATR    : {engine.compute_atr(df):.6f}")
    print(f"[2/5] RSI    : {engine.compute_rsi(df):.2f}")
    print(f"[3/5] Trend  : {engine.classify_trend(df)}")
    print(f"[4/5] FVG    : {engine.detect_fvg(df)['type']}")
    sig = engine.generate_signal(df)
    print(f"[5/5] Signal : {sig}")
    print("\n  Viashiria vikuu:")
    for k in ['signal_type', 'direction', 'confidence', 'strength']:
        print(f"    {k:20s}: {sig.get(k)}")
    print("\n  SL/TP:")
    for k in ['sl', 'tp1', 'tp2', 'rr1', 'rr2']:
        v = sig.get('sl_tp', {}).get(k, 'N/A')
        print(f"    {k:20s}: {v}")
    print("\n  Sababu:", sig.get('reasons', [])[:8])
    print("\n" + "="*60)
    print("  SELF TEST IMEKAMILIKA ✓")
    print("="*60 + "\n")


if __name__ == '__main__':
    _self_test()
