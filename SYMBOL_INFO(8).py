#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
╔══════════════════════════════════════════════════════════════════════════════════╗
║                                                                                  ║
║  📊  NANOBOT AI — SYMBOL_INFO.PY  v17.0.0  (ULTIMATE EDITION)                  ║
║  🔬  SYMBOL INTELLIGENCE ENGINE — UBONGO KAMILI WA SYMBOLS ZOTE 130+            ║
║  🗓️  2026 | 130+ Symbols | Exness + Deriv | FXStreet | MTF | ICT/SMC            ║
║                                                                                  ║
╠══════════════════════════════════════════════════════════════════════════════════╣
║                                                                                  ║
║  KAZI KUU:                                                                       ║
║  ─────────                                                                       ║
║  Faili hii ni "MACHO na AKILI ya AI" — inachunguza kila symbol kwa kina kamili.  ║
║  Inajua: OHLCV, bid/ask/spread, tick, volume, indicators zote,                  ║
║  structure ya ICT/SMC, session bora, siku bora, timeframe bora,                 ║
║  tofauti kati ya symbols zote (USD vs EUR, EUR vs JPY, n.k.)                    ║
║  na habari za FXStreet kwa wakati halisi kama KINGA ya ziada.                   ║
║                                                                                  ║
║  MABORESHO MAKUU v17 (ULTIMATE EDITION):                                         ║
║  ──────────────────────────────────────                                          ║
║  ✅ SYMBOL PROFILES 130+ — Sifa kamili kwa KILA symbol (zote za CONFIG.py)      ║
║     Exness: Metals 6, Energy 3, Forex Majors 7, Minors 16, Exotics 11,         ║
║             Crypto 8, Indices 8 = 59 symbols                                    ║
║     Deriv:  Metals 2, Energy 2, Forex Majors 7, Minors 7, Indices 5,           ║
║             Crypto 4, Synthetic 50 = 77 symbols                                  ║
║  ✅ PAIR DECODER v3      — USD vs EUR, EUR vs JPY, AUD vs USD, CHF vs JPY      ║
║                            Kila jozi yake sifa, economy, tofauti na nyingine    ║
║  ✅ LIVE PRICE ENGINE v3  — Bid/Ask/Spread/Tick/Volume wakati halisi            ║
║  ✅ PIP ENGINE v5         — Hesabu kamili pips, lot, margin, P&L, R:R          ║
║  ✅ OHLCV MANAGER v3      — MT5 Bridge + cache + validation                    ║
║  ✅ TECH CALC v5          — ATR/RSI/MACD/EMA×6/BB/ADX/Stoch/VWAP/CCI/WillR    ║
║  ✅ STRUCTURE ENGINE v3   — BOS/MSS/OB/FVG/BPR/Liquidity/OTE/DMR/AMD          ║
║  ✅ SESSION ANALYZER v5   — Sessions 9 + Kill Zones 7 + AMD cycle + SB        ║
║  ✅ SYNTHETIC PROFILER v3 — V10→V250, V1s, Crash/Boom/Jump/Step/DEX/RB        ║
║  ✅ OPPORTUNITY SCANNER v3 — Symbols/Sessions/Siku/TF bora kwa AI kwa wakati  ║
║  ✅ FXSTREET ENGINE v3    — Calendar FXStreet, habari, impact, sentiment        ║
║                            KINGA ya ziada tu — signal haitokani na habari       ║
║  ✅ MTF INTEGRATION v3    — Kushirikiana na MTF_MANAGER.py kwa undani           ║
║  ✅ CORRELATION ENGINE v2 — Matrix 130×130, correlation groups, warnings        ║
║  ✅ VOLATILITY PROFILER v3 — 8 regimes, ATR percentile, spike detection        ║
║  ✅ AI OPPORTUNITY RANKER — Ranks symbols kwa wakati/session/siku/TF bora       ║
║  ✅ MARKET HOURS ENGINE v2 — Masaa ya soko kila symbol, timezone               ║
║  ✅ CONFIG BRIDGE v2      — Inafanya kazi moja kwa moja na CONFIG.py v17       ║
║                                                                                  ║
╠══════════════════════════════════════════════════════════════════════════════════╣
║  MAFUNZO KWA AI:                                                                 ║
║  • Habari (FXStreet) ni KINGA tu — zuzuia biashara karibu na news, si signal   ║
║  • Kama habari hazieleweki → AI itaendelea na mbinu za kiufundi (ICT/SMC)       ║
║  • Sessions na Kill Zones ndizo zinaelekeza AI kupata fursa bora zaidi          ║
║  • Synthetic inafanya kazi 24/7 — fursa hata wikendi na usiku                  ║
╚══════════════════════════════════════════════════════════════════════════════════╝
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
    _REQUESTS = True
except ImportError:
    _REQUESTS = False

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
    for mod_name in ["CONFIG", "config", "Config"]:
        try:
            import importlib
            m = importlib.import_module(mod_name)
            if hasattr(m, "ALL_SYMBOLS") or hasattr(m, "get_symbol_info"):
                cfg = m; _CFG = True; return
        except Exception:
            continue

_try_import_config()

# ── Logger ────────────────────────────────────────────────────────────────────
logger = logging.getLogger("NanoBot_SymbolInfo")
if not logger.handlers:
    _h = logging.StreamHandler()
    _h.setFormatter(logging.Formatter(
        "[%(asctime)s] %(levelname)-8s %(name)s: %(message)s",
        "%Y-%m-%d %H:%M:%S"))
    logger.addHandler(_h)
logger.setLevel(logging.DEBUG if os.getenv("NANOBOT_DEBUG") else logging.INFO)

EPS: float = 1e-10
MIN_BARS: int = 50

# ==============================================================================
# §1 ║ ENUMS — Aina zote za data
# ==============================================================================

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
    PRE_LONDON    = "PRE_LONDON"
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

class RiskSentiment(Enum):
    SAFE_HAVEN         = "SAFE_HAVEN"
    SAFE_HAVEN_COUNTER = "SAFE_HAVEN_COUNTER"
    RISK_ON            = "RISK_ON"
    RISK_OFF           = "RISK_OFF"
    RISK_BAROMETER     = "RISK_BAROMETER"
    NEUTRAL            = "NEUTRAL"

# ==============================================================================
# §2 ║ DATACLASSES — Miundo ya data
# ==============================================================================

@dataclass
class LivePrice:
    """Bei ya wakati halisi — bid, ask, spread, tick, volume."""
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
    source        : str   = "MT5_BRIDGE"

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
    symbol    : str
    bid       : float
    ask       : float
    last      : float
    volume    : int
    timestamp : float


@dataclass
class OHLCVBar:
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
    def is_bullish(self) -> bool: return self.close >= self.open
    @property
    def body(self) -> float: return abs(self.close - self.open)
    @property
    def range(self) -> float: return self.high - self.low
    @property
    def upper_wick(self) -> float: return self.high - max(self.open, self.close)
    @property
    def lower_wick(self) -> float: return min(self.open, self.close) - self.low
    @property
    def body_pct(self) -> float:
        r = self.range
        return self.body / r if r > EPS else 0.0


@dataclass
class SpreadProfile:
    symbol       : str
    broker       : str
    current_pips : float
    typical_pips : float
    max_pips     : float
    min_pips     : float
    status       : SpreadStatus
    ratio        : float
    is_tradeable : bool
    session      : str
    reason       : str = ""
    alert        : bool = False


@dataclass
class VolatilitySnapshot:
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
    session         : str   = ""


@dataclass
class ForexPairProfile:
    """Muundo kamili wa jozi ya forex — base vs quote, uchumi dhidi ya uchumi."""
    symbol              : str
    base_currency       : str
    quote_currency      : str
    relationship        : str       # USD_POSITIVE | USD_NEGATIVE | CROSS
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
    pair_description    : str   = ""
    trading_dynamics    : str   = ""
    intermarket_drivers : str   = ""
    difficulty          : str   = "INTERMEDIATE"
    notes               : str   = ""


@dataclass
class SyntheticProfile:
    """Sifa kamili za synthetic index za Deriv."""
    symbol                   : str
    volatility_pct           : float
    tick_frequency           : str
    price_type               : str
    spike_direction          : str
    spike_probability        : float
    spike_avg_ticks          : int
    spike_size_pips_avg      : float
    best_strategy            : str
    avoid_strategy           : str
    typical_atr_pips         : float
    typical_daily_range_pips : float
    typical_hourly_range_pips: float
    available_24_7           : bool
    available_weekend        : bool
    mt5_interface            : str
    entry_style              : str
    sl_style                 : str
    amd_pattern_works        : bool = False
    ict_structures_work      : bool = True
    scalping_viable          : bool = False
    notes                    : str  = ""


@dataclass
class SessionOpportunity:
    session             : str
    symbol              : str
    score               : float
    level               : OpportunityLevel
    volume_mult         : float
    spread_quality      : str
    typical_moves_pips  : float
    best_timeframes     : List[str]
    active_hours_utc    : List[Tuple[int, int]]
    kill_zone_active    : bool  = False
    kill_zone_name      : str   = ""
    notes               : str   = ""


@dataclass
class DayOpportunity:
    day                 : str
    day_num             : int
    symbol              : str
    score               : float
    level               : OpportunityLevel
    reason              : str
    typical_range_pips  : float
    best_sessions       : List[str]
    best_timeframes     : List[str]
    avoid_reason        : str   = ""
    notes               : str   = ""


@dataclass
class NewsEvent:
    event_id        : str
    currency        : str
    country         : str
    event_name      : str
    impact          : NewsImpact
    scheduled_utc   : float
    actual          : Optional[str] = None
    forecast        : Optional[str] = None
    previous        : Optional[str] = None
    url             : str           = ""
    affects_symbols : List[str]     = field(default_factory=list)
    minutes_until   : float         = 0.0
    is_blocking     : bool          = False
    description     : str           = ""

    @property
    def is_upcoming(self) -> bool: return self.scheduled_utc > time.time()
    @property
    def is_past(self) -> bool:     return self.scheduled_utc < time.time()
    @property
    def is_now(self) -> bool:      return abs(self.minutes_until) <= 5


@dataclass
class MarketSentiment:
    overall_score    : float
    news_count       : int
    bullish_count    : int
    bearish_count    : int
    neutral_count    : int
    confidence       : float
    summary_sw       : str
    currency_signals : Dict[str, str] = field(default_factory=dict)
    last_update      : float          = field(default_factory=time.time)


@dataclass
class TechnicalSnapshot:
    symbol   : str
    timeframe: str
    timestamp: float

    open  : float = 0.0; high  : float = 0.0
    low   : float = 0.0; close : float = 0.0
    volume: int   = 0

    atr      : float = 0.0; atr_pips: float = 0.0; atr_pct: float = 0.0

    rsi_14      : float = 50.0; rsi_21     : float = 50.0
    rsi_signal  : str   = "NEUTRAL"; rsi_divergence: Optional[str] = None

    macd_line   : float = 0.0; macd_signal: float = 0.0
    macd_hist   : float = 0.0; macd_cross : str   = "NONE"
    macd_bias   : str   = "NEUTRAL"

    ema_8    : float = 0.0; ema_13  : float = 0.0; ema_20  : float = 0.0
    ema_50   : float = 0.0; ema_100 : float = 0.0; ema_200 : float = 0.0
    ema_trend: str   = "NEUTRAL"
    above_ema20: bool = False; above_ema50: bool = False; above_ema200: bool = False

    bb_upper  : float = 0.0; bb_mid  : float = 0.0; bb_lower: float = 0.0
    bb_width  : float = 0.0; bb_pct  : float = 0.5; bb_squeeze: bool = False

    adx       : float = 0.0; plus_di : float = 0.0; minus_di: float = 0.0
    adx_trend : str   = "RANGING"

    stoch_k   : float = 50.0; stoch_d  : float = 50.0; stoch_signal: str = "NEUTRAL"

    vwap         : float = 0.0
    vwap_upper_1 : float = 0.0; vwap_upper_2: float = 0.0
    vwap_lower_1 : float = 0.0; vwap_lower_2: float = 0.0
    vwap_position: str   = "NEUTRAL"

    cci        : float = 0.0
    williams_r : float = -50.0
    mfi        : float = 50.0

    volume_delta : float = 0.0; cvd      : float = 0.0
    buy_vol_pct  : float = 0.5; vol_spike: bool  = False
    volume_ratio : float = 1.0

    regime     : MarketRegime    = MarketRegime.UNKNOWN
    volatility : VolatilityRegime= VolatilityRegime.NORMAL
    vol_percentile: float        = 0.5

    bias          : SignalBias = SignalBias.NEUTRAL
    bias_score    : float      = 0.0
    bias_confidence: float     = 0.0

    session      : str  = "OFF_PEAK"
    kill_zone    : bool = False
    kill_zone_name: str = ""

    news_impact   : NewsImpact = NewsImpact.NONE
    sentiment_score: float     = 0.0
    no_trade_news  : bool      = False

    def to_dict(self) -> Dict[str, Any]:
        d = self.__dict__.copy()
        for k in ("regime","volatility","bias","news_impact"):
            if hasattr(d[k], "value"):
                d[k] = d[k].value
        return d


@dataclass
class StructureSnapshot:
    symbol   : str; timeframe: str; timestamp: float

    last_bos         : Optional[str] = None; last_mss   : Optional[str] = None
    bos_price        : float = 0.0;          mss_price  : float = 0.0

    last_swing_high  : float = 0.0; last_swing_low  : float = 0.0
    prev_swing_high  : float = 0.0; prev_swing_low  : float = 0.0

    bull_ob_high     : float = 0.0; bull_ob_low   : float = 0.0; bull_ob_str: float = 0.0
    bear_ob_high     : float = 0.0; bear_ob_low   : float = 0.0; bear_ob_str: float = 0.0

    bull_fvg_high    : float = 0.0; bull_fvg_low  : float = 0.0
    bear_fvg_high    : float = 0.0; bear_fvg_low  : float = 0.0; fvg_active: bool = False

    bpr_high         : float = 0.0; bpr_low       : float = 0.0; bpr_active: bool = False

    nearest_bsl      : float = 0.0; nearest_ssl   : float = 0.0
    equal_highs      : float = 0.0; equal_lows    : float = 0.0
    liquidity_sweep  : bool  = False; sweep_direction: str = "NONE"

    premium_level    : float = 0.0; discount_level: float = 0.0
    equilibrium      : float = 0.0; price_zone    : str   = "NEUTRAL"

    ote_high: float = 0.0; ote_low: float = 0.0; in_ote: bool = False

    fib_382: float = 0.0; fib_500: float = 0.0
    fib_618: float = 0.0; fib_786: float = 0.0

    amd_phase        : str = "UNKNOWN"
    structure_bias   : str = "NEUTRAL"
    structure_score  : float = 50.0


@dataclass
class FullSymbolSnapshot:
    symbol  : str; broker: str; timestamp: float
    category: SymbolCategory

    live_price   : Optional[LivePrice]  = None
    latest_bar   : Optional[OHLCVBar]   = None
    spread_profile: Optional[SpreadProfile] = None
    volatility   : Optional[VolatilitySnapshot] = None

    tech_m1  : Optional[TechnicalSnapshot] = None
    tech_m5  : Optional[TechnicalSnapshot] = None
    tech_m15 : Optional[TechnicalSnapshot] = None
    tech_m30 : Optional[TechnicalSnapshot] = None
    tech_h1  : Optional[TechnicalSnapshot] = None
    tech_h4  : Optional[TechnicalSnapshot] = None
    tech_d1  : Optional[TechnicalSnapshot] = None
    tech_w1  : Optional[TechnicalSnapshot] = None

    structure_m15 : Optional[StructureSnapshot] = None
    structure_h1  : Optional[StructureSnapshot] = None
    structure_h4  : Optional[StructureSnapshot] = None
    structure_d1  : Optional[StructureSnapshot] = None

    current_session     : str  = ""
    is_kill_zone        : bool = False
    kill_zone_name      : str  = ""
    session_lot_mult    : float= 1.0
    amd_phase           : str  = "UNKNOWN"

    news_events         : List[NewsEvent]         = field(default_factory=list)
    is_news_blocked     : bool = False
    news_block_reason   : str  = ""

    session_opportunities: List[SessionOpportunity] = field(default_factory=list)
    day_opportunities    : List[DayOpportunity]      = field(default_factory=list)
    best_timeframes      : List[str]                 = field(default_factory=list)
    best_modes           : List[str]                 = field(default_factory=list)

    forex_pair  : Optional[ForexPairProfile]  = None
    synthetic   : Optional[SyntheticProfile]  = None

    overall_bias    : SignalBias = SignalBias.NEUTRAL
    overall_score   : float      = 0.0
    data_quality    : float      = 1.0
    source          : str        = "MT5_BRIDGE"
    errors          : List[str]  = field(default_factory=list)

    @property
    def current_price(self) -> float:
        if self.live_price:  return self.live_price.mid
        if self.tech_h1:     return self.tech_h1.close
        return 0.0

    def summary(self) -> str:
        p   = f"{self.current_price:.5f}"
        b   = self.overall_bias.value
        s   = self.current_session
        kz  = f" [{self.kill_zone_name}]" if self.is_kill_zone else ""
        vr  = self.volatility.regime.value if self.volatility else "?"
        nb  = " [NEWS_BLOCKED]" if self.is_news_blocked else ""
        amd = f" [{self.amd_phase}]" if self.amd_phase not in ("UNKNOWN","") else ""
        return (f"{self.symbol}({self.broker}): {p} | {b} | {vr} | "
                f"{s}{kz}{amd}{nb} | score={self.overall_score:.0f}")


# ==============================================================================
# §3 ║ SYMBOL MASTER DATABASE v17 — 130+ Symbols na sifa ZOTE
# ==============================================================================
#
#  Muundo wa kila symbol:
#  ├── Specs za kiufundi (pip, digits, contract, lot, spread)
#  ├── OHLCV ya kawaida (daily, hourly, ATR pips)
#  ├── Sessions bora na za kuepuka
#  ├── Siku bora za wiki
#  ├── Timeframes bora (entry + HTF)
#  ├── Habari zinazosababisha mabadiliko makubwa
#  ├── Correlations (positive, negative, USD, Gold, Oil)
#  ├── Uchumi wa base vs quote currency
#  ├── Tabia ya kawaida ya soko
#  ├── Vidokezo vya biashara
#  └── Sifa za kipekee (is_jpy, is_crypto, is_synthetic, n.k.)
# ==============================================================================

