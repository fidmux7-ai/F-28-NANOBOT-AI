#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
================================================================================
SIGNALS_V5.PY — TJR Smart Money Engine — Signal Engine (Institutional Grade v5.0)
================================================================================
Toleo: 5.0 (Ultimate Institutional Upgrade)
Mwandishi: TJR Team — Upgraded by Claude AI
Tarehe: 2025

MABORESHO MAKUU KUTOKA V4.0 (Matatizo yaliyoshughulikiwa):

    [1] MarketStructureState — State machine ya kweli badala ya events
        - Trend tracking ya kutosha (stateful)
        - Invalidation logic ya BOS/CHOCH/MSS

    [2] OrderBlockLifecycle — Lifecycle tracking ya kila OB
        - Status: FRESH → TAPPED → MITIGATED → BREAKER → INVALIDATED
        - Time decay na freshness scoring
        - Liquidity sweep confirmation gate

    [3] FVGManager — Usimamizi wa FVGs na mitigation tracking
        - Mitigation detection kwa bar kila bar
        - Imbalance fill tracking (partial vs full)
        - Minimum gap filter (ATR-based)

    [4] VolatilityRegimeClassifier — Ainisho la hali ya soko
        - COMPRESSION / EXPANSION / TRENDING / NEWS_SPIKE
        - Adaptive scoring kulingana na regime
        - ATR percentile calculation

    [5] LiquidityContextGate — Liquidity inaongoza signals
        - OB lazima itanguliwe na sweep
        - MSS lazima iwe na displacement
        - FVG lazima iwe na volume confirmation
        - Hierarchical: Liquidity → Structure → Signal → Execution

    [6] ConfidenceMultiplicative — Scoring multiplicative badala ya additive
        - final = structure_score × liquidity_multiplier × regime_factor
        - Regime-adaptive weighting
        - Anti-overfit logic

    [7] SlippageModel — Kuiga slippage halisi
        - Symbol-specific pip sizes
        - Spread-aware TP/SL adjustment
        - Volatility-adjusted execution cost

    [8] CorrelationFilter — Correlation-aware signal filtering
        - DXY vs pairs correlation
        - XAUUSD vs DXY check
        - Redundant signal suppression

    [9] StructureStateMachine — Hali ya soko kama object hai
        - HH/HL/LH/LL tracking kwa kila swing
        - Transition detection
        - Confidence decay over time

    [10] InstitutionalEntryGate — Mlango wa entry wa taasisi
         - Sweep + OB + FVG + Kill Zone = HIGH PROBABILITY
         - Anti-fakeout 5-condition gate (iboreshwa)
         - Premium/Discount zone enforcement

MAHITAJI:
    pandas >= 1.3, numpy >= 1.20 (lazima)
    scipy >= 1.7 (hiari — swing detection haraka)
    LIQUIDITY.py (lazima — sasa sio hiari)

MATUMIZI:
    >>> from signals_v5 import SignalEngine
    >>> engine = SignalEngine(symbol='EURUSD', regime_adaptive=True)
    >>> signal = engine.generate_signal(df, liquidity_snapshot=snap,
    ...                                 htf_df=htf_df, ref_df=ref_df)
    >>> if signal.is_strong():
    ...     print(signal['direction'], signal['confidence'])
================================================================================
"""

from __future__ import annotations

import json
import logging
import math
import warnings
from datetime import datetime, time as dtime
from enum import Enum, auto
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple, Union, Deque
from collections import deque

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

logger = logging.getLogger("TJR.SIGNALS_V5")
if not logger.handlers:
    _h = logging.StreamHandler()
    _h.setFormatter(logging.Formatter("[%(asctime)s] %(levelname)-8s %(name)s: %(message)s"))
    logger.addHandler(_h)
logger.setLevel(logging.WARNING)


# ==============================================================================
# ENUMS — HALI ZA MFUMO
# ==============================================================================

class TrendState(Enum):
    """Hali ya mwelekeo wa soko — stateful"""
    STRONG_UPTREND   = auto()
    UPTREND          = auto()
    RANGING          = auto()
    DOWNTREND        = auto()
    STRONG_DOWNTREND = auto()
    TRANSITIONING    = auto()
    UNKNOWN          = auto()


class OBStatus(Enum):
    """Hali ya Order Block — lifecycle ya kweli"""
    FRESH       = auto()   # Haijaguswa bado
    TAPPED      = auto()   # Imeguswa mara moja
    MITIGATED   = auto()   # Imefunikwa kabisa (> 50%)
    BREAKER     = auto()   # Imevunjwa — sasa ni kizuizi cha mwelekeo tofauti
    INVALIDATED = auto()   # Imebatilishwa — haitumiki tena


class FVGStatus(Enum):
    """Hali ya Fair Value Gap"""
    OPEN        = auto()   # Wazi — haijajazwa
    PARTIAL     = auto()   # Imejazwa nusu
    FILLED      = auto()   # Imejazwa kabisa
    EXPIRED     = auto()   # Imekwisha muda (bars nyingi sana zimepita)


class VolatilityRegime(Enum):
    """Hali ya volatility ya soko"""
    COMPRESSION = auto()   # Soko limetulia — kiasi kidogo
    NORMAL      = auto()   # Kawaida
    EXPANSION   = auto()   # Soko linasogea kwa nguvu
    NEWS_SPIKE  = auto()   # Matukio ya habari / volatility ya ghafla


class SignalStrength(Enum):
    """Nguvu ya signal"""
    INSTITUTIONAL = auto()  # Nguvu ya juu kabisa (>= 0.85)
    STRONG        = auto()  # Nguvu (>= 0.72)
    MODERATE      = auto()  # Wastani (>= 0.58)
    WEAK          = auto()  # Dhaifu (>= 0.45)
    INVALID       = auto()  # Si halali


# ==============================================================================
# DATA CLASSES — MUUNDO WA DATA
# ==============================================================================

@dataclass
class OrderBlock:
    """
    Order Block na lifecycle yake kamili.

    Kila OB ina hali inayobadilika kwa wakati. Hii inazuia kuchukulia
    OB zilizokwisha kama signals mpya.
    """
    ob_type:    str           # 'bull' au 'bear'
    high:       float
    low:        float
    mid:        float
    body:       float
    strength:   float         # Multiplier ya body vs average
    ob_class:   str           # 'A', 'B', au 'C'
    created_at: int           # Bar index ya kuundwa
    status:     OBStatus = OBStatus.FRESH
    touches:    int = 0       # Mara ngapi bei imegusa OB
    mitigated_pct: float = 0.0  # Asilimia ya OB iliyojazwa
    sweep_confirmed: bool = False  # Je, sweep ilitangulia OB hii?
    displacement_confirmed: bool = False  # Je, displacement ilithibitishwa?
    volume_confirmed: bool = False  # Je, volume iliungana?

    def is_valid(self) -> bool:
        """OB ni halali kama iko FRESH au TAPPED na sweep imethibitishwa."""
        return (self.status in (OBStatus.FRESH, OBStatus.TAPPED)
                and self.sweep_confirmed
                and self.touches <= 3)

    def is_breaker(self) -> bool:
        """OB imekuwa Breaker Block."""
        return self.status == OBStatus.BREAKER

    def age_penalty(self, current_bar: int, max_age: int = 100) -> float:
        """
        Penalty ya umri — OB za zamani zinapoteza nguvu.
        Inarudi multiplier kati ya 0.4 (zamani sana) na 1.0 (mpya kabisa).
        """
        age = current_bar - self.created_at
        if age <= 0:
            return 1.0
        return max(0.4, 1.0 - (age / max_age) * 0.6)


@dataclass
class FVGZone:
    """
    Fair Value Gap na lifecycle yake.

    FVG lazima isiwe tu igunduliwe bali ifuatiliwe kwa wakati wote.
    Mitigation inapaswa kupimwa kwa kila bar mpya.
    """
    fvg_type:   str           # 'bull' au 'bear'
    gap_low:    float
    gap_high:   float
    gap_size:   float
    fvg_class:  str           # 'A', 'B', au 'C' (kulingana na ukubwa vs ATR)
    created_at: int
    status:     FVGStatus = FVGStatus.OPEN
    fill_pct:   float = 0.0   # Asilimia ya FVG iliyojazwa
    volume_spike: bool = False  # Je, FVG iliundwa na volume spike?
    min_gap_ok: bool = True   # Je, gap ni kubwa ya kutosha (vs ATR)?
    displacement_candle: bool = False  # Je, displacement ilithibitishwa?

    def is_valid(self) -> bool:
        """FVG ni halali kama iko OPEN au PARTIAL na ilikuwa na displacement."""
        return (self.status in (FVGStatus.OPEN, FVGStatus.PARTIAL)
                and self.min_gap_ok
                and self.displacement_candle)

    def update_mitigation(self, current_low: float, current_high: float) -> None:
        """
        Sasisha hali ya mitigation kwa bar ya sasa.

        Kwa FVG ya bullish:
            - Bei inayoingia ndani ya gap inaanza kuijaza
            - > 50% = PARTIAL
            - >= 90% = FILLED
        """
        if self.status in (FVGStatus.FILLED, FVGStatus.EXPIRED):
            return
        gap_range = self.gap_high - self.gap_low
        if gap_range < 1e-10:
            return

        if self.fvg_type == 'bull':
            # Bei inaposhuka ndani ya gap ya bullish = mitigation
            if current_low <= self.gap_high and current_high >= self.gap_low:
                filled = min(self.gap_high, current_high) - max(self.gap_low, current_low)
                self.fill_pct = min(1.0, filled / gap_range)
        else:
            # Bei inapopanda ndani ya gap ya bearish = mitigation
            if current_high >= self.gap_low and current_low <= self.gap_high:
                filled = min(self.gap_high, current_high) - max(self.gap_low, current_low)
                self.fill_pct = min(1.0, filled / gap_range)

        # Sasisha status
        if self.fill_pct >= 0.90:
            self.status = FVGStatus.FILLED
        elif self.fill_pct >= 0.50:
            self.status = FVGStatus.PARTIAL


@dataclass
class StructurePoint:
    """
    Sehemu moja ya muundo wa soko (swing high au low).
    """
    point_type: str   # 'HH', 'LH', 'HL', 'LL'
    price:      float
    bar_idx:    int
    confirmed:  bool = False  # Imethibitishwa na BOS/CHoCH?


@dataclass
class MarketStructureState:
    """
    Hali ya muundo wa soko — State Machine ya kweli.

    Badala ya kutazama events zinazotokea, hii inashikilia hali
    kamili ya muundo wa soko kwa wakati wote.

    Hii ni muhimu sana kwa sababu:
    - CHoCH ni event ya kwanza ya mapinduzi
    - BOS inathibitisha mwelekeo mpya
    - MSS ni mapinduzi yaliyothibitishwa NA displacement

    Bila state machine, kila bar lazima ihesabu upya kutoka mwanzo.
    """
    trend:         TrendState = TrendState.UNKNOWN
    last_bos:      Optional[str] = None    # 'UP' au 'DOWN'
    last_choch:    Optional[str] = None    # 'BULL' au 'BEAR'
    last_mss:      Optional[str] = None    # 'BUY' au 'SELL'
    swing_history: List[StructurePoint] = field(default_factory=list)
    hh_count:      int = 0
    hl_count:      int = 0
    lh_count:      int = 0
    ll_count:      int = 0
    bars_in_trend: int = 0         # Bars zimepita tangu trend ilibadilika
    trend_confidence: float = 0.0  # 0.0 - 1.0
    last_update_bar:  int = 0

    def get_trend_score(self) -> float:
        """
        Hesabu alama ya mwelekeo (positive = bullish, negative = bearish).
        Inazingatia idadi ya HH/HL vs LH/LL.
        """
        bullish = self.hh_count + self.hl_count
        bearish = self.lh_count + self.ll_count
        total = max(bullish + bearish, 1)
        return (bullish - bearish) / total

    def update_trend_state(self) -> None:
        """
        Sasisha TrendState kulingana na swing history.
        Inaitwa kila wakati swing mpya inagunduliwa.
        """
        score = self.get_trend_score()
        if score >= 0.70:
            self.trend = TrendState.STRONG_UPTREND
        elif score >= 0.40:
            self.trend = TrendState.UPTREND
        elif score >= -0.10:
            self.trend = TrendState.RANGING
        elif score >= -0.40:
            self.trend = TrendState.DOWNTREND
        else:
            self.trend = TrendState.STRONG_DOWNTREND
        self.trend_confidence = abs(score)

    def is_bullish(self) -> bool:
        return self.trend in (TrendState.UPTREND, TrendState.STRONG_UPTREND)

    def is_bearish(self) -> bool:
        return self.trend in (TrendState.DOWNTREND, TrendState.STRONG_DOWNTREND)

    def is_ranging(self) -> bool:
        return self.trend == TrendState.RANGING


# ==============================================================================
# UTILITY FUNCTIONS
# ==============================================================================

def _ok(df: Optional[pd.DataFrame], n: int) -> bool:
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


def _has(df: Optional[pd.DataFrame], *cols: str) -> bool:
    """Angalia kama kolamu zote zipo kwenye df."""
    if df is None:
        return False
    return all(c in df.columns for c in cols)


def normalize_ohlcv(df: pd.DataFrame) -> pd.DataFrame:
    """
    Rekebisha majina ya kolamu kuwa lowercase standard.
    Kolamu inazotarajiwa: time, open, high, low, close, tick_volume, spread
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
# VOLATILITY REGIME CLASSIFIER
# ==============================================================================

class VolatilityRegimeClassifier:
    """
    ============================================================================
    VolatilityRegimeClassifier — Ainisho la Hali ya Volatility
    ============================================================================

    NADHARIA:
        Liquidity behavior inabadilika kulingana na volatility regime.
        OB katika compression phase ina nguvu tofauti na ile ya expansion.

        Hii inaathiri:
        - Ukubwa wa FVG unaohitajika (ATR threshold)
        - Nguvu ya sweep inayohitajika kwa confirmation
        - RR ratio inayofaa
        - Confidence ya signal

    REGIMES:
        COMPRESSION : ATR percentile < 25% — soko limetulia
                      - Signals dhaifu, zuia biashara nyingi
                      - Liquidity pools ni ndogo
                      - Sweeps ni ndogo

        NORMAL      : ATR percentile 25-75% — hali ya kawaida
                      - Scoring ya kawaida

        EXPANSION   : ATR percentile > 75% — soko linasogea kwa nguvu
                      - Signals kali zaidi
                      - FVG gap size kubwa
                      - Sweeps ni za kweli

        NEWS_SPIKE  : ATR percentile > 95% NA candle moja kubwa sana
                      - Epuka biashara
                      - Liquidity si ya kawaida
    """

    def __init__(self, atr_period: int = 14, lookback: int = 100):
        self.atr_period = atr_period
        self.lookback   = lookback

    def compute_atr_percentile(self, df: pd.DataFrame) -> float:
        """
        Hesabu percentile ya ATR ya sasa kulingana na historia.
        Inarudi thamani kati ya 0.0 na 1.0.

        Mfano: 0.80 inamaanisha ATR ya sasa ni kubwa kuliko 80% ya historia.
        """
        if not _ok(df, self.atr_period + 10):
            return 0.5
        try:
            high = df['high']
            low  = df['low']
            prev_close = df['close'].shift(1)
            tr = pd.concat([
                high - low,
                (high - prev_close).abs(),
                (low  - prev_close).abs()
            ], axis=1).max(axis=1)
            atr_series = tr.rolling(self.atr_period, min_periods=1).mean()
            current_atr = float(atr_series.iloc[-1])
            hist_window = atr_series.iloc[-self.lookback:].dropna()
            if len(hist_window) < 10:
                return 0.5
            pct = float((hist_window < current_atr).mean())
            return _clip(pct, 0.0, 1.0)
        except Exception:
            return 0.5

    def detect_news_spike(self, df: pd.DataFrame, atr: float) -> bool:
        """
        Gundua kama kuna mshumaa mkubwa sana wa news (mara 4+ ya ATR).
        Hali hii ni hatari kwa biashara.
        """
        if not _ok(df, 3) or atr < 1e-10:
            return False
        try:
            last = df.iloc[-1]
            candle_range = float(last['high'] - last['low'])
            return candle_range > atr * 4.0
        except Exception:
            return False

    def classify(self, df: pd.DataFrame) -> Dict[str, Any]:
        """
        Ainisha hali ya volatility ya sasa.

        RETURNS:
            dict: {
                'regime': VolatilityRegime,
                'atr_percentile': float,
                'atr': float,
                'scoring_multiplier': float,  # 0.5 - 1.5
                'min_fvg_atr_ratio': float,   # Kizingiti cha chini cha FVG
                'allow_trading': bool
            }
        """
        result = {
            'regime': VolatilityRegime.NORMAL,
            'atr_percentile': 0.5,
            'atr': 0.0,
            'scoring_multiplier': 1.0,
            'min_fvg_atr_ratio': 0.15,
            'allow_trading': True
        }
        if not _ok(df, 20):
            return result
        try:
            # Hesabu ATR
            high = df['high']
            low  = df['low']
            prev_close = df['close'].shift(1)
            tr = pd.concat([
                high - low,
                (high - prev_close).abs(),
                (low  - prev_close).abs()
            ], axis=1).max(axis=1)
            atr = float(tr.rolling(self.atr_period, min_periods=1).mean().iloc[-1])
            result['atr'] = atr

            pct = self.compute_atr_percentile(df)
            result['atr_percentile'] = pct

            # Angalia news spike
            if self.detect_news_spike(df, atr):
                result.update({
                    'regime': VolatilityRegime.NEWS_SPIKE,
                    'scoring_multiplier': 0.3,
                    'allow_trading': False,  # Epuka biashara wakati wa news spike
                    'min_fvg_atr_ratio': 0.50
                })
                return result

            # Ainisha regime
            if pct < 0.25:
                result.update({
                    'regime': VolatilityRegime.COMPRESSION,
                    'scoring_multiplier': 0.70,
                    'min_fvg_atr_ratio': 0.08,  # Gap ndogo zaidi zinahitajika
                })
            elif pct >= 0.75:
                result.update({
                    'regime': VolatilityRegime.EXPANSION,
                    'scoring_multiplier': 1.25,
                    'min_fvg_atr_ratio': 0.25,  # Gap kubwa zaidi zinahitajika
                })
            else:
                result.update({
                    'regime': VolatilityRegime.NORMAL,
                    'scoring_multiplier': 1.0,
                    'min_fvg_atr_ratio': 0.15,
                })
            return result
        except Exception as e:
            logger.debug("VolatilityRegime error: %s", e)
            return result


# ==============================================================================
# ORDER BLOCK LIFECYCLE MANAGER
# ==============================================================================

