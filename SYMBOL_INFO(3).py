#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
╔══════════════════════════════════════════════════════════════════════════════╗
║                                                                              ║
║  📊  NANOBOT AI — SYMBOL_INFO.PY  v15.0.0                                   ║
║  🔬  SYMBOL INTELLIGENCE ENGINE — UBONGO WA SYMBOLS ZOTE                    ║
║  🗓️  2026 | 96 Symbols | Exness + Deriv | FXStreet | MTF Integration        ║
║                                                                              ║
╠══════════════════════════════════════════════════════════════════════════════╣
║                                                                              ║
║  KAZI KUU:                                                                   ║
║  ─────────                                                                   ║
║  Faili hii ni "macho ya AI" — inachunguza kila symbol kwa kina kamili.       ║
║  Inajua OHLCV, bid/ask/spread, volume, tick data, indicators zote,           ║
║  structure ya ICT/SMC, session bora, siku bora, na timeframe bora           ║
║  kwa kila symbol moja kwa moja.                                              ║
║                                                                              ║
║  SYMBOLS ZINAZOSAIDIWA (96 total):                                           ║
║  ────────────────────────────────                                            ║
║  EXNESS (44): Forex Majors (7) + Minors (12) + Exotics (7) +               ║
║               Metals (2) + Energy (3) + Indices (9) + Crypto (4)            ║
║  DERIV  (52): Forex Majors (8) + Minors (4) + Metals (2) + Energy (2) +    ║
║               Indices (5) + Crypto (2) + Synthetic (29)                     ║
║                                                                              ║
║  VIPENGELE VIKUU v15:                                                        ║
║  ─────────────────────                                                       ║
║  ✅ SYMBOL PROFILES 96  — Sifa kamili: pip, spread, bid/ask, OHLCV, vol     ║
║  ✅ PIP ENGINE v3        — Hesabu kamili: pips, lot, margin, P&L, R:R       ║
║  ✅ OHLCV MANAGER        — Fetch+cache data kutoka MT5 Bridge au yfinance   ║
║  ✅ LIVE PRICE ENGINE    — Bid/Ask/Spread/Tick kwa wakati halisi             ║
║  ✅ TECH CALC v3         — ATR/RSI/MACD/EMA/BB/ADX/Stoch/VWAP/CCI/WillR   ║
║  ✅ STRUCTURE ENGINE     — BOS/MSS/OB/FVG/BPR/Liquidity/OTE/DMR/RVI        ║
║  ✅ SESSION ANALYZER v3  — Sessions 7, Kill Zones 7, AMD, Silver Bullet     ║
║  ✅ OPPORTUNITY SCANNER  — Gundua symbols bora kwa session na siku          ║
║  ✅ MTF INTEGRATION      — Inashirikiana na MTF_MANAGER.py moja kwa moja    ║
║  ✅ FXSTREET ENGINE      — Habari real-time, economic calendar, impact       ║
║  ✅ CORRELATION TRACKER  — Correlation matrix 96×96 ya wakati halisi        ║
║  ✅ VOLATILITY PROFILER  — Regime 8, ATR percentile, trading thresholds     ║
║  ✅ FOREX PAIR DECODER   — USD vs EUR, EUR vs JPY, n.k. — kuelewa muundo    ║
║  ✅ SYNTHETIC PROFILER   — V10-V250, Crash/Boom, Jump, Step, Range Break    ║
║  ✅ BEST CONDITIONS AI   — Chagua symbols, sessions, siku, TF kwa AI        ║
║                                                                              ║
╚══════════════════════════════════════════════════════════════════════════════╝
"""
from __future__ import annotations

import hashlib
import json
import logging
import math
import os
import statistics
import threading
import time
import warnings
from collections import defaultdict, deque
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Any, Callable, Deque, Dict, List, Optional, Tuple, Union

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore", category=RuntimeWarning)
warnings.filterwarnings("ignore", category=FutureWarning)

# ── Optional imports ──────────────────────────────────────────────────────────
try:
    import requests
    _REQUESTS = True
except ImportError:
    _REQUESTS = False

try:
    import yfinance as yf
    _YF = True
except ImportError:
    _YF = False

try:
    from scipy.signal import argrelextrema
    _SCI = True
except ImportError:
    _SCI = False

# ── CONFIG import ─────────────────────────────────────────────────────────────
_CFG = False
cfg  = None

def _try_import_config():
    global _CFG, cfg
    for mod_name in ["CONFIG", "CONFIG_15", "config"]:
        try:
            import importlib
            cfg = importlib.import_module(mod_name)
            _CFG = True
            return
        except Exception:
            continue

_try_import_config()

# ── Bridge import ─────────────────────────────────────────────────────────────
_BRIDGE = False
try:
    from BRIDGE_SERVER import TickData, OHLCVBar
    from EA_CONNECTOR  import get_connector
    _BRIDGE = True
except Exception:
    pass

# =============================================================================
# LOGGER
# =============================================================================

logger = logging.getLogger("NanoBot_SymbolInfo")
if not logger.handlers:
    _h = logging.StreamHandler()
    _h.setFormatter(logging.Formatter(
        "[%(asctime)s] %(levelname)-8s %(name)s: %(message)s",
        "%Y-%m-%d %H:%M:%S"
    ))
    logger.addHandler(_h)
logger.setLevel(logging.DEBUG if os.getenv("NANOBOT_DEBUG") else logging.INFO)

EPS: float = 1e-10

# =============================================================================
# SEHEMU 1 ║ ENUMS
# =============================================================================

class VolatilityRegime(Enum):
    NONE       = "none"
    VERY_LOW   = "very_low"
    LOW        = "low"
    NORMAL     = "normal"
    ELEVATED   = "elevated"
    HIGH       = "high"
    VERY_HIGH  = "very_high"
    EXTREME    = "extreme"

class TradingSession(Enum):
    SYDNEY        = "SYDNEY"
    TOKYO         = "TOKYO"
    LONDON        = "LONDON"
    NEW_YORK      = "NEW_YORK"
    NY_LONDON_OVL = "NY_LONDON_OVL"
    ASIA          = "ASIA"
    OFF_PEAK      = "OFF_PEAK"
    WEEKEND       = "WEEKEND"

class MarketRegime(Enum):
    STRONG_TREND_UP   = "strong_trend_up"
    TREND_UP          = "trend_up"
    WEAK_TREND_UP     = "weak_trend_up"
    RANGING           = "ranging"
    CHOPPY            = "choppy"
    WEAK_TREND_DOWN   = "weak_trend_down"
    TREND_DOWN        = "trend_down"
    STRONG_TREND_DOWN = "strong_trend_down"
    UNKNOWN           = "unknown"

class TradingMode(Enum):
    SCALPING  = "SCALPING"
    INTRADAY  = "INTRADAY"
    SWING     = "SWING"
    LONG      = "LONG"
    NO_TRADE  = "NO_TRADE"

class SignalBias(Enum):
    STRONG_BUY  = "STRONG_BUY"
    BUY         = "BUY"
    NEUTRAL     = "NEUTRAL"
    SELL        = "SELL"
    STRONG_SELL = "STRONG_SELL"

class NewsImpact(Enum):
    HIGH   = "HIGH"
    MEDIUM = "MEDIUM"
    LOW    = "LOW"
    NONE   = "NONE"

class SymbolCategory(Enum):
    FOREX_MAJOR   = "forex_major"
    FOREX_MINOR   = "forex_minor"
    FOREX_EXOTIC  = "forex_exotic"
    METAL         = "metal"
    ENERGY        = "energy"
    INDEX         = "index"
    CRYPTO        = "crypto"
    SYNTHETIC     = "synthetic"

class OpportunityLevel(Enum):
    EXCELLENT = "EXCELLENT"   # Score 85-100
    GOOD      = "GOOD"        # Score 70-84
    MODERATE  = "MODERATE"    # Score 55-69
    WEAK      = "WEAK"        # Score 40-54
    AVOID     = "AVOID"       # Score < 40

# =============================================================================
# SEHEMU 2 ║ DATACLASSES
# =============================================================================

@dataclass
class LivePrice:
    """Bei ya wakati halisi ya symbol."""
    symbol        : str
    broker        : str
    bid           : float
    ask           : float
    last          : float
    mid           : float
    spread_pips   : float
    spread_usd    : float
    volume        : int
    tick_count    : int
    timestamp     : float
    latency_ms    : float = 0.0
    source        : str   = "MT5_BRIDGE"
    is_stale      : bool  = False

    @property
    def is_fresh(self) -> bool:
        return (time.time() - self.timestamp) < 15.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "symbol"     : self.symbol,
            "broker"     : self.broker,
            "bid"        : self.bid,
            "ask"        : self.ask,
            "last"       : self.last,
            "mid"        : self.mid,
            "spread_pips": self.spread_pips,
            "volume"     : self.volume,
            "timestamp"  : self.timestamp,
            "source"     : self.source,
        }


@dataclass
class OHLCVSnapshot:
    """OHLCV snapshot ya bar moja."""
    symbol      : str
    timeframe   : str
    time        : float
    open        : float
    high        : float
    low         : float
    close       : float
    volume      : int
    spread      : int   = 0
    broker      : str   = ""

    @property
    def is_bullish(self) -> bool:
        return self.close >= self.open

    @property
    def body_size(self) -> float:
        return abs(self.close - self.open)

    @property
    def range_size(self) -> float:
        return self.high - self.low

    @property
    def upper_wick(self) -> float:
        top = max(self.open, self.close)
        return self.high - top

    @property
    def lower_wick(self) -> float:
        bot = min(self.open, self.close)
        return bot - self.low

    @property
    def body_pct(self) -> float:
        r = self.range_size
        return self.body_size / r if r > EPS else 0.0


@dataclass
class SpreadProfile:
    """Spread analysis ya symbol."""
    symbol           : str
    broker           : str
    current_pips     : float
    typical_pips     : float
    max_pips         : float
    status           : str       # "NORMAL" | "HIGH" | "SPIKE" | "WIDENING"
    is_tradeable     : bool
    reason           : str       = ""
    session          : str       = ""


@dataclass
class VolatilitySnapshot:
    """Volatility analysis ya wakati halisi."""
    symbol          : str
    timeframe       : str
    regime          : VolatilityRegime
    atr             : float
    atr_pips        : float
    atr_pct         : float
    hv_pct          : float        # Historical volatility percentile 0-1
    lot_multiplier  : float
    sl_multiplier   : float
    confidence      : float
    description     : str
    timestamp       : float  = field(default_factory=time.time)


@dataclass
class ForexPairProfile:
    """Muundo wa jozi ya forex: base vs quote."""
    symbol          : str
    base_currency   : str     # EUR kwa EURUSD
    quote_currency  : str     # USD kwa EURUSD
    relationship    : str     # "USD_POSITIVE" | "USD_NEGATIVE" | "CROSS"
    inverse_symbol  : str     # EURUSD → USDEUR (kwa reference)
    correlation_usd : float   # Jinsi inavyoathiriwa na USD (-1 hadi +1)
    correlation_gold: float   # Jinsi inavyofanana na XAUUSD
    notes           : str     = ""


@dataclass
class SyntheticProfile:
    """Sifa za synthetic index (Deriv peke yake)."""
    symbol          : str
    volatility_pct  : float    # V75 = 75%, V10 = 10%, n.k.
    tick_frequency  : str      # "1s" | "normal"
    price_type      : str      # "continuous" | "spike" | "range_break"
    spike_direction : str      # "UP" | "DOWN" | "BOTH" (kwa Crash/Boom)
    spike_prob      : float    # Uwezekano wa spike kila tick
    best_strategy   : str      # "TREND_FOLLOW" | "MEAN_REVERT" | "SPIKE_FADE"
    typical_atr_pips: float
    typical_daily_range_pips: float
    available_24_7  : bool     = True
    available_weekend: bool    = True
    notes           : str      = ""


@dataclass
class SessionOpportunity:
    """Fursa ya trading kwa session maalum."""
    session         : str
    symbol          : str
    score           : float       # 0-100
    level           : OpportunityLevel
    volume_mult     : float       # Kuzidisha kwa volume (1.0 = kawaida)
    spread_quality  : str         # "TIGHT" | "NORMAL" | "WIDE"
    typical_moves_pips: float
    best_timeframes : List[str]
    active_hours_utc: List[Tuple[int, int]]  # [(start, end)]
    notes           : str         = ""


@dataclass
class DayOpportunity:
    """Fursa ya trading kwa siku ya wiki."""
    day             : str         # "Monday" | "Tuesday" | ...
    day_num         : int         # 0=Mon, 6=Sun
    symbol          : str
    score           : float       # 0-100
    level           : OpportunityLevel
    reason          : str
    typical_range_pips: float
    best_sessions   : List[str]
    notes           : str         = ""


@dataclass
class TechnicalSnapshot:
    """Snapshot kamili ya technical indicators."""
    symbol          : str
    timeframe       : str
    timestamp       : float

    # ── OHLCV ya mwisho ────────────────────────────────────────────────────────
    open            : float = 0.0
    high            : float = 0.0
    low             : float = 0.0
    close           : float = 0.0
    volume          : int   = 0

    # ── ATR ────────────────────────────────────────────────────────────────────
    atr             : float = 0.0
    atr_pips        : float = 0.0
    atr_pct         : float = 0.0

    # ── RSI ────────────────────────────────────────────────────────────────────
    rsi_14          : float = 50.0
    rsi_21          : float = 50.0
    rsi_signal      : str   = "NEUTRAL"    # OVERBOUGHT|OVERSOLD|NEUTRAL

    # ── MACD ───────────────────────────────────────────────────────────────────
    macd_line       : float = 0.0
    macd_signal     : float = 0.0
    macd_hist       : float = 0.0
    macd_cross      : str   = "NONE"       # BULL_CROSS|BEAR_CROSS|NONE

    # ── EMA ────────────────────────────────────────────────────────────────────
    ema_8           : float = 0.0
    ema_13          : float = 0.0
    ema_20          : float = 0.0
    ema_50          : float = 0.0
    ema_100         : float = 0.0
    ema_200         : float = 0.0
    ema_trend       : str   = "NEUTRAL"   # BULLISH|BEARISH|MIXED|NEUTRAL
    above_ema20     : bool  = False
    above_ema50     : bool  = False
    above_ema200    : bool  = False

    # ── Bollinger Bands ────────────────────────────────────────────────────────
    bb_upper        : float = 0.0
    bb_mid          : float = 0.0
    bb_lower        : float = 0.0
    bb_width        : float = 0.0
    bb_pct          : float = 0.5     # %B: 0=lower, 1=upper
    bb_squeeze      : bool  = False

    # ── ADX ────────────────────────────────────────────────────────────────────
    adx             : float = 0.0
    plus_di         : float = 0.0
    minus_di        : float = 0.0
    adx_trend       : str   = "RANGING"  # STRONG_TREND|TRENDING|RANGING

    # ── Stochastic ─────────────────────────────────────────────────────────────
    stoch_k         : float = 50.0
    stoch_d         : float = 50.0
    stoch_signal    : str   = "NEUTRAL"

    # ── VWAP ───────────────────────────────────────────────────────────────────
    vwap            : float = 0.0
    vwap_upper_1sd  : float = 0.0
    vwap_upper_2sd  : float = 0.0
    vwap_lower_1sd  : float = 0.0
    vwap_lower_2sd  : float = 0.0
    vwap_position   : str   = "NEUTRAL"   # ABOVE|BELOW|AT

    # ── CCI na Williams %R ─────────────────────────────────────────────────────
    cci             : float = 0.0
    williams_r      : float = -50.0

    # ── Volume Delta ───────────────────────────────────────────────────────────
    volume_delta    : float = 0.0
    cvd             : float = 0.0       # Cumulative Volume Delta
    buy_vol_pct     : float = 0.5

    # ── Market Regime ──────────────────────────────────────────────────────────
    regime          : MarketRegime     = MarketRegime.UNKNOWN
    volatility      : VolatilityRegime = VolatilityRegime.NORMAL
    vol_percentile  : float = 0.5

    # ── Overall Bias ───────────────────────────────────────────────────────────
    bias            : SignalBias = SignalBias.NEUTRAL
    bias_score      : float = 0.0      # -100 hadi +100
    bias_confidence : float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        d = self.__dict__.copy()
        d["regime"]     = self.regime.value
        d["volatility"] = self.volatility.value
        d["bias"]       = self.bias.value
        return d


@dataclass
class StructureSnapshot:
    """ICT/SMC market structure."""
    symbol          : str
    timeframe       : str
    timestamp       : float

    # BOS / MSS
    last_bos        : Optional[str]  = None    # "UP" | "DOWN"
    last_mss        : Optional[str]  = None    # "BULL" | "BEAR"
    bos_price       : float = 0.0
    mss_price       : float = 0.0

    # Swing points
    last_swing_high : float = 0.0
    last_swing_low  : float = 0.0
    prev_swing_high : float = 0.0
    prev_swing_low  : float = 0.0

    # Order Blocks
    bull_ob_high    : float = 0.0
    bull_ob_low     : float = 0.0
    bull_ob_strength: float = 0.0
    bear_ob_high    : float = 0.0
    bear_ob_low     : float = 0.0
    bear_ob_strength: float = 0.0

    # FVG
    bull_fvg_high   : float = 0.0
    bull_fvg_low    : float = 0.0
    bear_fvg_high   : float = 0.0
    bear_fvg_low    : float = 0.0
    fvg_active      : bool  = False

    # BPR (OB + FVG overlap)
    bpr_high        : float = 0.0
    bpr_low         : float = 0.0
    bpr_active      : bool  = False

    # Liquidity
    nearest_bsl     : float = 0.0    # Buy-side liquidity (juu)
    nearest_ssl     : float = 0.0    # Sell-side liquidity (chini)
    equal_highs     : float = 0.0
    equal_lows      : float = 0.0

    # Premium / Discount
    premium_level   : float = 0.0
    discount_level  : float = 0.0
    equilibrium     : float = 0.0
    price_zone      : str   = "NEUTRAL"    # PREMIUM|DISCOUNT|EQUILIBRIUM

    # OTE
    ote_high        : float = 0.0
    ote_low         : float = 0.0
    in_ote          : bool  = False

    # DMR / RVI
    dmr             : float = 0.0
    rvi             : float = 0.0

    # Overall
    structure_bias  : str   = "NEUTRAL"   # BULLISH|BEARISH|NEUTRAL
    structure_score : float = 0.0         # 0-100


@dataclass
class NewsEvent:
    """Tukio moja la kiuchumi."""
    event_id        : str
    currency        : str
    event_name      : str
    impact          : NewsImpact
    scheduled_utc   : float
    actual          : Optional[str]   = None
    forecast        : Optional[str]   = None
    previous        : Optional[str]   = None
    url             : str             = ""
    affects_symbols : List[str]       = field(default_factory=list)
    minutes_until   : float           = 0.0
    is_blocking     : bool            = False

    @property
    def is_upcoming(self) -> bool:
        return self.scheduled_utc > time.time()

    @property
    def is_past(self) -> bool:
        return self.scheduled_utc < time.time()


@dataclass
class FullSymbolSnapshot:
    """Snapshot kamili ya symbol — kila kitu pamoja."""
    symbol          : str
    broker          : str
    timestamp       : float
    category        : SymbolCategory

    # Data
    live_price      : Optional[LivePrice]         = None
    latest_bar      : Optional[OHLCVSnapshot]     = None
    spread_profile  : Optional[SpreadProfile]     = None
    volatility      : Optional[VolatilitySnapshot]= None

    # Technicals kwa TFs zote
    tech_m1         : Optional[TechnicalSnapshot] = None
    tech_m5         : Optional[TechnicalSnapshot] = None
    tech_m15        : Optional[TechnicalSnapshot] = None
    tech_m30        : Optional[TechnicalSnapshot] = None
    tech_h1         : Optional[TechnicalSnapshot] = None
    tech_h4         : Optional[TechnicalSnapshot] = None
    tech_d1         : Optional[TechnicalSnapshot] = None

    # Structure
    structure_h1    : Optional[StructureSnapshot] = None
    structure_h4    : Optional[StructureSnapshot] = None
    structure_d1    : Optional[StructureSnapshot] = None

    # Context
    current_session : str = ""
    is_kill_zone    : bool = False
    kill_zone_name  : str  = ""
    session_lot_mult: float = 1.0
    news_events     : List[NewsEvent] = field(default_factory=list)
    is_news_blocked : bool = False

    # Opportunities
    session_opportunities : List[SessionOpportunity] = field(default_factory=list)
    day_opportunities     : List[DayOpportunity]     = field(default_factory=list)
    best_timeframes       : List[str]                = field(default_factory=list)

    # Profiles (kama zinapatikana)
    forex_pair      : Optional[ForexPairProfile]   = None
    synthetic       : Optional[SyntheticProfile]   = None

    # Overall
    overall_bias    : SignalBias  = SignalBias.NEUTRAL
    overall_score   : float       = 0.0
    data_quality    : float       = 1.0
    source          : str         = "MT5_BRIDGE"

    @property
    def current_price(self) -> float:
        if self.live_price: return self.live_price.mid
        if self.tech_h1:    return self.tech_h1.close
        return 0.0

    def summary(self) -> str:
        p  = f"{self.current_price:.5f}"
        b  = self.overall_bias.value
        s  = self.current_session
        kz = f" [{self.kill_zone_name}]" if self.is_kill_zone else ""
        vr = self.volatility.regime.value if self.volatility else "?"
        return (f"{self.symbol}({self.broker}): {p} | {b} | {vr} | {s}{kz} "
                f"| score={self.overall_score:.0f}")

# =============================================================================
# SEHEMU 3 ║ SYMBOL MASTER DATABASE — Specs za kina kwa symbols 96
# =============================================================================
#
#  Kila symbol ina:
#  - pip_size, digits, contract_size, pip_value
#  - spread typical/max, sl/tp defaults
#  - Base/Quote currency relationship
#  - Sessions bora, siku bora, timeframes bora
#  - yfinance ticker, Deriv WS symbol
#  - Profiling ya kina (category, notes, tips)
#
# =============================================================================

SYMBOL_MASTER: Dict[str, Dict[str, Any]] = {

    # ══════════════════════════════════════════════════════════════════════════
    # 🥇 METALS — Zinazofuatiliwa sana duniani
    # ══════════════════════════════════════════════════════════════════════════

    "XAUUSDm": {
        "display"           : "Gold / US Dollar (Exness)",
        "broker"            : "EXNESS",
        "category"          : SymbolCategory.METAL,
        "base"              : "XAU",   "quote": "USD",
        "pip_size"          : 0.1,     "digits": 2,
        "contract_size"     : 100.0,   "pip_value_lot1": 1.0,
        "min_lot"           : 0.001,   "max_lot": 50.0,  "lot_step": 0.001,
        "spread_typical"    : 1.5,     "spread_max": 8.0,
        "sl_default_pips"   : 150,     "tp_default_pips": 300,
        "sl_atr_mult"       : 1.2,     "tp_rr_default": 2.0,
        "trailing_pips"     : 100,     "breakeven_pips": 75,
        "leverage_max"      : 2000,
        "typical_daily_pips": 150,
        "typical_atr_pips"  : 12.0,
        "yf_ticker"         : "GC=F",
        "deriv_ws"          : None,
        "sessions_best"     : ["NY_LONDON_OVL", "NEW_YORK", "LONDON"],
        "sessions_avoid"    : ["OFF_PEAK", "WEEKEND"],
        "kill_zones_best"   : ["NY_OPEN", "LONDON_OPEN", "SILVER_BULLET_2"],
        "days_best"         : ["Tuesday", "Wednesday", "Thursday"],
        "days_avoid"        : ["Friday_afternoon", "Monday_open"],
        "timeframes_best"   : ["M5", "M15", "H1"],
        "timeframes_htf"    : ["H4", "D1"],
        "news_sensitive"    : ["NFP", "CPI", "FOMC", "GDP", "PPI", "USD_INDEX"],
        "correlation_pos"   : ["XAGUSDm", "EURUSDm"],
        "correlation_neg"   : ["USDJPYm", "USDCHFm", "USDCADm"],
        "corr_usd"          : -0.65,
        "corr_gold_self"    : 1.00,
        "bid_ask_dynamics"  : "Wide spread wakati NFP/FOMC — subiri dakika 5",
        "volume_pattern"    : "Volume kubwa NY Open na London/NY overlap",
        "trading_tips"      : [
            "Gold inapenda kuua stops kabla ya kwenda mwelekeo halisi",
            "AMD pattern inafanya kazi sana — Accumulation Asia, Manipulation London, Dist NY",
            "Fuata DXY (Dollar Index) — Gold na DXY zinaenda kinyume",
            "Usifungue trade dakika 30 kabla ya NFP au CPI",
            "OB kwenye H1/H4 zinafanya kazi vizuri sana",
        ],
        "difficulty"        : "INTERMEDIATE",
        "opportunity_rank"  : 1,
        "is_jpy"            : False,   "is_crypto": False,
        "is_synthetic"      : False,   "is_commodity": True,
        "is_index"          : False,   "is_energy": False,
        "confidence_min"    : 0.60,
    },

    "XAUUSD": {
        "display"           : "Gold / US Dollar (Deriv)",
        "broker"            : "DERIV",
        "category"          : SymbolCategory.METAL,
        "base"              : "XAU",   "quote": "USD",
        "pip_size"          : 0.1,     "digits": 2,
        "contract_size"     : 100.0,   "pip_value_lot1": 1.0,
        "min_lot"           : 0.001,   "max_lot": 5.0,   "lot_step": 0.001,
        "spread_typical"    : 2.0,     "spread_max": 10.0,
        "sl_default_pips"   : 150,     "tp_default_pips": 300,
        "sl_atr_mult"       : 1.2,     "tp_rr_default": 2.0,
        "trailing_pips"     : 100,     "breakeven_pips": 75,
        "typical_daily_pips": 150,     "typical_atr_pips": 12.0,
        "yf_ticker"         : "GC=F",
        "deriv_ws"          : "frxXAUUSD",
        "sessions_best"     : ["NY_LONDON_OVL", "NEW_YORK", "LONDON"],
        "kill_zones_best"   : ["NY_OPEN", "LONDON_OPEN"],
        "days_best"         : ["Tuesday", "Wednesday", "Thursday"],
        "timeframes_best"   : ["M5", "M15", "H1"],
        "timeframes_htf"    : ["H4", "D1"],
        "news_sensitive"    : ["NFP", "CPI", "FOMC"],
        "correlation_pos"   : ["XAGUSD", "EURUSD"],
        "correlation_neg"   : ["USDJPY", "USDCHF"],
        "corr_usd"          : -0.65,
        "difficulty"        : "INTERMEDIATE",
        "opportunity_rank"  : 2,
        "is_jpy": False, "is_crypto": False, "is_synthetic": False,
        "is_commodity": True, "is_index": False, "is_energy": False,
        "confidence_min"    : 0.60,
    },

    "XAGUSDm": {
        "display"           : "Silver / US Dollar (Exness)",
        "broker"            : "EXNESS",
        "category"          : SymbolCategory.METAL,
        "base"              : "XAG",   "quote": "USD",
        "pip_size"          : 0.01,    "digits": 3,
        "contract_size"     : 5000.0,  "pip_value_lot1": 5.0,
        "min_lot"           : 0.001,   "max_lot": 50.0,  "lot_step": 0.001,
        "spread_typical"    : 2.0,     "spread_max": 12.0,
        "sl_default_pips"   : 200,     "tp_default_pips": 400,
        "sl_atr_mult"       : 1.5,     "tp_rr_default": 2.0,
        "trailing_pips"     : 150,     "breakeven_pips": 100,
        "typical_daily_pips": 200,     "typical_atr_pips": 20.0,
        "yf_ticker"         : "SI=F",  "deriv_ws": None,
        "sessions_best"     : ["NY_LONDON_OVL", "NEW_YORK"],
        "kill_zones_best"   : ["NY_OPEN"],
        "days_best"         : ["Tuesday", "Wednesday", "Thursday"],
        "timeframes_best"   : ["M15", "H1"],
        "timeframes_htf"    : ["H4", "D1"],
        "news_sensitive"    : ["NFP", "CPI", "FOMC"],
        "correlation_pos"   : ["XAUUSDm"],
        "corr_usd"          : -0.55,
        "difficulty"        : "ADVANCED",
        "opportunity_rank"  : 10,
        "is_commodity": True, "is_synthetic": False,
        "confidence_min"    : 0.62,
    },

    # ══════════════════════════════════════════════════════════════════════════
    # 💱 FOREX MAJORS — Exness (zinaishia 'm')
    # ══════════════════════════════════════════════════════════════════════════

    "EURUSDm": {
        "display"           : "Euro / US Dollar (Exness)",
        "broker"            : "EXNESS",
        "category"          : SymbolCategory.FOREX_MAJOR,
        "base"              : "EUR",   "quote": "USD",
        "pair_relationship" : "EUR_VS_USD",
        "pip_size"          : 0.0001,  "digits": 5,
        "contract_size"     : 100000,  "pip_value_lot1": 10.0,
        "min_lot"           : 0.001,   "max_lot": 10.0,  "lot_step": 0.001,
        "spread_typical"    : 0.8,     "spread_max": 4.0,
        "sl_default_pips"   : 80,      "tp_default_pips": 160,
        "sl_atr_mult"       : 1.2,     "tp_rr_default": 2.0,
        "trailing_pips"     : 60,      "breakeven_pips": 40,
        "typical_daily_pips": 80,      "typical_atr_pips": 6.0,
        "yf_ticker"         : "EURUSD=X",
        "deriv_ws"          : None,
        "sessions_best"     : ["LONDON", "NY_LONDON_OVL"],
        "sessions_avoid"    : ["TOKYO", "OFF_PEAK"],
        "kill_zones_best"   : ["LONDON_OPEN", "NY_OPEN"],
        "days_best"         : ["Tuesday", "Wednesday", "Thursday"],
        "days_avoid"        : ["Friday_afternoon", "Monday"],
        "timeframes_best"   : ["M5", "M15", "H1"],
        "timeframes_htf"    : ["H4", "D1"],
        "news_sensitive"    : ["ECB", "FOMC", "CPI_EUR", "CPI_USD", "NFP",
                               "GDP_EUR", "UNEMPLOYMENT_EUR"],
        "correlation_pos"   : ["GBPUSDm", "AUDUSDm", "NZDUSDm", "XAUUSDm"],
        "correlation_neg"   : ["USDJPYm", "USDCHFm", "USDCADm"],
        "corr_usd"          : -0.85,
        "corr_gold"         : 0.65,
        "pair_notes"        : (
            "EUR vs USD — Eurozone vs Marekani. "
            "Inafuata interest rate differential kati ya ECB na Fed. "
            "Kama ECB inanyanyua rates na Fed inashuka → EUR inakua."
        ),
        "trading_tips"      : [
            "Jozi inayofanywa biashara zaidi duniani — liquidity kubwa sana",
            "London Open ni wakati bora kabisa",
            "Fuata DXY — EUR/USD na DXY zinaenda kinyume kabisa",
            "ECB na Fed meetings zinabadilisha mwelekeo kwa wiki nzima",
        ],
        "difficulty"        : "BEGINNER",
        "opportunity_rank"  : 3,
        "is_jpy": False, "is_crypto": False, "is_synthetic": False,
        "confidence_min"    : 0.58,
    },

    "GBPUSDm": {
        "display"           : "GBP / US Dollar (Exness)",
        "broker"            : "EXNESS",
        "category"          : SymbolCategory.FOREX_MAJOR,
        "base"              : "GBP",   "quote": "USD",
        "pip_size"          : 0.0001,  "digits": 5,
        "contract_size"     : 100000,  "pip_value_lot1": 10.0,
        "min_lot"           : 0.001,   "max_lot": 10.0,  "lot_step": 0.001,
        "spread_typical"    : 1.2,     "spread_max": 6.0,
        "sl_default_pips"   : 100,     "tp_default_pips": 200,
        "sl_atr_mult"       : 1.3,     "tp_rr_default": 2.0,
        "trailing_pips"     : 70,      "breakeven_pips": 50,
        "typical_daily_pips": 100,     "typical_atr_pips": 8.0,
        "yf_ticker"         : "GBPUSD=X",
        "sessions_best"     : ["LONDON", "NY_LONDON_OVL"],
        "kill_zones_best"   : ["LONDON_OPEN", "NY_OPEN", "LONDON_CLOSE"],
        "days_best"         : ["Tuesday", "Wednesday", "Thursday"],
        "timeframes_best"   : ["M5", "M15", "H1"],
        "timeframes_htf"    : ["H4", "D1"],
        "news_sensitive"    : ["BOE", "UK_CPI", "FOMC", "NFP", "UK_GDP"],
        "correlation_pos"   : ["EURUSDm", "AUDUSDm", "GBPJPYm"],
        "correlation_neg"   : ["USDJPYm", "USDCHFm"],
        "corr_usd"          : -0.80,
        "pair_notes"        : "GBP vs USD — UK vs Marekani. Volatility kubwa zaidi ya EURUSD.",
        "trading_tips"      : [
            "Cable ina moves kubwa — inahitaji SL pana zaidi",
            "London Open kill zone ni bora kabisa kwa Cable",
            "UK economic data inabadilisha GBP haraka sana",
        ],
        "difficulty"        : "INTERMEDIATE",
        "opportunity_rank"  : 4,
        "is_jpy": False, "is_synthetic": False, "confidence_min": 0.58,
    },

    "USDJPYm": {
        "display"           : "USD / Japanese Yen (Exness)",
        "broker"            : "EXNESS",
        "category"          : SymbolCategory.FOREX_MAJOR,
        "base"              : "USD",   "quote": "JPY",
        "pip_size"          : 0.01,    "digits": 3,
        "contract_size"     : 100000,  "pip_value_lot1": 6.6,
        "min_lot"           : 0.001,   "max_lot": 10.0,  "lot_step": 0.001,
        "spread_typical"    : 0.8,     "spread_max": 4.0,
        "sl_default_pips"   : 80,      "tp_default_pips": 160,
        "sl_atr_mult"       : 1.2,     "tp_rr_default": 2.0,
        "trailing_pips"     : 60,      "breakeven_pips": 40,
        "typical_daily_pips": 80,      "typical_atr_pips": 6.0,
        "yf_ticker"         : "JPY=X",
        "sessions_best"     : ["TOKYO", "NY_LONDON_OVL", "NEW_YORK"],
        "sessions_avoid"    : ["OFF_PEAK"],
        "kill_zones_best"   : ["TOKYO_OPEN", "NY_OPEN"],
        "days_best"         : ["Tuesday", "Wednesday", "Thursday"],
        "timeframes_best"   : ["M5", "M15", "H1"],
        "timeframes_htf"    : ["H4", "D1"],
        "news_sensitive"    : ["BOJ", "FOMC", "NFP", "JP_CPI", "JP_TANKAN"],
        "correlation_pos"   : ["USDCHFm", "USDCADm"],
        "correlation_neg"   : ["EURUSDm", "GBPUSDm", "XAUUSDm"],
        "corr_usd"          : 0.80,
        "pair_notes"        : (
            "USD vs JPY — Marekani vs Japan. "
            "USDJPY inafuata US Treasury yields kwa nguvu kubwa. "
            "Risk-off → JPY inakua (USDJPY inashuka). "
            "Risk-on → JPY inashuka (USDJPY inakua)."
        ),
        "trading_tips"      : [
            "Fuata US 10-year Treasury yield — inafanana sana na USDJPY",
            "BOJ interventions zinaweza kusababisha moves kubwa sana",
            "Tokyo session ni wakati mzuri kwa USDJPY",
        ],
        "difficulty"        : "BEGINNER",
        "opportunity_rank"  : 5,
        "is_jpy": True, "is_synthetic": False, "confidence_min": 0.58,
    },

    "USDCHFm": {
        "display"           : "USD / Swiss Franc (Exness)",
        "broker"            : "EXNESS",
        "category"          : SymbolCategory.FOREX_MAJOR,
        "base"              : "USD",   "quote": "CHF",
        "pip_size"          : 0.0001,  "digits": 5,
        "contract_size"     : 100000,  "pip_value_lot1": 11.0,
        "min_lot"           : 0.001,   "max_lot": 10.0,  "lot_step": 0.001,
        "spread_typical"    : 1.0,     "spread_max": 5.0,
        "sl_default_pips"   : 80,      "tp_default_pips": 160,
        "sl_atr_mult"       : 1.2,     "tp_rr_default": 2.0,
        "typical_daily_pips": 70,      "typical_atr_pips": 5.5,
        "yf_ticker"         : "CHF=X",
        "sessions_best"     : ["LONDON", "NY_LONDON_OVL"],
        "kill_zones_best"   : ["LONDON_OPEN", "NY_OPEN"],
        "days_best"         : ["Tuesday", "Wednesday", "Thursday"],
        "timeframes_best"   : ["M15", "H1"],
        "timeframes_htf"    : ["H4", "D1"],
        "news_sensitive"    : ["SNB", "FOMC", "NFP", "CH_CPI"],
        "correlation_pos"   : ["USDJPYm"],
        "correlation_neg"   : ["EURUSDm", "GBPUSDm"],
        "corr_usd"          : 0.75,
        "pair_notes"        : "USD vs CHF — Safe haven pair. CHF inakua wakati wa risk-off.",
        "difficulty"        : "INTERMEDIATE",
        "opportunity_rank"  : 12,
        "is_jpy": False, "is_synthetic": False, "confidence_min": 0.58,
    },

    "AUDUSDm": {
        "display"           : "AUD / US Dollar (Exness)",
        "broker"            : "EXNESS",
        "category"          : SymbolCategory.FOREX_MAJOR,
        "base"              : "AUD",   "quote": "USD",
        "pip_size"          : 0.0001,  "digits": 5,
        "contract_size"     : 100000,  "pip_value_lot1": 10.0,
        "min_lot"           : 0.001,   "max_lot": 10.0,  "lot_step": 0.001,
        "spread_typical"    : 0.9,     "spread_max": 5.0,
        "sl_default_pips"   : 80,      "tp_default_pips": 160,
        "sl_atr_mult"       : 1.2,     "tp_rr_default": 2.0,
        "typical_daily_pips": 70,      "typical_atr_pips": 5.5,
        "yf_ticker"         : "AUDUSD=X",
        "sessions_best"     : ["SYDNEY", "LONDON", "NY_LONDON_OVL"],
        "kill_zones_best"   : ["LONDON_OPEN", "NY_OPEN"],
        "days_best"         : ["Tuesday", "Wednesday", "Thursday"],
        "timeframes_best"   : ["M5", "M15", "H1"],
        "timeframes_htf"    : ["H4", "D1"],
        "news_sensitive"    : ["RBA", "AU_CPI", "AU_GDP", "AU_EMPLOYMENT",
                               "CN_DATA", "FOMC"],
        "correlation_pos"   : ["EURUSDm", "NZDUSDm", "XAUUSDm"],
        "correlation_neg"   : ["USDJPYm", "USDCHFm"],
        "corr_usd"          : -0.75,
        "pair_notes"        : "AUD vs USD — Risk-on pair. Inafuata China economic data.",
        "difficulty"        : "BEGINNER",
        "opportunity_rank"  : 7,
        "is_jpy": False, "is_synthetic": False, "confidence_min": 0.58,
    },

    "NZDUSDm": {
        "display"           : "NZD / US Dollar (Exness)",
        "broker"            : "EXNESS",
        "category"          : SymbolCategory.FOREX_MAJOR,
        "base"              : "NZD",   "quote": "USD",
        "pip_size"          : 0.0001,  "digits": 5,
        "contract_size"     : 100000,  "pip_value_lot1": 10.0,
        "min_lot"           : 0.001,   "max_lot": 10.0,  "lot_step": 0.001,
        "spread_typical"    : 1.2,     "spread_max": 6.0,
        "sl_default_pips"   : 80,      "tp_default_pips": 160,
        "typical_daily_pips": 65,      "typical_atr_pips": 5.0,
        "yf_ticker"         : "NZDUSD=X",
        "sessions_best"     : ["SYDNEY", "LONDON", "NY_LONDON_OVL"],
        "kill_zones_best"   : ["LONDON_OPEN", "NY_OPEN"],
        "days_best"         : ["Tuesday", "Wednesday", "Thursday"],
        "timeframes_best"   : ["M15", "H1"],
        "timeframes_htf"    : ["H4", "D1"],
        "news_sensitive"    : ["RBNZ", "NZ_CPI", "NZ_GDP", "FOMC"],
        "correlation_pos"   : ["AUDUSDm", "EURUSDm"],
        "corr_usd"          : -0.70,
        "difficulty"        : "BEGINNER",
        "opportunity_rank"  : 11,
        "is_jpy": False, "is_synthetic": False, "confidence_min": 0.58,
    },

    "USDCADm": {
        "display"           : "USD / Canadian Dollar (Exness)",
        "broker"            : "EXNESS",
        "category"          : SymbolCategory.FOREX_MAJOR,
        "base"              : "USD",   "quote": "CAD",
        "pip_size"          : 0.0001,  "digits": 5,
        "contract_size"     : 100000,  "pip_value_lot1": 7.8,
        "min_lot"           : 0.001,   "max_lot": 10.0,  "lot_step": 0.001,
        "spread_typical"    : 1.0,     "spread_max": 5.0,
        "sl_default_pips"   : 80,      "tp_default_pips": 160,
        "typical_daily_pips": 75,      "typical_atr_pips": 5.5,
        "yf_ticker"         : "CAD=X",
        "sessions_best"     : ["NEW_YORK", "NY_LONDON_OVL"],
        "kill_zones_best"   : ["NY_OPEN"],
        "days_best"         : ["Tuesday", "Wednesday", "Thursday"],
        "timeframes_best"   : ["M15", "H1"],
        "timeframes_htf"    : ["H4", "D1"],
        "news_sensitive"    : ["BOC", "CA_CPI", "CA_GDP", "OIL_DATA", "FOMC"],
        "correlation_pos"   : ["USDJPYm"],
        "correlation_neg"   : ["EURUSDm", "AUDUSDm", "USOILm"],
        "corr_usd"          : 0.70,
        "pair_notes"        : "USD vs CAD — Inafuata Oil prices. Oil inakua → CAD inakua.",
        "difficulty"        : "BEGINNER",
        "opportunity_rank"  : 8,
        "is_jpy": False, "is_synthetic": False, "confidence_min": 0.58,
    },


    "XAGUSD": {
        "display"           : "Silver / US Dollar (Deriv)", "broker": "DERIV",
        "category"          : SymbolCategory.METAL,
        "base"              : "XAG",   "quote": "USD",
        "pip_size"          : 0.01,    "digits": 3,
        "contract_size"     : 5000.0,  "pip_value_lot1": 5.0,
        "min_lot"           : 0.001,   "max_lot": 5.0,   "lot_step": 0.001,
        "spread_typical"    : 2.5,     "spread_max": 12.0,
        "sl_default_pips"   : 200,     "tp_default_pips": 400,
        "typical_daily_pips": 200,     "typical_atr_pips": 20.0,
        "yf_ticker"         : "SI=F",
        "deriv_ws"          : "frxXAGUSD",
        "sessions_best"     : ["NY_LONDON_OVL", "NEW_YORK"],
        "timeframes_best"   : ["M15", "H1"],
        "difficulty"        : "ADVANCED", "opportunity_rank": 18,
        "is_commodity": True, "is_synthetic": False, "confidence_min": 0.62,
    },

    # ══════════════════════════════════════════════════════════════════════════
    # ══════════════════════════════════════════════════════════════════════════
    # 💱 FOREX MAJORS — Deriv (bila 'm')
    # ══════════════════════════════════════════════════════════════════════════

    "EURUSD": {
        "display"           : "Euro / US Dollar (Deriv)",
        "broker"            : "DERIV",
        "category"          : SymbolCategory.FOREX_MAJOR,
        "base"              : "EUR",   "quote": "USD",
        "pip_size"          : 0.0001,  "digits": 5,
        "contract_size"     : 100000,  "pip_value_lot1": 10.0,
        "min_lot"           : 0.001,   "max_lot": 5.0,   "lot_step": 0.001,
        "spread_typical"    : 1.0,     "spread_max": 5.0,
        "sl_default_pips"   : 80,      "tp_default_pips": 160,
        "typical_daily_pips": 80,      "typical_atr_pips": 6.0,
        "yf_ticker"         : "EURUSD=X",
        "deriv_ws"          : "frxEURUSD",
        "sessions_best"     : ["LONDON", "NY_LONDON_OVL"],
        "kill_zones_best"   : ["LONDON_OPEN", "NY_OPEN"],
        "days_best"         : ["Tuesday", "Wednesday", "Thursday"],
        "timeframes_best"   : ["M5", "M15", "H1"],
        "timeframes_htf"    : ["H4", "D1"],
        "difficulty"        : "BEGINNER",
        "opportunity_rank"  : 3,
        "is_jpy": False, "is_synthetic": False, "confidence_min": 0.58,
    },

    "GBPUSD": {
        "display"           : "GBP / US Dollar (Deriv)",
        "broker"            : "DERIV",
        "category"          : SymbolCategory.FOREX_MAJOR,
        "base"              : "GBP",   "quote": "USD",
        "pip_size"          : 0.0001,  "digits": 5,
        "contract_size"     : 100000,  "pip_value_lot1": 10.0,
        "min_lot"           : 0.001,   "max_lot": 5.0,   "lot_step": 0.001,
        "spread_typical"    : 1.5,     "spread_max": 7.0,
        "sl_default_pips"   : 100,     "tp_default_pips": 200,
        "typical_daily_pips": 100,     "typical_atr_pips": 8.0,
        "yf_ticker"         : "GBPUSD=X",
        "deriv_ws"          : "frxGBPUSD",
        "sessions_best"     : ["LONDON", "NY_LONDON_OVL"],
        "kill_zones_best"   : ["LONDON_OPEN", "NY_OPEN"],
        "days_best"         : ["Tuesday", "Wednesday", "Thursday"],
        "timeframes_best"   : ["M5", "M15", "H1"],
        "difficulty"        : "INTERMEDIATE",
        "opportunity_rank"  : 4,
        "is_jpy": False, "is_synthetic": False, "confidence_min": 0.58,
    },

    "USDJPY": {
        "display"           : "USD / Japanese Yen (Deriv)",
        "broker"            : "DERIV",
        "category"          : SymbolCategory.FOREX_MAJOR,
        "base"              : "USD",   "quote": "JPY",
        "pip_size"          : 0.01,    "digits": 3,
        "contract_size"     : 100000,  "pip_value_lot1": 6.6,
        "min_lot"           : 0.001,   "max_lot": 5.0,   "lot_step": 0.001,
        "spread_typical"    : 1.0,     "spread_max": 5.0,
        "sl_default_pips"   : 80,      "tp_default_pips": 160,
        "typical_daily_pips": 80,      "typical_atr_pips": 6.0,
        "yf_ticker"         : "JPY=X",
        "deriv_ws"          : "frxUSDJPY",
        "sessions_best"     : ["TOKYO", "NY_LONDON_OVL"],
        "kill_zones_best"   : ["TOKYO_OPEN", "NY_OPEN"],
        "days_best"         : ["Tuesday", "Wednesday", "Thursday"],
        "timeframes_best"   : ["M5", "M15", "H1"],
        "difficulty"        : "BEGINNER",
        "opportunity_rank"  : 5,
        "is_jpy": True, "is_synthetic": False, "confidence_min": 0.58,
    },

    "USDCHF": {
        "display"           : "USD / Swiss Franc (Deriv)",
        "broker"            : "DERIV",
        "category"          : SymbolCategory.FOREX_MAJOR,
        "base"              : "USD",   "quote": "CHF",
        "pip_size"          : 0.0001,  "digits": 5,
        "contract_size"     : 100000,  "pip_value_lot1": 11.0,
        "min_lot"           : 0.001,   "max_lot": 5.0,   "lot_step": 0.001,
        "spread_typical"    : 1.2,     "spread_max": 6.0,
        "sl_default_pips"   : 80,      "tp_default_pips": 160,
        "typical_daily_pips": 70,      "typical_atr_pips": 5.5,
        "yf_ticker"         : "CHF=X",
        "deriv_ws"          : "frxUSDCHF",
        "sessions_best"     : ["LONDON", "NY_LONDON_OVL"],
        "timeframes_best"   : ["M15", "H1"],
        "difficulty"        : "INTERMEDIATE",
        "opportunity_rank"  : 12,
        "is_jpy": False, "is_synthetic": False, "confidence_min": 0.58,
    },

    "AUDUSD": {
        "display"           : "AUD / US Dollar (Deriv)",
        "broker"            : "DERIV",
        "category"          : SymbolCategory.FOREX_MAJOR,
        "base"              : "AUD",   "quote": "USD",
        "pip_size"          : 0.0001,  "digits": 5,
        "contract_size"     : 100000,  "pip_value_lot1": 10.0,
        "min_lot"           : 0.001,   "max_lot": 5.0,   "lot_step": 0.001,
        "spread_typical"    : 1.2,     "spread_max": 6.0,
        "sl_default_pips"   : 80,      "tp_default_pips": 160,
        "typical_daily_pips": 70,      "typical_atr_pips": 5.5,
        "yf_ticker"         : "AUDUSD=X",
        "deriv_ws"          : "frxAUDUSD",
        "sessions_best"     : ["SYDNEY", "LONDON", "NY_LONDON_OVL"],
        "timeframes_best"   : ["M5", "M15", "H1"],
        "difficulty"        : "BEGINNER",
        "opportunity_rank"  : 7,
        "is_jpy": False, "is_synthetic": False, "confidence_min": 0.58,
    },

    "NZDUSD": {
        "display"           : "NZD / US Dollar (Deriv)",
        "broker"            : "DERIV",
        "category"          : SymbolCategory.FOREX_MAJOR,
        "base"              : "NZD",   "quote": "USD",
        "pip_size"          : 0.0001,  "digits": 5,
        "contract_size"     : 100000,  "pip_value_lot1": 10.0,
        "min_lot"           : 0.001,   "max_lot": 5.0,   "lot_step": 0.001,
        "spread_typical"    : 1.5,     "spread_max": 7.0,
        "sl_default_pips"   : 80,      "tp_default_pips": 160,
        "typical_daily_pips": 65,      "typical_atr_pips": 5.0,
        "yf_ticker"         : "NZDUSD=X",
        "deriv_ws"          : "frxNZDUSD",
        "sessions_best"     : ["SYDNEY", "LONDON"],
        "timeframes_best"   : ["M15", "H1"],
        "difficulty"        : "BEGINNER",
        "opportunity_rank"  : 11,
        "is_jpy": False, "is_synthetic": False, "confidence_min": 0.58,
    },

    "USDCAD": {
        "display"           : "USD / Canadian Dollar (Deriv)",
        "broker"            : "DERIV",
        "category"          : SymbolCategory.FOREX_MAJOR,
        "base"              : "USD",   "quote": "CAD",
        "pip_size"          : 0.0001,  "digits": 5,
        "contract_size"     : 100000,  "pip_value_lot1": 7.8,
        "min_lot"           : 0.001,   "max_lot": 5.0,   "lot_step": 0.001,
        "spread_typical"    : 1.2,     "spread_max": 6.0,
        "sl_default_pips"   : 80,      "tp_default_pips": 160,
        "typical_daily_pips": 75,      "typical_atr_pips": 5.5,
        "yf_ticker"         : "CAD=X",
        "deriv_ws"          : "frxUSDCAD",
        "sessions_best"     : ["NEW_YORK", "NY_LONDON_OVL"],
        "timeframes_best"   : ["M15", "H1"],
        "difficulty"        : "BEGINNER",
        "opportunity_rank"  : 8,
        "is_jpy": False, "is_synthetic": False, "confidence_min": 0.58,
    },

    # ══════════════════════════════════════════════════════════════════════════
    # 💱 FOREX MINORS — Exness
    # ══════════════════════════════════════════════════════════════════════════

    "EURGBPm": {
        "display"           : "EUR / GBP (Exness)",
        "broker"            : "EXNESS",
        "category"          : SymbolCategory.FOREX_MINOR,
        "base"              : "EUR",   "quote": "GBP",
        "pip_size"          : 0.0001,  "digits": 5,
        "contract_size"     : 100000,  "pip_value_lot1": 13.0,
        "min_lot"           : 0.001,   "max_lot": 10.0,  "lot_step": 0.001,
        "spread_typical"    : 1.0,     "spread_max": 5.0,
        "sl_default_pips"   : 60,      "tp_default_pips": 120,
        "typical_daily_pips": 55,      "typical_atr_pips": 4.0,
        "yf_ticker"         : "EURGBP=X",
        "sessions_best"     : ["LONDON"],
        "kill_zones_best"   : ["LONDON_OPEN"],
        "days_best"         : ["Tuesday", "Wednesday", "Thursday"],
        "timeframes_best"   : ["M15", "H1"],
        "timeframes_htf"    : ["H4", "D1"],
        "news_sensitive"    : ["ECB", "BOE", "EU_CPI", "UK_CPI"],
        "pair_notes"        : "EUR vs GBP — Inaonyesha nguvu ya Eurozone dhidi ya UK.",
        "difficulty"        : "INTERMEDIATE",
        "opportunity_rank"  : 15,
        "is_jpy": False, "is_synthetic": False, "confidence_min": 0.60,
    },

    "EURJPYm": {
        "display"           : "EUR / JPY (Exness)",
        "broker"            : "EXNESS",
        "category"          : SymbolCategory.FOREX_MINOR,
        "base"              : "EUR",   "quote": "JPY",
        "pip_size"          : 0.01,    "digits": 3,
        "contract_size"     : 100000,  "pip_value_lot1": 6.6,
        "min_lot"           : 0.001,   "max_lot": 10.0,  "lot_step": 0.001,
        "spread_typical"    : 1.5,     "spread_max": 7.0,
        "sl_default_pips"   : 100,     "tp_default_pips": 200,
        "typical_daily_pips": 100,     "typical_atr_pips": 8.0,
        "yf_ticker"         : "EURJPY=X",
        "sessions_best"     : ["LONDON", "NY_LONDON_OVL", "TOKYO"],
        "kill_zones_best"   : ["LONDON_OPEN", "NY_OPEN"],
        "days_best"         : ["Tuesday", "Wednesday", "Thursday"],
        "timeframes_best"   : ["M15", "H1"],
        "pair_notes"        : "EUR vs JPY — Inafuata risk sentiment. Risk-on → EURJPY inakua.",
        "difficulty"        : "INTERMEDIATE",
        "opportunity_rank"  : 13,
        "is_jpy": True, "is_synthetic": False, "confidence_min": 0.60,
    },

    "GBPJPYm": {
        "display"           : "GBP / JPY (Exness)",
        "broker"            : "EXNESS",
        "category"          : SymbolCategory.FOREX_MINOR,
        "base"              : "GBP",   "quote": "JPY",
        "pip_size"          : 0.01,    "digits": 3,
        "contract_size"     : 100000,  "pip_value_lot1": 6.6,
        "min_lot"           : 0.001,   "max_lot": 10.0,  "lot_step": 0.001,
        "spread_typical"    : 2.0,     "spread_max": 10.0,
        "sl_default_pips"   : 130,     "tp_default_pips": 260,
        "typical_daily_pips": 130,     "typical_atr_pips": 10.0,
        "yf_ticker"         : "GBPJPY=X",
        "sessions_best"     : ["LONDON", "NY_LONDON_OVL"],
        "kill_zones_best"   : ["LONDON_OPEN"],
        "days_best"         : ["Tuesday", "Wednesday", "Thursday"],
        "timeframes_best"   : ["M15", "H1"],
        "trading_tips"      : [
            "The Beast — GJ ina moves kubwa sana",
            "London Open inaweza kusababisha moves ya pips 100+ kwa dakika 30",
            "SL pana zaidi ya kawaida (ATR × 1.5 angalau)",
        ],
        "difficulty"        : "ADVANCED",
        "opportunity_rank"  : 9,
        "is_jpy": True, "is_synthetic": False, "confidence_min": 0.62,
    },

    "AUDJPYm": {
        "display"           : "AUD / JPY (Exness)", "broker": "EXNESS",
        "category"          : SymbolCategory.FOREX_MINOR,
        "base"              : "AUD",   "quote": "JPY",
        "pip_size"          : 0.01,    "digits": 3,
        "contract_size"     : 100000,  "pip_value_lot1": 6.6,
        "min_lot"           : 0.001,   "max_lot": 10.0,  "lot_step": 0.001,
        "spread_typical"    : 1.8,     "spread_max": 8.0,
        "sl_default_pips"   : 100,     "tp_default_pips": 200,
        "typical_daily_pips": 90,      "typical_atr_pips": 7.0,
        "yf_ticker"         : "AUDJPY=X",
        "sessions_best"     : ["TOKYO", "SYDNEY", "LONDON"],
        "kill_zones_best"   : ["TOKYO_OPEN", "LONDON_OPEN"],
        "timeframes_best"   : ["M15", "H1"],
        "pair_notes"        : "AUD vs JPY — Risk barometer. Risk-on → AUDJPY inakua.",
        "difficulty"        : "INTERMEDIATE", "opportunity_rank": 16,
        "is_jpy": True, "is_synthetic": False, "confidence_min": 0.60,
    },

    "EURAUDm": {
        "display"           : "EUR / AUD (Exness)", "broker": "EXNESS",
        "category"          : SymbolCategory.FOREX_MINOR,
        "base"              : "EUR",   "quote": "AUD",
        "pip_size"          : 0.0001,  "digits": 5,
        "contract_size"     : 100000,  "pip_value_lot1": 7.0,
        "min_lot"           : 0.001,   "max_lot": 10.0,  "lot_step": 0.001,
        "spread_typical"    : 2.0,     "spread_max": 9.0,
        "sl_default_pips"   : 100,     "tp_default_pips": 200,
        "typical_daily_pips": 90,      "typical_atr_pips": 7.0,
        "yf_ticker"         : "EURAUD=X",
        "sessions_best"     : ["LONDON", "SYDNEY"],
        "timeframes_best"   : ["M15", "H1"],
        "difficulty"        : "INTERMEDIATE", "opportunity_rank": 18,
        "is_jpy": False, "is_synthetic": False, "confidence_min": 0.60,
    },

    "GBPAUDm": {
        "display"           : "GBP / AUD (Exness)", "broker": "EXNESS",
        "category"          : SymbolCategory.FOREX_MINOR,
        "base"              : "GBP",   "quote": "AUD",
        "pip_size"          : 0.0001,  "digits": 5,
        "contract_size"     : 100000,  "pip_value_lot1": 7.0,
        "min_lot"           : 0.001,   "max_lot": 10.0,  "lot_step": 0.001,
        "spread_typical"    : 2.5,     "spread_max": 12.0,
        "sl_default_pips"   : 120,     "tp_default_pips": 240,
        "typical_daily_pips": 110,     "typical_atr_pips": 9.0,
        "yf_ticker"         : "GBPAUD=X",
        "sessions_best"     : ["LONDON", "SYDNEY"],
        "timeframes_best"   : ["M15", "H1"],
        "difficulty"        : "ADVANCED", "opportunity_rank": 20,
        "is_jpy": False, "is_synthetic": False, "confidence_min": 0.62,
    },

    "EURCADm": {
        "display"           : "EUR / CAD (Exness)", "broker": "EXNESS",
        "category"          : SymbolCategory.FOREX_MINOR,
        "base"              : "EUR",   "quote": "CAD",
        "pip_size"          : 0.0001,  "digits": 5,
        "contract_size"     : 100000,  "pip_value_lot1": 7.8,
        "min_lot"           : 0.001,   "max_lot": 10.0,  "lot_step": 0.001,
        "spread_typical"    : 1.8,     "spread_max": 8.0,
        "sl_default_pips"   : 90,      "tp_default_pips": 180,
        "typical_daily_pips": 80,      "typical_atr_pips": 6.0,
        "yf_ticker"         : "EURCAD=X",
        "sessions_best"     : ["LONDON", "NEW_YORK"],
        "timeframes_best"   : ["M15", "H1"],
        "difficulty"        : "INTERMEDIATE", "opportunity_rank": 19,
        "is_jpy": False, "is_synthetic": False, "confidence_min": 0.60,
    },

    "GBPCADm": {
        "display"           : "GBP / CAD (Exness)", "broker": "EXNESS",
        "category"          : SymbolCategory.FOREX_MINOR,
        "base"              : "GBP",   "quote": "CAD",
        "pip_size"          : 0.0001,  "digits": 5,
        "contract_size"     : 100000,  "pip_value_lot1": 7.8,
        "min_lot"           : 0.001,   "max_lot": 10.0,  "lot_step": 0.001,
        "spread_typical"    : 2.5,     "spread_max": 11.0,
        "sl_default_pips"   : 110,     "tp_default_pips": 220,
        "typical_daily_pips": 100,     "typical_atr_pips": 8.0,
        "yf_ticker"         : "GBPCAD=X",
        "sessions_best"     : ["LONDON", "NEW_YORK"],
        "timeframes_best"   : ["M15", "H1"],
        "difficulty"        : "ADVANCED", "opportunity_rank": 22,
        "is_jpy": False, "is_synthetic": False, "confidence_min": 0.62,
    },

    "CHFJPYm": {
        "display"           : "CHF / JPY (Exness)", "broker": "EXNESS",
        "category"          : SymbolCategory.FOREX_MINOR,
        "base"              : "CHF",   "quote": "JPY",
        "pip_size"          : 0.01,    "digits": 3,
        "contract_size"     : 100000,  "pip_value_lot1": 6.6,
        "min_lot"           : 0.001,   "max_lot": 10.0,  "lot_step": 0.001,
        "spread_typical"    : 2.5,     "spread_max": 12.0,
        "sl_default_pips"   : 110,     "tp_default_pips": 220,
        "typical_daily_pips": 95,      "typical_atr_pips": 7.5,
        "yf_ticker"         : "CHFJPY=X",
        "sessions_best"     : ["TOKYO", "LONDON"],
        "timeframes_best"   : ["M15", "H1"],
        "pair_notes"        : "CHF vs JPY — Safe haven vs Safe haven. Inasogea polepole.",
        "difficulty"        : "ADVANCED", "opportunity_rank": 25,
        "is_jpy": True, "is_synthetic": False, "confidence_min": 0.62,
    },

    "NZDJPYm": {
        "display"           : "NZD / JPY (Exness)", "broker": "EXNESS",
        "category"          : SymbolCategory.FOREX_MINOR,
        "base"              : "NZD",   "quote": "JPY",
        "pip_size"          : 0.01,    "digits": 3,
        "contract_size"     : 100000,  "pip_value_lot1": 6.6,
        "min_lot"           : 0.001,   "max_lot": 10.0,  "lot_step": 0.001,
        "spread_typical"    : 2.0,     "spread_max": 10.0,
        "sl_default_pips"   : 100,     "tp_default_pips": 200,
        "typical_daily_pips": 85,      "typical_atr_pips": 6.5,
        "yf_ticker"         : "NZDJPY=X",
        "sessions_best"     : ["TOKYO", "SYDNEY"],
        "timeframes_best"   : ["M15", "H1"],
        "difficulty"        : "INTERMEDIATE", "opportunity_rank": 24,
        "is_jpy": True, "is_synthetic": False, "confidence_min": 0.60,
    },

    "EURCHFm": {
        "display"           : "EUR / CHF (Exness)", "broker": "EXNESS",
        "category"          : SymbolCategory.FOREX_MINOR,
        "base"              : "EUR",   "quote": "CHF",
        "pip_size"          : 0.0001,  "digits": 5,
        "contract_size"     : 100000,  "pip_value_lot1": 11.0,
        "min_lot"           : 0.001,   "max_lot": 10.0,  "lot_step": 0.001,
        "spread_typical"    : 1.5,     "spread_max": 7.0,
        "sl_default_pips"   : 80,      "tp_default_pips": 160,
        "typical_daily_pips": 65,      "typical_atr_pips": 5.0,
        "yf_ticker"         : "EURCHF=X",
        "sessions_best"     : ["LONDON"],
        "timeframes_best"   : ["M15", "H1"],
        "difficulty"        : "INTERMEDIATE", "opportunity_rank": 23,
        "is_jpy": False, "is_synthetic": False, "confidence_min": 0.60,
    },

    "GBPCHFm": {
        "display"           : "GBP / CHF (Exness)", "broker": "EXNESS",
        "category"          : SymbolCategory.FOREX_MINOR,
        "base"              : "GBP",   "quote": "CHF",
        "pip_size"          : 0.0001,  "digits": 5,
        "contract_size"     : 100000,  "pip_value_lot1": 11.0,
        "min_lot"           : 0.001,   "max_lot": 10.0,  "lot_step": 0.001,
        "spread_typical"    : 2.5,     "spread_max": 11.0,
        "sl_default_pips"   : 110,     "tp_default_pips": 220,
        "typical_daily_pips": 95,      "typical_atr_pips": 7.5,
        "yf_ticker"         : "GBPCHF=X",
        "sessions_best"     : ["LONDON"],
        "timeframes_best"   : ["M15", "H1"],
        "difficulty"        : "ADVANCED", "opportunity_rank": 26,
        "is_jpy": False, "is_synthetic": False, "confidence_min": 0.62,
    },

    # Deriv Minors
    "EURGBP": {
        "display"           : "EUR / GBP (Deriv)", "broker": "DERIV",
        "category"          : SymbolCategory.FOREX_MINOR,
        "base"              : "EUR",   "quote": "GBP",
        "pip_size"          : 0.0001,  "digits": 5,
        "contract_size"     : 100000,  "pip_value_lot1": 13.0,
        "min_lot"           : 0.001,   "max_lot": 5.0,   "lot_step": 0.001,
        "spread_typical"    : 1.2,     "spread_max": 6.0,
        "sl_default_pips"   : 60,      "tp_default_pips": 120,
        "typical_daily_pips": 55,      "typical_atr_pips": 4.0,
        "yf_ticker"         : "EURGBP=X",
        "deriv_ws"          : "frxEURGBP",
        "sessions_best"     : ["LONDON"],
        "timeframes_best"   : ["M15", "H1"],
        "difficulty"        : "INTERMEDIATE", "opportunity_rank": 15,
        "is_jpy": False, "is_synthetic": False, "confidence_min": 0.60,
    },

    "EURJPY": {
        "display"           : "EUR / JPY (Deriv)", "broker": "DERIV",
        "category"          : SymbolCategory.FOREX_MINOR,
        "base"              : "EUR",   "quote": "JPY",
        "pip_size"          : 0.01,    "digits": 3,
        "contract_size"     : 100000,  "pip_value_lot1": 6.6,
        "min_lot"           : 0.001,   "max_lot": 5.0,   "lot_step": 0.001,
        "spread_typical"    : 2.0,     "spread_max": 9.0,
        "sl_default_pips"   : 100,     "tp_default_pips": 200,
        "typical_daily_pips": 100,     "typical_atr_pips": 8.0,
        "yf_ticker"         : "EURJPY=X",
        "deriv_ws"          : "frxEURJPY",
        "sessions_best"     : ["LONDON", "TOKYO"],
        "timeframes_best"   : ["M15", "H1"],
        "difficulty"        : "INTERMEDIATE", "opportunity_rank": 13,
        "is_jpy": True, "is_synthetic": False, "confidence_min": 0.60,
    },

    "GBPJPY": {
        "display"           : "GBP / JPY (Deriv)", "broker": "DERIV",
        "category"          : SymbolCategory.FOREX_MINOR,
        "base"              : "GBP",   "quote": "JPY",
        "pip_size"          : 0.01,    "digits": 3,
        "contract_size"     : 100000,  "pip_value_lot1": 6.6,
        "min_lot"           : 0.001,   "max_lot": 5.0,   "lot_step": 0.001,
        "spread_typical"    : 2.5,     "spread_max": 12.0,
        "sl_default_pips"   : 130,     "tp_default_pips": 260,
        "typical_daily_pips": 130,     "typical_atr_pips": 10.0,
        "yf_ticker"         : "GBPJPY=X",
        "deriv_ws"          : "frxGBPJPY",
        "sessions_best"     : ["LONDON"],
        "timeframes_best"   : ["M15", "H1"],
        "difficulty"        : "ADVANCED", "opportunity_rank": 9,
        "is_jpy": True, "is_synthetic": False, "confidence_min": 0.62,
    },

    "AUDJPY": {
        "display"           : "AUD / JPY (Deriv)", "broker": "DERIV",
        "category"          : SymbolCategory.FOREX_MINOR,
        "base"              : "AUD",   "quote": "JPY",
        "pip_size"          : 0.01,    "digits": 3,
        "contract_size"     : 100000,  "pip_value_lot1": 6.6,
        "min_lot"           : 0.001,   "max_lot": 5.0,   "lot_step": 0.001,
        "spread_typical"    : 2.0,     "spread_max": 9.0,
        "sl_default_pips"   : 100,     "tp_default_pips": 200,
        "typical_daily_pips": 90,      "typical_atr_pips": 7.0,
        "yf_ticker"         : "AUDJPY=X",
        "deriv_ws"          : "frxAUDJPY",
        "sessions_best"     : ["TOKYO", "SYDNEY"],
        "timeframes_best"   : ["M15", "H1"],
        "difficulty"        : "INTERMEDIATE", "opportunity_rank": 16,
        "is_jpy": True, "is_synthetic": False, "confidence_min": 0.60,
    },

    # ══════════════════════════════════════════════════════════════════════════
    # 💱 FOREX EXOTICS — Exness
    # ══════════════════════════════════════════════════════════════════════════

    "USDMXNm": {
        "display"           : "USD / Mexican Peso (Exness)", "broker": "EXNESS",
        "category"          : SymbolCategory.FOREX_EXOTIC,
        "base"              : "USD",   "quote": "MXN",
        "pip_size"          : 0.0001,  "digits": 4,
        "contract_size"     : 100000,  "pip_value_lot1": 5.5,
        "min_lot"           : 0.001,   "max_lot": 5.0,   "lot_step": 0.001,
        "spread_typical"    : 5.0,     "spread_max": 25.0,
        "sl_default_pips"   : 200,     "tp_default_pips": 400,
        "typical_daily_pips": 180,     "typical_atr_pips": 15.0,
        "yf_ticker"         : "MXN=X",
        "sessions_best"     : ["NEW_YORK"],
        "timeframes_best"   : ["H1", "H4"],
        "news_sensitive"    : ["BANXICO", "FOMC", "MX_GDP"],
        "trading_tips"      : ["Spread kubwa sana — lot ndogo", "Fuata risk sentiment"],
        "difficulty"        : "ADVANCED", "opportunity_rank": 35,
        "is_jpy": False, "is_synthetic": False, "confidence_min": 0.65,
    },

    "USDZARm": {
        "display"           : "USD / South African Rand (Exness)", "broker": "EXNESS",
        "category"          : SymbolCategory.FOREX_EXOTIC,
        "base"              : "USD",   "quote": "ZAR",
        "pip_size"          : 0.0001,  "digits": 4,
        "contract_size"     : 100000,  "pip_value_lot1": 5.2,
        "min_lot"           : 0.001,   "max_lot": 5.0,   "lot_step": 0.001,
        "spread_typical"    : 8.0,     "spread_max": 40.0,
        "sl_default_pips"   : 300,     "tp_default_pips": 600,
        "typical_daily_pips": 250,     "typical_atr_pips": 20.0,
        "yf_ticker"         : "ZAR=X",
        "sessions_best"     : ["LONDON", "NEW_YORK"],
        "timeframes_best"   : ["H1", "H4"],
        "trading_tips"      : ["Hatari sana — spread kubwa mno", "Inafaa swing trading tu"],
        "difficulty"        : "EXPERT", "opportunity_rank": 40,
        "is_jpy": False, "is_synthetic": False, "confidence_min": 0.70,
    },

    "USDSEKm": {
        "display"           : "USD / Swedish Krona (Exness)", "broker": "EXNESS",
        "category"          : SymbolCategory.FOREX_EXOTIC,
        "base"              : "USD",   "quote": "SEK",
        "pip_size"          : 0.0001,  "digits": 4,
        "contract_size"     : 100000,  "pip_value_lot1": 9.5,
        "min_lot"           : 0.001,   "max_lot": 5.0,   "lot_step": 0.001,
        "spread_typical"    : 6.0,     "spread_max": 30.0,
        "sl_default_pips"   : 200,     "tp_default_pips": 400,
        "typical_daily_pips": 170,     "typical_atr_pips": 14.0,
        "yf_ticker"         : "SEK=X",
        "sessions_best"     : ["LONDON"],
        "timeframes_best"   : ["H1", "H4"],
        "difficulty"        : "ADVANCED", "opportunity_rank": 36,
        "is_jpy": False, "is_synthetic": False, "confidence_min": 0.65,
    },

    "USDNOKm": {
        "display"           : "USD / Norwegian Krone (Exness)", "broker": "EXNESS",
        "category"          : SymbolCategory.FOREX_EXOTIC,
        "base"              : "USD",   "quote": "NOK",
        "pip_size"          : 0.0001,  "digits": 4,
        "contract_size"     : 100000,  "pip_value_lot1": 9.2,
        "min_lot"           : 0.001,   "max_lot": 5.0,   "lot_step": 0.001,
        "spread_typical"    : 7.0,     "spread_max": 35.0,
        "sl_default_pips"   : 200,     "tp_default_pips": 400,
        "typical_daily_pips": 160,     "typical_atr_pips": 13.0,
        "yf_ticker"         : "NOK=X",
        "sessions_best"     : ["LONDON"],
        "timeframes_best"   : ["H1", "H4"],
        "difficulty"        : "ADVANCED", "opportunity_rank": 37,
        "is_jpy": False, "is_synthetic": False, "confidence_min": 0.65,
    },

    "EURPLNm": {
        "display"           : "EUR / Polish Zloty (Exness)", "broker": "EXNESS",
        "category"          : SymbolCategory.FOREX_EXOTIC,
        "base"              : "EUR",   "quote": "PLN",
        "pip_size"          : 0.0001,  "digits": 4,
        "contract_size"     : 100000,  "pip_value_lot1": 2.5,
        "min_lot"           : 0.001,   "max_lot": 5.0,   "lot_step": 0.001,
        "spread_typical"    : 5.0,     "spread_max": 25.0,
        "sl_default_pips"   : 200,     "tp_default_pips": 400,
        "typical_daily_pips": 150,     "typical_atr_pips": 12.0,
        "sessions_best"     : ["LONDON"],
        "timeframes_best"   : ["H1", "H4"],
        "difficulty"        : "ADVANCED", "opportunity_rank": 38,
        "is_jpy": False, "is_synthetic": False, "confidence_min": 0.65,
    },

    "USDTRYm": {
        "display"           : "USD / Turkish Lira (Exness)", "broker": "EXNESS",
        "category"          : SymbolCategory.FOREX_EXOTIC,
        "base"              : "USD",   "quote": "TRY",
        "pip_size"          : 0.0001,  "digits": 4,
        "contract_size"     : 100000,  "pip_value_lot1": 3.0,
        "min_lot"           : 0.001,   "max_lot": 3.0,   "lot_step": 0.001,
        "spread_typical"    : 10.0,    "spread_max": 50.0,
        "sl_default_pips"   : 400,     "tp_default_pips": 800,
        "typical_daily_pips": 300,     "typical_atr_pips": 25.0,
        "trading_tips"      : [
            "USDTRY inashuka kila mwaka kwa upande wa TRY — fuata macro tu",
            "Spread kubwa SANA — hatari kwa intraday",
        ],
        "difficulty"        : "EXPERT", "opportunity_rank": 42,
        "is_jpy": False, "is_synthetic": False, "confidence_min": 0.70,
    },

    "USDSGDm": {
        "display"           : "USD / Singapore Dollar (Exness)", "broker": "EXNESS",
        "category"          : SymbolCategory.FOREX_EXOTIC,
        "base"              : "USD",   "quote": "SGD",
        "pip_size"          : 0.0001,  "digits": 5,
        "contract_size"     : 100000,  "pip_value_lot1": 7.4,
        "min_lot"           : 0.001,   "max_lot": 5.0,   "lot_step": 0.001,
        "spread_typical"    : 4.0,     "spread_max": 20.0,
        "sl_default_pips"   : 150,     "tp_default_pips": 300,
        "typical_daily_pips": 120,     "typical_atr_pips": 10.0,
        "sessions_best"     : ["TOKYO", "LONDON"],
        "timeframes_best"   : ["H1", "H4"],
        "difficulty"        : "ADVANCED", "opportunity_rank": 39,
        "is_jpy": False, "is_synthetic": False, "confidence_min": 0.65,
    },

    # ══════════════════════════════════════════════════════════════════════════
    # 📊 INDICES — Exness
    # ══════════════════════════════════════════════════════════════════════════

    "USTECHm": {
        "display"           : "US Technology 100 / Nasdaq (Exness)",
        "broker"            : "EXNESS",
        "category"          : SymbolCategory.INDEX,
        "base"              : "NAS100","quote": "USD",
        "pip_size"          : 1.0,     "digits": 2,
        "contract_size"     : 1.0,     "pip_value_lot1": 1.0,
        "min_lot"           : 0.001,   "max_lot": 5.0,   "lot_step": 0.001,
        "spread_typical"    : 1.5,     "spread_max": 8.0,
        "sl_default_pips"   : 200,     "tp_default_pips": 400,
        "sl_atr_mult"       : 1.2,     "tp_rr_default": 2.0,
        "trailing_pips"     : 150,     "breakeven_pips": 100,
        "typical_daily_pips": 200,     "typical_atr_pips": 18.0,
        "yf_ticker"         : "NQ=F",  "deriv_ws": None,
        "sessions_best"     : ["NEW_YORK", "NY_LONDON_OVL"],
        "sessions_avoid"    : ["TOKYO", "OFF_PEAK"],
        "kill_zones_best"   : ["NY_OPEN", "SILVER_BULLET_2"],
        "days_best"         : ["Tuesday", "Wednesday", "Thursday"],
        "days_avoid"        : ["Friday_afternoon"],
        "timeframes_best"   : ["M5", "M15", "H1"],
        "timeframes_htf"    : ["H4", "D1"],
        "news_sensitive"    : ["FOMC", "CPI_US", "GDP_US", "NFP",
                               "TECH_EARNINGS", "FED_SPEAK"],
        "correlation_pos"   : ["SPX500m", "US30m"],
        "correlation_neg"   : ["XAUUSDm", "USDJPYm"],
        "pair_notes"        : (
            "Nasdaq 100 inafuata Tech giants: AAPL, MSFT, GOOGL, NVDA, META. "
            "Fed policy ina athari kubwa — rates zinapanda → Tech inashuka."
        ),
        "trading_tips"      : [
            "NY Open ni wakati bora kabisa — volume kubwa sana",
            "Earnings ya Apple/Microsoft zinabadilisha mwelekeo",
            "FOMC inaweza kusababisha moves za pips 500+",
            "Correlation na VIX — VIX inakua → Nasdaq inashuka",
        ],
        "difficulty"        : "INTERMEDIATE",
        "opportunity_rank"  : 6,
        "is_index": True, "is_synthetic": False, "confidence_min": 0.62,
    },

    "US30m": {
        "display"           : "US Wall Street 30 / Dow Jones (Exness)",
        "broker"            : "EXNESS",
        "category"          : SymbolCategory.INDEX,
        "base"              : "DJ30",  "quote": "USD",
        "pip_size"          : 1.0,     "digits": 2,
        "contract_size"     : 1.0,     "pip_value_lot1": 1.0,
        "min_lot"           : 0.001,   "max_lot": 5.0,   "lot_step": 0.001,
        "spread_typical"    : 2.0,     "spread_max": 10.0,
        "sl_default_pips"   : 200,     "tp_default_pips": 400,
        "typical_daily_pips": 220,     "typical_atr_pips": 20.0,
        "yf_ticker"         : "YM=F",
        "sessions_best"     : ["NEW_YORK", "NY_LONDON_OVL"],
        "kill_zones_best"   : ["NY_OPEN"],
        "days_best"         : ["Tuesday", "Wednesday", "Thursday"],
        "timeframes_best"   : ["M5", "M15", "H1"],
        "timeframes_htf"    : ["H4", "D1"],
        "news_sensitive"    : ["FOMC", "NFP", "CPI_US", "GDP_US"],
        "correlation_pos"   : ["USTECHm", "SPX500m"],
        "difficulty"        : "INTERMEDIATE",
        "opportunity_rank"  : 7,
        "is_index": True, "is_synthetic": False, "confidence_min": 0.62,
    },

    "SPX500m": {
        "display"           : "S&P 500 (Exness)", "broker": "EXNESS",
        "category"          : SymbolCategory.INDEX,
        "base"              : "SPX",   "quote": "USD",
        "pip_size"          : 0.1,     "digits": 2,
        "contract_size"     : 1.0,     "pip_value_lot1": 1.0,
        "min_lot"           : 0.001,   "max_lot": 5.0,   "lot_step": 0.001,
        "spread_typical"    : 0.5,     "spread_max": 3.0,
        "sl_default_pips"   : 150,     "tp_default_pips": 300,
        "typical_daily_pips": 150,     "typical_atr_pips": 14.0,
        "yf_ticker"         : "ES=F",
        "sessions_best"     : ["NEW_YORK", "NY_LONDON_OVL"],
        "kill_zones_best"   : ["NY_OPEN"],
        "timeframes_best"   : ["M5", "M15", "H1"],
        "difficulty"        : "INTERMEDIATE", "opportunity_rank": 8,
        "is_index": True, "is_synthetic": False, "confidence_min": 0.62,
    },

    "UK100m": {
        "display"           : "UK 100 / FTSE 100 (Exness)", "broker": "EXNESS",
        "category"          : SymbolCategory.INDEX,
        "base"              : "FTSE",  "quote": "GBP",
        "pip_size"          : 1.0,     "digits": 2,
        "contract_size"     : 1.0,     "pip_value_lot1": 1.28,
        "min_lot"           : 0.001,   "max_lot": 5.0,   "lot_step": 0.001,
        "spread_typical"    : 1.5,     "spread_max": 8.0,
        "sl_default_pips"   : 150,     "tp_default_pips": 300,
        "typical_daily_pips": 150,     "typical_atr_pips": 13.0,
        "yf_ticker"         : "^FTSE",
        "sessions_best"     : ["LONDON", "NY_LONDON_OVL"],
        "kill_zones_best"   : ["LONDON_OPEN"],
        "timeframes_best"   : ["M5", "M15", "H1"],
        "difficulty"        : "INTERMEDIATE", "opportunity_rank": 14,
        "is_index": True, "is_synthetic": False, "confidence_min": 0.62,
    },

    "GER40m": {
        "display"           : "Germany 40 / DAX (Exness)", "broker": "EXNESS",
        "category"          : SymbolCategory.INDEX,
        "base"              : "DAX",   "quote": "EUR",
        "pip_size"          : 1.0,     "digits": 2,
        "contract_size"     : 1.0,     "pip_value_lot1": 1.09,
        "min_lot"           : 0.001,   "max_lot": 5.0,   "lot_step": 0.001,
        "spread_typical"    : 1.5,     "spread_max": 8.0,
        "sl_default_pips"   : 200,     "tp_default_pips": 400,
        "typical_daily_pips": 200,     "typical_atr_pips": 18.0,
        "yf_ticker"         : "^GDAXI",
        "sessions_best"     : ["LONDON", "NY_LONDON_OVL"],
        "kill_zones_best"   : ["LONDON_OPEN"],
        "timeframes_best"   : ["M5", "M15", "H1"],
        "difficulty"        : "INTERMEDIATE", "opportunity_rank": 13,
        "is_index": True, "is_synthetic": False, "confidence_min": 0.62,
    },

    "FRA40m": {
        "display"           : "France 40 / CAC 40 (Exness)", "broker": "EXNESS",
        "category"          : SymbolCategory.INDEX,
        "base"              : "CAC",   "quote": "EUR",
        "pip_size"          : 1.0,     "digits": 2,
        "contract_size"     : 1.0,     "pip_value_lot1": 1.09,
        "min_lot"           : 0.001,   "max_lot": 5.0,   "lot_step": 0.001,
        "spread_typical"    : 2.0,     "spread_max": 10.0,
        "sl_default_pips"   : 200,     "tp_default_pips": 400,
        "typical_daily_pips": 180,     "typical_atr_pips": 16.0,
        "yf_ticker"         : "^FCHI",
        "sessions_best"     : ["LONDON"],
        "timeframes_best"   : ["M15", "H1"],
        "difficulty"        : "INTERMEDIATE", "opportunity_rank": 21,
        "is_index": True, "is_synthetic": False, "confidence_min": 0.63,
    },

    "JP225m": {
        "display"           : "Japan 225 / Nikkei 225 (Exness)", "broker": "EXNESS",
        "category"          : SymbolCategory.INDEX,
        "base"              : "NKY",   "quote": "JPY",
        "pip_size"          : 1.0,     "digits": 2,
        "contract_size"     : 1.0,     "pip_value_lot1": 0.007,
        "min_lot"           : 0.001,   "max_lot": 5.0,   "lot_step": 0.001,
        "spread_typical"    : 3.0,     "spread_max": 15.0,
        "sl_default_pips"   : 300,     "tp_default_pips": 600,
        "typical_daily_pips": 250,     "typical_atr_pips": 22.0,
        "yf_ticker"         : "^N225",
        "sessions_best"     : ["TOKYO"],
        "kill_zones_best"   : ["TOKYO_OPEN"],
        "timeframes_best"   : ["M15", "H1"],
        "pair_notes"        : "Nikkei inafuata USDJPY — USDJPY inakua → Nikkei inakua.",
        "difficulty"        : "INTERMEDIATE", "opportunity_rank": 17,
        "is_index": True, "is_jpy": True, "is_synthetic": False, "confidence_min": 0.63,
    },

    "AUS200m": {
        "display"           : "Australia 200 / ASX 200 (Exness)", "broker": "EXNESS",
        "category"          : SymbolCategory.INDEX,
        "base"              : "ASX",   "quote": "AUD",
        "pip_size"          : 1.0,     "digits": 2,
        "contract_size"     : 1.0,     "pip_value_lot1": 0.65,
        "min_lot"           : 0.001,   "max_lot": 5.0,   "lot_step": 0.001,
        "spread_typical"    : 2.0,     "spread_max": 10.0,
        "sl_default_pips"   : 150,     "tp_default_pips": 300,
        "typical_daily_pips": 130,     "typical_atr_pips": 12.0,
        "yf_ticker"         : "^AXJO",
        "sessions_best"     : ["SYDNEY"],
        "timeframes_best"   : ["M15", "H1"],
        "difficulty"        : "INTERMEDIATE", "opportunity_rank": 22,
        "is_index": True, "is_synthetic": False, "confidence_min": 0.63,
    },

    "HK50m": {
        "display"           : "Hong Kong 50 / Hang Seng (Exness)", "broker": "EXNESS",
        "category"          : SymbolCategory.INDEX,
        "base"              : "HSI",   "quote": "HKD",
        "pip_size"          : 1.0,     "digits": 2,
        "contract_size"     : 1.0,     "pip_value_lot1": 0.13,
        "min_lot"           : 0.001,   "max_lot": 5.0,   "lot_step": 0.001,
        "spread_typical"    : 4.0,     "spread_max": 20.0,
        "sl_default_pips"   : 250,     "tp_default_pips": 500,
        "typical_daily_pips": 220,     "typical_atr_pips": 20.0,
        "yf_ticker"         : "^HSI",
        "sessions_best"     : ["TOKYO"],
        "timeframes_best"   : ["M15", "H1"],
        "difficulty"        : "ADVANCED", "opportunity_rank": 27,
        "is_index": True, "is_synthetic": False, "confidence_min": 0.65,
    },

    # Deriv Indices
    "USTECH": {
        "display"           : "US Tech 100 / Nasdaq (Deriv)", "broker": "DERIV",
        "category"          : SymbolCategory.INDEX,
        "base"              : "NAS100","quote": "USD",
        "pip_size"          : 1.0,     "digits": 2,
        "contract_size"     : 1.0,     "pip_value_lot1": 1.0,
        "min_lot"           : 0.001,   "max_lot": 3.0,   "lot_step": 0.001,
        "spread_typical"    : 2.0,     "spread_max": 10.0,
        "sl_default_pips"   : 200,     "tp_default_pips": 400,
        "typical_daily_pips": 200,     "typical_atr_pips": 18.0,
        "yf_ticker"         : "NQ=F",
        "deriv_ws"          : "OTC_NDX",
        "sessions_best"     : ["NEW_YORK", "NY_LONDON_OVL"],
        "timeframes_best"   : ["M5", "M15", "H1"],
        "difficulty"        : "INTERMEDIATE", "opportunity_rank": 6,
        "is_index": True, "is_synthetic": False, "confidence_min": 0.62,
    },

    "US30": {
        "display"           : "US Wall St 30 / Dow Jones (Deriv)", "broker": "DERIV",
        "category"          : SymbolCategory.INDEX,
        "base"              : "DJ30",  "quote": "USD",
        "pip_size"          : 1.0,     "digits": 2,
        "contract_size"     : 1.0,     "pip_value_lot1": 1.0,
        "min_lot"           : 0.001,   "max_lot": 3.0,   "lot_step": 0.001,
        "spread_typical"    : 2.5,     "spread_max": 12.0,
        "sl_default_pips"   : 200,     "tp_default_pips": 400,
        "typical_daily_pips": 220,     "typical_atr_pips": 20.0,
        "deriv_ws"          : "OTC_DJI",
        "sessions_best"     : ["NEW_YORK"],
        "timeframes_best"   : ["M5", "M15", "H1"],
        "difficulty"        : "INTERMEDIATE", "opportunity_rank": 7,
        "is_index": True, "is_synthetic": False, "confidence_min": 0.62,
    },

    "SPX500": {
        "display"           : "S&P 500 (Deriv)", "broker": "DERIV",
        "category"          : SymbolCategory.INDEX,
        "base"              : "SPX",   "quote": "USD",
        "pip_size"          : 0.1,     "digits": 2,
        "contract_size"     : 1.0,     "pip_value_lot1": 1.0,
        "min_lot"           : 0.001,   "max_lot": 3.0,   "lot_step": 0.001,
        "spread_typical"    : 0.8,     "spread_max": 4.0,
        "sl_default_pips"   : 150,     "tp_default_pips": 300,
        "typical_daily_pips": 150,
        "deriv_ws"          : "OTC_SPC",
        "sessions_best"     : ["NEW_YORK"],
        "timeframes_best"   : ["M5", "M15", "H1"],
        "difficulty"        : "INTERMEDIATE", "opportunity_rank": 8,
        "is_index": True, "is_synthetic": False, "confidence_min": 0.62,
    },

    "UK100": {
        "display"           : "UK 100 / FTSE 100 (Deriv)", "broker": "DERIV",
        "category"          : SymbolCategory.INDEX,
        "base"              : "FTSE",  "quote": "GBP",
        "pip_size"          : 1.0,     "digits": 2,
        "contract_size"     : 1.0,     "pip_value_lot1": 1.28,
        "min_lot"           : 0.001,   "max_lot": 3.0,   "lot_step": 0.001,
        "spread_typical"    : 2.0,     "spread_max": 10.0,
        "sl_default_pips"   : 150,     "tp_default_pips": 300,
        "typical_daily_pips": 150,
        "deriv_ws"          : "OTC_UKX",
        "sessions_best"     : ["LONDON"],
        "timeframes_best"   : ["M15", "H1"],
        "difficulty"        : "INTERMEDIATE", "opportunity_rank": 14,
        "is_index": True, "is_synthetic": False, "confidence_min": 0.62,
    },

    "GER40": {
        "display"           : "Germany 40 / DAX (Deriv)", "broker": "DERIV",
        "category"          : SymbolCategory.INDEX,
        "base"              : "DAX",   "quote": "EUR",
        "pip_size"          : 1.0,     "digits": 2,
        "contract_size"     : 1.0,     "pip_value_lot1": 1.09,
        "min_lot"           : 0.001,   "max_lot": 3.0,   "lot_step": 0.001,
        "spread_typical"    : 2.0,     "spread_max": 10.0,
        "sl_default_pips"   : 200,     "tp_default_pips": 400,
        "typical_daily_pips": 200,
        "deriv_ws"          : "OTC_DAX",
        "sessions_best"     : ["LONDON"],
        "timeframes_best"   : ["M15", "H1"],
        "difficulty"        : "INTERMEDIATE", "opportunity_rank": 13,
        "is_index": True, "is_synthetic": False, "confidence_min": 0.62,
    },

    # ══════════════════════════════════════════════════════════════════════════
    # ⚡ ENERGY — Exness na Deriv
    # ══════════════════════════════════════════════════════════════════════════

    "USOILm": {
        "display"           : "US Crude Oil / WTI (Exness)", "broker": "EXNESS",
        "category"          : SymbolCategory.ENERGY,
        "base"              : "WTI",   "quote": "USD",
        "pip_size"          : 0.01,    "digits": 3,
        "contract_size"     : 100.0,   "pip_value_lot1": 1.0,
        "min_lot"           : 0.001,   "max_lot": 10.0,  "lot_step": 0.001,
        "spread_typical"    : 3.0,     "spread_max": 15.0,
        "sl_default_pips"   : 200,     "tp_default_pips": 400,
        "typical_daily_pips": 200,     "typical_atr_pips": 18.0,
        "yf_ticker"         : "CL=F",
        "sessions_best"     : ["NEW_YORK", "NY_LONDON_OVL"],
        "kill_zones_best"   : ["NY_OPEN"],
        "days_best"         : ["Wednesday"],  # EIA inventory report
        "timeframes_best"   : ["M15", "H1"],
        "news_sensitive"    : ["EIA_INVENTORY", "OPEC", "API_CRUDE", "GEOPOLITICS"],
        "trading_tips"      : [
            "EIA Crude Oil Inventory (Jumatano) ni tukio kubwa sana",
            "OPEC meetings zinabadilisha bei kwa wiki nzima",
            "Fuata USDCAD — correlation ni ya inverse",
        ],
        "difficulty"        : "INTERMEDIATE", "opportunity_rank": 11,
        "is_energy": True, "is_commodity": True, "is_synthetic": False,
        "confidence_min"    : 0.63,
    },

    "UKOILm": {
        "display"           : "UK Brent Crude Oil (Exness)", "broker": "EXNESS",
        "category"          : SymbolCategory.ENERGY,
        "base"              : "BRENT", "quote": "USD",
        "pip_size"          : 0.01,    "digits": 3,
        "contract_size"     : 100.0,   "pip_value_lot1": 1.0,
        "min_lot"           : 0.001,   "max_lot": 10.0,  "lot_step": 0.001,
        "spread_typical"    : 3.5,     "spread_max": 18.0,
        "sl_default_pips"   : 200,     "tp_default_pips": 400,
        "typical_daily_pips": 190,     "typical_atr_pips": 17.0,
        "yf_ticker"         : "BZ=F",
        "sessions_best"     : ["LONDON", "NY_LONDON_OVL"],
        "kill_zones_best"   : ["LONDON_OPEN"],
        "timeframes_best"   : ["M15", "H1"],
        "news_sensitive"    : ["OPEC", "EIA_INVENTORY", "GEOPOLITICS"],
        "difficulty"        : "INTERMEDIATE", "opportunity_rank": 12,
        "is_energy": True, "is_commodity": True, "is_synthetic": False,
        "confidence_min"    : 0.63,
    },

    "XNGUSDm": {
        "display"           : "Natural Gas (Exness)", "broker": "EXNESS",
        "category"          : SymbolCategory.ENERGY,
        "base"              : "NATGAS","quote": "USD",
        "pip_size"          : 0.001,   "digits": 4,
        "contract_size"     : 10000.0, "pip_value_lot1": 1.0,
        "min_lot"           : 0.001,   "max_lot": 10.0,  "lot_step": 0.001,
        "spread_typical"    : 5.0,     "spread_max": 25.0,
        "sl_default_pips"   : 300,     "tp_default_pips": 600,
        "typical_daily_pips": 280,     "typical_atr_pips": 25.0,
        "yf_ticker"         : "NG=F",
        "sessions_best"     : ["NEW_YORK"],
        "days_best"         : ["Thursday"],  # EIA Natural Gas report
        "timeframes_best"   : ["H1", "H4"],
        "news_sensitive"    : ["EIA_NATGAS", "WEATHER", "WINTER_DEMAND"],
        "trading_tips"      : ["Volatility kubwa sana — hatari. Lot ndogo mno."],
        "difficulty"        : "EXPERT", "opportunity_rank": 30,
        "is_energy": True, "is_commodity": True, "is_synthetic": False,
        "confidence_min"    : 0.65,
    },

    "USOil": {
        "display"           : "US Crude Oil / WTI (Deriv)", "broker": "DERIV",
        "category"          : SymbolCategory.ENERGY,
        "base"              : "WTI",   "quote": "USD",
        "pip_size"          : 0.01,    "digits": 3,
        "contract_size"     : 100.0,   "pip_value_lot1": 1.0,
        "min_lot"           : 0.001,   "max_lot": 5.0,   "lot_step": 0.001,
        "spread_typical"    : 4.0,     "spread_max": 20.0,
        "sl_default_pips"   : 200,     "tp_default_pips": 400,
        "typical_daily_pips": 200,
        "deriv_ws"          : "OTC_USOIL",
        "sessions_best"     : ["NEW_YORK"],
        "timeframes_best"   : ["M15", "H1"],
        "difficulty"        : "INTERMEDIATE", "opportunity_rank": 11,
        "is_energy": True, "is_synthetic": False, "confidence_min": 0.63,
    },

    "UKOil": {
        "display"           : "UK Brent Crude Oil (Deriv)", "broker": "DERIV",
        "category"          : SymbolCategory.ENERGY,
        "base"              : "BRENT", "quote": "USD",
        "pip_size"          : 0.01,    "digits": 3,
        "contract_size"     : 100.0,   "pip_value_lot1": 1.0,
        "min_lot"           : 0.001,   "max_lot": 5.0,   "lot_step": 0.001,
        "spread_typical"    : 4.5,     "spread_max": 22.0,
        "sl_default_pips"   : 200,     "tp_default_pips": 400,
        "typical_daily_pips": 190,
        "deriv_ws"          : "OTC_BRENTOIL",
        "sessions_best"     : ["LONDON"],
        "timeframes_best"   : ["M15", "H1"],
        "difficulty"        : "INTERMEDIATE", "opportunity_rank": 12,
        "is_energy": True, "is_synthetic": False, "confidence_min": 0.63,
    },

    # ══════════════════════════════════════════════════════════════════════════
    # ₿ CRYPTO — Exness na Deriv
    # ══════════════════════════════════════════════════════════════════════════

    "BTCUSDm": {
        "display"           : "Bitcoin / US Dollar (Exness)", "broker": "EXNESS",
        "category"          : SymbolCategory.CRYPTO,
        "base"              : "BTC",   "quote": "USD",
        "pip_size"          : 1.0,     "digits": 2,
        "contract_size"     : 1.0,     "pip_value_lot1": 1.0,
        "min_lot"           : 0.001,   "max_lot": 2.0,   "lot_step": 0.001,
        "spread_typical"    : 15.0,    "spread_max": 80.0,
        "sl_default_pips"   : 500,     "tp_default_pips": 1000,
        "sl_atr_mult"       : 1.5,     "tp_rr_default": 2.0,
        "trailing_pips"     : 350,     "breakeven_pips": 250,
        "typical_daily_pips": 1500,    "typical_atr_pips": 150.0,
        "yf_ticker"         : "BTC-USD",
        "sessions_best"     : ["NEW_YORK", "NY_LONDON_OVL"],
        "kill_zones_best"   : ["NY_OPEN"],
        "days_best"         : ["Tuesday", "Wednesday", "Thursday"],
        "timeframes_best"   : ["M15", "H1", "H4"],
        "timeframes_htf"    : ["H4", "D1"],
        "news_sensitive"    : ["SEC_CRYPTO", "ETF_BTC", "FED_POLICY",
                               "EXCHANGE_HACK", "REGULATORY"],
        "trading_tips"      : [
            "Bitcoin inaweza kusogea pips 3000+ kwa siku moja",
            "Lot lazima iwe ndogo sana — 0.001 kwa account ndogo",
            "Correlation na USTECHm ni kubwa — fuata Nasdaq",
            "Halving events zinabadilisha trend ya mwaka mzima",
        ],
        "difficulty"        : "ADVANCED",
        "opportunity_rank"  : 10,
        "is_crypto": True, "is_synthetic": False, "confidence_min": 0.65,
    },

    "ETHUSDm": {
        "display"           : "Ethereum / US Dollar (Exness)", "broker": "EXNESS",
        "category"          : SymbolCategory.CRYPTO,
        "base"              : "ETH",   "quote": "USD",
        "pip_size"          : 0.1,     "digits": 2,
        "contract_size"     : 1.0,     "pip_value_lot1": 1.0,
        "min_lot"           : 0.001,   "max_lot": 5.0,   "lot_step": 0.001,
        "spread_typical"    : 5.0,     "spread_max": 30.0,
        "sl_default_pips"   : 400,     "tp_default_pips": 800,
        "typical_daily_pips": 800,     "typical_atr_pips": 80.0,
        "yf_ticker"         : "ETH-USD",
        "sessions_best"     : ["NEW_YORK", "NY_LONDON_OVL"],
        "timeframes_best"   : ["M15", "H1", "H4"],
        "difficulty"        : "ADVANCED", "opportunity_rank": 15,
        "is_crypto": True, "is_synthetic": False, "confidence_min": 0.65,
    },

    "LTCUSDm": {
        "display"           : "Litecoin / US Dollar (Exness)", "broker": "EXNESS",
        "category"          : SymbolCategory.CRYPTO,
        "base"              : "LTC",   "quote": "USD",
        "pip_size"          : 0.01,    "digits": 3,
        "contract_size"     : 1.0,     "pip_value_lot1": 1.0,
        "min_lot"           : 0.001,   "max_lot": 10.0,  "lot_step": 0.001,
        "spread_typical"    : 3.0,     "spread_max": 15.0,
        "sl_default_pips"   : 300,     "tp_default_pips": 600,
        "typical_daily_pips": 500,
        "yf_ticker"         : "LTC-USD",
        "sessions_best"     : ["NEW_YORK"],
        "timeframes_best"   : ["H1", "H4"],
        "difficulty"        : "ADVANCED", "opportunity_rank": 25,
        "is_crypto": True, "is_synthetic": False, "confidence_min": 0.65,
    },

    "XRPUSDm": {
        "display"           : "Ripple / US Dollar (Exness)", "broker": "EXNESS",
        "category"          : SymbolCategory.CRYPTO,
        "base"              : "XRP",   "quote": "USD",
        "pip_size"          : 0.0001,  "digits": 5,
        "contract_size"     : 1.0,     "pip_value_lot1": 1.0,
        "min_lot"           : 0.001,   "max_lot": 10.0,  "lot_step": 0.001,
        "spread_typical"    : 2.0,     "spread_max": 10.0,
        "sl_default_pips"   : 300,     "tp_default_pips": 600,
        "typical_daily_pips": 400,
        "yf_ticker"         : "XRP-USD",
        "sessions_best"     : ["NEW_YORK"],
        "timeframes_best"   : ["H1", "H4"],
        "news_sensitive"    : ["SEC_RIPPLE", "XRP_LAWSUIT"],
        "difficulty"        : "ADVANCED", "opportunity_rank": 26,
        "is_crypto": True, "is_synthetic": False, "confidence_min": 0.65,
    },

    "BTCUSD": {
        "display"           : "Bitcoin / US Dollar (Deriv)", "broker": "DERIV",
        "category"          : SymbolCategory.CRYPTO,
        "base"              : "BTC",   "quote": "USD",
        "pip_size"          : 1.0,     "digits": 2,
        "contract_size"     : 1.0,     "pip_value_lot1": 1.0,
        "min_lot"           : 0.001,   "max_lot": 1.0,   "lot_step": 0.001,
        "spread_typical"    : 20.0,    "spread_max": 100.0,
        "sl_default_pips"   : 500,     "tp_default_pips": 1000,
        "typical_daily_pips": 1500,
        "yf_ticker"         : "BTC-USD",
        "deriv_ws"          : "cryBTCUSD",
        "sessions_best"     : ["NEW_YORK"],
        "timeframes_best"   : ["H1", "H4"],
        "difficulty"        : "ADVANCED", "opportunity_rank": 10,
        "is_crypto": True, "is_synthetic": False, "confidence_min": 0.65,
    },

    "ETHUSD": {
        "display"           : "Ethereum / US Dollar (Deriv)", "broker": "DERIV",
        "category"          : SymbolCategory.CRYPTO,
        "base"              : "ETH",   "quote": "USD",
        "pip_size"          : 0.1,     "digits": 2,
        "contract_size"     : 1.0,     "pip_value_lot1": 1.0,
        "min_lot"           : 0.001,   "max_lot": 2.0,   "lot_step": 0.001,
        "spread_typical"    : 8.0,     "spread_max": 40.0,
        "sl_default_pips"   : 400,     "tp_default_pips": 800,
        "typical_daily_pips": 800,
        "yf_ticker"         : "ETH-USD",
        "deriv_ws"          : "cryETHUSD",
        "sessions_best"     : ["NEW_YORK"],
        "timeframes_best"   : ["H1", "H4"],
        "difficulty"        : "ADVANCED", "opportunity_rank": 15,
        "is_crypto": True, "is_synthetic": False, "confidence_min": 0.65,
    },

    # ══════════════════════════════════════════════════════════════════════════
    # 🎲 SYNTHETIC INDICES — DERIV PEKE YAKE (29 symbols)
    # ══════════════════════════════════════════════════════════════════════════

    "Volatility 10 Index": {
        "display"           : "Volatility 10 Index (Deriv)", "broker": "DERIV",
        "category"          : SymbolCategory.SYNTHETIC,
        "base"              : "V10",   "quote": "USD",
        "pip_size"          : 0.001,   "digits": 4,
        "contract_size"     : 1.0,     "pip_value_lot1": 0.01,
        "min_lot"           : 0.001,   "max_lot": 500.0, "lot_step": 0.001,
        "spread_typical"    : 0.5,     "spread_max": 3.0,
        "sl_default_pips"   : 200,     "tp_default_pips": 400,
        "typical_daily_pips": 1000,    "typical_atr_pips": 80.0,
        "deriv_ws"          : "R_10",
        "sessions_best"     : ["ANY"],
        "days_best"         : ["ALL"],
        "timeframes_best"   : ["M1", "M5", "M15"],
        "timeframes_htf"    : ["H1", "H4"],
        "synthetic_profile" : {
            "volatility_pct"  : 10.0,
            "tick_frequency"  : "normal",
            "price_type"      : "continuous",
            "spike_direction" : "BOTH",
            "spike_prob"      : 0.0,
            "best_strategy"   : "TREND_FOLLOW",
            "available_247"   : True,
            "available_weekend": True,
        },
        "trading_tips"      : [
            "Volatility ndogo zaidi — nzuri kwa beginners wa synthetic",
            "Inasogea polepole — scalping inawezekana",
            "Hakuna news impact — technical analysis 100%",
        ],
        "difficulty"        : "BEGINNER", "opportunity_rank": 30,
        "is_synthetic": True, "confidence_min": 0.58,
    },

    "Volatility 25 Index": {
        "display"           : "Volatility 25 Index (Deriv)", "broker": "DERIV",
        "category"          : SymbolCategory.SYNTHETIC,
        "base"              : "V25",   "quote": "USD",
        "pip_size"          : 0.001,   "digits": 4,
        "contract_size"     : 1.0,     "pip_value_lot1": 0.01,
        "min_lot"           : 0.001,   "max_lot": 500.0, "lot_step": 0.001,
        "spread_typical"    : 0.8,     "spread_max": 4.0,
        "sl_default_pips"   : 300,     "tp_default_pips": 600,
        "typical_daily_pips": 2000,    "typical_atr_pips": 160.0,
        "deriv_ws"          : "R_25",
        "sessions_best"     : ["ANY"], "days_best": ["ALL"],
        "timeframes_best"   : ["M1", "M5", "M15"],
        "synthetic_profile" : {"volatility_pct": 25.0, "best_strategy": "TREND_FOLLOW",
                               "available_247": True, "available_weekend": True},
        "difficulty"        : "BEGINNER", "opportunity_rank": 31,
        "is_synthetic": True, "confidence_min": 0.58,
    },

    "Volatility 50 Index": {
        "display"           : "Volatility 50 Index (Deriv)", "broker": "DERIV",
        "category"          : SymbolCategory.SYNTHETIC,
        "base"              : "V50",   "quote": "USD",
        "pip_size"          : 0.001,   "digits": 4,
        "contract_size"     : 1.0,     "pip_value_lot1": 0.01,
        "min_lot"           : 0.001,   "max_lot": 500.0, "lot_step": 0.001,
        "spread_typical"    : 1.0,     "spread_max": 5.0,
        "sl_default_pips"   : 400,     "tp_default_pips": 800,
        "typical_daily_pips": 3500,    "typical_atr_pips": 280.0,
        "deriv_ws"          : "R_50",
        "sessions_best"     : ["ANY"], "days_best": ["ALL"],
        "timeframes_best"   : ["M1", "M5", "M15"],
        "synthetic_profile" : {"volatility_pct": 50.0, "best_strategy": "TREND_FOLLOW",
                               "available_247": True, "available_weekend": True},
        "difficulty"        : "INTERMEDIATE", "opportunity_rank": 32,
        "is_synthetic": True, "confidence_min": 0.60,
    },

    "Volatility 75 Index": {
        "display"           : "Volatility 75 Index (Deriv)", "broker": "DERIV",
        "category"          : SymbolCategory.SYNTHETIC,
        "base"              : "V75",   "quote": "USD",
        "pip_size"          : 0.01,    "digits": 3,
        "contract_size"     : 1.0,     "pip_value_lot1": 0.1,
        "min_lot"           : 0.001,   "max_lot": 200.0, "lot_step": 0.001,
        "spread_typical"    : 1.5,     "spread_max": 8.0,
        "sl_default_pips"   : 500,     "tp_default_pips": 1000,
        "sl_atr_mult"       : 1.5,     "tp_rr_default": 2.0,
        "trailing_pips"     : 350,     "breakeven_pips": 250,
        "typical_daily_pips": 5000,    "typical_atr_pips": 400.0,
        "deriv_ws"          : "R_75",
        "sessions_best"     : ["ANY"], "days_best": ["ALL"],
        "timeframes_best"   : ["M1", "M5", "M15"],
        "timeframes_htf"    : ["H1", "H4"],
        "synthetic_profile" : {
            "volatility_pct"    : 75.0,
            "tick_frequency"    : "normal",
            "price_type"        : "continuous",
            "spike_direction"   : "BOTH",
            "spike_prob"        : 0.01,
            "best_strategy"     : "TREND_FOLLOW",
            "typical_atr_pips"  : 400.0,
            "daily_range_pips"  : 5000.0,
            "available_247"     : True,
            "available_weekend" : True,
        },
        "trading_tips"      : [
            "The King of Synthetics — inafuatwa zaidi na wafanyabiashara",
            "AMD pattern inafanya kazi vizuri sana",
            "SL lazima iwe pana — angalau pips 500+",
            "Lot ndogo sana — 0.001 kwa account ya $200-500",
            "Hakuna news — technical analysis na structure tu",
            "Inasogea 24/7 pamoja na wikendi",
        ],
        "difficulty"        : "ADVANCED",
        "opportunity_rank"  : 5,
        "is_synthetic": True, "confidence_min": 0.63,
    },

    "Volatility 100 Index": {
        "display"           : "Volatility 100 Index (Deriv)", "broker": "DERIV",
        "category"          : SymbolCategory.SYNTHETIC,
        "base"              : "V100",  "quote": "USD",
        "pip_size"          : 0.01,    "digits": 3,
        "contract_size"     : 1.0,     "pip_value_lot1": 0.1,
        "min_lot"           : 0.001,   "max_lot": 100.0, "lot_step": 0.001,
        "spread_typical"    : 2.0,     "spread_max": 10.0,
        "sl_default_pips"   : 600,     "tp_default_pips": 1200,
        "typical_daily_pips": 8000,    "typical_atr_pips": 600.0,
        "deriv_ws"          : "R_100",
        "sessions_best"     : ["ANY"], "days_best": ["ALL"],
        "timeframes_best"   : ["M1", "M5"],
        "synthetic_profile" : {"volatility_pct": 100.0, "best_strategy": "TREND_FOLLOW",
                               "available_247": True, "available_weekend": True},
        "difficulty"        : "EXPERT", "opportunity_rank": 20,
        "is_synthetic": True, "confidence_min": 0.65,
    },

    "Volatility 150 Index": {
        "display"           : "Volatility 150 Index (Deriv)", "broker": "DERIV",
        "category"          : SymbolCategory.SYNTHETIC,
        "base"              : "V150",  "quote": "USD",
        "pip_size"          : 0.01,    "digits": 3,
        "contract_size"     : 1.0,     "pip_value_lot1": 0.1,
        "min_lot"           : 0.001,   "max_lot": 100.0, "lot_step": 0.001,
        "spread_typical"    : 3.0,     "spread_max": 15.0,
        "sl_default_pips"   : 700,     "tp_default_pips": 1400,
        "typical_daily_pips": 10000,   "typical_atr_pips": 800.0,
        "deriv_ws"          : "R_150",
        "sessions_best"     : ["ANY"], "days_best": ["ALL"],
        "timeframes_best"   : ["M1", "M5"],
        "synthetic_profile" : {"volatility_pct": 150.0, "best_strategy": "TREND_FOLLOW",
                               "available_247": True, "available_weekend": True},
        "difficulty"        : "EXPERT", "opportunity_rank": 25,
        "is_synthetic": True, "confidence_min": 0.65,
    },

    "Volatility 250 Index": {
        "display"           : "Volatility 250 Index (Deriv)", "broker": "DERIV",
        "category"          : SymbolCategory.SYNTHETIC,
        "base"              : "V250",  "quote": "USD",
        "pip_size"          : 0.01,    "digits": 3,
        "contract_size"     : 1.0,     "pip_value_lot1": 0.1,
        "min_lot"           : 0.001,   "max_lot": 50.0,  "lot_step": 0.001,
        "spread_typical"    : 4.0,     "spread_max": 20.0,
        "sl_default_pips"   : 800,     "tp_default_pips": 1600,
        "typical_daily_pips": 15000,   "typical_atr_pips": 1200.0,
        "deriv_ws"          : "R_250",
        "sessions_best"     : ["ANY"], "days_best": ["ALL"],
        "timeframes_best"   : ["M1", "M5"],
        "synthetic_profile" : {"volatility_pct": 250.0, "best_strategy": "TREND_FOLLOW",
                               "available_247": True, "available_weekend": True},
        "difficulty"        : "EXPERT", "opportunity_rank": 30,
        "is_synthetic": True, "confidence_min": 0.68,
    },

    # Volatility 1s Index
    "Volatility 10 (1s) Index": {
        "display"           : "Volatility 10 (1s) Index (Deriv)", "broker": "DERIV",
        "category"          : SymbolCategory.SYNTHETIC,
        "base"              : "V10_1S","quote": "USD",
        "pip_size"          : 0.001,   "digits": 4,
        "contract_size"     : 1.0,     "pip_value_lot1": 0.01,
        "min_lot"           : 0.001,   "max_lot": 500.0, "lot_step": 0.001,
        "spread_typical"    : 0.5,     "spread_max": 3.0,
        "sl_default_pips"   : 200,     "tp_default_pips": 400,
        "typical_daily_pips": 1200,    "typical_atr_pips": 100.0,
        "deriv_ws"          : "1HZ10V",
        "sessions_best"     : ["ANY"], "days_best": ["ALL"],
        "timeframes_best"   : ["M1", "M5"],
        "synthetic_profile" : {"volatility_pct": 10.0, "tick_frequency": "1s",
                               "best_strategy": "SCALPING", "available_247": True},
        "trading_tips"      : ["Ticks kila sekunde 1 — scalping bora"],
        "difficulty"        : "INTERMEDIATE", "opportunity_rank": 35,
        "is_synthetic": True, "confidence_min": 0.60,
    },

    "Volatility 25 (1s) Index": {
        "display"           : "Volatility 25 (1s) Index", "broker": "DERIV",
        "category"          : SymbolCategory.SYNTHETIC,
        "base"              : "V25_1S","quote": "USD",
        "pip_size"          : 0.001,   "digits": 4,
        "contract_size"     : 1.0,     "pip_value_lot1": 0.01,
        "min_lot"           : 0.001,   "max_lot": 500.0, "lot_step": 0.001,
        "spread_typical"    : 0.8,     "spread_max": 4.0,
        "sl_default_pips"   : 300,     "tp_default_pips": 600,
        "typical_daily_pips": 2500,
        "deriv_ws"          : "1HZ25V",
        "sessions_best"     : ["ANY"], "timeframes_best": ["M1", "M5"],
        "synthetic_profile" : {"volatility_pct": 25.0, "tick_frequency": "1s",
                               "best_strategy": "SCALPING", "available_247": True},
        "difficulty"        : "INTERMEDIATE", "opportunity_rank": 36,
        "is_synthetic": True, "confidence_min": 0.60,
    },

    "Volatility 50 (1s) Index": {
        "display"           : "Volatility 50 (1s) Index", "broker": "DERIV",
        "category"          : SymbolCategory.SYNTHETIC,
        "base"              : "V50_1S","quote": "USD",
        "pip_size"          : 0.001,   "digits": 4,
        "contract_size"     : 1.0,     "pip_value_lot1": 0.01,
        "min_lot"           : 0.001,   "max_lot": 500.0, "lot_step": 0.001,
        "spread_typical"    : 1.0,     "spread_max": 5.0,
        "sl_default_pips"   : 400,     "tp_default_pips": 800,
        "typical_daily_pips": 4500,
        "deriv_ws"          : "1HZ50V",
        "sessions_best"     : ["ANY"], "timeframes_best": ["M1", "M5"],
        "synthetic_profile" : {"volatility_pct": 50.0, "tick_frequency": "1s",
                               "best_strategy": "TREND_FOLLOW", "available_247": True},
        "difficulty"        : "ADVANCED", "opportunity_rank": 37,
        "is_synthetic": True, "confidence_min": 0.62,
    },

    "Volatility 75 (1s) Index": {
        "display"           : "Volatility 75 (1s) Index", "broker": "DERIV",
        "category"          : SymbolCategory.SYNTHETIC,
        "base"              : "V75_1S","quote": "USD",
        "pip_size"          : 0.01,    "digits": 3,
        "contract_size"     : 1.0,     "pip_value_lot1": 0.1,
        "min_lot"           : 0.001,   "max_lot": 200.0, "lot_step": 0.001,
        "spread_typical"    : 1.5,     "spread_max": 8.0,
        "sl_default_pips"   : 500,     "tp_default_pips": 1000,
        "typical_daily_pips": 6000,
        "deriv_ws"          : "1HZ75V",
        "sessions_best"     : ["ANY"], "timeframes_best": ["M1", "M5"],
        "synthetic_profile" : {"volatility_pct": 75.0, "tick_frequency": "1s",
                               "best_strategy": "TREND_FOLLOW", "available_247": True},
        "trading_tips"      : ["1s ticks — kasi kubwa. Spread huwa pana zaidi."],
        "difficulty"        : "ADVANCED", "opportunity_rank": 18,
        "is_synthetic": True, "confidence_min": 0.63,
    },

    "Volatility 100 (1s) Index": {
        "display"           : "Volatility 100 (1s) Index", "broker": "DERIV",
        "category"          : SymbolCategory.SYNTHETIC,
        "base"              : "V100_1S","quote": "USD",
        "pip_size"          : 0.01,    "digits": 3,
        "contract_size"     : 1.0,     "pip_value_lot1": 0.1,
        "min_lot"           : 0.001,   "max_lot": 100.0, "lot_step": 0.001,
        "spread_typical"    : 2.0,     "spread_max": 10.0,
        "sl_default_pips"   : 600,     "tp_default_pips": 1200,
        "typical_daily_pips": 9000,
        "deriv_ws"          : "1HZ100V",
        "sessions_best"     : ["ANY"], "timeframes_best": ["M1", "M5"],
        "synthetic_profile" : {"volatility_pct": 100.0, "tick_frequency": "1s",
                               "best_strategy": "TREND_FOLLOW", "available_247": True},
        "difficulty"        : "EXPERT", "opportunity_rank": 22,
        "is_synthetic": True, "confidence_min": 0.65,
    },

    # Crash / Boom Indices
    "Crash 300 Index": {
        "display"           : "Crash 300 Index (Deriv)", "broker": "DERIV",
        "category"          : SymbolCategory.SYNTHETIC,
        "base"              : "C300",  "quote": "USD",
        "pip_size"          : 1.0,     "digits": 2,
        "contract_size"     : 1.0,     "pip_value_lot1": 0.1,
        "min_lot"           : 0.001,   "max_lot": 20.0,  "lot_step": 0.001,
        "spread_typical"    : 0.5,     "spread_max": 3.0,
        "sl_default_pips"   : 400,     "tp_default_pips": 800,
        "typical_daily_pips": 3000,
        "deriv_ws"          : "CRASH300N",
        "sessions_best"     : ["ANY"], "days_best": ["ALL"],
        "timeframes_best"   : ["M1", "M5"],
        "synthetic_profile" : {
            "volatility_pct"    : 75.0,
            "tick_frequency"    : "normal",
            "price_type"        : "spike",
            "spike_direction"   : "DOWN",
            "spike_prob"        : 1/300,
            "best_strategy"     : "SELL_ONLY",
            "available_247"     : True,
            "available_weekend" : True,
        },
        "trading_tips"      : [
            "Crash indices — spike zinashuka (DOWN spikes)",
            "Biashara SELL tu — nunua spike, uza",
            "Kila ticks ~300, spike moja inashuka sana",
            "SL juu ya spike ya hivi karibuni kwa SELL",
        ],
        "difficulty"        : "ADVANCED", "opportunity_rank": 28,
        "is_synthetic": True, "confidence_min": 0.68,
    },

    "Crash 500 Index": {
        "display"           : "Crash 500 Index (Deriv)", "broker": "DERIV",
        "category"          : SymbolCategory.SYNTHETIC,
        "base"              : "C500",  "quote": "USD",
        "pip_size"          : 1.0,     "digits": 2,
        "contract_size"     : 1.0,     "pip_value_lot1": 0.1,
        "min_lot"           : 0.001,   "max_lot": 20.0,  "lot_step": 0.001,
        "spread_typical"    : 0.5,     "spread_max": 3.0,
        "sl_default_pips"   : 500,     "tp_default_pips": 1000,
        "typical_daily_pips": 4000,
        "deriv_ws"          : "CRASH500",
        "sessions_best"     : ["ANY"], "days_best": ["ALL"],
        "timeframes_best"   : ["M1", "M5"],
        "synthetic_profile" : {
            "volatility_pct"    : 100.0, "price_type": "spike",
            "spike_direction"   : "DOWN", "spike_prob": 1/500,
            "best_strategy"     : "SELL_ONLY",
            "available_247"     : True,  "available_weekend": True,
        },
        "trading_tips"      : [
            "Spike kila ticks ~500 — zinashuka sana",
            "SELL tu — uza msongamano, funika juu ya spike",
        ],
        "difficulty"        : "ADVANCED", "opportunity_rank": 23,
        "is_synthetic": True, "confidence_min": 0.68,
    },

    "Crash 1000 Index": {
        "display"           : "Crash 1000 Index (Deriv)", "broker": "DERIV",
        "category"          : SymbolCategory.SYNTHETIC,
        "base"              : "C1000", "quote": "USD",
        "pip_size"          : 1.0,     "digits": 2,
        "contract_size"     : 1.0,     "pip_value_lot1": 0.1,
        "min_lot"           : 0.001,   "max_lot": 20.0,  "lot_step": 0.001,
        "spread_typical"    : 0.5,     "spread_max": 3.0,
        "sl_default_pips"   : 600,     "tp_default_pips": 1200,
        "typical_daily_pips": 5000,
        "deriv_ws"          : "CRASH1000",
        "sessions_best"     : ["ANY"], "timeframes_best": ["M1", "M5"],
        "synthetic_profile" : {
            "volatility_pct"    : 125.0, "price_type": "spike",
            "spike_direction"   : "DOWN", "spike_prob": 1/1000,
            "best_strategy"     : "SELL_ONLY", "available_247": True,
        },
        "difficulty"        : "ADVANCED", "opportunity_rank": 19,
        "is_synthetic": True, "confidence_min": 0.68,
    },

    "Boom 300 Index": {
        "display"           : "Boom 300 Index (Deriv)", "broker": "DERIV",
        "category"          : SymbolCategory.SYNTHETIC,
        "base"              : "B300",  "quote": "USD",
        "pip_size"          : 1.0,     "digits": 2,
        "contract_size"     : 1.0,     "pip_value_lot1": 0.1,
        "min_lot"           : 0.001,   "max_lot": 20.0,  "lot_step": 0.001,
        "spread_typical"    : 0.5,     "spread_max": 3.0,
        "sl_default_pips"   : 400,     "tp_default_pips": 800,
        "typical_daily_pips": 3000,
        "deriv_ws"          : "BOOM300N",
        "sessions_best"     : ["ANY"], "timeframes_best": ["M1", "M5"],
        "synthetic_profile" : {
            "volatility_pct"    : 75.0, "price_type": "spike",
            "spike_direction"   : "UP", "spike_prob": 1/300,
            "best_strategy"     : "BUY_ONLY", "available_247": True,
        },
        "trading_tips"      : [
            "Boom indices — spike zinapanda (UP spikes)",
            "BUY tu — nunua msongamano, funika chini ya spike",
        ],
        "difficulty"        : "ADVANCED", "opportunity_rank": 28,
        "is_synthetic": True, "confidence_min": 0.68,
    },

    "Boom 500 Index": {
        "display"           : "Boom 500 Index (Deriv)", "broker": "DERIV",
        "category"          : SymbolCategory.SYNTHETIC,
        "base"              : "B500",  "quote": "USD",
        "pip_size"          : 1.0,     "digits": 2,
        "contract_size"     : 1.0,     "pip_value_lot1": 0.1,
        "min_lot"           : 0.001,   "max_lot": 20.0,  "lot_step": 0.001,
        "spread_typical"    : 0.5,     "spread_max": 3.0,
        "sl_default_pips"   : 500,     "tp_default_pips": 1000,
        "typical_daily_pips": 4000,
        "deriv_ws"          : "BOOM500",
        "sessions_best"     : ["ANY"], "timeframes_best": ["M1", "M5"],
        "synthetic_profile" : {
            "volatility_pct"    : 100.0, "price_type": "spike",
            "spike_direction"   : "UP",  "spike_prob": 1/500,
            "best_strategy"     : "BUY_ONLY", "available_247": True,
        },
        "difficulty"        : "ADVANCED", "opportunity_rank": 23,
        "is_synthetic": True, "confidence_min": 0.68,
    },

    "Boom 1000 Index": {
        "display"           : "Boom 1000 Index (Deriv)", "broker": "DERIV",
        "category"          : SymbolCategory.SYNTHETIC,
        "base"              : "B1000", "quote": "USD",
        "pip_size"          : 1.0,     "digits": 2,
        "contract_size"     : 1.0,     "pip_value_lot1": 0.1,
        "min_lot"           : 0.001,   "max_lot": 20.0,  "lot_step": 0.001,
        "spread_typical"    : 0.5,     "spread_max": 3.0,
        "sl_default_pips"   : 600,     "tp_default_pips": 1200,
        "typical_daily_pips": 5000,
        "deriv_ws"          : "BOOM1000",
        "sessions_best"     : ["ANY"], "timeframes_best": ["M1", "M5"],
        "synthetic_profile" : {
            "volatility_pct"    : 125.0, "price_type": "spike",
            "spike_direction"   : "UP",  "spike_prob": 1/1000,
            "best_strategy"     : "BUY_ONLY", "available_247": True,
        },
        "difficulty"        : "ADVANCED", "opportunity_rank": 19,
        "is_synthetic": True, "confidence_min": 0.68,
    },

    # Range Break Indices
    "Range Break 100 Index": {
        "display"           : "Range Break 100 Index (Deriv)", "broker": "DERIV",
        "category"          : SymbolCategory.SYNTHETIC,
        "base"              : "RB100", "quote": "USD",
        "pip_size"          : 1.0,     "digits": 2,
        "contract_size"     : 1.0,     "pip_value_lot1": 0.1,
        "min_lot"           : 0.001,   "max_lot": 50.0,  "lot_step": 0.001,
        "spread_typical"    : 1.0,     "spread_max": 5.0,
        "sl_default_pips"   : 400,     "tp_default_pips": 800,
        "typical_daily_pips": 3000,
        "deriv_ws"          : "RBREAKEVEN100N",
        "sessions_best"     : ["ANY"], "timeframes_best": ["M5", "M15"],
        "synthetic_profile" : {
            "volatility_pct"    : 60.0, "price_type": "range_break",
            "spike_direction"   : "BOTH", "spike_prob": 0.01,
            "best_strategy"     : "BREAKOUT", "available_247": True,
        },
        "trading_tips"      : [
            "Inakaa ndani ya range kisha inasogea haraka sana",
            "Fuata breakout — uza range, nunua breakout",
        ],
        "difficulty"        : "ADVANCED", "opportunity_rank": 28,
        "is_synthetic": True, "confidence_min": 0.65,
    },

    "Range Break 200 Index": {
        "display"           : "Range Break 200 Index (Deriv)", "broker": "DERIV",
        "category"          : SymbolCategory.SYNTHETIC,
        "base"              : "RB200", "quote": "USD",
        "pip_size"          : 1.0,     "digits": 2,
        "contract_size"     : 1.0,     "pip_value_lot1": 0.1,
        "min_lot"           : 0.001,   "max_lot": 50.0,  "lot_step": 0.001,
        "spread_typical"    : 1.5,     "spread_max": 8.0,
        "sl_default_pips"   : 500,     "tp_default_pips": 1000,
        "typical_daily_pips": 4000,
        "deriv_ws"          : "RBREAKEVEN200N",
        "sessions_best"     : ["ANY"], "timeframes_best": ["M5", "M15"],
        "synthetic_profile" : {
            "volatility_pct"    : 80.0, "price_type": "range_break",
            "spike_direction"   : "BOTH", "spike_prob": 0.005,
            "best_strategy"     : "BREAKOUT", "available_247": True,
        },
        "difficulty"        : "ADVANCED", "opportunity_rank": 29,
        "is_synthetic": True, "confidence_min": 0.65,
    },

    # Step Index
    "Step Index": {
        "display"           : "Step Index (Deriv)", "broker": "DERIV",
        "category"          : SymbolCategory.SYNTHETIC,
        "base"              : "STEP",  "quote": "USD",
        "pip_size"          : 0.1,     "digits": 2,
        "contract_size"     : 1.0,     "pip_value_lot1": 0.1,
        "min_lot"           : 0.001,   "max_lot": 200.0, "lot_step": 0.001,
        "spread_typical"    : 0.1,     "spread_max": 0.5,
        "sl_default_pips"   : 100,     "tp_default_pips": 200,
        "typical_daily_pips": 500,
        "deriv_ws"          : "STPIDX",
        "sessions_best"     : ["ANY"], "days_best": ["ALL"],
        "timeframes_best"   : ["M1", "M5"],
        "synthetic_profile" : {
            "volatility_pct"    : 5.0,
            "tick_frequency"    : "normal",
            "price_type"        : "step",
            "spike_direction"   : "BOTH",
            "spike_prob"        : 0.5,
            "best_strategy"     : "MEAN_REVERT",
            "available_247"     : True,
            "available_weekend" : True,
        },
        "trading_tips"      : [
            "Spread ndogo KABISA — nzuri sana kwa scalping",
            "Inasogea kwa hatua ndogo za fixed — inawezekana kukadiria",
            "Price inasogea step moja (0.1 au -0.1) kwa random",
        ],
        "difficulty"        : "BEGINNER",
        "opportunity_rank"  : 6,
        "is_synthetic": True, "confidence_min": 0.58,
    },

    # Jump Indices
    "Jump 10 Index": {
        "display"           : "Jump 10 Index (Deriv)", "broker": "DERIV",
        "category"          : SymbolCategory.SYNTHETIC,
        "base"              : "J10",   "quote": "USD",
        "pip_size"          : 1.0,     "digits": 2,
        "contract_size"     : 1.0,     "pip_value_lot1": 0.1,
        "min_lot"           : 0.001,   "max_lot": 100.0, "lot_step": 0.001,
        "spread_typical"    : 0.5,     "spread_max": 3.0,
        "sl_default_pips"   : 300,     "tp_default_pips": 600,
        "typical_daily_pips": 2000,
        "deriv_ws"          : "JD10",
        "sessions_best"     : ["ANY"], "timeframes_best": ["M1", "M5"],
        "synthetic_profile" : {
            "volatility_pct"    : 10.0, "price_type": "jump",
            "spike_direction"   : "BOTH", "spike_prob": 1/5,
            "best_strategy"     : "JUMP_FADE", "available_247": True,
        },
        "trading_tips"      : ["Jump — spikes zinajitokeza kila dakika 5 takriban"],
        "difficulty"        : "INTERMEDIATE", "opportunity_rank": 40,
        "is_synthetic": True, "confidence_min": 0.62,
    },

    "Jump 25 Index": {
        "display"           : "Jump 25 Index (Deriv)", "broker": "DERIV",
        "category"          : SymbolCategory.SYNTHETIC,
        "base"              : "J25",   "quote": "USD",
        "pip_size"          : 1.0,     "digits": 2,
        "contract_size"     : 1.0,     "pip_value_lot1": 0.1,
        "min_lot"           : 0.001,   "max_lot": 100.0, "lot_step": 0.001,
        "spread_typical"    : 0.5,     "spread_max": 3.0,
        "sl_default_pips"   : 400,     "tp_default_pips": 800,
        "typical_daily_pips": 3000,    "deriv_ws": "JD25",
        "sessions_best"     : ["ANY"], "timeframes_best": ["M1", "M5"],
        "synthetic_profile" : {"volatility_pct": 25.0, "price_type": "jump",
                               "spike_direction": "BOTH", "best_strategy": "JUMP_FADE",
                               "available_247": True},
        "difficulty"        : "INTERMEDIATE", "opportunity_rank": 41,
        "is_synthetic": True, "confidence_min": 0.63,
    },

    "Jump 50 Index": {
        "display"           : "Jump 50 Index (Deriv)", "broker": "DERIV",
        "category"          : SymbolCategory.SYNTHETIC,
        "base"              : "J50",   "quote": "USD",
        "pip_size"          : 1.0,     "digits": 2,
        "contract_size"     : 1.0,     "pip_value_lot1": 0.1,
        "min_lot"           : 0.001,   "max_lot": 100.0, "lot_step": 0.001,
        "spread_typical"    : 0.5,     "spread_max": 3.0,
        "sl_default_pips"   : 500,     "tp_default_pips": 1000,
        "typical_daily_pips": 4000,    "deriv_ws": "JD50",
        "sessions_best"     : ["ANY"], "timeframes_best": ["M1", "M5"],
        "synthetic_profile" : {"volatility_pct": 50.0, "price_type": "jump",
                               "spike_direction": "BOTH", "best_strategy": "JUMP_FADE",
                               "available_247": True},
        "difficulty"        : "ADVANCED", "opportunity_rank": 42,
        "is_synthetic": True, "confidence_min": 0.65,
    },

    "Jump 75 Index": {
        "display"           : "Jump 75 Index (Deriv)", "broker": "DERIV",
        "category"          : SymbolCategory.SYNTHETIC,
        "base"              : "J75",   "quote": "USD",
        "pip_size"          : 1.0,     "digits": 2,
        "contract_size"     : 1.0,     "pip_value_lot1": 0.1,
        "min_lot"           : 0.001,   "max_lot": 50.0,  "lot_step": 0.001,
        "spread_typical"    : 0.8,     "spread_max": 4.0,
        "sl_default_pips"   : 600,     "tp_default_pips": 1200,
        "typical_daily_pips": 5000,    "deriv_ws": "JD75",
        "sessions_best"     : ["ANY"], "timeframes_best": ["M1", "M5"],
        "synthetic_profile" : {"volatility_pct": 75.0, "price_type": "jump",
                               "spike_direction": "BOTH", "best_strategy": "JUMP_FADE",
                               "available_247": True},
        "difficulty"        : "ADVANCED", "opportunity_rank": 43,
        "is_synthetic": True, "confidence_min": 0.65,
    },

    "Jump 100 Index": {
        "display"           : "Jump 100 Index (Deriv)", "broker": "DERIV",
        "category"          : SymbolCategory.SYNTHETIC,
        "base"              : "J100",  "quote": "USD",
        "pip_size"          : 1.0,     "digits": 2,
        "contract_size"     : 1.0,     "pip_value_lot1": 0.1,
        "min_lot"           : 0.001,   "max_lot": 50.0,  "lot_step": 0.001,
        "spread_typical"    : 1.0,     "spread_max": 5.0,
        "sl_default_pips"   : 700,     "tp_default_pips": 1400,
        "typical_daily_pips": 6000,    "deriv_ws": "JD100",
        "sessions_best"     : ["ANY"], "timeframes_best": ["M1", "M5"],
        "synthetic_profile" : {"volatility_pct": 100.0, "price_type": "jump",
                               "spike_direction": "BOTH", "best_strategy": "JUMP_FADE",
                               "available_247": True},
        "difficulty"        : "EXPERT", "opportunity_rank": 44,
        "is_synthetic": True, "confidence_min": 0.68,
    },

    # DEX Indices
    "DEX 600 UP Index": {
        "display"           : "DEX 600 UP Index (Deriv)", "broker": "DERIV",
        "category"          : SymbolCategory.SYNTHETIC,
        "base"              : "DEX600U","quote": "USD",
        "pip_size"          : 0.01,    "digits": 3,
        "contract_size"     : 1.0,     "pip_value_lot1": 0.1,
        "min_lot"           : 0.001,   "max_lot": 100.0, "lot_step": 0.001,
        "spread_typical"    : 0.5,     "spread_max": 3.0,
        "sl_default_pips"   : 300,     "tp_default_pips": 600,
        "typical_daily_pips": 2000,    "deriv_ws": "DEX600UP",
        "sessions_best"     : ["ANY"], "timeframes_best": ["M5", "M15"],
        "synthetic_profile" : {"volatility_pct": 60.0, "best_strategy": "TREND_FOLLOW",
                               "available_247": True},
        "difficulty"        : "ADVANCED", "opportunity_rank": 45,
        "is_synthetic": True, "confidence_min": 0.65,
    },

    "DEX 600 DOWN Index": {
        "display"           : "DEX 600 DOWN Index (Deriv)", "broker": "DERIV",
        "category"          : SymbolCategory.SYNTHETIC,
        "base"              : "DEX600D","quote": "USD",
        "pip_size"          : 0.01,    "digits": 3,
        "contract_size"     : 1.0,     "pip_value_lot1": 0.1,
        "min_lot"           : 0.001,   "max_lot": 100.0, "lot_step": 0.001,
        "spread_typical"    : 0.5,     "spread_max": 3.0,
        "sl_default_pips"   : 300,     "tp_default_pips": 600,
        "typical_daily_pips": 2000,    "deriv_ws": "DEX600DN",
        "sessions_best"     : ["ANY"], "timeframes_best": ["M5", "M15"],
        "synthetic_profile" : {"volatility_pct": 60.0, "best_strategy": "TREND_FOLLOW",
                               "available_247": True},
        "difficulty"        : "ADVANCED", "opportunity_rank": 46,
        "is_synthetic": True, "confidence_min": 0.65,
    },

    "DEX 900 UP Index": {
        "display"           : "DEX 900 UP Index (Deriv)", "broker": "DERIV",
        "category"          : SymbolCategory.SYNTHETIC,
        "base"              : "DEX900U","quote": "USD",
        "pip_size"          : 0.01,    "digits": 3,
        "contract_size"     : 1.0,     "pip_value_lot1": 0.1,
        "min_lot"           : 0.001,   "max_lot": 50.0,  "lot_step": 0.001,
        "spread_typical"    : 0.5,     "spread_max": 3.0,
        "sl_default_pips"   : 400,     "tp_default_pips": 800,
        "typical_daily_pips": 3000,    "deriv_ws": "DEX900UP",
        "sessions_best"     : ["ANY"], "timeframes_best": ["M5", "M15"],
        "synthetic_profile" : {"volatility_pct": 90.0, "best_strategy": "TREND_FOLLOW",
                               "available_247": True},
        "difficulty"        : "ADVANCED", "opportunity_rank": 47,
        "is_synthetic": True, "confidence_min": 0.65,
    },

    "DEX 900 DOWN Index": {
        "display"           : "DEX 900 DOWN Index (Deriv)", "broker": "DERIV",
        "category"          : SymbolCategory.SYNTHETIC,
        "base"              : "DEX900D","quote": "USD",
        "pip_size"          : 0.01,    "digits": 3,
        "contract_size"     : 1.0,     "pip_value_lot1": 0.1,
        "min_lot"           : 0.001,   "max_lot": 50.0,  "lot_step": 0.001,
        "spread_typical"    : 0.5,     "spread_max": 3.0,
        "sl_default_pips"   : 400,     "tp_default_pips": 800,
        "typical_daily_pips": 3000,    "deriv_ws": "DEX900DN",
        "sessions_best"     : ["ANY"], "timeframes_best": ["M5", "M15"],
        "synthetic_profile" : {"volatility_pct": 90.0, "best_strategy": "TREND_FOLLOW",
                               "available_247": True},
        "difficulty"        : "ADVANCED", "opportunity_rank": 48,
        "is_synthetic": True, "confidence_min": 0.65,
    },
}

# Quick access indexes
_EXNESS_SYMS = [s for s,d in SYMBOL_MASTER.items() if d.get("broker")=="EXNESS"]
_DERIV_SYMS  = [s for s,d in SYMBOL_MASTER.items() if d.get("broker")=="DERIV"]
_SYNTH_SYMS  = [s for s,d in SYMBOL_MASTER.items() if d.get("is_synthetic")]
_CRYPTO_SYMS = [s for s,d in SYMBOL_MASTER.items() if d.get("is_crypto")]
_INDEX_SYMS  = [s for s,d in SYMBOL_MASTER.items() if d.get("is_index")]
_ENERGY_SYMS = [s for s,d in SYMBOL_MASTER.items() if d.get("is_energy")]
_METAL_SYMS  = [s for s,d in SYMBOL_MASTER.items() if d.get("is_commodity") and not d.get("is_energy")]
_JPY_SYMS    = [s for s,d in SYMBOL_MASTER.items() if d.get("is_jpy")]
_FOREX_SYMS  = [s for s,d in SYMBOL_MASTER.items()
                if d.get("category") in (SymbolCategory.FOREX_MAJOR,
                                         SymbolCategory.FOREX_MINOR,
                                         SymbolCategory.FOREX_EXOTIC)]

logger.info("SYMBOL_MASTER loaded: %d symbols (%d Exness, %d Deriv, %d Synthetic)",
            len(SYMBOL_MASTER), len(_EXNESS_SYMS), len(_DERIV_SYMS), len(_SYNTH_SYMS))

# =============================================================================
# SEHEMU 4 ║ PIP ENGINE v3
# =============================================================================

class PipEngine:
    def _info(self, s: str) -> Dict[str, Any]:
        if _CFG:
            try:
                i = cfg.get_symbol_info(s)
                if i: return i
            except Exception: pass
        return SYMBOL_MASTER.get(s, {})

    def pip_size(self, s: str) -> float:
        return float(self._info(s).get("pip_size", 0.0001))

    def digits(self, s: str) -> int:
        return int(self._info(s).get("digits", 5))

    def pip_value(self, s: str, lot: float = 1.0) -> float:
        d = self._info(s)
        pv = float(d.get("pip_value_lot1", d.get("pip_value_per_lot", 10.0)))
        return pv * lot

    def contract_size(self, s: str) -> float:
        return float(self._info(s).get("contract_size", 100000.0))

    def price_to_pips(self, s: str, dist: float) -> float:
        ps = self.pip_size(s)
        return round(abs(dist)/ps, 1) if ps > EPS else 0.0

    def pips_to_price(self, s: str, pips: float) -> float:
        return round(abs(pips)*self.pip_size(s), self.digits(s)+1)

    def spread_pips(self, s: str, bid: float, ask: float) -> float:
        return self.price_to_pips(s, abs(ask-bid))

    def sl_price(self, s: str, entry: float, sl_pips: float, direction: str) -> float:
        dist = self.pips_to_price(s, sl_pips); d = self.digits(s)
        return round(entry-dist, d) if direction.upper()=="BUY" else round(entry+dist, d)

    def tp_price(self, s: str, entry: float, tp_pips: float, direction: str) -> float:
        dist = self.pips_to_price(s, tp_pips); d = self.digits(s)
        return round(entry+dist, d) if direction.upper()=="BUY" else round(entry-dist, d)

    def rr_ratio(self, s: str, entry: float, sl: float, tp: float) -> float:
        sp = self.price_to_pips(s, abs(entry-sl))
        tp_p = self.price_to_pips(s, abs(entry-tp))
        return round(tp_p/sp, 2) if sp > EPS else 0.0

    def pnl(self, s: str, lot: float, open_p: float, close_p: float, direction: str) -> float:
        diff = (close_p-open_p if direction.upper()=="BUY" else open_p-close_p)
        pips = self.price_to_pips(s, abs(diff)) * (1 if diff >= 0 else -1)
        return round(pips * self.pip_value(s, lot), 2)

    def margin(self, s: str, lot: float, price: float, leverage: int=500) -> float:
        cs = self.contract_size(s)
        n  = lot * cs * price
        return round(n/leverage, 2) if leverage > 0 else round(n*0.002, 2)

    def lot_for_risk(self, s: str, balance: float, risk_pct: float, sl_pips: float) -> float:
        if balance<=0 or sl_pips<=0: return self.lot_min(s)
        pv = self.pip_value(s, 1.0)
        if pv <= EPS: return self.lot_min(s)
        raw = (balance*risk_pct)/(sl_pips*pv)
        mn = self.lot_min(s); mx = self.lot_max(s); st = self.lot_step(s)
        if st > 0: raw = math.floor(raw/st)*st
        return float(max(mn, min(mx, round(raw, 3))))

    def lot_min(self, s: str) -> float:
        return float(self._info(s).get("min_lot", 0.001))
    def lot_max(self, s: str) -> float:
        return float(self._info(s).get("max_lot", 5.0))
    def lot_step(self, s: str) -> float:
        return float(self._info(s).get("lot_step", 0.001))
    def spread_typical(self, s: str) -> float:
        d = self._info(s)
        return float(d.get("spread_typical", d.get("spread_typical_pips", 2.0)))
    def spread_max(self, s: str) -> float:
        d = self._info(s)
        return float(d.get("spread_max", d.get("spread_max_pips", 10.0)))
    def spread_status(self, s: str, current: float) -> str:
        typ = self.spread_typical(s); mx = self.spread_max(s)
        if current > mx: return "SPIKE"
        if current > typ*3.0: return "HIGH"
        if current > typ*1.5: return "ELEVATED"
        return "NORMAL"
    def default_sl_pips(self, s: str) -> int:
        return int(self._info(s).get("sl_default_pips", 150))
    def default_tp_pips(self, s: str) -> int:
        return int(self._info(s).get("tp_default_pips", 300))
    def typical_daily_pips(self, s: str) -> float:
        return float(self._info(s).get("typical_daily_pips", 100.0))
    def atr_to_pips(self, s: str, atr: float) -> float:
        return self.price_to_pips(s, atr)
    def normalize(self, s: str, price: float) -> float:
        return round(price, self.digits(s))
    def fmt(self, s: str, price: float) -> str:
        return f"{price:.{self.digits(s)}f}"
    def is_jpy(self, s: str) -> bool:
        return bool(self._info(s).get("is_jpy", False))
    def is_synthetic(self, s: str) -> bool:
        return bool(self._info(s).get("is_synthetic", False))
    def is_crypto(self, s: str) -> bool:
        return bool(self._info(s).get("is_crypto", False))
    def is_index(self, s: str) -> bool:
        return bool(self._info(s).get("is_index", False))
    def is_energy(self, s: str) -> bool:
        return bool(self._info(s).get("is_energy", False))
    def broker(self, s: str) -> str:
        return self._info(s).get("broker", "UNKNOWN")
    def base_currency(self, s: str) -> str:
        return self._info(s).get("base", s[:3])
    def quote_currency(self, s: str) -> str:
        return self._info(s).get("quote", "USD")
    def yf_ticker(self, s: str) -> Optional[str]:
        return self._info(s).get("yf_ticker")
    def deriv_ws(self, s: str) -> Optional[str]:
        return self._info(s).get("deriv_ws")
    def sessions_best(self, s: str) -> List[str]:
        return self._info(s).get("sessions_best", ["NY_LONDON_OVL"])
    def days_best(self, s: str) -> List[str]:
        return self._info(s).get("days_best", ["Tuesday","Wednesday","Thursday"])
    def timeframes_best(self, s: str) -> List[str]:
        return self._info(s).get("timeframes_best", ["M5","M15","H1"])
    def confidence_min(self, s: str) -> float:
        return float(self._info(s).get("confidence_min", 0.58))
    def opportunity_rank(self, s: str) -> int:
        return int(self._info(s).get("opportunity_rank", 99))
    def sl_atr_mult(self, s: str) -> float:
        return float(self._info(s).get("sl_atr_mult", 1.2))
    def tp_rr_default(self, s: str) -> float:
        return float(self._info(s).get("tp_rr_default", 2.0))
    def news_sensitivity(self, s: str) -> List[str]:
        return self._info(s).get("news_sensitive", [])
    def trading_tips(self, s: str) -> List[str]:
        return self._info(s).get("trading_tips", [])
    def sl_tp_from_atr(self, s: str, atr: float, direction: str, entry: float) -> Dict[str,float]:
        sl_m = self.sl_atr_mult(s); rr = self.tp_rr_default(s)
        sl_d = atr*sl_m; tp_d = sl_d*rr; dig = self.digits(s)
        if direction.upper()=="BUY":
            sl=round(entry-sl_d,dig); tp=round(entry+tp_d,dig)
        else:
            sl=round(entry+sl_d,dig); tp=round(entry-tp_d,dig)
        return {"sl":sl,"tp":tp,"sl_pips":self.price_to_pips(s,sl_d),"tp_pips":self.price_to_pips(s,tp_d),"rr":rr}

PIP = PipEngine()

# =============================================================================
# SEHEMU 5 ║ FOREX PAIR ANALYZER
# =============================================================================

class ForexPairAnalyzer:
    _USD_REL: Dict[str,float] = {
        "EUR":-0.85,"GBP":-0.80,"AUD":-0.75,"NZD":-0.70,
        "CAD": 0.70,"CHF":-0.65,"JPY":-0.60,
        "XAU":-0.65,"XAG":-0.55,"BTC":-0.30,
        "MXN":-0.50,"ZAR":-0.45,"TRY":-0.40,"NOK":-0.50,"SEK":-0.45,
    }
    def analyze(self, symbol: str) -> Optional[ForexPairProfile]:
        d = PIP._info(symbol)
        if not d: return None
        base = d.get("base",""); quote = d.get("quote","")
        if not base or not quote: return None
        if base=="USD": corr_usd = abs(self._USD_REL.get(quote,0.0))*-1
        else:           corr_usd = self._USD_REL.get(base, 0.0)
        corr_usd  = d.get("corr_usd", corr_usd)
        corr_gold = d.get("corr_gold", 1.0 if base=="XAU" else 0.0)
        if base=="USD": rel="USD_POSITIVE"
        elif quote=="USD": rel="USD_NEGATIVE"
        else: rel="CROSS"
        return ForexPairProfile(
            symbol=symbol, base_currency=base, quote_currency=quote,
            relationship=rel, inverse_symbol=f"{quote}{base}",
            correlation_usd=round(corr_usd,2), correlation_gold=round(corr_gold,2),
            notes=d.get("pair_notes",f"{base} vs {quote}")
        )
    def get_usd_impact(self, usd_dir: str, symbol: str) -> str:
        p = self.analyze(symbol)
        if not p: return "NEUTRAL"
        c = p.correlation_usd
        if usd_dir=="BULLISH_USD":
            return "BULLISH" if c>0.3 else "BEARISH" if c<-0.3 else "NEUTRAL"
        return "BEARISH" if c>0.3 else "BULLISH" if c<-0.3 else "NEUTRAL"
    def describe_pair(self, symbol: str) -> str:
        d = PIP._info(symbol)
        if not d: return f"{symbol}: Haijulikani"
        base=d.get("base","?"); quote=d.get("quote","?")
        notes=d.get("pair_notes",""); tips=d.get("trading_tips",[])
        return f"{symbol}: {base} vs {quote}. {notes}. {tips[0] if tips else ''}"

FOREX_ANALYZER = ForexPairAnalyzer()

# =============================================================================
# SEHEMU 6 ║ SYNTHETIC PROFILER
# =============================================================================

class SyntheticProfiler:
    def get_profile(self, symbol: str) -> Optional[SyntheticProfile]:
        d = SYMBOL_MASTER.get(symbol,{})
        if not d.get("is_synthetic"): return None
        sp = d.get("synthetic_profile",{})
        return SyntheticProfile(
            symbol=symbol,
            volatility_pct=float(sp.get("volatility_pct",0)),
            tick_frequency=str(sp.get("tick_frequency","normal")),
            price_type=str(sp.get("price_type","continuous")),
            spike_direction=str(sp.get("spike_direction","BOTH")),
            spike_prob=float(sp.get("spike_prob",0)),
            best_strategy=str(sp.get("best_strategy","TREND_FOLLOW")),
            typical_atr_pips=float(d.get("typical_atr_pips",100)),
            typical_daily_range_pips=float(d.get("typical_daily_pips",1000)),
            available_24_7=bool(sp.get("available_247",True)),
            available_weekend=bool(sp.get("available_weekend",True)),
            notes=d.get("trading_tips",[""])[0] if d.get("trading_tips") else "",
        )
    def get_recommended_strategy(self, symbol: str) -> str:
        p = self.get_profile(symbol)
        if not p: return "UNKNOWN"
        if p.price_type=="spike":
            return ("SELL_ONLY" if p.spike_direction=="DOWN" else "BUY_ONLY")
        if p.price_type=="range_break": return "BREAKOUT"
        if p.price_type=="step": return "SCALPING"
        if p.price_type=="jump": return "JUMP_FADE"
        vol=p.volatility_pct
        if vol<=25: return "SCALPING/INTRADAY"
        if vol<=75: return "INTRADAY/SWING"
        return "SWING/HTF"
    def get_all_synthetics_ranked(self) -> List[Tuple[str,int]]:
        r=[(s,SYMBOL_MASTER[s].get("opportunity_rank",99)) for s in _SYNTH_SYMS]
        return sorted(r, key=lambda x: x[1])
    def is_available_now(self, symbol: str) -> bool:
        p = self.get_profile(symbol)
        if not p: return True
        if not p.available_24_7: return False
        wd = datetime.now(timezone.utc).weekday()
        return not (wd>=5 and not p.available_weekend)

SYNTH_PROFILER = SyntheticProfiler()

# =============================================================================
# SEHEMU 7 ║ SESSION ANALYZER v3
# =============================================================================

class SessionAnalyzerV3:
    SESSIONS: Dict[str,Dict[str,Any]] = {
        "SYDNEY"        :{"open":21,"close":6, "priority":1},
        "TOKYO"         :{"open":0, "close":9, "priority":2},
        "LONDON"        :{"open":7, "close":16,"priority":4},
        "NEW_YORK"      :{"open":12,"close":21,"priority":4},
        "NY_LONDON_OVL" :{"open":12,"close":16,"priority":5},
        "ASIA"          :{"open":0, "close":7, "priority":2},
        "OFF_PEAK"      :{"open":21,"close":0, "priority":0},
    }
    KILL_ZONES: Dict[str,Dict[str,Any]] = {
        "LONDON_OPEN"   :{"sh":7, "sm":0, "eh":9, "em":0, "mult":1.20,"pri":5},
        "NY_OPEN"       :{"sh":12,"sm":0, "eh":14,"em":0, "mult":1.20,"pri":5},
        "LONDON_CLOSE"  :{"sh":15,"sm":30,"eh":16,"em":30,"mult":1.10,"pri":4},
        "TOKYO_OPEN"    :{"sh":0, "sm":0, "eh":2, "em":0, "mult":1.05,"pri":3},
        "SILVER_BULLET_1":{"sh":3,"sm":0, "eh":4, "em":0, "mult":1.15,"pri":4},
        "SILVER_BULLET_2":{"sh":10,"sm":0,"eh":11,"em":0, "mult":1.15,"pri":4},
        "SILVER_BULLET_3":{"sh":14,"sm":30,"eh":15,"em":30,"mult":1.10,"pri":4},
    }
    DAYS = ["Monday","Tuesday","Wednesday","Thursday","Friday","Saturday","Sunday"]
    DAY_SCORES = {"Monday":60,"Tuesday":90,"Wednesday":95,"Thursday":85,
                  "Friday":70,"Saturday":10,"Sunday":5}

    def get_current_session(self, dt: Optional[datetime]=None) -> str:
        if dt is None: dt=datetime.now(timezone.utc)
        h=dt.hour; wd=dt.weekday()
        if wd>=5: return "WEEKEND"
        if 12<=h<16: return "NY_LONDON_OVL"
        if 7<=h<16:  return "LONDON"
        if 12<=h<21: return "NEW_YORK"
        if 0<=h<9:   return "TOKYO"
        if 21<=h or h<6: return "SYDNEY"
        return "OFF_PEAK"

    def get_kill_zone(self, dt: Optional[datetime]=None) -> Tuple[bool,str,float]:
        if dt is None: dt=datetime.now(timezone.utc)
        nm=dt.hour*60+dt.minute
        for kn,kz in self.KILL_ZONES.items():
            s=kz["sh"]*60+kz["sm"]; e=kz["eh"]*60+kz["em"]
            if s<=nm<e: return True,kn,kz["mult"]
        return False,"",1.0

    def get_lot_multiplier(self, session: str, is_kz: bool=False, kz_mult: float=1.0) -> float:
        bm={"NY_LONDON_OVL":1.20,"LONDON":1.10,"NEW_YORK":1.05,
            "TOKYO":0.90,"SYDNEY":0.80,"ASIA":0.80,
            "OFF_PEAK":0.50,"WEEKEND":0.00}.get(session,1.0)
        return round(bm*kz_mult,2) if is_kz else bm

    def get_session_info(self, symbol: str, dt: Optional[datetime]=None) -> SessionOpportunity:
        if dt is None: dt=datetime.now(timezone.utc)
        sess=self.get_current_session(dt)
        is_kz,kz_name,kz_mult=self.get_kill_zone(dt)
        d=SYMBOL_MASTER.get(symbol,{})
        best_s=d.get("sessions_best",["NY_LONDON_OVL"])
        avoid_s=d.get("sessions_avoid",["OFF_PEAK"])
        is_synth=d.get("is_synthetic",False)
        if sess=="WEEKEND" and not is_synth: score=0.0
        elif sess in avoid_s: score=20.0
        elif sess in best_s:  score=85.0
        else: score=55.0
        if is_kz and sess not in avoid_s: score=min(95.0,score+10)
        if is_synth: score=min(80.0,score+5)
        lvl=(OpportunityLevel.EXCELLENT if score>=85 else OpportunityLevel.GOOD if score>=70
             else OpportunityLevel.MODERATE if score>=55 else OpportunityLevel.WEAK if score>=40
             else OpportunityLevel.AVOID)
        day_range=d.get("typical_daily_pips",100)*{"NY_LONDON_OVL":0.25,"LONDON":0.30,
            "NEW_YORK":0.25,"TOKYO":0.15,"SYDNEY":0.10,"OFF_PEAK":0.05}.get(sess,0.20)
        return SessionOpportunity(
            session=sess, symbol=symbol, score=round(score,1), level=lvl,
            volume_mult=self.get_lot_multiplier(sess,is_kz,kz_mult),
            spread_quality="TIGHT" if score>=70 else "NORMAL" if score>=50 else "WIDE",
            typical_moves_pips=round(day_range,1),
            best_timeframes=d.get("timeframes_best",["H1"]),
            active_hours_utc=[(self.SESSIONS.get(sess,{}).get("open",0),
                               self.SESSIONS.get(sess,{}).get("close",24))],
            notes=f"Kill Zone: {kz_name}" if is_kz else "",
        )

    def get_day_opportunity(self, symbol: str, dt: Optional[datetime]=None) -> DayOpportunity:
        if dt is None: dt=datetime.now(timezone.utc)
        wd=dt.weekday(); day=self.DAYS[wd]
        d=SYMBOL_MASTER.get(symbol,{})
        best=d.get("days_best",["Tuesday","Wednesday","Thursday"])
        is_synth=d.get("is_synthetic",False)
        base_score=float(self.DAY_SCORES.get(day,50))
        if day in best: base_score=min(95.0,base_score+10)
        if wd>=5 and not is_synth: base_score=5.0
        day_mult={"Monday":0.80,"Tuesday":1.10,"Wednesday":1.20,
                  "Thursday":1.05,"Friday":0.75,"Saturday":0.10,"Sunday":0.05}.get(day,1.0)
        lvl=(OpportunityLevel.EXCELLENT if base_score>=85 else OpportunityLevel.GOOD if base_score>=70
             else OpportunityLevel.MODERATE if base_score>=55 else OpportunityLevel.WEAK if base_score>=40
             else OpportunityLevel.AVOID)
        return DayOpportunity(
            day=day, day_num=wd, symbol=symbol, score=round(base_score,1), level=lvl,
            reason=(f"Siku bora kwa {symbol}" if day in best else
                    "Siku ya kawaida" if base_score>=50 else f"{symbol} haipendi {day}"),
            typical_range_pips=round(d.get("typical_daily_pips",100)*day_mult,0),
            best_sessions=d.get("sessions_best",["NY_LONDON_OVL"]),
        )

    def get_best_symbols_for_now(self, symbols: Optional[List[str]]=None,
                                  top_n: int=10) -> List[Tuple[str,float,str]]:
        if symbols is None: symbols=list(SYMBOL_MASTER.keys())
        now=datetime.now(timezone.utc)
        res=[]
        for sym in symbols:
            opp=self.get_session_info(sym,now)
            if opp.score>=50: res.append((sym,opp.score,opp.session))
        return sorted(res, key=lambda x:-x[1])[:top_n]

    def describe_current(self) -> str:
        now=datetime.now(timezone.utc)
        sess=self.get_current_session(now)
        is_kz,kz_name,_=self.get_kill_zone(now)
        day=self.DAYS[now.weekday()]
        lines=[f"⏰ {now.strftime('%H:%M')} UTC | 📅 {day}",
               f"📍 Session: {sess}"+(f" | 🎯 {kz_name}" if is_kz else "")]
        top=self.get_best_symbols_for_now(top_n=5)
        if top:
            lines.append("🏆 Symbols Bora Sasa:")
            for sym,score,s in top:
                cat=SYMBOL_MASTER.get(sym,{}).get("category","")
                cv=cat.value if isinstance(cat,SymbolCategory) else str(cat)
                lines.append(f"   {sym:<30s} score={score:.0f} [{cv}]")
        return "\n".join(lines)

SESSION = SessionAnalyzerV3()

# =============================================================================
# SEHEMU 8 ║ FXSTREET ENGINE — Habari za real-time
# =============================================================================

class FXStreetEngine:
    """
    Pata habari za kiuchumi kutoka FXStreet.
    KANUNI: Habari ni KINGA tu — si msingi wa signals.
    Kama AI haielewi habari, itaendelea na technical analysis.
    """
    BASE_URL   = "https://www.fxstreet.com/economic-calendar"
    CALENDAR   = "https://calendar.fxstreet.com/globalcalendarevents"

    def __init__(self):
        self._cache: List[NewsEvent] = []
        self._ts:    float = 0.0
        self._ttl:   float = 600.0
        self._lock   = threading.Lock()
        self._headers= {
            "User-Agent":("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                          "AppleWebKit/537.36 (KHTML, like Gecko) "
                          "Chrome/120.0.0.0 Safari/537.36"),
            "Accept":"application/json,text/html",
        }

    def fetch_calendar(self, force: bool=False) -> List[NewsEvent]:
        with self._lock:
            if not force and self._cache and time.time()-self._ts < self._ttl:
                return self._cache.copy()
        events: List[NewsEvent]=[]
        if not _REQUESTS: return events
        try:
            now=datetime.now(timezone.utc)
            r=requests.get(self.CALENDAR, params={
                "dateFrom":now.strftime("%Y-%m-%d"),
                "dateTo":(now+timedelta(days=1)).strftime("%Y-%m-%d"),
                "impactTitle":"High,Medium","timezone":"UTC"
            }, headers=self._headers, timeout=15)
            if r.status_code==200:
                events=self._parse(r.json())
                logger.info("FXStreet: %d events",len(events))
        except Exception as e:
            logger.debug("FXStreet: %s",e)
        with self._lock:
            self._cache=events; self._ts=time.time()
        return events

    def _parse(self, data: Any) -> List[NewsEvent]:
        events=[]; items=data if isinstance(data,list) else data.get("events",[])
        for it in items:
            try:
                imp_s=str(it.get("volatility",it.get("impact","LOW"))).upper()
                imp=(NewsImpact.HIGH if "HIGH" in imp_s
                     else NewsImpact.MEDIUM if "MEDIUM" in imp_s
                     else NewsImpact.LOW)
                cur=str(it.get("currency",it.get("country","USD"))).upper()
                name=str(it.get("name",it.get("title","Event")))
                ds=str(it.get("date",it.get("scheduledDate","")))
                try: dt_obj=datetime.fromisoformat(ds.replace("Z","+00:00"))
                except Exception: dt_obj=datetime.now(timezone.utc)
                ts=dt_obj.timestamp(); mins=(ts-time.time())/60
                ev=NewsEvent(
                    event_id=hashlib.md5(f"{cur}{name}{ds}".encode()).hexdigest()[:8],
                    currency=cur, event_name=name, impact=imp,
                    scheduled_utc=ts,
                    actual=str(it.get("actual","")) or None,
                    forecast=str(it.get("forecast","")) or None,
                    previous=str(it.get("previous","")) or None,
                    url=str(it.get("url",self.BASE_URL)),
                    affects_symbols=self._affected(cur,name),
                    minutes_until=round(mins,1),
                    is_blocking=(imp==NewsImpact.HIGH and abs(mins)<=30),
                )
                events.append(ev)
            except Exception: pass
        return sorted(events, key=lambda e:e.scheduled_utc)

    def _affected(self, currency: str, event_name: str) -> List[str]:
        aff=[]; cu=currency.upper(); eu=event_name.upper()
        for sym,d in SYMBOL_MASTER.items():
            base=d.get("base","").upper(); quote=d.get("quote","").upper()
            ns=[n.upper() for n in d.get("news_sensitive",[])]
            if cu in (base,quote): aff.append(sym); continue
            if any(n in eu or eu in n for n in ns):
                if sym not in aff: aff.append(sym)
        return aff[:20]

    def is_news_blocked(self, symbol: str, before_min: int=30,
                         after_min: int=15) -> Tuple[bool,str]:
        for ev in self.fetch_calendar():
            if symbol not in ev.affects_symbols: continue
            if ev.impact not in (NewsImpact.HIGH, NewsImpact.MEDIUM): continue
            mins=ev.minutes_until
            bm=before_min if ev.impact==NewsImpact.HIGH else 10
            if -after_min<=mins<=bm:
                d="kabla" if mins>=0 else "baada"
                return True,(f"Habari {ev.impact.value} {d} {abs(mins):.0f}min: "
                             f"{ev.currency} {ev.event_name}")
        return False,""

    def get_upcoming(self, hours: float=4.0,
                      impacts: Optional[List[NewsImpact]]=None) -> List[NewsEvent]:
        if impacts is None: impacts=[NewsImpact.HIGH,NewsImpact.MEDIUM]
        cutoff=time.time()+hours*3600
        return sorted([ev for ev in self.fetch_calendar()
                       if ev.is_upcoming and ev.scheduled_utc<=cutoff
                       and ev.impact in impacts],
                      key=lambda e:e.scheduled_utc)

    def get_news_impact_score(self, symbol: str) -> float:
        score=0.0
        for ev in self.fetch_calendar():
            if symbol not in ev.affects_symbols: continue
            mins=ev.minutes_until
            if abs(mins)>60: continue
            if ev.impact==NewsImpact.HIGH:   score+=max(0,100-abs(mins)*2)
            elif ev.impact==NewsImpact.MEDIUM:score+=max(0,50-abs(mins)*2)
        return min(100.0,score)

    def get_sentiment(self, events: Optional[List[NewsEvent]]=None) -> Dict[str,str]:
        if events is None:
            events=[ev for ev in self.fetch_calendar() if ev.is_past]
        signals: Dict[str,List[str]]=defaultdict(list)
        for ev in events:
            if ev.actual is None or ev.forecast is None: continue
            try:
                a=float(str(ev.actual).replace("%","").replace("K","000").replace("M","000000"))
                f=float(str(ev.forecast).replace("%","").replace("K","000").replace("M","000000"))
                signals[ev.currency].append("BULLISH" if a>f else "BEARISH")
            except Exception: pass
        return {cur:("BULLISH" if s.count("BULLISH")>s.count("BEARISH")
                     else "BEARISH" if s.count("BEARISH")>s.count("BULLISH")
                     else "NEUTRAL")
                for cur,s in signals.items()}

    def format_summary(self, symbol: str) -> str:
        upcoming=self.get_upcoming(4.0)
        rel=[ev for ev in upcoming if symbol in ev.affects_symbols]
        if not rel: return f"📰 {symbol}: Hakuna habari muhimu ndani ya masaa 4"
        lines=[f"📰 {symbol} — Habari Zinazokuja:"]
        for ev in rel[:5]:
            icon="🔴" if ev.impact==NewsImpact.HIGH else "🟡"
            lines.append(f"  {icon} {ev.currency} {ev.event_name} "
                         f"→ {ev.minutes_until:.0f}min | "
                         f"{'⛔ BLOCKED' if ev.is_blocking else 'Monitor'}")
        return "\n".join(lines)

FXSTREET = FXStreetEngine()

# =============================================================================
# SEHEMU 9 ║ OHLCV MANAGER
# =============================================================================

class OHLCVManager:
    _TF_YF={"M1":"1m","M5":"5m","M15":"15m","M30":"30m","H1":"1h","H4":"1h","D1":"1d","W1":"1wk"}
    _TTL  ={"M1":10,"M5":20,"M15":45,"M30":90,"H1":300,"H4":900,"D1":3600,"W1":86400}

    def __init__(self):
        self._cache: Dict[str,Tuple[pd.DataFrame,float]]={}
        self._lock=threading.RLock()
        self._buf: Dict[str,Dict[str,deque]]=defaultdict(lambda:defaultdict(lambda:deque(maxlen=2000)))

    def push_bar(self, symbol: str, timeframe: str, bar: Dict[str,Any]) -> None:
        with self._lock:
            self._buf[symbol][timeframe].append(bar)
            self._cache.pop(f"{symbol}_{timeframe}",None)

    def get(self, symbol: str, timeframe: str="H1", bars: int=500) -> Optional[pd.DataFrame]:
        key=f"{symbol}_{timeframe}"; ttl=self._TTL.get(timeframe,60.0)
        with self._lock:
            if key in self._cache:
                df,ts=self._cache[key]
                if time.time()-ts<ttl and len(df)>=50: return df.copy()
        df=self._from_bridge(symbol,timeframe,bars)
        if df is not None and len(df)>=50:
            with self._lock: self._cache[key]=(df.copy(),time.time())
            return df.copy()
        if _YF and not PIP.is_synthetic(symbol):
            df=self._from_yf(symbol,timeframe,bars)
            if df is not None and len(df)>=50:
                with self._lock: self._cache[key]=(df.copy(),time.time())
                return df.copy()
        return None

    def _from_bridge(self, symbol: str, tf: str, bars: int) -> Optional[pd.DataFrame]:
        with self._lock: buf=list(self._buf.get(symbol,{}).get(tf,[]))
        if len(buf)<30: return None
        try: return self._norm(pd.DataFrame(buf[-bars:]))
        except Exception: return None

    def _from_yf(self, symbol: str, tf: str, bars: int) -> Optional[pd.DataFrame]:
        ticker=PIP.yf_ticker(symbol)
        if not ticker: return None
        yf_tf=self._TF_YF.get(tf,"1h")
        dpb={"1m":1/1440,"5m":1/288,"15m":1/96,"30m":1/48,"1h":1/24,"1d":1,"1wk":7}.get(yf_tf,1/24)
        days=min(730,max(5,math.ceil(bars*dpb*1.5)))
        try:
            t=yf.Ticker(ticker)
            h=t.history(period=f"{days}d",interval=yf_tf,auto_adjust=True,prepost=False)
            if h.empty: return None
            df=h.reset_index(); df.columns=[c.lower().replace(" ","_") for c in df.columns]
            cm={}
            for c in df.columns:
                if "date" in c or "datetime" in c: cm[c]="time"
                elif c=="volume": cm[c]="tick_volume"
            return self._norm(df.rename(columns=cm)).tail(bars).reset_index(drop=True)
        except Exception as e:
            logger.debug("yfinance %s: %s",symbol,e); return None

    @staticmethod
    def _norm(df: pd.DataFrame) -> pd.DataFrame:
        if df is None or df.empty: return df
        df=df.copy()
        for col in ["open","high","low","close"]:
            if col in df.columns: df[col]=pd.to_numeric(df[col],errors="coerce")
        if "tick_volume" not in df.columns: df["tick_volume"]=100
        if "spread" not in df.columns: df["spread"]=0
        if "time" in df.columns: df["time"]=pd.to_datetime(df["time"],utc=True,errors="coerce")
        df=df.dropna(subset=["open","high","low","close"])
        df=df[df["close"]>0]; df=df[df["high"]>=df["low"]]
        if "time" in df.columns: df=df.sort_values("time")
        return df.reset_index(drop=True)

    def invalidate(self, symbol: str, tf: str="") -> None:
        with self._lock:
            keys=[k for k in self._cache if k.startswith(symbol) and (not tf or k.endswith(tf))]
            for k in keys: del self._cache[k]

OHLCV_MGR = OHLCVManager()

# =============================================================================
# SEHEMU 10 ║ TECH CALC v3 — Indicators zote
# =============================================================================

class TechCalc:
    EPS=1e-10

    @staticmethod
    def atr(df: pd.DataFrame, period: int=14) -> pd.Series:
        if len(df)<period+1: return pd.Series(dtype=float)
        h=df["high"]; l=df["low"]; pc=df["close"].shift(1)
        tr=pd.concat([h-l,(h-pc).abs(),(l-pc).abs()],axis=1).max(axis=1)
        return tr.ewm(alpha=1/period,min_periods=period,adjust=False).mean()

    @staticmethod
    def atr_val(df: pd.DataFrame, p: int=14) -> float:
        s=TechCalc.atr(df,p).dropna(); return float(s.iloc[-1]) if len(s) else 0.0

    @staticmethod
    def rsi(prices: pd.Series, p: int=14) -> pd.Series:
        d=prices.diff(); g=d.clip(lower=0); lo=(-d).clip(lower=0)
        ag=g.ewm(alpha=1/p,min_periods=p,adjust=False).mean()
        al=lo.ewm(alpha=1/p,min_periods=p,adjust=False).mean()
        return 100.0-(100.0/(1.0+ag/(al+TechCalc.EPS)))

    @staticmethod
    def rsi_val(df: pd.DataFrame, p: int=14) -> float:
        s=TechCalc.rsi(df["close"],p).dropna(); return float(s.iloc[-1]) if len(s) else 50.0

    @staticmethod
    def rsi_signal(v: float) -> str:
        if v>=80: return "STRONG_OVERBOUGHT"
        if v>=70: return "OVERBOUGHT"
        if v>=60: return "BULLISH"
        if v<=20: return "STRONG_OVERSOLD"
        if v<=30: return "OVERSOLD"
        if v<=40: return "BEARISH"
        return "NEUTRAL"

    @staticmethod
    def ema(prices: pd.Series, p: int) -> pd.Series:
        return prices.ewm(span=p,adjust=False,min_periods=p).mean()

    @staticmethod
    def ema_val(df: pd.DataFrame, p: int) -> float:
        s=TechCalc.ema(df["close"],p).dropna(); return float(s.iloc[-1]) if len(s) else 0.0

    @staticmethod
    def macd(prices: pd.Series, fast=12, slow=26, sig=9
             ) -> Tuple[pd.Series,pd.Series,pd.Series]:
        f=TechCalc.ema(prices,fast); s=TechCalc.ema(prices,slow)
        ln=f-s; sg=TechCalc.ema(ln,sig); return ln,sg,ln-sg

    @staticmethod
    def macd_vals(df: pd.DataFrame) -> Tuple[float,float,float,str]:
        ml,sl,ht=TechCalc.macd(df["close"])
        def _l(s): v=s.dropna(); return float(v.iloc[-1]) if len(v) else 0.0
        mv,sv,hv=_l(ml),_l(sl),_l(ht)
        cross="NONE"
        if len(ht.dropna())>=2:
            ht2=ht.dropna()
            if ht2.iloc[-2]<0 and ht2.iloc[-1]>0: cross="BULL_CROSS"
            elif ht2.iloc[-2]>0 and ht2.iloc[-1]<0: cross="BEAR_CROSS"
        return mv,sv,hv,cross

    @staticmethod
    def bollinger(prices: pd.Series, p=20, std=2.0) -> Tuple[pd.Series,pd.Series,pd.Series]:
        mid=prices.rolling(p,min_periods=p).mean()
        s=prices.rolling(p,min_periods=p).std()
        return mid+std*s,mid,mid-std*s

    @staticmethod
    def bb_vals(df: pd.DataFrame) -> Tuple[float,float,float,float,bool]:
        u,m,l=TechCalc.bollinger(df["close"])
        def _l(s): v=s.dropna(); return float(v.iloc[-1]) if len(v) else 0.0
        uv,mv,lv=_l(u),_l(m),_l(l)
        c=float(df["close"].iloc[-1])
        rng=uv-lv; pct=((c-lv)/rng) if rng>TechCalc.EPS else 0.5
        squeeze=rng<(df["close"].rolling(20).mean().iloc[-1]*0.005) if len(df)>=20 else False
        return uv,mv,lv,round(pct,3),squeeze

    @staticmethod
    def adx(df: pd.DataFrame, p: int=14) -> Tuple[float,float,float]:
        if len(df)<p+2: return 0.0,0.0,0.0
        h=df["high"]; l=df["low"]; pc=df["close"].shift(1)
        tr=pd.concat([h-l,(h-pc).abs(),(l-pc).abs()],axis=1).max(axis=1)
        pdm=(h-h.shift(1)).clip(lower=0); ndm=(l.shift(1)-l).clip(lower=0)
        pdm=pdm.where(pdm>ndm,0); ndm=ndm.where(ndm>pdm,0)
        def rma(s): return s.ewm(alpha=1/p,min_periods=p,adjust=False).mean()
        tr_s=rma(tr); pdi=100*rma(pdm)/(tr_s+TechCalc.EPS); ndi=100*rma(ndm)/(tr_s+TechCalc.EPS)
        dx=100*((pdi-ndi).abs()/(pdi+ndi+TechCalc.EPS))
        adx_s=dx.ewm(alpha=1/p,min_periods=p,adjust=False).mean()
        def _l(s): v=s.dropna(); return float(v.iloc[-1]) if len(v) else 0.0
        return _l(adx_s),_l(pdi),_l(ndi)

    @staticmethod
    def adx_trend(adx_v: float) -> str:
        if adx_v>=40: return "STRONG_TREND"
        if adx_v>=25: return "TRENDING"
        return "RANGING"

    @staticmethod
    def stochastic(df: pd.DataFrame, k=14, d=3, slow=3) -> Tuple[float,float]:
        if len(df)<k+d: return 50.0,50.0
        h=df["high"].rolling(k).max(); l=df["low"].rolling(k).min()
        kl=100*(df["close"]-l)/(h-l+TechCalc.EPS)
        ks=kl.rolling(slow).mean(); ds=ks.rolling(d).mean()
        def _l(s): v=s.dropna(); return float(v.iloc[-1]) if len(v) else 50.0
        return _l(ks),_l(ds)

    @staticmethod
    def vwap(df: pd.DataFrame, session_start_h: int=7) -> Tuple[float,float,float]:
        if len(df)<2: return 0.0,0.0,0.0
        try:
            if "time" in df.columns:
                dt=pd.to_datetime(df["time"],utc=True,errors="coerce")
                mask=dt.dt.hour>=session_start_h
                d2=df[mask].copy() if mask.any() else df.copy()
            else: d2=df.copy()
            tp=(d2["high"]+d2["low"]+d2["close"])/3
            cv=tp*d2["tick_volume"]; cv_cs=cv.cumsum(); v_cs=d2["tick_volume"].cumsum()
            vw=cv_cs/(v_cs+TechCalc.EPS)
            dev=(tp-vw).rolling(10).std().fillna(0)
            vw_v=float(vw.iloc[-1]); dv=float(dev.iloc[-1])
            return vw_v,vw_v+dv,vw_v-dv
        except Exception: return 0.0,0.0,0.0

    @staticmethod
    def vwap_position(price: float, vwap_v: float) -> str:
        if vwap_v<=0: return "NEUTRAL"
        diff_pct=abs(price-vwap_v)/vwap_v*100
        if diff_pct<0.02: return "AT"
        return "ABOVE" if price>vwap_v else "BELOW"

    @staticmethod
    def cci(df: pd.DataFrame, p: int=20) -> float:
        if len(df)<p: return 0.0
        tp=(df["high"]+df["low"]+df["close"])/3
        ma=tp.rolling(p).mean(); md=tp.rolling(p).apply(lambda x:abs(x-x.mean()).mean())
        s=(tp-ma)/(0.015*md+TechCalc.EPS); v=s.dropna()
        return float(v.iloc[-1]) if len(v) else 0.0

    @staticmethod
    def williams_r(df: pd.DataFrame, p: int=14) -> float:
        if len(df)<p: return -50.0
        h=df["high"].rolling(p).max(); l=df["low"].rolling(p).min()
        wr=((h-df["close"])/(h-l+TechCalc.EPS))*-100
        v=wr.dropna(); return float(v.iloc[-1]) if len(v) else -50.0

    @staticmethod
    def volume_delta(df: pd.DataFrame, p: int=20) -> Tuple[float,float,float]:
        if len(df)<2: return 0.0,0.0,0.5
        up=df["tick_volume"].where(df["close"]>=df["open"],0)
        dn=df["tick_volume"].where(df["close"]<df["open"],0)
        delta=(up-dn).rolling(p,min_periods=1).sum()
        cvd=(up-dn).cumsum()
        def _l(s): v=s.dropna(); return float(v.iloc[-1]) if len(v) else 0.0
        dv=_l(delta); cdv=_l(cvd)
        tv=df["tick_volume"].tail(p).sum()
        uv=df["tick_volume"].where(df["close"]>=df["open"],0).tail(p).sum()
        buy_pct=float(uv/tv) if tv>0 else 0.5
        return dv,cdv,round(buy_pct,3)

    @staticmethod
    def market_regime(adx_v: float, rsi_v: float, ema20: float,
                       ema50: float, close: float) -> MarketRegime:
        if adx_v>=35:
            if close>ema20>ema50: return MarketRegime.STRONG_TREND_UP
            if close<ema20<ema50: return MarketRegime.STRONG_TREND_DOWN
        if adx_v>=25:
            if close>ema50: return MarketRegime.TREND_UP
            if close<ema50: return MarketRegime.TREND_DOWN
        if adx_v>=18:
            return MarketRegime.WEAK_TREND_UP if close>ema20 else MarketRegime.WEAK_TREND_DOWN
        if adx_v>=12: return MarketRegime.RANGING
        return MarketRegime.CHOPPY

    @staticmethod
    def volatility_regime(atr_pct: float) -> VolatilityRegime:
        if atr_pct<0.05:  return VolatilityRegime.NONE
        if atr_pct<0.15:  return VolatilityRegime.VERY_LOW
        if atr_pct<0.35:  return VolatilityRegime.LOW
        if atr_pct<0.65:  return VolatilityRegime.NORMAL
        if atr_pct<0.80:  return VolatilityRegime.ELEVATED
        if atr_pct<0.92:  return VolatilityRegime.HIGH
        if atr_pct<0.98:  return VolatilityRegime.VERY_HIGH
        return VolatilityRegime.EXTREME

    @staticmethod
    def overall_bias(rsi_v: float, macd_h: float, ema20: float,
                      ema50: float, ema200: float, close: float,
                      adx_v: float) -> Tuple[SignalBias,float]:
        score=0.0
        if close>ema200: score+=20
        elif close<ema200: score-=20
        if close>ema50: score+=15
        elif close<ema50: score-=15
        if close>ema20: score+=10
        elif close<ema20: score-=10
        if rsi_v>60: score+=10
        elif rsi_v<40: score-=10
        if macd_h>0: score+=15
        elif macd_h<0: score-=15
        if adx_v>=25:
            if score>0: score+=10
            elif score<0: score-=10
        bias=(SignalBias.STRONG_BUY  if score>=60 else SignalBias.BUY    if score>=25
              else SignalBias.STRONG_SELL if score<=-60 else SignalBias.SELL if score<=-25
              else SignalBias.NEUTRAL)
        return bias,round(score,1)

    def compute_full(self, df: pd.DataFrame, symbol: str,
                      timeframe: str) -> Optional[TechnicalSnapshot]:
        if df is None or len(df)<50: return None
        try:
            c=df["close"]; ts=time.time()
            atr_v=self.atr_val(df); pip_s=PIP.pip_size(symbol)
            atr_pips=PIP.atr_to_pips(symbol,atr_v)
            atr_pct_raw=atr_v/float(c.mean()) if float(c.mean())>EPS else 0.0
            # RSI
            rsi14=self.rsi_val(df,14); rsi21=self.rsi_val(df,21)
            # MACD
            mv,sv,hv,cross=self.macd_vals(df)
            # EMAs
            e8 =self.ema_val(df,8);  e13=self.ema_val(df,13)
            e20=self.ema_val(df,20); e50=self.ema_val(df,50)
            e100=self.ema_val(df,100); e200=self.ema_val(df,200)
            close_v=float(c.iloc[-1])
            ema_trend=("BULLISH" if close_v>e20>e50>e200 and e20>EPS
                       else "BEARISH" if close_v<e20<e50<e200 and e20>EPS
                       else "MIXED" if e20>EPS else "NEUTRAL")
            # BB
            uv,mv_bb,lv,pct,squeeze=self.bb_vals(df)
            width=(uv-lv)/(mv_bb+EPS)*100 if mv_bb>EPS else 0
            # ADX
            adx_v,pdi,ndi=self.adx(df)
            # Stoch
            sk,sd=self.stochastic(df)
            stoch_sig=("OVERBOUGHT" if sk>80 else "OVERSOLD" if sk<20 else "NEUTRAL")
            # VWAP
            vw,vw_u,vw_l=self.vwap(df)
            vw2,vw_u2,vw_l2=self.vwap(df); vw_upper2=vw+2*(vw-vw_l)
            vw_lower2=vw-2*(vw-vw_l); vw_pos=self.vwap_position(close_v,vw)
            # CCI, WillR
            cci_v=self.cci(df); wr_v=self.williams_r(df)
            # Volume
            vol_d,cvd,buy_pct=self.volume_delta(df)
            # ATR percentile
            atr_series=self.atr(df).dropna()
            atr_pct=(float((atr_series<atr_v).mean()) if len(atr_series)>20
                     else atr_pct_raw)
            vol_regime=self.volatility_regime(atr_pct)
            # Regime
            regime=self.market_regime(adx_v,rsi14,e20,e50,close_v)
            # Bias
            bias,bias_score=self.overall_bias(rsi14,hv,e20,e50,e200,close_v,adx_v)
            conf=min(1.0,abs(bias_score)/100*1.5)
            return TechnicalSnapshot(
                symbol=symbol, timeframe=timeframe, timestamp=ts,
                open=float(df["open"].iloc[-1]), high=float(df["high"].iloc[-1]),
                low=float(df["low"].iloc[-1]), close=close_v,
                volume=int(df["tick_volume"].iloc[-1]),
                atr=round(atr_v,PIP.digits(symbol)+1),
                atr_pips=round(atr_pips,1), atr_pct=round(atr_pct,3),
                rsi_14=round(rsi14,1), rsi_21=round(rsi21,1),
                rsi_signal=self.rsi_signal(rsi14),
                macd_line=round(mv,6), macd_signal=round(sv,6),
                macd_hist=round(hv,6), macd_cross=cross,
                ema_8=round(e8,5), ema_13=round(e13,5),
                ema_20=round(e20,5), ema_50=round(e50,5),
                ema_100=round(e100,5), ema_200=round(e200,5),
                ema_trend=ema_trend,
                above_ema20=close_v>e20, above_ema50=close_v>e50,
                above_ema200=close_v>e200,
                bb_upper=round(uv,5), bb_mid=round(mv_bb,5),
                bb_lower=round(lv,5), bb_width=round(width,3),
                bb_pct=pct, bb_squeeze=squeeze,
                adx=round(adx_v,1), plus_di=round(pdi,1),
                minus_di=round(ndi,1), adx_trend=self.adx_trend(adx_v),
                stoch_k=round(sk,1), stoch_d=round(sd,1),
                stoch_signal=stoch_sig,
                vwap=round(vw,5), vwap_upper_1sd=round(vw_u,5),
                vwap_upper_2sd=round(vw_upper2,5),
                vwap_lower_1sd=round(vw_l,5),
                vwap_lower_2sd=round(vw_lower2,5),
                vwap_position=vw_pos,
                cci=round(cci_v,1), williams_r=round(wr_v,1),
                volume_delta=round(vol_d,0), cvd=round(cvd,0),
                buy_vol_pct=buy_pct,
                regime=regime, volatility=vol_regime,
                vol_percentile=round(atr_pct,3),
                bias=bias, bias_score=bias_score,
                bias_confidence=round(conf,3),
            )
        except Exception as e:
            logger.error("TechCalc compute_full %s %s: %s",symbol,timeframe,e)
            return None

TECH = TechCalc()


# =============================================================================
# SEHEMU 11 ║ STRUCTURE ENGINE — ICT/SMC: BOS, MSS, OB, FVG, OTE
# =============================================================================

class StructureEngine:
    """
    ICT/SMC Structure Analysis:
    - BOS (Break of Structure), MSS (Market Structure Shift)
    - Order Blocks (Bullish/Bearish)
    - Fair Value Gaps (FVG)
    - Balanced Price Range (BPR)
    - Liquidity levels (Equal H/L, BSL/SSL)
    - OTE Zones (Optimal Trade Entry — Fibonacci)
    - Premium/Discount/Equilibrium zones
    - DMR (Displacement, Mitigation, Return)
    """
    SWING_LEFT  = 5
    SWING_RIGHT = 3
    OB_BODY_MULT= 1.6
    FVG_ATR_MULT= 0.08
    EQ_THRESH   = 3.0    # Equal H/L threshold pips

    def compute(self, df: pd.DataFrame, symbol: str,
                 timeframe: str) -> Optional[StructureSnapshot]:
        if df is None or len(df)<30: return None
        try:
            c=df["close"]; h=df["high"]; l=df["low"]
            cl=float(c.iloc[-1]); pip_s=PIP.pip_size(symbol)
            ts=StructureSnapshot(symbol=symbol,timeframe=timeframe,timestamp=time.time())

            # Swing points
            highs,lows=self._swings(h,l,5)
            if len(highs)>=2:
                ts.last_swing_high=float(h.iloc[highs[-1]])
                ts.prev_swing_high=float(h.iloc[highs[-2]]) if len(highs)>=2 else 0.0
            if len(lows)>=2:
                ts.last_swing_low=float(l.iloc[lows[-1]])
                ts.prev_swing_low=float(l.iloc[lows[-2]]) if len(lows)>=2 else 0.0

            # BOS / MSS
            bos,bos_dir=self._detect_bos(h,l,c,highs,lows)
            mss,mss_dir=self._detect_mss(h,l,c,highs,lows)
            ts.last_bos=bos_dir; ts.bos_price=bos
            ts.last_mss=mss_dir; ts.mss_price=mss

            # Order Blocks
            bull_ob,bear_ob=self._order_blocks(df,symbol)
            if bull_ob: ts.bull_ob_high,ts.bull_ob_low,ts.bull_ob_strength=bull_ob
            if bear_ob: ts.bear_ob_high,ts.bear_ob_low,ts.bear_ob_strength=bear_ob

            # FVG
            b_fvg,s_fvg=self._fvg(df,symbol)
            if b_fvg: ts.bull_fvg_high,ts.bull_fvg_low=b_fvg; ts.fvg_active=True
            if s_fvg: ts.bear_fvg_high,ts.bear_fvg_low=s_fvg; ts.fvg_active=True

            # BPR (OB + FVG overlap)
            if bull_ob and b_fvg:
                ov_h=min(bull_ob[0],b_fvg[0]); ov_l=max(bull_ob[1],b_fvg[1])
                if ov_h>ov_l:
                    ts.bpr_high=ov_h; ts.bpr_low=ov_l; ts.bpr_active=True
            elif bear_ob and s_fvg:
                ov_h=min(bear_ob[0],s_fvg[0]); ov_l=max(bear_ob[1],s_fvg[1])
                if ov_h>ov_l:
                    ts.bpr_high=ov_h; ts.bpr_low=ov_l; ts.bpr_active=True

            # Liquidity levels
            if ts.last_swing_high>0: ts.nearest_bsl=ts.last_swing_high
            if ts.last_swing_low>0:  ts.nearest_ssl=ts.last_swing_low

            # Equal Highs/Lows
            if len(highs)>=2:
                h1=float(h.iloc[highs[-1]]); h2=float(h.iloc[highs[-2]])
                if PIP.price_to_pips(symbol,abs(h1-h2))<self.EQ_THRESH:
                    ts.equal_highs=max(h1,h2)
            if len(lows)>=2:
                l1=float(l.iloc[lows[-1]]); l2=float(l.iloc[lows[-2]])
                if PIP.price_to_pips(symbol,abs(l1-l2))<self.EQ_THRESH:
                    ts.equal_lows=min(l1,l2)

            # OTE (Fibonacci 0.618-0.786 retracement)
            if ts.last_swing_high>0 and ts.last_swing_low>0:
                swh=ts.last_swing_high; swl=ts.last_swing_low
                rng=swh-swl
                if bos_dir=="UP":
                    ts.ote_low=swl+rng*0.618; ts.ote_high=swl+rng*0.786
                    ts.premium_level=swl+rng*0.618; ts.discount_level=swl+rng*0.382
                else:
                    ts.ote_high=swh-rng*0.618; ts.ote_low=swh-rng*0.786
                    ts.premium_level=swh-rng*0.382; ts.discount_level=swh-rng*0.618
                ts.equilibrium=(swh+swl)/2
                ts.in_ote=(ts.ote_low<=cl<=ts.ote_high)
                # Price zone
                eq=ts.equilibrium; pr=ts.premium_level; dc=ts.discount_level
                if cl>pr:   ts.price_zone="PREMIUM"
                elif cl<dc: ts.price_zone="DISCOUNT"
                elif abs(cl-eq)/eq<0.002 if eq>0 else False: ts.price_zone="EQUILIBRIUM"
                else: ts.price_zone="NEUTRAL"

            # DMR simple
            if len(df)>=10:
                rng=float((h-l).tail(5).mean())
                ts.dmr=round(rng/(PIP.pips_to_price(symbol,100)+EPS)*100,1)

            # Structure bias and score
            score=0.0
            if ts.last_bos=="UP":   score+=30
            elif ts.last_bos=="DOWN": score-=30
            if ts.last_mss=="BULL": score+=20
            elif ts.last_mss=="BEAR": score-=20
            if ts.bull_ob_high>0 and ts.bull_ob_low<=cl<=ts.bull_ob_high: score+=15
            if ts.bear_ob_high>0 and ts.bear_ob_low<=cl<=ts.bear_ob_high: score-=15
            if ts.in_ote:
                score+=(10 if bos_dir=="UP" else -10)
            if ts.fvg_active:
                if ts.bull_fvg_high>0 and ts.bull_fvg_low<=cl<=ts.bull_fvg_high: score+=10
                if ts.bear_fvg_high>0 and ts.bear_fvg_low<=cl<=ts.bear_fvg_high: score-=10
            if ts.bpr_active: score+=(5 if score>0 else -5)
            ts.structure_score=round(min(100,max(-100,score+50)),1)
            ts.structure_bias=("BULLISH" if score>10 else "BEARISH" if score<-10 else "NEUTRAL")
            return ts
        except Exception as e:
            logger.error("StructureEngine %s %s: %s",symbol,timeframe,e)
            return None

    def _swings(self, h: pd.Series, l: pd.Series,
                 n: int=5) -> Tuple[List[int],List[int]]:
        highs=[]; lows=[]
        for i in range(n, len(h)-n):
            if h.iloc[i]==h.iloc[i-n:i+n+1].max(): highs.append(i)
            if l.iloc[i]==l.iloc[i-n:i+n+1].min():  lows.append(i)
        return highs,lows

    def _detect_bos(self, h,l,c,highs,lows) -> Tuple[float,str]:
        if not highs or not lows: return 0.0,""
        cl=float(c.iloc[-1])
        if highs and cl>float(h.iloc[highs[-1]]): return float(h.iloc[highs[-1]]),"UP"
        if lows  and cl<float(l.iloc[lows[-1]]):  return float(l.iloc[lows[-1]]),"DOWN"
        return 0.0,""

    def _detect_mss(self, h,l,c,highs,lows) -> Tuple[float,str]:
        if len(highs)<2 or len(lows)<2: return 0.0,""
        cl=float(c.iloc[-1])
        # MSS = BOS kwa upande kinyume cha trend ya zamani
        if (cl>float(h.iloc[highs[-1]]) and
            float(h.iloc[highs[-1]])<float(h.iloc[highs[-2]])):
            return float(h.iloc[highs[-1]]),"BULL"
        if (cl<float(l.iloc[lows[-1]]) and
            float(l.iloc[lows[-1]])>float(l.iloc[lows[-2]])):
            return float(l.iloc[lows[-1]]),"BEAR"
        return 0.0,""

    def _order_blocks(self, df, symbol) -> Tuple[Optional[tuple],Optional[tuple]]:
        if len(df)<10: return None,None
        bull_ob=None; bear_ob=None
        try:
            for i in range(len(df)-10,len(df)-3):
                bar=df.iloc[i]; nb=df.iloc[i+1]
                # Bullish OB: bearish candle followed by strong bullish move
                body=abs(bar["close"]-bar["open"])
                if (bar["close"]<bar["open"] and
                    nb["close"]>nb["open"] and
                    nb["close"]-nb["open"]>body*self.OB_BODY_MULT):
                    strength=min(100,(nb["close"]-nb["open"])/body*50)
                    if bull_ob is None or strength>bull_ob[2]:
                        bull_ob=(float(bar["high"]),float(bar["low"]),round(strength,1))
                # Bearish OB: bullish candle followed by strong bearish move
                if (bar["close"]>bar["open"] and
                    nb["close"]<nb["open"] and
                    nb["open"]-nb["close"]>body*self.OB_BODY_MULT):
                    strength=min(100,(nb["open"]-nb["close"])/body*50)
                    if bear_ob is None or strength>bear_ob[2]:
                        bear_ob=(float(bar["high"]),float(bar["low"]),round(strength,1))
        except Exception: pass
        return bull_ob,bear_ob

    def _fvg(self, df, symbol) -> Tuple[Optional[tuple],Optional[tuple]]:
        if len(df)<5: return None,None
        bull_fvg=None; bear_fvg=None
        try:
            for i in range(1,min(20,len(df)-1)):
                idx=len(df)-1-i
                if idx<1: break
                prev=df.iloc[idx-1]; curr=df.iloc[idx]; nxt=df.iloc[idx+1]
                # Bullish FVG: gap between prev.high and nxt.low
                if nxt["low"]>prev["high"]:
                    g=nxt["low"]-prev["high"]
                    if bull_fvg is None: bull_fvg=(float(nxt["low"]),float(prev["high"]))
                # Bearish FVG: gap between prev.low and nxt.high
                if nxt["high"]<prev["low"]:
                    if bear_fvg is None: bear_fvg=(float(prev["low"]),float(nxt["high"]))
        except Exception: pass
        return bull_fvg,bear_fvg

STRUCTURE = StructureEngine()

# =============================================================================
# SEHEMU 12 ║ LIVE PRICE MANAGER — Bid/Ask/Spread real-time
# =============================================================================

class LivePriceManager:
    """
    Simamia bei za wakati halisi (Bid/Ask/Spread/Tick).
    Priority: Bridge Buffer → yfinance fallback
    """
    def __init__(self):
        self._cache: Dict[str,Tuple[LivePrice,float]]={}
        self._lock=threading.RLock(); self._ttl=10.0

    def update_from_bridge(self, symbol: str, broker: str,
                            bid: float, ask: float, volume: int=0) -> LivePrice:
        mid=(bid+ask)/2
        spread=PIP.spread_pips(symbol,bid,ask)
        spread_usd=spread*PIP.pip_value(symbol,0.01)
        lp=LivePrice(
            symbol=symbol, broker=broker, bid=bid, ask=ask,
            last=mid, mid=mid, spread_pips=round(spread,2),
            spread_usd=round(spread_usd,4), volume=volume,
            tick_count=1, timestamp=time.time(), source="MT5_BRIDGE"
        )
        with self._lock: self._cache[f"{symbol}_{broker}"]=(lp,time.time())
        return lp

    def get(self, symbol: str, broker: str="EXNESS") -> Optional[LivePrice]:
        key=f"{symbol}_{broker}"
        with self._lock:
            if key in self._cache:
                lp,ts=self._cache[key]
                if time.time()-ts<self._ttl: return lp
        return self._fetch_yf(symbol,broker)

    def _fetch_yf(self, symbol: str, broker: str) -> Optional[LivePrice]:
        if not _YF or PIP.is_synthetic(symbol): return None
        ticker=PIP.yf_ticker(symbol)
        if not ticker: return None
        try:
            t=yf.Ticker(ticker)
            info=t.fast_info
            bid=float(getattr(info,"last_price",0) or 0)
            if bid<=0: return None
            spread_typ=PIP.spread_typical(symbol)
            pip_s=PIP.pip_size(symbol)
            spread_price=spread_typ*pip_s
            ask=bid+spread_price
            lp=LivePrice(
                symbol=symbol, broker=broker, bid=bid, ask=ask,
                last=bid, mid=(bid+ask)/2,
                spread_pips=round(spread_typ,2),
                spread_usd=round(spread_typ*PIP.pip_value(symbol,0.01),4),
                volume=0, tick_count=0,
                timestamp=time.time(), source="YFINANCE"
            )
            with self._lock: self._cache[f"{symbol}_{broker}"]=(lp,time.time())
            return lp
        except Exception: return None

LIVE_PRICE = LivePriceManager()

# =============================================================================
# SEHEMU 13 ║ SYMBOL INTELLIGENCE ENGINE — Mkurugenzi Mkuu
# =============================================================================

class SymbolIntelligenceEngine:
    """
    Engine kuu inayounganisha kila kitu:
    PipEngine + TechCalc + StructureEngine + SessionAnalyzer +
    FXStreetEngine + LivePriceManager + OHLCVManager
    """

    def get_full_snapshot(
        self, symbol: str, broker: str="",
        timeframes: Optional[List[str]]=None,
        bars: int=500,
    ) -> Optional[FullSymbolSnapshot]:
        """
        Pata snapshot kamili ya symbol — kila kitu pamoja.
        """
        if timeframes is None: timeframes=["M5","M15","H1","H4","D1"]
        if not broker:
            d=SYMBOL_MASTER.get(symbol,{})
            broker=d.get("broker","EXNESS")

        d=SYMBOL_MASTER.get(symbol,{})
        cat=d.get("category",SymbolCategory.FOREX_MAJOR)
        now=datetime.now(timezone.utc)

        snap=FullSymbolSnapshot(
            symbol=symbol, broker=broker,
            timestamp=time.time(), category=cat,
        )

        # Live price
        snap.live_price=LIVE_PRICE.get(symbol,broker)

        # Session
        opp=SESSION.get_session_info(symbol,now)
        snap.current_session=opp.session
        is_kz,kz_name,kz_mult=SESSION.get_kill_zone(now)
        snap.is_kill_zone=is_kz; snap.kill_zone_name=kz_name
        snap.session_lot_mult=SESSION.get_lot_multiplier(opp.session,is_kz,kz_mult)
        snap.session_opportunities=[opp]
        snap.day_opportunities=[SESSION.get_day_opportunity(symbol,now)]
        snap.best_timeframes=PIP.timeframes_best(symbol)

        # OHLCV & Technicals
        tf_attrs={"M5":"tech_m5","M15":"tech_m15","H1":"tech_h1",
                  "H4":"tech_h4","D1":"tech_d1","M1":"tech_m1","M30":"tech_m30"}
        struct_tfs={"H1":"structure_h1","H4":"structure_h4","D1":"structure_d1"}

        data_quality=0.0; tf_count=0
        for tf in timeframes:
            df=OHLCV_MGR.get(symbol,tf,bars)
            attr=tf_attrs.get(tf)
            if df is not None and attr:
                tech=TECH.compute_full(df,symbol,tf)
                if tech:
                    setattr(snap,attr,tech)
                    data_quality+=1.0
                    if snap.latest_bar is None:
                        snap.latest_bar=OHLCVSnapshot(
                            symbol=symbol, timeframe=tf,
                            time=df["time"].iloc[-1].timestamp() if "time" in df.columns
                                 else time.time(),
                            open=float(df["open"].iloc[-1]),
                            high=float(df["high"].iloc[-1]),
                            low=float(df["low"].iloc[-1]),
                            close=float(df["close"].iloc[-1]),
                            volume=int(df["tick_volume"].iloc[-1]),
                            broker=broker,
                        )
            # Structure
            struct_attr=struct_tfs.get(tf)
            if df is not None and struct_attr:
                struct=STRUCTURE.compute(df,symbol,tf)
                if struct: setattr(snap,struct_attr,struct)
            tf_count+=1

        snap.data_quality=round(data_quality/max(1,tf_count),2)

        # Spread profile
        if snap.live_price:
            lp=snap.live_price
            typ=PIP.spread_typical(symbol)
            snap.spread_profile=SpreadProfile(
                symbol=symbol, broker=broker,
                current_pips=lp.spread_pips,
                typical_pips=typ, max_pips=PIP.spread_max(symbol),
                status=PIP.spread_status(symbol,lp.spread_pips),
                is_tradeable=lp.spread_pips<=PIP.spread_max(symbol),
                session=opp.session,
            )

        # Volatility
        tech_h1=snap.tech_h1
        if tech_h1:
            snap.volatility=VolatilitySnapshot(
                symbol=symbol, timeframe="H1",
                regime=tech_h1.volatility,
                atr=tech_h1.atr, atr_pips=tech_h1.atr_pips,
                atr_pct=tech_h1.atr_pct, hv_pct=tech_h1.vol_percentile,
                lot_multiplier={"NORMAL":1.0,"LOW":1.15,"ELEVATED":0.85,
                    "HIGH":0.70,"VERY_HIGH":0.50,"EXTREME":0.0,
                    "VERY_LOW":1.20,"NONE":1.30}.get(tech_h1.volatility.value,1.0),
                sl_multiplier={"NORMAL":1.0,"ELEVATED":1.2,"HIGH":1.4,
                    "VERY_HIGH":1.6,"EXTREME":2.0}.get(tech_h1.volatility.value,1.0),
                confidence=tech_h1.bias_confidence,
                description=f"{tech_h1.volatility.value} — ATR {tech_h1.atr_pips:.1f}p",
            )

        # News
        blocked,reason=FXSTREET.is_news_blocked(symbol)
        snap.is_news_blocked=blocked
        snap.news_events=FXSTREET.get_upcoming(2.0,
                            [NewsImpact.HIGH,NewsImpact.MEDIUM])[:5]

        # Forex pair profile
        if d.get("category") in (SymbolCategory.FOREX_MAJOR,SymbolCategory.FOREX_MINOR,
                                   SymbolCategory.FOREX_EXOTIC):
            snap.forex_pair=FOREX_ANALYZER.analyze(symbol)

        # Synthetic profile
        if d.get("is_synthetic"):
            snap.synthetic=SYNTH_PROFILER.get_profile(symbol)

        # Overall bias (from H1 tech)
        if tech_h1:
            snap.overall_bias=tech_h1.bias
            snap.overall_score=float(abs(tech_h1.bias_score))

        return snap

    def get_quick_bias(self, symbol: str, timeframe: str="H1") -> SignalBias:
        """Pata bias ya haraka bila snapshot kamili."""
        df=OHLCV_MGR.get(symbol,timeframe,200)
        if df is None: return SignalBias.NEUTRAL
        tech=TECH.compute_full(df,symbol,timeframe)
        return tech.bias if tech else SignalBias.NEUTRAL

    def format_snapshot(self, snap: FullSymbolSnapshot) -> str:
        """Tengeneza report ya maandishi."""
        lines=[]
        lines.append("="*64)
        lines.append(f"  📊 {snap.symbol} ({snap.broker})")
        lines.append("="*64)

        # Price
        if snap.live_price:
            lp=snap.live_price
            lines.append(f"  💰 Bid={PIP.fmt(snap.symbol,lp.bid)}  "
                         f"Ask={PIP.fmt(snap.symbol,lp.ask)}  "
                         f"Spread={lp.spread_pips:.1f}p [{snap.spread_profile.status if snap.spread_profile else '?'}]")

        # Session
        kz_str=f" 🎯 {snap.kill_zone_name}" if snap.is_kill_zone else ""
        lines.append(f"  ⏰ {snap.current_session}{kz_str}  "
                     f"LotMult={snap.session_lot_mult:.2f}x")

        # Technicals H1
        t=snap.tech_h1
        if t:
            lines.append(f"  📈 H1: RSI={t.rsi_14:.1f}[{t.rsi_signal}]  "
                         f"MACD={t.macd_hist:.6f}[{t.macd_cross}]  "
                         f"ADX={t.adx:.1f}[{t.adx_trend}]")
            lines.append(f"      EMA: 20={PIP.fmt(snap.symbol,t.ema_20)}  "
                         f"50={PIP.fmt(snap.symbol,t.ema_50)}  "
                         f"200={PIP.fmt(snap.symbol,t.ema_200)}")
            lines.append(f"      VWAP={PIP.fmt(snap.symbol,t.vwap)}[{t.vwap_position}]  "
                         f"BB%={t.bb_pct:.2f}  Squeeze={'YES' if t.bb_squeeze else 'no'}")
            lines.append(f"      Volatility={t.volatility.value}  ATR={t.atr_pips:.1f}p")
            lines.append(f"      Regime={t.regime.value}")
            lines.append(f"  🧠 Bias={t.bias.value}  Score={t.bias_score:.1f}  "
                         f"Conf={t.bias_confidence:.0%}")

        # Structure H1
        st=snap.structure_h1
        if st:
            lines.append(f"  🏗️  Structure: BOS={st.last_bos or 'NONE'}  "
                         f"MSS={st.last_mss or 'NONE'}  Zone={st.price_zone}")
            if st.bull_ob_high>0:
                lines.append(f"     BullOB: {PIP.fmt(snap.symbol,st.bull_ob_low)}-"
                             f"{PIP.fmt(snap.symbol,st.bull_ob_high)}")
            if st.in_ote:
                lines.append(f"     ✅ IN OTE ZONE! "
                             f"{PIP.fmt(snap.symbol,st.ote_low)}-{PIP.fmt(snap.symbol,st.ote_high)}")

        # News
        if snap.is_news_blocked:
            lines.append(f"  ⛔ NEWS BLOCKED!")
        elif snap.news_events:
            lines.append(f"  📰 Habari: {len(snap.news_events)} zinakuja")

        # Day opportunity
        if snap.day_opportunities:
            do=snap.day_opportunities[0]
            lines.append(f"  📅 {do.day}: score={do.score:.0f} [{do.level.value}]  "
                         f"Range~{do.typical_range_pips:.0f}p")

        # Tips
        tips=PIP.trading_tips(snap.symbol)
        if tips:
            lines.append(f"  💡 {tips[0]}")

        lines.append("="*64)
        return "\n".join(lines)


SIE = SymbolIntelligenceEngine()

# =============================================================================
# SEHEMU 14 ║ OPPORTUNITY SCANNER — AI Gundua symbols bora
# =============================================================================

class OpportunityScanner:
    """
    Scanner ya fursa bora kwa AI:
    - Gundua symbols zinazotoa signals nyingi kwa session hii
    - Panga kwa opportunity score
    - Toa mapendekezo ya timeframe na mode
    """

    def scan_all(
        self,
        symbols: Optional[List[str]] = None,
        top_n: int = 10,
        min_score: float = 60.0,
    ) -> List[Dict[str, Any]]:
        """
        Scan symbols zote na pata bora zaidi kwa wakati huu.
        Returns list ya dicts yenye maelezo ya kila opportunity.
        """
        if symbols is None:
            symbols = list(SYMBOL_MASTER.keys())

        now    = datetime.now(timezone.utc)
        results: List[Dict[str, Any]] = []

        for sym in symbols:
            try:
                opp    = SESSION.get_session_info(sym, now)
                day_o  = SESSION.get_day_opportunity(sym, now)
                d      = SYMBOL_MASTER.get(sym, {})
                is_syn = d.get("is_synthetic", False)

                # Combined score
                combined = opp.score * 0.60 + day_o.score * 0.40

                # Bonus kwa synthetic ikiwa vikundi vya vizuri
                if is_syn and combined >= 50: combined = min(95.0, combined + 5)

                if combined < min_score: continue

                cat = d.get("category", "")
                cat_v = cat.value if isinstance(cat, SymbolCategory) else str(cat)

                results.append({
                    "symbol"          : sym,
                    "broker"          : d.get("broker", "?"),
                    "category"        : cat_v,
                    "session"         : opp.session,
                    "session_score"   : opp.score,
                    "day"             : day_o.day,
                    "day_score"       : day_o.score,
                    "combined_score"  : round(combined, 1),
                    "level"           : (OpportunityLevel.EXCELLENT if combined>=85
                                         else OpportunityLevel.GOOD if combined>=70
                                         else OpportunityLevel.MODERATE),
                    "is_kill_zone"    : SESSION.get_kill_zone(now)[0],
                    "best_timeframes" : PIP.timeframes_best(sym),
                    "lot_mult"        : opp.volume_mult,
                    "typical_move_pips": opp.typical_moves_pips,
                    "spread_quality"  : opp.spread_quality,
                    "is_synthetic"    : is_syn,
                    "confidence_min"  : PIP.confidence_min(sym),
                    "news_sensitive"  : PIP.news_sensitivity(sym)[:3],
                })
            except Exception:
                pass

        results.sort(key=lambda x: -x["combined_score"])
        return results[:top_n]

    def get_best_by_category(
        self,
        category: SymbolCategory,
        top_n: int = 5,
    ) -> List[Dict[str, Any]]:
        """Pata symbols bora kwa category maalum."""
        syms = [s for s,d in SYMBOL_MASTER.items()
                if d.get("category") == category]
        return self.scan_all(syms, top_n=top_n, min_score=50.0)

    def get_best_synthetic(self, top_n: int=5) -> List[Dict[str,Any]]:
        return self.get_best_by_category(SymbolCategory.SYNTHETIC, top_n)

    def get_best_forex(self, top_n: int=5) -> List[Dict[str,Any]]:
        syms=[s for s,d in SYMBOL_MASTER.items()
              if d.get("category") in (SymbolCategory.FOREX_MAJOR,
                                       SymbolCategory.FOREX_MINOR)]
        return self.scan_all(syms, top_n=top_n, min_score=55.0)

    def format_scan_results(self, results: List[Dict[str,Any]]) -> str:
        if not results: return "⚠️ Hakuna opportunities zilizopita filter"
        lines = [f"🔍 OPPORTUNITY SCAN — {datetime.now(timezone.utc).strftime('%H:%M')} UTC"]
        lines.append("─"*60)
        for r in results:
            lvl = r["level"].value if isinstance(r["level"],OpportunityLevel) else str(r["level"])
            icon = "🔥" if r["combined_score"]>=85 else "✅" if r["combined_score"]>=70 else "📊"
            lines.append(
                f"{icon} {r['symbol']:<30} {r['broker']:<8} "
                f"score={r['combined_score']:.0f} [{lvl}]"
            )
            lines.append(
                f"   Cat={r['category']} | Session={r['session']} "
                f"| TFs={','.join(r['best_timeframes'][:3])}"
            )
        return "\n".join(lines)


SCANNER = OpportunityScanner()

# =============================================================================
# SEHEMU 15 ║ MTF INTEGRATION — Kushirikiana na MTF_MANAGER.py
# =============================================================================

class MTFIntegration:
    """
    Inashirikiana na MTF_MANAGER.py kwa uchambuzi wa Multi-Timeframe.
    Inatoa HTF bias na LTF entry signals kwa AI.
    """

    def get_mtf_alignment(
        self, symbol: str,
        htf_tfs: Optional[List[str]] = None,
        ltf_tfs: Optional[List[str]] = None,
        bars: int = 300,
    ) -> Dict[str, Any]:
        """
        Pata alignment ya timeframes nyingi.
        Returns dict na: htf_bias, ltf_bias, aligned, alignment_score
        """
        if htf_tfs is None: htf_tfs = ["H4", "D1"]
        if ltf_tfs is None: ltf_tfs = ["M5", "M15"]

        htf_biases: List[SignalBias] = []
        ltf_biases: List[SignalBias] = []

        for tf in htf_tfs:
            df = OHLCV_MGR.get(symbol, tf, bars)
            if df is None: continue
            tech = TECH.compute_full(df, symbol, tf)
            if tech: htf_biases.append(tech.bias)

        for tf in ltf_tfs:
            df = OHLCV_MGR.get(symbol, tf, bars)
            if df is None: continue
            tech = TECH.compute_full(df, symbol, tf)
            if tech: ltf_biases.append(tech.bias)

        # Hesabu consensus
        def consensus(biases: List[SignalBias]) -> Tuple[SignalBias, float]:
            if not biases: return SignalBias.NEUTRAL, 0.0
            bull = sum(1 for b in biases if b in (SignalBias.BUY, SignalBias.STRONG_BUY))
            bear = sum(1 for b in biases if b in (SignalBias.SELL, SignalBias.STRONG_SELL))
            total = len(biases)
            if bull/total >= 0.67:
                return (SignalBias.STRONG_BUY if bull/total >= 0.84
                        else SignalBias.BUY), bull/total
            if bear/total >= 0.67:
                return (SignalBias.STRONG_SELL if bear/total >= 0.84
                        else SignalBias.SELL), bear/total
            return SignalBias.NEUTRAL, 0.5

        htf_cons, htf_conf = consensus(htf_biases)
        ltf_cons, ltf_conf = consensus(ltf_biases)

        # Alignment score
        aligned = (htf_cons in (SignalBias.BUY, SignalBias.STRONG_BUY) and
                   ltf_cons in (SignalBias.BUY, SignalBias.STRONG_BUY)) or \
                  (htf_cons in (SignalBias.SELL, SignalBias.STRONG_SELL) and
                   ltf_cons in (SignalBias.SELL, SignalBias.STRONG_SELL))

        alignment_score = round((htf_conf * 0.6 + ltf_conf * 0.4) * 100, 1)
        if not aligned: alignment_score = max(0, alignment_score - 30)

        return {
            "symbol"          : symbol,
            "htf_bias"        : htf_cons.value,
            "ltf_bias"        : ltf_cons.value,
            "htf_confidence"  : round(htf_conf, 3),
            "ltf_confidence"  : round(ltf_conf, 3),
            "aligned"         : aligned,
            "alignment_score" : alignment_score,
            "trade_direction" : (htf_cons.value if aligned
                                 else "NO_TRADE" if not aligned else "NEUTRAL"),
            "htf_timeframes"  : htf_tfs,
            "ltf_timeframes"  : ltf_tfs,
        }

    def should_trade(self, symbol: str, proposed_direction: str) -> Tuple[bool, str]:
        """
        Angalia kama biashara inapaswa kufanywa kwa direction hii.
        Returns (should_trade, reason)
        """
        mtf = self.get_mtf_alignment(symbol)
        htf = mtf["htf_bias"]
        if "BUY" in htf and proposed_direction == "BUY":
            return True, f"HTF bias {htf} inakubaliana na BUY"
        if "SELL" in htf and proposed_direction == "SELL":
            return True, f"HTF bias {htf} inakubaliana na SELL"
        if htf == "NEUTRAL":
            return True, "HTF ni NEUTRAL — trade inawezekana na signal nzuri"
        return False, f"HTF bias {htf} inapinga {proposed_direction}"


MTF = MTFIntegration()

# =============================================================================
# SEHEMU 16 ║ CONVENIENCE FUNCTIONS — API rahisi
# =============================================================================

def get_info(symbol: str) -> Optional[Dict[str, Any]]:
    """Pata taarifa za symbol kutoka SYMBOL_MASTER."""
    return SYMBOL_MASTER.get(symbol)

def get_snapshot(symbol: str, broker: str = "",
                  timeframes: Optional[List[str]] = None) -> Optional[FullSymbolSnapshot]:
    """Pata snapshot kamili ya symbol."""
    return SIE.get_full_snapshot(symbol, broker, timeframes)

def get_tech(symbol: str, timeframe: str = "H1",
              bars: int = 400) -> Optional[TechnicalSnapshot]:
    """Pata technical indicators kwa symbol na timeframe."""
    df = OHLCV_MGR.get(symbol, timeframe, bars)
    if df is None: return None
    return TECH.compute_full(df, symbol, timeframe)

def get_structure(symbol: str, timeframe: str = "H1",
                   bars: int = 400) -> Optional[StructureSnapshot]:
    """Pata ICT structure kwa symbol na timeframe."""
    df = OHLCV_MGR.get(symbol, timeframe, bars)
    if df is None: return None
    return STRUCTURE.compute(df, symbol, timeframe)

def get_live_price(symbol: str, broker: str = "EXNESS") -> Optional[LivePrice]:
    """Pata bei ya wakati halisi."""
    return LIVE_PRICE.get(symbol, broker)

def price_to_pips(symbol: str, distance: float) -> float:
    return PIP.price_to_pips(symbol, distance)

def pips_to_price(symbol: str, pips: float) -> float:
    return PIP.pips_to_price(symbol, pips)

def compute_pnl(symbol: str, lot: float, open_p: float,
                 close_p: float, direction: str = "BUY") -> float:
    return PIP.pnl(symbol, lot, open_p, close_p, direction)

def compute_lot(symbol: str, balance: float, risk_pct: float,
                 sl_pips: float) -> float:
    return PIP.lot_for_risk(symbol, balance, risk_pct, sl_pips)

def is_news_blocked(symbol: str) -> Tuple[bool, str]:
    return FXSTREET.is_news_blocked(symbol)

def get_best_symbols_now(top_n: int = 10) -> List[Dict[str, Any]]:
    return SCANNER.scan_all(top_n=top_n)

def get_session_now() -> str:
    return SESSION.get_current_session()

def is_kill_zone_now() -> Tuple[bool, str, float]:
    return SESSION.get_kill_zone()

def get_mtf_bias(symbol: str) -> str:
    """Pata MTF bias kwa symbol."""
    return MTF.get_mtf_alignment(symbol)["htf_bias"]

def describe_symbol(symbol: str) -> str:
    """Elezea symbol kwa maandishi."""
    return FOREX_ANALYZER.describe_pair(symbol)

def get_synthetic_strategy(symbol: str) -> str:
    """Pata strategy inayofaa kwa synthetic."""
    return SYNTH_PROFILER.get_recommended_strategy(symbol)

def get_spread_status(symbol: str, current_spread: float) -> str:
    return PIP.spread_status(symbol, current_spread)

def get_all_symbols() -> List[str]:
    return list(SYMBOL_MASTER.keys())

def get_symbols_by_broker(broker: str) -> List[str]:
    return [s for s,d in SYMBOL_MASTER.items()
            if d.get("broker","").upper() == broker.upper()]

def get_symbols_by_category(cat: SymbolCategory) -> List[str]:
    return [s for s,d in SYMBOL_MASTER.items() if d.get("category") == cat]

def get_synthetic_symbols() -> List[str]:
    return _SYNTH_SYMS.copy()


# =============================================================================
# SEHEMU 17 ║ SELF-TEST — Tests 56+ za kuhakikisha kila kitu kinafanya kazi
# =============================================================================

def _run_self_test() -> None:
    """Self-test ya SYMBOL_INFO.py — hakikisha kila kitu kimefanya kazi."""
    import sys

    print("=" * 64)
    print("  📊 SYMBOL_INFO.py v15 — Self Test")
    print("=" * 64)

    passed = 0; failed = 0

    def ok(name: str, cond: bool, info: str = "") -> None:
        nonlocal passed, failed
        if cond:
            passed += 1; print(f"  ✅ {name}")
        else:
            failed += 1; print(f"  ❌ {name}  {info}")

    # ── SYMBOL_MASTER ─────────────────────────────────────────────────────────
    print("\n  ── SYMBOL_MASTER ──")
    ok("Symbols zote: 96+",       len(SYMBOL_MASTER) >= 95,
       f"zina={len(SYMBOL_MASTER)}")
    ok("Exness symbols 44+",      len(_EXNESS_SYMS) >= 44,
       f"zina={len(_EXNESS_SYMS)}")
    ok("Deriv symbols 52+",       len(_DERIV_SYMS) >= 51,
       f"zina={len(_DERIV_SYMS)}")
    ok("Synthetic symbols 29+",   len(_SYNTH_SYMS) >= 29,
       f"zina={len(_SYNTH_SYMS)}")
    ok("XAUUSDm ipo",             "XAUUSDm" in SYMBOL_MASTER)
    ok("XAUUSD ipo",              "XAUUSD" in SYMBOL_MASTER)
    ok("Volatility 75 ipo",       "Volatility 75 Index" in SYMBOL_MASTER)
    ok("Crash 500 ipo",           "Crash 500 Index" in SYMBOL_MASTER)
    ok("Boom 1000 ipo",           "Boom 1000 Index" in SYMBOL_MASTER)
    ok("Step Index ipo",          "Step Index" in SYMBOL_MASTER)
    ok("DEX 600 UP ipo",          "DEX 600 UP Index" in SYMBOL_MASTER)
    ok("Jump 100 ipo",            "Jump 100 Index" in SYMBOL_MASTER)
    ok("EURUSDm ipo",             "EURUSDm" in SYMBOL_MASTER)
    ok("GBPJPYm ipo",             "GBPJPYm" in SYMBOL_MASTER)
    ok("BTCUSDm ipo",             "BTCUSDm" in SYMBOL_MASTER)
    ok("USTECHm ipo",             "USTECHm" in SYMBOL_MASTER)

    # ── PIP ENGINE ────────────────────────────────────────────────────────────
    print("\n  ── PipEngine ──")
    ok("XAUUSDm pip=0.1",         PIP.pip_size("XAUUSDm") == 0.1)
    ok("EURUSDm pip=0.0001",      PIP.pip_size("EURUSDm") == 0.0001)
    ok("USDJPYm pip=0.01",        PIP.pip_size("USDJPYm") == 0.01)
    ok("V75 pip=0.01",            PIP.pip_size("Volatility 75 Index") == 0.01)
    ok("Step pip=0.1",            PIP.pip_size("Step Index") == 0.1)
    ok("BTCUSDm pip=1.0",         PIP.pip_size("BTCUSDm") == 1.0)
    ok("XAUUSDm digits=2",        PIP.digits("XAUUSDm") == 2)
    ok("EURUSDm digits=5",        PIP.digits("EURUSDm") == 5)

    # price_to_pips
    xau_p2p = PIP.price_to_pips("XAUUSDm", 1.0)
    ok("XAUUSDm 1.0 price=10 pips",  abs(xau_p2p - 10.0) < 0.1, f"got={xau_p2p}")
    eur_p2p = PIP.price_to_pips("EURUSDm", 0.0100)
    ok("EURUSDm 0.01 price=100 pips", abs(eur_p2p - 100.0) < 0.1, f"got={eur_p2p}")

    # sl_price
    sl = PIP.sl_price("XAUUSDm", 2400.0, 150, "BUY")
    ok("XAUUSDm SL BUY 150p",     abs(sl - 2385.0) < 0.5, f"got={sl}")
    sl2 = PIP.sl_price("EURUSDm", 1.10000, 80, "SELL")
    ok("EURUSDm SL SELL 80p",     abs(sl2 - (1.10000 + 0.0080)) < 0.00005, f"got={sl2}")

    # lot_for_risk
    lot = PIP.lot_for_risk("XAUUSDm", 10000, 0.01, 150)
    ok("XAUUSDm lot_for_risk>0",  lot > 0, f"got={lot}")
    ok("XAUUSDm lot_for_risk<=max", lot <= PIP.lot_max("XAUUSDm"), f"got={lot}")

    # pnl
    pnl = PIP.pnl("EURUSDm", 0.1, 1.10000, 1.10100, "BUY")
    ok("EURUSDm PNL BUY 10p",     abs(pnl - 10.0) < 0.5, f"got={pnl}")

    # spread_status
    ok("Spread NORMAL",           PIP.spread_status("XAUUSDm", 2.0) == "NORMAL")
    ok("Spread HIGH",             PIP.spread_status("XAUUSDm", 25.0) in ("HIGH","SPIKE"))

    # is_ functions
    ok("XAUUSDm is_commodity",    SYMBOL_MASTER["XAUUSDm"].get("is_commodity",False))
    ok("USDJPYm is_jpy",          PIP.is_jpy("USDJPYm"))
    ok("V75 is_synthetic",        PIP.is_synthetic("Volatility 75 Index"))
    ok("BTCUSDm is_crypto",       PIP.is_crypto("BTCUSDm"))
    ok("USTECHm is_index",        PIP.is_index("USTECHm"))
    ok("EURUSDm NOT synthetic",   not PIP.is_synthetic("EURUSDm"))

    # ── FOREX PAIR ANALYZER ───────────────────────────────────────────────────
    print("\n  ── ForexPairAnalyzer ──")
    p = FOREX_ANALYZER.analyze("EURUSDm")
    ok("EURUSDm profile not None", p is not None)
    if p:
        ok("EURUSD base=EUR",        p.base_currency == "EUR")
        ok("EURUSD quote=USD",       p.quote_currency == "USD")
        ok("EURUSD USD_NEGATIVE",    p.relationship == "USD_NEGATIVE")
        ok("EURUSD corr_usd<0",      p.correlation_usd < 0)
    p2 = FOREX_ANALYZER.analyze("USDJPYm")
    if p2:
        ok("USDJPY USD_POSITIVE",    p2.relationship == "USD_POSITIVE")
        ok("USDJPY corr_usd>0",      p2.correlation_usd > 0)
    p3 = FOREX_ANALYZER.analyze("EURGBPm")
    if p3:
        ok("EURGBP CROSS",           p3.relationship == "CROSS")

    # ── SYNTHETIC PROFILER ────────────────────────────────────────────────────
    print("\n  ── SyntheticProfiler ──")
    sp = SYNTH_PROFILER.get_profile("Volatility 75 Index")
    ok("V75 profile not None",    sp is not None)
    if sp:
        ok("V75 volatility=75%",     abs(sp.volatility_pct - 75.0) < 1.0)
        ok("V75 available_247",      sp.available_24_7)
        ok("V75 available_weekend",  sp.available_weekend)
    sp2 = SYNTH_PROFILER.get_profile("Crash 500 Index")
    if sp2:
        ok("Crash500 spike DOWN",    sp2.spike_direction == "DOWN")
    sp3 = SYNTH_PROFILER.get_profile("Boom 1000 Index")
    if sp3:
        ok("Boom1000 spike UP",      sp3.spike_direction == "UP")
    strat = SYNTH_PROFILER.get_recommended_strategy("Step Index")
    ok("Step strategy SCALPING",  "SCALPING" in strat, f"got={strat}")
    ok("Crash SELL_ONLY",         "SELL_ONLY" in SYNTH_PROFILER.get_recommended_strategy("Crash 1000 Index"))
    ok("Boom BUY_ONLY",           "BUY_ONLY" in SYNTH_PROFILER.get_recommended_strategy("Boom 500 Index"))

    # ── SESSION ANALYZER ──────────────────────────────────────────────────────
    print("\n  ── SessionAnalyzer ──")
    sess = SESSION.get_current_session()
    ok("get_current_session str",  isinstance(sess, str) and len(sess) > 0)
    is_kz, kz_name, kz_mult = SESSION.get_kill_zone()
    ok("get_kill_zone bool",       isinstance(is_kz, bool))
    ok("get_kill_zone mult>=0",    kz_mult >= 0)
    opp = SESSION.get_session_info("XAUUSDm")
    ok("XAUUSDm session opp",      isinstance(opp, SessionOpportunity))
    ok("opp score 0-100",          0 <= opp.score <= 100)
    do = SESSION.get_day_opportunity("XAUUSDm")
    ok("XAUUSDm day opportunity",  isinstance(do, DayOpportunity))
    ok("day score 0-100",          0 <= do.score <= 100)
    top = SESSION.get_best_symbols_for_now(top_n=5)
    ok("get_best_symbols list",    isinstance(top, list))
    # V75 available anytime
    opp_v75 = SESSION.get_session_info("Volatility 75 Index")
    ok("V75 score>0 any session",  opp_v75.score > 0)

    # ── TECH CALC ─────────────────────────────────────────────────────────────
    print("\n  ── TechCalc ──")
    # Tengeneza synthetic DataFrame
    np.random.seed(42)
    n = 200; close = 2400.0 + np.cumsum(np.random.randn(n) * 2)
    df_test = pd.DataFrame({
        "open"       : close - abs(np.random.randn(n)*0.5),
        "high"       : close + abs(np.random.randn(n)*1.5),
        "low"        : close - abs(np.random.randn(n)*1.5),
        "close"      : close,
        "tick_volume": np.random.randint(100,1000,n),
        "spread"     : np.full(n,15),
        "time"       : pd.date_range("2026-01-01",periods=n,freq="5min",tz="UTC")
    })
    df_test["high"] = df_test[["high","open","close"]].max(axis=1)
    df_test["low"]  = df_test[["low","open","close"]].min(axis=1)

    atr_v = TECH.atr_val(df_test)
    ok("ATR computed >0",          atr_v > 0, f"got={atr_v:.4f}")

    rsi_v = TECH.rsi_val(df_test)
    ok("RSI 0-100",                0 <= rsi_v <= 100, f"got={rsi_v:.1f}")

    ema20 = TECH.ema_val(df_test, 20)
    ok("EMA20 >0",                 ema20 > 0, f"got={ema20:.2f}")
    ema200 = TECH.ema_val(df_test, 200)
    ok("EMA200 >0",                ema200 > 0, f"got={ema200:.2f}")

    mv,sv,hv,cross = TECH.macd_vals(df_test)
    ok("MACD histogram float",     isinstance(hv, float))
    ok("MACD cross valid",         cross in ("BULL_CROSS","BEAR_CROSS","NONE"))

    uv,mv2,lv,pct,sq = TECH.bb_vals(df_test)
    ok("BB upper>lower",           uv > lv, f"upper={uv:.2f} lower={lv:.2f}")
    ok("BB pct 0-1",               0 <= pct <= 1, f"got={pct:.3f}")

    adx_v,pdi,ndi = TECH.adx(df_test)
    ok("ADX >=0",                  adx_v >= 0, f"got={adx_v:.1f}")
    ok("ADX trend string",         TECH.adx_trend(adx_v) in ("STRONG_TREND","TRENDING","RANGING"))

    sk,sd = TECH.stochastic(df_test)
    ok("Stoch K 0-100",            0 <= sk <= 100, f"got={sk:.1f}")

    vw,vw_u,vw_l = TECH.vwap(df_test)
    ok("VWAP >0",                  vw > 0, f"got={vw:.2f}")

    cci_v = TECH.cci(df_test)
    ok("CCI float",                isinstance(cci_v, float))

    wr_v = TECH.williams_r(df_test)
    ok("WillR -100 to 0",          -100 <= wr_v <= 0, f"got={wr_v:.1f}")

    vol_d,cvd,buy_pct = TECH.volume_delta(df_test)
    ok("Buy vol pct 0-1",          0 <= buy_pct <= 1, f"got={buy_pct:.3f}")

    # Full compute
    snap = TECH.compute_full(df_test, "XAUUSDm", "M5")
    ok("TechCalc.compute_full",    snap is not None)
    if snap:
        ok("TechCalc bias enum",   isinstance(snap.bias, SignalBias))
        ok("TechCalc regime enum", isinstance(snap.regime, MarketRegime))
        ok("TechCalc vol enum",    isinstance(snap.volatility, VolatilityRegime))
        ok("TechCalc bias_score",  -100 <= snap.bias_score <= 100, f"got={snap.bias_score}")
        ok("TechCalc atr_pips",    snap.atr_pips > 0)
        ok("TechCalc close correct", abs(snap.close - close[-1]) < 0.01)

    # ── STRUCTURE ENGINE ──────────────────────────────────────────────────────
    print("\n  ── StructureEngine ──")
    struct = STRUCTURE.compute(df_test, "XAUUSDm", "H1")
    ok("StructureEngine not None", struct is not None)
    if struct:
        ok("Structure bias valid",   struct.structure_bias in ("BULLISH","BEARISH","NEUTRAL"))
        ok("Structure score 0-100",  0 <= struct.structure_score <= 100, f"got={struct.structure_score}")

    # ── OPPORTUNITY SCANNER ───────────────────────────────────────────────────
    print("\n  ── OpportunityScanner ──")
    results = SCANNER.scan_all(top_n=10, min_score=30)
    ok("Scanner returns list",    isinstance(results, list))
    if results:
        ok("Scanner result has symbol", "symbol" in results[0])
        ok("Scanner result has score",  "combined_score" in results[0])
        ok("Scanner sorted desc",      (len(results)<2 or
            results[0]["combined_score"] >= results[-1]["combined_score"]))
    top_synth = SCANNER.get_best_synthetic(top_n=5)
    ok("get_best_synthetic list", isinstance(top_synth, list))

    # ── MTF INTEGRATION ───────────────────────────────────────────────────────
    print("\n  ── MTFIntegration ──")
    mtf = MTF.get_mtf_alignment("XAUUSDm")
    ok("MTF alignment dict",      isinstance(mtf, dict))
    ok("MTF has htf_bias",        "htf_bias" in mtf)
    ok("MTF has aligned",         "aligned" in mtf)
    ok("MTF has score",           "alignment_score" in mtf)

    # ── CONVENIENCE FUNCTIONS ─────────────────────────────────────────────────
    print("\n  ── Convenience Functions ──")
    ok("get_all_symbols list",    isinstance(get_all_symbols(), list) and
                                   len(get_all_symbols()) >= 95)
    ok("get_symbols_by_broker Exness", len(get_symbols_by_broker("EXNESS")) >= 44)
    ok("get_synthetic_symbols",   len(get_synthetic_symbols()) >= 29)
    ok("price_to_pips XAU",       abs(price_to_pips("XAUUSDm",1.0)-10)<0.1)
    ok("pips_to_price EUR",       abs(pips_to_price("EURUSDm",100)-0.01)<0.00001)
    ok("compute_lot >0",          compute_lot("XAUUSDm",10000,0.01,150)>0)
    ok("compute_pnl EUR",         abs(compute_pnl("EURUSDm",0.1,1.10,1.101,"BUY")-10)<0.5)
    ok("get_session_now str",     isinstance(get_session_now(),str))
    ok("get_mtf_bias str",        isinstance(get_mtf_bias("EURUSDm"),str))
    ok("describe_symbol str",     isinstance(describe_symbol("EURUSDm"),str))
    ok("get_synthetic_strategy",  isinstance(get_synthetic_strategy("Volatility 75 Index"),str))
    ok("get_spread_status",       get_spread_status("XAUUSDm",2.0) in ("NORMAL","ELEVATED","HIGH","SPIKE"))

    # ── FXStreet Engine ───────────────────────────────────────────────────────
    print("\n  ── FXStreetEngine ──")
    sentiment = FXSTREET.get_sentiment([])
    ok("FXStreet sentiment dict", isinstance(sentiment, dict))
    news_score = FXSTREET.get_news_impact_score("XAUUSDm")
    ok("News impact score 0-100", 0 <= news_score <= 100, f"got={news_score}")
    blocked, reason = is_news_blocked("XAUUSDm")
    ok("is_news_blocked bool",    isinstance(blocked, bool))
    summary = FXSTREET.format_summary("XAUUSDm")
    ok("FXStreet summary str",    isinstance(summary, str) and len(summary) > 10)

    # ── Final summary ─────────────────────────────────────────────────────────
    print("\n" + "─"*64)
    print(f"  Tests: {passed+failed} | ✅ {passed} | ❌ {failed}")
    if failed == 0:
        print("  🎉 Tests ZOTE zimepita! SYMBOL_INFO v15 iko tayari!")
    else:
        print(f"  ⚠️  Tests {failed} zimeshindwa")
    print("─"*64 + "\n")


# =============================================================================
# SEHEMU 18 ║ MAIN BLOCK
# =============================================================================

if __name__ == "__main__":
    import sys
    args = sys.argv[1:]

    if not args or args[0] == "test":
        _run_self_test()

    elif args[0] == "scan":
        print(SCANNER.format_scan_results(SCANNER.scan_all(top_n=15)))

    elif args[0] == "session":
        print(SESSION.describe_current())

    elif args[0] == "symbol" and len(args) > 1:
        sym = args[1]
        d   = SYMBOL_MASTER.get(sym)
        if d:
            print(f"\n{'='*60}")
            print(f"  {sym} — {d.get('display','')}")
            print(f"{'='*60}")
            for k,v in d.items():
                if k != "synthetic_profile":
                    print(f"  {k:25s}: {v}")
            sp = SYNTH_PROFILER.get_profile(sym)
            if sp:
                print(f"\n  Synthetic Strategy: {SYNTH_PROFILER.get_recommended_strategy(sym)}")
            fp = FOREX_ANALYZER.analyze(sym)
            if fp:
                print(f"  USD Correlation: {fp.correlation_usd:.2f}")
                print(f"  Relationship   : {fp.relationship}")
        else:
            print(f"Symbol '{sym}' haipatikani katika SYMBOL_MASTER")

    elif args[0] == "symbols":
        cats: Dict[str,List[str]] = {}
        for sym,d in SYMBOL_MASTER.items():
            cat = d.get("category","?")
            cv  = cat.value if isinstance(cat,SymbolCategory) else str(cat)
            br  = d.get("broker","?")
            cats.setdefault(f"{br}_{cv}",[]).append(sym)
        print(f"\n📊 SYMBOL_INFO v15 — {len(SYMBOL_MASTER)} Symbols")
        for grp in sorted(cats):
            print(f"\n  [{grp}] ({len(cats[grp])} symbols):")
            for s in sorted(cats[grp]):
                print(f"    {s}")

    elif args[0] == "pip" and len(args) > 1:
        sym = args[1]
        print(f"\nPIP INFO: {sym}")
        print(f"  pip_size      = {PIP.pip_size(sym)}")
        print(f"  digits        = {PIP.digits(sym)}")
        print(f"  pip_value/lot = {PIP.pip_value(sym,1.0)}")
        print(f"  spread_typical= {PIP.spread_typical(sym)}")
        print(f"  sl_default    = {PIP.default_sl_pips(sym)} pips")
        print(f"  lot_min       = {PIP.lot_min(sym)}")
        print(f"  lot_max       = {PIP.lot_max(sym)}")
        print(f"  is_jpy        = {PIP.is_jpy(sym)}")
        print(f"  is_synthetic  = {PIP.is_synthetic(sym)}")
        print(f"  sessions_best = {PIP.sessions_best(sym)}")
        print(f"  days_best     = {PIP.days_best(sym)}")

    elif args[0] == "fxstreet":
        sym = args[1] if len(args) > 1 else "XAUUSDm"
        print(FXSTREET.format_summary(sym))

    else:
        print("MATUMIZI:")
        print("  python SYMBOL_INFO.py test")
        print("  python SYMBOL_INFO.py scan")
        print("  python SYMBOL_INFO.py session")
        print("  python SYMBOL_INFO.py symbol XAUUSDm")
        print("  python SYMBOL_INFO.py symbols")
        print("  python SYMBOL_INFO.py pip EURUSDm")
        print("  python SYMBOL_INFO.py fxstreet XAUUSDm")