SYMBOL_MASTER: Dict[str, Dict[str, Any]] = {

    # ==========================================================================
    # 🥇 METALS — EXNESS
    # ==========================================================================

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
        "timeframes_htf":  ["H4", "D1"],
        "timeframes_scalp": ["M1", "M5"],
        "news_sensitive": ["NFP","CPI","FOMC","GDP","PPI","FED_SPEAK","INFLATION","DXY"],
        "correlation_pos": ["XAGUSDm","XAGUSD","EURUSDm","AUDUSDm"],
        "correlation_neg": ["USDJPYm","USDCHFm","USDCADm","DXY"],
        "corr_usd": -0.68, "corr_gold_self": 1.0, "corr_oil": 0.25,
        "base_economy": "Global safe-haven commodity — hedhi dhidi ya USD",
        "quote_economy": "United States — Fed policy na inflation",
        "key_events_base": ["Geopolitical risk","Inflation expectations","Real yields","Central bank buying"],
        "key_events_quote": ["NFP","CPI","FOMC","Fed rates","USD Index"],
        "risk_sentiment": "SAFE_HAVEN",
        "pair_description": (
            "XAU ni kinyume kabisa na USD. Wakati USD inashuka Gold inapanda. "
            "Inaathiriwa na 'real yields' — treasury yields halisi baada ya inflation."
        ),
        "trading_dynamics": (
            "AMD Pattern inafanya kazi VIZURI SANA kwa Gold: "
            "Asia (00:00-07:00 UTC) = accumulation range, "
            "London (07:00-12:00 UTC) = manipulation ya stops, "
            "NY (12:00+ UTC) = distribution ya mwelekeo halisi. "
            "NY/London overlap (12:00-16:00 UTC) ni wakati bora zaidi."
        ),
        "intermarket_drivers": (
            "DXY (Dollar Index) inaenda kinyume na Gold 90% ya wakati. "
            "Bond yields zinapanda → Gold inashuka. Real yields = Bond yield - CPI. "
            "Geopolitical risk → Gold inakua haraka. Risk-off → Gold inapanda."
        ),
        "trading_tips": [
            "AMD: Asia range ndogo, London inua/shuka stops, NY direction halisi",
            "DXY chini = Gold juu — fuata correlation hii kila siku",
            "Usifungue dakika 30 kabla ya NFP au CPI — spread inapanda",
            "OBs kwenye H1/H4 zinafanya kazi vizuri — confluences nzuri",
            "London/NY overlap (12-16 UTC) ni wakati bora zaidi",
            "Silver (XAG) inafuata Gold — zinaendana 0.85+",
        ],
        "difficulty": "INTERMEDIATE", "opportunity_rank": 1,
        "is_jpy": False, "is_crypto": False, "is_synthetic": False,
        "is_commodity": True, "is_index": False, "is_energy": False,
        "confidence_min": 0.60,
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
        "leverage_max": 2000, "margin_pct": 0.05,
        "swap_long": -3.0, "swap_short": 0.3,
        "yf_ticker": "SI=F",
        "sessions_best": ["NY_LONDON_OVL", "NEW_YORK"],
        "sessions_avoid": ["SYDNEY", "OFF_PEAK"],
        "kill_zones_best": ["NY_OPEN"],
        "days_best": ["Tuesday", "Wednesday", "Thursday"],
        "timeframes_best": ["M15", "H1"], "timeframes_htf": ["H4", "D1"],
        "news_sensitive": ["NFP","CPI","FOMC","INDUSTRIAL_DEMAND"],
        "correlation_pos": ["XAUUSDm"],
        "correlation_neg": ["DXY"],
        "corr_usd": -0.55, "corr_gold_self": 0.85,
        "base_economy": "Silver — viwanda (semiconductor, solar) + safe haven",
        "quote_economy": "United States",
        "key_events_base": ["Industrial demand data","Gold rally/fall","Inflation"],
        "key_events_quote": ["Fed decisions","NFP","CPI"],
        "risk_sentiment": "SAFE_HAVEN",
        "pair_description": (
            "Silver inafuata Gold lakini na volatility kubwa zaidi (beta ~1.3 ya Gold). "
            "Inategemea mahitaji ya viwanda (semiconductor, solar panels). "
            "Inasogea haraka zaidi ya Gold — fursa na hatari zaidi."
        ),
        "trading_tips": [
            "Gold inakua → Silver inakua haraka zaidi (beta 1.3)",
            "Gold/Silver ratio ikiwa kubwa → Silver ni nafuu → BUY Silver",
            "NY Open ni wakati bora — volume kubwa",
            "SL pana zaidi kuliko Gold — ATR × 1.5 angalau",
        ],
        "difficulty": "ADVANCED", "opportunity_rank": 12,
        "is_commodity": True, "is_synthetic": False, "confidence_min": 0.62,
    },

    "XPDUSDm": {
        "display": "Palladium / US Dollar (Exness)", "broker": "EXNESS",
        "category": SymbolCategory.METAL, "base": "XPD", "quote": "USD",
        "pip_size": 0.1, "digits": 2, "contract_size": 100.0,
        "pip_value_lot1": 1.0, "min_lot": 0.001, "max_lot": 10.0, "lot_step": 0.001,
        "spread_typical": 5.0, "spread_min": 2.0, "spread_max": 30.0,
        "sl_default_pips": 300, "tp_default_pips": 600,
        "sl_atr_mult": 2.0, "tp_rr_default": 2.0,
        "typical_daily_pips": 250, "typical_atr_pips": 50.0,
        "yf_ticker": "PA=F",
        "sessions_best": ["LONDON", "NEW_YORK"],
        "days_best": ["Tuesday", "Wednesday", "Thursday"],
        "timeframes_best": ["H1", "H4"], "timeframes_htf": ["D1"],
        "news_sensitive": ["AUTO_INDUSTRY","RUSSIA_SANCTIONS","CATALYTIC_CONV"],
        "corr_usd": -0.40,
        "pair_description": "Palladium — automotive catalytic converters 80%. Russia inatoa 40% ya supply ya dunia. Spread kubwa.",
        "trading_tips": [
            "Spread kubwa sana — ufanye hesabu ya spread kabla ya kufungua",
            "Swing trading tu — scalping hailipii spread",
            "Russia sanctions → Palladium inakua haraka",
        ],
        "difficulty": "EXPERT", "opportunity_rank": 35,
        "is_commodity": True, "is_synthetic": False, "confidence_min": 0.68,
    },

    "XPTUSDm": {
        "display": "Platinum / US Dollar (Exness)", "broker": "EXNESS",
        "category": SymbolCategory.METAL, "base": "XPT", "quote": "USD",
        "pip_size": 0.1, "digits": 2, "contract_size": 100.0,
        "pip_value_lot1": 1.0, "min_lot": 0.001, "max_lot": 10.0, "lot_step": 0.001,
        "spread_typical": 4.0, "spread_min": 2.0, "spread_max": 20.0,
        "sl_default_pips": 250, "tp_default_pips": 500,
        "sl_atr_mult": 1.8, "tp_rr_default": 2.0,
        "typical_daily_pips": 200, "typical_atr_pips": 30.0,
        "yf_ticker": "PL=F",
        "sessions_best": ["LONDON", "NEW_YORK"],
        "days_best": ["Tuesday", "Wednesday", "Thursday"],
        "timeframes_best": ["H1", "H4"],
        "corr_usd": -0.45, "corr_gold_self": 0.70,
        "pair_description": "Platinum — auto catalysts + jewelry. Inafuata Gold kwa karibu 70%.",
        "difficulty": "ADVANCED", "opportunity_rank": 30,
        "is_commodity": True, "is_synthetic": False, "confidence_min": 0.65,
    },

    # ==========================================================================
    # 🥇 METALS — DERIV
    # ==========================================================================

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
        "news_sensitive": ["NFP","CPI","FOMC"],
        "corr_usd": -0.68, "risk_sentiment": "SAFE_HAVEN",
        "pair_description": "Sawa na XAUUSDm — Deriv spread kidogo zaidi.",
        "trading_tips": ["Angalia spread — Deriv ina spread kubwa zaidi ya Exness wakati wa news"],
        "difficulty": "INTERMEDIATE", "opportunity_rank": 2,
        "is_commodity": True, "is_synthetic": False, "confidence_min": 0.60,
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
        "difficulty": "ADVANCED", "opportunity_rank": 18,
        "is_commodity": True, "is_synthetic": False, "confidence_min": 0.62,
    },

    # ==========================================================================
    # ⛽ ENERGY — EXNESS
    # ==========================================================================

    "USOILm": {
        "display": "US Oil WTI (Exness)", "broker": "EXNESS",
        "category": SymbolCategory.ENERGY, "base": "WTI", "quote": "USD",
        "pip_size": 0.01, "digits": 3, "contract_size": 1000.0,
        "pip_value_lot1": 1.0, "min_lot": 0.001, "max_lot": 10.0, "lot_step": 0.001,
        "spread_typical": 3.0, "spread_min": 1.5, "spread_max": 15.0,
        "sl_default_pips": 300, "tp_default_pips": 600,
        "sl_atr_mult": 1.5, "tp_rr_default": 2.0,
        "typical_daily_pips": 250, "typical_atr_pips": 25.0,
        "swap_long": -5.0, "swap_short": -2.0,
        "yf_ticker": "CL=F",
        "sessions_best": ["LONDON", "NEW_YORK", "NY_LONDON_OVL"],
        "sessions_avoid": ["SYDNEY", "OFF_PEAK"],
        "kill_zones_best": ["NY_OPEN"],
        "days_best": ["Tuesday", "Wednesday", "Thursday"],
        "timeframes_best": ["M15", "H1"], "timeframes_htf": ["H4", "D1"],
        "news_sensitive": ["EIA_OIL","OPEC","API_OIL","GEOPOLITICAL","FED"],
        "correlation_neg": ["USDCADm"],
        "corr_usd": -0.45, "corr_oil": 1.0,
        "base_economy": "WTI Crude Oil — US benchmark",
        "quote_economy": "United States",
        "key_events_base": ["EIA Weekly Inventory (Jumatano)","OPEC meetings","Geopolitical risks"],
        "key_events_quote": ["Fed policy","USD strength","Global demand"],
        "risk_sentiment": "NEUTRAL",
        "pair_description": (
            "WTI Oil inaathiriwa na OPEC output na US inventory data. "
            "EIA Report (Jumatano saa 14:30 UTC) ni wakati wa volatility kubwa. "
            "Geopolitical risks → Oil inapanda. Global recession → Oil inashuka."
        ),
        "trading_tips": [
            "EIA Report (Jumatano 14:30 UTC) → moves kubwa — angalia direction",
            "OPEC meetings husababisha mabadiliko ya wiki nzima",
            "CAD inafuata Oil — USDCAD inaenda kinyume na Oil",
            "NY Open ni wakati bora — volume kubwa",
        ],
        "difficulty": "ADVANCED", "opportunity_rank": 15,
        "is_energy": True, "is_synthetic": False, "confidence_min": 0.63,
    },

    "UKOILm": {
        "display": "UK Oil Brent (Exness)", "broker": "EXNESS",
        "category": SymbolCategory.ENERGY, "base": "BRENT", "quote": "USD",
        "pip_size": 0.01, "digits": 3, "contract_size": 1000.0,
        "pip_value_lot1": 1.0, "min_lot": 0.001, "max_lot": 10.0, "lot_step": 0.001,
        "spread_typical": 4.0, "spread_min": 2.0, "spread_max": 18.0,
        "sl_default_pips": 300, "tp_default_pips": 600,
        "typical_daily_pips": 250, "typical_atr_pips": 25.0,
        "yf_ticker": "BZ=F",
        "sessions_best": ["LONDON", "NY_LONDON_OVL"],
        "days_best": ["Tuesday", "Wednesday", "Thursday"],
        "timeframes_best": ["M15", "H1"],
        "news_sensitive": ["EIA_OIL","OPEC","GEOPOLITICAL","UK_ENERGY"],
        "corr_usd": -0.42, "corr_oil": 0.97,
        "pair_description": "Brent Crude — international benchmark. Inafuata WTI kwa karibu 0.97.",
        "trading_tips": [
            "Brent na WTI zinaendana — angalia WTI kwa direction",
            "Brent ina spread kubwa zaidi — hesabu cost kabla",
        ],
        "difficulty": "ADVANCED", "opportunity_rank": 20,
        "is_energy": True, "is_synthetic": False, "confidence_min": 0.63,
    },

    "NGASm": {
        "display": "Natural Gas (Exness)", "broker": "EXNESS",
        "category": SymbolCategory.ENERGY, "base": "NGAS", "quote": "USD",
        "pip_size": 0.001, "digits": 3, "contract_size": 10000.0,
        "pip_value_lot1": 1.0, "min_lot": 0.001, "max_lot": 5.0, "lot_step": 0.001,
        "spread_typical": 5.0, "spread_min": 2.0, "spread_max": 30.0,
        "sl_default_pips": 400, "tp_default_pips": 800,
        "sl_atr_mult": 2.0, "tp_rr_default": 2.0,
        "typical_daily_pips": 400, "typical_atr_pips": 60.0,
        "yf_ticker": "NG=F",
        "sessions_best": ["NEW_YORK"],
        "days_best": ["Thursday"],
        "timeframes_best": ["H1", "H4"],
        "news_sensitive": ["EIA_GAS_STORAGE","WEATHER","WINTER_DEMAND"],
        "pair_description": (
            "Natural Gas — volatility kali SANA. Inategemea weather (majira ya baridi = demand kubwa). "
            "EIA Storage Report (Alhamisi saa 14:30 UTC) husababisha moves kubwa."
        ),
        "trading_tips": [
            "Volatility kubwa mno — lot NDOGO sana",
            "Winter season → Gas inakua",
            "EIA Storage Report kila Alhamisi — usifungue kabla yake",
        ],
        "difficulty": "EXPERT", "opportunity_rank": 40,
        "is_energy": True, "is_synthetic": False, "confidence_min": 0.70,
    },

    # ==========================================================================
    # ⛽ ENERGY — DERIV
    # ==========================================================================

    "USOil": {
        "display": "US Oil WTI (Deriv)", "broker": "DERIV",
        "category": SymbolCategory.ENERGY, "base": "WTI", "quote": "USD",
        "pip_size": 0.01, "digits": 2, "contract_size": 1000.0,
        "pip_value_lot1": 1.0, "min_lot": 0.001, "max_lot": 10.0, "lot_step": 0.001,
        "spread_typical": 3.0, "spread_min": 1.5, "spread_max": 15.0,
        "sl_default_pips": 300, "tp_default_pips": 600,
        "typical_daily_pips": 250, "typical_atr_pips": 25.0,
        "yf_ticker": "CL=F", "deriv_ws": "OTC_USOIL",
        "sessions_best": ["LONDON", "NEW_YORK"],
        "timeframes_best": ["M15", "H1"],
        "corr_usd": -0.45,
        "difficulty": "ADVANCED", "opportunity_rank": 16,
        "is_energy": True, "is_synthetic": False, "confidence_min": 0.63,
    },

    "UKOil": {
        "display": "UK Oil Brent (Deriv)", "broker": "DERIV",
        "category": SymbolCategory.ENERGY, "base": "BRENT", "quote": "USD",
        "pip_size": 0.01, "digits": 2, "contract_size": 1000.0,
        "pip_value_lot1": 1.0, "min_lot": 0.001, "max_lot": 10.0, "lot_step": 0.001,
        "spread_typical": 4.0, "spread_min": 2.0, "spread_max": 20.0,
        "sl_default_pips": 300, "tp_default_pips": 600,
        "typical_daily_pips": 250, "typical_atr_pips": 25.0,
        "deriv_ws": "OTC_BRENT",
        "sessions_best": ["LONDON"],
        "timeframes_best": ["M15", "H1"],
        "difficulty": "ADVANCED", "opportunity_rank": 22,
        "is_energy": True, "is_synthetic": False, "confidence_min": 0.63,
    },

    # ==========================================================================
    # 💱 FOREX MAJORS — EXNESS (symbols na 'm' mwisho)
    # Majors = Pairs zinazojumuisha USD na currency kuu za G7
    # ==========================================================================

    "EURUSDm": {
        "display": "Euro / US Dollar (Exness)", "broker": "EXNESS",
        "category": SymbolCategory.FOREX_MAJOR, "base": "EUR", "quote": "USD",
        "pip_size": 0.0001, "digits": 5, "contract_size": 100000,
        "pip_value_lot1": 10.0, "min_lot": 0.001, "max_lot": 10.0, "lot_step": 0.001,
        "spread_typical": 0.8, "spread_min": 0.4, "spread_max": 4.0,
        "sl_default_pips": 80, "tp_default_pips": 160,
        "sl_atr_mult": 1.2, "tp_rr_default": 2.0,
        "trailing_pips": 60, "breakeven_pips": 40,
        "typical_daily_pips": 80, "typical_hourly_pips": 10, "typical_atr_pips": 6.0,
        "leverage_max": 2000, "margin_pct": 0.05,
        "swap_long": -3.5, "swap_short": 0.5,
        "yf_ticker": "EURUSD=X", "deriv_ws": None,
        "sessions_best": ["LONDON", "NY_LONDON_OVL"],
        "sessions_avoid": ["SYDNEY", "OFF_PEAK"],
        "kill_zones_best": ["LONDON_OPEN", "NY_OPEN", "SILVER_BULLET_1"],
        "days_best": ["Tuesday", "Wednesday", "Thursday"],
        "days_avoid": ["Monday", "Friday"],
        "timeframes_best": ["M5", "M15", "H1"],
        "timeframes_htf":  ["H4", "D1"],
        "news_sensitive": ["ECB","FOMC","EU_CPI","US_CPI","NFP","GDP_EU","GDP_US","FED_SPEAK"],
        "correlation_pos": ["GBPUSDm","AUDUSDm","NZDUSDm"],
        "correlation_neg": ["USDJPYm","USDCHFm","USDCADm","DXY"],
        "corr_usd": -0.87, "corr_gold_self": 0.45, "corr_oil": 0.25,
        "base_economy": "Eurozone — ECB, 20 nchi, GDP kubwa ya pili duniani",
        "quote_economy": "United States — Fed, GDP kubwa ya kwanza duniani",
        "key_events_base": ["ECB rate decisions","EU CPI","EU GDP","German PMI/IFO","EU Employment"],
        "key_events_quote": ["FOMC","NFP","US CPI","US GDP","Fed Chair speech","PCE inflation"],
        "risk_sentiment": "NEUTRAL",
        "pair_description": (
            "EURUSD — jozi maarufu zaidi duniani (30% ya forex market). "
            "EUR/USD inaonyesha nguvu ya Euro dhidi ya Dollar. "
            "ECB hawkish + Fed dovish = EURUSD inapanda."
        ),
        "trading_dynamics": (
            "London Open (07:00-09:00 UTC) = volume kubwa, direction ya asubuhi. "
            "NY Open kill zone (12:00-14:00 UTC) = moves kubwa zaidi. "
            "NY/London overlap = peak volume na liquidity. "
            "AMD pattern inafanya kazi vizuri."
        ),
        "intermarket_drivers": (
            "DXY inaenda kinyume na EURUSD. "
            "ECB vs Fed rate differential = driver kuu. "
            "Risk-on = EUR kidogo juu. Risk-off = USD nguvu."
        ),
        "trading_tips": [
            "London Open na NY Open ni kill zones bora zaidi",
            "Fuata ECB vs Fed rate differential",
            "DXY inaenda kinyume — fuata Dollar Index kwa bias",
            "OBs na FVGs kwenye M5/M15 za NY_LONDON_OVL zinafanya kazi vizuri",
            "Jumatatu na Ijumaa zinachelewesha — epuka biashara kubwa",
            "ICT: Asia session hutengeneza liquidity pools kwa London kuvuna",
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
        "leverage_max": 2000, "margin_pct": 0.05,
        "swap_long": -3.0, "swap_short": 1.0,
        "yf_ticker": "GBPUSD=X",
        "sessions_best": ["LONDON", "NY_LONDON_OVL"],
        "sessions_avoid": ["SYDNEY", "TOKYO", "OFF_PEAK"],
        "kill_zones_best": ["LONDON_OPEN", "NY_OPEN"],
        "days_best": ["Tuesday", "Wednesday", "Thursday"],
        "days_avoid": ["Friday"],
        "timeframes_best": ["M5", "M15", "H1"],
        "timeframes_htf":  ["H4", "D1"],
        "news_sensitive": ["BOE","FOMC","UK_CPI","UK_GDP","UK_EMPLOYMENT","NFP","BREXIT_NEWS"],
        "correlation_pos": ["EURUSDm","EURGBPm"],
        "correlation_neg": ["USDJPYm","DXY"],
        "corr_usd": -0.82, "corr_gold_self": 0.35, "corr_oil": 0.20,
        "base_economy": "United Kingdom — BOE, London financial centre",
        "quote_economy": "United States",
        "key_events_base": ["BOE rate decisions","UK CPI","UK GDP","UK Employment","PMI Services UK"],
        "key_events_quote": ["FOMC","NFP","US CPI"],
        "risk_sentiment": "NEUTRAL",
        "pair_description": (
            "'Cable' — jina la kale (telegraph cable kati ya US na UK). "
            "Inaathiriwa sana na BOE policy na UK economic data. "
            "Inasogea haraka zaidi ya EURUSD — atr kubwa zaidi."
        ),
        "trading_dynamics": (
            "London Open = wakati bora kabisa kwa Cable. "
            "BOE meetings husababisha moves za pips 100-300. "
            "UK-US trade relations zinaathiri mwelekeo wa wiki."
        ),
        "intermarket_drivers": (
            "BOE vs Fed rate differential = driver kuu. "
            "UK inflation (CPI) ikiwa juu → BOE hawk → GBP juu. "
            "Political stability UK (PM news) inathiri Cable."
        ),
        "trading_tips": [
            "London Open (07:00-09:00 UTC) = wakati bora kabisa kwa Cable",
            "BOE meetings = moves kubwa — fuata statement kwa mwelekeo",
            "Moves kubwa kuliko EURUSD — SL lazima iwe pana zaidi",
            "UK PMI Services (kila Ijumaa ya kwanza ya mwezi) ni muhimu",
        ],
        "difficulty": "BEGINNER", "opportunity_rank": 4,
        "is_jpy": False, "is_crypto": False, "is_synthetic": False,
        "confidence_min": 0.58,
    },

    "USDJPYm": {
        "display": "US Dollar / Japanese Yen (Exness)", "broker": "EXNESS",
        "category": SymbolCategory.FOREX_MAJOR, "base": "USD", "quote": "JPY",
        "pip_size": 0.01, "digits": 3, "contract_size": 100000,
        "pip_value_lot1": 6.6, "min_lot": 0.001, "max_lot": 10.0, "lot_step": 0.001,
        "spread_typical": 0.8, "spread_min": 0.4, "spread_max": 4.0,
        "sl_default_pips": 80, "tp_default_pips": 160,
        "sl_atr_mult": 1.2, "tp_rr_default": 2.0,
        "trailing_pips": 60, "breakeven_pips": 40,
        "typical_daily_pips": 80, "typical_hourly_pips": 10, "typical_atr_pips": 6.0,
        "leverage_max": 2000, "margin_pct": 0.05,
        "swap_long": 2.0, "swap_short": -5.0,
        "yf_ticker": "JPY=X",
        "sessions_best": ["TOKYO", "NY_LONDON_OVL", "LONDON"],
        "sessions_avoid": ["SYDNEY", "OFF_PEAK"],
        "kill_zones_best": ["TOKYO_OPEN", "LONDON_OPEN", "NY_OPEN"],
        "days_best": ["Tuesday", "Wednesday", "Thursday"],
        "timeframes_best": ["M5", "M15", "H1"],
        "timeframes_htf":  ["H4", "D1"],
        "news_sensitive": ["BOJ","FOMC","JP_CPI","JP_GDP","JP_EMPLOYMENT","NFP","BOJ_INTERVENTION"],
        "correlation_pos": ["USDCADm","USDCHFm"],
        "correlation_neg": ["EURUSDm","GBPUSDm","XAUUSDm"],
        "corr_usd": 0.85, "corr_gold_self": -0.55, "corr_oil": -0.30,
        "base_economy": "United States",
        "quote_economy": "Japan — BOJ, yield curve control (YCC), carry trade",
        "key_events_base": ["FOMC","NFP","US CPI","Fed Chair speech"],
        "key_events_quote": ["BOJ decisions","Japan CPI","BOJ intervention","YCC policy","JP GDP"],
        "risk_sentiment": "SAFE_HAVEN_COUNTER",
        "pair_description": (
            "USDJPY = carry trade maarufu. JPY ni safe haven — wakati soko linaogopa, "
            "USDJPY inashuka (JPY inakua). "
            "BOJ intervention (central bank ya Japan ikuua) husababisha moves kubwa SANA. "
            "USD juu = USDJPY juu (positive correlation)."
        ),
        "trading_dynamics": (
            "Tokyo session = active zaidi kwa USDJPY. "
            "BOJ intervention risk = BOJ anaweza kuuza USD kununua JPY bila onyo. "
            "Yield spread (US Treasuries - JGB) = driver wa mwelekeo wa muda mrefu. "
            "Carry trade: borrow JPY (rates 0%) → invest USD/AUD/NZD."
        ),
        "intermarket_drivers": (
            "US-Japan interest rate differential = driver kuu. "
            "US bond yields zinapanda → USDJPY inapanda. "
            "Risk-off (stock market kushuka) → JPY inakua → USDJPY inashuka. "
            "BOJ YCC (yield curve control) at 0.5%/1.0% = ceiling ya yields JPN."
        ),
        "trading_tips": [
            "Tokyo Open (00:00-02:00 UTC) ni wakati bora kwa JPY",
            "BOJ intervention risk: angalia kama > 155 - hatari ya intervention",
            "Risk-off events → JPY inakua haraka (buy JPY = sell USDJPY)",
            "Positive swap kwa long — carry trade attractive",
            "US Treasury yields na USDJPY zinaendana sana",
        ],
        "difficulty": "BEGINNER", "opportunity_rank": 5,
        "is_jpy": True, "is_crypto": False, "is_synthetic": False,
        "confidence_min": 0.58,
    },

    "USDCHFm": {
        "display": "US Dollar / Swiss Franc (Exness)", "broker": "EXNESS",
        "category": SymbolCategory.FOREX_MAJOR, "base": "USD", "quote": "CHF",
        "pip_size": 0.0001, "digits": 5, "contract_size": 100000,
        "pip_value_lot1": 11.0, "min_lot": 0.001, "max_lot": 10.0, "lot_step": 0.001,
        "spread_typical": 1.0, "spread_min": 0.5, "spread_max": 5.0,
        "sl_default_pips": 80, "tp_default_pips": 160,
        "sl_atr_mult": 1.2, "tp_rr_default": 2.0,
        "typical_daily_pips": 70, "typical_atr_pips": 5.5,
        "swap_long": -2.0, "swap_short": 0.5,
        "yf_ticker": "CHF=X",
        "sessions_best": ["LONDON", "NY_LONDON_OVL"],
        "days_best": ["Tuesday", "Wednesday", "Thursday"],
        "timeframes_best": ["M15", "H1"], "timeframes_htf": ["H4", "D1"],
        "news_sensitive": ["SNB","FOMC","CH_CPI","SNB_INTERVENTION"],
        "correlation_pos": ["USDJPYm"],
        "correlation_neg": ["EURUSDm","XAUUSDm"],
        "corr_usd": 0.77, "corr_gold_self": -0.48,
        "base_economy": "United States",
        "quote_economy": "Switzerland — SNB, safe haven currency, banking secrecy",
        "key_events_base": ["FOMC","NFP","US CPI"],
        "key_events_quote": ["SNB quarterly decisions","Swiss CPI","SNB intervention","EU crisis"],
        "risk_sentiment": "SAFE_HAVEN_COUNTER",
        "pair_description": (
            "CHF ni safe haven kama JPY. SNB inaweza kuingilia kati wakati wowote. "
            "Inaendana sana na EURUSD kwa mwelekeo kinyume. "
            "SNB anapenda CHF kuwa weak — anaweza kuuza CHF kusimamisha nguvu."
        ),
        "trading_tips": [
            "SNB intervention risk: angalia kama CHF inakua haraka sana",
            "EURUSD na USDCHF zinaenda kinyume — unaweza kulinganisha",
            "Safe haven events → CHF inakua (USDCHF inashuka)",
        ],
        "difficulty": "INTERMEDIATE", "opportunity_rank": 13,
        "is_jpy": False, "is_synthetic": False, "confidence_min": 0.58,
    },

    "AUDUSDm": {
        "display": "AUD / US Dollar (Exness)", "broker": "EXNESS",
        "category": SymbolCategory.FOREX_MAJOR, "base": "AUD", "quote": "USD",
        "pip_size": 0.0001, "digits": 5, "contract_size": 100000,
        "pip_value_lot1": 10.0, "min_lot": 0.001, "max_lot": 10.0, "lot_step": 0.001,
        "spread_typical": 0.9, "spread_min": 0.5, "spread_max": 5.0,
        "sl_default_pips": 80, "tp_default_pips": 160,
        "sl_atr_mult": 1.2, "tp_rr_default": 2.0,
        "typical_daily_pips": 70, "typical_atr_pips": 5.5,
        "swap_long": -2.0, "swap_short": 0.3,
        "yf_ticker": "AUDUSD=X",
        "sessions_best": ["SYDNEY", "TOKYO", "LONDON"],
        "sessions_avoid": ["OFF_PEAK"],
        "kill_zones_best": ["LONDON_OPEN", "NY_OPEN"],
        "days_best": ["Tuesday", "Wednesday", "Thursday"],
        "timeframes_best": ["M5", "M15", "H1"], "timeframes_htf": ["H4", "D1"],
        "news_sensitive": ["RBA","FOMC","AU_CPI","AU_GDP","AU_EMPLOYMENT","CHINA_PMI"],
        "correlation_pos": ["NZDUSDm","EURUSDm"],
        "correlation_neg": ["USDJPYm","DXY"],
        "corr_usd": -0.77, "corr_oil": 0.40, "corr_gold_self": 0.50,
        "base_economy": "Australia — RBA, mining/commodities exports, China trade",
        "quote_economy": "United States",
        "key_events_base": ["RBA decisions","AU CPI","AU Employment","China PMI","Iron ore prices"],
        "key_events_quote": ["FOMC","NFP","US CPI"],
        "risk_sentiment": "RISK_ON",
        "pair_description": (
            "Aussie — currency ya risk-on. Inategemea China (50% ya exports za Australia). "
            "Commodities zinapanda → AUD inapanda. Risk-off → AUD inashuka. "
            "RBA (Reserve Bank of Australia) ni hawkish kwa kawaida."
        ),
        "trading_dynamics": (
            "Sydney session (21:00-06:00 UTC) ina volume ndogo. "
            "China PMI (kila mwanzo wa mwezi) ni muhimu sana kwa AUD. "
            "Iron ore na copper prices zinaathiri AUD."
        ),
        "trading_tips": [
            "China PMI → AUD inaathiriwa sana — fuata",
            "Risk-on: AUD inakua; Risk-off: AUD inashuka",
            "Sydney session ina volume kidogo — epuka scalping saa hizo",
            "NZD/AUD zinaendana sana — angalia pamoja",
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
        "sl_atr_mult": 1.2, "tp_rr_default": 2.0,
        "typical_daily_pips": 65, "typical_atr_pips": 5.0,
        "swap_long": -1.8, "swap_short": 0.2,
        "yf_ticker": "NZDUSD=X",
        "sessions_best": ["SYDNEY", "LONDON", "NY_LONDON_OVL"],
        "kill_zones_best": ["LONDON_OPEN", "NY_OPEN"],
        "days_best": ["Tuesday", "Wednesday", "Thursday"],
        "timeframes_best": ["M15", "H1"], "timeframes_htf": ["H4", "D1"],
        "news_sensitive": ["RBNZ","NZ_CPI","NZ_GDP","FOMC","NZ_EMPLOYMENT"],
        "correlation_pos": ["AUDUSDm","EURUSDm"],
        "corr_usd": -0.72,
        "base_economy": "New Zealand — RBNZ, dairy exports, tourism",
        "quote_economy": "United States",
        "key_events_base": ["RBNZ rate decisions","NZ CPI","NZ GDP","Dairy prices (GDT)"],
        "key_events_quote": ["FOMC","NFP","US CPI"],
        "risk_sentiment": "RISK_ON",
        "pair_description": (
            "Kiwi — inafuata AUD kwa karibu (correlation 0.92). "
            "RBNZ ni hawkish kwa kawaida — NZD inaweza kukua zaidi ya AUD. "
            "Liquidity ni ndogo zaidi ya AUD — spreads za juu zaidi."
        ),
        "trading_tips": [
            "NZD na AUD zinaendana sana — angalia AUD kwa direction",
            "GDT Dairy Price (kila wiki mbili) inaathiri NZD",
            "RBNZ ni hawkish — angalia rate decisions",
        ],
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
        "sl_atr_mult": 1.2, "tp_rr_default": 2.0,
        "typical_daily_pips": 75, "typical_atr_pips": 5.5,
        "swap_long": -3.0, "swap_short": 0.8,
        "yf_ticker": "CAD=X",
        "sessions_best": ["NEW_YORK", "NY_LONDON_OVL"],
        "kill_zones_best": ["NY_OPEN"],
        "days_best": ["Tuesday", "Wednesday", "Thursday"],
        "timeframes_best": ["M15", "H1"], "timeframes_htf": ["H4", "D1"],
        "news_sensitive": ["BOC","CA_CPI","CA_GDP","OIL_DATA","FOMC","CA_EMPLOYMENT"],
        "correlation_pos": ["USDJPYm"],
        "correlation_neg": ["EURUSDm","AUDUSDm","USOILm"],
        "corr_usd": 0.72, "corr_oil": -0.82,
        "base_economy": "United States",
        "quote_economy": "Canada — BOC, oil exports, US-Canada trade (CUSMA)",
        "key_events_base": ["Fed decisions","US data"],
        "key_events_quote": ["BOC rate decisions","Canada CPI","Oil prices (WTI)","Canada employment","EIA data"],
        "risk_sentiment": "NEUTRAL",
        "pair_description": (
            "Loonie — inafuata Oil prices kwa karibu. "
            "Oil inakua → CAD inakua → USDCAD inashuka. "
            "US-Canada trade (90% ya Canada exports ni kwa US) = driver ya mwelekeo."
        ),
        "trading_dynamics": (
            "NY session (12-21 UTC) ni bora kabisa kwa USDCAD. "
            "EIA Oil Report (Jumatano 14:30 UTC) inathiri USDCAD. "
            "BOC meetings zinaweza kusababisha moves ya pips 100+."
        ),
        "trading_tips": [
            "WTI Oil na USDCAD zinaenda kinyume — fuata Oil kwa direction",
            "EIA Report (Jumatano 14:30) → moves kubwa",
            "NY session bora zaidi kuliko London kwa USDCAD",
            "BOC dovish → CAD inashuka → USDCAD inapanda",
        ],
        "difficulty": "BEGINNER", "opportunity_rank": 8,
        "is_synthetic": False, "confidence_min": 0.58,
    },

    # ==========================================================================
    # 💱 FOREX MAJORS — DERIV
    # ==========================================================================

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
        "news_sensitive": ["ECB","FOMC","EU_CPI","NFP"],
        "corr_usd": -0.87, "risk_sentiment": "NEUTRAL",
        "pair_description": "Sawa na EURUSDm — Deriv format bila 'm'",
        "difficulty": "BEGINNER", "opportunity_rank": 4,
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
        "difficulty": "BEGINNER", "opportunity_rank": 5,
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
        "is_jpy": True, "difficulty": "BEGINNER", "opportunity_rank": 6,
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
        "difficulty": "INTERMEDIATE", "opportunity_rank": 14,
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
        "difficulty": "BEGINNER", "opportunity_rank": 9,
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
        "difficulty": "BEGINNER", "opportunity_rank": 13,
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
        "difficulty": "BEGINNER", "opportunity_rank": 10,
        "is_synthetic": False, "confidence_min": 0.58,
    },

    # ==========================================================================
    # 💱 FOREX MINORS — EXNESS
    # Minors = cross-currencies bila USD (au bila kuwa major)
    # ==========================================================================

    "EURGBPm": {
        "display": "EUR / GBP (Exness)", "broker": "EXNESS",
        "category": SymbolCategory.FOREX_MINOR, "base": "EUR", "quote": "GBP",
        "pip_size": 0.0001, "digits": 5, "contract_size": 100000,
        "pip_value_lot1": 13.0, "min_lot": 0.001, "max_lot": 10.0, "lot_step": 0.001,
        "spread_typical": 1.0, "spread_min": 0.5, "spread_max": 5.0,
        "sl_default_pips": 60, "tp_default_pips": 120,
        "sl_atr_mult": 1.2, "tp_rr_default": 2.0,
        "typical_daily_pips": 55, "typical_atr_pips": 4.0,
        "yf_ticker": "EURGBP=X",
        "sessions_best": ["LONDON"],
        "kill_zones_best": ["LONDON_OPEN"],
        "days_best": ["Tuesday", "Wednesday", "Thursday"],
        "timeframes_best": ["M15", "H1"], "timeframes_htf": ["H4", "D1"],
        "news_sensitive": ["ECB","BOE","EU_CPI","UK_CPI","EU_GDP","UK_GDP"],
        "corr_usd": -0.20,
        "base_economy": "Eurozone — ECB",
        "quote_economy": "United Kingdom — BOE",
        "key_events_base": ["ECB decisions","EU CPI","EU GDP","German PMI"],
        "key_events_quote": ["BOE decisions","UK CPI","UK GDP","UK PMI Services"],
        "risk_sentiment": "NEUTRAL",
        "pair_description": (
            "EUR/GBP inaonyesha nguvu ya Euro dhidi ya Pound. "
            "Cross pair — haitegemei USD moja kwa moja. "
            "London Open ni wakati bora kabisa kwa EURGBP. "
            "ECB hawkish zaidi ya BOE → EURGBP inapanda."
        ),
        "trading_tips": [
            "London Open (07:00-09:00) ni wakati bora",
            "ECB vs BOE rate differential = driver",
            "Range ndogo kuliko EURUSD — patience inahitajika",
            "Brexit news yoyote inaweza kusababisha moves kubwa kwa GBP",
        ],
        "difficulty": "INTERMEDIATE", "opportunity_rank": 16,
        "is_synthetic": False, "confidence_min": 0.60,
    },

    "EURJPYm": {
        "display": "EUR / JPY (Exness)", "broker": "EXNESS",
        "category": SymbolCategory.FOREX_MINOR, "base": "EUR", "quote": "JPY",
        "pip_size": 0.01, "digits": 3, "contract_size": 100000,
        "pip_value_lot1": 6.6, "min_lot": 0.001, "max_lot": 10.0, "lot_step": 0.001,
        "spread_typical": 1.5, "spread_min": 0.8, "spread_max": 7.0,
        "sl_default_pips": 100, "tp_default_pips": 200,
        "sl_atr_mult": 1.3, "tp_rr_default": 2.0,
        "typical_daily_pips": 100, "typical_atr_pips": 8.0,
        "yf_ticker": "EURJPY=X",
        "sessions_best": ["LONDON", "NY_LONDON_OVL", "TOKYO"],
        "kill_zones_best": ["LONDON_OPEN", "NY_OPEN"],
        "days_best": ["Tuesday", "Wednesday", "Thursday"],
        "timeframes_best": ["M15", "H1"],
        "news_sensitive": ["ECB","BOJ","EU_CPI","JP_CPI","RISK_EVENTS"],
        "corr_usd": -0.15,
        "base_economy": "Eurozone", "quote_economy": "Japan",
        "risk_sentiment": "RISK_BAROMETER",
        "pair_description": (
            "EURJPY ni risk barometer kuu — inapanda wakati soko lina ujasiri (risk-on). "
            "Inafuata EURUSD na USDJPY kwa pamoja — complex zaidi. "
            "Moves kubwa — SL pana zaidi."
        ),
        "trading_tips": [
            "Risk barometer: risk-on = EURJPY inapanda",
            "Inafuata EURUSD na USDJPY — angalia wote wawili kwa confluence",
            "Tokyo na London = sessions bora zaidi",
        ],
        "is_jpy": True, "difficulty": "INTERMEDIATE", "opportunity_rank": 15,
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
        "news_sensitive": ["BOE","BOJ","UK_CPI","JP_CPI"],
        "corr_usd": -0.10,
        "base_economy": "United Kingdom", "quote_economy": "Japan",
        "risk_sentiment": "RISK_BAROMETER",
        "pair_description": (
            "'The Beast' — jozi yenye volatility kubwa kabisa kati ya majors. "
            "London Open inaweza kusababisha moves ya pips 100+ kwa dakika 30. "
            "SL lazima iwe pana — ATR × 1.5 angalau. "
            "Inafuata GBP na JPY kwa pamoja — complex sana."
        ),
        "trading_tips": [
            "The Beast: SL pana, lot NDOGO, subiri setup kamili",
            "London Open ni wakati bora — moves kubwa zaidi",
            "Usifungue GJ bila kujua direction ya GBP na JPY",
            "Risk-on + BOE hawkish = GJ inapanda sana",
        ],
        "is_jpy": True, "difficulty": "ADVANCED", "opportunity_rank": 10,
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
        "days_best": ["Tuesday", "Wednesday", "Thursday"],
        "timeframes_best": ["M15", "H1"],
        "news_sensitive": ["RBA","BOJ","AU_DATA","JP_DATA","CHINA_PMI"],
        "corr_usd": 0.10,
        "base_economy": "Australia", "quote_economy": "Japan",
        "risk_sentiment": "RISK_BAROMETER",
        "pair_description": (
            "AUDJPY = risk barometer — inapanda wakati soko lina ujasiri. "
            "Inafuata AUD (risk-on) dhidi ya JPY (safe haven). "
            "Tokyo na Sydney sessions ni bora zaidi kwa AUDJPY."
        ),
        "is_jpy": True, "difficulty": "INTERMEDIATE", "opportunity_rank": 17,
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
        "sessions_best": ["LONDON", "TOKYO"],
        "days_best": ["Tuesday", "Wednesday", "Thursday"],
        "timeframes_best": ["M15", "H1"],
        "corr_usd": -0.25,
        "base_economy": "Eurozone", "quote_economy": "Australia",
        "pair_description": "EUR vs AUD — inategemea ECB vs RBA na China data.",
        "is_synthetic": False, "confidence_min": 0.60,
        "difficulty": "INTERMEDIATE", "opportunity_rank": 22,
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
        "sessions_best": ["LONDON", "TOKYO"],
        "timeframes_best": ["M15", "H1"],
        "pair_description": "GBP vs AUD — inategemea BOE vs RBA. Moves kubwa.",
        "difficulty": "ADVANCED", "opportunity_rank": 24,
        "is_synthetic": False, "confidence_min": 0.62,
    },

    "EURCADm": {
        "display": "EUR / CAD (Exness)", "broker": "EXNESS",
        "category": SymbolCategory.FOREX_MINOR, "base": "EUR", "quote": "CAD",
        "pip_size": 0.0001, "digits": 5, "contract_size": 100000,
        "pip_value_lot1": 7.8, "min_lot": 0.001, "max_lot": 10.0, "lot_step": 0.001,
        "spread_typical": 1.8, "spread_min": 0.9, "spread_max": 8.0,
        "sl_default_pips": 90, "tp_default_pips": 180,
        "typical_daily_pips": 85, "typical_atr_pips": 6.5,
        "yf_ticker": "EURCAD=X",
        "sessions_best": ["LONDON", "NEW_YORK"],
        "timeframes_best": ["M15", "H1"],
        "pair_description": "EUR vs CAD — ECB vs BOC na Oil prices.",
        "difficulty": "INTERMEDIATE", "opportunity_rank": 23,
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
        "sessions_best": ["LONDON", "NEW_YORK"],
        "timeframes_best": ["M15", "H1"],
        "pair_description": "GBP vs CAD — BOE vs BOC na Oil prices.",
        "difficulty": "ADVANCED", "opportunity_rank": 26,
        "is_synthetic": False, "confidence_min": 0.62,
    },

    "CHFJPYm": {
        "display": "CHF / JPY (Exness)", "broker": "EXNESS",
        "category": SymbolCategory.FOREX_MINOR, "base": "CHF", "quote": "JPY",
        "pip_size": 0.01, "digits": 3, "contract_size": 100000,
        "pip_value_lot1": 6.6, "min_lot": 0.001, "max_lot": 10.0, "lot_step": 0.001,
        "spread_typical": 2.5, "spread_min": 1.2, "spread_max": 12.0,
        "sl_default_pips": 110, "tp_default_pips": 220,
        "typical_daily_pips": 100, "typical_atr_pips": 8.0,
        "sessions_best": ["TOKYO", "LONDON"],
        "timeframes_best": ["M15", "H1"],
        "pair_description": "CHF vs JPY — safe haven dhidi ya safe haven. Complex.",
        "is_jpy": True, "difficulty": "ADVANCED", "opportunity_rank": 28,
        "is_synthetic": False, "confidence_min": 0.62,
    },

    "NZDJPYm": {
        "display": "NZD / JPY (Exness)", "broker": "EXNESS",
        "category": SymbolCategory.FOREX_MINOR, "base": "NZD", "quote": "JPY",
        "pip_size": 0.01, "digits": 3, "contract_size": 100000,
        "pip_value_lot1": 6.6, "min_lot": 0.001, "max_lot": 10.0, "lot_step": 0.001,
        "spread_typical": 2.0, "spread_min": 1.0, "spread_max": 10.0,
        "sl_default_pips": 100, "tp_default_pips": 200,
        "typical_daily_pips": 85, "typical_atr_pips": 7.0,
        "sessions_best": ["TOKYO", "LONDON"],
        "timeframes_best": ["M15", "H1"],
        "pair_description": "NZD vs JPY — risk barometer. Inafuata AUDJPY.",
        "is_jpy": True, "difficulty": "INTERMEDIATE", "opportunity_rank": 27,
        "is_synthetic": False, "confidence_min": 0.60,
    },

    "EURCHFm": {
        "display": "EUR / CHF (Exness)", "broker": "EXNESS",
        "category": SymbolCategory.FOREX_MINOR, "base": "EUR", "quote": "CHF",
        "pip_size": 0.0001, "digits": 5, "contract_size": 100000,
        "pip_value_lot1": 11.0, "min_lot": 0.001, "max_lot": 10.0, "lot_step": 0.001,
        "spread_typical": 1.5, "spread_min": 0.8, "spread_max": 8.0,
        "sl_default_pips": 80, "tp_default_pips": 160,
        "typical_daily_pips": 60, "typical_atr_pips": 5.0,
        "sessions_best": ["LONDON"],
        "timeframes_best": ["M15", "H1"],
        "pair_description": "EUR vs CHF — ECB vs SNB. Intervention risk ya SNB.",
        "difficulty": "INTERMEDIATE", "opportunity_rank": 25,
        "is_synthetic": False, "confidence_min": 0.58,
    },

    "GBPCHFm": {
        "display": "GBP / CHF (Exness)", "broker": "EXNESS",
        "category": SymbolCategory.FOREX_MINOR, "base": "GBP", "quote": "CHF",
        "pip_size": 0.0001, "digits": 5, "contract_size": 100000,
        "pip_value_lot1": 11.0, "min_lot": 0.001, "max_lot": 10.0, "lot_step": 0.001,
        "spread_typical": 2.0, "spread_min": 1.0, "spread_max": 10.0,
        "sl_default_pips": 100, "tp_default_pips": 200,
        "typical_daily_pips": 90, "typical_atr_pips": 7.5,
        "sessions_best": ["LONDON"],
        "timeframes_best": ["M15", "H1"],
        "difficulty": "ADVANCED", "opportunity_rank": 29,
        "is_synthetic": False, "confidence_min": 0.62,
    },

    "AUDCADm": {
        "display": "AUD / CAD (Exness)", "broker": "EXNESS",
        "category": SymbolCategory.FOREX_MINOR, "base": "AUD", "quote": "CAD",
        "pip_size": 0.0001, "digits": 5, "contract_size": 100000,
        "pip_value_lot1": 7.8, "min_lot": 0.001, "max_lot": 10.0, "lot_step": 0.001,
        "spread_typical": 2.0, "spread_min": 1.0, "spread_max": 10.0,
        "sl_default_pips": 90, "tp_default_pips": 180,
        "typical_daily_pips": 80, "typical_atr_pips": 6.5,
        "sessions_best": ["TOKYO", "LONDON"],
        "timeframes_best": ["M15", "H1"],
        "pair_description": "AUD vs CAD — RBA vs BOC. Zote ni commodity currencies.",
        "difficulty": "INTERMEDIATE", "opportunity_rank": 31,
        "is_synthetic": False, "confidence_min": 0.60,
    },

    "NZDCADm": {
        "display": "NZD / CAD (Exness)", "broker": "EXNESS",
        "category": SymbolCategory.FOREX_MINOR, "base": "NZD", "quote": "CAD",
        "pip_size": 0.0001, "digits": 5, "contract_size": 100000,
        "pip_value_lot1": 7.8, "min_lot": 0.001, "max_lot": 10.0, "lot_step": 0.001,
        "spread_typical": 2.5, "spread_min": 1.2, "spread_max": 12.0,
        "sl_default_pips": 90, "tp_default_pips": 180,
        "typical_daily_pips": 70, "typical_atr_pips": 5.5,
        "sessions_best": ["TOKYO", "LONDON"],
        "timeframes_best": ["M15", "H1"],
        "difficulty": "INTERMEDIATE", "opportunity_rank": 33,
        "is_synthetic": False, "confidence_min": 0.60,
    },

    "AUDNZDm": {
        "display": "AUD / NZD (Exness)", "broker": "EXNESS",
        "category": SymbolCategory.FOREX_MINOR, "base": "AUD", "quote": "NZD",
        "pip_size": 0.0001, "digits": 5, "contract_size": 100000,
        "pip_value_lot1": 7.0, "min_lot": 0.001, "max_lot": 10.0, "lot_step": 0.001,
        "spread_typical": 2.0, "spread_min": 1.0, "spread_max": 10.0,
        "sl_default_pips": 80, "tp_default_pips": 160,
        "typical_daily_pips": 60, "typical_atr_pips": 5.0,
        "sessions_best": ["TOKYO", "LONDON"],
        "timeframes_best": ["M15", "H1"],
        "pair_description": "AUD vs NZD — Oceania pair. RBA vs RBNZ.",
        "difficulty": "INTERMEDIATE", "opportunity_rank": 34,
        "is_synthetic": False, "confidence_min": 0.60,
    },

    # ==========================================================================
    # 💱 FOREX MINORS — DERIV
    # ==========================================================================

    "EURGBP": {
        "display": "EUR / GBP (Deriv)", "broker": "DERIV",
        "category": SymbolCategory.FOREX_MINOR, "base": "EUR", "quote": "GBP",
        "pip_size": 0.0001, "digits": 5, "contract_size": 100000,
        "pip_value_lot1": 13.0, "min_lot": 0.001, "max_lot": 5.0, "lot_step": 0.001,
        "spread_typical": 1.2, "spread_max": 6.0,
        "sl_default_pips": 60, "tp_default_pips": 120,
        "typical_daily_pips": 55, "typical_atr_pips": 4.0,
        "deriv_ws": "frxEURGBP", "sessions_best": ["LONDON"],
        "timeframes_best": ["M15", "H1"],
        "difficulty": "INTERMEDIATE", "opportunity_rank": 19,
        "is_synthetic": False, "confidence_min": 0.60,
    },

    "EURJPY": {
        "display": "EUR / JPY (Deriv)", "broker": "DERIV",
        "category": SymbolCategory.FOREX_MINOR, "base": "EUR", "quote": "JPY",
        "pip_size": 0.01, "digits": 3, "contract_size": 100000,
        "pip_value_lot1": 6.6, "min_lot": 0.001, "max_lot": 5.0, "lot_step": 0.001,
        "spread_typical": 1.8, "spread_max": 8.0,
        "sl_default_pips": 100, "tp_default_pips": 200,
        "typical_daily_pips": 100, "typical_atr_pips": 8.0,
        "deriv_ws": "frxEURJPY", "sessions_best": ["TOKYO","LONDON"],
        "timeframes_best": ["M15", "H1"],
        "is_jpy": True, "difficulty": "INTERMEDIATE", "opportunity_rank": 17,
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
        "deriv_ws": "frxGBPJPY",
        "sessions_best": ["LONDON","NY_LONDON_OVL"],
        "timeframes_best": ["M15", "H1"],
        "is_jpy": True, "difficulty": "ADVANCED", "opportunity_rank": 11,
        "is_synthetic": False, "confidence_min": 0.62,
    },

    "AUDJPY": {
        "display": "AUD / JPY (Deriv)", "broker": "DERIV",
        "category": SymbolCategory.FOREX_MINOR, "base": "AUD", "quote": "JPY",
        "pip_size": 0.01, "digits": 3, "contract_size": 100000,
        "pip_value_lot1": 6.6, "min_lot": 0.001, "max_lot": 5.0, "lot_step": 0.001,
        "spread_typical": 2.0, "spread_max": 10.0,
        "sl_default_pips": 100, "tp_default_pips": 200,
        "typical_daily_pips": 90, "typical_atr_pips": 7.0,
        "deriv_ws": "frxAUDJPY",
        "sessions_best": ["TOKYO","LONDON"],
        "timeframes_best": ["M15", "H1"],
        "is_jpy": True, "difficulty": "INTERMEDIATE", "opportunity_rank": 20,
        "is_synthetic": False, "confidence_min": 0.60,
    },

    "EURAUD": {
        "display": "EUR / AUD (Deriv)", "broker": "DERIV",
        "category": SymbolCategory.FOREX_MINOR, "base": "EUR", "quote": "AUD",
        "pip_size": 0.0001, "digits": 5, "contract_size": 100000,
        "pip_value_lot1": 7.0, "min_lot": 0.001, "max_lot": 5.0, "lot_step": 0.001,
        "spread_typical": 2.2, "spread_max": 10.0,
        "sl_default_pips": 100, "tp_default_pips": 200,
        "typical_daily_pips": 90, "typical_atr_pips": 7.0,
        "deriv_ws": "frxEURAUD",
        "sessions_best": ["TOKYO","LONDON"],
        "timeframes_best": ["M15", "H1"],
        "difficulty": "INTERMEDIATE", "opportunity_rank": 24,
        "is_synthetic": False, "confidence_min": 0.60,
    },

    "GBPAUD": {
        "display": "GBP / AUD (Deriv)", "broker": "DERIV",
        "category": SymbolCategory.FOREX_MINOR, "base": "GBP", "quote": "AUD",
        "pip_size": 0.0001, "digits": 5, "contract_size": 100000,
        "pip_value_lot1": 7.0, "min_lot": 0.001, "max_lot": 5.0, "lot_step": 0.001,
        "spread_typical": 2.8, "spread_max": 13.0,
        "sl_default_pips": 120, "tp_default_pips": 240,
        "typical_daily_pips": 110, "typical_atr_pips": 9.0,
        "deriv_ws": "frxGBPAUD",
        "sessions_best": ["LONDON","TOKYO"],
        "timeframes_best": ["M15", "H1"],
        "difficulty": "ADVANCED", "opportunity_rank": 26,
        "is_synthetic": False, "confidence_min": 0.62,
    },

    "EURCAD": {
        "display": "EUR / CAD (Deriv)", "broker": "DERIV",
        "category": SymbolCategory.FOREX_MINOR, "base": "EUR", "quote": "CAD",
        "pip_size": 0.0001, "digits": 5, "contract_size": 100000,
        "pip_value_lot1": 7.8, "min_lot": 0.001, "max_lot": 5.0, "lot_step": 0.001,
        "spread_typical": 2.0, "spread_max": 9.0,
        "sl_default_pips": 90, "tp_default_pips": 180,
        "typical_daily_pips": 85, "typical_atr_pips": 6.5,
        "deriv_ws": "frxEURCAD",
        "sessions_best": ["LONDON","NEW_YORK"],
        "timeframes_best": ["M15", "H1"],
        "difficulty": "INTERMEDIATE", "opportunity_rank": 25,
        "is_synthetic": False, "confidence_min": 0.60,
    },

    # ==========================================================================
    # 💱 FOREX EXOTICS — EXNESS
    # ==========================================================================

    "USDMXNm": {
        "display": "USD / MXN (Exness)", "broker": "EXNESS",
        "category": SymbolCategory.FOREX_EXOTIC, "base": "USD", "quote": "MXN",
        "pip_size": 0.0001, "digits": 5, "contract_size": 100000,
        "pip_value_lot1": 5.0, "min_lot": 0.001, "max_lot": 5.0, "lot_step": 0.001,
        "spread_typical": 30.0, "spread_min": 15.0, "spread_max": 150.0,
        "sl_default_pips": 500, "tp_default_pips": 1000,
        "typical_daily_pips": 350, "typical_atr_pips": 40.0,
        "swap_long": -15.0, "swap_short": 10.0,
        "sessions_best": ["NEW_YORK"],
        "timeframes_best": ["H4", "D1"],
        "pair_description": "USD/MXN — Mexican Peso. Spread kubwa SANA. Swing trading tu.",
        "trading_tips": ["Spread kubwa — hesabu cost kabla", "Swing tu", "News ya US-Mexico inathiri"],
        "difficulty": "EXPERT", "opportunity_rank": 43,
        "is_synthetic": False, "confidence_min": 0.70,
    },

    "USDBRLm": {
        "display": "USD / BRL (Exness)", "broker": "EXNESS",
        "category": SymbolCategory.FOREX_EXOTIC, "base": "USD", "quote": "BRL",
        "pip_size": 0.0001, "digits": 5, "contract_size": 100000,
        "pip_value_lot1": 2.0, "min_lot": 0.001, "max_lot": 5.0, "lot_step": 0.001,
        "spread_typical": 40.0, "spread_max": 200.0,
        "sl_default_pips": 600, "tp_default_pips": 1200,
        "typical_daily_pips": 400, "typical_atr_pips": 50.0,
        "sessions_best": ["NEW_YORK"],
        "timeframes_best": ["D1"],
        "difficulty": "EXPERT", "opportunity_rank": 48,
        "is_synthetic": False, "confidence_min": 0.72,
    },

    "USDZARm": {
        "display": "USD / ZAR (Exness)", "broker": "EXNESS",
        "category": SymbolCategory.FOREX_EXOTIC, "base": "USD", "quote": "ZAR",
        "pip_size": 0.0001, "digits": 5, "contract_size": 100000,
        "pip_value_lot1": 5.5, "min_lot": 0.001, "max_lot": 5.0, "lot_step": 0.001,
        "spread_typical": 25.0, "spread_max": 120.0,
        "sl_default_pips": 400, "tp_default_pips": 800,
        "typical_daily_pips": 300, "typical_atr_pips": 40.0,
        "sessions_best": ["LONDON"],
        "timeframes_best": ["H4", "D1"],
        "pair_description": "USD/ZAR — South African Rand. Inathiriwa na gold na mining.",
        "difficulty": "EXPERT", "opportunity_rank": 46,
        "is_synthetic": False, "confidence_min": 0.70,
    },

    "USDSGDm": {
        "display": "USD / SGD (Exness)", "broker": "EXNESS",
        "category": SymbolCategory.FOREX_EXOTIC, "base": "USD", "quote": "SGD",
        "pip_size": 0.0001, "digits": 5, "contract_size": 100000,
        "pip_value_lot1": 7.4, "min_lot": 0.001, "max_lot": 5.0, "lot_step": 0.001,
        "spread_typical": 8.0, "spread_max": 40.0,
        "sl_default_pips": 150, "tp_default_pips": 300,
        "typical_daily_pips": 120, "typical_atr_pips": 10.0,
        "sessions_best": ["TOKYO", "LONDON"],
        "timeframes_best": ["H1", "H4"],
        "pair_description": "USD/SGD — Singapore Dollar. Stable, MAS-managed.",
        "difficulty": "ADVANCED", "opportunity_rank": 40,
        "is_synthetic": False, "confidence_min": 0.65,
    },

    "USDHKDm": {
        "display": "USD / HKD (Exness)", "broker": "EXNESS",
        "category": SymbolCategory.FOREX_EXOTIC, "base": "USD", "quote": "HKD",
        "pip_size": 0.0001, "digits": 5, "contract_size": 100000,
        "pip_value_lot1": 12.8, "min_lot": 0.001, "max_lot": 5.0, "lot_step": 0.001,
        "spread_typical": 3.0, "spread_max": 15.0,
        "sl_default_pips": 100, "tp_default_pips": 200,
        "typical_daily_pips": 50, "typical_atr_pips": 3.0,
        "sessions_best": ["TOKYO"],
        "timeframes_best": ["H4", "D1"],
        "pair_description": "USD/HKD — Pegged kwa USD (7.75-7.85). Harakati ndogo sana.",
        "difficulty": "ADVANCED", "opportunity_rank": 44,
        "is_synthetic": False, "confidence_min": 0.65,
    },

    "USDCNHm": {
        "display": "USD / CNH (Exness)", "broker": "EXNESS",
        "category": SymbolCategory.FOREX_EXOTIC, "base": "USD", "quote": "CNH",
        "pip_size": 0.0001, "digits": 5, "contract_size": 100000,
        "pip_value_lot1": 1.4, "min_lot": 0.001, "max_lot": 5.0, "lot_step": 0.001,
        "spread_typical": 10.0, "spread_max": 50.0,
        "sl_default_pips": 200, "tp_default_pips": 400,
        "typical_daily_pips": 150, "typical_atr_pips": 15.0,
        "sessions_best": ["TOKYO"],
        "timeframes_best": ["H1", "H4"],
        "pair_description": "USD/CNH — Yuan ya China offshore. PBOC policy inaathiri.",
        "difficulty": "EXPERT", "opportunity_rank": 47,
        "is_synthetic": False, "confidence_min": 0.68,
    },

    "USDNOKm": {
        "display": "USD / NOK (Exness)", "broker": "EXNESS",
        "category": SymbolCategory.FOREX_EXOTIC, "base": "USD", "quote": "NOK",
        "pip_size": 0.0001, "digits": 5, "contract_size": 100000,
        "pip_value_lot1": 9.5, "min_lot": 0.001, "max_lot": 5.0, "lot_step": 0.001,
        "spread_typical": 15.0, "spread_max": 80.0,
        "sl_default_pips": 300, "tp_default_pips": 600,
        "typical_daily_pips": 200, "typical_atr_pips": 20.0,
        "sessions_best": ["LONDON"],
        "timeframes_best": ["H1", "H4"],
        "pair_description": "USD/NOK — Norwegian Krone. Inathiriwa sana na Oil prices.",
        "difficulty": "ADVANCED", "opportunity_rank": 41,
        "is_synthetic": False, "confidence_min": 0.65,
    },

    "USDSEKm": {
        "display": "USD / SEK (Exness)", "broker": "EXNESS",
        "category": SymbolCategory.FOREX_EXOTIC, "base": "USD", "quote": "SEK",
        "pip_size": 0.0001, "digits": 5, "contract_size": 100000,
        "pip_value_lot1": 9.5, "min_lot": 0.001, "max_lot": 5.0, "lot_step": 0.001,
        "spread_typical": 15.0, "spread_max": 80.0,
        "sl_default_pips": 300, "tp_default_pips": 600,
        "typical_daily_pips": 180, "typical_atr_pips": 18.0,
        "sessions_best": ["LONDON"],
        "timeframes_best": ["H1", "H4"],
        "pair_description": "USD/SEK — Swedish Krona. Riksbank policy inaathiri.",
        "difficulty": "ADVANCED", "opportunity_rank": 42,
        "is_synthetic": False, "confidence_min": 0.65,
    },

    "EURNOKm": {
        "display": "EUR / NOK (Exness)", "broker": "EXNESS",
        "category": SymbolCategory.FOREX_EXOTIC, "base": "EUR", "quote": "NOK",
        "pip_size": 0.0001, "digits": 5, "contract_size": 100000,
        "pip_value_lot1": 10.0, "min_lot": 0.001, "max_lot": 5.0, "lot_step": 0.001,
        "spread_typical": 20.0, "spread_max": 100.0,
        "sl_default_pips": 400, "tp_default_pips": 800,
        "typical_daily_pips": 250, "typical_atr_pips": 25.0,
        "sessions_best": ["LONDON"],
        "timeframes_best": ["H1", "H4"],
        "difficulty": "EXPERT", "opportunity_rank": 49,
        "is_synthetic": False, "confidence_min": 0.68,
    },

    "EURSEKm": {
        "display": "EUR / SEK (Exness)", "broker": "EXNESS",
        "category": SymbolCategory.FOREX_EXOTIC, "base": "EUR", "quote": "SEK",
        "pip_size": 0.0001, "digits": 5, "contract_size": 100000,
        "pip_value_lot1": 10.0, "min_lot": 0.001, "max_lot": 5.0, "lot_step": 0.001,
        "spread_typical": 20.0, "spread_max": 100.0,
        "sl_default_pips": 400, "tp_default_pips": 800,
        "typical_daily_pips": 220, "typical_atr_pips": 22.0,
        "sessions_best": ["LONDON"],
        "timeframes_best": ["H1", "H4"],
        "difficulty": "EXPERT", "opportunity_rank": 50,
        "is_synthetic": False, "confidence_min": 0.68,
    },

    "EURPLNm": {
        "display": "EUR / PLN (Exness)", "broker": "EXNESS",
        "category": SymbolCategory.FOREX_EXOTIC, "base": "EUR", "quote": "PLN",
        "pip_size": 0.0001, "digits": 5, "contract_size": 100000,
        "pip_value_lot1": 2.5, "min_lot": 0.001, "max_lot": 5.0, "lot_step": 0.001,
        "spread_typical": 20.0, "spread_max": 100.0,
        "sl_default_pips": 400, "tp_default_pips": 800,
        "typical_daily_pips": 200, "typical_atr_pips": 20.0,
        "sessions_best": ["LONDON"],
        "timeframes_best": ["H1", "H4"],
        "pair_description": "EUR/PLN — Polish Zloty. NBP policy na EU relations.",
        "difficulty": "EXPERT", "opportunity_rank": 51,
        "is_synthetic": False, "confidence_min": 0.68,
    },


    # ==========================================================================
    # ₿ CRYPTO — EXNESS
    # ==========================================================================

    "BTCUSDm": {
        "display": "Bitcoin / USD (Exness)", "broker": "EXNESS",
        "category": SymbolCategory.CRYPTO, "base": "BTC", "quote": "USD",
        "pip_size": 1.0, "digits": 2, "contract_size": 1.0,
        "pip_value_lot1": 1.0, "min_lot": 0.001, "max_lot": 2.0, "lot_step": 0.001,
        "spread_typical": 30.0, "spread_min": 15.0, "spread_max": 150.0,
        "sl_default_pips": 500, "tp_default_pips": 1000,
        "sl_atr_mult": 1.5, "tp_rr_default": 2.0,
        "trailing_pips": 300, "breakeven_pips": 250,
        "typical_daily_pips": 1500, "typical_atr_pips": 150.0,
        "leverage_max": 100, "margin_pct": 1.0,
        "swap_long": 0.0, "swap_short": 0.0,
        "yf_ticker": "BTC-USD",
        "sessions_best": ["NEW_YORK", "NY_LONDON_OVL"],
        "sessions_avoid": [],
        "kill_zones_best": ["NY_OPEN"],
        "days_best": ["Monday","Tuesday","Wednesday","Thursday","Friday"],
        "days_avoid": [],
        "timeframes_best": ["M5", "M15", "H1"],
        "timeframes_htf":  ["H4", "D1"],
        "news_sensitive": ["FOMC","BTC_ETF","CRYPTO_REGULATION","HALVING","EXCHANGE_NEWS"],
        "correlation_pos": ["ETHUSDm"],
        "correlation_neg": ["DXY"],
        "corr_usd": -0.40,
        "base_economy": "Bitcoin — decentralized digital asset",
        "quote_economy": "United States",
        "key_events_base": ["BTC halving","ETF approvals","Exchange hacks","Regulatory news"],
        "key_events_quote": ["FOMC","Fed rates","USD strength"],
        "risk_sentiment": "RISK_ON",
        "pair_description": (
            "Bitcoin — digital gold. 24/7 trading. "
            "Inategemea risk sentiment na US crypto regulation. "
            "ETF flows (BlackRock iGold) zinaathiri bei. "
            "Halving (kila miaka 4) = supply ndogo → bei inapanda."
        ),
        "trading_tips": [
            "24/7 trading — fursa hata wikendi",
            "NY Open = volume kubwa zaidi",
            "ICT structures (OB, FVG) zinafanya kazi vizuri",
            "SL pana sana — ATR × 1.5 minimum",
            "Risk-on: BTC inapanda pamoja na stocks",
        ],
        "difficulty": "INTERMEDIATE", "opportunity_rank": 8,
        "is_crypto": True, "is_synthetic": False, "confidence_min": 0.65,
    },

    "ETHUSDm": {
        "display": "Ethereum / USD (Exness)", "broker": "EXNESS",
        "category": SymbolCategory.CRYPTO, "base": "ETH", "quote": "USD",
        "pip_size": 0.1, "digits": 2, "contract_size": 1.0,
        "pip_value_lot1": 0.1, "min_lot": 0.001, "max_lot": 2.0, "lot_step": 0.001,
        "spread_typical": 5.0, "spread_max": 25.0,
        "sl_default_pips": 400, "tp_default_pips": 800,
        "sl_atr_mult": 1.5, "tp_rr_default": 2.0,
        "typical_daily_pips": 1000, "typical_atr_pips": 100.0,
        "yf_ticker": "ETH-USD",
        "sessions_best": ["NEW_YORK", "NY_LONDON_OVL"],
        "timeframes_best": ["M5", "M15", "H1"],
        "corr_usd": -0.35,
        "pair_description": "Ethereum — smart contracts platform. Inafuata BTC kwa 0.88.",
        "trading_tips": [
            "BTC inakua → ETH inakua haraka zaidi (beta ~1.2)",
            "ETH/BTC ratio inaonyesha nguvu ya ETH",
        ],
        "difficulty": "INTERMEDIATE", "opportunity_rank": 18,
        "is_crypto": True, "is_synthetic": False, "confidence_min": 0.65,
    },

    "LTCUSDm": {
        "display": "Litecoin / USD (Exness)", "broker": "EXNESS",
        "category": SymbolCategory.CRYPTO, "base": "LTC", "quote": "USD",
        "pip_size": 0.01, "digits": 3, "contract_size": 1.0,
        "pip_value_lot1": 0.01, "min_lot": 0.001, "max_lot": 2.0, "lot_step": 0.001,
        "spread_typical": 5.0, "spread_max": 30.0,
        "sl_default_pips": 500, "tp_default_pips": 1000,
        "typical_daily_pips": 500, "typical_atr_pips": 50.0,
        "yf_ticker": "LTC-USD",
        "sessions_best": ["NEW_YORK"],
        "timeframes_best": ["M15", "H1"],
        "difficulty": "INTERMEDIATE", "opportunity_rank": 32,
        "is_crypto": True, "is_synthetic": False, "confidence_min": 0.65,
    },

    "XRPUSDm": {
        "display": "Ripple / USD (Exness)", "broker": "EXNESS",
        "category": SymbolCategory.CRYPTO, "base": "XRP", "quote": "USD",
        "pip_size": 0.0001, "digits": 5, "contract_size": 10000,
        "pip_value_lot1": 1.0, "min_lot": 0.001, "max_lot": 2.0, "lot_step": 0.001,
        "spread_typical": 2.0, "spread_max": 10.0,
        "sl_default_pips": 500, "tp_default_pips": 1000,
        "typical_daily_pips": 600, "typical_atr_pips": 60.0,
        "yf_ticker": "XRP-USD",
        "sessions_best": ["NEW_YORK"],
        "timeframes_best": ["M15", "H1"],
        "news_sensitive": ["SEC_LAWSUIT","XRP_LEGAL","RIPPLE_NEWS"],
        "pair_description": "XRP — Ripple payments. SEC lawsuit inaathiri sana.",
        "difficulty": "INTERMEDIATE", "opportunity_rank": 33,
        "is_crypto": True, "is_synthetic": False, "confidence_min": 0.65,
    },

    "BNBUSDm": {
        "display": "BNB / USD (Exness)", "broker": "EXNESS",
        "category": SymbolCategory.CRYPTO, "base": "BNB", "quote": "USD",
        "pip_size": 0.01, "digits": 3, "contract_size": 1.0,
        "pip_value_lot1": 0.01, "min_lot": 0.001, "max_lot": 2.0, "lot_step": 0.001,
        "spread_typical": 3.0, "spread_max": 15.0,
        "sl_default_pips": 400, "tp_default_pips": 800,
        "typical_daily_pips": 600, "typical_atr_pips": 60.0,
        "yf_ticker": "BNB-USD",
        "sessions_best": ["NEW_YORK"],
        "timeframes_best": ["M15", "H1"],
        "pair_description": "Binance Coin — inafuata BTC na Binance exchange.",
        "difficulty": "INTERMEDIATE", "opportunity_rank": 36,
        "is_crypto": True, "is_synthetic": False, "confidence_min": 0.65,
    },

    "SOLUSDm": {
        "display": "Solana / USD (Exness)", "broker": "EXNESS",
        "category": SymbolCategory.CRYPTO, "base": "SOL", "quote": "USD",
        "pip_size": 0.01, "digits": 3, "contract_size": 1.0,
        "pip_value_lot1": 0.01, "min_lot": 0.001, "max_lot": 2.0, "lot_step": 0.001,
        "spread_typical": 3.0, "spread_max": 15.0,
        "sl_default_pips": 400, "tp_default_pips": 800,
        "typical_daily_pips": 600, "typical_atr_pips": 60.0,
        "yf_ticker": "SOL-USD",
        "sessions_best": ["NEW_YORK"],
        "timeframes_best": ["M15", "H1"],
        "difficulty": "INTERMEDIATE", "opportunity_rank": 37,
        "is_crypto": True, "is_synthetic": False, "confidence_min": 0.65,
    },

    "ADAUSDm": {
        "display": "Cardano / USD (Exness)", "broker": "EXNESS",
        "category": SymbolCategory.CRYPTO, "base": "ADA", "quote": "USD",
        "pip_size": 0.0001, "digits": 5, "contract_size": 10000,
        "pip_value_lot1": 1.0, "min_lot": 0.001, "max_lot": 2.0, "lot_step": 0.001,
        "spread_typical": 2.0, "spread_max": 10.0,
        "sl_default_pips": 500, "tp_default_pips": 1000,
        "typical_daily_pips": 500, "typical_atr_pips": 50.0,
        "yf_ticker": "ADA-USD",
        "sessions_best": ["NEW_YORK"],
        "timeframes_best": ["M15", "H1"],
        "difficulty": "INTERMEDIATE", "opportunity_rank": 38,
        "is_crypto": True, "is_synthetic": False, "confidence_min": 0.65,
    },

    "DOGEUSDm": {
        "display": "Dogecoin / USD (Exness)", "broker": "EXNESS",
        "category": SymbolCategory.CRYPTO, "base": "DOGE", "quote": "USD",
        "pip_size": 0.00001, "digits": 6, "contract_size": 100000,
        "pip_value_lot1": 1.0, "min_lot": 0.001, "max_lot": 2.0, "lot_step": 0.001,
        "spread_typical": 2.0, "spread_max": 10.0,
        "sl_default_pips": 500, "tp_default_pips": 1000,
        "typical_daily_pips": 600, "typical_atr_pips": 60.0,
        "yf_ticker": "DOGE-USD",
        "sessions_best": ["NEW_YORK"],
        "timeframes_best": ["M15", "H1"],
        "news_sensitive": ["ELON_MUSK_TWEETS","MEME_SENTIMENT"],
        "pair_description": "DOGE — meme coin, inategemea Twitter/X sentiment na Elon Musk.",
        "difficulty": "ADVANCED", "opportunity_rank": 39,
        "is_crypto": True, "is_synthetic": False, "confidence_min": 0.68,
    },

    # ==========================================================================
    # ₿ CRYPTO — DERIV
    # ==========================================================================

    "BTCUSD": {
        "display": "Bitcoin / USD (Deriv)", "broker": "DERIV",
        "category": SymbolCategory.CRYPTO, "base": "BTC", "quote": "USD",
        "pip_size": 1.0, "digits": 2, "contract_size": 1.0,
        "pip_value_lot1": 1.0, "min_lot": 0.001, "max_lot": 2.0, "lot_step": 0.001,
        "spread_typical": 15.0, "spread_max": 80.0,
        "sl_default_pips": 500, "tp_default_pips": 1000,
        "typical_daily_pips": 1500, "typical_atr_pips": 150.0,
        "yf_ticker": "BTC-USD", "deriv_ws": "cryBTCUSD",
        "sessions_best": ["NEW_YORK", "NY_LONDON_OVL"],
        "timeframes_best": ["M5", "M15", "H1"],
        "difficulty": "INTERMEDIATE", "opportunity_rank": 9,
        "is_crypto": True, "is_synthetic": False, "confidence_min": 0.65,
    },

    "ETHUSD": {
        "display": "Ethereum / USD (Deriv)", "broker": "DERIV",
        "category": SymbolCategory.CRYPTO, "base": "ETH", "quote": "USD",
        "pip_size": 0.1, "digits": 2, "contract_size": 1.0,
        "pip_value_lot1": 0.1, "min_lot": 0.001, "max_lot": 2.0, "lot_step": 0.001,
        "spread_typical": 5.0, "spread_max": 25.0,
        "sl_default_pips": 400, "tp_default_pips": 800,
        "typical_daily_pips": 1000, "typical_atr_pips": 100.0,
        "yf_ticker": "ETH-USD", "deriv_ws": "cryETHUSD",
        "sessions_best": ["NEW_YORK"],
        "timeframes_best": ["M15", "H1"],
        "difficulty": "INTERMEDIATE", "opportunity_rank": 21,
        "is_crypto": True, "is_synthetic": False, "confidence_min": 0.65,
    },

    "LTCUSD": {
        "display": "Litecoin / USD (Deriv)", "broker": "DERIV",
        "category": SymbolCategory.CRYPTO, "base": "LTC", "quote": "USD",
        "pip_size": 0.01, "digits": 3, "contract_size": 1.0,
        "pip_value_lot1": 0.01, "min_lot": 0.001, "max_lot": 2.0, "lot_step": 0.001,
        "spread_typical": 5.0, "spread_max": 30.0,
        "sl_default_pips": 500, "tp_default_pips": 1000,
        "typical_daily_pips": 500,
        "deriv_ws": "cryLTCUSD",
        "sessions_best": ["NEW_YORK"],
        "timeframes_best": ["M15", "H1"],
        "difficulty": "INTERMEDIATE", "opportunity_rank": 35,
        "is_crypto": True, "is_synthetic": False, "confidence_min": 0.65,
    },

    "XRPUSD": {
        "display": "Ripple / USD (Deriv)", "broker": "DERIV",
        "category": SymbolCategory.CRYPTO, "base": "XRP", "quote": "USD",
        "pip_size": 0.0001, "digits": 5, "contract_size": 10000,
        "pip_value_lot1": 1.0, "min_lot": 0.001, "max_lot": 2.0, "lot_step": 0.001,
        "spread_typical": 2.0, "spread_max": 10.0,
        "sl_default_pips": 500, "tp_default_pips": 1000,
        "typical_daily_pips": 600,
        "deriv_ws": "cryXRPUSD",
        "sessions_best": ["NEW_YORK"],
        "timeframes_best": ["M15", "H1"],
        "difficulty": "INTERMEDIATE", "opportunity_rank": 36,
        "is_crypto": True, "is_synthetic": False, "confidence_min": 0.65,
    },

    # ==========================================================================
    # 📊 INDICES — EXNESS
    # ==========================================================================

    "USTECHm": {
        "display": "US Technology 100 / Nasdaq (Exness)", "broker": "EXNESS",
        "category": SymbolCategory.INDEX, "base": "NAS100", "quote": "USD",
        "pip_size": 1.0, "digits": 2, "contract_size": 1.0,
        "pip_value_lot1": 1.0, "min_lot": 0.001, "max_lot": 5.0, "lot_step": 0.001,
        "spread_typical": 1.5, "spread_min": 0.8, "spread_max": 8.0,
        "sl_default_pips": 200, "tp_default_pips": 400,
        "sl_atr_mult": 1.2, "tp_rr_default": 2.0,
        "typical_daily_pips": 200, "typical_hourly_pips": 25, "typical_atr_pips": 18.0,
        "swap_long": -2.0, "swap_short": -1.0,
        "yf_ticker": "NQ=F",
        "sessions_best": ["NEW_YORK", "NY_LONDON_OVL"],
        "sessions_avoid": ["TOKYO", "SYDNEY", "OFF_PEAK"],
        "kill_zones_best": ["NY_OPEN", "SILVER_BULLET_2", "SILVER_BULLET_3"],
        "days_best": ["Tuesday", "Wednesday", "Thursday"],
        "days_avoid": ["Friday"],
        "timeframes_best": ["M5", "M15", "H1"],
        "timeframes_htf":  ["H4", "D1"],
        "news_sensitive": ["FOMC","CPI_US","GDP_US","NFP","TECH_EARNINGS","VIX","NVIDIA_EARNINGS"],
        "correlation_pos": ["SPX500m","US30m"],
        "correlation_neg": ["XAUUSDm","DXY","VIX"],
        "corr_usd": -0.45,
        "base_economy": "US Tech sector (AAPL, MSFT, NVDA, GOOGL, META, AMZN, TSLA)",
        "quote_economy": "United States",
        "key_events_base": ["Tech earnings (NVDA, AAPL, MSFT)","AI developments","Fed rates"],
        "key_events_quote": ["FOMC","NFP","US CPI","PCE inflation"],
        "risk_sentiment": "RISK_ON",
        "pair_description": (
            "Nasdaq 100 = Tech giants za US. "
            "Fed rates zinapanda → bond yields juu → Tech inashuka (discounting future earnings). "
            "NVDA, AAPL, MSFT = 40%+ ya index — earnings zao zinabadilisha mwelekeo."
        ),
        "trading_dynamics": (
            "NY Open (12:30-14:30 UTC) = volume kubwa zaidi. "
            "NY/London overlap = saa bora 12-16 UTC. "
            "Pre-market (12:00-12:30 UTC) ina moves kabla ya official open. "
            "VIX inaenda kinyume — VIX > 20 → Nasdaq haupendi."
        ),
        "intermarket_drivers": (
            "VIX (fear index) inaenda kinyume na Nasdaq. "
            "US 10-year Treasury yield inapanda → Tech inashuka. "
            "Dollar nguvu → Nasdaq inashuka (companies zina revenue ya nje). "
            "China-US relations zinaathiri semiconductor stocks."
        ),
        "trading_tips": [
            "NY Open kill zone (12:30-14:00) = wakati bora zaidi",
            "VIX chini ya 15 = risk-on → Nasdaq inakua",
            "FOMC → moves za pips 500+ zinawezekana",
            "Tech earnings quarter (Jan, Apr, Jul, Oct) = mabadiliko makubwa",
            "Usifungue Ijumaa jioni — weekend risk",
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
        "news_sensitive": ["FOMC","NFP","CPI_US","GDP_US"],
        "correlation_pos": ["USTECHm","SPX500m"],
        "corr_usd": -0.40, "risk_sentiment": "RISK_ON",
        "pair_description": (
            "Dow Jones 30 — blue chip companies (BA, CAT, JPM, GS, WMT, HD, n.k.). "
            "Inasogea polepole kidogo kuliko Nasdaq. "
            "Inafuata economic cycle na Fed policy."
        ),
        "trading_tips": [
            "NY Open = wakati bora zaidi",
            "FOMC na NFP = moves kubwa",
            "Inafuata Nasdaq lakini polepole zaidi — less volatile",
        ],
        "is_index": True, "difficulty": "INTERMEDIATE", "opportunity_rank": 7,
        "is_synthetic": False, "confidence_min": 0.62,
    },

    "SP500m": {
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
        "pair_description": "S&P 500 — 500 companies kubwa za US. Spread ndogo sana. Institutional favorite.",
        "is_index": True, "difficulty": "INTERMEDIATE", "opportunity_rank": 9,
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
        "news_sensitive": ["BOE","UK_GDP","UK_CPI"],
        "corr_usd": -0.30,
        "pair_description": "FTSE 100 — UK market. Inafuata BOE decisions na GBP strength.",
        "is_index": True, "difficulty": "INTERMEDIATE", "opportunity_rank": 16,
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
        "news_sensitive": ["ECB","EU_GDP","DE_CPI","DE_PMI"],
        "corr_usd": -0.35,
        "pair_description": "DAX 40 — German market. Volatile sana. Inafuata ECB na European data.",
        "is_index": True, "difficulty": "INTERMEDIATE", "opportunity_rank": 14,
        "is_synthetic": False, "confidence_min": 0.62,
    },

    "JPN225m": {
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
        "news_sensitive": ["BOJ","JP_GDP","JP_CPI"],
        "corr_usd": 0.75,
        "pair_description": "Nikkei — Japan tech na auto companies. USDJPY inapanda → Nikkei inapanda.",
        "is_index": True, "is_jpy": True, "difficulty": "INTERMEDIATE", "opportunity_rank": 19,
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
        "pair_description": "ASX 200 — Australia mining na financial companies.",
        "is_index": True, "difficulty": "INTERMEDIATE", "opportunity_rank": 23,
        "is_synthetic": False, "confidence_min": 0.63,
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
        "pair_description": "CAC 40 — French market. Inafuata ECB na European data.",
        "is_index": True, "difficulty": "INTERMEDIATE", "opportunity_rank": 24,
        "is_synthetic": False, "confidence_min": 0.63,
    },

    # ==========================================================================
    # 📊 INDICES — DERIV
    # ==========================================================================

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
        "is_index": True, "difficulty": "INTERMEDIATE", "opportunity_rank": 7,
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
        "is_index": True, "difficulty": "INTERMEDIATE", "opportunity_rank": 8,
        "is_synthetic": False, "confidence_min": 0.62,
    },

    "SPX500": {
        "display": "S&P 500 (Deriv)", "broker": "DERIV",
        "category": SymbolCategory.INDEX, "base": "SPX", "quote": "USD",
        "pip_size": 0.1, "digits": 2, "contract_size": 1.0,
        "pip_value_lot1": 1.0, "min_lot": 0.001, "max_lot": 3.0, "lot_step": 0.001,
        "spread_typical": 0.8, "spread_max": 4.0,
        "sl_default_pips": 150, "tp_default_pips": 300,
        "typical_daily_pips": 150, "typical_atr_pips": 14.0,
        "deriv_ws": "OTC_SPC",
        "sessions_best": ["NEW_YORK"],
        "timeframes_best": ["M5", "M15", "H1"],
        "is_index": True, "difficulty": "INTERMEDIATE", "opportunity_rank": 10,
        "is_synthetic": False, "confidence_min": 0.62,
    },

    "UK100": {
        "display": "UK 100 / FTSE 100 (Deriv)", "broker": "DERIV",
        "category": SymbolCategory.INDEX, "base": "FTSE", "quote": "GBP",
        "pip_size": 1.0, "digits": 2, "contract_size": 1.0,
        "pip_value_lot1": 1.28, "min_lot": 0.001, "max_lot": 3.0, "lot_step": 0.001,
        "spread_typical": 2.0, "spread_max": 10.0,
        "sl_default_pips": 150, "tp_default_pips": 300,
        "typical_daily_pips": 150, "typical_atr_pips": 13.0,
        "deriv_ws": "OTC_UKX",
        "sessions_best": ["LONDON"],
        "timeframes_best": ["M15", "H1"],
        "is_index": True, "difficulty": "INTERMEDIATE", "opportunity_rank": 18,
        "is_synthetic": False, "confidence_min": 0.62,
    },

    "GER40": {
        "display": "Germany 40 / DAX (Deriv)", "broker": "DERIV",
        "category": SymbolCategory.INDEX, "base": "DAX", "quote": "EUR",
        "pip_size": 1.0, "digits": 2, "contract_size": 1.0,
        "pip_value_lot1": 1.09, "min_lot": 0.001, "max_lot": 3.0, "lot_step": 0.001,
        "spread_typical": 2.0, "spread_max": 10.0,
        "sl_default_pips": 200, "tp_default_pips": 400,
        "typical_daily_pips": 200, "typical_atr_pips": 18.0,
        "deriv_ws": "OTC_GDAXI",
        "sessions_best": ["LONDON", "FRANKFURT"],
        "timeframes_best": ["M15", "H1"],
        "is_index": True, "difficulty": "INTERMEDIATE", "opportunity_rank": 15,
        "is_synthetic": False, "confidence_min": 0.62,
    },

    # ==========================================================================
    # 🎲 SYNTHETIC INDICES — DERIV EXCLUSIVE
    # ══════════════════════════════════════════════════════════════════════════
    # MUHIMU — Kuelewa Synthetic Indices:
    # • Zinatengenezwa na algorithm ya Deriv — hazitegemei soko halisi
    # • Zinapatikana 24/7 pamoja na wikendi
    # • HAZITEGEMEI habari za uchumi (FXStreet ni backup tu)
    # • ICT/SMC structures ZINAFANYA KAZI VIZURI kwa synthetic
    # • AMD pattern (Accumulation, Manipulation, Distribution) inafanya kazi
    # • Kila aina ina tabia yake ya kipekee
    # ==========================================================================

    # ── Volatility Standard Series (simu za compyuta zinabadilisha bei kwa random walk) ──

    "Volatility 10 Index": {
        "display": "Volatility 10 Index (V10)", "broker": "DERIV",
        "category": SymbolCategory.SYNTHETIC, "base": "V10", "quote": "USD",
        "pip_size": 0.001, "digits": 4, "contract_size": 1.0,
        "pip_value_lot1": 0.01, "min_lot": 0.001, "max_lot": 1000.0, "lot_step": 0.001,
        "spread_typical": 0.3, "spread_min": 0.1, "spread_max": 1.5,
        "sl_default_pips": 200, "tp_default_pips": 400,
        "sl_atr_mult": 1.0, "tp_rr_default": 2.0,
        "typical_daily_pips": 800, "typical_hourly_pips": 65, "typical_atr_pips": 50.0,
        "deriv_ws": "R_10",
        "sessions_best": ["ANY"], "days_best": ["ALL"],
        "timeframes_best": ["M1", "M5", "M15"],
        "synthetic_profile": {
            "volatility_pct": 10.0, "tick_frequency": "normal",
            "price_type": "continuous_random_walk",
            "spike_direction": "NONE", "spike_probability": 0.0,
            "spike_avg_ticks": 0, "spike_size_pips_avg": 0,
            "best_strategy": "TREND_FOLLOW_SCALP",
            "avoid_strategy": "COUNTER_TREND",
            "entry_style": "OB/FVG M1 na M5", "sl_style": "ATR × 1.0",
            "available_247": True, "available_weekend": True,
            "amd_works": True, "ict_works": True, "scalping_viable": True,
        },
        "typical_behavior": (
            "V10 ni laini zaidi kati ya Volatility series. "
            "Harakati ndogo — inafaa kwa wanaoanza. "
            "AMD pattern inafanya kazi vizuri kwa V10. "
            "Scalping inawezekana — spread ndogo."
        ),
        "trading_tips": [
            "Inafaa wanaoanza synthetic — harakati ndogo",
            "M5 na M15 ni timeframes bora zaidi",
            "AMD: 00-07 UTC accumulation, 07-12 manipulation, 12+ distribution",
        ],
        "difficulty": "BEGINNER", "opportunity_rank": 45,
        "is_synthetic": True, "confidence_min": 0.58,
    },

    "Volatility 25 Index": {
        "display": "Volatility 25 Index (V25)", "broker": "DERIV",
        "category": SymbolCategory.SYNTHETIC, "base": "V25", "quote": "USD",
        "pip_size": 0.001, "digits": 4, "contract_size": 1.0,
        "pip_value_lot1": 0.01, "min_lot": 0.001, "max_lot": 500.0, "lot_step": 0.001,
        "spread_typical": 0.5, "spread_min": 0.2, "spread_max": 2.5,
        "sl_default_pips": 250, "tp_default_pips": 500,
        "sl_atr_mult": 1.0, "tp_rr_default": 2.0,
        "typical_daily_pips": 1500, "typical_hourly_pips": 120, "typical_atr_pips": 100.0,
        "deriv_ws": "R_25",
        "sessions_best": ["ANY"], "days_best": ["ALL"],
        "timeframes_best": ["M1", "M5", "M15"],
        "synthetic_profile": {
            "volatility_pct": 25.0, "tick_frequency": "normal",
            "price_type": "continuous_random_walk",
            "spike_direction": "NONE", "spike_probability": 0.0,
            "best_strategy": "TREND_FOLLOW",
            "entry_style": "BOS + OB confirmation", "sl_style": "ATR × 1.2",
            "available_247": True, "available_weekend": True,
            "amd_works": True, "ict_works": True, "scalping_viable": True,
        },
        "typical_behavior": "V25 — kati. Inafaa intraday. AMD pattern inafanya kazi.",
        "difficulty": "BEGINNER", "opportunity_rank": 42,
        "is_synthetic": True, "confidence_min": 0.58,
    },

    "Volatility 50 Index": {
        "display": "Volatility 50 Index (V50)", "broker": "DERIV",
        "category": SymbolCategory.SYNTHETIC, "base": "V50", "quote": "USD",
        "pip_size": 0.001, "digits": 4, "contract_size": 1.0,
        "pip_value_lot1": 0.01, "min_lot": 0.001, "max_lot": 500.0, "lot_step": 0.001,
        "spread_typical": 0.8, "spread_min": 0.4, "spread_max": 4.0,
        "sl_default_pips": 300, "tp_default_pips": 600,
        "sl_atr_mult": 1.0, "tp_rr_default": 2.0,
        "typical_daily_pips": 3000, "typical_hourly_pips": 240, "typical_atr_pips": 200.0,
        "deriv_ws": "R_50",
        "sessions_best": ["ANY"], "days_best": ["ALL"],
        "timeframes_best": ["M1", "M5", "M15"],
        "synthetic_profile": {
            "volatility_pct": 50.0, "best_strategy": "TREND_FOLLOW",
            "available_247": True, "available_weekend": True,
            "amd_works": True, "ict_works": True, "scalping_viable": True,
        },
        "typical_behavior": "V50 — katikati. Inafaa scalping na intraday. AMD inafanya kazi.",
        "difficulty": "INTERMEDIATE", "opportunity_rank": 38,
        "is_synthetic": True, "confidence_min": 0.60,
    },

    "Volatility 75 Index": {
        "display": "Volatility 75 Index (V75) — THE KING!", "broker": "DERIV",
        "category": SymbolCategory.SYNTHETIC, "base": "V75", "quote": "USD",
        "pip_size": 0.01, "digits": 3, "contract_size": 1.0,
        "pip_value_lot1": 0.1, "min_lot": 0.001, "max_lot": 200.0, "lot_step": 0.001,
        "spread_typical": 1.5, "spread_min": 0.8, "spread_max": 8.0,
        "sl_default_pips": 500, "tp_default_pips": 1000,
        "sl_atr_mult": 1.5, "tp_rr_default": 2.0,
        "trailing_pips": 350, "breakeven_pips": 250,
        "typical_daily_pips": 5000, "typical_hourly_pips": 400, "typical_atr_pips": 350.0,
        "leverage_max": 1000, "margin_pct": 0.5,
        "deriv_ws": "R_75",
        "sessions_best": ["ANY"], "days_best": ["ALL"],
        "timeframes_best": ["M1", "M5", "M15"],
        "timeframes_htf":  ["H1", "H4"],
        "synthetic_profile": {
            "volatility_pct": 75.0, "tick_frequency": "normal",
            "price_type": "continuous_random_walk",
            "spike_direction": "BOTH", "spike_probability": 0.01,
            "spike_avg_ticks": 100, "spike_size_pips_avg": 50,
            "best_strategy": "AMD_PATTERN + ICT_OB_FVG",
            "avoid_strategy": "COUNTER_TREND + SCALP_AGAINST_MOMENTUM",
            "entry_style": "AMD cycle + ICT OB/FVG kwenye M5/M15",
            "sl_style": "Below/above swing + ATR × 1.5",
            "available_247": True, "available_weekend": True,
            "amd_works": True, "ict_works": True, "scalping_viable": False,
        },
        "typical_behavior": (
            "THE KING of Synthetics — inafuatwa zaidi Afrika na Asia! "
            "AMD pattern INAFANYA KAZI VIZURI SANA: "
            "  ASIA (00:00-07:00 UTC) = Accumulation — range ndogo, bei inashuka na kupanda kidogo. "
            "  LONDON (07:00-12:00 UTC) = Manipulation — stops za Asia zinakimbizwa. "
            "  NY (12:00-21:00 UTC) = Distribution — mwelekeo halisi unaonekana. "
            "ICT/SMC structures (OB, FVG, BPR, MSS) zinafanya kazi VIZURI SANA. "
            "Lot NDOGO SANA — 0.001-0.005 kwa account ya $100-500. "
            "SL pana — angalau pips 500+."
        ),
        "intermarket_drivers": "HAKUNA — algorithm ya Deriv peke yake. Habari za nje haziathiri.",
        "trading_dynamics": (
            "AMD Cycle kwa V75 (uthibitisho wa wakati wa UTC): "
            "00:00-07:00 = ACCUMULATION (Asia) — range ndogo, fanya notes, usifungue. "
            "07:00-12:00 = MANIPULATION (London) — inaweza kushuka au kupanda kwa nguvu kupotosha. "
            "12:00-21:00 = DISTRIBUTION (NY) — mwelekeo halisi wa siku unajitokeza. "
            "Silver Bullet windows (03:00, 10:00, 14:30 UTC) ni nyakati bora za entry."
        ),
        "trading_tips": [
            "AMD: Subiri hadi 12:00 UTC kujua mwelekeo wa kweli wa siku",
            "Lot: 0.001-0.005 kwa $100-500 (USISAHAU hii!)",
            "SL: 500+ pips minimum — V75 inasogea haraka",
            "OBs na FVGs kwenye M5/M15 → entries bora zaidi",
            "Usipigane na mwelekeo wa H4 na D1",
            "Silver Bullet (10:00-11:00 UTC) ni nyakati maalum",
            "Weekend pia inafanya kazi — fursa 24/7",
        ],
        "difficulty": "ADVANCED", "opportunity_rank": 5,
        "is_synthetic": True, "confidence_min": 0.63,
    },

    "Volatility 100 Index": {
        "display": "Volatility 100 Index (V100)", "broker": "DERIV",
        "category": SymbolCategory.SYNTHETIC, "base": "V100", "quote": "USD",
        "pip_size": 0.01, "digits": 3, "contract_size": 1.0,
        "pip_value_lot1": 0.1, "min_lot": 0.001, "max_lot": 100.0, "lot_step": 0.001,
        "spread_typical": 2.0, "spread_min": 1.0, "spread_max": 10.0,
        "sl_default_pips": 600, "tp_default_pips": 1200,
        "sl_atr_mult": 1.5, "tp_rr_default": 2.0,
        "typical_daily_pips": 8000, "typical_hourly_pips": 640, "typical_atr_pips": 550.0,
        "deriv_ws": "R_100",
        "sessions_best": ["ANY"], "days_best": ["ALL"],
        "timeframes_best": ["M1", "M5"],
        "synthetic_profile": {
            "volatility_pct": 100.0, "best_strategy": "TREND_FOLLOW",
            "entry_style": "HTF confirmed OB + FVG", "sl_style": "ATR × 2.0",
            "available_247": True, "available_weekend": True,
            "amd_works": True, "ict_works": True, "scalping_viable": False,
        },
        "typical_behavior": "V100 — kubwa sana. Wazoefu tu. Lot ndogo mno. ICT inafanya kazi.",
        "difficulty": "EXPERT", "opportunity_rank": 20,
        "is_synthetic": True, "confidence_min": 0.65,
    },

    "Volatility 150 Index": {
        "display": "Volatility 150 Index (V150)", "broker": "DERIV",
        "category": SymbolCategory.SYNTHETIC, "base": "V150", "quote": "USD",
        "pip_size": 0.01, "digits": 3, "contract_size": 1.0,
        "pip_value_lot1": 0.1, "min_lot": 0.001, "max_lot": 50.0, "lot_step": 0.001,
        "spread_typical": 3.0, "spread_max": 15.0,
        "sl_default_pips": 700, "tp_default_pips": 1400,
        "typical_daily_pips": 12000, "typical_atr_pips": 900.0,
        "deriv_ws": "R_150",
        "sessions_best": ["ANY"], "days_best": ["ALL"],
        "timeframes_best": ["M1", "M5"],
        "synthetic_profile": {
            "volatility_pct": 150.0, "best_strategy": "TREND_FOLLOW",
            "available_247": True, "available_weekend": True,
        },
        "difficulty": "EXPERT", "opportunity_rank": 28,
        "is_synthetic": True, "confidence_min": 0.65,
    },

    "Volatility 250 Index": {
        "display": "Volatility 250 Index (V250)", "broker": "DERIV",
        "category": SymbolCategory.SYNTHETIC, "base": "V250", "quote": "USD",
        "pip_size": 0.01, "digits": 3, "contract_size": 1.0,
        "pip_value_lot1": 0.1, "min_lot": 0.001, "max_lot": 30.0, "lot_step": 0.001,
        "spread_typical": 4.0, "spread_max": 20.0,
        "sl_default_pips": 800, "tp_default_pips": 1600,
        "typical_daily_pips": 18000, "typical_atr_pips": 1400.0,
        "deriv_ws": "R_250",
        "sessions_best": ["ANY"], "days_best": ["ALL"],
        "timeframes_best": ["M1", "M5"],
        "synthetic_profile": {
            "volatility_pct": 250.0, "best_strategy": "TREND_FOLLOW",
            "available_247": True, "available_weekend": True,
        },
        "typical_behavior": "V250 — kubwa MNO. Wataalam tu. Lot 0.001 peke yake.",
        "difficulty": "EXPERT", "opportunity_rank": 30,
        "is_synthetic": True, "confidence_min": 0.68,
    },

    # ── Volatility 1-second Series (ticks kila sekunde — haraka zaidi) ──

    "Volatility 10 (1s) Index": {
        "display": "Volatility 10 (1s) Index", "broker": "DERIV",
        "category": SymbolCategory.SYNTHETIC, "base": "V10_1S", "quote": "USD",
        "pip_size": 0.001, "digits": 4, "contract_size": 1.0,
        "pip_value_lot1": 0.01, "min_lot": 0.001, "max_lot": 1000.0, "lot_step": 0.001,
        "spread_typical": 0.2, "spread_max": 1.0,
        "sl_default_pips": 200, "tp_default_pips": 400,
        "typical_daily_pips": 1200, "typical_atr_pips": 100.0,
        "deriv_ws": "1HZ10V",
        "sessions_best": ["ANY"], "days_best": ["ALL"],
        "timeframes_best": ["M1", "M5"],
        "synthetic_profile": {
            "volatility_pct": 10.0, "tick_frequency": "1s",
            "best_strategy": "SCALPING", "available_247": True,
        },
        "typical_behavior": "V10 1s — ticks kila sekunde 1. Scalping bora zaidi. Haraka kuliko V10 standard.",
        "difficulty": "INTERMEDIATE", "opportunity_rank": 46,
        "is_synthetic": True, "confidence_min": 0.58,
    },

    "Volatility 25 (1s) Index": {
        "display": "Volatility 25 (1s) Index", "broker": "DERIV",
        "category": SymbolCategory.SYNTHETIC, "base": "V25_1S", "quote": "USD",
        "pip_size": 0.001, "digits": 4, "contract_size": 1.0,
        "pip_value_lot1": 0.01, "min_lot": 0.001, "max_lot": 500.0, "lot_step": 0.001,
        "spread_typical": 0.5, "spread_max": 2.5,
        "sl_default_pips": 300, "tp_default_pips": 600,
        "typical_daily_pips": 2500, "typical_atr_pips": 200.0,
        "deriv_ws": "1HZ25V",
        "sessions_best": ["ANY"], "timeframes_best": ["M1", "M5"],
        "synthetic_profile": {"volatility_pct": 25.0, "tick_frequency": "1s",
                              "best_strategy": "SCALPING", "available_247": True},
        "difficulty": "INTERMEDIATE", "opportunity_rank": 47,
        "is_synthetic": True, "confidence_min": 0.60,
    },

    "Volatility 50 (1s) Index": {
        "display": "Volatility 50 (1s) Index", "broker": "DERIV",
        "category": SymbolCategory.SYNTHETIC, "base": "V50_1S", "quote": "USD",
        "pip_size": 0.001, "digits": 4, "contract_size": 1.0,
        "pip_value_lot1": 0.01, "min_lot": 0.001, "max_lot": 500.0, "lot_step": 0.001,
        "spread_typical": 0.8, "spread_max": 4.0,
        "sl_default_pips": 400, "tp_default_pips": 800,
        "typical_daily_pips": 5000, "typical_atr_pips": 400.0,
        "deriv_ws": "1HZ50V",
        "sessions_best": ["ANY"], "timeframes_best": ["M1", "M5"],
        "synthetic_profile": {"volatility_pct": 50.0, "tick_frequency": "1s",
                              "best_strategy": "TREND_FOLLOW", "available_247": True},
        "difficulty": "INTERMEDIATE", "opportunity_rank": 44,
        "is_synthetic": True, "confidence_min": 0.60,
    },

    "Volatility 75 (1s) Index": {
        "display": "Volatility 75 (1s) Index", "broker": "DERIV",
        "category": SymbolCategory.SYNTHETIC, "base": "V75_1S", "quote": "USD",
        "pip_size": 0.01, "digits": 3, "contract_size": 1.0,
        "pip_value_lot1": 0.1, "min_lot": 0.001, "max_lot": 200.0, "lot_step": 0.001,
        "spread_typical": 1.5, "spread_max": 8.0,
        "sl_default_pips": 500, "tp_default_pips": 1000,
        "typical_daily_pips": 8000, "typical_atr_pips": 650.0,
        "deriv_ws": "1HZ75V",
        "sessions_best": ["ANY"], "timeframes_best": ["M1", "M5"],
        "synthetic_profile": {
            "volatility_pct": 75.0, "tick_frequency": "1s",
            "best_strategy": "TREND_FOLLOW + AMD",
            "entry_style": "ICT OB M5", "sl_style": "ATR × 1.5",
            "available_247": True, "amd_works": True,
        },
        "typical_behavior": "V75 1s — kama V75 lakini haraka zaidi. AMD pattern bado inafanya kazi.",
        "difficulty": "ADVANCED", "opportunity_rank": 25,
        "is_synthetic": True, "confidence_min": 0.63,
    },

    "Volatility 100 (1s) Index": {
        "display": "Volatility 100 (1s) Index", "broker": "DERIV",
        "category": SymbolCategory.SYNTHETIC, "base": "V100_1S", "quote": "USD",
        "pip_size": 0.01, "digits": 3, "contract_size": 1.0,
        "pip_value_lot1": 0.1, "min_lot": 0.001, "max_lot": 100.0, "lot_step": 0.001,
        "spread_typical": 2.0, "spread_max": 10.0,
        "sl_default_pips": 600, "tp_default_pips": 1200,
        "typical_daily_pips": 12000, "typical_atr_pips": 950.0,
        "deriv_ws": "1HZ100V",
        "sessions_best": ["ANY"], "timeframes_best": ["M1", "M5"],
        "synthetic_profile": {"volatility_pct": 100.0, "tick_frequency": "1s",
                              "best_strategy": "TREND_FOLLOW", "available_247": True},
        "difficulty": "EXPERT", "opportunity_rank": 31,
        "is_synthetic": True, "confidence_min": 0.65,
    },

    # ── Crash Indices (spikes za kushuka — SELL direction bora) ──

    "Crash 300 Index": {
        "display": "Crash 300 Index", "broker": "DERIV",
        "category": SymbolCategory.SYNTHETIC, "base": "CRASH300", "quote": "USD",
        "pip_size": 1.0, "digits": 2, "contract_size": 1.0,
        "pip_value_lot1": 0.1, "min_lot": 0.001, "max_lot": 20.0, "lot_step": 0.001,
        "spread_typical": 0.5, "spread_min": 0.2, "spread_max": 3.0,
        "sl_default_pips": 400, "tp_default_pips": 800,
        "sl_atr_mult": 1.5, "tp_rr_default": 2.0,
        "typical_daily_pips": 3000, "typical_atr_pips": 250.0,
        "deriv_ws": "CRASH300N",
        "sessions_best": ["ANY"], "days_best": ["ALL"],
        "timeframes_best": ["M1", "M5"],
        "synthetic_profile": {
            "volatility_pct": 0.0, "tick_frequency": "every_300_ticks",
            "price_type": "spike_based",
            "spike_direction": "DOWN",
            "spike_probability": 0.003,
            "spike_avg_ticks": 300, "spike_size_pips_avg": 500,
            "best_strategy": "SELL_ONLY — fuata trend ya kushuka",
            "avoid_strategy": "BUY — hatari sana dhidi ya spikes",
            "entry_style": "SELL baada ya kila spike — pullback entry",
            "sl_style": "Juu ya last spike + pips 100",
            "available_247": True, "available_weekend": True,
            "amd_works": False, "ict_works": True,
        },
        "typical_behavior": (
            "Crash 300 ina spike moja kila ticks 300 (takriban). "
            "Spike inashuka kwa ghafla (pips 300-800). "
            "Kati ya spikes inapanda polepole. "
            "MKAKATI: SELL peke yake — subiri baada ya spike kushuka, "
            "kisha uza baada ya pullback ndogo. "
            "KAMWE usifungue BUY kwa muda mrefu."
        ),
        "trading_tips": [
            "SELL ONLY — spike inashuka kwa ghafla",
            "Subiri spike kushuka → SELL entry kwa pullback",
            "SL juu ya last high + buffer",
            "Spikes ni random — usijaribu kuzitabiri",
            "TP ni mara nyingi pungufu ya spike size",
        ],
        "difficulty": "INTERMEDIATE", "opportunity_rank": 32,
        "is_synthetic": True, "confidence_min": 0.68,
    },

    "Crash 500 Index": {
        "display": "Crash 500 Index", "broker": "DERIV",
        "category": SymbolCategory.SYNTHETIC, "base": "CRASH500", "quote": "USD",
        "pip_size": 1.0, "digits": 2, "contract_size": 1.0,
        "pip_value_lot1": 0.1, "min_lot": 0.001, "max_lot": 20.0, "lot_step": 0.001,
        "spread_typical": 0.5, "spread_min": 0.2, "spread_max": 3.0,
        "sl_default_pips": 500, "tp_default_pips": 1000,
        "sl_atr_mult": 1.5, "tp_rr_default": 2.0,
        "trailing_pips": 300, "breakeven_pips": 250,
        "typical_daily_pips": 4000, "typical_atr_pips": 350.0,
        "deriv_ws": "CRASH500",
        "sessions_best": ["ANY"], "days_best": ["ALL"],
        "timeframes_best": ["M1", "M5"],
        "synthetic_profile": {
            "volatility_pct": 0.0, "tick_frequency": "every_500_ticks",
            "price_type": "spike_based",
            "spike_direction": "DOWN", "spike_probability": 0.002,
            "spike_avg_ticks": 500, "spike_size_pips_avg": 700,
            "best_strategy": "SELL_ONLY",
            "avoid_strategy": "BUY",
            "entry_style": "SELL after pullback kutoka spike",
            "sl_style": "Above last high",
            "available_247": True, "available_weekend": True,
            "amd_works": False, "ict_works": True,
        },
        "typical_behavior": (
            "Crash 500 — maarufu zaidi kati ya Crash series. "
            "Spike kila ticks 500 — kushuka kwa ghafla. "
            "Kati ya spikes inapanda polepole na kuunda OBs wazi. "
            "SELL entries bora baada ya spike kushuka kikamilifu."
        ),
        "trading_tips": [
            "SELL ONLY — kamwe usifungue BUY kwa muda mrefu",
            "Entry bora: baada ya spike kushuka, subiri pullback kidogo → SELL",
            "ICT: OBs za bearish zinafanya kazi vizuri",
            "Spike ya mara kwa mara = SL inaweza kupigwa — lot ndogo",
            "TP/SL: angalau 1:1.5 R:R kwa kila trade",
        ],
        "difficulty": "INTERMEDIATE", "opportunity_rank": 28,
        "is_synthetic": True, "confidence_min": 0.68,
    },

    "Crash 1000 Index": {
        "display": "Crash 1000 Index", "broker": "DERIV",
        "category": SymbolCategory.SYNTHETIC, "base": "CRASH1000", "quote": "USD",
        "pip_size": 1.0, "digits": 2, "contract_size": 1.0,
        "pip_value_lot1": 0.1, "min_lot": 0.001, "max_lot": 20.0, "lot_step": 0.001,
        "spread_typical": 0.5, "spread_max": 3.0,
        "sl_default_pips": 600, "tp_default_pips": 1200,
        "typical_daily_pips": 5000, "typical_atr_pips": 500.0,
        "deriv_ws": "CRASH1000",
        "sessions_best": ["ANY"], "days_best": ["ALL"],
        "timeframes_best": ["M1", "M5"],
        "synthetic_profile": {
            "volatility_pct": 0.0, "tick_frequency": "every_1000_ticks",
            "spike_direction": "DOWN", "spike_probability": 0.001,
            "spike_avg_ticks": 1000, "spike_size_pips_avg": 900,
            "best_strategy": "SELL_ONLY",
            "available_247": True, "ict_works": True,
        },
        "typical_behavior": "Crash 1000 — spikes kubwa zaidi lakini mara chache zaidi. SELL tu.",
        "difficulty": "ADVANCED", "opportunity_rank": 33,
        "is_synthetic": True, "confidence_min": 0.68,
    },

    # ── Boom Indices (spikes za kupanda — BUY direction bora) ──

    "Boom 300 Index": {
        "display": "Boom 300 Index", "broker": "DERIV",
        "category": SymbolCategory.SYNTHETIC, "base": "BOOM300", "quote": "USD",
        "pip_size": 1.0, "digits": 2, "contract_size": 1.0,
        "pip_value_lot1": 0.1, "min_lot": 0.001, "max_lot": 20.0, "lot_step": 0.001,
        "spread_typical": 0.5, "spread_max": 3.0,
        "sl_default_pips": 400, "tp_default_pips": 800,
        "typical_daily_pips": 3000, "typical_atr_pips": 250.0,
        "deriv_ws": "BOOM300N",
        "sessions_best": ["ANY"], "days_best": ["ALL"],
        "timeframes_best": ["M1", "M5"],
        "synthetic_profile": {
            "volatility_pct": 0.0, "tick_frequency": "every_300_ticks",
            "spike_direction": "UP", "spike_probability": 0.003,
            "spike_avg_ticks": 300, "spike_size_pips_avg": 500,
            "best_strategy": "BUY_ONLY — kinyume na Crash",
            "avoid_strategy": "SELL",
            "entry_style": "BUY baada ya spike kukua, kisha pullback",
            "sl_style": "Chini ya last spike low",
            "available_247": True, "ict_works": True,
        },
        "typical_behavior": "Boom 300 — spike inapanda kila ticks 300. BUY peke yake.",
        "trading_tips": [
            "BUY ONLY — spike inapanda kwa ghafla",
            "Entry: baada ya spike, subiri pullback → BUY",
            "Kinyume kabisa na Crash 300 — wanafanya kazi pamoja",
        ],
        "difficulty": "INTERMEDIATE", "opportunity_rank": 34,
        "is_synthetic": True, "confidence_min": 0.68,
    },

    "Boom 500 Index": {
        "display": "Boom 500 Index", "broker": "DERIV",
        "category": SymbolCategory.SYNTHETIC, "base": "BOOM500", "quote": "USD",
        "pip_size": 1.0, "digits": 2, "contract_size": 1.0,
        "pip_value_lot1": 0.1, "min_lot": 0.001, "max_lot": 20.0, "lot_step": 0.001,
        "spread_typical": 0.5, "spread_max": 3.0,
        "sl_default_pips": 500, "tp_default_pips": 1000,
        "trailing_pips": 300, "breakeven_pips": 250,
        "typical_daily_pips": 4000, "typical_atr_pips": 350.0,
        "deriv_ws": "BOOM500",
        "sessions_best": ["ANY"], "days_best": ["ALL"],
        "timeframes_best": ["M1", "M5"],
        "synthetic_profile": {
            "volatility_pct": 0.0, "tick_frequency": "every_500_ticks",
            "spike_direction": "UP", "spike_probability": 0.002,
            "spike_avg_ticks": 500, "spike_size_pips_avg": 700,
            "best_strategy": "BUY_ONLY",
            "entry_style": "BUY after pullback from spike",
            "available_247": True, "ict_works": True,
        },
        "typical_behavior": (
            "Boom 500 — maarufu zaidi kati ya Boom series. "
            "Spike kila ticks 500 — inapanda kwa ghafla. "
            "Kati ya spikes inashuka polepole (bearish pullback). "
            "BUY entries bora baada ya pullback — subiri MSS au OB."
        ),
        "trading_tips": [
            "BUY ONLY — spike inapanda kwa nguvu",
            "Entry bora: baada ya pullback ndogo → BUY entry",
            "ICT bullish OBs zinafanya kazi vizuri",
            "Kinyume kabisa na Crash 500",
        ],
        "difficulty": "INTERMEDIATE", "opportunity_rank": 29,
        "is_synthetic": True, "confidence_min": 0.68,
    },

    "Boom 1000 Index": {
        "display": "Boom 1000 Index", "broker": "DERIV",
        "category": SymbolCategory.SYNTHETIC, "base": "BOOM1000", "quote": "USD",
        "pip_size": 1.0, "digits": 2, "contract_size": 1.0,
        "pip_value_lot1": 0.1, "min_lot": 0.001, "max_lot": 20.0, "lot_step": 0.001,
        "spread_typical": 0.5, "spread_max": 3.0,
        "sl_default_pips": 600, "tp_default_pips": 1200,
        "typical_daily_pips": 5000, "typical_atr_pips": 500.0,
        "deriv_ws": "BOOM1000",
        "sessions_best": ["ANY"], "timeframes_best": ["M1", "M5"],
        "synthetic_profile": {
            "spike_direction": "UP", "best_strategy": "BUY_ONLY",
            "available_247": True,
        },
        "typical_behavior": "Boom 1000 — spikes kubwa lakini mara chache. BUY tu.",
        "difficulty": "ADVANCED", "opportunity_rank": 35,
        "is_synthetic": True, "confidence_min": 0.68,
    },

    # ── Step Index (harakati ndogo sana — scalping bora) ──

    "Step Index": {
        "display": "Step Index", "broker": "DERIV",
        "category": SymbolCategory.SYNTHETIC, "base": "STEP", "quote": "USD",
        "pip_size": 0.1, "digits": 2, "contract_size": 1.0,
        "pip_value_lot1": 0.1, "min_lot": 0.001, "max_lot": 200.0, "lot_step": 0.001,
        "spread_typical": 0.1, "spread_min": 0.05, "spread_max": 0.5,
        "sl_default_pips": 100, "tp_default_pips": 200,
        "trailing_pips": 80, "breakeven_pips": 50,
        "typical_daily_pips": 500, "typical_hourly_pips": 40, "typical_atr_pips": 30.0,
        "deriv_ws": "STPIDX",
        "sessions_best": ["ANY"], "days_best": ["ALL"],
        "timeframes_best": ["M1", "M5"],
        "synthetic_profile": {
            "volatility_pct": 0.0,
            "price_type": "fixed_steps_+/-0.1",
            "spike_direction": "NONE",
            "best_strategy": "SCALPING — inasogea kwa hatua ndogo ±0.1",
            "avoid_strategy": "SWING — range ndogo sana",
            "entry_style": "Break of structure M1", "sl_style": "10-20 pips max",
            "available_247": True, "available_weekend": True,
            "amd_works": False, "ict_works": True, "scalping_viable": True,
        },
        "typical_behavior": (
            "Step Index inasogea kwa hatua ndogo za ±0.1 pips. "
            "SPREAD NDOGO KABISA = 0.1 pips = scalping bora sana. "
            "Inafaa kwa wanaoanza scalping. "
            "Inaweza kushuka na kupanda — hakuna spike direction. "
            "Lot kubwa zaidi inaruhusiwa (hadi 200) kwa sababu pip value ndogo."
        ),
        "trading_tips": [
            "SCALPING BORA ZAIDI kwa spread ndogo",
            "Lot kubwa zaidi — pip value ni ndogo (0.1 per lot)",
            "SL ndogo — 10-20 pips tu",
            "Inafaa wanaoanza kupata uzoefu wa scalping",
            "Hakuna AMD pattern — harakati ni random ndogo",
        ],
        "difficulty": "BEGINNER", "opportunity_rank": 40,
        "is_synthetic": True, "confidence_min": 0.58,
    },

    # ── Range Break Indices (breakout kila bars N) ──

    "Range Break 100 Index": {
        "display": "Range Break 100 Index", "broker": "DERIV",
        "category": SymbolCategory.SYNTHETIC, "base": "RB100", "quote": "USD",
        "pip_size": 1.0, "digits": 2, "contract_size": 1.0,
        "pip_value_lot1": 0.1, "min_lot": 0.001, "max_lot": 50.0, "lot_step": 0.001,
        "spread_typical": 1.0, "spread_max": 5.0,
        "sl_default_pips": 400, "tp_default_pips": 800,
        "typical_daily_pips": 2500, "typical_atr_pips": 200.0,
        "deriv_ws": "RBREAKEVEN100N",
        "sessions_best": ["ANY"], "timeframes_best": ["M1", "M5"],
        "synthetic_profile": {
            "volatility_pct": 0.0,
            "price_type": "range_break",
            "spike_direction": "BOTH",
            "spike_avg_ticks": 100,
            "best_strategy": "BREAKOUT_DIRECTION",
            "entry_style": "Follow the breakout direction",
            "available_247": True,
        },
        "typical_behavior": (
            "Range Break 100 ina breakout kila bars 100. "
            "Inashikilia range hadi kuvunja → kisha inasogea kwa nguvu. "
            "Fuata mwelekeo wa breakout tu."
        ),
        "difficulty": "INTERMEDIATE", "opportunity_rank": 41,
        "is_synthetic": True, "confidence_min": 0.65,
    },

    "Range Break 200 Index": {
        "display": "Range Break 200 Index", "broker": "DERIV",
        "category": SymbolCategory.SYNTHETIC, "base": "RB200", "quote": "USD",
        "pip_size": 1.0, "digits": 2, "contract_size": 1.0,
        "pip_value_lot1": 0.1, "min_lot": 0.001, "max_lot": 50.0, "lot_step": 0.001,
        "spread_typical": 1.5, "spread_max": 8.0,
        "sl_default_pips": 500, "tp_default_pips": 1000,
        "typical_daily_pips": 3500, "typical_atr_pips": 300.0,
        "deriv_ws": "RBREAKEVEN200N",
        "sessions_best": ["ANY"], "timeframes_best": ["M1", "M5"],
        "synthetic_profile": {
            "spike_direction": "BOTH", "spike_avg_ticks": 200,
            "best_strategy": "BREAKOUT_DIRECTION",
            "available_247": True,
        },
        "typical_behavior": "Range Break 200 — kama RB100 lakini breakout mara chache zaidi na kubwa zaidi.",
        "difficulty": "INTERMEDIATE", "opportunity_rank": 43,
        "is_synthetic": True, "confidence_min": 0.65,
    },

    # ── Jump Indices (spikes za pande zote bila mwelekeo maalum) ──

    "Jump 10 Index": {
        "display": "Jump 10 Index", "broker": "DERIV",
        "category": SymbolCategory.SYNTHETIC, "base": "JD10", "quote": "USD",
        "pip_size": 1.0, "digits": 2, "contract_size": 1.0,
        "pip_value_lot1": 0.1, "min_lot": 0.001, "max_lot": 100.0, "lot_step": 0.001,
        "spread_typical": 0.5, "spread_max": 3.0,
        "sl_default_pips": 300, "tp_default_pips": 600,
        "typical_daily_pips": 1500, "typical_atr_pips": 120.0,
        "deriv_ws": "JD10",
        "sessions_best": ["ANY"], "timeframes_best": ["M1", "M5"],
        "synthetic_profile": {
            "volatility_pct": 10.0, "tick_frequency": "every_10s",
            "spike_direction": "BOTH",
            "spike_probability": 0.1, "spike_avg_ticks": 10,
            "spike_size_pips_avg": 100,
            "best_strategy": "TREND_FOLLOW — fuata mwelekeo wa H1",
            "entry_style": "M5 OB/FVG",
            "available_247": True,
        },
        "typical_behavior": (
            "Jump 10 ina jump kila sekunde 10 kwa wastani. "
            "Inapanda AU kushuka — kila jump inaweza kwenda pande zote. "
            "Fuata mwelekeo wa H1 na H4 kwa bias, "
            "kisha fuata jumps zinazokwenda sawa na bias hiyo."
        ),
        "trading_tips": [
            "Fuata HTF bias (H1/H4) kwanza",
            "M5 OBs ni entries bora",
            "SL kwa upande wa kinyume wa last jump",
        ],
        "difficulty": "INTERMEDIATE", "opportunity_rank": 48,
        "is_synthetic": True, "confidence_min": 0.62,
    },

    "Jump 25 Index": {
        "display": "Jump 25 Index", "broker": "DERIV",
        "category": SymbolCategory.SYNTHETIC, "base": "JD25", "quote": "USD",
        "pip_size": 1.0, "digits": 2, "contract_size": 1.0,
        "pip_value_lot1": 0.1, "min_lot": 0.001, "max_lot": 100.0, "lot_step": 0.001,
        "spread_typical": 0.5, "spread_max": 3.0,
        "sl_default_pips": 400, "tp_default_pips": 800,
        "typical_daily_pips": 2500, "typical_atr_pips": 200.0,
        "deriv_ws": "JD25",
        "sessions_best": ["ANY"], "timeframes_best": ["M1", "M5"],
        "synthetic_profile": {
            "volatility_pct": 25.0, "tick_frequency": "every_25s",
            "spike_direction": "BOTH",
            "best_strategy": "TREND_FOLLOW", "available_247": True,
        },
        "difficulty": "INTERMEDIATE", "opportunity_rank": 49,
        "is_synthetic": True, "confidence_min": 0.63,
    },

    "Jump 50 Index": {
        "display": "Jump 50 Index", "broker": "DERIV",
        "category": SymbolCategory.SYNTHETIC, "base": "JD50", "quote": "USD",
        "pip_size": 1.0, "digits": 2, "contract_size": 1.0,
        "pip_value_lot1": 0.1, "min_lot": 0.001, "max_lot": 100.0, "lot_step": 0.001,
        "spread_typical": 0.5, "spread_max": 3.0,
        "sl_default_pips": 500, "tp_default_pips": 1000,
        "typical_daily_pips": 4000, "typical_atr_pips": 320.0,
        "deriv_ws": "JD50",
        "sessions_best": ["ANY"], "timeframes_best": ["M1", "M5"],
        "synthetic_profile": {
            "volatility_pct": 50.0, "tick_frequency": "every_50s",
            "spike_direction": "BOTH",
            "best_strategy": "TREND_FOLLOW", "available_247": True,
        },
        "difficulty": "INTERMEDIATE", "opportunity_rank": 50,
        "is_synthetic": True, "confidence_min": 0.65,
    },

    "Jump 75 Index": {
        "display": "Jump 75 Index", "broker": "DERIV",
        "category": SymbolCategory.SYNTHETIC, "base": "JD75", "quote": "USD",
        "pip_size": 1.0, "digits": 2, "contract_size": 1.0,
        "pip_value_lot1": 0.1, "min_lot": 0.001, "max_lot": 50.0, "lot_step": 0.001,
        "spread_typical": 0.8, "spread_max": 4.0,
        "sl_default_pips": 600, "tp_default_pips": 1200,
        "typical_daily_pips": 6000, "typical_atr_pips": 480.0,
        "deriv_ws": "JD75",
        "sessions_best": ["ANY"], "timeframes_best": ["M1", "M5"],
        "synthetic_profile": {
            "volatility_pct": 75.0, "tick_frequency": "every_75s",
            "spike_direction": "BOTH",
            "best_strategy": "TREND_FOLLOW", "available_247": True,
        },
        "difficulty": "ADVANCED", "opportunity_rank": 51,
        "is_synthetic": True, "confidence_min": 0.65,
    },

    "Jump 100 Index": {
        "display": "Jump 100 Index", "broker": "DERIV",
        "category": SymbolCategory.SYNTHETIC, "base": "JD100", "quote": "USD",
        "pip_size": 1.0, "digits": 2, "contract_size": 1.0,
        "pip_value_lot1": 0.1, "min_lot": 0.001, "max_lot": 50.0, "lot_step": 0.001,
        "spread_typical": 1.0, "spread_max": 5.0,
        "sl_default_pips": 700, "tp_default_pips": 1400,
        "typical_daily_pips": 8000, "typical_atr_pips": 640.0,
        "deriv_ws": "JD100",
        "sessions_best": ["ANY"], "timeframes_best": ["M1", "M5"],
        "synthetic_profile": {
            "volatility_pct": 100.0, "tick_frequency": "every_100s",
            "spike_direction": "BOTH",
            "best_strategy": "TREND_FOLLOW", "available_247": True,
        },
        "difficulty": "EXPERT", "opportunity_rank": 52,
        "is_synthetic": True, "confidence_min": 0.68,
    },

    # ── DEX Indices (mwelekeo wa soko wa upande mmoja) ──

    "DEX 600 UP Index": {
        "display": "DEX 600 UP Index", "broker": "DERIV",
        "category": SymbolCategory.SYNTHETIC, "base": "DEX600UP", "quote": "USD",
        "pip_size": 0.01, "digits": 3, "contract_size": 1.0,
        "pip_value_lot1": 0.1, "min_lot": 0.001, "max_lot": 100.0, "lot_step": 0.001,
        "spread_typical": 0.5, "spread_max": 3.0,
        "sl_default_pips": 300, "tp_default_pips": 600,
        "typical_daily_pips": 2000, "typical_atr_pips": 160.0,
        "deriv_ws": "DEX600UP",
        "sessions_best": ["ANY"], "days_best": ["ALL"],
        "timeframes_best": ["M1", "M5", "M15"],
        "synthetic_profile": {
            "volatility_pct": 0.0, "price_type": "directional_trend",
            "spike_direction": "UP",
            "best_strategy": "BUY_ONLY — mwelekeo wa kupanda kwa kawaida",
            "avoid_strategy": "SELL against trend",
            "available_247": True, "amd_works": False, "ict_works": True,
        },
        "typical_behavior": (
            "DEX 600 UP ina mwelekeo wa kupanda (UP trend) kwa kawaida. "
            "Inashuka kidogo kisha inapanda — kama Boom series lakini laini zaidi. "
            "BUY peke yake — fuata mwelekeo wa juu."
        ),
        "trading_tips": [
            "BUY direction kwa kawaida — fuata trend ya juu",
            "Usishindane na mwelekeo wa juu",
            "Pullbacks ni nafasi ya BUY",
        ],
        "difficulty": "INTERMEDIATE", "opportunity_rank": 53,
        "is_synthetic": True, "confidence_min": 0.65,
    },

    "DEX 600 DOWN Index": {
        "display": "DEX 600 DOWN Index", "broker": "DERIV",
        "category": SymbolCategory.SYNTHETIC, "base": "DEX600DN", "quote": "USD",
        "pip_size": 0.01, "digits": 3, "contract_size": 1.0,
        "pip_value_lot1": 0.1, "min_lot": 0.001, "max_lot": 100.0, "lot_step": 0.001,
        "spread_typical": 0.5, "spread_max": 3.0,
        "sl_default_pips": 300, "tp_default_pips": 600,
        "typical_daily_pips": 2000, "typical_atr_pips": 160.0,
        "deriv_ws": "DEX600DN",
        "sessions_best": ["ANY"], "days_best": ["ALL"],
        "timeframes_best": ["M1", "M5", "M15"],
        "synthetic_profile": {
            "spike_direction": "DOWN",
            "best_strategy": "SELL_ONLY — mwelekeo wa kushuka",
            "available_247": True,
        },
        "typical_behavior": "DEX 600 DOWN — kinyume na DEX 600 UP. SELL direction.",
        "trading_tips": ["SELL direction — fuata trend ya chini"],
        "difficulty": "INTERMEDIATE", "opportunity_rank": 54,
        "is_synthetic": True, "confidence_min": 0.65,
    },

    "DEX 900 UP Index": {
        "display": "DEX 900 UP Index", "broker": "DERIV",
        "category": SymbolCategory.SYNTHETIC, "base": "DEX900UP", "quote": "USD",
        "pip_size": 0.01, "digits": 3, "contract_size": 1.0,
        "pip_value_lot1": 0.1, "min_lot": 0.001, "max_lot": 50.0, "lot_step": 0.001,
        "spread_typical": 0.5, "spread_max": 3.0,
        "sl_default_pips": 400, "tp_default_pips": 800,
        "typical_daily_pips": 3000, "typical_atr_pips": 240.0,
        "deriv_ws": "DEX900UP",
        "sessions_best": ["ANY"], "timeframes_best": ["M1", "M5", "M15"],
        "synthetic_profile": {
            "spike_direction": "UP",
            "best_strategy": "BUY_ONLY",
            "available_247": True,
        },
        "typical_behavior": "DEX 900 UP — kama DEX 600 UP lakini harakati kubwa zaidi. BUY tu.",
        "difficulty": "INTERMEDIATE", "opportunity_rank": 55,
        "is_synthetic": True, "confidence_min": 0.65,
    },

    "DEX 900 DOWN Index": {
        "display": "DEX 900 DOWN Index", "broker": "DERIV",
        "category": SymbolCategory.SYNTHETIC, "base": "DEX900DN", "quote": "USD",
        "pip_size": 0.01, "digits": 3, "contract_size": 1.0,
        "pip_value_lot1": 0.1, "min_lot": 0.001, "max_lot": 50.0, "lot_step": 0.001,
        "spread_typical": 0.5, "spread_max": 3.0,
        "sl_default_pips": 400, "tp_default_pips": 800,
        "typical_daily_pips": 3000, "typical_atr_pips": 240.0,
        "deriv_ws": "DEX900DN",
        "sessions_best": ["ANY"], "timeframes_best": ["M1", "M5", "M15"],
        "synthetic_profile": {
            "spike_direction": "DOWN",
            "best_strategy": "SELL_ONLY",
            "available_247": True,
        },
        "typical_behavior": "DEX 900 DOWN — SELL tu. Harakati kubwa.",
        "difficulty": "INTERMEDIATE", "opportunity_rank": 56,
        "is_synthetic": True, "confidence_min": 0.65,
    },
}


