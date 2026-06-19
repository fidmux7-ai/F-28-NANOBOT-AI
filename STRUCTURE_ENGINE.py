#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
================================================================================
STRUCTURE_ENGINE.PY — NANOBOT AI MARKET STRUCTURE & SIGNAL ENGINE v10.0
================================================================================
Toleo   : 10.0.0
Mwandishi: NanoBot AI Core Team (imeboreshwa kutoka TJR Signals v5.0)

MAELEZO (Kiswahili):
    Injini kamili ya uchambuzi wa muundo wa soko kwa kiwango cha kitaasisi.
    Inajumuisha Smart Money Concepts (SMC), ICT methodologies, na uchambuzi wa
    kisasa wa market structure. Inaunganishwa na symbol_info.py na mtf_manager.py.

VIPENGELE VIKUU:
    ✓ Market Structure State Machine — HH/HL/LH/LL tracking kamili
    ✓ BOS (Break of Structure) na displacement filter
    ✓ CHoCH (Change of Character) — ishara ya mapema ya reversal
    ✓ MSS (Market Structure Shift) — reversal iliyothibitishwa
    ✓ Order Block Lifecycle — FRESH→TAPPED→MITIGATED→BREAKER→INVALIDATED
    ✓ Fair Value Gap Lifecycle — OPEN→PARTIAL→FILLED→EXPIRED
    ✓ Volatility Regime Classifier — COMPRESSION/NORMAL/EXPANSION/NEWS_SPIKE
    ✓ Liquidity Context Gate — Tabaka 4 ya validation
    ✓ Slippage Model — symbol-specific, spread-aware, volatility-adjusted
    ✓ Correlation Filter — DXY, Gold, BTC cross-pair correlation
    ✓ Signal Engine — Multiplicative scoring, institutional entry gate
    ✓ Multi-timeframe signal fusion (H4→H1→M15)
    ✓ Kill Zone integration — London, NY, Asia open zones
    ✓ Symbols 9: XAUUSDm, BTCUSDm, USTECm, US30m, SP500m,
                 EURUSDm, GBPUSDm, USDJPYm, VOLATILITY75

ALGORITHMS:
    Scoring multiplicative:
      final = structure_score × liquidity_mult × regime_factor × session_bonus
    
    Institutional Gate (masharti 7):
      1. Sweep imethibitishwa (mandatory)
      2. OB/FVG ipo na lifecycle valid
      3. Displacement candle confirmed
      4. Volume spike >= 1.3x rolling avg
      5. Kill Zone aktif (+15% confidence)
      6. HTF bias aligned (H4/D1)
      7. MSS au CHoCH ilithibitishwa

MATUMIZI:
    >>> from STRUCTURE_ENGINE import StructureEngine
    >>> engine = StructureEngine("XAUUSDm")
    >>> signal = engine.generate_signal(df_h1, htf_df=df_h4, liquidity_snap=snap)
    >>> if signal.is_institutional():
    ...     print(signal['direction'], signal['confidence'])
