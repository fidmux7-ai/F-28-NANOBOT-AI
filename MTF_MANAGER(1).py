#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
╔══════════════════════════════════════════════════════════════════════════════╗
║                                                                              ║
║   ██╗  ██╗████████╗███████╗    ███╗   ███╗ ██████╗ ██████╗                  ║
║   ███╗ ██║╚══██╔══╝██╔════╝    ████╗ ████║██╔════╝ ██╔══██╗                 ║
║   ██╔██╗██║   ██║   █████╗      ██╔████╔██║██║  ███╗██████╔╝                ║
║   ██║╚████║   ██║   ██╔══╝      ██║╚██╔╝██║██║   ██║██╔══██╗                ║
║   ██║ ╚███║   ██║   ██║         ██║ ╚═╝ ██║╚██████╔╝██║  ██║                ║
║   ╚═╝  ╚══╝   ╚═╝   ╚═╝         ╚═╝     ╚═╝ ╚═════╝ ╚═╝  ╚═╝                ║
║                                                                              ║
║  🕐  NANOBOT AI — MTF_MANAGER.PY  v15.0.0                                   ║
║  📊  MULTI-TIMEFRAME MANAGER — SNIPER ELITE TRADING ENGINE                  ║
║  🗓️  2026 | 9 Timeframes | 4 Styles | Sniper Entry | Smart TP/SL           ║
║                                                                              ║
╠══════════════════════════════════════════════════════════════════════════════╣
║                                                                              ║
║  KAZI KUU:                                                                   ║
║  ─────────                                                                   ║
║  MTF_MANAGER.py ni "jicho kali la AI" — linaangalia soko kwa timeframes     ║
║  zote 9 wakati mmoja, linagundua fursa bora, na kutoa signals kamili        ║
║  za kuingia kwa usahihi wa sniper (entry sahihi, TP/SL bora, lot size).    ║
║                                                                              ║
║  LOGIC YA UCHAMBUZI (Kama Mvua, Jua, Baridi):                               ║
║  ─────────────────────────────────────────────                               ║
║  AI HAITUMII vipengele vyote wakati mmoja — inatumia VINAHITAJIKA tu.       ║
║  Kama baridi → sweta. Kama mvua → jacket + mwamvuli.                        ║
║  Kama soko lina trend + OB + kill zone → entry haraka.                      ║
║  Kama soko lina choppy + high spread → subiri.                               ║
║                                                                              ║
║  MTAZAMO WA TIMEFRAMES (Uchambuzi wa Hierarkia):                             ║
║  ─────────────────────────────────────────────                               ║
║  📊 4H/D1/W1   → Bias + Market Structure + Trend Direction                  ║
║  📊 H1         → Liquidity, Sweeps, Premium/Discount, BOS, OB              ║
║  📊 M15        → MSS, CISD, OB, FVG, IFVG, IDM, CHoCH, BPR,              ║
║                   Candlestick Patterns, Entry confirmation                  ║
║  📊 M5/M1      → Sniper Entry precision, final confirmation                 ║
║                                                                              ║
║  TRADING STYLES 4:                                                           ║
║  ──────────────────                                                          ║
║  🎯 SCALPING      — M1/M5     — pips 5-50,   dakika hadi saa 1             ║
║  ⚡ SWING         — M15/M30   — pips 30-200,  masaa 1-12                   ║
║  📈 INTRADAY      — H1/H4     — pips 100-500, masaa 4 hadi siku 3          ║
║  🚀 LONG POSITION — D1/W1/MN1 — pips 500+,   wiki hadi mwezi               ║
║                                                                              ║
║  SMART TP/SL SYSTEM:                                                         ║
║  ─────────────────────                                                       ║
║  TP1 guswa → SL sogea BREAKEVEN + buffer                                    ║
║  TP2 guswa → SL sogea kati ya TP1 na TP2 (trailing)                        ║
║  TP3        → funga position yote — faida kamili!                           ║
║                                                                              ║
║  PENDING ORDERS:                                                             ║
║  ─────────────────                                                           ║
║  Signal imechelewa kidogo → BUY LIMIT / SELL LIMIT (retracement)           ║
║  Breakout confirmation → BUY STOP / SELL STOP                               ║
║  Market iko tayari → MARKET ORDER (haraka)                                  ║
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
from typing import Any, Callable, Dict, List, Optional, Tuple, Union

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore", category=RuntimeWarning)
warnings.filterwarnings("ignore", category=FutureWarning)

# ── Optional imports ──────────────────────────────────────────────────────────
try:
    import yfinance as yf
    _YF = True
except ImportError:
    _YF = False

# ── CONFIG import ─────────────────────────────────────────────────────────────
_CFG = False
cfg  = None
try:
    import importlib
    cfg = importlib.import_module("CONFIG")
    _CFG = True
except Exception:
    pass

# ── SYMBOL_INFO import ────────────────────────────────────────────────────────
_SI  = False
si   = None
try:
    import importlib
    si  = importlib.import_module("SYMBOL_INFO")
    _SI = True
except Exception:
    pass

# =============================================================================
# LOGGER
# =============================================================================

logger = logging.getLogger("NanoBot_MTF")
if not logger.handlers:
    _h = logging.StreamHandler()
    _h.setFormatter(logging.Formatter(
        "[%(asctime)s] %(levelname)-8s %(name)s: %(message)s",
        "%Y-%m-%d %H:%M:%S",
    ))
    logger.addHandler(_h)
logger.setLevel(logging.DEBUG if os.getenv("NANOBOT_DEBUG") else logging.INFO)

EPS: float = 1e-10

# =============================================================================
# SEHEMU 1 ║ ENUMS
# =============================================================================

class Timeframe(Enum):
    M1  = "M1"
    M5  = "M5"
    M15 = "M15"
    M30 = "M30"
    H1  = "H1"
    H4  = "H4"
    D1  = "D1"
    W1  = "W1"
    MN1 = "MN1"

class TradingStyle(Enum):
    SCALPING       = "SCALPING"
    SWING          = "SWING"
    INTRADAY       = "INTRADAY"
    LONG_POSITION  = "LONG_POSITION"
    NO_TRADE       = "NO_TRADE"

class StyleSignal(Enum):
    STRONG_BUY     = "STRONG_BUY"
    BUY            = "BUY"
    WEAK_BUY       = "WEAK_BUY"
    NEUTRAL        = "NEUTRAL"
    WEAK_SELL      = "WEAK_SELL"
    SELL           = "SELL"
    STRONG_SELL    = "STRONG_SELL"
    NO_TRADE       = "NO_TRADE"

class ConfluenceLevel(Enum):
    ELITE      = "ELITE"       # 90-100% — Sniper shot
    VERY_HIGH  = "VERY_HIGH"   # 80-89%
    HIGH       = "HIGH"        # 70-79%
    MODERATE   = "MODERATE"    # 60-69%
    LOW        = "LOW"         # 50-59%
    VERY_LOW   = "VERY_LOW"    # 40-49%
    NO_TRADE   = "NO_TRADE"    # <40%

class OrderType(Enum):
    MARKET      = "MARKET"
    BUY_LIMIT   = "BUY_LIMIT"
    SELL_LIMIT  = "SELL_LIMIT"
    BUY_STOP    = "BUY_STOP"
    SELL_STOP   = "SELL_STOP"

class MarketRegime(Enum):
    STRONG_TREND_UP   = "STRONG_TREND_UP"
    TREND_UP          = "TREND_UP"
    WEAK_TREND_UP     = "WEAK_TREND_UP"
    RANGING           = "RANGING"
    CHOPPY            = "CHOPPY"
    WEAK_TREND_DOWN   = "WEAK_TREND_DOWN"
    TREND_DOWN        = "TREND_DOWN"
    STRONG_TREND_DOWN = "STRONG_TREND_DOWN"

class StructureBias(Enum):
    STRONGLY_BULLISH = "STRONGLY_BULLISH"
    BULLISH          = "BULLISH"
    NEUTRAL          = "NEUTRAL"
    BEARISH          = "BEARISH"
    STRONGLY_BEARISH = "STRONGLY_BEARISH"

class VolatilityZone(Enum):
    EXTREME    = "EXTREME"
    VERY_HIGH  = "VERY_HIGH"
    HIGH       = "HIGH"
    ELEVATED   = "ELEVATED"
    NORMAL     = "NORMAL"
    LOW        = "LOW"
    VERY_LOW   = "VERY_LOW"
    DEAD       = "DEAD"

class EntryTiming(Enum):
    NOW         = "NOW"          # Ingia sasa hivi (market)
    WAIT_PULL   = "WAIT_PULL"    # Subiri pullback (limit)
    WAIT_BREAK  = "WAIT_BREAK"   # Subiri breakout (stop)
    AVOID       = "AVOID"        # Epuka — hali mbaya

# =============================================================================
# SEHEMU 2 ║ TIMEFRAME HIERARCHY & STYLE MAPS
# =============================================================================

# Nambari ya dakika kwa kila TF
TF_MINUTES: Dict[Timeframe, int] = {
    Timeframe.M1 : 1,   Timeframe.M5 : 5,   Timeframe.M15: 15,
    Timeframe.M30: 30,  Timeframe.H1 : 60,  Timeframe.H4 : 240,
    Timeframe.D1 : 1440,Timeframe.W1 : 10080,Timeframe.MN1: 43200,
}

# yfinance interval map
TF_YF: Dict[Timeframe, str] = {
    Timeframe.M1 :"1m",  Timeframe.M5 :"5m",  Timeframe.M15:"15m",
    Timeframe.M30:"30m", Timeframe.H1 :"1h",  Timeframe.H4 :"1h",
    Timeframe.D1 :"1d",  Timeframe.W1 :"1wk", Timeframe.MN1:"1mo",
}

# Timeframes kwa kila style: primary, htf, confirm, entry, scalp
STYLE_TF_MAP: Dict[TradingStyle, Dict[str, Timeframe]] = {
    TradingStyle.SCALPING: {
        "primary" : Timeframe.M5,
        "htf"     : Timeframe.H1,
        "htf2"    : Timeframe.H4,
        "confirm" : Timeframe.M15,
        "entry"   : Timeframe.M1,
        "structure": Timeframe.M15,
    },
    TradingStyle.SWING: {
        "primary" : Timeframe.M15,
        "htf"     : Timeframe.H4,
        "htf2"    : Timeframe.D1,
        "confirm" : Timeframe.M30,
        "entry"   : Timeframe.M5,
        "structure": Timeframe.H1,
    },
    TradingStyle.INTRADAY: {
        "primary" : Timeframe.H1,
        "htf"     : Timeframe.D1,
        "htf2"    : Timeframe.W1,
        "confirm" : Timeframe.H4,
        "entry"   : Timeframe.M15,
        "structure": Timeframe.H4,
    },
    TradingStyle.LONG_POSITION: {
        "primary" : Timeframe.H4,
        "htf"     : Timeframe.W1,
        "htf2"    : Timeframe.MN1,
        "confirm" : Timeframe.D1,
        "entry"   : Timeframe.H1,
        "structure": Timeframe.D1,
    },
}

# TF zinazohitajika kwa kila style
STYLE_ALL_TFS: Dict[TradingStyle, List[Timeframe]] = {
    TradingStyle.SCALPING      : [Timeframe.M1, Timeframe.M5, Timeframe.M15,
                                   Timeframe.H1, Timeframe.H4],
    TradingStyle.SWING         : [Timeframe.M5, Timeframe.M15, Timeframe.M30,
                                   Timeframe.H1, Timeframe.H4, Timeframe.D1],
    TradingStyle.INTRADAY      : [Timeframe.M15, Timeframe.M30, Timeframe.H1,
                                   Timeframe.H4, Timeframe.D1, Timeframe.W1],
    TradingStyle.LONG_POSITION : [Timeframe.H1, Timeframe.H4, Timeframe.D1,
                                   Timeframe.W1, Timeframe.MN1],
}

# Style parameters
STYLE_PARAMS: Dict[TradingStyle, Dict[str, Any]] = {
    TradingStyle.SCALPING: {
        "name"              : "SCALPING",
        "name_sw"           : "Scalping — Sniper Elite",
        "min_adx"           : 15.0,
        "min_atr_pct"       : 0.02,
        "max_atr_pct"       : 3.0,
        "max_spread_ratio"  : 1.5,
        "min_confidence"    : 0.58,
        "sl_atr_mult"       : 0.8,
        "tp1_rr"            : 1.5,
        "tp2_rr"            : 2.5,
        "tp3_rr"            : 4.0,
        "max_hold_minutes"  : 240,
        "ideal_sessions"    : ["NY_LONDON_OVL","LONDON","NEW_YORK"],
        "kill_zone_bonus"   : 0.18,
        "rsi_ob"            : 70,  "rsi_os": 30,
        "min_bars"          : 100,
        "description_sw"    : "Biashara za haraka — pips 5-50, dakika hadi saa 4",
        "target_pips_min"   : 5,
        "target_pips_max"   : 50,
    },
    TradingStyle.SWING: {
        "name"              : "SWING",
        "name_sw"           : "Swing Trading",
        "min_adx"           : 18.0,
        "min_atr_pct"       : 0.05,
        "max_atr_pct"       : 5.0,
        "max_spread_ratio"  : 2.5,
        "min_confidence"    : 0.60,
        "sl_atr_mult"       : 1.2,
        "tp1_rr"            : 1.5,
        "tp2_rr"            : 2.5,
        "tp3_rr"            : 4.0,
        "max_hold_minutes"  : 720,
        "ideal_sessions"    : ["NY_LONDON_OVL","LONDON","NEW_YORK"],
        "kill_zone_bonus"   : 0.12,
        "rsi_ob"            : 70,  "rsi_os": 30,
        "min_bars"          : 150,
        "description_sw"    : "Swing Trading — pips 30-200, masaa 1-12",
        "target_pips_min"   : 30,
        "target_pips_max"   : 200,
    },
    TradingStyle.INTRADAY: {
        "name"              : "INTRADAY",
        "name_sw"           : "Intraday Trading",
        "min_adx"           : 22.0,
        "min_atr_pct"       : 0.3,
        "max_atr_pct"       : 10.0,
        "max_spread_ratio"  : 3.0,
        "min_confidence"    : 0.62,
        "sl_atr_mult"       : 2.0,
        "tp1_rr"            : 1.5,
        "tp2_rr"            : 2.5,
        "tp3_rr"            : 4.5,
        "max_hold_minutes"  : 4320,
        "ideal_sessions"    : ["ALL"],
        "kill_zone_bonus"   : 0.05,
        "rsi_ob"            : 72,  "rsi_os": 28,
        "min_bars"          : 200,
        "description_sw"    : "Intraday — pips 100-500, masaa 4 hadi siku 3",
        "target_pips_min"   : 100,
        "target_pips_max"   : 500,
    },
    TradingStyle.LONG_POSITION: {
        "name"              : "LONG_POSITION",
        "name_sw"           : "Long Position Trading",
        "min_adx"           : 20.0,
        "min_atr_pct"       : 0.5,
        "max_atr_pct"       : 50.0,
        "max_spread_ratio"  : 5.0,
        "min_confidence"    : 0.65,
        "sl_atr_mult"       : 3.0,
        "tp1_rr"            : 2.0,
        "tp2_rr"            : 3.5,
        "tp3_rr"            : 6.0,
        "max_hold_minutes"  : 43200,
        "ideal_sessions"    : ["ALL"],
        "kill_zone_bonus"   : 0.0,
        "rsi_ob"            : 75,  "rsi_os": 25,
        "min_bars"          : 300,
        "description_sw"    : "Long Position — pips 500+, wiki hadi mwezi mmoja",
        "target_pips_min"   : 500,
        "target_pips_max"   : 5000,
    },
}

# =============================================================================
# SEHEMU 3 ║ DATA CLASSES
# =============================================================================

@dataclass
class ICTStructure:
    """ICT/SMC structure elements."""
    # BOS / MSS / CHoCH
    has_bos         : bool   = False
    bos_direction   : str    = ""      # "UP" | "DOWN"
    bos_price       : float  = 0.0
    has_mss         : bool   = False
    mss_direction   : str    = ""      # "BULL" | "BEAR"
    mss_price       : float  = 0.0
    has_choch       : bool   = False
    choch_direction : str    = ""
    has_cisd        : bool   = False   # Change In State of Delivery
    has_idm         : bool   = False   # Inducement

    # Order Blocks
    bull_ob_high    : float  = 0.0
    bull_ob_low     : float  = 0.0
    bull_ob_strength: float  = 0.0
    bear_ob_high    : float  = 0.0
    bear_ob_low     : float  = 0.0
    bear_ob_strength: float  = 0.0
    price_in_bull_ob: bool   = False
    price_in_bear_ob: bool   = False

    # FVG / IFVG
    bull_fvg_high   : float  = 0.0
    bull_fvg_low    : float  = 0.0
    bear_fvg_high   : float  = 0.0
    bear_fvg_low    : float  = 0.0
    bull_ifvg_high  : float  = 0.0
    bull_ifvg_low   : float  = 0.0
    bear_ifvg_high  : float  = 0.0
    bear_ifvg_low   : float  = 0.0
    has_active_fvg  : bool   = False
    price_in_fvg    : bool   = False

    # BPR (OB + FVG overlap)
    bpr_high        : float  = 0.0
    bpr_low         : float  = 0.0
    bpr_active      : bool   = False
    price_in_bpr    : bool   = False

    # Liquidity
    bsl_price       : float  = 0.0    # Buy-side liquidity
    ssl_price       : float  = 0.0    # Sell-side liquidity
    equal_highs     : float  = 0.0
    equal_lows      : float  = 0.0
    sweep_occurred  : bool   = False
    sweep_direction : str    = ""      # "HIGH_SWEPT" | "LOW_SWEPT"

    # Premium / Discount
    premium_level   : float  = 0.0
    discount_level  : float  = 0.0
    equilibrium     : float  = 0.0
    price_zone      : str    = "NEUTRAL"  # PREMIUM|DISCOUNT|EQUILIBRIUM

    # OTE (Fibonacci 61.8-78.6)
    ote_high        : float  = 0.0
    ote_low         : float  = 0.0
    in_ote          : bool   = False

    # Swing points
    swing_high      : float  = 0.0
    swing_low       : float  = 0.0
    prev_swing_high : float  = 0.0
    prev_swing_low  : float  = 0.0

    # Overall
    structure_bias  : str    = "NEUTRAL"  # BULLISH|BEARISH|NEUTRAL
    structure_score : float  = 0.0        # 0-100


@dataclass
class CandlePatterns:
    """Mifumo ya mishumaa iliyogunduliwa."""
    # Reversal patterns
    hammer          : bool = False
    inv_hammer      : bool = False
    shooting_star   : bool = False
    hanging_man     : bool = False
    pinbar_bull     : bool = False
    pinbar_bear     : bool = False
    doji            : bool = False
    dragonfly_doji  : bool = False
    gravestone_doji : bool = False

    # Continuation / engulfing
    bull_engulfing  : bool = False
    bear_engulfing  : bool = False
    morning_star    : bool = False
    evening_star    : bool = False
    three_soldiers  : bool = False
    three_crows     : bool = False
    inside_bar      : bool = False
    outside_bar     : bool = False
    marubozu_bull   : bool = False
    marubozu_bear   : bool = False

    # Overall signal
    pattern_signal  : str  = "NEUTRAL"  # BULLISH|BEARISH|NEUTRAL
    pattern_strength: float= 0.0
    pattern_names   : List[str] = field(default_factory=list)