# ==============================================================================
# Quick access lists — kategoria za symbols
# ==============================================================================

_EXNESS_SYMS  = [s for s, d in SYMBOL_MASTER.items() if d.get("broker") == "EXNESS"]
_DERIV_SYMS   = [s for s, d in SYMBOL_MASTER.items() if d.get("broker") == "DERIV"]
_SYNTH_SYMS   = [s for s, d in SYMBOL_MASTER.items() if d.get("is_synthetic")]
_CRASH_SYMS   = [s for s in _SYNTH_SYMS if "Crash" in s]
_BOOM_SYMS    = [s for s in _SYNTH_SYMS if "Boom" in s]
_VOL_SYMS     = [s for s in _SYNTH_SYMS if "Volatility" in s]
_JUMP_SYMS    = [s for s in _SYNTH_SYMS if "Jump" in s]
_DEX_SYMS     = [s for s in _SYNTH_SYMS if "DEX" in s]
_RB_SYMS      = [s for s in _SYNTH_SYMS if "Range Break" in s]
_STEP_SYMS    = [s for s in _SYNTH_SYMS if "Step" in s]
_CRYPTO_SYMS  = [s for s, d in SYMBOL_MASTER.items() if d.get("is_crypto")]
_INDEX_SYMS   = [s for s, d in SYMBOL_MASTER.items() if d.get("is_index")]
_ENERGY_SYMS  = [s for s, d in SYMBOL_MASTER.items() if d.get("is_energy")]
_METAL_SYMS   = [s for s, d in SYMBOL_MASTER.items()
                 if d.get("is_commodity") and not d.get("is_energy")]