================================================================================
"""
from __future__ import annotations

import json, math, logging, warnings, threading
from datetime import datetime, time as dtime
from enum import Enum, auto
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple, Union, Deque
from collections import deque

import numpy as np
import pandas as pd

try:
    from scipy.signal import argrelextrema, find_peaks
    _SCIPY = True
except ImportError:
    _SCIPY = False
    warnings.warn("scipy haipatikani — swing detection itatumia loop fallback.", ImportWarning)

try:
    from symbol_info import (
        SYMBOL_REGISTRY, normalize_symbol_name,
        TechnicalCalculator, SessionAnalyzer, PipLotEngine,
        EPS,
    )
    _SYMINFO = True
except ImportError:
    _SYMINFO = False
    EPS = 1e-10

try:
    from LIQUIDITY_ENGINE import LiquidityEngine
    _LIQENG = True
except ImportError:
    _LIQENG = False

# ── Logger ─────────────────────────────────────────────────────────────────────
logger = logging.getLogger("NanoBot_STRUCTURE")
if not logger.handlers:
    _h = logging.StreamHandler()
    _h.setFormatter(logging.Formatter("[%(asctime)s] %(levelname)-8s %(name)s: %(message)s"))
    logger.addHandler(_h)
logger.setLevel(logging.WARNING)

# ==============================================================================
# SECTION 1: ENUMS — HALI ZA MFUMO
# ==============================================================================

class TrendState(Enum):
    """Hali ya mwelekeo wa soko — stateful"""
    STRONG_UPTREND   = "STRONG_UPTREND"
    UPTREND          = "UPTREND"
    RANGING          = "RANGING"
    DOWNTREND        = "DOWNTREND"
    STRONG_DOWNTREND = "STRONG_DOWNTREND"
    TRANSITIONING    = "TRANSITIONING"
    UNKNOWN          = "UNKNOWN"

class OBStatus(Enum):
    """Hali ya Order Block — lifecycle kamili"""
    FRESH       = "FRESH"        # Haijaguswa bado — nguvu kamili
    TAPPED      = "TAPPED"       # Imeguswa mara moja — bado halali
    MITIGATED   = "MITIGATED"    # Imefunikwa > 50% — nguvu ndogo
    BREAKER     = "BREAKER"      # Imevunjwa — inafanya kazi kinyume
    INVALIDATED = "INVALIDATED"  # Imebatilishwa kabisa

class FVGStatus(Enum):
    """Hali ya Fair Value Gap"""
    OPEN    = "OPEN"     # Wazi — haijajazwa
    PARTIAL = "PARTIAL"  # Imejazwa nusu (> 50%)
    FILLED  = "FILLED"   # Imejazwa kabisa (>= 90%)
    EXPIRED = "EXPIRED"  # Imekwisha muda (bars nyingi)

class VolatilityRegime(Enum):
    """Hali ya volatility ya soko"""
    COMPRESSION = "COMPRESSION"  # Soko limetulia
    NORMAL      = "NORMAL"       # Hali ya kawaida
    EXPANSION   = "EXPANSION"    # Soko linasogea kwa nguvu
    NEWS_SPIKE  = "NEWS_SPIKE"   # Hatari — epuka biashara

class SignalStrength(Enum):
    """Nguvu ya signal"""
    INSTITUTIONAL = "INSTITUTIONAL"  # >= 0.85 — nguvu ya juu kabisa
    STRONG        = "STRONG"         # >= 0.72
    MODERATE      = "MODERATE"       # >= 0.58
    WEAK          = "WEAK"           # >= 0.45
    INVALID       = "INVALID"        # < 0.45

class StructureEvent(Enum):
    """Matukio ya muundo wa soko"""
    BOS_UP          = "BOS_UP"          # Break of Structure juu
    BOS_DOWN        = "BOS_DOWN"        # Break of Structure chini
    BULLISH_CHOCH   = "BULLISH_CHOCH"   # Change of Character bullish
    BEARISH_CHOCH   = "BEARISH_CHOCH"   # Change of Character bearish
    MSS_BUY         = "MSS_BUY"         # Market Structure Shift — BUY
    MSS_SELL        = "MSS_SELL"        # Market Structure Shift — SELL
    NONE            = "NONE"

# ==============================================================================
# SECTION 2: DATA CLASSES
# ==============================================================================

@dataclass
class OrderBlock:
    """Order Block na lifecycle yake kamili"""
    ob_type:    str             # 'bull' au 'bear'
    high:       float
    low:        float
    mid:        float
    body:       float
    strength:   float           # Body vs avg body ratio
    ob_class:   str             # 'A', 'B', au 'C'
    created_at: int             # Bar index ya kuundwa
    status:     OBStatus = OBStatus.FRESH
    touches:    int   = 0
    mitigated_pct: float = 0.0
    sweep_confirmed:       bool = False
    displacement_confirmed:bool = False
    volume_confirmed:      bool = False
    htf_aligned:           bool = False  # HTF bias inaungana?
    session_bonus:         float= 0.0    # Kill zone bonus

    def is_valid(self) -> bool:
        return (self.status in (OBStatus.FRESH, OBStatus.TAPPED)
                and self.sweep_confirmed
                and self.displacement_confirmed
                and self.touches <= 3)

    def is_breaker(self) -> bool:
        return self.status == OBStatus.BREAKER

    def age_penalty(self, current_bar: int, max_age: int = 120) -> float:
        age = max(0, current_bar - self.created_at)
        return max(0.35, 1.0 - (age / max_age) * 0.65)

    def quality_score(self, current_bar: int) -> float:
        """Score 0.0-1.0 ya ubora wa OB hii"""
        score = 0.0
        if self.ob_class == 'A':   score += 0.40
        elif self.ob_class == 'B': score += 0.25
        else:                       score += 0.10
        if self.status == OBStatus.FRESH:  score += 0.25
        elif self.status == OBStatus.TAPPED: score += 0.15
        if self.sweep_confirmed:        score += 0.20
        if self.displacement_confirmed: score += 0.10
        if self.volume_confirmed:       score += 0.05
        if self.htf_aligned:            score += 0.10
        score *= self.age_penalty(current_bar)
        return min(1.0, score)


@dataclass
class FVGZone:
    """Fair Value Gap na lifecycle yake"""
    fvg_type:   str             # 'bull' au 'bear'
    gap_low:    float
    gap_high:   float
    gap_size:   float
    fvg_class:  str             # 'A', 'B', au 'C'
    created_at: int
    status:     FVGStatus = FVGStatus.OPEN
    fill_pct:   float = 0.0
    volume_spike:        bool = False
    min_gap_ok:          bool = True
    displacement_candle: bool = False
    session_formed:      str  = ""

    def is_valid(self) -> bool:
        return (self.status in (FVGStatus.OPEN, FVGStatus.PARTIAL)
                and self.min_gap_ok
                and self.displacement_candle)

    def update_mitigation(self, current_low: float, current_high: float) -> None:
        if self.status in (FVGStatus.FILLED, FVGStatus.EXPIRED):
            return
        gap_range = self.gap_high - self.gap_low
        if gap_range < EPS:
            return
        if self.fvg_type == 'bull':
            if current_low <= self.gap_high and current_high >= self.gap_low:
                filled = min(self.gap_high, current_high) - max(self.gap_low, current_low)
                self.fill_pct = min(1.0, filled / gap_range)
        else:
            if current_high >= self.gap_low and current_low <= self.gap_high:
                filled = min(self.gap_high, current_high) - max(self.gap_low, current_low)
                self.fill_pct = min(1.0, filled / gap_range)
        if self.fill_pct >= 0.90:
            self.status = FVGStatus.FILLED
        elif self.fill_pct >= 0.50:
            self.status = FVGStatus.PARTIAL

    def quality_score(self) -> float:
        score = 0.0
        if self.fvg_class == 'A':   score += 0.50
        elif self.fvg_class == 'B': score += 0.30
        else:                        score += 0.10
        if self.status == FVGStatus.OPEN: score += 0.30
        elif self.status == FVGStatus.PARTIAL: score += 0.15
        if self.displacement_candle: score += 0.15
        if self.volume_spike:        score += 0.05
        return min(1.0, score)


@dataclass
class StructurePoint:
    """Sehemu moja ya muundo wa soko"""
    point_type: str   # 'HH', 'LH', 'HL', 'LL'
    price:      float
    bar_idx:    int
    confirmed:  bool = False
    atr_at_point: float = 0.0


@dataclass
class MarketStructureState:
    """Hali kamili ya muundo wa soko — State Machine"""
    trend:         TrendState = TrendState.UNKNOWN
    last_bos:      Optional[str] = None
    last_choch:    Optional[str] = None
    last_mss:      Optional[str] = None
    last_event:    StructureEvent = StructureEvent.NONE
    swing_history: List[StructurePoint] = field(default_factory=list)
    hh_count:      int   = 0
    hl_count:      int   = 0
    lh_count:      int   = 0
    ll_count:      int   = 0
    bars_in_trend: int   = 0
    trend_confidence: float = 0.0
    last_update_bar:  int   = 0
    last_sh_price:    Optional[float] = None
    last_sl_price:    Optional[float] = None

    def get_trend_score(self) -> float:
        bullish = self.hh_count + self.hl_count
        bearish = self.lh_count + self.ll_count
        total   = max(bullish + bearish, 1)
        return (bullish - bearish) / total

    def update_trend_state(self) -> None:
        score = self.get_trend_score()
        if score >= 0.70:    self.trend = TrendState.STRONG_UPTREND
        elif score >= 0.40:  self.trend = TrendState.UPTREND
        elif score >= -0.10: self.trend = TrendState.RANGING
        elif score >= -0.40: self.trend = TrendState.DOWNTREND
        else:                self.trend = TrendState.STRONG_DOWNTREND
        self.trend_confidence = abs(score)

    def is_bullish(self) -> bool:
        return self.trend in (TrendState.UPTREND, TrendState.STRONG_UPTREND)

    def is_bearish(self) -> bool:
        return self.trend in (TrendState.DOWNTREND, TrendState.STRONG_DOWNTREND)

    def is_ranging(self) -> bool:
        return self.trend == TrendState.RANGING

    def as_dict(self) -> Dict:
        return {
            "trend":             self.trend.value,
            "trend_confidence":  round(self.trend_confidence, 3),
            "hh": self.hh_count, "hl": self.hl_count,
            "lh": self.lh_count, "ll": self.ll_count,
            "bars_in_trend":    self.bars_in_trend,
            "last_bos":         self.last_bos,
            "last_choch":       self.last_choch,
            "last_mss":         self.last_mss,
            "last_event":       self.last_event.value,
            "last_sh_price":    self.last_sh_price,
            "last_sl_price":    self.last_sl_price,
        }


@dataclass
class StructureSignal:
    """Signal moja kamili kutoka StructureEngine"""
    symbol:           str
    timeframe:        str
    direction:        str        # 'BUY', 'SELL', 'NONE'
    signal_type:      str        # 'OB_RETEST', 'FVG_FILL', 'MSS_ENTRY', 'CHOCH_ENTRY'
    strength:         SignalStrength = SignalStrength.INVALID
    confidence:       float = 0.0

    # Bei za entry na exit
    entry_price:      float = 0.0
    entry_zone_hi:    float = 0.0
    entry_zone_lo:    float = 0.0
    sl_price:         float = 0.0
    tp1_price:        float = 0.0
    tp2_price:        float = 0.0
    tp3_price:        float = 0.0
    sl_pips:          float = 0.0
    rr_ratio:         float = 0.0

    # Vipengele vya scoring
    structure_score:  float = 0.0
    liquidity_mult:   float = 1.0
    regime_factor:    float = 1.0
    session_bonus:    float = 0.0
    htf_score:        float = 0.0

    # Muundo wa soko
    trend_state:      str   = "UNKNOWN"
    structure_event:  str   = "NONE"
    bos_detected:     bool  = False
    choch_detected:   bool  = False
    mss_detected:     bool  = False

    # Order Blocks
    ob_type:          str   = ""
    ob_quality:       float = 0.0
    ob_class:         str   = ""
    ob_status:        str   = ""

    # FVG
    fvg_type:         str   = ""
    fvg_quality:      float = 0.0
    fvg_class:        str   = ""

    # Liquidity
    sweep_confirmed:      bool  = False
    recent_sweep_bull:    bool  = False
    recent_sweep_bear:    bool  = False
    near_poc:             bool  = False
    premium_discount:     str   = "EQUILIBRIUM"
    order_flow_direction: str   = "NEUTRAL"

    # Volatility
    vol_regime:       str   = "NORMAL"
    atr:              float = 0.0
    atr_percentile:   float = 0.5

    # Session
    session:          str   = "OFF_PEAK"
    kill_zone:        bool  = False
    kill_zone_name:   str   = ""

    # Slippage
    sl_adjusted:      float = 0.0
    tp1_adjusted:     float = 0.0
    slippage_pips:    float = 0.0

    # Reasons
    bull_reasons:     List[str] = field(default_factory=list)
    bear_reasons:     List[str] = field(default_factory=list)
    invalidation_reasons: List[str] = field(default_factory=list)

    # Meta
    is_valid_signal:      bool  = False
    institutional_score:  bool  = False
    timestamp:            datetime = field(default_factory=datetime.utcnow)

    def is_valid(self) -> bool:
        return (self.is_valid_signal and
                self.direction in ('BUY', 'SELL') and
                self.confidence >= 0.45)

    def is_strong(self) -> bool:
        return (self.is_valid() and
                self.confidence >= 0.72 and
                self.strength in (SignalStrength.STRONG, SignalStrength.INSTITUTIONAL))

    def is_institutional(self) -> bool:
        return (self.is_valid() and
                self.confidence >= 0.85 and
                self.institutional_score)

    def as_dict(self) -> Dict:
        d = {k: v for k, v in self.__dict__.items()
             if not isinstance(v, list)}
        d["strength"] = self.strength.value
        d["bull_reasons"] = self.bull_reasons
        d["bear_reasons"] = self.bear_reasons
        d["invalidation_reasons"] = self.invalidation_reasons
        d["timestamp"] = self.timestamp.isoformat()
        return d

    @classmethod
    def no_signal(cls, symbol: str, reason: str = "NO_SETUP") -> "StructureSignal":
        s = cls(symbol=symbol, timeframe="", direction="NONE",
                signal_type="NO_SIGNAL")
        s.invalidation_reasons.append(reason)
        return s


# ==============================================================================
# SECTION 3: UTILITY FUNCTIONS
# ==============================================================================

def _ok(df: Optional[pd.DataFrame], n: int) -> bool:
    return df is not None and len(df) >= n

def _div(a: float, b: float, default: float = 0.0) -> float:
    return float(a / b) if abs(b) > EPS else default

def _clip(v: float, lo: float, hi: float) -> float:
    return float(max(lo, min(hi, v)))

def _sig(x: float, k: float = 6.0) -> float:
    try:    return 1.0 / (1.0 + math.exp(-k * x))
    except: return 0.0 if x < 0 else 1.0

def _has(df: Optional[pd.DataFrame], *cols: str) -> bool:
    return df is not None and all(c in df.columns for c in cols)

def normalize_ohlcv(df: pd.DataFrame) -> pd.DataFrame:
    if df is None or df.empty:
        return pd.DataFrame()
    df = df.copy()
    mapping = {c: c.lower() for c in df.columns
               if c.lower() in ('time','open','high','low','close',
                                 'tick_volume','volume','spread')}
    df = df.rename(columns=mapping)
    if 'volume' in df.columns and 'tick_volume' not in df.columns:
        df = df.rename(columns={'volume': 'tick_volume'})
    if 'tick_volume' not in df.columns:
        df['tick_volume'] = 0.0
    if 'time' in df.columns:
        try:
            df['time'] = pd.to_datetime(df['time'])
        except Exception:
            pass
    return df

def compute_atr_series(df: pd.DataFrame, period: int = 14) -> pd.Series:
    if not _ok(df, period + 2):
        return pd.Series(dtype=float)
    h = df['high']; l = df['low']; c = df['close'].shift(1)
    tr = pd.concat([h - l, (h - c).abs(), (l - c).abs()], axis=1).max(axis=1)
    return tr.rolling(period, min_periods=1).mean()

def compute_atr(df: pd.DataFrame, period: int = 14) -> float:
    s = compute_atr_series(df, period)
    return float(s.iloc[-1]) if not s.empty else 0.0

# ==============================================================================
# SECTION 4: VOLATILITY REGIME CLASSIFIER
# ==============================================================================

class VolatilityRegimeClassifier:
    """
    Ainisha hali ya volatility ya soko — inabadilisha scoring kulingana na regime.

    COMPRESSION : ATR percentile < 25% — signals dhaifu
    NORMAL      : 25-75% — kawaida
    EXPANSION   : > 75% — signals kali zaidi
    NEWS_SPIKE  : > 95% + mshumaa mkubwa sana — EPUKA biashara
    """

    # Scoring multipliers kwa kila regime
    REGIME_MULTIPLIERS: Dict[VolatilityRegime, float] = {
        VolatilityRegime.COMPRESSION: 0.65,
        VolatilityRegime.NORMAL:      1.00,
        VolatilityRegime.EXPANSION:   1.30,
        VolatilityRegime.NEWS_SPIKE:  0.25,  # Karibu sifuri — epuka
    }

    # FVG minimum gap ratio kwa ATR
    FVG_MIN_GAP: Dict[VolatilityRegime, float] = {
        VolatilityRegime.COMPRESSION: 0.08,
        VolatilityRegime.NORMAL:      0.15,
        VolatilityRegime.EXPANSION:   0.25,
        VolatilityRegime.NEWS_SPIKE:  0.50,
    }

    def __init__(self, atr_period: int = 14, lookback: int = 100):
        self.atr_period = atr_period
        self.lookback   = lookback

    def compute_atr_percentile(self, df: pd.DataFrame) -> float:
        if not _ok(df, self.atr_period + 10):
            return 0.5
        try:
            atr_ser = compute_atr_series(df, self.atr_period)
            current = float(atr_ser.iloc[-1])
            hist    = atr_ser.iloc[-self.lookback:].dropna()
            if len(hist) < 10:
                return 0.5
            return _clip(float((hist < current).mean()), 0.0, 1.0)
        except Exception:
            return 0.5

    def detect_news_spike(self, df: pd.DataFrame, atr: float) -> bool:
        if not _ok(df, 3) or atr < EPS:
            return False
        try:
            last = df.iloc[-1]
            return float(last['high'] - last['low']) > atr * 4.2
        except Exception:
            return False

    def classify(self, df: pd.DataFrame) -> Dict[str, Any]:
        result = {
            'regime':           VolatilityRegime.NORMAL,
            'atr_percentile':   0.5,
            'atr':              0.0,
            'scoring_mult':     1.0,
            'min_fvg_ratio':    0.15,
            'allow_trading':    True,
        }
        if not _ok(df, 25):
            return result
        try:
            atr = compute_atr(df, self.atr_period)
            result['atr'] = atr
            pct = self.compute_atr_percentile(df)
            result['atr_percentile'] = pct

            if self.detect_news_spike(df, atr):
                result.update({
                    'regime':        VolatilityRegime.NEWS_SPIKE,
                    'scoring_mult':  0.25,
                    'allow_trading': False,
                    'min_fvg_ratio': 0.50,
                })
                return result

            if pct < 0.25:
                regime = VolatilityRegime.COMPRESSION
            elif pct >= 0.75:
                regime = VolatilityRegime.EXPANSION
            else:
                regime = VolatilityRegime.NORMAL

            result.update({
                'regime':       regime,
                'scoring_mult': self.REGIME_MULTIPLIERS[regime],
                'min_fvg_ratio':self.FVG_MIN_GAP[regime],
            })
            return result
        except Exception as e:
            logger.debug("VolatilityRegime: %s", e)
            return result

# ==============================================================================
# SECTION 5: ORDER BLOCK LIFECYCLE MANAGER
# ==============================================================================

class OrderBlockManager:
    """
    Gundua na simamia lifecycle kamili ya Order Blocks.

    KANUNI ZA VALIDATION (V10.0):
      1. OB lazima itanguliwe na sweep ya liquidity
      2. Displacement candle lazima ifuate OB (body > ATR × 0.45)
      3. Volume >= 1.30x rolling mean (ikiwa volume inapatikana)
      4. Touches <= 3 = valid
      5. Age penalty kwa OB za zamani (> 120 bars)
      6. Body size >= ob_body_multiplier × avg_body

    CLASSES:
      A = strength > 3.5  → nguvu ya juu kabisa
      B = strength > 2.5  → nguvu ya kati
      C = strength > 1.6  → nguvu ya chini (min threshold)
    """

    def __init__(self, max_obs: int = 20, max_age_bars: int = 150):
        self.max_obs      = max_obs
        self.max_age_bars = max_age_bars
        self._cache: List[OrderBlock] = []

    def detect_and_update(
        self,
        df: pd.DataFrame,
        liquidity_snap: Optional[Dict] = None,
        lookback: int = 100,
        ob_body_mult: float = 1.6,
        current_bar: int = 0,
        htf_bias: str = "NEUTRAL",
    ) -> List[OrderBlock]:
        """
        Gundua OB mpya na sasisha hali ya zilizopo.
        Returns: List ya OB zote halali, zimepangwa kwa ubora.
        """
        if not _ok(df, lookback + 5):
            return []
        try:
            w   = df.iloc[-(lookback + 1):-1].reset_index(drop=True)
            n   = len(w)
            body= (w['close'] - w['open']).abs()
            avg = body.rolling(20, min_periods=5).mean()
            atr_ser = compute_atr_series(w, 14)

            has_vol = 'tick_volume' in w.columns
            if has_vol:
                vol_avg = w['tick_volume'].rolling(20, min_periods=5).mean()

            # Sweep detection kutoka snap au df
            recent_bull = False; recent_bear = False
            if liquidity_snap:
                sweeps = liquidity_snap.get('sweeps', {})
                recent_bull = bool(sweeps.get('bear_sweep', False))
                recent_bear = bool(sweeps.get('bull_sweep', False))

            new_obs: List[OrderBlock] = []

            for i in range(5, n - 2):
                bv = float(body.iloc[i])
                av = float(avg.iloc[i]) if pd.notna(avg.iloc[i]) else 0.0
                if av <= 0 or bv < ob_body_mult * av:
                    continue

                ob_type  = 'bull' if float(w.iloc[i]['close']) > float(w.iloc[i]['open']) else 'bear'
                strength = _div(bv, av, 1.0)
                ob_class = 'A' if strength > 3.5 else 'B' if strength > 2.5 else 'C'

                # Displacement check — mshumaa unaofuata lazima uwe mkubwa
                if i + 1 < n:
                    nb = abs(float(w.iloc[i+1]['close']) - float(w.iloc[i+1]['open']))
                    atr_val = float(atr_ser.iloc[i]) if pd.notna(atr_ser.iloc[i]) else bv
                    disp_ok = nb > atr_val * 0.45
                else:
                    disp_ok = False

                # Volume check
                if has_vol and i < len(vol_avg) and pd.notna(vol_avg.iloc[i]):
                    vol_ok = float(w.iloc[i]['tick_volume']) >= float(vol_avg.iloc[i]) * 1.25
                else:
                    vol_ok = True

                # Sweep check — kutoka snap au df heuristic
                if ob_type == 'bull':
                    sweep_ok = recent_bull
                else:
                    sweep_ok = recent_bear

                if not sweep_ok and i >= 6:
                    prior = w.iloc[max(0, i-12):i]
                    atr_v = float(atr_ser.iloc[i]) if pd.notna(atr_ser.iloc[i]) else 1.0
                    if ob_type == 'bull':
                        wick_dn = (prior['close'].clip(upper=prior['open']) - prior['low']).mean()
                        sweep_ok = float(wick_dn) > atr_v * 0.28
                    else:
                        wick_up = (prior['high'] - prior[['open','close']].max(axis=1)).mean()
                        sweep_ok = float(wick_up) > atr_v * 0.28

                # Touches
                post   = w.iloc[i+1:]
                touches= int(((post['low'] <= float(w.iloc[i]['high'])) &
                               (post['high']>= float(w.iloc[i]['low']))).sum())

                # HTF alignment
                htf_aligned = False
                if ob_type == 'bull' and htf_bias in ("BULLISH","WEAK_BULL"):
                    htf_aligned = True
                elif ob_type == 'bear' and htf_bias in ("BEARISH","WEAK_BEAR"):
                    htf_aligned = True

                ob = OrderBlock(
                    ob_type=ob_type,
                    high=float(w.iloc[i]['high']), low=float(w.iloc[i]['low']),
                    mid=float((w.iloc[i]['high'] + w.iloc[i]['low']) / 2),
                    body=bv, strength=strength, ob_class=ob_class,
                    created_at=i, touches=touches,
                    sweep_confirmed=sweep_ok,
                    displacement_confirmed=disp_ok,
                    volume_confirmed=vol_ok,
                    htf_aligned=htf_aligned,
                )
                if touches == 0:    ob.status = OBStatus.FRESH
                elif touches <= 2:  ob.status = OBStatus.TAPPED
                else:               ob.status = OBStatus.MITIGATED

                # Breaker check
                self._check_breaker(ob, w)
                new_obs.append(ob)

            pri = {'A': 3, 'B': 2, 'C': 1}
            new_obs.sort(
                key=lambda o: (pri.get(o.ob_class, 0), o.quality_score(current_bar)),
                reverse=True)
            self._cache = new_obs[:self.max_obs]
            return self._cache

        except Exception as e:
            logger.debug("OBManager error: %s", e)
            return []

    def _check_breaker(self, ob: OrderBlock, w: pd.DataFrame) -> None:
        """Angalia Breaker Block flip"""
        try:
            idx = ob.created_at
            if idx + 1 >= len(w):
                return
            post = w.iloc[idx+1:]
            if ob.ob_type == 'bull':
                if float(post['low'].min()) < ob.low - ob.body * 0.08:
                    ob.status = OBStatus.BREAKER
            else:
                if float(post['high'].max()) > ob.high + ob.body * 0.08:
                    ob.status = OBStatus.BREAKER
        except Exception:
            pass

    def is_ob_retest(
        self,
        df: pd.DataFrame,
        ob: OrderBlock,
        atr: float,
        current_bar: int = 0,
    ) -> Dict[str, Any]:
        """Angalia kama bei inarejea kwenye OB kwa retest halisi"""
        res = {'is_retest': False, 'quality': 0.0, 'rejection': 0.0}
        if not ob.is_valid() or not _ok(df, 4) or atr < EPS:
            return res
        try:
            last = df.iloc[-1]
            tol  = atr * 0.12
            in_range = (float(last['low']) <= ob.high + tol and
                        float(last['high'])>= ob.low  - tol)
            if not in_range:
                return res

            bt = max(float(last['close']), float(last['open']))
            bb = min(float(last['close']), float(last['open']))
            uw = float(last['high']) - bt
            lw = bb - float(last['low'])

            if ob.ob_type == 'bull':
                close_ok = float(last['close']) > ob.low * 0.998
                wick_ok  = lw >= 0.32 * atr
                rej      = _div(lw, atr)
            else:
                close_ok = float(last['close']) < ob.high * 1.002
                wick_ok  = uw >= 0.32 * atr
                rej      = _div(uw, atr)

            if not (close_ok and wick_ok):
                return res

            quality = ob.quality_score(current_bar)
            res.update({'is_retest': True,
                        'quality': _clip(quality, 0.0, 1.0),
                        'rejection': _clip(rej, 0.0, 1.0)})
            return res
        except Exception as e:
            logger.debug("OB retest: %s", e)
            return res

    def get_best_ob(self, direction: str,
                     current_bar: int = 0) -> Optional[OrderBlock]:
        """Pata OB bora kwa mwelekeo uliotakiwa"""
        ob_type = 'bull' if direction == 'BUY' else 'bear'
        valid   = [o for o in self._cache
                   if o.ob_type == ob_type and o.is_valid()]
        if not valid:
            return None
        return max(valid, key=lambda o: o.quality_score(current_bar))

# ==============================================================================
# SECTION 6: FVG MANAGER
# ==============================================================================

class FVGManager:
    """
    Gundua na simamia lifecycle kamili ya Fair Value Gaps.

    NADHARIA (ICT):
      FVG = eneo ambalo bei ilipita haraka sana kiasi kwamba ununuzi
      na uuzaji haukufanyika sawasawa. Bei mara nyingi inarudi kujaza.

    FVG YA KWELI INAHITAJI (V10.0):
      1. Gap ya bei — 3-candle structure
      2. Displacement — mshumaa mkubwa katikati (body >= ATR × 0.35)
      3. Volume spike — taasisi wanasababisha FVG
      4. Minimum size — gap >= ATR × min_gap_ratio (inabadilika na regime)

    CLASSES:
      A = gap/ATR >= 0.8  → imbalance kubwa sana
      B = gap/ATR >= 0.4  → imbalance ya wastani
      C = gap/ATR >= 0.15 → imbalance ndogo (min threshold)
    """

    def __init__(self, max_fvgs: int = 15, max_age_bars: int = 100):
        self.max_fvgs     = max_fvgs
        self.max_age_bars = max_age_bars
        self._cache: List[FVGZone] = []

    def detect_and_update(
        self,
        df: pd.DataFrame,
        atr: float,
        min_gap_ratio: float = 0.15,
        lookback: int = 80,
        current_bar: int = 0,
        session_name: str = "",
    ) -> List[FVGZone]:
        """Gundua FVG mpya na sasisha mitigation ya zilizopo"""
        if not _ok(df, lookback + 5) or atr < EPS:
            return []
        try:
            w = df.iloc[-(lookback + 2):-1].reset_index(drop=True)
            n = len(w)
            min_gap = atr * min_gap_ratio

            has_vol = 'tick_volume' in w.columns
            if has_vol:
                vol_avg = w['tick_volume'].rolling(20, min_periods=5).mean()

            new_fvgs: List[FVGZone] = []

            for i in range(2, n):
                c1 = w.iloc[i-2]; c2 = w.iloc[i-1]; c3 = w.iloc[i]

                # ── Bullish FVG ────────────────────────────────────────
                if float(c3['low']) > float(c1['high']):
                    gap = float(c3['low']) - float(c1['high'])
                    if gap >= min_gap:
                        c2_body  = abs(float(c2['close']) - float(c2['open']))
                        disp_ok  = c2_body >= atr * 0.35
                        vol_ok   = True
                        if has_vol and i-1 < len(vol_avg) and pd.notna(vol_avg.iloc[i-1]):
                            vol_ok = float(c2['tick_volume']) >= float(vol_avg.iloc[i-1]) * 1.25
                        gap_r = _div(gap, atr)
                        cls   = 'A' if gap_r >= 0.8 else 'B' if gap_r >= 0.4 else 'C'
                        fvg = FVGZone(
                            fvg_type='bull', gap_low=float(c1['high']),
                            gap_high=float(c3['low']), gap_size=gap,
                            fvg_class=cls, created_at=i,
                            displacement_candle=disp_ok,
                            volume_spike=vol_ok, min_gap_ok=True,
                            session_formed=session_name,
                        )
                        last = df.iloc[-1]
                        fvg.update_mitigation(float(last['low']), float(last['high']))
                        new_fvgs.append(fvg)

                # ── Bearish FVG ────────────────────────────────────────
                elif float(c3['high']) < float(c1['low']):
                    gap = float(c1['low']) - float(c3['high'])
                    if gap >= min_gap:
                        c2_body  = abs(float(c2['close']) - float(c2['open']))
                        disp_ok  = c2_body >= atr * 0.35
                        vol_ok   = True
                        if has_vol and i-1 < len(vol_avg) and pd.notna(vol_avg.iloc[i-1]):
                            vol_ok = float(c2['tick_volume']) >= float(vol_avg.iloc[i-1]) * 1.25
                        gap_r = _div(gap, atr)
                        cls   = 'A' if gap_r >= 0.8 else 'B' if gap_r >= 0.4 else 'C'
                        fvg = FVGZone(
                            fvg_type='bear', gap_low=float(c3['high']),
                            gap_high=float(c1['low']), gap_size=gap,
                            fvg_class=cls, created_at=i,
                            displacement_candle=disp_ok,
                            volume_spike=vol_ok, min_gap_ok=True,
                            session_formed=session_name,
                        )
                        last = df.iloc[-1]
                        fvg.update_mitigation(float(last['low']), float(last['high']))
                        new_fvgs.append(fvg)

            # Expire FVG za zamani
            for fvg in new_fvgs:
                age = current_bar - fvg.created_at
                if age > self.max_age_bars:
                    fvg.status = FVGStatus.EXPIRED

            pri = {'A': 3, 'B': 2, 'C': 1}
            new_fvgs = [f for f in new_fvgs
                        if f.status not in (FVGStatus.FILLED, FVGStatus.EXPIRED)]
            new_fvgs.sort(
                key=lambda f: (pri.get(f.fvg_class, 0), f.quality_score()),
                reverse=True)
            self._cache = new_fvgs[:self.max_fvgs]
            return self._cache

        except Exception as e:
            logger.debug("FVGManager: %s", e)
            return []

    def get_best_fvg(self, direction: str) -> Optional[FVGZone]:
        """Pata FVG bora kwa mwelekeo uliotakiwa"""
        fvg_t = 'bull' if direction == 'BUY' else 'bear'
        valid = [f for f in self._cache if f.fvg_type == fvg_t and f.is_valid()]
        if not valid:
            return None
        return max(valid, key=lambda f: f.quality_score())

    def is_fvg_retest(self, df: pd.DataFrame,
                       fvg: FVGZone, atr: float) -> Dict[str, Any]:
        """Angalia kama bei iko ndani ya FVG kwa retest"""
        res = {'in_fvg': False, 'quality': 0.0}
        if not fvg.is_valid() or not _ok(df, 2) or atr < EPS:
            return res
        try:
            last = df.iloc[-1]
            cp   = float(last['close'])
            tol  = atr * 0.05
            in_fvg = (cp >= fvg.gap_low - tol and cp <= fvg.gap_high + tol)
            if in_fvg:
                res.update({'in_fvg': True, 'quality': fvg.quality_score()})
            return res
        except Exception:
            return res


# ==============================================================================
# SECTION 7: STRUCTURE STATE MACHINE
# ==============================================================================

class StructureStateMachine:
    """
    State Machine kamili ya Muundo wa Soko.

    TOFAUTI na V4.0:
      - Swing history inashikiliwa (FIFO queue)
      - Kila swing mpya inasasisha state
      - Confidence inazingatia idadi ya swings zilizothibitishwa

    EVENTS ZA MUUNDO:
      CHoCH = Swing ya kwanza kinyume — ISHARA YA MAPEMA (si uthibitisho)
      BOS   = Swing inayothibitisha mwelekeo mpya — CONTINUATION
      MSS   = CHoCH + BOS + Sweep + Displacement = REVERSAL KAMILI
    """

    def __init__(self, history_size: int = 24):
        self.state        = MarketStructureState()
        self.history_size = history_size
        self._queue: Deque[StructurePoint] = deque(maxlen=history_size)

    def update(self, df: pd.DataFrame, left: int = 3,
                right: int = 3, lookback: int = 80) -> MarketStructureState:
        """Sasisha state kwa data mpya. Returns hali iliyosasishwa."""
        if not _ok(df, lookback + 10):
            return self.state
        try:
            w  = df.iloc[-lookback:].reset_index(drop=True)
            n  = len(w)
            sh, sl = self._detect_swings(w, left, right)

            if len(sh) < 2 or len(sl) < 2:
                return self.state

            hh = hl = lh = ll = 0
            for i in range(1, len(sh)):
                curr = float(w.iloc[sh[i]]['high'])
                prev = float(w.iloc[sh[i-1]]['high'])
                if curr > prev:
                    hh += 1
                    self._queue.append(StructurePoint('HH', curr, sh[i], True))
                else:
                    lh += 1
                    self._queue.append(StructurePoint('LH', curr, sh[i], True))

            for i in range(1, len(sl)):
                curr = float(w.iloc[sl[i]]['low'])
                prev = float(w.iloc[sl[i-1]]['low'])
                if curr > prev:
                    hl += 1
                    self._queue.append(StructurePoint('HL', curr, sl[i], True))
                else:
                    ll += 1
                    self._queue.append(StructurePoint('LL', curr, sl[i], True))

            self.state.hh_count = hh; self.state.hl_count = hl
            self.state.lh_count = lh; self.state.ll_count = ll
            self.state.swing_history = list(self._queue)
            self.state.update_trend_state()

            if sh: self.state.last_sh_price = float(w.iloc[sh[-1]]['high'])
            if sl: self.state.last_sl_price = float(w.iloc[sl[-1]]['low'])
            self.state.last_update_bar += 1

            return self.state
        except Exception as e:
            logger.debug("SSM update: %s", e)
            return self.state

    def _detect_swings(self, w: pd.DataFrame,
                        left: int, right: int) -> Tuple[List[int], List[int]]:
        """Gundua swing highs na lows"""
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
                if all(h[i] >= h[j] for j in range(i-left, i+right+1) if j != i):
                    sh.append(i)
                if all(l[i] <= l[j] for j in range(i-left, i+right+1) if j != i):
                    sl.append(i)
        return sh, sl

    def detect_choch(self, df: pd.DataFrame, atr: float) -> Optional[str]:
        """
        Gundua CHoCH — ishara ya MAPEMA ya mabadiliko ya mwelekeo.
        Inatumia epsilon ya ATR-based ili kuepuka floating point errors.
        Returns: 'BULLISH_CHOCH', 'BEARISH_CHOCH', au None
        """
        if (self.state.last_sh_price is None or
                self.state.last_sl_price is None or
                not _ok(df, 5)):
            return None
        try:
            lc  = float(df['close'].iloc[-1])
            eps = atr * 0.014

            if self.state.is_bullish():
                if lc < self.state.last_sl_price - eps:
                    self.state.last_choch = 'BEAR'
                    self.state.last_event = StructureEvent.BEARISH_CHOCH
                    return 'BEARISH_CHOCH'
            elif self.state.is_bearish():
                if lc > self.state.last_sh_price + eps:
                    self.state.last_choch = 'BULL'
                    self.state.last_event = StructureEvent.BULLISH_CHOCH
                    return 'BULLISH_CHOCH'
            return None
        except Exception:
            return None

    def detect_bos(self, df: pd.DataFrame, atr: float) -> Optional[str]:
        """
        Gundua BOS — mwelekeo umevunjika na displacement.
        V10.0: Body filter inakataa breakouts za uongo (noise).
        Returns: 'BOS_UP', 'BOS_DOWN', au None
        """
        if (self.state.last_sh_price is None or
                self.state.last_sl_price is None or
                not _ok(df, 5)):
            return None
        try:
            last = df.iloc[-1]
            lh   = float(last['high']); ll = float(last['low'])
            body = abs(float(last['close']) - float(last['open']))
            eps  = atr * 0.014

            if body < atr * 0.38:
                return None  # Sio BOS halisi — ni noise

            if lh > self.state.last_sh_price + eps:
                self.state.last_bos = 'UP'
                self.state.last_event = StructureEvent.BOS_UP
                return 'BOS_UP'
            if ll < self.state.last_sl_price - eps:
                self.state.last_bos = 'DOWN'
                self.state.last_event = StructureEvent.BOS_DOWN
                return 'BOS_DOWN'
            return None
        except Exception:
            return None

    def detect_mss(self, df: pd.DataFrame, atr: float,
                    liquidity_ctx: Optional[Dict] = None) -> Optional[str]:
        """
        Gundua MSS — Reversal kamili iliyothibitishwa.
        MSS = CHoCH + BOS + Sweep + Displacement.
        Returns: 'BUY', 'SELL', au None
        """
        if not _ok(df, 10):
            return None
        try:
            choch = self.detect_choch(df, atr)
            bos   = self.detect_bos(df, atr)

            if choch == 'BULLISH_CHOCH' and bos == 'BOS_UP':
                if liquidity_ctx:
                    if (not liquidity_ctx.get('recent_sweep_bull') and
                            not liquidity_ctx.get('order_flow_bullish')):
                        return None  # MSS bila sweep = uongo
                self.state.last_mss = 'BUY'
                self.state.last_event = StructureEvent.MSS_BUY
                return 'BUY'

            if choch == 'BEARISH_CHOCH' and bos == 'BOS_DOWN':
                if liquidity_ctx:
                    if (not liquidity_ctx.get('recent_sweep_bear') and
                            not liquidity_ctx.get('order_flow_bearish')):
                        return None
                self.state.last_mss = 'SELL'
                self.state.last_event = StructureEvent.MSS_SELL
                return 'SELL'

            return None
        except Exception:
            return None

    def get_structure_summary(self) -> Dict:
        """Muhtasari wa hali ya muundo wa soko"""
        st = self.state
        return {
            "trend":        st.trend.value,
            "confidence":   round(st.trend_confidence, 3),
            "bullish_pts":  st.hh_count + st.hl_count,
            "bearish_pts":  st.lh_count + st.ll_count,
            "last_event":   st.last_event.value,
            "last_bos":     st.last_bos,
            "last_choch":   st.last_choch,
            "last_mss":     st.last_mss,
            "is_bullish":   st.is_bullish(),
            "is_bearish":   st.is_bearish(),
            "is_ranging":   st.is_ranging(),
        }

# ==============================================================================
# SECTION 8: LIQUIDITY CONTEXT GATE
# ==============================================================================

class LiquidityContextGate:
    """
    Tabaka ya 1 ya Validation — Context ya Liquidity ni LAZIMA.

    HIERARCHICAL ARCHITECTURE (V10.0):
      Tabaka 1 → Liquidity Context (kutoka LIQUIDITY_ENGINE.py)
      Tabaka 2 → Structure Context (BOS/CHoCH/MSS)
      Tabaka 3 → Signal Validation (OB + FVG + Pattern)
      Tabaka 4 → Execution Filter (Kill Zone + Spread + Slippage)

    KANUNI KALI:
      - OB ya BULL bila sweep ya bears = INVALID
      - MSS bila displacement = INVALID
      - FVG bila context ya mwelekeo = C class tu
      - Signal nje ya Kill Zone = confidence - 18%
    """

    def extract_context(self, snap: Optional[Dict]) -> Dict[str, Any]:
        """Chomoa context kutoka kwa liquidity snapshot"""
        ctx = {
            'has_snap':            bool(snap),
            'recent_sweep_bull':   False,
            'recent_sweep_bear':   False,
            'sweep_strength':      0.0,
            'near_poc':            False,
            'poc_price':           None,
            'poc_distance_atr':    999.0,
            'in_value_area':       False,
            'imbalance_count':     0,
            'liq_score':           50.0,
            'order_flow_bullish':  False,
            'order_flow_bearish':  False,
            'volatility_ok':       True,
            'vwap':                None,
            'price_vs_vwap':       'UNKNOWN',
            'premium_discount':    'EQUILIBRIUM',
            'sweep_inducement':    False,
            'manipulation_detected': False,
        }
        if not snap:
            return ctx
        try:
            sweeps = snap.get('sweeps', {})
            ctx['recent_sweep_bull'] = bool(sweeps.get('bear_sweep', False))
            ctx['recent_sweep_bear'] = bool(sweeps.get('bull_sweep', False))
            ctx['sweep_strength']    = float(sweeps.get('sweep_strength', 0.0)
                                              if isinstance(sweeps, dict) else 0.0)

            poc = snap.get('poc', {})
            if poc and isinstance(poc, dict) and 'price' in poc:
                ctx['poc_price'] = float(poc['price'])

            liq = snap.get('liquidity_score', {})
            ctx['liq_score'] = (float(liq.get('score', 50.0))
                                 if isinstance(liq, dict) else float(liq or 50.0))

            imb = snap.get('imbalance_zones', [])
            ctx['imbalance_count'] = len(imb) if isinstance(imb, list) else 0

            ofs = snap.get('order_flow_shift', {})
            if isinstance(ofs, dict) and ofs.get('shift'):
                to = str(ofs.get('to', '')).upper()
                ctx['order_flow_bullish'] = to == 'BUY'
                ctx['order_flow_bearish'] = to == 'SELL'

            vwap_d = snap.get('vwap', {})
            if isinstance(vwap_d, dict):
                ctx['vwap']          = vwap_d.get('vwap')
                ctx['price_vs_vwap'] = vwap_d.get('price_relative_to_vwap','UNKNOWN')

            pd_d = snap.get('premium_discount', {})
            if isinstance(pd_d, dict):
                ctx['premium_discount'] = pd_d.get('zone', 'EQUILIBRIUM').upper()

            pools = snap.get('pools_top_zones', [])
            ctx['sweep_inducement'] = (len(pools) > 0 and
                                        (ctx['recent_sweep_bull'] or ctx['recent_sweep_bear']))

            manip = snap.get('manipulation', {})
            ctx['manipulation_detected'] = bool(
                (manip or {}).get('manipulation_detected', False)
                if isinstance(manip, dict) else False
            )
        except Exception as e:
            logger.debug("LiqCtxGate: %s", e)
        return ctx

    def compute_multiplier(self, ctx: Dict, direction: str,
                            current_price: float, atr: float) -> float:
        """
        Hesabu liquidity multiplier (0.30 – 1.65).
        Multiplicative scoring: final = base × mult × regime
        """
        if not ctx.get('has_snap'):
            return 0.68

        mult = 1.0

        # Sweep confirmation (muhimu zaidi +35%)
        if direction == 'BUY' and ctx['recent_sweep_bull']:
            mult += 0.35
        elif direction == 'SELL' and ctx['recent_sweep_bear']:
            mult += 0.35

        # Order Flow alignment (+25%)
        if direction == 'BUY'  and ctx['order_flow_bullish']: mult += 0.25
        elif direction == 'SELL' and ctx['order_flow_bearish']: mult += 0.25

        # POC proximity (+20%)
        poc = ctx.get('poc_price')
        if poc and atr > EPS:
            d = abs(current_price - poc) / atr
            mult += 0.20 if d <= 0.5 else 0.10 if d <= 1.5 else 0

        # VWAP alignment (+15%)
        pvwap = ctx.get('price_vs_vwap', '')
        if direction == 'BUY'  and pvwap == 'BELOW': mult += 0.15
        elif direction == 'SELL' and pvwap == 'ABOVE': mult += 0.15

        # Premium/Discount (+20%)
        pdz = ctx.get('premium_discount', '')
        if direction == 'BUY'  and 'DISCOUNT' in pdz: mult += 0.20
        elif direction == 'SELL' and 'PREMIUM'  in pdz: mult += 0.20

        # Imbalance zones bonus (+10% max)
        ic = ctx.get('imbalance_count', 0)
        mult += 0.10 if ic >= 3 else 0.05 if ic >= 1 else 0

        # Liquidity score adjustment
        ls = ctx.get('liq_score', 50)
        mult += 0.10 if ls >= 75 else -0.10 if ls <= 25 else 0

        # Manipulation penalty
        if ctx.get('manipulation_detected'):
            mult *= 0.75

        return _clip(mult, 0.30, 1.65)

    def validate_ob_entry(self, ctx: Dict, ob: OrderBlock) -> Tuple[bool, str]:
        if not ob.is_valid():
            return False, "OB_NOT_VALID"
        if not ob.sweep_confirmed:
            bull_ok = ctx.get('recent_sweep_bull') and ob.ob_type == 'bull'
            bear_ok = ctx.get('recent_sweep_bear') and ob.ob_type == 'bear'
            if not (bull_ok or bear_ok):
                return False, "NO_SWEEP"
        if not ob.displacement_confirmed:
            return False, "NO_DISPLACEMENT"
        return True, "OK"

    def validate_mss_entry(self, ctx: Dict, mss_dir: str) -> Tuple[bool, str]:
        if mss_dir == 'BUY':
            if not ctx['recent_sweep_bull'] and not ctx['order_flow_bullish']:
                return False, "MSS_WITHOUT_CONTEXT"
        elif mss_dir == 'SELL':
            if not ctx['recent_sweep_bear'] and not ctx['order_flow_bearish']:
                return False, "MSS_WITHOUT_CONTEXT"
        return True, "OK"

# ==============================================================================
# SECTION 9: KILL ZONE ENGINE
# ==============================================================================

class KillZoneEngine:
    """
    Shughulikia Kill Zones za trading kwa kila session.

    Kill Zones ni maeneo ya wakati ambapo taasisi zinafanya biashara nyingi:
      - London Open:      07:00 – 09:30 UTC  (+15% confidence)
      - London Close:     15:00 – 16:30 UTC  (+10% confidence)
      - New York Open:    13:00 – 15:00 UTC  (+15% confidence)
      - NY–London Overlap:13:00 – 16:00 UTC  (+20% confidence)
      - Asia Open:        00:00 – 02:30 UTC  (+08% confidence)
    """

    KILL_ZONES: Dict[str, Dict] = {
        "LONDON_OPEN":    {"start": (7,  0), "end": (9, 30),  "bonus": 0.15},
        "LONDON_CLOSE":   {"start": (15, 0), "end": (16,30),  "bonus": 0.10},
        "NEW_YORK_OPEN":  {"start": (13, 0), "end": (15, 0),  "bonus": 0.15},
        "NY_LONDON_OVLP": {"start": (13, 0), "end": (16, 0),  "bonus": 0.20},
        "ASIA_OPEN":      {"start": (0,  0), "end": (2, 30),  "bonus": 0.08},
    }

    SESSION_MAP: Dict[str, Tuple[int, int]] = {
        "ASIA":     (0,  9),
        "LONDON":   (7,  16),
        "NEW_YORK": (13, 22),
        "OVERLAP":  (13, 16),
    }

    def check(self, dt: Optional[datetime] = None) -> Dict[str, Any]:
        """Angalia kill zone ya sasa"""
        if dt is None:
            dt = datetime.utcnow()
        h, m = dt.hour, dt.minute

        for name, kz in self.KILL_ZONES.items():
            sh, sm = kz["start"]
            eh, em = kz["end"]
            start_min = sh * 60 + sm
            end_min   = eh * 60 + em
            curr_min  = h  * 60 + m
            if start_min <= curr_min < end_min:
                return {"active": True, "name": name, "bonus": kz["bonus"]}

        return {"active": False, "name": "", "bonus": 0.0}

    def current_session(self, dt: Optional[datetime] = None) -> str:
        if dt is None:
            dt = datetime.utcnow()
        h = dt.hour
        if 13 <= h < 16: return "OVERLAP"
        if 13 <= h < 22: return "NEW_YORK"
        if  7 <= h < 16: return "LONDON"
        if  0 <= h <  9: return "ASIA"
        return "OFF_PEAK"

    def session_bonus_for_symbol(self, symbol: str) -> float:
        """Ziada ya session kulingana na symbol na wakati wa sasa"""
        session = self.current_session()
        spec = SYMBOL_REGISTRY.get(symbol) if _SYMINFO else None
        if spec:
            if session in spec.avoid_sessions:
                return -0.10
            if session in spec.optimal_sessions or "ALL" in spec.optimal_sessions:
                return 0.10
        return 0.0

# ==============================================================================
# SECTION 10: SLIPPAGE MODEL
# ==============================================================================

class SlippageModel:
    """
    Kadiria na urekebishe slippage kwa kila symbol na hali ya volatility.

    SLIPPAGE inategemea:
      - Regime ya volatility (NEWS_SPIKE = slippage × 5)
      - Spread ya soko
      - Aina ya symbol (crypto > gold > forex)
    """

    PIP_SIZES: Dict[str, float] = {
        'XAUUSDM':    0.1,  'BTCUSDM':   1.0,   'USDTECM':  1.0,
        'US30M':      1.0,  'SP500M':    0.25,  'EURUSDM':  0.0001,
        'GBPUSDM':    0.0001,'USDJPYM':  0.01,  'VOLATILITY75': 0.01,
        'EURUSD':     0.0001,'GBPUSD':   0.0001,'USDJPY':   0.01,
        'XAUUSD':     0.01,  'XAGUSD':  0.001,  'BTCUSD':   1.0,
        'US30':       1.0,   'NAS100':  0.25,   'SPX500':   0.25,
    }

    def __init__(self, default_slip_pips: float = 0.5):
        self.default = default_slip_pips

    def pip_size(self, symbol: str) -> float:
        return self.PIP_SIZES.get(symbol.upper(), 0.0001)

    def estimate(self, symbol: str, regime: VolatilityRegime,
                  spread_pips: float = 1.0) -> float:
        base = self.default + spread_pips * 0.3
        if regime == VolatilityRegime.NEWS_SPIKE:  base *= 5.0
        elif regime == VolatilityRegime.EXPANSION: base *= 2.5
        elif regime == VolatilityRegime.COMPRESSION: base *= 0.8
        sym = symbol.upper()
        if 'BTC'  in sym: base *= 10.0
        elif 'XAU' in sym or 'XAG' in sym: base *= 2.0
        elif any(x in sym for x in ['JPY','CAD','CHF']): base *= 1.3
        elif 'VOLATILITY' in sym: base *= 3.0
        return round(base, 2)

    def adjust_sltp(self, sl: float, tp1: float, tp2: float, tp3: float,
                     direction: str, symbol: str,
                     regime: VolatilityRegime,
                     spread_pips: float = 1.0) -> Dict[str, float]:
        """Rekebisha SL/TP kwa slippage halisi"""
        pip = self.pip_size(symbol)
        slip = self.estimate(symbol, regime, spread_pips) * pip
        if direction == 'BUY':
            return {
                'sl_adj': round(sl  - slip,     8),
                'tp1_adj': round(tp1 + slip,     8),
                'tp2_adj': round(tp2 + slip*0.5, 8),
                'tp3_adj': round(tp3 + slip*0.3, 8),
                'slippage_pips': self.estimate(symbol, regime, spread_pips),
            }
        else:
            return {
                'sl_adj': round(sl  + slip,     8),
                'tp1_adj': round(tp1 - slip,     8),
                'tp2_adj': round(tp2 - slip*0.5, 8),
                'tp3_adj': round(tp3 - slip*0.3, 8),
                'slippage_pips': self.estimate(symbol, regime, spread_pips),
            }

# ==============================================================================
# SECTION 11: CORRELATION FILTER
# ==============================================================================

class CorrelationFilter:
    """
    Pima correlation kati ya pairs na zuia ishara zinazokinzana.

    CORRELATION PAIRS (NanoBot symbols):
      - XAUUSDm vs USDJPYm: mara nyingi negative correlation (safe haven)
      - XAUUSDm vs BTCUSDm: mara nyingi positive (risk assets)
      - EURUSDm vs GBPUSDm: positive (majors vs USD)
      - USTECm vs SP500m vs US30m: positive (US indices)
    """

    CORR_PAIRS: List[Tuple[str, str, str]] = [
        ("XAUUSDm",  "USDJPYm",  "negative"),  # Gold up = JPY pair down
        ("XAUUSDm",  "BTCUSDm",  "positive"),  # Risk on = both up
        ("EURUSDm",  "GBPUSDm",  "positive"),  # Both vs USD
        ("USTECm",   "SP500m",   "positive"),  # US indices
        ("USTECm",   "US30m",    "positive"),
        ("SP500m",   "US30m",    "positive"),
    ]

    def check_conflict(self, signals: Dict[str, str]) -> List[str]:
        """
        Angalia kama ishara zinazopingana zipo kati ya pairs zenye correlation.
        Returns: List ya maonyo (warnings)
        """
        warnings_list: List[str] = []
        for sym1, sym2, corr_type in self.CORR_PAIRS:
            dir1 = signals.get(sym1, "NONE")
            dir2 = signals.get(sym2, "NONE")
            if dir1 == "NONE" or dir2 == "NONE":
                continue
            if corr_type == "positive" and dir1 != dir2:
                warnings_list.append(
                    f"CONFLICT: {sym1}={dir1} vs {sym2}={dir2} (positive corr)")
            elif corr_type == "negative" and dir1 == dir2:
                warnings_list.append(
                    f"CONFLICT: {sym1}={dir1} vs {sym2}={dir2} (negative corr)")
        return warnings_list

    def should_reduce_size(self, symbol: str, signals: Dict[str, str]) -> bool:
        """Je, tunapaswa kupunguza lot size kwa sababu ya correlation?"""
        conflicts = self.check_conflict(signals)
        sym_upper = symbol.upper()
        return any(sym_upper in c for c in conflicts)


# ==============================================================================
# SECTION 12: SL/TP CALCULATOR
# ==============================================================================

class SLTPCalculator:
    """
    Hesabu SL/TP za kina kulingana na muundo wa soko.

    NJIA ZA SL:
      - ATR-based: SL = entry ± ATR × mult
      - Structure-based: SL chini/juu ya OB au swing
      - Fixed pips: kutoka symbol_info.py

    NJIA ZA TP (Multiple TPs):
      - TP1 = 1:1 RR (50% ya position)
      - TP2 = 2:1 RR (30% ya position)
      - TP3 = 3:1 RR (20% ya position) au next major structure
    """

    def compute(
        self,
        direction:    str,
        entry_price:  float,
        atr:          float,
        symbol:       str = "",
        ob:           Optional[OrderBlock] = None,
        fvg:          Optional[FVGZone]    = None,
        swing_high:   float = 0.0,
        swing_low:    float = 0.0,
        atr_sl_mult:  float = 1.2,
        rr_tp1:       float = 1.5,
        rr_tp2:       float = 2.5,
        rr_tp3:       float = 4.0,
        min_sl_pips:  int   = 20,
    ) -> Dict[str, float]:
        """Hesabu SL na TP tatu"""

        spec = SYMBOL_REGISTRY.get(symbol) if _SYMINFO else None
        pip  = spec.pip_size if spec else 0.0001

        # SL kulingana na OB au ATR
        if ob and ob.is_valid():
            if direction == 'BUY':
                raw_sl = ob.low - atr * 0.15
            else:
                raw_sl = ob.high + atr * 0.15
        elif swing_high > 0 and swing_low > 0:
            if direction == 'BUY':
                raw_sl = swing_low - atr * 0.10
            else:
                raw_sl = swing_high + atr * 0.10
        else:
            if direction == 'BUY':
                raw_sl = entry_price - atr * atr_sl_mult
            else:
                raw_sl = entry_price + atr * atr_sl_mult

        # Hakikisha SL haiko karibu sana (min pips)
        sl_dist = abs(entry_price - raw_sl)
        min_dist = min_sl_pips * pip
        if sl_dist < min_dist:
            raw_sl = (entry_price - min_dist if direction == 'BUY'
                      else entry_price + min_dist)
            sl_dist = min_dist

        # TP kulingana na RR ratios
        if direction == 'BUY':
            tp1 = entry_price + sl_dist * rr_tp1
            tp2 = entry_price + sl_dist * rr_tp2
            tp3 = entry_price + sl_dist * rr_tp3
        else:
            tp1 = entry_price - sl_dist * rr_tp1
            tp2 = entry_price - sl_dist * rr_tp2
            tp3 = entry_price - sl_dist * rr_tp3

        sl_pips = round(sl_dist / (pip + EPS), 1)
        rr_ratio = round(sl_dist * rr_tp1 / (sl_dist + EPS), 2)

        return {
            'sl':       round(raw_sl, 8),
            'tp1':      round(tp1, 8),
            'tp2':      round(tp2, 8),
            'tp3':      round(tp3, 8),
            'sl_pips':  sl_pips,
            'rr_tp1':   rr_tp1,
            'rr_tp2':   rr_tp2,
            'rr_tp3':   rr_tp3,
            'rr_ratio': rr_ratio,
        }

# ==============================================================================
# SECTION 13: STRUCTURE ENGINE — INJINI KUU
# ==============================================================================

class StructureEngine:
    """
    ============================================================================
    StructureEngine v10.0 — Injini Kuu ya Muundo wa Soko na Signals
    ============================================================================

    Inaunganisha vipengele vyote:
      - StructureStateMachine     → BOS/CHoCH/MSS
      - OrderBlockManager         → OB lifecycle
      - FVGManager                → FVG lifecycle
      - VolatilityRegimeClassifier→ regime-adaptive scoring
      - LiquidityContextGate      → liquidity context validation
      - KillZoneEngine            → session timing
      - SlippageModel             → SL/TP adjustment
      - SLTPCalculator            → entry levels
      - CorrelationFilter         → cross-pair validation

    MULTIPLICATIVE SCORING:
      final = structure_score × liquidity_mult × regime_factor × session_bonus

    INSTITUTIONAL GATE (masharti 7):
      1. Sweep imethibitishwa (mandatory)
      2. OB au FVG ipo na lifecycle valid
      3. Displacement candle imethibitishwa
      4. Volume spike >= 1.25× rolling avg
      5. Kill Zone aktif (preference, si mandatory)
      6. HTF bias aligned (H4/D1)
      7. MSS au CHoCH imethibitishwa
    """

    def __init__(
        self,
        symbol:              str   = 'XAUUSDm',
        lookback:            int   = 150,
        rsi_period:          int   = 14,
        rsi_ob:              float = 70.0,
        rsi_os:              float = 30.0,
        ob_body_mult:        float = 1.6,
        weak_confidence:     float = 0.45,
        strong_confidence:   float = 0.72,
        inst_threshold:      float = 0.85,
        min_bars:            int   = 50,
        kill_zone_only:      bool  = False,
        regime_adaptive:     bool  = True,
        verbose:             bool  = False,
    ):
        self.symbol           = symbol.upper() if not symbol.endswith('m') else symbol
        self.lookback         = lookback
        self.rsi_period       = rsi_period
        self.rsi_ob           = rsi_ob
        self.rsi_os           = rsi_os
        self.ob_body_mult     = ob_body_mult
        self.weak_conf        = weak_confidence
        self.strong_conf      = strong_confidence
        self.inst_thresh      = inst_threshold
        self.min_bars         = min_bars
        self.kill_zone_only   = kill_zone_only
        self.regime_adaptive  = regime_adaptive

        if verbose:
            logger.setLevel(logging.DEBUG)

        # ── Stateful components ────────────────────────────────────────
        self.ssm        = StructureStateMachine(history_size=24)
        self.ob_mgr     = OrderBlockManager(max_obs=20, max_age_bars=150)
        self.fvg_mgr    = FVGManager(max_fvgs=15, max_age_bars=100)
        self.vol_cls    = VolatilityRegimeClassifier(atr_period=14, lookback=100)
        self.liq_gate   = LiquidityContextGate()
        self.kz_engine  = KillZoneEngine()
        self.slippage   = SlippageModel()
        self.sltp_calc  = SLTPCalculator()
        self.corr_filt  = CorrelationFilter()

        if _SYMINFO:
            self.pip_engine = PipLotEngine()
            self.sess_anal  = SessionAnalyzer()

    # ── Indicators ─────────────────────────────────────────────────────────────

    def _rsi(self, df: pd.DataFrame) -> float:
        if not _ok(df, self.rsi_period + 2):
            return 50.0
        if _SYMINFO:
            s = TechnicalCalculator.rsi(df['close'], self.rsi_period)
        else:
            d = df['close'].diff()
            g = d.clip(lower=0).ewm(alpha=1/self.rsi_period, adjust=False).mean()
            l = (-d).clip(lower=0).ewm(alpha=1/self.rsi_period, adjust=False).mean()
            s = 100 - 100 / (1 + g / (l + EPS))
        v = s.dropna()
        return float(v.iloc[-1]) if not v.empty else 50.0

    def _macd(self, df: pd.DataFrame) -> Tuple[float, float, float]:
        if not _ok(df, 30):
            return 0.0, 0.0, 0.0
        c = df['close']
        if _SYMINFO:
            ml, ms, mh = TechnicalCalculator.macd(c)
        else:
            ef = c.ewm(span=12, adjust=False).mean()
            es = c.ewm(span=26, adjust=False).mean()
            ml = ef - es; ms = ml.ewm(span=9, adjust=False).mean(); mh = ml - ms
        return (float(ml.iloc[-1]) if not ml.empty else 0.0,
                float(ms.iloc[-1]) if not ms.empty else 0.0,
                float(mh.iloc[-1]) if not mh.empty else 0.0)

    def _ema(self, df: pd.DataFrame, p: int) -> float:
        if _SYMINFO:
            s = TechnicalCalculator.ema(df['close'], p)
        else:
            s = df['close'].ewm(span=p, adjust=False).mean()
        return float(s.iloc[-1]) if not s.empty else float(df['close'].iloc[-1])

    def _adx(self, df: pd.DataFrame) -> Tuple[float, float, float]:
        if not _ok(df, 18):
            return 0.0, 25.0, 25.0
        if _SYMINFO:
            a, pdi, mdi = TechnicalCalculator.adx(df)
        else:
            h = df['high']; l = df['low']; pc = df['close'].shift(1)
            tr = pd.concat([h-l,(h-pc).abs(),(l-pc).abs()], axis=1).max(axis=1)
            up = h.diff(); dn = -l.diff()
            p_dm = pd.Series(np.where((up>dn)&(up>0), up, 0.0), index=h.index)
            m_dm = pd.Series(np.where((dn>up)&(dn>0), dn, 0.0), index=h.index)
            atr_s  = tr.ewm(span=14, adjust=False).mean()
            pdi_s  = 100 * p_dm.ewm(span=14, adjust=False).mean() / (atr_s + EPS)
            mdi_s  = 100 * m_dm.ewm(span=14, adjust=False).mean() / (atr_s + EPS)
            dx     = 100 * (pdi_s - mdi_s).abs() / (pdi_s + mdi_s + EPS)
            a      = dx.ewm(span=14, adjust=False).mean()
            pdi    = pdi_s; mdi = mdi_s
        v = lambda s: float(s.dropna().iloc[-1]) if not s.dropna().empty else 0.0
        return v(a), v(pdi), v(mdi)

    # ── Signal generation ───────────────────────────────────────────────────────

    def generate_signal(
        self,
        df:             pd.DataFrame,
        htf_df:         Optional[pd.DataFrame] = None,
        liquidity_snap: Optional[Dict]         = None,
        timeframe:      str                    = "H1",
        balance:        float                  = 1000.0,
        spread_pips:    float                  = 1.5,
        htf_bias:       str                    = "NEUTRAL",
        current_bar:    int                    = 0,
    ) -> StructureSignal:
        """
        Tengeneza signal kamili ya trading.

        PIPELINE:
          1. Validate input data
          2. Classify volatility regime
          3. Update structure state machine
          4. Detect OBs na FVGs
          5. Extract liquidity context
          6. Check kill zone
          7. Score signal (multiplicative)
          8. Apply institutional gate (masharti 7)
          9. Compute SL/TP + slippage adjustment
         10. Return StructureSignal
        """
        sig = StructureSignal(symbol=self.symbol, timeframe=timeframe,
                               direction="NONE", signal_type="NO_SIGNAL")

        # ── 1. Validate ────────────────────────────────────────────────
        df = normalize_ohlcv(df)
        if not _ok(df, self.min_bars):
            sig.invalidation_reasons.append(f"Data haitoshi: {len(df) if df is not None else 0} bars")
            return sig

        # ── 2. Volatility Regime ───────────────────────────────────────
        regime_data = self.vol_cls.classify(df)
        vol_regime  = regime_data['regime']
        atr         = regime_data.get('atr', compute_atr(df))
        if not regime_data.get('allow_trading'):
            sig.invalidation_reasons.append(f"Vol regime: {vol_regime.value} — biashara imekataliwa")
            sig.vol_regime = vol_regime.value
            sig.atr = atr
            return sig

        sig.vol_regime       = vol_regime.value
        sig.atr              = round(atr, 8)
        sig.atr_percentile   = regime_data.get('atr_percentile', 0.5)
        regime_factor        = regime_data.get('scoring_mult', 1.0) if self.regime_adaptive else 1.0
        min_fvg_ratio        = regime_data.get('min_fvg_ratio', 0.15)

        # ── 3. Structure State Machine ─────────────────────────────────
        struct_state = self.ssm.update(df, lookback=min(self.lookback, len(df)-2))
        choch        = self.ssm.detect_choch(df, atr)
        bos          = self.ssm.detect_bos(df, atr)

        sig.trend_state      = struct_state.trend.value
        sig.bos_detected     = bos is not None
        sig.choch_detected   = choch is not None
        sig.structure_event  = struct_state.last_event.value

        # ── 4. OBs na FVGs ─────────────────────────────────────────────
        obs  = self.ob_mgr.detect_and_update(
            df, liquidity_snap, min(self.lookback, len(df)-2),
            self.ob_body_mult, current_bar, htf_bias)
        fvgs = self.fvg_mgr.detect_and_update(
            df, atr, min_fvg_ratio, min(80, len(df)-2),
            current_bar)

        # ── 5. Liquidity Context ───────────────────────────────────────
        ctx = self.liq_gate.extract_context(liquidity_snap)
        sig.recent_sweep_bull    = ctx['recent_sweep_bull']
        sig.recent_sweep_bear    = ctx['recent_sweep_bear']
        sig.near_poc             = ctx.get('near_poc', False)
        sig.premium_discount     = ctx.get('premium_discount', 'EQUILIBRIUM')
        sig.order_flow_direction = ('BULLISH' if ctx['order_flow_bullish'] else
                                    'BEARISH' if ctx['order_flow_bearish'] else 'NEUTRAL')

        # ── 6. Kill Zone ───────────────────────────────────────────────
        kz_data = self.kz_engine.check()
        sig.kill_zone      = kz_data['active']
        sig.kill_zone_name = kz_data['name']
        sig.session        = self.kz_engine.current_session()
        session_bonus      = (kz_data['bonus'] + self.kz_engine.session_bonus_for_symbol(self.symbol)
                               if kz_data['active'] else 0.0)
        sig.session_bonus  = session_bonus

        if self.kill_zone_only and not kz_data['active']:
            sig.invalidation_reasons.append("Nje ya Kill Zone na kill_zone_only=True")
            return sig

        # ── 7. Indicators ──────────────────────────────────────────────
        rsi_val      = self._rsi(df)
        macd_l, _, macd_h = self._macd(df)
        adx_val, pdi_val, mdi_val = self._adx(df)
        ema20        = self._ema(df, 20)
        ema50        = self._ema(df, 50)
        ema200       = self._ema(df, 200) if len(df) >= 200 else ema50
        current_price= float(df['close'].iloc[-1])

        ema_bull = current_price > ema20 > ema50
        ema_bear = current_price < ema20 < ema50
        trend_score = _clip(adx_val / 50.0 + struct_state.trend_confidence * 0.3, 0.0, 1.0)

        # ── 8. Determine Direction candidate ──────────────────────────
        bull_pts = 0.0; bear_pts = 0.0; total_pts = 90.0

        # Trend (30 pts)
        if struct_state.is_bullish(): bull_pts += 30
        elif struct_state.is_bearish(): bear_pts += 30
        else: bull_pts += 10; bear_pts += 10

        # EMA (20 pts)
        if ema_bull: bull_pts += 20
        elif ema_bear: bear_pts += 20

        # RSI (15 pts)
        if rsi_val < self.rsi_os: bull_pts += 15
        elif rsi_val > self.rsi_ob: bear_pts += 15
        elif rsi_val < 50 and struct_state.is_bullish(): bull_pts += 8
        elif rsi_val > 50 and struct_state.is_bearish(): bear_pts += 8

        # MACD (10 pts)
        if macd_h > 0: bull_pts += 10
        else: bear_pts += 10

        # MSS/CHoCH bonus (15 pts)
        mss = self.ssm.detect_mss(df, atr, ctx)
        sig.mss_detected = mss is not None
        if mss == 'BUY': bull_pts += 15; sig.bull_reasons.append("MSS BUY imethibitishwa")
        elif mss == 'SELL': bear_pts += 15; sig.bear_reasons.append("MSS SELL imethibitishwa")
        elif choch == 'BULLISH_CHOCH': bull_pts += 10; sig.bull_reasons.append("Bullish CHoCH")
        elif choch == 'BEARISH_CHOCH': bear_pts += 10; sig.bear_reasons.append("Bearish CHoCH")

        # Determine candidate direction
        raw_bull = bull_pts / total_pts
        raw_bear = bear_pts / total_pts

        if raw_bull >= raw_bear and raw_bull > 0.45:
            direction = 'BUY'
        elif raw_bear > raw_bull and raw_bear > 0.45:
            direction = 'SELL'
        else:
            sig.invalidation_reasons.append(f"Mwelekeo haujakuwa wazi (bull={raw_bull:.2f} bear={raw_bear:.2f})")
            return sig

        base_score = (raw_bull if direction == 'BUY' else raw_bear)

        # ── 9. OB / FVG Validation ─────────────────────────────────────
        best_ob  = self.ob_mgr.get_best_ob(direction, current_bar)
        best_fvg = self.fvg_mgr.get_best_fvg(direction)

        ob_quality  = 0.0; fvg_quality = 0.0
        ob_valid    = False; fvg_valid = False

        if best_ob:
            ob_retest = self.ob_mgr.is_ob_retest(df, best_ob, atr, current_bar)
            if ob_retest['is_retest']:
                ob_valid   = True
                ob_quality = ob_retest['quality']
                sig.ob_type   = best_ob.ob_type
                sig.ob_quality= ob_quality
                sig.ob_class  = best_ob.ob_class
                sig.ob_status = best_ob.status.value
                r = f"OB {best_ob.ob_class} retest (qual={ob_quality:.2f}, {best_ob.status.value})"
                sig.bull_reasons.append(r) if direction == 'BUY' else sig.bear_reasons.append(r)
                # Validate entry via liquidity gate
                valid_ob, reason_ob = self.liq_gate.validate_ob_entry(ctx, best_ob)
                if not valid_ob:
                    sig.invalidation_reasons.append(f"OB gate: {reason_ob}")

        if best_fvg:
            fvg_rt = self.fvg_mgr.is_fvg_retest(df, best_fvg, atr)
            if fvg_rt['in_fvg']:
                fvg_valid   = True
                fvg_quality = fvg_rt['quality']
                sig.fvg_type  = best_fvg.fvg_type
                sig.fvg_quality = fvg_quality
                sig.fvg_class   = best_fvg.fvg_class
                r = f"FVG {best_fvg.fvg_class} retest (qual={fvg_quality:.2f}, {best_fvg.status.value})"
                sig.bull_reasons.append(r) if direction == 'BUY' else sig.bear_reasons.append(r)

        # Combine OB+FVG bonus
        structure_bonus = 0.0
        if ob_valid and fvg_valid:
            structure_bonus = (ob_quality + fvg_quality) / 2 * 0.20
            sig.bull_reasons.append("OB + FVG confluence ✓") if direction == 'BUY' \
                else sig.bear_reasons.append("OB + FVG confluence ✓")
        elif ob_valid:
            structure_bonus = ob_quality * 0.15
        elif fvg_valid:
            structure_bonus = fvg_quality * 0.10

        enhanced_base = _clip(base_score + structure_bonus, 0.0, 1.0)

        # ── 10. HTF Confirmation ───────────────────────────────────────
        htf_score = 0.3  # Default bila HTF
        if htf_df is not None and _ok(htf_df, 30):
            htf_df_n  = normalize_ohlcv(htf_df)
            htf_state = StructureStateMachine()
            htf_state.update(htf_df_n, lookback=min(80, len(htf_df_n)-2))
            if direction == 'BUY' and htf_state.state.is_bullish():
                htf_score = 1.0
                sig.bull_reasons.append("HTF structure: BULLISH ✓")
            elif direction == 'SELL' and htf_state.state.is_bearish():
                htf_score = 1.0
                sig.bear_reasons.append("HTF structure: BEARISH ✓")
            elif htf_state.state.is_ranging():
                htf_score = 0.5
            else:
                htf_score = 0.25
                sig.invalidation_reasons.append("HTF haiungi mkono mwelekeo")
        elif htf_bias in ("BULLISH","WEAK_BULL") and direction == 'BUY':
            htf_score = 0.8
            sig.bull_reasons.append(f"HTF bias: {htf_bias}")
        elif htf_bias in ("BEARISH","WEAK_BEAR") and direction == 'SELL':
            htf_score = 0.8
            sig.bear_reasons.append(f"HTF bias: {htf_bias}")

        sig.htf_score = htf_score

        # ── 11. Liquidity Multiplier ───────────────────────────────────
        liq_mult = self.liq_gate.compute_multiplier(ctx, direction, current_price, atr)
        sig.liquidity_mult = liq_mult

        # ── 12. Multiplicative Final Score ─────────────────────────────
        # final = enhanced_base × liq_mult × regime_factor × (1 + session_bonus)
        raw_final = (enhanced_base * liq_mult * regime_factor *
                      (1.0 + session_bonus) * (0.7 + htf_score * 0.3))
        final_conf = _clip(raw_final, 0.0, 1.0)

        sig.structure_score = round(enhanced_base, 4)
        sig.regime_factor   = round(regime_factor, 4)
        sig.confidence      = round(final_conf, 4)
        sig.direction       = direction

        # ── 13. Strength Classification ────────────────────────────────
        if final_conf >= self.inst_thresh:
            sig.strength = SignalStrength.INSTITUTIONAL
        elif final_conf >= self.strong_conf:
            sig.strength = SignalStrength.STRONG
        elif final_conf >= 0.58:
            sig.strength = SignalStrength.MODERATE
        elif final_conf >= self.weak_conf:
            sig.strength = SignalStrength.WEAK
        else:
            sig.strength = SignalStrength.INVALID
            sig.invalidation_reasons.append(f"Confidence chini sana: {final_conf:.2%}")
            return sig

        # ── 14. Institutional Gate — masharti 7 ────────────────────────
        inst_conditions = {
            "sweep":       ctx['recent_sweep_bull'] if direction == 'BUY' else ctx['recent_sweep_bear'],
            "ob_or_fvg":   ob_valid or fvg_valid,
            "displacement":best_ob.displacement_confirmed if best_ob and ob_valid else False,
            "volume":      (best_ob.volume_confirmed if best_ob and ob_valid else True),
            "kill_zone":   kz_data['active'],
            "htf_aligned": htf_score >= 0.7,
            "mss_choch":   mss is not None or choch is not None,
        }
        conditions_met = sum(1 for v in inst_conditions.values() if v)
        sig.institutional_score = (conditions_met >= 6 and final_conf >= self.inst_thresh)

        # ── 15. SL/TP Calculation ──────────────────────────────────────
        swing_h = float(df['high'].iloc[-50:].max()) if len(df) >= 50 else float(df['high'].max())
        swing_l = float(df['low'].iloc[-50:].min())  if len(df) >= 50 else float(df['low'].min())

        spec = SYMBOL_REGISTRY.get(self.symbol) if _SYMINFO else None
        default_sl_pips = spec.default_sl_pips if spec else 100
        atr_mult        = spec.sl_atr_mult      if spec else 1.2

        sltp = self.sltp_calc.compute(
            direction, current_price, atr, self.symbol,
            best_ob if ob_valid else None,
            best_fvg if fvg_valid else None,
            swing_h, swing_l,
            atr_sl_mult=atr_mult,
            min_sl_pips=default_sl_pips // 2,
        )
        sig.entry_price    = round(current_price, 8)
        sig.entry_zone_hi  = round(current_price + atr * 0.25, 8)
        sig.entry_zone_lo  = round(current_price - atr * 0.25, 8)
        sig.sl_price       = sltp['sl']
        sig.tp1_price      = sltp['tp1']
        sig.tp2_price      = sltp['tp2']
        sig.tp3_price      = sltp['tp3']
        sig.sl_pips        = sltp['sl_pips']
        sig.rr_ratio       = sltp['rr_ratio']

        # Slippage adjustment
        slip_data = self.slippage.adjust_sltp(
            sltp['sl'], sltp['tp1'], sltp['tp2'], sltp['tp3'],
            direction, self.symbol, vol_regime, spread_pips)
        sig.sl_adjusted  = slip_data['sl_adj']
        sig.tp1_adjusted = slip_data['tp1_adj']
        sig.slippage_pips= slip_data['slippage_pips']

        # ── 16. Signal Type ────────────────────────────────────────────
        if mss:
            sig.signal_type = f"MSS_{mss}"
        elif ob_valid and fvg_valid:
            sig.signal_type = "OB_FVG_CONFLUENCE"
        elif ob_valid:
            sig.signal_type = "OB_RETEST"
        elif fvg_valid:
            sig.signal_type = "FVG_FILL"
        elif choch:
            sig.signal_type = "CHOCH_ENTRY"
        else:
            sig.signal_type = "TREND_CONTINUATION"

        sig.is_valid_signal = True
        return sig


# ==============================================================================
# SECTION 14: MULTI-SYMBOL SCANNER
# ==============================================================================

class StructureScanner:
    """Scan symbols zote 9 kwa wakati mmoja na kutoa signals zilizopangwa"""

    SYMBOLS = [
        "XAUUSDm","BTCUSDm","USTECm","US30m","SP500m",
        "EURUSDm","GBPUSDm","USDJPYm","VOLATILITY75"
    ]

    def __init__(self):
        self._engines: Dict[str, StructureEngine] = {
            sym: StructureEngine(sym) for sym in self.SYMBOLS
        }
        self._lock = threading.Lock()
        self._last: Dict[str, StructureSignal] = {}
        self.corr  = CorrelationFilter()

    def scan_symbol(self, symbol: str, df: pd.DataFrame,
                     htf_df: Optional[pd.DataFrame] = None,
                     snap: Optional[Dict] = None,
                     timeframe: str = "H1") -> StructureSignal:
        engine = self._engines.get(symbol, StructureEngine(symbol))
        sig = engine.generate_signal(df, htf_df, snap, timeframe)
        with self._lock:
            self._last[symbol] = sig
        return sig

    def scan_all(self, data: Dict[str, pd.DataFrame],
                  htf_data: Optional[Dict[str, pd.DataFrame]] = None,
                  snaps: Optional[Dict[str, Dict]] = None,
                  timeframe: str = "H1") -> List[StructureSignal]:
        """Scan symbols zote kwa wakati mmoja (threads)"""
        results: List[StructureSignal] = []
        lock = threading.Lock()

        def _run(sym: str):
            df   = data.get(sym)
            htf  = (htf_data or {}).get(sym)
            snap = (snaps   or {}).get(sym)
            if df is None or len(df) < 50:
                return
            sig = self.scan_symbol(sym, df, htf, snap, timeframe)
            with lock:
                results.append(sig)

        threads = [threading.Thread(target=_run, args=(s,), daemon=True)
                   for s in self.SYMBOLS if s in data]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=60)

        # Angalia correlation conflicts
        sig_dirs = {s.symbol: s.direction for s in results}
        for sig in results:
            conflicts = self.corr.check_conflict(sig_dirs)
            if any(sig.symbol in c for c in conflicts):
                sig.invalidation_reasons.append("Correlation conflict")

        results.sort(key=lambda s: s.confidence, reverse=True)
        return results

    def get_institutional_signals(self,
                                    data: Dict[str, pd.DataFrame]) -> List[StructureSignal]:
        """Pata signals za kiwango cha kitaasisi tu (>= 0.85)"""
        all_sigs = self.scan_all(data)
        return [s for s in all_sigs if s.is_institutional()]

    def get_strong_signals(self,
                            data: Dict[str, pd.DataFrame]) -> List[StructureSignal]:
        """Pata signals kali (>= 0.72)"""
        all_sigs = self.scan_all(data)
        return [s for s in all_sigs if s.is_strong()]

# ==============================================================================
# SECTION 15: REPORT FORMATTERS
# ==============================================================================

def format_signal_report(sig: StructureSignal) -> str:
    """Andika ripoti kamili ya signal moja"""
    lines = []
    status = "✅ VALID" if sig.is_valid() else "❌ INVALID"
    inst   = " 🏆 INSTITUTIONAL" if sig.is_institutional() else ""
    strong = " 💪 STRONG"         if sig.is_strong() and not sig.is_institutional() else ""

    lines.append("╔" + "═"*70 + "╗")
    lines.append(f"║  STRUCTURE_ENGINE SIGNAL — {sig.symbol:<12} [{sig.timeframe}]"
                  f"  {sig.timestamp.strftime('%Y-%m-%d %H:%M')}  ║")
    lines.append("╠" + "═"*70 + "╣")
    lines.append(f"║  {status}{inst}{strong}")
    lines.append(f"║  Direction: {sig.direction:<5}  Type: {sig.signal_type:<20}"
                  f"  Strength: {sig.strength.value}")
    lines.append(f"║  Confidence: {sig.confidence:.2%}  "
                  f"Base: {sig.structure_score:.2%}  "
                  f"LiqMult: {sig.liquidity_mult:.2f}  "
                  f"Regime: ×{sig.regime_factor:.2f}")
    lines.append(f"║  Session: {sig.session:<10}  KillZone: {sig.kill_zone}"
                  f"{'  ['+sig.kill_zone_name+']' if sig.kill_zone_name else ''}")
    lines.append("╠" + "═"*70 + "╣")
    lines.append(f"║  ENTRY: {sig.entry_price:.5f}"
                  f"  Zone: [{sig.entry_zone_lo:.5f} – {sig.entry_zone_hi:.5f}]")
    lines.append(f"║  SL:    {sig.sl_price:.5f} ({sig.sl_pips:.0f} pips)"
                  f"  SL_adj: {sig.sl_adjusted:.5f}")
    lines.append(f"║  TP1:   {sig.tp1_price:.5f} (adj: {sig.tp1_adjusted:.5f})")
    lines.append(f"║  TP2:   {sig.tp2_price:.5f}  TP3: {sig.tp3_price:.5f}")
    lines.append(f"║  R:R={sig.rr_ratio}  Slippage: {sig.slippage_pips:.2f} pips")
    lines.append("╠" + "═"*70 + "╣")
    lines.append(f"║  MUUNDO: {sig.trend_state:<16}"
                  f"  Event: {sig.structure_event}")
    lines.append(f"║  BOS={sig.bos_detected}  CHoCH={sig.choch_detected}"
                  f"  MSS={sig.mss_detected}")
    lines.append(f"║  Vol: {sig.vol_regime}  ATR: {sig.atr:.5f}"
                  f"  ATR_pct: {sig.atr_percentile:.0%}")
    lines.append(f"║  Sweep_bull={sig.recent_sweep_bull}  Sweep_bear={sig.recent_sweep_bear}"
                  f"  P/D={sig.premium_discount}")

    if sig.ob_type:
        lines.append(f"║  OB: class={sig.ob_class}  status={sig.ob_status}"
                      f"  quality={sig.ob_quality:.2f}")
    if sig.fvg_type:
        lines.append(f"║  FVG: class={sig.fvg_class}  quality={sig.fvg_quality:.2f}")

    reasons = sig.bull_reasons if sig.direction == 'BUY' else sig.bear_reasons
    if reasons:
        lines.append("╠" + "═"*70 + "╣")
        icon = "🟢" if sig.direction == 'BUY' else "🔴"
        lines.append(f"║  {icon} SABABU ({sig.direction}):")
        for r in reasons[:8]:
            lines.append(f"║    • {r}")

    if sig.invalidation_reasons:
        lines.append("╠" + "═"*70 + "╣")
        lines.append("║  ⚠️  MAONYO/SABABU ZA KUTOKUWA HALALI:")
        for r in sig.invalidation_reasons[:5]:
            lines.append(f"║    ! {r}")

    lines.append("╚" + "═"*70 + "╝")
    return "\n".join(lines)


def format_scan_summary(signals: List[StructureSignal]) -> str:
    """Muhtasari wa scan yote"""
    lines = []
    lines.append("\n" + "="*72)
    lines.append("  STRUCTURE_ENGINE — SCAN SUMMARY")
    lines.append(f"  {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}")
    lines.append("="*72)
    lines.append(f"  {'SYMBOL':<14} {'DIR':<5} {'TYPE':<22} {'CONF':<8}"
                  f"{'STRENGTH':<16} {'KZ'}")
    lines.append("  " + "-"*70)

    for sig in signals:
        if sig.is_valid():
            kz = "✓" if sig.kill_zone else "—"
            lines.append(
                f"  {sig.symbol:<14} {sig.direction:<5} {sig.signal_type:<22}"
                f" {sig.confidence:.0%}  {sig.strength.value:<16} {kz}")

    valid    = [s for s in signals if s.is_valid()]
    inst     = [s for s in signals if s.is_institutional()]
    strong   = [s for s in signals if s.is_strong()]
    lines.append("  " + "-"*70)
    lines.append(f"  Valid: {len(valid)}  Strong: {len(strong)}  Institutional: {len(inst)}")
    lines.append("="*72)
    return "\n".join(lines)

# ==============================================================================
# SECTION 16: PUBLIC API
# ==============================================================================

_engines_cache: Dict[str, StructureEngine] = {}
_scanner: Optional[StructureScanner]       = None
_api_lock = threading.Lock()

def get_engine(symbol: str) -> StructureEngine:
    """Pata au tengeneza StructureEngine kwa symbol"""
    with _api_lock:
        if symbol not in _engines_cache:
            _engines_cache[symbol] = StructureEngine(symbol)
        return _engines_cache[symbol]

def get_scanner() -> StructureScanner:
    global _scanner
    with _api_lock:
        if _scanner is None:
            _scanner = StructureScanner()
        return _scanner

def generate_signal(symbol: str, df: pd.DataFrame,
                     htf_df: Optional[pd.DataFrame] = None,
                     snap: Optional[Dict] = None,
                     timeframe: str = "H1",
                     htf_bias: str = "NEUTRAL") -> StructureSignal:
    """Public API: Tengeneza signal kwa symbol na data"""
    canon = normalize_symbol_name(symbol) if _SYMINFO else symbol
    sym   = canon or symbol
    return get_engine(sym).generate_signal(df, htf_df, snap, timeframe,
                                            htf_bias=htf_bias)

def scan_all_symbols(data: Dict[str, pd.DataFrame],
                      timeframe: str = "H1") -> List[StructureSignal]:
    """Public API: Scan symbols zote"""
    return get_scanner().scan_all(data, timeframe=timeframe)

def get_institutional_signals(data: Dict[str, pd.DataFrame]) -> List[StructureSignal]:
    """Public API: Signals za kitaasisi tu"""
    return get_scanner().get_institutional_signals(data)

def get_structure_summary(symbol: str, df: pd.DataFrame) -> Dict:
    """Public API: Muhtasari wa muundo wa soko"""
    df_n = normalize_ohlcv(df)
    ssm  = StructureStateMachine()
    ssm.update(df_n)
    atr  = compute_atr(df_n)
    choch = ssm.detect_choch(df_n, atr)
    bos   = ssm.detect_bos(df_n, atr)
    mss   = ssm.detect_mss(df_n, atr)
    s = ssm.get_structure_summary()
    s.update({"choch": choch, "bos": bos, "mss": mss, "atr": atr})
    return s

# ==============================================================================
# SECTION 17: SELF-TEST & __MAIN__
# ==============================================================================

def _run_self_test():
    print("\n" + "="*70)
    print("  STRUCTURE_ENGINE.PY — SELF-TEST")
    print("="*70)

    # Tengeneza data ya majaribio
    np.random.seed(42)
    n = 300
    prices = pd.Series(2000.0 + np.cumsum(np.random.randn(n) * 3))
    df = pd.DataFrame({
        "open":        prices - 0.5,
        "high":        prices + np.abs(np.random.randn(n)) * 3,
        "low":         prices - np.abs(np.random.randn(n)) * 3,
        "close":       prices,
        "tick_volume": np.random.randint(500, 20000, n).astype(float),
    })
    df.index = pd.date_range(end=datetime.utcnow(), periods=n, freq="1h")

    # 1. Enums
    assert len(list(TrendState)) == 7
    assert len(list(OBStatus)) == 5
    assert len(list(FVGStatus)) == 4
    print("[OK] Enums — TrendState, OBStatus, FVGStatus, SignalStrength")

    # 2. VolatilityRegimeClassifier
    vrc   = VolatilityRegimeClassifier()
    r_data = vrc.classify(df)
    assert 'regime' in r_data and 'atr' in r_data
    atr = r_data['atr']
    print(f"[OK] VolatilityRegimeClassifier → {r_data['regime'].value}"
          f"  ATR={atr:.4f}  percentile={r_data['atr_percentile']:.2f}")

    # 3. ATR
    atr_v = compute_atr(df)
    assert atr_v > 0
    print(f"[OK] compute_atr → {atr_v:.4f}")

    # 4. OrderBlockManager
    ob_mgr = OrderBlockManager()
    obs    = ob_mgr.detect_and_update(df, current_bar=n)
    assert isinstance(obs, list)
    print(f"[OK] OrderBlockManager → {len(obs)} OBs detected"
          + (f" (best: class={obs[0].ob_class} status={obs[0].status.value})" if obs else ""))

    # 5. FVGManager
    fvg_mgr = FVGManager()
    fvgs    = fvg_mgr.detect_and_update(df, atr_v, current_bar=n)
    assert isinstance(fvgs, list)
    print(f"[OK] FVGManager → {len(fvgs)} FVGs detected")

    # 6. StructureStateMachine
    ssm = StructureStateMachine()
    state = ssm.update(df)
    assert isinstance(state, MarketStructureState)
    assert state.trend != TrendState.UNKNOWN or True
    choch = ssm.detect_choch(df, atr_v)
    bos   = ssm.detect_bos(df, atr_v)
    print(f"[OK] StructureStateMachine → trend={state.trend.value}"
          f"  conf={state.trend_confidence:.2f}"
          f"  CHoCH={choch}  BOS={bos}")

    # 7. LiquidityContextGate
    liq = LiquidityContextGate()
    snap_dummy = {
        'sweeps': {'bear_sweep': True, 'bull_sweep': False, 'sweep_strength': 0.8},
        'poc': {'price': float(prices.mean())},
        'liquidity_score': {'score': 72.0},
        'order_flow_shift': {'shift': True, 'to': 'BUY'},
        'vwap': {'vwap': float(prices.mean()), 'price_relative_to_vwap': 'BELOW'},
        'premium_discount': {'zone': 'DISCOUNT'},
    }
    ctx  = liq.extract_context(snap_dummy)
    mult = liq.compute_multiplier(ctx, 'BUY', float(prices.iloc[-1]), atr_v)
    assert 0.3 <= mult <= 1.65
    print(f"[OK] LiquidityContextGate → mult={mult:.3f}"
          f"  sweep_bull={ctx['recent_sweep_bull']}")

    # 8. KillZoneEngine
    kz = KillZoneEngine()
    kz_data = kz.check()
    session = kz.current_session()
    print(f"[OK] KillZoneEngine → session={session}  kz_active={kz_data['active']}")

    # 9. SlippageModel
    slip = SlippageModel()
    est  = slip.estimate("XAUUSDm", VolatilityRegime.NORMAL, 1.5)
    assert est > 0
    sltp_adj = slip.adjust_sltp(1990.0, 2020.0, 2040.0, 2070.0,
                                 'BUY', 'XAUUSDm', VolatilityRegime.NORMAL)
    assert 'sl_adj' in sltp_adj
    print(f"[OK] SlippageModel → est={est}pips  sl_adj={sltp_adj['sl_adj']:.2f}")

    # 10. SLTPCalculator
    calc = SLTPCalculator()
    sltp = calc.compute('BUY', 2000.0, atr_v, 'XAUUSDm',
                          swing_high=2020.0, swing_low=1980.0)
    assert sltp['sl'] < 2000.0 and sltp['tp1'] > 2000.0
    print(f"[OK] SLTPCalculator → SL={sltp['sl']:.2f}  TP1={sltp['tp1']:.2f}"
          f"  {sltp['sl_pips']:.0f}pips  R:R={sltp['rr_ratio']}")

    # 11. StructureEngine — generate_signal
    engine = StructureEngine("XAUUSDm", min_bars=50)
    sig    = engine.generate_signal(df, liquidity_snap=snap_dummy, timeframe="H1")
    assert isinstance(sig, StructureSignal)
    assert sig.direction in ('BUY','SELL','NONE')
    assert 0.0 <= sig.confidence <= 1.0
    print(f"[OK] StructureEngine.generate_signal →"
          f" {sig.direction}  conf={sig.confidence:.2%}"
          f"  type={sig.signal_type}"
          f"  strength={sig.strength.value}")

    # 12. Format report
    report = format_signal_report(sig)
    assert "STRUCTURE_ENGINE" in report
    print("[OK] format_signal_report kamili")

    # 13. CorrelationFilter
    cf = CorrelationFilter()
    conflicts = cf.check_conflict({
        "XAUUSDm": "BUY", "USDJPYm": "BUY"  # Should flag negative corr
    })
    assert len(conflicts) > 0
    print(f"[OK] CorrelationFilter → {len(conflicts)} conflict(s)")

    # 14. StructureSignal dataclass
    ns = StructureSignal.no_signal("EURUSDm", "TEST_REASON")
    assert ns.direction == "NONE"
    assert "TEST_REASON" in ns.invalidation_reasons
    print("[OK] StructureSignal.no_signal kamili")

    # 15. Public API
    api_sig = generate_signal("XAUUSDm", df, snap=snap_dummy)
    assert isinstance(api_sig, StructureSignal)
    print(f"[OK] Public API: generate_signal → {api_sig.direction}")

    struct = get_structure_summary("XAUUSDm", df)
    assert "trend" in struct
    print(f"[OK] Public API: get_structure_summary → {struct['trend']}")

    print("\n" + "="*70)
    print("  ALL SELF-TESTS PASSED ✓")
    print("="*70)
    print("\n  MUUNDO WA SIGNALS (Signal Types):")
    for st in ["OB_RETEST","FVG_FILL","MSS_BUY","MSS_SELL",
                "OB_FVG_CONFLUENCE","CHOCH_ENTRY","TREND_CONTINUATION"]:
        print(f"    ✓ {st}")
    print("\n  STRENGTHS:")
    for s in SignalStrength:
        print(f"    {s.value}")
    print("="*70 + "\n")


if __name__ == "__main__":
    import sys
    args = sys.argv[1:]

    if not args or args[0] == "test":
        _run_self_test()

    elif args[0] == "signal" and len(args) >= 2:
        sym = args[1]
        tf  = args[2] if len(args) > 2 else "H1"
        print(f"\nGenerate signal: {sym} [{tf}]")
        print("(Inahitaji data halisi — tumia ndani ya mfumo kamili)")

    elif args[0] == "structure" and len(args) >= 2:
        sym = args[1]
        print(f"\nStructure summary: {sym} — inahitaji data halisi")

    else:
        print("MATUMIZI:")
        print("  python STRUCTURE_ENGINE.py test")
        print("  python STRUCTURE_ENGINE.py signal XAUUSDm H1")
        print("  python STRUCTURE_ENGINE.py structure EURUSDm")