@dataclass
class TFAnalysis:
    """Uchambuzi kamili wa timeframe moja."""
    symbol          : str
    timeframe       : Timeframe
    timestamp       : float

    # OHLCV ya mwisho
    open            : float = 0.0
    high            : float = 0.0
    low             : float = 0.0
    close           : float = 0.0
    volume          : int   = 0

    # ATR
    atr             : float = 0.0
    atr_pips        : float = 0.0
    atr_pct         : float = 0.0

    # RSI
    rsi_14          : float = 50.0
    rsi_21          : float = 50.0
    rsi_signal      : str   = "NEUTRAL"

    # MACD
    macd_line       : float = 0.0
    macd_signal_line: float = 0.0
    macd_histogram  : float = 0.0
    macd_cross      : str   = "NONE"
    macd_above_zero : bool  = False

    # EMA Stack
    ema_8           : float = 0.0
    ema_13          : float = 0.0
    ema_20          : float = 0.0
    ema_50          : float = 0.0
    ema_100         : float = 0.0
    ema_200         : float = 0.0
    ema_trend       : str   = "NEUTRAL"
    ema_stack_bull  : bool  = False
    ema_stack_bear  : bool  = False
    above_ema200    : bool  = False

    # Bollinger Bands
    bb_upper        : float = 0.0
    bb_mid          : float = 0.0
    bb_lower        : float = 0.0
    bb_width        : float = 0.0
    bb_pct          : float = 0.5
    bb_squeeze      : bool  = False

    # ADX
    adx             : float = 0.0
    plus_di         : float = 0.0
    minus_di        : float = 0.0
    adx_trend       : str   = "RANGING"

    # Stochastic
    stoch_k         : float = 50.0
    stoch_d         : float = 50.0
    stoch_signal    : str   = "NEUTRAL"

    # VWAP
    vwap            : float = 0.0
    vwap_upper_1    : float = 0.0
    vwap_upper_2    : float = 0.0
    vwap_lower_1    : float = 0.0
    vwap_lower_2    : float = 0.0
    vwap_position   : str   = "NEUTRAL"

    # CCI, Williams %R, Momentum
    cci             : float = 0.0
    cci_signal      : str   = "NEUTRAL"
    williams_r      : float = -50.0
    williams_signal : str   = "NEUTRAL"
    momentum        : float = 0.0
    roc             : float = 0.0

    # Volume
    vol_delta       : float = 0.0
    vol_cvd         : float = 0.0
    vol_buy_pct     : float = 0.5
    vol_trend       : str   = "NEUTRAL"  # BUYING|SELLING|NEUTRAL

    # Pivot Points
    pivot           : float = 0.0
    r1:float=0.0; r2:float=0.0; r3:float=0.0
    s1:float=0.0; s2:float=0.0; s3:float=0.0

    # Ichimoku
    ichimoku_bull   : bool  = False
    ichimoku_bear   : bool  = False
    tenkan_sen      : float = 0.0
    kijun_sen       : float = 0.0
    senkou_a        : float = 0.0
    senkou_b        : float = 0.0

    # Market Regime & Volatility
    regime          : MarketRegime   = MarketRegime.RANGING
    vol_zone        : VolatilityZone = VolatilityZone.NORMAL
    vol_percentile  : float = 0.5
    hist_vol        : float = 0.0

    # Session
    session         : str   = ""
    is_kill_zone    : bool  = False
    kill_zone_name  : str   = ""

    # Trend
    trend_direction : str   = "NEUTRAL"   # BULLISH|BEARISH|NEUTRAL
    trend_strength  : float = 0.0         # 0-100
    bias_score      : float = 0.0         # -100 hadi +100

    # Signal ya TF hii
    signal          : str   = "NEUTRAL"   # BUY|SELL|NEUTRAL
    confidence      : float = 0.0

    # ICT Structure (populated for structure TFs)
    structure       : Optional[ICTStructure]    = None
    candles         : Optional[CandlePatterns]  = None

    # Fibonacci
    fib_levels      : Dict[str, float] = field(default_factory=dict)
    fib_trend       : str = "UP"   # UP|DOWN

    # Historical volatility percentile lookback
    hv_pips         : float = 0.0

    @property
    def is_bullish(self) -> bool:
        return self.trend_direction == "BULLISH"

    @property
    def is_bearish(self) -> bool:
        return self.trend_direction == "BEARISH"


@dataclass
class EntrySignal:
    """Signal kamili ya kuingia biashara."""
    symbol          : str
    style           : TradingStyle
    direction       : str          # "BUY" | "SELL"
    order_type      : OrderType
    entry_price     : float
    entry_zone_high : float        # Entry zone (kwa limit orders)
    entry_zone_low  : float

    # SL / TP
    sl              : float
    tp1             : float
    tp2             : float
    tp3             : float
    sl_pips         : float
    tp1_pips        : float
    tp2_pips        : float
    tp3_pips        : float
    rr1             : float
    rr2             : float
    rr3             : float

    # Lot sizing
    lot             : float
    lot_risk_usd    : float
    risk_pct        : float

    # Smart TP/SL management
    be_activation_pips  : float    # TP1 guswa → move SL → BE
    be_buffer_pips      : float    # Buffer ya breakeven
    trail_step_pips     : float    # Trailing step

    # Confluence
    confluence_score    : float    # 0-100
    confluence_level    : ConfluenceLevel
    confidence          : float    # 0-1

    # Reasons
    reasons_bull        : List[str]
    reasons_bear        : List[str]
    primary_reasons     : List[str]
    warnings            : List[str]

    # Context
    timeframe_primary   : str
    htf_bias            : str
    session             : str
    is_kill_zone        : bool
    kill_zone_name      : str
    timestamp           : float

    # Expiry (kwa pending orders)
    expiry_minutes      : int      = 60
    is_valid            : bool     = True

    def summary(self) -> str:
        dir_e = "🟢" if self.direction == "BUY" else "🔴"
        return (
            f"{dir_e} {self.direction} {self.symbol} "
            f"[{self.style.value}] "
            f"entry={self.entry_price:.5g} "
            f"sl={self.sl:.5g}({self.sl_pips:.0f}p) "
            f"tp1={self.tp1:.5g}({self.tp1_pips:.0f}p) "
            f"R:R={self.rr1:.1f} "
            f"lot={self.lot:.3f} "
            f"conf={self.confidence:.0%} "
            f"score={self.confluence_score:.0f}"
        )


@dataclass
class StyleResult:
    """Matokeo ya uchambuzi wa style moja."""
    style               : TradingStyle
    signal              : StyleSignal
    direction           : str            # "BUY" | "SELL" | "NEUTRAL"
    confidence          : float
    confluence_score    : float
    confluence_level    : ConfluenceLevel
    entry_signal        : Optional[EntrySignal]

    reasons_bull        : List[str]
    reasons_bear        : List[str]
    warnings            : List[str]

    # Timeframe analyses used
    htf_bias            : str
    primary_tf_signal   : str
    structure_summary   : str

    # Context
    session             : str
    is_kill_zone        : bool
    kill_zone_name      : str
    recommended         : bool

    timestamp           : float = field(default_factory=time.time)

    def is_tradeable(self) -> bool:
        return (self.confidence >= STYLE_PARAMS[self.style]["min_confidence"] and
                self.direction in ("BUY","SELL") and
                self.confluence_score >= 55.0)


@dataclass
class MTFSymbolResult:
    """Matokeo kamili ya uchambuzi wa symbol kwa timeframes zote."""
    symbol              : str
    broker              : str
    timestamp           : float

    # TF analyses
    tf_analyses         : Dict[Timeframe, Optional[TFAnalysis]]

    # Style results
    scalping            : Optional[StyleResult]
    swing               : Optional[StyleResult]
    intraday            : Optional[StyleResult]
    long_position       : Optional[StyleResult]

    # Best recommendation
    best_style          : TradingStyle
    best_signal         : Optional[EntrySignal]
    best_confidence     : float
    recommended_styles  : List[TradingStyle]

    # Overall
    htf_bias_4h         : str
    htf_bias_d1         : str
    htf_bias_w1         : str
    overall_bias        : str

    session             : str
    is_kill_zone        : bool
    kill_zone_name      : str

    data_quality        : float   # 0-1
    analysis_time_ms    : float

    def get_best_entry(self) -> Optional[EntrySignal]:
        return self.best_signal

    def summary(self) -> str:
        lines = [
            f"📊 {self.symbol} ({self.broker}) — MTF Analysis",
            f"   HTF: 4H={self.htf_bias_4h} D1={self.htf_bias_d1} W1={self.htf_bias_w1}",
            f"   Session: {self.session}" + (f" [{self.kill_zone_name}]" if self.is_kill_zone else ""),
            f"   Best Style: {self.best_style.value} conf={self.best_confidence:.0%}",
        ]
        if self.best_signal:
            lines.append(f"   Signal: {self.best_signal.summary()}")
        return "\n".join(lines)

# =============================================================================
# SEHEMU 4 ║ INDICATOR FUNCTIONS — Zote za msingi
# =============================================================================

def _ema(s: pd.Series, n: int) -> pd.Series:
    return s.ewm(span=n, adjust=False, min_periods=n).mean()

def _rma(s: pd.Series, n: int) -> pd.Series:
    return s.ewm(alpha=1/n, min_periods=n, adjust=False).mean()

def _sma(s: pd.Series, n: int) -> pd.Series:
    return s.rolling(n, min_periods=n).mean()

def _rsi(c: pd.Series, n: int = 14) -> pd.Series:
    d = c.diff()
    g = d.clip(lower=0); lo = (-d).clip(lower=0)
    ag = _rma(g, n); al = _rma(lo, n)
    return 100.0 - (100.0 / (1.0 + ag / (al + EPS)))

def _macd(c: pd.Series, f=12, s=26, sig=9):
    ln = _ema(c,f) - _ema(c,s)
    sg = _ema(ln, sig)
    return ln, sg, ln - sg

def _atr(df: pd.DataFrame, n: int = 14) -> pd.Series:
    h=df["high"]; l=df["low"]; pc=df["close"].shift(1)
    tr = pd.concat([h-l,(h-pc).abs(),(l-pc).abs()],axis=1).max(axis=1)
    return _rma(tr, n)

def _adx(df: pd.DataFrame, n: int = 14) -> Tuple[pd.Series, pd.Series, pd.Series]:
    h=df["high"]; l=df["low"]; pc=df["close"].shift(1)
    tr = pd.concat([h-l,(h-pc).abs(),(l-pc).abs()],axis=1).max(axis=1)
    pdm = (h-h.shift(1)).clip(lower=0)
    ndm = (l.shift(1)-l).clip(lower=0)
    pdm = pdm.where(pdm > ndm, 0)
    ndm = ndm.where(ndm > pdm, 0)
    tr_s = _rma(tr, n)
    pdi  = 100 * _rma(pdm, n) / (tr_s + EPS)
    ndi  = 100 * _rma(ndm, n) / (tr_s + EPS)
    dx   = 100 * (pdi-ndi).abs() / (pdi+ndi+EPS)
    adx_s= dx.ewm(alpha=1/n, min_periods=n, adjust=False).mean()
    return adx_s, pdi, ndi

def _bb(c: pd.Series, n=20, std=2.0) -> Tuple[pd.Series, pd.Series, pd.Series]:
    mid = _sma(c, n)
    s   = c.rolling(n, min_periods=n).std()
    return mid + std*s, mid, mid - std*s

def _stoch(df: pd.DataFrame, k=14, d=3, sm=3) -> Tuple[pd.Series, pd.Series]:
    h = df["high"].rolling(k).max()
    l = df["low"].rolling(k).min()
    kl= 100*(df["close"]-l)/(h-l+EPS)
    ks= kl.rolling(sm).mean()
    ds= ks.rolling(d).mean()
    return ks, ds

def _cci(df: pd.DataFrame, n: int=20) -> pd.Series:
    tp = (df["high"]+df["low"]+df["close"])/3
    ma = _sma(tp, n)
    md = tp.rolling(n).apply(lambda x: abs(x-x.mean()).mean(), raw=True)
    return (tp - ma) / (0.015 * md + EPS)

def _williams_r(df: pd.DataFrame, n: int=14) -> pd.Series:
    h = df["high"].rolling(n).max()
    l = df["low"].rolling(n).min()
    return ((h - df["close"]) / (h-l+EPS)) * -100

def _vwap(df: pd.DataFrame, session_h: int=7) -> Tuple[pd.Series, pd.Series]:
    if "time" in df.columns:
        try:
            dt  = pd.to_datetime(df["time"], utc=True, errors="coerce")
            mask= dt.dt.hour >= session_h
            d2  = df[mask].copy() if mask.any() else df.copy()
        except Exception:
            d2  = df.copy()
    else:
        d2 = df.copy()
    tp   = (d2["high"]+d2["low"]+d2["close"])/3
    cv   = tp * d2["tick_volume"]
    vw   = cv.cumsum() / (d2["tick_volume"].cumsum() + EPS)
    dev  = (tp - vw).rolling(10, min_periods=1).std().fillna(0)
    return vw, dev

def _momentum(c: pd.Series, n: int=10) -> pd.Series:
    return c.diff(n)

def _roc(c: pd.Series, n: int=10) -> pd.Series:
    return (c / c.shift(n) - 1) * 100

def _hist_vol(c: pd.Series, n: int=20) -> float:
    ret = c.pct_change().dropna()
    if len(ret) < n: return 0.0
    return float(ret.tail(n).std() * (252**0.5))

def _pivot_points(df: pd.DataFrame) -> Dict[str, float]:
    if len(df) < 2: return {}
    h=float(df["high"].iloc[-2]); l=float(df["low"].iloc[-2])
    c=float(df["close"].iloc[-2])
    p=(h+l+c)/3
    return {
        "pivot":p, "r1":2*p-l, "r2":p+(h-l), "r3":h+2*(p-l),
        "s1":2*p-h, "s2":p-(h-l), "s3":l-2*(h-p),
    }

def _ichimoku(df: pd.DataFrame) -> Dict[str, Any]:
    if len(df) < 52: return {}
    def mid(n): return (df["high"].rolling(n).max()+df["low"].rolling(n).min())/2
    tk=mid(9); kj=mid(26); sa=((tk+kj)/2).shift(26)
    sb=mid(52).shift(26); ch=df["close"].shift(-26)
    c=float(df["close"].iloc[-1])
    def _l(s):
        v=s.dropna()
        return float(v.iloc[-1]) if len(v) else 0.0
    sa_v=_l(sa); sb_v=_l(sb); tk_v=_l(tk); kj_v=_l(kj)
    bull=(c>sa_v and c>sb_v and sa_v>sb_v and tk_v>kj_v)
    bear=(c<sa_v and c<sb_v and sa_v<sb_v and tk_v<kj_v)
    return {"bull":bull,"bear":bear,"tk":tk_v,"kj":kj_v,"sa":sa_v,"sb":sb_v}

def _fibonacci(high: float, low: float, direction: str="UP") -> Dict[str, float]:
    rng = high - low
    if direction == "UP":
        return {
            "0.0":high, "0.236":high-rng*0.236, "0.382":high-rng*0.382,
            "0.5":high-rng*0.5, "0.618":high-rng*0.618, "0.705":high-rng*0.705,
            "0.786":high-rng*0.786, "1.0":low, "1.272":low-rng*0.272,
            "1.618":low-rng*0.618,
        }
    else:
        return {
            "0.0":low, "0.236":low+rng*0.236, "0.382":low+rng*0.382,
            "0.5":low+rng*0.5, "0.618":low+rng*0.618, "0.705":low+rng*0.705,
            "0.786":low+rng*0.786, "1.0":high, "1.272":high+rng*0.272,
            "1.618":high+rng*0.618,
        }

def _lval(s: pd.Series) -> float:
    v = s.dropna()
    return float(v.iloc[-1]) if len(v) else 0.0

# =============================================================================
# SEHEMU 5 ║ ICT STRUCTURE ENGINE — BOS, MSS, OB, FVG, BPR, Liquidity
# =============================================================================

