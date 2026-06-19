#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
================================================================================
SYMBOL_INFO.PY — NANOBOT AI SYMBOL INTELLIGENCE ENGINE v11.0.0
DUAL-BROKER | LIVE PRICE | AI TRADING MODE SCANNER
================================================================================
Toleo   : 11.0.0  |  Mwandishi: NanoBot AI Core Team  |  2025

MAELEZO:
    Faili hili linachunguza symbols zote kwa undani kamili.
    Inafanya kazi na brokers zote mbili: Exness na Deriv.
    Inachukua mipangilio yote toka CONFIG.py.

    Uwezo wake mkuu:
      1. Live price fetch toka APIs nyingi (yfinance, CoinGecko, Deriv, AlphaVantage)
      2. Spread analysis ya wakati wa sasa kwa kila broker
      3. Volatility classification: nguvu kubwa sana / kubwa / kawaida / kidogo / hakuna
      4. Activity period detection: saa zipi zina nguvu kwa kila symbol
      5. Multi-timeframe analysis: M5, M15, H1, H4, D1
      6. ICT concepts: Order Blocks, FVG, BOS, MSS, Liquidity sweeps
      7. Candle patterns: Engulfing, Pin Bar, Doji, Marubozu, Morning/Evening Star
      8. RSI, MACD, ADX, EMA, Bollinger Bands, Stochastic, VWAP
      9. AI Trading Mode Scanner: SCALPING / INTRADAY / SWING / LONG POSITION
     10. Order type AI: BUY LIMIT, BUY STOP, SELL LIMIT, SELL STOP, MARKET
     11. Lot sizing kamili na PRICE-TO-PIP engine
     12. Fibonacci levels na OTE zones
     13. Session analysis na Kill Zone detection
     14. Sentiment analysis toka news

