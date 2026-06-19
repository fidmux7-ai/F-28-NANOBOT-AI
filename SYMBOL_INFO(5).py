#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
╔══════════════════════════════════════════════════════════════════════════════╗
║                                                                              ║
║  📊  NANOBOT AI — SYMBOL_INFO.PY  v16.0.0                                   ║
║  🔬  SYMBOL INTELLIGENCE ENGINE — UBONGO KAMILI WA SYMBOLS ZOTE             ║
║  🗓️  2026 | 96+ Symbols | Exness + Deriv | FXStreet | MTF | ICT/SMC         ║
║                                                                              ║
╠══════════════════════════════════════════════════════════════════════════════╣
║                                                                              ║
║  KAZI KUU:                                                                   ║
║  ─────────                                                                   ║
║  Faili hii ni "macho ya AI" — inachunguza kila symbol kwa kina kamili.       ║
║  Inajua: OHLCV, bid/ask/spread, tick, volume, indicators zote,               ║
║  structure ya ICT/SMC, session bora, siku bora, timeframe bora               ║
║  na tofauti za kila symbols moja kwa moja kwa kina zaidi.                    ║
║                                                                              ║
║  MABORESHO MAKUU v16:                                                        ║
║  ─────────────────────                                                       ║
║  ✅ SYMBOL PROFILES 96+    — Sifa kamili kwa kila symbol                     ║
║  ✅ LIVE PRICE ENGINE v2   — Bid/Ask/Spread/Tick/Volume wakati halisi         ║
║  ✅ PIP ENGINE v4          — Hesabu kamili pips, lot, margin, P&L, R:R       ║
║  ✅ OHLCV MANAGER v2       — MT5 Bridge + yfinance + cache                   ║
║  ✅ TECH CALC v4           — ATR/RSI/MACD/EMA/BB/ADX/Stoch/VWAP/CCI/WillR   ║
║  ✅ STRUCTURE ENGINE v2    — BOS/MSS/OB/FVG/BPR/Liquidity/OTE/DMR/RVI       ║
║  ✅ SESSION ANALYZER v4    — Sessions 8 + Kill Zones 7 + AMD + Silver Bullet ║
║  ✅ PAIR DECODER v2        — USD vs EUR, EUR vs JPY n.k. kwa undani          ║
║  ✅ SYNTHETIC PROFILER v2  — V10-V250, Crash/Boom/Jump/Step/DEX/RangeBreak   ║
║  ✅ OPPORTUNITY SCANNER v2 — Symbols/Sessions/Siku/TF bora kwa AI            ║
║  ✅ FXSTREET ENGINE v2     — Calendar, habari, impact, sentiment             ║
║  ✅ MTF INTEGRATION v2     — Kushirikiana na MTF_MANAGER.py                  ║
║  ✅ CORRELATION TRACKER    — Matrix ya correlation 96x96 wakati halisi        ║
║  ✅ VOLATILITY PROFILER v2 — Regime 8, ATR percentile, thresholds           ║
║  ✅ MARKET HOURS ENGINE    — Saa za soko kwa kila symbol na timezone         ║
║  ✅ SPREAD MONITOR         — Spread tracker wakati halisi, alerts             ║
║  ✅ CONFIG BRIDGE          — Inafanya kazi na CONFIG.py moja kwa moja         ║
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
    from requests.adapters import HTTPAdapter
    from urllib3.util.retry import Retry
    _REQUESTS = True
except ImportError:
    _REQUESTS = False

try:
    import yfinance as yf
    _YF = True
except ImportError:
    _YF = False

try:
    import websockets
    import asyncio
    _WS = True
except ImportError:
    _WS = False

try:
    from scipy.signal import argrelextrema
    _SCI = True
except ImportError:
    _SCI = False

# ── CONFIG import ─────────────────────────────────────────────────────────────
_CFG = False
cfg = None

def _try_import_config():
    global _CFG, cfg
    for mod_name in ["CONFIG", "CONFIG_15", "CONFIG_2_", "config", "Config"]:
        try:
            import importlib
            m = importlib.import_module(mod_name)
            if hasattr(m, "ALL_SYMBOLS") or hasattr(m, "get_symbol_info"):
                cfg = m
                _CFG = True
                return
        except Exception:
            continue

_try_import_config()

# ── Bridge import ─────────────────────────────────────────────────────────────
_BRIDGE = False
try:
    from BRIDGE_SERVER import TickData, OHLCVBar
    from EA_CONNECTOR import get_connector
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
MIN_BARS: int = 50

# =============================================================================
# SEHEMU 1 ║ ENUMS
# =============================================================================

class VolatilityRegime(Enum):
    NONE      = "none"
    VERY_LOW  = "very_low"
    LOW       = "low"
    NORMAL    = "normal"
    ELEVATED  = "elevated"
    HIGH      = "high"
    VERY_HIGH = "very_high"
    EXTREME   = "extreme"

class TradingSession(Enum):
    SYDNEY        = "SYDNEY"
    TOKYO         = "TOKYO"
    FRANKFURT     = "FRANKFURT"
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
    BREAKOUT_PENDING  = "breakout_pending"
    WEAK_TREND_DOWN   = "weak_trend_down"
    TREND_DOWN        = "trend_down"
    STRONG_TREND_DOWN = "strong_trend_down"
    UNKNOWN           = "unknown"

class TradingMode(Enum):
    SCALPING  = "SCALPING"
    INTRADAY  = "INTRADAY"
    SWING     = "SWING"
    POSITION  = "POSITION"
    NO_TRADE  = "NO_TRADE"

class SignalBias(Enum):
    STRONG_BUY  = "STRONG_BUY"
    BUY         = "BUY"
    NEUTRAL     = "NEUTRAL"
    SELL        = "SELL"
    STRONG_SELL = "STRONG_SELL"

class NewsImpact(Enum):
    EXTREME = "EXTREME"
    HIGH    = "HIGH"
    MEDIUM  = "MEDIUM"
    LOW     = "LOW"
    NONE    = "NONE"

class SymbolCategory(Enum):
    FOREX_MAJOR   = "forex_major"
    FOREX_MINOR   = "forex_minor"
    FOREX_EXOTIC  = "forex_exotic"
    METAL         = "metal"
    ENERGY        = "energy"
    AGRICULTURE   = "agriculture"
    INDEX         = "index"
    CRYPTO        = "crypto"
    SYNTHETIC     = "synthetic"

class OpportunityLevel(Enum):
    PRIME     = "PRIME"
    EXCELLENT = "EXCELLENT"
    GOOD      = "GOOD"
    MODERATE  = "MODERATE"
    WEAK      = "WEAK"
    AVOID     = "AVOID"

class SpreadStatus(Enum):
    TIGHT    = "TIGHT"
    NORMAL   = "NORMAL"
    ELEVATED = "ELEVATED"
    HIGH     = "HIGH"
    SPIKE    = "SPIKE"

class DataSource(Enum):
    MT5_BRIDGE    = "mt5_bridge"
    YFINANCE      = "yfinance"
    COINGECKO     = "coingecko"
    ALPHA_VANTAGE = "alpha_vantage"
    DERIV_WS      = "deriv_ws"
    FXSTREET      = "fxstreet"
    CACHE         = "cache"
    FALLBACK      = "fallback"

# =============================================================================
# SEHEMU 2 ║ DATACLASSES
# =============================================================================

@dataclass
class LivePrice:
    """Bei ya wakati halisi — bid, ask, spread, tick, volume zote."""
    symbol        : str
    broker        : str
    bid           : float
    ask           : float
    last          : float
    mid           : float
    spread_pips   : float
    spread_raw    : float
    spread_usd    : float
    volume        : int
    tick_count    : int
    high_24h      : float
    low_24h       : float
    open_24h      : float
    change_pct    : float
    change_pips   : float
    timestamp     : float
    latency_ms    : float = 0.0
    source        : str = "MT5_BRIDGE"
    data_source   : DataSource = DataSource.MT5_BRIDGE

    @property
    def is_fresh(self) -> bool:
        return (time.time() - self.timestamp) < 15.0

    @property
    def is_stale(self) -> bool:
        return (time.time() - self.timestamp) > 60.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "symbol": self.symbol, "broker": self.broker,
            "bid": self.bid, "ask": self.ask, "last": self.last,
            "mid": self.mid, "spread_pips": self.spread_pips,
            "volume": self.volume, "change_pct": self.change_pct,
            "high_24h": self.high_24h, "low_24h": self.low_24h,
            "timestamp": self.timestamp, "source": self.source,
        }


@dataclass
class TickData:
    """Tick moja ya bei."""
    symbol    : str
    bid       : float
    ask       : float
    last      : float
    volume    : int
    timestamp : float


@dataclass
class OHLCVBar:
    """Bar moja ya OHLCV."""
    symbol      : str
    timeframe   : str
    time        : float
    open        : float
    high        : float
    low         : float
    close       : float
    volume      : int
    spread      : int = 0
    broker      : str = ""

    @property
    def is_bullish(self) -> bool:
        return self.close >= self.open

    @property
    def body(self) -> float:
        return abs(self.close - self.open)

    @property
    def range(self) -> float:
        return self.high - self.low

    @property
    def upper_wick(self) -> float:
        return self.high - max(self.open, self.close)

    @property
    def lower_wick(self) -> float:
        return min(self.open, self.close) - self.low

    @property
    def body_pct(self) -> float:
        r = self.range
        return self.body / r if r > EPS else 0.0


@dataclass
class SpreadProfile:
    """Spread analysis kamili."""
    symbol          : str
    broker          : str
    current_pips    : float
    typical_pips    : float
    max_pips        : float
    min_pips        : float
    status          : SpreadStatus
    ratio           : float
    is_tradeable    : bool
    session         : str
    reason          : str = ""
    alert           : bool = False


@dataclass
class VolatilitySnapshot:
    """Volatility analysis kamili wakati halisi."""
    symbol          : str
    timeframe       : str
    regime          : VolatilityRegime
    atr             : float
    atr_pips        : float
    atr_pct         : float
    hv_1h           : float
    hv_24h          : float
    hv_7d           : float
    hv_percentile   : float
    is_expanding    : bool
    is_contracting  : bool
    bb_squeeze      : bool
    spike_detected  : bool
    lot_multiplier  : float
    sl_multiplier   : float
    confidence      : float
    description_sw  : str
    recommendation  : str
    timestamp       : float = field(default_factory=time.time)
    session         : str = ""


@dataclass
class ForexPairProfile:
    """Muundo kamili wa jozi ya forex — base vs quote."""
    symbol              : str
    base_currency       : str
    quote_currency      : str
    relationship        : str
    inverse_symbol      : str
    base_economy        : str
    quote_economy       : str
    key_events_base     : List[str]
    key_events_quote    : List[str]
    correlation_usd     : float
    correlation_gold    : float
    correlation_oil     : float
    risk_sentiment      : str
    typical_behavior    : str
    notes               : str = ""
    difficulty          : str = "INTERMEDIATE"


@dataclass
class SyntheticProfile:
    """Sifa kamili za synthetic index za Deriv."""
    symbol                  : str
    volatility_pct          : float
    tick_frequency          : str
    price_type              : str
    spike_direction         : str
    spike_probability       : float
    spike_avg_ticks         : int
    spike_size_pips_avg     : float
    best_strategy           : str
    avoid_strategy          : str
    typical_atr_pips        : float
    typical_daily_range_pips: float
    typical_hourly_range_pips: float
    available_24_7          : bool
    available_weekend       : bool
    mt5_interface           : str
    entry_style             : str
    sl_style                : str
    notes                   : str = ""


@dataclass
class SessionOpportunity:
    """Fursa ya trading kwa session maalum."""
    session             : str
    symbol              : str
    score               : float
    level               : OpportunityLevel
    volume_mult         : float
    spread_quality      : str
    typical_moves_pips  : float
    best_timeframes     : List[str]
    active_hours_utc    : List[Tuple[int, int]]
    kill_zone_active    : bool = False
    kill_zone_name      : str = ""
    notes               : str = ""


@dataclass
class DayOpportunity:
    """Fursa ya trading kwa siku ya wiki."""
    day                 : str
    day_num             : int
    symbol              : str
    score               : float
    level               : OpportunityLevel
    reason              : str
    typical_range_pips  : float
    best_sessions       : List[str]
    best_timeframes     : List[str]
    avoid_reason        : str = ""
    notes               : str = ""


@dataclass
class NewsEvent:
    """Tukio moja la kiuchumi kutoka FXStreet."""
    event_id            : str
    currency            : str
    country             : str
    event_name          : str
    impact              : NewsImpact
    scheduled_utc       : float
    actual              : Optional[str] = None
    forecast            : Optional[str] = None
    previous            : Optional[str] = None
    url                 : str = ""
    affects_symbols     : List[str] = field(default_factory=list)
    minutes_until       : float = 0.0
    is_blocking         : bool = False
    is_scheduled        : bool = True
    description         : str = ""

    @property
    def is_upcoming(self) -> bool:
        return self.scheduled_utc > time.time()

    @property
    def is_past(self) -> bool:
        return self.scheduled_utc < time.time()

    @property
    def is_now(self) -> bool:
        return abs(self.minutes_until) <= 5


@dataclass
class MarketSentiment:
    """Hisia za jumla za soko."""
    overall_score   : float
    news_count      : int
    bullish_count   : int
    bearish_count   : int
    neutral_count   : int
    confidence      : float
    summary_sw      : str
    api_status      : Dict[str, bool] = field(default_factory=dict)
    last_update     : float = field(default_factory=time.time)


@dataclass
class TechnicalSnapshot:
    """Snapshot kamili ya technical indicators."""
    symbol          : str
    timeframe       : str
    timestamp       : float

    open            : float = 0.0
    high            : float = 0.0
    low             : float = 0.0
    close           : float = 0.0
    volume          : int = 0

    atr             : float = 0.0
    atr_pips        : float = 0.0
    atr_pct         : float = 0.0

    rsi_14          : float = 50.0
    rsi_21          : float = 50.0
    rsi_signal      : str = "NEUTRAL"
    rsi_divergence  : Optional[str] = None

    macd_line       : float = 0.0
    macd_signal     : float = 0.0
    macd_hist       : float = 0.0
    macd_cross      : str = "NONE"
    macd_bias       : str = "NEUTRAL"

    ema_8           : float = 0.0
    ema_13          : float = 0.0
    ema_20          : float = 0.0
    ema_50          : float = 0.0
    ema_100         : float = 0.0
    ema_200         : float = 0.0
    ema_trend       : str = "NEUTRAL"
    above_ema20     : bool = False
    above_ema50     : bool = False
    above_ema200    : bool = False

    bb_upper        : float = 0.0
    bb_mid          : float = 0.0
    bb_lower        : float = 0.0
    bb_width        : float = 0.0
    bb_pct          : float = 0.5
    bb_squeeze      : bool = False

    adx             : float = 0.0
    plus_di         : float = 0.0
    minus_di        : float = 0.0
    adx_trend       : str = "RANGING"

    stoch_k         : float = 50.0
    stoch_d         : float = 50.0
    stoch_signal    : str = "NEUTRAL"

    vwap            : float = 0.0
    vwap_upper_1sd  : float = 0.0
    vwap_upper_2sd  : float = 0.0
    vwap_lower_1sd  : float = 0.0
    vwap_lower_2sd  : float = 0.0
    vwap_position   : str = "NEUTRAL"

    cci             : float = 0.0
    williams_r      : float = -50.0
    mfi             : float = 50.0

    volume_delta    : float = 0.0
    cvd             : float = 0.0
    buy_vol_pct     : float = 0.5
    vol_spike       : bool = False
    volume_ratio    : float = 1.0

    regime          : MarketRegime = MarketRegime.UNKNOWN
    volatility      : VolatilityRegime = VolatilityRegime.NORMAL
    vol_percentile  : float = 0.5

    bias            : SignalBias = SignalBias.NEUTRAL
    bias_score      : float = 0.0
    bias_confidence : float = 0.0

    session         : str = "OFF_PEAK"
    kill_zone       : bool = False
    kill_zone_name  : str = ""

    news_impact     : NewsImpact = NewsImpact.NONE
    sentiment_score : float = 0.0
    no_trade_news   : bool = False

    def to_dict(self) -> Dict[str, Any]:
        d = self.__dict__.copy()
        d["regime"]     = self.regime.value
        d["volatility"] = self.volatility.value
        d["bias"]       = self.bias.value
        d["news_impact"]= self.news_impact.value
        return d


@dataclass
class StructureSnapshot:
    """ICT/SMC market structure kamili."""
    symbol          : str
    timeframe       : str
    timestamp       : float

    last_bos        : Optional[str] = None
    last_mss        : Optional[str] = None
    bos_price       : float = 0.0
    mss_price       : float = 0.0

    last_swing_high : float = 0.0
    last_swing_low  : float = 0.0
    prev_swing_high : float = 0.0
    prev_swing_low  : float = 0.0

    bull_ob_high    : float = 0.0
    bull_ob_low     : float = 0.0
    bull_ob_strength: float = 0.0
    bear_ob_high    : float = 0.0
    bear_ob_low     : float = 0.0
    bear_ob_strength: float = 0.0

    bull_fvg_high   : float = 0.0
    bull_fvg_low    : float = 0.0
    bear_fvg_high   : float = 0.0
    bear_fvg_low    : float = 0.0
    fvg_active      : bool = False

    bpr_high        : float = 0.0
    bpr_low         : float = 0.0
    bpr_active      : bool = False

    nearest_bsl     : float = 0.0
    nearest_ssl     : float = 0.0
    equal_highs     : float = 0.0
    equal_lows      : float = 0.0
    liquidity_sweep : bool = False
    sweep_direction : str = "NONE"

    premium_level   : float = 0.0
    discount_level  : float = 0.0
    equilibrium     : float = 0.0
    price_zone      : str = "NEUTRAL"

    ote_high        : float = 0.0
    ote_low         : float = 0.0
    in_ote          : bool = False

    fib_382         : float = 0.0
    fib_500         : float = 0.0
    fib_618         : float = 0.0
    fib_786         : float = 0.0

    dmr             : float = 0.0
    rvi             : float = 0.0

    structure_bias  : str = "NEUTRAL"
    structure_score : float = 50.0


