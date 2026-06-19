<#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
================================================================================
MTF_MANAGER.PY — NANOBOT AI MULTI-TIMEFRAME MANAGER v11.0.0
DUAL-BROKER | 9 TIMEFRAMES | AI STYLE DETECTOR | FULL INTEGRATION
================================================================================
Toleo   : 11.0.0  |  Mwandishi: NanoBot AI Core Team  |  2025

MAELEZO — SWAHILI:
    Faili hili ndilo moyo wa uchambuzi wa timeframes zote za NanoBot AI.
    Inafanya kazi moja kwa moja na CONFIG.py na SYMBOL_INFO.py.
    Inachukua data ya chart toka yfinance (na fallbacks) kwa kila symbol.

    TIMEFRAMES ZOTE TISA:
      MN1  →  Monthly   (Long Position — miezi 1 hadi mwaka 2)
      W1   →  Weekly    (Swing/Long   — wiki 1 hadi miezi 3)
      D1   →  Daily     (Swing        — siku 1 hadi wiki 2)
      H4   →  4-Hour    (Swing/Intraday — masaa 4 hadi siku 2)
      H1   →  1-Hour    (Intraday     — masaa 1 hadi saa 8)
      M30  →  30-Minute (Intraday     — dakika 30 hadi masaa 4)
      M15  →  15-Minute (Scalp/Intraday — dakika 15 hadi saa 2)
      M5   →  5-Minute  (Scalping     — dakika 5 hadi 60)
      M1   →  1-Minute  (Scalping ya haraka sana)

    TRADING STYLES 4:
      SCALPING       →  M1, M5, M15   — uchambuzi haraka wa dakika
      INTRADAY       →  M15, M30, H1  — uchambuzi wa masaa ya soko
      SWING          →  H4, D1, W1    — uchambuzi wa siku/wiki
      LONG POSITION  →  D1, W1, MN1   — uchambuzi wa muda mrefu

    AUTO-DETECTION:
      AI inabainisha style bora kulingana na:
        1. Timeframe iliyoambatishwa (attached) na mtumiaji
        2. Uchambuzi wa indicators (ADX, ATR, Regime, Volatility)
        3. Alignment ya timeframes toka SYMBOL_INFO.py
        4. Session ya sasa na Kill Zones
        5. Symbol category (forex, crypto, synthetic, commodity, index)

    CONFLUENCE SYSTEM:
      Kila style inapata confluence score toka timeframes zake ZOTE:
        SCALPING  : M15 → M5 → M1   (HTF bias toka H1)
        INTRADAY  : H1  → M30 → M15 (HTF bias toka H4)
        SWING     : D1  → H4  → H1  (HTF bias toka W1)
        LONG      : W1  → D1  → H4  (HTF bias toka MN1)

    MATUMIZI:
        from MTF_MANAGER import MTFManager, detect_style_for_tf
        mgr = MTFManager()
        result = mgr.analyse_symbol("XAUUSDm", balance=1000.0)
        print(result.summary_sw)

        # Au auto detect toka timeframe maalum
        style, conf = detect_style_for_tf("EURUSDm", "M15")