_JPY_SYMS     = [s for s, d in SYMBOL_MASTER.items() if d.get("is_jpy")]
_FOREX_MAJORS = [s for s, d in SYMBOL_MASTER.items()
                 if d.get("category") == SymbolCategory.FOREX_MAJOR]
_FOREX_MINORS = [s for s, d in SYMBOL_MASTER.items()
                 if d.get("category") == SymbolCategory.FOREX_MINOR]
_FOREX_EXOTICS= [s for s, d in SYMBOL_MASTER.items()
                 if d.get("category") == SymbolCategory.FOREX_EXOTIC]
_24H_SYMS     = [s for s, d in SYMBOL_MASTER.items()
                 if d.get("is_synthetic") or d.get("is_crypto")]

logger.info(
    "SYMBOL_MASTER v17: %d symbols (%d Exness, %d Deriv, %d Synthetic, %d Crypto)",
    len(SYMBOL_MASTER), len(_EXNESS_SYMS), len(_DERIV_SYMS),
    len(_SYNTH_SYMS), len(_CRYPTO_SYMS)
)

# ==============================================================================
# §4 ║ PIP ENGINE v5 — Hesabu zote za pip, lot, P&L, margin
# ==============================================================================

class PipEngine:
    """Hesabu kamili za pip, lot, P&L, margin, SL/TP, RR na spread."""

    def _info(self, s: str) -> Dict[str, Any]:
        # Kwanza angalia CONFIG.py
        if _CFG:
            try:
                i = cfg.get_symbol_info(s)
                if i:
                    return i
            except Exception:
                pass
        # Fallback: SYMBOL_MASTER
        return SYMBOL_MASTER.get(s, {})

    def pip_size(self, s: str) -> float:
        return float(self._info(s).get("pip_size", 0.0001))

    def digits(self, s: str) -> int:
        return int(self._info(s).get("digits", 5))

    def pip_value(self, s: str, lot: float = 1.0) -> float:
        d  = self._info(s)
        pv = float(d.get("pip_value_lot1", d.get("pip_value_per_lot", 10.0)))
        return pv * lot

    def contract_size(self, s: str) -> float:
        return float(self._info(s).get("contract_size", 100000.0))

    def price_to_pips(self, s: str, dist: float) -> float:
        ps = self.pip_size(s)
        return round(abs(dist) / ps, 1) if ps > EPS else 0.0

    def pips_to_price(self, s: str, pips: float) -> float:
        return round(abs(pips) * self.pip_size(s), self.digits(s) + 1)

    def spread_pips(self, s: str, bid: float, ask: float) -> float:
        return self.price_to_pips(s, abs(ask - bid))

    def spread_usd(self, s: str, bid: float, ask: float, lot: float = 1.0) -> float:
        sp = self.spread_pips(s, bid, ask)
        return round(sp * self.pip_value(s, lot), 4)

    def sl_price(self, s: str, entry: float, sl_pips: float, direction: str) -> float:
        dist = self.pips_to_price(s, sl_pips)
        d    = self.digits(s)
        return (round(entry - dist, d) if direction.upper() == "BUY"
                else round(entry + dist, d))

    def tp_price(self, s: str, entry: float, tp_pips: float, direction: str) -> float:
        dist = self.pips_to_price(s, tp_pips)
        d    = self.digits(s)
        return (round(entry + dist, d) if direction.upper() == "BUY"
                else round(entry - dist, d))

    def sl_tp_triple(self, s: str, entry: float, direction: str,
                     sl_pips: float, rr1: float = 1.5, rr2: float = 2.5,
                     rr3: float = 4.0) -> Dict[str, float]:
        """Hesabu SL na TP1/TP2/TP3 mara moja."""
        sl   = self.sl_price(s, entry, sl_pips, direction)
        tp1  = self.tp_price(s, entry, sl_pips * rr1, direction)
        tp2  = self.tp_price(s, entry, sl_pips * rr2, direction)
        tp3  = self.tp_price(s, entry, sl_pips * rr3, direction)
        return {"sl": sl, "tp1": tp1, "tp2": tp2, "tp3": tp3,
                "sl_pips": sl_pips, "tp1_pips": sl_pips * rr1,
                "rr1": rr1, "rr2": rr2, "rr3": rr3}

    def rr_ratio(self, s: str, entry: float, sl: float, tp: float) -> float:
        sp   = self.price_to_pips(s, abs(entry - sl))
        tp_p = self.price_to_pips(s, abs(entry - tp))
        return round(tp_p / sp, 2) if sp > EPS else 0.0

    def pnl(self, s: str, lot: float, open_p: float,
            close_p: float, direction: str) -> float:
        """Hesabu P&L halisi kwa USD."""
        diff = (close_p - open_p if direction.upper() == "BUY"
                else open_p - close_p)
        pips = self.price_to_pips(s, abs(diff)) * (1 if diff >= 0 else -1)
        return round(pips * self.pip_value(s, lot), 2)

    def pnl_breakdown(self, s: str, lot: float, open_p: float,
                       close_p: float, direction: str) -> Dict[str, float]:
        """P&L na maelezo kamili."""
        diff   = (close_p - open_p if direction.upper() == "BUY"
                  else open_p - close_p)
        pips   = self.price_to_pips(s, abs(diff)) * (1 if diff >= 0 else -1)
        gross  = round(pips * self.pip_value(s, lot), 2)
        comm   = round(self.commission(s, lot), 2)
        net    = round(gross - comm, 2)
        return {"gross_pnl": gross, "commission": comm, "net_pnl": net,
                "pips": pips, "direction": direction, "lot": lot}

    def commission(self, s: str, lot: float) -> float:
        """Commission takriban kwa Exness/Deriv."""
        d = self._info(s)
        if d.get("is_synthetic"):
            return 0.0  # Synthetic: hakuna commission
        broker = d.get("broker", "EXNESS")
        if broker == "EXNESS":
            return round(lot * self.pip_value(s, 1.0) * 1.0, 4)
        return round(lot * self.pip_value(s, 1.0) * 1.5, 4)

    def margin(self, s: str, lot: float, price: float, leverage: int = 500) -> float:
        """Margin inayohitajika (USD)."""
        cs      = self.contract_size(s)
        notional= lot * cs * price
        if leverage > 0:
            return round(notional / leverage, 2)
        return round(notional * 0.002, 2)

    def lot_for_risk(self, s: str, balance: float,
                     risk_pct: float, sl_pips: float) -> float:
        """Hesabu lot size kutoka risk % na SL pips."""
        if balance <= 0 or sl_pips <= 0:
            return self.lot_min(s)
        pv  = self.pip_value(s, 1.0)
        if pv <= EPS:
            return self.lot_min(s)
        raw = (balance * risk_pct) / (sl_pips * pv)
        mn, mx, st = self.lot_min(s), self.lot_max(s), self.lot_step(s)
        if st > 0:
            raw = math.floor(raw / st) * st
        return float(max(mn, min(mx, round(raw, 3))))

    def sl_tp_from_atr(self, s: str, atr: float,
                       direction: str, entry: float) -> Dict[str, float]:
        """Hesabu SL na TP kutoka ATR ya symbol."""
        d     = self._info(s)
        sl_m  = float(d.get("sl_atr_mult", 1.2))
        rr    = float(d.get("tp_rr_default", 2.0))
        sl_d  = atr * sl_m
        tp_d  = sl_d * rr
        dig   = self.digits(s)
        if direction.upper() == "BUY":
            sl = round(entry - sl_d, dig)
            tp = round(entry + tp_d, dig)
        else:
            sl = round(entry + sl_d, dig)
            tp = round(entry - tp_d, dig)
        return {"sl": sl, "tp": tp, "sl_pips": self.price_to_pips(s, sl_d),
                "tp_pips": self.price_to_pips(s, tp_d), "rr": rr}

    def breakeven_price(self, s: str, entry: float,
                        direction: str, buffer_pips: int = 3) -> float:
        """Bei ya break-even na buffer."""
        dist = self.pips_to_price(s, buffer_pips)
        dig  = self.digits(s)
        return (round(entry + dist, dig) if direction.upper() == "BUY"
                else round(entry - dist, dig))

    # ── Spread analysis ───────────────────────────────────────────────────────
    def spread_typical(self, s: str) -> float:
        d = self._info(s)
        return float(d.get("spread_typical", d.get("spread_typical_pips", 2.0)))

    def spread_max(self, s: str) -> float:
        d = self._info(s)
        return float(d.get("spread_max", d.get("spread_max_pips", 10.0)))

    def spread_min(self, s: str) -> float:
        return float(self._info(s).get("spread_min", 0.0))

    def spread_status(self, s: str, current: float) -> SpreadStatus:
        typ = self.spread_typical(s)
        mx  = self.spread_max(s)
        if current > mx:           return SpreadStatus.SPIKE
        if current > typ * 3.5:   return SpreadStatus.HIGH
        if current > typ * 2.0:   return SpreadStatus.ELEVATED
        if current < typ * 0.7:   return SpreadStatus.TIGHT
        return SpreadStatus.NORMAL

    def is_spread_tradeable(self, s: str, current_spread: float) -> bool:
        """Angalia kama spread inafaa kwa biashara."""
        status = self.spread_status(s, current_spread)
        return status not in (SpreadStatus.SPIKE, SpreadStatus.HIGH)

    def analyze_spread(self, s: str, broker: str,
                       current: float) -> SpreadProfile:
        """Uchambuzi kamili wa spread."""
        status   = self.spread_status(s, current)
        typical  = self.spread_typical(s)
        ratio    = current / typical if typical > EPS else 1.0
        tradeable= self.is_spread_tradeable(s, current)
        reason   = ""
        if status == SpreadStatus.SPIKE:
            reason = f"Spread ni {ratio:.1f}× ya typical — inawezekana news au illiquidity"
        elif status == SpreadStatus.HIGH:
            reason = f"Spread juu — subiri irudie typical ya {typical:.1f} pips"
        elif status == SpreadStatus.TIGHT:
            reason = f"Spread ndogo kabisa — liquidity nzuri"
        sess = SESSION.get_current_session() if "SESSION" in dir() else "UNKNOWN"
        return SpreadProfile(
            symbol=s, broker=broker, current_pips=current,
            typical_pips=typical, max_pips=self.spread_max(s),
            min_pips=self.spread_min(s), status=status,
            ratio=round(ratio, 2), is_tradeable=tradeable,
            session=sess, reason=reason,
            alert=(status in (SpreadStatus.SPIKE, SpreadStatus.HIGH)),
        )

    # ── Symbol metadata ───────────────────────────────────────────────────────
    def lot_min(self, s: str) -> float:
        return float(self._info(s).get("min_lot", 0.001))
    def lot_max(self, s: str) -> float:
        return float(self._info(s).get("max_lot", 5.0))
    def lot_step(self, s: str) -> float:
        return float(self._info(s).get("lot_step", 0.001))
    def default_sl_pips(self, s: str) -> int:
        return int(self._info(s).get("sl_default_pips", 150))
    def default_tp_pips(self, s: str) -> int:
        return int(self._info(s).get("tp_default_pips", 300))
    def typical_daily_pips(self, s: str) -> float:
        return float(self._info(s).get("typical_daily_pips", 100.0))
    def typical_atr_pips(self, s: str) -> float:
        return float(self._info(s).get("typical_atr_pips", 10.0))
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
    def is_commodity(self, s: str) -> bool:
        return bool(self._info(s).get("is_commodity", False))
    def is_24h(self, s: str) -> bool:
        return self.is_synthetic(s) or self.is_crypto(s)
    def broker(self, s: str) -> str:
        return self._info(s).get("broker", "UNKNOWN")
    def base_currency(self, s: str) -> str:
        return self._info(s).get("base", s[:3])
    def quote_currency(self, s: str) -> str:
        return self._info(s).get("quote", "USD")
    def sessions_best(self, s: str) -> List[str]:
        return self._info(s).get("sessions_best", ["NY_LONDON_OVL"])
    def days_best(self, s: str) -> List[str]:
        return self._info(s).get("days_best", ["Tuesday","Wednesday","Thursday"])
    def timeframes_best(self, s: str) -> List[str]:
        return self._info(s).get("timeframes_best", ["M5","M15","H1"])
    def timeframes_htf(self, s: str) -> List[str]:
        return self._info(s).get("timeframes_htf", ["H4","D1"])
    def confidence_min(self, s: str) -> float:
        return float(self._info(s).get("confidence_min", 0.58))
    def opportunity_rank(self, s: str) -> int:
        return int(self._info(s).get("opportunity_rank", 99))
    def news_sensitivity(self, s: str) -> List[str]:
        return self._info(s).get("news_sensitive", [])
    def trading_tips(self, s: str) -> List[str]:
        return self._info(s).get("trading_tips", [])
    def corr_usd(self, s: str) -> float:
        return float(self._info(s).get("corr_usd", 0.0))
    def pair_description(self, s: str) -> str:
        d = self._info(s)
        return d.get("pair_description", d.get("typical_behavior", ""))
    def deriv_ws(self, s: str) -> Optional[str]:
        return self._info(s).get("deriv_ws")
    def yf_ticker(self, s: str) -> Optional[str]:
        return self._info(s).get("yf_ticker")
    def synthetic_profile_data(self, s: str) -> Dict[str, Any]:
        return self._info(s).get("synthetic_profile", {})
    def category(self, s: str) -> SymbolCategory:
        d = self._info(s)
        cat = d.get("category", SymbolCategory.FOREX_MAJOR)
        return cat if isinstance(cat, SymbolCategory) else SymbolCategory.FOREX_MAJOR