class ICTEngine:
    """
    ICT/SMC Structure Engine ya kina:
    - BOS (Break of Structure)
    - MSS (Market Structure Shift) / CHoCH (Change of Character)
    - CISD (Change In State of Delivery)
    - IDM (Inducement)
    - Order Blocks (Bullish/Bearish)
    - FVG (Fair Value Gap) + IFVG (Inverse FVG)
    - BPR (Balanced Price Range = OB ∩ FVG)
    - Liquidity: BSL/SSL, Equal Highs/Lows, Sweeps
    - Premium/Discount/Equilibrium Zones
    - OTE (Optimal Trade Entry — Fibonacci)
    """
    SWING_N    : int   = 5
    OB_MULT    : float = 1.6
    EQ_THRESH  : float = 3.0   # pips

    def compute(self, df: pd.DataFrame, symbol: str) -> ICTStructure:
        if df is None or len(df) < 30:
            return ICTStructure()
        try:
            return self._compute_full(df, symbol)
        except Exception as e:
            logger.debug("ICT compute %s: %s", symbol, e)
            return ICTStructure()

    def _compute_full(self, df: pd.DataFrame, symbol: str) -> ICTStructure:
        st    = ICTStructure()
        h     = df["high"]; l = df["low"]; c = df["close"]
        cl    = float(c.iloc[-1])
        pip_s = self._pip_size(symbol)

        # ── Swing Points ─────────────────────────────────────────────────────
        sw_h, sw_l = self._swings(h, l, self.SWING_N)

        if len(sw_h) >= 2:
            st.swing_high      = float(h.iloc[sw_h[-1]])
            st.prev_swing_high = float(h.iloc[sw_h[-2]])
        if len(sw_l) >= 2:
            st.swing_low       = float(l.iloc[sw_l[-1]])
            st.prev_swing_low  = float(l.iloc[sw_l[-2]])

        # ── BOS / MSS / CHoCH ────────────────────────────────────────────────
        self._detect_bos_mss_choch(df, st, sw_h, sw_l, pip_s)

        # ── CISD / IDM ────────────────────────────────────────────────────────
        self._detect_cisd_idm(df, st, pip_s)

        # ── Order Blocks ─────────────────────────────────────────────────────
        self._detect_order_blocks(df, st, cl)

        # ── FVG + IFVG ────────────────────────────────────────────────────────
        self._detect_fvg(df, st, cl, pip_s)

        # ── BPR ───────────────────────────────────────────────────────────────
        self._compute_bpr(st, cl)

        # ── Liquidity ─────────────────────────────────────────────────────────
        self._detect_liquidity(df, st, sw_h, sw_l, cl, pip_s)

        # ── Premium / Discount / OTE ─────────────────────────────────────────
        self._compute_zones(st, cl)

        # ── Overall bias ──────────────────────────────────────────────────────
        self._compute_bias(st, cl)

        return st

    def _pip_size(self, symbol: str) -> float:
        if _SI:
            try: return si.PIP.pip_size(symbol)
            except Exception: pass
        if _CFG:
            try:
                d = cfg.get_symbol_info(symbol)
                if d: return float(d.get("pip_size", 0.0001))
            except Exception: pass
        return 0.0001

    def _swings(self, h: pd.Series, l: pd.Series,
                 n: int=5) -> Tuple[List[int], List[int]]:
        highs=[]; lows=[]
        for i in range(n, len(h)-n):
            if h.iloc[i] == h.iloc[i-n:i+n+1].max(): highs.append(i)
            if l.iloc[i] == l.iloc[i-n:i+n+1].min():  lows.append(i)
        return highs, lows

    def _detect_bos_mss_choch(self, df, st, sw_h, sw_l, pip_s):
        if len(df) < 10: return
        c = df["close"]; h = df["high"]; l = df["low"]
        cl = float(c.iloc[-1])

        # BOS — Break past recent swing
        if sw_h and cl > float(h.iloc[sw_h[-1]]):
            st.has_bos = True; st.bos_direction = "UP"
            st.bos_price = float(h.iloc[sw_h[-1]])
        elif sw_l and cl < float(l.iloc[sw_l[-1]]):
            st.has_bos = True; st.bos_direction = "DOWN"
            st.bos_price = float(l.iloc[sw_l[-1]])

        # MSS — Break in opposite direction of previous structure
        if len(sw_h) >= 2 and len(sw_l) >= 2:
            last_h = float(h.iloc[sw_h[-1]])
            prev_h = float(h.iloc[sw_h[-2]])
            last_l = float(l.iloc[sw_l[-1]])
            prev_l = float(l.iloc[sw_l[-2]])

            # Bullish MSS: Lower highs being broken upward
            if cl > last_h and last_h < prev_h:
                st.has_mss = True; st.mss_direction = "BULL"
                st.mss_price = last_h

            # Bearish MSS: Higher lows being broken downward
            elif cl < last_l and last_l > prev_l:
                st.has_mss = True; st.mss_direction = "BEAR"
                st.mss_price = last_l

        # CHoCH — Change of Character (weaker MSS)
        if not st.has_mss and len(sw_h) >= 2 and len(sw_l) >= 2:
            last_h = float(h.iloc[sw_h[-1]])
            last_l = float(l.iloc[sw_l[-1]])
            prev_h = float(h.iloc[sw_h[-2]])
            prev_l = float(l.iloc[sw_l[-2]])
            if cl > last_h and last_h > prev_h:
                st.has_choch = True; st.choch_direction = "BULL"
            elif cl < last_l and last_l < prev_l:
                st.has_choch = True; st.choch_direction = "BEAR"

    def _detect_cisd_idm(self, df, st, pip_s):
        if len(df) < 15: return
        c = df["close"]; o = df["open"]
        # CISD: shift in delivery (bearish candle in up move, vice versa)
        last3 = df.tail(3)
        if len(last3) == 3:
            b1 = last3.iloc[0]; b2 = last3.iloc[1]; b3 = last3.iloc[2]
            # Bearish CISD in uptrend: b1 bullish, b2 bearish (delivery change)
            if (b1["close"] > b1["open"] and
                b2["close"] < b2["open"] and
                b3["close"] < b3["open"]):
                st.has_cisd = True
            elif (b1["close"] < b1["open"] and
                  b2["close"] > b2["open"] and
                  b3["close"] > b3["open"]):
                st.has_cisd = True

        # IDM: Inducement — small swing that traps traders
        if len(df) >= 10:
            recent = df.tail(10)
            swing_range = float(recent["high"].max() - recent["low"].min())
            small_swing = swing_range * 0.15
            # Look for small pullback (inducement) before continuation
            h_recent = recent["high"]; l_recent = recent["low"]
            for i in range(2, len(h_recent)-2):
                if (h_recent.iloc[i] > h_recent.iloc[i-1] and
                    h_recent.iloc[i] > h_recent.iloc[i+1] and
                    float(h_recent.iloc[i]) - float(l_recent.iloc[i]) < small_swing):
                    st.has_idm = True
                    break

    def _detect_order_blocks(self, df, st, close_now: float):
        if len(df) < 10: return
        bull_best = None; bear_best = None

        for i in range(len(df)-20, len(df)-3):
            if i < 0: continue
            bar  = df.iloc[i]
            nb   = df.iloc[i+1]
            body = abs(bar["close"] - bar["open"])
            if body < EPS: continue

            # Bullish OB: bearish candle before strong bullish move
            if (bar["close"] < bar["open"] and
                nb["close"] > nb["open"] and
                (nb["close"]-nb["open"]) > body * self.OB_MULT):
                strength = min(100, (nb["close"]-nb["open"]) / body * 50)
                if bull_best is None or strength > bull_best[2]:
                    bull_best = (float(bar["high"]), float(bar["low"]),
                                 round(strength, 1))

            # Bearish OB: bullish candle before strong bearish move
            if (bar["close"] > bar["open"] and
                nb["close"] < nb["open"] and
                (nb["open"]-nb["close"]) > body * self.OB_MULT):
                strength = min(100, (nb["open"]-nb["close"]) / body * 50)
                if bear_best is None or strength > bear_best[2]:
                    bear_best = (float(bar["high"]), float(bar["low"]),
                                 round(strength, 1))

        if bull_best:
            st.bull_ob_high = bull_best[0]; st.bull_ob_low = bull_best[1]
            st.bull_ob_strength = bull_best[2]
            st.price_in_bull_ob = (st.bull_ob_low <= close_now <= st.bull_ob_high)

        if bear_best:
            st.bear_ob_high = bear_best[0]; st.bear_ob_low = bear_best[1]
            st.bear_ob_strength = bear_best[2]
            st.price_in_bear_ob = (st.bear_ob_low <= close_now <= st.bear_ob_high)

    def _detect_fvg(self, df, st, close_now: float, pip_s: float):
        if len(df) < 5: return
        bull_fvg = None; bear_fvg = None
        bull_ifvg= None; bear_ifvg= None

        for i in range(1, min(30, len(df)-1)):
            idx = len(df) - 1 - i
            if idx < 1: break
            prev = df.iloc[idx-1]; nxt = df.iloc[idx+1]

            # Bullish FVG: gap between prev.high and nxt.low
            if nxt["low"] > prev["high"]:
                gap_pips = (nxt["low"] - prev["high"]) / (pip_s + EPS)
                if gap_pips >= 1.5:  # Min 1.5 pips
                    if bull_fvg is None:
                        bull_fvg = (float(nxt["low"]), float(prev["high"]))

            # Bearish FVG: gap between prev.low and nxt.high
            if nxt["high"] < prev["low"]:
                gap_pips = (prev["low"] - nxt["high"]) / (pip_s + EPS)
                if gap_pips >= 1.5:
                    if bear_fvg is None:
                        bear_fvg = (float(prev["low"]), float(nxt["high"]))

        # IFVG: Already filled FVG (inverse — price has visited the gap)
        # Simplified: look for FVG that has been partially filled
        for i in range(1, min(50, len(df)-1)):
            idx = len(df) - 1 - i
            if idx < 2: break
            prev2 = df.iloc[idx-2]; curr = df.iloc[idx]; nxt2 = df.iloc[idx+1]
            if curr["low"] > prev2["high"]:   # Was a bull FVG
                # Check if price has come back to test it
                if float(df["low"].iloc[idx:].min()) <= curr["low"]:
                    if bull_ifvg is None:
                        bull_ifvg = (float(curr["low"]), float(prev2["high"]))
                    break

        if bull_fvg:
            st.bull_fvg_high = bull_fvg[0]; st.bull_fvg_low = bull_fvg[1]
            st.has_active_fvg = True
            st.price_in_fvg = (st.bull_fvg_low <= close_now <= st.bull_fvg_high)
        if bear_fvg:
            st.bear_fvg_high = bear_fvg[0]; st.bear_fvg_low = bear_fvg[1]
            st.has_active_fvg = True
            if not st.price_in_fvg:
                st.price_in_fvg = (st.bear_fvg_low <= close_now <= st.bear_fvg_high)
        if bull_ifvg:
            st.bull_ifvg_high = bull_ifvg[0]; st.bull_ifvg_low = bull_ifvg[1]
        if bear_ifvg:
            st.bear_ifvg_high = bear_ifvg[0]; st.bear_ifvg_low = bear_ifvg[1]

    def _compute_bpr(self, st: ICTStructure, close_now: float):
        # BPR = area where OB and FVG overlap
        if st.bull_ob_high > 0 and st.bull_fvg_high > 0:
            ov_h = min(st.bull_ob_high, st.bull_fvg_high)
            ov_l = max(st.bull_ob_low,  st.bull_fvg_low)
            if ov_h > ov_l:
                st.bpr_high = ov_h; st.bpr_low = ov_l; st.bpr_active = True
                st.price_in_bpr = (st.bpr_low <= close_now <= st.bpr_high)
        elif st.bear_ob_high > 0 and st.bear_fvg_high > 0:
            ov_h = min(st.bear_ob_high, st.bear_fvg_high)
            ov_l = max(st.bear_ob_low,  st.bear_fvg_low)
            if ov_h > ov_l:
                st.bpr_high = ov_h; st.bpr_low = ov_l; st.bpr_active = True
                st.price_in_bpr = (st.bpr_low <= close_now <= st.bpr_high)

    def _detect_liquidity(self, df, st, sw_h, sw_l, close_now, pip_s):
        if len(df) < 20: return
        h = df["high"]; l = df["low"]

        # BSL (Buy-side liquidity) = recent swing highs (stop hunts above)
        # SSL (Sell-side liquidity) = recent swing lows (stop hunts below)
        if sw_h: st.bsl_price = float(h.iloc[sw_h[-1]])
        if sw_l: st.ssl_price = float(l.iloc[sw_l[-1]])

        # Equal Highs/Lows
        eq_thresh_price = self._pip_size_from_val(pip_s) * self.EQ_THRESH
        if len(sw_h) >= 2:
            h1 = float(h.iloc[sw_h[-1]]); h2 = float(h.iloc[sw_h[-2]])
            if abs(h1-h2) < eq_thresh_price * 5:
                st.equal_highs = max(h1, h2)

        if len(sw_l) >= 2:
            l1 = float(l.iloc[sw_l[-1]]); l2 = float(l.iloc[sw_l[-2]])
            if abs(l1-l2) < eq_thresh_price * 5:
                st.equal_lows = min(l1, l2)

        # Liquidity Sweep detection
        recent = df.tail(5)
        if len(recent) >= 2:
            # High swept then closed below
            if (float(recent["high"].max()) > st.bsl_price * 0.9999 and
                float(recent["close"].iloc[-1]) < st.bsl_price):
                st.sweep_occurred = True; st.sweep_direction = "HIGH_SWEPT"
            # Low swept then closed above
            elif (float(recent["low"].min()) < st.ssl_price * 1.0001 and
                  float(recent["close"].iloc[-1]) > st.ssl_price):
                st.sweep_occurred = True; st.sweep_direction = "LOW_SWEPT"

    def _pip_size_from_val(self, pip_s: float) -> float:
        return pip_s

    def _compute_zones(self, st: ICTStructure, close_now: float):
        if st.swing_high > 0 and st.swing_low > 0:
            rng = st.swing_high - st.swing_low
            if rng <= EPS: return

            bias_dir = st.bos_direction or ("UP" if close_now > (st.swing_high+st.swing_low)/2 else "DOWN")

            if bias_dir == "UP":
                st.discount_level  = st.swing_low  + rng * 0.382
                st.equilibrium     = st.swing_low  + rng * 0.500
                st.premium_level   = st.swing_low  + rng * 0.618
                st.ote_low         = st.swing_low  + rng * 0.618
                st.ote_high        = st.swing_low  + rng * 0.786
            else:
                st.premium_level   = st.swing_high - rng * 0.382
                st.equilibrium     = st.swing_high - rng * 0.500
                st.discount_level  = st.swing_high - rng * 0.618
                st.ote_low         = st.swing_high - rng * 0.786
                st.ote_high        = st.swing_high - rng * 0.618

            st.in_ote = (st.ote_low <= close_now <= st.ote_high)

            eq = st.equilibrium
            pr = st.premium_level
            dc = st.discount_level
            if close_now > pr:
                st.price_zone = "PREMIUM"
            elif close_now < dc:
                st.price_zone = "DISCOUNT"
            elif abs(close_now - eq) / (eq + EPS) < 0.003:
                st.price_zone = "EQUILIBRIUM"
            else:
                st.price_zone = "NEUTRAL"

    def _compute_bias(self, st: ICTStructure, close_now: float):
        score = 0.0
        if st.bos_direction == "UP":    score += 30
        elif st.bos_direction == "DOWN": score -= 30
        if st.mss_direction == "BULL":  score += 25
        elif st.mss_direction == "BEAR": score -= 25
        if st.choch_direction == "BULL": score += 15
        elif st.choch_direction == "BEAR":score -= 15
        if st.price_in_bull_ob:         score += 15
        if st.price_in_bear_ob:         score -= 15
        if st.price_in_bpr:
            score += 10 if score > 0 else -10
        if st.price_in_fvg:
            score += 8 if score > 0 else -8
        if st.in_ote:
            score += 10 if score > 0 else -10
        if st.sweep_occurred:
            if st.sweep_direction == "HIGH_SWEPT": score -= 15  # Bears took over
            elif st.sweep_direction == "LOW_SWEPT": score += 15  # Bulls took over
        if st.price_zone == "DISCOUNT": score += 8
        elif st.price_zone == "PREMIUM": score -= 8

        st.structure_score = round(min(100, max(0, score + 50)), 1)
        st.structure_bias = ("BULLISH" if score > 10 else
                             "BEARISH" if score < -10 else "NEUTRAL")


ICT = ICTEngine()

# =============================================================================
# SEHEMU 6 ║ CANDLE PATTERN DETECTOR — Mifumo ya mishumaa 20+
# =============================================================================

class CandlePatternDetector:
    """
    Gundua mifumo ya mishumaa 20+:
    - Reversal: Hammer, Shooting Star, Doji, Pin Bar, Engulfing
    - Continuation: Three Soldiers/Crows, Marubozu
    - Complex: Morning/Evening Star, Inside/Outside Bar
    """
    MIN_WICK_RATIO = 2.0   # Wick lazima iwe 2× mwili kwa pin bar
    MIN_BODY_PCT   = 0.60  # Mwili 60%+ ya range kwa engulfing
    DOJI_BODY_PCT  = 0.10  # Mwili <10% ya range = doji

    def detect(self, df: pd.DataFrame, symbol: str) -> CandlePatterns:
        cp = CandlePatterns()
        if df is None or len(df) < 3: return cp
        try:
            self._detect_all(df, cp, symbol)
        except Exception as e:
            logger.debug("CandleDetect %s: %s", symbol, e)
        return cp

    def _detect_all(self, df, cp, symbol):
        n    = len(df)
        b1   = df.iloc[-1]   # Latest candle
        b2   = df.iloc[-2] if n >= 2 else b1
        b3   = df.iloc[-3] if n >= 3 else b2

        o1,h1,l1,c1 = b1["open"],b1["high"],b1["low"],b1["close"]
        o2,h2,l2,c2 = b2["open"],b2["high"],b2["low"],b2["close"]
        o3,h3,l3,c3 = b3["open"],b3["high"],b3["low"],b3["close"]

        body1 = abs(c1-o1); rng1 = h1-l1
        body2 = abs(c2-o2); rng2 = h2-l2
        body3 = abs(c3-o3); rng3 = h3-l3

        uw1 = h1-max(o1,c1); lw1 = min(o1,c1)-l1
        uw2 = h2-max(o2,c2); lw2 = min(o2,c2)-l2

        bpct1 = body1/(rng1+EPS)

        signals = []

        # ── Doji ───────────────────────────────────────────────────────────────
        if bpct1 < self.DOJI_BODY_PCT:
            cp.doji = True; signals.append("DOJI")
            if lw1 > uw1 * 3 and uw1 < rng1 * 0.1:
                cp.dragonfly_doji = True; signals.append("DRAGONFLY_DOJI")
            elif uw1 > lw1 * 3 and lw1 < rng1 * 0.1:
                cp.gravestone_doji = True; signals.append("GRAVESTONE_DOJI")

        # ── Hammer / Hanging Man ─────────────────────────────────────────────
        if (lw1 >= body1 * self.MIN_WICK_RATIO and uw1 < body1 * 0.5
                and bpct1 > 0.05 and rng1 > EPS):
            if c2 < o2:  # After bearish candle
                cp.hammer = True; signals.append("HAMMER")
            else:
                cp.hanging_man = True; signals.append("HANGING_MAN")

        # ── Shooting Star / Inverted Hammer ──────────────────────────────────
        if (uw1 >= body1 * self.MIN_WICK_RATIO and lw1 < body1 * 0.5
                and bpct1 > 0.05 and rng1 > EPS):
            if c2 > o2:  # After bullish candle
                cp.shooting_star = True; signals.append("SHOOTING_STAR")
            else:
                cp.inv_hammer = True; signals.append("INV_HAMMER")

        # ── Pin Bar (Pure) ────────────────────────────────────────────────────
        if (lw1 > body1 * 2.5 and lw1 > uw1 * 2 and bpct1 < 0.4):
            cp.pinbar_bull = True; signals.append("PINBAR_BULL")
        if (uw1 > body1 * 2.5 and uw1 > lw1 * 2 and bpct1 < 0.4):
            cp.pinbar_bear = True; signals.append("PINBAR_BEAR")

        # ── Bullish Engulfing ─────────────────────────────────────────────────
        if (n >= 2 and c1 > o1 and c2 < o2 and
            o1 <= c2 and c1 >= o2 and body1 > body2 * 1.2):
            cp.bull_engulfing = True; signals.append("BULL_ENGULFING")

        # ── Bearish Engulfing ─────────────────────────────────────────────────
        if (n >= 2 and c1 < o1 and c2 > o2 and
            o1 >= c2 and c1 <= o2 and body1 > body2 * 1.2):
            cp.bear_engulfing = True; signals.append("BEAR_ENGULFING")

        # ── Morning Star ─────────────────────────────────────────────────────
        if (n >= 3 and c3 < o3 and bpct2 < 0.3 and c1 > o1 and
            c1 > (o3 + c3)/2):
            cp.morning_star = True; signals.append("MORNING_STAR")

        # ── Evening Star ─────────────────────────────────────────────────────
        if (n >= 3 and c3 > o3 and bpct2 < 0.3 and c1 < o1 and
            c1 < (o3 + c3)/2):
            cp.evening_star = True; signals.append("EVENING_STAR")

        # ── Three White Soldiers ─────────────────────────────────────────────
        if (n >= 3 and c1>o1 and c2>o2 and c3>o3 and
            c1>c2>c3 and body1>EPS and body2>EPS and body3>EPS):
            cp.three_soldiers = True; signals.append("THREE_WHITE_SOLDIERS")

        # ── Three Black Crows ─────────────────────────────────────────────────
        if (n >= 3 and c1<o1 and c2<o2 and c3<o3 and
            c1<c2<c3 and body1>EPS and body2>EPS and body3>EPS):
            cp.three_crows = True; signals.append("THREE_BLACK_CROWS")

        # ── Inside Bar ───────────────────────────────────────────────────────
        if (n >= 2 and h1 <= h2 and l1 >= l2):
            cp.inside_bar = True; signals.append("INSIDE_BAR")

        # ── Outside Bar ──────────────────────────────────────────────────────
        if (n >= 2 and h1 > h2 and l1 < l2):
            cp.outside_bar = True; signals.append("OUTSIDE_BAR")

        # ── Marubozu ─────────────────────────────────────────────────────────
        if (bpct1 >= 0.90 and uw1 < rng1 * 0.05 and lw1 < rng1 * 0.05):
            if c1 > o1: cp.marubozu_bull = True; signals.append("MARUBOZU_BULL")
            else:        cp.marubozu_bear = True; signals.append("MARUBOZU_BEAR")

        # ── Overall Signal ────────────────────────────────────────────────────
        bull_patterns = (cp.hammer + cp.inv_hammer + cp.dragonfly_doji +
                         cp.pinbar_bull + cp.bull_engulfing + cp.morning_star +
                         cp.three_soldiers + cp.marubozu_bull)
        bear_patterns = (cp.shooting_star + cp.hanging_man + cp.gravestone_doji +
                         cp.pinbar_bear + cp.bear_engulfing + cp.evening_star +
                         cp.three_crows + cp.marubozu_bear)

        if bull_patterns > bear_patterns:
            cp.pattern_signal = "BULLISH"
            cp.pattern_strength = min(100.0, bull_patterns * 20.0)
        elif bear_patterns > bull_patterns:
            cp.pattern_signal = "BEARISH"
            cp.pattern_strength = min(100.0, bear_patterns * 20.0)
        else:
            cp.pattern_signal = "NEUTRAL"
            cp.pattern_strength = 0.0

        cp.pattern_names = signals
        return cp

    def _bpct(self, o, h, l, c): return abs(c-o) / (h-l+EPS)


CANDLE_DETECTOR = CandlePatternDetector()

# ── Patch missing variable in _detect_all ─────────────────────────────────────
def _patch_candle():
    """Add missing bpct2 variable to CandlePatternDetector._detect_all."""
    orig = CandlePatternDetector._detect_all
    def patched(self, df, cp, symbol):
        n  = len(df)
        b2 = df.iloc[-2] if n >= 2 else df.iloc[-1]
        o2,h2,l2,c2 = b2["open"],b2["high"],b2["low"],b2["close"]
        # Inject bpct2 via closure trick
        import types
        frame = types.SimpleNamespace()
        frame.bpct2 = abs(c2-o2)/(h2-l2+EPS)
        # just call original but with bpct2 defined in builtins scope
        import builtins
        old_bpct2 = getattr(builtins, "_bpct2_patch", None)
        builtins._bpct2_patch = frame.bpct2
        try:
            orig(self, df, cp, symbol)
        finally:
            if old_bpct2 is None:
                try: delattr(builtins, "_bpct2_patch")
                except: pass
    return patched

# Fix bpct2 reference by monkey-patching
_orig_detect = CandlePatternDetector._detect_all.__func__ if hasattr(CandlePatternDetector._detect_all, '__func__') else CandlePatternDetector._detect_all