@dataclass
class FullSymbolSnapshot:
    """Snapshot kamili ya symbol — kila kitu pamoja."""
    symbol          : str
    broker          : str
    timestamp       : float
    category        : SymbolCategory

    live_price      : Optional[LivePrice] = None
    latest_bar      : Optional[OHLCVBar] = None
    spread_profile  : Optional[SpreadProfile] = None
    volatility      : Optional[VolatilitySnapshot] = None

    tech_m1         : Optional[TechnicalSnapshot] = None
    tech_m5         : Optional[TechnicalSnapshot] = None
    tech_m15        : Optional[TechnicalSnapshot] = None
    tech_m30        : Optional[TechnicalSnapshot] = None
    tech_h1         : Optional[TechnicalSnapshot] = None
    tech_h4         : Optional[TechnicalSnapshot] = None
    tech_d1         : Optional[TechnicalSnapshot] = None
    tech_w1         : Optional[TechnicalSnapshot] = None

    structure_m15   : Optional[StructureSnapshot] = None
    structure_h1    : Optional[StructureSnapshot] = None
    structure_h4    : Optional[StructureSnapshot] = None
    structure_d1    : Optional[StructureSnapshot] = None

    current_session     : str = ""
    is_kill_zone        : bool = False
    kill_zone_name      : str = ""
    session_lot_mult    : float = 1.0
    news_events         : List[NewsEvent] = field(default_factory=list)
    is_news_blocked     : bool = False
    news_block_reason   : str = ""

    session_opportunities : List[SessionOpportunity] = field(default_factory=list)
    day_opportunities     : List[DayOpportunity] = field(default_factory=list)
    best_timeframes       : List[str] = field(default_factory=list)
    best_modes            : List[str] = field(default_factory=list)

    forex_pair      : Optional[ForexPairProfile] = None
    synthetic       : Optional[SyntheticProfile] = None

    overall_bias    : SignalBias = SignalBias.NEUTRAL
    overall_score   : float = 0.0
    data_quality    : float = 1.0
    source          : str = "MT5_BRIDGE"
    errors          : List[str] = field(default_factory=list)

    @property
    def current_price(self) -> float:
        if self.live_price:
            return self.live_price.mid
        if self.tech_h1:
            return self.tech_h1.close
        return 0.0

    def summary(self) -> str:
        p  = f"{self.current_price:.5f}"
        b  = self.overall_bias.value
        s  = self.current_session
        kz = f" [{self.kill_zone_name}]" if self.is_kill_zone else ""
        vr = self.volatility.regime.value if self.volatility else "?"
        nb = " [NEWS_BLOCKED]" if self.is_news_blocked else ""
        return (f"{self.symbol}({self.broker}): {p} | {b} | {vr} | "
                f"{s}{kz}{nb} | score={self.overall_score:.0f}")


# =============================================================================
# SEHEMU 3 ║ SYMBOL MASTER DATABASE — 96+ symbols na sifa zote
# =============================================================================