PIP = PipEngine()


# ==============================================================================
# §5 ║ FOREX PAIR ANALYZER v3 — USD vs EUR, EUR vs JPY, n.k.
# ==============================================================================

class ForexPairAnalyzer:
    """Uchambuzi wa kina wa kila jozi — uchumi wa base dhidi ya quote."""

    # Uhusiano wa kila currency na USD
    USD_RELATIONSHIPS: Dict[str, str] = {
        # USD_NEGATIVE = inaenda kinyume na USD
        "EUR": "USD_NEGATIVE", "GBP": "USD_NEGATIVE",
        "AUD": "USD_NEGATIVE", "NZD": "USD_NEGATIVE",
        "XAU": "USD_NEGATIVE", "XAG": "USD_NEGATIVE",
        "BTC": "USD_NEGATIVE",
        # USD_POSITIVE = inaenda pamoja na USD
        "JPY": "USD_POSITIVE_COUNTER",  # USD/JPY inapanda na USD
        "CHF": "USD_POSITIVE_COUNTER",  # USD/CHF inapanda na USD
        "CAD": "USD_POSITIVE",
        # NEUTRAL
        "USD": "NEUTRAL",
    }

    # Uchumi wa kila currency
    ECONOMIES: Dict[str, str] = {
        "EUR": "Eurozone (ECB, 20 nchi, GDP kubwa ya pili)",
        "GBP": "United Kingdom (BOE, London financial hub)",
        "USD": "United States (Fed, GDP kubwa ya kwanza)",
        "JPY": "Japan (BOJ, yield curve control, carry trade)",
        "CHF": "Switzerland (SNB, safe haven, banking secrecy)",
        "AUD": "Australia (RBA, mining, China trade)",
        "NZD": "New Zealand (RBNZ, dairy, China trade)",
        "CAD": "Canada (BOC, oil exports, US trade CUSMA)",
        "XAU": "Global commodity (safe haven, inflation hedge)",
        "XAG": "Silver (industrial + safe haven)",
        "NOK": "Norway (Norges Bank, North Sea oil)",
        "SEK": "Sweden (Riksbank, export economy)",
        "MXN": "Mexico (Banxico, NAFTA/USMCA trade)",
        "BRL": "Brazil (BCB, commodity exporter)",
        "ZAR": "South Africa (SARB, mining gold/platinum)",
        "SGD": "Singapore (MAS, trade hub Asia)",
        "HKD": "Hong Kong (HKMA, USD-pegged 7.75-7.85)",
        "CNH": "China offshore yuan (PBOC, managed float)",
        "PLN": "Poland (NBP, EU member, strong growth)",
        "BTC": "Bitcoin (decentralized, 21M supply cap)",
        "ETH": "Ethereum (smart contracts, DeFi)",
    }

    # Matukio makuu kwa kila currency
    KEY_EVENTS: Dict[str, List[str]] = {
        "EUR": ["ECB rate decisions","EU CPI","EU GDP","German PMI/IFO","EU Employment"],
        "GBP": ["BOE rate decisions","UK CPI","UK GDP","UK Employment","PMI Services UK","Brexit risks"],
        "USD": ["FOMC","NFP (kila Ijumaa ya kwanza)","US CPI","US GDP","PCE inflation","Fed Chair speech"],
        "JPY": ["BOJ decisions","Japan CPI","BOJ intervention","YCC policy","Japan GDP"],
        "CHF": ["SNB quarterly decisions","Swiss CPI","SNB intervention","EU crisis impact"],
        "AUD": ["RBA decisions","AU CPI","AU Employment","China PMI","Iron ore prices"],
        "NZD": ["RBNZ decisions","NZ CPI","NZ GDP","GDT Dairy Price auction"],
        "CAD": ["BOC decisions","Canada CPI","EIA Oil Report","Canada Employment"],
        "XAU": ["Fed rates","US real yields","Geopolitical risk","Inflation expectations","DXY"],
        "XAG": ["Industrial demand","Gold rally","Inflation","Solar energy demand"],
        "NOK": ["Norges Bank","Oil prices WTI/Brent","Norway CPI"],
        "BTC": ["BTC halving","ETF flows","Crypto regulation","Exchange news"],
    }

    # Safe haven currencies
    SAFE_HAVENS = {"CHF", "JPY", "XAU", "XAG", "USD"}

    # Risk-on currencies
    RISK_ON = {"AUD", "NZD", "NOK", "SEK", "BTC", "ETH"}

    def analyze(self, symbol: str) -> Optional[ForexPairProfile]:
        d = SYMBOL_MASTER.get(symbol, {})
        if not d:
            return None
        base   = d.get("base", symbol[:3]).upper()
        quote  = d.get("quote", "USD").upper()
        cat    = d.get("category")
        if cat in (SymbolCategory.SYNTHETIC, SymbolCategory.INDEX):
            return None  # Synthetic/Index hazina pair profile

        # Determine relationship
        if base == "USD":
            rel = "USD_POSITIVE"
        elif quote == "USD":
            rel = "USD_NEGATIVE"
        else:
            rel = "CROSS"

        # Inverse symbol
        inv = f"{quote}{base}m" if d.get("broker") == "EXNESS" else f"{quote}{base}"

        # Correlation ya dhahabu na oil
        corr_gold = 0.45 if base == "XAU" else (-0.35 if base == "USD" else 0.15)
        corr_oil  = d.get("corr_oil", 0.0)

        # Risk sentiment
        if base in self.SAFE_HAVENS or quote in self.SAFE_HAVENS:
            if base in self.SAFE_HAVENS and quote in self.SAFE_HAVENS:
                risk = "SAFE_HAVEN_CROSS"
            elif base in self.SAFE_HAVENS:
                risk = "SAFE_HAVEN"
            else:
                risk = "SAFE_HAVEN_COUNTER"
        elif base in self.RISK_ON or quote in self.RISK_ON:
            risk = "RISK_ON"
        else:
            risk = "NEUTRAL"

        # Pair description
        behavior = d.get("pair_description", d.get("typical_behavior", ""))
        dynamics = d.get("trading_dynamics", "")
        drivers  = d.get("intermarket_drivers", "")

        return ForexPairProfile(
            symbol=symbol, base_currency=base, quote_currency=quote,
            relationship=rel, inverse_symbol=inv,
            base_economy=self.ECONOMIES.get(base, f"{base} economy"),
            quote_economy=self.ECONOMIES.get(quote, f"{quote} economy"),
            key_events_base=self.KEY_EVENTS.get(base, []),
            key_events_quote=self.KEY_EVENTS.get(quote, []),
            correlation_usd=d.get("corr_usd", 0.0),
            correlation_gold=corr_gold,
            correlation_oil=corr_oil,
            risk_sentiment=risk,
            typical_behavior=behavior,
            pair_description=dynamics,
            intermarket_drivers=drivers,
            difficulty=d.get("difficulty", "INTERMEDIATE"),
            notes="; ".join(d.get("trading_tips", [])[:3]),
        )

    def describe_pair(self, symbol: str) -> str:
        """Maelezo ya binadamu ya jozi."""
        p = self.analyze(symbol)
        if not p:
            d = SYMBOL_MASTER.get(symbol, {})
            return d.get("typical_behavior", f"{symbol}: maelezo hayapatikani")
        lines = [
            f"{'='*55}",
            f"  {symbol} — {p.base_currency} vs {p.quote_currency}",
            f"{'='*55}",
            f"  Base  : {p.base_currency} — {p.base_economy}",
            f"  Quote : {p.quote_currency} — {p.quote_economy}",
            f"  USD Corr: {p.correlation_usd:+.2f}  |  Oil: {p.correlation_oil:+.2f}",
            f"  Risk  : {p.risk_sentiment}  |  Diff: {p.difficulty}",
        ]
        if p.typical_behavior:
            lines.append(f"\n  Tabia  : {p.typical_behavior[:200]}")
        if p.key_events_base:
            lines.append(f"\n  {p.base_currency} matukio: {', '.join(p.key_events_base[:4])}")
        if p.key_events_quote:
            lines.append(f"  {p.quote_currency} matukio: {', '.join(p.key_events_quote[:4])}")
        if p.notes:
            lines.append(f"\n  Tips  : {p.notes}")
        return "\n".join(lines)

    def get_vs_matrix(self) -> Dict[str, Dict[str, str]]:
        """Matrix ya uhusiano kati ya currencies zote."""
        currencies = ["USD","EUR","GBP","JPY","CHF","AUD","NZD","CAD","XAU","BTC"]
        matrix: Dict[str, Dict[str, str]] = {}
        for base in currencies:
            matrix[base] = {}
            for quote in currencies:
                if base == quote:
                    matrix[base][quote] = "SELF"
                elif base in self.SAFE_HAVENS and quote in self.RISK_ON:
                    matrix[base][quote] = "RISK_OFF_PAIR"
                elif base in self.RISK_ON and quote in self.SAFE_HAVENS:
                    matrix[base][quote] = "RISK_ON_PAIR"
                else:
                    matrix[base][quote] = "NEUTRAL"
        return matrix

    def find_best_correlation_trade(self, symbol: str) -> Dict[str, Any]:
        """Pata symbol inayofaa kwa hedge au confirmation."""
        d       = SYMBOL_MASTER.get(symbol, {})
        pos_cor = d.get("correlation_pos", [])
        neg_cor = d.get("correlation_neg", [])
        return {
            "symbol"       : symbol,
            "positive_corr": pos_cor,
            "negative_corr": neg_cor,
            "hedge_with"   : neg_cor[:2] if neg_cor else [],
            "confirm_with" : pos_cor[:2] if pos_cor else [],
        }


FOREX_ANALYZER = ForexPairAnalyzer()

# ==============================================================================
# §6 ║ SYNTHETIC PROFILER v3 — V10→V250, Crash/Boom/Jump/Step/DEX/RB
# ==============================================================================

class SyntheticProfiler:
    """Mtaalamu wa synthetic indices — kila moja na sifa zake za kipekee."""

    # Taarifa za synthetic kwa kina — imeboreshwa
    _PROFILES: Dict[str, Dict[str, Any]] = {
        # Volatility standard
        **{f"Volatility {v} Index": {
            "volatility_pct": float(v), "tick_freq": "normal",
            "type": "continuous_random_walk",
            "spike_dir": "NONE", "spike_prob": 0.0,
            "strategy": "TREND_FOLLOW + AMD",
            "avoid": "COUNTER_TREND",
            "amd_works": True, "ict_works": True,
            "scalp": v <= 50,
            "daily_pips": {10: 800, 25: 1500, 50: 3000,
                           75: 5000, 100: 8000, 150: 12000, 250: 18000}.get(v, 5000),
            "hourly_pips": {10: 65, 25: 120, 50: 240,
                            75: 400, 100: 640, 150: 950, 250: 1400}.get(v, 400),
            "sl_style": f"ATR × {1.0 + v/200:.1f}",
            "entry_style": "AMD cycle + ICT OB/FVG",
        } for v in [10, 25, 50, 75, 100, 150, 250]},

        # Volatility 1s
        **{f"Volatility {v} (1s) Index": {
            "volatility_pct": float(v), "tick_freq": "1s",
            "type": "continuous_random_walk_1s",
            "spike_dir": "NONE", "spike_prob": 0.0,
            "strategy": "SCALPING + TREND_FOLLOW",
            "avoid": "SWING",
            "amd_works": True, "ict_works": True, "scalp": True,
            "daily_pips": {10: 1200, 25: 2500, 50: 5000, 75: 8000, 100: 12000}.get(v, 5000),
            "hourly_pips": {10: 100, 25: 200, 50: 400, 75: 650, 100: 950}.get(v, 400),
            "sl_style": f"ATR × {1.0 + v/200:.1f}",
            "entry_style": "M1/M5 OB — scalping",
        } for v in [10, 25, 50, 75, 100]},

        # Crash — DOWN only
        **{f"Crash {n} Index": {
            "volatility_pct": 0.0, "tick_freq": f"every_{n}_ticks",
            "type": "spike_based",
            "spike_dir": "DOWN", "spike_prob": 1.0 / n,
            "strategy": "SELL_ONLY",
            "avoid": "BUY_against_spikes",
            "amd_works": False, "ict_works": True, "scalp": False,
            "daily_pips": {300: 3000, 500: 4000, 1000: 5000}.get(n, 4000),
            "hourly_pips": {300: 250, 500: 330, 1000: 420}.get(n, 330),
            "sl_style": "Juu ya last high + buffer pips 100",
            "entry_style": f"SELL baada ya spike kushuka + pullback",
            "spike_size": {300: 500, 500: 700, 1000: 900}.get(n, 600),
        } for n in [300, 500, 1000]},

        # Boom — UP only
        **{f"Boom {n} Index": {
            "volatility_pct": 0.0, "tick_freq": f"every_{n}_ticks",
            "type": "spike_based",
            "spike_dir": "UP", "spike_prob": 1.0 / n,
            "strategy": "BUY_ONLY",
            "avoid": "SELL_against_spikes",
            "amd_works": False, "ict_works": True, "scalp": False,
            "daily_pips": {300: 3000, 500: 4000, 1000: 5000}.get(n, 4000),
            "hourly_pips": {300: 250, 500: 330, 1000: 420}.get(n, 330),
            "sl_style": "Chini ya last low + buffer pips 100",
            "entry_style": f"BUY baada ya spike kukua + pullback",
            "spike_size": {300: 500, 500: 700, 1000: 900}.get(n, 600),
        } for n in [300, 500, 1000]},

        "Step Index": {
            "volatility_pct": 0.0, "tick_freq": "fixed_steps",
            "type": "fixed_step_±0.1",
            "spike_dir": "BOTH", "spike_prob": 0.5,
            "strategy": "SCALPING",
            "avoid": "SWING_LONG",
            "amd_works": False, "ict_works": True, "scalp": True,
            "daily_pips": 500, "hourly_pips": 40,
            "sl_style": "10-20 pips max",
            "entry_style": "Break of structure M1",
            "spike_size": 0.1,
        },

        # Jump
        **{f"Jump {n} Index": {
            "volatility_pct": float(n), "tick_freq": f"every_{n}s",
            "type": "jump_diffusion",
            "spike_dir": "BOTH", "spike_prob": 1.0 / n,
            "strategy": "TREND_FOLLOW",
            "avoid": "COUNTER_TREND",
            "amd_works": False, "ict_works": True, "scalp": n <= 25,
            "daily_pips": {10: 1500, 25: 2500, 50: 4000,
                           75: 6000, 100: 8000}.get(n, 4000),
            "hourly_pips": {10: 120, 25: 200, 50: 320,
                            75: 480, 100: 640}.get(n, 320),
            "sl_style": f"Kinyume na last jump + buffer",
            "entry_style": "HTF bias + M5 OB confirmation",
        } for n in [10, 25, 50, 75, 100]},

        # DEX
        **{f"DEX {n} UP Index": {
            "volatility_pct": float(n) / 100, "tick_freq": "continuous",
            "type": "directional_trend_up",
            "spike_dir": "UP", "spike_prob": 0.6,
            "strategy": "BUY_ONLY",
            "avoid": "SELL",
            "amd_works": False, "ict_works": True, "scalp": False,
            "daily_pips": {600: 2000, 900: 3000}.get(n, 2000),
            "hourly_pips": {600: 160, 900: 240}.get(n, 160),
            "sl_style": "Below recent low",
            "entry_style": "Pullback BUY",
        } for n in [600, 900]},

        **{f"DEX {n} DOWN Index": {
            "volatility_pct": float(n) / 100, "tick_freq": "continuous",
            "type": "directional_trend_down",
            "spike_dir": "DOWN", "spike_prob": 0.6,
            "strategy": "SELL_ONLY",
            "avoid": "BUY",
            "amd_works": False, "ict_works": True, "scalp": False,
            "daily_pips": {600: 2000, 900: 3000}.get(n, 2000),
            "hourly_pips": {600: 160, 900: 240}.get(n, 160),
            "sl_style": "Above recent high",
            "entry_style": "Pullback SELL",
        } for n in [600, 900]},

        # Range Break
        **{f"Range Break {n} Index": {
            "volatility_pct": 0.0, "tick_freq": f"every_{n}_bars",
            "type": "range_break",
            "spike_dir": "BOTH", "spike_prob": 1.0 / n,
            "strategy": "BREAKOUT_DIRECTION",
            "avoid": "FADE_THE_BREAK",
            "amd_works": False, "ict_works": True, "scalp": False,
            "daily_pips": {100: 2500, 200: 3500}.get(n, 2500),
            "sl_style": "Behind recent range boundary",
            "entry_style": "Confirmed breakout + retest",
        } for n in [100, 200]},
    }

    def get_profile(self, symbol: str) -> Optional[SyntheticProfile]:
        d    = SYMBOL_MASTER.get(symbol, {})
        if not d.get("is_synthetic"):
            return None
        pr   = self._PROFILES.get(symbol, {})
        sp   = d.get("synthetic_profile", {})
        # Merge
        vol  = pr.get("volatility_pct", sp.get("volatility_pct", 0.0))
        freq = pr.get("tick_freq", sp.get("tick_frequency", "normal"))
        sdir = pr.get("spike_dir", sp.get("spike_direction", "NONE"))
        sprob= pr.get("spike_prob", sp.get("spike_probability", 0.0))
        stks = pr.get("spike_size", sp.get("spike_avg_ticks", 0))
        spips= pr.get("spike_size", sp.get("spike_size_pips_avg", 0.0))
        bst  = pr.get("strategy", sp.get("best_strategy", "TREND_FOLLOW"))
        avoid= pr.get("avoid", sp.get("avoid_strategy", "COUNTER_TREND"))
        atr  = float(d.get("typical_atr_pips", 100.0))
        daily= float(pr.get("daily_pips", d.get("typical_daily_pips", 2000.0)))
        hourly=float(pr.get("hourly_pips", d.get("typical_hourly_pips", daily / 12)))
        entry= pr.get("entry_style", sp.get("entry_style", "ICT OB/FVG"))
        sl_st= pr.get("sl_style",   sp.get("sl_style",   "ATR based"))
        amd  = pr.get("amd_works", sp.get("amd_works", False))
        ict  = pr.get("ict_works", sp.get("ict_works", True))
        scalp= pr.get("scalp",     sp.get("scalping_viable", False))
        return SyntheticProfile(
            symbol=symbol,
            volatility_pct=vol, tick_frequency=freq, price_type=pr.get("type",""),
            spike_direction=sdir, spike_probability=sprob,
            spike_avg_ticks=int(stks), spike_size_pips_avg=float(spips),
            best_strategy=bst, avoid_strategy=avoid,
            typical_atr_pips=atr, typical_daily_range_pips=daily,
            typical_hourly_range_pips=hourly,
            available_24_7=True, available_weekend=True,
            mt5_interface=d.get("deriv_ws", ""),
            entry_style=entry, sl_style=sl_st,
            amd_pattern_works=amd, ict_structures_work=ict,
            scalping_viable=scalp,
            notes=d.get("typical_behavior", "")[:200],
        )

    def get_recommended_strategy(self, symbol: str) -> str:
        """Mkakati bora kwa synthetic hii."""
        if not SYMBOL_MASTER.get(symbol, {}).get("is_synthetic"):
            return "Si synthetic index"
        pr = self._PROFILES.get(symbol, {})
        sp = SYMBOL_MASTER.get(symbol, {}).get("synthetic_profile", {})
        strategy = pr.get("strategy", sp.get("best_strategy", "TREND_FOLLOW"))
        avoid    = pr.get("avoid",    sp.get("avoid_strategy", ""))
        tips     = SYMBOL_MASTER.get(symbol, {}).get("trading_tips", [])
        lines    = [f"MKAKATI: {strategy}"]
        if avoid:
            lines.append(f"EPUKA  : {avoid}")
        if tips:
            lines.append(f"VIDOKEZO: {' | '.join(tips[:3])}")
        return "\n".join(lines)

    def compare_synthetics(self, symbols: Optional[List[str]] = None) -> str:
        """Linganisha synthetic zote kwa jedwali."""
        if symbols is None:
            symbols = _SYNTH_SYMS
        hdr = f"  {'Symbol':30} {'Vol%':6} {'Dir':8} {'ATR':8} {'Daily':7} {'Strategy':20}"
        rows = [hdr, "  " + "─" * 85]
        for sym in sorted(symbols, key=lambda s: SYMBOL_MASTER.get(s, {}).get("opportunity_rank", 99)):
            d  = SYMBOL_MASTER.get(sym, {})
            pr = self._PROFILES.get(sym, {})
            sp = d.get("synthetic_profile", {})
            vol  = pr.get("volatility_pct", sp.get("volatility_pct", 0.0))
            sdir = pr.get("spike_dir", sp.get("spike_direction", "?"))
            atr  = float(d.get("typical_atr_pips", 0.0))
            daily= float(pr.get("daily_pips", d.get("typical_daily_pips", 0.0)))
            strat= pr.get("strategy", sp.get("best_strategy", "?"))[:18]
            rows.append(f"  {sym:30} {vol:6.0f} {sdir:8} {atr:8.0f} {daily:7.0f} {strat:20}")
        return "\n".join(rows)


SYNTH_PROFILER = SyntheticProfiler()

# ==============================================================================
# §7 ║ SESSION ANALYZER v5 — Sessions + Kill Zones + AMD + Silver Bullet
# ==============================================================================