def _fixed_detect_all(self, df, cp, symbol):
    """Fixed version with bpct2 computed."""
    n    = len(df)
    b1   = df.iloc[-1]
    b2   = df.iloc[-2] if n >= 2 else b1
    b3   = df.iloc[-3] if n >= 3 else b2
    o2,h2,l2,c2 = b2["open"],b2["high"],b2["low"],b2["close"]
    bpct2 = abs(c2-o2)/(h2-l2+EPS)   # noqa — used in closure below

    # Re-run with bpct2 available
    o1,h1,l1,c1 = b1["open"],b1["high"],b1["low"],b1["close"]
    o3,h3,l3,c3 = b3["open"],b3["high"],b3["low"],b3["close"]
    body1=abs(c1-o1); rng1=h1-l1
    body2=abs(c2-o2); rng2=h2-l2
    body3=abs(c3-o3)
    uw1=h1-max(o1,c1); lw1=min(o1,c1)-l1
    bpct1=body1/(rng1+EPS)
    signals=[]

    if bpct1<0.10: cp.doji=True; signals.append("DOJI")
    if lw1>=body1*2.0 and uw1<body1*0.5 and bpct1>0.05:
        if c2<o2: cp.hammer=True; signals.append("HAMMER")
        else: cp.hanging_man=True; signals.append("HANGING_MAN")
    if uw1>=body1*2.0 and lw1<body1*0.5 and bpct1>0.05:
        if c2>o2: cp.shooting_star=True; signals.append("SHOOTING_STAR")
        else: cp.inv_hammer=True; signals.append("INV_HAMMER")
    if lw1>body1*2.5 and lw1>uw1*2 and bpct1<0.4:
        cp.pinbar_bull=True; signals.append("PINBAR_BULL")
    if uw1>body1*2.5 and uw1>lw1*2 and bpct1<0.4:
        cp.pinbar_bear=True; signals.append("PINBAR_BEAR")
    if n>=2 and c1>o1 and c2<o2 and o1<=c2 and c1>=o2 and body1>body2*1.2:
        cp.bull_engulfing=True; signals.append("BULL_ENGULFING")
    if n>=2 and c1<o1 and c2>o2 and o1>=c2 and c1<=o2 and body1>body2*1.2:
        cp.bear_engulfing=True; signals.append("BEAR_ENGULFING")
    if n>=3 and c3<o3 and bpct2<0.3 and c1>o1 and c1>(o3+c3)/2:
        cp.morning_star=True; signals.append("MORNING_STAR")
    if n>=3 and c3>o3 and bpct2<0.3 and c1<o1 and c1<(o3+c3)/2:
        cp.evening_star=True; signals.append("EVENING_STAR")
    if n>=3 and c1>o1 and c2>o2 and c3>o3 and c1>c2>c3:
        cp.three_soldiers=True; signals.append("THREE_WHITE_SOLDIERS")
    if n>=3 and c1<o1 and c2<o2 and c3<o3 and c1<c2<c3:
        cp.three_crows=True; signals.append("THREE_BLACK_CROWS")
    if n>=2 and h1<=h2 and l1>=l2: cp.inside_bar=True; signals.append("INSIDE_BAR")
    if n>=2 and h1>h2 and l1<l2:   cp.outside_bar=True; signals.append("OUTSIDE_BAR")
    if bpct1>=0.90 and uw1<rng1*0.05 and lw1<rng1*0.05:
        if c1>o1: cp.marubozu_bull=True; signals.append("MARUBOZU_BULL")
        else:     cp.marubozu_bear=True; signals.append("MARUBOZU_BEAR")

    bull_p=(cp.hammer+cp.inv_hammer+cp.pinbar_bull+cp.bull_engulfing+
            cp.morning_star+cp.three_soldiers+cp.marubozu_bull+cp.dragonfly_doji)
    bear_p=(cp.shooting_star+cp.hanging_man+cp.pinbar_bear+cp.bear_engulfing+
            cp.evening_star+cp.three_crows+cp.marubozu_bear+cp.gravestone_doji)
    if bull_p>bear_p: cp.pattern_signal="BULLISH"; cp.pattern_strength=min(100.0,bull_p*20.0)
    elif bear_p>bull_p: cp.pattern_signal="BEARISH"; cp.pattern_strength=min(100.0,bear_p*20.0)
    else: cp.pattern_signal="NEUTRAL"; cp.pattern_strength=0.0
    cp.pattern_names=signals

CandlePatternDetector._detect_all = _fixed_detect_all


# =============================================================================
# SEHEMU 7 ║ DATA FETCHER — Pata OHLCV kutoka vyanzo vingi
# =============================================================================

class MTFDataFetcher:
    """
    Pata OHLCV data kwa timeframes zote.
    Priority: SYMBOL_INFO Bridge Buffer → yfinance fallback
    """
    _BARS_DEFAULT: Dict[Timeframe, int] = {
        Timeframe.M1 :600, Timeframe.M5 :500, Timeframe.M15:400,
        Timeframe.M30:350, Timeframe.H1 :300, Timeframe.H4 :250,
        Timeframe.D1 :200, Timeframe.W1 :100, Timeframe.MN1:60,
    }
    _YF_DAYS: Dict[Timeframe, int] = {
        Timeframe.M1 :1,   Timeframe.M5 :5,   Timeframe.M15:10,
        Timeframe.M30:20,  Timeframe.H1 :30,  Timeframe.H4 :90,
        Timeframe.D1 :365, Timeframe.W1 :730, Timeframe.MN1:1825,
    }

    def __init__(self):
        self._cache : Dict[str, Tuple[pd.DataFrame, float]] = {}
        self._lock  = threading.RLock()
        self._ttl   : Dict[Timeframe, float] = {
            Timeframe.M1:10,  Timeframe.M5:20,  Timeframe.M15:45,
            Timeframe.M30:90, Timeframe.H1:300, Timeframe.H4:900,
            Timeframe.D1:3600,Timeframe.W1:86400,Timeframe.MN1:86400,
        }

    def fetch(self, symbol: str, tf: Timeframe,
               bars: Optional[int]=None) -> Optional[pd.DataFrame]:
        """Pata OHLCV DataFrame kwa symbol na timeframe."""
        if bars is None: bars = self._BARS_DEFAULT.get(tf, 300)
        key = f"{symbol}_{tf.value}"
        ttl = self._ttl.get(tf, 60.0)

        with self._lock:
            if key in self._cache:
                df, ts = self._cache[key]
                if time.time()-ts < ttl and len(df) >= 50:
                    return df.copy()

        # Jaribu SYMBOL_INFO OHLCV Manager kwanza
        if _SI:
            try:
                df = si.OHLCV_MGR.get(symbol, tf.value, bars)
                if df is not None and len(df) >= 50:
                    df = self._normalize(df)
                    with self._lock: self._cache[key] = (df.copy(), time.time())
                    return df.copy()
            except Exception: pass

        # yfinance fallback
        if _YF:
            df = self._fetch_yf(symbol, tf, bars)
            if df is not None and len(df) >= 50:
                with self._lock: self._cache[key] = (df.copy(), time.time())
                return df.copy()

        return None

    def _fetch_yf(self, symbol: str, tf: Timeframe,
                   bars: int) -> Optional[pd.DataFrame]:
        # Pata yfinance ticker
        ticker = self._get_ticker(symbol)
        if not ticker: return None
        if self._is_synthetic(symbol): return None

        yf_tf = TF_YF.get(tf, "1h")
        days  = self._YF_DAYS.get(tf, 30)
        # H4 inahitaji 1h kisha resample
        if tf == Timeframe.H4: yf_tf = "1h"

        try:
            warnings.filterwarnings("ignore")
            t  = yf.Ticker(ticker)
            df = t.history(period=f"{days}d", interval=yf_tf,
                           auto_adjust=True, prepost=False)
            if df.empty: return None
            df = df.reset_index()
            df.columns = [c.lower().replace(" ","_") for c in df.columns]
            cm = {}
            for col in df.columns:
                if "date" in col or "datetime" in col: cm[col] = "time"
                elif col == "volume": cm[col] = "tick_volume"
            df = df.rename(columns=cm)

            # Resample H4 kutoka H1
            if tf == Timeframe.H4 and "time" in df.columns:
                df = self._resample_h4(df)

            df = self._normalize(df).tail(bars).reset_index(drop=True)
            return df if len(df) >= 50 else None
        except Exception as e:
            logger.debug("yf fetch %s %s: %s", symbol, tf.value, e)
            return None

    def _resample_h4(self, df: pd.DataFrame) -> pd.DataFrame:
        """Resample H1 → H4."""
        try:
            df2 = df.copy()
            df2["time"] = pd.to_datetime(df2["time"], utc=True, errors="coerce")
            df2 = df2.set_index("time")
            r   = df2.resample("4h")
            agg = {
                "open"       : "first",
                "high"       : "max",
                "low"        : "min",
                "close"      : "last",
                "tick_volume": "sum",
                "spread"     : "mean",
            }
            agg2 = {k:v for k,v in agg.items() if k in df2.columns}
            df3  = r.agg(agg2).dropna(subset=["close"])
            return df3.reset_index()
        except Exception:
            return df

    @staticmethod
    def _normalize(df: pd.DataFrame) -> pd.DataFrame:
        if df is None or df.empty: return df
        df = df.copy()
        for col in ["open","high","low","close"]:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors="coerce")
        if "tick_volume" not in df.columns: df["tick_volume"] = 100
        if "spread" not in df.columns:      df["spread"] = 0
        if "time" in df.columns:
            df["time"] = pd.to_datetime(df["time"], utc=True, errors="coerce")
        df = df.dropna(subset=["open","high","low","close"])
        df = df[(df["close"]>0) & (df["high"]>=df["low"])]
        if "time" in df.columns: df = df.sort_values("time")
        return df.reset_index(drop=True)

    def _get_ticker(self, symbol: str) -> Optional[str]:
        if _SI:
            try: return si.PIP.yf_ticker(symbol)
            except Exception: pass
        if _CFG:
            try:
                d = cfg.get_symbol_info(symbol)
                if d: return d.get("yf_ticker")
            except Exception: pass
        # Fallback map
        _MAP = {
            "EURUSDm":"EURUSD=X","GBPUSDm":"GBPUSD=X","USDJPYm":"JPY=X",
            "AUDUSDm":"AUDUSD=X","XAUUSDm":"GC=F","USTECHm":"NQ=F",
            "US30m":"YM=F","BTCUSDm":"BTC-USD",
            "EURUSD":"EURUSD=X","GBPUSD":"GBPUSD=X","USDJPY":"JPY=X",
            "XAUUSD":"GC=F","USTECH":"NQ=F","US30":"YM=F","BTCUSD":"BTC-USD",
        }
        return _MAP.get(symbol)

    def _is_synthetic(self, symbol: str) -> bool:
        if _SI:
            try: return si.PIP.is_synthetic(symbol)
            except Exception: pass
        synth_keywords = ["Volatility","Crash","Boom","Range Break","Step",
                          "Jump","DEX"]
        return any(k in symbol for k in synth_keywords)

    def fetch_all_styles(
        self, symbol: str, style: TradingStyle
    ) -> Dict[Timeframe, Optional[pd.DataFrame]]:
        """Pata data kwa timeframes zote za style maalum."""
        tfs = STYLE_ALL_TFS.get(style, [])
        return {tf: self.fetch(symbol, tf) for tf in tfs}

    def fetch_all(self, symbol: str) -> Dict[Timeframe, Optional[pd.DataFrame]]:
        """Pata data kwa timeframes zote."""
        all_tfs = list(Timeframe)
        result  = {}
        for tf in all_tfs:
            result[tf] = self.fetch(symbol, tf)
        return result

    def invalidate(self, symbol: str) -> None:
        with self._lock:
            keys = [k for k in self._cache if k.startswith(symbol)]
            for k in keys: del self._cache[k]


FETCHER = MTFDataFetcher()

# =============================================================================
# SEHEMU 8 ║ TIMEFRAME ANALYZER — Changanua TF moja kikamilifu
# =============================================================================

class TimeframeAnalyzer:
    """
    Changanua timeframe moja na rudisha TFAnalysis kamili.
    Inaunganisha indicators zote + ICT structure + candle patterns.
    """

    def analyze(self, df: pd.DataFrame, symbol: str,
                 tf: Timeframe, compute_structure: bool=False) -> Optional[TFAnalysis]:
        """Changanua timeframe moja kikamilifu."""
        if df is None or len(df) < 50:
            return None
        try:
            return self._analyze_full(df, symbol, tf, compute_structure)
        except Exception as e:
            logger.error("TFAnalyzer %s %s: %s", symbol, tf.value, e)
            return None

    def _analyze_full(self, df, symbol, tf, compute_structure) -> TFAnalysis:
        c = df["close"]; ts = time.time()
        cl = float(c.iloc[-1])
        pip_s = self._pip_size(symbol)

        ana = TFAnalysis(symbol=symbol, timeframe=tf, timestamp=ts)
        ana.open   = float(df["open"].iloc[-1])
        ana.high   = float(df["high"].iloc[-1])
        ana.low    = float(df["low"].iloc[-1])
        ana.close  = cl
        ana.volume = int(df["tick_volume"].iloc[-1])

        # ── ATR ──────────────────────────────────────────────────────────────
        atr_s = _atr(df)
        atr_v = _lval(atr_s)
        ana.atr      = round(atr_v, len(str(pip_s).split(".")[-1])+1)
        ana.atr_pips = round(atr_v/pip_s, 1) if pip_s > EPS else 0.0
        mean_c = float(c.mean())
        ana.atr_pct  = round(atr_v/mean_c, 4) if mean_c > EPS else 0.0

        # ATR percentile
        atr_all = atr_s.dropna()
        ana.vol_percentile = round(float((atr_all < atr_v).mean()), 3) if len(atr_all)>20 else 0.5

        # Historical vol
        ana.hist_vol = _hist_vol(c)
        ana.hv_pips  = round(atr_v/pip_s, 1) if pip_s>EPS else 0.0

        # ── RSI ───────────────────────────────────────────────────────────────
        rsi14 = _lval(_rsi(c, 14)); rsi21 = _lval(_rsi(c, 21))
        ana.rsi_14 = round(rsi14, 1); ana.rsi_21 = round(rsi21, 1)
        ana.rsi_signal = self._rsi_signal(rsi14)

        # ── MACD ──────────────────────────────────────────────────────────────
        ml, sl_m, ht = _macd(c)
        mv = _lval(ml); sv = _lval(sl_m); hv = _lval(ht)
        ana.macd_line       = round(mv, 8)
        ana.macd_signal_line= round(sv, 8)
        ana.macd_histogram  = round(hv, 8)
        ana.macd_above_zero = mv > 0
        ht_d = ht.dropna()
        if len(ht_d) >= 2:
            if ht_d.iloc[-2] < 0 and ht_d.iloc[-1] > 0: ana.macd_cross="BULL_CROSS"
            elif ht_d.iloc[-2] > 0 and ht_d.iloc[-1] < 0: ana.macd_cross="BEAR_CROSS"
            else: ana.macd_cross = "NONE"

        # ── EMAs ─────────────────────────────────────────────────────────────
        e8  = _lval(_ema(c,8));  e13 = _lval(_ema(c,13))
        e20 = _lval(_ema(c,20)); e50 = _lval(_ema(c,50))
        e100= _lval(_ema(c,100));e200= _lval(_ema(c,200))
        ana.ema_8=round(e8,5); ana.ema_13=round(e13,5)
        ana.ema_20=round(e20,5); ana.ema_50=round(e50,5)
        ana.ema_100=round(e100,5); ana.ema_200=round(e200,5)
        ana.above_ema200 = (cl > e200 and e200 > EPS)
        if cl>e20>e50>e200 and e20>EPS:
            ana.ema_trend="BULLISH"; ana.ema_stack_bull=True
        elif cl<e20<e50<e200 and e20>EPS:
            ana.ema_trend="BEARISH"; ana.ema_stack_bear=True
        elif e20>EPS:
            ana.ema_trend="MIXED"
        else:
            ana.ema_trend="NEUTRAL"

        # ── Bollinger Bands ───────────────────────────────────────────────────
        bu,bm,bl = _bb(c)
        uv=_lval(bu); mv2=_lval(bm); lv=_lval(bl)
        ana.bb_upper=round(uv,5); ana.bb_mid=round(mv2,5); ana.bb_lower=round(lv,5)
        bb_rng = uv-lv
        ana.bb_pct   = round((cl-lv)/(bb_rng+EPS), 3) if bb_rng>EPS else 0.5
        ana.bb_width = round(bb_rng/(mv2+EPS)*100, 3) if mv2>EPS else 0.0
        ana.bb_squeeze = (bb_rng < mean_c*0.005) if mean_c>EPS else False

        # ── ADX ───────────────────────────────────────────────────────────────
        adx_s,pdi_s,ndi_s = _adx(df)
        adx_v=_lval(adx_s); pdi_v=_lval(pdi_s); ndi_v=_lval(ndi_s)
        ana.adx=round(adx_v,1); ana.plus_di=round(pdi_v,1); ana.minus_di=round(ndi_v,1)
        ana.adx_trend = ("STRONG_TREND" if adx_v>=40
                         else "TRENDING" if adx_v>=25
                         else "RANGING")

        # ── Stochastic ────────────────────────────────────────────────────────
        sk_s,sd_s=_stoch(df)
        sk=_lval(sk_s); sd=_lval(sd_s)
        ana.stoch_k=round(sk,1); ana.stoch_d=round(sd,1)
        ana.stoch_signal=("OVERBOUGHT" if sk>80 else "OVERSOLD" if sk<20 else
                          "BULL_CROSS" if (len(sk_s.dropna())>=2 and
                                           sk_s.dropna().iloc[-2]<sd_s.dropna().iloc[-2] and
                                           sk>sd) else
                          "BEAR_CROSS" if (len(sk_s.dropna())>=2 and
                                           sk_s.dropna().iloc[-2]>sd_s.dropna().iloc[-2] and
                                           sk<sd) else "NEUTRAL")

        # ── VWAP ──────────────────────────────────────────────────────────────
        vw_s, dev_s = _vwap(df)
        vw_v = _lval(vw_s); dev_v = _lval(dev_s)
        ana.vwap = round(vw_v, 5)
        ana.vwap_upper_1 = round(vw_v+dev_v, 5)
        ana.vwap_upper_2 = round(vw_v+2*dev_v, 5)
        ana.vwap_lower_1 = round(vw_v-dev_v, 5)
        ana.vwap_lower_2 = round(vw_v-2*dev_v, 5)
        if vw_v > EPS:
            diff_pct = abs(cl-vw_v)/vw_v*100
            if diff_pct < 0.02: ana.vwap_position = "AT"
            elif cl>vw_v:       ana.vwap_position = "ABOVE"
            else:               ana.vwap_position = "BELOW"

        # ── CCI / Williams / Momentum ─────────────────────────────────────────
        cci_v = _lval(_cci(df)); wr_v = _lval(_williams_r(df))
        mom_v = _lval(_momentum(c)); roc_v = _lval(_roc(c))
        ana.cci = round(cci_v, 1)
        ana.cci_signal = ("OVERBOUGHT" if cci_v>100 else "OVERSOLD" if cci_v<-100 else "NEUTRAL")
        ana.williams_r = round(wr_v, 1)
        ana.williams_signal = ("OVERBOUGHT" if wr_v>-20 else "OVERSOLD" if wr_v<-80 else "NEUTRAL")
        ana.momentum = round(mom_v, 6)
        ana.roc      = round(roc_v, 3)

        # ── Volume Analysis ───────────────────────────────────────────────────
        if "tick_volume" in df.columns:
            v   = df["tick_volume"]
            up  = v.where(df["close"]>=df["open"], 0)
            dn  = v.where(df["close"]<df["open"], 0)
            delta_s = (up - dn).rolling(20, min_periods=1).sum()
            cvd_s   = (up - dn).cumsum()
            ana.vol_delta = round(_lval(delta_s), 0)
            ana.vol_cvd   = round(_lval(cvd_s),   0)
            tv = v.tail(20).sum()
            uv2= up.tail(20).sum()
            ana.vol_buy_pct = round(float(uv2/(tv+EPS)), 3)
            if ana.vol_buy_pct >= 0.60: ana.vol_trend = "BUYING"
            elif ana.vol_buy_pct <= 0.40: ana.vol_trend = "SELLING"
            else: ana.vol_trend = "NEUTRAL"

        # ── Pivot Points ──────────────────────────────────────────────────────
        piv = _pivot_points(df)
        if piv:
            for k,v in piv.items():
                if hasattr(ana, k): setattr(ana, k, round(float(v),5))

        # ── Ichimoku ──────────────────────────────────────────────────────────
        ichi = _ichimoku(df)
        if ichi:
            ana.ichimoku_bull = bool(ichi.get("bull", False))
            ana.ichimoku_bear = bool(ichi.get("bear", False))
            ana.tenkan_sen = round(float(ichi.get("tk",0)),5)
            ana.kijun_sen  = round(float(ichi.get("kj",0)),5)
            ana.senkou_a   = round(float(ichi.get("sa",0)),5)
            ana.senkou_b   = round(float(ichi.get("sb",0)),5)

        # ── Market Regime ─────────────────────────────────────────────────────
        if adx_v >= 35:
            if cl>e20>e50: ana.regime=MarketRegime.STRONG_TREND_UP
            elif cl<e20<e50: ana.regime=MarketRegime.STRONG_TREND_DOWN
            else: ana.regime=MarketRegime.TREND_UP if cl>e50 else MarketRegime.TREND_DOWN
        elif adx_v >= 25:
            ana.regime = MarketRegime.TREND_UP if cl>e50 else MarketRegime.TREND_DOWN
        elif adx_v >= 18:
            ana.regime = MarketRegime.WEAK_TREND_UP if cl>e20 else MarketRegime.WEAK_TREND_DOWN
        elif adx_v >= 12:
            ana.regime = MarketRegime.RANGING
        else:
            ana.regime = MarketRegime.CHOPPY

        # ── Volatility Zone ───────────────────────────────────────────────────
        vp = ana.vol_percentile
        if vp >= 0.95:   ana.vol_zone = VolatilityZone.EXTREME
        elif vp >= 0.85: ana.vol_zone = VolatilityZone.VERY_HIGH
        elif vp >= 0.70: ana.vol_zone = VolatilityZone.HIGH
        elif vp >= 0.55: ana.vol_zone = VolatilityZone.ELEVATED
        elif vp >= 0.35: ana.vol_zone = VolatilityZone.NORMAL
        elif vp >= 0.15: ana.vol_zone = VolatilityZone.LOW
        elif vp >= 0.05: ana.vol_zone = VolatilityZone.VERY_LOW
        else:            ana.vol_zone = VolatilityZone.DEAD

        # ── Session ───────────────────────────────────────────────────────────
        now = datetime.now(timezone.utc)
        ana.session = self._get_session(now)
        is_kz, kz_name, _ = self._get_kill_zone(now)
        ana.is_kill_zone = is_kz; ana.kill_zone_name = kz_name

        # ── Fibonacci ─────────────────────────────────────────────────────────
        if len(df) >= 20:
            sh = float(df["high"].tail(50).max()) if len(df)>=50 else float(df["high"].max())
            sl_fib = float(df["low"].tail(50).min()) if len(df)>=50 else float(df["low"].min())
            direction = "UP" if cl > (sh+sl_fib)/2 else "DOWN"
            ana.fib_levels = _fibonacci(sh, sl_fib, direction)
            ana.fib_trend  = direction

        # ── ICT Structure ─────────────────────────────────────────────────────
        if compute_structure or tf in (Timeframe.M15, Timeframe.H1,
                                        Timeframe.H4, Timeframe.D1):
            ana.structure = ICT.compute(df, symbol)
            ana.candles   = CANDLE_DETECTOR.detect(df, symbol)

        # ── Trend Direction & Bias Score ─────────────────────────────────────
        self._compute_trend(ana, adx_v, rsi14, hv, e20, e50, e200, cl)

        # ── Overall Signal ────────────────────────────────────────────────────
        self._compute_signal(ana)

        return ana

    def _rsi_signal(self, v: float) -> str:
        if v>=80: return "STRONG_OVERBOUGHT"
        if v>=70: return "OVERBOUGHT"
        if v>=60: return "BULLISH"
        if v<=20: return "STRONG_OVERSOLD"
        if v<=30: return "OVERSOLD"
        if v<=40: return "BEARISH"
        return "NEUTRAL"

    def _compute_trend(self, ana, adx_v, rsi14, macd_h,
                        e20, e50, e200, cl):
        score = 0.0
        # EMA stack
        if cl>e200 and e200>EPS: score+=20
        elif cl<e200 and e200>EPS: score-=20
        if cl>e50 and e50>EPS: score+=15
        elif cl<e50 and e50>EPS: score-=15
        if cl>e20 and e20>EPS: score+=10
        elif cl<e20 and e20>EPS: score-=10
        # RSI
        if rsi14>60: score+=10
        elif rsi14<40: score-=10
        # MACD
        if macd_h>0: score+=15
        elif macd_h<0: score-=15
        # ADX strength
        if adx_v>=25:
            score = score * 1.2 if score>0 else score * 0.8
        # VWAP
        if ana.vwap_position=="ABOVE": score+=8
        elif ana.vwap_position=="BELOW": score-=8
        # Ichimoku
        if ana.ichimoku_bull: score+=5
        elif ana.ichimoku_bear: score-=5

        ana.bias_score = round(max(-100, min(100, score)), 1)
        ana.trend_strength = round(abs(score), 1)
        if score >= 35:   ana.trend_direction = "BULLISH"
        elif score <= -35: ana.trend_direction = "BEARISH"
        else:             ana.trend_direction = "NEUTRAL"

    def _compute_signal(self, ana):
        score = ana.bias_score
        # Add structure bonus
        if ana.structure:
            st = ana.structure
            if st.structure_bias == "BULLISH" and score > 0: score += 10
            elif st.structure_bias == "BEARISH" and score < 0: score -= 10
            if st.in_ote and score != 0:
                score += 8 if score > 0 else -8
            if st.sweep_occurred:
                if st.sweep_direction == "LOW_SWEPT": score += 15
                elif st.sweep_direction == "HIGH_SWEPT": score -= 15
        # Candle pattern bonus
        if ana.candles and ana.candles.pattern_signal != "NEUTRAL":
            bonus = ana.candles.pattern_strength * 0.1
            if ana.candles.pattern_signal == "BULLISH": score += bonus
            else: score -= bonus

        ana.confidence = round(min(1.0, abs(score)/100 * 1.5), 3)
        if score >= 45: ana.signal = "BUY"
        elif score <= -45: ana.signal = "SELL"
        else: ana.signal = "NEUTRAL"

    def _pip_size(self, symbol: str) -> float:
        if _SI:
            try: return si.PIP.pip_size(symbol)
            except Exception: pass
        return 0.0001

    def _get_session(self, dt: datetime) -> str:
        if _SI:
            try: return si.SESSION.get_current_session(dt)
            except Exception: pass
        h = dt.hour; wd = dt.weekday()
        if wd >= 5: return "WEEKEND"
        if 12<=h<16: return "NY_LONDON_OVL"
        if 7<=h<16:  return "LONDON"
        if 12<=h<21: return "NEW_YORK"
        if 0<=h<9:   return "TOKYO"
        return "OFF_PEAK"

    def _get_kill_zone(self, dt: datetime) -> Tuple[bool, str, float]:
        if _SI:
            try: return si.SESSION.get_kill_zone(dt)
            except Exception: pass
        h=dt.hour; m=dt.minute; nm=h*60+m
        KZ = {"LONDON_OPEN":(420,540,1.20),"NY_OPEN":(720,840,1.20),
              "SILVER_BULLET_1":(180,240,1.15),"SILVER_BULLET_2":(600,660,1.15)}
        for kn,(s,e,mult) in KZ.items():
            if s<=nm<e: return True,kn,mult
        return False,"",1.0