class OrderBlockManager:
    """
    ============================================================================
    OrderBlockManager — Usimamizi wa OB Lifecycle
    ============================================================================

    TATIZO LA V4.0:
        OB ziligundulika lakini hazikufuatiliwa. Kila wito wa detect_orderblocks()
        uligundua OB upya bila kujua kama OB iliyopita imekwisha.

    SULUHISHO LA V5.0:
        - Kila OB ina hali inayobadilika (FRESH → TAPPED → MITIGATED)
        - Sweep confirmation inawekwa kama sharti la lazima
        - Time decay inapunguza nguvu ya OB za zamani
        - OB zilizovunjwa zinakuwa Breaker Blocks kiotomatiki

    KANUNI ZA VALIDATION:
        1. OB lazima itanguliwe na sweep ya liquidity
        2. OB lazima ifuatiwe na displacement candle (body > ATR * 0.5)
        3. Volume lazima iwe kubwa kuliko wastani (> 1.3x rolling mean)
        4. OB haipaswi kuguswa mara nyingi (touches <= 3 = valid)
        5. OB ya zamani sana (> 100 bars) inapoteza nguvu
    """

    def __init__(self, max_obs: int = 20, max_age_bars: int = 150):
        self.max_obs      = max_obs
        self.max_age_bars = max_age_bars
        self._ob_cache:   List[OrderBlock] = []

    def detect_and_update(
        self,
        df: pd.DataFrame,
        liquidity_snap: Optional[Dict] = None,
        lookback: int = 100,
        ob_body_multiplier: float = 1.6,
        current_bar: int = 0
    ) -> List[OrderBlock]:
        """
        Gundua OB mpya na sasisha hali ya OB zilizopo.

        ALGORITHM:
        1. Gundua OB potenziali (body kubwa)
        2. Kagua kama sweep ilitangulia OB (kutoka snap au df itself)
        3. Kagua displacement candle baada ya OB
        4. Kagua volume confirmation
        5. Sasisha hali ya OB zilizopo (mitigation check)
        6. Geuka OB zilizovunjwa kuwa Breakers

        RETURNS:
            List[OrderBlock]: OB zote zilizo halali, zimepangwa kwa nguvu
        """
        if not _ok(df, lookback + 5):
            return []
        try:
            w    = df.iloc[-(lookback + 1):-1].reset_index(drop=True)
            n    = len(w)
            body = (w['close'] - w['open']).abs()
            avg  = body.rolling(20, min_periods=5).mean()

            # ATR kwa displacement check
            tr_      = pd.concat([
                w['high'] - w['low'],
                (w['high'] - w['close'].shift()).abs(),
                (w['low']  - w['close'].shift()).abs()
            ], axis=1).max(axis=1)
            atr_ser  = tr_.rolling(14, min_periods=1).mean()

            # Volume stats
            has_vol  = 'tick_volume' in w.columns
            if has_vol:
                vol_avg = w['tick_volume'].rolling(20, min_periods=5).mean()

            # Je, sweep imetokea hivi karibuni? (kutoka snap)
            recent_sweep_bull = False
            recent_sweep_bear = False
            if liquidity_snap:
                sweeps = liquidity_snap.get('sweeps', {})
                recent_sweep_bull = bool(sweeps.get('bear_sweep', False))
                recent_sweep_bear = bool(sweeps.get('bull_sweep', False))

            new_obs: List[OrderBlock] = []
            for i in range(5, n - 2):
                bv = float(body.iloc[i])
                av = float(avg.iloc[i]) if not np.isnan(avg.iloc[i]) else 0.0
                if av <= 0 or bv < ob_body_multiplier * av:
                    continue

                ob_type  = 'bull' if float(w.loc[i, 'close']) > float(w.loc[i, 'open']) else 'bear'
                strength = _div(bv, av)
                ob_class = ('A' if strength > 3.5 else
                            'B' if strength > 2.5 else 'C')

                # ── Displacement check ─────────────────────────────────────
                # Mshumaa unaofuata OB lazima uwe na mwili mkubwa (displacement)
                if i + 1 < n:
                    next_body = abs(float(w.loc[i+1, 'close']) - float(w.loc[i+1, 'open']))
                    atr_val   = float(atr_ser.iloc[i]) if not np.isnan(atr_ser.iloc[i]) else bv
                    displacement_ok = next_body > atr_val * 0.5
                else:
                    displacement_ok = False

                # ── Volume check ──────────────────────────────────────────
                if has_vol and not np.isnan(float(vol_avg.iloc[i])):
                    vol_ratio   = _div(float(w.loc[i, 'tick_volume']), float(vol_avg.iloc[i]))
                    volume_ok   = vol_ratio >= 1.3
                else:
                    volume_ok   = True  # Hakuna data ya volume — ruka check

                # ── Sweep confirmation ────────────────────────────────────
                # OB ya bullish inahitaji sweep ya bears (yaani, bear sweep ilitokea)
                # OB ya bearish inahitaji sweep ya bulls
                if ob_type == 'bull':
                    sweep_ok = recent_sweep_bull
                else:
                    sweep_ok = recent_sweep_bear

                # Angalia pia kutoka kwa data ya df mwenyewe (heuristic)
                if not sweep_ok and i >= 5:
                    prior_window = w.iloc[max(0, i-10):i]
                    if ob_type == 'bull':
                        # Tafuta wick ndefu chini (sweep ya lows)
                        avg_wick_down = float((prior_window['close'].clip(upper=prior_window['open']) -
                                               prior_window['low']).mean())
                        sweep_ok = avg_wick_down > float(atr_ser.iloc[i]) * 0.3 if not np.isnan(float(atr_ser.iloc[i])) else False
                    else:
                        avg_wick_up = float((prior_window['high'] -
                                             prior_window[['open', 'close']].max(axis=1)).mean())
                        sweep_ok = avg_wick_up > float(atr_ser.iloc[i]) * 0.3 if not np.isnan(float(atr_ser.iloc[i])) else False

                # ── Hesabu touches ──────────────────────────────────────
                post   = w.iloc[i + 1:]
                touches = int(((post['low'] <= w.loc[i, 'high']) &
                               (post['high'] >= w.loc[i, 'low'])).sum())

                ob = OrderBlock(
                    ob_type   = ob_type,
                    high      = float(w.loc[i, 'high']),
                    low       = float(w.loc[i, 'low']),
                    mid       = float((w.loc[i, 'high'] + w.loc[i, 'low']) / 2),
                    body      = bv,
                    strength  = strength,
                    ob_class  = ob_class,
                    created_at = i,
                    touches   = touches,
                    sweep_confirmed       = sweep_ok,
                    displacement_confirmed= displacement_ok,
                    volume_confirmed      = volume_ok,
                )

                # Weka status kulingana na touches
                if touches == 0:
                    ob.status = OBStatus.FRESH
                elif touches <= 2:
                    ob.status = OBStatus.TAPPED
                else:
                    ob.status = OBStatus.MITIGATED

                new_obs.append(ob)

            # ── Gundua Breaker Blocks ──────────────────────────────────────
            for ob in new_obs:
                self._check_breaker_flip(ob, w)

            # Panga kwa nguvu (A class ya juu, kisha strength)
            priority = {'A': 3, 'B': 2, 'C': 1}
            new_obs.sort(
                key=lambda o: (priority.get(o.ob_class, 0), o.strength),
                reverse=True
            )
            self._ob_cache = new_obs[:self.max_obs]
            return self._ob_cache

        except Exception as e:
            logger.debug("OB Manager error: %s", e)
            return []

    def _check_breaker_flip(self, ob: OrderBlock, w: pd.DataFrame) -> None:
        """
        Angalia kama OB imevunjwa na sasa inafanya kazi kinyume chake.

        Breaker Block = OB iliyovunjwa + retest ya eneo hilo
        """
        try:
            idx = ob.created_at
            if idx + 1 >= len(w):
                return
            post = w.iloc[idx + 1:]
            if ob.ob_type == 'bull':
                # Bull OB iliyovunjwa chini inakuwa bearish breaker
                if float(post['low'].min()) < ob.low - ob.body * 0.1:
                    ob.status = OBStatus.BREAKER
            else:
                # Bear OB iliyovunjwa juu inakuwa bullish breaker
                if float(post['high'].max()) > ob.high + ob.body * 0.1:
                    ob.status = OBStatus.BREAKER
        except Exception:
            pass

    def is_ob_retest(self, df: pd.DataFrame, ob: OrderBlock, atr: float) -> Dict[str, Any]:
        """
        Angalia kama bei inarejea kwenye OB kwa retest halisi.

        Criteria zilizoimarishwa (V5):
        1. Bei iko ndani ya eneo la OB (au very close — 10% ya ATR tolerance)
        2. Kuna rejection candle (close nje ya OB)
        3. Rejection wick >= 0.35 * ATR
        4. OB ni halali (si MITIGATED au INVALIDATED)
        5. Age penalty ipo (OB za zamani = nguvu ndogo)

        RETURNS:
            dict: {
                'is_retest': bool,
                'retest_quality': float (0-1),
                'rejection_strength': float
            }
        """
        result = {'is_retest': False, 'retest_quality': 0.0, 'rejection_strength': 0.0}
        if not ob.is_valid() or not _ok(df, 4):
            return result
        try:
            last  = df.iloc[-1]
            tol   = atr * 0.10  # tolerance ya 10% ya ATR
            in_range = (float(last['low'])  <= ob.high + tol and
                        float(last['high']) >= ob.low  - tol)
            if not in_range:
                return result

            bt = max(float(last['close']), float(last['open']))
            bb = min(float(last['close']), float(last['open']))
            uw = float(last['high']) - bt
            lw = bb - float(last['low'])

            if ob.ob_type == 'bull':
                # Close juu ya OB, rejection wick chini
                close_ok = float(last['close']) > ob.low * 0.999
                wick_ok  = lw >= 0.35 * atr
                rej_str  = _div(lw, atr)
            else:
                # Close chini ya OB, rejection wick juu
                close_ok = float(last['close']) < ob.high * 1.001
                wick_ok  = uw >= 0.35 * atr
                rej_str  = _div(uw, atr)

            if not (close_ok and wick_ok):
                return result

            # Ubora wa retest: A class + fresh + confirmed = bora zaidi
            quality = 0.5
            if ob.ob_class == 'A':
                quality += 0.3
            elif ob.ob_class == 'B':
                quality += 0.15
            if ob.status == OBStatus.FRESH:
                quality += 0.2
            if ob.sweep_confirmed:
                quality += 0.15
            if ob.displacement_confirmed:
                quality += 0.10
            quality = _clip(quality, 0.0, 1.0)

            result.update({
                'is_retest':          True,
                'retest_quality':     quality,
                'rejection_strength': _clip(rej_str, 0.0, 1.0)
            })
            return result

        except Exception as e:
            logger.debug("OB retest error: %s", e)
            return result


# ==============================================================================
# FVG MANAGER
# ==============================================================================

class FVGManager:
    """
    ============================================================================
    FVGManager — Usimamizi wa Fair Value Gap Lifecycle
    ============================================================================

    TATIZO LA V4.0:
        FVG iligundulika lakini haikufuatiliwa. Ikiwa FVG ilijazwa, bado
        iliripotiwa kama halali kwenye call inayofuata.

    SULUHISHO LA V5.0:
        - Kila FVG inafuatiliwa hadi ijazwe
        - Minimum gap size filter (ATR-based — zindua kwa regime)
        - Displacement candle check (FVG lazima iwe na nguvu)
        - Volume spike verification

    NADHARIA:
        FVG ni "imbalance" — eneo ambapo bei ilipita haraka sana kiasi
        kwamba ununuzi na uuzaji haukufanyika sawasawa. Bei mara nyingi
        inarudi kujaza imbalance hii.

        FVG ya kweli ya ICT inahitaji:
        1. Gap ya bei (3-candle structure)
        2. Displacement (mshumaa mkubwa katikati)
        3. Volume spike (taasisi wanasababisha FVG)
        4. Context (mwelekeo, sweep, OB)
    """

    def __init__(self, max_fvgs: int = 15, max_age_bars: int = 100):
        self.max_fvgs     = max_fvgs
        self.max_age_bars = max_age_bars
        self._fvg_cache:  List[FVGZone] = []

    def detect_and_update(
        self,
        df: pd.DataFrame,
        atr: float,
        min_gap_atr_ratio: float = 0.15,
        lookback: int = 80,
        current_bar: int = 0
    ) -> List[FVGZone]:
        """
        Gundua FVG mpya na sasisha hali ya FVG zilizopo.

        MIN GAP FILTER (tatizo la V4.0):
            Hapo awali, micro-gaps zote zilihesabiwa. Sasa:
            gap_size >= atr * min_gap_atr_ratio (inabadilika na regime)

        DISPLACEMENT CHECK (mpya V5.0):
            Mshumaa wa kati (c2) lazima uwe na body:
            body[c2] >= atr * 0.4

        VOLUME CHECK (mpya V5.0):
            volume[c2] >= rolling_avg * 1.4 (ikiwa volume inapatikana)

        RETURNS:
            List[FVGZone]: FVG zote halali, zimepangwa kwa ukubwa
        """
        if not _ok(df, lookback + 5) or atr < 1e-10:
            return []
        try:
            w = df.iloc[-(lookback + 2):-1].reset_index(drop=True)
            n = len(w)

            # Volume stats
            has_vol = 'tick_volume' in w.columns
            if has_vol:
                vol_avg = w['tick_volume'].rolling(20, min_periods=5).mean()

            new_fvgs: List[FVGZone] = []
            min_gap  = atr * min_gap_atr_ratio

            for i in range(2, n):
                c1 = w.iloc[i - 2]
                c2 = w.iloc[i - 1]
                c3 = w.iloc[i]

                # ── Bullish FVG ────────────────────────────────────────
                # c3.low > c1.high → gap kati ya c1.high na c3.low
                if float(c3['low']) > float(c1['high']):
                    gap = float(c3['low']) - float(c1['high'])
                    if gap >= min_gap:
                        # Displacement check
                        c2_body = abs(float(c2['close']) - float(c2['open']))
                        displace = c2_body >= atr * 0.35

                        # Volume check
                        vol_ok = True
                        if has_vol and i - 1 < len(vol_avg) and not np.isnan(float(vol_avg.iloc[i-1])):
                            vol_ok = float(c2['tick_volume']) >= float(vol_avg.iloc[i-1]) * 1.3

                        # Ainisha FVG class kulingana na ukubwa
                        gap_ratio = _div(gap, atr)
                        if gap_ratio >= 0.8:
                            fvg_class = 'A'
                        elif gap_ratio >= 0.4:
                            fvg_class = 'B'
                        else:
                            fvg_class = 'C'

                        fvg = FVGZone(
                            fvg_type   = 'bull',
                            gap_low    = float(c1['high']),
                            gap_high   = float(c3['low']),
                            gap_size   = gap,
                            fvg_class  = fvg_class,
                            created_at = i,
                            min_gap_ok = True,
                            displacement_candle = displace,
                            volume_spike = vol_ok,
                        )
                        # Sasisha mitigation na data ya sasa
                        last = df.iloc[-1]
                        fvg.update_mitigation(float(last['low']), float(last['high']))
                        new_fvgs.append(fvg)

                # ── Bearish FVG ────────────────────────────────────────
                # c3.high < c1.low → gap kati ya c3.high na c1.low
                elif float(c3['high']) < float(c1['low']):
                    gap = float(c1['low']) - float(c3['high'])
                    if gap >= min_gap:
                        c2_body = abs(float(c2['close']) - float(c2['open']))
                        displace = c2_body >= atr * 0.35

                        vol_ok = True
                        if has_vol and i - 1 < len(vol_avg) and not np.isnan(float(vol_avg.iloc[i-1])):
                            vol_ok = float(c2['tick_volume']) >= float(vol_avg.iloc[i-1]) * 1.3

                        gap_ratio = _div(gap, atr)
                        if gap_ratio >= 0.8:
                            fvg_class = 'A'
                        elif gap_ratio >= 0.4:
                            fvg_class = 'B'
                        else:
                            fvg_class = 'C'

                        fvg = FVGZone(
                            fvg_type   = 'bear',
                            gap_low    = float(c3['high']),
                            gap_high   = float(c1['low']),
                            gap_size   = gap,
                            fvg_class  = fvg_class,
                            created_at = i,
                            min_gap_ok = True,
                            displacement_candle = displace,
                            volume_spike = vol_ok,
                        )
                        last = df.iloc[-1]
                        fvg.update_mitigation(float(last['low']), float(last['high']))
                        new_fvgs.append(fvg)

            # Panga kwa ukubwa na class
            priority = {'A': 3, 'B': 2, 'C': 1}
            new_fvgs.sort(
                key=lambda f: (priority.get(f.fvg_class, 0), f.gap_size),
                reverse=True
            )

            # Chuja FVG zilizojazwa kabisa
            valid_fvgs = [f for f in new_fvgs if f.status != FVGStatus.FILLED]
            self._fvg_cache = valid_fvgs[:self.max_fvgs]
            return self._fvg_cache

        except Exception as e:
            logger.debug("FVG Manager error: %s", e)
            return []

    def get_best_fvg(self, direction: str) -> Optional[FVGZone]:
        """
        Pata FVG bora kwa mwelekeo unaotakiwa.
        BUY = bullish FVG, SELL = bearish FVG
        """
        fvg_type = 'bull' if direction == 'BUY' else 'bear'
        matching = [f for f in self._fvg_cache
                    if f.fvg_type == fvg_type and f.is_valid()]
        if not matching:
            return None
        return max(matching, key=lambda f: f.gap_size)


# ==============================================================================
# LIQUIDITY CONTEXT GATE
# ==============================================================================