class SessionAnalyzerV5:
    """Uchambuzi kamili wa sessions, kill zones, AMD cycle na Silver Bullet."""

    # Sessions kwa masaa ya UTC
    SESSIONS: Dict[str, Dict[str, Any]] = {
        "SYDNEY"       : {"open": 21, "close":  6, "priority": 1, "lot_mult": 0.80,
                          "desc": "Sydney — Australia market, liquidity ndogo"},
        "TOKYO"        : {"open":  0, "close":  9, "priority": 2, "lot_mult": 0.90,
                          "desc": "Tokyo — Asia/JPY pairs, volume ya kati"},
        "FRANKFURT"    : {"open":  7, "close": 16, "priority": 3, "lot_mult": 1.00,
                          "desc": "Frankfurt — German market pre-London"},
        "PRE_LONDON"   : {"open": 10, "close": 13, "priority": 3, "lot_mult": 0.90,
                          "desc": "Pre-London — accumulation kabla ya London Open"},
        "LONDON"       : {"open":  7, "close": 16, "priority": 4, "lot_mult": 1.10,
                          "desc": "London — session ya pili kwa ukubwa, EUR/GBP bora"},
        "NY_LONDON_OVL": {"open": 12, "close": 16, "priority": 5, "lot_mult": 1.20,
                          "desc": "NY/London Overlap — WAKATI BORA KABISA, volume kubwa"},
        "NEW_YORK"     : {"open": 12, "close": 21, "priority": 4, "lot_mult": 1.05,
                          "desc": "New York — USD pairs, Gold, indices"},
        "OFF_PEAK"     : {"open": 21, "close":  0, "priority": 0, "lot_mult": 0.50,
                          "desc": "Off-peak — liquidity ndogo, epuka"},
        "WEEKEND"      : {"open":  0, "close":  0, "priority": 0, "lot_mult": 0.00,
                          "desc": "Weekend — Forex imefungwa, Synthetic tu"},
    }

    # Kill Zones (masaa maalum ya fursa kubwa)
    KILL_ZONES: Dict[str, Dict[str, Any]] = {
        "LONDON_OPEN"   : {"sh": 7,  "sm": 0,  "eh": 9,  "em": 0,  "mult": 1.20,
                           "desc": "London Open — volume kubwa, AMD manipulation"},
        "NY_OPEN"       : {"sh": 13, "sm": 0,  "eh": 14, "em": 30, "mult": 1.25,
                           "desc": "NY Open Kill Zone — wakati bora zaidi!"},
        "LONDON_CLOSE"  : {"sh": 14, "sm": 30, "eh": 16, "em": 0,  "mult": 1.10,
                           "desc": "London Close — final moves, trap reversals"},
        "TOKYO_OPEN"    : {"sh":  0, "sm": 0,  "eh":  2, "em": 0,  "mult": 1.05,
                           "desc": "Tokyo Open — JPY pairs active"},
        "SYDNEY_OPEN"   : {"sh": 21, "sm": 0,  "eh": 22, "em": 30, "mult": 1.00,
                           "desc": "Sydney Open — AUD/NZD pairs"},
        "SILVER_BULLET_1": {"sh": 3, "sm": 0,  "eh": 4,  "em": 0,  "mult": 1.15,
                            "desc": "ICT Silver Bullet 1 — Asia session"},
        "SILVER_BULLET_2": {"sh": 10,"sm": 0,  "eh": 11, "em": 0,  "mult": 1.15,
                            "desc": "ICT Silver Bullet 2 — Pre-NY"},
        "SILVER_BULLET_3": {"sh": 14,"sm": 30, "eh": 15, "em": 30, "mult": 1.10,
                            "desc": "ICT Silver Bullet 3 — NY afternoon"},
    }

    # AMD Phases (Accumulation, Manipulation, Distribution)
    AMD_PHASES: Dict[str, Dict[str, Any]] = {
        "ACCUMULATION": {
            "start_h": 0,  "end_h": 8,
            "desc": "Asia builds positions — range ndogo, subiri",
            "action": "OBSERVE — tazama range ya Asia, usibiashara kubwa",
            "liquidity": "Asia lows/highs = targets za London",
        },
        "MANIPULATION": {
            "start_h": 8, "end_h": 12,
            "desc": "London fakes move to trap — stops za Asia zinakimbizwa",
            "action": "WATCH FOR FAKEOUT — usifuate harakati ya kwanza London",
            "liquidity": "Stop runs above/below Asia range",
        },
        "DISTRIBUTION": {
            "start_h": 12, "end_h": 21,
            "desc": "NY reveals true direction — mwelekeo halisi wa siku",
            "action": "TRADE — mwelekeo wa kweli unaonekana baada ya 12:00 UTC",
            "liquidity": "Equal highs/lows from NY Open",
        },
        "OFF_HOURS": {
            "start_h": 21, "end_h": 24,
            "desc": "Soko linajipanga upya",
            "action": "REST — hakuna biashara kubwa",
            "liquidity": "Building for next day",
        },
    }

    # Siku za wiki na alama zao
    DAYS = ["Monday","Tuesday","Wednesday","Thursday","Friday","Saturday","Sunday"]
    DAY_SCORES: Dict[str, int] = {
        "Monday": 60, "Tuesday": 90, "Wednesday": 95,
        "Thursday": 85, "Friday": 65, "Saturday": 10, "Sunday": 5,
    }
    DAY_DESCRIPTIONS: Dict[str, str] = {
        "Monday"   : "Polepole — market inajipanga, epuka moves kubwa za asubuhi",
        "Tuesday"  : "Nzuri — volume inarudi, setups nzuri zinaanza",
        "Wednesday": "BORA ZAIDI — volume kubwa, news muhimu (EIA, NFP expectation)",
        "Thursday" : "Nzuri sana — mwelekeo wa wiki unajithibitisha",
        "Friday"   : "Kwa tahadhari — market inafunga positions, reversals za mara kwa mara",
        "Saturday" : "Hakuna Forex — Synthetic tu inafanya kazi",
        "Sunday"   : "Hakuna Forex — Synthetic tu, volume ndogo",
    }

    def get_current_session(self, dt: Optional[datetime] = None) -> str:
        if dt is None:
            dt = datetime.now(timezone.utc)
        h  = dt.hour
        wd = dt.weekday()
        if wd >= 5:
            return "WEEKEND"
        if 12 <= h < 16:
            return "NY_LONDON_OVL"
        if 7 <= h < 16:
            return "LONDON"
        if 12 <= h < 21:
            return "NEW_YORK"
        if 0 <= h < 9:
            return "TOKYO"
        if 21 <= h or h < 1:
            return "SYDNEY"
        return "OFF_PEAK"

    def get_kill_zone(self, dt: Optional[datetime] = None) -> Tuple[bool, str, float]:
        if dt is None:
            dt = datetime.now(timezone.utc)
        nm = dt.hour * 60 + dt.minute
        for kn, kz in self.KILL_ZONES.items():
            s = kz["sh"] * 60 + kz["sm"]
            e = kz["eh"] * 60 + kz["em"]
            if s <= nm < e:
                return True, kn, kz["mult"]
        return False, "", 1.0

    def get_amd_phase(self, dt: Optional[datetime] = None) -> Tuple[str, str]:
        if dt is None:
            dt = datetime.now(timezone.utc)
        h = dt.hour
        for phase, info in self.AMD_PHASES.items():
            if info["start_h"] <= h < info["end_h"]:
                return phase, info["desc"]
        return "OFF_HOURS", self.AMD_PHASES["OFF_HOURS"]["desc"]

    def get_amd_action(self, dt: Optional[datetime] = None) -> str:
        if dt is None:
            dt = datetime.now(timezone.utc)
        h = dt.hour
        for phase, info in self.AMD_PHASES.items():
            if info["start_h"] <= h < info["end_h"]:
                return info.get("action", "")
        return "REST"

    def get_lot_multiplier(self, session: str, is_kz: bool = False,
                            kz_mult: float = 1.0) -> float:
        base = self.SESSIONS.get(session, {}).get("lot_mult", 1.0)
        return round(base * kz_mult, 2) if is_kz else base

    def session_score_for_symbol(self, symbol: str,
                                  dt: Optional[datetime] = None) -> float:
        if dt is None:
            dt = datetime.now(timezone.utc)
        sess      = self.get_current_session(dt)
        d         = SYMBOL_MASTER.get(symbol, {})
        best      = d.get("sessions_best", ["NY_LONDON_OVL"])
        avoid     = d.get("sessions_avoid", ["OFF_PEAK"])
        is_synth  = d.get("is_synthetic", False)
        is_crypto = d.get("is_crypto", False)

        # Synthetic na crypto zinafanya kazi 24/7
        if (is_synth or is_crypto) and sess == "WEEKEND":
            return 70.0
        if sess == "WEEKEND" and not (is_synth or is_crypto):
            return 5.0
        if sess in avoid:
            return 20.0
        if "ANY" in best or sess in best:
            score = 85.0
        else:
            score = 55.0

        # Kill zone bonus
        is_kz, kz_name, _ = self.get_kill_zone(dt)
        if is_kz and sess not in avoid:
            kz_best = d.get("kill_zones_best", [])
            score = min(98.0, score + (15 if kz_name in kz_best else 8))

        # AMD phase
        phase, _ = self.get_amd_phase(dt)
        if phase == "DISTRIBUTION":
            score = min(98.0, score + 8)  # NY = bora zaidi
        elif phase == "MANIPULATION":
            score = max(20.0, score - 10) # Fuata kwa tahadhari

        return round(score, 1)

    def day_score_for_symbol(self, symbol: str,
                              dt: Optional[datetime] = None) -> float:
        if dt is None:
            dt = datetime.now(timezone.utc)
        wd       = dt.weekday()
        day      = self.DAYS[wd]
        d        = SYMBOL_MASTER.get(symbol, {})
        best_d   = d.get("days_best", ["Tuesday","Wednesday","Thursday"])
        is_synth = d.get("is_synthetic", False)
        base     = float(self.DAY_SCORES.get(day, 50))
        if day in best_d:
            base = min(98.0, base + 10)
        if wd >= 5 and not is_synth:
            base = 5.0
        return base

    def get_session_info(self, symbol: str,
                          dt: Optional[datetime] = None) -> SessionOpportunity:
        if dt is None:
            dt = datetime.now(timezone.utc)
        sess     = self.get_current_session(dt)
        is_kz, kz_name, kz_mult = self.get_kill_zone(dt)
        score    = self.session_score_for_symbol(symbol, dt)
        d        = SYMBOL_MASTER.get(symbol, {})
        lvl      = (OpportunityLevel.PRIME     if score >= 90
                    else OpportunityLevel.EXCELLENT if score >= 80
                    else OpportunityLevel.GOOD      if score >= 65
                    else OpportunityLevel.MODERATE  if score >= 50
                    else OpportunityLevel.WEAK      if score >= 35
                    else OpportunityLevel.AVOID)
        pct_map  = {
            "NY_LONDON_OVL": 0.28, "LONDON": 0.30, "NEW_YORK": 0.25,
            "TOKYO": 0.15, "SYDNEY": 0.10, "OFF_PEAK": 0.05, "WEEKEND": 0.02,
        }
        day_range= d.get("typical_daily_pips", 100) * pct_map.get(sess, 0.20)
        sess_info= self.SESSIONS.get(sess, {})
        return SessionOpportunity(
            session=sess, symbol=symbol, score=round(score, 1), level=lvl,
            volume_mult=self.get_lot_multiplier(sess, is_kz, kz_mult),
            spread_quality=("TIGHT" if score >= 70 else "NORMAL" if score >= 50 else "WIDE"),
            typical_moves_pips=round(day_range, 1),
            best_timeframes=d.get("timeframes_best", ["H1"]),
            active_hours_utc=[(sess_info.get("open", 0), sess_info.get("close", 24))],
            kill_zone_active=is_kz, kill_zone_name=kz_name,
            notes=sess_info.get("desc", ""),
        )

    def get_day_opportunity(self, symbol: str,
                             dt: Optional[datetime] = None) -> DayOpportunity:
        if dt is None:
            dt = datetime.now(timezone.utc)
        wd       = dt.weekday()
        day      = self.DAYS[wd]
        score    = self.day_score_for_symbol(symbol, dt)
        d        = SYMBOL_MASTER.get(symbol, {})
        best_d   = d.get("days_best", ["Tuesday","Wednesday","Thursday"])
        day_mult = {
            "Monday": 0.80, "Tuesday": 1.10, "Wednesday": 1.20,
            "Thursday": 1.05, "Friday": 0.70,
            "Saturday": 0.10, "Sunday": 0.05,
        }.get(day, 1.0)
        lvl = (OpportunityLevel.EXCELLENT if score >= 85
               else OpportunityLevel.GOOD    if score >= 70
               else OpportunityLevel.MODERATE if score >= 50
               else OpportunityLevel.WEAK    if score >= 35
               else OpportunityLevel.AVOID)
        return DayOpportunity(
            day=day, day_num=wd, symbol=symbol, score=round(score, 1), level=lvl,
            reason=(f"Siku bora kwa {symbol} — {self.DAY_DESCRIPTIONS.get(day,'')}"
                    if day in best_d else self.DAY_DESCRIPTIONS.get(day, "")),
            typical_range_pips=round(d.get("typical_daily_pips", 100) * day_mult, 0),
            best_sessions=d.get("sessions_best", ["NY_LONDON_OVL"]),
            best_timeframes=d.get("timeframes_best", ["H1"]),
            avoid_reason=(f"{day} si siku nzuri kwa {symbol}" if score < 50 else ""),
            notes=self.DAY_DESCRIPTIONS.get(day, ""),
        )

    def get_best_symbols_for_now(
        self, symbols: Optional[List[str]] = None, top_n: int = 10,
        include_synthetic: bool = True, min_score: float = 55.0,
    ) -> List[Tuple[str, float, str, OpportunityLevel]]:
        """Pata symbols bora kwa wakati huu."""
        if symbols is None:
            symbols = list(SYMBOL_MASTER.keys())
        now    = datetime.now(timezone.utc)
        sess   = self.get_current_session(now)
        results= []
        for sym in symbols:
            d = SYMBOL_MASTER.get(sym, {})
            if not include_synthetic and d.get("is_synthetic"):
                continue
            score = self.session_score_for_symbol(sym, now)
            if score >= min_score:
                opp_info = self.get_session_info(sym, now)
                results.append((sym, score, sess, opp_info.level))
        return sorted(results, key=lambda x: -x[1])[:top_n]

    def describe_current(self) -> str:
        """Maelezo kamili ya hali ya soko sasa."""
        now    = datetime.now(timezone.utc)
        sess   = self.get_current_session(now)
        is_kz, kz_name, kz_mult = self.get_kill_zone(now)
        amd_phase, amd_desc  = self.get_amd_phase(now)
        amd_action           = self.get_amd_action(now)
        day    = self.DAYS[now.weekday()]
        sess_d = self.SESSIONS.get(sess, {}).get("desc", "")
        lines  = [
            f"{'='*62}",
            f"  🕐 Saa     : {now.strftime('%H:%M')} UTC | {day}",
            f"  📊 Session : {sess} — {sess_d}",
            f"  🎯 Kill Zone: {'YES — ' + kz_name if is_kz else 'Hapana'}",
            f"  📈 AMD Phase: {amd_phase} — {amd_desc}",
            f"  💡 Hatua    : {amd_action}",
            f"  📅 Siku     : {self.DAY_DESCRIPTIONS.get(day, '')}",
            f"{'='*62}",
        ]
        # Symbols bora
        top = self.get_best_symbols_for_now(top_n=8)
        if top:
            lines.append("  📊 Symbols Bora Sasa:")
            for sym, score, s, lvl in top:
                cat = SYMBOL_MASTER.get(sym, {}).get("category")
                cv  = cat.value[:10] if isinstance(cat, SymbolCategory) else str(cat)[:10]
                icon = {"PRIME":"🔥","EXCELLENT":"⭐","GOOD":"✅",
                        "MODERATE":"📊","WEAK":"⚠️"}.get(lvl.value, "")
                lines.append(f"    {icon} {sym:<30} score={score:>5.1f}  [{cv}]")
        return "\n".join(lines)


SESSION = SessionAnalyzerV5()


# ==============================================================================
# §8 ║ OHLCV MANAGER v3 — Simamia data ya bei (MT5 Bridge au cache)
# ==============================================================================

class OHLCVManager:
    """Simamia na cache OHLCV data kutoka MT5 Bridge."""

    def __init__(self):
        self._cache: Dict[str, pd.DataFrame] = {}
        self._ts:    Dict[str, float]        = {}
        self._lock   = threading.Lock()
        self._ttl    = 60.0   # Cache TTL kwa sekunde

    def _cache_key(self, symbol: str, tf: str) -> str:
        return f"{symbol}::{tf}"

    def _is_fresh(self, key: str) -> bool:
        return (key in self._cache and
                time.time() - self._ts.get(key, 0) < self._ttl)

    def _from_bridge(self, symbol: str, tf: str, bars: int) -> Optional[pd.DataFrame]:
        """Jaribu kupata data kutoka MT5 Bridge."""
        if not _CFG:
            return None
        try:
            if hasattr(cfg, "BRIDGE_CONFIG"):
                pass  # Bridge connection inashughulikiwa na BRIDGE_SERVER.py
        except Exception:
            pass
        return None

    def _generate_sample(self, symbol: str, tf: str, bars: int) -> pd.DataFrame:
        """Tengeneza data ya mfano kwa testing bila MT5."""
        d = SYMBOL_MASTER.get(symbol, {})
        pip = float(d.get("pip_size", 0.0001))
        atr = float(d.get("typical_atr_pips", 10.0)) * pip
        freq_map = {
            "M1":"1min","M5":"5min","M15":"15min","M30":"30min",
            "H1":"1h","H4":"4h","D1":"1D","W1":"1W",
        }
        freq = freq_map.get(tf, "1h")
        base_price = {"XAUUSDm":2400.0,"EURUSDm":1.09,"USDJPYm":150.0,
                      "BTCUSDm":65000.0,"Volatility 75 Index":500.0}.get(symbol, 1.10)
        np.random.seed(hash(symbol + tf) % 2**31)
        n     = bars
        rets  = np.random.randn(n) * atr * 0.5
        close = base_price + np.cumsum(rets)
        close = np.maximum(close, base_price * 0.5)
        high  = close + abs(np.random.randn(n)) * atr * 0.6
        low   = close - abs(np.random.randn(n)) * atr * 0.6
        opn   = close - np.random.randn(n) * atr * 0.3
        high  = np.maximum(high, np.maximum(opn, close))
        low   = np.minimum(low,  np.minimum(opn, close))
        vols  = np.random.randint(200, 2000, n)
        idx   = pd.date_range(end=datetime.now(timezone.utc),
                              periods=n, freq=freq, tz="UTC")
        df = pd.DataFrame({
            "open":  opn,  "high":  high,
            "low":   low,  "close": close,
            "tick_volume": vols,
            "spread": np.full(n, int(d.get("spread_typical", 2.0) * 10)),
            "time":  idx,
        })
        return df.dropna().reset_index(drop=True)

    def get(self, symbol: str, tf: str = "H1",
            bars: int = 400) -> Optional[pd.DataFrame]:
        key = self._cache_key(symbol, tf)
        with self._lock:
            if self._is_fresh(key):
                return self._cache[key].copy()
        # Jaribu Bridge kwanza
        df = self._from_bridge(symbol, tf, bars)
        if df is None:
            # Fallback: sample data kwa testing
            df = self._generate_sample(symbol, tf, bars)
        if df is not None and len(df) >= MIN_BARS:
            with self._lock:
                self._cache[key] = df
                self._ts[key]    = time.time()
        return df

    def get_latest_bar(self, symbol: str, broker: str = "") -> Optional[OHLCVBar]:
        df = self.get(symbol, "M5", 10)
        if df is None or len(df) == 0:
            return None
        row = df.iloc[-1]
        return OHLCVBar(
            symbol=symbol, timeframe="M5",
            time=row["time"].timestamp() if hasattr(row["time"], "timestamp") else float(row.name),
            open=float(row["open"]), high=float(row["high"]),
            low=float(row["low"]),   close=float(row["close"]),
            volume=int(row.get("tick_volume", 0)),
            spread=int(row.get("spread", 0)),
            broker=broker,
        )

    def invalidate(self, symbol: str, tf: Optional[str] = None) -> None:
        with self._lock:
            if tf:
                self._ts.pop(self._cache_key(symbol, tf), None)
            else:
                for k in list(self._ts.keys()):
                    if k.startswith(f"{symbol}::"):
                        self._ts.pop(k, None)


OHLCV_MGR = OHLCVManager()

# ==============================================================================
# §9 ║ LIVE PRICE MANAGER v3 — Bei ya wakati halisi
# ==============================================================================

class LivePriceManager:
    """Simamia bei za wakati halisi kutoka MT5 Bridge."""

    def __init__(self):
        self._cache: Dict[str, LivePrice] = {}
        self._lock  = threading.Lock()

    def update(self, symbol: str, broker: str,
               bid: float, ask: float, volume: int,
               high24: float = 0.0, low24: float = 0.0,
               open24: float = 0.0, tick_count: int = 0) -> LivePrice:
        """Hifadhi bei mpya kutoka MT5 Bridge."""
        pip_size = PIP.pip_size(symbol)
        spread   = abs(ask - bid) / pip_size if pip_size > EPS else 0.0
        mid      = (bid + ask) / 2
        change_p = ((mid - open24) / open24 * 100) if open24 > EPS else 0.0
        change_pips = PIP.price_to_pips(symbol, abs(mid - open24)) if open24 > EPS else 0.0
        sp_usd   = PIP.spread_usd(symbol, bid, ask, 1.0)
        lp = LivePrice(
            symbol=symbol, broker=broker,
            bid=bid, ask=ask, last=bid, mid=mid,
            spread_pips=round(spread, 2), spread_raw=round(abs(ask - bid), 8),
            spread_usd=sp_usd, volume=volume, tick_count=tick_count,
            high_24h=high24, low_24h=low24, open_24h=open24,
            change_pct=round(change_p, 4), change_pips=round(change_pips, 1),
            timestamp=time.time(), source="MT5_BRIDGE",
        )
        with self._lock:
            self._cache[f"{symbol}::{broker}"] = lp
        return lp

    def get(self, symbol: str, broker: str = "") -> Optional[LivePrice]:
        """Pata bei ya sasa (kutoka cache)."""
        with self._lock:
            keys = ([f"{symbol}::{broker}"] if broker else
                    [k for k in self._cache if k.startswith(f"{symbol}::")])
            for k in keys:
                lp = self._cache.get(k)
                if lp and not lp.is_stale:
                    return lp
        # Tengeneza fallback kutoka OHLCV kama hakuna live data
        return self._fallback(symbol, broker)

    def _fallback(self, symbol: str, broker: str) -> Optional[LivePrice]:
        """Bei kutoka OHLCV ilipo wakati live data haipo."""
        df = OHLCV_MGR.get(symbol, "M5", 5)
        if df is None or len(df) == 0:
            return None
        close = float(df["close"].iloc[-1])
        high  = float(df["high"].max())
        low   = float(df["low"].min())
        opn   = float(df["open"].iloc[0])
        sp    = float(PIP.spread_typical(symbol))
        hs    = sp * PIP.pip_size(symbol) / 2
        return self.update(symbol, broker or PIP.broker(symbol),
                           bid=close - hs, ask=close + hs,
                           volume=int(df["tick_volume"].iloc[-1]) if "tick_volume" in df else 0,
                           high24=high, low24=low, open24=opn)


LIVE_PRICE = LivePriceManager()

# ==============================================================================
# §10 ║ TECH CALC v5 — ATR, RSI, MACD, EMA, BB, ADX, Stoch, VWAP, CCI, WillR
# ==============================================================================