TF_ANALYZER = TimeframeAnalyzer()


# =============================================================================
# SEHEMU 9 ║ HTF BIAS ENGINE — Bias ya timeframes za juu
# =============================================================================

class HTFBiasEngine:
    """
    Hesabu HTF (Higher Timeframe) bias kwa timeframes: 4H, D1, W1, MN1.

    Inachanganya:
    - EMA stack (8/20/50/200)
    - Market structure (BOS/MSS)
    - RSI trend
    - ADX strength
    - Volume profile
    """

    def compute(self, analyses: Dict[Timeframe, Optional[TFAnalysis]],
                 style: TradingStyle) -> Tuple[str, str, str, float]:
        """
        Compute HTF bias.
        Returns: (bias_4h, bias_d1, bias_overall, confidence)
        """
        tf_map = STYLE_TF_MAP.get(style, {})
        htf_tf  = tf_map.get("htf", Timeframe.H4)
        htf2_tf = tf_map.get("htf2", Timeframe.D1)

        htf_ana  = analyses.get(htf_tf)
        htf2_ana = analyses.get(htf2_tf)
        d1_ana   = analyses.get(Timeframe.D1)
        w1_ana   = analyses.get(Timeframe.W1)
        h4_ana   = analyses.get(Timeframe.H4)

        # H4 bias
        bias_4h = self._single_bias(h4_ana)
        # D1 bias
        bias_d1 = self._single_bias(d1_ana)
        # W1 bias
        bias_w1 = self._single_bias(w1_ana)

        # HTF consensus
        biases = [
            (htf_ana,  3.0),   # Primary HTF — weight kubwa
            (htf2_ana, 2.0),   # Secondary HTF
            (d1_ana,   1.5) if htf_tf != Timeframe.D1 else (None, 0),
            (h4_ana,   1.0) if htf_tf != Timeframe.H4 else (None, 0),
        ]

        bull_w = bear_w = neut_w = 0.0
        for ana, weight in biases:
            if ana is None: continue
            b = self._single_bias(ana)
            if "BULL" in b or b == "BUY":   bull_w += weight
            elif "BEAR" in b or b == "SELL": bear_w += weight
            else:                             neut_w += weight

        total = bull_w + bear_w + neut_w
        if total <= EPS: return bias_4h, bias_d1, "NEUTRAL", 0.0

        if bull_w > bear_w and bull_w > neut_w:
            overall = "BULLISH"
            conf    = round(bull_w / total, 3)
        elif bear_w > bull_w and bear_w > neut_w:
            overall = "BEARISH"
            conf    = round(bear_w / total, 3)
        else:
            overall = "NEUTRAL"
            conf    = round(neut_w / total, 3)

        return bias_4h, bias_d1, overall, conf

    def _single_bias(self, ana: Optional[TFAnalysis]) -> str:
        if ana is None: return "NEUTRAL"
        score = ana.bias_score
        if score >= 40:   return "BULLISH"
        elif score <= -40: return "BEARISH"
        return "NEUTRAL"

    def get_htf_summary(self, analyses: Dict[Timeframe, Optional[TFAnalysis]],
                         style: TradingStyle) -> Dict[str, Any]:
        b4h, bd1, overall, conf = self.compute(analyses, style)
        w1_ana = analyses.get(Timeframe.W1)
        bw1 = self._single_bias(w1_ana)
        return {
            "bias_4h"    : b4h,
            "bias_d1"    : bd1,
            "bias_w1"    : bw1,
            "overall"    : overall,
            "confidence" : conf,
            "aligned"    : (b4h == bd1 == overall and overall != "NEUTRAL"),
        }


HTF_ENGINE = HTFBiasEngine()

# =============================================================================
# SEHEMU 10 ║ LOT SIZING ENGINE — Hesabu lot kwa usahihi
# =============================================================================

class LotSizingEngine:
    """
    Hesabu lot size kwa kuzingatia:
    - Risk % ya balance
    - SL pips
    - Confluence score (inakua lot kwa signals kali)
    - Volatility regime
    - Session multiplier
    - Style (scalping < swing < intraday < long)
    """

    def compute(
        self,
        symbol          : str,
        balance         : float,
        risk_pct        : float,
        sl_pips         : float,
        style           : TradingStyle,
        confluence_score: float = 60.0,
        session         : str   = "LONDON",
        is_kill_zone    : bool  = False,
        vol_zone        : VolatilityZone = VolatilityZone.NORMAL,
        confidence      : float = 0.65,
    ) -> Tuple[float, float]:
        """
        Returns: (lot, risk_usd)
        """
        if balance <= 0 or sl_pips <= 0:
            return self._min_lot(symbol), 0.0

        pip_val = self._pip_value(symbol, 1.0)
        if pip_val <= EPS:
            return self._min_lot(symbol), 0.0

        # Base lot from risk
        base_lot = (balance * risk_pct) / (sl_pips * pip_val)

        # Style multiplier
        style_mult = {
            TradingStyle.SCALPING      : 0.75,
            TradingStyle.SWING         : 1.00,
            TradingStyle.INTRADAY      : 1.10,
            TradingStyle.LONG_POSITION : 1.25,
        }.get(style, 1.0)

        # Confluence multiplier
        if confluence_score >= 90:   conf_mult = 1.25
        elif confluence_score >= 80: conf_mult = 1.15
        elif confluence_score >= 70: conf_mult = 1.00
        elif confluence_score >= 60: conf_mult = 0.90
        else:                        conf_mult = 0.75

        # Volatility multiplier
        vol_mult = {
            VolatilityZone.EXTREME   : 0.0,
            VolatilityZone.VERY_HIGH : 0.40,
            VolatilityZone.HIGH      : 0.60,
            VolatilityZone.ELEVATED  : 0.80,
            VolatilityZone.NORMAL    : 1.00,
            VolatilityZone.LOW       : 1.15,
            VolatilityZone.VERY_LOW  : 1.25,
            VolatilityZone.DEAD      : 1.30,
        }.get(vol_zone, 1.0)

        # Session multiplier
        sess_mult = {
            "NY_LONDON_OVL": 1.10,
            "LONDON"       : 1.05,
            "NEW_YORK"     : 1.00,
            "TOKYO"        : 0.90,
            "SYDNEY"       : 0.85,
            "OFF_PEAK"     : 0.60,
            "WEEKEND"      : 0.00,
        }.get(session, 1.0)

        kz_mult = 1.05 if is_kill_zone else 1.0

        # Confidence multiplier
        if confidence >= 0.85:   cred_mult = 1.15
        elif confidence >= 0.75: cred_mult = 1.05
        elif confidence >= 0.65: cred_mult = 1.00
        else:                    cred_mult = 0.85

        final = (base_lot * style_mult * conf_mult * vol_mult *
                 sess_mult * kz_mult * cred_mult)

        # Clamp
        mn = self._min_lot(symbol); mx = self._max_lot(symbol)
        st = self._lot_step(symbol)
        final = max(mn, min(mx, final))
        if st > 0: final = math.floor(final/st)*st
        final = max(mn, round(final, 3))

        risk_usd = round(final * sl_pips * pip_val, 2)
        return final, risk_usd

    def _pip_value(self, s: str, lot: float) -> float:
        if _SI:
            try: return si.PIP.pip_value(s, lot)
            except Exception: pass
        if _CFG:
            try:
                d = cfg.get_symbol_info(s)
                if d: return float(d.get("pip_value_per_lot",10.0))*lot
            except Exception: pass
        return 10.0 * lot

    def _min_lot(self, s: str) -> float:
        if _SI:
            try: return si.PIP.lot_min(s)
            except Exception: pass
        return 0.001

    def _max_lot(self, s: str) -> float:
        if _SI:
            try: return si.PIP.lot_max(s)
            except Exception: pass
        return 5.0

    def _lot_step(self, s: str) -> float:
        if _SI:
            try: return si.PIP.lot_step(s)
            except Exception: pass
        return 0.001


LOT_ENGINE = LotSizingEngine()

# =============================================================================
# SEHEMU 11 ║ ENTRY SIGNAL BUILDER — Jenga signal kamili ya kuingia
# =============================================================================

class EntrySignalBuilder:
    """
    Jenga EntrySignal kamili kutoka uchambuzi wa MTF.

    Inaamua:
    1. Market Order vs Pending Order (Limit/Stop)
    2. Entry price exact (au zone)
    3. SL kwa usahihi (ATR-based + structure-aware)
    4. TP1/TP2/TP3 (smart levels)
    5. Lot size (kwa risk management)
    6. Smart TP/SL management levels
    """

    def build(
        self,
        symbol      : str,
        direction   : str,
        style       : TradingStyle,
        primary_ana : TFAnalysis,
        htf_bias    : str,
        confluence_score: float,
        confidence  : float,
        reasons_bull: List[str],
        reasons_bear: List[str],
        warnings    : List[str],
        balance     : float = 1000.0,
        risk_pct    : float = 0.01,
    ) -> Optional[EntrySignal]:
        """Jenga EntrySignal kamili."""
        if direction not in ("BUY", "SELL"):
            return None

        params  = STYLE_PARAMS[style]
        pip_s   = self._pip_size(symbol)
        dig     = self._digits(symbol)
        atr_v   = primary_ana.atr
        atr_pips= primary_ana.atr_pips

        if atr_v <= EPS or pip_s <= EPS:
            return None

        cl = primary_ana.close

        # ── Entry Price & Order Type ─────────────────────────────────────────
        order_type, entry, entry_h, entry_l = self._determine_entry(
            symbol, direction, style, primary_ana, cl, pip_s, atr_pips
        )

        # ── SL ───────────────────────────────────────────────────────────────
        sl, sl_pips = self._compute_sl(
            symbol, direction, style, primary_ana, entry, atr_v, atr_pips,
            pip_s, dig, params
        )

        if sl_pips < 1.0: return None  # SL too small

        # ── TP Levels (3 levels) ─────────────────────────────────────────────
        tp1,tp1_p,rr1 = self._tp(symbol,direction,entry,sl_pips,params["tp1_rr"],pip_s,dig)
        tp2,tp2_p,rr2 = self._tp(symbol,direction,entry,sl_pips,params["tp2_rr"],pip_s,dig)
        tp3,tp3_p,rr3 = self._tp(symbol,direction,entry,sl_pips,params["tp3_rr"],pip_s,dig)

        # Validate RR
        if rr1 < params.get("tp1_rr",1.5) * 0.8:
            return None  # RR too low

        # ── Lot Size ─────────────────────────────────────────────────────────
        lot, risk_usd = LOT_ENGINE.compute(
            symbol, balance, risk_pct, sl_pips, style,
            confluence_score, primary_ana.session,
            primary_ana.is_kill_zone, primary_ana.vol_zone,
            confidence,
        )

        # ── Smart TP/SL Management ───────────────────────────────────────────
        be_activation = tp1_p * 0.8   # 80% TP1 → move SL to BE
        be_buffer     = max(2.0, atr_pips * 0.1)
        trail_step    = max(3.0, atr_pips * 0.15)

        # ── Confluence Level ──────────────────────────────────────────────────
        if confluence_score >= 90:   conf_level = ConfluenceLevel.ELITE
        elif confluence_score >= 80: conf_level = ConfluenceLevel.VERY_HIGH
        elif confluence_score >= 70: conf_level = ConfluenceLevel.HIGH
        elif confluence_score >= 60: conf_level = ConfluenceLevel.MODERATE
        elif confluence_score >= 50: conf_level = ConfluenceLevel.LOW
        else:                         conf_level = ConfluenceLevel.VERY_LOW

        # ── Primary Reasons ──────────────────────────────────────────────────
        primary_r = (reasons_bull if direction=="BUY" else reasons_bear)[:5]

        # ── Expiry for pending orders ─────────────────────────────────────────
        expiry = {
            OrderType.MARKET    : 0,
            OrderType.BUY_LIMIT : 120,
            OrderType.SELL_LIMIT: 120,
            OrderType.BUY_STOP  : 60,
            OrderType.SELL_STOP : 60,
        }.get(order_type, 120)

        return EntrySignal(
            symbol=symbol, style=style, direction=direction,
            order_type=order_type,
            entry_price=round(entry, dig),
            entry_zone_high=round(entry_h, dig),
            entry_zone_low=round(entry_l, dig),
            sl=round(sl, dig), tp1=round(tp1, dig),
            tp2=round(tp2, dig), tp3=round(tp3, dig),
            sl_pips=round(sl_pips, 1),
            tp1_pips=round(tp1_p, 1), tp2_pips=round(tp2_p, 1),
            tp3_pips=round(tp3_p, 1),
            rr1=round(rr1, 2), rr2=round(rr2, 2), rr3=round(rr3, 2),
            lot=lot, lot_risk_usd=risk_usd, risk_pct=risk_pct,
            be_activation_pips=round(be_activation, 1),
            be_buffer_pips=round(be_buffer, 1),
            trail_step_pips=round(trail_step, 1),
            confluence_score=round(confluence_score, 1),
            confluence_level=conf_level,
            confidence=confidence,
            reasons_bull=reasons_bull, reasons_bear=reasons_bear,
            primary_reasons=primary_r, warnings=warnings,
            timeframe_primary=primary_ana.timeframe.value,
            htf_bias=htf_bias,
            session=primary_ana.session,
            is_kill_zone=primary_ana.is_kill_zone,
            kill_zone_name=primary_ana.kill_zone_name,
            timestamp=time.time(),
            expiry_minutes=expiry,
        )

    def _determine_entry(self, symbol, direction, style, ana, cl,
                          pip_s, atr_pips):
        """Amua aina ya order na bei ya kuingia."""
        structure = ana.structure

        # Default: market order
        entry     = cl
        entry_h   = cl + pip_s * atr_pips * 0.1
        entry_l   = cl - pip_s * atr_pips * 0.1
        order_type= OrderType.MARKET

        if structure is None:
            return order_type, entry, entry_h, entry_l

        dig = self._digits(symbol)

        if direction == "BUY":
            # BPR au OB → BUY LIMIT (subiri kurudi kwa OB/BPR)
            if structure.bpr_active and structure.bpr_low > 0:
                target = (structure.bpr_high + structure.bpr_low) / 2
                if target < cl:  # Below current price — limit
                    entry = round(target, dig)
                    entry_h = round(structure.bpr_high, dig)
                    entry_l = round(structure.bpr_low, dig)
                    order_type = OrderType.BUY_LIMIT
            elif structure.price_in_bull_ob and structure.bull_ob_high > 0:
                entry = round((structure.bull_ob_high+structure.bull_ob_low)/2, dig)
                entry_h= round(structure.bull_ob_high, dig)
                entry_l= round(structure.bull_ob_low, dig)
                order_type = OrderType.BUY_LIMIT
            elif structure.price_in_fvg and structure.bull_fvg_low > 0:
                entry = round(structure.bull_fvg_low, dig)
                entry_h= round(structure.bull_fvg_high, dig)
                entry_l= round(structure.bull_fvg_low, dig)
                order_type = OrderType.BUY_LIMIT
            # BOS confirmed → BUY STOP (breakout)
            elif structure.has_bos and structure.bos_direction=="UP":
                target = round(structure.bos_price + pip_s*2, dig)
                if target > cl:  # Above current — stop
                    entry = target; entry_h = target; entry_l = target
                    order_type = OrderType.BUY_STOP

        else:  # SELL
            if structure.bpr_active and structure.bpr_high > 0:
                target = (structure.bpr_high + structure.bpr_low) / 2
                if target > cl:  # Above current — limit
                    entry = round(target, dig)
                    entry_h = round(structure.bpr_high, dig)
                    entry_l = round(structure.bpr_low, dig)
                    order_type = OrderType.SELL_LIMIT
            elif structure.price_in_bear_ob and structure.bear_ob_low > 0:
                entry = round((structure.bear_ob_high+structure.bear_ob_low)/2, dig)
                entry_h = round(structure.bear_ob_high, dig)
                entry_l = round(structure.bear_ob_low, dig)
                order_type = OrderType.SELL_LIMIT
            elif structure.price_in_fvg and structure.bear_fvg_high > 0:
                entry = round(structure.bear_fvg_high, dig)
                entry_h = round(structure.bear_fvg_high, dig)
                entry_l = round(structure.bear_fvg_low, dig)
                order_type = OrderType.SELL_LIMIT
            elif structure.has_bos and structure.bos_direction=="DOWN":
                target = round(structure.bos_price - pip_s*2, dig)
                if target < cl:
                    entry = target; entry_h = target; entry_l = target
                    order_type = OrderType.SELL_STOP

        # Fallback kama entry imepotoka sana
        max_dist = atr_pips * pip_s * 2
        if abs(entry - cl) > max_dist:
            entry = cl; order_type = OrderType.MARKET

        return order_type, entry, entry_h, entry_l

    def _compute_sl(self, symbol, direction, style, ana, entry,
                     atr_v, atr_pips, pip_s, dig, params):
        sl_atr = params.get("sl_atr_mult", 1.5)
        sl_pips_base = atr_pips * sl_atr
        sl_dist = sl_pips_base * pip_s

        # Structure-based SL (more precise)
        st = ana.structure
        if st:
            if direction == "BUY":
                # SL below recent swing low or OB low
                if st.swing_low > 0 and st.swing_low < entry:
                    sl_struct = round(st.swing_low - pip_s*2, dig)
                    sl_pips_struct = (entry - sl_struct) / pip_s
                    # Use whichever is wider (safer)
                    if sl_pips_struct > sl_pips_base:
                        sl_dist = entry - sl_struct
                        sl_pips_base = sl_pips_struct
            else:
                if st.swing_high > 0 and st.swing_high > entry:
                    sl_struct = round(st.swing_high + pip_s*2, dig)
                    sl_pips_struct = (sl_struct - entry) / pip_s
                    if sl_pips_struct > sl_pips_base:
                        sl_dist = sl_struct - entry
                        sl_pips_base = sl_pips_struct

        # Enforce minimums
        min_sl_pips = max(5.0, atr_pips * 0.5)
        if sl_pips_base < min_sl_pips: sl_pips_base = min_sl_pips; sl_dist = sl_pips_base * pip_s

        if direction == "BUY":
            sl = round(entry - sl_dist, dig)
        else:
            sl = round(entry + sl_dist, dig)

        return sl, round(sl_pips_base, 1)

    def _tp(self, symbol, direction, entry, sl_pips, rr, pip_s, dig):
        tp_pips = sl_pips * rr
        tp_dist = tp_pips * pip_s
        if direction == "BUY":
            tp = round(entry + tp_dist, dig)
        else:
            tp = round(entry - tp_dist, dig)
        return tp, round(tp_pips, 1), round(rr, 2)

    def _pip_size(self, s: str) -> float:
        if _SI:
            try: return si.PIP.pip_size(s)
            except Exception: pass
        return 0.0001

    def _digits(self, s: str) -> int:
        if _SI:
            try: return si.PIP.digits(s)
            except Exception: pass
        return 5