SYMBOL_MASTER: Dict[str, Dict[str, Any]] = {

    # ══════════════════════════════════════════════════════════════════════════
    # METALS
    # ══════════════════════════════════════════════════════════════════════════

    "XAUUSDm": {
        "display": "Gold / US Dollar (Exness)", "broker": "EXNESS",
        "category": SymbolCategory.METAL, "base": "XAU", "quote": "USD",
        "pip_size": 0.1, "digits": 2, "contract_size": 100.0,
        "pip_value_lot1": 1.0, "min_lot": 0.001, "max_lot": 50.0, "lot_step": 0.001,
        "spread_typical": 1.5, "spread_min": 0.8, "spread_max": 8.0,
        "sl_default_pips": 150, "tp_default_pips": 300,
        "sl_atr_mult": 1.2, "tp_rr_default": 2.0,
        "trailing_pips": 100, "breakeven_pips": 75,
        "typical_daily_pips": 150, "typical_hourly_pips": 18, "typical_atr_pips": 12.0,
        "leverage_max": 2000, "margin_pct": 0.05,
        "swap_long": -5.5, "swap_short": 1.2,
        "yf_ticker": "GC=F", "deriv_ws": None,
        "sessions_best": ["NY_LONDON_OVL", "NEW_YORK", "LONDON"],
        "sessions_avoid": ["OFF_PEAK", "WEEKEND", "SYDNEY"],
        "kill_zones_best": ["NY_OPEN", "LONDON_OPEN", "SILVER_BULLET_2"],
        "days_best": ["Tuesday", "Wednesday", "Thursday"],
        "days_avoid": ["Friday", "Monday"],
        "timeframes_best": ["M5", "M15", "H1"],
        "timeframes_htf": ["H4", "D1"],
        "timeframes_scalp": ["M1", "M5"],
        "news_sensitive": ["NFP", "CPI", "FOMC", "GDP", "PPI", "USD_INDEX", "FED_SPEAK", "INFLATION"],
        "correlation_pos": ["XAGUSDm", "EURUSDm", "AUDUSDm"],
        "correlation_neg": ["USDJPYm", "USDCHFm", "USDCADm", "DXY"],
        "corr_usd": -0.68, "corr_gold_self": 1.0,
        "base_economy": "Global safe haven commodity",
        "quote_economy": "United States",
        "key_events_base": ["Geopolitical risk", "Inflation expectations", "Real yields"],
        "key_events_quote": ["NFP", "CPI", "FOMC", "Fed rates"],
        "risk_sentiment": "SAFE_HAVEN",
        "typical_behavior": (
            "Gold inakua wakati: USD inashuka, inflation inakua, geopolitical risks, "
            "market uncertainty. Inashuka wakati: USD inakua, real yields zinapanda, "
            "risk-on environment. AMD pattern (Asia=accumulation, London=manipulation, "
            "NY=distribution) inafanya kazi sana."
        ),
        "trading_tips": [
            "AMD pattern: Asia range ndogo, London inua/shuka stops, NY mwelekeo halisi",
            "Fuata DXY — Gold na DXY zinaenda kinyume 90% ya wakati",
            "Usifungue dakika 30 kabla ya NFP au CPI — spread inapanda sana",
            "OBs kwenye H1/H4 zinafanya kazi vizuri — zinatoa confluences nzuri",
            "London/NY overlap (12-16 UTC) ni wakati bora zaidi kwa Gold",
            "Silver (XAG) inafuata Gold — zinaendana pamoja",
        ],
        "difficulty": "INTERMEDIATE", "opportunity_rank": 1,
        "is_jpy": False, "is_crypto": False, "is_synthetic": False,
        "is_commodity": True, "is_index": False, "is_energy": False,
        "confidence_min": 0.60,
    },

    "XAUUSD": {
        "display": "Gold / US Dollar (Deriv)", "broker": "DERIV",
        "category": SymbolCategory.METAL, "base": "XAU", "quote": "USD",
        "pip_size": 0.1, "digits": 2, "contract_size": 100.0,
        "pip_value_lot1": 1.0, "min_lot": 0.001, "max_lot": 5.0, "lot_step": 0.001,
        "spread_typical": 2.0, "spread_min": 1.0, "spread_max": 10.0,
        "sl_default_pips": 150, "tp_default_pips": 300,
        "sl_atr_mult": 1.2, "tp_rr_default": 2.0,
        "typical_daily_pips": 150, "typical_atr_pips": 12.0,
        "yf_ticker": "GC=F", "deriv_ws": "frxXAUUSD",
        "sessions_best": ["NY_LONDON_OVL", "NEW_YORK", "LONDON"],
        "kill_zones_best": ["NY_OPEN", "LONDON_OPEN"],
        "days_best": ["Tuesday", "Wednesday", "Thursday"],
        "timeframes_best": ["M5", "M15", "H1"], "timeframes_htf": ["H4", "D1"],
        "news_sensitive": ["NFP", "CPI", "FOMC"],
        "corr_usd": -0.68, "risk_sentiment": "SAFE_HAVEN",
        "typical_behavior": "Sawa na XAUUSDm — angalia spread kubwa zaidi kwa Deriv",
        "difficulty": "INTERMEDIATE", "opportunity_rank": 2,
        "is_commodity": True, "is_synthetic": False, "confidence_min": 0.60,
    },

    "XAGUSDm": {
        "display": "Silver / US Dollar (Exness)", "broker": "EXNESS",
        "category": SymbolCategory.METAL, "base": "XAG", "quote": "USD",
        "pip_size": 0.01, "digits": 3, "contract_size": 5000.0,
        "pip_value_lot1": 5.0, "min_lot": 0.001, "max_lot": 50.0, "lot_step": 0.001,
        "spread_typical": 2.0, "spread_min": 1.0, "spread_max": 12.0,
        "sl_default_pips": 200, "tp_default_pips": 400,
        "sl_atr_mult": 1.5, "tp_rr_default": 2.0,
        "typical_daily_pips": 200, "typical_atr_pips": 20.0,
        "yf_ticker": "SI=F",
        "sessions_best": ["NY_LONDON_OVL", "NEW_YORK"],
        "kill_zones_best": ["NY_OPEN"],
        "days_best": ["Tuesday", "Wednesday", "Thursday"],
        "timeframes_best": ["M15", "H1"], "timeframes_htf": ["H4", "D1"],
        "news_sensitive": ["NFP", "CPI", "FOMC", "INDUSTRIAL_DEMAND"],
        "corr_usd": -0.55, "risk_sentiment": "SAFE_HAVEN",
        "typical_behavior": (
            "Silver inafuata Gold lakini na volatility kubwa zaidi (beta ya juu). "
            "Inategemea pia mahitaji ya viwanda. Inasogea haraka zaidi ya Gold."
        ),
        "difficulty": "ADVANCED", "opportunity_rank": 10,
        "is_commodity": True, "is_synthetic": False, "confidence_min": 0.62,
    },

    "XAGUSD": {
        "display": "Silver / US Dollar (Deriv)", "broker": "DERIV",
        "category": SymbolCategory.METAL, "base": "XAG", "quote": "USD",
        "pip_size": 0.01, "digits": 3, "contract_size": 5000.0,
        "pip_value_lot1": 5.0, "min_lot": 0.001, "max_lot": 5.0, "lot_step": 0.001,
        "spread_typical": 2.5, "spread_min": 1.2, "spread_max": 15.0,
        "sl_default_pips": 200, "tp_default_pips": 400,
        "typical_daily_pips": 200, "typical_atr_pips": 20.0,
        "yf_ticker": "SI=F", "deriv_ws": "frxXAGUSD",
        "sessions_best": ["NY_LONDON_OVL", "NEW_YORK"],
        "timeframes_best": ["M15", "H1"],
        "corr_usd": -0.55,
        "difficulty": "ADVANCED", "opportunity_rank": 16,
        "is_commodity": True, "is_synthetic": False, "confidence_min": 0.62,
    },

    # ══════════════════════════════════════════════════════════════════════════
    # FOREX MAJORS — EXNESS
    # ══════════════════════════════════════════════════════════════════════════

    "EURUSDm": {
        "display": "Euro / US Dollar (Exness)", "broker": "EXNESS",
        "category": SymbolCategory.FOREX_MAJOR, "base": "EUR", "quote": "USD",
        "pip_size": 0.0001, "digits": 5, "contract_size": 100000,
        "pip_value_lot1": 10.0, "min_lot": 0.001, "max_lot": 10.0, "lot_step": 0.001,
        "spread_typical": 0.8, "spread_min": 0.4, "spread_max": 4.0,
        "sl_default_pips": 80, "tp_default_pips": 160,
        "sl_atr_mult": 1.2, "tp_rr_default": 2.0,
        "trailing_pips": 60, "breakeven_pips": 40,
        "typical_daily_pips": 80, "typical_hourly_pips": 8, "typical_atr_pips": 6.0,
        "leverage_max": 2000, "swap_long": -3.5, "swap_short": 0.5,
        "yf_ticker": "EURUSD=X",
        "sessions_best": ["LONDON", "NY_LONDON_OVL"],
        "sessions_avoid": ["TOKYO", "SYDNEY", "OFF_PEAK"],
        "kill_zones_best": ["LONDON_OPEN", "NY_OPEN", "SILVER_BULLET_2"],
        "days_best": ["Tuesday", "Wednesday", "Thursday"],
        "days_avoid": ["Friday", "Monday"],
        "timeframes_best": ["M5", "M15", "H1"],
        "timeframes_htf": ["H4", "D1"],
        "timeframes_scalp": ["M1", "M5"],
        "news_sensitive": ["ECB", "FOMC", "CPI_EUR", "CPI_USD", "NFP",
                           "GDP_EUR", "GDP_US", "UNEMPLOYMENT_EUR", "ECB_RATE"],
        "correlation_pos": ["GBPUSDm", "AUDUSDm", "NZDUSDm", "XAUUSDm", "EURGBP"],
        "correlation_neg": ["USDJPYm", "USDCHFm", "USDCADm", "DXY"],
        "corr_usd": -0.87, "corr_gold": 0.65, "corr_oil": 0.35,
        "base_economy": "Eurozone (19 nchi)",
        "quote_economy": "United States",
        "key_events_base": ["ECB rate decisions", "EU CPI", "EU GDP", "EU unemployment", "ZEW/PMI"],
        "key_events_quote": ["Fed rate decisions", "US NFP", "US CPI", "US GDP"],
        "risk_sentiment": "NEUTRAL",
        "typical_behavior": (
            "Jozi kubwa zaidi duniani — liquidity ya juu kabisa. "
            "EUR inakua wakati ECB inanyanyua rates au Fed inashuka. "
            "Inafuata DXY kinyume — DXY juu = EURUSD chini. "
            "London Open (07:00-09:00 UTC) na NY Open (12:00-14:00 UTC) ni bora kabisa. "
            "AMD pattern inafanya kazi — Asia range, London manipulation, NY direction."
        ),
        "trading_tips": [
            "London Open kill zone (07:00-09:00) ni wakati bora zaidi",
            "Fuata DXY — EURUSD na DXY zinaenda kinyume kabisa",
            "ECB na Fed meetings zinaweza kusababisha moves za pips 200+",
            "Spread ndogo sana — nzuri kwa scalping",
            "NY/London overlap (12-16 UTC) ina volume kubwa na moves nzuri",
        ],
        "difficulty": "BEGINNER", "opportunity_rank": 3,
        "is_jpy": False, "is_crypto": False, "is_synthetic": False,
        "confidence_min": 0.58,
    },

    "GBPUSDm": {
        "display": "GBP / US Dollar (Exness)", "broker": "EXNESS",
        "category": SymbolCategory.FOREX_MAJOR, "base": "GBP", "quote": "USD",
        "pip_size": 0.0001, "digits": 5, "contract_size": 100000,
        "pip_value_lot1": 10.0, "min_lot": 0.001, "max_lot": 10.0, "lot_step": 0.001,
        "spread_typical": 1.2, "spread_min": 0.6, "spread_max": 6.0,
        "sl_default_pips": 100, "tp_default_pips": 200,
        "sl_atr_mult": 1.3, "tp_rr_default": 2.0,
        "trailing_pips": 70, "breakeven_pips": 50,
        "typical_daily_pips": 100, "typical_hourly_pips": 12, "typical_atr_pips": 8.0,
        "yf_ticker": "GBPUSD=X",
        "sessions_best": ["LONDON", "NY_LONDON_OVL"],
        "sessions_avoid": ["TOKYO", "SYDNEY", "OFF_PEAK"],
        "kill_zones_best": ["LONDON_OPEN", "NY_OPEN", "LONDON_CLOSE"],
        "days_best": ["Tuesday", "Wednesday", "Thursday"],
        "timeframes_best": ["M5", "M15", "H1"], "timeframes_htf": ["H4", "D1"],
        "news_sensitive": ["BOE", "UK_CPI", "FOMC", "NFP", "UK_GDP", "BOE_RATE", "UK_PMI"],
        "correlation_pos": ["EURUSDm", "AUDUSDm", "GBPJPYm"],
        "correlation_neg": ["USDJPYm", "USDCHFm"],
        "corr_usd": -0.82, "corr_gold": 0.55, "corr_oil": 0.30,
        "base_economy": "United Kingdom",
        "quote_economy": "United States",
        "key_events_base": ["BOE rate decisions", "UK CPI", "UK GDP", "UK employment"],
        "key_events_quote": ["Fed rate decisions", "US NFP", "US CPI"],
        "risk_sentiment": "NEUTRAL",
        "typical_behavior": (
            "Cable (jina la zamani). Volatility kubwa zaidi ya EURUSD — moves za pips 100+ "
            "yanawezekana kwa masaa 2-3. London Open inaweza kusababisha moves kubwa. "
            "UK political risk (Brexit legacy) inabadilisha GBP. "
            "Spread inakuwa pana sana wakati wa news."
        ),
        "trading_tips": [
            "SL pana zaidi — GBP ina moves kubwa na spikes",
            "London Open kill zone ni bora kabisa kwa Cable",
            "UK economic data inabadilisha GBP haraka — angalia kalenda",
            "BOE meetings zinaweza kusababisha pips 200+ kwa dakika chache",
        ],
        "difficulty": "INTERMEDIATE", "opportunity_rank": 4,
        "is_synthetic": False, "confidence_min": 0.58,
    },

    "USDJPYm": {
        "display": "USD / Japanese Yen (Exness)", "broker": "EXNESS",
        "category": SymbolCategory.FOREX_MAJOR, "base": "USD", "quote": "JPY",
        "pip_size": 0.01, "digits": 3, "contract_size": 100000,
        "pip_value_lot1": 6.6, "min_lot": 0.001, "max_lot": 10.0, "lot_step": 0.001,
        "spread_typical": 0.8, "spread_min": 0.4, "spread_max": 4.0,
        "sl_default_pips": 80, "tp_default_pips": 160,
        "sl_atr_mult": 1.2, "tp_rr_default": 2.0,
        "typical_daily_pips": 80, "typical_hourly_pips": 9, "typical_atr_pips": 6.0,
        "yf_ticker": "JPY=X",
        "sessions_best": ["TOKYO", "NY_LONDON_OVL", "NEW_YORK"],
        "sessions_avoid": ["OFF_PEAK"],
        "kill_zones_best": ["TOKYO_OPEN", "NY_OPEN"],
        "days_best": ["Tuesday", "Wednesday", "Thursday"],
        "timeframes_best": ["M5", "M15", "H1"], "timeframes_htf": ["H4", "D1"],
        "news_sensitive": ["BOJ", "FOMC", "NFP", "JP_CPI", "JP_TANKAN", "BOJ_RATE", "JP_TRADE"],
        "correlation_pos": ["USDCHFm", "USDCADm"],
        "correlation_neg": ["EURUSDm", "GBPUSDm", "XAUUSDm", "AUDUSDm"],
        "corr_usd": 0.82, "corr_gold": -0.60, "corr_oil": -0.25,
        "base_economy": "United States",
        "quote_economy": "Japan",
        "key_events_base": ["Fed rate decisions", "US NFP", "US CPI", "US yields"],
        "key_events_quote": ["BOJ rate decisions", "Japan CPI", "Japan GDP", "Tankan survey"],
        "risk_sentiment": "SAFE_HAVEN_COUNTER",
        "typical_behavior": (
            "USDJPY inafuata US Treasury yields (10Y) kwa nguvu kubwa — correlation 0.85+. "
            "Risk-off (hofu): JPY inakua, USDJPY inashuka. "
            "Risk-on (ujasiri): JPY inashuka, USDJPY inakua. "
            "BOJ interventions zinaweza kusababisha moves ya pips 300+ kwa dakika chache. "
            "Tokyo session ni muhimu kwa USDJPY."
        ),
        "trading_tips": [
            "Fuata US 10Y Treasury yield — USDJPY na yields zinaenda pamoja",
            "BOJ interventions: angalia sana karibu na 150.00, 155.00 levels",
            "Tokyo session (00:00-09:00 UTC) ni wakati mzuri",
            "Risk sentiment inabadilisha USDJPY haraka",
        ],
        "difficulty": "BEGINNER", "opportunity_rank": 5,
        "is_jpy": True, "is_synthetic": False, "confidence_min": 0.58,
    },

    "USDCHFm": {
        "display": "USD / Swiss Franc (Exness)", "broker": "EXNESS",
        "category": SymbolCategory.FOREX_MAJOR, "base": "USD", "quote": "CHF",
        "pip_size": 0.0001, "digits": 5, "contract_size": 100000,
        "pip_value_lot1": 11.0, "min_lot": 0.001, "max_lot": 10.0, "lot_step": 0.001,
        "spread_typical": 1.0, "spread_min": 0.5, "spread_max": 5.0,
        "sl_default_pips": 80, "tp_default_pips": 160,
        "sl_atr_mult": 1.2, "tp_rr_default": 2.0,
        "typical_daily_pips": 70, "typical_atr_pips": 5.5,
        "yf_ticker": "CHF=X",
        "sessions_best": ["LONDON", "NY_LONDON_OVL"],
        "kill_zones_best": ["LONDON_OPEN", "NY_OPEN"],
        "days_best": ["Tuesday", "Wednesday", "Thursday"],
        "timeframes_best": ["M15", "H1"], "timeframes_htf": ["H4", "D1"],
        "news_sensitive": ["SNB", "FOMC", "NFP", "CH_CPI", "SNB_RATE"],
        "correlation_pos": ["USDJPYm"],
        "correlation_neg": ["EURUSDm", "GBPUSDm", "XAUUSDm"],
        "corr_usd": 0.77, "corr_gold": -0.55,
        "base_economy": "United States",
        "quote_economy": "Switzerland",
        "key_events_base": ["Fed decisions", "US data"],
        "key_events_quote": ["SNB interventions", "Switzerland CPI", "SNB rate"],
        "risk_sentiment": "SAFE_HAVEN_COUNTER",
        "typical_behavior": (
            "CHF ni safe haven — inakua wakati wa crisis. "
            "USDCHF inakuwa volatile sana wakati SNB inafanya interventions. "
            "Inafuata EURUSD kinyume kwa sababu EUR/CHF kuna ceiling ya SNB kihistoria."
        ),
        "trading_tips": [
            "CHF ni safe haven — risk-off hushuka USDCHF",
            "SNB interventions zinaweza kusababisha stops kubwa",
            "Correlation na EURUSD ni ya karibu — angalia zote mbili",
        ],
        "difficulty": "INTERMEDIATE", "opportunity_rank": 12,
        "is_synthetic": False, "confidence_min": 0.58,
    },

    "AUDUSDm": {
        "display": "AUD / US Dollar (Exness)", "broker": "EXNESS",
        "category": SymbolCategory.FOREX_MAJOR, "base": "AUD", "quote": "USD",
        "pip_size": 0.0001, "digits": 5, "contract_size": 100000,
        "pip_value_lot1": 10.0, "min_lot": 0.001, "max_lot": 10.0, "lot_step": 0.001,
        "spread_typical": 0.9, "spread_min": 0.4, "spread_max": 5.0,
        "sl_default_pips": 80, "tp_default_pips": 160,
        "sl_atr_mult": 1.2, "tp_rr_default": 2.0,
        "typical_daily_pips": 70, "typical_atr_pips": 5.5,
        "yf_ticker": "AUDUSD=X",
        "sessions_best": ["SYDNEY", "LONDON", "NY_LONDON_OVL"],
        "kill_zones_best": ["LONDON_OPEN", "NY_OPEN"],
        "days_best": ["Tuesday", "Wednesday", "Thursday"],
        "timeframes_best": ["M5", "M15", "H1"], "timeframes_htf": ["H4", "D1"],
        "news_sensitive": ["RBA", "AU_CPI", "AU_GDP", "AU_EMPLOYMENT", "CN_DATA", "FOMC", "IRON_ORE"],
        "correlation_pos": ["EURUSDm", "NZDUSDm", "XAUUSDm", "COPPER"],
        "correlation_neg": ["USDJPYm", "USDCHFm"],
        "corr_usd": -0.77, "corr_gold": 0.60, "corr_oil": 0.50,
        "base_economy": "Australia",
        "quote_economy": "United States",
        "key_events_base": ["RBA rate decisions", "Australia CPI", "Australia employment", "China data"],
        "key_events_quote": ["Fed decisions", "US data"],
        "risk_sentiment": "RISK_ON",
        "typical_behavior": (
            "AUD ni risk-on currency — inakua wakati soko lina ujasiri. "
            "Inategemea sana China economic data kwa sababu AU inasafirisha madini mengi China. "
            "Copper na iron ore prices zinaathiri AUD sana. "
            "Sydney session (21:00-06:00 UTC) ina volatility kidogo lakini AUD inasogea."
        ),
        "trading_tips": [
            "Fuata China PMI na economic data — inaathiri AUD sana",
            "Risk-on: AUD inakua. Risk-off: AUD inashuka",
            "Sydney session ina volume kidogo — epuka scalping saa hizo",
        ],
        "difficulty": "BEGINNER", "opportunity_rank": 7,
        "is_synthetic": False, "confidence_min": 0.58,
    },

    "NZDUSDm": {
        "display": "NZD / US Dollar (Exness)", "broker": "EXNESS",
        "category": SymbolCategory.FOREX_MAJOR, "base": "NZD", "quote": "USD",
        "pip_size": 0.0001, "digits": 5, "contract_size": 100000,
        "pip_value_lot1": 10.0, "min_lot": 0.001, "max_lot": 10.0, "lot_step": 0.001,
        "spread_typical": 1.2, "spread_min": 0.6, "spread_max": 6.0,
        "sl_default_pips": 80, "tp_default_pips": 160,
        "typical_daily_pips": 65, "typical_atr_pips": 5.0,
        "yf_ticker": "NZDUSD=X",
        "sessions_best": ["SYDNEY", "LONDON", "NY_LONDON_OVL"],
        "kill_zones_best": ["LONDON_OPEN", "NY_OPEN"],
        "days_best": ["Tuesday", "Wednesday", "Thursday"],
        "timeframes_best": ["M15", "H1"], "timeframes_htf": ["H4", "D1"],
        "news_sensitive": ["RBNZ", "NZ_CPI", "NZ_GDP", "FOMC", "NZ_EMPLOYMENT"],
        "correlation_pos": ["AUDUSDm", "EURUSDm"],
        "corr_usd": -0.72,
        "base_economy": "New Zealand",
        "quote_economy": "United States",
        "key_events_base": ["RBNZ rate decisions", "NZ CPI", "NZ GDP"],
        "key_events_quote": ["Fed decisions", "US data"],
        "risk_sentiment": "RISK_ON",
        "typical_behavior": (
            "Kiwi — inafuata AUD kwa karibu. Risk-on currency. "
            "RBNZ ni hawkish kwa kawaida — NZD inaweza kukua zaidi ya AUD. "
            "Liquidity ni ndogo zaidi ya AUD — spreads za juu zaidi."
        ),
        "difficulty": "BEGINNER", "opportunity_rank": 11,
        "is_synthetic": False, "confidence_min": 0.58,
    },

    "USDCADm": {
        "display": "USD / Canadian Dollar (Exness)", "broker": "EXNESS",
        "category": SymbolCategory.FOREX_MAJOR, "base": "USD", "quote": "CAD",
        "pip_size": 0.0001, "digits": 5, "contract_size": 100000,
        "pip_value_lot1": 7.8, "min_lot": 0.001, "max_lot": 10.0, "lot_step": 0.001,
        "spread_typical": 1.0, "spread_min": 0.5, "spread_max": 5.0,
        "sl_default_pips": 80, "tp_default_pips": 160,
        "typical_daily_pips": 75, "typical_atr_pips": 5.5,
        "yf_ticker": "CAD=X",
        "sessions_best": ["NEW_YORK", "NY_LONDON_OVL"],
        "kill_zones_best": ["NY_OPEN"],
        "days_best": ["Tuesday", "Wednesday", "Thursday"],
        "timeframes_best": ["M15", "H1"], "timeframes_htf": ["H4", "D1"],
        "news_sensitive": ["BOC", "CA_CPI", "CA_GDP", "OIL_DATA", "FOMC", "CA_EMPLOYMENT"],
        "correlation_pos": ["USDJPYm"],
        "correlation_neg": ["EURUSDm", "AUDUSDm", "USOILm"],
        "corr_usd": 0.72, "corr_oil": -0.82,
        "base_economy": "United States",
        "quote_economy": "Canada",
        "key_events_base": ["Fed decisions", "US data"],
        "key_events_quote": ["BOC rate decisions", "Canada CPI", "Oil prices", "Canada employment"],
        "risk_sentiment": "NEUTRAL",
        "typical_behavior": (
            "Loonie — inafuata Oil prices kwa karibu. "
            "Oil inakua → CAD inakua → USDCAD inashuka. "
            "US/Canada trade data (NAFTA/CUSMA) inaathiri sana. "
            "NY session ni bora kabisa kwa USDCAD."
        ),
        "trading_tips": [
            "Fuata WTI Oil price — USDCAD na Oil zinaenda kinyume",
            "BOC meetings: angalia kwa mabadiliko ya mwelekeo",
            "NY session (12-21 UTC) ni bora zaidi",
            "Canada oil sector data (EIA) inaathiri CAD Jumatano",
        ],
        "difficulty": "BEGINNER", "opportunity_rank": 8,
        "is_synthetic": False, "confidence_min": 0.58,
    },

    # ══════════════════════════════════════════════════════════════════════════
    # FOREX MAJORS — DERIV
    # ══════════════════════════════════════════════════════════════════════════

    "EURUSD": {
        "display": "Euro / US Dollar (Deriv)", "broker": "DERIV",
        "category": SymbolCategory.FOREX_MAJOR, "base": "EUR", "quote": "USD",
        "pip_size": 0.0001, "digits": 5, "contract_size": 100000,
        "pip_value_lot1": 10.0, "min_lot": 0.001, "max_lot": 5.0, "lot_step": 0.001,
        "spread_typical": 1.0, "spread_min": 0.5, "spread_max": 5.0,
        "sl_default_pips": 80, "tp_default_pips": 160,
        "typical_daily_pips": 80, "typical_atr_pips": 6.0,
        "yf_ticker": "EURUSD=X", "deriv_ws": "frxEURUSD",
        "sessions_best": ["LONDON", "NY_LONDON_OVL"],
        "kill_zones_best": ["LONDON_OPEN", "NY_OPEN"],
        "days_best": ["Tuesday", "Wednesday", "Thursday"],
        "timeframes_best": ["M5", "M15", "H1"], "timeframes_htf": ["H4", "D1"],
        "corr_usd": -0.87, "risk_sentiment": "NEUTRAL",
        "typical_behavior": "Sawa na EURUSDm — Deriv spread kidogo zaidi",
        "difficulty": "BEGINNER", "opportunity_rank": 3,
        "is_synthetic": False, "confidence_min": 0.58,
    },

    "GBPUSD": {
        "display": "GBP / US Dollar (Deriv)", "broker": "DERIV",
        "category": SymbolCategory.FOREX_MAJOR, "base": "GBP", "quote": "USD",
        "pip_size": 0.0001, "digits": 5, "contract_size": 100000,
        "pip_value_lot1": 10.0, "min_lot": 0.001, "max_lot": 5.0, "lot_step": 0.001,
        "spread_typical": 1.5, "spread_min": 0.8, "spread_max": 7.0,
        "sl_default_pips": 100, "tp_default_pips": 200,
        "typical_daily_pips": 100, "typical_atr_pips": 8.0,
        "yf_ticker": "GBPUSD=X", "deriv_ws": "frxGBPUSD",
        "sessions_best": ["LONDON", "NY_LONDON_OVL"],
        "kill_zones_best": ["LONDON_OPEN", "NY_OPEN"],
        "days_best": ["Tuesday", "Wednesday", "Thursday"],
        "timeframes_best": ["M5", "M15", "H1"],
        "corr_usd": -0.82, "risk_sentiment": "NEUTRAL",
        "difficulty": "INTERMEDIATE", "opportunity_rank": 4,
        "is_synthetic": False, "confidence_min": 0.58,
    },

    "USDJPY": {
        "display": "USD / Japanese Yen (Deriv)", "broker": "DERIV",
        "category": SymbolCategory.FOREX_MAJOR, "base": "USD", "quote": "JPY",
        "pip_size": 0.01, "digits": 3, "contract_size": 100000,
        "pip_value_lot1": 6.6, "min_lot": 0.001, "max_lot": 5.0, "lot_step": 0.001,
        "spread_typical": 1.0, "spread_min": 0.5, "spread_max": 5.0,
        "sl_default_pips": 80, "tp_default_pips": 160,
        "typical_daily_pips": 80, "typical_atr_pips": 6.0,
        "yf_ticker": "JPY=X", "deriv_ws": "frxUSDJPY",
        "sessions_best": ["TOKYO", "NY_LONDON_OVL"],
        "kill_zones_best": ["TOKYO_OPEN", "NY_OPEN"],
        "days_best": ["Tuesday", "Wednesday", "Thursday"],
        "timeframes_best": ["M5", "M15", "H1"],
        "corr_usd": 0.82, "risk_sentiment": "SAFE_HAVEN_COUNTER",
        "is_jpy": True, "difficulty": "BEGINNER", "opportunity_rank": 5,
        "is_synthetic": False, "confidence_min": 0.58,
    },

    "USDCHF": {
        "display": "USD / Swiss Franc (Deriv)", "broker": "DERIV",
        "category": SymbolCategory.FOREX_MAJOR, "base": "USD", "quote": "CHF",
        "pip_size": 0.0001, "digits": 5, "contract_size": 100000,
        "pip_value_lot1": 11.0, "min_lot": 0.001, "max_lot": 5.0, "lot_step": 0.001,
        "spread_typical": 1.2, "spread_min": 0.6, "spread_max": 6.0,
        "sl_default_pips": 80, "tp_default_pips": 160,
        "typical_daily_pips": 70, "typical_atr_pips": 5.5,
        "yf_ticker": "CHF=X", "deriv_ws": "frxUSDCHF",
        "sessions_best": ["LONDON", "NY_LONDON_OVL"],
        "timeframes_best": ["M15", "H1"],
        "corr_usd": 0.77,
        "difficulty": "INTERMEDIATE", "opportunity_rank": 12,
        "is_synthetic": False, "confidence_min": 0.58,
    },

    "AUDUSD": {
        "display": "AUD / US Dollar (Deriv)", "broker": "DERIV",
        "category": SymbolCategory.FOREX_MAJOR, "base": "AUD", "quote": "USD",
        "pip_size": 0.0001, "digits": 5, "contract_size": 100000,
        "pip_value_lot1": 10.0, "min_lot": 0.001, "max_lot": 5.0, "lot_step": 0.001,
        "spread_typical": 1.2, "spread_min": 0.6, "spread_max": 6.0,
        "sl_default_pips": 80, "tp_default_pips": 160,
        "typical_daily_pips": 70, "typical_atr_pips": 5.5,
        "yf_ticker": "AUDUSD=X", "deriv_ws": "frxAUDUSD",
        "sessions_best": ["SYDNEY", "LONDON", "NY_LONDON_OVL"],
        "timeframes_best": ["M5", "M15", "H1"],
        "corr_usd": -0.77, "risk_sentiment": "RISK_ON",
        "difficulty": "BEGINNER", "opportunity_rank": 7,
        "is_synthetic": False, "confidence_min": 0.58,
    },

    "NZDUSD": {
        "display": "NZD / US Dollar (Deriv)", "broker": "DERIV",
        "category": SymbolCategory.FOREX_MAJOR, "base": "NZD", "quote": "USD",
        "pip_size": 0.0001, "digits": 5, "contract_size": 100000,
        "pip_value_lot1": 10.0, "min_lot": 0.001, "max_lot": 5.0, "lot_step": 0.001,
        "spread_typical": 1.5, "spread_min": 0.8, "spread_max": 7.0,
        "sl_default_pips": 80, "tp_default_pips": 160,
        "typical_daily_pips": 65, "typical_atr_pips": 5.0,
        "yf_ticker": "NZDUSD=X", "deriv_ws": "frxNZDUSD",
        "sessions_best": ["SYDNEY", "LONDON"],
        "timeframes_best": ["M15", "H1"],
        "corr_usd": -0.72, "risk_sentiment": "RISK_ON",
        "difficulty": "BEGINNER", "opportunity_rank": 11,
        "is_synthetic": False, "confidence_min": 0.58,
    },

    "USDCAD": {
        "display": "USD / Canadian Dollar (Deriv)", "broker": "DERIV",
        "category": SymbolCategory.FOREX_MAJOR, "base": "USD", "quote": "CAD",
        "pip_size": 0.0001, "digits": 5, "contract_size": 100000,
        "pip_value_lot1": 7.8, "min_lot": 0.001, "max_lot": 5.0, "lot_step": 0.001,
        "spread_typical": 1.2, "spread_min": 0.6, "spread_max": 6.0,
        "sl_default_pips": 80, "tp_default_pips": 160,
        "typical_daily_pips": 75, "typical_atr_pips": 5.5,
        "yf_ticker": "CAD=X", "deriv_ws": "frxUSDCAD",
        "sessions_best": ["NEW_YORK", "NY_LONDON_OVL"],
        "timeframes_best": ["M15", "H1"],
        "corr_usd": 0.72, "corr_oil": -0.82,
        "difficulty": "BEGINNER", "opportunity_rank": 8,
        "is_synthetic": False, "confidence_min": 0.58,
    },

    # ══════════════════════════════════════════════════════════════════════════
    # FOREX MINORS — EXNESS
    # ══════════════════════════════════════════════════════════════════════════

    "EURGBPm": {
        "display": "EUR / GBP (Exness)", "broker": "EXNESS",
        "category": SymbolCategory.FOREX_MINOR, "base": "EUR", "quote": "GBP",
        "pip_size": 0.0001, "digits": 5, "contract_size": 100000,
        "pip_value_lot1": 13.0, "min_lot": 0.001, "max_lot": 10.0, "lot_step": 0.001,
        "spread_typical": 1.0, "spread_min": 0.5, "spread_max": 5.0,
        "sl_default_pips": 60, "tp_default_pips": 120,
        "typical_daily_pips": 55, "typical_atr_pips": 4.0,
        "yf_ticker": "EURGBP=X",
        "sessions_best": ["LONDON"],
        "kill_zones_best": ["LONDON_OPEN"],
        "days_best": ["Tuesday", "Wednesday", "Thursday"],
        "timeframes_best": ["M15", "H1"], "timeframes_htf": ["H4", "D1"],
        "news_sensitive": ["ECB", "BOE", "EU_CPI", "UK_CPI"],
        "corr_usd": -0.20,
        "base_economy": "Eurozone",
        "quote_economy": "United Kingdom",
        "key_events_base": ["ECB decisions", "EU CPI", "EU GDP"],
        "key_events_quote": ["BOE decisions", "UK CPI", "UK GDP"],
        "risk_sentiment": "NEUTRAL",
        "typical_behavior": (
            "Inaonyesha nguvu ya Eurozone dhidi ya UK. "
            "Cross pair — haitegemei USD moja kwa moja. "
            "London Open ni wakati bora kabisa kwa EURGBP."
        ),
        "difficulty": "INTERMEDIATE", "opportunity_rank": 15,
        "is_synthetic": False, "confidence_min": 0.60,
    },

    "EURJPYm": {
        "display": "EUR / JPY (Exness)", "broker": "EXNESS",
        "category": SymbolCategory.FOREX_MINOR, "base": "EUR", "quote": "JPY",
        "pip_size": 0.01, "digits": 3, "contract_size": 100000,
        "pip_value_lot1": 6.6, "min_lot": 0.001, "max_lot": 10.0, "lot_step": 0.001,
        "spread_typical": 1.5, "spread_min": 0.8, "spread_max": 7.0,
        "sl_default_pips": 100, "tp_default_pips": 200,
        "typical_daily_pips": 100, "typical_atr_pips": 8.0,
        "yf_ticker": "EURJPY=X",
        "sessions_best": ["LONDON", "NY_LONDON_OVL", "TOKYO"],
        "kill_zones_best": ["LONDON_OPEN", "NY_OPEN"],
        "days_best": ["Tuesday", "Wednesday", "Thursday"],
        "timeframes_best": ["M15", "H1"],
        "news_sensitive": ["ECB", "BOJ", "EU_CPI", "JP_CPI", "RISK_EVENTS"],
        "corr_usd": -0.15,
        "base_economy": "Eurozone",
        "quote_economy": "Japan",
        "risk_sentiment": "RISK_BAROMETER",
        "typical_behavior": (
            "Risk barometer kuu — EURJPY inakua wakati soko lina ujasiri. "
            "Inafuata EURUSD na USDJPY kwa pamoja. "
            "Moves kubwa — SL pana zaidi."
        ),
        "is_jpy": True, "difficulty": "INTERMEDIATE", "opportunity_rank": 13,
        "is_synthetic": False, "confidence_min": 0.60,
    },

    "GBPJPYm": {
        "display": "GBP / JPY (Exness)", "broker": "EXNESS",
        "category": SymbolCategory.FOREX_MINOR, "base": "GBP", "quote": "JPY",
        "pip_size": 0.01, "digits": 3, "contract_size": 100000,
        "pip_value_lot1": 6.6, "min_lot": 0.001, "max_lot": 10.0, "lot_step": 0.001,
        "spread_typical": 2.0, "spread_min": 1.0, "spread_max": 10.0,
        "sl_default_pips": 130, "tp_default_pips": 260,
        "sl_atr_mult": 1.5, "tp_rr_default": 2.0,
        "typical_daily_pips": 130, "typical_atr_pips": 10.0,
        "yf_ticker": "GBPJPY=X",
        "sessions_best": ["LONDON", "NY_LONDON_OVL"],
        "kill_zones_best": ["LONDON_OPEN"],
        "days_best": ["Tuesday", "Wednesday", "Thursday"],
        "timeframes_best": ["M15", "H1"],
        "news_sensitive": ["BOE", "BOJ", "UK_CPI", "JP_CPI"],
        "corr_usd": -0.10,
        "base_economy": "United Kingdom",
        "quote_economy": "Japan",
        "risk_sentiment": "RISK_BAROMETER",
        "typical_behavior": (
            "The Beast — jozi yenye volatility kubwa kabisa kati ya majors. "
            "London Open inaweza kusababisha moves ya pips 100+ kwa dakika 30. "
            "SL lazima iwe pana — ATR × 1.5 angalau. "
            "Inafuata GBP na JPY kwa pamoja — complex sana."
        ),
        "trading_tips": [
            "The Beast: SL pana, lot ndogo, subiri setup kamili",
            "London Open ni wakati bora — moves kubwa zaidi",
            "Usifunge GJ na London Open kama hujui direction ya GBP",
        ],
        "is_jpy": True, "difficulty": "ADVANCED", "opportunity_rank": 9,
        "is_synthetic": False, "confidence_min": 0.62,
    },

    "AUDJPYm": {
        "display": "AUD / JPY (Exness)", "broker": "EXNESS",
        "category": SymbolCategory.FOREX_MINOR, "base": "AUD", "quote": "JPY",
        "pip_size": 0.01, "digits": 3, "contract_size": 100000,
        "pip_value_lot1": 6.6, "min_lot": 0.001, "max_lot": 10.0, "lot_step": 0.001,
        "spread_typical": 1.8, "spread_min": 0.9, "spread_max": 8.0,
        "sl_default_pips": 100, "tp_default_pips": 200,
        "typical_daily_pips": 90, "typical_atr_pips": 7.0,
        "yf_ticker": "AUDJPY=X",
        "sessions_best": ["TOKYO", "SYDNEY", "LONDON"],
        "kill_zones_best": ["TOKYO_OPEN", "LONDON_OPEN"],
        "timeframes_best": ["M15", "H1"],
        "news_sensitive": ["RBA", "BOJ", "AU_DATA", "JP_DATA"],
        "corr_usd": 0.10,
        "base_economy": "Australia",
        "quote_economy": "Japan",
        "risk_sentiment": "RISK_BAROMETER",
        "typical_behavior": (
            "Risk barometer maarufu — AUD ni risk-on, JPY ni safe-haven. "
            "Risk-on: AUDJPY inakua. Risk-off: AUDJPY inashuka haraka sana. "
            "Tokyo na Sydney sessions ni muhimu."
        ),
        "is_jpy": True, "difficulty": "INTERMEDIATE", "opportunity_rank": 16,
        "is_synthetic": False, "confidence_min": 0.60,
    },

    "EURAUDm": {
        "display": "EUR / AUD (Exness)", "broker": "EXNESS",
        "category": SymbolCategory.FOREX_MINOR, "base": "EUR", "quote": "AUD",
        "pip_size": 0.0001, "digits": 5, "contract_size": 100000,
        "pip_value_lot1": 7.0, "min_lot": 0.001, "max_lot": 10.0, "lot_step": 0.001,
        "spread_typical": 2.0, "spread_min": 1.0, "spread_max": 9.0,
        "sl_default_pips": 100, "tp_default_pips": 200,
        "typical_daily_pips": 90, "typical_atr_pips": 7.0,
        "yf_ticker": "EURAUD=X",
        "sessions_best": ["LONDON", "SYDNEY"],
        "timeframes_best": ["M15", "H1"],
        "corr_usd": -0.25,
        "typical_behavior": "EUR vs AUD — Eurozone vs Australia. Inasogea polepole zaidi.",
        "difficulty": "INTERMEDIATE", "opportunity_rank": 18,
        "is_synthetic": False, "confidence_min": 0.60,
    },

    "GBPAUDm": {
        "display": "GBP / AUD (Exness)", "broker": "EXNESS",
        "category": SymbolCategory.FOREX_MINOR, "base": "GBP", "quote": "AUD",
        "pip_size": 0.0001, "digits": 5, "contract_size": 100000,
        "pip_value_lot1": 7.0, "min_lot": 0.001, "max_lot": 10.0, "lot_step": 0.001,
        "spread_typical": 2.5, "spread_min": 1.2, "spread_max": 12.0,
        "sl_default_pips": 120, "tp_default_pips": 240,
        "typical_daily_pips": 110, "typical_atr_pips": 9.0,
        "yf_ticker": "GBPAUD=X",
        "sessions_best": ["LONDON", "SYDNEY"],
        "timeframes_best": ["M15", "H1"],
        "corr_usd": -0.20,
        "typical_behavior": "GBP vs AUD — volatility ya juu. Inahitaji SL pana.",
        "difficulty": "ADVANCED", "opportunity_rank": 20,
        "is_synthetic": False, "confidence_min": 0.62,
    },

    "EURCADm": {
        "display": "EUR / CAD (Exness)", "broker": "EXNESS",
        "category": SymbolCategory.FOREX_MINOR, "base": "EUR", "quote": "CAD",
        "pip_size": 0.0001, "digits": 5, "contract_size": 100000,
        "pip_value_lot1": 7.8, "min_lot": 0.001, "max_lot": 10.0, "lot_step": 0.001,
        "spread_typical": 1.8, "spread_min": 0.9, "spread_max": 8.0,
        "sl_default_pips": 90, "tp_default_pips": 180,
        "typical_daily_pips": 80, "typical_atr_pips": 6.0,
        "yf_ticker": "EURCAD=X",
        "sessions_best": ["LONDON", "NEW_YORK"],
        "timeframes_best": ["M15", "H1"],
        "corr_usd": -0.35,
        "typical_behavior": "EUR vs CAD — Inafuata ECB decisions na Oil prices.",
        "difficulty": "INTERMEDIATE", "opportunity_rank": 19,
        "is_synthetic": False, "confidence_min": 0.60,
    },

    "GBPCADm": {
        "display": "GBP / CAD (Exness)", "broker": "EXNESS",
        "category": SymbolCategory.FOREX_MINOR, "base": "GBP", "quote": "CAD",
        "pip_size": 0.0001, "digits": 5, "contract_size": 100000,
        "pip_value_lot1": 7.8, "min_lot": 0.001, "max_lot": 10.0, "lot_step": 0.001,
        "spread_typical": 2.5, "spread_min": 1.2, "spread_max": 11.0,
        "sl_default_pips": 110, "tp_default_pips": 220,
        "typical_daily_pips": 100, "typical_atr_pips": 8.0,
        "yf_ticker": "GBPCAD=X",
        "sessions_best": ["LONDON", "NEW_YORK"],
        "timeframes_best": ["M15", "H1"],
        "corr_usd": -0.30,
        "difficulty": "ADVANCED", "opportunity_rank": 22,
        "is_synthetic": False, "confidence_min": 0.62,
    },

    "CHFJPYm": {
        "display": "CHF / JPY (Exness)", "broker": "EXNESS",
        "category": SymbolCategory.FOREX_MINOR, "base": "CHF", "quote": "JPY",
        "pip_size": 0.01, "digits": 3, "contract_size": 100000,
        "pip_value_lot1": 6.6, "min_lot": 0.001, "max_lot": 10.0, "lot_step": 0.001,
        "spread_typical": 2.5, "spread_min": 1.2, "spread_max": 12.0,
        "sl_default_pips": 110, "tp_default_pips": 220,
        "typical_daily_pips": 95, "typical_atr_pips": 7.5,
        "yf_ticker": "CHFJPY=X",
        "sessions_best": ["TOKYO", "LONDON"],
        "timeframes_best": ["M15", "H1"],
        "corr_usd": -0.05,
        "base_economy": "Switzerland",
        "quote_economy": "Japan",
        "risk_sentiment": "DUAL_SAFE_HAVEN",
        "typical_behavior": (
            "Safe haven vs safe haven — inasogea polepole wakati wa kawaida. "
            "Inakuwa volatile sana wakati wa crisis kubwa — safe haven moja inashinda nyingine."
        ),
        "is_jpy": True, "difficulty": "ADVANCED", "opportunity_rank": 25,
        "is_synthetic": False, "confidence_min": 0.62,
    },

    "NZDJPYm": {
        "display": "NZD / JPY (Exness)", "broker": "EXNESS",
        "category": SymbolCategory.FOREX_MINOR, "base": "NZD", "quote": "JPY",
        "pip_size": 0.01, "digits": 3, "contract_size": 100000,
        "pip_value_lot1": 6.6, "min_lot": 0.001, "max_lot": 10.0, "lot_step": 0.001,
        "spread_typical": 2.0, "spread_min": 1.0, "spread_max": 10.0,
        "sl_default_pips": 100, "tp_default_pips": 200,
        "typical_daily_pips": 85, "typical_atr_pips": 6.5,
        "yf_ticker": "NZDJPY=X",
        "sessions_best": ["TOKYO", "SYDNEY"],
        "timeframes_best": ["M15", "H1"],
        "risk_sentiment": "RISK_BAROMETER",
        "typical_behavior": "NZD vs JPY — risk barometer. Inafuata AUDJPY kwa karibu.",
        "is_jpy": True, "difficulty": "INTERMEDIATE", "opportunity_rank": 24,
        "is_synthetic": False, "confidence_min": 0.60,
    },

    "EURCHFm": {
        "display": "EUR / CHF (Exness)", "broker": "EXNESS",
        "category": SymbolCategory.FOREX_MINOR, "base": "EUR", "quote": "CHF",
        "pip_size": 0.0001, "digits": 5, "contract_size": 100000,
        "pip_value_lot1": 11.0, "min_lot": 0.001, "max_lot": 10.0, "lot_step": 0.001,
        "spread_typical": 1.5, "spread_min": 0.8, "spread_max": 7.0,
        "sl_default_pips": 80, "tp_default_pips": 160,
        "typical_daily_pips": 65, "typical_atr_pips": 5.0,
        "yf_ticker": "EURCHF=X",
        "sessions_best": ["LONDON"],
        "timeframes_best": ["M15", "H1"],
        "typical_behavior": (
            "EUR vs CHF — inasogea kidogo. Historically SNB iliweka ceiling ya 1.2000. "
            "Inakuwa volatile sana wakati wa European crisis."
        ),
        "difficulty": "INTERMEDIATE", "opportunity_rank": 23,
        "is_synthetic": False, "confidence_min": 0.60,
    },

    "GBPCHFm": {
        "display": "GBP / CHF (Exness)", "broker": "EXNESS",
        "category": SymbolCategory.FOREX_MINOR, "base": "GBP", "quote": "CHF",
        "pip_size": 0.0001, "digits": 5, "contract_size": 100000,
        "pip_value_lot1": 11.0, "min_lot": 0.001, "max_lot": 10.0, "lot_step": 0.001,
        "spread_typical": 2.5, "spread_min": 1.2, "spread_max": 11.0,
        "sl_default_pips": 110, "tp_default_pips": 220,
        "typical_daily_pips": 95, "typical_atr_pips": 7.5,
        "yf_ticker": "GBPCHF=X",
        "sessions_best": ["LONDON"],
        "timeframes_best": ["M15", "H1"],
        "difficulty": "ADVANCED", "opportunity_rank": 26,
        "is_synthetic": False, "confidence_min": 0.62,
    },

    # Deriv minors
    "EURGBP": {
        "display": "EUR / GBP (Deriv)", "broker": "DERIV",
        "category": SymbolCategory.FOREX_MINOR, "base": "EUR", "quote": "GBP",
        "pip_size": 0.0001, "digits": 5, "contract_size": 100000,
        "pip_value_lot1": 13.0, "min_lot": 0.001, "max_lot": 5.0, "lot_step": 0.001,
        "spread_typical": 1.2, "spread_max": 6.0,
        "sl_default_pips": 60, "tp_default_pips": 120,
        "typical_daily_pips": 55, "typical_atr_pips": 4.0,
        "yf_ticker": "EURGBP=X", "deriv_ws": "frxEURGBP",
        "sessions_best": ["LONDON"],
        "timeframes_best": ["M15", "H1"],
        "difficulty": "INTERMEDIATE", "opportunity_rank": 15,
        "is_synthetic": False, "confidence_min": 0.60,
    },

    "EURJPY": {
        "display": "EUR / JPY (Deriv)", "broker": "DERIV",
        "category": SymbolCategory.FOREX_MINOR, "base": "EUR", "quote": "JPY",
        "pip_size": 0.01, "digits": 3, "contract_size": 100000,
        "pip_value_lot1": 6.6, "min_lot": 0.001, "max_lot": 5.0, "lot_step": 0.001,
        "spread_typical": 2.0, "spread_max": 9.0,
        "sl_default_pips": 100, "tp_default_pips": 200,
        "typical_daily_pips": 100, "typical_atr_pips": 8.0,
        "yf_ticker": "EURJPY=X", "deriv_ws": "frxEURJPY",
        "sessions_best": ["LONDON", "TOKYO"],
        "timeframes_best": ["M15", "H1"],
        "is_jpy": True, "difficulty": "INTERMEDIATE", "opportunity_rank": 13,
        "is_synthetic": False, "confidence_min": 0.60,
    },

    "GBPJPY": {
        "display": "GBP / JPY (Deriv)", "broker": "DERIV",
        "category": SymbolCategory.FOREX_MINOR, "base": "GBP", "quote": "JPY",
        "pip_size": 0.01, "digits": 3, "contract_size": 100000,
        "pip_value_lot1": 6.6, "min_lot": 0.001, "max_lot": 5.0, "lot_step": 0.001,
        "spread_typical": 2.5, "spread_max": 12.0,
        "sl_default_pips": 130, "tp_default_pips": 260,
        "typical_daily_pips": 130, "typical_atr_pips": 10.0,
        "yf_ticker": "GBPJPY=X", "deriv_ws": "frxGBPJPY",
        "sessions_best": ["LONDON"],
        "timeframes_best": ["M15", "H1"],
        "is_jpy": True, "difficulty": "ADVANCED", "opportunity_rank": 9,
        "is_synthetic": False, "confidence_min": 0.62,
    },

    "AUDJPY": {
        "display": "AUD / JPY (Deriv)", "broker": "DERIV",
        "category": SymbolCategory.FOREX_MINOR, "base": "AUD", "quote": "JPY",
        "pip_size": 0.01, "digits": 3, "contract_size": 100000,
        "pip_value_lot1": 6.6, "min_lot": 0.001, "max_lot": 5.0, "lot_step": 0.001,
        "spread_typical": 2.0, "spread_max": 9.0,
        "sl_default_pips": 100, "tp_default_pips": 200,
        "typical_daily_pips": 90, "typical_atr_pips": 7.0,
        "yf_ticker": "AUDJPY=X", "deriv_ws": "frxAUDJPY",
        "sessions_best": ["TOKYO", "SYDNEY"],
        "timeframes_best": ["M15", "H1"],
        "is_jpy": True, "difficulty": "INTERMEDIATE", "opportunity_rank": 16,
        "is_synthetic": False, "confidence_min": 0.60,
    },

    # ══════════════════════════════════════════════════════════════════════════
    # FOREX EXOTICS — EXNESS
    # ══════════════════════════════════════════════════════════════════════════

    "USDMXNm": {
        "display": "USD / Mexican Peso (Exness)", "broker": "EXNESS",
        "category": SymbolCategory.FOREX_EXOTIC, "base": "USD", "quote": "MXN",
        "pip_size": 0.0001, "digits": 4, "contract_size": 100000,
        "pip_value_lot1": 5.5, "min_lot": 0.001, "max_lot": 5.0, "lot_step": 0.001,
        "spread_typical": 5.0, "spread_min": 3.0, "spread_max": 25.0,
        "sl_default_pips": 200, "tp_default_pips": 400,
        "typical_daily_pips": 180, "typical_atr_pips": 15.0,
        "yf_ticker": "MXN=X",
        "sessions_best": ["NEW_YORK"],
        "timeframes_best": ["H1", "H4"],
        "news_sensitive": ["BANXICO", "FOMC", "MX_GDP", "US_MEXICO_TRADE"],
        "corr_usd": 0.55, "risk_sentiment": "RISK_BAROMETER",
        "typical_behavior": "Spread kubwa sana — lot ndogo. Inafuata risk sentiment.",
        "difficulty": "ADVANCED", "opportunity_rank": 35,
        "is_synthetic": False, "confidence_min": 0.65,
    },

    "USDZARm": {
        "display": "USD / South African Rand (Exness)", "broker": "EXNESS",
        "category": SymbolCategory.FOREX_EXOTIC, "base": "USD", "quote": "ZAR",
        "pip_size": 0.0001, "digits": 4, "contract_size": 100000,
        "pip_value_lot1": 5.2, "min_lot": 0.001, "max_lot": 5.0, "lot_step": 0.001,
        "spread_typical": 8.0, "spread_min": 5.0, "spread_max": 40.0,
        "sl_default_pips": 300, "tp_default_pips": 600,
        "typical_daily_pips": 250, "typical_atr_pips": 20.0,
        "yf_ticker": "ZAR=X",
        "sessions_best": ["LONDON", "NEW_YORK"],
        "timeframes_best": ["H1", "H4"],
        "typical_behavior": "Spread kubwa SANA — inafaa swing trading tu. Lot ndogo mno.",
        "difficulty": "EXPERT", "opportunity_rank": 40,
        "is_synthetic": False, "confidence_min": 0.70,
    },

    "USDSEKm": {
        "display": "USD / Swedish Krona (Exness)", "broker": "EXNESS",
        "category": SymbolCategory.FOREX_EXOTIC, "base": "USD", "quote": "SEK",
        "pip_size": 0.0001, "digits": 4, "contract_size": 100000,
        "pip_value_lot1": 9.5, "min_lot": 0.001, "max_lot": 5.0, "lot_step": 0.001,
        "spread_typical": 6.0, "spread_max": 30.0,
        "sl_default_pips": 200, "tp_default_pips": 400,
        "typical_daily_pips": 170, "typical_atr_pips": 14.0,
        "yf_ticker": "SEK=X",
        "sessions_best": ["LONDON"],
        "timeframes_best": ["H1", "H4"],
        "difficulty": "ADVANCED", "opportunity_rank": 36,
        "is_synthetic": False, "confidence_min": 0.65,
    },

    "USDNOKm": {
        "display": "USD / Norwegian Krone (Exness)", "broker": "EXNESS",
        "category": SymbolCategory.FOREX_EXOTIC, "base": "USD", "quote": "NOK",
        "pip_size": 0.0001, "digits": 4, "contract_size": 100000,
        "pip_value_lot1": 9.2, "min_lot": 0.001, "max_lot": 5.0, "lot_step": 0.001,
        "spread_typical": 7.0, "spread_max": 35.0,
        "sl_default_pips": 200, "tp_default_pips": 400,
        "typical_daily_pips": 160, "typical_atr_pips": 13.0,
        "yf_ticker": "NOK=X",
        "sessions_best": ["LONDON"],
        "timeframes_best": ["H1", "H4"],
        "news_sensitive": ["NORGES_BANK", "OIL_PRICES"],
        "typical_behavior": "Inafuata Oil prices — NOK ni oil currency.",
        "difficulty": "ADVANCED", "opportunity_rank": 37,
        "is_synthetic": False, "confidence_min": 0.65,
    },

    "EURPLNm": {
        "display": "EUR / Polish Zloty (Exness)", "broker": "EXNESS",
        "category": SymbolCategory.FOREX_EXOTIC, "base": "EUR", "quote": "PLN",
        "pip_size": 0.0001, "digits": 4, "contract_size": 100000,
        "pip_value_lot1": 2.5, "min_lot": 0.001, "max_lot": 5.0, "lot_step": 0.001,
        "spread_typical": 5.0, "spread_max": 25.0,
        "sl_default_pips": 200, "tp_default_pips": 400,
        "typical_daily_pips": 150, "typical_atr_pips": 12.0,
        "sessions_best": ["LONDON"],
        "timeframes_best": ["H1", "H4"],
        "difficulty": "ADVANCED", "opportunity_rank": 38,
        "is_synthetic": False, "confidence_min": 0.65,
    },

    "USDTRYm": {
        "display": "USD / Turkish Lira (Exness)", "broker": "EXNESS",
        "category": SymbolCategory.FOREX_EXOTIC, "base": "USD", "quote": "TRY",
        "pip_size": 0.0001, "digits": 4, "contract_size": 100000,
        "pip_value_lot1": 3.0, "min_lot": 0.001, "max_lot": 3.0, "lot_step": 0.001,
        "spread_typical": 10.0, "spread_min": 5.0, "spread_max": 50.0,
        "sl_default_pips": 400, "tp_default_pips": 800,
        "typical_daily_pips": 300, "typical_atr_pips": 25.0,
        "sessions_best": ["LONDON", "NEW_YORK"],
        "timeframes_best": ["H4", "D1"],
        "typical_behavior": (
            "USDTRY inashuka kila mwaka kwa upande wa TRY kwa udhaifu. "
            "Spread kubwa SANA — hatari kubwa kwa intraday. Swing tu."
        ),
        "difficulty": "EXPERT", "opportunity_rank": 42,
        "is_synthetic": False, "confidence_min": 0.70,
    },

    "USDSGDm": {
        "display": "USD / Singapore Dollar (Exness)", "broker": "EXNESS",
        "category": SymbolCategory.FOREX_EXOTIC, "base": "USD", "quote": "SGD",
        "pip_size": 0.0001, "digits": 5, "contract_size": 100000,
        "pip_value_lot1": 7.4, "min_lot": 0.001, "max_lot": 5.0, "lot_step": 0.001,
        "spread_typical": 4.0, "spread_max": 20.0,
        "sl_default_pips": 150, "tp_default_pips": 300,
        "typical_daily_pips": 120, "typical_atr_pips": 10.0,
        "sessions_best": ["TOKYO", "LONDON"],
        "timeframes_best": ["H1", "H4"],
        "difficulty": "ADVANCED", "opportunity_rank": 39,
        "is_synthetic": False, "confidence_min": 0.65,
    },

    # ══════════════════════════════════════════════════════════════════════════
    # INDICES — EXNESS
    # ══════════════════════════════════════════════════════════════════════════

    "USTECHm": {
        "display": "US Technology 100 / Nasdaq (Exness)", "broker": "EXNESS",
        "category": SymbolCategory.INDEX, "base": "NAS100", "quote": "USD",
        "pip_size": 1.0, "digits": 2, "contract_size": 1.0,
        "pip_value_lot1": 1.0, "min_lot": 0.001, "max_lot": 5.0, "lot_step": 0.001,
        "spread_typical": 1.5, "spread_min": 0.8, "spread_max": 8.0,
        "sl_default_pips": 200, "tp_default_pips": 400,
        "sl_atr_mult": 1.2, "tp_rr_default": 2.0,
        "typical_daily_pips": 200, "typical_hourly_pips": 25, "typical_atr_pips": 18.0,
        "yf_ticker": "NQ=F",
        "sessions_best": ["NEW_YORK", "NY_LONDON_OVL"],
        "sessions_avoid": ["TOKYO", "SYDNEY", "OFF_PEAK"],
        "kill_zones_best": ["NY_OPEN", "SILVER_BULLET_2", "SILVER_BULLET_3"],
        "days_best": ["Tuesday", "Wednesday", "Thursday"],
        "days_avoid": ["Friday"],
        "timeframes_best": ["M5", "M15", "H1"], "timeframes_htf": ["H4", "D1"],
        "news_sensitive": ["FOMC", "CPI_US", "GDP_US", "NFP", "TECH_EARNINGS",
                           "FED_SPEAK", "YIELDS", "NVIDIA_EARNINGS", "APPLE_EARNINGS"],
        "correlation_pos": ["SPX500m", "US30m"],
        "correlation_neg": ["XAUUSDm", "DXY", "VIX"],
        "corr_usd": -0.45,
        "base_economy": "US Technology sector (AAPL, MSFT, GOOGL, NVDA, META, AMZN)",
        "quote_economy": "United States",
        "risk_sentiment": "RISK_ON",
        "typical_behavior": (
            "Nasdaq 100 inafuata Tech giants kwa karibu. "
            "Fed policy ina athari kubwa — rates zinapanda → Tech inashuka. "
            "VIX inakua → Nasdaq inashuka (negative correlation). "
            "NY Open (12:30-14:00 UTC) ni wakati bora kabisa. "
            "Tech earnings quarter zinabadilisha mwelekeo kwa wiki nzima."
        ),
        "trading_tips": [
            "NY Open kill zone ni wakati bora zaidi — volume kubwa na direction wazi",
            "Fuata VIX — VIX chini = Nasdaq juu",
            "FOMC inaweza kusababisha moves za pips 500+ kwa dakika chache",
            "Earnings ya NVDA, AAPL, MSFT zinabadilisha mwelekeo",
        ],
        "is_index": True, "difficulty": "INTERMEDIATE", "opportunity_rank": 6,
        "is_synthetic": False, "confidence_min": 0.62,
    },

    "US30m": {
        "display": "US Wall Street 30 / Dow Jones (Exness)", "broker": "EXNESS",
        "category": SymbolCategory.INDEX, "base": "DJ30", "quote": "USD",
        "pip_size": 1.0, "digits": 2, "contract_size": 1.0,
        "pip_value_lot1": 1.0, "min_lot": 0.001, "max_lot": 5.0, "lot_step": 0.001,
        "spread_typical": 2.0, "spread_min": 1.0, "spread_max": 10.0,
        "sl_default_pips": 200, "tp_default_pips": 400,
        "typical_daily_pips": 220, "typical_atr_pips": 20.0,
        "yf_ticker": "YM=F",
        "sessions_best": ["NEW_YORK", "NY_LONDON_OVL"],
        "kill_zones_best": ["NY_OPEN"],
        "days_best": ["Tuesday", "Wednesday", "Thursday"],
        "timeframes_best": ["M5", "M15", "H1"], "timeframes_htf": ["H4", "D1"],
        "news_sensitive": ["FOMC", "NFP", "CPI_US", "GDP_US"],
        "corr_usd": -0.40, "risk_sentiment": "RISK_ON",
        "typical_behavior": (
            "Dow Jones 30 — inafuata blue chip companies. "
            "Inasogea kwa kasi ndogo kidogo kuliko Nasdaq. "
            "Inafuata Fed policy na economic cycles."
        ),
        "is_index": True, "difficulty": "INTERMEDIATE", "opportunity_rank": 7,
        "is_synthetic": False, "confidence_min": 0.62,
    },

    "SPX500m": {
        "display": "S&P 500 (Exness)", "broker": "EXNESS",
        "category": SymbolCategory.INDEX, "base": "SPX", "quote": "USD",
        "pip_size": 0.1, "digits": 2, "contract_size": 1.0,
        "pip_value_lot1": 1.0, "min_lot": 0.001, "max_lot": 5.0, "lot_step": 0.001,
        "spread_typical": 0.5, "spread_min": 0.3, "spread_max": 3.0,
        "sl_default_pips": 150, "tp_default_pips": 300,
        "typical_daily_pips": 150, "typical_atr_pips": 14.0,
        "yf_ticker": "ES=F",
        "sessions_best": ["NEW_YORK", "NY_LONDON_OVL"],
        "kill_zones_best": ["NY_OPEN"],
        "timeframes_best": ["M5", "M15", "H1"],
        "corr_usd": -0.42, "risk_sentiment": "RISK_ON",
        "typical_behavior": "S&P 500 — broad market index. Spread ndogo sana kwa Exness.",
        "is_index": True, "difficulty": "INTERMEDIATE", "opportunity_rank": 8,
        "is_synthetic": False, "confidence_min": 0.62,
    },

    "UK100m": {
        "display": "UK 100 / FTSE 100 (Exness)", "broker": "EXNESS",
        "category": SymbolCategory.INDEX, "base": "FTSE", "quote": "GBP",
        "pip_size": 1.0, "digits": 2, "contract_size": 1.0,
        "pip_value_lot1": 1.28, "min_lot": 0.001, "max_lot": 5.0, "lot_step": 0.001,
        "spread_typical": 1.5, "spread_max": 8.0,
        "sl_default_pips": 150, "tp_default_pips": 300,
        "typical_daily_pips": 150, "typical_atr_pips": 13.0,
        "yf_ticker": "^FTSE",
        "sessions_best": ["LONDON", "NY_LONDON_OVL"],
        "kill_zones_best": ["LONDON_OPEN"],
        "timeframes_best": ["M5", "M15", "H1"],
        "news_sensitive": ["BOE", "UK_GDP", "UK_CPI"],
        "corr_usd": -0.30, "risk_sentiment": "RISK_ON",
        "typical_behavior": "FTSE 100 — UK market. Inafuata BOE decisions na GBP.",
        "is_index": True, "difficulty": "INTERMEDIATE", "opportunity_rank": 14,
        "is_synthetic": False, "confidence_min": 0.62,
    },

    "GER40m": {
        "display": "Germany 40 / DAX (Exness)", "broker": "EXNESS",
        "category": SymbolCategory.INDEX, "base": "DAX", "quote": "EUR",
        "pip_size": 1.0, "digits": 2, "contract_size": 1.0,
        "pip_value_lot1": 1.09, "min_lot": 0.001, "max_lot": 5.0, "lot_step": 0.001,
        "spread_typical": 1.5, "spread_max": 8.0,
        "sl_default_pips": 200, "tp_default_pips": 400,
        "typical_daily_pips": 200, "typical_atr_pips": 18.0,
        "yf_ticker": "^GDAXI",
        "sessions_best": ["LONDON", "FRANKFURT", "NY_LONDON_OVL"],
        "kill_zones_best": ["LONDON_OPEN", "FRANKFURT_OPEN"],
        "timeframes_best": ["M5", "M15", "H1"],
        "news_sensitive": ["ECB", "EU_GDP", "DE_CPI", "DE_PMI"],
        "corr_usd": -0.35, "risk_sentiment": "RISK_ON",
        "typical_behavior": "DAX 40 — German market. Inafuata ECB na European economic data.",
        "is_index": True, "difficulty": "INTERMEDIATE", "opportunity_rank": 13,
        "is_synthetic": False, "confidence_min": 0.62,
    },

    "FRA40m": {
        "display": "France 40 / CAC 40 (Exness)", "broker": "EXNESS",
        "category": SymbolCategory.INDEX, "base": "CAC", "quote": "EUR",
        "pip_size": 1.0, "digits": 2, "contract_size": 1.0,
        "pip_value_lot1": 1.09, "min_lot": 0.001, "max_lot": 5.0, "lot_step": 0.001,
        "spread_typical": 2.0, "spread_max": 10.0,
        "sl_default_pips": 200, "tp_default_pips": 400,
        "typical_daily_pips": 180, "typical_atr_pips": 16.0,
        "yf_ticker": "^FCHI",
        "sessions_best": ["LONDON", "FRANKFURT"],
        "timeframes_best": ["M15", "H1"],
        "is_index": True, "difficulty": "INTERMEDIATE", "opportunity_rank": 21,
        "is_synthetic": False, "confidence_min": 0.63,
    },

    "JP225m": {
        "display": "Japan 225 / Nikkei 225 (Exness)", "broker": "EXNESS",
        "category": SymbolCategory.INDEX, "base": "NKY", "quote": "JPY",
        "pip_size": 1.0, "digits": 2, "contract_size": 1.0,
        "pip_value_lot1": 0.007, "min_lot": 0.001, "max_lot": 5.0, "lot_step": 0.001,
        "spread_typical": 3.0, "spread_max": 15.0,
        "sl_default_pips": 300, "tp_default_pips": 600,
        "typical_daily_pips": 250, "typical_atr_pips": 22.0,
        "yf_ticker": "^N225",
        "sessions_best": ["TOKYO"],
        "kill_zones_best": ["TOKYO_OPEN"],
        "timeframes_best": ["M15", "H1"],
        "news_sensitive": ["BOJ", "JP_GDP", "JP_CPI"],
        "corr_usd": 0.75,
        "typical_behavior": "Nikkei inafuata USDJPY — USDJPY inakua → Nikkei inakua. Tokyo session muhimu.",
        "is_index": True, "is_jpy": True, "difficulty": "INTERMEDIATE", "opportunity_rank": 17,
        "is_synthetic": False, "confidence_min": 0.63,
    },

    "AUS200m": {
        "display": "Australia 200 / ASX 200 (Exness)", "broker": "EXNESS",
        "category": SymbolCategory.INDEX, "base": "ASX", "quote": "AUD",
        "pip_size": 1.0, "digits": 2, "contract_size": 1.0,
        "pip_value_lot1": 0.65, "min_lot": 0.001, "max_lot": 5.0, "lot_step": 0.001,
        "spread_typical": 2.0, "spread_max": 10.0,
        "sl_default_pips": 150, "tp_default_pips": 300,
        "typical_daily_pips": 130, "typical_atr_pips": 12.0,
        "yf_ticker": "^AXJO",
        "sessions_best": ["SYDNEY"],
        "timeframes_best": ["M15", "H1"],
        "is_index": True, "difficulty": "INTERMEDIATE", "opportunity_rank": 22,
        "is_synthetic": False, "confidence_min": 0.63,
    },

    "HK50m": {
        "display": "Hong Kong 50 / Hang Seng (Exness)", "broker": "EXNESS",
        "category": SymbolCategory.INDEX, "base": "HSI", "quote": "HKD",
        "pip_size": 1.0, "digits": 2, "contract_size": 1.0,
        "pip_value_lot1": 0.13, "min_lot": 0.001, "max_lot": 5.0, "lot_step": 0.001,
        "spread_typical": 4.0, "spread_max": 20.0,
        "sl_default_pips": 250, "tp_default_pips": 500,
        "typical_daily_pips": 220, "typical_atr_pips": 20.0,
        "yf_ticker": "^HSI",
        "sessions_best": ["TOKYO"],
        "timeframes_best": ["M15", "H1"],
        "typical_behavior": "Hang Seng inategemea China policy sana. Volatile sana.",
        "is_index": True, "difficulty": "ADVANCED", "opportunity_rank": 27,
        "is_synthetic": False, "confidence_min": 0.65,
    },

    # Deriv indices
    "USTECH": {
        "display": "US Tech 100 / Nasdaq (Deriv)", "broker": "DERIV",
        "category": SymbolCategory.INDEX, "base": "NAS100", "quote": "USD",
        "pip_size": 1.0, "digits": 2, "contract_size": 1.0,
        "pip_value_lot1": 1.0, "min_lot": 0.001, "max_lot": 3.0, "lot_step": 0.001,
        "spread_typical": 2.0, "spread_max": 10.0,
        "sl_default_pips": 200, "tp_default_pips": 400,
        "typical_daily_pips": 200, "typical_atr_pips": 18.0,
        "yf_ticker": "NQ=F", "deriv_ws": "OTC_NDX",
        "sessions_best": ["NEW_YORK", "NY_LONDON_OVL"],
        "timeframes_best": ["M5", "M15", "H1"],
        "is_index": True, "difficulty": "INTERMEDIATE", "opportunity_rank": 6,
        "is_synthetic": False, "confidence_min": 0.62,
    },

    "US30": {
        "display": "US Wall St 30 / Dow Jones (Deriv)", "broker": "DERIV",
        "category": SymbolCategory.INDEX, "base": "DJ30", "quote": "USD",
        "pip_size": 1.0, "digits": 2, "contract_size": 1.0,
        "pip_value_lot1": 1.0, "min_lot": 0.001, "max_lot": 3.0, "lot_step": 0.001,
        "spread_typical": 2.5, "spread_max": 12.0,
        "sl_default_pips": 200, "tp_default_pips": 400,
        "typical_daily_pips": 220, "typical_atr_pips": 20.0,
        "deriv_ws": "OTC_DJI",
        "sessions_best": ["NEW_YORK"],
        "timeframes_best": ["M5", "M15", "H1"],
        "is_index": True, "difficulty": "INTERMEDIATE", "opportunity_rank": 7,
        "is_synthetic": False, "confidence_min": 0.62,
    },

    "SPX500": {
        "display": "S&P 500 (Deriv)", "broker": "DERIV",
        "category": SymbolCategory.INDEX, "base": "SPX", "quote": "USD",
        "pip_size": 0.1, "digits": 2, "contract_size": 1.0,
        "pip_value_lot1": 1.0, "min_lot": 0.001, "max_lot": 3.0, "lot_step": 0.001,
        "spread_typical": 0.8, "spread_max": 4.0,
        "sl_default_pips": 150, "tp_default_pips": 300,
        "typical_daily_pips": 150,
        "deriv_ws": "OTC_SPC",
        "sessions_best": ["NEW_YORK"],
        "timeframes_best": ["M5", "M15", "H1"],
        "is_index": True, "difficulty": "INTERMEDIATE", "opportunity_rank": 8,
        "is_synthetic": False, "confidence_min": 0.62,
    },

    "UK100": {
        "display": "UK 100 / FTSE 100 (Deriv)", "broker": "DERIV",
        "category": SymbolCategory.INDEX, "base": "FTSE", "quote": "GBP",
        "pip_size": 1.0, "digits": 2, "contract_size": 1.0,
        "pip_value_lot1": 1.28, "min_lot": 0.001, "max_lot": 3.0, "lot_step": 0.001,
        "spread_typical": 2.0, "spread_max": 10.0,
        "sl_default_pips": 150, "tp_default_pips": 300,
        "typical_daily_pips": 150,
        "deriv_ws": "OTC_UKX",
        "sessions_best": ["LONDON"],
        "timeframes_best": ["M15", "H1"],
        "is_index": True, "difficulty": "INTERMEDIATE", "opportunity_rank": 14,
        "is_synthetic": False, "confidence_min": 0.62,
    },

    "GER40": {
        "display": "Germany 40 / DAX (Deriv)", "broker": "DERIV",
        "category": SymbolCategory.INDEX, "base": "DAX", "quote": "EUR",
        "pip_size": 1.0, "digits": 2, "contract_size": 1.0,
        "pip_value_lot1": 1.09, "min_lot": 0.001, "max_lot": 3.0, "lot_step": 0.001,
        "spread_typical": 2.0, "spread_max": 10.0,
        "sl_default_pips": 200, "tp_default_pips": 400,
        "typical_daily_pips": 200,
        "deriv_ws": "OTC_DAX",
        "sessions_best": ["LONDON", "FRANKFURT"],
        "timeframes_best": ["M15", "H1"],
        "is_index": True, "difficulty": "INTERMEDIATE", "opportunity_rank": 13,
        "is_synthetic": False, "confidence_min": 0.62,
    },

    # ══════════════════════════════════════════════════════════════════════════
    # ENERGY
    # ══════════════════════════════════════════════════════════════════════════

    "USOILm": {
        "display": "US Crude Oil / WTI (Exness)", "broker": "EXNESS",
        "category": SymbolCategory.ENERGY, "base": "WTI", "quote": "USD",
        "pip_size": 0.01, "digits": 3, "contract_size": 100.0,
        "pip_value_lot1": 1.0, "min_lot": 0.001, "max_lot": 10.0, "lot_step": 0.001,
        "spread_typical": 3.0, "spread_min": 1.5, "spread_max": 15.0,
        "sl_default_pips": 200, "tp_default_pips": 400,
        "typical_daily_pips": 200, "typical_atr_pips": 18.0,
        "yf_ticker": "CL=F",
        "sessions_best": ["NEW_YORK", "NY_LONDON_OVL"],
        "kill_zones_best": ["NY_OPEN"],
        "days_best": ["Wednesday"],
        "timeframes_best": ["M15", "H1"], "timeframes_htf": ["H4", "D1"],
        "news_sensitive": ["EIA_CRUDE_INVENTORY", "OPEC", "API_CRUDE",
                           "GEOPOLITICS_MIDEAST", "US_PRODUCTION"],
        "correlation_neg": ["USDCADm"],
        "corr_usd": -0.55,
        "base_economy": "Global energy market",
        "quote_economy": "United States",
        "risk_sentiment": "RISK_ON",
        "typical_behavior": (
            "WTI Crude Oil — bei ya mafuta ya US. "
            "EIA Crude Oil Inventory (Jumatano 14:30 UTC) ni tukio kubwa sana. "
            "OPEC meetings zinabadilisha bei kwa wiki nzima. "
            "Inategemea geopolitics ya Middle East sana. "
            "Correlation na CAD ni ya inverse (Oil juu → USDCAD chini)."
        ),
        "trading_tips": [
            "Jumatano: EIA inventory report (14:30 UTC) — tukio kubwa kabisa",
            "OPEC+ meetings: angalia kwa mwelekeo wa wiki nzima",
            "Fuata USDCAD — zinaenda kinyume",
            "NY Open kill zone ni wakati bora",
        ],
        "is_energy": True, "is_commodity": True, "difficulty": "INTERMEDIATE",
        "opportunity_rank": 11, "is_synthetic": False, "confidence_min": 0.63,
    },

    "UKOILm": {
        "display": "UK Brent Crude Oil (Exness)", "broker": "EXNESS",
        "category": SymbolCategory.ENERGY, "base": "BRENT", "quote": "USD",
        "pip_size": 0.01, "digits": 3, "contract_size": 100.0,
        "pip_value_lot1": 1.0, "min_lot": 0.001, "max_lot": 10.0, "lot_step": 0.001,
        "spread_typical": 3.5, "spread_min": 1.8, "spread_max": 18.0,
        "sl_default_pips": 200, "tp_default_pips": 400,
        "typical_daily_pips": 190, "typical_atr_pips": 17.0,
        "yf_ticker": "BZ=F",
        "sessions_best": ["LONDON", "NY_LONDON_OVL"],
        "kill_zones_best": ["LONDON_OPEN"],
        "timeframes_best": ["M15", "H1"],
        "news_sensitive": ["OPEC", "EIA_CRUDE_INVENTORY", "GEOPOLITICS"],
        "typical_behavior": "Brent — bei ya mafuta ya kimataifa. Inafuata WTI lakini kwa spread kidogo ya juu.",
        "is_energy": True, "is_commodity": True, "difficulty": "INTERMEDIATE",
        "opportunity_rank": 12, "is_synthetic": False, "confidence_min": 0.63,
    },

    "XNGUSDm": {
        "display": "Natural Gas (Exness)", "broker": "EXNESS",
        "category": SymbolCategory.ENERGY, "base": "NATGAS", "quote": "USD",
        "pip_size": 0.001, "digits": 4, "contract_size": 10000.0,
        "pip_value_lot1": 1.0, "min_lot": 0.001, "max_lot": 10.0, "lot_step": 0.001,
        "spread_typical": 5.0, "spread_max": 25.0,
        "sl_default_pips": 300, "tp_default_pips": 600,
        "typical_daily_pips": 280, "typical_atr_pips": 25.0,
        "yf_ticker": "NG=F",
        "sessions_best": ["NEW_YORK"],
        "days_best": ["Thursday"],
        "timeframes_best": ["H1", "H4"],
        "news_sensitive": ["EIA_NATGAS_INVENTORY", "WEATHER_FORECASTS", "WINTER_DEMAND"],
        "typical_behavior": "Natural Gas — volatile sana. EIA inventory (Alhamisi) ni tukio kubwa.",
        "is_energy": True, "is_commodity": True, "difficulty": "EXPERT",
        "opportunity_rank": 30, "is_synthetic": False, "confidence_min": 0.65,
    },

    "USOil": {
        "display": "US Crude Oil / WTI (Deriv)", "broker": "DERIV",
        "category": SymbolCategory.ENERGY, "base": "WTI", "quote": "USD",
        "pip_size": 0.01, "digits": 3, "contract_size": 100.0,
        "pip_value_lot1": 1.0, "min_lot": 0.001, "max_lot": 5.0, "lot_step": 0.001,
        "spread_typical": 4.0, "spread_max": 20.0,
        "sl_default_pips": 200, "tp_default_pips": 400,
        "typical_daily_pips": 200,
        "deriv_ws": "OTC_USOIL",
        "sessions_best": ["NEW_YORK"],
        "timeframes_best": ["M15", "H1"],
        "is_energy": True, "difficulty": "INTERMEDIATE", "opportunity_rank": 11,
        "is_synthetic": False, "confidence_min": 0.63,
    },

    "UKOil": {
        "display": "UK Brent Crude Oil (Deriv)", "broker": "DERIV",
        "category": SymbolCategory.ENERGY, "base": "BRENT", "quote": "USD",
        "pip_size": 0.01, "digits": 3, "contract_size": 100.0,
        "pip_value_lot1": 1.0, "min_lot": 0.001, "max_lot": 5.0, "lot_step": 0.001,
        "spread_typical": 4.5, "spread_max": 22.0,
        "sl_default_pips": 200, "tp_default_pips": 400,
        "typical_daily_pips": 190,
        "deriv_ws": "OTC_BRENTOIL",
        "sessions_best": ["LONDON"],
        "timeframes_best": ["M15", "H1"],
        "is_energy": True, "difficulty": "INTERMEDIATE", "opportunity_rank": 12,
        "is_synthetic": False, "confidence_min": 0.63,
    },

    # ══════════════════════════════════════════════════════════════════════════
    # CRYPTO
    # ══════════════════════════════════════════════════════════════════════════

    "BTCUSDm": {
        "display": "Bitcoin / US Dollar (Exness)", "broker": "EXNESS",
        "category": SymbolCategory.CRYPTO, "base": "BTC", "quote": "USD",
        "pip_size": 1.0, "digits": 2, "contract_size": 1.0,
        "pip_value_lot1": 1.0, "min_lot": 0.001, "max_lot": 2.0, "lot_step": 0.001,
        "spread_typical": 15.0, "spread_min": 8.0, "spread_max": 80.0,
        "sl_default_pips": 500, "tp_default_pips": 1000,
        "sl_atr_mult": 1.5, "tp_rr_default": 2.0,
        "trailing_pips": 350, "breakeven_pips": 250,
        "typical_daily_pips": 1500, "typical_hourly_pips": 150, "typical_atr_pips": 150.0,
        "yf_ticker": "BTC-USD",
        "sessions_best": ["NEW_YORK", "NY_LONDON_OVL"],
        "kill_zones_best": ["NY_OPEN"],
        "days_best": ["Tuesday", "Wednesday", "Thursday"],
        "timeframes_best": ["M15", "H1", "H4"], "timeframes_htf": ["H4", "D1"],
        "news_sensitive": ["SEC_CRYPTO", "ETF_BTC", "FOMC", "REGULATORY",
                           "EXCHANGE_EVENTS", "HALVING", "WHALE_MOVES"],
        "correlation_pos": ["USTECHm", "ETHUSDm"],
        "correlation_neg": ["XAUUSDm", "DXY"],
        "corr_usd": -0.35,
        "base_economy": "Decentralized digital asset",
        "quote_economy": "United States",
        "risk_sentiment": "RISK_ON",
        "typical_behavior": (
            "Bitcoin inaweza kusogea pips 3000+ kwa siku moja. "
            "Lot lazima iwe ndogo SANA — 0.001 kwa account ya $500+. "
            "Inafuata Nasdaq kwa karibu — risk-on asset. "
            "Halving events (kila miaka 4) zinabadilisha trend ya mwaka mzima. "
            "Spread inakuwa kubwa sana wakati wa volatility ya juu."
        ),
        "trading_tips": [
            "Lot ndogo SANA — BTC inaweza kusogea haraka sana",
            "Correlation na Nasdaq — angalia USTECHm kwa direction",
            "Halving na ETF news zinabadilisha mwelekeo wa miezi",
            "Spread inakuwa kubwa wakati wa major news — subiri",
        ],
        "is_crypto": True, "difficulty": "ADVANCED", "opportunity_rank": 10,
        "is_synthetic": False, "confidence_min": 0.65,
    },

    "ETHUSDm": {
        "display": "Ethereum / US Dollar (Exness)", "broker": "EXNESS",
        "category": SymbolCategory.CRYPTO, "base": "ETH", "quote": "USD",
        "pip_size": 0.1, "digits": 2, "contract_size": 1.0,
        "pip_value_lot1": 1.0, "min_lot": 0.001, "max_lot": 5.0, "lot_step": 0.001,
        "spread_typical": 5.0, "spread_min": 2.5, "spread_max": 30.0,
        "sl_default_pips": 400, "tp_default_pips": 800,
        "typical_daily_pips": 800, "typical_atr_pips": 80.0,
        "yf_ticker": "ETH-USD",
        "sessions_best": ["NEW_YORK", "NY_LONDON_OVL"],
        "timeframes_best": ["M15", "H1", "H4"],
        "news_sensitive": ["ETH_UPGRADES", "SEC_CRYPTO", "DEFI_NEWS"],
        "corr_usd": -0.32,
        "typical_behavior": "ETH inafuata BTC lakini na beta ya juu zaidi. Ethereum upgrades zinaathiri sana.",
        "is_crypto": True, "difficulty": "ADVANCED", "opportunity_rank": 15,
        "is_synthetic": False, "confidence_min": 0.65,
    },

    "LTCUSDm": {
        "display": "Litecoin / US Dollar (Exness)", "broker": "EXNESS",
        "category": SymbolCategory.CRYPTO, "base": "LTC", "quote": "USD",
        "pip_size": 0.01, "digits": 3, "contract_size": 1.0,
        "pip_value_lot1": 1.0, "min_lot": 0.001, "max_lot": 10.0, "lot_step": 0.001,
        "spread_typical": 3.0, "spread_max": 15.0,
        "sl_default_pips": 300, "tp_default_pips": 600,
        "typical_daily_pips": 500, "typical_atr_pips": 50.0,
        "yf_ticker": "LTC-USD",
        "sessions_best": ["NEW_YORK"],
        "timeframes_best": ["H1", "H4"],
        "typical_behavior": "Litecoin — inafuata BTC. Halving ya LTC pia inaathiri bei.",
        "is_crypto": True, "difficulty": "ADVANCED", "opportunity_rank": 25,
        "is_synthetic": False, "confidence_min": 0.65,
    },

    "XRPUSDm": {
        "display": "Ripple / US Dollar (Exness)", "broker": "EXNESS",
        "category": SymbolCategory.CRYPTO, "base": "XRP", "quote": "USD",
        "pip_size": 0.0001, "digits": 5, "contract_size": 1.0,
        "pip_value_lot1": 1.0, "min_lot": 0.001, "max_lot": 10.0, "lot_step": 0.001,
        "spread_typical": 2.0, "spread_max": 10.0,
        "sl_default_pips": 300, "tp_default_pips": 600,
        "typical_daily_pips": 400, "typical_atr_pips": 40.0,
        "yf_ticker": "XRP-USD",
        "sessions_best": ["NEW_YORK"],
        "timeframes_best": ["H1", "H4"],
        "news_sensitive": ["SEC_RIPPLE_LAWSUIT", "XRP_REGULATIONS", "BANK_ADOPTION"],
        "typical_behavior": "XRP — inategemea sana SEC lawsuit outcomes na bank adoption news.",
        "is_crypto": True, "difficulty": "ADVANCED", "opportunity_rank": 26,
        "is_synthetic": False, "confidence_min": 0.65,
    },

    "BTCUSD": {
        "display": "Bitcoin / US Dollar (Deriv)", "broker": "DERIV",
        "category": SymbolCategory.CRYPTO, "base": "BTC", "quote": "USD",
        "pip_size": 1.0, "digits": 2, "contract_size": 1.0,
        "pip_value_lot1": 1.0, "min_lot": 0.001, "max_lot": 1.0, "lot_step": 0.001,
        "spread_typical": 20.0, "spread_min": 10.0, "spread_max": 100.0,
        "sl_default_pips": 500, "tp_default_pips": 1000,
        "typical_daily_pips": 1500, "typical_atr_pips": 150.0,
        "yf_ticker": "BTC-USD", "deriv_ws": "cryBTCUSD",
        "sessions_best": ["NEW_YORK"],
        "timeframes_best": ["H1", "H4"],
        "typical_behavior": "Sawa na BTCUSDm — Deriv na spread kubwa zaidi kidogo.",
        "is_crypto": True, "difficulty": "ADVANCED", "opportunity_rank": 10,
        "is_synthetic": False, "confidence_min": 0.65,
    },

    "ETHUSD": {
        "display": "Ethereum / US Dollar (Deriv)", "broker": "DERIV",
        "category": SymbolCategory.CRYPTO, "base": "ETH", "quote": "USD",
        "pip_size": 0.1, "digits": 2, "contract_size": 1.0,
        "pip_value_lot1": 1.0, "min_lot": 0.001, "max_lot": 2.0, "lot_step": 0.001,
        "spread_typical": 8.0, "spread_max": 40.0,
        "sl_default_pips": 400, "tp_default_pips": 800,
        "typical_daily_pips": 800, "typical_atr_pips": 80.0,
        "yf_ticker": "ETH-USD", "deriv_ws": "cryETHUSD",
        "sessions_best": ["NEW_YORK"],
        "timeframes_best": ["H1", "H4"],
        "is_crypto": True, "difficulty": "ADVANCED", "opportunity_rank": 15,
        "is_synthetic": False, "confidence_min": 0.65,
    },

    # ══════════════════════════════════════════════════════════════════════════
    # SYNTHETIC INDICES — DERIV PEKE YAKE
    # ══════════════════════════════════════════════════════════════════════════

    "Volatility 10 Index": {
        "display": "Volatility 10 Index (Deriv)", "broker": "DERIV",
        "category": SymbolCategory.SYNTHETIC, "base": "V10", "quote": "USD",
        "pip_size": 0.001, "digits": 4, "contract_size": 1.0,
        "pip_value_lot1": 0.01, "min_lot": 0.001, "max_lot": 500.0, "lot_step": 0.001,
        "spread_typical": 0.5, "spread_min": 0.3, "spread_max": 2.0,
        "sl_default_pips": 200, "tp_default_pips": 400,
        "typical_daily_pips": 1000, "typical_hourly_pips": 80, "typical_atr_pips": 80.0,
        "deriv_ws": "R_10",
        "sessions_best": ["ANY"], "days_best": ["ALL"],
        "timeframes_best": ["M1", "M5", "M15"], "timeframes_htf": ["H1", "H4"],
        "synthetic_profile": {
            "volatility_pct": 10.0, "tick_frequency": "normal",
            "price_type": "continuous", "spike_direction": "BOTH",
            "spike_probability": 0.0, "spike_avg_ticks": 0,
            "spike_size_pips_avg": 0, "best_strategy": "TREND_FOLLOW",
            "avoid_strategy": "COUNTER_TREND",
            "entry_style": "Break of structure, OB, FVG",
            "sl_style": "Below/above OB or swing point",
            "available_247": True, "available_weekend": True,
        },
        "typical_behavior": (
            "V10 — volatility ndogo zaidi kati ya Volatility indices. "
            "Inafaa beginners wa synthetic trading. "
            "Technical analysis (indicators, ICT) inafanya kazi vizuri sana. "
            "Hakuna news impact — AI inategemea technical 100%. "
            "Inasogea 24/7 pamoja na wikendi — fursa ya ziada."
        ),
        "trading_tips": [
            "Beginners wanaweza kuanza na V10 — volatility ndogo zaidi",
            "AMD pattern inafanya kazi vizuri sana",
            "OBs na FVGs ni reliable kwa V10",
            "Lot kubwa zaidi inalipwa kwa kila pip kwa sababu pip_value ndogo",
        ],
        "difficulty": "BEGINNER", "opportunity_rank": 30,
        "is_synthetic": True, "confidence_min": 0.58,
    },

    "Volatility 25 Index": {
        "display": "Volatility 25 Index (Deriv)", "broker": "DERIV",
        "category": SymbolCategory.SYNTHETIC, "base": "V25", "quote": "USD",
        "pip_size": 0.001, "digits": 4, "contract_size": 1.0,
        "pip_value_lot1": 0.01, "min_lot": 0.001, "max_lot": 500.0, "lot_step": 0.001,
        "spread_typical": 0.8, "spread_min": 0.4, "spread_max": 3.0,
        "sl_default_pips": 300, "tp_default_pips": 600,
        "typical_daily_pips": 2000, "typical_hourly_pips": 160, "typical_atr_pips": 160.0,
        "deriv_ws": "R_25",
        "sessions_best": ["ANY"], "days_best": ["ALL"],
        "timeframes_best": ["M1", "M5", "M15"],
        "synthetic_profile": {
            "volatility_pct": 25.0, "price_type": "continuous",
            "best_strategy": "TREND_FOLLOW", "available_247": True,
            "entry_style": "OB, FVG, BOS", "sl_style": "Below/above structure",
        },
        "typical_behavior": "V25 — zaidi ya V10. Nzuri kwa scalping na intraday. ICT inafanya kazi vizuri.",
        "difficulty": "BEGINNER", "opportunity_rank": 31,
        "is_synthetic": True, "confidence_min": 0.58,
    },

    "Volatility 50 Index": {
        "display": "Volatility 50 Index (Deriv)", "broker": "DERIV",
        "category": SymbolCategory.SYNTHETIC, "base": "V50", "quote": "USD",
        "pip_size": 0.001, "digits": 4, "contract_size": 1.0,
        "pip_value_lot1": 0.01, "min_lot": 0.001, "max_lot": 500.0, "lot_step": 0.001,
        "spread_typical": 1.0, "spread_min": 0.5, "spread_max": 5.0,
        "sl_default_pips": 400, "tp_default_pips": 800,
        "typical_daily_pips": 3500, "typical_hourly_pips": 280, "typical_atr_pips": 280.0,
        "deriv_ws": "R_50",
        "sessions_best": ["ANY"], "days_best": ["ALL"],
        "timeframes_best": ["M1", "M5", "M15"],
        "synthetic_profile": {
            "volatility_pct": 50.0, "price_type": "continuous",
            "best_strategy": "TREND_FOLLOW", "available_247": True,
            "entry_style": "BOS, OB confirmation", "sl_style": "ATR × 1.5",
        },
        "typical_behavior": "V50 — katikati. Inafaa scalping na intraday trading. AMD inafanya kazi vizuri.",
        "difficulty": "INTERMEDIATE", "opportunity_rank": 32,
        "is_synthetic": True, "confidence_min": 0.60,
    },

    "Volatility 75 Index": {
        "display": "Volatility 75 Index (Deriv)", "broker": "DERIV",
        "category": SymbolCategory.SYNTHETIC, "base": "V75", "quote": "USD",
        "pip_size": 0.01, "digits": 3, "contract_size": 1.0,
        "pip_value_lot1": 0.1, "min_lot": 0.001, "max_lot": 200.0, "lot_step": 0.001,
        "spread_typical": 1.5, "spread_min": 0.8, "spread_max": 8.0,
        "sl_default_pips": 500, "tp_default_pips": 1000,
        "sl_atr_mult": 1.5, "tp_rr_default": 2.0,
        "trailing_pips": 350, "breakeven_pips": 250,
        "typical_daily_pips": 5000, "typical_hourly_pips": 400, "typical_atr_pips": 400.0,
        "deriv_ws": "R_75",
        "sessions_best": ["ANY"], "days_best": ["ALL"],
        "timeframes_best": ["M1", "M5", "M15"], "timeframes_htf": ["H1", "H4"],
        "synthetic_profile": {
            "volatility_pct": 75.0, "tick_frequency": "normal",
            "price_type": "continuous", "spike_direction": "BOTH",
            "spike_probability": 0.01, "spike_avg_ticks": 100,
            "spike_size_pips_avg": 50, "best_strategy": "TREND_FOLLOW",
            "avoid_strategy": "SCALPING_AGAINST_TREND",
            "entry_style": "AMD + ICT: Asia range, London manipulation, NY distribution",
            "sl_style": "Below/above swing + ATR × 1.5",
            "available_247": True, "available_weekend": True,
        },
        "typical_behavior": (
            "The King of Synthetics — inafuatwa zaidi na wafanyabiashara. "
            "AMD pattern (Accumulation Asia, Manipulation London, Distribution NY) inafanya kazi VIZURI sana. "
            "SL lazima iwe pana — angalau pips 500+. "
            "Lot ndogo SANA — 0.001 kwa account ya $200-500. "
            "Hakuna news — technical analysis na ICT/SMC structures tu. "
            "Inasogea 24/7 pamoja na wikendi — fursa kubwa zaidi."
        ),
        "trading_tips": [
            "AMD pattern: Asia 00:00-07:00 range, London 07:00-12:00 manipulation, NY 12:00+ direction",
            "Lot: 0.001-0.005 kwa account ya $100-500",
            "SL: angalau pips 500+ — inaweza kusogea haraka",
            "OBs na FVGs kwenye M5/M15 zinafanya kazi vizuri sana",
            "Usipigane na mwelekeo wa D1 na H4",
            "Silver Bullet (10:00-11:00 UTC) inafanya kazi vizuri",
        ],
        "difficulty": "ADVANCED", "opportunity_rank": 5,
        "is_synthetic": True, "confidence_min": 0.63,
    },

    "Volatility 100 Index": {
        "display": "Volatility 100 Index (Deriv)", "broker": "DERIV",
        "category": SymbolCategory.SYNTHETIC, "base": "V100", "quote": "USD",
        "pip_size": 0.01, "digits": 3, "contract_size": 1.0,
        "pip_value_lot1": 0.1, "min_lot": 0.001, "max_lot": 100.0, "lot_step": 0.001,
        "spread_typical": 2.0, "spread_min": 1.0, "spread_max": 10.0,
        "sl_default_pips": 600, "tp_default_pips": 1200,
        "typical_daily_pips": 8000, "typical_hourly_pips": 640, "typical_atr_pips": 600.0,
        "deriv_ws": "R_100",
        "sessions_best": ["ANY"], "days_best": ["ALL"],
        "timeframes_best": ["M1", "M5"],
        "synthetic_profile": {
            "volatility_pct": 100.0, "price_type": "continuous",
            "best_strategy": "TREND_FOLLOW", "available_247": True,
            "entry_style": "HTF confirmed OB + FVG", "sl_style": "ATR × 2.0",
        },
        "typical_behavior": "V100 — moves kubwa sana. Wazoefu tu. Lot ndogo mno. ICT works well.",
        "difficulty": "EXPERT", "opportunity_rank": 20,
        "is_synthetic": True, "confidence_min": 0.65,
    },

    "Volatility 150 Index": {
        "display": "Volatility 150 Index (Deriv)", "broker": "DERIV",
        "category": SymbolCategory.SYNTHETIC, "base": "V150", "quote": "USD",
        "pip_size": 0.01, "digits": 3, "contract_size": 1.0,
        "pip_value_lot1": 0.1, "min_lot": 0.001, "max_lot": 100.0, "lot_step": 0.001,
        "spread_typical": 3.0, "spread_max": 15.0,
        "sl_default_pips": 700, "tp_default_pips": 1400,
        "typical_daily_pips": 10000, "typical_atr_pips": 800.0,
        "deriv_ws": "R_150",
        "sessions_best": ["ANY"], "timeframes_best": ["M1", "M5"],
        "synthetic_profile": {"volatility_pct": 150.0, "price_type": "continuous",
                              "best_strategy": "TREND_FOLLOW", "available_247": True},
        "difficulty": "EXPERT", "opportunity_rank": 25,
        "is_synthetic": True, "confidence_min": 0.65,
    },

    "Volatility 250 Index": {
        "display": "Volatility 250 Index (Deriv)", "broker": "DERIV",
        "category": SymbolCategory.SYNTHETIC, "base": "V250", "quote": "USD",
        "pip_size": 0.01, "digits": 3, "contract_size": 1.0,
        "pip_value_lot1": 0.1, "min_lot": 0.001, "max_lot": 50.0, "lot_step": 0.001,
        "spread_typical": 4.0, "spread_max": 20.0,
        "sl_default_pips": 800, "tp_default_pips": 1600,
        "typical_daily_pips": 15000, "typical_atr_pips": 1200.0,
        "deriv_ws": "R_250",
        "sessions_best": ["ANY"], "timeframes_best": ["M1", "M5"],
        "synthetic_profile": {"volatility_pct": 250.0, "price_type": "continuous",
                              "best_strategy": "TREND_FOLLOW", "available_247": True},
        "difficulty": "EXPERT", "opportunity_rank": 30,
        "is_synthetic": True, "confidence_min": 0.68,
    },

    # 1-second Volatility indices
    "Volatility 10 (1s) Index": {
        "display": "Volatility 10 (1s) Index (Deriv)", "broker": "DERIV",
        "category": SymbolCategory.SYNTHETIC, "base": "V10_1S", "quote": "USD",
        "pip_size": 0.001, "digits": 4, "contract_size": 1.0,
        "pip_value_lot1": 0.01, "min_lot": 0.001, "max_lot": 500.0, "lot_step": 0.001,
        "spread_typical": 0.5, "spread_max": 3.0,
        "sl_default_pips": 200, "tp_default_pips": 400,
        "typical_daily_pips": 1200, "typical_atr_pips": 100.0,
        "deriv_ws": "1HZ10V",
        "sessions_best": ["ANY"], "timeframes_best": ["M1", "M5"],
        "synthetic_profile": {"volatility_pct": 10.0, "tick_frequency": "1s",
                              "price_type": "continuous", "best_strategy": "SCALPING",
                              "available_247": True},
        "typical_behavior": "V10 1s — ticks kila sekunde. Scalping bora. Inasogea haraka zaidi ya V10.",
        "difficulty": "INTERMEDIATE", "opportunity_rank": 35,
        "is_synthetic": True, "confidence_min": 0.60,
    },

    "Volatility 25 (1s) Index": {
        "display": "Volatility 25 (1s) Index (Deriv)", "broker": "DERIV",
        "category": SymbolCategory.SYNTHETIC, "base": "V25_1S", "quote": "USD",
        "pip_size": 0.001, "digits": 4, "contract_size": 1.0,
        "pip_value_lot1": 0.01, "min_lot": 0.001, "max_lot": 500.0, "lot_step": 0.001,
        "spread_typical": 0.8, "spread_max": 4.0,
        "sl_default_pips": 300, "tp_default_pips": 600,
        "typical_daily_pips": 2500, "typical_atr_pips": 200.0,
        "deriv_ws": "1HZ25V",
        "sessions_best": ["ANY"], "timeframes_best": ["M1", "M5"],
        "synthetic_profile": {"volatility_pct": 25.0, "tick_frequency": "1s",
                              "best_strategy": "SCALPING", "available_247": True},
        "difficulty": "INTERMEDIATE", "opportunity_rank": 36,
        "is_synthetic": True, "confidence_min": 0.60,
    },

    "Volatility 50 (1s) Index": {
        "display": "Volatility 50 (1s) Index (Deriv)", "broker": "DERIV",
        "category": SymbolCategory.SYNTHETIC, "base": "V50_1S", "quote": "USD",
        "pip_size": 0.001, "digits": 4, "contract_size": 1.0,
        "pip_value_lot1": 0.01, "min_lot": 0.001, "max_lot": 500.0, "lot_step": 0.001,
        "spread_typical": 1.0, "spread_max": 5.0,
        "sl_default_pips": 400, "tp_default_pips": 800,
        "typical_daily_pips": 4500, "typical_atr_pips": 360.0,
        "deriv_ws": "1HZ50V",
        "sessions_best": ["ANY"], "timeframes_best": ["M1", "M5"],
        "synthetic_profile": {"volatility_pct": 50.0, "tick_frequency": "1s",
                              "best_strategy": "TREND_FOLLOW", "available_247": True},
        "difficulty": "ADVANCED", "opportunity_rank": 37,
        "is_synthetic": True, "confidence_min": 0.62,
    },

    "Volatility 75 (1s) Index": {
        "display": "Volatility 75 (1s) Index (Deriv)", "broker": "DERIV",
        "category": SymbolCategory.SYNTHETIC, "base": "V75_1S", "quote": "USD",
        "pip_size": 0.01, "digits": 3, "contract_size": 1.0,
        "pip_value_lot1": 0.1, "min_lot": 0.001, "max_lot": 200.0, "lot_step": 0.001,
        "spread_typical": 1.5, "spread_max": 8.0,
        "sl_default_pips": 500, "tp_default_pips": 1000,
        "typical_daily_pips": 6000, "typical_atr_pips": 480.0,
        "deriv_ws": "1HZ75V",
        "sessions_best": ["ANY"], "timeframes_best": ["M1", "M5"],
        "synthetic_profile": {"volatility_pct": 75.0, "tick_frequency": "1s",
                              "best_strategy": "TREND_FOLLOW", "available_247": True},
        "typical_behavior": "V75 1s — kasi kubwa, ticks kila sekunde. SL pana zaidi kuliko V75 ya kawaida.",
        "difficulty": "ADVANCED", "opportunity_rank": 18,
        "is_synthetic": True, "confidence_min": 0.63,
    },

    "Volatility 100 (1s) Index": {
        "display": "Volatility 100 (1s) Index (Deriv)", "broker": "DERIV",
        "category": SymbolCategory.SYNTHETIC, "base": "V100_1S", "quote": "USD",
        "pip_size": 0.01, "digits": 3, "contract_size": 1.0,
        "pip_value_lot1": 0.1, "min_lot": 0.001, "max_lot": 100.0, "lot_step": 0.001,
        "spread_typical": 2.0, "spread_max": 10.0,
        "sl_default_pips": 600, "tp_default_pips": 1200,
        "typical_daily_pips": 9000, "typical_atr_pips": 720.0,
        "deriv_ws": "1HZ100V",
        "sessions_best": ["ANY"], "timeframes_best": ["M1", "M5"],
        "synthetic_profile": {"volatility_pct": 100.0, "tick_frequency": "1s",
                              "best_strategy": "TREND_FOLLOW", "available_247": True},
        "difficulty": "EXPERT", "opportunity_rank": 22,
        "is_synthetic": True, "confidence_min": 0.65,
    },

    # Crash indices
    "Crash 300 Index": {
        "display": "Crash 300 Index (Deriv)", "broker": "DERIV",
        "category": SymbolCategory.SYNTHETIC, "base": "C300", "quote": "USD",
        "pip_size": 1.0, "digits": 2, "contract_size": 1.0,
        "pip_value_lot1": 0.1, "min_lot": 0.001, "max_lot": 20.0, "lot_step": 0.001,
        "spread_typical": 0.5, "spread_min": 0.3, "spread_max": 3.0,
        "sl_default_pips": 400, "tp_default_pips": 800,
        "typical_daily_pips": 3000, "typical_atr_pips": 250.0,
        "deriv_ws": "CRASH300N",
        "sessions_best": ["ANY"], "days_best": ["ALL"],
        "timeframes_best": ["M1", "M5"],
        "synthetic_profile": {
            "volatility_pct": 75.0, "tick_frequency": "normal",
            "price_type": "spike", "spike_direction": "DOWN",
            "spike_probability": 1/300, "spike_avg_ticks": 300,
            "spike_size_pips_avg": 500, "best_strategy": "SELL_ONLY",
            "avoid_strategy": "BUY_AND_HOLD",
            "entry_style": "Sell after price moves up, near resistance/OB",
            "sl_style": "Above last spike high + buffer",
            "available_247": True, "available_weekend": True,
        },
        "typical_behavior": (
            "Crash 300 — spike ya kushuka (DOWN) inajitokeza kila ticks ~300. "
            "Spike inashuka haraka sana — pips 500+ kwa sekunde 1-2. "
            "Strategy: SELL TU — nunua baada ya spike, funika chini ya spike. "
            "Usifungue BUY kwa muda mrefu — bei inashuka kwa spikes za mara kwa mara."
        ),
        "trading_tips": [
            "SELL TU — usifungue BUY kwa Crash indices",
            "Spike ya kushuka inakuja kila ticks ~300 — subiri na uza",
            "SL juu ya spike ya hivi karibuni na buffer ya pips 50+",
            "TP lazima iwe karibu na support inayofuata",
        ],
        "difficulty": "ADVANCED", "opportunity_rank": 28,
        "is_synthetic": True, "confidence_min": 0.68,
    },

    "Crash 500 Index": {
        "display": "Crash 500 Index (Deriv)", "broker": "DERIV",
        "category": SymbolCategory.SYNTHETIC, "base": "C500", "quote": "USD",
        "pip_size": 1.0, "digits": 2, "contract_size": 1.0,
        "pip_value_lot1": 0.1, "min_lot": 0.001, "max_lot": 20.0, "lot_step": 0.001,
        "spread_typical": 0.5, "spread_min": 0.3, "spread_max": 3.0,
        "sl_default_pips": 500, "tp_default_pips": 1000,
        "typical_daily_pips": 4000, "typical_atr_pips": 350.0,
        "deriv_ws": "CRASH500",
        "sessions_best": ["ANY"], "days_best": ["ALL"],
        "timeframes_best": ["M1", "M5"],
        "synthetic_profile": {
            "volatility_pct": 100.0, "price_type": "spike", "spike_direction": "DOWN",
            "spike_probability": 1/500, "spike_avg_ticks": 500,
            "spike_size_pips_avg": 700, "best_strategy": "SELL_ONLY",
            "entry_style": "SELL near resistance or OB", "sl_style": "Above spike + 50p",
            "available_247": True, "available_weekend": True,
        },
        "typical_behavior": "Crash 500 — spike kila ticks ~500. Spikes kubwa zaidi kuliko Crash 300. SELL TU.",
        "difficulty": "ADVANCED", "opportunity_rank": 23,
        "is_synthetic": True, "confidence_min": 0.68,
    },

    "Crash 1000 Index": {
        "display": "Crash 1000 Index (Deriv)", "broker": "DERIV",
        "category": SymbolCategory.SYNTHETIC, "base": "C1000", "quote": "USD",
        "pip_size": 1.0, "digits": 2, "contract_size": 1.0,
        "pip_value_lot1": 0.1, "min_lot": 0.001, "max_lot": 20.0, "lot_step": 0.001,
        "spread_typical": 0.5, "spread_max": 3.0,
        "sl_default_pips": 600, "tp_default_pips": 1200,
        "typical_daily_pips": 5000, "typical_atr_pips": 450.0,
        "deriv_ws": "CRASH1000",
        "sessions_best": ["ANY"], "timeframes_best": ["M1", "M5"],
        "synthetic_profile": {"volatility_pct": 125.0, "price_type": "spike",
                              "spike_direction": "DOWN", "spike_probability": 1/1000,
                              "spike_avg_ticks": 1000, "spike_size_pips_avg": 1000,
                              "best_strategy": "SELL_ONLY", "available_247": True},
        "typical_behavior": "Crash 1000 — spikes za kushuka kila ticks ~1000. Spikes kubwa zaidi. SELL TU.",
        "difficulty": "ADVANCED", "opportunity_rank": 19,
        "is_synthetic": True, "confidence_min": 0.68,
    },

    # Boom indices
    "Boom 300 Index": {
        "display": "Boom 300 Index (Deriv)", "broker": "DERIV",
        "category": SymbolCategory.SYNTHETIC, "base": "B300", "quote": "USD",
        "pip_size": 1.0, "digits": 2, "contract_size": 1.0,
        "pip_value_lot1": 0.1, "min_lot": 0.001, "max_lot": 20.0, "lot_step": 0.001,
        "spread_typical": 0.5, "spread_min": 0.3, "spread_max": 3.0,
        "sl_default_pips": 400, "tp_default_pips": 800,
        "typical_daily_pips": 3000, "typical_atr_pips": 250.0,
        "deriv_ws": "BOOM300N",
        "sessions_best": ["ANY"], "days_best": ["ALL"],
        "timeframes_best": ["M1", "M5"],
        "synthetic_profile": {
            "volatility_pct": 75.0, "price_type": "spike", "spike_direction": "UP",
            "spike_probability": 1/300, "spike_avg_ticks": 300,
            "spike_size_pips_avg": 500, "best_strategy": "BUY_ONLY",
            "avoid_strategy": "SELL_AND_HOLD",
            "entry_style": "BUY near support or OB, wait for boom spike",
            "sl_style": "Below last spike low + buffer",
            "available_247": True, "available_weekend": True,
        },
        "typical_behavior": (
            "Boom 300 — spike ya kupanda (UP) inajitokeza kila ticks ~300. "
            "Strategy: BUY TU — nunua msongamano chini, funika juu ya spike. "
            "Usifungue SELL kwa muda mrefu — bei inapanda kwa spikes za mara kwa mara."
        ),
        "trading_tips": [
            "BUY TU — usifungue SELL kwa Boom indices",
            "Spike ya kupanda inakuja kila ticks ~300 — subiri na nunua",
            "SL chini ya spike ya hivi karibuni na buffer ya pips 50+",
        ],
        "difficulty": "ADVANCED", "opportunity_rank": 28,
        "is_synthetic": True, "confidence_min": 0.68,
    },

    "Boom 500 Index": {
        "display": "Boom 500 Index (Deriv)", "broker": "DERIV",
        "category": SymbolCategory.SYNTHETIC, "base": "B500", "quote": "USD",
        "pip_size": 1.0, "digits": 2, "contract_size": 1.0,
        "pip_value_lot1": 0.1, "min_lot": 0.001, "max_lot": 20.0, "lot_step": 0.001,
        "spread_typical": 0.5, "spread_max": 3.0,
        "sl_default_pips": 500, "tp_default_pips": 1000,
        "typical_daily_pips": 4000, "typical_atr_pips": 350.0,
        "deriv_ws": "BOOM500",
        "sessions_best": ["ANY"], "timeframes_best": ["M1", "M5"],
        "synthetic_profile": {"volatility_pct": 100.0, "price_type": "spike",
                              "spike_direction": "UP", "spike_probability": 1/500,
                              "spike_avg_ticks": 500, "spike_size_pips_avg": 700,
                              "best_strategy": "BUY_ONLY", "available_247": True},
        "difficulty": "ADVANCED", "opportunity_rank": 23,
        "is_synthetic": True, "confidence_min": 0.68,
    },

    "Boom 1000 Index": {
        "display": "Boom 1000 Index (Deriv)", "broker": "DERIV",
        "category": SymbolCategory.SYNTHETIC, "base": "B1000", "quote": "USD",
        "pip_size": 1.0, "digits": 2, "contract_size": 1.0,
        "pip_value_lot1": 0.1, "min_lot": 0.001, "max_lot": 20.0, "lot_step": 0.001,
        "spread_typical": 0.5, "spread_max": 3.0,
        "sl_default_pips": 600, "tp_default_pips": 1200,
        "typical_daily_pips": 5000, "typical_atr_pips": 450.0,
        "deriv_ws": "BOOM1000",
        "sessions_best": ["ANY"], "timeframes_best": ["M1", "M5"],
        "synthetic_profile": {"volatility_pct": 125.0, "price_type": "spike",
                              "spike_direction": "UP", "spike_probability": 1/1000,
                              "spike_avg_ticks": 1000, "spike_size_pips_avg": 1000,
                              "best_strategy": "BUY_ONLY", "available_247": True},
        "difficulty": "ADVANCED", "opportunity_rank": 19,
        "is_synthetic": True, "confidence_min": 0.68,
    },

    # Range Break indices
    "Range Break 100 Index": {
        "display": "Range Break 100 Index (Deriv)", "broker": "DERIV",
        "category": SymbolCategory.SYNTHETIC, "base": "RB100", "quote": "USD",
        "pip_size": 1.0, "digits": 2, "contract_size": 1.0,
        "pip_value_lot1": 0.1, "min_lot": 0.001, "max_lot": 50.0, "lot_step": 0.001,
        "spread_typical": 1.0, "spread_max": 5.0,
        "sl_default_pips": 400, "tp_default_pips": 800,
        "typical_daily_pips": 3000, "typical_atr_pips": 250.0,
        "deriv_ws": "RBREAKEVEN100N",
        "sessions_best": ["ANY"], "timeframes_best": ["M5", "M15"],
        "synthetic_profile": {
            "volatility_pct": 60.0, "price_type": "range_break",
            "spike_direction": "BOTH", "spike_probability": 0.01,
            "spike_avg_ticks": 100, "spike_size_pips_avg": 200,
            "best_strategy": "BREAKOUT",
            "entry_style": "Buy/Sell breakout of range",
            "sl_style": "Inside range + buffer",
            "available_247": True, "available_weekend": True,
        },
        "typical_behavior": (
            "Range Break 100 — inakaa ndani ya range ya tight kisha inasogea HARAKA sana. "
            "Strategy: subiri breakout ya range, uingie na momentum. "
            "Range ya kawaida ni tight — breakout inaweza kuwa kubwa sana."
        ),
        "difficulty": "ADVANCED", "opportunity_rank": 28,
        "is_synthetic": True, "confidence_min": 0.65,
    },

    "Range Break 200 Index": {
        "display": "Range Break 200 Index (Deriv)", "broker": "DERIV",
        "category": SymbolCategory.SYNTHETIC, "base": "RB200", "quote": "USD",
        "pip_size": 1.0, "digits": 2, "contract_size": 1.0,
        "pip_value_lot1": 0.1, "min_lot": 0.001, "max_lot": 50.0, "lot_step": 0.001,
        "spread_typical": 1.5, "spread_max": 8.0,
        "sl_default_pips": 500, "tp_default_pips": 1000,
        "typical_daily_pips": 4000, "typical_atr_pips": 320.0,
        "deriv_ws": "RBREAKEVEN200N",
        "sessions_best": ["ANY"], "timeframes_best": ["M5", "M15"],
        "synthetic_profile": {"volatility_pct": 80.0, "price_type": "range_break",
                              "spike_direction": "BOTH", "best_strategy": "BREAKOUT",
                              "available_247": True},
        "difficulty": "ADVANCED", "opportunity_rank": 29,
        "is_synthetic": True, "confidence_min": 0.65,
    },

    # Step Index
    "Step Index": {
        "display": "Step Index (Deriv)", "broker": "DERIV",
        "category": SymbolCategory.SYNTHETIC, "base": "STEP", "quote": "USD",
        "pip_size": 0.1, "digits": 2, "contract_size": 1.0,
        "pip_value_lot1": 0.1, "min_lot": 0.001, "max_lot": 200.0, "lot_step": 0.001,
        "spread_typical": 0.1, "spread_min": 0.05, "spread_max": 0.5,
        "sl_default_pips": 100, "tp_default_pips": 200,
        "typical_daily_pips": 500, "typical_hourly_pips": 40, "typical_atr_pips": 40.0,
        "deriv_ws": "STPIDX",
        "sessions_best": ["ANY"], "days_best": ["ALL"],
        "timeframes_best": ["M1", "M5"],
        "synthetic_profile": {
            "volatility_pct": 5.0, "tick_frequency": "normal",
            "price_type": "step", "spike_direction": "BOTH",
            "spike_probability": 0.5, "spike_avg_ticks": 2,
            "spike_size_pips_avg": 1, "best_strategy": "MEAN_REVERT_OR_TREND",
            "entry_style": "Enter after step confirms direction",
            "sl_style": "Fixed pips or structure",
            "available_247": True, "available_weekend": True,
        },
        "typical_behavior": (
            "Step Index — spread NDOGO KABISA (0.1 pips). Nzuri sana kwa scalping. "
            "Bei inasogea kwa hatua za fixed (0.1 pips juu au chini) kwa random. "
            "Inaweza kutengeneza trends ndefu au mean-reversion. "
            "Lot kubwa zaidi inalipwa vizuri kwa sababu pip_value ni ndogo."
        ),
        "trading_tips": [
            "Spread ndogo KABISA — 0.1 pips tu — nzuri kwa scalping",
            "Inasogea kwa hatua ndogo za 0.1 pips",
            "Lot kubwa (0.1-1.0) inaweza kutumika kwa sababu pip_value ndogo",
        ],
        "difficulty": "BEGINNER", "opportunity_rank": 6,
        "is_synthetic": True, "confidence_min": 0.58,
    },

    # Jump indices
    "Jump 10 Index": {
        "display": "Jump 10 Index (Deriv)", "broker": "DERIV",
        "category": SymbolCategory.SYNTHETIC, "base": "J10", "quote": "USD",
        "pip_size": 1.0, "digits": 2, "contract_size": 1.0,
        "pip_value_lot1": 0.1, "min_lot": 0.001, "max_lot": 100.0, "lot_step": 0.001,
        "spread_typical": 0.5, "spread_max": 3.0,
        "sl_default_pips": 300, "tp_default_pips": 600,
        "typical_daily_pips": 2000, "typical_atr_pips": 160.0,
        "deriv_ws": "JD10",
        "sessions_best": ["ANY"], "timeframes_best": ["M1", "M5"],
        "synthetic_profile": {
            "volatility_pct": 10.0, "price_type": "jump",
            "spike_direction": "BOTH", "spike_probability": 1/5,
            "spike_avg_ticks": 5, "spike_size_pips_avg": 100,
            "best_strategy": "JUMP_FADE",
            "entry_style": "Enter opposite direction after jump",
            "sl_style": "Beyond jump extent",
            "available_247": True,
        },
        "typical_behavior": (
            "Jump 10 — spikes zinajitokeza kila dakika ~1. "
            "Strategy: JUMP FADE — nunua baada ya spike ya kushuka, uza baada ya spike ya kupanda. "
            "Inafanya kazi vizuri kwenye M1 na M5."
        ),
        "difficulty": "INTERMEDIATE", "opportunity_rank": 40,
        "is_synthetic": True, "confidence_min": 0.62,
    },

    "Jump 25 Index": {
        "display": "Jump 25 Index (Deriv)", "broker": "DERIV",
        "category": SymbolCategory.SYNTHETIC, "base": "J25", "quote": "USD",
        "pip_size": 1.0, "digits": 2, "contract_size": 1.0,
        "pip_value_lot1": 0.1, "min_lot": 0.001, "max_lot": 100.0, "lot_step": 0.001,
        "spread_typical": 0.5, "spread_max": 3.0,
        "sl_default_pips": 400, "tp_default_pips": 800,
        "typical_daily_pips": 3000, "typical_atr_pips": 240.0,
        "deriv_ws": "JD25",
        "sessions_best": ["ANY"], "timeframes_best": ["M1", "M5"],
        "synthetic_profile": {"volatility_pct": 25.0, "price_type": "jump",
                              "spike_direction": "BOTH", "best_strategy": "JUMP_FADE",
                              "available_247": True},
        "difficulty": "INTERMEDIATE", "opportunity_rank": 41,
        "is_synthetic": True, "confidence_min": 0.63,
    },

    "Jump 50 Index": {
        "display": "Jump 50 Index (Deriv)", "broker": "DERIV",
        "category": SymbolCategory.SYNTHETIC, "base": "J50", "quote": "USD",
        "pip_size": 1.0, "digits": 2, "contract_size": 1.0,
        "pip_value_lot1": 0.1, "min_lot": 0.001, "max_lot": 100.0, "lot_step": 0.001,
        "spread_typical": 0.5, "spread_max": 3.0,
        "sl_default_pips": 500, "tp_default_pips": 1000,
        "typical_daily_pips": 4000, "typical_atr_pips": 320.0,
        "deriv_ws": "JD50",
        "sessions_best": ["ANY"], "timeframes_best": ["M1", "M5"],
        "synthetic_profile": {"volatility_pct": 50.0, "price_type": "jump",
                              "spike_direction": "BOTH", "best_strategy": "JUMP_FADE",
                              "available_247": True},
        "difficulty": "ADVANCED", "opportunity_rank": 42,
        "is_synthetic": True, "confidence_min": 0.65,
    },

    "Jump 75 Index": {
        "display": "Jump 75 Index (Deriv)", "broker": "DERIV",
        "category": SymbolCategory.SYNTHETIC, "base": "J75", "quote": "USD",
        "pip_size": 1.0, "digits": 2, "contract_size": 1.0,
        "pip_value_lot1": 0.1, "min_lot": 0.001, "max_lot": 50.0, "lot_step": 0.001,
        "spread_typical": 0.8, "spread_max": 4.0,
        "sl_default_pips": 600, "tp_default_pips": 1200,
        "typical_daily_pips": 5000, "typical_atr_pips": 400.0,
        "deriv_ws": "JD75",
        "sessions_best": ["ANY"], "timeframes_best": ["M1", "M5"],
        "synthetic_profile": {"volatility_pct": 75.0, "price_type": "jump",
                              "spike_direction": "BOTH", "best_strategy": "JUMP_FADE",
                              "available_247": True},
        "difficulty": "ADVANCED", "opportunity_rank": 43,
        "is_synthetic": True, "confidence_min": 0.65,
    },

    "Jump 100 Index": {
        "display": "Jump 100 Index (Deriv)", "broker": "DERIV",
        "category": SymbolCategory.SYNTHETIC, "base": "J100", "quote": "USD",
        "pip_size": 1.0, "digits": 2, "contract_size": 1.0,
        "pip_value_lot1": 0.1, "min_lot": 0.001, "max_lot": 50.0, "lot_step": 0.001,
        "spread_typical": 1.0, "spread_max": 5.0,
        "sl_default_pips": 700, "tp_default_pips": 1400,
        "typical_daily_pips": 6000, "typical_atr_pips": 480.0,
        "deriv_ws": "JD100",
        "sessions_best": ["ANY"], "timeframes_best": ["M1", "M5"],
        "synthetic_profile": {"volatility_pct": 100.0, "price_type": "jump",
                              "spike_direction": "BOTH", "best_strategy": "JUMP_FADE",
                              "available_247": True},
        "difficulty": "EXPERT", "opportunity_rank": 44,
        "is_synthetic": True, "confidence_min": 0.68,
    },

    # DEX indices
    "DEX 600 UP Index": {
        "display": "DEX 600 UP Index (Deriv)", "broker": "DERIV",
        "category": SymbolCategory.SYNTHETIC, "base": "DEX600U", "quote": "USD",
        "pip_size": 0.01, "digits": 3, "contract_size": 1.0,
        "pip_value_lot1": 0.1, "min_lot": 0.001, "max_lot": 100.0, "lot_step": 0.001,
        "spread_typical": 0.5, "spread_max": 3.0,
        "sl_default_pips": 300, "tp_default_pips": 600,
        "typical_daily_pips": 2000, "typical_atr_pips": 160.0,
        "deriv_ws": "DEX600UP",
        "sessions_best": ["ANY"], "timeframes_best": ["M5", "M15"],
        "synthetic_profile": {"volatility_pct": 60.0, "price_type": "continuous",
                              "best_strategy": "TREND_FOLLOW", "available_247": True},
        "difficulty": "ADVANCED", "opportunity_rank": 45,
        "is_synthetic": True, "confidence_min": 0.65,
    },

    "DEX 600 DOWN Index": {
        "display": "DEX 600 DOWN Index (Deriv)", "broker": "DERIV",
        "category": SymbolCategory.SYNTHETIC, "base": "DEX600D", "quote": "USD",
        "pip_size": 0.01, "digits": 3, "contract_size": 1.0,
        "pip_value_lot1": 0.1, "min_lot": 0.001, "max_lot": 100.0, "lot_step": 0.001,
        "spread_typical": 0.5, "spread_max": 3.0,
        "sl_default_pips": 300, "tp_default_pips": 600,
        "typical_daily_pips": 2000, "typical_atr_pips": 160.0,
        "deriv_ws": "DEX600DN",
        "sessions_best": ["ANY"], "timeframes_best": ["M5", "M15"],
        "synthetic_profile": {"volatility_pct": 60.0, "price_type": "continuous",
                              "best_strategy": "TREND_FOLLOW", "available_247": True},
        "difficulty": "ADVANCED", "opportunity_rank": 46,
        "is_synthetic": True, "confidence_min": 0.65,
    },

    "DEX 900 UP Index": {
        "display": "DEX 900 UP Index (Deriv)", "broker": "DERIV",
        "category": SymbolCategory.SYNTHETIC, "base": "DEX900U", "quote": "USD",
        "pip_size": 0.01, "digits": 3, "contract_size": 1.0,
        "pip_value_lot1": 0.1, "min_lot": 0.001, "max_lot": 50.0, "lot_step": 0.001,
        "spread_typical": 0.5, "spread_max": 3.0,
        "sl_default_pips": 400, "tp_default_pips": 800,
        "typical_daily_pips": 3000, "typical_atr_pips": 240.0,
        "deriv_ws": "DEX900UP",
        "sessions_best": ["ANY"], "timeframes_best": ["M5", "M15"],
        "synthetic_profile": {"volatility_pct": 90.0, "price_type": "continuous",
                              "best_strategy": "TREND_FOLLOW", "available_247": True},
        "difficulty": "ADVANCED", "opportunity_rank": 47,
        "is_synthetic": True, "confidence_min": 0.65,
    },

    "DEX 900 DOWN Index": {
        "display": "DEX 900 DOWN Index (Deriv)", "broker": "DERIV",
        "category": SymbolCategory.SYNTHETIC, "base": "DEX900D", "quote": "USD",
        "pip_size": 0.01, "digits": 3, "contract_size": 1.0,
        "pip_value_lot1": 0.1, "min_lot": 0.001, "max_lot": 50.0, "lot_step": 0.001,
        "spread_typical": 0.5, "spread_max": 3.0,
        "sl_default_pips": 400, "tp_default_pips": 800,
        "typical_daily_pips": 3000, "typical_atr_pips": 240.0,
        "deriv_ws": "DEX900DN",
        "sessions_best": ["ANY"], "timeframes_best": ["M5", "M15"],
        "synthetic_profile": {"volatility_pct": 90.0, "price_type": "continuous",
                              "best_strategy": "TREND_FOLLOW", "available_247": True},
        "difficulty": "ADVANCED", "opportunity_rank": 48,
        "is_synthetic": True, "confidence_min": 0.65,
    },
}