SYMBOLS: EXNESS (7) + DERIV (10) = 17 symbols
================================================================================
"""

from __future__ import annotations
import os, json, time, math, logging, hashlib, threading, warnings, statistics
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Tuple, Optional, Any, Union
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
    from requests.adapters import HTTPAdapter
    from urllib3.util.retry import Retry
    _REQ = True
except ImportError:
    _REQ = False
    warnings.warn("requests haipo: pip install requests")

try:
    import websockets
    import asyncio
    _WS = True
except ImportError:
    _WS = False

try:
    from scipy.signal import find_peaks
    _SCI = True
except ImportError:
    _SCI = False

try:
    import CONFIG as cfg
    _CFG = True
except ImportError:
    _CFG = False
    class cfg:  # type: ignore
        ALL_SYMBOLS         = {}
        EXNESS_SYMBOLS      = {}
        DERIV_SYMBOLS       = {}
        EXNESS_SYMBOL_LIST  = []
        DERIV_SYMBOL_LIST   = []
        ALL_SYMBOL_NAMES    = []
        SYMBOL_TO_BROKER    = {}
        CROSS_BROKER_PAIRS  = {}
        FIBONACCI_LEVELS    = {}
        API_KEYS            = type("K", (), {
            "ALPHA_VANTAGE": "", "COINGECKO": "", "DERIV_API_TOKEN": "",
            "DERIV_APP_ID": "1089", "DERIV_WS_URL": "wss://ws.binaryws.com/websockets/v3",
            "NEWS_API": "",
        })()
        API_CONFIG          = {
            "cache": {"price_ttl_sec": 5, "analysis_ttl_sec": 60},
            "deriv": {"ws_url": "wss://ws.binaryws.com/websockets/v3",
                      "app_id": "1089", "api_key": ""},
        }
        TELEGRAM_CONFIG     = {"ENABLED": False}
        SESSION_CONFIG      = {"sessions": {}, "kill_zones": {}}
        LOT_CONFIG          = {
            "GLOBAL_MIN_LOT": 0.001, "GLOBAL_MAX_LOT": 5.0,
            "GLOBAL_LOT_STEP": 0.001, "LOT_DECIMAL_PLACES": 3,
        }
        SIGNAL_CONFIG       = {"MIN_CONFIDENCE": 0.40}

        @staticmethod
        def get_symbol_info(s):
            return {}
        @staticmethod
        def price_to_pips(s, d):
            return d * 10000
        @staticmethod
        def pips_to_price(s, p):
            return p * 0.0001
        @staticmethod
        def get_pip_value(s, lot=1.0):
            return 10.0
        @staticmethod
        def get_lot_bounds(s):
            return (0.001, 5.0, 0.001)
        @staticmethod
        def compute_lot_size_ai(*a, **kw):
            return 0.001
        @staticmethod
        def compute_sl_tp_from_pips(*a, **kw):
            return (0.0, 0.0)
        @staticmethod
        def compute_order_type_recommendation(*a, **kw):
            return "BUY_MARKET"
        @staticmethod
        def compute_pnl(*a, **kw):
            return 0.0
        @staticmethod
        def format_telegram_signal(*a, **kw):
            return ""

# ── Logger ─────────────────────────────────────────────────────────────────────
logger = logging.getLogger("NanoBot_SYMINFO")
if not logger.handlers:
    _h = logging.StreamHandler()
    _h.setFormatter(logging.Formatter(
        "%(asctime)s [%(levelname)s] %(name)s: %(message)s", "%Y-%m-%d %H:%M:%S"
    ))
    logger.addHandler(_h)
logger.setLevel(logging.INFO)

EPS             = 1e-10
MIN_BARS        = 50
ATR_P   = 14;  RSI_P  = 14;  MACD_F = 12;  MACD_S = 26;  MACD_SIG = 9
EMA20   = 20;  EMA50  = 50;  EMA100 = 100; EMA200 = 200
ADX_P   = 14;  BB_P   = 20;  BB_STD = 2.0
STOCH_K = 14;  STOCH_D = 3;  STOCH_SM = 3

# ==============================================================================
# SEHEMU 1: ENUMS
# ==============================================================================

class VolatilityRegime(Enum):
    NONE        = "none"           # Hakuna kabisa — soko limesimama kabisa
    VERY_LOW    = "very_low"       # Kidogo sana
    LOW         = "low"            # Kidogo
    NORMAL      = "normal"         # Kawaida
    ELEVATED    = "elevated"       # Juu kidogo
    HIGH        = "high"           # Kubwa
    VERY_HIGH   = "very_high"      # Kubwa sana
    EXTREME     = "extreme"        # Kubwa kabisa — hatari ya juu

class ActivityLevel(Enum):
    NONE        = "none"           # Hakuna kabisa
    VERY_LOW    = "very_low"       # Kidogo sana
    LOW         = "low"            # Kidogo
    NORMAL      = "normal"         # Kawaida
    HIGH        = "high"           # Kubwa
    VERY_HIGH   = "very_high"      # Kubwa sana
    EXTREME     = "extreme"        # Nguvu kubwa kabisa

class MarketRegime(Enum):
    TRENDING_BULL_STRONG    = "trending_bull_strong"
    TRENDING_BULL_WEAK      = "trending_bull_weak"
    TRENDING_BEAR_STRONG    = "trending_bear_strong"
    TRENDING_BEAR_WEAK      = "trending_bear_weak"
    RANGING_TIGHT           = "ranging_tight"
    RANGING_WIDE            = "ranging_wide"
    VOLATILE_CHOPPY         = "volatile_choppy"
    BREAKOUT_IMMINENT       = "breakout_imminent"
    REVERSAL_LIKELY         = "reversal_likely"
    NEUTRAL                 = "neutral"

class TradingSession(Enum):
    ASIA    = "ASIA"
    LONDON  = "LONDON"
    NEW_YORK= "NEW_YORK"
    OVERLAP = "OVERLAP"
    OFF_PEAK= "OFF_PEAK"
    ALL     = "ALL"

class TradingMode(Enum):
    SCALPING= "SCALPING"
    INTRADAY= "INTRADAY"
    SWING   = "SWING"
    LONG    = "LONG"
    NO_TRADE= "NO_TRADE"

class SignalDirection(Enum):
    BUY     = "BUY"
    SELL    = "SELL"
    NEUTRAL = "NEUTRAL"
    NO_SIGNAL = "NO_SIGNAL"

class OrderType(Enum):
    BUY_MARKET  = "BUY_MARKET"
    BUY_LIMIT   = "BUY_LIMIT"
    BUY_STOP    = "BUY_STOP"
    SELL_MARKET = "SELL_MARKET"
    SELL_LIMIT  = "SELL_LIMIT"
    SELL_STOP   = "SELL_STOP"
    NONE        = "NONE"

# ==============================================================================
# SEHEMU 2: DATACLASSES
# ==============================================================================

@dataclass
class LivePrice:
    symbol          : str
    bid             : float
    ask             : float
    mid             : float
    spread_raw      : float
    spread_pips     : float
    change_pct      : float
    change_pips     : float
    volume          : float
    high_24h        : float
    low_24h         : float
    open_24h        : float
    timestamp       : datetime
    source          : str
    broker          : str
    is_valid        : bool  = True
    error_msg       : str   = ""
    latency_ms      : float = 0.0

@dataclass
class SpreadAnalysis:
    symbol              : str
    broker              : str
    current_pips        : float
    typical_pips        : float
    max_pips            : float
    spread_ratio        : float
    is_acceptable       : bool
    is_high             : bool
    regime              : str
    session             : str
    timestamp           : datetime
    recommendation      : str = "TRADE"
    history_avg         : float = 0.0
    history_std         : float = 0.0

@dataclass
class VolatilitySnapshot:
    symbol              : str
    broker              : str
    regime              : VolatilityRegime
    regime_confidence   : float
    atr_value           : float
    atr_pips            : float
    atr_pct             : float
    hist_vol_1h         : float
    hist_vol_24h        : float
    hist_vol_7d         : float
    vol_percentile_30d  : float
    is_expanding        : bool
    is_contracting      : bool
    bb_squeeze          : bool
    spike_detected      : bool
    activity_level      : ActivityLevel
    activity_desc_sw    : str
    timestamp           : datetime
    session             : str
    recommendation      : str = ""

@dataclass
class TechnicalSnapshot:
    symbol          : str
    timeframe       : str
    timestamp       : datetime
    price           : float = 0.0

    rsi             : float = 50.0
    rsi_signal      : str   = "NEUTRAL"
    rsi_divergence  : Optional[str] = None

    macd_line       : float = 0.0
    macd_signal     : float = 0.0
    macd_hist       : float = 0.0
    macd_bias       : str   = "NEUTRAL"
    macd_cross      : str   = "NONE"

    adx             : float = 0.0
    plus_di         : float = 0.0
    minus_di        : float = 0.0
    adx_regime      : str   = "WEAK"

    atr             : float = 0.0
    atr_pips        : float = 0.0
    atr_pct         : float = 0.0

    ema20           : float = 0.0
    ema50           : float = 0.0
    ema100          : float = 0.0
    ema200          : float = 0.0
    ema_alignment   : str   = "NEUTRAL"
    price_vs_ema20  : float = 0.0

    bb_upper        : float = 0.0
    bb_lower        : float = 0.0
    bb_mid          : float = 0.0
    bb_width        : float = 0.0
    bb_position     : float = 0.5
    bb_squeeze      : bool  = False

    stoch_k         : float = 50.0
    stoch_d         : float = 50.0
    stoch_signal    : str   = "NEUTRAL"

    vwap            : float = 0.0
    price_vs_vwap   : float = 0.0

    day_high        : float = 0.0
    day_low         : float = 0.0
    swing_high      : float = 0.0
    swing_low       : float = 0.0
    prev_high       : float = 0.0
    prev_low        : float = 0.0

    volume_ratio    : float = 1.0
    vol_spike       : bool  = False

    engulfing       : Optional[str] = None
    pin_bar         : Optional[str] = None
    doji            : bool = False
    marubozu        : Optional[str] = None
    hammer          : bool = False
    shooting_star   : bool = False
    inside_bar      : bool = False
    morning_star    : bool = False
    evening_star    : bool = False

    order_blocks_bull   : List[Dict] = field(default_factory=list)
    order_blocks_bear   : List[Dict] = field(default_factory=list)
    fvgs_bull           : List[Dict] = field(default_factory=list)
    fvgs_bear           : List[Dict] = field(default_factory=list)
    bos_detected        : bool  = False
    mss_detected        : bool  = False
    bos_direction       : str   = "NONE"
    liquidity_sweep     : bool  = False
    sweep_direction     : str   = "NONE"

    poc                 : Optional[float] = None
    vah                 : Optional[float] = None
    val                 : Optional[float] = None
    fib_levels          : Dict[str, float] = field(default_factory=dict)
    ote_zone            : Optional[Tuple[float, float]] = None

    market_regime       : MarketRegime = MarketRegime.NEUTRAL
    regime_confidence   : float = 0.0
    trend_strength      : float = 0.0
    is_trending         : bool  = False
    premium_discount    : str   = "neutral"

    inst_flow           : float = 0.0
    liquidity_score     : float = 0.5
    liquidity_above     : Optional[float] = None
    liquidity_below     : Optional[float] = None

    bull_score          : float = 0.0
    bear_score          : float = 0.0
    signal              : SignalDirection = SignalDirection.NO_SIGNAL
    signal_confidence   : float = 0.0

    session             : str   = "OFF_PEAK"
    kill_zone           : bool  = False
    kill_zone_name      : str   = ""

@dataclass
class TradingModeAnalysis:
    symbol              : str
    broker              : str
    timestamp           : datetime
    recommended_mode    : TradingMode
    mode_confidence     : float
    mode_reasoning      : List[str]
    signal              : SignalDirection
    signal_confidence   : float
    order_type          : OrderType
    entry_price         : float
    sl_price            : float
    tp_price            : float
    sl_pips             : float
    tp_pips             : float
    rr_ratio            : float
    lot_100             : float
    lot_500             : float
    lot_1000            : float
    lot_5000            : float
    lot_10000           : float
    session             : str   = ""
    kill_zone           : bool  = False
    kill_zone_name      : str   = ""
    optimal_window      : bool  = False
    summary             : str   = ""
    summary_sw          : str   = ""
    alerts              : List[str] = field(default_factory=list)
    mode_scores         : Dict[str, float] = field(default_factory=dict)

@dataclass
class FullSymbolReport:
    symbol              : str
    broker              : str
    display_name        : str
    live_price          : Optional[LivePrice]
    spread              : Optional[SpreadAnalysis]
    volatility          : Optional[VolatilitySnapshot]
    tech_m5             : Optional[TechnicalSnapshot]
    tech_m15            : Optional[TechnicalSnapshot]
    tech_h1             : Optional[TechnicalSnapshot]
    tech_h4             : Optional[TechnicalSnapshot]
    tech_d1             : Optional[TechnicalSnapshot]
    trade_analysis      : Optional[TradingModeAnalysis]
    analysis_time       : datetime = field(default_factory=datetime.utcnow)
    sources_used        : List[str] = field(default_factory=list)
    errors              : List[str] = field(default_factory=list)
    warnings            : List[str] = field(default_factory=list)
    quality_score       : float = 0.0

# ==============================================================================
# SEHEMU 3: CACHE ENGINE
# ==============================================================================

class _CacheEntry:
    __slots__ = ("data", "ts", "ttl", "hits")
    def __init__(self, data, ttl):
        self.data = data; self.ts = time.monotonic()
        self.ttl = ttl; self.hits = 0
    def valid(self): return (time.monotonic() - self.ts) < self.ttl
    def get(self):
        self.hits += 1; return self.data

class CacheEngine:
    def __init__(self, maxn=8000):
        self._s: Dict[str, _CacheEntry] = {}
        self._lk = threading.Lock()
        self._max = maxn; self._hits = 0; self._miss = 0; self._ev = 0

    def _key(self, ns, k): return f"{ns}::{k}"

    def get(self, ns, key, ttl=60.0):
        fk = self._key(ns, key)
        with self._lk:
            e = self._s.get(fk)
            if e and e.valid():
                self._hits += 1; return e.get()
            if e: del self._s[fk]
            self._miss += 1; return None

    def set(self, ns, key, val, ttl=60.0):
        fk = self._key(ns, key)
        with self._lk:
            if len(self._s) >= self._max: self._evict()
            self._s[fk] = _CacheEntry(val, ttl)

    def delete(self, ns, key):
        with self._lk: self._s.pop(self._key(ns, key), None)

    def clear_ns(self, ns):
        pfx = f"{ns}::"; removed = 0
        with self._lk:
            ks = [k for k in self._s if k.startswith(pfx)]
            for k in ks: del self._s[k]; removed += 1
        return removed

    def clear_all(self):
        with self._lk: self._s.clear()

    def _evict(self):
        items = sorted(self._s.items(), key=lambda x: x[1].ts)
        n = max(1, len(items) // 10)
        for k, _ in items[:n]: del self._s[k]; self._ev += 1

    def cleanup(self):
        with self._lk:
            dead = [k for k, v in self._s.items() if not v.valid()]
            for k in dead: del self._s[k]
        return len(dead)

    def stats(self):
        tot = self._hits + self._miss
        hr = (self._hits / tot * 100) if tot > 0 else 0.0
        return {"entries": len(self._s), "hits": self._hits,
                "misses": self._miss, "hit_rate": round(hr, 1),
                "evictions": self._ev}

CACHE = CacheEngine()

# ==============================================================================
# SEHEMU 4: PRICE-TO-PIP ENGINE
# ==============================================================================

class PipEngine:
    """
    Engine ya ubadilishaji wa bei na pips.
    Inajua tofauti za kila symbol:
      EURUSD/GBPUSD  : pip = 0.0001, digits = 5
      USDJPY         : pip = 0.01,   digits = 3
      XAUUSD         : pip = 0.1,    digits = 2
      US30/USTEC     : pip = 1.0,    digits = 2
      BTCUSD         : pip = 1.0,    digits = 2
      V75/V90        : pip = 0.01,   digits = 4
      USOil          : pip = 0.01,   digits = 2
    """

    _PIPS: Dict[str, float] = {
        "EURUSD": 0.0001, "EURUSDm": 0.0001,
        "GBPUSD": 0.0001, "GBPUSDm": 0.0001,
        "USDJPY": 0.01,   "USDJPYm": 0.01,
        "XAUUSD": 0.1,    "XAUUSDm": 0.1,
        "BTCUSD": 1.0,    "BTCUSDm": 1.0,
        "USTECH": 1.0,    "USTECHm": 1.0,
        "US30":   1.0,    "US30m":   1.0,
        "USOil":  0.01,
        "Volatility 75 Index": 0.01,
        "Volatility 90 Index": 0.01,
    }
    _DIGITS: Dict[str, int] = {
        "EURUSD": 5, "EURUSDm": 5, "GBPUSD": 5, "GBPUSDm": 5,
        "USDJPY": 3, "USDJPYm": 3,
        "XAUUSD": 2, "XAUUSDm": 2,
        "BTCUSD": 2, "BTCUSDm": 2,
        "USTECH": 2, "USTECHm": 2,
        "US30":   2, "US30m":   2,
        "USOil":  2,
        "Volatility 75 Index": 4,
        "Volatility 90 Index": 4,
    }
    _PV: Dict[str, float] = {
        "EURUSD": 10.0, "EURUSDm": 10.0,
        "GBPUSD": 10.0, "GBPUSDm": 10.0,
        "USDJPY": 6.85, "USDJPYm": 6.85,
        "XAUUSD": 10.0, "XAUUSDm": 10.0,
        "BTCUSD": 1.0,  "BTCUSDm": 1.0,
        "USTECH": 1.0,  "USTECHm": 1.0,
        "US30":   1.0,  "US30m":   1.0,
        "USOil":  1.0,
        "Volatility 75 Index": 0.01,
        "Volatility 90 Index": 0.01,
    }

    def pip_size(self, sym: str) -> float:
        if _CFG:
            info = cfg.get_symbol_info(sym)
            if info: return float(info.get("pip_size", 0.0001))
        return self._PIPS.get(sym, 0.0001)

    def digits(self, sym: str) -> int:
        if _CFG:
            info = cfg.get_symbol_info(sym)
            if info: return int(info.get("pip_digits", 5))
        return self._DIGITS.get(sym, 5)

    def pip_value(self, sym: str, lot: float = 1.0) -> float:
        if _CFG:
            info = cfg.get_symbol_info(sym)
            if info: return float(info.get("pip_value_per_lot", 10.0)) * lot
        return self._PV.get(sym, 10.0) * lot

    def price_to_pips(self, sym: str, dist: float) -> float:
        ps = self.pip_size(sym)
        return round(abs(dist) / ps, 1) if ps > 0 else 0.0

    def pips_to_price(self, sym: str, pips: float) -> float:
        return round(abs(pips) * self.pip_size(sym), self.digits(sym) + 1)

    def spread_pips(self, sym: str, bid: float, ask: float) -> float:
        return self.price_to_pips(sym, abs(ask - bid))

    def sl_price(self, sym: str, entry: float, sl_pips: float, direction: str) -> float:
        dist = self.pips_to_price(sym, sl_pips); d = self.digits(sym)
        return round(entry - dist, d) if direction.upper() == "BUY" else round(entry + dist, d)

    def tp_price(self, sym: str, entry: float, tp_pips: float, direction: str) -> float:
        dist = self.pips_to_price(sym, tp_pips); d = self.digits(sym)
        return round(entry + dist, d) if direction.upper() == "BUY" else round(entry - dist, d)

    def rr_ratio(self, sym: str, entry: float, sl: float, tp: float) -> float:
        sl_p = self.price_to_pips(sym, abs(entry - sl))
        tp_p = self.price_to_pips(sym, abs(entry - tp))
        return round(tp_p / sl_p, 2) if sl_p > 0 else 0.0

    def pnl(self, sym: str, lot: float, open_p: float, close_p: float, direction: str) -> float:
        diff = close_p - open_p
        if direction.upper() == "SELL": diff = -diff
        pips = self.price_to_pips(sym, abs(diff)) * (1 if diff >= 0 else -1)
        return round(pips * self.pip_value(sym, lot), 2)

    def margin(self, sym: str, lot: float, price: float, leverage: int = 500) -> float:
        info = cfg.get_symbol_info(sym) if _CFG else {}
        cs = float(info.get("contract_size", 100_000)) if info else 100_000.0
        if sym in ("BTCUSD", "BTCUSDm"): cs = 1.0
        if sym in ("USTECH", "USTECHm", "US30", "US30m"): cs = 1.0
        notional = lot * cs * price
        return round(notional / leverage, 2) if leverage > 0 else round(notional * 0.002, 2)

    def lot_for_risk(self, sym: str, balance: float, risk_pct: float, sl_pips: float) -> float:
        if balance <= 0 or sl_pips <= 0: return 0.001
        pv = self.pip_value(sym, 1.0)
        if pv <= 0: return 0.001
        raw = (balance * risk_pct) / (sl_pips * pv)
        if _CFG:
            mn, mx, st = cfg.get_lot_bounds(sym)
        else:
            mn, mx, st = 0.001, 5.0, 0.001
        if st > 0: raw = round(round(raw / st) * st, 3)
        return float(max(mn, min(mx, raw)))

    def atr_to_pips(self, sym: str, atr: float) -> float:
        return self.price_to_pips(sym, atr)

    def fmt(self, sym: str, price: float) -> str:
        return f"{price:.{self.digits(sym)}f}"


PIP = PipEngine()

# ==============================================================================
# SEHEMU 5: TECHNICAL CALCULATOR
# ==============================================================================

class TechCalc:
    """Hesabu zote za kiufundi: indicators, patterns, ICT, Fibonacci."""

    @staticmethod
    def ema(s: pd.Series, n: int) -> pd.Series:
        return s.ewm(span=n, adjust=False).mean()

    @staticmethod
    def sma(s: pd.Series, n: int) -> pd.Series:
        return s.rolling(n).mean()

    @staticmethod
    def rsi(close: pd.Series, n: int = RSI_P) -> pd.Series:
        d = close.diff()
        g = d.clip(lower=0).ewm(com=n-1, adjust=False).mean()
        l = (-d).clip(lower=0).ewm(com=n-1, adjust=False).mean()
        return 100 - 100 / (1 + g / (l + EPS))

    @staticmethod
    def macd(close: pd.Series, f=MACD_F, s=MACD_S, sig=MACD_SIG):
        ml = close.ewm(span=f, adjust=False).mean() - close.ewm(span=s, adjust=False).mean()
        ms = ml.ewm(span=sig, adjust=False).mean()
        return ml, ms, ml - ms

    @staticmethod
    def atr_series(df: pd.DataFrame, n: int = ATR_P) -> pd.Series:
        h, l, c = df["high"], df["low"], df["close"]
        pc = c.shift(1)
        tr = pd.concat([h-l, (h-pc).abs(), (l-pc).abs()], axis=1).max(axis=1)
        return tr.ewm(com=n-1, adjust=False).mean()

    @staticmethod
    def adx_series(df: pd.DataFrame, n: int = ADX_P):
        h, l, c = df["high"], df["low"], df["close"]
        pdm = h.diff().clip(lower=0)
        mdm = (-l.diff()).clip(lower=0)
        pdm[pdm < mdm] = 0; mdm[mdm < pdm] = 0
        pc = c.shift(1)
        tr = pd.concat([h-l, (h-pc).abs(), (l-pc).abs()], axis=1).max(axis=1)
        atr = tr.ewm(com=n-1, adjust=False).mean()
        pdi = 100 * pdm.ewm(com=n-1, adjust=False).mean() / (atr + EPS)
        mdi = 100 * mdm.ewm(com=n-1, adjust=False).mean() / (atr + EPS)
        dx  = 100 * (pdi - mdi).abs() / (pdi + mdi + EPS)
        return dx.ewm(com=n-1, adjust=False).mean(), pdi, mdi

    @staticmethod
    def bollinger(close: pd.Series, n=BB_P, std=BB_STD):
        mid = close.rolling(n).mean()
        s   = close.rolling(n).std()
        return mid + std*s, mid, mid - std*s

    @staticmethod
    def stoch(df: pd.DataFrame, k=STOCH_K, d=STOCH_D, sm=STOCH_SM):
        lmin = df["low"].rolling(k).min()
        hmax = df["high"].rolling(k).max()
        kr   = 100 * (df["close"] - lmin) / (hmax - lmin + EPS)
        ks   = kr.rolling(sm).mean()
        return ks, ks.rolling(d).mean()

    @staticmethod
    def vwap(df: pd.DataFrame) -> pd.Series:
        tp = (df["high"] + df["low"] + df["close"]) / 3
        if "volume" in df.columns and df["volume"].sum() > 0:
            return (tp * df["volume"]).cumsum() / (df["volume"].cumsum() + EPS)
        return tp

    @staticmethod
    def hist_vol(close: pd.Series, n: int = 20) -> float:
        lr = np.log(close / close.shift(1)).dropna()
        if len(lr) < n: return 0.0
        return round(float(lr.rolling(n).std().iloc[-1]) * math.sqrt(252) * 100, 2)

    @staticmethod
    def candle_patterns(df: pd.DataFrame) -> Dict[str, Any]:
        if len(df) < 4: return {}
        o, h, l, c = df["open"].values, df["high"].values, df["low"].values, df["close"].values
        n = len(c) - 1
        body   = abs(c[n] - o[n])
        rng    = h[n] - l[n]
        uwk    = h[n] - max(o[n], c[n])
        lwk    = min(o[n], c[n]) - l[n]
        is_bull = c[n] > o[n]
        res: Dict[str, Any] = {}
        # Engulfing
        if n >= 1:
            pb = abs(c[n-1] - o[n-1])
            if pb > 0 and body > pb and c[n-1] < o[n-1] and o[n] <= c[n-1] and c[n] >= o[n-1]:
                res["engulfing"] = "BULLISH"
            elif pb > 0 and body > pb and c[n-1] > o[n-1] and o[n] >= c[n-1] and c[n] <= o[n-1]:
                res["engulfing"] = "BEARISH"
        # Pin Bar / Hammer / Shooting Star
        if rng > 0:
            lp = lwk / rng; up = uwk / rng; bp = body / rng
            if lp >= 0.60 and bp <= 0.35:
                res["pin_bar"] = "BULLISH"; res["hammer"] = True
            elif up >= 0.60 and bp <= 0.35:
                res["pin_bar"] = "BEARISH"; res["shooting_star"] = True
        # Doji
        if rng > 0 and body / rng < 0.08:
            res["doji"] = True
        # Marubozu
        if rng > 0 and body / rng >= 0.88 and uwk / rng < 0.06 and lwk / rng < 0.06:
            res["marubozu"] = "BULLISH" if is_bull else "BEARISH"
        # Inside Bar
        if n >= 1 and h[n] <= h[n-1] and l[n] >= l[n-1]:
            res["inside_bar"] = True
        # Morning Star / Evening Star
        if n >= 2:
            b1 = abs(c[n-2] - o[n-2]); b2 = abs(c[n-1] - o[n-1]); b3 = abs(c[n] - o[n])
            if (c[n-2] < o[n-2] and b2 < b1 * 0.4 and c[n] > o[n] and
                    c[n] > (o[n-2] + c[n-2]) / 2):
                res["morning_star"] = True
            if (c[n-2] > o[n-2] and b2 < b1 * 0.4 and c[n] < o[n] and
                    c[n] < (o[n-2] + c[n-2]) / 2):
                res["evening_star"] = True
        return res

    @staticmethod
    def rsi_divergence(close: pd.Series, rsi: pd.Series, lookback: int = 30) -> Optional[str]:
        if len(close) < lookback or len(rsi) < lookback: return None
        c  = close.iloc[-lookback:].values
        r  = rsi.iloc[-lookback:].values
        lo = np.argmin(c); hi = np.argmax(c)
        if lo < len(c) - 3:
            if c[-1] < c[lo] and r[-1] > r[lo]: return "BULLISH"
        if hi < len(c) - 3:
            if c[-1] > c[hi] and r[-1] < r[hi]: return "BEARISH"
        return None

    @staticmethod
    def find_order_blocks(df: pd.DataFrame, lookback: int = 80) -> Tuple[List[Dict], List[Dict]]:
        if len(df) < 5: return [], []
        df2   = df.iloc[-lookback:].reset_index(drop=True)
        o, h  = df2["open"].values, df2["high"].values
        l, c  = df2["low"].values,  df2["close"].values
        bull_obs: List[Dict] = []
        bear_obs: List[Dict] = []
        for i in range(1, len(c) - 2):
            body = abs(c[i] - o[i])
            next_body = abs(c[i+1] - o[i+1])
            # Bullish OB: bearish bar diikuwa na strong bullish bar
            if c[i] < o[i] and c[i+1] > o[i+1] and next_body > body * 1.5:
                bull_obs.append({"idx": i, "top": o[i], "bottom": l[i],
                                 "mid": (o[i]+l[i])/2, "type": "BULLISH_OB",
                                 "strength": next_body/body if body > 0 else 1.0})
            # Bearish OB: bullish bar diikuwa na strong bearish bar
            if c[i] > o[i] and c[i+1] < o[i+1] and next_body > body * 1.5:
                bear_obs.append({"idx": i, "top": h[i], "bottom": c[i],
                                 "mid": (h[i]+c[i])/2, "type": "BEARISH_OB",
                                 "strength": next_body/body if body > 0 else 1.0})
        return bull_obs[-5:], bear_obs[-5:]

    @staticmethod
    def find_fvg(df: pd.DataFrame, sym: str = "EURUSD", min_atr_mult: float = 0.1) -> Tuple[List[Dict], List[Dict]]:
        if len(df) < 4: return [], []
        h = df["high"].values; l = df["low"].values
        c = df["close"].values
        atr_val = float(df["high"].rolling(14).max().iloc[-1] - df["low"].rolling(14).min().iloc[-1]) / 14
        min_gap = atr_val * min_atr_mult
        bull_fvg: List[Dict] = []
        bear_fvg: List[Dict] = []
        for i in range(1, len(c) - 1):
            # Bullish FVG: gap kati ya high ya bar i-1 na low ya bar i+1
            if l[i+1] > h[i-1] and (l[i+1] - h[i-1]) >= min_gap:
                bull_fvg.append({"idx": i, "top": l[i+1], "bottom": h[i-1],
                                  "mid": (l[i+1]+h[i-1])/2, "type": "BULLISH_FVG",
                                  "size_pips": PIP.price_to_pips(sym, l[i+1]-h[i-1])})
            # Bearish FVG: gap kati ya low ya bar i-1 na high ya bar i+1
            if h[i+1] < l[i-1] and (l[i-1] - h[i+1]) >= min_gap:
                bear_fvg.append({"idx": i, "top": l[i-1], "bottom": h[i+1],
                                  "mid": (l[i-1]+h[i+1])/2, "type": "BEARISH_FVG",
                                  "size_pips": PIP.price_to_pips(sym, l[i-1]-h[i+1])})
        return bull_fvg[-5:], bear_fvg[-5:]

    @staticmethod
    def detect_bos_mss(df: pd.DataFrame, lookback: int = 50) -> Dict[str, Any]:
        if len(df) < lookback + 2: return {"bos": False, "mss": False, "direction": "NONE"}
        c = df["close"].values[-lookback:]
        h = df["high"].values[-lookback:]
        l = df["low"].values[-lookback:]
        n = len(c) - 1
        prev_high = max(h[:-5]); prev_low = min(l[:-5])
        result = {"bos": False, "mss": False, "direction": "NONE",
                  "level": 0.0, "sweep": False}
        # BOS Bullish: close kubwa kuliko swing high ya awali
        if c[n] > prev_high:
            result["bos"] = True; result["direction"] = "UP"; result["level"] = prev_high
        # BOS Bearish: close ndogo kuliko swing low ya awali
        elif c[n] < prev_low:
            result["bos"] = True; result["direction"] = "DOWN"; result["level"] = prev_low
        # MSS: short-term structure break opposite to main trend
        if n >= 10:
            short_high = max(h[-10:-1]); short_low = min(l[-10:-1])
            if c[n-5] < short_low and c[n] > short_high:
                result["mss"] = True; result["direction"] = "UP"
            elif c[n-5] > short_high and c[n] < short_low:
                result["mss"] = True; result["direction"] = "DOWN"
        # Liquidity sweep detection
        if n >= 5:
            prev5_high = max(h[-6:-2]); prev5_low = min(l[-6:-2])
            if h[n] > prev5_high and c[n] < prev5_high:
                result["sweep"] = True; result["sweep_dir"] = "UP_SWEEP"
            elif l[n] < prev5_low and c[n] > prev5_low:
                result["sweep"] = True; result["sweep_dir"] = "DOWN_SWEEP"
        return result

    @staticmethod
    def fibonacci_levels(high: float, low: float) -> Dict[str, float]:
        diff = high - low
        lvls = {0.0: 0.0, 0.236: 0.236, 0.382: 0.382, 0.5: 0.5,
                0.618: 0.618, 0.705: 0.705, 0.786: 0.786, 1.0: 1.0,
                1.272: 1.272, 1.618: 1.618}
        result = {}
        for fib, ratio in lvls.items():
            result[f"fib_{int(fib*1000):04d}"] = round(high - diff * ratio, 8)
        result["high"] = high; result["low"] = low
        # OTE zone (61.8% - 78.6%)
        result["ote_start"] = round(high - diff * 0.618, 8)
        result["ote_end"]   = round(high - diff * 0.786, 8)
        return result

    @staticmethod
    def volume_profile(df: pd.DataFrame, bins: int = 20) -> Dict[str, float]:
        if len(df) < 5: return {}
        tp = (df["high"] + df["low"] + df["close"]) / 3
        vol = df.get("volume", pd.Series(np.ones(len(df))))
        if vol.sum() <= 0: vol = pd.Series(np.ones(len(df)))
        price_min = tp.min(); price_max = tp.max()
        if price_max == price_min: return {"poc": float(tp.iloc[-1])}
        bin_edges = np.linspace(price_min, price_max, bins + 1)
        vol_per_bin = np.zeros(bins)
        for i in range(bins):
            mask = (tp >= bin_edges[i]) & (tp < bin_edges[i+1])
            vol_per_bin[i] = float(vol[mask].sum())
        poc_idx = int(np.argmax(vol_per_bin))
        poc = (bin_edges[poc_idx] + bin_edges[poc_idx+1]) / 2
        total = vol_per_bin.sum()
        target = total * 0.70
        cum = 0.0; vah_idx = poc_idx; val_idx = poc_idx
        lo, hi = poc_idx, poc_idx
        while cum < target and (lo > 0 or hi < bins - 1):
            lo_v = vol_per_bin[lo-1] if lo > 0 else 0
            hi_v = vol_per_bin[hi+1] if hi < bins-1 else 0
            if lo_v >= hi_v and lo > 0: lo -= 1; cum += lo_v; val_idx = lo
            elif hi < bins-1: hi += 1; cum += hi_v; vah_idx = hi
            else: break
        return {
            "poc": round(float(poc), 6),
            "vah": round(float((bin_edges[vah_idx]+bin_edges[vah_idx+1])/2), 6),
            "val": round(float((bin_edges[val_idx]+bin_edges[val_idx+1])/2), 6),
        }

    @staticmethod
    def detect_regime(df: pd.DataFrame, sym: str = "EURUSD") -> Tuple[MarketRegime, float]:
        if len(df) < 60: return MarketRegime.NEUTRAL, 0.0
        c = df["close"]
        adx_s, pdi, mdi = TechCalc.adx_series(df, ADX_P)
        adx_v = float(adx_s.iloc[-1]) if not adx_s.empty else 0.0
        adx_pd = float(pdi.iloc[-1]) if not pdi.empty else 0.0
        adx_md = float(mdi.iloc[-1]) if not mdi.empty else 0.0
        e20  = float(TechCalc.ema(c, 20).iloc[-1])
        e50  = float(TechCalc.ema(c, 50).iloc[-1])
        e100 = float(TechCalc.ema(c, 100).iloc[-1])
        last = float(c.iloc[-1])
        # Bollinger Bands width
        bb_u, bb_m, bb_l = TechCalc.bollinger(c)
        bb_w = float((bb_u.iloc[-1] - bb_l.iloc[-1]) / (bb_m.iloc[-1] + EPS))
        bb_w_avg = float((bb_u - bb_l).rolling(20).mean().iloc[-1] / (bb_m.rolling(20).mean().iloc[-1] + EPS))
        bb_squeeze = bb_w < bb_w_avg * 0.70

        if adx_v >= 35:
            if adx_pd > adx_md:
                return MarketRegime.TRENDING_BULL_STRONG, min(adx_v/60, 1.0)
            else:
                return MarketRegime.TRENDING_BEAR_STRONG, min(adx_v/60, 1.0)
        elif adx_v >= 20:
            if adx_pd > adx_md:
                return MarketRegime.TRENDING_BULL_WEAK, 0.6
            else:
                return MarketRegime.TRENDING_BEAR_WEAK, 0.6
        elif bb_squeeze:
            return MarketRegime.BREAKOUT_IMMINENT, 0.70
        elif bb_w < 0.015:
            return MarketRegime.RANGING_TIGHT, 0.65
        elif bb_w > 0.04:
            return MarketRegime.VOLATILE_CHOPPY, 0.60
        else:
            return MarketRegime.RANGING_WIDE, 0.55

    @staticmethod
    def institutional_flow(df: pd.DataFrame) -> float:
        """Kadiria mwelekeo wa pesa za taasisi (-1 hadi +1)."""
        if len(df) < 20: return 0.0
        c = df["close"].values
        v = df["volume"].values if "volume" in df.columns else np.ones(len(c))
        # VWAP slope
        tp = (df["high"].values + df["low"].values + c) / 3
        vwap_val = np.cumsum(tp * v) / (np.cumsum(v) + EPS)
        slope = float(np.polyfit(range(min(20, len(vwap_val))), vwap_val[-20:], 1)[0])
        price_range = float(np.ptp(c[-20:])) + EPS
        return float(np.clip(slope / price_range * 50, -1.0, 1.0))

# ==============================================================================
# SEHEMU 6: VOLATILITY ANALYZER
# ==============================================================================

class VolatilityAnalyzer:
    """
    Inachambua volatility ya kila symbol kwa usahihi.
    Inajua tofauti za kila aina ya symbol:
      - Synthetic (V75/V90): daima na volatility ya juu
      - Crypto (BTC): volatility ya juu sana
      - Commodities (Gold, Oil): volatility ya kati-juu
      - Forex majors: volatility ya chini-kati
      - Indices (US30, USTECH): volatility ya kati
    """

    # Thresholds za volatility kwa kila category (HV% kwa wiki moja)
    _THRESHOLDS: Dict[str, Dict[str, float]] = {
        "synthetic" : {"none": 0.0, "very_low": 5.0,  "low": 15.0, "normal": 35.0,
                       "elevated": 55.0, "high": 75.0, "very_high": 95.0},
        "crypto"    : {"none": 0.0, "very_low": 10.0, "low": 25.0, "normal": 50.0,
                       "elevated": 75.0, "high": 100.0, "very_high": 130.0},
        "commodity" : {"none": 0.0, "very_low": 3.0,  "low": 8.0,  "normal": 15.0,
                       "elevated": 25.0, "high": 40.0, "very_high": 60.0},
        "index"     : {"none": 0.0, "very_low": 5.0,  "low": 12.0, "normal": 20.0,
                       "elevated": 30.0, "high": 45.0, "very_high": 60.0},
        "forex"     : {"none": 0.0, "very_low": 2.0,  "low": 5.0,  "normal": 10.0,
                       "elevated": 15.0, "high": 25.0, "very_high": 35.0},
    }

    def _get_category(self, symbol: str) -> str:
        if _CFG:
            info = cfg.get_symbol_info(symbol)
            if info: return info.get("category", "forex")
        if symbol in ("Volatility 75 Index", "Volatility 90 Index"): return "synthetic"
        if symbol in ("BTCUSD", "BTCUSDm"): return "crypto"
        if symbol in ("XAUUSD", "XAUUSDm", "USOil"): return "commodity"
        if symbol in ("USTECH", "USTECHm", "US30", "US30m"): return "index"
        return "forex"

    def classify(self, symbol: str, hv_pct: float) -> Tuple[VolatilityRegime, float]:
        cat   = self._get_category(symbol)
        thr   = self._THRESHOLDS.get(cat, self._THRESHOLDS["forex"])
        if hv_pct < thr["none"] + EPS: return VolatilityRegime.NONE, 0.95
        if hv_pct < thr["very_low"]:   return VolatilityRegime.VERY_LOW, 0.85
        if hv_pct < thr["low"]:        return VolatilityRegime.LOW, 0.80
        if hv_pct < thr["normal"]:     return VolatilityRegime.NORMAL, 0.80
        if hv_pct < thr["elevated"]:   return VolatilityRegime.ELEVATED, 0.75
        if hv_pct < thr["high"]:       return VolatilityRegime.HIGH, 0.80
        if hv_pct < thr["very_high"]:  return VolatilityRegime.VERY_HIGH, 0.85
        return VolatilityRegime.EXTREME, 0.90

    def describe_sw(self, regime: VolatilityRegime, symbol: str) -> str:
        """Maelezo ya volatility kwa Swahili."""
        cat = self._get_category(symbol)
        descs = {
            VolatilityRegime.NONE:      "Hakuna kabisa — soko limesimama, subiri",
            VolatilityRegime.VERY_LOW:  "Kidogo sana — soko liko kimya sana",
            VolatilityRegime.LOW:       "Kidogo — shughuli ndogo, uangalifu",
            VolatilityRegime.NORMAL:    "Kawaida — hali nzuri ya biashara",
            VolatilityRegime.ELEVATED:  "Juu kidogo — fursa nzuri, lot ndogo",
            VolatilityRegime.HIGH:      "Kubwa — nafasi kubwa ya faida NA hasara",
            VolatilityRegime.VERY_HIGH: "Kubwa sana — soko linacheza sana, uangalifu mkubwa",
            VolatilityRegime.EXTREME:   "Kubwa kabisa — hatari ya juu, lot ndogo sana au usifungue",
        }
        base = descs.get(regime, "Hali ya kawaida")
        if cat == "synthetic":
            base += " [V75/V90 daima ina volatility ya juu]"
        elif cat == "crypto":
            base += " [Crypto inabadilika kwa kasi sana]"
        return base

    def get_activity_level(self, symbol: str, atr_pct: float, spread_ratio: float) -> Tuple[ActivityLevel, str]:
        """Gundua kiwango cha shughuli ya soko."""
        if atr_pct < 0.001 and spread_ratio < 0.5:
            return ActivityLevel.NONE, "Hakuna kabisa — soko limefungwa au limesimama"
        if atr_pct < 0.003:
            return ActivityLevel.VERY_LOW, "Kidogo sana — shughuli ndogo sana"
        if atr_pct < 0.006:
            return ActivityLevel.LOW, "Kidogo — ikiwa ni wakati wa session ya kawaida"
        if atr_pct < 0.012:
            return ActivityLevel.NORMAL, "Kawaida — hali nzuri"
        if atr_pct < 0.020:
            return ActivityLevel.HIGH, "Kubwa — soko linafanya kazi vizuri"
        if atr_pct < 0.035:
            return ActivityLevel.VERY_HIGH, "Kubwa sana — fursa nzuri, uangalifu"
        return ActivityLevel.EXTREME, "Nguvu kubwa kabisa — news au event muhimu"

    def get_recommendation(self, regime: VolatilityRegime, mode: TradingMode) -> str:
        """Pendekezo la biashara kulingana na volatility na mode."""
        rec = {
            VolatilityRegime.NONE:      "AVOID — Hakuna mwendo, usifungue biashara",
            VolatilityRegime.VERY_LOW:  "CAUTION — Lot ndogo, subiri volatility iongezeke",
            VolatilityRegime.LOW:       "REDUCE_LOT — Biashara kwa lot ndogo",
            VolatilityRegime.NORMAL:    "TRADE — Hali nzuri, lot ya kawaida",
            VolatilityRegime.ELEVATED:  "TRADE — Punguza lot kidogo kwa usalama zaidi",
            VolatilityRegime.HIGH:      "CAUTION — Lot ndogo sana, SL pana",
            VolatilityRegime.VERY_HIGH: "AVOID_SCALP — Scalping hatari, intraday tu na lot ndogo",
            VolatilityRegime.EXTREME:   "AVOID — Hatari kubwa, fanya kazi kwa makini sana au usifungue",
        }
        return rec.get(regime, "TRADE — Angalia hali ya soko")


VOL_ANALYZER = VolatilityAnalyzer()

# ==============================================================================
# SEHEMU 7: SESSION ANALYZER
# ==============================================================================

class SessionAnalyzer:
    """
    Inagundua session ya biashara na kill zones kwa wakati wa sasa.
    Inazingatia UTC timezone.
    """

    _SESSIONS = {
        "ASIA":     (0,  9),
        "LONDON":   (7,  16),
        "NEW_YORK": (13, 22),
        "OVERLAP":  (13, 16),
        "OFF_PEAK": (22, 24),
    }

    _KILL_ZONES = {
        "ASIAN_KZ":       ((0, 0),   (4, 0),   0.4),
        "LONDON_OPEN_KZ": ((7, 0),   (9, 30),  0.95),
        "LONDON_PEAK_KZ": ((9, 30),  (11, 0),  0.85),
        "NY_OPEN_KZ":     ((13, 30), (15, 0),  0.90),
        "NY_LUNCH_KZ":    ((17, 0),  (18, 30), 0.30),
        "NY_PM_KZ":       ((19, 0),  (21, 0),  0.55),
        "LONDON_CLOSE":   ((15, 0),  (16, 30), 0.80),
    }

    def _now_utc(self) -> Tuple[int, int]:
        now = datetime.now(timezone.utc)
        return now.hour, now.minute

    def current_session(self) -> TradingSession:
        h, m = self._now_utc()
        # Overlap comes first (subset of London + NY)
        if 13 <= h < 16: return TradingSession.OVERLAP
        if 7  <= h < 16: return TradingSession.LONDON
        if 13 <= h < 22: return TradingSession.NEW_YORK
        if 0  <= h < 9:  return TradingSession.ASIA
        return TradingSession.OFF_PEAK

    def is_kill_zone(self) -> Tuple[bool, str, float]:
        """Returns (is_kz, name, score)."""
        h, m = self._now_utc()
        cur_min = h * 60 + m
        for name, (start, end, score) in self._KILL_ZONES.items():
            s_min = start[0] * 60 + start[1]
            e_min = end[0] * 60 + end[1]
            if s_min <= cur_min < e_min:
                return True, name, score
        return False, "", 0.0

    def session_bias(self, session: TradingSession) -> float:
        """Multiplier ya session (1.0 = kawaida)."""
        biases = {
            TradingSession.OVERLAP:  1.15,
            TradingSession.LONDON:   1.00,
            TradingSession.NEW_YORK: 1.00,
            TradingSession.ASIA:     0.75,
            TradingSession.OFF_PEAK: 0.50,
            TradingSession.ALL:      1.00,
        }
        return biases.get(session, 1.0)

    def get_activity_periods(self, symbol: str) -> List[Dict[str, Any]]:
        """Pata shughuli ya kila saa kwa symbol fulani."""
        info = cfg.get_symbol_info(symbol) if _CFG else {}
        is_24h = info.get("is_24h", True) if info else True
        is_synthetic = info.get("is_synthetic", False) if info else False
        is_crypto = info.get("is_crypto", False) if info else False

        periods = []
        for hr in range(24):
            if not is_24h and not is_synthetic and not is_crypto:
                trading_hrs = info.get("trading_hours_utc", (0, 23)) if info else (0, 23)
                if not (trading_hrs[0] <= hr < trading_hrs[1]):
                    periods.append({
                        "hour": hr, "activity": ActivityLevel.NONE,
                        "score": 0.0, "session": "CLOSED", "desc": "Soko limefungwa"
                    })
                    continue

            # Compute session
            if 13 <= hr < 16:   sess, score = "OVERLAP",  0.95
            elif 7  <= hr < 16: sess, score = "LONDON",   0.85
            elif 13 <= hr < 22: sess, score = "NEW_YORK", 0.85
            elif 0  <= hr < 9:  sess, score = "ASIA",     0.55
            else:               sess, score = "OFF_PEAK", 0.30

            if is_synthetic or is_crypto:
                score = max(score, 0.70)
                sess  = "ALL"

            # Kill zone boost
            for name, (start, end, kz_score) in self._KILL_ZONES.items():
                if start[0] <= hr < end[0]:
                    score = max(score, kz_score)

            if score >= 0.90:   act = ActivityLevel.EXTREME
            elif score >= 0.80: act = ActivityLevel.VERY_HIGH
            elif score >= 0.70: act = ActivityLevel.HIGH
            elif score >= 0.55: act = ActivityLevel.NORMAL
            elif score >= 0.35: act = ActivityLevel.LOW
            elif score >= 0.10: act = ActivityLevel.VERY_LOW
            else:               act = ActivityLevel.NONE

            periods.append({
                "hour": hr, "activity": act, "score": round(score, 2),
                "session": sess,
                "desc": f"Saa {hr:02d}:00 UTC — {act.value.upper()} ({sess})"
            })
        return periods

    def best_trading_hours(self, symbol: str) -> List[int]:
        """Pata saa nzuri zaidi za biashara kwa symbol (UTC)."""
        periods = self.get_activity_periods(symbol)
        return sorted(
            [p["hour"] for p in periods if p["score"] >= 0.80],
            key=lambda h: next(p["score"] for p in periods if p["hour"] == h),
            reverse=True,
        )


SESSION_ANALYZER = SessionAnalyzer()

# ==============================================================================
# SEHEMU 8: LIVE PRICE FETCHER
# ==============================================================================

class LivePriceFetcher:
    """
    Inachukua bei za wakati wa sasa toka vyanzo vingi.
    Priority order:
      1. Deriv WebSocket (kwa Deriv symbols na V75/V90)
      2. yfinance (kwa forex, gold, indices)
      3. CoinGecko (kwa crypto)
      4. Alpha Vantage (backup ya forex)
      5. Open Exchange Rates (backup)
    """

    def __init__(self):
        self._session: Optional[Any] = None
        self._rate_limits: Dict[str, float] = {}

    def _get_ttl(self, symbol: str) -> float:
        info = cfg.get_symbol_info(symbol) if _CFG else {}
        if info.get("is_synthetic"): return 3.0
        if info.get("is_crypto"):    return 5.0
        return 5.0

    def _throttle(self, source: str, min_interval: float = 1.0) -> bool:
        now = time.monotonic()
        last = self._rate_limits.get(source, 0.0)
        if now - last < min_interval: return False
        self._rate_limits[source] = now
        return True

    def _make_session(self):
        if not _REQ: return None
        s = requests.Session()
        retry = Retry(total=3, backoff_factor=0.5,
                      status_forcelist=[429, 500, 502, 503, 504])
        s.mount("https://", HTTPAdapter(max_retries=retry))
        s.mount("http://",  HTTPAdapter(max_retries=retry))
        return s

    def fetch(self, symbol: str, broker: str = "EXNESS") -> Optional[LivePrice]:
        """Pata bei ya sasa ya symbol moja."""
        cache_key = f"{broker}_{symbol}"
        ttl = self._get_ttl(symbol)
        cached = CACHE.get("live_price", cache_key, ttl)
        if cached: return cached

        start = time.monotonic()
        price = None

        # Try Deriv WebSocket first for Deriv symbols
        if broker == "DERIV" and _WS:
            price = self._fetch_deriv(symbol, broker)

        # Try yfinance
        if price is None and _YF:
            price = self._fetch_yfinance(symbol, broker)

        # Try CoinGecko for crypto
        if price is None and _REQ:
            info = cfg.get_symbol_info(symbol) if _CFG else {}
            if info.get("is_crypto") or info.get("coingecko_id"):
                price = self._fetch_coingecko(symbol, broker)

        # Try Alpha Vantage
        if price is None and _REQ:
            api_key = cfg.API_KEYS.ALPHA_VANTAGE if _CFG else ""
            if api_key and not api_key.startswith("YOUR_"):
                price = self._fetch_alphavantage(symbol, broker)

        if price:
            price.latency_ms = round((time.monotonic() - start) * 1000, 1)
            CACHE.set("live_price", cache_key, price, ttl)

        return price

    def _fetch_yfinance(self, symbol: str, broker: str) -> Optional[LivePrice]:
        if not _YF: return None
        info    = cfg.get_symbol_info(symbol) if _CFG else {}
        ticker  = info.get("yfinance_ticker", "") if info else ""
        if not ticker: return None
        try:
            t    = yf.Ticker(ticker)
            hist = t.history(period="2d", interval="1m")
            if hist.empty: return None
            last = hist.iloc[-1]
            prev = hist.iloc[-2] if len(hist) > 1 else hist.iloc[-1]
            mid  = float(last["Close"])
            spread_size = PIP.pip_size(symbol) * 1.0
            bid  = mid - spread_size / 2
            ask  = mid + spread_size / 2
            vol  = float(last.get("Volume", 0))
            chg  = (mid - float(prev["Close"])) / float(prev["Close"]) * 100
            chg_pips = PIP.price_to_pips(symbol, abs(mid - float(prev["Close"])))
            day_hist = t.history(period="1d", interval="1d")
            h24  = float(day_hist["High"].iloc[-1]) if not day_hist.empty else mid * 1.002
            l24  = float(day_hist["Low"].iloc[-1])  if not day_hist.empty else mid * 0.998
            o24  = float(day_hist["Open"].iloc[-1]) if not day_hist.empty else mid
            return LivePrice(
                symbol=symbol, bid=bid, ask=ask, mid=mid,
                spread_raw=ask-bid,
                spread_pips=PIP.spread_pips(symbol, bid, ask),
                change_pct=round(chg, 4), change_pips=chg_pips,
                volume=vol, high_24h=h24, low_24h=l24, open_24h=o24,
                timestamp=datetime.now(timezone.utc),
                source="yfinance", broker=broker, is_valid=True,
            )
        except Exception as e:
            logger.debug(f"yfinance {symbol}: {e}")
            return None

    def _fetch_coingecko(self, symbol: str, broker: str) -> Optional[LivePrice]:
        if not _REQ: return None
        info = cfg.get_symbol_info(symbol) if _CFG else {}
        cg_id = info.get("coingecko_id", "") if info else ""
        if not cg_id: cg_id = "bitcoin" if "BTC" in symbol else ""
        if not cg_id: return None
        try:
            s = self._make_session()
            if not s: return None
            r = s.get(
                "https://api.coingecko.com/api/v3/coins/markets",
                params={"vs_currency": "usd", "ids": cg_id,
                        "price_change_percentage": "24h"},
                timeout=10,
            )
            if r.status_code != 200: return None
            d = r.json()
            if not d: return None
            item = d[0]
            mid  = float(item.get("current_price", 0))
            chg  = float(item.get("price_change_percentage_24h", 0))
            h24  = float(item.get("high_24h", mid * 1.02))
            l24  = float(item.get("low_24h",  mid * 0.98))
            vol  = float(item.get("total_volume", 0))
            spr  = mid * 0.001
            return LivePrice(
                symbol=symbol, bid=mid-spr/2, ask=mid+spr/2, mid=mid,
                spread_raw=spr,
                spread_pips=PIP.spread_pips(symbol, mid-spr/2, mid+spr/2),
                change_pct=round(chg, 4),
                change_pips=PIP.price_to_pips(symbol, abs(mid * chg / 100)),
                volume=vol, high_24h=h24, low_24h=l24, open_24h=l24,
                timestamp=datetime.now(timezone.utc),
                source="coingecko", broker=broker, is_valid=True,
            )
        except Exception as e:
            logger.debug(f"CoinGecko {symbol}: {e}")
            return None

    def _fetch_deriv(self, symbol: str, broker: str) -> Optional[LivePrice]:
        """Fetch kwa Deriv REST (simplified) — WebSocket version inahitaji async."""
        if not _REQ: return None
        info = cfg.get_symbol_info(symbol) if _CFG else {}
        ws_sym = info.get("deriv_ws_symbol", "") if info else ""
        if not ws_sym: return None
        # Tumia yfinance kwa Deriv forex symbols pia
        return self._fetch_yfinance(symbol, broker)

    def _fetch_alphavantage(self, symbol: str, broker: str) -> Optional[LivePrice]:
        if not _REQ: return None
        if not self._throttle("alpha_vantage", 12.0): return None
        info = cfg.get_symbol_info(symbol) if _CFG else {}
        if not info: return None
        api_key = cfg.API_KEYS.ALPHA_VANTAGE if _CFG else ""
        if not api_key or api_key.startswith("YOUR_"): return None
        base = info.get("base_currency", ""); quote = info.get("quote_currency", "USD")
        if not base: return None
        try:
            s = self._make_session()
            if not s: return None
            r = s.get(
                "https://www.alphavantage.co/query",
                params={"function": "CURRENCY_EXCHANGE_RATE",
                        "from_currency": base, "to_currency": quote,
                        "apikey": api_key},
                timeout=10,
            )
            if r.status_code != 200: return None
            d = r.json().get("Realtime Currency Exchange Rate", {})
            if not d: return None
            mid  = float(d.get("5. Exchange Rate", 0))
            bid  = float(d.get("8. Bid Price", mid * 0.9999))
            ask  = float(d.get("9. Ask Price", mid * 1.0001))
            return LivePrice(
                symbol=symbol, bid=bid, ask=ask, mid=(bid+ask)/2,
                spread_raw=ask-bid,
                spread_pips=PIP.spread_pips(symbol, bid, ask),
                change_pct=0.0, change_pips=0.0,
                volume=0.0, high_24h=ask*1.005, low_24h=bid*0.995, open_24h=mid,
                timestamp=datetime.now(timezone.utc),
                source="alpha_vantage", broker=broker, is_valid=True,
            )
        except Exception as e:
            logger.debug(f"AlphaVantage {symbol}: {e}")
            return None

    def fetch_ohlcv(self, symbol: str, timeframe: str = "H1", bars: int = 300) -> Optional[pd.DataFrame]:
        """Pata OHLCV data kwa timeframe fulani."""
        cache_key = f"{symbol}_{timeframe}_{bars}"
        ttl = {"M1": 60, "M5": 300, "M15": 900, "M30": 1800,
               "H1": 3600, "H4": 14400, "D1": 86400}.get(timeframe, 3600)
        cached = CACHE.get("ohlcv", cache_key, min(ttl, 300))
        if cached is not None: return cached

        df = self._get_ohlcv_yf(symbol, timeframe, bars)
        if df is not None and len(df) >= MIN_BARS:
            CACHE.set("ohlcv", cache_key, df, min(ttl * 0.5, 120))
        return df

    def _get_ohlcv_yf(self, symbol: str, tf: str, bars: int) -> Optional[pd.DataFrame]:
        if not _YF: return None
        info   = cfg.get_symbol_info(symbol) if _CFG else {}
        ticker = info.get("yfinance_ticker", "") if info else ""
        if not ticker: return None
        yf_map = {"M1": "1m","M5": "5m","M15": "15m","M30": "30m",
                  "H1": "1h","H4": "4h","D1": "1d","W1": "1wk"}
        interval = yf_map.get(tf, "1h")
        period_map = {"1m": "7d","5m": "60d","15m": "60d","30m": "60d",
                      "1h": "730d","4h": "730d","1d": "5y","1wk": "10y"}
        period = period_map.get(interval, "730d")
        try:
            t    = yf.Ticker(ticker)
            hist = t.history(period=period, interval=interval)
            if hist.empty: return None
            hist.index = pd.to_datetime(hist.index, utc=True)
            df = hist[["Open","High","Low","Close","Volume"]].copy()
            df.columns = ["open","high","low","close","volume"]
            df = df.dropna().tail(bars)
            return df if len(df) >= MIN_BARS else None
        except Exception as e:
            logger.debug(f"OHLCV yfinance {symbol} {tf}: {e}")
            return None

PRICE_FETCHER = LivePriceFetcher()

# ==============================================================================
# SEHEMU 9: TECHNICAL ANALYSIS ENGINE
# ==============================================================================

class TechnicalEngine:
    """
    Inafanya uchambuzi kamili wa kiufundi kwa timeframe moja.
    Inakusanya TechnicalSnapshot na data zote.
    """

    def analyze(self, symbol: str, timeframe: str, bars: int = 300) -> Optional[TechnicalSnapshot]:
        """Fanya uchambuzi kamili kwa symbol na timeframe."""
        cache_key = f"{symbol}_{timeframe}"
        ttl = {"M5": 60, "M15": 120, "H1": 300, "H4": 600, "D1": 1800}.get(timeframe, 300)
        cached = CACHE.get("tech", cache_key, ttl)
        if cached: return cached

        df = PRICE_FETCHER.fetch_ohlcv(symbol, timeframe, bars)
        if df is None or len(df) < MIN_BARS:
            logger.debug(f"Haitoshi data kwa {symbol} {timeframe}")
            return None

        snap = self._compute(df, symbol, timeframe)
        if snap:
            CACHE.set("tech", cache_key, snap, ttl)
        return snap

    def _compute(self, df: pd.DataFrame, symbol: str, tf: str) -> TechnicalSnapshot:
        c = df["close"]; n = len(c) - 1
        snap = TechnicalSnapshot(
            symbol=symbol, timeframe=tf,
            timestamp=datetime.now(timezone.utc),
            price=float(c.iloc[-1]),
        )

        # RSI
        rsi_s   = TechCalc.rsi(c, RSI_P)
        rsi_v   = float(rsi_s.iloc[-1]) if not rsi_s.empty else 50.0
        snap.rsi = round(rsi_v, 1)
        if rsi_v >= 70:     snap.rsi_signal = "OVERBOUGHT"
        elif rsi_v <= 30:   snap.rsi_signal = "OVERSOLD"
        elif rsi_v > 55:    snap.rsi_signal = "BULLISH"
        elif rsi_v < 45:    snap.rsi_signal = "BEARISH"
        else:               snap.rsi_signal = "NEUTRAL"
        snap.rsi_divergence = TechCalc.rsi_divergence(c, rsi_s)

        # MACD
        ml, ms, mh = TechCalc.macd(c)
        snap.macd_line   = round(float(ml.iloc[-1]), 6)
        snap.macd_signal = round(float(ms.iloc[-1]), 6)
        snap.macd_hist   = round(float(mh.iloc[-1]), 6)
        snap.macd_bias   = "BULLISH" if snap.macd_line > snap.macd_signal else "BEARISH"
        if len(ml) >= 2:
            prev_bias = "BULLISH" if float(ml.iloc[-2]) > float(ms.iloc[-2]) else "BEARISH"
            if snap.macd_bias != prev_bias:
                snap.macd_cross = "BULL_CROSS" if snap.macd_bias == "BULLISH" else "BEAR_CROSS"

        # ADX
        adx_s, pdi_s, mdi_s = TechCalc.adx_series(df, ADX_P)
        snap.adx       = round(float(adx_s.iloc[-1]), 1)
        snap.plus_di   = round(float(pdi_s.iloc[-1]), 1)
        snap.minus_di  = round(float(mdi_s.iloc[-1]), 1)
        if snap.adx >= 40:       snap.adx_regime = "EXTREME"
        elif snap.adx >= 25:     snap.adx_regime = "STRONG"
        elif snap.adx >= 15:     snap.adx_regime = "MODERATE"
        else:                    snap.adx_regime = "WEAK"
        snap.is_trending = snap.adx >= 20

        # ATR
        atr_s      = TechCalc.atr_series(df, ATR_P)
        snap.atr   = round(float(atr_s.iloc[-1]), 6)
        snap.atr_pips = round(PIP.price_to_pips(symbol, snap.atr), 1)
        if snap.price > 0:
            snap.atr_pct = round(snap.atr / snap.price * 100, 4)

        # EMA Stack
        snap.ema20  = round(float(TechCalc.ema(c, EMA20).iloc[-1]), 6)
        snap.ema50  = round(float(TechCalc.ema(c, EMA50).iloc[-1]), 6)
        snap.ema100 = round(float(TechCalc.ema(c, EMA100).iloc[-1]), 6)
        snap.ema200 = round(float(TechCalc.ema(c, EMA200).iloc[-1]), 6)
        p = snap.price
        if p > snap.ema20 > snap.ema50 > snap.ema100:
            snap.ema_alignment = "STRONG_BULLISH"
        elif p > snap.ema20 > snap.ema50:
            snap.ema_alignment = "BULLISH"
        elif p < snap.ema20 < snap.ema50 < snap.ema100:
            snap.ema_alignment = "STRONG_BEARISH"
        elif p < snap.ema20 < snap.ema50:
            snap.ema_alignment = "BEARISH"
        else:
            snap.ema_alignment = "MIXED"
        if snap.ema20 > 0:
            snap.price_vs_ema20 = round((p - snap.ema20) / snap.ema20 * 100, 3)

        # Bollinger Bands
        bb_u, bb_m, bb_l = TechCalc.bollinger(c)
        snap.bb_upper   = round(float(bb_u.iloc[-1]), 6)
        snap.bb_lower   = round(float(bb_l.iloc[-1]), 6)
        snap.bb_mid     = round(float(bb_m.iloc[-1]), 6)
        bb_range = snap.bb_upper - snap.bb_lower
        if bb_range > 0:
            snap.bb_width    = round(bb_range / snap.bb_mid * 100, 3)
            snap.bb_position = round((p - snap.bb_lower) / bb_range, 3)
        bb_w_avg = float((bb_u - bb_l).rolling(20).mean().iloc[-1] / (bb_m.rolling(20).mean().iloc[-1] + EPS))
        snap.bb_squeeze = (snap.bb_width / 100) < bb_w_avg * 0.70 if bb_w_avg > 0 else False

        # Stochastic
        sk, sd = TechCalc.stoch(df)
        snap.stoch_k = round(float(sk.iloc[-1]), 1)
        snap.stoch_d = round(float(sd.iloc[-1]), 1)
        if snap.stoch_k >= 80: snap.stoch_signal = "OVERBOUGHT"
        elif snap.stoch_k <= 20: snap.stoch_signal = "OVERSOLD"
        elif snap.stoch_k > snap.stoch_d: snap.stoch_signal = "BULLISH"
        else: snap.stoch_signal = "BEARISH"

        # VWAP
        vwap_s      = TechCalc.vwap(df)
        snap.vwap   = round(float(vwap_s.iloc[-1]), 6)
        if snap.vwap > 0:
            snap.price_vs_vwap = round((p - snap.vwap) / snap.vwap * 100, 3)

        # High/Low/Swings
        snap.day_high  = round(float(df["high"].iloc[-1]), 6)
        snap.day_low   = round(float(df["low"].iloc[-1]),  6)
        if len(df) >= 10:
            snap.swing_high = round(float(df["high"].iloc[-20:].max()), 6)
            snap.swing_low  = round(float(df["low"].iloc[-20:].min()),  6)
        if len(df) >= 2:
            snap.prev_high = round(float(df["high"].iloc[-2]), 6)
            snap.prev_low  = round(float(df["low"].iloc[-2]),  6)

        # Volume
        if "volume" in df.columns:
            avg_vol = float(df["volume"].rolling(20).mean().iloc[-1])
            cur_vol = float(df["volume"].iloc[-1])
            if avg_vol > 0:
                snap.volume_ratio = round(cur_vol / avg_vol, 2)
                snap.vol_spike    = snap.volume_ratio >= 2.0

        # Candle Patterns
        pats = TechCalc.candle_patterns(df)
        snap.engulfing    = pats.get("engulfing")
        snap.pin_bar      = pats.get("pin_bar")
        snap.doji         = pats.get("doji", False)
        snap.marubozu     = pats.get("marubozu")
        snap.hammer       = pats.get("hammer", False)
        snap.shooting_star = pats.get("shooting_star", False)
        snap.inside_bar   = pats.get("inside_bar", False)
        snap.morning_star = pats.get("morning_star", False)
        snap.evening_star = pats.get("evening_star", False)

        # ICT: Order Blocks
        snap.order_blocks_bull, snap.order_blocks_bear = TechCalc.find_order_blocks(df)

        # ICT: FVG
        snap.fvgs_bull, snap.fvgs_bear = TechCalc.find_fvg(df, symbol)

        # ICT: BOS / MSS
        struct = TechCalc.detect_bos_mss(df)
        snap.bos_detected   = struct["bos"]
        snap.mss_detected   = struct["mss"]
        snap.bos_direction  = struct["direction"]
        snap.liquidity_sweep = struct.get("sweep", False)
        snap.sweep_direction = struct.get("sweep_dir", "NONE")

        # Volume Profile
        vp = TechCalc.volume_profile(df)
        snap.poc = vp.get("poc"); snap.vah = vp.get("vah"); snap.val = vp.get("val")

        # Fibonacci
        if snap.swing_high > 0 and snap.swing_low > 0:
            fib = TechCalc.fibonacci_levels(snap.swing_high, snap.swing_low)
            snap.fib_levels = fib
            ote_s = fib.get("ote_start", 0); ote_e = fib.get("ote_end", 0)
            if ote_s > 0 and ote_e > 0:
                snap.ote_zone = (min(ote_s, ote_e), max(ote_s, ote_e))

        # Market Regime
        snap.market_regime, snap.regime_confidence = TechCalc.detect_regime(df, symbol)
        snap.trend_strength = round(snap.adx / 50, 2)

        # Premium / Discount
        if snap.swing_high > 0 and snap.swing_low > 0:
            mid_r = (snap.swing_high + snap.swing_low) / 2
            if p > mid_r * 1.001: snap.premium_discount = "premium"
            elif p < mid_r * 0.999: snap.premium_discount = "discount"
            else: snap.premium_discount = "equilibrium"

        # Institutional Flow
        snap.inst_flow = round(TechCalc.institutional_flow(df), 3)

        # Liquidity
        snap.liquidity_score = round(min(snap.volume_ratio * 0.3 + (snap.adx / 60) * 0.3 + 0.4, 1.0), 2)
        snap.liquidity_above = round(snap.swing_high * 1.001, 6) if snap.swing_high > 0 else None
        snap.liquidity_below = round(snap.swing_low  * 0.999, 6) if snap.swing_low  > 0 else None

        # Session & Kill Zone
        sess = SESSION_ANALYZER.current_session()
        snap.session = sess.value
        kz, kz_name, _ = SESSION_ANALYZER.is_kill_zone()
        snap.kill_zone = kz; snap.kill_zone_name = kz_name

        # Overall Scores
        snap.bull_score, snap.bear_score = self._compute_scores(snap)
        if snap.bull_score >= 55:
            snap.signal = SignalDirection.BUY
            snap.signal_confidence = round(snap.bull_score / 100, 2)
        elif snap.bear_score >= 55:
            snap.signal = SignalDirection.SELL
            snap.signal_confidence = round(snap.bear_score / 100, 2)
        else:
            snap.signal = SignalDirection.NEUTRAL
            snap.signal_confidence = 0.0

        return snap

    def _compute_scores(self, s: TechnicalSnapshot) -> Tuple[float, float]:
        """Hesabu bull/bear scores (0-100) kutoka kwa indicators zote."""
        bull = 0.0; bear = 0.0

        # RSI
        if s.rsi <= 30:    bull += 12
        elif s.rsi >= 70:  bear += 12
        elif s.rsi < 45:   bear += 5
        elif s.rsi > 55:   bull += 5
        if s.rsi_divergence == "BULLISH": bull += 8
        elif s.rsi_divergence == "BEARISH": bear += 8

        # MACD
        if s.macd_bias == "BULLISH":  bull += 8
        elif s.macd_bias == "BEARISH": bear += 8
        if s.macd_cross == "BULL_CROSS": bull += 10
        elif s.macd_cross == "BEAR_CROSS": bear += 10
        if s.macd_hist > 0: bull += 4
        elif s.macd_hist < 0: bear += 4

        # EMA
        if s.ema_alignment == "STRONG_BULLISH": bull += 12
        elif s.ema_alignment == "BULLISH":      bull += 7
        elif s.ema_alignment == "STRONG_BEARISH": bear += 12
        elif s.ema_alignment == "BEARISH":      bear += 7

        # ADX direction
        if s.adx >= 20:
            if s.plus_di > s.minus_di: bull += 8
            else: bear += 8

        # Bollinger
        if s.bb_position < 0.10: bull += 8
        elif s.bb_position > 0.90: bear += 8
        elif s.bb_position < 0.25: bull += 4
        elif s.bb_position > 0.75: bear += 4

        # Stochastic
        if s.stoch_signal == "OVERSOLD": bull += 6
        elif s.stoch_signal == "OVERBOUGHT": bear += 6
        elif s.stoch_signal == "BULLISH": bull += 3
        elif s.stoch_signal == "BEARISH": bear += 3

        # VWAP
        if s.price_vs_vwap > 0: bull += 3
        elif s.price_vs_vwap < 0: bear += 3

        # Candle patterns
        if s.engulfing == "BULLISH": bull += 8
        elif s.engulfing == "BEARISH": bear += 8
        if s.pin_bar == "BULLISH": bull += 6
        elif s.pin_bar == "BEARISH": bear += 6
        if s.hammer: bull += 5
        if s.shooting_star: bear += 5
        if s.morning_star: bull += 7
        if s.evening_star: bear += 7

        # ICT
        if len(s.order_blocks_bull) > 0: bull += 5
        if len(s.order_blocks_bear) > 0: bear += 5
        if len(s.fvgs_bull) > 0: bull += 4
        if len(s.fvgs_bear) > 0: bear += 4
        if s.bos_direction == "UP": bull += 8
        elif s.bos_direction == "DOWN": bear += 8
        if s.mss_detected:
            if s.bos_direction == "UP": bull += 6
            elif s.bos_direction == "DOWN": bear += 6

        # Liquidity sweep (reversal signal)
        if s.sweep_direction == "UP_SWEEP": bear += 6
        elif s.sweep_direction == "DOWN_SWEEP": bull += 6

        # Premium/Discount
        if s.premium_discount == "discount": bull += 5
        elif s.premium_discount == "premium": bear += 5

        # Institutional flow
        if s.inst_flow > 0.3: bull += 6
        elif s.inst_flow < -0.3: bear += 6

        # Volume
        if s.vol_spike:
            bull += 3 if s.signal == SignalDirection.BUY else 0
            bear += 3 if s.signal == SignalDirection.SELL else 0

        # Kill zone boost
        if s.kill_zone:
            bull *= 1.08; bear *= 1.08

        return round(min(bull, 100), 1), round(min(bear, 100), 1)

TECH_ENGINE = TechnicalEngine()

# ==============================================================================
# SEHEMU 10: SPREAD ANALYZER
# ==============================================================================

class SpreadAnalyzer:
    """Inachambua spread ya sasa na history yake kwa kila symbol na broker."""

    def analyze(self, symbol: str, broker: str, live: Optional[LivePrice] = None) -> SpreadAnalysis:
        info    = cfg.get_symbol_info(symbol) if _CFG else {}
        typical = float(info.get("spread_typical_pips", 1.5)) if info else 1.5
        max_s   = float(info.get("spread_max_pips", 5.0))     if info else 5.0
        sess    = SESSION_ANALYZER.current_session().value

        if live and live.is_valid:
            current = live.spread_pips
        else:
            # Estimate kutoka kwa typical na session
            mult = {"OVERLAP": 0.8, "LONDON": 0.9, "NEW_YORK": 1.0,
                    "ASIA": 1.3, "OFF_PEAK": 1.8}.get(sess, 1.0)
            current = round(typical * mult, 2)

        ratio       = current / (typical + EPS)
        is_high     = ratio > 1.8
        is_ok       = current <= max_s * 1.2

        if ratio <= 1.2:   regime = "NORMAL"
        elif ratio <= 1.8: regime = "ELEVATED"
        elif ratio <= 3.0: regime = "HIGH"
        else:              regime = "EXTREME"

        rec = "TRADE"
        if regime == "EXTREME": rec = "AVOID"
        elif regime == "HIGH":  rec = "WAIT"
        elif is_high:           rec = "CAUTION"

        return SpreadAnalysis(
            symbol=symbol, broker=broker,
            current_pips=round(current, 2), typical_pips=typical,
            max_pips=max_s, spread_ratio=round(ratio, 2),
            is_acceptable=is_ok, is_high=is_high, regime=regime,
            session=sess, timestamp=datetime.now(timezone.utc),
            recommendation=rec, history_avg=typical,
        )

SPREAD_ANALYZER = SpreadAnalyzer()

# ==============================================================================
# SEHEMU 11: VOLATILITY SNAPSHOT BUILDER
# ==============================================================================

class VolatilityBuilder:
    """Inaunda VolatilitySnapshot kwa symbol moja toka data za OHLCV."""

    def build(self, symbol: str, broker: str, df_h1: Optional[pd.DataFrame] = None) -> Optional[VolatilitySnapshot]:
        if df_h1 is None:
            df_h1 = PRICE_FETCHER.fetch_ohlcv(symbol, "H1", 300)
        if df_h1 is None or len(df_h1) < 30: return None

        c = df_h1["close"]
        atr_s   = TechCalc.atr_series(df_h1, ATR_P)
        atr_v   = float(atr_s.iloc[-1])
        atr_pips = PIP.price_to_pips(symbol, atr_v)
        price   = float(c.iloc[-1])
        atr_pct = (atr_v / price * 100) if price > 0 else 0.0

        hv_1h  = TechCalc.hist_vol(c, min(20, len(c)-2))
        hv_24h = TechCalc.hist_vol(c.tail(96), min(20, len(c)-2))
        hv_7d  = TechCalc.hist_vol(c.tail(168), 20)

        regime, conf = VOL_ANALYZER.classify(symbol, hv_24h)

        # Percentile (kama gani volatility ya sasa iko relative kwa mwezi)
        if len(c) >= 48:
            recent_vols = [float(atr_s.iloc[i]) for i in range(max(0, len(atr_s)-48*30), len(atr_s))]
            if recent_vols:
                pos_below = sum(1 for v in recent_vols if v <= atr_v)
                pct = round(pos_below / len(recent_vols) * 100, 1)
            else:
                pct = 50.0
        else:
            pct = 50.0

        # Expanding / Contracting
        if len(atr_s) >= 10:
            recent_atr = atr_s.iloc[-5:].mean(); prev_atr = atr_s.iloc[-10:-5].mean()
            is_exp = float(recent_atr) > float(prev_atr) * 1.05
            is_con = float(recent_atr) < float(prev_atr) * 0.95
        else:
            is_exp = is_con = False

        # BB Squeeze
        bb_u, bb_m, bb_l = TechCalc.bollinger(c)
        bb_w     = (bb_u.iloc[-1] - bb_l.iloc[-1]) / (bb_m.iloc[-1] + EPS)
        bb_w_avg = ((bb_u - bb_l) / (bb_m + EPS)).rolling(20).mean().iloc[-1]
        squeeze  = float(bb_w) < float(bb_w_avg) * 0.70

        # Spike
        if len(atr_s) >= 5:
            atr_ma = atr_s.iloc[-5:].mean()
            spike = atr_v > float(atr_ma) * 2.0
        else:
            spike = False

        act, act_desc = VOL_ANALYZER.get_activity_level(symbol, atr_pct / 100, 1.0)
        rec           = VOL_ANALYZER.get_recommendation(regime, TradingMode.INTRADAY)
        sess          = SESSION_ANALYZER.current_session().value

        return VolatilitySnapshot(
            symbol=symbol, broker=broker, regime=regime,
            regime_confidence=round(conf, 2),
            atr_value=round(atr_v, 6), atr_pips=round(atr_pips, 1),
            atr_pct=round(atr_pct, 4),
            hist_vol_1h=round(hv_1h, 2), hist_vol_24h=round(hv_24h, 2),
            hist_vol_7d=round(hv_7d, 2), vol_percentile_30d=pct,
            is_expanding=is_exp, is_contracting=is_con,
            bb_squeeze=squeeze, spike_detected=spike,
            activity_level=act,
            activity_desc_sw=VOL_ANALYZER.describe_sw(regime, symbol),
            timestamp=datetime.now(timezone.utc), session=sess,
            recommendation=rec,
        )

VOL_BUILDER = VolatilityBuilder()

# ==============================================================================
# SEHEMU 12: AI TRADING MODE SCANNER
# ==============================================================================

class TradingModeScanner:
    """
    AI scanner inayochagua trading mode bora kwa kila symbol.

    Inafanya uchambuzi wa:
      - Volatility regime
      - Market structure (trending/ranging)
      - Session na kill zone
      - ATR size (SL/TP feasibility)
      - Multi-timeframe alignment
      - Signal confidence

    Inachagua moja ya: SCALPING, INTRADAY, SWING, LONG, NO_TRADE
    Inatoa: signal direction, order type, entry/SL/TP, lot sizes
    """

    def scan(
        self,
        symbol      : str,
        broker      : str,
        balance     : float = 1000.0,
        live_price  : Optional[LivePrice] = None,
        tech_m15    : Optional[TechnicalSnapshot] = None,
        tech_h1     : Optional[TechnicalSnapshot] = None,
        tech_h4     : Optional[TechnicalSnapshot] = None,
        vol_snap    : Optional[VolatilitySnapshot] = None,
        spread_snap : Optional[SpreadAnalysis] = None,
    ) -> TradingModeAnalysis:
        """Fanya AI scan kamili ya trading mode."""

        ts      = datetime.now(timezone.utc)
        sess    = SESSION_ANALYZER.current_session()
        kz, kz_name, kz_score = SESSION_ANALYZER.is_kill_zone()

        # --- Hesabu mode scores ---
        scores: Dict[str, float] = {
            "SCALPING": 0.0, "INTRADAY": 0.0, "SWING": 0.0, "LONG": 0.0
        }
        reasons: List[str] = []
        alerts : List[str] = []

        # ── Volatility contribution ────────────────────────────────────────────
        v_regime = vol_snap.regime if vol_snap else VolatilityRegime.NORMAL
        if v_regime == VolatilityRegime.NONE:
            scores["SCALPING"] -= 20; reasons.append("Volatility hakuna — NO TRADE")
        elif v_regime == VolatilityRegime.VERY_LOW:
            scores["SCALPING"] -= 10; scores["INTRADAY"] -= 5
            reasons.append("Volatility kidogo sana — mode za haraka hazifanyi kazi")
        elif v_regime == VolatilityRegime.NORMAL:
            scores["SCALPING"] += 10; scores["INTRADAY"] += 15
            reasons.append("Volatility ya kawaida — INTRADAY inafanya kazi vizuri")
        elif v_regime == VolatilityRegime.ELEVATED:
            scores["SCALPING"] += 5; scores["INTRADAY"] += 20; scores["SWING"] += 10
            reasons.append("Volatility juu kidogo — INTRADAY na SWING vyema")
        elif v_regime == VolatilityRegime.HIGH:
            scores["INTRADAY"] += 10; scores["SWING"] += 20; scores["SCALPING"] -= 10
            reasons.append("Volatility kubwa — SWING inafaa zaidi")
        elif v_regime in (VolatilityRegime.VERY_HIGH, VolatilityRegime.EXTREME):
            scores["SWING"] += 10; scores["LONG"] += 15; scores["SCALPING"] -= 20
            alerts.append("Volatility kubwa kabisa — lot ndogo sana, SL pana")
            reasons.append("Volatility kubwa sana — SWING/LONG tu na lot ndogo")

        # ── Market structure contribution ─────────────────────────────────────
        tech_ref  = tech_h1 or tech_h4 or tech_m15
        if tech_ref:
            regime = tech_ref.market_regime
            adx_v  = tech_ref.adx

            if regime in (MarketRegime.TRENDING_BULL_STRONG, MarketRegime.TRENDING_BEAR_STRONG):
                scores["INTRADAY"] += 15; scores["SWING"] += 20; scores["LONG"] += 10
                reasons.append(f"Mwelekeo wenye nguvu ({regime.value}) — SWING/INTRADAY")
            elif regime in (MarketRegime.TRENDING_BULL_WEAK, MarketRegime.TRENDING_BEAR_WEAK):
                scores["INTRADAY"] += 10; scores["SWING"] += 10
                reasons.append("Mwelekeo dhaifu — INTRADAY")
            elif regime == MarketRegime.RANGING_TIGHT:
                scores["SCALPING"] += 20; scores["INTRADAY"] -= 5
                reasons.append("Rangi ndogo (Tight Range) — SCALPING inafanya kazi")
            elif regime == MarketRegime.RANGING_WIDE:
                scores["SCALPING"] += 10; scores["INTRADAY"] += 10
                reasons.append("Rangi kubwa — SCALPING au INTRADAY")
            elif regime == MarketRegime.BREAKOUT_IMMINENT:
                scores["SCALPING"] -= 10; scores["SWING"] += 15
                reasons.append("Karibu kuvunja (Breakout) — subiri na SWING")
            elif regime == MarketRegime.VOLATILE_CHOPPY:
                scores["SCALPING"] -= 15; scores["INTRADAY"] -= 10
                alerts.append("Soko la msukosuko (Choppy) — uangalifu mkubwa")
                reasons.append("Soko msukosuko — epuka au SWING na ongeza SL")

        # ── Session contribution ───────────────────────────────────────────────
        if sess == TradingSession.OVERLAP:
            scores["SCALPING"] += 15; scores["INTRADAY"] += 10
            reasons.append("OVERLAP session — wakati bora wa scalping")
        elif sess in (TradingSession.LONDON, TradingSession.NEW_YORK):
            scores["INTRADAY"] += 10; scores["SCALPING"] += 5
            reasons.append(f"{sess.value} session — shughuli nzuri")
        elif sess == TradingSession.ASIA:
            scores["SCALPING"] += 5; scores["INTRADAY"] -= 5
            reasons.append("ASIA session — shughuli ndogo (isipokuwa JPY)")
        elif sess == TradingSession.OFF_PEAK:
            scores["SCALPING"] -= 15; scores["INTRADAY"] -= 10
            alerts.append("OFF_PEAK session — hatari ya spread juu")
            reasons.append("OFF_PEAK — epuka scalping, synthetic tu")

        # Kill zone boost
        if kz:
            scores["SCALPING"] += 10; scores["INTRADAY"] += 8
            reasons.append(f"Kill Zone aktif ({kz_name}) — wakati bora wa kuingia")

        # ── Spread contribution ────────────────────────────────────────────────
        if spread_snap:
            if spread_snap.regime == "EXTREME":
                scores["SCALPING"] -= 25
                alerts.append(f"Spread kubwa kabisa ({spread_snap.current_pips:.1f} pips) — AVOID SCALP")
            elif spread_snap.regime == "HIGH":
                scores["SCALPING"] -= 15
                alerts.append(f"Spread juu ({spread_snap.current_pips:.1f} pips) — CAUTION")
            elif spread_snap.regime == "NORMAL":
                scores["SCALPING"] += 5
                reasons.append(f"Spread ya kawaida ({spread_snap.current_pips:.1f} pips) — sawa")

        # ── Symbol-specific adjustments ────────────────────────────────────────
        info = cfg.get_symbol_info(symbol) if _CFG else {}
        if info:
            if info.get("is_synthetic"):
                scores["SCALPING"] += 15
                reasons.append("Synthetic index — scalping inafanya kazi vizuri 24h")
            if info.get("is_crypto"):
                scores["SWING"] += 10; scores["LONG"] += 10; scores["SCALPING"] -= 5
                reasons.append("Crypto — SWING/LONG inafaa zaidi kuliko scalping")

        # ── ATR-based SL/TP feasibility ────────────────────────────────────────
        atr_pips = vol_snap.atr_pips if vol_snap else 30.0
        if atr_pips < 10:
            scores["SCALPING"] += 10
        elif atr_pips < 50:
            scores["INTRADAY"] += 10
        elif atr_pips < 150:
            scores["SWING"] += 15; scores["INTRADAY"] += 5
        else:
            scores["SWING"] += 10; scores["LONG"] += 15

        # ── Find best mode ─────────────────────────────────────────────────────
        best_mode_str = max(scores, key=lambda k: scores[k])
        best_score    = scores[best_mode_str]
        mode_confidence = round(min(max(best_score / 40, 0.0), 1.0), 2)

        if best_score < 5 or v_regime == VolatilityRegime.NONE:
            mode = TradingMode.NO_TRADE
            mode_confidence = 0.0
            reasons.append("Score ndogo sana — bora kutofungua biashara sasa")
        else:
            mode = TradingMode[best_mode_str]

        # ── Signal direction ────────────────────────────────────────────────────
        bull_s = bear_s = 0.0
        for snap in [tech_m15, tech_h1, tech_h4]:
            if snap:
                bull_s += snap.bull_score
                bear_s += snap.bear_score
        n_snaps = sum(1 for s in [tech_m15, tech_h1, tech_h4] if s)
        if n_snaps > 0:
            bull_s /= n_snaps; bear_s /= n_snaps

        if bull_s >= 50 and bull_s > bear_s * 1.1:
            sig = SignalDirection.BUY
            sig_conf = round(min(bull_s / 100, 1.0), 2)
        elif bear_s >= 50 and bear_s > bull_s * 1.1:
            sig = SignalDirection.SELL
            sig_conf = round(min(bear_s / 100, 1.0), 2)
        else:
            sig = SignalDirection.NEUTRAL
            sig_conf = 0.0

        # ── Entry, SL, TP ───────────────────────────────────────────────────────
        entry = live_price.mid if (live_price and live_price.is_valid) else 0.0
        sl_pips = tp_pips = 0.0

        if entry > 0 and mode != TradingMode.NO_TRADE:
            sl_pips, tp_pips = self._compute_sl_tp_pips(
                symbol, mode, atr_pips, vol_snap
            )

        sl_p = tp_p = 0.0
        if entry > 0 and sl_pips > 0:
            direction = sig.value if sig != SignalDirection.NEUTRAL else "BUY"
            sl_p = PIP.sl_price(symbol, entry, sl_pips, direction)
            tp_p = PIP.tp_price(symbol, entry, tp_pips, direction)

        rr  = PIP.rr_ratio(symbol, entry, sl_p, tp_p) if entry > 0 else 0.0

        # ── Order Type ──────────────────────────────────────────────────────────
        order_type = self._determine_order_type(
            sig, entry, tech_ref, symbol, mode
        )

        # ── Lot sizing ──────────────────────────────────────────────────────────
        v_regime_str = v_regime.value
        sl_for_lot   = sl_pips if sl_pips > 0 else atr_pips * 1.5
        consecutive_losses = 0

        def lot_for_bal(bal):
            if not _CFG: return PIP.lot_for_risk(symbol, bal, 0.01, sl_for_lot)
            return cfg.compute_lot_size_ai(
                bal, 0, symbol, sl_for_lot, sig_conf,
                v_regime_str, sess.value,
                consecutive_losses, 0, 0.0, mode.value
            )

        lot_100   = lot_for_bal(100)
        lot_500   = lot_for_bal(500)
        lot_1000  = lot_for_bal(1000)
        lot_5000  = lot_for_bal(5000)
        lot_10000 = lot_for_bal(10000)

        # ── Summary ─────────────────────────────────────────────────────────────
        summary_sw = self._build_summary_sw(
            symbol, broker, mode, sig, sig_conf, entry, sl_p, tp_p,
            sl_pips, tp_pips, rr, lot_1000, sess, kz, kz_name,
            v_regime, spread_snap
        )

        return TradingModeAnalysis(
            symbol=symbol, broker=broker, timestamp=ts,
            recommended_mode=mode, mode_confidence=mode_confidence,
            mode_reasoning=reasons,
            signal=sig, signal_confidence=sig_conf,
            order_type=order_type,
            entry_price=round(entry, PIP.digits(symbol)),
            sl_price=sl_p, tp_price=tp_p,
            sl_pips=round(sl_pips, 1), tp_pips=round(tp_pips, 1),
            rr_ratio=rr,
            lot_100=lot_100, lot_500=lot_500, lot_1000=lot_1000,
            lot_5000=lot_5000, lot_10000=lot_10000,
            session=sess.value, kill_zone=kz, kill_zone_name=kz_name,
            optimal_window=(kz or sess == TradingSession.OVERLAP),
            summary_sw=summary_sw, alerts=alerts,
            mode_scores=scores,
        )

    def _compute_sl_tp_pips(
        self,
        symbol  : str,
        mode    : TradingMode,
        atr_pips: float,
        vol_snap: Optional[VolatilitySnapshot],
    ) -> Tuple[float, float]:
        """Hesabu SL na TP pips kulingana na mode na ATR."""
        if mode == TradingMode.SCALPING:
            sl = max(atr_pips * 0.8, 8.0)
            tp = sl * 1.5
        elif mode == TradingMode.INTRADAY:
            sl = max(atr_pips * 1.2, 20.0)
            tp = sl * 2.0
        elif mode == TradingMode.SWING:
            sl = max(atr_pips * 2.0, 80.0)
            tp = sl * 2.5
        elif mode == TradingMode.LONG:
            sl = max(atr_pips * 3.0, 200.0)
            tp = sl * 3.0
        else:
            sl = atr_pips * 1.5
            tp = sl * 2.0

        # Cap kwa kikomo cha symbol
        info = cfg.get_symbol_info(symbol) if _CFG else {}
        if info:
            max_sl = float(info.get("default_sl_pips", 300)) * 3
            sl = min(sl, max_sl)
            tp = sl * (3.0 if mode == TradingMode.LONG else 2.0)

        return round(sl, 1), round(tp, 1)

    def _determine_order_type(
        self,
        sig         : SignalDirection,
        entry       : float,
        tech        : Optional[TechnicalSnapshot],
        symbol      : str,
        mode        : TradingMode,
    ) -> OrderType:
        """Chagua order type bora."""
        if sig == SignalDirection.NEUTRAL or mode == TradingMode.NO_TRADE:
            return OrderType.NONE

        direction = sig.value  # BUY or SELL

        if tech is None or entry <= 0:
            return OrderType[f"{direction}_MARKET"]

        # Tumia LIMIT kwa OB/FVG retracement
        if direction == "BUY":
            if len(tech.order_blocks_bull) > 0:
                ob = tech.order_blocks_bull[-1]
                ob_mid = ob.get("mid", 0)
                if ob_mid > 0 and entry > ob_mid * 1.002:
                    return OrderType.BUY_LIMIT  # Subiri pullback kwa OB
            if tech.bos_direction == "UP" and mode in (TradingMode.SWING, TradingMode.LONG):
                return OrderType.BUY_STOP  # Breakout confirmation
            if mode == TradingMode.SCALPING:
                return OrderType.BUY_MARKET
            return OrderType.BUY_LIMIT  # Default: subiri bei nzuri

        else:  # SELL
            if len(tech.order_blocks_bear) > 0:
                ob = tech.order_blocks_bear[-1]
                ob_mid = ob.get("mid", 0)
                if ob_mid > 0 and entry < ob_mid * 0.998:
                    return OrderType.SELL_LIMIT  # Subiri pullback kwa OB
            if tech.bos_direction == "DOWN" and mode in (TradingMode.SWING, TradingMode.LONG):
                return OrderType.SELL_STOP  # Breakdown confirmation
            if mode == TradingMode.SCALPING:
                return OrderType.SELL_MARKET
            return OrderType.SELL_LIMIT

    def _build_summary_sw(
        self, symbol, broker, mode, sig, sig_conf,
        entry, sl, tp, sl_pips, tp_pips, rr,
        lot, sess, kz, kz_name, v_regime, spread_snap
    ) -> str:
        """Tengeneza muhtasari wa Swahili wa uchambuzi."""
        lines = [
            f"{'='*60}",
            f"  NANOBOT AI — UCHAMBUZI: {symbol} ({broker})",
            f"  Wakati: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M')} UTC",
            f"{'='*60}",
        ]
        if entry > 0:
            lines.append(f"  Bei ya Sasa   : {PIP.fmt(symbol, entry)}")
        lines.append(f"  Session       : {sess} {'[KILL ZONE: '+kz_name+']' if kz else ''}")
        lines.append(f"  Volatility    : {v_regime.value.upper()}")
        if spread_snap:
            lines.append(f"  Spread        : {spread_snap.current_pips:.2f} pips ({spread_snap.regime})")

        lines.append(f"\n  MODE INAYOPENDEKEZWA: {mode.value}")
        lines.append(f"  Mwelekeo      : {sig.value}")
        lines.append(f"  Confidence    : {sig_conf*100:.1f}%")

        if entry > 0 and sl > 0:
            lines.append(f"\n  Entry         : {PIP.fmt(symbol, entry)}")
            lines.append(f"  Stop Loss     : {PIP.fmt(symbol, sl)} ({sl_pips:.1f} pips)")
            lines.append(f"  Take Profit   : {PIP.fmt(symbol, tp)} ({tp_pips:.1f} pips)")
            lines.append(f"  Risk:Reward   : 1:{rr:.1f}")
            lines.append(f"  Lot ($1000)   : {lot:.3f}")

        # Mode description
        mode_descs = {
            TradingMode.SCALPING : "Scalping — biashara za haraka, pips 5-30",
            TradingMode.INTRADAY : "Intraday — fungua na funga siku moja",
            TradingMode.SWING    : "Swing — soko linaenda vizuri, siku 2-5",
            TradingMode.LONG     : "Long Position — soko limetulia, faida ya muda mrefu",
            TradingMode.NO_TRADE : "Hali mbaya — usiingie biashara sasa",
        }
        lines.append(f"\n  Maelezo       : {mode_descs.get(mode, '')}")
        lines.append(f"{'='*60}")
        return "\n".join(lines)


MODE_SCANNER = TradingModeScanner()

# ==============================================================================
# SEHEMU 13: FULL SYMBOL ANALYZER
# ==============================================================================

class SymbolAnalyzer:
    """
    Inafanya uchambuzi kamili wa symbol moja.
    Inakusanya data zote: bei, spread, volatility, technical, mode.
    """

    def analyze(
        self,
        symbol  : str,
        balance : float = 1000.0,
        broker  : Optional[str] = None,
    ) -> FullSymbolReport:
        """Fanya uchambuzi kamili wa symbol moja."""

        # Gundua broker
        if broker is None and _CFG:
            broker = cfg.SYMBOL_TO_BROKER.get(symbol, "UNKNOWN")
        if broker is None: broker = "UNKNOWN"

        info = cfg.get_symbol_info(symbol) if _CFG else {}
        display = info.get("display_name", symbol) if info else symbol

        errors: List[str] = []
        warnings: List[str] = []
        sources: List[str] = []

        # ── Live Price ─────────────────────────────────────────────────────────
        live = None
        try:
            live = PRICE_FETCHER.fetch(symbol, broker)
            if live: sources.append(live.source)
        except Exception as e:
            errors.append(f"Live price error: {e}")

        # ── Spread ────────────────────────────────────────────────────────────
        spread = None
        try:
            spread = SPREAD_ANALYZER.analyze(symbol, broker, live)
        except Exception as e:
            errors.append(f"Spread error: {e}")

        # ── OHLCV na Technical ────────────────────────────────────────────────
        df_m5 = df_m15 = df_h1 = df_h4 = df_d1 = None
        tfs_to_fetch = [("M5", 500), ("M15", 400), ("H1", 300), ("H4", 250), ("D1", 200)]
        dfs = {}
        for tf, bars in tfs_to_fetch:
            try:
                df = PRICE_FETCHER.fetch_ohlcv(symbol, tf, bars)
                if df is not None: dfs[tf] = df; sources.append(f"ohlcv_{tf}")
            except Exception as e:
                warnings.append(f"OHLCV {tf} error: {e}")
        df_m5  = dfs.get("M5"); df_m15 = dfs.get("M15")
        df_h1  = dfs.get("H1"); df_h4  = dfs.get("H4")
        df_d1  = dfs.get("D1")

        # Technical Snapshots
        tech_m5 = tech_m15 = tech_h1 = tech_h4 = tech_d1 = None
        for tf, df_ref in [("M5", df_m5), ("M15", df_m15), ("H1", df_h1),
                           ("H4", df_h4), ("D1", df_d1)]:
            if df_ref is not None and len(df_ref) >= MIN_BARS:
                try:
                    snap = TECH_ENGINE._compute(df_ref, symbol, tf)
                    if tf == "M5":   tech_m5  = snap
                    elif tf == "M15": tech_m15 = snap
                    elif tf == "H1":  tech_h1  = snap
                    elif tf == "H4":  tech_h4  = snap
                    elif tf == "D1":  tech_d1  = snap
                except Exception as e:
                    warnings.append(f"Tech {tf} error: {e}")

        # ── Volatility ────────────────────────────────────────────────────────
        vol = None
        try:
            vol = VOL_BUILDER.build(symbol, broker, df_h1)
        except Exception as e:
            errors.append(f"Volatility error: {e}")

        # ── Trading Mode Analysis ─────────────────────────────────────────────
        trade_analysis = None
        try:
            trade_analysis = MODE_SCANNER.scan(
                symbol=symbol, broker=broker, balance=balance,
                live_price=live, tech_m15=tech_m15, tech_h1=tech_h1,
                tech_h4=tech_h4, vol_snap=vol, spread_snap=spread,
            )
        except Exception as e:
            errors.append(f"Mode scan error: {e}")

        # ── Quality score ─────────────────────────────────────────────────────
        q = 0.0
        if live:   q += 0.25
        if tech_h1 or tech_h4: q += 0.30
        if tech_m15 or tech_m5: q += 0.20
        if vol:    q += 0.15
        if spread: q += 0.10
        quality = round(min(q, 1.0), 2)

        return FullSymbolReport(
            symbol=symbol, broker=broker, display_name=display,
            live_price=live, spread=spread, volatility=vol,
            tech_m5=tech_m5, tech_m15=tech_m15, tech_h1=tech_h1,
            tech_h4=tech_h4, tech_d1=tech_d1,
            trade_analysis=trade_analysis,
            analysis_time=datetime.now(timezone.utc),
            sources_used=list(set(sources)),
            errors=errors, warnings=warnings,
            quality_score=quality,
        )

SYMBOL_ANALYZER = SymbolAnalyzer()

# ==============================================================================
# SEHEMU 14: MULTI-SYMBOL SCANNER
# ==============================================================================

class MultiSymbolScanner:
    """
    Inascan symbols zote kwa wakati mmoja (threads).
    Inaweza kufanya uchambuzi wa Exness peke yake, Deriv peke yake, au zote.
    """

    def scan_all(
        self,
        balance : float = 1000.0,
        broker  : Optional[str] = None,   # None = zote, "EXNESS" au "DERIV"
        workers : int = 4,
    ) -> Dict[str, FullSymbolReport]:
        """Scan symbols zote kwa wakati mmoja."""
        if not _CFG:
            logger.warning("CONFIG haipo — kutumia symbols chache tu")
            symbols = ["XAUUSD", "EURUSD", "BTCUSD"]
        elif broker == "EXNESS":
            symbols = [(s, "EXNESS") for s in cfg.EXNESS_SYMBOL_LIST]
        elif broker == "DERIV":
            symbols = [(s, "DERIV")  for s in cfg.DERIV_SYMBOL_LIST]
        else:
            symbols  = [(s, "EXNESS") for s in cfg.EXNESS_SYMBOL_LIST]
            symbols += [(s, "DERIV")  for s in cfg.DERIV_SYMBOL_LIST]

        results: Dict[str, FullSymbolReport] = {}
        lock = threading.Lock()

        def analyze_one(sym_broker):
            sym, brk = sym_broker
            try:
                report = SYMBOL_ANALYZER.analyze(sym, balance, brk)
                with lock:
                    results[f"{brk}_{sym}"] = report
            except Exception as e:
                logger.error(f"Scan error {sym}: {e}")

        threads = []
        for item in symbols:
            t = threading.Thread(target=analyze_one, args=(item,), daemon=True)
            threads.append(t)
            if len(threads) >= workers:
                for t2 in threads: t2.start()
                for t2 in threads: t2.join(timeout=30)
                threads = []
        for t in threads: t.start()
        for t in threads: t.join(timeout=30)

        return results

    def get_best_opportunities(
        self,
        reports : Dict[str, FullSymbolReport],
        mode    : Optional[TradingMode] = None,
        direction: Optional[SignalDirection] = None,
        min_confidence: float = 0.55,
    ) -> List[Tuple[str, FullSymbolReport, TradingModeAnalysis]]:
        """Pata fursa bora kutoka kwa reports zote."""
        opportunities = []
        for key, report in reports.items():
            if not report.trade_analysis: continue
            ta = report.trade_analysis
            if ta.recommended_mode == TradingMode.NO_TRADE: continue
            if ta.signal_confidence < min_confidence: continue
            if mode and ta.recommended_mode != mode: continue
            if direction and ta.signal != direction: continue
            opportunities.append((key, report, ta))

        opportunities.sort(
            key=lambda x: x[2].signal_confidence,
            reverse=True,
        )
        return opportunities

    def compare_cross_broker(
        self,
        reports: Dict[str, FullSymbolReport],
    ) -> Dict[str, Dict[str, Any]]:
        """Linganisha symbols zinazofanana kati ya Exness na Deriv."""
        if not _CFG: return {}
        comparisons: Dict[str, Dict[str, Any]] = {}
        for exness_sym, deriv_sym in cfg.CROSS_BROKER_PAIRS.items():
            ex_key  = f"EXNESS_{exness_sym}"
            dv_key  = f"DERIV_{deriv_sym}"
            ex_rep  = reports.get(ex_key)
            dv_rep  = reports.get(dv_key)
            if not ex_rep or not dv_rep: continue
            ex_ta = ex_rep.trade_analysis; dv_ta = dv_rep.trade_analysis
            if not ex_ta or not dv_ta: continue
            ex_price = ex_rep.live_price; dv_price = dv_rep.live_price
            ex_mid = ex_price.mid if ex_price else 0.0
            dv_mid = dv_price.mid if dv_price else 0.0
            price_diff = round(abs(ex_mid - dv_mid), 6) if ex_mid and dv_mid else 0.0
            comparisons[f"{exness_sym}_vs_{deriv_sym}"] = {
                "exness_symbol"     : exness_sym,
                "deriv_symbol"      : deriv_sym,
                "exness_price"      : ex_mid,
                "deriv_price"       : dv_mid,
                "price_difference"  : price_diff,
                "exness_mode"       : ex_ta.recommended_mode.value,
                "deriv_mode"        : dv_ta.recommended_mode.value,
                "exness_signal"     : ex_ta.signal.value,
                "deriv_signal"      : dv_ta.signal.value,
                "exness_confidence" : ex_ta.signal_confidence,
                "deriv_confidence"  : dv_ta.signal_confidence,
                "signals_agree"     : ex_ta.signal == dv_ta.signal,
                "exness_spread"     : ex_rep.spread.current_pips if ex_rep.spread else 0.0,
                "deriv_spread"      : dv_rep.spread.current_pips if dv_rep.spread else 0.0,
            }
        return comparisons

MULTI_SCANNER = MultiSymbolScanner()

# ==============================================================================
# SEHEMU 15: REPORT FORMATTER
# ==============================================================================

def format_report(report: FullSymbolReport) -> str:
    """Chapisha ripoti kamili ya symbol moja kwa muundo mzuri."""
    lines = []
    lines.append("=" * 70)
    lines.append(f"  NANOBOT AI — SYMBOL REPORT: {report.symbol} ({report.broker})")
    lines.append(f"  {report.display_name}")
    lines.append(f"  Uchambuzi: {report.analysis_time.strftime('%Y-%m-%d %H:%M:%S')} UTC")
    lines.append(f"  Data Quality: {report.quality_score*100:.0f}%")
    lines.append("=" * 70)

    # Live Price
    if report.live_price and report.live_price.is_valid:
        lp = report.live_price
        lines.append(f"\n[BEI YA SASA]")
        lines.append(f"  Bid : {PIP.fmt(report.symbol, lp.bid)}")
        lines.append(f"  Ask : {PIP.fmt(report.symbol, lp.ask)}")
        lines.append(f"  Mid : {PIP.fmt(report.symbol, lp.mid)}")
        lines.append(f"  Spread : {lp.spread_pips:.2f} pips")
        lines.append(f"  Mabadiliko : {lp.change_pct:+.4f}% | {lp.change_pips:+.1f} pips")
        lines.append(f"  Juu/Chini (24h) : {PIP.fmt(report.symbol, lp.high_24h)} / {PIP.fmt(report.symbol, lp.low_24h)}")
        lines.append(f"  Chanzo : {lp.source} ({lp.latency_ms:.0f}ms)")
    else:
        lines.append("\n[BEI] Haikupatikana")

    # Spread
    if report.spread:
        sp = report.spread
        lines.append(f"\n[SPREAD ANALYSIS]")
        lines.append(f"  Sasa   : {sp.current_pips:.2f} pips | Kawaida: {sp.typical_pips:.2f} | Juu: {sp.max_pips:.2f}")
        lines.append(f"  Ratio  : {sp.spread_ratio:.2f}x | Hali: {sp.regime}")
        lines.append(f"  Pendekezo: {sp.recommendation}")

    # Volatility
    if report.volatility:
        vl = report.volatility
        lines.append(f"\n[VOLATILITY]")
        lines.append(f"  Hali     : {vl.regime.value.upper()} (conf={vl.regime_confidence*100:.0f}%)")
        lines.append(f"  ATR      : {vl.atr_pips:.1f} pips ({vl.atr_pct:.3f}%)")
        lines.append(f"  HV 24h   : {vl.hist_vol_24h:.2f}% | 7d: {vl.hist_vol_7d:.2f}%")
        lines.append(f"  Percentile (30d): {vl.vol_percentile_30d:.1f}%")
        status = []
        if vl.is_expanding: status.append("INAONGEZEKA")
        if vl.is_contracting: status.append("INAPUNGUA")
        if vl.bb_squeeze: status.append("BB SQUEEZE")
        if vl.spike_detected: status.append("SPIKE!")
        if status: lines.append(f"  Hali Zaidi: {', '.join(status)}")
        lines.append(f"  Shughuli : {vl.activity_level.value.upper()}")
        lines.append(f"  Maelezo  : {vl.activity_desc_sw}")
        lines.append(f"  Pendekezo: {vl.recommendation}")

    # Technical Snapshots
    for tf_name, snap in [("M15", report.tech_m15), ("H1", report.tech_h1),
                           ("H4", report.tech_h4), ("D1", report.tech_d1)]:
        if snap is None: continue
        lines.append(f"\n[{tf_name}]  Bei={PIP.fmt(report.symbol, snap.price)}")
        lines.append(f"  RSI={snap.rsi:.1f}({snap.rsi_signal}) | MACD={snap.macd_bias}({snap.macd_cross}) | ADX={snap.adx:.1f}({snap.adx_regime})")
        lines.append(f"  EMA={snap.ema_alignment} | ATR={snap.atr_pips:.1f}p | BB-pos={snap.bb_position:.2f}")
        lines.append(f"  Regime={snap.market_regime.value} | Trend={snap.trend_strength:.2f}")
        pats = []
        if snap.engulfing: pats.append(f"Engulfing-{snap.engulfing}")
        if snap.pin_bar:   pats.append(f"PinBar-{snap.pin_bar}")
        if snap.doji:      pats.append("Doji")
        if snap.hammer:    pats.append("Hammer")
        if snap.morning_star: pats.append("MorningStar")
        if snap.evening_star: pats.append("EveningStar")
        if pats: lines.append(f"  Patterns: {', '.join(pats)}")
        lines.append(f"  OBs_bull={len(snap.order_blocks_bull)} OBs_bear={len(snap.order_blocks_bear)} FVG_b={len(snap.fvgs_bull)} FVG_s={len(snap.fvgs_bear)}")
        if snap.bos_detected: lines.append(f"  BOS: {snap.bos_direction}")
        if snap.mss_detected: lines.append(f"  MSS: {snap.bos_direction}")
        if snap.liquidity_sweep: lines.append(f"  Liquidity Sweep: {snap.sweep_direction}")
        lines.append(f"  Signal: {snap.signal.value} (conf={snap.signal_confidence:.2f}) | Bull={snap.bull_score:.0f} Bear={snap.bear_score:.0f}")
        if snap.rsi_divergence: lines.append(f"  RSI Divergence: {snap.rsi_divergence}")
        lines.append(f"  Session={snap.session} KZ={snap.kill_zone}{'['+snap.kill_zone_name+']' if snap.kill_zone_name else ''}")

    # Trading Mode Analysis
    if report.trade_analysis:
        ta = report.trade_analysis
        lines.append(f"\n{'='*70}")
        lines.append(f"  AI TRADING MODE ANALYSIS")
        lines.append(f"{'='*70}")
        lines.append(f"  Mode        : {ta.recommended_mode.value} (conf={ta.mode_confidence*100:.0f}%)")
        lines.append(f"  Signal      : {ta.signal.value} (conf={ta.signal_confidence*100:.0f}%)")
        lines.append(f"  Order Type  : {ta.order_type.value}")
        if ta.entry_price > 0:
            lines.append(f"  Entry       : {PIP.fmt(report.symbol, ta.entry_price)}")
            lines.append(f"  Stop Loss   : {PIP.fmt(report.symbol, ta.sl_price)} ({ta.sl_pips:.1f} pips)")
            lines.append(f"  Take Profit : {PIP.fmt(report.symbol, ta.tp_price)} ({ta.tp_pips:.1f} pips)")
            lines.append(f"  R:R Ratio   : 1:{ta.rr_ratio:.1f}")
        lines.append(f"\n  LOT SIZES (AI Dynamic):")
        lines.append(f"    $100   → {ta.lot_100:.3f}")
        lines.append(f"    $500   → {ta.lot_500:.3f}")
        lines.append(f"    $1,000 → {ta.lot_1000:.3f}")
        lines.append(f"    $5,000 → {ta.lot_5000:.3f}")
        lines.append(f"    $10,000→ {ta.lot_10000:.3f}")
        if ta.alerts:
            lines.append(f"\n  ALERTS:")
            for al in ta.alerts: lines.append(f"    ⚠️  {al}")
        lines.append(f"\n  SABABU ZA MODE:")
        for r in ta.mode_reasoning[:5]: lines.append(f"    • {r}")

    if report.errors:
        lines.append(f"\n[MAKOSA]")
        for e in report.errors: lines.append(f"  ! {e}")
    if report.warnings:
        lines.append(f"\n[TAHADHARI]")
        for w in report.warnings[:3]: lines.append(f"  ? {w}")

    lines.append("=" * 70)
    return "\n".join(lines)

# ==============================================================================
# SEHEMU 16: CONVENIENCE FUNCTIONS
# ==============================================================================

def get_full_analysis(symbol: str, balance: float = 1000.0, broker: Optional[str] = None) -> Optional[FullSymbolReport]:
    """Pata uchambuzi kamili wa symbol moja."""
    return SYMBOL_ANALYZER.analyze(symbol, balance, broker)

def get_live_price(symbol: str, broker: str = "EXNESS") -> Optional[LivePrice]:
    """Pata bei ya sasa ya symbol moja."""
    return PRICE_FETCHER.fetch(symbol, broker)

def get_ohlcv(symbol: str, timeframe: str = "H1", bars: int = 300) -> Optional[pd.DataFrame]:
    """Pata OHLCV data."""
    return PRICE_FETCHER.fetch_ohlcv(symbol, timeframe, bars)

def get_technical(symbol: str, timeframe: str = "H1") -> Optional[TechnicalSnapshot]:
    """Pata technical snapshot."""
    return TECH_ENGINE.analyze(symbol, timeframe)

def get_volatility(symbol: str, broker: str = "EXNESS") -> Optional[VolatilitySnapshot]:
    """Pata volatility snapshot."""
    return VOL_BUILDER.build(symbol, broker)

def get_trading_mode(symbol: str, broker: str = "EXNESS", balance: float = 1000.0) -> Optional[TradingModeAnalysis]:
    """Pata AI trading mode analysis."""
    live  = get_live_price(symbol, broker)
    vol   = get_volatility(symbol, broker)
    m15   = TECH_ENGINE.analyze(symbol, "M15")
    h1    = TECH_ENGINE.analyze(symbol, "H1")
    h4    = TECH_ENGINE.analyze(symbol, "H4")
    sp    = SPREAD_ANALYZER.analyze(symbol, broker, live)
    return MODE_SCANNER.scan(symbol, broker, balance, live, m15, h1, h4, vol, sp)

def get_best_time_to_trade(symbol: str) -> Dict[str, Any]:
    """Pata saa bora za biashara kwa symbol."""
    periods = SESSION_ANALYZER.get_activity_periods(symbol)
    best    = SESSION_ANALYZER.best_trading_hours(symbol)
    now_h, _ = divmod(
        (datetime.now(timezone.utc).hour * 60 + datetime.now(timezone.utc).minute), 60
    )
    current = next((p for p in periods if p["hour"] == datetime.now(timezone.utc).hour), None)
    return {
        "symbol": symbol,
        "current_hour_utc": datetime.now(timezone.utc).hour,
        "current_activity": current["activity"].value if current else "unknown",
        "current_score": current["score"] if current else 0.0,
        "best_hours_utc": best[:5],
        "all_periods": periods,
    }

def price_to_pips(symbol: str, price_distance: float) -> float:
    """Badilisha umbali wa bei kuwa pips."""
    return PIP.price_to_pips(symbol, price_distance)

def pips_to_price(symbol: str, pips: float) -> float:
    """Badilisha pips kuwa umbali wa bei."""
    return PIP.pips_to_price(symbol, pips)

def compute_pnl(symbol: str, lot: float, open_p: float, close_p: float, direction: str = "BUY") -> float:
    """Hesabu P&L."""
    return PIP.pnl(symbol, lot, open_p, close_p, direction)

def get_cache_stats() -> Dict: return CACHE.stats()
def flush_cache() -> None: CACHE.clear_all()
def cleanup_cache() -> int: return CACHE.cleanup()

# Lists of all symbols
if _CFG:
    ALL_SYMBOLS         = cfg.ALL_SYMBOL_NAMES
    EXNESS_SYMBOLS_LIST = cfg.EXNESS_SYMBOL_LIST
    DERIV_SYMBOLS_LIST  = cfg.DERIV_SYMBOL_LIST
else:
    ALL_SYMBOLS = EXNESS_SYMBOLS_LIST = DERIV_SYMBOLS_LIST = []

# ==============================================================================
# SEHEMU 17: SELF-TEST / __MAIN__
# ==============================================================================

def _run_self_test():
    print("\n" + "=" * 70)
    print("  NANOBOT SYMBOL_INFO v11.0.0 — SELF-TEST")
    print("=" * 70)

    passed = 0; failed = 0

    def check(name, cond, info=""):
        nonlocal passed, failed
        if cond: passed += 1; print(f"  [OK]  {name}")
        else:    failed += 1; print(f"  [FAIL]{name} {info}")

    # PipEngine
    pip = PipEngine()
    check("PipEngine EUR pips",    abs(pip.price_to_pips("EURUSD",  0.0010) - 10.0) < 0.1)
    check("PipEngine JPY pips",    abs(pip.price_to_pips("USDJPY",  0.10)   - 10.0) < 0.1)
    check("PipEngine GOLD pips",   abs(pip.price_to_pips("XAUUSD",  1.0)    - 10.0) < 0.1)
    check("PipEngine BTC pips",    abs(pip.price_to_pips("BTCUSD",  100.0)  - 100.0) < 1.0)
    check("PipEngine V75 pips",    abs(pip.price_to_pips("Volatility 75 Index", 0.10) - 10.0) < 0.1)
    check("PipEngine Oil pips",    abs(pip.price_to_pips("USOil", 0.10) - 10.0) < 0.1)
    check("Pips to price EUR",     abs(pip.pips_to_price("EURUSD", 10.0) - 0.0010) < 0.00001)
    check("SL price BUY",          pip.sl_price("EURUSD", 1.1000, 20.0, "BUY") < 1.1000)
    check("TP price BUY",          pip.tp_price("EURUSD", 1.1000, 40.0, "BUY") > 1.1000)
    check("RR ratio 1:2",          abs(pip.rr_ratio("EURUSD", 1.1000, 1.0980, 1.1040) - 2.0) < 0.1)
    check("PnL BUY profit",        pip.pnl("EURUSD", 1.0, 1.1000, 1.1050, "BUY") > 0)
    check("PnL SELL profit",       pip.pnl("EURUSD", 1.0, 1.1050, 1.1000, "SELL") > 0)
    check("PnL BUY loss",          pip.pnl("EURUSD", 1.0, 1.1050, 1.1000, "BUY") < 0)
    check("Lot for risk",          pip.lot_for_risk("EURUSD", 1000.0, 0.01, 50.0) >= 0.001)
    check("Margin calculation",    pip.margin("EURUSD", 1.0, 1.1000, 500) > 0)

    # TechCalc
    np.random.seed(42)
    n = 200
    price_data = 100 + np.cumsum(np.random.randn(n) * 0.5)
    df_test = pd.DataFrame({
        "open":   price_data - 0.1,
        "high":   price_data + 0.5,
        "low":    price_data - 0.5,
        "close":  price_data,
        "volume": np.random.randint(100, 5000, n).astype(float),
    })
    prices = pd.Series(price_data)
    rsi_out = TechCalc.rsi(prices)
    check("RSI range 0-100", rsi_out.dropna().between(0, 100).all())
    ml, ms, mh = TechCalc.macd(prices)
    check("MACD not all zero", not ml.dropna().empty)
    adx_out, pdi_out, mdi_out = TechCalc.adx_series(df_test)
    check("ADX >= 0", adx_out.dropna().ge(0).all())
    bb_u, bb_m, bb_l = TechCalc.bollinger(prices)
    check("BB upper >= lower", (bb_u.dropna() >= bb_l.dropna()).all())
    pats = TechCalc.candle_patterns(df_test)
    check("Candle patterns dict", isinstance(pats, dict))
    bull_obs, bear_obs = TechCalc.find_order_blocks(df_test)
    check("Order blocks found", isinstance(bull_obs, list) and isinstance(bear_obs, list))
    bull_fvg, bear_fvg = TechCalc.find_fvg(df_test, "EURUSD")
    check("FVG found", isinstance(bull_fvg, list))
    struct = TechCalc.detect_bos_mss(df_test)
    check("BOS/MSS dict", "bos" in struct)
    fibs = TechCalc.fibonacci_levels(2000.0, 1900.0)
    check("Fibonacci levels", "fib_0618" in fibs)
    vp = TechCalc.volume_profile(df_test)
    check("Volume profile POC", "poc" in vp)
    regime, conf = TechCalc.detect_regime(df_test, "EURUSD")
    check("Market regime enum", isinstance(regime, MarketRegime))

    # VolatilityAnalyzer
    va = VolatilityAnalyzer()
    r, c2 = va.classify("EURUSD", 8.0)
    check("Vol classify forex normal", r == VolatilityRegime.NORMAL)
    r2, _ = va.classify("Volatility 75 Index", 40.0)
    check("Vol classify V75 normal", r2 == VolatilityRegime.NORMAL)
    r3, _ = va.classify("BTCUSD", 200.0)
    check("Vol classify BTC extreme", r3 == VolatilityRegime.EXTREME)
    desc = va.describe_sw(VolatilityRegime.HIGH, "XAUUSD")
    check("Vol description sw", len(desc) > 10)

    # SessionAnalyzer
    sa = SessionAnalyzer()
    sess = sa.current_session()
    check("Session enum", isinstance(sess, TradingSession))
    kz, name, score = sa.is_kill_zone()
    check("Kill zone check", isinstance(kz, bool))
    bias = sa.session_bias(TradingSession.OVERLAP)
    check("Session bias > 1", bias >= 1.0)
    periods = sa.get_activity_periods("EURUSD")
    check("Activity periods 24", len(periods) == 24)

    # Cache
    CACHE.set("test_ns", "key1", {"val": 42}, 60)
    got = CACHE.get("test_ns", "key1", 60)
    check("Cache set/get", got is not None and got["val"] == 42)
    CACHE.delete("test_ns", "key1")
    check("Cache delete", CACHE.get("test_ns", "key1", 60) is None)
    stats = CACHE.stats()
    check("Cache stats dict", "entries" in stats and "hit_rate" in stats)

    print("\n" + "─" * 70)
    print(f"  Tests: {passed+failed} | Passed: {passed} | Failed: {failed}")
    if failed == 0: print("  ✅ Tests zote zimepita!")
    else:           print(f"  ⚠️  Tests {failed} zimeshindwa — angalia makosa")
    print("─" * 70)

    # Demo: Price to Pip Table
    print("\n  ── Price ↔ Pips Demo ──")
    demo = [
        ("EURUSD",  0.0010, "10 pips"),
        ("EURUSDm", 0.0010, "10 pips"),
        ("USDJPY",  0.10,   "10 pips"),
        ("USDJPYm", 0.10,   "10 pips"),
        ("XAUUSD",  1.0,    "10 pips"),
        ("XAUUSDm", 1.0,    "10 pips"),
        ("BTCUSD",  100.0,  "100 pips"),
        ("BTCUSDm", 100.0,  "100 pips"),
        ("USTECH",  10.0,   "10 pips"),
        ("US30",    10.0,   "10 pips"),
        ("USOil",   0.10,   "10 pips"),
        ("Volatility 75 Index", 0.10, "10 pips"),
        ("Volatility 90 Index", 0.10, "10 pips"),
    ]
    print(f"  {'Symbol':25} {'Distance':>12} {'Pips':>8}  Expected")
    print("  " + "-" * 60)
    pip = PipEngine()
    for sym, dist, exp in demo:
        pips = pip.price_to_pips(sym, dist)
        back = pip.pips_to_price(sym, pips)
        print(f"  {sym:25} {dist:>12.6f} {pips:>8.1f}  {exp}")

    # Demo: P&L Table
    print("\n  ── P&L Demo (lot=0.1) ──")
    pnl_tests = [
        ("EURUSD",  0.1, 1.10000, 1.10500, "BUY",  50,  "Buy 50 pips"),
        ("USDJPY",  0.1, 150.00,  150.50,  "BUY",  50,  "Buy 50 pips"),
        ("XAUUSD",  0.1, 2000.0,  2010.0,  "BUY",  100, "Buy 100 pips gold"),
        ("BTCUSD",  0.01, 60000.0, 61000.0, "BUY", 1000, "BTC 1000 pips"),
        ("GBPUSD",  0.1, 1.25000, 1.24500, "SELL", 50,  "Sell 50 pips"),
        ("USOil",   0.1, 80.00,   81.00,   "BUY",  100, "Oil 100 pips"),
    ]
    print(f"  {'Symbol':12} {'Lot':>5} {'Dir':>5} {'Pips':>6} {'P&L':>10}")
    print("  " + "-" * 45)
    for sym, lot, op, cl, dr, exp_pips, desc in pnl_tests:
        pnl_v = pip.pnl(sym, lot, op, cl, dr)
        pips  = pip.price_to_pips(sym, abs(cl-op))
        print(f"  {sym:12} {lot:>5.2f} {dr:>5} {pips:>6.1f} ${pnl_v:>9.2f}  [{desc}]")

    # Demo: Lot sizing
    print("\n  ── Lot Sizes kwa Balance Tofauti (EURUSD, SL=50 pips) ──")
    for bal in [100, 500, 1000, 5000, 10000]:
        lot_v = pip.lot_for_risk("EURUSD", bal, 0.01, 50.0)
        pct   = round(lot_v * 50 * 10.0 / bal * 100, 2)
        print(f"  Balance=${bal:>7} → lot={lot_v:.3f}  (risk ~{pct:.2f}% = ${lot_v*50*10.0:.2f})")

    print("\n" + "=" * 70)
    print("  SYMBOL_INFO.PY v11.0.0 — TAYARI")
    print("=" * 70 + "\n")


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "test":
        _run_self_test()
    elif len(sys.argv) > 1:
        sym = sys.argv[1]
        bal = float(sys.argv[2]) if len(sys.argv) > 2 else 1000.0
        brk = sys.argv[3] if len(sys.argv) > 3 else None
        print(f"\nInachunguza {sym} (balance=${bal})...")
        report = get_full_analysis(sym, balance=bal, broker=brk)
        if report:
            print(format_report(report))
        else:
            print(f"Haikuweza kuchambua {sym}")
    else:
        _run_self_test()