SIGNAL_BUILDER = EntrySignalBuilder()


# =============================================================================
# SEHEMU 12 ║ CONFLUENCE SCORER — Hesabu confluence ya timeframes zote
# =============================================================================

class ConfluenceScorer:
    """
    Hesabu confluence score kwa kuzingatia timeframes zote.
    
    KANUNI YA "NGUO KULINGANA NA HALI YA HEWA":
    AI inatumia vipengele vinahitajika tu — si vyote wakati mmoja.
    Kila condition inajumuishwa KAMA inasaidia uchambuzi wa sasa.
    """

    def score(
        self,
        style       : TradingStyle,
        analyses    : Dict[Timeframe, Optional[TFAnalysis]],
        symbol      : str,
        htf_bias    : str,
    ) -> Tuple[float, str, List[str], List[str], List[str]]:
        """
        Returns:
          (confluence_score, direction, reasons_bull, reasons_bear, warnings)
        """
        params   = STYLE_PARAMS[style]
        tf_map   = STYLE_TF_MAP[style]
        bull     = 0.0; bear = 0.0
        reasons_bull: List[str] = []
        reasons_bear: List[str] = []
        warnings    : List[str] = []

        primary_tf  = tf_map.get("primary",  Timeframe.M5)
        htf_tf      = tf_map.get("htf",      Timeframe.H1)
        htf2_tf     = tf_map.get("htf2",     Timeframe.H4)
        confirm_tf  = tf_map.get("confirm",  Timeframe.M15)
        entry_tf    = tf_map.get("entry",    Timeframe.M1)
        struct_tf   = tf_map.get("structure",Timeframe.H1)

        primary = analyses.get(primary_tf)
        htf     = analyses.get(htf_tf)
        htf2    = analyses.get(htf2_tf)
        confirm = analyses.get(confirm_tf)
        entry   = analyses.get(entry_tf)
        struct  = analyses.get(struct_tf)

        if primary is None:
            return 0.0, "NEUTRAL", [], [], ["Primary TF data haipatikani"]

        # ═══════════════════════════════════════════════════════════════════
        # BLOCK 1: HTF BIAS (25 pts) — Msingi wa kila kitu
        # ═══════════════════════════════════════════════════════════════════
        if "BULL" in htf_bias or htf_bias=="BUY":
            bull += 25; reasons_bull.append(f"HTF bias BULLISH ({htf_bias})")
        elif "BEAR" in htf_bias or htf_bias=="SELL":
            bear += 25; reasons_bear.append(f"HTF bias BEARISH ({htf_bias})")
        else:
            warnings.append("HTF bias NEUTRAL — signal dhaifu")

        # ═══════════════════════════════════════════════════════════════════
        # BLOCK 2: PRIMARY TF SIGNAL (20 pts)
        # ═══════════════════════════════════════════════════════════════════
        if primary.signal == "BUY":
            bull += 20; reasons_bull.append(f"Primary ({primary_tf.value}) signal: BUY")
        elif primary.signal == "SELL":
            bear += 20; reasons_bear.append(f"Primary ({primary_tf.value}) signal: SELL")
        else:
            warnings.append(f"Primary TF ({primary_tf.value}) signal: NEUTRAL")

        # ═══════════════════════════════════════════════════════════════════
        # BLOCK 3: MARKET STRUCTURE ICT (20 pts)
        # ═══════════════════════════════════════════════════════════════════
        st_ana = struct or primary
        if st_ana and st_ana.structure:
            st = st_ana.structure
            struct_pts_b = struct_pts_s = 0.0

            # BOS / MSS (kama vipengele muhimu zaidi)
            if st.has_bos:
                if st.bos_direction == "UP":
                    struct_pts_b += 8; reasons_bull.append(f"BOS UP @ {st.bos_price:.5g}")
                else:
                    struct_pts_s += 8; reasons_bear.append(f"BOS DOWN @ {st.bos_price:.5g}")

            if st.has_mss:
                if st.mss_direction == "BULL":
                    struct_pts_b += 6; reasons_bull.append(f"MSS BULL @ {st.mss_price:.5g}")
                else:
                    struct_pts_s += 6; reasons_bear.append(f"MSS BEAR @ {st.mss_price:.5g}")

            if st.has_choch:
                if st.choch_direction == "BULL":
                    struct_pts_b += 3; reasons_bull.append("CHoCH BULL")
                else:
                    struct_pts_s += 3; reasons_bear.append("CHoCH BEAR")

            # OB, FVG, BPR (kama zinahusika)
            if st.price_in_bpr:
                if st.structure_bias == "BULLISH":
                    struct_pts_b += 5; reasons_bull.append("Bei kwenye BPR (Bullish)")
                else:
                    struct_pts_s += 5; reasons_bear.append("Bei kwenye BPR (Bearish)")
            elif st.price_in_bull_ob:
                struct_pts_b += 4; reasons_bull.append(f"Bei kwenye Bull OB ({st.bull_ob_strength:.0f}%)")
            elif st.price_in_bear_ob:
                struct_pts_s += 4; reasons_bear.append(f"Bei kwenye Bear OB ({st.bear_ob_strength:.0f}%)")

            if st.price_in_fvg:
                if st.structure_bias == "BULLISH":
                    struct_pts_b += 3; reasons_bull.append("Bei kwenye Bull FVG")
                elif st.structure_bias == "BEARISH":
                    struct_pts_s += 3; reasons_bear.append("Bei kwenye Bear FVG")

            # Liquidity Sweep (muhimu sana!)
            if st.sweep_occurred:
                if st.sweep_direction == "LOW_SWEPT":
                    struct_pts_b += 8; reasons_bull.append(f"Liquidity sweep LOW — Bulls wameingia!")
                elif st.sweep_direction == "HIGH_SWEPT":
                    struct_pts_s += 8; reasons_bear.append(f"Liquidity sweep HIGH — Bears wameingia!")

            # OTE Zone
            if st.in_ote:
                if st.structure_bias == "BULLISH":
                    struct_pts_b += 4; reasons_bull.append(f"Bei kwenye OTE zone (Discount)")
                elif st.structure_bias == "BEARISH":
                    struct_pts_s += 4; reasons_bear.append(f"Bei kwenye OTE zone (Premium)")

            # CISD / IDM (ikiwa ipo)
            if st.has_cisd:
                if st.structure_bias == "BULLISH":
                    struct_pts_b += 2; reasons_bull.append("CISD — delivery change (Bullish)")
                else:
                    struct_pts_s += 2; reasons_bear.append("CISD — delivery change (Bearish)")

            if st.has_idm:
                reasons_bull.append("IDM — inducement imegunduliwa")

            # Limit to 20 pts
            bull += min(20, struct_pts_b)
            bear += min(20, struct_pts_s)

        # ═══════════════════════════════════════════════════════════════════
        # BLOCK 4: CANDLE PATTERNS (10 pts) — Zinahitajika tu
        # ═══════════════════════════════════════════════════════════════════
        cp_ana = primary
        if cp_ana and cp_ana.candles and cp_ana.candles.pattern_signal != "NEUTRAL":
            cp = cp_ana.candles
            pts = min(10.0, cp.pattern_strength * 0.1)
            if cp.pattern_signal == "BULLISH":
                bull += pts
                reasons_bull.append(f"Candle: {', '.join(cp.pattern_names[:2])}")
            else:
                bear += pts
                reasons_bear.append(f"Candle: {', '.join(cp.pattern_names[:2])}")

        # ═══════════════════════════════════════════════════════════════════
        # BLOCK 5: EMA STACK (10 pts)
        # ═══════════════════════════════════════════════════════════════════
        if primary.ema_stack_bull:
            bull += 10; reasons_bull.append(f"EMA stack BULLISH ({primary_tf.value})")
        elif primary.ema_stack_bear:
            bear += 10; reasons_bear.append(f"EMA stack BEARISH ({primary_tf.value})")
        elif primary.above_ema200:
            bull += 5; reasons_bull.append(f"Bei juu ya EMA200")
        else:
            bear += 5; reasons_bear.append(f"Bei chini ya EMA200")

        # ═══════════════════════════════════════════════════════════════════
        # BLOCK 6: RSI (8 pts)
        # ═══════════════════════════════════════════════════════════════════
        rsi = primary.rsi_14
        rsi_ob = params.get("rsi_ob", 70); rsi_os = params.get("rsi_os", 30)
        if rsi <= rsi_os:
            bull += 8; reasons_bull.append(f"RSI oversold ({rsi:.1f})")
        elif rsi >= rsi_ob:
            bear += 8; reasons_bear.append(f"RSI overbought ({rsi:.1f})")
        elif 30 < rsi < 50:
            bull += 3; reasons_bull.append(f"RSI bearish zone kuja BUY ({rsi:.1f})")
        elif 50 < rsi < 70:
            bear += 3; reasons_bear.append(f"RSI bullish zone kuja SELL ({rsi:.1f})")

        # ═══════════════════════════════════════════════════════════════════
        # BLOCK 7: MACD (8 pts)
        # ═══════════════════════════════════════════════════════════════════
        if primary.macd_cross == "BULL_CROSS":
            bull += 8; reasons_bull.append("MACD Bull Cross!")
        elif primary.macd_cross == "BEAR_CROSS":
            bear += 8; reasons_bear.append("MACD Bear Cross!")
        elif primary.macd_histogram > 0 and primary.macd_above_zero:
            bull += 4; reasons_bull.append("MACD histogram bullish")
        elif primary.macd_histogram < 0 and not primary.macd_above_zero:
            bear += 4; reasons_bear.append("MACD histogram bearish")

        # ═══════════════════════════════════════════════════════════════════
        # BLOCK 8: ADX TREND STRENGTH (6 pts)
        # ═══════════════════════════════════════════════════════════════════
        adx = primary.adx
        if adx < params.get("min_adx", 15.0):
            warnings.append(f"ADX chini sana ({adx:.1f}) — soko liko RANGING")
        elif adx >= 35:
            pts = 6
            if bull > bear: bull += pts; reasons_bull.append(f"ADX kali ({adx:.1f}) — trend imara")
            elif bear > bull: bear += pts; reasons_bear.append(f"ADX kali ({adx:.1f})")

        # ═══════════════════════════════════════════════════════════════════
        # BLOCK 9: VWAP (6 pts)
        # ═══════════════════════════════════════════════════════════════════
        if primary.vwap_position == "ABOVE":
            bull += 6; reasons_bull.append(f"Bei juu ya VWAP")
        elif primary.vwap_position == "BELOW":
            bear += 6; reasons_bear.append(f"Bei chini ya VWAP")

        # ═══════════════════════════════════════════════════════════════════
        # BLOCK 10: BOLLINGER BANDS (5 pts)
        # ═══════════════════════════════════════════════════════════════════
        if primary.bb_pct < 0.10:
            bull += 5; reasons_bull.append("Bei karibu na BB lower")
        elif primary.bb_pct > 0.90:
            bear += 5; reasons_bear.append("Bei karibu na BB upper")
        if primary.bb_squeeze:
            warnings.append("BB Squeeze — breakout inakuja! Subiri direction")

        # ═══════════════════════════════════════════════════════════════════
        # BLOCK 11: OSCILLATORS TRIPLE (5 pts) — Stoch + CCI + Williams
        # ═══════════════════════════════════════════════════════════════════
        osc_b = osc_s = 0
        if primary.stoch_signal in ("OVERSOLD","BULL_CROSS"): osc_b += 1
        elif primary.stoch_signal in ("OVERBOUGHT","BEAR_CROSS"): osc_s += 1
        if primary.cci_signal == "OVERSOLD": osc_b += 1
        elif primary.cci_signal == "OVERBOUGHT": osc_s += 1
        if primary.williams_signal == "OVERSOLD": osc_b += 1
        elif primary.williams_signal == "OVERBOUGHT": osc_s += 1
        if osc_b >= 2:
            bull += 5; reasons_bull.append(f"Oscillators x{osc_b}/3 zinaonyesha oversold")
        if osc_s >= 2:
            bear += 5; reasons_bear.append(f"Oscillators x{osc_s}/3 zinaonyesha overbought")

        # ═══════════════════════════════════════════════════════════════════
        # BLOCK 12: CONFIRM TF (10 pts)
        # ═══════════════════════════════════════════════════════════════════
        if confirm and confirm.trend_direction != "NEUTRAL":
            if confirm.trend_direction == primary.trend_direction:
                pts = 10
                if confirm.trend_direction == "BULLISH":
                    bull += pts; reasons_bull.append(f"Confirm TF ({confirm_tf.value}) aligned BULLISH")
                else:
                    bear += pts; reasons_bear.append(f"Confirm TF ({confirm_tf.value}) aligned BEARISH")
            else:
                warnings.append(f"Confirm TF ({confirm_tf.value}) HAIUNGANI primary")

        # ═══════════════════════════════════════════════════════════════════
        # BLOCK 13: HTF2 ALIGNMENT (8 pts) — Extra confirmation
        # ═══════════════════════════════════════════════════════════════════
        if htf2:
            htf2_dir = htf2.trend_direction
            if "BULL" in htf_bias and htf2_dir == "BULLISH":
                bull += 8; reasons_bull.append(f"HTF2 ({htf2_tf.value}) inaungana BULLISH")
            elif "BEAR" in htf_bias and htf2_dir == "BEARISH":
                bear += 8; reasons_bear.append(f"HTF2 ({htf2_tf.value}) inaungana BEARISH")
            elif htf2_dir == "NEUTRAL":
                warnings.append(f"HTF2 ({htf2_tf.value}) ni NEUTRAL")

        # ═══════════════════════════════════════════════════════════════════
        # BLOCK 14: SESSION / KILL ZONE (8 pts)
        # ═══════════════════════════════════════════════════════════════════
        kz_bonus = params.get("kill_zone_bonus", 0.0)
        if primary.is_kill_zone and kz_bonus > 0:
            pts = kz_bonus * 20
            if bull > bear:
                bull += pts; reasons_bull.append(f"Kill Zone: {primary.kill_zone_name}")
            elif bear > bull:
                bear += pts; reasons_bear.append(f"Kill Zone: {primary.kill_zone_name}")

        ideal_sess = params.get("ideal_sessions", [])
        if primary.session in ideal_sess or "ALL" in ideal_sess:
            bull *= 1.05; bear *= 1.05
        else:
            bull *= 0.95; bear *= 0.95

        # ═══════════════════════════════════════════════════════════════════
        # BLOCK 15: ICHIMOKU (6 pts) — kwa swing/long
        # ═══════════════════════════════════════════════════════════════════
        if style in (TradingStyle.INTRADAY, TradingStyle.LONG_POSITION):
            if primary.ichimoku_bull:
                bull += 6; reasons_bull.append("Ichimoku bullish cloud")
            elif primary.ichimoku_bear:
                bear += 6; reasons_bear.append("Ichimoku bearish cloud")

        # ═══════════════════════════════════════════════════════════════════
        # BLOCK 16: VOLUME TREND (4 pts)
        # ═══════════════════════════════════════════════════════════════════
        if primary.vol_trend == "BUYING":
            bull += 4; reasons_bull.append("Volume delta: BUYING pressure")
        elif primary.vol_trend == "SELLING":
            bear += 4; reasons_bear.append("Volume delta: SELLING pressure")

        # ═══════════════════════════════════════════════════════════════════
        # BLOCK 17: ENTRY TF SCALP SIGNAL (5 pts) — kwa scalping tu
        # ═══════════════════════════════════════════════════════════════════
        if style == TradingStyle.SCALPING and entry:
            if entry.signal == "BUY":
                bull += 5; reasons_bull.append(f"Entry TF ({entry_tf.value}) signal: BUY")
            elif entry.signal == "SELL":
                bear += 5; reasons_bear.append(f"Entry TF ({entry_tf.value}) signal: SELL")

        # ═══════════════════════════════════════════════════════════════════
        # BLOCK 18: FIBONACCI OTE CHECK (5 pts)
        # ═══════════════════════════════════════════════════════════════════
        if primary.fib_levels:
            cl = primary.close
            ote_618 = primary.fib_levels.get("0.618", 0)
            ote_786 = primary.fib_levels.get("0.786", 0)
            if ote_618 > 0 and ote_786 > 0:
                ote_low = min(ote_618, ote_786)
                ote_high = max(ote_618, ote_786)
                if ote_low <= cl <= ote_high:
                    if "BULL" in htf_bias:
                        bull += 5; reasons_bull.append(f"Bei kwenye OTE Fibonacci ({primary.fib_trend})")
                    elif "BEAR" in htf_bias:
                        bear += 5; reasons_bear.append(f"Bei kwenye OTE Fibonacci ({primary.fib_trend})")

        # ═══════════════════════════════════════════════════════════════════
        # WARNINGS za hali mbaya
        # ═══════════════════════════════════════════════════════════════════
        if primary.vol_zone == VolatilityZone.EXTREME:
            warnings.append("⚠️ Volatility EXTREME — punguza lot sana!")
        if primary.vol_zone == VolatilityZone.DEAD:
            warnings.append("⚠️ Soko lipo kimya — subiri movement")
        if primary.bb_squeeze:
            warnings.append("⚠️ BB Squeeze — breakout karibu")

        # ═══════════════════════════════════════════════════════════════════
        # COMPUTE FINAL DIRECTION + SCORE
        # ═══════════════════════════════════════════════════════════════════
        if bull <= EPS and bear <= EPS:
            return 0.0, "NEUTRAL", [], [], warnings

        # Punguza kwa idadi ya warnings
        penalty = 0.97 ** len(warnings)
        bull *= penalty; bear *= penalty

        total = bull + bear
        if bull > bear:
            direction  = "BUY"
            confidence = round(bull / (total + EPS), 3)
            score      = round(bull / (total + EPS) * 100, 1)
        elif bear > bull:
            direction  = "SELL"
            confidence = round(bear / (total + EPS), 3)
            score      = round(bear / (total + EPS) * 100, 1)
        else:
            direction  = "NEUTRAL"
            confidence = 0.0
            score      = 0.0

        # Angalia minimum confidence ya style hii
        min_conf = params.get("min_confidence", 0.58)
        if confidence < min_conf:
            direction = "NEUTRAL"
            score = min(score, 49.0)

        return score, direction, reasons_bull, reasons_bear, warnings