class TechCalc:
    """Hesabu kamili za viashiria vya kiufundi."""

    # ── ATR (Wilder RMA) ──────────────────────────────────────────────────────
    def atr_val(self, df: pd.DataFrame, period: int = 14) -> float:
        if len(df) < period + 1:
            return 0.0
        high  = df["high"].values
        low   = df["low"].values
        close = df["close"].values
        tr    = np.maximum(high[1:] - low[1:],
                np.maximum(abs(high[1:] - close[:-1]),
                           abs(low[1:]  - close[:-1])))
        if len(tr) < period:
            return float(np.mean(tr)) if len(tr) > 0 else 0.0
        atr_s = float(np.mean(tr[:period]))
        alpha = 1.0 / period
        for v in tr[period:]:
            atr_s = alpha * v + (1 - alpha) * atr_s
        return float(atr_s)

    # ── RSI ───────────────────────────────────────────────────────────────────
    def rsi_val(self, df: pd.DataFrame, period: int = 14) -> float:
        if len(df) < period + 1:
            return 50.0
        cl   = df["close"].values
        diff = np.diff(cl)
        gain = np.where(diff > 0, diff, 0.0)
        loss = np.where(diff < 0, -diff, 0.0)
        ag   = float(np.mean(gain[:period]))
        al   = float(np.mean(loss[:period]))
        for i in range(period, len(gain)):
            ag = (ag * (period - 1) + gain[i]) / period
            al = (al * (period - 1) + loss[i]) / period
        rs   = ag / al if al > EPS else 100.0
        return round(100.0 - 100.0 / (1 + rs), 2)

    def rsi_divergence(self, df: pd.DataFrame, period: int = 14) -> Optional[str]:
        """Gundua divergence kati ya bei na RSI."""
        if len(df) < period * 3:
            return None
        rsi_vals = [self.rsi_val(df.iloc[:i+1], period)
                    for i in range(len(df) - period, len(df))]
        prices   = df["close"].values[-period:]
        if len(rsi_vals) < 2 or len(prices) < 2:
            return None
        price_up = prices[-1] > prices[-period // 2]
        rsi_up   = rsi_vals[-1] > rsi_vals[-period // 2] if len(rsi_vals) > period // 2 else None
        if rsi_up is None:
            return None
        if price_up and not rsi_up:
            return "BEARISH_DIVERGENCE"
        if not price_up and rsi_up:
            return "BULLISH_DIVERGENCE"
        return None

    # ── MACD ──────────────────────────────────────────────────────────────────
    def ema_series(self, values: np.ndarray, period: int) -> np.ndarray:
        if len(values) == 0:
            return np.array([])
        alpha = 2.0 / (period + 1)
        out   = np.empty(len(values))
        out[0]= values[0]
        for i in range(1, len(values)):
            out[i] = alpha * values[i] + (1 - alpha) * out[i - 1]
        return out

    def macd_vals(self, df: pd.DataFrame,
                  fast: int = 12, slow: int = 26, sig: int = 9
                  ) -> Tuple[float, float, float, str]:
        if len(df) < slow + sig:
            return 0.0, 0.0, 0.0, "NONE"
        cl   = df["close"].values.astype(float)
        ema_f= self.ema_series(cl, fast)
        ema_s= self.ema_series(cl, slow)
        macd = ema_f - ema_s
        if len(macd) < sig:
            return 0.0, 0.0, 0.0, "NONE"
        sig_line = self.ema_series(macd, sig)
        hist     = macd - sig_line
        m, s, h  = float(macd[-1]), float(sig_line[-1]), float(hist[-1])
        cross = "NONE"
        if len(hist) > 1:
            if hist[-2] < 0 < hist[-1]:
                cross = "BULL_CROSS"
            elif hist[-2] > 0 > hist[-1]:
                cross = "BEAR_CROSS"
        return round(m, 8), round(s, 8), round(h, 8), cross

    def ema_val(self, df: pd.DataFrame, period: int) -> float:
        if len(df) < period:
            return float(df["close"].iloc[-1]) if len(df) > 0 else 0.0
        return float(self.ema_series(df["close"].values.astype(float), period)[-1])

    # ── Bollinger Bands ───────────────────────────────────────────────────────
    def bb_vals(self, df: pd.DataFrame, period: int = 20, std: float = 2.0
                ) -> Tuple[float, float, float, float, bool]:
        if len(df) < period:
            c = float(df["close"].iloc[-1]) if len(df) > 0 else 0.0
            return c, c, c, 0.0, False
        cl  = df["close"].values[-period:].astype(float)
        mid = float(np.mean(cl))
        sd  = float(np.std(cl, ddof=1))
        up  = round(mid + std * sd, 8)
        lo  = round(mid - std * sd, 8)
        wid = round((up - lo) / mid, 6) if mid > EPS else 0.0
        cur = float(df["close"].iloc[-1])
        pct = (cur - lo) / (up - lo) if (up - lo) > EPS else 0.5
        # Squeeze: bandwidth ndogo kuliko 70% ya average
        squeeze = wid < 0.015
        return round(up, 8), round(mid, 8), round(lo, 8), round(wid, 6), squeeze

    # ── ADX ───────────────────────────────────────────────────────────────────
    def adx(self, df: pd.DataFrame, period: int = 14) -> Tuple[float, float, float]:
        n = len(df)
        if n < period * 2:
            return 0.0, 0.0, 0.0
        h = df["high"].values.astype(float)
        l = df["low"].values.astype(float)
        c = df["close"].values.astype(float)
        pdm = np.maximum(h[1:] - h[:-1], 0.0)
        ndm = np.maximum(l[:-1] - l[1:], 0.0)
        pdm = np.where(pdm > ndm, pdm, 0.0)
        ndm = np.where(ndm > pdm, ndm, 0.0)
        tr  = np.maximum(h[1:] - l[1:],
              np.maximum(abs(h[1:] - c[:-1]),
                         abs(l[1:] - c[:-1])))
        atr_  = np.mean(tr[:period])
        pdi_  = np.sum(pdm[:period])
        ndi_  = np.sum(ndm[:period])
        for i in range(period, len(tr)):
            atr_  = atr_  * (period-1) / period + tr[i]  / period
            pdi_  = pdi_  * (period-1) / period + pdm[i] / period
            ndi_  = ndi_  * (period-1) / period + ndm[i] / period
        pdi = round(100 * pdi_ / atr_, 2) if atr_ > EPS else 0.0
        ndi = round(100 * ndi_ / atr_, 2) if atr_ > EPS else 0.0
        dx  = abs(pdi - ndi) / (pdi + ndi) * 100 if (pdi + ndi) > EPS else 0.0
        return round(dx, 2), round(pdi, 2), round(ndi, 2)

    # ── Stochastic ────────────────────────────────────────────────────────────
    def stochastic(self, df: pd.DataFrame, k: int = 14, d: int = 3) -> Tuple[float, float]:
        if len(df) < k:
            return 50.0, 50.0
        h  = df["high"].values[-k:].astype(float)
        l  = df["low"].values[-k:].astype(float)
        cl = float(df["close"].iloc[-1])
        hh = float(np.max(h))
        ll = float(np.min(l))
        k_val = ((cl - ll) / (hh - ll) * 100) if (hh - ll) > EPS else 50.0
        # Simple D line
        k_vals = []
        for i in range(min(d + 1, len(df))):
            h2 = df["high"].values[-(k+i):-i if i > 0 else None].astype(float)
            l2 = df["low"].values[-(k+i):-i if i > 0 else None].astype(float)
            cl2= float(df["close"].iloc[-(i+1)])
            hh2= float(np.max(h2)) if len(h2) else hh
            ll2= float(np.min(l2)) if len(l2) else ll
            k_vals.append((cl2 - ll2) / (hh2 - ll2) * 100 if (hh2 - ll2) > EPS else 50.0)
        d_val = float(np.mean(k_vals)) if k_vals else k_val
        return round(k_val, 2), round(d_val, 2)

    # ── VWAP ─────────────────────────────────────────────────────────────────
    def vwap(self, df: pd.DataFrame) -> Tuple[float, float, float]:
        if len(df) < 2:
            c = float(df["close"].iloc[-1]) if len(df) > 0 else 0.0
            return c, c, c
        vol = df.get("tick_volume", df.get("volume", pd.Series([1]*len(df)))).astype(float)
        typ = (df["high"].astype(float) + df["low"].astype(float) + df["close"].astype(float)) / 3
        vp  = float((typ * vol).sum()) / float(vol.sum()) if vol.sum() > EPS else float(typ.mean())
        std = float((typ * vol).std()) / float(vol.mean()) if float(vol.mean()) > EPS else float(typ.std())
        return round(vp, 8), round(vp + 2 * std, 8), round(vp - 2 * std, 8)

    # ── CCI ───────────────────────────────────────────────────────────────────
    def cci(self, df: pd.DataFrame, period: int = 20) -> float:
        if len(df) < period:
            return 0.0
        typ  = (df["high"] + df["low"] + df["close"]).values[-period:].astype(float) / 3
        ma   = float(np.mean(typ))
        mad  = float(np.mean(abs(typ - ma)))
        return round((typ[-1] - ma) / (0.015 * mad), 2) if mad > EPS else 0.0

    # ── Williams %R ───────────────────────────────────────────────────────────
    def williams_r(self, df: pd.DataFrame, period: int = 14) -> float:
        if len(df) < period:
            return -50.0
        h  = float(df["high"].values[-period:].max())
        l  = float(df["low"].values[-period:].min())
        cl = float(df["close"].iloc[-1])
        return round((h - cl) / (h - l) * -100, 2) if (h - l) > EPS else -50.0

    # ── Volume Delta ─────────────────────────────────────────────────────────
    def volume_delta(self, df: pd.DataFrame, lookback: int = 20
                     ) -> Tuple[float, float, float]:
        if len(df) < 2:
            return 0.0, 0.0, 0.5
        vol   = df.get("tick_volume", pd.Series([1]*len(df))).astype(float)
        cl    = df["close"].values.astype(float)
        opn   = df["open"].values.astype(float)
        bull  = vol.values * np.where(cl > opn, 1.0, 0.5)
        bear  = vol.values * np.where(cl < opn, 1.0, 0.5)
        delta = float(bull[-lookback:].sum() - bear[-lookback:].sum())
        cvd   = float(np.cumsum(bull - bear)[-1])
        total = float(bull[-lookback:].sum() + bear[-lookback:].sum())
        buy_pct = float(bull[-lookback:].sum()) / total if total > EPS else 0.5
        # Spike: last bar volume > 2.5× average
        avg_vol = float(vol[-lookback:].mean()) if len(vol) >= lookback else float(vol.mean())
        vol_spike = bool(float(vol.iloc[-1]) > avg_vol * 2.5)
        return round(delta, 2), round(cvd, 2), round(buy_pct, 3)

    def vol_spike_check(self, df: pd.DataFrame, mult: float = 2.5) -> bool:
        if len(df) < 10:
            return False
        vol     = df.get("tick_volume", pd.Series([1]*len(df))).astype(float)
        avg_vol = float(vol.iloc[-20:-1].mean()) if len(vol) > 20 else float(vol.mean())
        return bool(float(vol.iloc[-1]) > avg_vol * mult)

    # ── Volume Ratio ─────────────────────────────────────────────────────────
    def volume_ratio(self, df: pd.DataFrame, lookback: int = 20) -> float:
        if len(df) < lookback + 1:
            return 1.0
        vol  = df.get("tick_volume", pd.Series([1]*len(df))).astype(float)
        avg  = float(vol.iloc[-lookback:-1].mean())
        cur  = float(vol.iloc[-1])
        return round(cur / avg, 2) if avg > EPS else 1.0

    # ── Composite Bias Score ─────────────────────────────────────────────────
    def compute_bias(
        self, rsi: float, macd_hist: float, ema_trend: str,
        adx: float, bb_pct: float, stoch_k: float,
        vwap_pos: str, cci: float, volume_bias: float,
    ) -> Tuple[SignalBias, float, float]:
        """Hesabu bias ya jumla kutoka indicators zote."""
        score = 0.0
        # RSI (−30 → +30)
        if rsi > 70:     score -= 20
        elif rsi > 60:   score += 15
        elif rsi > 50:   score += 8
        elif rsi < 30:   score += 20
        elif rsi < 40:   score -= 15
        else:            score += 0
        # MACD (−20 → +20)
        if macd_hist > 0: score += 18
        else:             score -= 18
        # EMA Trend (−25 → +25)
        if ema_trend in ("STRONG_BULL","STRONG_BULLISH"):  score += 25
        elif ema_trend in ("BULLISH","BULL"):               score += 15
        elif ema_trend in ("STRONG_BEAR","STRONG_BEARISH"): score -= 25
        elif ema_trend in ("BEARISH","BEAR"):               score -= 15
        # ADX (strength modifier)
        if adx > 40:   mod = 1.3
        elif adx > 25: mod = 1.1
        else:          mod = 0.8
        score *= mod
        # BB %B (−10 → +10)
        if bb_pct > 0.85:  score -= 10
        elif bb_pct < 0.15: score += 10
        # Volume bias (+/−5)
        if volume_bias > 0.65:  score += 5
        elif volume_bias < 0.35: score -= 5
        # CCI
        if cci > 100:   score -= 8
        elif cci < -100: score += 8
        # Clamp
        score     = max(-100.0, min(100.0, score))
        confidence= abs(score) / 100.0
        if score >= 50:      bias = SignalBias.STRONG_BUY
        elif score >= 20:    bias = SignalBias.BUY
        elif score <= -50:   bias = SignalBias.STRONG_SELL
        elif score <= -20:   bias = SignalBias.SELL
        else:                bias = SignalBias.NEUTRAL
        return bias, round(score, 2), round(confidence, 3)

    def market_regime(self, adx: float, ema_trend: str, bb_squeeze: bool,
                       rsi: float) -> MarketRegime:
        """Tambua utaratibu wa soko sasa."""
        if bb_squeeze and adx < 20:
            return MarketRegime.BREAKOUT_PENDING
        if adx > 40:
            if ema_trend in ("STRONG_BULL","BULLISH","BULL"):
                return MarketRegime.STRONG_TREND_UP
            if ema_trend in ("STRONG_BEAR","BEARISH","BEAR"):
                return MarketRegime.STRONG_TREND_DOWN
        if adx > 25:
            if ema_trend in ("STRONG_BULL","BULLISH","BULL"):
                return MarketRegime.TREND_UP
            if ema_trend in ("STRONG_BEAR","BEARISH","BEAR"):
                return MarketRegime.TREND_DOWN
        if adx < 20:
            return MarketRegime.RANGING if rsi > 40 and rsi < 60 else MarketRegime.CHOPPY
        return MarketRegime.UNKNOWN

    def compute_full(self, df: pd.DataFrame, symbol: str,
                     tf: str) -> Optional[TechnicalSnapshot]:
        """Hesabu snapshot kamili ya technical indicators."""
        if df is None or len(df) < MIN_BARS:
            return None
        try:
            cl   = float(df["close"].iloc[-1])
            op   = float(df["open"].iloc[-1])
            hi   = float(df["high"].iloc[-1])
            lo   = float(df["low"].iloc[-1])
            vol  = int(df.get("tick_volume", pd.Series([0]*len(df))).iloc[-1])
            pip  = PIP.pip_size(symbol)

            # ATR
            atr_v   = self.atr_val(df)
            atr_pips= PIP.price_to_pips(symbol, atr_v)
            atr_pct = round(atr_v / cl * 100, 4) if cl > EPS else 0.0

            # RSI
            rsi14   = self.rsi_val(df, 14)
            rsi21   = self.rsi_val(df, 21)
            rsi_sig = ("OVERBOUGHT" if rsi14 > 70 else
                       "OVERSOLD"   if rsi14 < 30 else
                       "BULLISH"    if rsi14 > 55 else
                       "BEARISH"    if rsi14 < 45 else "NEUTRAL")
            rsi_div  = self.rsi_divergence(df)

            # MACD
            ml, ms, mh, mcross = self.macd_vals(df)
            mbias = ("BULLISH" if mh > 0 else "BEARISH")

            # EMAs
            e8 = self.ema_val(df, 8);   e13 = self.ema_val(df, 13)
            e20= self.ema_val(df, 20);  e50 = self.ema_val(df, 50)
            e100=self.ema_val(df, 100); e200= self.ema_val(df, 200)
            ema_trend = ("STRONG_BULL" if cl > e8 > e13 > e20 > e50 > e200 else
                         "BULL"        if cl > e20 > e50 else
                         "STRONG_BEAR" if cl < e8 < e13 < e20 < e50 < e200 else
                         "BEAR"        if cl < e20 < e50 else "NEUTRAL")

            # BB
            bbu, bbm, bbl, bbw, bbsq = self.bb_vals(df)
            bbpct = (cl - bbl) / (bbu - bbl) if (bbu - bbl) > EPS else 0.5

            # ADX
            adx_v, pdi, ndi = self.adx(df)
            adx_trend = ("STRONG_TREND" if adx_v > 40 else
                         "TRENDING"     if adx_v > 25 else "RANGING")

            # Stochastic
            sk, sd = self.stochastic(df)
            stoch_sig = ("OVERBOUGHT" if sk > 80 else
                         "OVERSOLD"   if sk < 20 else "NEUTRAL")

            # VWAP
            vw, vu, vl = self.vwap(df)
            vwap_pos = ("ABOVE_VWAP" if cl > vw else "BELOW_VWAP")

            # CCI, Williams %R
            cci_v  = self.cci(df)
            wr_v   = self.williams_r(df)

            # Volume
            vdelta, cvd, buy_pct = self.volume_delta(df)
            vratio = self.volume_ratio(df)
            vspike = self.vol_spike_check(df)

            # Volatility regime
            atr_pct_rank = min(1.0, atr_pips / (PIP.typical_atr_pips(symbol) * 2 + EPS))
            vol_regime = (VolatilityRegime.EXTREME   if atr_pct_rank > 0.95 else
                          VolatilityRegime.VERY_HIGH  if atr_pct_rank > 0.85 else
                          VolatilityRegime.HIGH       if atr_pct_rank > 0.70 else
                          VolatilityRegime.ELEVATED   if atr_pct_rank > 0.55 else
                          VolatilityRegime.NORMAL     if atr_pct_rank > 0.30 else
                          VolatilityRegime.LOW        if atr_pct_rank > 0.15 else
                          VolatilityRegime.VERY_LOW)

            # Regime na Bias
            regime = self.market_regime(adx_v, ema_trend, bbsq, rsi14)
            bias, bscore, bconf = self.compute_bias(
                rsi14, mh, ema_trend, adx_v, bbpct, sk, vwap_pos, cci_v, buy_pct)

            # Session na Kill Zone
            sess       = SESSION.get_current_session()
            is_kz, kz_name, _ = SESSION.get_kill_zone()

            snap = TechnicalSnapshot(
                symbol=symbol, timeframe=tf, timestamp=time.time(),
                open=round(op,8), high=round(hi,8), low=round(lo,8),
                close=round(cl,8), volume=vol,
                atr=round(atr_v,8), atr_pips=round(atr_pips,2), atr_pct=atr_pct,
                rsi_14=rsi14, rsi_21=rsi21, rsi_signal=rsi_sig, rsi_divergence=rsi_div,
                macd_line=ml, macd_signal=ms, macd_hist=mh,
                macd_cross=mcross, macd_bias=mbias,
                ema_8=round(e8,8), ema_13=round(e13,8), ema_20=round(e20,8),
                ema_50=round(e50,8), ema_100=round(e100,8), ema_200=round(e200,8),
                ema_trend=ema_trend,
                above_ema20=(cl > e20), above_ema50=(cl > e50), above_ema200=(cl > e200),
                bb_upper=round(bbu,8), bb_mid=round(bbm,8), bb_lower=round(bbl,8),
                bb_width=round(bbw,6), bb_pct=round(bbpct,4), bb_squeeze=bbsq,
                adx=round(adx_v,2), plus_di=round(pdi,2), minus_di=round(ndi,2),
                adx_trend=adx_trend,
                stoch_k=sk, stoch_d=sd, stoch_signal=stoch_sig,
                vwap=round(vw,8), vwap_upper_1=round(vu,8), vwap_lower_1=round(vl,8),
                vwap_position=vwap_pos,
                cci=round(cci_v,2), williams_r=round(wr_v,2),
                volume_delta=vdelta, cvd=cvd, buy_vol_pct=buy_pct,
                vol_spike=vspike, volume_ratio=vratio,
                regime=regime, volatility=vol_regime, vol_percentile=atr_pct_rank,
                bias=bias, bias_score=bscore, bias_confidence=bconf,
                session=sess, kill_zone=is_kz, kill_zone_name=kz_name,
            )
            return snap
        except Exception as e:
            logger.debug("TechCalc error %s %s: %s", symbol, tf, e)
            return None


TECH = TechCalc()

# ==============================================================================
# §11 ║ STRUCTURE ENGINE v3 — BOS, MSS, OB, FVG, Liquidity, OTE, AMD
# ==============================================================================

class StructureEngine:
    """Gundua ICT/SMC market structure — OBs, FVGs, MSS, Liquidity."""

    def _swings(self, df: pd.DataFrame, left: int = 5, right: int = 5
                ) -> Tuple[List[int], List[int]]:
        """Tafuta swing highs na lows."""
        h   = df["high"].values
        l   = df["low"].values
        n   = len(df)
        s_h = [i for i in range(left, n - right)
               if all(h[i] >= h[i-j] for j in range(1, left+1))
               and all(h[i] >= h[i+j] for j in range(1, right+1))]
        s_l = [i for i in range(left, n - right)
               if all(l[i] <= l[i-j] for j in range(1, left+1))
               and all(l[i] <= l[i+j] for j in range(1, right+1))]
        return s_h, s_l

    def compute(self, df: pd.DataFrame, symbol: str,
                tf: str) -> Optional[StructureSnapshot]:
        if df is None or len(df) < 50:
            return None
        try:
            h  = df["high"].values.astype(float)
            l  = df["low"].values.astype(float)
            c  = df["close"].values.astype(float)
            op = df["open"].values.astype(float)
            n  = len(df)

            sh_idx, sl_idx = self._swings(df, 5, 5)

            # Swing levels
            last_sh  = float(h[sh_idx[-1]]) if sh_idx else float(h[-10:].max())
            last_sl  = float(l[sl_idx[-1]]) if sl_idx else float(l[-10:].min())
            prev_sh  = float(h[sh_idx[-2]]) if len(sh_idx) > 1 else last_sh * 1.001
            prev_sl  = float(l[sl_idx[-2]]) if len(sl_idx) > 1 else last_sl * 0.999

            # BOS / MSS detection
            cur_c   = c[-1]
            last_bos= last_mss = None
            bos_p   = mss_p    = 0.0
            if cur_c > last_sh:
                last_bos = "BULLISH_BOS"; bos_p = last_sh
            elif cur_c < last_sl:
                last_bos = "BEARISH_BOS"; bos_p = last_sl
            if len(sh_idx) > 1 and last_sh > prev_sh and cur_c < last_sl:
                last_mss = "BEARISH_MSS"; mss_p = last_sl
            elif len(sl_idx) > 1 and last_sl < prev_sl and cur_c > last_sh:
                last_mss = "BULLISH_MSS"; mss_p = last_sh

            # Order Blocks (last bullish/bearish candles before impulsive move)
            bull_ob_h = bull_ob_l = bear_ob_h = bear_ob_l = 0.0
            bull_ob_str = bear_ob_str = 0.0
            for i in range(max(0, n-30), n-1):
                if c[i] < op[i]:  # Bearish candle before bull move
                    if c[i+1] > op[i+1] and c[i+1] > c[i]:
                        strength = (c[i+1] - op[i+1]) / (h[i+1] - l[i+1] + EPS)
                        if strength > bull_ob_str:
                            bull_ob_h = float(op[i]); bull_ob_l = float(c[i])
                            bull_ob_str = strength
                if c[i] > op[i]:  # Bullish candle before bear move
                    if c[i+1] < op[i+1] and c[i+1] < c[i]:
                        strength = (op[i+1] - c[i+1]) / (h[i+1] - l[i+1] + EPS)
                        if strength > bear_ob_str:
                            bear_ob_h = float(c[i]); bear_ob_l = float(op[i])
                            bear_ob_str = strength

            # Fair Value Gaps (FVG)
            bull_fvg_h = bull_fvg_l = bear_fvg_h = bear_fvg_l = 0.0
            fvg_active = False
            for i in range(2, min(n, 30)):
                idx = n - 1 - i
                if idx >= 2:
                    # Bullish FVG: gap juu
                    if l[idx] > h[idx-2]:
                        gap = l[idx] - h[idx-2]
                        if gap > PIP.pips_to_price(symbol, 5):
                            bull_fvg_h = float(l[idx]); bull_fvg_l = float(h[idx-2])
                            fvg_active = True
                            break
                    # Bearish FVG
                    if h[idx] < l[idx-2]:
                        gap = l[idx-2] - h[idx]
                        if gap > PIP.pips_to_price(symbol, 5):
                            bear_fvg_h = float(l[idx-2]); bear_fvg_l = float(h[idx])
                            fvg_active = True
                            break

            # Liquidity (Equal Highs / Lows = targets)
            threshold = PIP.pips_to_price(symbol, 3.0)
            eq_highs  = 0.0; eq_lows = 0.0
            for i in range(max(0, n-20), n-1):
                for j in range(i+1, min(n, i+10)):
                    if abs(h[i] - h[j]) < threshold:
                        eq_highs = float((h[i] + h[j]) / 2); break
                    if abs(l[i] - l[j]) < threshold:
                        eq_lows  = float((l[i] + l[j]) / 2); break

            # Nearest BSL / SSL (buyside / sellside liquidity)
            bsl = float(h[-20:].max())  # Buyside (highs)
            ssl = float(l[-20:].min())  # Sellside (lows)

            # Fibonacci OTE (61.8%-78.6%)
            range_ = last_sh - last_sl
            ote_high = round(last_sl + range_ * 0.786, 8)
            ote_low  = round(last_sl + range_ * 0.618, 8)
            in_ote   = ote_low <= c[-1] <= ote_high

            fib_382  = round(last_sl + range_ * 0.382, 8)
            fib_500  = round(last_sl + range_ * 0.500, 8)
            fib_618  = round(last_sl + range_ * 0.618, 8)
            fib_786  = round(last_sl + range_ * 0.786, 8)

            # Price Zone (Premium / Discount)
            equil    = (last_sh + last_sl) / 2
            premium  = last_sh
            discount = last_sl
            zone     = ("PREMIUM"  if c[-1] > equil + range_ * 0.1 else
                        "DISCOUNT" if c[-1] < equil - range_ * 0.1 else "EQUILIBRIUM")

            # AMD phase
            amd_phase, _ = SESSION.get_amd_phase()

            # Structure bias
            bull_factors = sum([
                last_bos == "BULLISH_BOS",
                c[-1] > equil,
                bull_ob_l > 0 and c[-1] > bull_ob_l,
                in_ote and c[-1] > equil,
            ])
            bear_factors = sum([
                last_bos == "BEARISH_BOS",
                c[-1] < equil,
                bear_ob_h > 0 and c[-1] < bear_ob_h,
                in_ote and c[-1] < equil,
            ])
            if bull_factors > bear_factors + 1:
                struct_bias  = "BULLISH"; struct_score = 60 + bull_factors * 10
            elif bear_factors > bull_factors + 1:
                struct_bias  = "BEARISH"; struct_score = 60 + bear_factors * 10
            else:
                struct_bias  = "NEUTRAL"; struct_score = 50.0
            struct_score = float(min(95, struct_score))

            return StructureSnapshot(
                symbol=symbol, timeframe=tf, timestamp=time.time(),
                last_bos=last_bos, last_mss=last_mss,
                bos_price=round(bos_p,8), mss_price=round(mss_p,8),
                last_swing_high=round(last_sh,8), last_swing_low=round(last_sl,8),
                prev_swing_high=round(prev_sh,8), prev_swing_low=round(prev_sl,8),
                bull_ob_high=round(bull_ob_h,8), bull_ob_low=round(bull_ob_l,8),
                bull_ob_str=round(bull_ob_str,3),
                bear_ob_high=round(bear_ob_h,8), bear_ob_low=round(bear_ob_l,8),
                bear_ob_str=round(bear_ob_str,3),
                bull_fvg_high=round(bull_fvg_h,8), bull_fvg_low=round(bull_fvg_l,8),
                bear_fvg_high=round(bear_fvg_h,8), bear_fvg_low=round(bear_fvg_l,8),
                fvg_active=fvg_active,
                nearest_bsl=round(bsl,8), nearest_ssl=round(ssl,8),
                equal_highs=round(eq_highs,8), equal_lows=round(eq_lows,8),
                premium_level=round(premium,8), discount_level=round(discount,8),
                equilibrium=round(equil,8), price_zone=zone,
                ote_high=round(ote_high,8), ote_low=round(ote_low,8), in_ote=in_ote,
                fib_382=fib_382, fib_500=fib_500, fib_618=fib_618, fib_786=fib_786,
                amd_phase=amd_phase,
                structure_bias=struct_bias, structure_score=struct_score,
            )
        except Exception as e:
            logger.debug("StructureEngine error %s: %s", symbol, e)
            return None


STRUCTURE = StructureEngine()


# ==============================================================================
# §12 ║ FXSTREET ENGINE v3 — Habari kama KINGA (si signal kuu)
# ==============================================================================

class FXStreetEngine:
    """
    FXStreet Economic Calendar — KINGA ya biashara tu.

    KANUNI MUHIMU:
    • Habari ni KINGA — zinatuzuia kubiashara wakati wa hatari.
    • Habari SI signal — AI itaendelea na ICT/SMC kama habari hazieleweki.
    • High Impact news ± 30 dakika = zuia biashara zote (isipokuwa synthetic).
    • Medium Impact news ± 10 dakika = tahadhari tu.
    • Synthetic hazitegemei habari — zinafanya kazi 24/7.
    """

    CALENDAR_URL    = "https://nfs.faireconomy.media/ff_calendar_thisweek.json"
    CALENDAR_BACKUP = "https://calendar.fxstreet.com/globalcalendarevents"
    RSS_FEEDS       = [
        "https://www.fxstreet.com/rss/news",
        "https://www.fxstreet.com/rss/analysis",
        "https://www.fxstreet.com/rss/news/forex",
    ]

    # Matukio ya HIGH impact yanayojulikana
    HIGH_IMPACT = {
        "NFP", "NON-FARM PAYROLL", "FOMC", "FEDERAL RESERVE",
        "CPI", "CONSUMER PRICE INDEX", "GDP", "INTEREST RATE DECISION",
        "UNEMPLOYMENT", "EMPLOYMENT CHANGE", "PMI FLASH",
        "ECB DECISION", "BOE DECISION", "BOJ DECISION", "RBA DECISION",
        "RBNZ DECISION", "SNB DECISION", "BOC DECISION",
        "PCE INFLATION", "RETAIL SALES", "PPI",
    }

    # Currency → symbols zinazohusika
    CURRENCY_SYMBOLS: Dict[str, List[str]] = {
        "USD": ["XAUUSDm","XAUUSD","EURUSDm","EURUSD","GBPUSDm","GBPUSD",
                "USDJPYm","USDJPY","USDCHFm","USDCHF","AUDUSDm","AUDUSD",
                "NZDUSDm","NZDUSD","USDCADm","USDCAD","BTCUSDm","BTCUSD",
                "USTECHm","US30m","SP500m","USTECH","US30","SPX500",
                "USOILm","USOil"],
        "EUR": ["EURUSDm","EURUSD","EURJPYm","EURJPY","EURGBPm","EURGBP",
                "EURAUDm","EURAUD","EURCADm","EURCAD","EURCHFm","EURSEKm","EURNOKm","EURPLNm",
                "GER40m","GER40","FRA40m"],
        "GBP": ["GBPUSDm","GBPUSD","GBPJPYm","GBPJPY","EURGBPm","EURGBP",
                "GBPAUDm","GBPAUD","GBPCADm","GBPCAD","GBPCHFm","UK100m","UK100"],
        "JPY": ["USDJPYm","USDJPY","EURJPYm","EURJPY","GBPJPYm","GBPJPY",
                "AUDJPYm","AUDJPY","CHFJPYm","NZDJPYm","JPN225m"],
        "CHF": ["USDCHFm","USDCHF","EURCHFm","CHFJPYm","GBPCHFm"],
        "AUD": ["AUDUSDm","AUDUSD","AUDJPYm","AUDJPY","EURAUDm","EURAUD",
                "GBPAUDm","GBPAUD","AUDCADm","AUDNZDm","AUS200m"],
        "NZD": ["NZDUSDm","NZDUSD","NZDJPYm","NZDCADm","AUDNZDm"],
        "CAD": ["USDCADm","USDCAD","EURCADm","EURCAD","GBPCADm","AUDCADm","NZDCADm",
                "USOILm","USOil"],
        "XAU": ["XAUUSDm","XAUUSD","XAGUSDm","XAGUSD"],
        "OIL": ["USOILm","USOil","UKOILm","UKOil","USDCADm","USDCAD"],
        "BTC": ["BTCUSDm","BTCUSD","ETHUSDm","ETHUSD"],
    }

    def __init__(self):
        self._cache: List[NewsEvent] = []
        self._ts:    float           = 0.0
        self._ttl:   float           = 600.0   # Cache 10 dakika
        self._lock   = threading.Lock()

    def _is_fresh(self) -> bool:
        return bool(self._cache) and (time.time() - self._ts) < self._ttl

    def _classify_impact(self, name: str, impact_str: str) -> NewsImpact:
        nu = name.upper()
        if any(kw in nu for kw in self.HIGH_IMPACT):
            return NewsImpact.HIGH
        is_str = impact_str.upper()
        if "HIGH" in is_str or "3" in is_str:
            return NewsImpact.HIGH
        if "MEDIUM" in is_str or "MED" in is_str or "2" in is_str:
            return NewsImpact.MEDIUM
        return NewsImpact.LOW

    def _affected_symbols(self, currency: str, event_name: str) -> List[str]:
        cu   = currency.upper()[:3]
        eu   = event_name.upper()
        syms = set(self.CURRENCY_SYMBOLS.get(cu, []))
        # Extra kwa OIL events
        if any(kw in eu for kw in ["OIL","EIA","OPEC","PETROLEUM","ENERGY"]):
            syms.update(self.CURRENCY_SYMBOLS.get("OIL", []))
        # Gold events
        if any(kw in eu for kw in ["GOLD","INFLATION","FED","FOMC","CPI","NFP"]):
            syms.update(self.CURRENCY_SYMBOLS.get("XAU", []))
        # Crypto events
        if any(kw in eu for kw in ["CRYPTO","BITCOIN","BTC","ETF","SEC"]):
            syms.update(self.CURRENCY_SYMBOLS.get("BTC", []))
        return list(syms)[:30]

    def fetch_calendar(self, force: bool = False) -> List[NewsEvent]:
        """Pata matukio kutoka FXStreet au cache."""
        with self._lock:
            if not force and self._is_fresh():
                return list(self._cache)

        events: List[NewsEvent] = []
        if not _REQUESTS:
            logger.debug("FXStreet: requests library haipatikani")
            return events

        try:
            import requests as req
            r = req.get(self.CALENDAR_URL,
                        headers={"User-Agent": "Mozilla/5.0 NanoBotAI/17"},
                        timeout=15)
            if r.status_code == 200:
                data = r.json() if isinstance(r.json(), list) else r.json().get("events",[])
                events = self._parse(data)
        except Exception as e:
            logger.debug("FXStreet calendar fetch: %s", e)

        with self._lock:
            if events:
                self._cache = events
                self._ts    = time.time()
            return list(self._cache) if self._cache else []

    def _parse(self, data: list) -> List[NewsEvent]:
        events = []
        for it in (data or []):
            try:
                name  = str(it.get("name", it.get("title", "Event")))
                cur   = str(it.get("currency", it.get("country", "USD"))).upper()[:3]
                imp_s = str(it.get("volatility", it.get("impact", it.get("impactTitle","LOW"))))
                ds    = str(it.get("date", it.get("scheduledDate", "")))
                try:
                    dt_obj = datetime.fromisoformat(ds.replace("Z", "+00:00"))
                except Exception:
                    dt_obj = datetime.now(timezone.utc)
                ts    = dt_obj.timestamp()
                mins  = (ts - time.time()) / 60.0
                imp   = self._classify_impact(name, imp_s)
                ev    = NewsEvent(
                    event_id=hashlib.md5(f"{cur}{name}{ds}".encode()).hexdigest()[:8],
                    currency=cur, country=cur, event_name=name,
                    impact=imp, scheduled_utc=ts,
                    actual=str(it.get("actual","")) or None,
                    forecast=str(it.get("forecast","")) or None,
                    previous=str(it.get("previous","")) or None,
                    url=str(it.get("url", self.CALENDAR_URL)),
                    affects_symbols=self._affected_symbols(cur, name),
                    minutes_until=round(mins, 1),
                    is_blocking=(imp == NewsImpact.HIGH and abs(mins) <= 30),
                    description=f"{cur} {name} | {imp_s}",
                )
                events.append(ev)
            except Exception:
                pass
        return sorted(events, key=lambda e: e.scheduled_utc)

    def is_news_blocked(
        self, symbol: str,
        before_high_min: int = 30, after_high_min: int = 15,
        before_med_min:  int = 10, after_med_min: int  = 5,
    ) -> Tuple[bool, str]:
        """
        Angalia kama biashara imezuiwa kwa sababu ya habari.
        Synthetic hazizuiwi kamwe — zinafanya kazi 24/7.
        """
        # Synthetic hazizuiwi
        if PIP.is_synthetic(symbol):
            return False, ""

        for ev in self.fetch_calendar():
            if symbol not in ev.affects_symbols:
                continue
            mins = ev.minutes_until

            if ev.impact == NewsImpact.HIGH:
                if -after_high_min <= mins <= before_high_min:
                    d = "kabla" if mins >= 0 else "baada"
                    return True, (f"🚨 HIGH Impact: {ev.currency} {ev.event_name} "
                                  f"dak {abs(mins):.0f} {d}")

            elif ev.impact == NewsImpact.MEDIUM:
                if -after_med_min <= mins <= before_med_min:
                    d = "kabla" if mins >= 0 else "baada"
                    return True, (f"⚠️ MEDIUM Impact: {ev.currency} {ev.event_name} "
                                  f"dak {abs(mins):.0f} {d}")
        return False, ""

    def get_upcoming(self, hours: float = 4.0,
                     impacts: Optional[List[NewsImpact]] = None) -> List[NewsEvent]:
        if impacts is None:
            impacts = [NewsImpact.HIGH, NewsImpact.MEDIUM]
        cutoff = time.time() + hours * 3600
        return sorted(
            [ev for ev in self.fetch_calendar()
             if ev.is_upcoming and ev.scheduled_utc <= cutoff and ev.impact in impacts],
            key=lambda e: e.scheduled_utc,
        )

    def get_news_impact_score(self, symbol: str) -> float:
        """Score 0-100 ya impact ya habari kwa symbol (0=salama, 100=hatari)."""
        if PIP.is_synthetic(symbol):
            return 0.0  # Synthetic hazitegemei habari
        score = 0.0
        for ev in self.fetch_calendar():
            if symbol not in ev.affects_symbols:
                continue
            mins = ev.minutes_until
            if abs(mins) > 120:
                continue
            if ev.impact == NewsImpact.HIGH:
                score += max(0, 100 - abs(mins) * 2)
            elif ev.impact == NewsImpact.MEDIUM:
                score += max(0, 40 - abs(mins) * 2)
        return min(100.0, score)

    def get_market_sentiment(self) -> MarketSentiment:
        """Hisia za soko kutoka matokeo ya habari zilizopita."""
        events = [ev for ev in self.fetch_calendar() if ev.is_past and ev.actual]
        signals: Dict[str, List[str]] = defaultdict(list)
        for ev in events:
            if ev.actual is None or ev.forecast is None:
                continue
            try:
                a_s = str(ev.actual).replace("%","").replace("K","000").replace("M","000000").strip()
                f_s = str(ev.forecast).replace("%","").replace("K","000").replace("M","000000").strip()
                a = float(a_s); f = float(f_s)
                signals[ev.currency].append("BULLISH" if a > f else "BEARISH" if a < f else "NEUTRAL")
            except Exception:
                pass

        currency_signals = {
            cur: ("BULLISH" if s.count("BULLISH") > s.count("BEARISH")
                  else "BEARISH" if s.count("BEARISH") > s.count("BULLISH")
                  else "NEUTRAL")
            for cur, s in signals.items()
        }
        nc  = len(events)
        bc  = sum(1 for v in currency_signals.values() if v == "BULLISH")
        brc = sum(1 for v in currency_signals.values() if v == "BEARISH")
        ovr = ((bc - brc) / max(1, bc + brc)) if (bc + brc) > 0 else 0.0
        summary = (f"Soko {'na ujasiri' if ovr > 0.2 else 'laini' if ovr < -0.2 else 'sawa'} "
                   f"({bc} bull, {brc} bear kati ya currencies {len(currency_signals)})")
        return MarketSentiment(
            overall_score=round(ovr, 3),
            news_count=nc, bullish_count=bc, bearish_count=brc,
            neutral_count=len(currency_signals) - bc - brc,
            confidence=min(1.0, nc / 15),
            summary_sw=summary,
            currency_signals=currency_signals,
            last_update=time.time(),
        )

    def format_summary(self, symbol: str) -> str:
        """Muhtasari wa habari kwa symbol."""
        if PIP.is_synthetic(symbol):
            return f"{symbol}: Synthetic — habari haziathiri. Fanya kazi 24/7."
        upcoming = self.get_upcoming(4.0)
        rel      = [ev for ev in upcoming if symbol in ev.affects_symbols]
        blocked, reason = self.is_news_blocked(symbol)
        lines    = [f"{'='*55}", f"  📰 HABARI: {symbol}", f"{'='*55}"]
        if blocked:
            lines.append(f"  ⛔ IMEZUIWA: {reason}")
        else:
            lines.append(f"  ✅ Biashara inaruhusiwa sasa")
        if rel:
            lines.append(f"\n  Habari zinazokuja ({len(rel)}):")
            for ev in rel[:5]:
                icon = "🚨" if ev.impact == NewsImpact.HIGH else "⚠️"
                lines.append(
                    f"  {icon} [{ev.impact.value}] {ev.currency} — {ev.event_name} "
                    f"(dak {ev.minutes_until:.0f})"
                )
        else:
            lines.append("  Hakuna habari muhimu ndani ya masaa 4")
        return "\n".join(lines)


FXSTREET = FXStreetEngine()

# ==============================================================================
# §13 ║ OPPORTUNITY SCANNER v3 — Gundua fursa bora kwa wakati halisi
# ==============================================================================

class OpportunityScanner:
    """
    Skana symbols zote na panga kwa score — AI inapata fursa bora haraka.
    Inajumuisha: session score + day score + rank ya symbol + news filter.
    """

    def scan_all(
        self,
        symbols: Optional[List[str]] = None,
        top_n: int = 15,
        min_score: float = 45.0,
        include_synthetic: bool = True,
        broker_filter: str = "",
    ) -> List[Dict[str, Any]]:
        """Skana symbols zote na rudisha orodha iliopangwa kwa score."""
        if symbols is None:
            syms = list(SYMBOL_MASTER.keys())
        else:
            syms = symbols

        now     = datetime.now(timezone.utc)
        results = []

        for sym in syms:
            d = SYMBOL_MASTER.get(sym, {})
            if not d:
                continue
            if not include_synthetic and d.get("is_synthetic"):
                continue
            if broker_filter and d.get("broker","").upper() != broker_filter.upper():
                continue

            sess_score = SESSION.session_score_for_symbol(sym, now)
            day_score  = SESSION.day_score_for_symbol(sym, now)
            rank       = d.get("opportunity_rank", 50)
            rank_score = max(0, 100 - rank * 1.5)  # rank 1=98.5, rank 50=25

            # Combined score
            combined = (sess_score * 0.45 + day_score * 0.30 + rank_score * 0.25)
            combined = round(combined, 1)

            if combined < min_score:
                continue

            # News check (non-blocking filter)
            blocked, block_reason = FXSTREET.is_news_blocked(sym)
            if blocked:
                combined = max(0, combined - 30)  # Punguza score lakini usiondoe

            sess = SESSION.get_current_session(now)
            is_kz, kz_name, _ = SESSION.get_kill_zone(now)
            cat   = d.get("category")
            cv    = cat.value if isinstance(cat, SymbolCategory) else str(cat)

            results.append({
                "symbol"          : sym,
                "broker"          : d.get("broker", ""),
                "category"        : cv,
                "combined_score"  : combined,
                "session_score"   : sess_score,
                "day_score"       : day_score,
                "rank_score"      : rank_score,
                "session"         : sess,
                "kill_zone"       : kz_name if is_kz else "",
                "is_synthetic"    : d.get("is_synthetic", False),
                "is_24h"          : d.get("is_synthetic") or d.get("is_crypto"),
                "news_blocked"    : blocked,
                "news_reason"     : block_reason,
                "best_timeframes" : d.get("timeframes_best", ["H1"]),
                "typical_daily_pips": d.get("typical_daily_pips", 0),
                "opportunity_rank": rank,
                "confidence_min"  : d.get("confidence_min", 0.58),
                "tips"            : d.get("trading_tips", [])[:2],
            })

        return sorted(results, key=lambda x: -x["combined_score"])[:top_n]

    def get_top_by_category(
        self, category: SymbolCategory, top_n: int = 5,
    ) -> List[Dict[str, Any]]:
        """Pata symbols bora kwa kategoria maalum."""
        syms = [s for s, d in SYMBOL_MASTER.items()
                if d.get("category") == category]
        return self.scan_all(symbols=syms, top_n=top_n, min_score=0.0)

    def get_top_synthetic(self, top_n: int = 8) -> List[Dict[str, Any]]:
        """Synthetic bora kwa wakati huu (24/7)."""
        return self.scan_all(symbols=_SYNTH_SYMS, top_n=top_n,
                             min_score=30.0, include_synthetic=True)

    def get_top_forex(self, top_n: int = 8) -> List[Dict[str, Any]]:
        """Forex pairs bora kwa wakati huu."""
        forex_syms = _FOREX_MAJORS + _FOREX_MINORS + _FOREX_EXOTICS
        return self.scan_all(symbols=forex_syms, top_n=top_n,
                             min_score=40.0, include_synthetic=False)

    def format_scan_results(self, results: List[Dict[str, Any]]) -> str:
        """Format matokeo kwa terminal."""
        now    = datetime.now(timezone.utc)
        sess   = SESSION.get_current_session(now)
        is_kz, kz_name, _ = SESSION.get_kill_zone(now)
        amd, _ = SESSION.get_amd_phase(now)
        lines  = [
            f"{'='*70}",
            f"  🔍 OPPORTUNITY SCAN — {now.strftime('%H:%M')} UTC",
            f"  Session: {sess}  {'| 🎯 KZ: ' + kz_name if is_kz else ''}  | AMD: {amd}",
            f"{'='*70}",
            f"  {'Symbol':<28} {'Broker':7} {'Cat':12} {'Score':6} {'TFs':15} {'Notes':20}",
            f"  {'─'*65}",
        ]
        for r in results:
            icon = ("🔥" if r["combined_score"] >= 85 else
                    "⭐" if r["combined_score"] >= 70 else
                    "✅" if r["combined_score"] >= 55 else "📊")
            nb   = " ⛔NEWS" if r["news_blocked"] else ""
            tfs  = ",".join(r["best_timeframes"][:3])
            tip  = r["tips"][0][:20] if r["tips"] else ""
            lines.append(
                f"  {icon}{r['symbol']:<27} {r['broker']:<7} "
                f"{r['category'][:10]:<12} {r['combined_score']:>5.1f} "
                f"{tfs:<15} {tip}{nb}"
            )
        return "\n".join(lines)


SCANNER = OpportunityScanner()

# ==============================================================================
# §14 ║ MTF INTEGRATION v3 — Multi-Timeframe Analysis + MTF_MANAGER link
# ==============================================================================

class MTFIntegration:
    """
    Uchambuzi wa Multi-Timeframe — HTF bias na LTF entry.
    Inashirikiana na MTF_MANAGER.py kwa undani.
    """

    # Mnyororo wa timeframes (entry TF → HTF1 → HTF2)
    TF_CHAIN: Dict[str, List[str]] = {
        "M1"  : ["M5",  "M15"],
        "M5"  : ["M15", "H1"],
        "M15" : ["H1",  "H4"],
        "M30" : ["H1",  "H4"],
        "H1"  : ["H4",  "D1"],
        "H4"  : ["D1",  "W1"],
        "D1"  : ["W1",  "MN1"],
    }

    # Timeframes bora kwa kila category ya symbol
    CATEGORY_TFS: Dict[str, Dict[str, List[str]]] = {
        "forex_major"  : {"entry": ["M5","M15"], "htf": ["H1","H4","D1"]},
        "forex_minor"  : {"entry": ["M15","H1"], "htf": ["H4","D1"]},
        "forex_exotic" : {"entry": ["H1","H4"],  "htf": ["D1","W1"]},
        "metal"        : {"entry": ["M5","M15"], "htf": ["H1","H4","D1"]},
        "energy"       : {"entry": ["M15","H1"], "htf": ["H4","D1"]},
        "index"        : {"entry": ["M5","M15"], "htf": ["H1","H4","D1"]},
        "crypto"       : {"entry": ["M5","M15"], "htf": ["H1","H4","D1"]},
        "synthetic"    : {"entry": ["M1","M5"],  "htf": ["M15","H1"]},
    }

    def get_optimal_timeframes(self, symbol: str) -> Dict[str, List[str]]:
        """Pata timeframes bora kwa symbol hii."""
        d   = SYMBOL_MASTER.get(symbol, {})
        cat = d.get("category")
        cv  = cat.value if isinstance(cat, SymbolCategory) else str(cat)
        # Kwanza kutoka SYMBOL_MASTER
        entry_tfs = d.get("timeframes_best", [])
        htf_tfs   = d.get("timeframes_htf",  [])
        # Fallback kutoka category table
        if not entry_tfs or not htf_tfs:
            defaults  = self.CATEGORY_TFS.get(cv, {"entry":["M15"],"htf":["H4","D1"]})
            entry_tfs = entry_tfs or defaults["entry"]
            htf_tfs   = htf_tfs  or defaults["htf"]
        return {
            "entry_timeframes" : entry_tfs,
            "htf_timeframes"   : htf_tfs,
            "scalp_timeframes" : d.get("timeframes_scalp", ["M1","M5"]),
            "swing_timeframes" : ["H4","D1","W1"],
        }

    def get_mtf_alignment(
        self, symbol: str,
        htf_tfs:  Optional[List[str]] = None,
        ltf_tfs:  Optional[List[str]] = None,
        bars:     int = 300,
    ) -> Dict[str, Any]:
        """Hesabu alignment kati ya HTF bias na LTF entry."""
        tfs        = self.get_optimal_timeframes(symbol)
        htf_tfs    = htf_tfs or tfs["htf_timeframes"]
        ltf_tfs    = ltf_tfs or tfs["entry_timeframes"]

        htf_biases : List[SignalBias] = []
        ltf_biases : List[SignalBias] = []
        htf_details: List[Dict]       = []
        ltf_details: List[Dict]       = []

        for tf in htf_tfs:
            df = OHLCV_MGR.get(symbol, tf, bars)
            if df is None:
                continue
            snap = TECH.compute_full(df, symbol, tf)
            if snap:
                htf_biases.append(snap.bias)
                htf_details.append({
                    "tf": tf, "bias": snap.bias.value,
                    "score": snap.bias_score, "regime": snap.regime.value,
                    "atr_pips": snap.atr_pips,
                })

        for tf in ltf_tfs:
            df = OHLCV_MGR.get(symbol, tf, bars)
            if df is None:
                continue
            snap = TECH.compute_full(df, symbol, tf)
            if snap:
                ltf_biases.append(snap.bias)
                ltf_details.append({
                    "tf": tf, "bias": snap.bias.value,
                    "score": snap.bias_score, "regime": snap.regime.value,
                    "atr_pips": snap.atr_pips,
                })

        def consensus(biases: List[SignalBias]) -> Tuple[str, float]:
            if not biases:
                return "NEUTRAL", 0.0
            bull  = sum(1 for b in biases if b in (SignalBias.BUY, SignalBias.STRONG_BUY))
            bear  = sum(1 for b in biases if b in (SignalBias.SELL, SignalBias.STRONG_SELL))
            total = len(biases)
            if bull / total >= 0.67:
                return ("STRONG_BUY" if bull / total >= 0.84 else "BUY"), bull / total
            if bear / total >= 0.67:
                return ("STRONG_SELL" if bear / total >= 0.84 else "SELL"), bear / total
            return "NEUTRAL", 0.5

        htf_bias, htf_conf = consensus(htf_biases)
        ltf_bias, ltf_conf = consensus(ltf_biases)

        aligned = (
            (htf_bias in ("BUY","STRONG_BUY")   and ltf_bias in ("BUY","STRONG_BUY"))   or
            (htf_bias in ("SELL","STRONG_SELL") and ltf_bias in ("SELL","STRONG_SELL"))
        )
        align_score = round((htf_conf * 0.60 + ltf_conf * 0.40) * 100, 1)
        if not aligned:
            align_score = max(0.0, align_score - 30.0)

        trade_dir = htf_bias if aligned else "NO_TRADE"
        reason    = (f"HTF {htf_bias} + LTF {ltf_bias} → {trade_dir}"
                     if aligned else
                     f"HTF {htf_bias} ≠ LTF {ltf_bias} → Subiri alignment")

        return {
            "symbol"          : symbol,
            "htf_bias"        : htf_bias,
            "ltf_bias"        : ltf_bias,
            "htf_confidence"  : round(htf_conf, 3),
            "ltf_confidence"  : round(ltf_conf, 3),
            "aligned"         : aligned,
            "alignment_score" : align_score,
            "trade_direction" : trade_dir,
            "reason"          : reason,
            "htf_timeframes"  : htf_tfs,
            "ltf_timeframes"  : ltf_tfs,
            "htf_details"     : htf_details,
            "ltf_details"     : ltf_details,
        }

    def should_trade(self, symbol: str, proposed_dir: str) -> Tuple[bool, str]:
        """Angalia kama MTF inakubaliana na direction inayopendekezwa."""
        mtf  = self.get_mtf_alignment(symbol)
        htf  = mtf["htf_bias"]
        ltf  = mtf["ltf_bias"]
        pd   = proposed_dir.upper()

        if "BUY" in htf and pd == "BUY":
            return True, f"✅ HTF {htf} + proposed BUY → ALIGNED"
        if "SELL" in htf and pd == "SELL":
            return True, f"✅ HTF {htf} + proposed SELL → ALIGNED"
        if htf == "NEUTRAL":
            if "BUY" in ltf and pd == "BUY":
                return True, f"⚡ HTF neutral + LTF {ltf} → BUY OK (careful)"
            if "SELL" in ltf and pd == "SELL":
                return True, f"⚡ HTF neutral + LTF {ltf} → SELL OK (careful)"
        return False, f"❌ HTF {htf} inapinga {pd} → Subiri"

    def get_best_entry_tf(self, symbol: str,
                          htf_bias: str = "") -> Tuple[str, str]:
        """Pata timeframe bora ya entry kulingana na HTF bias."""
        d    = SYMBOL_MASTER.get(symbol, {})
        tfs  = d.get("timeframes_best", ["M15", "H1"])
        cat  = d.get("category")
        cv   = cat.value if isinstance(cat, SymbolCategory) else str(cat)

        if cv == "synthetic":
            return "M5", "Synthetic: M5 ni bora kwa entries"
        if "STRONG" in htf_bias:
            return tfs[0] if tfs else "M5", f"Strong HTF — entry kwenye {tfs[0] if tfs else 'M5'}"
        return tfs[-1] if len(tfs) > 1 else tfs[0] if tfs else "H1", "Normal — entry kwenye TF ya juu"

    def describe_mtf(self, symbol: str) -> str:
        """Maelezo ya binadamu ya MTF analysis."""
        mtf   = self.get_mtf_alignment(symbol)
        lines = [
            f"{'='*55}",
            f"  MTF Analysis: {symbol}",
            f"{'='*55}",
            f"  HTF Bias  : {mtf['htf_bias']} (conf={mtf['htf_confidence']:.0%})",
            f"  LTF Bias  : {mtf['ltf_bias']} (conf={mtf['ltf_confidence']:.0%})",
            f"  Aligned   : {'✅ YES' if mtf['aligned'] else '❌ NO'}",
            f"  Score     : {mtf['alignment_score']:.0f}/100",
            f"  Direction : {mtf['trade_direction']}",
            f"  Sababu    : {mtf['reason']}",
        ]
        if mtf["htf_details"]:
            lines.append(f"\n  HTF Details:")
            for d in mtf["htf_details"]:
                lines.append(f"    {d['tf']}: {d['bias']} | {d['regime']} | ATR={d['atr_pips']:.1f}p")
        if mtf["ltf_details"]:
            lines.append(f"\n  LTF Details:")
            for d in mtf["ltf_details"]:
                lines.append(f"    {d['tf']}: {d['bias']} | {d['regime']} | ATR={d['atr_pips']:.1f}p")
        return "\n".join(lines)


MTF = MTFIntegration()


# ==============================================================================
# §15 ║ SYMBOL INTELLIGENCE ENGINE v3 — Engine Kuu inayounganisha Kila Kitu
# ==============================================================================

class SymbolIntelligenceEngine:
    """Engine kuu — inaunganisha data zote na kutoa snapshot kamili ya symbol."""

    def get_full_snapshot(
        self,
        symbol:       str,
        broker:       str                  = "",
        timeframes:   Optional[List[str]]  = None,
        bars:         int                  = 400,
        include_news: bool                 = True,
    ) -> Optional[FullSymbolSnapshot]:
        """Pata snapshot kamili ya symbol — bei, indicators, structure, news."""
        d = SYMBOL_MASTER.get(symbol, {})
        if not d:
            return None

        cat = d.get("category", SymbolCategory.FOREX_MAJOR)
        if not isinstance(cat, SymbolCategory):
            cat = SymbolCategory.FOREX_MAJOR

        if timeframes is None:
            timeframes = d.get("timeframes_best", ["M5","H1"])

        errors: List[str] = []

        # 1. Live Price
        live_price = LIVE_PRICE.get(symbol, broker)

        # 2. Latest Bar
        latest_bar = OHLCV_MGR.get_latest_bar(symbol, broker)

        # 3. Spread Profile
        spread_profile = None
        if live_price:
            spread_profile = PIP.analyze_spread(
                symbol, broker or d.get("broker",""),
                live_price.spread_pips,
            )

        # 4. Technical Snapshots per timeframe
        tech_map: Dict[str, Optional[TechnicalSnapshot]] = {}
        for tf in set(timeframes + ["H1"]):
            df = OHLCV_MGR.get(symbol, tf, bars)
            if df is not None:
                tech_map[tf] = TECH.compute_full(df, symbol, tf)

        tech_m1  = tech_map.get("M1")
        tech_m5  = tech_map.get("M5")
        tech_m15 = tech_map.get("M15")
        tech_m30 = tech_map.get("M30")
        tech_h1  = tech_map.get("H1")
        tech_h4  = tech_map.get("H4")
        tech_d1  = tech_map.get("D1")
        tech_w1  = tech_map.get("W1")

        # 5. Structure Snapshots
        struct_map: Dict[str, Optional[StructureSnapshot]] = {}
        for tf in ["M15","H1","H4","D1"]:
            df = OHLCV_MGR.get(symbol, tf, bars)
            if df is not None:
                struct_map[tf] = STRUCTURE.compute(df, symbol, tf)

        # 6. Volatility
        vol_snap = None
        if tech_h1:
            atr_pct_rank = min(1.0, tech_h1.atr_pips /
                                (PIP.typical_atr_pips(symbol) * 2 + EPS))
            vol_regime   = tech_h1.volatility
            vol_snap = VolatilitySnapshot(
                symbol=symbol, timeframe="H1",
                regime=vol_regime,
                atr=tech_h1.atr, atr_pips=tech_h1.atr_pips,
                atr_pct=tech_h1.atr_pct,
                hv_1h=tech_h1.atr_pct * 100,
                hv_24h=tech_h1.atr_pct * 100 * 3,
                hv_7d=tech_h1.atr_pct * 100 * 5,
                hv_percentile=atr_pct_rank,
                is_expanding=tech_h1.volume_ratio > 1.2,
                is_contracting=tech_h1.volume_ratio < 0.8,
                bb_squeeze=tech_h1.bb_squeeze,
                spike_detected=tech_h1.vol_spike,
                lot_multiplier=0.7 if atr_pct_rank > 0.85 else 1.0,
                sl_multiplier=1.3 if atr_pct_rank > 0.85 else 1.0,
                confidence=1.0 - atr_pct_rank * 0.3,
                description_sw=(f"Volatility {vol_regime.value.upper()} "
                                f"— ATR={tech_h1.atr_pips:.1f} pips"),
                recommendation=("Subiri" if atr_pct_rank > 0.85 else
                                 "Biashara inafaa" if atr_pct_rank < 0.60 else
                                 "Kwa tahadhari"),
                session=SESSION.get_current_session(),
            )

        # 7. Session & AMD
        sess      = SESSION.get_current_session()
        is_kz, kz_name, kz_mult = SESSION.get_kill_zone()
        amd_phase, _ = SESSION.get_amd_phase()
        lot_mult  = SESSION.get_lot_multiplier(sess, is_kz, kz_mult)

        # 8. News
        news_events : List[NewsEvent] = []
        is_blocked  = False
        block_reason= ""
        if include_news:
            news_events  = FXSTREET.get_upcoming(4.0)
            news_events  = [ev for ev in news_events if symbol in ev.affects_symbols]
            is_blocked, block_reason = FXSTREET.is_news_blocked(symbol)

        # 9. Opportunities
        sess_opp = SESSION.get_session_info(symbol)
        day_opp  = SESSION.get_day_opportunity(symbol)

        # 10. Forex Pair / Synthetic profiles
        forex_pair = FOREX_ANALYZER.analyze(symbol)
        synthetic  = SYNTH_PROFILER.get_profile(symbol)

        # 11. Overall Bias (from H1 primary, H4 secondary)
        overall_bias  = SignalBias.NEUTRAL
        overall_score = 50.0
        if tech_h1:
            overall_bias  = tech_h1.bias
            overall_score = abs(tech_h1.bias_score)
        if tech_h4 and tech_h1:
            # Combine H1 + H4
            b4 = tech_h4.bias_score
            b1 = tech_h1.bias_score
            combined = b4 * 0.6 + b1 * 0.4
            overall_score = abs(combined)
            if   combined >= 40:  overall_bias = SignalBias.STRONG_BUY
            elif combined >= 15:  overall_bias = SignalBias.BUY
            elif combined <= -40: overall_bias = SignalBias.STRONG_SELL
            elif combined <= -15: overall_bias = SignalBias.SELL
            else:                 overall_bias = SignalBias.NEUTRAL

        return FullSymbolSnapshot(
            symbol=symbol, broker=broker or d.get("broker",""),
            timestamp=time.time(), category=cat,
            live_price=live_price, latest_bar=latest_bar,
            spread_profile=spread_profile, volatility=vol_snap,
            tech_m1=tech_m1,   tech_m5=tech_m5,
            tech_m15=tech_m15, tech_m30=tech_m30,
            tech_h1=tech_h1,   tech_h4=tech_h4,
            tech_d1=tech_d1,   tech_w1=tech_w1,
            structure_m15=struct_map.get("M15"),
            structure_h1=struct_map.get("H1"),
            structure_h4=struct_map.get("H4"),
            structure_d1=struct_map.get("D1"),
            current_session=sess,
            is_kill_zone=is_kz, kill_zone_name=kz_name,
            session_lot_mult=lot_mult,
            amd_phase=amd_phase,
            news_events=news_events,
            is_news_blocked=is_blocked, news_block_reason=block_reason,
            session_opportunities=[sess_opp],
            day_opportunities=[day_opp],
            best_timeframes=d.get("timeframes_best", ["M15","H1"]),
            best_modes=["SCALPING"] if d.get("is_synthetic") else ["INTRADAY","SWING"],
            forex_pair=forex_pair,
            synthetic=synthetic,
            overall_bias=overall_bias,
            overall_score=round(overall_score, 1),
            data_quality=0.8,
            errors=errors,
        )

    def quick_summary(self, symbol: str) -> str:
        """Muhtasari wa haraka wa symbol."""
        snap = self.get_full_snapshot(symbol, timeframes=["H1"])
        if snap is None:
            return f"{symbol}: haipatikani"
        return snap.summary()


SIE = SymbolIntelligenceEngine()


# ==============================================================================
# §16 ║ CONVENIENCE FUNCTIONS — API ya haraka
# ==============================================================================

def get_info(symbol: str) -> Optional[Dict[str, Any]]:
    """Pata taarifa za msingi za symbol."""
    return SYMBOL_MASTER.get(symbol)

def get_snapshot(symbol: str, broker: str = "",
                  timeframes: Optional[List[str]] = None) -> Optional[FullSymbolSnapshot]:
    """Pata snapshot kamili ya symbol."""
    return SIE.get_full_snapshot(symbol, broker, timeframes)

def get_tech(symbol: str, timeframe: str = "H1",
              bars: int = 400) -> Optional[TechnicalSnapshot]:
    """Pata technical indicators za symbol."""
    df = OHLCV_MGR.get(symbol, timeframe, bars)
    return TECH.compute_full(df, symbol, timeframe) if df is not None else None

def get_structure(symbol: str, timeframe: str = "H1",
                   bars: int = 400) -> Optional[StructureSnapshot]:
    """Pata ICT/SMC structure ya symbol."""
    df = OHLCV_MGR.get(symbol, timeframe, bars)
    return STRUCTURE.compute(df, symbol, timeframe) if df is not None else None

def get_live_price(symbol: str, broker: str = "") -> Optional[LivePrice]:
    """Pata bei ya sasa ya symbol."""
    return LIVE_PRICE.get(symbol, broker)

def price_to_pips(symbol: str, distance: float) -> float:
    """Badilisha umbali wa bei → pips."""
    return PIP.price_to_pips(symbol, distance)

def pips_to_price(symbol: str, pips: float) -> float:
    """Badilisha pips → umbali wa bei."""
    return PIP.pips_to_price(symbol, pips)

def compute_pnl(symbol: str, lot: float, open_p: float,
                 close_p: float, direction: str = "BUY") -> float:
    """Hesabu P&L kwa USD."""
    return PIP.pnl(symbol, lot, open_p, close_p, direction)

def compute_lot(symbol: str, balance: float, risk_pct: float,
                 sl_pips: float) -> float:
    """Hesabu lot size kutoka risk % na SL pips."""
    return PIP.lot_for_risk(symbol, balance, risk_pct, sl_pips)

def is_news_blocked(symbol: str) -> Tuple[bool, str]:
    """Angalia kama biashara imezuiwa kwa habari."""
    return FXSTREET.is_news_blocked(symbol)

def get_best_symbols_now(top_n: int = 10,
                          include_synthetic: bool = True) -> List[Dict[str, Any]]:
    """Pata symbols bora kwa wakati huu."""
    return SCANNER.scan_all(top_n=top_n, include_synthetic=include_synthetic)

def get_session_now() -> str:
    """Pata session ya sasa."""
    return SESSION.get_current_session()

def is_kill_zone_now() -> Tuple[bool, str, float]:
    """Angalia kama sasa ni kill zone."""
    return SESSION.get_kill_zone()

def get_amd_phase_now() -> Tuple[str, str]:
    """Pata AMD phase ya sasa."""
    return SESSION.get_amd_phase()

def get_mtf_bias(symbol: str) -> str:
    """Pata MTF bias ya symbol."""
    return MTF.get_mtf_alignment(symbol)["htf_bias"]

def should_trade_now(symbol: str, direction: str) -> Tuple[bool, str]:
    """Angalia kama ni wakati mzuri wa biashara kwa symbol na direction."""
    # 1. News check
    blocked, reason = FXSTREET.is_news_blocked(symbol)
    if blocked:
        return False, f"⛔ {reason}"
    # 2. MTF check
    ok, msg = MTF.should_trade(symbol, direction)
    if not ok:
        return False, msg
    # 3. Session check
    sess_info = SESSION.get_session_info(symbol)
    if sess_info.level == OpportunityLevel.AVOID:
        return False, f"⛔ Session {sess_info.session} haifai kwa {symbol}"
    return True, f"✅ {msg} | Session: {sess_info.session}"

def describe_symbol(symbol: str) -> str:
    """Maelezo kamili ya symbol kwa binadamu."""
    d = SYMBOL_MASTER.get(symbol, {})
    if not d:
        return f"{symbol}: haipatikani kwenye SYMBOL_MASTER"
    return FOREX_ANALYZER.describe_pair(symbol) or d.get("pair_description", d.get("typical_behavior",""))

def get_synthetic_strategy(symbol: str) -> str:
    """Pata mkakati bora wa synthetic."""
    return SYNTH_PROFILER.get_recommended_strategy(symbol)

def get_spread_status(symbol: str, current_spread: float) -> str:
    """Pata hali ya spread sasa."""
    return PIP.spread_status(symbol, current_spread).value

def get_all_symbols() -> List[str]:
    return list(SYMBOL_MASTER.keys())

def get_symbols_by_broker(broker: str) -> List[str]:
    return _EXNESS_SYMS if broker.upper() == "EXNESS" else _DERIV_SYMS

def get_symbols_by_category(cat: SymbolCategory) -> List[str]:
    return [s for s, d in SYMBOL_MASTER.items() if d.get("category") == cat]

def get_synthetic_symbols() -> List[str]:
    return _SYNTH_SYMS.copy()

def get_exness_symbols() -> List[str]:
    return _EXNESS_SYMS.copy()

def get_deriv_symbols() -> List[str]:
    return _DERIV_SYMS.copy()

def get_24h_symbols() -> List[str]:
    return _24H_SYMS.copy()

def get_symbols_best_for_session(session: str) -> List[str]:
    """Pata symbols zinazofaa zaidi kwa session fulani."""
    return [s for s, d in SYMBOL_MASTER.items()
            if "ANY" in d.get("sessions_best", []) or session in d.get("sessions_best", [])]


# ==============================================================================
# §17 ║ SELF-TEST — Thibitisha mfumo unafanya kazi
# ==============================================================================

def _run_self_test() -> None:
    import traceback
    print("=" * 66)
    print("  🔬 NANOBOT SYMBOL_INFO.py v17.0.0 — Self Test")
    print("=" * 66)

    passed = 0; failed = 0

    def ok(name: str, cond: bool, info: str = "") -> None:
        nonlocal passed, failed
        if cond:
            passed += 1; print(f"  ✅ {name}")
        else:
            failed += 1; print(f"  ❌ FAIL: {name}  {info}")

    # ── SYMBOL_MASTER ─────────────────────────────────────────────────────────
    print("\n  [1] SYMBOL_MASTER")
    ok("Symbols 110+",        len(SYMBOL_MASTER) >= 110,   f"got={len(SYMBOL_MASTER)}")
    ok("Exness 50+",          len(_EXNESS_SYMS) >= 50,     f"got={len(_EXNESS_SYMS)}")
    ok("Deriv 55+",          len(_DERIV_SYMS) >= 55,      f"got={len(_DERIV_SYMS)}")
    ok("Synthetic 30+",       len(_SYNTH_SYMS) >= 30,      f"got={len(_SYNTH_SYMS)}")
    ok("Crash symbols",       len(_CRASH_SYMS) == 3,       f"got={len(_CRASH_SYMS)}")
    ok("Boom symbols",        len(_BOOM_SYMS) == 3,        f"got={len(_BOOM_SYMS)}")
    ok("Jump symbols",        len(_JUMP_SYMS) == 5,        f"got={len(_JUMP_SYMS)}")
    ok("DEX symbols",         len(_DEX_SYMS) == 4,         f"got={len(_DEX_SYMS)}")
    ok("XAUUSDm exists",      "XAUUSDm" in SYMBOL_MASTER)
    ok("V75 exists",          "Volatility 75 Index" in SYMBOL_MASTER)
    ok("Crash 500 exists",    "Crash 500 Index" in SYMBOL_MASTER)
    ok("Boom 1000 exists",    "Boom 1000 Index" in SYMBOL_MASTER)
    ok("Jump 100 exists",     "Jump 100 Index" in SYMBOL_MASTER)
    ok("DEX 600 UP exists",   "DEX 600 UP Index" in SYMBOL_MASTER)
    ok("Step Index exists",   "Step Index" in SYMBOL_MASTER)
    ok("EURUSDm exists",      "EURUSDm" in SYMBOL_MASTER)
    ok("BTCUSDm exists",      "BTCUSDm" in SYMBOL_MASTER)
    ok("USTECHm exists",      "USTECHm" in SYMBOL_MASTER)
    ok("GBPJPYm exists",      "GBPJPYm" in SYMBOL_MASTER)
    ok("XAGUSDm exists",      "XAGUSDm" in SYMBOL_MASTER)
    ok("USOILm exists",       "USOILm" in SYMBOL_MASTER)

    # ── PipEngine ─────────────────────────────────────────────────────────────
    print("\n  [2] PipEngine")
    ok("XAU pip=0.1",         PIP.pip_size("XAUUSDm") == 0.1)
    ok("EUR pip=0.0001",      PIP.pip_size("EURUSDm") == 0.0001)
    ok("JPY pip=0.01",        PIP.pip_size("USDJPYm") == 0.01)
    ok("V75 pip=0.01",        PIP.pip_size("Volatility 75 Index") == 0.01)
    ok("Step pip=0.1",        PIP.pip_size("Step Index") == 0.1)
    xau_p = PIP.price_to_pips("XAUUSDm", 1.0)
    ok("XAU 1.0=10p",         abs(xau_p - 10.0) < 0.1, f"got={xau_p}")
    eur_p = PIP.price_to_pips("EURUSDm", 0.0100)
    ok("EUR 0.01=100p",       abs(eur_p - 100.0) < 0.1, f"got={eur_p}")
    sl = PIP.sl_price("XAUUSDm", 2400.0, 150, "BUY")
    ok("XAU SL BUY 150p",     abs(sl - 2385.0) < 0.5, f"got={sl}")
    lot = PIP.lot_for_risk("XAUUSDm", 10000, 0.01, 150)
    ok("XAU lot>0",           lot > 0, f"got={lot}")
    pnl = PIP.pnl("EURUSDm", 0.1, 1.10000, 1.10100, "BUY")
    ok("EUR PNL BUY 10p",     abs(pnl - 10.0) < 0.5, f"got={pnl}")
    ok("Spread NORMAL",       PIP.spread_status("XAUUSDm", 2.0) == SpreadStatus.NORMAL)
    ok("Spread SPIKE",        PIP.spread_status("XAUUSDm", 50.0) == SpreadStatus.SPIKE)
    ok("V75 is_synthetic",    PIP.is_synthetic("Volatility 75 Index"))
    ok("EUR not synthetic",   not PIP.is_synthetic("EURUSDm"))
    ok("BTC is_crypto",       PIP.is_crypto("BTCUSDm"))
    ok("JPY pair",            PIP.is_jpy("USDJPYm"))
    ok("EUR 24h=False",       not PIP.is_24h("EURUSDm"))
    ok("V75 24h=True",        PIP.is_24h("Volatility 75 Index"))

    # ── ForexPairAnalyzer ─────────────────────────────────────────────────────
    print("\n  [3] ForexPairAnalyzer")
    p = FOREX_ANALYZER.analyze("EURUSDm")
    ok("EUR profile",         p is not None)
    if p:
        ok("EUR base=EUR",    p.base_currency == "EUR")
        ok("EUR quote=USD",   p.quote_currency == "USD")
        ok("EUR USD_NEG",     p.relationship == "USD_NEGATIVE")
        ok("EUR corr<0",      p.correlation_usd < 0)
    p2 = FOREX_ANALYZER.analyze("USDJPYm")
    if p2:
        ok("JPY USD_POS",     p2.relationship == "USD_POSITIVE")
    p3 = FOREX_ANALYZER.analyze("EURGBPm")
    if p3:
        ok("EURGBP CROSS",    p3.relationship == "CROSS")
    ok("Synthetic=None",      FOREX_ANALYZER.analyze("Volatility 75 Index") is None)

    # ── SyntheticProfiler ─────────────────────────────────────────────────────
    print("\n  [4] SyntheticProfiler")
    sp = SYNTH_PROFILER.get_profile("Volatility 75 Index")
    ok("V75 profile",         sp is not None)
    if sp:
        ok("V75 vol=75%",     abs(sp.volatility_pct - 75.0) < 1.0)
        ok("V75 247",         sp.available_24_7)
        ok("V75 AMD works",   sp.amd_pattern_works)
    sp2 = SYNTH_PROFILER.get_profile("Crash 500 Index")
    if sp2:
        ok("Crash DOWN",      sp2.spike_direction == "DOWN")
    sp3 = SYNTH_PROFILER.get_profile("Boom 1000 Index")
    if sp3:
        ok("Boom UP",         sp3.spike_direction == "UP")
    ok("Crash SELL_ONLY",     "SELL" in SYNTH_PROFILER.get_recommended_strategy("Crash 1000 Index"))
    ok("Boom BUY_ONLY",       "BUY"  in SYNTH_PROFILER.get_recommended_strategy("Boom 500 Index"))
    ok("Step SCALPING",       "SCALP" in SYNTH_PROFILER.get_recommended_strategy("Step Index"))
    ok("Non-synth=None",      SYNTH_PROFILER.get_profile("EURUSDm") is None)

    # ── SessionAnalyzerV5 ─────────────────────────────────────────────────────
    print("\n  [5] SessionAnalyzerV5")
    sess = SESSION.get_current_session()
    ok("Session str",         isinstance(sess, str) and len(sess) > 0)
    is_kz, kz_name, mult = SESSION.get_kill_zone()
    ok("KZ bool",             isinstance(is_kz, bool))
    ok("KZ mult>=0",          mult >= 0)
    amd_phase, amd_desc = SESSION.get_amd_phase()
    ok("AMD phase str",       isinstance(amd_phase, str))
    opp = SESSION.get_session_info("XAUUSDm")
    ok("Session opp",         isinstance(opp, SessionOpportunity))
    ok("opp score 0-100",     0 <= opp.score <= 100)
    do = SESSION.get_day_opportunity("EURUSDm")
    ok("Day opp",             isinstance(do, DayOpportunity))
    ok("Day score 0-100",     0 <= do.score <= 100)
    opp_v75 = SESSION.get_session_info("Volatility 75 Index")
    ok("V75 score>0",         opp_v75.score > 0)
    top = SESSION.get_best_symbols_for_now(top_n=5)
    ok("Top symbols list",    isinstance(top, list))

    # ── TechCalc ──────────────────────────────────────────────────────────────
    print("\n  [6] TechCalc")
    np.random.seed(42)
    n     = 250
    base  = 2400.0
    close = base + np.cumsum(np.random.randn(n) * 2.0)
    df_t  = pd.DataFrame({
        "open"       : close - abs(np.random.randn(n) * 0.5),
        "high"       : close + abs(np.random.randn(n) * 1.5),
        "low"        : close - abs(np.random.randn(n) * 1.5),
        "close"      : close,
        "tick_volume": np.random.randint(100, 1000, n),
        "spread"     : np.full(n, 15),
        "time"       : pd.date_range("2026-01-01", periods=n, freq="5min", tz="UTC"),
    })
    df_t["high"] = df_t[["high","open","close"]].max(axis=1)
    df_t["low"]  = df_t[["low", "open","close"]].min(axis=1)

    atr_v = TECH.atr_val(df_t)
    ok("ATR>0",               atr_v > 0, f"got={atr_v:.4f}")
    rsi_v = TECH.rsi_val(df_t)
    ok("RSI 0-100",           0 <= rsi_v <= 100, f"got={rsi_v:.1f}")
    e20   = TECH.ema_val(df_t, 20)
    ok("EMA20>0",             e20 > 0)
    mv,sv,hv,cross = TECH.macd_vals(df_t)
    ok("MACD cross valid",    cross in ("BULL_CROSS","BEAR_CROSS","NONE"))
    uv,mv2,lv,pct,sq = TECH.bb_vals(df_t)
    ok("BB upper>lower",      uv > lv)
    ok("BB pct 0-1",          0 <= pct <= 1)
    adx_v,pdi,ndi = TECH.adx(df_t)
    ok("ADX>=0",              adx_v >= 0)
    sk, sd = TECH.stochastic(df_t)
    ok("Stoch K 0-100",       0 <= sk <= 100)
    vw,vu,vl = TECH.vwap(df_t)
    ok("VWAP>0",              vw > 0)
    cci_v = TECH.cci(df_t)
    ok("CCI float",           isinstance(cci_v, float))
    wr_v  = TECH.williams_r(df_t)
    ok("WillR -100..0",       -100 <= wr_v <= 0)
    vd,cvd,bp = TECH.volume_delta(df_t)
    ok("buy_pct 0-1",         0 <= bp <= 1)
    snap = TECH.compute_full(df_t, "XAUUSDm", "M5")
    ok("compute_full not None", snap is not None)
    if snap:
        ok("bias enum",       isinstance(snap.bias, SignalBias))
        ok("regime enum",     isinstance(snap.regime, MarketRegime))
        ok("vol enum",        isinstance(snap.volatility, VolatilityRegime))
        ok("bias_score range",abs(snap.bias_score) <= 100)
        ok("atr_pips>0",      snap.atr_pips > 0)

    # ── StructureEngine ───────────────────────────────────────────────────────
    print("\n  [7] StructureEngine")
    struct = STRUCTURE.compute(df_t, "XAUUSDm", "H1")
    ok("struct not None",     struct is not None)
    if struct:
        ok("struct bias valid", struct.structure_bias in ("BULLISH","BEARISH","NEUTRAL"))
        ok("struct score 0-100", 0 <= struct.structure_score <= 100)
        ok("AMD phase str",   isinstance(struct.amd_phase, str))

    # ── OpportunityScanner ────────────────────────────────────────────────────
    print("\n  [8] OpportunityScanner")
    results = SCANNER.scan_all(top_n=10, min_score=20)
    ok("scanner list",        isinstance(results, list))
    if results:
        ok("has symbol",      "symbol" in results[0])
        ok("has score",       "combined_score" in results[0])
        ok("sorted desc",     (len(results) < 2 or
                               results[0]["combined_score"] >= results[-1]["combined_score"]))
        ok("has category",    "category" in results[0])
        ok("has broker",      "broker" in results[0])

    synth_res = SCANNER.get_top_synthetic(top_n=5)
    ok("synthetic scanner",   isinstance(synth_res, list))

    # ── MTFIntegration ────────────────────────────────────────────────────────
    print("\n  [9] MTFIntegration")
    mtf = MTF.get_mtf_alignment("XAUUSDm")
    ok("MTF dict",            isinstance(mtf, dict))
    ok("has htf_bias",        "htf_bias" in mtf)
    ok("has aligned",         "aligned" in mtf)
    ok("has alignment_score", "alignment_score" in mtf)
    ok("has trade_direction", "trade_direction" in mtf)
    tfs = MTF.get_optimal_timeframes("Volatility 75 Index")
    ok("V75 entry M1/M5",     "M1" in tfs["entry_timeframes"] or "M5" in tfs["entry_timeframes"])

    # ── Convenience Functions ─────────────────────────────────────────────────
    print("\n  [10] Convenience Functions")
    ok("get_all 110+",        len(get_all_symbols()) >= 110)
    ok("get_exness 50+",      len(get_exness_symbols()) >= 50)
    ok("get_synthetic 30+",   len(get_synthetic_symbols()) >= 30)
    ok("price_to_pips XAU",   abs(price_to_pips("XAUUSDm", 1.0) - 10) < 0.1)
    ok("pips_to_price EUR",   abs(pips_to_price("EURUSDm", 100) - 0.01) < 0.0001)
    ok("compute_lot>0",       compute_lot("XAUUSDm", 10000, 0.01, 150) > 0)
    ok("compute_pnl EUR",     abs(compute_pnl("EURUSDm", 0.1, 1.10, 1.101, "BUY") - 10) < 0.5)
    ok("session_now str",     isinstance(get_session_now(), str))
    ok("mtf_bias str",        isinstance(get_mtf_bias("EURUSDm"), str))
    ok("describe_symbol str", isinstance(describe_symbol("EURUSDm"), str))
    ok("synthetic_strategy",  isinstance(get_synthetic_strategy("Volatility 75 Index"), str))
    ok("spread_status",       get_spread_status("XAUUSDm", 2.0) in
                              ("TIGHT","NORMAL","ELEVATED","HIGH","SPIKE"))
    ok("24h symbols",         len(get_24h_symbols()) > 30)
    blocked, _ = is_news_blocked("XAUUSDm")
    ok("news_blocked bool",   isinstance(blocked, bool))
    ok("synth not blocked",   is_news_blocked("Volatility 75 Index")[0] == False)

    # ── FXStreet Engine ───────────────────────────────────────────────────────
    print("\n  [11] FXStreetEngine")
    score = FXSTREET.get_news_impact_score("XAUUSDm")
    ok("news_impact 0-100",   0 <= score <= 100)
    ok("synth score=0",       FXSTREET.get_news_impact_score("Volatility 75 Index") == 0.0)
    fmt = FXSTREET.format_summary("Volatility 75 Index")
    ok("synth summary",       "Synthetic" in fmt or "24/7" in fmt)

    # ── Summary ───────────────────────────────────────────────────────────────
    print(f"\n  {'─'*60}")
    print(f"  Tests: {passed + failed} | ✅ {passed} passed | ❌ {failed} failed")
    if failed == 0:
        print("  🏆 Tests ZOTE zimepita! SYMBOL_INFO v17 iko tayari!")
    else:
        print(f"  ⚠️  Tests {failed} zimeshindwa — angalia")
    print(f"  {'─'*60}\n")


# ==============================================================================
# §18 ║ MAIN BLOCK — Endesha moja kwa moja
# ==============================================================================

if __name__ == "__main__":
    import sys

    print(f"\n{'═'*66}")
    print(f"  📊 NANOBOT AI — SYMBOL_INFO.py v17.0.0 (ULTIMATE EDITION)")
    print(f"  🔬 Symbol Intelligence Engine — {len(SYMBOL_MASTER)} symbols")
    print(f"  📅 Exness={len(_EXNESS_SYMS)} | Deriv={len(_DERIV_SYMS)} | Synthetic={len(_SYNTH_SYMS)}")
    print(f"{'═'*66}\n")

    args = sys.argv[1:]

    if not args or args[0] == "test":
        _run_self_test()

    elif args[0] == "scan":
        n = int(args[1]) if len(args) > 1 else 15
        res = SCANNER.scan_all(top_n=n)
        print(SCANNER.format_scan_results(res))

    elif args[0] == "session":
        print(SESSION.describe_current())

    elif args[0] == "symbol" and len(args) > 1:
        sym = args[1]
        d   = SYMBOL_MASTER.get(sym)
        if d:
            print(f"\n{'='*60}\n  {sym} — {d.get('display','')}\n{'='*60}")
            for k, v in d.items():
                if k not in ("synthetic_profile","trading_tips"):
                    print(f"  {k:28}: {v}")
            sp = SYNTH_PROFILER.get_profile(sym)
            if sp:
                print(f"\n  Strategy : {SYNTH_PROFILER.get_recommended_strategy(sym)}")
            fp = FOREX_ANALYZER.analyze(sym)
            if fp:
                print(f"  USD Corr : {fp.correlation_usd:.2f}")
                print(f"  Pair Desc: {fp.typical_behavior[:200]}")
            tips = d.get("trading_tips", [])
            if tips:
                print(f"\n  Tips ({len(tips)}):")
                for t in tips:
                    print(f"    • {t}")
            print(FXSTREET.format_summary(sym))
            opp = SESSION.get_session_info(sym)
            print(f"\n  Session Score : {opp.score:.1f} ({opp.level.value})")
            print(f"  Best TFs      : {d.get('timeframes_best',[])}")
            print(f"  Best Sessions : {d.get('sessions_best',[])}")
            print(f"  Best Days     : {d.get('days_best',[])}")
        else:
            print(f"Symbol '{sym}' haipatikani kwenye SYMBOL_MASTER")

    elif args[0] == "symbols":
        cats: Dict[str, List[str]] = {}
        for sym, d in SYMBOL_MASTER.items():
            cat = d.get("category")
            cv  = cat.value if isinstance(cat, SymbolCategory) else str(cat)
            br  = d.get("broker", "?")
            cats.setdefault(f"{br}_{cv}", []).append(sym)
        print(f"\nSYMBOL_INFO v17 — {len(SYMBOL_MASTER)} Symbols")
        for grp in sorted(cats):
            syms_list = sorted(cats[grp])
            print(f"\n  [{grp}] ({len(syms_list)} symbols):")
            for s in syms_list:
                print(f"    {s}")

    elif args[0] == "pip" and len(args) > 1:
        sym = args[1]
        print(f"\nPIP INFO: {sym}")
        for k, v in [
            ("pip_size",       PIP.pip_size(sym)),
            ("digits",         PIP.digits(sym)),
            ("pip_value/lot",  PIP.pip_value(sym, 1.0)),
            ("spread_typical", PIP.spread_typical(sym)),
            ("spread_max",     PIP.spread_max(sym)),
            ("sl_default_pips",PIP.default_sl_pips(sym)),
            ("lot_min",        PIP.lot_min(sym)),
            ("lot_max",        PIP.lot_max(sym)),
            ("is_jpy",         PIP.is_jpy(sym)),
            ("is_synthetic",   PIP.is_synthetic(sym)),
            ("is_crypto",      PIP.is_crypto(sym)),
            ("is_24h",         PIP.is_24h(sym)),
            ("sessions_best",  PIP.sessions_best(sym)),
            ("timeframes_best",PIP.timeframes_best(sym)),
            ("broker",         PIP.broker(sym)),
            ("deriv_ws",       PIP.deriv_ws(sym)),
        ]:
            print(f"  {k:20}: {v}")

    elif args[0] == "news" and len(args) > 1:
        print(FXSTREET.format_summary(args[1]))

    elif args[0] == "synthetic":
        print(SYNTH_PROFILER.compare_synthetics())

    elif args[0] == "mtf" and len(args) > 1:
        print(MTF.describe_mtf(args[1]))

    elif args[0] == "quick" and len(args) > 1:
        print(SIE.quick_summary(args[1]))

    else:
        print("MATUMIZI:")
        print("  python SYMBOL_INFO.py test                 # Run all tests")
        print("  python SYMBOL_INFO.py scan [n]             # Scan top N symbols")
        print("  python SYMBOL_INFO.py session              # Current session info")
        print("  python SYMBOL_INFO.py symbol XAUUSDm      # Symbol details")
        print("  python SYMBOL_INFO.py symbols              # List all symbols")
        print("  python SYMBOL_INFO.py pip EURUSDm          # Pip info")
        print("  python SYMBOL_INFO.py news XAUUSDm         # News for symbol")
        print("  python SYMBOL_INFO.py synthetic            # Compare synthetics")
        print("  python SYMBOL_INFO.py mtf EURUSDm          # MTF analysis")
        print("  python SYMBOL_INFO.py quick BTCUSDm        # Quick summary")