# Quick access lists
_EXNESS_SYMS  = [s for s,d in SYMBOL_MASTER.items() if d.get("broker") == "EXNESS"]
_DERIV_SYMS   = [s for s,d in SYMBOL_MASTER.items() if d.get("broker") == "DERIV"]
_SYNTH_SYMS   = [s for s,d in SYMBOL_MASTER.items() if d.get("is_synthetic")]
_CRASH_SYMS   = [s for s in _SYNTH_SYMS if "Crash" in s]
_BOOM_SYMS    = [s for s in _SYNTH_SYMS if "Boom" in s]
_VOL_SYMS     = [s for s in _SYNTH_SYMS if "Volatility" in s]
_JUMP_SYMS    = [s for s in _SYNTH_SYMS if "Jump" in s]
_CRYPTO_SYMS  = [s for s,d in SYMBOL_MASTER.items() if d.get("is_crypto")]
_INDEX_SYMS   = [s for s,d in SYMBOL_MASTER.items() if d.get("is_index")]
_ENERGY_SYMS  = [s for s,d in SYMBOL_MASTER.items() if d.get("is_energy")]
_METAL_SYMS   = [s for s,d in SYMBOL_MASTER.items()
                 if d.get("is_commodity") and not d.get("is_energy")]
_JPY_SYMS     = [s for s,d in SYMBOL_MASTER.items() if d.get("is_jpy")]
_FOREX_MAJORS = [s for s,d in SYMBOL_MASTER.items()
                 if d.get("category") == SymbolCategory.FOREX_MAJOR]
_FOREX_MINORS = [s for s,d in SYMBOL_MASTER.items()
                 if d.get("category") == SymbolCategory.FOREX_MINOR]
_FOREX_EXOTICS= [s for s,d in SYMBOL_MASTER.items()
                 if d.get("category") == SymbolCategory.FOREX_EXOTIC]

logger.info("SYMBOL_MASTER: %d symbols (%d Exness, %d Deriv, %d Synthetic)",
            len(SYMBOL_MASTER), len(_EXNESS_SYMS), len(_DERIV_SYMS), len(_SYNTH_SYMS))