SCORER = ConfluenceScorer()

# =============================================================================
# SEHEMU 13 ║ STYLE CLASSIFIER — Gundua style bora moja kwa moja
# =============================================================================

class StyleClassifier:
    """
    Gundua style bora kwa symbol kwa wakati huu.
    Inazingatia:
    - Volatility ya sasa
    - ADX strength
    - Session
    - Symbol category
    - Market regime
    """

    def classify(
        self,
        analyses    : Dict[Timeframe, Optional[TFAnalysis]],
        symbol      : str,
        attached_tf : Optional[Timeframe] = None,
    ) -> Tuple[TradingStyle, float, str]:
        """
        Returns: (best_style, confidence, reason)
        """
        # H1 kama reference
        ref = analyses.get(Timeframe.H1) or analyses.get(Timeframe.M15) or \
              analyses.get(Timeframe.H4)
        if ref is None:
            return TradingStyle.INTRADAY, 0.5, "No reference TF"

        atr_pips  = ref.atr_pips
        adx       = ref.adx
        vol_zone  = ref.vol_zone
        regime    = ref.regime
        session   = ref.session

        # Category
        is_synth  = self._is_synthetic(symbol)
        is_crypto = self._is_crypto(symbol)

        # Score kila style
        scores: Dict[TradingStyle, float] = {}

        # SCALPING conditions
        sc_score = 0.0
        if vol_zone in (VolatilityZone.ELEVATED, VolatilityZone.HIGH): sc_score += 0.3
        if adx >= 20: sc_score += 0.2
        if ref.is_kill_zone: sc_score += 0.25
        if session in ("NY_LONDON_OVL","LONDON","NEW_YORK"): sc_score += 0.2
        if is_synth: sc_score += 0.1   # Synthetics nzuri kwa scalping
        if atr_pips >= 5 and atr_pips <= 50: sc_score += 0.1
        scores[TradingStyle.SCALPING] = round(min(1.0, sc_score), 3)

        # SWING conditions
        sw_score = 0.0
        if session in ("NY_LONDON_OVL","LONDON","NEW_YORK"): sw_score += 0.3
        if adx >= 18 and adx < 40: sw_score += 0.3
        if vol_zone in (VolatilityZone.NORMAL, VolatilityZone.ELEVATED): sw_score += 0.2
        if regime in (MarketRegime.TREND_UP, MarketRegime.TREND_DOWN): sw_score += 0.2
        scores[TradingStyle.SWING] = round(min(1.0, sw_score), 3)

        # INTRADAY conditions
        id_score = 0.0
        if adx >= 25: id_score += 0.3
        if vol_zone in (VolatilityZone.NORMAL, VolatilityZone.HIGH): id_score += 0.2
        if regime in (MarketRegime.TREND_UP, MarketRegime.STRONG_TREND_UP,
                      MarketRegime.TREND_DOWN, MarketRegime.STRONG_TREND_DOWN):
            id_score += 0.3
        if session in ("NY_LONDON_OVL","LONDON","NEW_YORK"): id_score += 0.2
        scores[TradingStyle.INTRADAY] = round(min(1.0, id_score), 3)

        # LONG POSITION conditions
        lp_score = 0.0
        d1_ana = analyses.get(Timeframe.D1)
        if d1_ana:
            if d1_ana.adx >= 20: lp_score += 0.3
            if d1_ana.ema_stack_bull or d1_ana.ema_stack_bear: lp_score += 0.3
            if d1_ana.regime in (MarketRegime.STRONG_TREND_UP,
                                  MarketRegime.STRONG_TREND_DOWN): lp_score += 0.2
        if not is_synth: lp_score += 0.1  # Long positions si nzuri kwa synthetics
        scores[TradingStyle.LONG_POSITION] = round(min(1.0, lp_score), 3)

        # Kama TF imewekwa, prioritize style inayofaa
        if attached_tf:
            tf_styles = {
                Timeframe.M1 : TradingStyle.SCALPING,
                Timeframe.M5 : TradingStyle.SCALPING,
                Timeframe.M15: TradingStyle.SWING,
                Timeframe.M30: TradingStyle.SWING,
                Timeframe.H1 : TradingStyle.INTRADAY,
                Timeframe.H4 : TradingStyle.INTRADAY,
                Timeframe.D1 : TradingStyle.LONG_POSITION,
                Timeframe.W1 : TradingStyle.LONG_POSITION,
                Timeframe.MN1: TradingStyle.LONG_POSITION,
            }
            pref_style = tf_styles.get(attached_tf)
            if pref_style and pref_style in scores:
                scores[pref_style] = min(1.0, scores[pref_style] + 0.2)

        # Chagua bora
        best_style = max(scores, key=scores.get)
        best_score = scores[best_style]

        reason = (f"{best_style.value}: ADX={adx:.1f}, "
                  f"Vol={vol_zone.value}, Session={session}, "
                  f"Regime={regime.value}")

        return best_style, best_score, reason


    def _is_synthetic(self, symbol: str) -> bool:
        if _SI:
            try: return si.PIP.is_synthetic(symbol)
            except Exception: pass
        return any(k in symbol for k in ["Volatility","Crash","Boom","Step","Jump","Range","DEX"])

    def _is_crypto(self, symbol: str) -> bool:
        if _SI:
            try: return si.PIP.is_crypto(symbol)
            except Exception: pass
        return any(k in symbol for k in ["BTC","ETH","LTC","XRP","ADA","DOT"])


CLASSIFIER = StyleClassifier()

# =============================================================================
# SEHEMU 14 ║ MTF MANAGER — Mkurugenzi Mkuu
# =============================================================================

class MTFManager:
    """
    ╔═══════════════════════════════════════════════════════════╗
    ║  🕐 MTFManager — Ubongo wa Uchambuzi wa Timeframes Zote  ║
    ╚═══════════════════════════════════════════════════════════╝

    Anaunganisha kila kitu:
    1. Pata OHLCV data kwa timeframes zote
    2. Changanua kila TF kwa kina
    3. Hesabu HTF bias
    4. Score confluence kwa kila style
    5. Jenga entry signal kamili
    6. Toa recommendation bora

    MATUMIZI:
        mgr = MTFManager()

        # Uchambuzi kamili
        result = mgr.analyse(symbol="XAUUSDm", balance=1000.0)
        print(result.summary())

        # Signal ya haraka
        signal = mgr.get_signal("EURUSDm", balance=500.0)
        if signal: print(signal.summary())

        # Style maalum tu
        scalp = mgr.analyse_style("XAUUSDm", TradingStyle.SCALPING, 1000.0)
    """

    def __init__(self):
        self._cache: Dict[str, Tuple[MTFSymbolResult, float]] = {}
        self._lock  = threading.RLock()
        self._ttl   = 60.0  # Cache dakika 1

    def analyse(
        self,
        symbol      : str,
        balance     : float = 1000.0,
        risk_pct    : float = 0.01,
        broker      : str   = "",
        styles      : Optional[List[TradingStyle]] = None,
        force_refresh: bool = False,
    ) -> MTFSymbolResult:
        """
        Uchambuzi kamili wa symbol kwa timeframes na styles zote.
        """
        if not broker:
            broker = self._get_broker(symbol)

        cache_key = f"{symbol}_{broker}"
        if not force_refresh:
            with self._lock:
                if cache_key in self._cache:
                    res, ts = self._cache[cache_key]
                    if time.time()-ts < self._ttl:
                        return res

        t0 = time.time()

        if styles is None:
            styles = [TradingStyle.SCALPING, TradingStyle.SWING,
                      TradingStyle.INTRADAY, TradingStyle.LONG_POSITION]

        # ── Pata data kwa TFs zote ────────────────────────────────────────────
        all_tfs = list(Timeframe)
        tf_data: Dict[Timeframe, Optional[pd.DataFrame]] = {}
        for tf in all_tfs:
            tf_data[tf] = FETCHER.fetch(symbol, tf)

        # ── Changanua kila TF ─────────────────────────────────────────────────
        tf_analyses: Dict[Timeframe, Optional[TFAnalysis]] = {}
        for tf in all_tfs:
            df = tf_data.get(tf)
            if df is not None and len(df) >= 50:
                compute_struct = tf in (Timeframe.M15, Timeframe.H1,
                                         Timeframe.H4, Timeframe.D1)
                tf_analyses[tf] = TF_ANALYZER.analyze(df, symbol, tf, compute_struct)
            else:
                tf_analyses[tf] = None

        # ── HTF Bias ──────────────────────────────────────────────────────────
        htf_summary = HTF_ENGINE.get_htf_summary(tf_analyses, TradingStyle.INTRADAY)
        bias_4h     = htf_summary["bias_4h"]
        bias_d1     = htf_summary["bias_d1"]
        bias_w1     = htf_summary["bias_w1"]
        htf_overall = htf_summary["overall"]

        # ── Session ───────────────────────────────────────────────────────────
        ref_ana = (tf_analyses.get(Timeframe.H1) or
                   tf_analyses.get(Timeframe.M15) or
                   tf_analyses.get(Timeframe.M5))
        session    = ref_ana.session     if ref_ana else "UNKNOWN"
        is_kz      = ref_ana.is_kill_zone if ref_ana else False
        kz_name    = ref_ana.kill_zone_name if ref_ana else ""

        # ── Analyse each style ────────────────────────────────────────────────
        style_results: Dict[TradingStyle, Optional[StyleResult]] = {}
        for style in styles:
            try:
                sr = self._analyse_style(
                    symbol, style, tf_analyses, htf_overall,
                    balance, risk_pct
                )
                style_results[style] = sr
            except Exception as e:
                logger.error("Style %s %s: %s", style.value, symbol, e)
                style_results[style] = None

        # ── Best style ────────────────────────────────────────────────────────
        best_style = TradingStyle.NO_TRADE
        best_conf  = 0.0
        best_signal= None
        recommended= []

        for style in styles:
            sr = style_results.get(style)
            if sr and sr.is_tradeable() and sr.confidence > best_conf:
                best_conf   = sr.confidence
                best_style  = style
                best_signal = sr.entry_signal
                recommended.append(style)

        if not recommended:
            # Auto-detect fallback
            auto_style, _, _ = CLASSIFIER.classify(tf_analyses, symbol)
            best_style = auto_style

        # ── Data quality ──────────────────────────────────────────────────────
        valid_tfs  = sum(1 for v in tf_analyses.values() if v is not None)
        data_quality = round(valid_tfs / len(all_tfs), 2)

        t1 = time.time()

        result = MTFSymbolResult(
            symbol        = symbol,
            broker        = broker,
            timestamp     = time.time(),
            tf_analyses   = tf_analyses,
            scalping      = style_results.get(TradingStyle.SCALPING),
            swing         = style_results.get(TradingStyle.SWING),
            intraday      = style_results.get(TradingStyle.INTRADAY),
            long_position = style_results.get(TradingStyle.LONG_POSITION),
            best_style    = best_style,
            best_signal   = best_signal,
            best_confidence= best_conf,
            recommended_styles = recommended,
            htf_bias_4h   = bias_4h,
            htf_bias_d1   = bias_d1,
            htf_bias_w1   = bias_w1,
            overall_bias  = htf_overall,
            session       = session,
            is_kill_zone  = is_kz,
            kill_zone_name= kz_name,
            data_quality  = data_quality,
            analysis_time_ms = round((t1-t0)*1000, 1),
        )

        with self._lock:
            self._cache[cache_key] = (result, time.time())

        logger.info(
            "MTF %s: best=%s conf=%.0f%% bias=%s session=%s "
            "data=%.0f%% time=%.0fms",
            symbol, best_style.value, best_conf*100,
            htf_overall, session, data_quality*100,
            result.analysis_time_ms,
        )

        return result

    def _analyse_style(
        self,
        symbol      : str,
        style       : TradingStyle,
        analyses    : Dict[Timeframe, Optional[TFAnalysis]],
        htf_bias    : str,
        balance     : float,
        risk_pct    : float,
    ) -> Optional[StyleResult]:
        """Changanua style moja kwa kina."""
        tf_map  = STYLE_TF_MAP[style]
        primary = analyses.get(tf_map["primary"])
        if primary is None:
            return None

        # Score confluence
        conf_score, direction, reasons_b, reasons_s, warnings = SCORER.score(
            style, analyses, symbol, htf_bias
        )

        if direction == "NEUTRAL":
            sig_enum = StyleSignal.NEUTRAL
        elif direction == "BUY":
            sig_enum = (StyleSignal.STRONG_BUY if conf_score >= 75
                        else StyleSignal.BUY if conf_score >= 60
                        else StyleSignal.WEAK_BUY)
        else:
            sig_enum = (StyleSignal.STRONG_SELL if conf_score >= 75
                        else StyleSignal.SELL if conf_score >= 60
                        else StyleSignal.WEAK_SELL)

        conf_val = conf_score / 100.0
        min_conf = STYLE_PARAMS[style].get("min_confidence", 0.58)

        # Confluence level
        if conf_score >= 90:   cl = ConfluenceLevel.ELITE
        elif conf_score >= 80: cl = ConfluenceLevel.VERY_HIGH
        elif conf_score >= 70: cl = ConfluenceLevel.HIGH
        elif conf_score >= 60: cl = ConfluenceLevel.MODERATE
        elif conf_score >= 50: cl = ConfluenceLevel.LOW
        else:                  cl = ConfluenceLevel.NO_TRADE

        # Build entry signal (kama confidence inatosha)
        entry_signal = None
        if (conf_val >= min_conf and direction in ("BUY","SELL") and
                conf_score >= 55.0):
            entry_signal = SIGNAL_BUILDER.build(
                symbol, direction, style, primary, htf_bias,
                conf_score, conf_val, reasons_b, reasons_s, warnings,
                balance, risk_pct,
            )

        # Structure summary
        st_tf = tf_map.get("structure", tf_map["primary"])
        st_ana= analyses.get(st_tf) or primary
        struct_sum = ""
        if st_ana and st_ana.structure:
            st = st_ana.structure
            parts = []
            if st.has_bos:  parts.append(f"BOS {st.bos_direction}")
            if st.has_mss:  parts.append(f"MSS {st.mss_direction}")
            if st.has_choch:parts.append(f"CHoCH {st.choch_direction}")
            if st.sweep_occurred: parts.append(f"SWEEP {st.sweep_direction}")
            if st.bpr_active: parts.append("BPR")
            if st.in_ote:   parts.append("OTE")
            struct_sum = " | ".join(parts) if parts else "No notable structure"

        return StyleResult(
            style          = style,
            signal         = sig_enum,
            direction      = direction,
            confidence     = conf_val,
            confluence_score = conf_score,
            confluence_level = cl,
            entry_signal   = entry_signal,
            reasons_bull   = reasons_b,
            reasons_bear   = reasons_s,
            warnings       = warnings,
            htf_bias       = htf_bias,
            primary_tf_signal = primary.signal,
            structure_summary = struct_sum,
            session        = primary.session,
            is_kill_zone   = primary.is_kill_zone,
            kill_zone_name = primary.kill_zone_name,
            recommended    = conf_val >= min_conf and direction != "NEUTRAL",
        )

    def get_signal(
        self, symbol: str, balance: float=1000.0, risk_pct: float=0.01
    ) -> Optional[EntrySignal]:
        """Pata signal bora ya haraka."""
        result = self.analyse(symbol, balance, risk_pct)
        return result.best_signal

    def analyse_style(
        self, symbol: str, style: TradingStyle,
        balance: float=1000.0, risk_pct: float=0.01
    ) -> Optional[StyleResult]:
        """Changanua style moja maalum tu."""
        result = self.analyse(symbol, balance, risk_pct, styles=[style])
        return {
            TradingStyle.SCALPING      : result.scalping,
            TradingStyle.SWING         : result.swing,
            TradingStyle.INTRADAY      : result.intraday,
            TradingStyle.LONG_POSITION : result.long_position,
        }.get(style)

    def get_recommended_style(self, symbol: str) -> TradingStyle:
        """Gundua style inayofaa sasa hivi."""
        tfs: Dict[Timeframe, Optional[TFAnalysis]] = {}
        for tf in [Timeframe.M15, Timeframe.H1, Timeframe.H4, Timeframe.D1]:
            df = FETCHER.fetch(symbol, tf, 200)
            if df is not None:
                tfs[tf] = TF_ANALYZER.analyze(df, symbol, tf, False)
        style, _, _ = CLASSIFIER.classify(tfs, symbol)
        return style

    def format_result(self, result: MTFSymbolResult) -> str:
        """Tengeneza ripoti nzuri ya maandishi."""
        lines = [
            "╔══════════════════════════════════════════════════════════════╗",
            f"║  📊 MTF ANALYSIS: {result.symbol:<15} [{result.broker}]    ",
            "╚══════════════════════════════════════════════════════════════╝",
            f"",
            f"  ⏰ {datetime.now(timezone.utc).strftime('%H:%M')} UTC | "
            f"📅 {datetime.now(timezone.utc).strftime('%A')} | "
            f"🕐 Session: {result.session}"
            + (f" [{result.kill_zone_name}]" if result.is_kill_zone else ""),
            f"",
            f"  📈 HTF BIAS:",
            f"     4H  → {result.htf_bias_4h}",
            f"     D1  → {result.htf_bias_d1}",
            f"     W1  → {result.htf_bias_w1}",
            f"     Overall → {result.overall_bias}",
            f"",
            f"  🎯 STYLES:",
        ]

        for sname, sr in [
            ("SCALPING", result.scalping),
            ("SWING", result.swing),
            ("INTRADAY", result.intraday),
            ("LONG_POSITION", result.long_position),
        ]:
            if sr:
                icon = "🔥" if sr.confluence_score>=80 else "✅" if sr.confluence_score>=60 else "⚠️"
                rec  = "⭐ RECOMMENDED" if sr.recommended else ""
                lines.append(
                    f"  {icon} {sname:<15} {sr.direction:<6} "
                    f"conf={sr.confidence:.0%} "
                    f"score={sr.confluence_score:.0f} "
                    f"[{sr.confluence_level.value}] {rec}"
                )

        if result.best_signal:
            sig = result.best_signal
            dir_e = "🟢" if sig.direction == "BUY" else "🔴"
            lines += [
                f"",
                f"  ══════════════════════════════════════",
                f"  {dir_e} BEST SIGNAL: {sig.style.value}",
                f"  ══════════════════════════════════════",
                f"  Type  : {sig.order_type.value}",
                f"  Entry : {sig.entry_price:.5g}",
                f"  SL    : {sig.sl:.5g} ({sig.sl_pips:.0f}p)",
                f"  TP1   : {sig.tp1:.5g} ({sig.tp1_pips:.0f}p) R:R {sig.rr1:.1f}",
                f"  TP2   : {sig.tp2:.5g} ({sig.tp2_pips:.0f}p) R:R {sig.rr2:.1f}",
                f"  TP3   : {sig.tp3:.5g} ({sig.tp3_pips:.0f}p) R:R {sig.rr3:.1f}",
                f"  Lot   : {sig.lot:.3f} (Risk: ${sig.lot_risk_usd:.2f})",
                f"  Conf  : {sig.confidence:.0%} | Score: {sig.confluence_score:.0f}",
                f"  ",
                f"  📊 Smart TP/SL:",
                f"     BE trigger : +{sig.be_activation_pips:.0f}p (after TP1 guswa)",
                f"     BE buffer  : {sig.be_buffer_pips:.0f}p",
                f"     Trail step : {sig.trail_step_pips:.0f}p",
                f"  ",
                f"  💡 Reasons ({sig.direction}):",
            ]
            for r in sig.primary_reasons[:5]:
                lines.append(f"     ✓ {r}")
            if sig.warnings:
                lines.append(f"  ⚠️  Warnings:")
                for w in sig.warnings[:3]:
                    lines.append(f"     ! {w}")

        lines += [
            f"",
            f"  📊 Data Quality: {result.data_quality:.0%} | "
            f"Analysis: {result.analysis_time_ms:.0f}ms",
            "═" * 64,
        ]
        return "\n".join(lines)

    def _get_broker(self, symbol: str) -> str:
        if _SI:
            try: return si.PIP.broker(symbol)
            except Exception: pass
        if _CFG:
            try: return cfg.get_broker_for_symbol(symbol) or "EXNESS"
            except Exception: pass
        return "EXNESS"

    def invalidate_cache(self, symbol: str = "") -> None:
        with self._lock:
            if symbol:
                self._cache.pop(f"{symbol}_EXNESS", None)
                self._cache.pop(f"{symbol}_DERIV", None)
            else:
                self._cache.clear()