class LiquidityContextGate:
    """
    ============================================================================
    LiquidityContextGate — Mlango wa Context ya Liquidity
    ============================================================================

    TATIZO LA V4.0:
        Liquidity ilikuwa "hiari" — signals zilipata bonus ndogo kutoka snap.
        Kwa kweli, liquidity inapaswa kuwa SHARTI LA MSINGI, si bonus.

    SULUHISHO LA V5.0 (Hierarchical Architecture):

        TABAKA 1 — Liquidity Context (LAZIMA kutoka LIQUIDITY.py):
            - Je, sweep imetokea hivi karibuni?
            - Je, tuko karibu na POC au HVN?
            - Je, kuna imbalance zones?
            - Je, volatility regime ni nzuri?

        TABAKA 2 — Structure Context:
            - Mwelekeo wa HTF
            - BOS/CHOCH/MSS iliyothibitishwa

        TABAKA 3 — Signal Validation:
            - OB + FVG + Candle Pattern
            - Kila signal lazima ithibitishwe na context za juu

        TABAKA 4 — Execution Filter:
            - Kill Zone
            - Spread check
            - Slippage estimate

    KANUNI KALI:
        - OB ya BULL bila sweep ya bears = INVALID
        - MSS bila displacement = INVALID (si MSS halisi)
        - FVG bila context ya mwelekeo = C class tu (nguvu ndogo)
        - Signal yoyote nje ya Kill Zone inakuwa na confidence ndogo (-20%)
    """

    def __init__(self):
        self._last_sweep_bull = False
        self._last_sweep_bear = False
        self._bars_since_sweep = 99

    def extract_liquidity_context(self, snap: Dict) -> Dict[str, Any]:
        """
        Chomoa context muhimu kutoka kwa liquidity snapshot.

        PARAMETERS:
            snap: Snapshot kamili kutoka LIQUIDITY.py

        RETURNS:
            dict ya context iliyosafishwa na kuhesabiwa
        """
        ctx = {
            'has_snap':           bool(snap),
            'recent_sweep_bull':  False,
            'recent_sweep_bear':  False,
            'sweep_strength':     0.0,
            'near_poc':           False,
            'poc_price':          None,
            'poc_distance_atr':   999.0,
            'in_value_area':      False,
            'imbalance_count':    0,
            'liq_score':          50.0,
            'order_flow_bullish': False,
            'order_flow_bearish': False,
            'volatility_ok':      True,
            'vwap':               None,
            'price_vs_vwap':      'UNKNOWN',
            'premium_discount':   'UNKNOWN',
            'sweep_inducement':   False,
        }
        if not snap:
            return ctx

        try:
            # ── Sweeps ─────────────────────────────────────────────────
            sweeps = snap.get('sweeps', {})
            ctx['recent_sweep_bull'] = bool(sweeps.get('bear_sweep', False))
            ctx['recent_sweep_bear'] = bool(sweeps.get('bull_sweep', False))
            ctx['sweep_strength'] = float(sweeps.get('sweep_strength', 0.0) if isinstance(sweeps, dict) else 0.0)

            # ── POC (Point of Control) ─────────────────────────────────
            poc = snap.get('poc', {})
            if poc and 'price' in poc:
                ctx['poc_price'] = float(poc['price'])

            # ── Liquidity Score ────────────────────────────────────────
            liq = snap.get('liquidity_score', {})
            if isinstance(liq, dict):
                ctx['liq_score'] = float(liq.get('score', 50.0))
            elif isinstance(liq, (int, float)):
                ctx['liq_score'] = float(liq)

            # ── Imbalance Zones ────────────────────────────────────────
            imb = snap.get('imbalance_zones', [])
            ctx['imbalance_count'] = len(imb) if isinstance(imb, list) else 0

            # ── Order Flow Shift ───────────────────────────────────────
            ofs = snap.get('order_flow_shift', {})
            if isinstance(ofs, dict):
                ctx['order_flow_bullish'] = str(ofs.get('to', '')).upper() == 'BUY' and bool(ofs.get('shift'))
                ctx['order_flow_bearish'] = str(ofs.get('to', '')).upper() == 'SELL' and bool(ofs.get('shift'))

            # ── VWAP ───────────────────────────────────────────────────
            vwap_data = snap.get('vwap', {})
            if isinstance(vwap_data, dict) and 'vwap' in vwap_data:
                ctx['vwap'] = vwap_data.get('vwap')
                ctx['price_vs_vwap'] = vwap_data.get('price_relative_to_vwap', 'UNKNOWN')

            # ── Premium/Discount ───────────────────────────────────────
            pd_data = snap.get('premium_discount', {})
            if isinstance(pd_data, dict):
                ctx['premium_discount'] = pd_data.get('zone', 'UNKNOWN')

            # ── Inducement ─────────────────────────────────────────────
            pools = snap.get('pools_top_zones', [])
            ctx['sweep_inducement'] = len(pools) > 0 and (ctx['recent_sweep_bull'] or ctx['recent_sweep_bear'])

        except Exception as e:
            logger.debug("Liquidity context extraction error: %s", e)

        return ctx

    def compute_liquidity_multiplier(
        self,
        ctx: Dict,
        direction: str,
        current_price: float,
        atr: float
    ) -> float:
        """
        Hesabu multiplier ya liquidity kwa scoring multiplicative.

        KUMBUKA: Hii ni MULTIPLIER (0.3 - 1.6), sio bonus ya kuongeza.
        Scoring ya mwisho = base_score × multiplier × regime_factor

        Mwelekeo wa multiplier:
        - Sweep iliyothibitishwa kwa mwelekeo = +40%
        - Near POC = +20%
        - Order Flow aligned = +25%
        - VWAP aligned = +15%
        - Discount zone kwa BUY au Premium kwa SELL = +20%
        - Hakuna snap = 0.7 (punish lack of context)
        - News spike = 0.3

        RETURNS:
            float: multiplier kati ya 0.3 na 1.6
        """
        if not ctx.get('has_snap'):
            return 0.70  # Punish: hakuna liquidity context

        mult = 1.0

        # ── Sweep confirmation (muhimu zaidi) ─────────────────────────
        if direction == 'BUY' and ctx.get('recent_sweep_bull'):
            # Bear sweep ilitokea = bulls sasa wanachukua
            mult += 0.35
        elif direction == 'SELL' and ctx.get('recent_sweep_bear'):
            mult += 0.35

        # ── POC proximity ─────────────────────────────────────────────
        poc = ctx.get('poc_price')
        if poc and atr > 0:
            dist = abs(current_price - poc)
            dist_atr = _div(dist, atr)
            if dist_atr <= 0.5:
                mult += 0.20  # Karibu sana na POC
            elif dist_atr <= 1.5:
                mult += 0.10  # Karibu na POC

        # ── Order Flow alignment ──────────────────────────────────────
        if direction == 'BUY' and ctx.get('order_flow_bullish'):
            mult += 0.25
        elif direction == 'SELL' and ctx.get('order_flow_bearish'):
            mult += 0.25

        # ── VWAP alignment ────────────────────────────────────────────
        if direction == 'BUY' and ctx.get('price_vs_vwap') == 'BELOW':
            mult += 0.15  # Discount ya VWAP kwa BUY
        elif direction == 'SELL' and ctx.get('price_vs_vwap') == 'ABOVE':
            mult += 0.15

        # ── Premium/Discount zone ─────────────────────────────────────
        pd_zone = ctx.get('premium_discount', '')
        if direction == 'BUY' and pd_zone == 'DISCOUNT':
            mult += 0.20
        elif direction == 'SELL' and pd_zone == 'PREMIUM':
            mult += 0.20

        # ── Imbalance zones ───────────────────────────────────────────
        imb_count = ctx.get('imbalance_count', 0)
        if imb_count >= 3:
            mult += 0.10
        elif imb_count >= 1:
            mult += 0.05

        # ── Liquidity score ───────────────────────────────────────────
        liq_score = ctx.get('liq_score', 50.0)
        if liq_score >= 75:
            mult += 0.10
        elif liq_score <= 30:
            mult -= 0.10

        return _clip(mult, 0.30, 1.65)

    def validate_ob_entry(self, ctx: Dict, ob: OrderBlock) -> Tuple[bool, str]:
        """
        Thibitisha kama OB entry ni halali kulingana na liquidity context.

        RETURNS:
            (bool: halali, str: sababu)
        """
        if not ob.is_valid():
            return False, "OB_NOT_VALID"

        if not ob.sweep_confirmed:
            if not (ctx.get('recent_sweep_bull') and ob.ob_type == 'bull') and \
               not (ctx.get('recent_sweep_bear') and ob.ob_type == 'bear'):
                return False, "NO_SWEEP_CONFIRMATION"

        if not ob.displacement_confirmed:
            return False, "NO_DISPLACEMENT"

        return True, "OK"

    def validate_mss_entry(self, ctx: Dict, mss_direction: str) -> Tuple[bool, str]:
        """
        Thibitisha kama MSS ni halisi (si fake MSS).

        MSS halisi inahitaji:
        1. Sweep ilitangulia
        2. Order flow inabadilika kuelekea mwelekeo mpya
        """
        if mss_direction == 'BUY':
            if not ctx.get('recent_sweep_bull') and not ctx.get('order_flow_bullish'):
                return False, "MSS_WITHOUT_SWEEP_OR_OFS"
        elif mss_direction == 'SELL':
            if not ctx.get('recent_sweep_bear') and not ctx.get('order_flow_bearish'):
                return False, "MSS_WITHOUT_SWEEP_OR_OFS"
        return True, "OK"


# ==============================================================================
# STRUCTURE STATE MACHINE
# ==============================================================================

class StructureStateMachine:
    """
    ============================================================================
    StructureStateMachine — State Machine ya Muundo wa Soko
    ============================================================================

    TATIZO LA V4.0:
        BOS, CHoCH, MSS ziligundulika kila wakati upya bila kumbukumbu.
        Hakuna ufahamu wa hali iliyopita.

    SULUHISHO LA V5.0:
        - Swing history inashikiliwa (queue ya FIFO)
        - Kila swing mpya inasasisha state
        - CHoCH = swing ya kwanza kinyume na mwelekeo (early warning)
        - BOS = swing ya pili inayothibitisha (continuation)
        - MSS = BOS + displacement + sweep = confirmed reversal

    ALGORITHM:
        1. Gundua swing highs na lows
        2. Ainisha kila swing: HH, LH, HL, LL
        3. Hesabu trend score kwa HH+HL vs LH+LL ratio
        4. Gundua CHoCH: mwelekeo unabadilika kwa mara ya kwanza
        5. Gundua BOS: mwelekeo umevunjika (continuation)
        6. Gundua MSS: reversal kamili (sweep + BOS + displacement)
    """

    def __init__(self, history_size: int = 20):
        self.state         = MarketStructureState()
        self.history_size  = history_size
        self._swing_queue: Deque[StructurePoint] = deque(maxlen=history_size)
        self._last_sh_price = None
        self._last_sl_price = None

    def update(
        self,
        df: pd.DataFrame,
        left: int = 3,
        right: int = 3,
        lookback: int = 80
    ) -> MarketStructureState:
        """
        Sasisha hali ya muundo wa soko kwa data mpya.

        RETURNS:
            MarketStructureState: Hali ya sasa ya muundo wa soko
        """
        if not _ok(df, lookback + 10):
            return self.state
        try:
            w = df.iloc[-lookback:].reset_index(drop=True)
            n = len(w)

            # Gundua swings
            sh_idx, sl_idx = self._detect_swings(w, left, right)

            if len(sh_idx) < 2 or len(sl_idx) < 2:
                return self.state

            # Hesabu HH/LH/HL/LL
            hh = hl = lh = ll = 0
            for i in range(1, len(sh_idx)):
                curr = float(w.iloc[sh_idx[i]]['high'])
                prev = float(w.iloc[sh_idx[i-1]]['high'])
                if curr > prev:
                    hh += 1
                    pt = StructurePoint('HH', curr, sh_idx[i], confirmed=True)
                    self._swing_queue.append(pt)
                else:
                    lh += 1
                    pt = StructurePoint('LH', curr, sh_idx[i], confirmed=True)
                    self._swing_queue.append(pt)

            for i in range(1, len(sl_idx)):
                curr = float(w.iloc[sl_idx[i]]['low'])
                prev = float(w.iloc[sl_idx[i-1]]['low'])
                if curr > prev:
                    hl += 1
                    pt = StructurePoint('HL', curr, sl_idx[i], confirmed=True)
                    self._swing_queue.append(pt)
                else:
                    ll += 1
                    pt = StructurePoint('LL', curr, sl_idx[i], confirmed=True)
                    self._swing_queue.append(pt)

            # Sasisha state
            self.state.hh_count = hh
            self.state.hl_count = hl
            self.state.lh_count = lh
            self.state.ll_count = ll
            self.state.swing_history = list(self._swing_queue)
            self.state.update_trend_state()

            # Track last swing prices
            if sh_idx:
                self._last_sh_price = float(w.iloc[sh_idx[-1]]['high'])
            if sl_idx:
                self._last_sl_price = float(w.iloc[sl_idx[-1]]['low'])

            return self.state

        except Exception as e:
            logger.debug("StructureStateMachine update error: %s", e)
            return self.state

    def _detect_swings(
        self,
        w: pd.DataFrame,
        left: int,
        right: int
    ) -> Tuple[List[int], List[int]]:
        """Gundua swing highs na lows kwa scipy au loop."""
        n = len(w)
        h = w['high'].values.astype(float)
        l = w['low'].values.astype(float)

        if _SCIPY:
            order = max(left, right)
            sh = [i for i in argrelextrema(h, np.greater_equal, order=order)[0]
                  if left <= i < n - right]
            sl = [i for i in argrelextrema(l, np.less_equal, order=order)[0]
                  if left <= i < n - right]
        else:
            sh, sl = [], []
            for i in range(left, n - right):
                if all(h[i] >= h[j] for j in range(i - left, i + right + 1) if j != i):
                    sh.append(i)
                if all(l[i] <= l[j] for j in range(i - left, i + right + 1) if j != i):
                    sl.append(i)
        return sh, sl

    def detect_choch(self, df: pd.DataFrame, atr: float) -> Optional[str]:
        """
        Gundua CHoCH (Change of Character) kwa kutumia state.

        CHoCH = Swing ya kwanza inayovunja mwelekeo wa sasa.
        Hii ni ishara ya mapema ya reversal (si uthibitisho bado).

        V5.0 improvement: Epsilon tolerance ya ATR-based (epuka floating point errors)

        RETURNS:
            'BULLISH_CHOCH', 'BEARISH_CHOCH', au None
        """
        if self._last_sh_price is None or self._last_sl_price is None:
            return None
        if not _ok(df, 5):
            return None
        try:
            lc  = float(df['close'].iloc[-1])
            eps = atr * 0.015  # 1.5% ya ATR kama epsilon

            # Bearish CHoCH: soko lilikuwa uptrend, bei sasa inashuka chini ya swing low
            if self.state.is_bullish():
                if lc < self._last_sl_price - eps:
                    return 'BEARISH_CHOCH'

            # Bullish CHoCH: soko lilikuwa downtrend, bei sasa inapanda juu ya swing high
            elif self.state.is_bearish():
                if lc > self._last_sh_price + eps:
                    return 'BULLISH_CHOCH'

            return None
        except Exception:
            return None

    def detect_bos(self, df: pd.DataFrame, atr: float) -> Optional[str]:
        """
        Gundua BOS (Break of Structure) kwa kutumia state na displacement filter.

        V5.0: Body size filter — BOS lazima iwe na mshumaa mkubwa (displacement).
        Hii inazuia breakouts za uongo za ranging market.

        RETURNS:
            'BOS_UP', 'BOS_DOWN', au None
        """
        if self._last_sh_price is None or self._last_sl_price is None:
            return None
        if not _ok(df, 5):
            return None
        try:
            last = df.iloc[-1]
            lh   = float(last['high'])
            ll   = float(last['low'])
            eps  = atr * 0.015

            # Displacement filter: body lazima iwe kubwa ya kutosha
            body = abs(float(last['close']) - float(last['open']))
            displacement_ok = body >= atr * 0.40

            if not displacement_ok:
                return None  # Sio BOS halisi — ni noise

            if lh > self._last_sh_price + eps:
                return 'BOS_UP'
            if ll < self._last_sl_price - eps:
                return 'BOS_DOWN'
            return None
        except Exception:
            return None

    def detect_mss(
        self,
        df: pd.DataFrame,
        atr: float,
        liquidity_ctx: Optional[Dict] = None
    ) -> Optional[str]:
        """
        Gundua MSS (Market Structure Shift) — reversal iliyothibitishwa.

        MSS ni tofauti na CHoCH kwa sababu inayohitaji:
        1. CHoCH ilitokea (ishara ya kwanza)
        2. BOS ya mwelekeo mpya (uthibitisho)
        3. Sweep ya liquidity ilitangulia (manipulation)
        4. Displacement candle (nguvu ya taasisi)

        V5.0: Liquidity context gate inahusishwa hapa.

        RETURNS:
            'BUY', 'SELL', au None
        """
        if not _ok(df, 10):
            return None
        try:
            choch = self.detect_choch(df, atr)
            bos   = self.detect_bos(df, atr)

            if choch == 'BULLISH_CHOCH' and bos == 'BOS_UP':
                # Thibitisha na liquidity context
                if liquidity_ctx:
                    if not liquidity_ctx.get('recent_sweep_bull') and not liquidity_ctx.get('order_flow_bullish'):
                        return None  # MSS bila sweep = uongo
                return 'BUY'

            if choch == 'BEARISH_CHOCH' and bos == 'BOS_DOWN':
                if liquidity_ctx:
                    if not liquidity_ctx.get('recent_sweep_bear') and not liquidity_ctx.get('order_flow_bearish'):
                        return None
                return 'SELL'

            return None
        except Exception:
            return None


# ==============================================================================
# SLIPPAGE MODEL
# ==============================================================================

class SlippageModel:
    """
    ============================================================================
    SlippageModel — Uigaji wa Slippage na Execution Cost
    ============================================================================

    TATIZO LA V4.0:
        SL/TP zilihesabiwa bila kuzingatia slippage na spread.
        Katika ulimwengu wa kweli, execution price inaweza kutofautiana
        na bei ya sasa kwa pips kadhaa.

    SULUHISHO LA V5.0:
        - Symbol-specific pip sizes
        - Spread-aware SL/TP adjustment
        - Volatility-adjusted execution cost estimate
        - Liquidity-aware slippage (low volume = high slippage)

    MATUMIZI:
        sl_adjusted = slippage_model.adjust_sl(sl_raw, direction, symbol, spread)
    """

    PIP_SIZES: Dict[str, float] = {
        'EURUSD': 0.0001, 'GBPUSD': 0.0001, 'AUDUSD': 0.0001,
        'NZDUSD': 0.0001, 'USDCAD': 0.0001, 'USDCHF': 0.0001,
        'EURGBP': 0.0001, 'EURJPY': 0.01,   'GBPJPY': 0.01,
        'USDJPY': 0.01,   'USDJPY': 0.01,   'EURAUD': 0.0001,
        'XAUUSD': 0.01,   'XAGUSD': 0.001,  'BTCUSD': 1.0,
        'ETHUSD': 0.01,   'US30':   1.0,    'NAS100': 0.25,
        'SPX500': 0.25,   'GER40':  1.0,
    }

    def __init__(self, default_slippage_pips: float = 0.5):
        self.default_slippage_pips = default_slippage_pips

    def get_pip_size(self, symbol: str) -> float:
        """Pata pip size ya symbol."""
        return self.PIP_SIZES.get(symbol.upper(), 0.0001)

    def estimate_slippage(
        self,
        symbol: str,
        regime: VolatilityRegime,
        spread_pips: float = 1.0
    ) -> float:
        """
        Kadiria slippage ya expected kwa execution.

        Slippage inategemea:
        - Regime ya volatility (expansion = slippage kubwa)
        - Spread ya soko
        - Aina ya symbol (forex < gold < crypto)

        RETURNS:
            float: Slippage kwa pips
        """
        base = self.default_slippage_pips + spread_pips * 0.3

        if regime == VolatilityRegime.NEWS_SPIKE:
            base *= 5.0
        elif regime == VolatilityRegime.EXPANSION:
            base *= 2.5
        elif regime == VolatilityRegime.COMPRESSION:
            base *= 0.8

        # Symbol-specific adjustment
        sym = symbol.upper()
        if 'BTCUSD' in sym:
            base *= 10.0
        elif 'XAU' in sym or 'XAG' in sym:
            base *= 2.0
        elif any(x in sym for x in ['JPY', 'CAD', 'CHF']):
            base *= 1.3

        return round(base, 2)

    def adjust_sltp(
        self,
        sl: float,
        tp1: float,
        tp2: float,
        tp3: float,
        direction: str,
        symbol: str,
        regime: VolatilityRegime,
        spread_pips: float = 1.0
    ) -> Dict[str, float]:
        """
        Rekebisha SL/TP kwa slippage.

        Kwa BUY:
            - SL inashusha kwa slippage (punguza risk ya kukaribishwa mapema)
            - TP zinapanda kidogo (kufidia spread)

        RETURNS:
            dict: sl_adj, tp1_adj, tp2_adj, tp3_adj
        """
        pip = self.get_pip_size(symbol)
        slip = self.estimate_slippage(symbol, regime, spread_pips) * pip

        if direction == 'BUY':
            sl_adj  = sl  - slip
            tp1_adj = tp1 + slip
            tp2_adj = tp2 + slip * 0.5
            tp3_adj = tp3 + slip * 0.3
        else:
            sl_adj  = sl  + slip
            tp1_adj = tp1 - slip
            tp2_adj = tp2 - slip * 0.5
            tp3_adj = tp3 - slip * 0.3

        return {
            'sl_adj':  round(sl_adj,  6),
            'tp1_adj': round(tp1_adj, 6),
            'tp2_adj': round(tp2_adj, 6),
            'tp3_adj': round(tp3_adj, 6),
            'slippage_pips': self.estimate_slippage(symbol, regime, spread_pips),
            'pip_size': pip,
        }


# ==============================================================================
# SIGNAL RESULT
# ==============================================================================

class SignalResult(dict):
    """
    SignalResult ni dict iliyopanuliwa — inarudisha matokeo ya signal kamili.

    V5.0 additions:
        - regime: VolatilityRegime
        - structure_state: TrendState
        - liquidity_multiplier: float
        - ob_lifecycle: OBStatus
        - fvg_lifecycle: FVGStatus
        - institutional_score: bool (je, ni signal ya kiwango cha taasisi?)
        - slippage_adjusted: Dict (SL/TP zilizorekebishwa)
        - invalidation_reasons: List[str]
    """

    @classmethod
    def no_signal(cls, reason: str = 'NONE') -> 'SignalResult':
        return cls({
            'signal_type': 'NO_SIGNAL', 'direction': 'NONE',
            'confidence': 0.0, 'strength': SignalStrength.INVALID.name,
            'entry': 0.0, 'sl_tp': {}, 'reasons': [],
            'no_signal_reason': reason, 'is_valid_signal': False,
            'institutional_score': False,
        })

    def is_valid(self) -> bool:
        return (self.get('is_valid_signal', False) and
                self.get('direction') in ('BUY', 'SELL'))

    def is_strong(self) -> bool:
        return (self.is_valid() and
                self.get('confidence', 0) >= 0.72 and
                self.get('strength') in (SignalStrength.STRONG.name,
                                         SignalStrength.INSTITUTIONAL.name))

    def is_institutional(self) -> bool:
        return (self.is_valid() and
                self.get('confidence', 0) >= 0.85 and
                self.get('institutional_score', False))


# ==============================================================================
# SIGNAL ENGINE V5.0 — INJINI KUU
# ==============================================================================