================================================================================
"""

from __future__ import annotations
import os, math, time, json, logging, threading, warnings, hashlib
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Tuple, Optional, Any, Union, Set
from dataclasses import dataclass, field
from collections import defaultdict, deque
from enum import Enum

import numpy as np
import pandas as pd

# ── Optional imports ──────────────────────────────────────────────────────────
try:
    import yfinance as yf
    _YF = True
except ImportError:
    _YF = False
    warnings.warn("yfinance haipo: pip install yfinance")

try:
    import requests
    _REQ = True
except ImportError:
    _REQ = False

try:
    from scipy.signal import find_peaks
    _SCI = True
except ImportError:
    _SCI = False

# ── NanoBot Engine imports ─────────────────────────────────────────────────────
try:
    import CONFIG as cfg
    _CFG = True
except ImportError:
    _CFG = False
    warnings.warn("CONFIG.py haipatikani — fallback mode")

try:
    from SYMBOL_INFO import (
        PipEngine, TechCalc, CacheEngine, VolatilityAnalyzer,
        SessionAnalyzer, LivePriceFetcher, VolatilityRegime,
        MarketRegime, TradingSession, SignalDirection,
        LivePrice, TechnicalSnapshot, VolatilitySnapshot,
        PIP, CACHE as _SYM_CACHE, VOL_ANALYZER, SESSION_ANALYZER,
        PRICE_FETCHER,
        MIN_BARS, EPS, ATR_P, RSI_P, MACD_F, MACD_S, MACD_SIG,
        EMA20, EMA50, EMA100, EMA200, ADX_P, BB_P,
    )
    _SYMINFO = True
    CACHE = _SYM_CACHE
except ImportError:
    _SYMINFO = False
    warnings.warn("SYMBOL_INFO.py haipatikani — local fallback mode")
    EPS = 1e-10
    MIN_BARS = 50
    ATR_P = 14; RSI_P = 14; MACD_F = 12; MACD_S = 26; MACD_SIG = 9
    EMA20 = 20; EMA50 = 50; EMA100 = 100; EMA200 = 200; ADX_P = 14; BB_P = 20

    class CacheEngine:
        def __init__(self): self._s: Dict = {}
        def get(self, ns, k, ttl=60): return self._s.get(f"{ns}::{k}")
        def set(self, ns, k, v, ttl=60): self._s[f"{ns}::{k}"] = v
        def stats(self): return {"entries": len(self._s)}

    CACHE = CacheEngine()

    class PipEngine:
        _P = {"EURUSD":0.0001,"EURUSDm":0.0001,"GBPUSD":0.0001,"GBPUSDm":0.0001,
               "USDJPY":0.01,"USDJPYm":0.01,"XAUUSD":0.1,"XAUUSDm":0.1,
               "BTCUSD":1.0,"BTCUSDm":1.0,"USTECH":1.0,"USTECHm":1.0,
               "US30":1.0,"US30m":1.0,"USOil":0.01,
               "Volatility 75 Index":0.01,"Volatility 90 Index":0.01}
        def pip_size(self, s): return self._P.get(s, 0.0001)
        def price_to_pips(self, s, d): return abs(d)/self.pip_size(s)
        def pips_to_price(self, s, p): return abs(p)*self.pip_size(s)
        def pip_value(self, s, lot=1.0): return 10.0*lot
        def sl_price(self, s, e, p, d):
            dist = self.pips_to_price(s, p)
            return e-dist if d.upper()=="BUY" else e+dist
        def tp_price(self, s, e, p, d):
            dist = self.pips_to_price(s, p)
            return e+dist if d.upper()=="BUY" else e-dist
        def rr_ratio(self, s, e, sl, tp):
            slp = self.price_to_pips(s, abs(e-sl))
            tpp = self.price_to_pips(s, abs(e-tp))
            return round(tpp/slp, 2) if slp > 0 else 0.0

    PIP = PipEngine()

    class SessionAnalyzer:
        def current_session(self):
            h = datetime.now(timezone.utc).hour
            if 13 <= h < 16: return type("T", (), {"value": "OVERLAP"})()
            if 7  <= h < 16: return type("T", (), {"value": "LONDON"})()
            if 13 <= h < 22: return type("T", (), {"value": "NEW_YORK"})()
            if 0  <= h < 9:  return type("T", (), {"value": "ASIA"})()
            return type("T", (), {"value": "OFF_PEAK"})()
        def is_kill_zone(self): return False, "", 0.0
    SESSION_ANALYZER = SessionAnalyzer()


# ── Logger ────────────────────────────────────────────────────────────────────
logger = logging.getLogger("NanoBot_MTF")
if not logger.handlers:
    _h = logging.StreamHandler()
    _h.setFormatter(logging.Formatter(
        "%(asctime)s [%(levelname)s] %(name)s: %(message)s", "%Y-%m-%d %H:%M:%S"
    ))
    logger.addHandler(_h)
logger.setLevel(logging.INFO)

# ==============================================================================
# SEHEMU 1: TIMEFRAME DEFINITIONS — UFAFANUZI WA TIMEFRAMES ZOTE TISA
# ==============================================================================

class Timeframe(Enum):
    """Timeframes zote 9 zinazotumika na NanoBot AI."""
    M1  = "M1"      # 1  Dakika  — Scalping haraka sana
    M5  = "M5"      # 5  Dakika  — Scalping
    M15 = "M15"     # 15 Dakika  — Scalping / Intraday
    M30 = "M30"     # 30 Dakika  — Intraday
    H1  = "H1"      # 1  Saa     — Intraday
    H4  = "H4"      # 4  Masaa   — Swing / Intraday
    D1  = "D1"      # 1  Siku    — Swing
    W1  = "W1"      # 1  Wiki    — Swing / Long
    MN1 = "MN1"     # 1  Mwezi   — Long Position

class TradingStyle(Enum):
    """Aina za biashara zinazotambuliwa na MTF Manager."""
    SCALPING        = "SCALPING"        # M1-M15   — dakika, haraka
    INTRADAY        = "INTRADAY"        # M15-H1   — masaa
    SWING           = "SWING"           # H4-W1    — siku/wiki
    LONG_POSITION   = "LONG_POSITION"   # D1-MN1   — wiki/miezi
    NO_TRADE        = "NO_TRADE"        # Hakuna fursa nzuri

class StyleSignal(Enum):
    """Mwelekeo wa signal wa kila style."""
    STRONG_BUY      = "STRONG_BUY"
    BUY             = "BUY"
    WEAK_BUY        = "WEAK_BUY"
    NEUTRAL         = "NEUTRAL"
    WEAK_SELL       = "WEAK_SELL"
    SELL            = "SELL"
    STRONG_SELL     = "STRONG_SELL"
    NO_SIGNAL       = "NO_SIGNAL"

class ConfluenceLevel(Enum):
    """Kiwango cha confluence ya timeframes."""
    VERY_HIGH   = "VERY_HIGH"   # 85%+  — maamuzi mazuri sana
    HIGH        = "HIGH"        # 70-85% — maamuzi mazuri
    MODERATE    = "MODERATE"    # 55-70% — maamuzi ya wastani
    LOW         = "LOW"         # 40-55% — maamuzi dhaifu
    VERY_LOW    = "VERY_LOW"    # <40%   — epuka

# ==============================================================================
# SEHEMU 2: TIMEFRAME MAPPINGS — RAMANI ZA TIMEFRAMES
# ==============================================================================

# Timeframes za kila trading style (primary, confirm, htf)
STYLE_TF_MAP: Dict[TradingStyle, Dict[str, Timeframe]] = {
    TradingStyle.SCALPING: {
        "primary"   : Timeframe.M5,
        "confirm"   : Timeframe.M15,
        "entry"     : Timeframe.M1,
        "htf"       : Timeframe.H1,
        "htf2"      : Timeframe.H4,
    },
    TradingStyle.INTRADAY: {
        "primary"   : Timeframe.H1,
        "confirm"   : Timeframe.M30,
        "entry"     : Timeframe.M15,
        "htf"       : Timeframe.H4,
        "htf2"      : Timeframe.D1,
    },
    TradingStyle.SWING: {
        "primary"   : Timeframe.H4,
        "confirm"   : Timeframe.D1,
        "entry"     : Timeframe.H1,
        "htf"       : Timeframe.W1,
        "htf2"      : Timeframe.MN1,
    },
    TradingStyle.LONG_POSITION: {
        "primary"   : Timeframe.D1,
        "confirm"   : Timeframe.W1,
        "entry"     : Timeframe.H4,
        "htf"       : Timeframe.MN1,
        "htf2"      : Timeframe.MN1,
    },
}

# Timeframes zinazohusiana na kila style (zote)
STYLE_ALL_TFS: Dict[TradingStyle, List[Timeframe]] = {
    TradingStyle.SCALPING     : [Timeframe.M1,  Timeframe.M5,  Timeframe.M15, Timeframe.H1],
    TradingStyle.INTRADAY     : [Timeframe.M15, Timeframe.M30, Timeframe.H1,  Timeframe.H4],
    TradingStyle.SWING        : [Timeframe.H1,  Timeframe.H4,  Timeframe.D1,  Timeframe.W1],
    TradingStyle.LONG_POSITION: [Timeframe.H4,  Timeframe.D1,  Timeframe.W1,  Timeframe.MN1],
}

# Kwa timeframe maalum, ni styles zipi zinazofaa?
TF_COMPATIBLE_STYLES: Dict[Timeframe, List[TradingStyle]] = {
    Timeframe.M1  : [TradingStyle.SCALPING],
    Timeframe.M5  : [TradingStyle.SCALPING],
    Timeframe.M15 : [TradingStyle.SCALPING, TradingStyle.INTRADAY],
    Timeframe.M30 : [TradingStyle.INTRADAY],
    Timeframe.H1  : [TradingStyle.INTRADAY, TradingStyle.SWING],
    Timeframe.H4  : [TradingStyle.SWING, TradingStyle.LONG_POSITION],
    Timeframe.D1  : [TradingStyle.SWING, TradingStyle.LONG_POSITION],
    Timeframe.W1  : [TradingStyle.LONG_POSITION],
    Timeframe.MN1 : [TradingStyle.LONG_POSITION],
}

# HTF (Higher Timeframe) confirmation chain
HTF_CHAIN: Dict[Timeframe, List[Timeframe]] = {
    Timeframe.M1  : [Timeframe.M15, Timeframe.H1,  Timeframe.H4],
    Timeframe.M5  : [Timeframe.M30, Timeframe.H1,  Timeframe.H4],
    Timeframe.M15 : [Timeframe.H1,  Timeframe.H4,  Timeframe.D1],
    Timeframe.M30 : [Timeframe.H1,  Timeframe.H4,  Timeframe.D1],
    Timeframe.H1  : [Timeframe.H4,  Timeframe.D1,  Timeframe.W1],
    Timeframe.H4  : [Timeframe.D1,  Timeframe.W1,  Timeframe.MN1],
    Timeframe.D1  : [Timeframe.W1,  Timeframe.MN1],
    Timeframe.W1  : [Timeframe.MN1],
    Timeframe.MN1 : [],
}

# LTF (Lower Timeframe) entry refinement chain
LTF_CHAIN: Dict[Timeframe, Optional[Timeframe]] = {
    Timeframe.M1  : None,
    Timeframe.M5  : Timeframe.M1,
    Timeframe.M15 : Timeframe.M5,
    Timeframe.M30 : Timeframe.M15,
    Timeframe.H1  : Timeframe.M15,
    Timeframe.H4  : Timeframe.H1,
    Timeframe.D1  : Timeframe.H4,
    Timeframe.W1  : Timeframe.D1,
    Timeframe.MN1 : Timeframe.W1,
}

# yfinance interval na period kwa kila timeframe
YF_PARAMS: Dict[Timeframe, Dict[str, str]] = {
    Timeframe.M1  : {"interval": "1m",  "period": "7d"},
    Timeframe.M5  : {"interval": "5m",  "period": "60d"},
    Timeframe.M15 : {"interval": "15m", "period": "60d"},
    Timeframe.M30 : {"interval": "30m", "period": "60d"},
    Timeframe.H1  : {"interval": "1h",  "period": "730d"},
    Timeframe.H4  : {"interval": "1h",  "period": "730d"},   # resample 1h→4h
    Timeframe.D1  : {"interval": "1d",  "period": "5y"},
    Timeframe.W1  : {"interval": "1wk", "period": "10y"},
    Timeframe.MN1 : {"interval": "1mo", "period": "max"},
}

# Dakika za kila timeframe
TF_MINUTES: Dict[Timeframe, int] = {
    Timeframe.M1:    1,    Timeframe.M5:    5,   Timeframe.M15:  15,
    Timeframe.M30:  30,    Timeframe.H1:   60,   Timeframe.H4:  240,
    Timeframe.D1: 1440,    Timeframe.W1: 10080,  Timeframe.MN1: 43200,
}

# Idadi ya bars zinazohitajika kwa kila timeframe
TF_BARS_NEEDED: Dict[Timeframe, int] = {
    Timeframe.M1:  500,  Timeframe.M5:  500,  Timeframe.M15: 400,
    Timeframe.M30: 350,  Timeframe.H1:  300,  Timeframe.H4:  250,
    Timeframe.D1:  200,  Timeframe.W1:  150,  Timeframe.MN1: 100,
}

# TTL ya cache kwa kila timeframe (sekunde)
TF_CACHE_TTL: Dict[Timeframe, int] = {
    Timeframe.M1:   30,   Timeframe.M5:   60,   Timeframe.M15: 120,
    Timeframe.M30: 180,   Timeframe.H1:  300,   Timeframe.H4:  600,
    Timeframe.D1: 1800,   Timeframe.W1: 7200,   Timeframe.MN1: 86400,
}

# Maelezo ya kila timeframe kwa Swahili na Kiingereza
TF_DESCRIPTION: Dict[Timeframe, Dict[str, str]] = {
    Timeframe.M1: {
        "sw": "1 Dakika — Scalping haraka sana, sekunde hadi dakika 5",
        "en": "1-Minute — Ultra-fast scalping, seconds to 5 minutes",
        "style": "SCALPING", "hold_time": "sekunde 30 hadi dakika 5",
        "sl_range_pips": "3-10", "typical_trade_count": "20-50/siku",
    },
    Timeframe.M5: {
        "sw": "5 Dakika — Scalping nzuri, dakika 5-30",
        "en": "5-Minute — Good scalping, 5-30 minutes",
        "style": "SCALPING", "hold_time": "dakika 5-30",
        "sl_range_pips": "5-20", "typical_trade_count": "10-20/siku",
    },
    Timeframe.M15: {
        "sw": "15 Dakika — Scalping/Intraday, dakika 15 hadi saa 2",
        "en": "15-Minute — Scalping/Intraday, 15 mins to 2 hours",
        "style": "SCALPING au INTRADAY", "hold_time": "dakika 15 hadi saa 2",
        "sl_range_pips": "10-40", "typical_trade_count": "5-10/siku",
    },
    Timeframe.M30: {
        "sw": "30 Dakika — Intraday, saa 1-4",
        "en": "30-Minute — Intraday, 1-4 hours",
        "style": "INTRADAY", "hold_time": "saa 1-4",
        "sl_range_pips": "20-60", "typical_trade_count": "3-6/siku",
    },
    Timeframe.H1: {
        "sw": "1 Saa — Intraday nzuri, saa 1-8, wakati wa sessions",
        "en": "1-Hour — Good intraday, 1-8 hours, session-based",
        "style": "INTRADAY", "hold_time": "saa 1-8",
        "sl_range_pips": "30-100", "typical_trade_count": "2-4/siku",
    },
    Timeframe.H4: {
        "sw": "4 Masaa — Swing/Intraday, masaa 4 hadi siku 2",
        "en": "4-Hour — Swing/Intraday, 4 hours to 2 days",
        "style": "SWING au INTRADAY", "hold_time": "saa 4 hadi siku 2",
        "sl_range_pips": "60-200", "typical_trade_count": "1-3/wiki",
    },
    Timeframe.D1: {
        "sw": "1 Siku — Swing Trading nzuri, siku 1-14",
        "en": "1-Day — Good swing trading, 1-14 days",
        "style": "SWING", "hold_time": "siku 1-14",
        "sl_range_pips": "100-400", "typical_trade_count": "1-2/wiki",
    },
    Timeframe.W1: {
        "sw": "1 Wiki — Swing/Long Position, wiki 1-12",
        "en": "1-Week — Swing/Long Position, 1-12 weeks",
        "style": "SWING au LONG", "hold_time": "wiki 1-12",
        "sl_range_pips": "300-800", "typical_trade_count": "1-2/mwezi",
    },
    Timeframe.MN1: {
        "sw": "1 Mwezi — Long Position Trading, mwezi 1 hadi mwaka 2",
        "en": "1-Month — Long Position Trading, 1 month to 2 years",
        "style": "LONG POSITION", "hold_time": "mwezi 1 hadi mwaka 2",
        "sl_range_pips": "500-2000", "typical_trade_count": "1-2/robo mwaka",
    },
}

# Vigezo vya style kwa uchambuzi
STYLE_PARAMS: Dict[TradingStyle, Dict[str, Any]] = {
    TradingStyle.SCALPING: {
        "min_adx"           : 15.0,
        "min_atr_pct"       : 0.02,
        "max_atr_pct"       : 3.0,
        "max_spread_ratio"  : 1.5,
        "min_confidence"    : 0.55,
        "sl_atr_mult"       : 0.8,
        "tp_rr_min"         : 1.5,
        "ideal_sessions"    : ["LONDON", "NEW_YORK", "OVERLAP"],
        "kill_zone_bonus"   : 0.18,
        "rsi_ob"            : 70,
        "rsi_os"            : 30,
        "description_sw"    : "Biashara za haraka — pips 5-30, dakika hadi saa 1",
    },
    TradingStyle.INTRADAY: {
        "min_adx"           : 18.0,
        "min_atr_pct"       : 0.05,
        "max_atr_pct"       : 5.0,
        "max_spread_ratio"  : 2.0,
        "min_confidence"    : 0.60,
        "sl_atr_mult"       : 1.2,
        "tp_rr_min"         : 2.0,
        "ideal_sessions"    : ["LONDON", "NEW_YORK", "OVERLAP"],
        "kill_zone_bonus"   : 0.12,
        "rsi_ob"            : 70,
        "rsi_os"            : 30,
        "description_sw"    : "Biashara za siku — pips 30-200, masaa 1-8",
    },
    TradingStyle.SWING: {
        "min_adx"           : 22.0,
        "min_atr_pct"       : 0.3,
        "max_atr_pct"       : 10.0,
        "max_spread_ratio"  : 3.0,
        "min_confidence"    : 0.62,
        "sl_atr_mult"       : 2.0,
        "tp_rr_min"         : 2.5,
        "ideal_sessions"    : ["ALL"],
        "kill_zone_bonus"   : 0.05,
        "rsi_ob"            : 72,
        "rsi_os"            : 28,
        "description_sw"    : "Swing Trading — pips 80-500, siku 2-14",
    },
    TradingStyle.LONG_POSITION: {
        "min_adx"           : 20.0,
        "min_atr_pct"       : 0.5,
        "max_atr_pct"       : 50.0,
        "max_spread_ratio"  : 5.0,
        "min_confidence"    : 0.65,
        "sl_atr_mult"       : 3.0,
        "tp_rr_min"         : 3.0,
        "ideal_sessions"    : ["ALL"],
        "kill_zone_bonus"   : 0.0,
        "rsi_ob"            : 75,
        "rsi_os"            : 25,
        "description_sw"    : "Long Position — pips 200+, wiki hadi miezi",
    },
}

# Kiwango cha chini cha confidence kwa kila style
MIN_CONFIDENCE: Dict[TradingStyle, float] = {
    TradingStyle.SCALPING       : 0.55,
    TradingStyle.INTRADAY       : 0.60,
    TradingStyle.SWING          : 0.62,
    TradingStyle.LONG_POSITION  : 0.65,
    TradingStyle.NO_TRADE       : 0.0,
}

# ==============================================================================
# SEHEMU 3: DATA CLASSES
# ==============================================================================

@dataclass
class TFAnalysis:
    """Uchambuzi kamili wa timeframe moja — indicators zote."""
    symbol          : str
    timeframe       : Timeframe
    timestamp       : datetime
    bars_count      : int   = 0
    data_source     : str   = "unknown"

    # Bei
    price           : float = 0.0
    open_price      : float = 0.0
    high_price      : float = 0.0
    low_price       : float = 0.0
    prev_close      : float = 0.0
    candle_change_pct: float = 0.0

    # RSI
    rsi             : float = 50.0
    rsi_prev        : float = 50.0
    rsi_zone        : str   = "NEUTRAL"   # OVERSOLD/NEUTRAL/OB
    rsi_divergence  : Optional[str] = None

    # MACD
    macd_line       : float = 0.0
    macd_signal_line: float = 0.0
    macd_hist       : float = 0.0
    macd_bias       : str   = "NEUTRAL"
    macd_cross      : str   = "NONE"

    # ADX
    adx             : float = 0.0
    plus_di         : float = 0.0
    minus_di        : float = 0.0
    adx_regime      : str   = "WEAK"
    is_trending     : bool  = False

    # ATR
    atr             : float = 0.0
    atr_pips        : float = 0.0
    atr_pct         : float = 0.0
    atr_14          : float = 0.0   # Standard ATR(14)
    atr_5           : float = 0.0   # Fast ATR(5) — kwa scalping

    # EMAs
    ema8            : float = 0.0
    ema21           : float = 0.0
    ema50           : float = 0.0
    ema100          : float = 0.0
    ema200          : float = 0.0
    ema_alignment   : str   = "MIXED"
    price_vs_ema20  : float = 0.0

    # Bollinger Bands
    bb_upper        : float = 0.0
    bb_mid          : float = 0.0
    bb_lower        : float = 0.0
    bb_width        : float = 0.0
    bb_position     : float = 0.5
    bb_squeeze      : bool  = False
    bb_breakout     : str   = "NONE"   # UP/DOWN/NONE

    # Stochastic
    stoch_k         : float = 50.0
    stoch_d         : float = 50.0
    stoch_signal    : str   = "NEUTRAL"

    # VWAP
    vwap            : float = 0.0
    price_vs_vwap   : float = 0.0

    # CCI
    cci             : float = 0.0
    cci_signal      : str   = "NEUTRAL"

    # Williams %R
    williams_r      : float = -50.0
    williams_signal : str   = "NEUTRAL"

    # Momentum
    momentum        : float = 0.0
    roc             : float = 0.0   # Rate of Change

    # Volatility
    hist_vol        : float = 0.0
    vol_regime      : str   = "normal"
    vol_expanding   : bool  = False
    vol_contracting : bool  = False

    # Market Structure
    swing_high      : float = 0.0
    swing_low       : float = 0.0
    prev_swing_high : float = 0.0
    prev_swing_low  : float = 0.0
    trend_direction : str   = "NEUTRAL"
    trend_strength  : float = 0.0
    market_structure: str   = "range"
    is_higher_high  : bool  = False
    is_higher_low   : bool  = False
    is_lower_high   : bool  = False
    is_lower_low    : bool  = False
    premium_discount: str   = "equilibrium"

    # ICT Concepts
    order_blocks_bull   : List[Dict] = field(default_factory=list)
    order_blocks_bear   : List[Dict] = field(default_factory=list)
    fvg_bull            : List[Dict] = field(default_factory=list)
    fvg_bear            : List[Dict] = field(default_factory=list)
    bos_detected        : bool  = False
    mss_detected        : bool  = False
    bos_direction       : str   = "NONE"
    liquidity_sweep     : bool  = False
    sweep_direction     : str   = "NONE"
    inducement          : float = 0.0

    # Candle Patterns
    engulfing           : Optional[str] = None
    pin_bar             : Optional[str] = None
    doji                : bool  = False
    marubozu            : Optional[str] = None
    hammer              : bool  = False
    shooting_star       : bool  = False
    inside_bar          : bool  = False
    outside_bar         : bool  = False
    morning_star        : bool  = False
    evening_star        : bool  = False
    three_soldiers      : bool  = False
    three_crows         : bool  = False

    # Pivot Points (kwa H4+)
    pivot               : float = 0.0
    r1 : float = 0.0; r2 : float = 0.0; r3 : float = 0.0
    s1 : float = 0.0; s2 : float = 0.0; s3 : float = 0.0

    # Volume Profile
    poc                 : Optional[float] = None
    vah                 : Optional[float] = None
    val                 : Optional[float] = None

    # Fibonacci
    fib_levels          : Dict[str, float] = field(default_factory=dict)
    ote_zone            : Optional[Tuple[float, float]] = None

    # Ichimoku (H4+)
    ichimoku_bull       : bool  = False
    ichimoku_bear       : bool  = False
    tenkan              : float = 0.0
    kijun               : float = 0.0
    price_above_cloud   : bool  = False

    # Volume
    volume_ratio        : float = 1.0
    volume_spike        : bool  = False
    inst_flow           : float = 0.0

    # Liquidity
    liquidity_score     : float = 0.5
    liquidity_above     : Optional[float] = None
    liquidity_below     : Optional[float] = None

    # Session
    session             : str   = "OFF_PEAK"
    kill_zone           : bool  = False
    kill_zone_name      : str   = ""
    kill_zone_score     : float = 0.0

    # Scores
    bull_score          : float = 0.0
    bear_score          : float = 0.0

    # HTF Bias (kutoka timeframes za juu)
    htf_bias            : str   = "NEUTRAL"
    htf_confirmed       : bool  = False
    htf_timeframe       : str   = ""

    # Trading Style Suggestion
    suggested_style     : TradingStyle = TradingStyle.NO_TRADE
    style_confidence    : float = 0.0
    signal              : str   = "NEUTRAL"   # BUY/SELL/NEUTRAL

    # Error / Warning
    error_msg           : str   = ""
    warnings_list       : List[str] = field(default_factory=list)

@dataclass
class StyleResult:
    """Matokeo kamili ya uchambuzi wa trading style moja."""
    style               : TradingStyle
    symbol              : str
    broker              : str
    timestamp           : datetime

    # Signal
    signal              : StyleSignal   = StyleSignal.NO_SIGNAL
    direction           : str           = "NEUTRAL"   # BUY/SELL/NEUTRAL
    confidence          : float         = 0.0
    confluence_level    : ConfluenceLevel = ConfluenceLevel.VERY_LOW
    is_valid            : bool          = False

    # Timeframes zinazotumiwa
    primary_tf          : Timeframe     = Timeframe.H1
    confirm_tf          : Timeframe     = Timeframe.H4
    entry_tf            : Timeframe     = Timeframe.M15
    htf_tf              : Timeframe     = Timeframe.D1
    primary_analysis    : Optional[TFAnalysis] = None
    confirm_analysis    : Optional[TFAnalysis] = None
    entry_analysis      : Optional[TFAnalysis] = None
    htf_analysis        : Optional[TFAnalysis] = None

    # Score components
    trend_score         : float = 0.0
    momentum_score      : float = 0.0
    structure_score     : float = 0.0
    pattern_score       : float = 0.0
    liquidity_score     : float = 0.0
    session_score       : float = 0.0
    htf_score           : float = 0.0
    confluence_score    : float = 0.0

    # Trade parameters
    entry_price         : float = 0.0
    sl_price            : float = 0.0
    tp_price            : float = 0.0
    sl_pips             : float = 0.0
    tp_pips             : float = 0.0
    rr_ratio            : float = 0.0
    entry_zone_hi       : float = 0.0
    entry_zone_lo       : float = 0.0

    # Lot sizes (AI Dynamic)
    lot_50              : float = 0.001
    lot_100             : float = 0.001
    lot_500             : float = 0.001
    lot_1000            : float = 0.001
    lot_5000            : float = 0.001
    lot_10000           : float = 0.001

    # Reasons & Alerts
    bull_reasons        : List[str] = field(default_factory=list)
    bear_reasons        : List[str] = field(default_factory=list)
    warnings            : List[str] = field(default_factory=list)
    alerts              : List[str] = field(default_factory=list)

    # Summary
    summary             : str = ""
    summary_sw          : str = ""

    # Metadata
    session             : str = ""
    kill_zone           : bool = False
    kill_zone_name      : str = ""
    data_quality        : float = 0.0

@dataclass
class MTFSymbolResult:
    """Matokeo kamili ya MTF analysis kwa symbol moja — styles ZOTE 4."""
    symbol              : str
    broker              : str
    timestamp           : datetime

    # Style results
    scalping            : Optional[StyleResult] = None
    intraday            : Optional[StyleResult] = None
    swing               : Optional[StyleResult] = None
    long_position       : Optional[StyleResult] = None

    # Auto-selected best style
    best_style          : TradingStyle  = TradingStyle.NO_TRADE
    best_confidence     : float         = 0.0
    best_direction      : str           = "NEUTRAL"
    best_result         : Optional[StyleResult] = None

    # Dominant Market Info
    current_price       : float = 0.0
    dominant_trend      : str   = "NEUTRAL"
    dominant_tf         : Timeframe = Timeframe.H4
    market_regime       : str   = "neutral"
    session             : str   = "OFF_PEAK"
    kill_zone           : bool  = False
    kill_zone_name      : str   = ""

    # Per-timeframe analyses
    tf_analyses         : Dict[str, TFAnalysis] = field(default_factory=dict)

    # Status
    is_tradeable        : bool  = False
    data_quality        : float = 0.0
    errors              : List[str] = field(default_factory=list)
    warnings            : List[str] = field(default_factory=list)

    # Summary
    summary_sw          : str = ""

@dataclass
class AutoTFDetection:
    """Matokeo ya auto-detection ya style kutoka timeframe iliyoambatishwa."""
    symbol              : str
    attached_tf         : Timeframe
    detected_style      : TradingStyle
    confidence          : float
    direction           : str
    signal              : StyleSignal
    reasoning           : List[str]
    alternate_styles    : List[Tuple[TradingStyle, float]]
    sl_pips             : float
    tp_pips             : float
    rr_ratio            : float
    lot_1000            : float
    summary_sw          : str
    timestamp           : datetime

# ==============================================================================
# SEHEMU 4: LOCAL INDICATOR FUNCTIONS (fallback bila SYMBOL_INFO)
# ==============================================================================

def _ema(s: pd.Series, n: int) -> pd.Series:
    return s.ewm(span=n, adjust=False).mean()

def _rsi(c: pd.Series, n: int = 14) -> pd.Series:
    d = c.diff()
    g = d.clip(lower=0).ewm(com=n-1, adjust=False).mean()
    l = (-d).clip(lower=0).ewm(com=n-1, adjust=False).mean()
    return 100 - 100/(1 + g/(l + EPS))

def _macd(c: pd.Series, f=12, s=26, sig=9):
    ml = _ema(c, f) - _ema(c, s)
    ms = ml.ewm(span=sig, adjust=False).mean()
    return ml, ms, ml - ms

def _atr(df: pd.DataFrame, n: int = 14) -> pd.Series:
    h, l, c = df["high"], df["low"], df["close"]
    pc = c.shift(1)
    tr = pd.concat([h-l, (h-pc).abs(), (l-pc).abs()], axis=1).max(axis=1)
    return tr.ewm(com=n-1, adjust=False).mean()

def _adx(df: pd.DataFrame, n: int = 14):
    h, l, c = df["high"], df["low"], df["close"]
    pdm = h.diff().clip(lower=0); mdm = (-l.diff()).clip(lower=0)
    pdm[pdm < mdm] = 0; mdm[mdm < pdm] = 0
    pc = c.shift(1)
    tr = pd.concat([h-l, (h-pc).abs(), (l-pc).abs()], axis=1).max(axis=1)
    atr_s = tr.ewm(com=n-1, adjust=False).mean()
    pdi = 100*pdm.ewm(com=n-1, adjust=False).mean()/(atr_s+EPS)
    mdi = 100*mdm.ewm(com=n-1, adjust=False).mean()/(atr_s+EPS)
    dx  = 100*(pdi-mdi).abs()/(pdi+mdi+EPS)
    return dx.ewm(com=n-1, adjust=False).mean(), pdi, mdi

def _bb(c: pd.Series, n=20, std=2.0):
    mid = c.rolling(n).mean()
    s   = c.rolling(n).std()
    return mid+std*s, mid, mid-std*s

def _stoch(df: pd.DataFrame, k=14, d=3, sm=3):
    lmin = df["low"].rolling(k).min()
    hmax = df["high"].rolling(k).max()
    kr = 100*(df["close"]-lmin)/(hmax-lmin+EPS)
    ks = kr.rolling(sm).mean()
    return ks, ks.rolling(d).mean()

def _cci(df: pd.DataFrame, n=14) -> pd.Series:
    tp = (df["high"]+df["low"]+df["close"])/3
    ma = tp.rolling(n).mean()
    md = tp.rolling(n).apply(lambda x: np.mean(np.abs(x-x.mean())), raw=True)
    return (tp-ma)/(0.015*md+EPS)

def _williams_r(df: pd.DataFrame, n=14) -> pd.Series:
    hmax = df["high"].rolling(n).max()
    lmin = df["low"].rolling(n).min()
    return -100*(hmax-df["close"])/(hmax-lmin+EPS)

def _vwap(df: pd.DataFrame) -> pd.Series:
    tp = (df["high"]+df["low"]+df["close"])/3
    v  = df.get("volume", pd.Series(np.ones(len(df)), index=df.index))
    if v.sum() <= 0: return tp
    return (tp*v).cumsum()/(v.cumsum()+EPS)

def _hist_vol(c: pd.Series, n: int = 20) -> float:
    lr = np.log(c/c.shift(1)).dropna()
    if len(lr) < n: return 0.0
    return round(float(lr.rolling(n).std().iloc[-1])*math.sqrt(252)*100, 2)

def _momentum(c: pd.Series, n: int = 10) -> pd.Series:
    return c - c.shift(n)

def _roc(c: pd.Series, n: int = 10) -> pd.Series:
    return (c - c.shift(n)) / (c.shift(n) + EPS) * 100

def _pivot_points(df: pd.DataFrame) -> Dict[str, float]:
    if len(df) < 2: return {}
    prev = df.iloc[-2]
    h, l, c = float(prev["high"]), float(prev["low"]), float(prev["close"])
    pp = (h + l + c) / 3
    return {
        "pp": round(pp, 8),
        "r1": round(2*pp - l, 8), "r2": round(pp + (h-l), 8), "r3": round(h + 2*(pp-l), 8),
        "s1": round(2*pp - h, 8), "s2": round(pp - (h-l), 8), "s3": round(l - 2*(h-pp), 8),
    }

def _ichimoku(df: pd.DataFrame) -> Dict[str, pd.Series]:
    high = df["high"]; low = df["low"]
    tenkan = (high.rolling(9).max() + low.rolling(9).min()) / 2
    kijun  = (high.rolling(26).max() + low.rolling(26).min()) / 2
    span_a = ((tenkan + kijun) / 2).shift(26)
    span_b = ((high.rolling(52).max() + low.rolling(52).min()) / 2).shift(26)
    chikou = df["close"].shift(-26)
    return {"tenkan": tenkan, "kijun": kijun, "span_a": span_a, "span_b": span_b, "chikou": chikou}

def _candle_patterns(df: pd.DataFrame) -> Dict[str, Any]:
    if len(df) < 4: return {}
    o, h, l, c = df["open"].values, df["high"].values, df["low"].values, df["close"].values
    n = len(c)-1
    body = abs(c[n]-o[n]); rng = h[n]-l[n]+EPS
    uw = h[n]-max(o[n],c[n]); lw = min(o[n],c[n])-l[n]
    res: Dict[str, Any] = {}
    # Engulfing
    if n >= 1:
        pb = abs(c[n-1]-o[n-1])
        if pb > 0 and body > pb and c[n-1] < o[n-1] and o[n] <= c[n-1] and c[n] >= o[n-1]:
            res["engulfing"] = "BULLISH"
        elif pb > 0 and body > pb and c[n-1] > o[n-1] and o[n] >= c[n-1] and c[n] <= o[n-1]:
            res["engulfing"] = "BEARISH"
    # Pin Bar
    if lw/rng >= 0.60 and body/rng <= 0.35: res["pin_bar"]="BULLISH"; res["hammer"]=True
    elif uw/rng >= 0.60 and body/rng <= 0.35: res["pin_bar"]="BEARISH"; res["shooting_star"]=True
    # Doji
    if body/rng < 0.08: res["doji"] = True
    # Marubozu
    if body/rng >= 0.88 and uw/rng < 0.06 and lw/rng < 0.06:
        res["marubozu"] = "BULLISH" if c[n] > o[n] else "BEARISH"
    # Inside Bar
    if n >= 1 and h[n] <= h[n-1] and l[n] >= l[n-1]: res["inside_bar"] = True
    # Outside Bar
    if n >= 1 and h[n] > h[n-1] and l[n] < l[n-1]: res["outside_bar"] = True
    # Morning/Evening Star
    if n >= 2:
        b1=abs(c[n-2]-o[n-2]); b2=abs(c[n-1]-o[n-1]); b3=abs(c[n]-o[n])
        if c[n-2]<o[n-2] and b2<b1*0.4 and c[n]>o[n] and c[n]>(o[n-2]+c[n-2])/2:
            res["morning_star"] = True
        if c[n-2]>o[n-2] and b2<b1*0.4 and c[n]<o[n] and c[n]<(o[n-2]+c[n-2])/2:
            res["evening_star"] = True
    # Three Soldiers / Three Crows
    if n >= 2:
        if all(c[n-i]>o[n-i] for i in range(3)) and all(o[n-i]>o[n-i-1] if i<2 else True for i in range(2)):
            res["three_soldiers"] = True
        if all(c[n-i]<o[n-i] for i in range(3)) and all(o[n-i]<o[n-i-1] if i<2 else True for i in range(2)):
            res["three_crows"] = True
    return res

def _find_order_blocks(df: pd.DataFrame, lookback: int = 80) -> Tuple[List[Dict], List[Dict]]:
    if len(df) < 5: return [], []
    df2 = df.iloc[-lookback:].reset_index(drop=True)
    o, h = df2["open"].values, df2["high"].values
    l, c = df2["low"].values,  df2["close"].values
    bull: List[Dict] = []; bear: List[Dict] = []
    for i in range(1, len(c)-2):
        body = abs(c[i]-o[i]); nb = abs(c[i+1]-o[i+1])
        if c[i]<o[i] and c[i+1]>o[i+1] and nb>body*1.5:
            bull.append({"idx":i,"top":o[i],"bottom":l[i],"mid":(o[i]+l[i])/2,
                         "type":"BULL_OB","strength":nb/(body+EPS)})
        if c[i]>o[i] and c[i+1]<o[i+1] and nb>body*1.5:
            bear.append({"idx":i,"top":h[i],"bottom":c[i],"mid":(h[i]+c[i])/2,
                         "type":"BEAR_OB","strength":nb/(body+EPS)})
    return bull[-5:], bear[-5:]

def _find_fvg(df: pd.DataFrame, sym: str = "EURUSD") -> Tuple[List[Dict], List[Dict]]:
    if len(df) < 4: return [], []
    h = df["high"].values; l = df["low"].values; c = df["close"].values
    atr_v = float(_atr(df, 14).iloc[-1]) if len(df) >= 14 else 0.001
    mn_g  = atr_v * 0.1
    bull: List[Dict] = []; bear: List[Dict] = []
    for i in range(1, len(c)-1):
        if l[i+1] > h[i-1] and (l[i+1]-h[i-1]) >= mn_g:
            bull.append({"idx":i,"top":l[i+1],"bottom":h[i-1],"mid":(l[i+1]+h[i-1])/2,"type":"BULL_FVG"})
        if h[i+1] < l[i-1] and (l[i-1]-h[i+1]) >= mn_g:
            bear.append({"idx":i,"top":l[i-1],"bottom":h[i+1],"mid":(l[i-1]+h[i+1])/2,"type":"BEAR_FVG"})
    return bull[-5:], bear[-5:]

def _detect_bos_mss(df: pd.DataFrame) -> Dict[str, Any]:
    if len(df) < 30: return {"bos": False, "mss": False, "direction": "NONE"}
    h = df["high"].values; l = df["low"].values; c = df["close"].values
    n = len(c)-1
    ph = max(h[max(0,n-20):n-2]); pl = min(l[max(0,n-20):n-2])
    res = {"bos": False, "mss": False, "direction": "NONE", "sweep": False}
    if c[n] > ph: res.update({"bos":True,"direction":"UP","level":ph})
    elif c[n] < pl: res.update({"bos":True,"direction":"DOWN","level":pl})
    if n >= 5:
        sh5 = max(h[-6:-2]); sl5 = min(l[-6:-2])
        if h[n] > sh5 and c[n] < sh5: res.update({"sweep":True,"sweep_dir":"UP_SWEEP"})
        elif l[n] < sl5 and c[n] > sl5: res.update({"sweep":True,"sweep_dir":"DOWN_SWEEP"})
    return res

def _fibonacci(high: float, low: float) -> Dict[str, float]:
    diff = high - low
    levels = {0.0:0.0,0.236:0.236,0.382:0.382,0.5:0.5,0.618:0.618,0.705:0.705,0.786:0.786,1.0:1.0}
    res = {f"fib_{int(k*1000):04d}": round(high-diff*v, 8) for k,v in levels.items()}
    res["ote_start"] = round(high-diff*0.618, 8)
    res["ote_end"]   = round(high-diff*0.786, 8)
    return res

def _volume_profile(df: pd.DataFrame, bins: int = 20) -> Dict[str, float]:
    if len(df) < 5: return {}
    tp = (df["high"]+df["low"]+df["close"])/3
    v  = df.get("volume", pd.Series(np.ones(len(df)), index=df.index))
    if v.sum() <= 0: v = pd.Series(np.ones(len(df)), index=df.index)
    mn, mx = tp.min(), tp.max()
    if mx == mn: return {"poc": float(tp.iloc[-1])}
    edges = np.linspace(mn, mx, bins+1)
    vols  = np.array([float(v[(tp >= edges[i]) & (tp < edges[i+1])].sum()) for i in range(bins)])
    poc_i = int(np.argmax(vols))
    poc   = (edges[poc_i]+edges[poc_i+1])/2
    tot   = vols.sum(); tgt = tot*0.70; cum = 0.0
    lo = hi = poc_i
    while cum < tgt and (lo > 0 or hi < bins-1):
        lv = vols[lo-1] if lo > 0 else 0
        hv = vols[hi+1] if hi < bins-1 else 0
        if lv >= hv and lo > 0: lo -= 1; cum += lv
        elif hi < bins-1: hi += 1; cum += hv
        else: break
    return {"poc":round(float(poc),6),
            "vah":round(float((edges[hi]+edges[hi+1])/2),6),
            "val":round(float((edges[lo]+edges[lo+1])/2),6)}

def _inst_flow(df: pd.DataFrame) -> float:
    if len(df) < 20: return 0.0
    c = df["close"].values; v = df.get("volume", pd.Series(np.ones(len(df)))).values
    tp = (df["high"].values+df["low"].values+c)/3
    vwap_v = np.cumsum(tp*v)/(np.cumsum(v)+EPS)
    slope = float(np.polyfit(range(min(20,len(vwap_v))), vwap_v[-20:], 1)[0])
    rng = float(np.ptp(c[-20:]))+EPS
    return float(np.clip(slope/rng*50, -1.0, 1.0))

# ==============================================================================
# SEHEMU 5: DATA FETCHER — KUPATA DATA YA CHART
# ==============================================================================

class MTFDataFetcher:
    """
    Inapata OHLCV data kwa timeframes zote tisa.
    Priority: SYMBOL_INFO cache → yfinance → synthetic fallback
    Inasaidia H4 kwa resampling ya H1 data.
    Inasaidia Monthly (MN1) kwa "1mo" period.
    """

    def __init__(self):
        self._rate_limits: Dict[str, float] = {}
        self._lock = threading.Lock()

    def _get_ticker(self, symbol: str) -> str:
        """Pata yfinance ticker kwa symbol."""
        if _CFG:
            info = cfg.get_symbol_info(symbol)
            if info: return info.get("yfinance_ticker", "")
        fallback = {
            "XAUUSD": "GC=F",    "XAUUSDm": "GC=F",
            "BTCUSD": "BTC-USD",  "BTCUSDm": "BTC-USD",
            "USTECH": "NQ=F",     "USTECHm": "NQ=F",
            "US30":   "YM=F",     "US30m":   "YM=F",
            "EURUSD": "EURUSD=X", "EURUSDm": "EURUSD=X",
            "GBPUSD": "GBPUSD=X", "GBPUSDm": "GBPUSD=X",
            "USDJPY": "USDJPY=X", "USDJPYm": "USDJPY=X",
            "USOil":  "CL=F",
        }
        return fallback.get(symbol, "")

    def _is_synthetic(self, symbol: str) -> bool:
        if _CFG:
            info = cfg.get_symbol_info(symbol)
            if info: return bool(info.get("is_synthetic", False))
        return "Volatility" in symbol

    def fetch(self, symbol: str, tf: Timeframe, bars: int = 0) -> Optional[pd.DataFrame]:
        """Pata OHLCV data kwa symbol na timeframe."""
        if bars == 0: bars = TF_BARS_NEEDED.get(tf, 300)
        cache_key = f"{symbol}_{tf.value}_{bars}"
        ttl       = TF_CACHE_TTL.get(tf, 300)
        cached    = CACHE.get("mtf_data", cache_key, ttl)
        if cached is not None and len(cached) >= MIN_BARS: return cached

        df = None
        if self._is_synthetic(symbol):
            df = self._fetch_synthetic(symbol, tf, bars)
        elif _YF:
            df = self._fetch_yf(symbol, tf, bars)
        if df is None or len(df) < MIN_BARS:
            df = self._fetch_synthetic(symbol, tf, bars)
            if df is not None: df.attrs["synthetic"] = True

        if df is not None and len(df) >= MIN_BARS:
            df = df.tail(bars)
            CACHE.set("mtf_data", cache_key, df, ttl)
        return df

    def _fetch_yf(self, symbol: str, tf: Timeframe, bars: int) -> Optional[pd.DataFrame]:
        if not _YF: return None
        ticker = self._get_ticker(symbol)
        if not ticker: return None
        params = YF_PARAMS.get(tf, {"interval": "1h", "period": "730d"})
        try:
            warnings.filterwarnings("ignore")
            t   = yf.Ticker(ticker)
            raw = t.history(period=params["period"], interval=params["interval"])
            if raw is None or raw.empty: return None
            raw.columns = [str(c).lower().strip() for c in raw.columns]
            rename_map = {"adj close": "close", "adj_close": "close"}
            raw = raw.rename(columns=rename_map)
            cols = [c for c in ["open","high","low","close","volume"] if c in raw.columns]
            df = raw[cols].copy().dropna()
            if "volume" not in df.columns: df["volume"] = 0.0
            if not isinstance(df.index, pd.DatetimeIndex):
                df.index = pd.to_datetime(df.index, utc=True)
            df = df.sort_index()
            # Resample 1h → 4h kwa H4
            if tf == Timeframe.H4:
                df = self._resample(df, "4h")
            return df.tail(bars) if len(df) >= MIN_BARS else None
        except Exception as e:
            logger.debug(f"yfinance {symbol} {tf.value}: {e}")
            return None

    def _resample(self, df: pd.DataFrame, freq: str) -> pd.DataFrame:
        """Resample dataframe kwa frequency tofauti."""
        try:
            resampled = df.resample(freq).agg({
                "open"  : "first",
                "high"  : "max",
                "low"   : "min",
                "close" : "last",
                "volume": "sum",
            }).dropna()
            return resampled
        except Exception:
            return df

    def _fetch_synthetic(self, symbol: str, tf: Timeframe, bars: int = 300) -> pd.DataFrame:
        """Tengeneza data ya synthetic kwa majaribio au kama fallback."""
        seed = hash(f"{symbol}_{tf.value}") % (2**31)
        rng  = np.random.default_rng(abs(seed))
        mins = TF_MINUTES.get(tf, 60)
        # Chagua vigezo kulingana na symbol
        info = cfg.get_symbol_info(symbol) if _CFG else {}
        if info:
            cat = info.get("category", "forex")
            if cat == "crypto": sigma = 0.003
            elif cat == "synthetic": sigma = 0.002
            elif cat == "commodity": sigma = 0.001
            elif cat == "index": sigma = 0.0008
            else: sigma = 0.0005
        else:
            sigma = 0.001
        sigma *= math.sqrt(mins)
        # Base price
        base_prices = {
            "XAUUSD": 2000.0, "XAUUSDm": 2000.0,
            "BTCUSD": 60000.0, "BTCUSDm": 60000.0,
            "EURUSD": 1.1000, "EURUSDm": 1.1000,
            "GBPUSD": 1.2500, "GBPUSDm": 1.2500,
            "USDJPY": 150.0,  "USDJPYm": 150.0,
            "USTECH": 18000.0,"USTECHm": 18000.0,
            "US30":   38000.0,"US30m":   38000.0,
            "USOil":  80.0,
            "Volatility 75 Index": 500.0,
            "Volatility 90 Index": 500.0,
        }
        start = base_prices.get(symbol, 1000.0)
        n_bars = bars + 10
        # Geometric Brownian Motion with slight trend
        drift = rng.uniform(-0.0001, 0.0001)
        prices = [start]
        for _ in range(n_bars * 4):
            prices.append(prices[-1] * math.exp(drift + rng.normal(0, sigma)))
        rows = []
        for i in range(0, len(prices)-3, 4):
            ch = prices[i:i+4]
            if len(ch) < 4: break
            o, c_p = ch[0], ch[-1]
            h_p = max(ch) * (1 + rng.uniform(0, sigma*0.5))
            l_p = min(ch) * (1 - rng.uniform(0, sigma*0.5))
            rows.append({"open": round(o,8), "high": round(h_p,8),
                         "low": round(l_p,8), "close": round(c_p,8),
                         "volume": float(rng.integers(100, 100000))})
        df = pd.DataFrame(rows[-bars:])
        freq_str = f"{mins}min" if mins < 1440 else ("1D" if mins < 10080 else "1W")
        if mins >= 43200: freq_str = "1ME"
        try:
            df.index = pd.date_range(end=datetime.now(timezone.utc), periods=len(df), freq=freq_str)
        except Exception:
            df.index = pd.date_range(end=datetime.now(timezone.utc), periods=len(df), freq="1h")
        return df

    def fetch_all(
        self,
        symbol  : str,
        tfs     : List[Timeframe],
        workers : int = 6,
    ) -> Dict[Timeframe, Optional[pd.DataFrame]]:
        """Pata data za timeframes zote kwa wakati mmoja (threads)."""
        results: Dict[Timeframe, Optional[pd.DataFrame]] = {}
        lock    = threading.Lock()

        def _run(tf: Timeframe):
            df = self.fetch(symbol, tf)
            with lock:
                results[tf] = df

        threads = [threading.Thread(target=_run, args=(tf,), daemon=True) for tf in tfs]
        # Launch kwa batches
        batch = workers
        for i in range(0, len(threads), batch):
            grp = threads[i:i+batch]
            for t in grp: t.start()
            for t in grp: t.join(timeout=40)
        return results


MTF_FETCHER = MTFDataFetcher()

# ==============================================================================
# SEHEMU 6: TIMEFRAME ANALYZER — UCHAMBUZI WA KILA TIMEFRAME
# ==============================================================================

class TimeframeAnalyzer:
    """
    Inachambua dataframe ya timeframe moja na kutoa TFAnalysis kamili.
    Inafanya indicators ZOTE: RSI, MACD, ADX, EMA, BB, Stoch, CCI,
    Williams %R, ATR, VWAP, Ichimoku (H4+), Pivot Points, FVG, OB, BOS,
    Candle Patterns, Volume Profile, Fibonacci, na zaidi.
    """

    def analyse(
        self,
        symbol  : str,
        tf      : Timeframe,
        df      : Optional[pd.DataFrame],
        bars    : int = 300,
    ) -> TFAnalysis:
        """Fanya uchambuzi kamili wa timeframe moja."""
        ana = TFAnalysis(symbol=symbol, timeframe=tf, timestamp=datetime.now(timezone.utc))

        if df is None or len(df) < 20:
            ana.error_msg = f"Data haitoshi ({len(df) if df is not None else 0} bars)"
            return ana

        if len(df) > bars: df = df.iloc[-bars:]
        ana.bars_count = len(df)
        ana.data_source = "synthetic" if df.attrs.get("synthetic") else "yfinance"

        c = df["close"]; h = df["high"]; l = df["low"]
        o = df["open"];  n = len(c)-1

        ana.price       = round(float(c.iloc[-1]), 8)
        ana.open_price  = round(float(o.iloc[-1]), 8)
        ana.high_price  = round(float(h.max()), 8)
        ana.low_price   = round(float(l.min()), 8)
        ana.prev_close  = round(float(c.iloc[-2]) if len(c)>1 else ana.price, 8)
        if ana.prev_close > 0:
            ana.candle_change_pct = round((ana.price-ana.prev_close)/ana.prev_close*100, 4)

        # ── RSI ───────────────────────────────────────────────────────────────
        try:
            rsi_s = _rsi(c, RSI_P)
            rsi_v = float(rsi_s.dropna().iloc[-1]) if not rsi_s.dropna().empty else 50.0
            ana.rsi = round(rsi_v, 1)
            ana.rsi_prev = round(float(rsi_s.dropna().iloc[-2]) if len(rsi_s.dropna()) > 1 else 50.0, 1)
            if rsi_v >= 70: ana.rsi_zone = "OVERBOUGHT"
            elif rsi_v <= 30: ana.rsi_zone = "OVERSOLD"
            elif rsi_v > 55: ana.rsi_zone = "BULLISH"
            elif rsi_v < 45: ana.rsi_zone = "BEARISH"
            else: ana.rsi_zone = "NEUTRAL"
            # RSI Divergence
            if len(rsi_s.dropna()) >= 20:
                last_rsi = rsi_s.dropna()
                lo_r = np.argmin(c.values[-20:]); hi_r = np.argmax(c.values[-20:])
                rsi_last = last_rsi.values[-20:]
                if lo_r < 17 and c.values[-1] < c.values[-20+lo_r] and rsi_last[-1] > rsi_last[lo_r]:
                    ana.rsi_divergence = "BULLISH"
                elif hi_r < 17 and c.values[-1] > c.values[-20+hi_r] and rsi_last[-1] < rsi_last[hi_r]:
                    ana.rsi_divergence = "BEARISH"
        except Exception: pass

        # ── MACD ──────────────────────────────────────────────────────────────
        try:
            ml, ms, mh = _macd(c, MACD_F, MACD_S, MACD_SIG)
            ana.macd_line        = round(float(ml.iloc[-1]), 8)
            ana.macd_signal_line = round(float(ms.iloc[-1]), 8)
            ana.macd_hist        = round(float(mh.iloc[-1]), 8)
            ana.macd_bias = "BULLISH" if ana.macd_line > ana.macd_signal_line else "BEARISH"
            if len(ml) >= 2:
                prev = "BULLISH" if float(ml.iloc[-2]) > float(ms.iloc[-2]) else "BEARISH"
                if ana.macd_bias != prev:
                    ana.macd_cross = "BULL_CROSS" if ana.macd_bias == "BULLISH" else "BEAR_CROSS"
        except Exception: pass

        # ── ADX ────────────────────────────────────────────────────────────────
        try:
            if len(df) >= ADX_P + 5:
                adx_s, pdi_s, mdi_s = _adx(df, ADX_P)
                ana.adx      = round(float(adx_s.dropna().iloc[-1]), 1)
                ana.plus_di  = round(float(pdi_s.dropna().iloc[-1]), 1)
                ana.minus_di = round(float(mdi_s.dropna().iloc[-1]), 1)
                if ana.adx >= 40: ana.adx_regime = "EXTREME"
                elif ana.adx >= 25: ana.adx_regime = "STRONG"
                elif ana.adx >= 15: ana.adx_regime = "MODERATE"
                else: ana.adx_regime = "WEAK"
                ana.is_trending = ana.adx >= 20
        except Exception: pass

        # ── ATR ────────────────────────────────────────────────────────────────
        try:
            atr_s       = _atr(df, ATR_P)
            ana.atr     = round(float(atr_s.dropna().iloc[-1]), 8)
            ana.atr_14  = ana.atr
            if len(df) >= 5:
                atr5 = _atr(df, 5)
                ana.atr_5 = round(float(atr5.dropna().iloc[-1]), 8)
            ana.atr_pips = round(PIP.price_to_pips(symbol, ana.atr), 1)
            if ana.price > 0: ana.atr_pct = round(ana.atr/ana.price*100, 4)
        except Exception: pass

        # ── EMAs ───────────────────────────────────────────────────────────────
        try:
            def get_ema(n: int) -> float:
                s = _ema(c, n)
                return round(float(s.iloc[-1]) if not s.empty else ana.price, 8)
            ana.ema8   = get_ema(8)
            ana.ema21  = get_ema(21)
            ana.ema50  = get_ema(50)
            ana.ema100 = get_ema(100) if len(c) >= 100 else ana.ema50
            ana.ema200 = get_ema(200) if len(c) >= 200 else ana.ema100
            p = ana.price
            if p > ana.ema8 > ana.ema21 > ana.ema50:
                ana.ema_alignment = "STRONG_BULLISH"
            elif p > ana.ema8 > ana.ema21:
                ana.ema_alignment = "BULLISH"
            elif p < ana.ema8 < ana.ema21 < ana.ema50:
                ana.ema_alignment = "STRONG_BEARISH"
            elif p < ana.ema8 < ana.ema21:
                ana.ema_alignment = "BEARISH"
            elif p > ana.ema50 and p > ana.ema100:
                ana.ema_alignment = "ABOVE_TREND"
            elif p < ana.ema50 and p < ana.ema100:
                ana.ema_alignment = "BELOW_TREND"
            else:
                ana.ema_alignment = "MIXED"
            if ana.ema21 > 0:
                ana.price_vs_ema20 = round((p-ana.ema21)/ana.ema21*100, 3)
        except Exception: pass

        # ── Bollinger Bands ────────────────────────────────────────────────────
        try:
            bb_u, bb_m, bb_l = _bb(c, BB_P, 2.0)
            ana.bb_upper = round(float(bb_u.iloc[-1]), 8)
            ana.bb_mid   = round(float(bb_m.iloc[-1]), 8)
            ana.bb_lower = round(float(bb_l.iloc[-1]), 8)
            bb_range     = ana.bb_upper - ana.bb_lower
            if bb_range > 0:
                ana.bb_width    = round(bb_range/(ana.bb_mid+EPS)*100, 3)
                ana.bb_position = round((ana.price-ana.bb_lower)/bb_range, 3)
            if len(df) >= 50:
                bb_w_avg = float((bb_u-bb_l).rolling(30).mean().iloc[-1]/(bb_m.rolling(30).mean().iloc[-1]+EPS))
                ana.bb_squeeze = (bb_range/(ana.bb_mid+EPS)) < bb_w_avg*0.70
            # Breakout
            if ana.price > ana.bb_upper: ana.bb_breakout = "UP"
            elif ana.price < ana.bb_lower: ana.bb_breakout = "DOWN"
        except Exception: pass

        # ── Stochastic ────────────────────────────────────────────────────────
        try:
            sk, sd = _stoch(df)
            ana.stoch_k = round(float(sk.dropna().iloc[-1]), 1)
            ana.stoch_d = round(float(sd.dropna().iloc[-1]), 1)
            if ana.stoch_k >= 80: ana.stoch_signal = "OVERBOUGHT"
            elif ana.stoch_k <= 20: ana.stoch_signal = "OVERSOLD"
            elif ana.stoch_k > ana.stoch_d: ana.stoch_signal = "BULLISH"
            else: ana.stoch_signal = "BEARISH"
        except Exception: pass

        # ── CCI ───────────────────────────────────────────────────────────────
        try:
            cci_s = _cci(df, 14)
            ana.cci = round(float(cci_s.dropna().iloc[-1]), 1)
            if ana.cci > 100: ana.cci_signal = "OVERBOUGHT"
            elif ana.cci < -100: ana.cci_signal = "OVERSOLD"
            elif ana.cci > 0: ana.cci_signal = "BULLISH"
            else: ana.cci_signal = "BEARISH"
        except Exception: pass

        # ── Williams %R ───────────────────────────────────────────────────────
        try:
            wr_s = _williams_r(df, 14)
            ana.williams_r = round(float(wr_s.dropna().iloc[-1]), 1)
            if ana.williams_r > -20: ana.williams_signal = "OVERBOUGHT"
            elif ana.williams_r < -80: ana.williams_signal = "OVERSOLD"
            elif ana.williams_r > -50: ana.williams_signal = "BULLISH"
            else: ana.williams_signal = "BEARISH"
        except Exception: pass

        # ── VWAP ──────────────────────────────────────────────────────────────
        try:
            vwap_s = _vwap(df)
            ana.vwap = round(float(vwap_s.iloc[-1]), 8)
            if ana.vwap > 0: ana.price_vs_vwap = round((ana.price-ana.vwap)/ana.vwap*100, 3)
        except Exception: pass

        # ── Momentum & ROC ────────────────────────────────────────────────────
        try:
            mom_s = _momentum(c, 10); roc_s = _roc(c, 10)
            ana.momentum = round(float(mom_s.dropna().iloc[-1]), 8)
            ana.roc      = round(float(roc_s.dropna().iloc[-1]), 3)
        except Exception: pass

        # ── Historical Volatility ──────────────────────────────────────────────
        try:
            ana.hist_vol = _hist_vol(c, 20)
            if ana.hist_vol < 5:    ana.vol_regime = "very_low"
            elif ana.hist_vol < 15: ana.vol_regime = "low"
            elif ana.hist_vol < 30: ana.vol_regime = "normal"
            elif ana.hist_vol < 50: ana.vol_regime = "elevated"
            elif ana.hist_vol < 80: ana.vol_regime = "high"
            else:                   ana.vol_regime = "extreme"
            if len(c) >= 40:
                hv_s = _hist_vol(c.iloc[-10:], min(10, len(c.iloc[-10:])-2))
                hv_l = _hist_vol(c.iloc[-40:], 20)
                ana.vol_expanding   = hv_s > hv_l*1.15
                ana.vol_contracting = hv_s < hv_l*0.85
        except Exception: pass

        # ── Market Structure ───────────────────────────────────────────────────
        try:
            lb = max(5, min(20, len(df)//5))
            ana.swing_high = round(float(h.iloc[-lb*2:].max()), 8)
            ana.swing_low  = round(float(l.iloc[-lb*2:].min()),  8)
            if len(df) >= lb*4:
                ana.prev_swing_high = round(float(h.iloc[-lb*4:-lb*2].max()), 8)
                ana.prev_swing_low  = round(float(l.iloc[-lb*4:-lb*2].min()),  8)
            # HH/HL/LH/LL
            if ana.prev_swing_high > 0:
                ana.is_higher_high = ana.swing_high > ana.prev_swing_high
                ana.is_higher_low  = ana.swing_low  > ana.prev_swing_low
                ana.is_lower_high  = ana.swing_high < ana.prev_swing_high
                ana.is_lower_low   = ana.swing_low  < ana.prev_swing_low
            # Trend direction
            if ana.ema_alignment in ("BULLISH","STRONG_BULLISH") and ana.macd_bias == "BULLISH":
                ana.trend_direction = "BULLISH"
                ana.trend_strength  = round(min(1.0, ana.adx/50 + 0.2), 3)
            elif ana.ema_alignment in ("BEARISH","STRONG_BEARISH") and ana.macd_bias == "BEARISH":
                ana.trend_direction = "BEARISH"
                ana.trend_strength  = round(min(1.0, ana.adx/50 + 0.2), 3)
            else:
                ana.trend_direction = "NEUTRAL"
                ana.trend_strength  = round(ana.adx/100, 3)
            # Premium/Discount
            if ana.swing_high > ana.swing_low:
                mid = (ana.swing_high+ana.swing_low)/2
                if ana.price > mid*1.001:   ana.premium_discount = "premium"
                elif ana.price < mid*0.999: ana.premium_discount = "discount"
                else:                       ana.premium_discount = "equilibrium"
            # Market structure label
            if ana.is_higher_high and ana.is_higher_low:
                ana.market_structure = "bullish_trend"
            elif ana.is_lower_high and ana.is_lower_low:
                ana.market_structure = "bearish_trend"
            elif ana.bb_squeeze:
                ana.market_structure = "squeeze"
            else:
                ana.market_structure = "range"
        except Exception: pass

        # ── ICT: Order Blocks ─────────────────────────────────────────────────
        try:
            ana.order_blocks_bull, ana.order_blocks_bear = _find_order_blocks(df)
        except Exception: pass

        # ── ICT: Fair Value Gaps ───────────────────────────────────────────────
        try:
            ana.fvg_bull, ana.fvg_bear = _find_fvg(df, symbol)
        except Exception: pass

        # ── ICT: BOS / MSS / Liquidity ────────────────────────────────────────
        try:
            struct = _detect_bos_mss(df)
            ana.bos_detected    = struct["bos"]
            ana.mss_detected    = struct["mss"]
            ana.bos_direction   = struct["direction"]
            ana.liquidity_sweep = struct.get("sweep", False)
            ana.sweep_direction = struct.get("sweep_dir", "NONE")
        except Exception: pass

        # ── Candle Patterns ────────────────────────────────────────────────────
        try:
            pats = _candle_patterns(df)
            ana.engulfing     = pats.get("engulfing")
            ana.pin_bar       = pats.get("pin_bar")
            ana.doji          = pats.get("doji", False)
            ana.marubozu      = pats.get("marubozu")
            ana.hammer        = pats.get("hammer", False)
            ana.shooting_star = pats.get("shooting_star", False)
            ana.inside_bar    = pats.get("inside_bar", False)
            ana.outside_bar   = pats.get("outside_bar", False)
            ana.morning_star  = pats.get("morning_star", False)
            ana.evening_star  = pats.get("evening_star", False)
            ana.three_soldiers= pats.get("three_soldiers", False)
            ana.three_crows   = pats.get("three_crows", False)
        except Exception: pass

        # ── Volume ─────────────────────────────────────────────────────────────
        try:
            v_col = df.get("volume", None)
            if v_col is not None:
                avg_v = float(v_col.rolling(20).mean().iloc[-1])
                cur_v = float(v_col.iloc[-1])
                if avg_v > 0:
                    ana.volume_ratio = round(cur_v/avg_v, 2)
                    ana.volume_spike = ana.volume_ratio >= 2.0
            ana.inst_flow = round(_inst_flow(df), 3)
        except Exception: pass

        # ── Pivot Points (H4 na juu zaidi) ────────────────────────────────────
        if tf in (Timeframe.H4, Timeframe.D1, Timeframe.W1, Timeframe.MN1):
            try:
                pvts = _pivot_points(df)
                if pvts:
                    ana.pivot = pvts.get("pp", 0.0)
                    ana.r1 = pvts.get("r1",0.0); ana.r2 = pvts.get("r2",0.0)
                    ana.r3 = pvts.get("r3",0.0); ana.s1 = pvts.get("s1",0.0)
                    ana.s2 = pvts.get("s2",0.0); ana.s3 = pvts.get("s3",0.0)
            except Exception: pass

        # ── Ichimoku (H4 na juu zaidi) ─────────────────────────────────────────
        if tf in (Timeframe.H4, Timeframe.D1, Timeframe.W1, Timeframe.MN1) and len(df) >= 60:
            try:
                ichi = _ichimoku(df)
                sa = float(ichi["span_a"].dropna().iloc[-1]) if not ichi["span_a"].dropna().empty else ana.price
                sb = float(ichi["span_b"].dropna().iloc[-1]) if not ichi["span_b"].dropna().empty else ana.price
                ct = max(sa, sb); cb = min(sa, sb)
                tk = float(ichi["tenkan"].dropna().iloc[-1]) if not ichi["tenkan"].dropna().empty else ana.price
                kj = float(ichi["kijun"].dropna().iloc[-1])  if not ichi["kijun"].dropna().empty else ana.price
                ana.tenkan = round(tk, 8); ana.kijun = round(kj, 8)
                ana.price_above_cloud = ana.price > ct
                ana.ichimoku_bull = (ana.price > ct and tk > kj and sa > sb)
                ana.ichimoku_bear = (ana.price < cb and tk < kj and sa < sb)
            except Exception: pass

        # ── Volume Profile ──────────────────────────────────────────────────────
        try:
            vp = _volume_profile(df)
            ana.poc = vp.get("poc"); ana.vah = vp.get("vah"); ana.val = vp.get("val")
        except Exception: pass

        # ── Fibonacci ───────────────────────────────────────────────────────────
        if ana.swing_high > ana.swing_low:
            try:
                fibs = _fibonacci(ana.swing_high, ana.swing_low)
                ana.fib_levels = fibs
                os = fibs.get("ote_start", 0); oe = fibs.get("ote_end", 0)
                if os > 0 and oe > 0: ana.ote_zone = (min(os,oe), max(os,oe))
            except Exception: pass

        # ── Liquidity Score ────────────────────────────────────────────────────
        try:
            ana.liquidity_score = round(min(
                ana.volume_ratio*0.25 + (ana.adx/60)*0.3 + 0.45, 1.0
            ), 2)
            if ana.swing_high > 0: ana.liquidity_above = round(ana.swing_high*1.001, 8)
            if ana.swing_low  > 0: ana.liquidity_below = round(ana.swing_low*0.999, 8)
        except Exception: pass

        # ── Session ─────────────────────────────────────────────────────────────
        try:
            sess = SESSION_ANALYZER.current_session()
            ana.session = sess.value if hasattr(sess, "value") else str(sess)
            kz, kz_name, kz_score = SESSION_ANALYZER.is_kill_zone()
            ana.kill_zone       = kz
            ana.kill_zone_name  = kz_name
            ana.kill_zone_score = kz_score
        except Exception: pass

        # ── Bull / Bear Scores ─────────────────────────────────────────────────
        ana.bull_score, ana.bear_score = self._compute_scores(ana, tf)

        # ── Signal Direction ────────────────────────────────────────────────────
        if ana.bull_score >= 60 and ana.bull_score > ana.bear_score*1.1:
            ana.signal = "BUY"
        elif ana.bear_score >= 60 and ana.bear_score > ana.bull_score*1.1:
            ana.signal = "SELL"
        else:
            ana.signal = "NEUTRAL"

        return ana

    def _compute_scores(self, a: TFAnalysis, tf: Timeframe) -> Tuple[float, float]:
        """Hesabu bull na bear scores (0-100)."""
        bull = 0.0; bear = 0.0

        # RSI (15 pts)
        if a.rsi <= 30: bull += 15
        elif a.rsi >= 70: bear += 15
        elif a.rsi < 45: bear += 5
        elif a.rsi > 55: bull += 5
        if a.rsi_divergence == "BULLISH": bull += 8
        elif a.rsi_divergence == "BEARISH": bear += 8

        # MACD (12 pts)
        if a.macd_bias == "BULLISH": bull += 8
        else: bear += 8
        if a.macd_cross == "BULL_CROSS": bull += 4
        elif a.macd_cross == "BEAR_CROSS": bear += 4

        # EMA (12 pts)
        ema_scores = {"STRONG_BULLISH":12,"BULLISH":8,"ABOVE_TREND":4,
                      "STRONG_BEARISH":12,"BEARISH":8,"BELOW_TREND":4}
        if a.ema_alignment in ("STRONG_BULLISH","BULLISH","ABOVE_TREND"):
            bull += ema_scores[a.ema_alignment]
        elif a.ema_alignment in ("STRONG_BEARISH","BEARISH","BELOW_TREND"):
            bear += ema_scores[a.ema_alignment]

        # ADX direction (10 pts)
        if a.adx >= 20:
            if a.plus_di > a.minus_di: bull += 10
            else: bear += 10

        # Bollinger (6 pts)
        if a.bb_position < 0.10: bull += 6
        elif a.bb_position > 0.90: bear += 6
        elif a.bb_position < 0.25: bull += 3
        elif a.bb_position > 0.75: bear += 3
        if a.bb_breakout == "UP": bull += 4
        elif a.bb_breakout == "DOWN": bear += 4

        # Stochastic (5 pts)
        if a.stoch_signal == "OVERSOLD": bull += 5
        elif a.stoch_signal == "OVERBOUGHT": bear += 5
        elif a.stoch_signal == "BULLISH": bull += 2
        elif a.stoch_signal == "BEARISH": bear += 2

        # CCI (4 pts)
        if a.cci_signal == "OVERSOLD": bull += 4
        elif a.cci_signal == "OVERBOUGHT": bear += 4

        # Williams %R (3 pts)
        if a.williams_signal == "OVERSOLD": bull += 3
        elif a.williams_signal == "OVERBOUGHT": bear += 3

        # VWAP (3 pts)
        if a.price_vs_vwap > 0: bull += 3
        elif a.price_vs_vwap < 0: bear += 3

        # Structure (10 pts)
        if a.is_higher_high and a.is_higher_low: bull += 10
        elif a.is_lower_high and a.is_lower_low: bear += 10

        # BOS/MSS (8 pts)
        if a.bos_direction == "UP": bull += 8
        elif a.bos_direction == "DOWN": bear += 8
        if a.mss_detected:
            if a.bos_direction == "UP": bull += 4
            elif a.bos_direction == "DOWN": bear += 4

        # Candle patterns (10 pts)
        if a.engulfing == "BULLISH": bull += 8
        elif a.engulfing == "BEARISH": bear += 8
        if a.pin_bar == "BULLISH": bull += 6
        elif a.pin_bar == "BEARISH": bear += 6
        if a.hammer: bull += 4
        if a.shooting_star: bear += 4
        if a.morning_star: bull += 7
        if a.evening_star: bear += 7
        if a.three_soldiers: bull += 6
        if a.three_crows: bear += 6

        # ICT OBs / FVGs (8 pts)
        if len(a.order_blocks_bull) > 0: bull += 5
        if len(a.order_blocks_bear) > 0: bear += 5
        if len(a.fvg_bull) > 0: bull += 3
        if len(a.fvg_bear) > 0: bear += 3

        # Premium/Discount (5 pts)
        if a.premium_discount == "discount": bull += 5
        elif a.premium_discount == "premium": bear += 5

        # Liquidity sweep (reversal signal) (5 pts)
        if a.sweep_direction == "UP_SWEEP": bear += 5
        elif a.sweep_direction == "DOWN_SWEEP": bull += 5

        # Ichimoku (kwa H4+) (6 pts)
        if a.ichimoku_bull: bull += 6
        elif a.ichimoku_bear: bear += 6

        # Inst flow (5 pts)
        if a.inst_flow > 0.3: bull += 5
        elif a.inst_flow < -0.3: bear += 5

        # Volume spike (3 pts)
        if a.volume_spike:
            if a.macd_bias == "BULLISH": bull += 3
            else: bear += 3

        # Kill zone boost (5% ya jumla)
        if a.kill_zone:
            bull *= 1.06; bear *= 1.06

        # Momentum (4 pts)
        if a.momentum > 0 and a.roc > 0: bull += 4
        elif a.momentum < 0 and a.roc < 0: bear += 4

        return round(min(bull, 100), 1), round(min(bear, 100), 1)


TF_ANALYZER = TimeframeAnalyzer()

# ==============================================================================
# SEHEMU 7: HTF BIAS ENGINE — BIAS YA TIMEFRAMES ZA JUU
# ==============================================================================

class HTFBiasEngine:
    """
    Inachunguza timeframes za juu (Higher Timeframes) na kutoa bias
    inayothibitisha au kupingana na signal ya timeframe ndogo.

    Logic:
      - HTF BULLISH = timeframe ndogo BUY signals zinathibitishwa
      - HTF BEARISH = timeframe ndogo SELL signals zinathibitishwa
      - HTF NEUTRAL = hakuna confirmation — punguza confidence
      - HTF DISAGREES = counter-trend — ongeza tahadhari
    """

    def compute_bias(
        self,
        analyses    : Dict[Timeframe, Optional[TFAnalysis]],
        target_tf   : Timeframe,
    ) -> Tuple[str, bool, str, float]:
        """
        Hesabu HTF bias kwa target timeframe.
        Returns: (bias, is_confirmed, htf_tf_used, score)
        """
        htf_chain   = HTF_CHAIN.get(target_tf, [])
        if not htf_chain: return "NEUTRAL", False, "", 0.0

        bias_scores: Dict[str, float] = {"BULLISH": 0.0, "BEARISH": 0.0, "NEUTRAL": 0.0}
        htf_used    = ""
        weight_total = 0.0

        # Weights kwa HTFs (wa kwanza ana uzito zaidi)
        weights = [0.50, 0.30, 0.20]
        for i, htf in enumerate(htf_chain[:3]):
            ana = analyses.get(htf)
            if ana is None or ana.error_msg: continue
            w = weights[i] if i < len(weights) else 0.10
            weight_total += w
            if not htf_used: htf_used = htf.value

            if ana.trend_direction == "BULLISH":
                bias_scores["BULLISH"] += w
            elif ana.trend_direction == "BEARISH":
                bias_scores["BEARISH"] += w
            else:
                bias_scores["NEUTRAL"] += w

            # Extra weight kwa strong signals
            if ana.adx >= 30:
                if ana.trend_direction == "BULLISH": bias_scores["BULLISH"] += w*0.2
                elif ana.trend_direction == "BEARISH": bias_scores["BEARISH"] += w*0.2

        if weight_total == 0: return "NEUTRAL", False, "", 0.0

        # Normalize
        for k in bias_scores: bias_scores[k] /= weight_total

        # Chagua bias
        if bias_scores["BULLISH"] >= 0.55:
            bias = "BULLISH"
            score = bias_scores["BULLISH"]
        elif bias_scores["BEARISH"] >= 0.55:
            bias = "BEARISH"
            score = bias_scores["BEARISH"]
        else:
            bias = "NEUTRAL"
            score = bias_scores["NEUTRAL"]

        is_confirmed = score >= 0.60
        return bias, is_confirmed, htf_used, round(score, 3)

    def apply_to_analyses(self, analyses: Dict[Timeframe, Optional[TFAnalysis]]) -> None:
        """Weka HTF bias kwenye kila TFAnalysis inayopatikana."""
        for tf, ana in analyses.items():
            if ana is None or ana.error_msg: continue
            bias, confirmed, htf_tf, score = self.compute_bias(analyses, tf)
            ana.htf_bias       = bias
            ana.htf_confirmed  = confirmed
            ana.htf_timeframe  = htf_tf
            # Adjust bull/bear scores based on HTF
            if bias == "BULLISH" and confirmed:
                ana.bull_score = min(ana.bull_score * 1.15, 100)
            elif bias == "BEARISH" and confirmed:
                ana.bear_score = min(ana.bear_score * 1.15, 100)

    def dominant_trend(self, analyses: Dict[Timeframe, Optional[TFAnalysis]]) -> Tuple[str, Timeframe]:
        """Pata mwelekeo mkuu wa soko toka timeframes zote."""
        tfs_priority = [Timeframe.D1, Timeframe.H4, Timeframe.H1, Timeframe.W1, Timeframe.MN1]
        for tf in tfs_priority:
            ana = analyses.get(tf)
            if ana and not ana.error_msg and ana.trend_direction != "NEUTRAL":
                return ana.trend_direction, tf
        return "NEUTRAL", Timeframe.H4


HTF_ENGINE = HTFBiasEngine()

# ==============================================================================
# SEHEMU 8: TRADING STYLE CLASSIFIER — UBAINISHAJI WA STYLE
# ==============================================================================

class TradingStyleClassifier:
    """
    AI inayochagua trading style bora kwa kila symbol kulingana na:
      1. Timeframe iliyoambatishwa
      2. Uchambuzi wa indicators (ADX, ATR, regime, BB)
      3. HTF bias
      4. Session na Kill Zone
      5. Spread na volatility ya symbol

    Matokeo: StyleSignal + confidence + reasons
    """

    def compatible_styles(self, tf: Timeframe) -> List[TradingStyle]:
        """Ni styles zipi zinazofaa kwa timeframe hii?"""
        return TF_COMPATIBLE_STYLES.get(tf, [TradingStyle.NO_TRADE])

    def score_style(
        self,
        style       : TradingStyle,
        primary     : TFAnalysis,
        confirm     : Optional[TFAnalysis] = None,
        htf         : Optional[TFAnalysis] = None,
        entry       : Optional[TFAnalysis] = None,
    ) -> Tuple[float, str, List[str], List[str]]:
        """
        Toa score ya 0.0-1.0 na direction kwa style maalum.
        Returns: (confidence, direction, bull_reasons, bear_reasons)
        """
        params = STYLE_PARAMS.get(style, {})
        bull   = 0.0; bear = 0.0; total = 0.0
        br: List[str] = []; bsr: List[str] = []; wrn: List[str] = []

        # ── 1. Trend Direction (30 pts) ──────────────────────────────────────
        total += 30
        if primary.trend_direction == "BULLISH":
            bull += 30; br.append(f"Mwelekeo: BULLISH (ADX={primary.adx:.1f})")
        elif primary.trend_direction == "BEARISH":
            bear += 30; bsr.append(f"Mwelekeo: BEARISH (ADX={primary.adx:.1f})")
        else:
            bull += 8; bear += 8
            wrn.append("Mwelekeo wa NEUTRAL — hatari ya fakeout")

        # ── 2. EMA Alignment (18 pts) ────────────────────────────────────────
        total += 18
        ea = primary.ema_alignment
        if ea == "STRONG_BULLISH":  bull += 18; br.append("EMA stack: STRONG BULLISH (EMA8>21>50)")
        elif ea == "BULLISH":       bull += 12; br.append("EMA alignment: BULLISH")
        elif ea == "ABOVE_TREND":   bull += 7;  br.append("Bei juu ya EMA100")
        elif ea == "STRONG_BEARISH":bear += 18; bsr.append("EMA stack: STRONG BEARISH")
        elif ea == "BEARISH":       bear += 12; bsr.append("EMA alignment: BEARISH")
        elif ea == "BELOW_TREND":   bear += 7;  bsr.append("Bei chini ya EMA100")
        else: bull += 4; bear += 4

        # ── 3. RSI (12 pts) ───────────────────────────────────────────────────
        total += 12
        rsi_lo, rsi_hi = params.get("rsi_os", 30), params.get("rsi_ob", 70)
        if primary.rsi <= rsi_lo:
            bull += 12; br.append(f"RSI Oversold ({primary.rsi:.1f}) — rebound inatarajiwa")
        elif primary.rsi >= rsi_hi:
            bear += 12; bsr.append(f"RSI Overbought ({primary.rsi:.1f}) — reversal risk")
        elif primary.rsi > 55: bull += 6
        elif primary.rsi < 45: bear += 6
        if primary.rsi_divergence == "BULLISH": bull += 6; br.append("RSI Divergence: BULLISH")
        elif primary.rsi_divergence == "BEARISH": bear += 6; bsr.append("RSI Divergence: BEARISH")

        # ── 4. MACD (10 pts) ─────────────────────────────────────────────────
        total += 10
        if primary.macd_bias == "BULLISH": bull += 7; br.append("MACD: bullish momentum")
        else: bear += 7; bsr.append("MACD: bearish momentum")
        if primary.macd_cross == "BULL_CROSS": bull += 3; br.append("MACD Bull Cross!")
        elif primary.macd_cross == "BEAR_CROSS": bear += 3; bsr.append("MACD Bear Cross!")

        # ── 5. ADX Strength Filter ────────────────────────────────────────────
        min_adx = params.get("min_adx", 20.0)
        if primary.adx < min_adx - 5:
            wrn.append(f"ADX {primary.adx:.1f} — trend dhaifu sana kwa {style.value}")
            bull *= 0.85; bear *= 0.85
        elif primary.adx >= 35:
            if primary.plus_di > primary.minus_di: bull *= 1.10
            else: bear *= 1.10

        # ── 6. Structure & ICT (15 pts) ───────────────────────────────────────
        total += 15
        # HH/HL
        if primary.is_higher_high and primary.is_higher_low:
            bull += 10; br.append("Structure: HH+HL (mwelekeo wa juu)")
        elif primary.is_lower_high and primary.is_lower_low:
            bear += 10; bsr.append("Structure: LH+LL (mwelekeo wa chini)")
        # BOS/MSS
        if primary.bos_direction == "UP": bull += 5; br.append("BOS: Kuvunjika kwa structure juu")
        elif primary.bos_direction == "DOWN": bear += 5; bsr.append("BOS: Kuvunjika kwa structure chini")
        if primary.mss_detected:
            if primary.bos_direction == "UP": bull += 3
            else: bear += 3
        # OBs
        if len(primary.order_blocks_bull) > 0: bull += 4; br.append(f"Order Blocks Bullish: {len(primary.order_blocks_bull)}")
        if len(primary.order_blocks_bear) > 0: bear += 4; bsr.append(f"Order Blocks Bearish: {len(primary.order_blocks_bear)}")
        # FVGs
        if len(primary.fvg_bull) > 0: bull += 3; br.append(f"FVG Bullish: {len(primary.fvg_bull)}")
        if len(primary.fvg_bear) > 0: bear += 3; bsr.append(f"FVG Bearish: {len(primary.fvg_bear)}")
        # Premium/Discount
        if primary.premium_discount == "discount": bull += 5; br.append("Bei ipo Discount zone — BUY bora")
        elif primary.premium_discount == "premium": bear += 5; bsr.append("Bei ipo Premium zone — SELL bora")
        # Liquidity sweep reversal
        if primary.sweep_direction == "DOWN_SWEEP": bull += 4; br.append("Liquidity sweep down — reversal juu")
        elif primary.sweep_direction == "UP_SWEEP": bear += 4; bsr.append("Liquidity sweep up — reversal chini")

        # ── 7. Candle Patterns (12 pts) ───────────────────────────────────────
        total += 12
        if primary.engulfing == "BULLISH": bull += 9; br.append("Bullish Engulfing")
        elif primary.engulfing == "BEARISH": bear += 9; bsr.append("Bearish Engulfing")
        if primary.pin_bar == "BULLISH": bull += 7; br.append("Bullish Pin Bar")
        elif primary.pin_bar == "BEARISH": bear += 7; bsr.append("Bearish Pin Bar")
        if primary.hammer: bull += 5; br.append("Hammer candle")
        if primary.shooting_star: bear += 5; bsr.append("Shooting Star")
        if primary.morning_star: bull += 8; br.append("Morning Star pattern")
        if primary.evening_star: bear += 8; bsr.append("Evening Star pattern")
        if primary.three_soldiers: bull += 6; br.append("Three White Soldiers")
        if primary.three_crows: bear += 6; bsr.append("Three Black Crows")

        # ── 8. HTF Confirmation (25 pts extra) ───────────────────────────────
        if htf:
            total += 25
            if htf.trend_direction == "BULLISH":
                bull += 25; br.append(f"HTF ({htf.timeframe.value}) inathibitisha: BULLISH")
            elif htf.trend_direction == "BEARISH":
                bear += 25; bsr.append(f"HTF ({htf.timeframe.value}) inathibitisha: BEARISH")
            else:
                bull += 6; bear += 6
                wrn.append(f"HTF ({htf.timeframe.value}) ni NEUTRAL — hakuna confirmation")
            # Ichimoku confirmation (kwa swing/long)
            if style in (TradingStyle.SWING, TradingStyle.LONG_POSITION):
                if htf.ichimoku_bull: bull += 8; br.append("Ichimoku bullish confirmation")
                elif htf.ichimoku_bear: bear += 8; bsr.append("Ichimoku bearish confirmation")

        # ── 9. Confirm TF Alignment (15 pts extra) ───────────────────────────
        if confirm:
            total += 15
            if confirm.trend_direction == primary.trend_direction and primary.trend_direction != "NEUTRAL":
                if confirm.trend_direction == "BULLISH": bull += 15; br.append(f"Confirm TF ({confirm.timeframe.value}): inaungana BULLISH")
                else: bear += 15; bsr.append(f"Confirm TF ({confirm.timeframe.value}): inaungana BEARISH")
            else:
                wrn.append(f"Confirm TF ({confirm.timeframe.value}) haiungani primary")

        # ── 10. Entry TF (LTF) Signal (8 pts extra) ──────────────────────────
        if entry and style == TradingStyle.SCALPING:
            total += 8
            if entry.signal == "BUY": bull += 8; br.append(f"Entry TF ({entry.timeframe.value}) signal: BUY")
            elif entry.signal == "SELL": bear += 8; bsr.append(f"Entry TF ({entry.timeframe.value}) signal: SELL")

        # ── 11. Session / Kill Zone Bonus ────────────────────────────────────
        kz_bonus = params.get("kill_zone_bonus", 0.0)
        if primary.kill_zone and kz_bonus > 0:
            bp = kz_bonus * 20
            if primary.trend_direction == "BULLISH": bull += bp; br.append(f"Kill Zone: {primary.kill_zone_name}")
            elif primary.trend_direction == "BEARISH": bear += bp; bsr.append(f"Kill Zone: {primary.kill_zone_name}")

        ideal_sessions = params.get("ideal_sessions", [])
        if primary.session in ideal_sessions or "ALL" in ideal_sessions:
            bull *= 1.05; bear *= 1.05
        else:
            bull *= 0.95; bear *= 0.95

        # ── 12. Bollinger Band Position (6 pts) ───────────────────────────────
        if primary.bb_position < 0.10: bull += 6; br.append("Bei karibu na BB lower — BUY zone")
        elif primary.bb_position > 0.90: bear += 6; bsr.append("Bei karibu na BB upper — SELL zone")
        if primary.bb_squeeze:
            wrn.append("BB Squeeze — breakout inakuja, subiri direction")

        # ── 13. Stochastic + CCI + Williams ──────────────────────────────────
        osc_bull = osc_bear = 0
        if primary.stoch_signal == "OVERSOLD": osc_bull += 1
        elif primary.stoch_signal == "OVERBOUGHT": osc_bear += 1
        if primary.cci_signal == "OVERSOLD": osc_bull += 1
        elif primary.cci_signal == "OVERBOUGHT": osc_bear += 1
        if primary.williams_signal == "OVERSOLD": osc_bull += 1
        elif primary.williams_signal == "OVERBOUGHT": osc_bear += 1
        if osc_bull >= 2: bull += 6; br.append(f"Oscillators ({osc_bull}/3) zinaonyesha oversold")
        if osc_bear >= 2: bear += 6; bsr.append(f"Oscillators ({osc_bear}/3) zinaonyesha overbought")

        # ── Normalize ──────────────────────────────────────────────────────────
        if bull == 0 and bear == 0: return 0.0, "NEUTRAL", br, bsr

        max_score = max(bull, bear)
        if max_score <= 0: return 0.0, "NEUTRAL", br, bsr
        # Confidence = proportion ya bull/bear vs jumla
        total_actual = bull + bear
        if bull > bear:
            direction   = "BUY"
            confidence  = round(bull / (total_actual + EPS), 3)
        elif bear > bull:
            direction   = "SELL"
            confidence  = round(bear / (total_actual + EPS), 3)
        else:
            direction   = "NEUTRAL"
            confidence  = 0.0

        # Punguza confidence kama kuna warnings
        confidence *= (0.95 ** len(wrn))
        confidence  = round(max(0.0, min(1.0, confidence)), 3)
        return confidence, direction, br, bsr

    def auto_detect_style(
        self,
        analyses    : Dict[Timeframe, Optional[TFAnalysis]],
        symbol      : str,
        attached_tf : Optional[Timeframe] = None,
    ) -> Tuple[TradingStyle, float, str]:
        """
        Gundua style bora moja kwa moja kulingana na:
          - Timeframe iliyoambatishwa (attached_tf)
          - Uchambuzi wa indicators
          - HTF bias

        Returns: (style, confidence, direction)
        """
        if attached_tf:
            # Kama mtumiaji ameattach timeframe — tumia styles zinazofaa kwa TF hiyo
            compatible = self.compatible_styles(attached_tf)
            if len(compatible) == 1: return compatible[0], 0.70, "NEUTRAL"
            if len(compatible) > 1:
                # Score kila style inayofaa
                best_s, best_c, best_d = TradingStyle.NO_TRADE, 0.0, "NEUTRAL"
                for style in compatible:
                    tfs = STYLE_TF_MAP.get(style, {})
                    primary = analyses.get(tfs.get("primary", attached_tf))
                    confirm = analyses.get(tfs.get("confirm", attached_tf))
                    htf_ana = analyses.get(tfs.get("htf", attached_tf))
                    if primary is None: primary = analyses.get(attached_tf)
                    if primary is None: continue
                    conf, direc, _, _ = self.score_style(style, primary, confirm, htf_ana)
                    if conf > best_c: best_s, best_c, best_d = style, conf, direc
                if best_s != TradingStyle.NO_TRADE: return best_s, best_c, best_d

        # Auto-detect toka analyses zilizopo
        style_scores: Dict[TradingStyle, Tuple[float, str]] = {}
        for style, tf_map in STYLE_TF_MAP.items():
            primary = analyses.get(tf_map.get("primary", Timeframe.H1))
            confirm = analyses.get(tf_map.get("confirm", Timeframe.H4))
            htf_ana = analyses.get(tf_map.get("htf", Timeframe.D1))
            if primary is None: continue
            conf, direc, _, _ = self.score_style(style, primary, confirm, htf_ana)
            style_scores[style] = (conf, direc)

        if not style_scores: return TradingStyle.NO_TRADE, 0.0, "NEUTRAL"
        best = max(style_scores, key=lambda k: style_scores[k][0])
        return best, style_scores[best][0], style_scores[best][1]


STYLE_CLASSIFIER = TradingStyleClassifier()

# ==============================================================================
# SEHEMU 9: MTF STYLE ENGINE — KUUNDA STYLE RESULTS
# ==============================================================================

class MTFStyleEngine:
    """
    Inachukua analyses za timeframes zote na kuunda StyleResult kwa kila style.
    Kila style inachukua timeframes zake maalum.
    """

    def build_style(
        self,
        style       : TradingStyle,
        symbol      : str,
        broker      : str,
        analyses    : Dict[Timeframe, Optional[TFAnalysis]],
        balance     : float = 1000.0,
    ) -> StyleResult:
        """Unda StyleResult kwa style moja."""
        ts = datetime.now(timezone.utc)
        tf_map = STYLE_TF_MAP.get(style, {})
        primary_tf  = tf_map.get("primary", Timeframe.H1)
        confirm_tf  = tf_map.get("confirm", Timeframe.H4)
        entry_tf    = tf_map.get("entry",   Timeframe.M15)
        htf_tf      = tf_map.get("htf",     Timeframe.D1)

        primary = analyses.get(primary_tf)
        confirm = analyses.get(confirm_tf)
        entry   = analyses.get(entry_tf)
        htf     = analyses.get(htf_tf)

        res = StyleResult(
            style=style, symbol=symbol, broker=broker, timestamp=ts,
            primary_tf=primary_tf, confirm_tf=confirm_tf,
            entry_tf=entry_tf, htf_tf=htf_tf,
            primary_analysis=primary, confirm_analysis=confirm,
            entry_analysis=entry, htf_analysis=htf,
        )

        if primary is None:
            res.warnings.append(f"Primary TF ({primary_tf.value}) data haipatikani")
            return res

        # Score
        conf, direc, bull_r, bear_r = STYLE_CLASSIFIER.score_style(
            style, primary, confirm, htf, entry
        )
        res.confidence  = conf
        res.direction   = direc
        res.bull_reasons = bull_r
        res.bear_reasons = bear_r

        # Confluence level
        if conf >= 0.85: res.confluence_level = ConfluenceLevel.VERY_HIGH
        elif conf >= 0.70: res.confluence_level = ConfluenceLevel.HIGH
        elif conf >= 0.55: res.confluence_level = ConfluenceLevel.MODERATE
        elif conf >= 0.40: res.confluence_level = ConfluenceLevel.LOW
        else: res.confluence_level = ConfluenceLevel.VERY_LOW

        # Signal
        min_c = MIN_CONFIDENCE.get(style, 0.55)
        if conf >= min_c and direc == "BUY":
            if conf >= 0.80: res.signal = StyleSignal.STRONG_BUY
            elif conf >= 0.65: res.signal = StyleSignal.BUY
            else: res.signal = StyleSignal.WEAK_BUY
            res.is_valid = True
        elif conf >= min_c and direc == "SELL":
            if conf >= 0.80: res.signal = StyleSignal.STRONG_SELL
            elif conf >= 0.65: res.signal = StyleSignal.SELL
            else: res.signal = StyleSignal.WEAK_SELL
            res.is_valid = True
        else:
            res.signal = StyleSignal.NEUTRAL if direc == "NEUTRAL" else StyleSignal.NO_SIGNAL
            res.is_valid = False

        # Session
        try:
            sess = SESSION_ANALYZER.current_session()
            res.session = sess.value if hasattr(sess, "value") else str(sess)
            kz, kz_name, _ = SESSION_ANALYZER.is_kill_zone()
            res.kill_zone = kz; res.kill_zone_name = kz_name
        except Exception: pass

        # Score components
        if primary:
            res.trend_score     = round(primary.trend_strength * 100, 1)
            if primary.macd_hist != 0: res.momentum_score = round(abs(primary.macd_hist)/(abs(primary.macd_hist)+EPS)*100, 1)
            res.structure_score = round((1 if primary.market_structure != "range" else 0)*50 + (primary.adx/50)*50, 1)
            res.liquidity_score = round(primary.liquidity_score * 100, 1)
            res.session_score   = 80 if res.kill_zone else (60 if res.session in ("OVERLAP","LONDON","NEW_YORK") else 30)
            res.htf_score       = round((1 if htf and htf.trend_direction != "NEUTRAL" else 0.4)*100, 1) if htf else 40
            res.confluence_score = round(conf * 100, 1)

        # Trade parameters
        entry_price = primary.price if primary.price > 0 else 0.0
        atr_pips    = primary.atr_pips if primary.atr_pips > 0 else 30.0
        params      = STYLE_PARAMS.get(style, {})
        sl_mult     = params.get("sl_atr_mult", 1.5)
        rr_min      = params.get("tp_rr_min", 2.0)

        if entry_price > 0 and atr_pips > 0:
            sl_pips = round(atr_pips * sl_mult, 1)
            tp_pips = round(sl_pips * rr_min, 1)
            # Clamp
            info = cfg.get_symbol_info(symbol) if _CFG else {}
            if info:
                def_sl = float(info.get("default_sl_pips", 150))
                sl_pips = max(sl_pips, def_sl * 0.5)
                sl_pips = min(sl_pips, def_sl * 3.0)
                tp_pips = max(tp_pips, sl_pips * rr_min)

            res.sl_pips     = round(sl_pips, 1)
            res.tp_pips     = round(tp_pips, 1)
            res.rr_ratio    = round(tp_pips / (sl_pips + EPS), 2)
            res.entry_price = round(entry_price, PIP.digits(symbol) if hasattr(PIP, 'digits') else 5)

            if direc in ("BUY", "SELL"):
                try:
                    res.sl_price = PIP.sl_price(symbol, entry_price, sl_pips, direc)
                    res.tp_price = PIP.tp_price(symbol, entry_price, tp_pips, direc)
                except Exception: pass

            # Entry zone (±0.5 ATR toka entry)
            half_atr = PIP.pips_to_price(symbol, atr_pips * 0.5)
            res.entry_zone_hi = round(entry_price + half_atr, 8)
            res.entry_zone_lo = round(entry_price - half_atr, 8)

        # Lot sizing
        for bal, attr in [(50,"lot_50"),(100,"lot_100"),(500,"lot_500"),
                          (1000,"lot_1000"),(5000,"lot_5000"),(10000,"lot_10000")]:
            sl_f = res.sl_pips if res.sl_pips > 0 else atr_pips*1.5
            if _CFG:
                try:
                    lot = cfg.compute_lot_size_ai(
                        bal, 0, symbol, sl_f, conf,
                        primary.vol_regime if primary else "normal",
                        res.session, 0, 0, 0.0, style.value
                    )
                except Exception:
                    lot = PIP.lot_for_risk(symbol, bal, 0.01, sl_f) if hasattr(PIP,"lot_for_risk") else 0.001
            else:
                lot = PIP.lot_for_risk(symbol, bal, 0.01, sl_f) if hasattr(PIP,"lot_for_risk") else 0.001
            setattr(res, attr, lot)

        # Data quality
        sources = sum(1 for a in [primary, confirm, htf, entry] if a is not None)
        res.data_quality = round(sources / 4, 2)

        # Summary Swahili
        res.summary_sw = self._build_summary(res, symbol, style, primary)

        return res

    def _build_summary(self, res: StyleResult, sym: str, style: TradingStyle, primary: Optional[TFAnalysis]) -> str:
        params = STYLE_PARAMS.get(style, {})
        desc   = params.get("description_sw", "")
        emoji_map = {
            TradingStyle.SCALPING: "⚡",
            TradingStyle.INTRADAY: "📊",
            TradingStyle.SWING:    "🌊",
            TradingStyle.LONG_POSITION: "🏔️",
        }
        em = emoji_map.get(style, "📈")
        lines = [
            f"{em} {style.value} TRADING",
            f"   Symbol  : {sym}",
            f"   Signal  : {res.direction} ({res.signal.value})",
            f"   Conf    : {res.confidence*100:.1f}% ({res.confluence_level.value})",
        ]
        if res.entry_price > 0:
            lines += [
                f"   Entry   : {res.entry_price}",
                f"   SL      : {res.sl_price} ({res.sl_pips:.1f} pips)",
                f"   TP      : {res.tp_price} ({res.tp_pips:.1f} pips)",
                f"   R:R     : 1:{res.rr_ratio:.1f}",
                f"   Lot $1k : {res.lot_1000:.3f}",
            ]
        lines.append(f"   {desc}")
        if res.kill_zone: lines.append(f"   Kill Zone: {res.kill_zone_name}")
        return "\n".join(lines)

    def build_all_styles(
        self,
        symbol      : str,
        broker      : str,
        analyses    : Dict[Timeframe, Optional[TFAnalysis]],
        balance     : float = 1000.0,
    ) -> Dict[TradingStyle, StyleResult]:
        """Unda StyleResult kwa styles ZOTE 4."""
        results = {}
        for style in [TradingStyle.SCALPING, TradingStyle.INTRADAY,
                      TradingStyle.SWING, TradingStyle.LONG_POSITION]:
            results[style] = self.build_style(style, symbol, broker, analyses, balance)
        return results


MTF_STYLE_ENGINE = MTFStyleEngine()

# ==============================================================================
# SEHEMU 10: MTF CONFLUENCE SCORER
# ==============================================================================

class MTFConfluenceScorer:
    """
    Inahesabu confluence ya timeframes zote kwa style moja.
    Inachunguza: mwelekeo sawa, momentum sawa, signals sawa.
    """

    def score(self, res: StyleResult) -> float:
        """Pata confluence score ya 0.0-1.0."""
        analyses = [a for a in [res.primary_analysis, res.confirm_analysis,
                                 res.htf_analysis, res.entry_analysis] if a is not None]
        if not analyses: return 0.0

        # Hesabu consensus
        bull_count = sum(1 for a in analyses if a.trend_direction == "BULLISH")
        bear_count = sum(1 for a in analyses if a.trend_direction == "BEARISH")
        n = len(analyses)
        consensus = max(bull_count, bear_count) / n

        # Boost kwa HTF confirmation
        htf_boost = 0.10 if (res.htf_analysis and
                              res.htf_analysis.trend_direction == res.direction) else 0.0

        # Kill zone boost
        kz_boost = 0.05 if res.kill_zone else 0.0

        # Confidence ya primary
        primary_conf = res.confidence * 0.60

        score = round(min(consensus * 0.30 + primary_conf + htf_boost + kz_boost, 1.0), 3)
        return score

    def get_confluence_level(self, score: float) -> ConfluenceLevel:
        if score >= 0.85: return ConfluenceLevel.VERY_HIGH
        elif score >= 0.70: return ConfluenceLevel.HIGH
        elif score >= 0.55: return ConfluenceLevel.MODERATE
        elif score >= 0.40: return ConfluenceLevel.LOW
        return ConfluenceLevel.VERY_LOW


MTF_CONFLUENCE = MTFConfluenceScorer()

# ==============================================================================
# SEHEMU 11: MTF MANAGER — MKURUGENZI MKUU
# ==============================================================================

class MTFManager:
    """
    Mkurugenzi mkuu wa MTF analysis.
    Inafanya:
      1. Kupata data ya timeframes ZOTE 9 kwa kila symbol
      2. Kuchambua kila timeframe kikamilifu
      3. Kutumia HTF bias
      4. Kujenga StyleResults kwa styles ZOTE 4
      5. Kuchagua style bora moja kwa moja
      6. Kuunda ripoti kamili
    """

    def __init__(
        self,
        symbols     : Optional[List[str]] = None,
        balance     : float = 1000.0,
        workers     : int   = 6,
    ):
        self.symbols = symbols or (list(cfg.ALL_SYMBOL_NAMES) if _CFG else [])
        self.balance = balance
        self.workers = workers

    def analyse_symbol(
        self,
        symbol      : str,
        balance     : Optional[float]   = None,
        attached_tf : Optional[Timeframe]= None,
        broker      : Optional[str]      = None,
    ) -> MTFSymbolResult:
        """
        Fanya MTF analysis kamili kwa symbol moja.

        Args:
            symbol      : Jina la symbol (e.g. "XAUUSDm")
            balance     : Balance ya akaunti kwa lot sizing
            attached_tf : Timeframe iliyoambatishwa na mtumiaji
            broker      : "EXNESS" au "DERIV"

        Returns:
            MTFSymbolResult — matokeo kamili ya kila style
        """
        if balance is None: balance = self.balance
        if broker is None and _CFG:
            broker = cfg.SYMBOL_TO_BROKER.get(symbol, "UNKNOWN")
        if broker is None: broker = "UNKNOWN"

        ts     = datetime.now(timezone.utc)
        errors: List[str] = []
        warns:  List[str] = []

        # ── 1. Gundua timeframes zinazohitajika ─────────────────────────────
        tfs_needed: Set[Timeframe] = set()
        for style in [TradingStyle.SCALPING, TradingStyle.INTRADAY,
                      TradingStyle.SWING, TradingStyle.LONG_POSITION]:
            for tf in STYLE_ALL_TFS.get(style, []):
                tfs_needed.add(tf)
        # Ongeza attached_tf kama ipo
        if attached_tf: tfs_needed.add(attached_tf)
        # Ongeza HTF chains
        if attached_tf:
            for htf in HTF_CHAIN.get(attached_tf, [])[:2]:
                tfs_needed.add(htf)
        tfs_list = sorted(tfs_needed, key=lambda t: TF_MINUTES[t])

        # ── 2. Pata data ya timeframes zote ──────────────────────────────────
        logger.info(f"[MTF] {symbol}: Fetching {len(tfs_list)} timeframes...")
        raw_data: Dict[Timeframe, Optional[pd.DataFrame]] = MTF_FETCHER.fetch_all(
            symbol, tfs_list, workers=self.workers
        )

        # ── 3. Chambua kila timeframe ─────────────────────────────────────────
        analyses: Dict[Timeframe, Optional[TFAnalysis]] = {}
        for tf in tfs_list:
            df = raw_data.get(tf)
            try:
                analyses[tf] = TF_ANALYZER.analyse(symbol, tf, df)
            except Exception as e:
                errors.append(f"Uchambuzi wa {tf.value} umeshindwa: {e}")
                analyses[tf] = None

        # ── 4. Weka HTF bias ──────────────────────────────────────────────────
        HTF_ENGINE.apply_to_analyses(analyses)

        # ── 5. Pata mwelekeo mkuu ─────────────────────────────────────────────
        dominant_trend, dominant_tf = HTF_ENGINE.dominant_trend(analyses)

        # ── 6. Unda StyleResults kwa styles zote 4 ────────────────────────────
        style_results = MTF_STYLE_ENGINE.build_all_styles(symbol, broker, analyses, balance)

        # ── 7. Chagua style bora ──────────────────────────────────────────────
        # Kama mtumiaji ameattach timeframe, toa priority kwa styles zinazofaa
        if attached_tf:
            compatible = STYLE_CLASSIFIER.compatible_styles(attached_tf)
            valid_styles = {s: r for s, r in style_results.items()
                           if s in compatible and r.is_valid}
        else:
            valid_styles = {s: r for s, r in style_results.items() if r.is_valid}

        best_style  = TradingStyle.NO_TRADE
        best_conf   = 0.0
        best_dir    = "NEUTRAL"
        best_result = None
        if valid_styles:
            best_key = max(valid_styles, key=lambda k: valid_styles[k].confidence)
            best_style  = best_key
            best_conf   = valid_styles[best_key].confidence
            best_dir    = valid_styles[best_key].direction
            best_result = valid_styles[best_key]

        # ── 8. Pata session ya sasa ────────────────────────────────────────────
        sess_str = "OFF_PEAK"; kz = False; kz_name = ""
        try:
            sess = SESSION_ANALYZER.current_session()
            sess_str = sess.value if hasattr(sess, "value") else str(sess)
            kz, kz_name, _ = SESSION_ANALYZER.is_kill_zone()
        except Exception: pass

        # ── 9. Bei ya sasa ────────────────────────────────────────────────────
        cur_price = 0.0
        for tf in [Timeframe.M5, Timeframe.M15, Timeframe.H1]:
            ana = analyses.get(tf)
            if ana and ana.price > 0: cur_price = ana.price; break

        # ── 10. Data quality ───────────────────────────────────────────────────
        valid_analyses = sum(1 for a in analyses.values() if a and not a.error_msg)
        quality = round(valid_analyses / max(len(tfs_list), 1), 2)

        # ── 11. Summary Swahili ────────────────────────────────────────────────
        summary = _build_symbol_summary(
            symbol, broker, analyses, style_results, best_style,
            best_conf, best_dir, cur_price, dominant_trend, sess_str, kz, kz_name
        )

        # ── 12. Unda MTFSymbolResult ───────────────────────────────────────────
        result = MTFSymbolResult(
            symbol          = symbol,
            broker          = broker,
            timestamp       = ts,
            scalping        = style_results.get(TradingStyle.SCALPING),
            intraday        = style_results.get(TradingStyle.INTRADAY),
            swing           = style_results.get(TradingStyle.SWING),
            long_position   = style_results.get(TradingStyle.LONG_POSITION),
            best_style      = best_style,
            best_confidence = best_conf,
            best_direction  = best_dir,
            best_result     = best_result,
            current_price   = cur_price,
            dominant_trend  = dominant_trend,
            dominant_tf     = dominant_tf,
            session         = sess_str,
            kill_zone       = kz,
            kill_zone_name  = kz_name,
            tf_analyses     = {tf.value: a for tf, a in analyses.items() if a},
            is_tradeable    = best_style != TradingStyle.NO_TRADE,
            data_quality    = quality,
            errors          = errors,
            warnings        = warns,
            summary_sw      = summary,
        )
        logger.info(f"[MTF] {symbol}: {best_style.value} ({best_conf:.1%}) {best_dir}")
        return result

    def scan_all(
        self,
        symbols         : Optional[List[str]] = None,
        broker_filter   : Optional[str] = None,
        balance         : Optional[float] = None,
        workers         : int = 4,
    ) -> Dict[str, MTFSymbolResult]:
        """Scan symbols ZOTE kwa wakati mmoja."""
        if balance is None: balance = self.balance
        sym_list = symbols or self.symbols
        if broker_filter and _CFG:
            sym_list = [s for s in sym_list if cfg.SYMBOL_TO_BROKER.get(s) == broker_filter]

        results: Dict[str, MTFSymbolResult] = {}
        lock = threading.Lock()

        def _run(sym: str):
            try:
                res = self.analyse_symbol(sym, balance)
                with lock: results[sym] = res
            except Exception as e:
                logger.error(f"Scan error {sym}: {e}")

        threads = [threading.Thread(target=_run, args=(s,), daemon=True) for s in sym_list]
        for i in range(0, len(threads), workers):
            grp = threads[i:i+workers]
            for t in grp: t.start()
            for t in grp: t.join(timeout=60)
        return results

    def get_opportunities(
        self,
        results         : Dict[str, MTFSymbolResult],
        style           : Optional[TradingStyle] = None,
        direction       : Optional[str] = None,
        min_confidence  : float = 0.60,
    ) -> List[Tuple[str, MTFSymbolResult, StyleResult]]:
        """Pata fursa bora kutoka scan results."""
        opps = []
        for sym, res in results.items():
            if not res.is_tradeable: continue
            check_styles = []
            if style:
                sr_map = {TradingStyle.SCALPING: res.scalping, TradingStyle.INTRADAY: res.intraday,
                          TradingStyle.SWING: res.swing, TradingStyle.LONG_POSITION: res.long_position}
                sr = sr_map.get(style)
                if sr: check_styles.append(sr)
            else:
                if res.best_result: check_styles.append(res.best_result)
            for sr in check_styles:
                if not sr.is_valid: continue
                if sr.confidence < min_confidence: continue
                if direction and sr.direction != direction: continue
                opps.append((sym, res, sr))
        opps.sort(key=lambda x: x[2].confidence, reverse=True)
        return opps


MTF_MANAGER = MTFManager()

# ==============================================================================
# SEHEMU 12: AUTO TIMEFRAME DETECTOR
# ==============================================================================

class AutoTFDetector:
    """
    Inabainisha trading style sahihi kulingana na timeframe iliyoambatishwa
    na uchambuzi wa papo hapo.

    Mfano:
      - Mtumiaji anaangalia chart ya M15 ya XAUUSDm
        → AI inabainisha: SCALPING au INTRADAY
        → Inachagua moja bora zaidi kulingana na indicators

      - Mtumiaji anaangalia H4 ya USDJPYm
        → AI inabainisha: SWING au INTRADAY
        → Inachagua moja bora zaidi
    """

    def detect(
        self,
        symbol      : str,
        tf_str      : str,
        balance     : float = 1000.0,
        broker      : Optional[str] = None,
    ) -> AutoTFDetection:
        """
        Gundua style bora kwa symbol + timeframe iliyoambatishwa.

        Args:
            symbol  : Jina la symbol
            tf_str  : Jina la timeframe (e.g. "M15", "H1", "D1")
            balance : Balance ya akaunti
            broker  : Broker

        Returns:
            AutoTFDetection — matokeo kamili
        """
        ts = datetime.now(timezone.utc)
        if broker is None and _CFG:
            broker = cfg.SYMBOL_TO_BROKER.get(symbol, "UNKNOWN")
        if broker is None: broker = "UNKNOWN"

        # Parse timeframe
        try:
            tf = Timeframe(tf_str.upper())
        except ValueError:
            tf = Timeframe.H1

        compatible = STYLE_CLASSIFIER.compatible_styles(tf)

        # Pata data ya timeframes zinazohitajika
        tfs_needed: Set[Timeframe] = {tf}
        for style in compatible:
            for t in STYLE_ALL_TFS.get(style, []):
                tfs_needed.add(t)
        for htf in HTF_CHAIN.get(tf, [])[:2]:
            tfs_needed.add(htf)

        raw_data = MTF_FETCHER.fetch_all(symbol, list(tfs_needed))
        analyses: Dict[Timeframe, Optional[TFAnalysis]] = {}
        for t in tfs_needed:
            df = raw_data.get(t)
            try: analyses[t] = TF_ANALYZER.analyse(symbol, t, df)
            except Exception: analyses[t] = None

        HTF_ENGINE.apply_to_analyses(analyses)

        # Chagua style bora
        best_style, best_conf, best_dir = STYLE_CLASSIFIER.auto_detect_style(
            analyses, symbol, tf
        )

        # Alternate styles
        alts: List[Tuple[TradingStyle, float]] = []
        for style in compatible:
            if style == best_style: continue
            tfs_map = STYLE_TF_MAP.get(style, {})
            primary = analyses.get(tfs_map.get("primary", tf))
            htf_a   = analyses.get(tfs_map.get("htf", tf))
            confirm = analyses.get(tfs_map.get("confirm", tf))
            if primary:
                c, _, _, _ = STYLE_CLASSIFIER.score_style(style, primary, confirm, htf_a)
                alts.append((style, c))
        alts.sort(key=lambda x: x[1], reverse=True)

        # Trade parameters
        primary_ana = analyses.get(tf)
        sl_pips = tp_pips = rr = lot = 0.0
        if primary_ana and primary_ana.atr_pips > 0:
            params  = STYLE_PARAMS.get(best_style, {})
            sl_mult = params.get("sl_atr_mult", 1.5)
            rr_min  = params.get("tp_rr_min", 2.0)
            sl_pips = round(primary_ana.atr_pips * sl_mult, 1)
            tp_pips = round(sl_pips * rr_min, 1)
            rr      = round(tp_pips / (sl_pips + EPS), 2)
            if _CFG:
                try:
                    lot = cfg.compute_lot_size_ai(
                        balance, 0, symbol, sl_pips, best_conf,
                        primary_ana.vol_regime, primary_ana.session,
                        0, 0, 0.0, best_style.value
                    )
                except Exception:
                    lot = PIP.lot_for_risk(symbol, balance, 0.01, sl_pips) if hasattr(PIP,"lot_for_risk") else 0.001
            else:
                lot = PIP.lot_for_risk(symbol, balance, 0.01, sl_pips) if hasattr(PIP,"lot_for_risk") else 0.001

        # Signal enum
        if best_conf >= 0.75 and best_dir == "BUY": sig = StyleSignal.STRONG_BUY
        elif best_conf >= 0.60 and best_dir == "BUY": sig = StyleSignal.BUY
        elif best_conf >= 0.55 and best_dir == "BUY": sig = StyleSignal.WEAK_BUY
        elif best_conf >= 0.75 and best_dir == "SELL": sig = StyleSignal.STRONG_SELL
        elif best_conf >= 0.60 and best_dir == "SELL": sig = StyleSignal.SELL
        elif best_conf >= 0.55 and best_dir == "SELL": sig = StyleSignal.WEAK_SELL
        elif best_dir == "NEUTRAL": sig = StyleSignal.NEUTRAL
        else: sig = StyleSignal.NO_SIGNAL

        # Reasoning
        reasoning: List[str] = [
            f"Timeframe iliyoambatishwa: {tf.value}",
            f"Styles zinazofaa: {', '.join(s.value for s in compatible)}",
            f"Style iliyochaguliwa: {best_style.value} (confidence={best_conf*100:.1f}%)",
        ]
        if primary_ana:
            reasoning.append(f"Trend ({tf.value}): {primary_ana.trend_direction} (ADX={primary_ana.adx:.1f})")
            reasoning.append(f"RSI={primary_ana.rsi:.1f}, MACD={primary_ana.macd_bias}, Vol={primary_ana.vol_regime}")
            if primary_ana.kill_zone:
                reasoning.append(f"Kill Zone aktif: {primary_ana.kill_zone_name}")

        # Summary
        tf_desc = TF_DESCRIPTION.get(tf, {})
        style_desc = STYLE_PARAMS.get(best_style, {}).get("description_sw", "")
        summary = (
            f"{'='*60}\n"
            f"  AUTO-DETECT: {symbol} ({broker}) — Chart {tf.value}\n"
            f"  {tf_desc.get('sw', '')}\n"
            f"  ─────────────────────────────────────────────\n"
            f"  Style    : {best_style.value}\n"
            f"  Signal   : {best_dir} ({sig.value})\n"
            f"  Confidence: {best_conf*100:.1f}%\n"
            f"  SL       : {sl_pips:.1f} pips\n"
            f"  TP       : {tp_pips:.1f} pips\n"
            f"  R:R      : 1:{rr:.1f}\n"
            f"  Lot $1k  : {lot:.3f}\n"
            f"  Maelezo  : {style_desc}\n"
            f"{'='*60}"
        )

        return AutoTFDetection(
            symbol=symbol, attached_tf=tf, detected_style=best_style,
            confidence=best_conf, direction=best_dir, signal=sig,
            reasoning=reasoning, alternate_styles=alts,
            sl_pips=sl_pips, tp_pips=tp_pips, rr_ratio=rr,
            lot_1000=lot, summary_sw=summary, timestamp=ts,
        )


AUTO_DETECTOR = AutoTFDetector()

# ==============================================================================
# SEHEMU 13: FORMATTERS — KUANDIKA RIPOTI
# ==============================================================================

def _build_symbol_summary(
    symbol, broker, analyses, style_results,
    best_style, best_conf, best_dir,
    cur_price, dominant_trend, session, kz, kz_name
) -> str:
    lines = [
        "=" * 72,
        f"  NANOBOT AI — MTF REPORT: {symbol} ({broker})",
        f"  Bei: {cur_price}  |  Trend: {dominant_trend}  |  Session: {session}{'  ['+kz_name+']' if kz else ''}",
        "=" * 72,
    ]
    # Timeframe summary table
    lines.append("\n  TIMEFRAMES STATUS:")
    lines.append(f"  {'TF':5}  {'Trend':10}  {'RSI':6}  {'MACD':8}  {'ADX':6}  {'Signal':8}  {'ATR pips':9}")
    lines.append("  " + "-" * 60)
    tf_order = [Timeframe.MN1, Timeframe.W1, Timeframe.D1, Timeframe.H4,
                Timeframe.H1, Timeframe.M30, Timeframe.M15, Timeframe.M5, Timeframe.M1]
    for tf in tf_order:
        ana = analyses.get(tf)
        if ana is None or ana.error_msg: continue
        trend_emoji = "📈" if ana.trend_direction=="BULLISH" else ("📉" if ana.trend_direction=="BEARISH" else "➡️")
        lines.append(
            f"  {tf.value:5}  {trend_emoji}{ana.trend_direction:9}  "
            f"{ana.rsi:6.1f}  {ana.macd_bias:8}  "
            f"{ana.adx:6.1f}  {ana.signal:8}  {ana.atr_pips:9.1f}"
        )

    # Style results
    lines.append("\n  TRADING STYLES ANALYSIS:")
    lines.append("  " + "-" * 60)
    style_map = {
        TradingStyle.SCALPING:  ("⚡ SCALPING",  style_results.get(TradingStyle.SCALPING)),
        TradingStyle.INTRADAY:  ("📊 INTRADAY",  style_results.get(TradingStyle.INTRADAY)),
        TradingStyle.SWING:     ("🌊 SWING",      style_results.get(TradingStyle.SWING)),
        TradingStyle.LONG_POSITION: ("🏔️ LONG", style_results.get(TradingStyle.LONG_POSITION)),
    }
    for style, (label, sr) in style_map.items():
        if sr is None: continue
        star = " ← BORA ZAIDI" if style == best_style else ""
        valid_mark = "✅" if sr.is_valid else "⬜"
        lines.append(
            f"  {valid_mark} {label:15}  {sr.direction:5}  {sr.confidence*100:5.1f}%  "
            f"({sr.confluence_level.value}){star}"
        )
        if sr.is_valid and sr.entry_price > 0:
            lines.append(
                f"      Entry={sr.entry_price}  SL={sr.sl_price}({sr.sl_pips:.0f}p)  "
                f"TP={sr.tp_price}({sr.tp_pips:.0f}p)  R:R=1:{sr.rr_ratio:.1f}"
            )
            lines.append(
                f"      Lot: $100→{sr.lot_100:.3f}  $500→{sr.lot_500:.3f}  "
                f"$1k→{sr.lot_1000:.3f}  $5k→{sr.lot_5000:.3f}  $10k→{sr.lot_10000:.3f}"
            )

    lines.append("=" * 72)
    return "\n".join(lines)

def format_tf_analysis(ana: TFAnalysis) -> str:
    """Format uchambuzi wa timeframe moja."""
    lines = [
        f"[{ana.timeframe.value}] {ana.symbol} — Bei: {ana.price}",
        f"  Trend: {ana.trend_direction} | ADX={ana.adx:.1f}({ana.adx_regime}) | Signal: {ana.signal}",
        f"  RSI={ana.rsi:.1f}({ana.rsi_zone}) | MACD={ana.macd_bias}({ana.macd_cross}) | BB-pos={ana.bb_position:.2f}",
        f"  EMA={ana.ema_alignment} | ATR={ana.atr_pips:.1f}p | Vol={ana.vol_regime}",
        f"  HTF: {ana.htf_bias}({ana.htf_timeframe}) | Session={ana.session} KZ={ana.kill_zone}",
    ]
    pats = []
    if ana.engulfing: pats.append(f"Engulfing-{ana.engulfing}")
    if ana.pin_bar:   pats.append(f"PinBar-{ana.pin_bar}")
    if ana.morning_star: pats.append("MorningStar")
    if ana.evening_star: pats.append("EveningStar")
    if pats: lines.append(f"  Patterns: {', '.join(pats)}")
    lines.append(f"  Bull={ana.bull_score:.0f}  Bear={ana.bear_score:.0f} | BOS={ana.bos_direction} Sweep={ana.sweep_direction}")
    return "\n".join(lines)

def format_style_result(res: StyleResult, confluence_score: float = 0.0) -> str:
    """Format StyleResult kwa kuonyesha kwa mtumiaji."""
    lines = [
        f"\n{'='*65}",
        f"  {res.style.value} TRADING — {res.symbol}",
        f"  Signal: {res.direction} ({res.signal.value})  Confidence: {res.confidence*100:.1f}%",
        f"  Confluence: {res.confluence_level.value}  ({confluence_score*100:.0f}%)",
        f"  TFs: Primary={res.primary_tf.value} Confirm={res.confirm_tf.value} "
        f"Entry={res.entry_tf.value} HTF={res.htf_tf.value}",
    ]
    if res.entry_price > 0:
        lines += [
            f"\n  TRADE PARAMETERS:",
            f"  Entry  : {res.entry_price}",
            f"  SL     : {res.sl_price} ({res.sl_pips:.1f} pips)",
            f"  TP     : {res.tp_price} ({res.tp_pips:.1f} pips)",
            f"  R:R    : 1:{res.rr_ratio:.1f}",
            f"\n  LOT SIZES:",
            f"  $100 → {res.lot_100:.3f}  $500 → {res.lot_500:.3f}",
            f"  $1k  → {res.lot_1000:.3f}  $5k  → {res.lot_5000:.3f}  $10k → {res.lot_10000:.3f}",
        ]
    if res.is_valid:
        reasons = res.bull_reasons if res.direction == "BUY" else res.bear_reasons
        lines.append(f"\n  SABABU ({len(reasons)}):")
        for r in reasons[:6]: lines.append(f"    • {r}")
    if res.warnings:
        lines.append(f"\n  TAHADHARI:")
        for w in res.warnings[:3]: lines.append(f"    ⚠️  {w}")
    lines.append("=" * 65)
    return "\n".join(lines)

def format_symbol_mtf_report(result: MTFSymbolResult, verbose: bool = False) -> str:
    """Format ripoti kamili ya MTF analysis ya symbol moja."""
    lines = [result.summary_sw]
    if verbose:
        # Ongeza details za kila style
        for style, sr in [("SCALPING", result.scalping), ("INTRADAY", result.intraday),
                           ("SWING", result.swing), ("LONG", result.long_position)]:
            if sr:
                cs = MTF_CONFLUENCE.score(sr)
                lines.append(format_style_result(sr, cs))
    return "\n".join(lines)

def format_scan_summary(results: Dict[str, MTFSymbolResult]) -> str:
    """Format muhtasari wa scan ya symbols zote."""
    lines = [
        "=" * 75,
        "  NANOBOT AI — MTF SCAN SUMMARY",
        f"  Symbols: {len(results)}  |  "
        f"Time: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S')} UTC",
        "=" * 75,
        f"\n  {'Symbol':20} {'Trend':10} {'Best Style':16} {'Dir':5} {'Conf%':7} {'Session':10}",
        "  " + "-" * 72,
    ]
    tradeable = []
    not_tradeable = []
    for sym, res in sorted(results.items()):
        if res.is_tradeable: tradeable.append((sym, res))
        else: not_tradeable.append((sym, res))

    lines.append("\n  ✅ FURSA ZA BIASHARA:")
    for sym, res in sorted(tradeable, key=lambda x: x[1].best_confidence, reverse=True):
        lines.append(
            f"  {sym:20} {res.dominant_trend:10} {res.best_style.value:16} "
            f"{res.best_direction:5} {res.best_confidence*100:6.1f}% {res.session:10}"
        )
        if res.best_result and res.best_result.entry_price > 0:
            lines.append(
                f"  {'':20} Entry={res.best_result.entry_price}  "
                f"SL={res.best_result.sl_pips:.0f}p  TP={res.best_result.tp_pips:.0f}p  "
                f"Lot($1k)={res.best_result.lot_1000:.3f}"
            )

    if not_tradeable:
        lines.append("\n  ⬜ HAKUNA FURSA NZURI:")
        for sym, res in not_tradeable:
            lines.append(f"  {sym:20} {res.dominant_trend:10} — hali mbaya / data haitoshi")

    lines.append(f"\n  Jumla ya fursa: {len(tradeable)} / {len(results)}")
    lines.append("=" * 75)
    return "\n".join(lines)

# ==============================================================================
# SEHEMU 14: CONVENIENCE FUNCTIONS
# ==============================================================================

def analyse_symbol(
    symbol      : str,
    balance     : float = 1000.0,
    attached_tf : Optional[str] = None,
    broker      : Optional[str] = None,
) -> MTFSymbolResult:
    """Fanya MTF analysis ya symbol moja (convenience)."""
    tf = Timeframe(attached_tf.upper()) if attached_tf else None
    return MTF_MANAGER.analyse_symbol(symbol, balance, tf, broker)

def detect_style_for_tf(symbol: str, timeframe: str, balance: float = 1000.0) -> AutoTFDetection:
    """Gundua style bora kwa symbol + timeframe iliyoambatishwa."""
    return AUTO_DETECTOR.detect(symbol, timeframe, balance)

def get_all_tf_analyses(symbol: str) -> Dict[str, TFAnalysis]:
    """Pata uchambuzi wa timeframes ZOTE 9 kwa symbol moja."""
    tfs  = list(Timeframe)
    data = MTF_FETCHER.fetch_all(symbol, tfs)
    result: Dict[str, TFAnalysis] = {}
    for tf in tfs:
        df  = data.get(tf)
        ana = TF_ANALYZER.analyse(symbol, tf, df)
        result[tf.value] = ana
    return result

def scan_all(broker: Optional[str] = None, balance: float = 1000.0) -> Dict[str, MTFSymbolResult]:
    """Scan symbols zote."""
    return MTF_MANAGER.scan_all(broker_filter=broker, balance=balance)

def print_symbol_report(symbol: str, verbose: bool = True) -> None:
    """Chapisha ripoti ya MTF analysis."""
    result = analyse_symbol(symbol)
    print(format_symbol_mtf_report(result, verbose))

def get_scalping_opps(min_conf: float = 0.55) -> List[Tuple[str, MTFSymbolResult, StyleResult]]:
    """Pata fursa za scalping."""
    res = scan_all()
    return MTF_MANAGER.get_opportunities(res, TradingStyle.SCALPING, min_confidence=min_conf)

def get_intraday_opps(min_conf: float = 0.60) -> List[Tuple[str, MTFSymbolResult, StyleResult]]:
    """Pata fursa za intraday."""
    res = scan_all()
    return MTF_MANAGER.get_opportunities(res, TradingStyle.INTRADAY, min_confidence=min_conf)

def get_swing_opps(min_conf: float = 0.62) -> List[Tuple[str, MTFSymbolResult, StyleResult]]:
    """Pata fursa za swing."""
    res = scan_all()
    return MTF_MANAGER.get_opportunities(res, TradingStyle.SWING, min_confidence=min_conf)

def get_long_opps(min_conf: float = 0.65) -> List[Tuple[str, MTFSymbolResult, StyleResult]]:
    """Pata fursa za long position."""
    res = scan_all()
    return MTF_MANAGER.get_opportunities(res, TradingStyle.LONG_POSITION, min_confidence=min_conf)

def get_timeframe_info(tf_str: str) -> Dict[str, Any]:
    """Pata taarifa za timeframe moja."""
    try: tf = Timeframe(tf_str.upper())
    except ValueError: return {"error": f"Timeframe '{tf_str}' haijulikani"}
    return {
        "timeframe"     : tf.value,
        "minutes"       : TF_MINUTES[tf],
        "compatible_styles": [s.value for s in STYLE_CLASSIFIER.compatible_styles(tf)],
        "description"   : TF_DESCRIPTION.get(tf, {}),
        "htf_chain"     : [t.value for t in HTF_CHAIN.get(tf, [])],
        "ltf"           : LTF_CHAIN.get(tf, {}) and LTF_CHAIN[tf].value if LTF_CHAIN.get(tf) else None,
        "yf_params"     : YF_PARAMS.get(tf, {}),
        "cache_ttl_sec" : TF_CACHE_TTL.get(tf, 300),
        "bars_needed"   : TF_BARS_NEEDED.get(tf, 300),
    }

def list_all_timeframes() -> str:
    """Chapisha orodha ya timeframes zote na maelezo."""
    lines = ["=" * 70, "  TIMEFRAMES ZOTE TISA — NANOBOT AI", "=" * 70]
    for tf in Timeframe:
        styles = STYLE_CLASSIFIER.compatible_styles(tf)
        desc   = TF_DESCRIPTION.get(tf, {})
        lines.append(f"\n  [{tf.value}] — {desc.get('sw', '')}")
        lines.append(f"  Styles    : {', '.join(s.value for s in styles)}")
        lines.append(f"  HTF Chain : {' → '.join(t.value for t in HTF_CHAIN.get(tf, []))}")
        lines.append(f"  Hold Time : {desc.get('hold_time', '—')}")
        lines.append(f"  SL Range  : {desc.get('sl_range_pips', '—')} pips")
        lines.append(f"  Trades/day: {desc.get('typical_trade_count', '—')}")
    lines.append("\n" + "=" * 70)
    return "\n".join(lines)

def flush_mtf_cache() -> None:
    """Futa cache yote ya MTF."""
    CACHE.clear_ns("mtf_data")
    logger.info("MTF cache imefutwa")

def get_cache_stats() -> Dict: return CACHE.stats()

# ==============================================================================
# SEHEMU 15: SELF-TEST / __MAIN__
# ==============================================================================

def _run_self_test():
    print("\n" + "=" * 72)
    print("  NANOBOT MTF_MANAGER v11.0.0 — SELF-TEST")
    print("=" * 72)

    passed = 0; failed = 0
    def ok(name, cond, info=""):
        nonlocal passed, failed
        if cond: passed += 1; print(f"  [OK]  {name}")
        else:    failed += 1; print(f"  [FAIL]{name}  {info}")

    # ── 1. Enum checks ───────────────────────────────────────────────────────
    ok("Timeframes 9", len(list(Timeframe)) == 9)
    ok("TradingStyles 5", len(list(TradingStyle)) == 5)
    ok("StyleSignals 7", len(list(StyleSignal)) == 7)
    ok("ConfluenceLevels 5", len(list(ConfluenceLevel)) == 5)

    # ── 2. Mappings ──────────────────────────────────────────────────────────
    ok("STYLE_TF_MAP complete", len(STYLE_TF_MAP) == 4)
    ok("HTF_CHAIN complete", all(tf in HTF_CHAIN for tf in Timeframe))
    ok("TF_COMPATIBLE_STYLES complete", all(tf in TF_COMPATIBLE_STYLES for tf in Timeframe))
    ok("YF_PARAMS complete", all(tf in YF_PARAMS for tf in Timeframe))
    ok("TF_MINUTES complete", all(tf in TF_MINUTES for tf in Timeframe))
    ok("TF_DESCRIPTION complete", all(tf in TF_DESCRIPTION for tf in Timeframe))

    # ── 3. M15 compatible styles ─────────────────────────────────────────────
    m15_styles = STYLE_CLASSIFIER.compatible_styles(Timeframe.M15)
    ok("M15 has SCALPING", TradingStyle.SCALPING in m15_styles)
    ok("M15 has INTRADAY", TradingStyle.INTRADAY in m15_styles)

    # ── 4. H4 compatible styles ───────────────────────────────────────────────
    h4_styles = STYLE_CLASSIFIER.compatible_styles(Timeframe.H4)
    ok("H4 has SWING", TradingStyle.SWING in h4_styles)
    ok("H4 has LONG", TradingStyle.LONG_POSITION in h4_styles)

    # ── 5. MN1 compatible styles ──────────────────────────────────────────────
    mn1_styles = STYLE_CLASSIFIER.compatible_styles(Timeframe.MN1)
    ok("MN1 has LONG", TradingStyle.LONG_POSITION in mn1_styles)

    # ── 6. Synthetic data generation ─────────────────────────────────────────
    fetcher = MTFDataFetcher()
    for sym, tf, expected_bars in [
        ("XAUUSD", Timeframe.H1, 200),
        ("EURUSD", Timeframe.D1, 200),
        ("Volatility 75 Index", Timeframe.M15, 200),
        ("BTCUSD", Timeframe.W1, 100),
        ("USOil",  Timeframe.MN1, 100),
    ]:
        df = fetcher._fetch_synthetic(sym, tf, expected_bars)
        ok(f"Synthetic {sym} {tf.value}", df is not None and len(df) >= 50,
           f"got {len(df) if df is not None else 0}")
        if df is not None:
            ok(f"Synthetic {tf.value} columns", all(c in df.columns for c in ["open","high","low","close","volume"]))

    # ── 7. TFAnalyzer with synthetic data ─────────────────────────────────────
    analyzer = TimeframeAnalyzer()
    test_syms = [
        ("XAUUSD", Timeframe.H1),
        ("EURUSD", Timeframe.M15),
        ("BTCUSD", Timeframe.H4),
        ("Volatility 75 Index", Timeframe.D1),
        ("USOil",  Timeframe.W1),
    ]
    for sym, tf in test_syms:
        df = fetcher._fetch_synthetic(sym, tf, 300)
        ana = analyzer.analyse(sym, tf, df)
        ok(f"TFAnalysis {sym} {tf.value}", isinstance(ana, TFAnalysis) and ana.price > 0,
           f"price={ana.price}")
        ok(f"RSI range {tf.value}", 0 <= ana.rsi <= 100, f"rsi={ana.rsi}")
        ok(f"ADX >= 0 {tf.value}", ana.adx >= 0, f"adx={ana.adx}")
        ok(f"ATR >= 0 {tf.value}", ana.atr >= 0, f"atr={ana.atr}")
        ok(f"EMA alignment {tf.value}", ana.ema_alignment != "", f"ema={ana.ema_alignment}")
        ok(f"Bull/Bear score {tf.value}", 0 <= ana.bull_score <= 100 and 0 <= ana.bear_score <= 100)

    # ── 8. Monthly (MN1) specific ─────────────────────────────────────────────
    df_mn = fetcher._fetch_synthetic("XAUUSD", Timeframe.MN1, 100)
    ana_mn = analyzer.analyse("XAUUSD", Timeframe.MN1, df_mn)
    ok("MN1 analysis", isinstance(ana_mn, TFAnalysis))
    ok("MN1 has price", ana_mn.price > 0)
    print(f"  MN1 XAUUSD: price={ana_mn.price:.2f} trend={ana_mn.trend_direction}")

    # ── 9. HTF Bias Engine ────────────────────────────────────────────────────
    analyses: Dict[Timeframe, Optional[TFAnalysis]] = {}
    for tf in [Timeframe.H1, Timeframe.H4, Timeframe.D1, Timeframe.W1]:
        df = fetcher._fetch_synthetic("XAUUSD", tf, 200)
        analyses[tf] = analyzer.analyse("XAUUSD", tf, df)
    HTF_ENGINE.apply_to_analyses(analyses)
    h1_ana = analyses.get(Timeframe.H1)
    ok("HTF bias applied", h1_ana and h1_ana.htf_bias in ("BULLISH","BEARISH","NEUTRAL"))
    ok("HTF confirmed bool", h1_ana and isinstance(h1_ana.htf_confirmed, bool))

    # ── 10. TradingStyleClassifier ────────────────────────────────────────────
    clf = TradingStyleClassifier()
    primary_ana = analyses.get(Timeframe.H1)
    htf_ana     = analyses.get(Timeframe.H4)
    if primary_ana:
        conf, direction, br, bsr = clf.score_style(TradingStyle.INTRADAY, primary_ana, None, htf_ana)
        ok("Score style confidence 0-1", 0.0 <= conf <= 1.0, f"conf={conf:.2f}")
        ok("Score style direction valid", direction in ("BUY","SELL","NEUTRAL"))
        ok("Score style reasons lists", isinstance(br, list) and isinstance(bsr, list))

        conf2, direction2, _, _ = clf.score_style(TradingStyle.SWING, primary_ana, None, htf_ana)
        ok("Swing style score 0-1", 0.0 <= conf2 <= 1.0)

    # ── 11. Auto detect ────────────────────────────────────────────────────────
    if analyses:
        best_s, best_c, best_d = clf.auto_detect_style(analyses, "XAUUSD", Timeframe.H1)
        ok("Auto detect style", best_s in list(TradingStyle))
        ok("Auto detect confidence", 0.0 <= best_c <= 1.0)
        ok("Auto detect direction", best_d in ("BUY","SELL","NEUTRAL"))
        print(f"  Auto detect H1 XAUUSD: {best_s.value} {best_d} {best_c:.1%}")

    # ── 12. MTFStyleEngine ────────────────────────────────────────────────────
    style_engine = MTFStyleEngine()
    full_analyses: Dict[Timeframe, Optional[TFAnalysis]] = {}
    for tf in Timeframe:
        df = fetcher._fetch_synthetic("XAUUSD", tf, TF_BARS_NEEDED.get(tf,200))
        full_analyses[tf] = analyzer.analyse("XAUUSD", tf, df)
    HTF_ENGINE.apply_to_analyses(full_analyses)

    all_styles = style_engine.build_all_styles("XAUUSD", "EXNESS", full_analyses, 1000.0)
    ok("All 4 styles built", len(all_styles) == 4)
    for style in [TradingStyle.SCALPING, TradingStyle.INTRADAY, TradingStyle.SWING, TradingStyle.LONG_POSITION]:
        sr = all_styles.get(style)
        ok(f"StyleResult {style.value}", sr is not None and isinstance(sr, StyleResult))
        if sr:
            ok(f"Style lot_100 > 0", sr.lot_100 >= 0.001, f"{style.value} lot={sr.lot_100}")
            print(f"  {style.value:16}: {sr.direction:5} conf={sr.confidence:.1%} valid={sr.is_valid} lot=$1k→{sr.lot_1000:.3f}")

    # ── 13. MTFConfluenceScorer ────────────────────────────────────────────────
    scorer = MTFConfluenceScorer()
    for style, sr in all_styles.items():
        cs = scorer.score(sr)
        ok(f"Confluence {style.value} 0-1", 0.0 <= cs <= 1.0)
        cl = scorer.get_confluence_level(cs)
        ok(f"Confluence level {style.value}", isinstance(cl, ConfluenceLevel))

    # ── 14. AutoTFDetector ────────────────────────────────────────────────────
    for sym, tf_s, expected_in in [
        ("XAUUSD",  "M15", [TradingStyle.SCALPING, TradingStyle.INTRADAY]),
        ("EURUSD",  "H1",  [TradingStyle.INTRADAY, TradingStyle.SWING]),
        ("BTCUSD",  "H4",  [TradingStyle.SWING, TradingStyle.LONG_POSITION]),
        ("Volatility 75 Index", "D1", [TradingStyle.LONG_POSITION]),
    ]:
        det = AUTO_DETECTOR.detect(sym, tf_s, 1000.0)
        ok(f"AutoDetect {sym} {tf_s} style", det.detected_style in list(TradingStyle))
        ok(f"AutoDetect {sym} {tf_s} conf",  0.0 <= det.confidence <= 1.0)
        print(f"  Auto {sym:20} [{tf_s:5}]: {det.detected_style.value:16} {det.direction:5} {det.confidence:.1%}")

    # ── 15. Formatters ─────────────────────────────────────────────────────────
    sr_test = all_styles.get(TradingStyle.INTRADAY)
    if sr_test:
        fmt = format_style_result(sr_test, 0.70)
        ok("format_style_result", "INTRADAY" in fmt)

    tf_info = get_timeframe_info("H4")
    ok("get_timeframe_info H4", tf_info.get("timeframe") == "H4")
    ok("get_timeframe_info minutes", tf_info.get("minutes") == 240)

    tf_list = list_all_timeframes()
    ok("list_all_timeframes", "SCALPING" in tf_list and "LONG" in tf_list)

    # ── 16. MTFManager (synthetic mode) ───────────────────────────────────────
    mgr = MTFManager(symbols=["XAUUSD","EURUSDm"], balance=1000.0)
    result = mgr.analyse_symbol("XAUUSD", 1000.0)
    ok("MTFManager analyse_symbol", isinstance(result, MTFSymbolResult))
    ok("MTFSymbolResult has 4 styles",
       result.scalping is not None and result.intraday is not None and
       result.swing is not None and result.long_position is not None)
    ok("MTFSymbolResult best_style", result.best_style in list(TradingStyle))
    print(f"  MTFManager XAUUSD: best={result.best_style.value} {result.best_direction} quality={result.data_quality:.0%}")

    # ── Summary ────────────────────────────────────────────────────────────────
    print("\n" + "─" * 72)
    print(f"  Tests: {passed+failed} | ✅ Passed: {passed} | {'❌ Failed: '+str(failed) if failed > 0 else '✅ All Passed!'}")
    print("─" * 72)

    # ── Demo: Timeframes Table ────────────────────────────────────────────────
    print("\n" + "=" * 72)
    print("  TIMEFRAMES ZOTE TISA — MUHTASARI")
    print("=" * 72)
    print(f"  {'TF':5}  {'Minutes':8}  {'Hold Time':20}  {'Styles':40}")
    print("  " + "-" * 72)
    for tf in Timeframe:
        desc   = TF_DESCRIPTION.get(tf, {})
        styles = STYLE_CLASSIFIER.compatible_styles(tf)
        print(
            f"  {tf.value:5}  {TF_MINUTES[tf]:8}  "
            f"{desc.get('hold_time','—'):20}  "
            f"{', '.join(s.value for s in styles)}"
        )

    print("\n" + "=" * 72)
    print("  AUTO-DETECT DEMO: Chart yako imeambatishwa na timeframe gani?")
    print("=" * 72)
    demo_cases = [
        ("XAUUSDm",  "M1",  "Scalping haraka ya dhahabu"),
        ("EURUSDm",  "M5",  "Scalping ya euro"),
        ("GBPUSDm",  "M15", "Scalp/Intraday ya pauni"),
        ("USDJPYm",  "M30", "Intraday ya yen"),
        ("BTCUSDm",  "H1",  "Intraday ya bitcoin"),
        ("USTECHm",  "H4",  "Swing ya NASDAQ"),
        ("US30m",    "D1",  "Swing ya Dow Jones"),
        ("XAUUSD",   "W1",  "Long position ya dhahabu"),
        ("Volatility 75 Index", "H1", "V75 intraday"),
        ("USOil",    "H4",  "Oil swing"),
    ]
    print(f"\n  {'Symbol':25} {'TF':5}  {'Style':16}  {'Signal':7}  {'Conf':6}  Maelezo")
    print("  " + "-" * 75)
    for sym, tf_s, desc in demo_cases:
        try:
            det = AUTO_DETECTOR.detect(sym, tf_s, 1000.0)
            print(
                f"  {sym:25} {tf_s:5}  {det.detected_style.value:16}  "
                f"{det.direction:7}  {det.confidence:6.1%}  {desc}"
            )
        except Exception as e:
            print(f"  {sym:25} {tf_s:5}  ERROR: {e}")

    print("\n" + "=" * 72)
    print("  MTF_MANAGER.PY v11.0.0 — TAYARI")
    print("=" * 72 + "\n")


if __name__ == "__main__":
    import sys
    args = sys.argv[1:]

    if not args or args[0] == "test":
        _run_self_test()

    elif args[0] == "scan":
        broker = args[1] if len(args) > 1 else None
        print(f"Scanning symbols {'('+broker+')' if broker else '(zote)'}...")
        results = scan_all(broker=broker)
        print(format_scan_summary(results))

    elif args[0] == "analyse" and len(args) >= 2:
        sym    = args[1]
        bal    = float(args[2]) if len(args) > 2 else 1000.0
        tf_arg = args[3] if len(args) > 3 else None
        print(f"\nKuchambuliwa: {sym} (balance=${bal})" + (f" [TF={tf_arg}]" if tf_arg else ""))
        result = analyse_symbol(sym, bal, tf_arg)
        print(format_symbol_mtf_report(result, verbose=True))

    elif args[0] == "detect" and len(args) >= 3:
        sym   = args[1]
        tf_s  = args[2]
        bal   = float(args[3]) if len(args) > 3 else 1000.0
        det   = detect_style_for_tf(sym, tf_s, bal)
        print(det.summary_sw)

    elif args[0] == "tf" and len(args) >= 2:
        info = get_timeframe_info(args[1])
        for k, v in info.items():
            print(f"  {k:25}: {v}")

    elif args[0] == "tfs":
        print(list_all_timeframes())

    elif args[0] == "scalping":
        min_c = float(args[1]) if len(args) > 1 else 0.55
        opps  = get_scalping_opps(min_c)
        print(f"\nScalping opportunities (min_conf={min_c:.0%}):")
        for sym, res, sr in opps[:10]:
            print(f"  {sym:20} {sr.direction:5} conf={sr.confidence:.1%} SL={sr.sl_pips:.0f}p TP={sr.tp_pips:.0f}p")

    elif args[0] == "intraday":
        min_c = float(args[1]) if len(args) > 1 else 0.60
        opps  = get_intraday_opps(min_c)
        print(f"\nIntraday opportunities (min_conf={min_c:.0%}):")
        for sym, res, sr in opps[:10]:
            print(f"  {sym:20} {sr.direction:5} conf={sr.confidence:.1%} SL={sr.sl_pips:.0f}p TP={sr.tp_pips:.0f}p")

    elif args[0] == "swing":
        min_c = float(args[1]) if len(args) > 1 else 0.62
        opps  = get_swing_opps(min_c)
        print(f"\nSwing opportunities (min_conf={min_c:.0%}):")
        for sym, res, sr in opps[:10]:
            print(f"  {sym:20} {sr.direction:5} conf={sr.confidence:.1%} SL={sr.sl_pips:.0f}p TP={sr.tp_pips:.0f}p")

    else:
        print("MATUMIZI:")
        print("  python MTF_MANAGER.py test")
        print("  python MTF_MANAGER.py scan [EXNESS|DERIV]")
        print("  python MTF_MANAGER.py analyse XAUUSDm 1000 H1")
        print("  python MTF_MANAGER.py detect XAUUSDm M15 1000")
        print("  python MTF_MANAGER.py tf H4")
        print("  python MTF_MANAGER.py tfs")
        print("  python MTF_MANAGER.py scalping [min_conf]")
        print("  python MTF_MANAGER.py intraday [min_conf]")
        print("  python MTF_MANAGER.py swing [min_conf]")