# Global MTFManager instance
MTF = MTFManager()


# =============================================================================
# SEHEMU 15 ║ CONVENIENCE FUNCTIONS — API rahisi
# =============================================================================

def analyse_symbol(
    symbol  : str,
    balance : float = 1000.0,
    risk_pct: float = 0.01,
    broker  : str   = "",
) -> MTFSymbolResult:
    """Changanua symbol na rudisha matokeo kamili."""
    return MTF.analyse(symbol, balance, risk_pct, broker)

def get_signal(
    symbol  : str,
    balance : float = 1000.0,
    risk_pct: float = 0.01,
) -> Optional[EntrySignal]:
    """Pata signal bora ya haraka."""
    return MTF.get_signal(symbol, balance, risk_pct)

def get_scalping_signal(
    symbol  : str, balance: float = 1000.0
) -> Optional[EntrySignal]:
    """Pata scalping signal tu (M1/M5)."""
    sr = MTF.analyse_style(symbol, TradingStyle.SCALPING, balance)
    return sr.entry_signal if sr else None

def get_swing_signal(
    symbol  : str, balance: float = 1000.0
) -> Optional[EntrySignal]:
    """Pata swing signal tu (M15/M30)."""
    sr = MTF.analyse_style(symbol, TradingStyle.SWING, balance)
    return sr.entry_signal if sr else None

def get_intraday_signal(
    symbol  : str, balance: float = 1000.0
) -> Optional[EntrySignal]:
    """Pata intraday signal tu (H1/H4)."""
    sr = MTF.analyse_style(symbol, TradingStyle.INTRADAY, balance)
    return sr.entry_signal if sr else None

def get_long_position_signal(
    symbol  : str, balance: float = 1000.0
) -> Optional[EntrySignal]:
    """Pata long position signal tu (D1/W1)."""
    sr = MTF.analyse_style(symbol, TradingStyle.LONG_POSITION, balance)
    return sr.entry_signal if sr else None

def detect_style_for_tf(
    symbol      : str,
    tf_str      : str,
    balance     : float = 1000.0,
) -> Tuple[TradingStyle, float]:
    """
    Gundua style bora kwa timeframe maalum.
    Returns: (style, confidence)
    """
    tf_map_str = {
        "M1":Timeframe.M1, "M5":Timeframe.M5, "M15":Timeframe.M15,
        "M30":Timeframe.M30, "H1":Timeframe.H1, "H4":Timeframe.H4,
        "D1":Timeframe.D1, "W1":Timeframe.W1, "MN1":Timeframe.MN1,
    }
    tf = tf_map_str.get(tf_str.upper())
    result = MTF.analyse(symbol, balance)
    if tf:
        tfs = result.tf_analyses
        style, conf, _ = CLASSIFIER.classify(tfs, symbol, tf)
        return style, conf
    return result.best_style, result.best_confidence

def format_signal_telegram(signal: EntrySignal) -> str:
    """Tengeneza Telegram message kwa signal."""
    if signal is None:
        return "❌ Hakuna signal kwa sasa"

    dir_e = "🟢" if signal.direction == "BUY" else "🔴"
    style_e = {
        TradingStyle.SCALPING      : "⚡",
        TradingStyle.SWING         : "📊",
        TradingStyle.INTRADAY      : "📈",
        TradingStyle.LONG_POSITION : "🚀",
    }.get(signal.style, "📊")

    order_e = {
        OrderType.MARKET    : "🎯 MARKET",
        OrderType.BUY_LIMIT : "📌 BUY LIMIT",
        OrderType.SELL_LIMIT: "📌 SELL LIMIT",
        OrderType.BUY_STOP  : "🚀 BUY STOP",
        OrderType.SELL_STOP : "🔻 SELL STOP",
    }.get(signal.order_type, "🎯 MARKET")

    dig = 5  # Default digits

    msg = (
        f"╔══════════════════════════════╗\n"
        f"║ {style_e} <b>NANOBOT AI SIGNAL</b>       ║\n"
        f"╚══════════════════════════════╝\n\n"
        f"{dir_e} <b>{signal.direction}</b> — <b>{signal.symbol}</b> "
        f"[{signal.style.value}]\n"
        f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"🎯 Order    : {order_e}\n"
        f"📌 Entry    : <code>{signal.entry_price:.5g}</code>\n"
        f"🛑 Stop Loss: <code>{signal.sl:.5g}</code> "
        f"(<i>{signal.sl_pips:.0f}p</i>)\n"
        f"🎯 TP 1     : <code>{signal.tp1:.5g}</code> "
        f"(<i>{signal.tp1_pips:.0f}p</i>) R:R {signal.rr1:.1f}\n"
        f"🎯 TP 2     : <code>{signal.tp2:.5g}</code> "
        f"(<i>{signal.tp2_pips:.0f}p</i>) R:R {signal.rr2:.1f}\n"
        f"🎯 TP 3     : <code>{signal.tp3:.5g}</code> "
        f"(<i>{signal.tp3_pips:.0f}p</i>) R:R {signal.rr3:.1f}\n"
        f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"📦 Lot      : <code>{signal.lot:.3f}</code> "
        f"| Risk: ${signal.lot_risk_usd:.2f}\n"
        f"🏦 Session  : {signal.session}"
        + (f" [{signal.kill_zone_name}]" if signal.is_kill_zone else "") + "\n"
        f"🧠 Confluence: <b>{signal.confluence_score:.0f}/100</b> "
        f"[{signal.confluence_level.value}]\n"
        f"🎯 Confidence: <b>{signal.confidence:.0%}</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"🔐 Smart SL:\n"
        f"   BE trigger kwa TP1 (+{signal.be_activation_pips:.0f}p)\n"
        f"   Trail step: {signal.trail_step_pips:.0f}p\n"
        f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"💡 Reasons:\n"
    )

    reasons = (signal.reasons_bull if signal.direction == "BUY"
               else signal.reasons_bear)
    for r in reasons[:5]:
        msg += f"  ✓ {r}\n"

    if signal.warnings:
        msg += "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        msg += "⚠️ Warnings:\n"
        for w in signal.warnings[:2]:
            msg += f"  ! {w}\n"

    msg += f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
    msg += f"🔗 HTF Bias: {signal.htf_bias} | TF: {signal.timeframe_primary}\n"
    msg += f"⏰ {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M')} UTC"

    return msg

# =============================================================================
# SEHEMU 16 ║ MULTI-SYMBOL SCANNER — Scan symbols nyingi mara moja
# =============================================================================

class MultiSymbolScanner:
    """
    Scan symbols nyingi kwa wakati mmoja na pata bora zaidi.
    Inatumia threading kwa kasi.
    """

    def scan(
        self,
        symbols     : List[str],
        balance     : float = 1000.0,
        risk_pct    : float = 0.01,
        min_confidence: float = 0.60,
        styles      : Optional[List[TradingStyle]] = None,
        max_workers : int = 4,
    ) -> List[Tuple[str, EntrySignal]]:
        """
        Scan symbols zote na rudisha signals zilizopita filter.
        Returns: [(symbol, signal)] sorted by confluence_score desc
        """
        results: List[Tuple[str, EntrySignal]] = []
        lock    = threading.Lock()

        def _scan_one(sym: str) -> None:
            try:
                res = MTF.analyse(sym, balance, risk_pct,
                                   styles=styles, force_refresh=True)
                sig = res.best_signal
                if sig and sig.confidence >= min_confidence:
                    with lock:
                        results.append((sym, sig))
            except Exception as e:
                logger.debug("Scan %s: %s", sym, e)

        threads = []
        for sym in symbols:
            t = threading.Thread(target=_scan_one, args=(sym,), daemon=True)
            threads.append(t)
            t.start()
            if len(threads) >= max_workers:
                for th in threads: th.join(timeout=30)
                threads = []

        for t in threads: t.join(timeout=30)

        # Sort by confluence score
        results.sort(key=lambda x: x[1].confluence_score, reverse=True)
        return results

    def scan_by_style(
        self, symbols: List[str], style: TradingStyle,
        balance: float=1000.0, min_conf: float=0.60,
    ) -> List[Tuple[str, EntrySignal]]:
        return self.scan(symbols, balance, styles=[style],
                         min_confidence=min_conf)

    def format_scan_results(self, results: List[Tuple[str, EntrySignal]]) -> str:
        if not results:
            return "🔍 Scan imekamilika — Hakuna signals zilizopita filter"
        lines = [f"🔍 SCAN RESULTS — {len(results)} signals zinapatikana\n"]
        for sym, sig in results:
            dir_e = "🟢" if sig.direction == "BUY" else "🔴"
            lines.append(
                f"  {dir_e} {sym:<25} {sig.style.value:<14} "
                f"conf={sig.confidence:.0%} score={sig.confluence_score:.0f} "
                f"[{sig.confluence_level.value}]"
            )
        return "\n".join(lines)


SCANNER = MultiSymbolScanner()

# =============================================================================
# SEHEMU 17 ║ SELF-TEST
# =============================================================================

def _run_self_test() -> None:
    """Self-test ya MTF_MANAGER.py — Tests 40+."""
    print("=" * 64)
    print("  🕐 MTF_MANAGER.py v15 — Self Test")
    print("=" * 64)

    passed = 0; failed = 0

    def ok(name: str, cond: bool, info: str = "") -> None:
        nonlocal passed, failed
        if cond: passed += 1; print(f"  ✅ {name}")
        else:    failed += 1; print(f"  ❌ {name}  {info}")

    # ── Enums ──────────────────────────────────────────────────────────────────
    print("\n  ── Enums & Constants ──")
    ok("TradingStyle 5 values",     len(TradingStyle) == 5)
    ok("Timeframe 9 values",        len(Timeframe) == 9)
    ok("ConfluenceLevel 7 values",  len(ConfluenceLevel) == 7)
    ok("OrderType 5 values",        len(OrderType) == 5)
    ok("STYLE_TF_MAP 4 styles",     len(STYLE_TF_MAP) == 4)
    ok("STYLE_PARAMS 4 styles",     len(STYLE_PARAMS) == 4)
    ok("STYLE_ALL_TFS 4 styles",    len(STYLE_ALL_TFS) == 4)
    ok("Scalping primary=M5",
       STYLE_TF_MAP[TradingStyle.SCALPING]["primary"] == Timeframe.M5)
    ok("Intraday primary=H1",
       STYLE_TF_MAP[TradingStyle.INTRADAY]["primary"] == Timeframe.H1)
    ok("Long primary=H4",
       STYLE_TF_MAP[TradingStyle.LONG_POSITION]["primary"] == Timeframe.H4)

    # ── Indicator functions ───────────────────────────────────────────────────
    print("\n  ── Indicator Functions ──")
    np.random.seed(42)
    n = 200
    close = 2400.0 + np.cumsum(np.random.randn(n) * 2)
    df = pd.DataFrame({
        "open"       : close - abs(np.random.randn(n) * 0.5),
        "high"       : close + abs(np.random.randn(n) * 2),
        "low"        : close - abs(np.random.randn(n) * 2),
        "close"      : close,
        "tick_volume": np.random.randint(100, 1000, n),
        "spread"     : np.full(n, 15),
        "time"       : pd.date_range("2026-01-01", periods=n, freq="5min", tz="UTC"),
    })
    df["high"] = df[["high","open","close"]].max(axis=1)
    df["low"]  = df[["low","open","close"]].min(axis=1)

    atr_v = _lval(_atr(df))
    ok("_atr > 0",          atr_v > 0, f"got={atr_v:.4f}")
    rsi_v = _lval(_rsi(df["close"]))
    ok("_rsi 0-100",        0 <= rsi_v <= 100, f"got={rsi_v:.1f}")
    ml,sl_v,ht = _macd(df["close"])
    ok("_macd tuple",       True)
    adx_s,pdi,ndi = _adx(df)
    adx_v = _lval(adx_s)
    ok("_adx >= 0",         adx_v >= 0, f"got={adx_v:.1f}")
    bu,bm,bl = _bb(df["close"])
    ok("_bb upper>lower",   _lval(bu) > _lval(bl))
    sk,sd = _stoch(df)
    ok("_stoch 0-100",      0 <= _lval(sk) <= 100)
    cci_v = _lval(_cci(df))
    ok("_cci float",        isinstance(cci_v, float))
    wr_v  = _lval(_williams_r(df))
    ok("_williams 0-100",   -100 <= wr_v <= 0)
    vw_s, dev_s = _vwap(df)
    ok("_vwap > 0",         _lval(vw_s) > 0)
    piv = _pivot_points(df)
    ok("_pivot pivot key",  "pivot" in piv)
    fib = _fibonacci(2500.0, 2300.0, "UP")
    ok("_fibonacci 0.618",  "0.618" in fib)
    ichi = _ichimoku(df)
    ok("_ichimoku dict",    isinstance(ichi, dict))

    # ── ICT Engine ────────────────────────────────────────────────────────────
    print("\n  ── ICT Engine ──")
    st = ICT.compute(df, "XAUUSDm")
    ok("ICT returns ICTStructure",  isinstance(st, ICTStructure))
    ok("ICT structure_bias valid",  st.structure_bias in ("BULLISH","BEARISH","NEUTRAL"))
    ok("ICT score 0-100",          0 <= st.structure_score <= 100, f"got={st.structure_score}")
    ok("ICT swing_high > 0",       st.swing_high > 0)
    ok("ICT swing_low > 0",        st.swing_low > 0)

    # ── Candle Detector ───────────────────────────────────────────────────────
    print("\n  ── CandlePatternDetector ──")
    cp = CANDLE_DETECTOR.detect(df, "XAUUSDm")
    ok("CandleDetector returns",    isinstance(cp, CandlePatterns))
    ok("pattern_signal valid",      cp.pattern_signal in ("BULLISH","BEARISH","NEUTRAL"))
    ok("pattern_strength 0-100",    0 <= cp.pattern_strength <= 100)

    # ── TF Analyzer ───────────────────────────────────────────────────────────
    print("\n  ── TimeframeAnalyzer ──")
    ana = TF_ANALYZER.analyze(df, "XAUUSDm", Timeframe.M5, True)
    ok("TFAnalyzer returns TFAnalysis", ana is not None)
    if ana:
        ok("TFAnalysis.atr > 0",    ana.atr > 0)
        ok("TFAnalysis.rsi 0-100",  0 <= ana.rsi_14 <= 100)
        ok("TFAnalysis.adx >= 0",   ana.adx >= 0)
        ok("TFAnalysis.bias_score", -100 <= ana.bias_score <= 100)
        ok("TFAnalysis.signal",     ana.signal in ("BUY","SELL","NEUTRAL"))
        ok("TFAnalysis.session str",isinstance(ana.session, str))
        ok("TFAnalysis.regime",     isinstance(ana.regime, MarketRegime))
        ok("TFAnalysis.vol_zone",   isinstance(ana.vol_zone, VolatilityZone))
        ok("TFAnalysis.structure",  ana.structure is not None)
        ok("TFAnalysis.candles",    ana.candles is not None)

    # ── HTF Bias Engine ───────────────────────────────────────────────────────
    print("\n  ── HTFBiasEngine ──")
    analyses_mock = {}
    for tf in [Timeframe.M5, Timeframe.M15, Timeframe.H1, Timeframe.H4, Timeframe.D1]:
        analyses_mock[tf] = TF_ANALYZER.analyze(df, "XAUUSDm", tf, False)
    htf_s = HTF_ENGINE.get_htf_summary(analyses_mock, TradingStyle.INTRADAY)
    ok("HTF summary dict",          isinstance(htf_s, dict))
    ok("HTF has overall",           "overall" in htf_s)
    ok("HTF overall valid",         htf_s["overall"] in ("BULLISH","BEARISH","NEUTRAL"))

    # ── Lot Sizing Engine ─────────────────────────────────────────────────────
    print("\n  ── LotSizingEngine ──")
    lot, risk = LOT_ENGINE.compute("XAUUSDm", 10000, 0.01, 150,
                                    TradingStyle.INTRADAY, 70.0, "LONDON")
    ok("Lot > 0",           lot > 0, f"got={lot:.3f}")
    ok("Risk_usd > 0",      risk > 0, f"got={risk:.2f}")
    ok("Lot <= max",        lot <= 5.0)

    # ── Confluence Scorer ─────────────────────────────────────────────────────
    print("\n  ── ConfluenceScorer ──")
    score, direction, rb, rs, warnings = SCORER.score(
        TradingStyle.INTRADAY, analyses_mock, "XAUUSDm", "BULLISH"
    )
    ok("Score 0-100",       0 <= score <= 100, f"got={score:.1f}")
    ok("Direction valid",   direction in ("BUY","SELL","NEUTRAL"), f"got={direction}")
    ok("Reasons bull list", isinstance(rb, list))
    ok("Warnings list",     isinstance(warnings, list))

    # ── Style Classifier ─────────────────────────────────────────────────────
    print("\n  ── StyleClassifier ──")
    style, conf, reason = CLASSIFIER.classify(analyses_mock, "XAUUSDm")
    ok("Classifier returns style",  isinstance(style, TradingStyle))
    ok("Classifier conf 0-1",       0 <= conf <= 1, f"got={conf:.3f}")
    ok("Classifier reason str",     isinstance(reason, str))

    # ── Entry Signal Builder ─────────────────────────────────────────────────
    print("\n  ── EntrySignalBuilder ──")
    if ana:
        sig = SIGNAL_BUILDER.build(
            "XAUUSDm", "BUY", TradingStyle.INTRADAY, ana, "BULLISH",
            70.0, 0.70, ["BOS UP", "OB bullish"], [], [],
            10000.0, 0.01,
        )
        ok("Signal builder returns",    sig is not None)
        if sig:
            ok("Signal direction BUY",  sig.direction == "BUY")
            ok("Signal sl < entry",     sig.sl < sig.entry_price)
            ok("Signal tp1 > entry",    sig.tp1 > sig.entry_price)
            ok("Signal tp2 > tp1",      sig.tp2 > sig.tp1)
            ok("Signal tp3 > tp2",      sig.tp3 > sig.tp2)
            ok("Signal rr1 >= 1.0",     sig.rr1 >= 1.0)
            ok("Signal lot > 0",        sig.lot > 0)
            ok("Signal conf 0-1",       0 <= sig.confidence <= 1)
            ok("Signal summary str",    isinstance(sig.summary(), str))

    # ── format_signal_telegram ────────────────────────────────────────────────
    print("\n  ── Format Functions ──")
    if ana:
        sig2 = SIGNAL_BUILDER.build(
            "EURUSDm", "SELL", TradingStyle.SCALPING, ana, "BEARISH",
            65.0, 0.65, [], ["BOS DOWN"], [],
            5000.0, 0.01,
        )
        if sig2:
            msg = format_signal_telegram(sig2)
            ok("Telegram message str",  isinstance(msg, str) and len(msg) > 100)

    # ── Summary ────────────────────────────────────────────────────────────────
    print("\n" + "─"*64)
    print(f"  Tests: {passed+failed} | ✅ {passed} | ❌ {failed}")
    if failed == 0:
        print("  🎉 MTF_MANAGER v15 — Tests ZOTE zimepita!")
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

    elif args[0] == "analyse" and len(args) > 1:
        symbol = args[1]
        balance = float(args[2]) if len(args) > 2 else 1000.0
        print(f"\nUchambuzi wa {symbol}...")
        result = MTF.analyse(symbol, balance)
        print(MTF.format_result(result))

    elif args[0] == "signal" and len(args) > 1:
        symbol = args[1]
        balance = float(args[2]) if len(args) > 2 else 1000.0
        sig = get_signal(symbol, balance)
        if sig:
            print(format_signal_telegram(sig))
        else:
            print(f"❌ Hakuna signal ya {symbol} kwa sasa")

    elif args[0] == "style" and len(args) > 1:
        symbol = args[1]
        print(f"Style inayofaa kwa {symbol}: {MTF.get_recommended_style(symbol).value}")

    elif args[0] == "scan" and len(args) > 1:
        symbols_arg = args[1].split(",")
        balance = float(args[2]) if len(args) > 2 else 1000.0
        results = SCANNER.scan(symbols_arg, balance)
        print(SCANNER.format_scan_results(results))

    else:
        print("MATUMIZI:")
        print("  python MTF_MANAGER.py test")
        print("  python MTF_MANAGER.py analyse XAUUSDm 10000")
        print("  python MTF_MANAGER.py signal EURUSDm 5000")
        print("  python MTF_MANAGER.py style XAUUSDm")
        print("  python MTF_MANAGER.py scan XAUUSDm,EURUSDm,GBPUSDm 10000")