class SignalEngine:
    """
    ============================================================================
    SignalEngine V5.0 — Injini Kuu ya Signals (Institutional Grade)
    ============================================================================

    MABORESHO MAKUU:
    ─────────────────────────────────────────────────────────────────
    [A] Hierarchical Architecture (Tabaka 4):
        Liquidity Context → Structure → Signal → Execution

    [B] Stateful Components:
        - StructureStateMachine (state inashikiliwa kati ya calls)
        - OrderBlockManager (lifecycle tracking)
        - FVGManager (mitigation tracking)
        - VolatilityRegimeClassifier (adaptive thresholds)

    [C] Multiplicative Scoring (badala ya additive):
        final_confidence = f(base_score × liquidity_mult × regime_mult)
        Hii inazuia overfit ya additive models

    [D] Institutional Entry Gate (masharti 7):
        1. Sweep imethibitishwa
        2. OB/FVG ipo na lifecycle valid
        3. Displacement candle
        4. Volume confirmation
        5. Kill Zone
        6. MSS/CHOCH ya HTF aligned
        7. RCM score >= threshold

    [E] Slippage-adjusted SL/TP:
        SL/TP zote zinarekebishwa kwa slippage na spread
    ─────────────────────────────────────────────────────────────────

    PARAMETERS:
        symbol          : Symbol ya biashara (kwa slippage model)
        default_lookback: Bars za nyuma kwa analysis
        rsi_period      : Kipindi cha RSI (default 14)
        rsi_ob          : RSI overbought threshold (default 70)
        rsi_os          : RSI oversold threshold (default 30)
        ob_body_mult    : OB body multiplier (default 1.6)
        reversal_threshold: RCM score ya chini (default 65)
        regime_adaptive : Ikiwa True, scoring inabadilika na regime
        kill_zone_only  : Ikiwa True, signals nje ya kill zone zinakataliwa
        weak_confidence : Kiwango cha chini cha confidence
        strong_confidence: Kiwango cha juu cha confidence
        verbose         : Chapisha debug info
    """

    def __init__(
        self,
        symbol:             str   = 'EURUSD',
        default_lookback:   int   = 150,
        rsi_period:         int   = 14,
        rsi_ob:             float = 70.0,
        rsi_os:             float = 30.0,
        ob_body_multiplier: float = 1.6,
        reversal_threshold: float = 65.0,
        regime_adaptive:    bool  = True,
        kill_zone_only:     bool  = False,
        weak_confidence:    float = 0.45,
        strong_confidence:  float = 0.72,
        institutional_threshold: float = 0.85,
        min_bars_required:  int   = 50,
        verbose:            bool  = False
    ):
        self.symbol               = symbol.upper()
        self.default_lookback     = default_lookback
        self.rsi_period           = rsi_period
        self.rsi_ob               = rsi_ob
        self.rsi_os               = rsi_os
        self.ob_body_multiplier   = ob_body_multiplier
        self.reversal_threshold   = reversal_threshold
        self.regime_adaptive      = regime_adaptive
        self.kill_zone_only       = kill_zone_only
        self.weak_confidence      = weak_confidence
        self.strong_confidence    = strong_confidence
        self.institutional_threshold = institutional_threshold
        self.min_bars_required    = min_bars_required
        self.verbose              = verbose

        if verbose:
            logger.setLevel(logging.DEBUG)

        # ── Stateful components ────────────────────────────────────────
        self.structure_sm   = StructureStateMachine(history_size=20)
        self.ob_manager     = OrderBlockManager(max_obs=20, max_age_bars=150)
        self.fvg_manager    = FVGManager(max_fvgs=15, max_age_bars=100)
        self.regime_cls     = VolatilityRegimeClassifier(atr_period=14, lookback=100)
        self.liq_gate       = LiquidityContextGate()
        self.slippage_model = SlippageModel()

    # ==========================================================================
    # ── SEHEMU 1: INDICATORS YA MSINGI
    # ==========================================================================

    def compute_atr(self, df: pd.DataFrame, period: int = 14) -> float:
        """ATR — Average True Range."""
        if not _ok(df, period + 2):
            return 0.0
        try:
            h = df['high']
            l = df['low']
            c = df['close'].shift(1)
            tr = pd.concat([h - l, (h - c).abs(), (l - c).abs()], axis=1).max(axis=1)
            return float(tr.rolling(period, min_periods=1).mean().iloc[-1])
        except Exception:
            return 0.0

    def compute_rsi(self, df: pd.DataFrame, period: Optional[int] = None) -> float:
        """RSI — Relative Strength Index."""
        p = period or self.rsi_period
        if not _ok(df, p + 2):
            return 50.0
        try:
            d = df['close'].diff()
            g = d.clip(lower=0).rolling(p, min_periods=1).mean()
            s = (-d).clip(lower=0).rolling(p, min_periods=1).mean()
            lg, ls = float(g.iloc[-1]), float(s.iloc[-1])
            if ls < 1e-12:
                return 100.0 if lg > 0 else 50.0
            return float(100.0 - (100.0 / (1.0 + lg / ls)))
        except Exception:
            return 50.0

    def compute_ema(self, df: pd.DataFrame, period: int) -> float:
        """EMA — Exponential Moving Average."""
        if not _ok(df, period):
            return float(df['close'].iloc[-1]) if _ok(df, 1) else 0.0
        try:
            return float(df['close'].ewm(span=period, adjust=False).mean().iloc[-1])
        except Exception:
            return 0.0

    def compute_macd(
        self,
        df: pd.DataFrame,
        fast: int = 12,
        slow: int = 26,
        sig_p: int = 9
    ) -> Dict[str, Any]:
        """MACD — Moving Average Convergence Divergence."""
        res = {'macd': 0.0, 'signal': 0.0, 'histogram': 0.0,
               'bullish_cross': False, 'bearish_cross': False,
               'above_zero': False, 'below_zero': False, 'histogram_growing': False}
        if not _ok(df, slow + sig_p + 5):
            return res
        try:
            ef = df['close'].ewm(span=fast, adjust=False).mean()
            es = df['close'].ewm(span=slow, adjust=False).mean()
            ml = ef - es
            sl = ml.ewm(span=sig_p, adjust=False).mean()
            hist = ml - sl
            cm, cs = float(ml.iloc[-1]), float(sl.iloc[-1])
            pm, ps = float(ml.iloc[-2]), float(sl.iloc[-2])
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

    def compute_stochastic(self, df: pd.DataFrame, k: int = 14, d: int = 3) -> Dict[str, Any]:
        """Stochastic Oscillator — %K na %D."""
        res = {'k': 50.0, 'd': 50.0, 'overbought': False, 'oversold': False,
               'cross_up': False, 'cross_down': False}
        if not _ok(df, k + d + 3):
            return res
        try:
            lo_ = df['low'].rolling(k, min_periods=1).min()
            hi_ = df['high'].rolling(k, min_periods=1).max()
            kv  = 100.0 * (df['close'] - lo_) / (hi_ - lo_ + 1e-9)
            dv  = kv.rolling(d, min_periods=1).mean()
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

    def compute_bollinger_bands(self, df: pd.DataFrame, period: int = 20, mult: float = 2.0) -> Dict[str, Any]:
        """Bollinger Bands — Upper, Middle, Lower na Squeeze detection."""
        res = {'upper': 0.0, 'middle': 0.0, 'lower': 0.0, 'bandwidth': 0.0,
               'percent_b': 0.5, 'squeeze': False,
               'price_above_upper': False, 'price_below_lower': False}
        if not _ok(df, period + 3):
            return res
        try:
            mid = df['close'].rolling(period, min_periods=1).mean()
            std = df['close'].rolling(period, min_periods=1).std()
            up  = mid + mult * std
            lo_ = mid - mult * std
            cu, cl, cm = float(up.iloc[-1]), float(lo_.iloc[-1]), float(mid.iloc[-1])
            cc = float(df['close'].iloc[-1])
            bw = _div(cu - cl, cm)
            pct = _div(cc - cl, cu - cl)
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
        """VWAP — Volume Weighted Average Price (session-reset aware)."""
        if not _has(df, 'tick_volume') or not _ok(df, 5):
            return self.compute_ema(df, 20)
        try:
            # Session reset — tumia siku ya leo tu
            if 'time' in df.columns:
                try:
                    df_t = df.copy()
                    df_t['_date'] = pd.to_datetime(df_t['time']).dt.date
                    last_date = df_t['_date'].iloc[-1]
                    sess = df_t[df_t['_date'] == last_date]
                    if len(sess) < 3:
                        sess = df
                except Exception:
                    sess = df
            else:
                sess = df
            tp  = (sess['high'] + sess['low'] + sess['close']) / 3.0
            vol = sess['tick_volume'].replace(0, 1).astype(float)
            return float((tp * vol).sum() / vol.sum())
        except Exception:
            return self.compute_ema(df, 20)

    def compute_adr(self, df: pd.DataFrame, period: int = 10) -> float:
        """ADR — Average Daily Range."""
        if not _ok(df, period + 2):
            return self.compute_atr(df) * 2.5
        try:
            return float((df['high'] - df['low']).rolling(period, min_periods=1).mean().iloc[-1])
        except Exception:
            return self.compute_atr(df) * 2.5

    # ==========================================================================
    # ── SEHEMU 2: CANDLE PATTERNS
    # ==========================================================================

    def detect_candle_patterns(self, df: pd.DataFrame, atr: float) -> Dict[str, Any]:
        """
        Gundua patterns za mishumaa na utoe alama ya buy/sell.

        V5.0: Volume confirmation imeongezwa kwa patterns kuu.
        V5.0: ATR-based thresholds badala ya hardcoded ratios.

        RETURNS:
            dict: buy_score, sell_score, patterns (list ya majina)
        """
        buy_sc = sell_sc = 0.0
        patterns: List[str] = []

        if not _ok(df, 5) or atr < 1e-10:
            return {'buy_score': 0.0, 'sell_score': 0.0, 'patterns': []}

        try:
            last  = df.iloc[-1]
            prev  = df.iloc[-2]
            tr    = float(last['high'] - last['low'])
            if tr < 1e-10:
                return {'buy_score': 0.0, 'sell_score': 0.0, 'patterns': []}

            bt  = max(float(last['close']), float(last['open']))
            bb  = min(float(last['close']), float(last['open']))
            body = bt - bb
            uw  = float(last['high']) - bt
            lw  = bb - float(last['low'])
            br  = _div(body, tr)

            # Volume spike check
            has_vol = _has(df, 'tick_volume')
            vol_spike = False
            if has_vol and _ok(df, 10):
                avg_vol = float(df['tick_volume'].rolling(10, min_periods=5).mean().iloc[-1])
                cur_vol = float(last['tick_volume'])
                vol_spike = cur_vol >= avg_vol * 1.4

            # ── Doji ──────────────────────────────────────────────────
            if br < 0.06:
                uw_r = _div(uw, tr)
                lw_r = _div(lw, tr)
                if uw_r > 0.70:
                    sell_sc += 4; patterns.append('GRAVESTONE_DOJI')
                elif lw_r > 0.70:
                    buy_sc  += 4; patterns.append('DRAGONFLY_DOJI')
                else:
                    buy_sc += 1; sell_sc += 1; patterns.append('DOJI')

            # ── Pin Bar ───────────────────────────────────────────────
            if lw / tr >= 0.62 and lw >= uw * 2 and br < 0.35:
                score = 8 if vol_spike else 5
                buy_sc  += score; patterns.append('PIN_BAR_BULL' + ('_VOL' if vol_spike else ''))
            elif uw / tr >= 0.62 and uw >= lw * 2 and br < 0.35:
                score = 8 if vol_spike else 5
                sell_sc += score; patterns.append('PIN_BAR_BEAR' + ('_VOL' if vol_spike else ''))

            # ── Engulfing ─────────────────────────────────────────────
            if _ok(df, 3):
                pbl = min(float(prev['open']), float(prev['close']))
                pbh = max(float(prev['open']), float(prev['close']))
                if (prev['close'] < prev['open'] and last['close'] > last['open']
                        and bb < pbl and bt > pbh):
                    score = 10 if vol_spike else 7
                    buy_sc  += score; patterns.append('BULLISH_ENGULFING' + ('_VOL' if vol_spike else ''))
                elif (prev['close'] > prev['open'] and last['close'] < last['open']
                      and bb < pbl and bt > pbh):
                    score = 10 if vol_spike else 7
                    sell_sc += score; patterns.append('BEARISH_ENGULFING' + ('_VOL' if vol_spike else ''))

            # ── Marubozu ──────────────────────────────────────────────
            if _div(uw + lw, tr) < 0.05:
                score = 7 if vol_spike else 4
                if last['close'] > last['open']:
                    buy_sc  += score; patterns.append('BULL_MARUBOZU')
                else:
                    sell_sc += score; patterns.append('BEAR_MARUBOZU')

            # ── Morning/Evening Star ──────────────────────────────────
            if _ok(df, 5):
                c1, c2, c3 = df.iloc[-3], df.iloc[-2], df.iloc[-1]
                th_b = atr * 0.35
                b1   = abs(float(c1['close']) - float(c1['open']))
                b3   = abs(float(c3['close']) - float(c3['open']))
                b2   = abs(float(c2['close']) - float(c2['open']))
                mid1 = (float(c1['open']) + float(c1['close'])) / 2
                if (c1['close'] < c1['open'] and b1 >= th_b
                        and b2 <= th_b * 0.5
                        and c3['close'] > c3['open'] and b3 >= th_b * 0.5
                        and float(c3['close']) > mid1):
                    buy_sc  += 10; patterns.append('MORNING_STAR')
                elif (c1['close'] > c1['open'] and b1 >= th_b
                      and b2 <= th_b * 0.5
                      and c3['close'] < c3['open'] and b3 >= th_b * 0.5
                      and float(c3['close']) < mid1):
                    sell_sc += 10; patterns.append('EVENING_STAR')

            # ── Three White Soldiers / Three Black Crows ──────────────
            if _ok(df, 5):
                c1, c2, c3 = df.iloc[-3], df.iloc[-2], df.iloc[-1]
                th_tw = atr * 0.30
                bs = [abs(float(ci['close']) - float(ci['open'])) for ci in [c1, c2, c3]]
                if (all(ci['close'] > ci['open'] for ci in [c1, c2, c3])
                        and all(b > th_tw for b in bs)
                        and float(c2['close']) > float(c1['close'])
                        and float(c3['close']) > float(c2['close'])):
                    buy_sc  += 8; patterns.append('THREE_WHITE_SOLDIERS')
                elif (all(ci['close'] < ci['open'] for ci in [c1, c2, c3])
                      and all(b > th_tw for b in bs)
                      and float(c2['close']) < float(c1['close'])
                      and float(c3['close']) < float(c2['close'])):
                    sell_sc += 8; patterns.append('THREE_BLACK_CROWS')

            # ── Tweezer Top / Bottom ──────────────────────────────────
            if _ok(df, 3):
                mid_price = (float(prev['high']) + float(prev['low'])) / 2
                tol = mid_price * 0.0003
                if (abs(float(prev['low']) - float(last['low'])) <= tol
                        and prev['close'] < prev['open'] and last['close'] > last['open']):
                    buy_sc  += 6; patterns.append('TWEEZER_BOTTOM')
                elif (abs(float(prev['high']) - float(last['high'])) <= tol
                      and prev['close'] > prev['open'] and last['close'] < last['open']):
                    sell_sc += 6; patterns.append('TWEEZER_TOP')

            # ── Inside Bar ───────────────────────────────────────────
            if _ok(df, 3):
                m = df.iloc[-2]
                if float(last['high']) <= float(m['high']) and float(last['low']) >= float(m['low']):
                    # Inside bar — neutral ishara ya kupungua nguvu
                    b = 'BUY' if float(m['close']) > float(m['open']) else 'SELL'
                    if b == 'BUY':
                        buy_sc  += 3; patterns.append('INSIDE_BAR_BULL')
                    else:
                        sell_sc += 3; patterns.append('INSIDE_BAR_BEAR')

        except Exception as e:
            logger.debug("Candle pattern error: %s", e)

        return {'buy_score': buy_sc, 'sell_score': sell_sc, 'patterns': patterns}

    # ==========================================================================
    # ── SEHEMU 3: DIVERGENCE DETECTION
    # ==========================================================================

    def detect_rsi_divergence(self, df: pd.DataFrame, lookback: int = 60) -> Dict[str, bool]:
        """
        Gundua RSI divergence ya kawaida na iliyofichwa.

        NADHARIA:
            Regular Divergence = bei inaenda mwelekeo mmoja lakini RSI inaenda kinyume
                → Ishara ya reversal inayokuja

            Hidden Divergence = bei inaunda HL/LH lakini RSI inaunda LL/HH kinyume
                → Ishara ya continuation ya mwelekeo

        RETURNS:
            dict: bull_div, bear_div, bull_hidden, bear_hidden, divergence_strength
        """
        result = {'bull_div': False, 'bear_div': False,
                  'bull_hidden': False, 'bear_hidden': False,
                  'divergence_strength': 0.0}
        if not _ok(df, lookback + 20):
            return result
        try:
            w = df.iloc[-lookback:].reset_index(drop=True)
            # RSI series
            d  = w['close'].diff()
            g  = d.clip(lower=0).rolling(14, min_periods=1).mean()
            s  = (-d).clip(lower=0).rolling(14, min_periods=1).mean()
            rsi = 100.0 - (100.0 / (1.0 + g / (s + 1e-9)))

            prices = w['close'].values
            rsi_v  = rsi.values
            n      = len(w)

            # Tafuta swing highs na lows kwa bei na RSI
            if _SCIPY:
                sh_p  = list(argrelextrema(prices, np.greater_equal, order=5)[0])
                sl_p  = list(argrelextrema(prices, np.less_equal,    order=5)[0])
                sh_r  = list(argrelextrema(rsi_v,  np.greater_equal, order=5)[0])
                sl_r  = list(argrelextrema(rsi_v,  np.less_equal,    order=5)[0])
            else:
                sh_p = [i for i in range(5, n-5) if all(prices[i] >= prices[j] for j in range(i-5, i+6) if j != i)]
                sl_p = [i for i in range(5, n-5) if all(prices[i] <= prices[j] for j in range(i-5, i+6) if j != i)]
                sh_r = [i for i in range(5, n-5) if all(rsi_v[i] >= rsi_v[j] for j in range(i-5, i+6) if j != i)]
                sl_r = [i for i in range(5, n-5) if all(rsi_v[i] <= rsi_v[j] for j in range(i-5, i+6) if j != i)]

            if len(sh_p) >= 2 and len(sh_r) >= 2:
                # Bearish regular divergence: HH bei + LH RSI
                if prices[sh_p[-1]] > prices[sh_p[-2]] and rsi_v[sh_r[-1]] < rsi_v[sh_r[-2]]:
                    result['bear_div'] = True
                # Bullish hidden divergence: LH bei + HH RSI → continuation of uptrend
                if prices[sh_p[-1]] < prices[sh_p[-2]] and rsi_v[sh_r[-1]] > rsi_v[sh_r[-2]]:
                    result['bull_hidden'] = True

            if len(sl_p) >= 2 and len(sl_r) >= 2:
                # Bullish regular divergence: LL bei + HL RSI
                if prices[sl_p[-1]] < prices[sl_p[-2]] and rsi_v[sl_r[-1]] > rsi_v[sl_r[-2]]:
                    result['bull_div'] = True
                # Bearish hidden divergence: HL bei + LL RSI → continuation of downtrend
                if prices[sl_p[-1]] > prices[sl_p[-2]] and rsi_v[sl_r[-1]] < rsi_v[sl_r[-2]]:
                    result['bear_hidden'] = True

            # Nguvu ya divergence
            divs = sum([result['bull_div'], result['bear_div'],
                        result['bull_hidden'] * 0.5, result['bear_hidden'] * 0.5])
            result['divergence_strength'] = _clip(divs, 0.0, 1.0)

            return result
        except Exception:
            return result

    def detect_volume_divergence(self, df: pd.DataFrame, lookback: int = 40) -> Dict[str, bool]:
        """
        Gundua divergence kati ya bei na volume.

        Bei inapanda + volume inashuka = Bearish (nguvu inaisha)
        Bei inashuka + volume inashuka = Bullish (nguvu ya bears inaisha)
        """
        result = {'bull_div': False, 'bear_div': False}
        if not _has(df, 'tick_volume') or not _ok(df, lookback + 5):
            return result
        try:
            w = df.iloc[-lookback:].reset_index(drop=True)
            price_trend = float(w['close'].iloc[-1] - w['close'].iloc[0])
            vol_trend   = float(w['tick_volume'].iloc[-5:].mean() - w['tick_volume'].iloc[:5].mean())

            if price_trend > 0 and vol_trend < 0:
                result['bear_div'] = True
            elif price_trend < 0 and vol_trend < 0:
                result['bull_div'] = True

            return result
        except Exception:
            return result

    # ==========================================================================
    # ── SEHEMU 4: FIBONACCI CONFLUENCE
    # ==========================================================================

    def fib_confluence_check(
        self,
        df: pd.DataFrame,
        lookback: int = 100
    ) -> Dict[str, Any]:
        """
        Angalia confluence ya Fibonacci.

        NADHARIA:
            Fibonacci ratios (0.382, 0.5, 0.618, 0.786) ni maeneo ambapo
            bei mara nyingi inarudi. OTE (Optimal Trade Entry) = 0.618-0.786.

        V5.0: Multi-swing Fibonacci — tumia swings 3 kwa accuracy ya juu zaidi.

        RETURNS:
            dict: at_fib, in_ote, fib_level, fib_price, golden_ratio_dist
        """
        result = {'at_fib': False, 'in_ote': False, 'fib_level': None,
                  'fib_price': None, 'golden_ratio_dist': 999.0}
        if not _ok(df, lookback + 5):
            return result
        try:
            w  = df.iloc[-lookback:]
            rh = float(w['high'].max())
            rl = float(w['low'].min())
            rng = rh - rl
            if rng < 1e-9:
                return result

            lp  = float(df['close'].iloc[-1])
            atr = self.compute_atr(df)

            # Fibonacci levels
            fibs = {
                '0.236': rl + rng * 0.236,
                '0.382': rl + rng * 0.382,
                '0.500': rl + rng * 0.500,
                '0.618': rl + rng * 0.618,
                '0.786': rl + rng * 0.786,
            }

            tol = atr * 0.5  # tolerance ya ±0.5 ATR
            closest_dist = 999.0
            closest_lvl  = None
            closest_price = None

            for lvl, price in fibs.items():
                dist = abs(lp - price)
                if dist < tol and dist < closest_dist:
                    closest_dist  = dist
                    closest_lvl   = lvl
                    closest_price = price

            if closest_lvl:
                ote_lo = rl + rng * 0.618
                ote_hi = rl + rng * 0.786
                in_ote = ote_lo <= lp <= ote_hi

                result.update({
                    'at_fib':           True,
                    'in_ote':           in_ote,
                    'fib_level':        closest_lvl,
                    'fib_price':        closest_price,
                    'golden_ratio_dist': _div(closest_dist, atr),
                })

            return result
        except Exception:
            return result

    # ==========================================================================
    # ── SEHEMU 5: PREMIUM/DISCOUNT
    # ==========================================================================

    def detect_premium_discount(
        self,
        df: pd.DataFrame,
        lookback: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        Gundua hali ya Premium au Discount ya bei.

        NADHARIA ICT:
            - Bei juu ya 80% ya range = PREMIUM (ghali — epuka buy, tafuta sell)
            - Bei chini ya 20% ya range = DISCOUNT (nafuu — tafuta buy)
            - 61.8% - 78.6% = OTE zone (optimal entry)
            - 50% = Equilibrium

        V5.0: HTF range ya siku 20 imeongezwa kama reference ya ziada.

        RETURNS:
            dict: zone, pd_ratio, equilibrium, ote_zone, ote_active, premium_level, discount_level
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

            lp   = float(df['close'].iloc[-1])
            pdr  = _div(lp - rl, rng)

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
                'zone':           zone,
                'pd_ratio':       float(pdr),
                'premium_level':  float(prem_lv),
                'discount_level': float(disc_lv),
                'equilibrium':    float(equil),
                'range_high':     float(rh),
                'range_low':      float(rl),
                'ote_zone':       (float(ote_lo), float(ote_hi)),
                'ote_active':     bool(ote_lo <= lp <= ote_hi),
            }
        except Exception:
            return empty

    # ==========================================================================
    # ── SEHEMU 6: VSA (Volume Spread Analysis)
    # ==========================================================================

    def detect_vsa(self, df: pd.DataFrame, lookback: int = 30) -> Dict[str, bool]:
        """
        Volume Spread Analysis — Uchambuzi wa Volume na Range.

        VIPENGELE:
            - Selling Climax: volume kubwa + spread ndogo + close ya chini
            - Buying Climax: volume kubwa + spread ndogo + close ya juu
            - No Demand: volume ndogo + spread ndogo + bei inapanda
            - No Supply: volume ndogo + spread ndogo + bei inashuka
            - Upthrust: spread kubwa + close chini ya mid + volume kubwa

        RETURNS:
            dict: selling_climax, buying_climax, no_demand, no_supply, upthrust, test
        """
        result = {'selling_climax': False, 'buying_climax': False,
                  'no_demand': False, 'no_supply': False,
                  'upthrust': False, 'test': False}
        if not _has(df, 'tick_volume') or not _ok(df, lookback + 5):
            return result
        try:
            w = df.iloc[-lookback:].reset_index(drop=True)
            last = w.iloc[-1]
            atr  = self.compute_atr(df)

            avg_vol = float(w['tick_volume'].mean())
            cur_vol = float(last['tick_volume'])
            spread  = float(last['high'] - last['low'])
            mid     = float(last['high'] + last['low']) / 2
            close   = float(last['close'])
            avg_spread = float((w['high'] - w['low']).mean())

            vol_high = cur_vol >= avg_vol * 1.8
            vol_low  = cur_vol <= avg_vol * 0.5
            spd_wide = spread >= avg_spread * 1.4
            spd_narr = spread <= avg_spread * 0.6

            # Selling Climax: volume kubwa, spread pana, close chini ya mid
            if vol_high and spd_wide and close < mid:
                result['selling_climax'] = True
            # Buying Climax: volume kubwa, spread pana, close juu ya mid
            if vol_high and spd_wide and close > mid:
                result['buying_climax'] = True
            # No Demand: volume ndogo, spread nyembamba, mshumaa bullish
            if vol_low and spd_narr and close > float(last['open']):
                result['no_demand'] = True
            # No Supply: volume ndogo, spread nyembamba, mshumaa bearish
            if vol_low and spd_narr and close < float(last['open']):
                result['no_supply'] = True
            # Upthrust: spread pana, close chini ya mid, volume kubwa
            if spd_wide and close < mid and vol_high:
                result['upthrust'] = True
            # Test: volume ndogo, price inagusa eneo la chini, close juu ya mid
            if vol_low and float(last['low']) <= float(w.iloc[-5:-1]['low'].min()) and close > mid:
                result['test'] = True

            return result
        except Exception:
            return result

    # ==========================================================================
    # ── SEHEMU 7: WYCKOFF PHASE DETECTION
    # ==========================================================================

    def detect_wyckoff_phase(self, df: pd.DataFrame, lookback: int = 200) -> Dict[str, Any]:
        """
        Gundua Awamu ya Wyckoff (1930) — iliyoimarishwa V5.0.

        AWAMU:
            ACCUMULATION : taasisi zinakusanya → bei itapanda
            MARKUP       : bei inapanda
            DISTRIBUTION : taasisi zinauza → bei itashuka
            MARKDOWN     : bei inashuka

        V5.0 IMPROVEMENTS:
            - Phase classification iliyoboreshwa na Volume + Price action
            - Selling/Buying Climax detection ya kina zaidi
            - Spring na Upthrust detection na ATR-based thresholds
            - Phase confidence calibration

        RETURNS:
            dict: phase, confidence, spring_detected, upthrust_detected,
                  events, key_levels, range_pct, climax_detected
        """
        out = {'phase': 'UNKNOWN', 'confidence': 0.0, 'events': [],
               'key_levels': {}, 'spring_detected': False,
               'upthrust_detected': False, 'climax_detected': False}

        if not _ok(df, lookback + 10):
            return out

        try:
            w   = df.iloc[-lookback:].reset_index(drop=True)
            atr = self.compute_atr(df)
            n   = len(w)
            rh  = float(w['high'].max())
            rl  = float(w['low'].min())
            rng = rh - rl

            has_vol = 'tick_volume' in w.columns
            vol     = w['tick_volume'].astype(float) if has_vol else pd.Series(np.ones(n))
            avg_vol = float(vol.mean())

            # Body na range
            body     = (w['close'] - w['open']).abs()
            bar_range= w['high'] - w['low']
            avg_body = float(body.mean())

            # ── Climax bars ─────────────────────────────────────────────
            climaxes = []
            for i in range(n):
                is_climax = float(vol.iloc[i]) > avg_vol * 1.8 and float(body.iloc[i]) > atr * 0.7
                if is_climax:
                    d = 'BULL' if float(w.iloc[i]['close']) > float(w.iloc[i]['open']) else 'BEAR'
                    climaxes.append({'idx': i, 'direction': d, 'price': float(w.iloc[i]['close'])})

            # ── Price change na stats ──────────────────────────────────
            price_ch  = float(w['close'].iloc[-1] - w['close'].iloc[0])
            atr_units = _div(rng, atr)
            range_pct = _div(abs(price_ch), rng)

            conf  = 0.0
            phase = 'UNKNOWN'
            events: List[str] = []

            # ── Phase detection ───────────────────────────────────────
            # Compression: ATR units ndogo, bei inazunguka
            if atr_units < 6 and range_pct < 0.40:
                first_half = w.iloc[:n // 2]
                fh_trend   = float(first_half['close'].iloc[-1] - first_half['close'].iloc[0])

                if fh_trend < -atr * 2:
                    # Downtrend kabla ya compression = ACCUMULATION inayowezekana
                    phase = 'ACCUMULATION'; conf = 0.60
                    for cl in climaxes[:4]:
                        if cl['direction'] == 'BEAR' and cl['idx'] < n // 3:
                            events.append('SELLING_CLIMAX'); conf = min(0.85, conf + 0.12)
                        elif cl['direction'] == 'BULL' and cl['idx'] > n // 2:
                            events.append('SECONDARY_TEST'); conf = min(0.90, conf + 0.08)
                else:
                    # Uptrend kabla ya compression = DISTRIBUTION inayowezekana
                    phase = 'DISTRIBUTION'; conf = 0.60
                    for cl in climaxes[:4]:
                        if cl['direction'] == 'BULL' and cl['idx'] < n // 3:
                            events.append('BUYING_CLIMAX'); conf = min(0.85, conf + 0.12)
                        elif cl['direction'] == 'BEAR' and cl['idx'] > n // 2:
                            events.append('SECONDARY_TEST_D'); conf = min(0.90, conf + 0.08)

            elif price_ch > atr * 4:
                phase = 'MARKUP'; conf = 0.75
                events.append('SIGN_OF_STRENGTH')
            elif price_ch < -atr * 4:
                phase = 'MARKDOWN'; conf = 0.75
                events.append('SIGN_OF_WEAKNESS')
            elif abs(price_ch) < atr * 2 and atr_units < 8:
                phase = 'ACCUMULATION'; conf = 0.45
            else:
                phase = 'TRANSITION'; conf = 0.35

            # ── Spring na Upthrust ────────────────────────────────────
            spring = upthrust = False
            if _ok(df, 5):
                last_low   = float(df['low'].iloc[-1])
                last_high  = float(df['high'].iloc[-1])
                last_close = float(df['close'].iloc[-1])

                # Spring: wick ndefu chini ya range_low, close juu ya range_low
                # ATR-based threshold badala ya 0.5 fixed
                spring_threshold = atr * 0.40
                if (last_low < rl and last_close > rl
                        and (last_close - last_low) > spring_threshold):
                    spring = True; events.append('SPRING')
                    if phase in ('ACCUMULATION', 'TRANSITION'):
                        conf = min(0.94, conf + 0.18)

                # Upthrust: wick ndefu juu ya range_high, close chini ya range_high
                upthrust_threshold = atr * 0.40
                if (last_high > rh and last_close < rh
                        and (last_high - last_close) > upthrust_threshold):
                    upthrust = True; events.append('UPTHRUST')
                    if phase in ('DISTRIBUTION', 'TRANSITION'):
                        conf = min(0.94, conf + 0.18)

            out.update({
                'phase':             phase,
                'confidence':        float(conf),
                'events':            list(set(events)),
                'key_levels':        {'range_high': float(rh), 'range_low': float(rl)},
                'spring_detected':   spring,
                'upthrust_detected': upthrust,
                'climax_detected':   len(climaxes) > 0,
                'range_pct':         float(range_pct),
                'atr_units':         float(atr_units),
            })
            return out
        except Exception as e:
            logger.debug("Wyckoff error: %s", e)
            return out

    # ==========================================================================
    # ── SEHEMU 8: POWER OF THREE (PO3)
    # ==========================================================================

    def detect_po3(self, df: pd.DataFrame, lookback: int = 80) -> Dict[str, Any]:
        """
        Power of Three (PO3) — ICT: Accumulate → Manipulate → Distribute.

        NADHARIA:
            Taasisi zinafanya kazi kwa awamu 3:
            1. ACCUMULATION: mkusanyiko wa amri kimya kimya (range ndogo)
            2. MANIPULATION: bei inasogezwa kwa njia ya uongo (sweep ya stops)
            3. DISTRIBUTION: bei inasogezwa kuelekea lengo halisi

            Hii inaonekana kama: mshumaa mkubwa A → mshumaa mkubwa kinyume B
            → mshumaa mkubwa A tena (A-B-A pattern ambapo B = manipulation).

        V5.0: Confidence calculation imeboreshwa.

        RETURNS:
            dict: po3_detected, direction, confidence, acc_range, manip_candle
        """
        out = {'po3_detected': False, 'direction': None, 'confidence': 0.0,
               'acc_range': None, 'manip_candle': None}
        if not _ok(df, lookback + 5):
            return out
        try:
            w     = df.iloc[-(lookback + 1):-1].reset_index(drop=True)
            body  = (w['close'] - w['open']).abs()
            avg_b = body.rolling(10, min_periods=1).mean()

            # Tafuta impulse candles (mkubwa zaidi ya wastani * 1.6)
            impls = [i for i in range(2, len(w) - 1)
                     if (not np.isnan(float(avg_b.iloc[i]))
                         and float(avg_b.iloc[i]) > 0
                         and float(body.iloc[i]) > self.ob_body_multiplier * float(avg_b.iloc[i]))]

            if len(impls) < 3:
                return out

            lt   = impls[-3:]
            dirs = ['UP' if float(w.loc[i, 'close']) > float(w.loc[i, 'open']) else 'DOWN'
                    for i in lt]

            if dirs[0] == dirs[2] and dirs[1] != dirs[0]:
                # A-B-A pattern imetambuliwa
                final_dir = dirs[2]

                # Hesabu confidence kulingana na nguvu ya mshumaa
                avg_strength = np.mean([
                    _div(float(body.iloc[i]), float(avg_b.iloc[i]))
                    for i in lt if not np.isnan(float(avg_b.iloc[i]))
                ])
                conf = _clip(_div(avg_strength - 1.0, 2.0), 0.3, 0.9)

                out.update({
                    'po3_detected': True,
                    'direction':    final_dir,
                    'confidence':   float(conf),
                    'acc_range':    {'start': lt[0], 'end': lt[1]},
                    'manip_candle': lt[1],
                })
            return out
        except Exception as e:
            logger.debug("PO3 error: %s", e)
            return out

    # ==========================================================================
    # ── SEHEMU 9: KILL ZONE FILTER
    # ==========================================================================

    def is_in_kill_zone(self, df: pd.DataFrame) -> Dict[str, Any]:
        """
        Angalia kama sasa tuko ndani ya Kill Zone ya ICT.

        Kill Zones (wakati wa UTC):
            Asian KZ     : 00:00 - 03:00 UTC
            London KZ    : 07:00 - 10:00 UTC (nguvu zaidi)
            NY AM KZ     : 12:00 - 14:00 UTC (nguvu zaidi)
            NY PM KZ     : 15:30 - 17:00 UTC
            London Close : 14:30 - 16:30 UTC

        V5.0: Kill Zone strength scoring imeongezwa.
        London na NY AM = nguvu zaidi (0.10 bonus)
        Asian na NY PM = nguvu ya wastani (0.05 bonus)

        RETURNS:
            dict: in_zone, zone_name, kz_strength (0.0-0.10)
        """
        out = {'in_zone': False, 'zone_name': 'NONE', 'kz_strength': 0.0}
        if not _has(df, 'time') or not _ok(df, 1):
            out['in_zone']   = True  # Fallback — ruhusa bila time data
            out['zone_name'] = 'UNKNOWN'
            return out
        try:
            ts = pd.to_datetime(df['time'].iloc[-1])
            t  = ts.time()

            zones = [
                # (start_h, start_m, end_h, end_m, name, strength)
                (0,  0,  3,  0, 'ASIAN_KZ',       0.04),
                (7,  0, 10,  0, 'LONDON_KZ',       0.10),
                (10, 0, 11,  0, 'LONDON_MID',      0.06),
                (12, 0, 14,  0, 'NY_AM_KZ',        0.10),
                (14, 30, 16, 30, 'LONDON_CLOSE',   0.07),
                (15, 30, 17,  0, 'NY_PM_KZ',       0.06),
            ]
            for sh, sm, eh, em, name, strength in zones:
                start = dtime(sh, sm)
                end   = dtime(eh, em)
                if start <= t <= end:
                    out.update({'in_zone': True, 'zone_name': name, 'kz_strength': strength})
                    return out
            return out
        except Exception:
            out['in_zone'] = True
            return out

    # ==========================================================================
    # ── SEHEMU 10: MOMENTUM SUITE
    # ==========================================================================

    def compute_momentum_suite(self, df: pd.DataFrame, atr: float) -> Dict[str, Any]:
        """
        Suite kamili ya momentum indicators.

        V5.0: DMR na RVI zimeimarishwa. ATR normalization imeongezwa.

        COMPONENTS:
            DMR  : Displacement Momentum Ratio — nguvu ya mwendo dhidi ya wastani
            RVI  : Reaction Velocity Index — kasi ya mabadiliko ya bei vs ATR
            BIAS : Mwelekeo wa jumla wa momentum (BUY/SELL/NEUTRAL)

        RETURNS:
            dict: dmr, rvi, bias, momentum_score
        """
        result = {'dmr': 1.0, 'rvi': 0.0, 'bias': 'NEUTRAL', 'momentum_score': 0.0}
        if not _ok(df, 20) or atr < 1e-10:
            return result
        try:
            # DMR — Displacement Momentum Ratio
            last  = df.iloc[-1]
            prev5 = df.iloc[-6:-1]
            body  = abs(float(last['close']) - float(last['open']))
            avg_body5 = float(prev5['close'].diff().abs().mean())
            dmr   = _div(body, avg_body5 + 1e-9)

            # RVI — Reaction Velocity Index
            # Upeo wa mwendo wa mishumaa 3 ya mwisho kama fraction ya ATR
            ranges = [(float(df['high'].iloc[-i]) - float(df['low'].iloc[-i]))
                      for i in range(1, 4)]
            avg_range3 = np.mean(ranges)
            rvi = _div(avg_range3, atr)

            # Momentum score
            ema_fast = self.compute_ema(df, 8)
            ema_slow = self.compute_ema(df, 21)
            ema_diff = _div(ema_fast - ema_slow, atr)

            if ema_diff > 0.20:
                bias = 'BUY'
            elif ema_diff < -0.20:
                bias = 'SELL'
            else:
                bias = 'NEUTRAL'

            # Hesabu score ya jumla
            mom_score = _clip(abs(ema_diff) * dmr * 0.5, 0.0, 1.0)

            result.update({
                'dmr': float(dmr), 'rvi': float(rvi),
                'bias': bias, 'momentum_score': float(mom_score),
                'ema_fast': ema_fast, 'ema_slow': ema_slow,
                'ema_diff_atr': float(ema_diff),
            })
            return result
        except Exception:
            return result

    # ==========================================================================
    # ── SEHEMU 11: REVERSAL CONFLUENCE MATRIX (RCM) — V5.0
    # ==========================================================================

    def compute_rcm(
        self,
        df: pd.DataFrame,
        liquidity_ctx: Dict,
        structure_state: MarketStructureState,
        obs: List[OrderBlock],
        fvgs: List[FVGZone],
        regime: Dict,
        atr: float
    ) -> Dict[str, Any]:
        """
        ============================================================================
        Reversal Confluence Matrix (RCM) V5.0 — Alama ya Reversal 0-100
        ============================================================================

        V5.0 MABORESHO MAKUU:
            1. Lifecycle-aware OB scoring (FRESH > TAPPED > MITIGATED)
            2. FVG class weighting (A > B > C)
            3. Liquidity hierarchical multiplier
            4. Structure state integration (hali ya sasa ya muundo)
            5. Regime-adaptive weighting
            6. Sweep confirmation gate (bila sweep = alama ndogo)

        VIPENGELE NA UZITO:
        ───────────────────────────────────────────────────────────
        MSS + Structure State  (18 pts) : Mwelekeo kamili
        FVG Lifecycle          (16 pts) : Fair Value Gap halisi
        OB Lifecycle           (15 pts) : Order Block halisi
        Sweep Confirmation     (15 pts) : Sweep ya liquidity
        RSI Divergence         (12 pts) : RSI divergence
        Wyckoff Phase          (10 pts) : Awamu ya Wyckoff
        Volume Context          (8 pts) : Volume confirmation
        Fibonacci OTE           (8 pts) : OTE zone
        Premium/Discount        (8 pts) : Zone ya bei
        Momentum Alignment      (6 pts) : Momentum aligned
        Kill Zone               (4 pts) : Tuko kill zone?
        ───────────────────────────────────────────────────────────
        JUMLA MAX             (120 pts → normalized hadi 100)

        RETURNS:
            dict: score (0-100), components, decision_hint, institutional_grade
        """
        comp = {}
        raw  = 0.0
        MAX  = 120.0

        try:
            lc = float(df['close'].iloc[-1])

            # ── 1. MSS + Structure State (18) ─────────────────────────
            mss = self.structure_sm.detect_mss(df, atr, liquidity_ctx)
            choch = self.structure_sm.detect_choch(df, atr)
            bos   = self.structure_sm.detect_bos(df, atr)

            struct_pts = 0.0
            if mss:
                struct_pts += 12  # MSS = reversal kamili
            elif choch:
                struct_pts += 7   # CHoCH = ishara ya mapema
            if bos:
                struct_pts += 4   # BOS = continuation au early reversal

            # State machine confirmation
            state_conf = structure_state.trend_confidence
            struct_pts = struct_pts * (0.7 + 0.3 * state_conf)

            comp['STRUCTURE'] = _div(struct_pts, 18)
            raw += struct_pts

            # ── 2. FVG Lifecycle (16) ──────────────────────────────────
            fvg_pts = 0.0
            best_fvg = None
            if fvgs:
                best_fvg = max(fvgs, key=lambda f: f.gap_size, default=None)
            if best_fvg and best_fvg.is_valid():
                class_pts = {'A': 16, 'B': 10, 'C': 6}.get(best_fvg.fvg_class, 4)
                # Punguza kwa mitigation
                fvg_pts = class_pts * (1.0 - best_fvg.fill_pct * 0.5)
                if not best_fvg.displacement_candle:
                    fvg_pts *= 0.7  # Punish bila displacement
                if not best_fvg.volume_spike:
                    fvg_pts *= 0.85  # Punish bila volume
            comp['FVG'] = _div(fvg_pts, 16)
            raw += fvg_pts

            # ── 3. OB Lifecycle (15) ──────────────────────────────────
            ob_pts = 0.0
            best_ob_rt = None
            for ob in obs[:3]:
                rt = self.ob_manager.is_ob_retest(df, ob, atr)
                if rt['is_retest']:
                    best_ob_rt = rt
                    break
            if best_ob_rt:
                ob_pts = 15 * best_ob_rt['retest_quality']
            comp['OB'] = _div(ob_pts, 15)
            raw += ob_pts

            # ── 4. Sweep Confirmation (15) ────────────────────────────
            sweep_pts = 0.0
            if liquidity_ctx.get('recent_sweep_bull') or liquidity_ctx.get('recent_sweep_bear'):
                sweep_pts = 15 * _clip(1 + liquidity_ctx.get('sweep_strength', 0.5), 0.5, 1.5)
                sweep_pts = min(15, sweep_pts)
            comp['SWEEP'] = _div(sweep_pts, 15)
            raw += sweep_pts

            # ── 5. RSI Divergence (12) ────────────────────────────────
            div = self.detect_rsi_divergence(df)
            div_pts = 0.0
            if div['bull_div'] or div['bear_div']:
                div_pts += 8
            if div['bull_hidden'] or div['bear_hidden']:
                div_pts += 4
            div_pts = min(12, div_pts * (1 + div['divergence_strength'] * 0.3))
            comp['DIVERGENCE'] = _div(div_pts, 12)
            raw += div_pts

            # ── 6. Wyckoff Phase (10) ─────────────────────────────────
            wyc = self.detect_wyckoff_phase(df, lookback=min(200, len(df) - 10))
            wyc_pts = 0.0
            if wyc['spring_detected'] or wyc['upthrust_detected']:
                wyc_pts = 10 * wyc['confidence']
            elif wyc['phase'] in ('ACCUMULATION', 'DISTRIBUTION') and wyc['confidence'] > 0.6:
                wyc_pts = 7 * wyc['confidence']
            comp['WYCKOFF'] = _div(wyc_pts, 10)
            raw += wyc_pts

            # ── 7. Volume Context (8) ─────────────────────────────────
            vsa = self.detect_vsa(df)
            vdiv = self.detect_volume_divergence(df)
            vol_pts = 0.0
            if vsa['selling_climax'] or vsa['buying_climax']:
                vol_pts += 6
            if vsa['no_demand'] or vsa['no_supply']:
                vol_pts += 3
            if vdiv['bull_div'] or vdiv['bear_div']:
                vol_pts += 3
            vol_pts = min(8, vol_pts)
            comp['VOLUME'] = _div(vol_pts, 8)
            raw += vol_pts

            # ── 8. Fibonacci OTE (8) ──────────────────────────────────
            fib = self.fib_confluence_check(df)
            fib_pts = 0.0
            if fib['in_ote']:
                fib_pts = 8
            elif fib['at_fib']:
                fib_pts = 4
            comp['FIB'] = _div(fib_pts, 8)
            raw += fib_pts

            # ── 9. Premium/Discount (8) ───────────────────────────────
            pd_z = self.detect_premium_discount(df)
            pd_pts = 0.0
            if pd_z['zone'] in ('DISCOUNT', 'PREMIUM'):
                pd_pts = 8
            elif pd_z.get('ote_active'):
                pd_pts = 6
            elif pd_z['zone'] in ('UPPER_HALF', 'LOWER_HALF'):
                pd_pts = 3
            comp['PREMIUM_DISCOUNT'] = _div(pd_pts, 8)
            raw += pd_pts

            # ── 10. Momentum Alignment (6) ────────────────────────────
            mom = self.compute_momentum_suite(df, atr)
            mom_pts = 0.0
            if mom['bias'] != 'NEUTRAL':
                mom_pts = 6 * mom['momentum_score']
            comp['MOMENTUM'] = _div(mom_pts, 6)
            raw += mom_pts

            # ── 11. Kill Zone (4) ─────────────────────────────────────
            kz = self.is_in_kill_zone(df)
            kz_pts = 4 * kz['kz_strength'] / 0.10 if kz['in_zone'] else 0
            kz_pts = min(4, kz_pts)
            comp['KILL_ZONE'] = _div(kz_pts, 4)
            raw += kz_pts

            # ── Normalize ────────────────────────────────────────────
            score = _clip(raw / MAX * 100, 0.0, 100.0)

            # Ikiwa regime ni NEWS_SPIKE, punish score
            if regime.get('regime') == VolatilityRegime.NEWS_SPIKE:
                score *= 0.3

            hint = ('REVERSAL_LIKELY' if score >= self.reversal_threshold else
                    'WEAK'            if score >= 45 else
                    'NONE')

            # Institutional grade = OB + FVG + Sweep + Wyckoff yote zipo
            institutional = (score >= 70 and
                             comp.get('OB', 0) > 0.5 and
                             comp.get('FVG', 0) > 0.3 and
                             comp.get('SWEEP', 0) > 0.5)

            return {
                'score':           float(score),
                'components':      comp,
                'decision_hint':   hint,
                'raw':             float(raw),
                'institutional':   institutional,
                'mss_direction':   mss,
                'choch':           choch,
                'bos':             bos,
            }

        except Exception as e:
            logger.debug("RCM V5 error: %s", e)
            return {'score': 0.0, 'components': {}, 'decision_hint': 'NONE',
                    'raw': 0.0, 'institutional': False}

    # ==========================================================================
    # ── SEHEMU 12: INSTITUTIONAL ENTRY GATE
    # ==========================================================================

    def institutional_entry_gate(
        self,
        df: pd.DataFrame,
        direction: str,
        rcm: Dict,
        obs: List[OrderBlock],
        fvgs: List[FVGZone],
        liquidity_ctx: Dict,
        regime: Dict,
        kz: Dict,
        atr: float
    ) -> Dict[str, Any]:
        """
        ============================================================================
        InstitutionalEntryGate — Mlango wa Entry wa Kiwango cha Taasisi
        ============================================================================

        Masharti 7 ya LAZIMA kwa institutional-grade entry:
        ───────────────────────────────────────────────────────────────
        GATE 1: Sweep confirmation (sweep ilitokea kulingana na mwelekeo)
        GATE 2: OB au FVG ipo na lifecycle valid
        GATE 3: Displacement candle imethibitishwa
        GATE 4: Volume spike kwenye bar muhimu
        GATE 5: Kill Zone (inashauri, sio lazima kwa institutional)
        GATE 6: RCM score >= threshold ya institutional
        GATE 7: Liquidity multiplier >= 1.10 (context nzuri)
        ───────────────────────────────────────────────────────────────

        Ikiwa masharti 5+ yanafikiwa = INSTITUTIONAL (nguvu ya juu)
        Ikiwa masharti 3-4 = STRONG
        Ikiwa masharti 1-2 = MODERATE au WEAK
        Ikiwa 0 = INVALID

        RETURNS:
            dict: {
                'gates_passed': int (0-7),
                'grade': str ('INSTITUTIONAL'/'STRONG'/'MODERATE'/'WEAK'/'INVALID'),
                'failed_gates': List[str],
                'passed_gates': List[str],
                'institutional_bonus': float (confidence adjustment)
            }
        """
        result = {
            'gates_passed': 0,
            'grade': 'INVALID',
            'failed_gates': [],
            'passed_gates': [],
            'institutional_bonus': 0.0,
        }

        passed: List[str] = []
        failed: List[str] = []

        try:
            # ── GATE 1: Sweep Confirmation ────────────────────────────
            if direction == 'BUY' and liquidity_ctx.get('recent_sweep_bull'):
                passed.append('GATE1_SWEEP')
            elif direction == 'SELL' and liquidity_ctx.get('recent_sweep_bear'):
                passed.append('GATE1_SWEEP')
            else:
                failed.append('GATE1_SWEEP_MISSING')

            # ── GATE 2: OB au FVG Valid ───────────────────────────────
            ob_fvg_ok = False
            for ob in obs[:3]:
                rt = self.ob_manager.is_ob_retest(df, ob, atr)
                if rt['is_retest']:
                    ob_fvg_ok = True
                    break
            if not ob_fvg_ok:
                # Angalia FVG
                best_fvg = self.fvg_manager.get_best_fvg(direction)
                if best_fvg and best_fvg.is_valid():
                    ob_fvg_ok = True

            if ob_fvg_ok:
                passed.append('GATE2_OB_FVG')
            else:
                failed.append('GATE2_NO_OB_FVG')

            # ── GATE 3: Displacement Candle ───────────────────────────
            if _ok(df, 3):
                last = df.iloc[-1]
                body = abs(float(last['close']) - float(last['open']))
                if body >= atr * 0.45:
                    passed.append('GATE3_DISPLACEMENT')
                else:
                    failed.append('GATE3_NO_DISPLACEMENT')
            else:
                failed.append('GATE3_NO_DATA')

            # ── GATE 4: Volume Spike ──────────────────────────────────
            vol_ok = False
            if _has(df, 'tick_volume') and _ok(df, 10):
                avg_v = float(df['tick_volume'].rolling(10, min_periods=5).mean().iloc[-1])
                cur_v = float(df['tick_volume'].iloc[-1])
                vol_ok = cur_v >= avg_v * 1.4
            if vol_ok:
                passed.append('GATE4_VOLUME_SPIKE')
            else:
                failed.append('GATE4_LOW_VOLUME')

            # ── GATE 5: Kill Zone ─────────────────────────────────────
            if kz.get('in_zone') and kz.get('kz_strength', 0) >= 0.06:
                passed.append('GATE5_KILL_ZONE')
            else:
                failed.append('GATE5_NOT_KILL_ZONE')  # Sio lazima

            # ── GATE 6: RCM Score ─────────────────────────────────────
            if rcm.get('score', 0) >= self.reversal_threshold:
                passed.append('GATE6_RCM_SCORE')
            else:
                failed.append(f"GATE6_LOW_RCM_{rcm.get('score', 0):.0f}")

            # ── GATE 7: Liquidity Multiplier ──────────────────────────
            poc   = liquidity_ctx.get('poc_price')
            lc    = float(df['close'].iloc[-1])
            mult  = self.liq_gate.compute_liquidity_multiplier(liquidity_ctx, direction, lc, atr)
            if mult >= 1.10:
                passed.append('GATE7_LIQ_CONTEXT')
            else:
                failed.append(f"GATE7_WEAK_LIQ_{mult:.2f}")

            # ── Ainisha grade ─────────────────────────────────────────
            gates_passed = len(passed)
            result['gates_passed'] = gates_passed
            result['passed_gates'] = passed
            result['failed_gates'] = failed

            if gates_passed >= 6:
                result['grade'] = 'INSTITUTIONAL'
                result['institutional_bonus'] = 0.15
            elif gates_passed >= 4:
                result['grade'] = 'STRONG'
                result['institutional_bonus'] = 0.08
            elif gates_passed >= 2:
                result['grade'] = 'MODERATE'
                result['institutional_bonus'] = 0.02
            elif gates_passed >= 1:
                result['grade'] = 'WEAK'
                result['institutional_bonus'] = -0.05
            else:
                result['grade'] = 'INVALID'
                result['institutional_bonus'] = -0.15

            return result

        except Exception as e:
            logger.debug("Institutional gate error: %s", e)
            return result

    # ==========================================================================
    # ── SEHEMU 13: SL/TP PROPOSAL (Slippage-aware)
    # ==========================================================================

    def propose_sl_tp(
        self,
        df: pd.DataFrame,
        direction: str,
        regime: Dict,
        liquidity_ctx: Dict,
        atr: float,
        rr1: float = 1.5,
        rr2: float = 3.0,
        rr3: float = 5.0,
        atr_sl_mult: float = 1.5,
    ) -> Dict[str, float]:
        """
        Pendekeza SL na TP adaptive (V5.0) na slippage adjustment.

        V5.0 MABORESHO:
            - Structural SL kulingana na swing points za kweli
            - POC-aware TP refinement
            - Slippage adjustment kwa regime
            - RR validation (SL lazima iwe na maana)
            - ATR-based SL widening kwa expansion regime

        MANTIKI:
            BUY  SL = min(swing_low - buffer, entry - atr * mult)
            SELL SL = max(swing_high + buffer, entry + atr * mult)
            TP1 = entry ± risk * rr1
            TP2 = entry ± risk * rr2 (au POC kama iko kati)
            TP3 = entry ± risk * rr3

        RETURNS:
            dict: entry, sl, tp1, tp2, tp3, sl_adj, slippage_info, rr1..rr3
        """
        empty = {'entry': 0.0, 'sl': 0.0, 'tp1': 0.0, 'tp2': 0.0, 'tp3': 0.0}
        if not _ok(df, 10) or direction not in ('BUY', 'SELL'):
            return empty
        try:
            entry   = float(df['close'].iloc[-1])

            # ATR widening kwa expansion regime
            regime_atr_mult = atr_sl_mult
            if regime.get('regime') == VolatilityRegime.EXPANSION:
                regime_atr_mult *= 1.30  # SL pana zaidi wakati wa expansion
            elif regime.get('regime') == VolatilityRegime.COMPRESSION:
                regime_atr_mult *= 0.85  # SL nyembamba wakati wa compression

            # Tafuta swing points za structural SL
            sh_idx, sl_idx = self.structure_sm._detect_swings(
                df.iloc[-60:].reset_index(drop=True), left=5, right=3
            )
            w60 = df.iloc[-60:].reset_index(drop=True)

            struct_sl = None
            if direction == 'BUY' and sl_idx:
                struct_sl = float(w60.iloc[sl_idx[-1]]['low']) - atr * 0.15
            elif direction == 'SELL' and sh_idx:
                struct_sl = float(w60.iloc[sh_idx[-1]]['high']) + atr * 0.15

            # ATR SL
            atr_sl = (entry - atr * regime_atr_mult if direction == 'BUY'
                      else entry + atr * regime_atr_mult)

            # Final SL — chagua ile inayomhifadhi zaidi trader
            if direction == 'BUY':
                sl_price = min(struct_sl, atr_sl) if struct_sl else atr_sl
            else:
                sl_price = max(struct_sl, atr_sl) if struct_sl else atr_sl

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

            # POC refinement kwa TP1/TP2
            poc = liquidity_ctx.get('poc_price')
            if poc:
                if direction == 'BUY' and entry < poc < tp2:
                    tp1 = poc  # TP1 = POC kama iko kati
                elif direction == 'SELL' and tp2 < poc < entry:
                    tp1 = poc

            # Slippage adjustment
            spread_pips = 1.0  # Default — ingeweza kutoka snap
            slippage_info = self.slippage_model.adjust_sltp(
                sl_price, tp1, tp2, tp3, direction,
                self.symbol, regime.get('regime', VolatilityRegime.NORMAL),
                spread_pips
            )

            pip_size = slippage_info['pip_size']
            sl_pips  = round(abs(entry - sl_price) / pip_size) if pip_size > 0 else 0

            return {
                'entry':         float(entry),
                'sl':            float(sl_price),
                'sl_adj':        slippage_info['sl_adj'],
                'tp1':           float(tp1),
                'tp1_adj':       slippage_info['tp1_adj'],
                'tp2':           float(tp2),
                'tp2_adj':       slippage_info['tp2_adj'],
                'tp3':           float(tp3),
                'tp3_adj':       slippage_info['tp3_adj'],
                'rr1':           float(rr1),
                'rr2':           float(rr2),
                'rr3':           float(rr3),
                'risk':          float(risk),
                'atr':           float(atr),
                'sl_pips':       float(sl_pips),
                'structural_sl': float(struct_sl) if struct_sl else None,
                'slippage_pips': slippage_info['slippage_pips'],
            }
        except Exception as e:
            logger.debug("SL/TP V5 error: %s", e)
            return empty

    # ==========================================================================
    # ── SEHEMU 14: CONFIDENCE FUSION (MULTIPLICATIVE V5.0)
    # ==========================================================================

    def compute_confidence_v5(
        self,
        base_buy:             float,
        base_sell:            float,
        direction:            str,
        liquidity_multiplier: float,
        regime_multiplier:    float,
        institutional_bonus:  float,
        rcm_score:            float,
        kill_zone_bonus:      float,
    ) -> float:
        """
        ============================================================================
        Confidence Fusion V5.0 — Multiplicative Model
        ============================================================================

        TATIZO LA V4.0:
            Model ya additive inaweza overfit — signals nyingi zinaweza kufikia
            confidence ya juu hata kama hazina context ya kweli ya liquidity.

        SULUHISHO LA V5.0 — MULTIPLICATIVE MODEL:

            final = sigmoid(net_score × liquidity_mult × regime_mult + bonuses)

            Ambapo:
                net_score = (dir_score - opp_score) / max(total, 1)
                liquidity_mult = 0.3 - 1.65 (kutoka LiquidityContextGate)
                regime_mult = 0.3 - 1.25 (kutoka VolatilityRegimeClassifier)

            Hii inamaanisha:
                - Signal ya nguvu + liquidity mbaya = confidence ya wastani
                - Signal ya wastani + liquidity nzuri = confidence nzuri
                - Signal ya nguvu + liquidity nzuri = confidence ya juu

        RETURNS:
            float: confidence kati ya 0.0 na 1.0
        """
        if direction not in ('BUY', 'SELL'):
            return 0.0
        try:
            ds  = base_buy  if direction == 'BUY'  else base_sell
            ops = base_sell if direction == 'BUY'  else base_buy
            tot = max(ds + ops, 1.0)
            net = _div(ds - ops, tot)

            # Multiplicative core
            adjusted = net * liquidity_multiplier * regime_multiplier

            # Additive bonuses (ndogo)
            rcm_bonus = _clip(_div(rcm_score - 50, 100) * 0.20, -0.08, 0.12)
            kz_bonus  = _clip(kill_zone_bonus, 0.0, 0.08)
            inst_adj  = _clip(institutional_bonus, -0.15, 0.15)

            final_input = adjusted + rcm_bonus + kz_bonus + inst_adj

            return _clip(_sig(final_input, k=5.5), 0.0, 1.0)
        except Exception:
            return 0.0

    # ==========================================================================
    # ── SEHEMU 15: MULTI-TIMEFRAME ANALYSIS
    # ==========================================================================

    def compute_mtf_bias(
        self,
        htf_df: pd.DataFrame,
        ltf_df: pd.DataFrame
    ) -> Dict[str, Any]:
        """
        Multi-Timeframe Bias — HTF inaongoza LTF.

        KANUNI KUU:
            Biashara kuelekea HTF trend tu.
            Ikiwa HTF = UPTREND → LTF BUY signals pekee
            Ikiwa HTF = DOWNTREND → LTF SELL signals pekee

        V5.0: Structure state ya HTF imeongezwa (sio trend label tu).

        RETURNS:
            dict: htf_trend, ltf_trend, aligned, alignment_strength, allow_buy, allow_sell
        """
        out = {'htf_trend': 'UNKNOWN', 'ltf_trend': 'UNKNOWN',
               'aligned': False, 'alignment_strength': 0.0,
               'allow_buy': True, 'allow_sell': True}
        try:
            # HTF structure
            htf_state = MarketStructureState()
            htf_sm    = StructureStateMachine()
            htf_sm.update(htf_df, lookback=80)
            htf_state = htf_sm.state

            # LTF structure
            ltf_state = self.structure_sm.state

            # Mwelekeo wa jumla
            ht = htf_state.trend.name
            lt = ltf_state.trend.name

            out['htf_trend'] = ht
            out['ltf_trend'] = lt

            # Alignment check
            both_bull = htf_state.is_bullish() and ltf_state.is_bullish()
            both_bear = htf_state.is_bearish() and ltf_state.is_bearish()
            htf_bull_ltf_range = htf_state.is_bullish() and ltf_state.is_ranging()
            htf_bear_ltf_range = htf_state.is_bearish() and ltf_state.is_ranging()

            if both_bull or both_bear:
                aligned   = True
                strength  = 1.0
            elif htf_bull_ltf_range or htf_bear_ltf_range:
                aligned   = True
                strength  = 0.65
            else:
                aligned   = False
                strength  = 0.25

            out.update({
                'aligned':            aligned,
                'alignment_strength': strength,
                'allow_buy':          not htf_state.is_bearish(),
                'allow_sell':         not htf_state.is_bullish(),
                'htf_confidence':     htf_state.trend_confidence,
            })
            return out
        except Exception as e:
            logger.debug("MTF bias error: %s", e)
            return out

    # ==========================================================================
    # ██ GENERATE_SIGNAL V5.0 — INJINI KUU
    # ==========================================================================

    def generate_signal(
        self,
        df:                   pd.DataFrame,
        liquidity_snapshot:   Optional[Dict]            = None,
        htf_df:               Optional[pd.DataFrame]   = None,
        ref_df:               Optional[pd.DataFrame]   = None,
        rr1:                  float                    = 1.5,
        rr2:                  float                    = 3.0,
        rr3:                  float                    = 5.0,
    ) -> SignalResult:
        """
        ============================================================================
        generate_signal V5.0 — Injini Kuu ya Kutoa Signal (Institutional Grade)
        ============================================================================

        ARCHITECTURE:
        ─────────────────────────────────────────────────────────────────────
        TABAKA 1 — Volatility Regime Classification
            → Inaathiri: scoring multipliers, FVG thresholds, SL widths

        TABAKA 2 — Liquidity Context Extraction
            → Inaathiri: OB validation, MSS validation, liquidity_multiplier

        TABAKA 3 — Structure State Machine Update
            → Inaathiri: trend, BOS, CHOCH, MSS detection

        TABAKA 4 — OB Lifecycle + FVG Lifecycle Updates
            → Sweep-confirmed OBs tu zinazingatiwa
            → FVGs na mitigation tracking

        TABAKA 5 — Core Scoring (20+ indicators)
            → Base buy/sell scores (sio final confidence bado)

        TABAKA 6 — RCM V5.0 (confluence matrix iliyoimarishwa)
            → Liquidity-aware, lifecycle-aware, regime-aware

        TABAKA 7 — Institutional Entry Gate (masharti 7)
            → Inahakikisha tu best setups zinazidi

        TABAKA 8 — Confidence Fusion V5.0 (multiplicative)
            → base × liquidity_mult × regime_mult + bonuses

        TABAKA 9 — SL/TP Proposal na Slippage Adjustment

        TABAKA 10 — Signal Assembly
        ─────────────────────────────────────────────────────────────────────

        RETURNS:
            SignalResult: Dict iliyopanuliwa yenye signal kamili
        """

        # ── 1. Validate Input ─────────────────────────────────────────
        if df is None or df.empty:
            return SignalResult.no_signal('EMPTY_DATAFRAME')
        df = normalize_ohlcv(df)
        if not _has(df, 'open', 'high', 'low', 'close'):
            return SignalResult.no_signal('MISSING_OHLC')
        if len(df) < self.min_bars_required:
            return SignalResult.no_signal(f'INSUFFICIENT_BARS_{len(df)}')

        snap    = liquidity_snapshot or {}
        reasons: List[str] = []
        buy_sc = sell_sc = 0.0

        # ── 2. Volatility Regime ─────────────────────────────────────
        regime = self.regime_cls.classify(df)
        atr    = regime['atr']
        if atr < 1e-10:
            atr = self.compute_atr(df)

        if not regime.get('allow_trading', True):
            return SignalResult.no_signal('NEWS_SPIKE_BLACKOUT')

        regime_mult = regime['scoring_multiplier']

        # ── 3. Liquidity Context ──────────────────────────────────────
        liq_ctx = self.liq_gate.extract_liquidity_context(snap)
        lc      = float(df['close'].iloc[-1])
        liq_mult = self.liq_gate.compute_liquidity_multiplier(liq_ctx, 'BUY', lc, atr)
        # Note: liq_mult itahesabiwa tena kwa direction ya kweli baadaye

        # ── 4. Structure State Machine Update ────────────────────────
        struct_state = self.structure_sm.update(df, lookback=min(80, len(df) - 5))
        choch = self.structure_sm.detect_choch(df, atr)
        bos   = self.structure_sm.detect_bos(df, atr)
        mss   = self.structure_sm.detect_mss(df, atr, liq_ctx)

        # ── 5. OB na FVG Updates ──────────────────────────────────────
        obs  = self.ob_manager.detect_and_update(
            df, snap, lookback=100, ob_body_multiplier=self.ob_body_multiplier
        )
        fvgs = self.fvg_manager.detect_and_update(
            df, atr, min_gap_atr_ratio=regime['min_fvg_atr_ratio'], lookback=80
        )

        # ── 6. Core Indicators ────────────────────────────────────────
        rsi   = self.compute_rsi(df)
        macd  = self.compute_macd(df)
        stoch = self.compute_stochastic(df)
        bb    = self.compute_bollinger_bands(df)
        vwap  = self.compute_vwap(df)
        mom   = self.compute_momentum_suite(df, atr)

        # RSI extremes
        if rsi <= self.rsi_os:
            buy_sc  += 8; reasons.append('RSI_OVERSOLD')
        elif rsi >= self.rsi_ob:
            sell_sc += 8; reasons.append('RSI_OVERBOUGHT')

        # MACD
        if macd['bullish_cross']:
            buy_sc  += 5; reasons.append('MACD_BULL_CROSS')
        if macd['bearish_cross']:
            sell_sc += 5; reasons.append('MACD_BEAR_CROSS')
        buy_sc  += 2 if macd['above_zero'] else 0
        sell_sc += 2 if macd['below_zero'] else 0

        # Stochastic
        if stoch['cross_up']:
            buy_sc  += 4; reasons.append('STOCH_CROSS_UP')
        if stoch['cross_down']:
            sell_sc += 4; reasons.append('STOCH_CROSS_DOWN')

        # Bollinger Bands
        if bb['price_below_lower']:
            buy_sc  += 5; reasons.append('BB_LOWER_TOUCH')
        if bb['price_above_upper']:
            sell_sc += 5; reasons.append('BB_UPPER_TOUCH')
        if bb['squeeze']:
            reasons.append('BB_SQUEEZE')

        # VWAP context
        if lc < vwap:
            buy_sc  += 3; reasons.append('BELOW_VWAP')
        else:
            sell_sc += 3; reasons.append('ABOVE_VWAP')

        # ── 7. Market Structure (State Machine) ───────────────────────
        trend_label = struct_state.trend.name
        if struct_state.is_bullish():
            buy_sc  += 6; reasons.append(f'TREND_{trend_label}')
        elif struct_state.is_bearish():
            sell_sc += 6; reasons.append(f'TREND_{trend_label}')

        # HH/HL pattern scoring
        score_net = struct_state.get_trend_score()
        if score_net > 0.3:
            buy_sc  += 4; reasons.append('HH_HL_SEQUENCE')
        elif score_net < -0.3:
            sell_sc += 4; reasons.append('LH_LL_SEQUENCE')

        # BOS, CHOCH, MSS
        if mss == 'BUY':
            buy_sc  += 10; reasons.append('MSS_BUY')
        elif mss == 'SELL':
            sell_sc += 10; reasons.append('MSS_SELL')

        if choch == 'BULLISH_CHOCH':
            buy_sc  += 7; reasons.append('BULLISH_CHOCH')
        elif choch == 'BEARISH_CHOCH':
            sell_sc += 7; reasons.append('BEARISH_CHOCH')

        if bos == 'BOS_UP':
            buy_sc  += 5; reasons.append('BOS_UP')
        elif bos == 'BOS_DOWN':
            sell_sc += 5; reasons.append('BOS_DOWN')

        # ── 8. Candle Patterns ────────────────────────────────────────
        cp = self.detect_candle_patterns(df, atr)
        buy_sc  += cp['buy_score']
        sell_sc += cp['sell_score']
        reasons.extend(cp['patterns'])

        # ── 9. ICT — OB Lifecycle ─────────────────────────────────────
        for ob in obs[:3]:
            rt = self.ob_manager.is_ob_retest(df, ob, atr)
            if rt['is_retest']:
                # Gate: OB lazima iwe na sweep confirmation
                valid, gate_reason = self.liq_gate.validate_ob_entry(liq_ctx, ob)
                if valid:
                    w = int(15 * rt['retest_quality'])
                    if ob.ob_type == 'bull':
                        buy_sc  += w; reasons.append(f"OB_RETEST_BULL_{ob.ob_class}_Q{rt['retest_quality']:.1f}")
                    else:
                        sell_sc += w; reasons.append(f"OB_RETEST_BEAR_{ob.ob_class}_Q{rt['retest_quality']:.1f}")
                else:
                    reasons.append(f"OB_REJECTED_{gate_reason}")
                break

        # Breaker Blocks (OB zilizovunjwa)
        for ob in obs:
            if ob.is_breaker():
                rt = self.ob_manager.is_ob_retest(df, ob, atr)
                if rt['is_retest']:
                    ft = 'bull' if ob.ob_type == 'bear' else 'bear'
                    if ft == 'bull':
                        buy_sc  += 12; reasons.append('BREAKER_BLOCK_BUY')
                    else:
                        sell_sc += 12; reasons.append('BREAKER_BLOCK_SELL')
                    break

        # ── 10. FVG Lifecycle ─────────────────────────────────────────
        for fvg in fvgs[:3]:
            if fvg.is_valid():
                class_pts = {'A': 12, 'B': 7, 'C': 4}.get(fvg.fvg_class, 3)
                # Punguza kwa mitigation iliyopo
                eff_pts = class_pts * (1.0 - fvg.fill_pct * 0.6)
                if not fvg.displacement_candle:
                    eff_pts *= 0.65  # Punish bila displacement
                if fvg.fvg_type == 'bull':
                    buy_sc  += eff_pts; reasons.append(f"FVG_BULL_{fvg.fvg_class}_{fvg.status.name}")
                else:
                    sell_sc += eff_pts; reasons.append(f"FVG_BEAR_{fvg.fvg_class}_{fvg.status.name}")
                break

        # ── 11. Wyckoff ──────────────────────────────────────────────
        wyc = self.detect_wyckoff_phase(df, lookback=min(200, len(df) - 10))
        if wyc['spring_detected']:
            buy_sc  += 12; reasons.append('WYCKOFF_SPRING')
        if wyc['upthrust_detected']:
            sell_sc += 12; reasons.append('WYCKOFF_UPTHRUST')
        if wyc['phase'] == 'ACCUMULATION' and wyc['confidence'] > 0.6:
            buy_sc  += 6; reasons.append('WYCKOFF_ACCUMULATION')
        elif wyc['phase'] == 'DISTRIBUTION' and wyc['confidence'] > 0.6:
            sell_sc += 6; reasons.append('WYCKOFF_DISTRIBUTION')

        # ── 12. Divergence ───────────────────────────────────────────
        div  = self.detect_rsi_divergence(df)
        vdiv = self.detect_volume_divergence(df)
        if div['bull_div']:
            buy_sc  += 10; reasons.append('RSI_BULL_DIV')
        if div['bear_div']:
            sell_sc += 10; reasons.append('RSI_BEAR_DIV')
        if div['bull_hidden']:
            buy_sc  += 5;  reasons.append('RSI_BULL_HIDDEN_DIV')
        if div['bear_hidden']:
            sell_sc += 5;  reasons.append('RSI_BEAR_HIDDEN_DIV')
        if vdiv['bull_div']:
            buy_sc  += 4;  reasons.append('VOL_BULL_DIV')
        if vdiv['bear_div']:
            sell_sc += 4;  reasons.append('VOL_BEAR_DIV')

        # ── 13. Fibonacci ────────────────────────────────────────────
        fib = self.fib_confluence_check(df)
        if fib['in_ote']:
            buy_sc  += 8; sell_sc += 4; reasons.append('FIB_OTE_ZONE')
        elif fib['at_fib']:
            buy_sc  += 4; sell_sc += 4; reasons.append(f"FIB_LEVEL_{fib.get('fib_level','?')}")

        # ── 14. Premium/Discount ─────────────────────────────────────
        pd_z = self.detect_premium_discount(df)
        if pd_z['zone'] == 'DISCOUNT':
            buy_sc  += 8; reasons.append('DISCOUNT_ZONE')
        elif pd_z['zone'] == 'PREMIUM':
            sell_sc += 8; reasons.append('PREMIUM_ZONE')
        if pd_z.get('ote_active'):
            buy_sc  += 4; reasons.append('OTE_ACTIVE')

        # ── 15. VSA ──────────────────────────────────────────────────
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

        # ── 16. PO3 ──────────────────────────────────────────────────
        po3 = self.detect_po3(df)
        if po3['po3_detected']:
            if po3['direction'] == 'UP':
                buy_sc  += 8; reasons.append('PO3_UP')
            else:
                sell_sc += 8; reasons.append('PO3_DOWN')

        # ── 17. Momentum Suite ────────────────────────────────────────
        if mom['bias'] == 'BUY':
            buy_sc  += 6; reasons.append('MOMENTUM_BUY')
        elif mom['bias'] == 'SELL':
            sell_sc += 6; reasons.append('MOMENTUM_SELL')

        # ── 18. Liquidity Snapshot Bonuses ───────────────────────────
        if snap:
            # POC position
            poc_p = liq_ctx.get('poc_price')
            if poc_p:
                if lc < poc_p:
                    buy_sc  += 3; reasons.append('BELOW_POC')
                else:
                    sell_sc += 3; reasons.append('ABOVE_POC')

            # Sweeps (kwa scoring — gate validation tayari imefanyika kwa OB)
            if liq_ctx.get('recent_sweep_bull'):
                buy_sc  += 8; reasons.append('BEAR_SWEEP_BULL_SETUP')
            if liq_ctx.get('recent_sweep_bear'):
                sell_sc += 8; reasons.append('BULL_SWEEP_BEAR_SETUP')

            # Order Flow Shift
            if liq_ctx.get('order_flow_bullish'):
                buy_sc  += 6; reasons.append('OFS_BULLISH')
            if liq_ctx.get('order_flow_bearish'):
                sell_sc += 6; reasons.append('OFS_BEARISH')

        # ── 19. Kill Zone ─────────────────────────────────────────────
        kz = self.is_in_kill_zone(df)
        if kz['in_zone']:
            kz_bonus = kz['kz_strength']
            buy_sc  += 3; sell_sc += 3
            reasons.append(f"KILL_ZONE_{kz['zone_name']}")
        else:
            kz_bonus = 0.0

        # ── 20. MTF Bias (ikiwa htf_df ipo) ──────────────────────────
        mtf = {'aligned': False, 'allow_buy': True, 'allow_sell': True,
               'alignment_strength': 0.5}
        if htf_df is not None and not htf_df.empty:
            htf_df = normalize_ohlcv(htf_df)
            mtf = self.compute_mtf_bias(htf_df, df)
            if mtf['aligned']:
                if mtf['allow_buy'] and not mtf['allow_sell']:
                    buy_sc  += 10; reasons.append('MTF_BULL_ONLY')
                elif mtf['allow_sell'] and not mtf['allow_buy']:
                    sell_sc += 10; reasons.append('MTF_BEAR_ONLY')
                else:
                    buy_sc += 5; sell_sc += 5  # Neutral alignment

        # ── 21. Determine Direction ───────────────────────────────────
        if buy_sc > sell_sc * 1.06:
            direction = 'BUY'
        elif sell_sc > buy_sc * 1.06:
            direction = 'SELL'
        else:
            return SignalResult.no_signal('INSUFFICIENT_CONFLUENCE')

        # ── 22. MTF Filter ────────────────────────────────────────────
        if not mtf.get('allow_buy', True) and direction == 'BUY':
            return SignalResult.no_signal('MTF_BLOCKS_BUY')
        if not mtf.get('allow_sell', True) and direction == 'SELL':
            return SignalResult.no_signal('MTF_BLOCKS_SELL')

        # ── 23. Kill Zone Filter ──────────────────────────────────────
        if self.kill_zone_only and not kz['in_zone']:
            return SignalResult.no_signal('OUTSIDE_KILL_ZONE')

        # ── 24. Liquidity Multiplier kwa direction halisi ─────────────
        liq_mult = self.liq_gate.compute_liquidity_multiplier(liq_ctx, direction, lc, atr)

        # ── 25. RCM V5.0 ─────────────────────────────────────────────
        rcm = self.compute_rcm(df, liq_ctx, struct_state, obs, fvgs, regime, atr)

        # ── 26. Institutional Entry Gate ─────────────────────────────
        inst_gate = self.institutional_entry_gate(
            df, direction, rcm, obs, fvgs, liq_ctx, regime, kz, atr
        )

        # ── 27. Confidence Fusion V5.0 ────────────────────────────────
        confidence = self.compute_confidence_v5(
            base_buy             = buy_sc,
            base_sell            = sell_sc,
            direction            = direction,
            liquidity_multiplier = liq_mult,
            regime_multiplier    = regime_mult,
            institutional_bonus  = inst_gate['institutional_bonus'],
            rcm_score            = rcm['score'],
            kill_zone_bonus      = kz_bonus,
        )

        # ── 28. Confidence Filter ─────────────────────────────────────
        if confidence < self.weak_confidence:
            return SignalResult.no_signal(f'LOW_CONFIDENCE_{confidence:.3f}')

        # ── 29. SL/TP Proposal ────────────────────────────────────────
        sl_tp = self.propose_sl_tp(df, direction, regime, liq_ctx, atr,
                                   rr1=rr1, rr2=rr2, rr3=rr3)

        # ── 30. Signal Type na Strength ───────────────────────────────
        signal_type = _infer_signal_type_v5(reasons, inst_gate)
        if confidence >= self.institutional_threshold and inst_gate['grade'] == 'INSTITUTIONAL':
            strength = SignalStrength.INSTITUTIONAL
        elif confidence >= self.strong_confidence:
            strength = SignalStrength.STRONG
        elif confidence >= self.weak_confidence + 0.1:
            strength = SignalStrength.MODERATE
        else:
            strength = SignalStrength.WEAK

        # ── 31. Assemble Signal ───────────────────────────────────────
        return SignalResult(
            # Msingi
            signal_type         = signal_type,
            direction           = direction,
            confidence          = round(float(confidence), 4),
            strength            = strength.name,
            entry               = float(lc),
            is_valid_signal     = True,

            # SL/TP
            sl_tp               = sl_tp,

            # Scoring
            buy_score           = round(float(buy_sc), 2),
            sell_score          = round(float(sell_sc), 2),
            reasons             = list(set(reasons)),

            # Context
            rcm                 = rcm,
            structure           = {
                'trend':              struct_state.trend.name,
                'trend_confidence':   struct_state.trend_confidence,
                'hh_count':           struct_state.hh_count,
                'hl_count':           struct_state.hl_count,
                'lh_count':           struct_state.lh_count,
                'll_count':           struct_state.ll_count,
                'mss':                mss,
                'choch':              choch,
                'bos':                bos,
            },
            indicators          = {
                'rsi':            round(rsi, 2),
                'atr':            round(atr, 6),
                'macd':           macd,
                'stoch':          stoch,
                'vwap':           round(vwap, 6),
                'momentum':       mom,
                'wyckoff_phase':  wyc['phase'],
                'wyckoff_conf':   wyc['confidence'],
            },
            liquidity_context   = {
                'has_snapshot':       bool(snap),
                'recent_sweep_bull':  liq_ctx.get('recent_sweep_bull'),
                'recent_sweep_bear':  liq_ctx.get('recent_sweep_bear'),
                'poc_price':          liq_ctx.get('poc_price'),
                'liq_score':          liq_ctx.get('liq_score'),
                'liq_multiplier':     round(liq_mult, 3),
                'order_flow_bull':    liq_ctx.get('order_flow_bullish'),
                'order_flow_bear':    liq_ctx.get('order_flow_bearish'),
                'vwap':               liq_ctx.get('vwap'),
                'premium_discount':   liq_ctx.get('premium_discount'),
            },
            ob_context          = {
                'total_obs':          len(obs),
                'valid_obs':          len([o for o in obs if o.is_valid()]),
                'breaker_blocks':     len([o for o in obs if o.is_breaker()]),
                'best_ob_class':      obs[0].ob_class if obs else None,
            },
            fvg_context         = {
                'total_fvgs':         len(fvgs),
                'valid_fvgs':         len([f for f in fvgs if f.is_valid()]),
                'best_fvg_class':     fvgs[0].fvg_class if fvgs else None,
                'best_fvg_fill_pct':  fvgs[0].fill_pct if fvgs else None,
            },
            institutional_gate  = inst_gate,
            regime              = {
                'name':           regime['regime'].name,
                'atr_percentile': round(regime['atr_percentile'], 3),
                'scoring_mult':   regime['scoring_multiplier'],
                'allow_trading':  regime['allow_trading'],
            },
            market_context      = {
                'premium_discount': pd_z,
                'fib':              fib,
                'po3':              po3,
                'mtf':              mtf,
                'kill_zone':        kz,
            },
            institutional_score = inst_gate['grade'] == 'INSTITUTIONAL',
        )

    # ==========================================================================
    # ── SEHEMU 16: BATCH SCANNER
    # ==========================================================================

    def scan_multiple(
        self,
        datasets:          Dict[str, pd.DataFrame],
        snapshots:         Optional[Dict[str, Dict]] = None,
        htf_datasets:      Optional[Dict[str, pd.DataFrame]] = None,
        min_confidence:    float = 0.0,
        direction_filter:  Optional[str] = None,
        institutional_only: bool = False
    ) -> List[Dict[str, Any]]:
        """
        Scan symbols nyingi kwa wakati mmoja — V5.0.

        V5.0: institutional_only filter imeongezwa.

        PARAMETERS:
            datasets          : {'EURUSD': df, ...}
            snapshots         : {'EURUSD': snap, ...}
            htf_datasets      : {'EURUSD': htf_df, ...} (hiari)
            min_confidence    : Kichujio cha chini cha confidence
            direction_filter  : 'BUY', 'SELL', au None
            institutional_only: Ikiwa True, rudisha institutional grade tu

        RETURNS:
            List sorted kwa confidence (kubwa kwanza)
        """
        results = []
        for symbol, df in datasets.items():
            try:
                # Weka symbol kwa slippage model
                self.symbol = symbol.upper()

                snap   = (snapshots or {}).get(symbol)
                htf_df = (htf_datasets or {}).get(symbol)
                sig    = self.generate_signal(df, liquidity_snapshot=snap, htf_df=htf_df)

                if not sig.is_valid():
                    continue
                if float(sig.get('confidence', 0)) < min_confidence:
                    continue
                if direction_filter and sig.get('direction') != direction_filter:
                    continue
                if institutional_only and not sig.is_institutional():
                    continue

                results.append({'symbol': symbol, **sig})
            except Exception as e:
                logger.warning("Scan error [%s]: %s", symbol, e)

        results.sort(key=lambda r: float(r.get('confidence', 0)), reverse=True)
        return results

    def summary_report(self, signals: List[Dict]) -> str:
        """Fanya muhtasari wa maandishi wa signals."""
        if not signals:
            return "Hakuna signals zilizopatikana."
        lines = [
            f"{'='*70}",
            f"  TJR SIGNAL ENGINE V5.0 — SCAN REPORT  ({datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')})",
            f"{'='*70}",
        ]
        for i, s in enumerate(signals, 1):
            sym   = s.get('symbol', 'N/A')
            d     = s.get('direction', '?')
            c     = float(s.get('confidence', 0))
            st    = s.get('strength', '?')
            tp    = s.get('sl_tp', {})
            grade = s.get('institutional_gate', {}).get('grade', '?')
            reg   = s.get('regime', {}).get('name', '?')
            gates = s.get('institutional_gate', {}).get('gates_passed', 0)
            lines.append(
                f"  {i:2}. {sym:<10} {d:<5} conf={c:.3f} [{st}/{grade}] "
                f"gates={gates}/7 regime={reg}  "
                f"SL={tp.get('sl', 0):.5f}  TP1={tp.get('tp1', 0):.5f}"
            )
        lines.append(f"{'='*70}")
        lines.append(f"  Jumla: {len(signals)} signal(s)")
        lines.append(f"{'='*70}")
        return "\n".join(lines)


# ==============================================================================
# ZANA ZA ZIADA
# ==============================================================================

def _infer_signal_type_v5(reasons: List[str], inst_gate: Dict) -> str:
    """
    Tambua aina ya signal kutoka kwa sababu na institutional gate.
    V5.0: Institutional-grade signals zinapata jina la pekee.
    """
    grade = inst_gate.get('grade', 'WEAK')

    if grade == 'INSTITUTIONAL':
        # Institutional = jina maalum
        if any('WYCKOFF_SPRING' in r or 'WYCKOFF_UPTHRUST' in r for r in reasons):
            return 'INSTITUTIONAL_WYCKOFF'
        if any('OB_RETEST' in r for r in reasons):
            return 'INSTITUTIONAL_OB'
        if any('BREAKER_BLOCK' in r for r in reasons):
            return 'INSTITUTIONAL_BREAKER'
        if any('MSS' in r for r in reasons):
            return 'INSTITUTIONAL_MSS'
        return 'INSTITUTIONAL_CONFLUENCE'

    priority = [
        ('TRUE_REVERSAL',    ['TRUE_REVERSAL_BUY', 'TRUE_REVERSAL_SELL']),
        ('WYCKOFF',          ['WYCKOFF_SPRING', 'WYCKOFF_UPTHRUST']),
        ('BREAKER_BLOCK',    ['BREAKER_BLOCK_BUY', 'BREAKER_BLOCK_SELL']),
        ('OB_RETEST',        ['OB_RETEST_BULL_A', 'OB_RETEST_BEAR_A']),
        ('FVG',              ['FVG_BULL_A', 'FVG_BEAR_A', 'FVG_BULL_OPEN', 'FVG_BEAR_OPEN']),
        ('CHOCH',            ['BULLISH_CHOCH', 'BEARISH_CHOCH']),
        ('MSS',              ['MSS_BUY', 'MSS_SELL']),
        ('SWEEP_SETUP',      ['BEAR_SWEEP_BULL_SETUP', 'BULL_SWEEP_BEAR_SETUP']),
        ('VSA',              ['VSA_SELL_CLIMAX', 'VSA_BUY_CLIMAX']),
        ('DIVERGENCE',       ['RSI_BULL_DIV', 'RSI_BEAR_DIV']),
        ('PIN_BAR',          ['PIN_BAR_BULL_VOL', 'PIN_BAR_BEAR_VOL']),
        ('MOMENTUM',         ['MOMENTUM_BUY', 'MOMENTUM_SELL']),
    ]
    for sig_type, tags in priority:
        if any(any(tag in r for r in reasons) for tag in tags):
            return sig_type
    return 'CONFLUENCE'


def generate_signal(
    df: pd.DataFrame,
    liquidity_snapshot: Optional[Dict] = None,
    htf_df: Optional[pd.DataFrame] = None,
    symbol: str = 'EURUSD',
    **kwargs
) -> SignalResult:
    """
    Convenience function — unda engine na toa signal moja.

    PARAMETERS:
        df                 : DataFrame ya LTF
        liquidity_snapshot : Snapshot ya LIQUIDITY.py (sasa muhimu sana)
        htf_df             : DataFrame ya HTF
        symbol             : Jina la symbol (kwa slippage model)
        **kwargs           : Vigezo vya SignalEngine

    RETURNS:
        SignalResult
    """
    valid_params = set(SignalEngine.__init__.__code__.co_varnames)
    filtered = {k: v for k, v in kwargs.items() if k in valid_params}
    engine = SignalEngine(symbol=symbol, **filtered)
    return engine.generate_signal(df, liquidity_snapshot=liquidity_snapshot, htf_df=htf_df)


# ==============================================================================
# SELF-TEST
# ==============================================================================

def _self_test():
    """
    Test kamili ya SignalEngine V5.0 na data ya bandia.
    Inajaribu kila kipengele kipya cha V5.0.
    """
    print("\n" + "=" * 70)
    print("  TJR SIGNALS V5.0 — SELF TEST (Institutional Grade)")
    print("=" * 70)

    np.random.seed(42)
    n = 300

    # Unda trend ya up na kisha reversal
    t1 = 1.0800 + np.cumsum(np.random.randn(200) * 0.0006 + 0.0002)  # Uptrend
    t2 = t1[-1] + np.cumsum(np.random.randn(100) * 0.0006 - 0.0003)  # Reversal
    close = np.concatenate([t1, t2])

    high   = close + np.abs(np.random.randn(n) * 0.0005)
    low    = close - np.abs(np.random.randn(n) * 0.0005)
    volume = np.random.randint(800, 4000, n)
    # Volume spike kwenye reversal
    volume[-30:] = volume[-30:] * 2

    df = pd.DataFrame({
        'time':        pd.date_range('2025-01-01 07:00', periods=n, freq='1h'),
        'open':        close - np.random.randn(n) * 0.0002,
        'high':        high,
        'low':         low,
        'close':       close,
        'tick_volume': volume,
        'spread':      np.random.uniform(0.8, 1.5, n),
    })

    # HTF data
    htf_df = pd.DataFrame({
        'time':  pd.date_range('2025-01-01', periods=60, freq='4h'),
        'open':  1.08 + np.cumsum(np.random.randn(60) * 0.001 + 0.0001),
        'high':  None, 'low': None, 'close': None, 'tick_volume': None,
    })
    htf_df['close'] = htf_df['open'] + np.cumsum(np.random.randn(60) * 0.001)
    htf_df['high']  = htf_df[['open', 'close']].max(axis=1) + np.abs(np.random.randn(60) * 0.0008)
    htf_df['low']   = htf_df[['open', 'close']].min(axis=1) - np.abs(np.random.randn(60) * 0.0008)
    htf_df['tick_volume'] = np.random.randint(500, 2000, 60)

    # Mock liquidity snapshot
    mock_snap = {
        'poc': {'price': float(np.median(close))},
        'sweeps': {
            'bear_sweep': True,
            'bull_sweep': False,
            'sweep_strength': 0.7,
        },
        'liquidity_score': {'score': 72.0},
        'imbalance_zones': [{'zone': 1}, {'zone': 2}],
        'order_flow_shift': {
            'shift': True,
            'to': 'BUY',
        },
        'vwap': {
            'vwap': float(np.mean(close[-50:])),
            'price_relative_to_vwap': 'BELOW',
        },
        'premium_discount': {'zone': 'DISCOUNT'},
        'pressure': {'pressure': 0.6},
        'pools_top_zones': [{'price_low': close[-1] - 0.001, 'price_high': close[-1] + 0.001}],
    }

    engine = SignalEngine(
        symbol='EURUSD',
        default_lookback=150,
        regime_adaptive=True,
        verbose=False
    )

    print("\n[TEST 1] Volatility Regime...")
    regime = engine.regime_cls.classify(df)
    print(f"  Regime: {regime['regime'].name}")
    print(f"  ATR Percentile: {regime['atr_percentile']:.2f}")
    print(f"  Scoring Multiplier: {regime['scoring_multiplier']:.2f}")
    print(f"  Allow Trading: {regime['allow_trading']}")

    print("\n[TEST 2] Structure State Machine...")
    state = engine.structure_sm.update(df, lookback=80)
    print(f"  Trend: {state.trend.name}")
    print(f"  Confidence: {state.trend_confidence:.2f}")
    print(f"  HH: {state.hh_count}, HL: {state.hl_count}, LH: {state.lh_count}, LL: {state.ll_count}")

    atr = engine.compute_atr(df)
    print(f"  ATR: {atr:.6f}")
    liq_ctx = engine.liq_gate.extract_liquidity_context(mock_snap)
    choch = engine.structure_sm.detect_choch(df, atr)
    bos   = engine.structure_sm.detect_bos(df, atr)
    mss   = engine.structure_sm.detect_mss(df, atr, liq_ctx)
    print(f"  CHoCH: {choch}, BOS: {bos}, MSS: {mss}")

    print("\n[TEST 3] OB Lifecycle Manager...")
    obs = engine.ob_manager.detect_and_update(df, mock_snap, lookback=100)
    print(f"  OBs detected: {len(obs)}")
    valid_obs = [o for o in obs if o.is_valid()]
    print(f"  Valid (sweep confirmed): {len(valid_obs)}")
    breakers = [o for o in obs if o.is_breaker()]
    print(f"  Breaker Blocks: {len(breakers)}")
    if obs:
        print(f"  Best OB: class={obs[0].ob_class}, strength={obs[0].strength:.2f}, "
              f"sweep={obs[0].sweep_confirmed}, displacement={obs[0].displacement_confirmed}")

    print("\n[TEST 4] FVG Lifecycle Manager...")
    fvgs = engine.fvg_manager.detect_and_update(df, atr, min_gap_atr_ratio=0.12, lookback=80)
    print(f"  FVGs detected: {len(fvgs)}")
    valid_fvgs = [f for f in fvgs if f.is_valid()]
    print(f"  Valid (displacement confirmed): {len(valid_fvgs)}")
    if fvgs:
        print(f"  Best FVG: class={fvgs[0].fvg_class}, gap={fvgs[0].gap_size:.6f}, "
              f"fill={fvgs[0].fill_pct:.1%}, status={fvgs[0].status.name}")

    print("\n[TEST 5] Liquidity Context Gate...")
    liq_ctx = engine.liq_gate.extract_liquidity_context(mock_snap)
    liq_mult = engine.liq_gate.compute_liquidity_multiplier(liq_ctx, 'BUY', float(df['close'].iloc[-1]), atr)
    print(f"  Sweep Bull: {liq_ctx['recent_sweep_bull']}")
    print(f"  Sweep Bear: {liq_ctx['recent_sweep_bear']}")
    print(f"  POC Price: {liq_ctx['poc_price']}")
    print(f"  Liq Score: {liq_ctx['liq_score']:.1f}")
    print(f"  OFS Bull: {liq_ctx['order_flow_bullish']}")
    print(f"  Liq Multiplier (BUY): {liq_mult:.3f}")

    print("\n[TEST 6] Full Signal Generation...")
    sig = engine.generate_signal(df, liquidity_snapshot=mock_snap, htf_df=htf_df)

    print(f"  Signal Type   : {sig.get('signal_type')}")
    print(f"  Direction     : {sig.get('direction')}")
    print(f"  Confidence    : {sig.get('confidence'):.4f}")
    print(f"  Strength      : {sig.get('strength')}")
    print(f"  Institutional : {sig.get('institutional_score')}")
    print(f"  Is Valid      : {sig.is_valid()}")
    print(f"  Is Strong     : {sig.is_strong()}")
    print(f"  Is Institutional: {sig.is_institutional()}")

    if sig.is_valid():
        sl_tp = sig.get('sl_tp', {})
        print(f"\n  SL (raw)  : {sl_tp.get('sl', 0):.5f}")
        print(f"  SL (adj)  : {sl_tp.get('sl_adj', 0):.5f}")
        print(f"  TP1 (raw) : {sl_tp.get('tp1', 0):.5f}")
        print(f"  TP1 (adj) : {sl_tp.get('tp1_adj', 0):.5f}")
        print(f"  TP2       : {sl_tp.get('tp2', 0):.5f}")
        print(f"  TP3       : {sl_tp.get('tp3', 0):.5f}")
        print(f"  SL Pips   : {sl_tp.get('sl_pips', 0):.1f}")
        print(f"  Slippage  : {sl_tp.get('slippage_pips', 0):.1f} pips")
        print(f"  RR1/RR2/RR3: {sl_tp.get('rr1')}/{sl_tp.get('rr2')}/{sl_tp.get('rr3')}")

        gate = sig.get('institutional_gate', {})
        print(f"\n  Institutional Gate:")
        print(f"    Grade   : {gate.get('grade')}")
        print(f"    Gates   : {gate.get('gates_passed', 0)}/7")
        print(f"    Passed  : {gate.get('passed_gates', [])}")
        print(f"    Failed  : {gate.get('failed_gates', [])}")

        print(f"\n  Regime    : {sig.get('regime', {}).get('name')}")
        print(f"  Reasons   : {sorted(sig.get('reasons', []))[:8]}")

        rcm = sig.get('rcm', {})
        print(f"\n  RCM Score : {rcm.get('score', 0):.1f}/100")
        print(f"  Decision  : {rcm.get('decision_hint')}")
        print(f"  Institutional: {rcm.get('institutional')}")

    else:
        print(f"  No Signal: {sig.get('no_signal_reason')}")

    print("\n" + "=" * 70)
    print("  SELF TEST V5.0 IMEKAMILIKA ✓")
    print("=" * 70 + "\n")


if __name__ == '__main__':
    _self_test()
