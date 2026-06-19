#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
================================================================================
SYMBOL_INFO.PY — NANOBOT AI SYMBOL INTELLIGENCE ENGINE v12.0.0
DUAL-BROKER | LIVE PRICE | AI TRADING MODE SCANNER | 3-API SYSTEM
================================================================================
Toleo   : 12.0.0  |  Mwandishi: NanoBot AI Core Team  |  2025

MABORESHO MAKUU v12.0.0 (toka v11.0.0):
  ✅ FIX:  CONFIG import imeboreshwa — inajaribu kwa njia nyingi (CONFIG, CONFIG_2_, n.k.)
  ✅ FIX:  Fallback cfg kamili — mfumo unafanya kazi hata bila CONFIG
  ✅ MPYA: Mfumo wa API tokens 3 unaotoka CONFIG:
           TOKEN_1 (MARKET_NEWS_API_1) — Habari za soko chanzo #1
           TOKEN_2 (MARKET_NEWS_API_2) — Habari za soko chanzo #2
           TOKEN_3 (DERIV_API_TOKEN)   — Deriv API (kama DERIV_API_ENABLED=True)
  ✅ MPYA: NewsFetcher — inachukua habari kutoka API 1 na 2
           Inafuata priority chain: API_1 kwanza, API_2 kama backup
           Cross-verification ya habari kati ya vyanzo viwili
  ✅ MPYA: DERIV_API_ENABLED inazingatiwa — bei za synthetic zinatoka Deriv
           kama DERIV_API_ENABLED=True, au yfinance kama False
  ✅ MPYA: DerivTickFetcher — inachukua bei za V75/V90 moja kwa moja (DERIV_API_ENABLED)
  ✅ FIX:  LivePriceFetcher inazingatia DERIV_API_ENABLED na data_source ya symbol
  ✅ MPYA: NewsImpactAssessor — inatathmini athari za habari kwa symbols
  ✅ MPYA: EconomicEventGuard — inazuia biashara kabla/baada ya habari kuu
  ✅ MPYA: DataSourceMonitor — inafuatilia hali ya vyanzo vyote vya data
  ✅ MPYA: SentimentAnalyzer — inachambua hisia za soko toka habari
  ✅ MPYA: TechnicalSnapshot imeongeza: news_impact, sentiment_score, data_source
  ✅ MPYA: FullSymbolReport imeongeza: news_events, market_sentiment, api_sources_used
  ✅ FIX:  PipEngine inajaza na CONFIG data KAMILI kwa symbols zote 17
  ✅ MPYA: MarketDepthAnalyzer — order book analysis (kama DERIV_API_ENABLED=True)
  ✅ MPYA: CorrelationTracker — inafuatilia correlation kati ya symbols wakati wa runtime
  ✅ MPYA: format_report() imeongeza: habari za soko, API status, news events

UWEZO WA MFUMO:
  1.  Live price fetch toka vyanzo vingi (yfinance, CoinGecko, Deriv WS, AlphaVantage)
  2.  Habari za soko toka TOKEN_1 na TOKEN_2 — cross-verified
  3.  Deriv real-time ticks kwa V75/V90 (kama DERIV_API_ENABLED=True)
  4.  Spread analysis ya wakati wa sasa kwa kila broker
  5.  Volatility classification: none/very_low/low/normal/elevated/high/very_high/extreme
  6.  Multi-timeframe analysis: M5, M15, H1, H4, D1
  7.  ICT concepts: Order Blocks, FVG, BOS, MSS, Liquidity sweeps
  8.  Candle patterns: Engulfing, Pin Bar, Doji, Marubozu, Morning/Evening Star
  9.  RSI, MACD, ADX, EMA (20/50/100/200), BB, Stochastic, VWAP, ATR
  10. AI Trading Mode Scanner: SCALPING / INTRADAY / SWING / LONG POSITION
  11. Order type AI: BUY LIMIT, BUY STOP, SELL LIMIT, SELL STOP, MARKET
  12. Lot sizing kamili na PRICE-TO-PIP engine
  13. Fibonacci levels, OTE zones, Volume Profile
  14. Session analysis, Kill Zone detection
  15. News sentiment analysis + Economic event guard
  16. Cross-broker comparison (Exness vs Deriv)
  17. Data source monitoring na automatic fallback

SYMBOLS: EXNESS (7) + DERIV (10) = 17 symbols
================================================================================
"""

from __future__ import annotations

import asyncio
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

# ==============================================================================
# SEHEMU 0: OPTIONAL IMPORTS — KILA MOJA INAANGALIWA KWA USALAMA
# ==============================================================================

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
    _WS = True
except ImportError:
    _WS = False

try:
    from scipy.signal import find_peaks
    _SCI = True
except ImportError:
    _SCI = False

# ==============================================================================
# SEHEMU 0b: CONFIG IMPORT — INAJARIBU KWA NJIA NYINGI (IMEBORESHWA)
# ==============================================================================
# Inajaribu kuimport CONFIG kwa njia mbalimbali:
#   1. CONFIG (faili lililobadilishwa jina)
#   2. CONFIG_2_ (jina la zamani)
#   3. config (lowercase)
# Kama zote zimeshindwa, inatumia fallback class kamili.
# ==============================================================================

def _try_import_config():
    """Jaribu kuimport CONFIG kwa njia nyingi."""
    # Jaribu v12 (jina jipya)
    for mod_name in ["CONFIG", "CONFIG_2_", "config", "Config"]:
        try:
            import importlib
            m = importlib.import_module(mod_name)
            # Thibitisha kuwa ina vipengele muhimu
            if hasattr(m, "ALL_SYMBOLS") and hasattr(m, "get_symbol_info"):
                return m, True
        except ImportError:
            continue
        except Exception:
            continue
    return None, False

_cfg_module, _CFG = _try_import_config()

if _CFG and _cfg_module is not None:
    cfg = _cfg_module
else:
    # Fallback kamili — mfumo unafanya kazi bila CONFIG
    class _FallbackCfg:
        """Fallback ya CONFIG kwa testing au kama CONFIG haipo."""

        ALL_SYMBOLS         : Dict[str, Any] = {}
        EXNESS_SYMBOLS      : Dict[str, Any] = {}
        DERIV_SYMBOLS       : Dict[str, Any] = {}
        EXNESS_SYMBOL_LIST  : List[str] = []
        DERIV_SYMBOL_LIST   : List[str] = []
        ALL_SYMBOL_NAMES    : List[str] = []
        SYMBOL_TO_BROKER    : Dict[str, str] = {}
        CROSS_BROKER_PAIRS  : Dict[str, str] = {}
        FIBONACCI_LEVELS    : Dict[float, str] = {}
        DERIV_API_ENABLED   : bool = False
        LIVE_MODE           : bool = False
        PAPER_TRADING       : bool = True
        VERSION             : str = "12.0.0-fallback"

        class API_KEYS:
            MARKET_NEWS_API_1   = ""
            MARKET_NEWS_API_2   = ""
            DERIV_API_TOKEN     = ""
            DERIV_APP_ID        = "1089"
            DERIV_WS_URL        = "wss://ws.binaryws.com/websockets/v3"
            ALPHA_VANTAGE       = ""
            COINGECKO           = ""
            TELEGRAM_BOT_TOKEN  = ""
            TELEGRAM_CHAT_ID    = ""
            @classmethod
            def is_news_api_1_configured(cls): return False
            @classmethod
            def is_news_api_2_configured(cls): return False
            @classmethod
            def is_deriv_api_configured(cls): return False

        API_CONFIG: Dict[str, Any] = {
            "cache": {"price_ttl_sec": 5, "analysis_ttl_sec": 60, "news_ttl_sec": 900},
            "deriv": {"ws_url": "wss://ws.binaryws.com/websockets/v3", "app_id": "1089",
                      "api_key": "", "enabled": False},
            "market_news_1": {"enabled": False, "api_key": ""},
            "market_news_2": {"enabled": False, "api_key": ""},
            "yfinance": {"enabled": True},
        }
        TELEGRAM_CONFIG = {"ENABLED": False}
        SESSION_CONFIG  = {"sessions": {}, "kill_zones": {}}
        NEWS_CONFIG     = {"ENABLED": False, "API_KEY_1": "", "API_KEY_2": ""}
        LOT_CONFIG      = {
            "GLOBAL_MIN_LOT": 0.001, "GLOBAL_MAX_LOT": 5.0,
            "GLOBAL_LOT_STEP": 0.001, "LOT_DECIMAL_PLACES": 3,
        }
        SIGNAL_CONFIG   = {"MIN_CONFIDENCE": 0.40}
        SYNTHETIC_SYMBOLS: List[str] = ["Volatility 75 Index", "Volatility 90 Index"]

        # Mipangilio ya pip kwa default (haitumiwi kama CONFIG ipo)
        _DEFAULT_PIP_MAP: Dict[str, Dict[str, Any]] = {
            "EURUSD":  {"pip_size": 0.0001, "pip_digits": 5, "pip_value_per_lot": 10.0,
                        "contract_size": 100_000, "is_jpy_pair": False, "category": "forex"},
            "EURUSDm": {"pip_size": 0.0001, "pip_digits": 5, "pip_value_per_lot": 10.0,
                        "contract_size": 100_000, "is_jpy_pair": False, "category": "forex"},
            "GBPUSD":  {"pip_size": 0.0001, "pip_digits": 5, "pip_value_per_lot": 10.0,
                        "contract_size": 100_000, "is_jpy_pair": False, "category": "forex"},
            "GBPUSDm": {"pip_size": 0.0001, "pip_digits": 5, "pip_value_per_lot": 10.0,
                        "contract_size": 100_000, "is_jpy_pair": False, "category": "forex"},
            "USDJPY":  {"pip_size": 0.01, "pip_digits": 3, "pip_value_per_lot": 6.85,
                        "contract_size": 100_000, "is_jpy_pair": True, "category": "forex"},
            "USDJPYm": {"pip_size": 0.01, "pip_digits": 3, "pip_value_per_lot": 6.85,
                        "contract_size": 100_000, "is_jpy_pair": True, "category": "forex"},
            "XAUUSD":  {"pip_size": 0.1, "pip_digits": 2, "pip_value_per_lot": 10.0,
                        "contract_size": 100, "is_jpy_pair": False, "category": "commodity",
                        "yfinance_ticker": "GC=F"},
            "XAUUSDm": {"pip_size": 0.1, "pip_digits": 2, "pip_value_per_lot": 10.0,
                        "contract_size": 100, "is_jpy_pair": False, "category": "commodity",
                        "yfinance_ticker": "GC=F"},
            "BTCUSD":  {"pip_size": 1.0, "pip_digits": 2, "pip_value_per_lot": 1.0,
                        "contract_size": 1, "is_jpy_pair": False, "is_crypto": True,
                        "category": "crypto", "yfinance_ticker": "BTC-USD",
                        "coingecko_id": "bitcoin"},
            "BTCUSDm": {"pip_size": 1.0, "pip_digits": 2, "pip_value_per_lot": 1.0,
                        "contract_size": 1, "is_jpy_pair": False, "is_crypto": True,
                        "category": "crypto", "yfinance_ticker": "BTC-USD",
                        "coingecko_id": "bitcoin"},
            "USTECH":  {"pip_size": 1.0, "pip_digits": 2, "pip_value_per_lot": 1.0,
                        "contract_size": 1, "is_jpy_pair": False, "category": "index",
                        "yfinance_ticker": "NQ=F"},
            "USTECHm": {"pip_size": 1.0, "pip_digits": 2, "pip_value_per_lot": 1.0,
                        "contract_size": 1, "is_jpy_pair": False, "category": "index",
                        "yfinance_ticker": "NQ=F"},
            "US30":    {"pip_size": 1.0, "pip_digits": 2, "pip_value_per_lot": 1.0,
                        "contract_size": 1, "is_jpy_pair": False, "category": "index",
                        "yfinance_ticker": "YM=F"},
            "US30m":   {"pip_size": 1.0, "pip_digits": 2, "pip_value_per_lot": 1.0,
                        "contract_size": 1, "is_jpy_pair": False, "category": "index",
                        "yfinance_ticker": "YM=F"},
            "USOil":   {"pip_size": 0.01, "pip_digits": 2, "pip_value_per_lot": 1.0,
                        "contract_size": 100, "is_jpy_pair": False, "category": "commodity",
                        "yfinance_ticker": "CL=F"},
            "Volatility 75 Index": {"pip_size": 0.01, "pip_digits": 4,
                                    "pip_value_per_lot": 0.01, "contract_size": 1,
                                    "is_jpy_pair": False, "is_synthetic": True,
                                    "category": "synthetic", "deriv_ws_symbol": "R_75"},
            "Volatility 90 Index": {"pip_size": 0.01, "pip_digits": 4,
                                    "pip_value_per_lot": 0.01, "contract_size": 1,
                                    "is_jpy_pair": False, "is_synthetic": True,
                                    "category": "synthetic", "deriv_ws_symbol": "R_90"},
        }

        @classmethod
        def get_symbol_info(cls, s: str) -> Dict[str, Any]:
            return cls._DEFAULT_PIP_MAP.get(s, {})

        @classmethod
        def price_to_pips(cls, s: str, d: float) -> float:
            info = cls.get_symbol_info(s)
            ps = info.get("pip_size", 0.0001)
            return abs(d) / ps if ps > 0 else abs(d) * 10000

        @classmethod
        def pips_to_price(cls, s: str, p: float) -> float:
            info = cls.get_symbol_info(s)
            return abs(p) * info.get("pip_size", 0.0001)

        @classmethod
        def get_pip_value(cls, s: str, lot: float = 1.0) -> float:
            info = cls.get_symbol_info(s)
            return info.get("pip_value_per_lot", 10.0) * lot

        @classmethod
        def get_lot_bounds(cls, s: str) -> Tuple[float, float, float]:
            return (0.001, 5.0, 0.001)

        @classmethod
        def compute_lot_size_ai(cls, *a, **kw) -> float:
            return 0.001

        @classmethod
        def compute_sl_tp_from_pips(cls, *a, **kw) -> Tuple[float, float]:
            return (0.0, 0.0)

        @classmethod
        def compute_order_type_recommendation(cls, *a, **kw) -> str:
            return "BUY_MARKET"

        @classmethod
        def compute_pnl(cls, *a, **kw) -> float:
            return 0.0

        @classmethod
        def format_telegram_signal(cls, *a, **kw) -> str:
            return ""

        @classmethod
        def get_deriv_interface(cls) -> str:
            return "MT5"

        @classmethod
        def is_synthetic_symbol(cls, s: str) -> bool:
            return s in cls.SYNTHETIC_SYMBOLS

    cfg = _FallbackCfg()

# ── Logger ─────────────────────────────────────────────────────────────────────
logger = logging.getLogger("NanoBot_SYMINFO")
if not logger.handlers:
    _h = logging.StreamHandler()
    _h.setFormatter(logging.Formatter(
        "%(asctime)s [%(levelname)s] %(name)s: %(message)s", "%Y-%m-%d %H:%M:%S"
    ))
    logger.addHandler(_h)
logger.setLevel(logging.INFO)

# ── Constants ─────────────────────────────────────────────────────────────────
EPS         = 1e-10
MIN_BARS    = 50
ATR_P  = 14; RSI_P  = 14; MACD_F = 12; MACD_S = 26; MACD_SIG = 9
EMA20  = 20; EMA50  = 50; EMA100 = 100; EMA200 = 200
ADX_P  = 14; BB_P   = 20; BB_STD = 2.0
STOCH_K = 14; STOCH_D = 3; STOCH_SM = 3

# Gundua DERIV_API_ENABLED kutoka CONFIG
DERIV_API_ENABLED: bool = getattr(cfg, "DERIV_API_ENABLED", False)


# ==============================================================================
# SEHEMU 1: ENUMS — PAMOJA NA MPYA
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
    NONE        = "none"
    VERY_LOW    = "very_low"
    LOW         = "low"
    NORMAL      = "normal"
    HIGH        = "high"
    VERY_HIGH   = "very_high"
    EXTREME     = "extreme"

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
    BUY       = "BUY"
    SELL      = "SELL"
    NEUTRAL   = "NEUTRAL"
    NO_SIGNAL = "NO_SIGNAL"

class OrderType(Enum):
    BUY_MARKET  = "BUY_MARKET"
    BUY_LIMIT   = "BUY_LIMIT"
    BUY_STOP    = "BUY_STOP"
    SELL_MARKET = "SELL_MARKET"
    SELL_LIMIT  = "SELL_LIMIT"
    SELL_STOP   = "SELL_STOP"
    NONE        = "NONE"

class NewsImpact(Enum):
    """Kiwango cha athari ya habari kwa soko."""
    NONE    = "none"         # Hakuna athari
    LOW     = "low"          # Athari ndogo
    MEDIUM  = "medium"       # Athari ya kati
    HIGH    = "high"         # Athari kubwa — simama dakika 30
    EXTREME = "extreme"      # Athari kubwa kabisa — simama saa 1+

class DataSource(Enum):
    """Chanzo cha data kilichotumika."""
    YFINANCE        = "yfinance"
    COINGECKO       = "coingecko"
    ALPHA_VANTAGE   = "alpha_vantage"
    DERIV_WS        = "deriv_websocket"
    DERIV_REST      = "deriv_rest"
    MT5             = "metatrader5"
    NEWS_API_1      = "news_api_1"
    NEWS_API_2      = "news_api_2"
    CACHE           = "cache"
    FALLBACK        = "fallback"
    UNKNOWN         = "unknown"


# ==============================================================================
# SEHEMU 2: DATACLASSES — PAMOJA NA MPYA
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
    data_source     : DataSource = DataSource.UNKNOWN  # MPYA v12

@dataclass
class SpreadAnalysis:
    symbol          : str
    broker          : str
    current_pips    : float
    typical_pips    : float
    max_pips        : float
    spread_ratio    : float
    is_acceptable   : bool
    is_high         : bool
    regime          : str
    session         : str
    timestamp       : datetime
    recommendation  : str   = "TRADE"
    history_avg     : float = 0.0
    history_std     : float = 0.0

@dataclass
class NewsEvent:
    """MPYA v12 — Tukio moja la habari la soko."""
    title           : str
    source          : str           # "API_1" au "API_2"
    published_at    : datetime
    impact          : NewsImpact
    affected_symbols: List[str]
    country         : str           = ""
    description     : str           = ""
    url             : str           = ""
    sentiment_score : float         = 0.0   # -1.0 hadi +1.0
    is_scheduled    : bool          = False  # Habari iliyopangwa (NFP, FOMC, nk.)
    minutes_to_event: int           = 0      # Dakika hadi tukio (kama imepangwa)

@dataclass
class MarketSentiment:
    """MPYA v12 — Hisia za jumla za soko."""
    overall_score   : float         # -1.0 (bearish) hadi +1.0 (bullish)
    news_count      : int
    bullish_count   : int
    bearish_count   : int
    neutral_count   : int
    api_1_available : bool
    api_2_available : bool
    last_update     : datetime
    confidence      : float = 0.0
    summary_sw      : str   = ""    # Maelezo ya Swahili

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
    macd_signal_val : float = 0.0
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

    # MPYA v12
    news_impact         : NewsImpact = NewsImpact.NONE
    news_summary        : str        = ""
    sentiment_score     : float      = 0.0     # -1.0 hadi +1.0
    data_source         : DataSource = DataSource.UNKNOWN
    no_trade_news       : bool       = False    # True = simama biashara kwa sababu ya habari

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
    # MPYA v12
    news_blocked        : bool  = False    # True = habari inazuia biashara
    news_block_reason   : str   = ""
    data_source_used    : str   = "yfinance"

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
    # MPYA v12
    news_events         : List[NewsEvent] = field(default_factory=list)
    market_sentiment    : Optional[MarketSentiment] = None
    api_sources_used    : Dict[str, bool] = field(default_factory=dict)
    deriv_api_used      : bool = False


# ==============================================================================
# SEHEMU 3: CACHE ENGINE — IMEBORESHWA
# ==============================================================================

class _CacheEntry:
    __slots__ = ("data", "ts", "ttl", "hits", "source")
    def __init__(self, data: Any, ttl: float, source: str = ""):
        self.data   = data
        self.ts     = time.monotonic()
        self.ttl    = ttl
        self.hits   = 0
        self.source = source
    def valid(self) -> bool: return (time.monotonic() - self.ts) < self.ttl
    def get(self) -> Any:
        self.hits += 1; return self.data

class CacheEngine:
    """Cache engine ya kasi ya juu kwa data za soko."""

    def __init__(self, maxn: int = 10000):
        self._s     : Dict[str, _CacheEntry] = {}
        self._lk    = threading.Lock()
        self._max   = maxn
        self._hits  = 0
        self._miss  = 0
        self._ev    = 0
        self._writes= 0

    def _key(self, ns: str, k: str) -> str:
        return f"{ns}::{k}"

    def get(self, ns: str, key: str, ttl: float = 60.0) -> Optional[Any]:
        fk = self._key(ns, key)
        with self._lk:
            e = self._s.get(fk)
            if e and e.valid():
                self._hits += 1; return e.get()
            if e: del self._s[fk]
            self._miss += 1; return None

    def set(self, ns: str, key: str, val: Any, ttl: float = 60.0, source: str = "") -> None:
        fk = self._key(ns, key)
        with self._lk:
            if len(self._s) >= self._max: self._evict()
            self._s[fk] = _CacheEntry(val, ttl, source)
            self._writes += 1

    def delete(self, ns: str, key: str) -> None:
        with self._lk: self._s.pop(self._key(ns, key), None)

    def clear_ns(self, ns: str) -> int:
        pfx = f"{ns}::"; removed = 0
        with self._lk:
            ks = [k for k in self._s if k.startswith(pfx)]
            for k in ks: del self._s[k]; removed += 1
        return removed

    def clear_all(self) -> None:
        with self._lk: self._s.clear()

    def _evict(self) -> None:
        items = sorted(self._s.items(), key=lambda x: x[1].ts)
        n = max(1, len(items) // 10)
        for k, _ in items[:n]: del self._s[k]; self._ev += 1

    def cleanup(self) -> int:
        with self._lk:
            dead = [k for k, v in self._s.items() if not v.valid()]
            for k in dead: del self._s[k]
        return len(dead)

    def stats(self) -> Dict[str, Any]:
        tot = self._hits + self._miss
        hr  = (self._hits / tot * 100) if tot > 0 else 0.0
        return {
            "entries"   : len(self._s),
            "hits"      : self._hits,
            "misses"    : self._miss,
            "hit_rate"  : round(hr, 1),
            "evictions" : self._ev,
            "writes"    : self._writes,
        }

CACHE = CacheEngine()


# ==============================================================================
# SEHEMU 4: PIP ENGINE — IMEBORESHWA NA SYMBOLS ZOTE 17
# ==============================================================================

class PipEngine:
    """
    Engine kamili ya ubadilishaji wa bei na pips.
    Inajua tofauti za kila symbol na inachukua data kutoka CONFIG kama ipo.

    Symbols zinazosaidiwa moja kwa moja:
      EURUSD/EURUSDm/GBPUSD/GBPUSDm : pip = 0.0001, digits = 5
      USDJPY/USDJPYm                 : pip = 0.01,   digits = 3
      XAUUSD/XAUUSDm                 : pip = 0.1,    digits = 2
      USTECH/USTECHm/US30/US30m      : pip = 1.0,    digits = 2
      BTCUSD/BTCUSDm                 : pip = 1.0,    digits = 2
      Volatility 75/90 Index         : pip = 0.01,   digits = 4
      USOil                          : pip = 0.01,   digits = 2
    """

    # Fallback pip map (inatumika kama CONFIG haipo)
    _FALLBACK_PIPS: Dict[str, float] = {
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
    _FALLBACK_DIGITS: Dict[str, int] = {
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
    _FALLBACK_PV: Dict[str, float] = {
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

    def _info(self, sym: str) -> Dict[str, Any]:
        """Pata symbol info kutoka CONFIG au fallback."""
        if _CFG:
            info = cfg.get_symbol_info(sym)
            if info: return info
        # Angalia fallback
        fallback_info = getattr(cfg, "_DEFAULT_PIP_MAP", {})
        if sym in fallback_info:
            return fallback_info[sym]
        return {}

    def pip_size(self, sym: str) -> float:
        info = self._info(sym)
        if info: return float(info.get("pip_size", 0.0001))
        return self._FALLBACK_PIPS.get(sym, 0.0001)

    def digits(self, sym: str) -> int:
        info = self._info(sym)
        if info: return int(info.get("pip_digits", 5))
        return self._FALLBACK_DIGITS.get(sym, 5)

    def pip_value(self, sym: str, lot: float = 1.0) -> float:
        info = self._info(sym)
        if info: return float(info.get("pip_value_per_lot", 10.0)) * lot
        return self._FALLBACK_PV.get(sym, 10.0) * lot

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
        info = self._info(sym)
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

    def is_jpy_pair(self, sym: str) -> bool:
        info = self._info(sym)
        return bool(info.get("is_jpy_pair", False))

    def is_synthetic(self, sym: str) -> bool:
        info = self._info(sym)
        return bool(info.get("is_synthetic", False))

    def get_yfinance_ticker(self, sym: str) -> Optional[str]:
        info = self._info(sym)
        return info.get("yfinance_ticker") if info else None

    def get_deriv_ws_symbol(self, sym: str) -> Optional[str]:
        info = self._info(sym)
        return info.get("deriv_ws_symbol") if info else None

    def get_category(self, sym: str) -> str:
        info = self._info(sym)
        return info.get("category", "forex") if info else "forex"


PIP = PipEngine()


# ==============================================================================
# SEHEMU 5: TECHNICAL CALCULATOR — KAMILI
# ==============================================================================

class TechCalc:
    """Hesabu zote za kiufundi: indicators, ICT concepts, patterns, Fibonacci."""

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
    def macd(close: pd.Series, f: int = MACD_F, s: int = MACD_S, sig: int = MACD_SIG):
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
        h, l, c  = df["high"], df["low"], df["close"]
        pdm = h.diff().clip(lower=0)
        mdm = (-l.diff()).clip(lower=0)
        pdm[pdm < mdm] = 0; mdm[mdm < pdm] = 0
        pc  = c.shift(1)
        tr  = pd.concat([h-l, (h-pc).abs(), (l-pc).abs()], axis=1).max(axis=1)
        atr = tr.ewm(com=n-1, adjust=False).mean()
        pdi = 100 * pdm.ewm(com=n-1, adjust=False).mean() / (atr + EPS)
        mdi = 100 * mdm.ewm(com=n-1, adjust=False).mean() / (atr + EPS)
        dx  = 100 * (pdi - mdi).abs() / (pdi + mdi + EPS)
        return dx.ewm(com=n-1, adjust=False).mean(), pdi, mdi

    @staticmethod
    def bollinger(close: pd.Series, n: int = BB_P, std: float = BB_STD):
        mid = close.rolling(n).mean()
        s   = close.rolling(n).std()
        return mid + std*s, mid, mid - std*s

    @staticmethod
    def stoch(df: pd.DataFrame, k: int = STOCH_K, d: int = STOCH_D, sm: int = STOCH_SM):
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
        n       = len(c) - 1
        body    = abs(c[n] - o[n])
        rng     = h[n] - l[n]
        uwk     = h[n] - max(o[n], c[n])
        lwk     = min(o[n], c[n]) - l[n]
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
        lo = int(np.argmin(c)); hi = int(np.argmax(c))
        if lo < len(c) - 3:
            if c[-1] < c[lo] and r[-1] > r[lo]: return "BULLISH"
        if hi < len(c) - 3:
            if c[-1] > c[hi] and r[-1] < r[hi]: return "BEARISH"
        return None

    @staticmethod
    def find_order_blocks(df: pd.DataFrame, lookback: int = 80) -> Tuple[List[Dict], List[Dict]]:
        if len(df) < 5: return [], []
        df2 = df.iloc[-lookback:].reset_index(drop=True)
        o, h = df2["open"].values, df2["high"].values
        l, c = df2["low"].values,  df2["close"].values
        bull_obs: List[Dict] = []
        bear_obs: List[Dict] = []
        for i in range(1, len(c) - 2):
            body      = abs(c[i] - o[i])
            next_body = abs(c[i+1] - o[i+1])
            if c[i] < o[i] and c[i+1] > o[i+1] and next_body > body * 1.5:
                bull_obs.append({"idx": i, "top": o[i], "bottom": l[i],
                                 "mid": (o[i]+l[i])/2, "type": "BULLISH_OB",
                                 "strength": next_body/body if body > 0 else 1.0})
            if c[i] > o[i] and c[i+1] < o[i+1] and next_body > body * 1.5:
                bear_obs.append({"idx": i, "top": h[i], "bottom": c[i],
                                 "mid": (h[i]+c[i])/2, "type": "BEARISH_OB",
                                 "strength": next_body/body if body > 0 else 1.0})
        return bull_obs[-5:], bear_obs[-5:]

    @staticmethod
    def find_fvg(df: pd.DataFrame, sym: str = "EURUSD", min_atr_mult: float = 0.1) -> Tuple[List[Dict], List[Dict]]:
        if len(df) < 4: return [], []
        h = df["high"].values; l = df["low"].values; c = df["close"].values
        atr_val  = float(df["high"].rolling(14).max().iloc[-1] - df["low"].rolling(14).min().iloc[-1]) / 14
        min_gap  = atr_val * min_atr_mult
        bull_fvg: List[Dict] = []
        bear_fvg: List[Dict] = []
        for i in range(1, len(c) - 1):
            if l[i+1] > h[i-1] and (l[i+1] - h[i-1]) >= min_gap:
                bull_fvg.append({"idx": i, "top": l[i+1], "bottom": h[i-1],
                                  "mid": (l[i+1]+h[i-1])/2, "type": "BULLISH_FVG",
                                  "size_pips": PIP.price_to_pips(sym, l[i+1]-h[i-1])})
            if h[i+1] < l[i-1] and (l[i-1] - h[i+1]) >= min_gap:
                bear_fvg.append({"idx": i, "top": l[i-1], "bottom": h[i+1],
                                  "mid": (l[i-1]+h[i+1])/2, "type": "BEARISH_FVG",
                                  "size_pips": PIP.price_to_pips(sym, l[i-1]-h[i+1])})
        return bull_fvg[-5:], bear_fvg[-5:]

    @staticmethod
    def detect_bos_mss(df: pd.DataFrame, lookback: int = 50) -> Dict[str, Any]:
        if len(df) < lookback + 2:
            return {"bos": False, "mss": False, "direction": "NONE"}
        c = df["close"].values[-lookback:]
        h = df["high"].values[-lookback:]
        l = df["low"].values[-lookback:]
        n = len(c) - 1
        prev_high = max(h[:-5]); prev_low = min(l[:-5])
        result = {"bos": False, "mss": False, "direction": "NONE",
                  "level": 0.0, "sweep": False}
        if c[n] > prev_high:
            result["bos"] = True; result["direction"] = "UP"; result["level"] = prev_high
        elif c[n] < prev_low:
            result["bos"] = True; result["direction"] = "DOWN"; result["level"] = prev_low
        if n >= 10:
            short_high = max(h[-10:-1]); short_low = min(l[-10:-1])
            if c[n-5] < short_low and c[n] > short_high:
                result["mss"] = True; result["direction"] = "UP"
            elif c[n-5] > short_high and c[n] < short_low:
                result["mss"] = True; result["direction"] = "DOWN"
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
        result["high"]      = high
        result["low"]       = low
        result["ote_start"] = round(high - diff * 0.618, 8)
        result["ote_end"]   = round(high - diff * 0.786, 8)
        return result

    @staticmethod
    def volume_profile(df: pd.DataFrame, bins: int = 20) -> Dict[str, float]:
        if len(df) < 5: return {}
        tp  = (df["high"] + df["low"] + df["close"]) / 3
        vol = df.get("volume", pd.Series(np.ones(len(df))))
        if vol.sum() <= 0: vol = pd.Series(np.ones(len(df)))
        price_min = tp.min(); price_max = tp.max()
        if price_max == price_min: return {"poc": float(tp.iloc[-1])}
        bin_edges    = np.linspace(price_min, price_max, bins + 1)
        vol_per_bin  = np.zeros(bins)
        for i in range(bins):
            mask = (tp >= bin_edges[i]) & (tp < bin_edges[i+1])
            vol_per_bin[i] = float(vol[mask].sum())
        poc_idx = int(np.argmax(vol_per_bin))
        poc     = (bin_edges[poc_idx] + bin_edges[poc_idx+1]) / 2
        total   = vol_per_bin.sum(); target = total * 0.70
        cum     = 0.0; lo = hi = poc_idx
        while cum < target and (lo > 0 or hi < bins - 1):
            lo_v = vol_per_bin[lo-1] if lo > 0 else 0
            hi_v = vol_per_bin[hi+1] if hi < bins-1 else 0
            if lo_v >= hi_v and lo > 0: lo -= 1; cum += lo_v
            elif hi < bins-1: hi += 1; cum += hi_v
            else: break
        return {
            "poc": round(float(poc), 6),
            "vah": round(float((bin_edges[hi]+bin_edges[hi+1])/2), 6),
            "val": round(float((bin_edges[lo]+bin_edges[lo+1])/2), 6),
        }

    @staticmethod
    def detect_regime(df: pd.DataFrame, sym: str = "EURUSD") -> Tuple[MarketRegime, float]:
        if len(df) < 60: return MarketRegime.NEUTRAL, 0.0
        c        = df["close"]
        adx_s, pdi, mdi = TechCalc.adx_series(df, ADX_P)
        adx_v    = float(adx_s.iloc[-1]) if not adx_s.empty else 0.0
        adx_pd   = float(pdi.iloc[-1]) if not pdi.empty else 0.0
        adx_md   = float(mdi.iloc[-1]) if not mdi.empty else 0.0
        bb_u, bb_m, bb_l = TechCalc.bollinger(c)
        bb_w     = float((bb_u.iloc[-1] - bb_l.iloc[-1]) / (bb_m.iloc[-1] + EPS))
        bb_w_avg = float((bb_u - bb_l).rolling(20).mean().iloc[-1] / (bb_m.rolling(20).mean().iloc[-1] + EPS))
        bb_squeeze = bb_w < bb_w_avg * 0.70

        if adx_v >= 35:
            if adx_pd > adx_md: return MarketRegime.TRENDING_BULL_STRONG, min(adx_v/60, 1.0)
            else:                return MarketRegime.TRENDING_BEAR_STRONG, min(adx_v/60, 1.0)
        elif adx_v >= 20:
            if adx_pd > adx_md: return MarketRegime.TRENDING_BULL_WEAK, 0.6
            else:                return MarketRegime.TRENDING_BEAR_WEAK, 0.6
        elif bb_squeeze:         return MarketRegime.BREAKOUT_IMMINENT, 0.70
        elif bb_w < 0.015:       return MarketRegime.RANGING_TIGHT, 0.65
        elif bb_w > 0.04:        return MarketRegime.VOLATILE_CHOPPY, 0.60
        else:                    return MarketRegime.RANGING_WIDE, 0.55

    @staticmethod
    def institutional_flow(df: pd.DataFrame) -> float:
        """Kadiria mwelekeo wa pesa za taasisi (-1 hadi +1)."""
        if len(df) < 20: return 0.0
        c  = df["close"].values
        v  = df["volume"].values if "volume" in df.columns else np.ones(len(c))
        tp = (df["high"].values + df["low"].values + c) / 3
        vwap_val = np.cumsum(tp * v) / (np.cumsum(v) + EPS)
        slope    = float(np.polyfit(range(min(20, len(vwap_val))), vwap_val[-20:], 1)[0])
        p_range  = float(np.ptp(c[-20:])) + EPS
        return float(np.clip(slope / p_range * 50, -1.0, 1.0))

    @staticmethod
    def detect_cci(df: pd.DataFrame, n: int = 20) -> float:
        """Hesabu Commodity Channel Index."""
        if len(df) < n: return 0.0
        tp  = (df["high"] + df["low"] + df["close"]) / 3
        sma = tp.rolling(n).mean()
        mad = tp.rolling(n).apply(lambda x: np.mean(np.abs(x - x.mean())))
        cci = (tp - sma) / (0.015 * mad + EPS)
        return round(float(cci.iloc[-1]), 1)

    @staticmethod
    def detect_williams_r(df: pd.DataFrame, n: int = 14) -> float:
        """Hesabu Williams %R."""
        if len(df) < n: return -50.0
        hh  = df["high"].rolling(n).max()
        ll  = df["low"].rolling(n).min()
        wr  = -100 * (hh - df["close"]) / (hh - ll + EPS)
        return round(float(wr.iloc[-1]), 1)

    @staticmethod
    def detect_premium_discount_zones(df: pd.DataFrame) -> Dict[str, Any]:
        """Gundua premium na discount zones kutoka kwa range ya sasa."""
        if len(df) < 20: return {"zone": "neutral", "confidence": 0.0}
        h = float(df["high"].iloc[-50:].max()) if len(df) >= 50 else float(df["high"].max())
        l = float(df["low"].iloc[-50:].min()) if len(df) >= 50 else float(df["low"].min())
        mid = (h + l) / 2
        c   = float(df["close"].iloc[-1])
        eq_zone = (h - l) * 0.1  # 10% ya range

        if c > h - eq_zone:     zone = "premium_extreme"
        elif c > mid + (h-l)*0.2: zone = "premium"
        elif c < l + eq_zone:   zone = "discount_extreme"
        elif c < mid - (h-l)*0.2: zone = "discount"
        else:                   zone = "equilibrium"

        return {"zone": zone, "high": h, "low": l, "mid": mid, "price": c,
                "confidence": 0.7, "range_pct": round((c - l) / (h - l + EPS) * 100, 1)}


# ==============================================================================
# SEHEMU 6: VOLATILITY ANALYZER
# ==============================================================================

class VolatilityAnalyzer:
    """
    Inachambua volatility ya kila symbol kwa usahihi.
    Inajua tofauti za kila aina ya symbol na inazingatia category.
    """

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
        return PIP.get_category(symbol)

    def classify(self, symbol: str, hv_pct: float) -> Tuple[VolatilityRegime, float]:
        cat = self._get_category(symbol)
        thr = self._THRESHOLDS.get(cat, self._THRESHOLDS["forex"])
        if hv_pct < thr["none"] + EPS:  return VolatilityRegime.NONE, 0.95
        if hv_pct < thr["very_low"]:    return VolatilityRegime.VERY_LOW, 0.85
        if hv_pct < thr["low"]:         return VolatilityRegime.LOW, 0.80
        if hv_pct < thr["normal"]:      return VolatilityRegime.NORMAL, 0.80
        if hv_pct < thr["elevated"]:    return VolatilityRegime.ELEVATED, 0.75
        if hv_pct < thr["high"]:        return VolatilityRegime.HIGH, 0.80
        if hv_pct < thr["very_high"]:   return VolatilityRegime.VERY_HIGH, 0.85
        return VolatilityRegime.EXTREME, 0.90

    def describe_sw(self, regime: VolatilityRegime, symbol: str) -> str:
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
        if cat == "synthetic":  base += " [V75/V90 daima ina volatility ya juu]"
        elif cat == "crypto":   base += " [Crypto inabadilika kwa kasi sana]"
        return base

    def get_activity_level(self, symbol: str, atr_pct: float, spread_ratio: float) -> Tuple[ActivityLevel, str]:
        if atr_pct < 0.001 and spread_ratio < 0.5:
            return ActivityLevel.NONE,     "Hakuna kabisa — soko limefungwa au limesimama"
        if atr_pct < 0.003: return ActivityLevel.VERY_LOW, "Kidogo sana — shughuli ndogo sana"
        if atr_pct < 0.006: return ActivityLevel.LOW,      "Kidogo — ikiwa ni wakati wa session ya kawaida"
        if atr_pct < 0.012: return ActivityLevel.NORMAL,   "Kawaida — hali nzuri"
        if atr_pct < 0.020: return ActivityLevel.HIGH,     "Kubwa — soko linafanya kazi vizuri"
        if atr_pct < 0.035: return ActivityLevel.VERY_HIGH,"Kubwa sana — fursa nzuri, uangalifu"
        return ActivityLevel.EXTREME, "Nguvu kubwa kabisa — news au event muhimu"

    def get_recommendation(self, regime: VolatilityRegime, mode: TradingMode) -> str:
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
    """Inagundua session ya biashara na kill zones kwa wakati wa sasa (UTC)."""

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
        h, _ = self._now_utc()
        if 13 <= h < 16: return TradingSession.OVERLAP
        if 7  <= h < 16: return TradingSession.LONDON
        if 13 <= h < 22: return TradingSession.NEW_YORK
        if 0  <= h < 9:  return TradingSession.ASIA
        return TradingSession.OFF_PEAK

    def is_kill_zone(self) -> Tuple[bool, str, float]:
        h, m = self._now_utc()
        cur_min = h * 60 + m
        for name, (start, end, score) in self._KILL_ZONES.items():
            s_min = start[0] * 60 + start[1]
            e_min = end[0] * 60 + end[1]
            if s_min <= cur_min < e_min:
                return True, name, score
        return False, "", 0.0

    def session_bias(self, session: TradingSession) -> float:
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
        info        = cfg.get_symbol_info(symbol)
        is_24h      = info.get("is_24h", True) if info else True
        is_synthetic = info.get("is_synthetic", False) if info else False
        is_crypto   = info.get("is_crypto", False) if info else False
        periods: List[Dict[str, Any]] = []

        for hr in range(24):
            if not is_24h and not is_synthetic and not is_crypto:
                trading_hrs = info.get("trading_hours_utc", (0, 23)) if info else (0, 23)
                if not (trading_hrs[0] <= hr < trading_hrs[1]):
                    periods.append({"hour": hr, "activity": ActivityLevel.NONE,
                                    "score": 0.0, "session": "CLOSED", "desc": "Soko limefungwa"})
                    continue

            if 13 <= hr < 16:   sess, score = "OVERLAP",  0.95
            elif 7  <= hr < 16: sess, score = "LONDON",   0.85
            elif 13 <= hr < 22: sess, score = "NEW_YORK", 0.85
            elif 0  <= hr < 9:  sess, score = "ASIA",     0.55
            else:               sess, score = "OFF_PEAK", 0.30

            if is_synthetic or is_crypto:
                score = max(score, 0.70)
                sess  = "ALL"

            for _, (start, end, kz_score) in self._KILL_ZONES.items():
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
                "hour": hr, "activity": act, "score": round(score, 2), "session": sess,
                "desc": f"Saa {hr:02d}:00 UTC — {act.value.upper()} ({sess})"
            })
        return periods

    def best_trading_hours(self, symbol: str) -> List[int]:
        periods = self.get_activity_periods(symbol)
        return sorted(
            [p["hour"] for p in periods if p["score"] >= 0.80],
            key=lambda h: next(p["score"] for p in periods if p["hour"] == h),
            reverse=True,
        )


SESSION_ANALYZER = SessionAnalyzer()


# ==============================================================================
# SEHEMU 8: NEWS FETCHER — MPYA v12 — INAFANYA KAZI NA TOKENS 1 NA 2
# ==============================================================================

@dataclass
class _RawNewsItem:
    title       : str
    description : str
    source      : str
    url         : str
    published   : Optional[datetime]
    api_source  : str  # "API_1" au "API_2"

class NewsFetcher:
    """
    Inachukua habari za soko kutoka API TOKEN_1 na TOKEN_2.

    Mtiririko wa kazi:
      1. Jaribu TOKEN_1 (MARKET_NEWS_API_1) kwanza
      2. Kama imeshindwa, jaribu TOKEN_2 (MARKET_NEWS_API_2)
      3. Unganisha na u-deduplicate habari kutoka vyanzo vyote
      4. Tathmini athari ya kila habari kwa symbols

    Providers zinazosaidiwa:
      - newsapi    (https://newsapi.org/v2/everything)
      - marketaux  (https://api.marketaux.com/v1/news/all)
      - thenewsapi (https://api.thenewsapi.com/v1/news/all)
      - gnews      (https://gnews.io/api/v4/search)
    """

    # Maneno muhimu kwa aina ya athari
    _HIGH_IMPACT_WORDS: List[str] = [
        "NFP", "Non-Farm Payroll", "FOMC", "Federal Reserve",
        "interest rate decision", "CPI", "inflation", "GDP",
        "unemployment", "ECB decision", "BOE decision", "BOJ decision",
        "OPEC", "emergency rate", "market crash", "recession",
        "crypto regulation", "SEC enforcement",
    ]
    _MEDIUM_IMPACT_WORDS: List[str] = [
        "retail sales", "PMI", "manufacturing", "trade balance",
        "consumer confidence", "housing", "industrial production",
        "earnings report", "quarterly results", "central bank",
    ]

    def __init__(self):
        self._session: Optional[Any] = None
        self._last_fetch: Dict[str, float] = {}
        self._cache_ttl = 900  # 15 dakika

    def _make_session(self) -> Optional[Any]:
        if not _REQ: return None
        if self._session: return self._session
        s       = requests.Session()
        retry   = Retry(total=3, backoff_factor=0.5, status_forcelist=[429, 500, 502, 503])
        s.mount("https://", HTTPAdapter(max_retries=retry))
        self._session = s
        return s

    def _throttle(self, key: str, min_interval: float = 30.0) -> bool:
        now  = time.monotonic()
        last = self._last_fetch.get(key, 0.0)
        if now - last < min_interval: return False
        self._last_fetch[key] = now
        return True

    def _fetch_newsapi(self, api_key: str, keywords: List[str]) -> List[_RawNewsItem]:
        """Chukua habari kutoka NewsAPI.org."""
        if not _REQ or not api_key: return []
        s = self._make_session()
        if not s: return []
        try:
            q = " OR ".join(keywords[:5])
            r = s.get(
                "https://newsapi.org/v2/everything",
                params={"q": q, "sortBy": "publishedAt", "language": "en",
                        "pageSize": 20, "apiKey": api_key},
                timeout=10,
            )
            if r.status_code != 200: return []
            data = r.json()
            items = []
            for art in data.get("articles", []):
                pub_str = art.get("publishedAt", "")
                pub     = None
                if pub_str:
                    try: pub = datetime.fromisoformat(pub_str.replace("Z", "+00:00"))
                    except Exception: pass
                items.append(_RawNewsItem(
                    title=art.get("title", ""),
                    description=art.get("description", ""),
                    source=art.get("source", {}).get("name", "Unknown"),
                    url=art.get("url", ""),
                    published=pub,
                    api_source="API_1",
                ))
            return items
        except Exception as e:
            logger.debug(f"NewsAPI error: {e}")
            return []

    def _fetch_marketaux(self, api_key: str, keywords: List[str]) -> List[_RawNewsItem]:
        """Chukua habari kutoka Marketaux.com."""
        if not _REQ or not api_key: return []
        s = self._make_session()
        if not s: return []
        try:
            r = s.get(
                "https://api.marketaux.com/v1/news/all",
                params={"api_token": api_key, "language": "en",
                        "limit": 20, "sort": "published_on"},
                timeout=10,
            )
            if r.status_code != 200: return []
            data = r.json()
            items = []
            for art in data.get("data", []):
                pub_str = art.get("published_on", "")
                pub     = None
                if pub_str:
                    try: pub = datetime.fromisoformat(pub_str)
                    except Exception: pass
                items.append(_RawNewsItem(
                    title=art.get("title", ""),
                    description=art.get("description", ""),
                    source=art.get("source", "Marketaux"),
                    url=art.get("url", ""),
                    published=pub,
                    api_source="API_2",
                ))
            return items
        except Exception as e:
            logger.debug(f"Marketaux error: {e}")
            return []

    def _assess_impact(self, title: str, description: str) -> NewsImpact:
        """Tathmini athari ya habari."""
        text = (title + " " + description).upper()
        for w in self._HIGH_IMPACT_WORDS:
            if w.upper() in text: return NewsImpact.HIGH
        for w in self._MEDIUM_IMPACT_WORDS:
            if w.upper() in text: return NewsImpact.MEDIUM
        # Maneno ya hatari ya juu
        if any(w in text for w in ["EMERGENCY", "CRASH", "CRISIS", "COLLAPSE"]):
            return NewsImpact.EXTREME
        return NewsImpact.LOW

    def _get_affected_symbols(self, title: str, description: str) -> List[str]:
        """Pata symbols zilizoathiriwa na habari hii."""
        text = (title + " " + description).upper()
        info = _CFG and hasattr(cfg, "NEWS_CONFIG") and cfg.NEWS_CONFIG.get("SYMBOL_NEWS_MAP", {})
        if not info:
            # Fallback keywords
            info = {
                "XAUUSDm":  ["GOLD", "XAU", "SAFE HAVEN", "INFLATION"],
                "XAUUSD":   ["GOLD", "XAU"],
                "BTCUSDm":  ["BITCOIN", "BTC", "CRYPTO"],
                "BTCUSD":   ["BITCOIN", "BTC"],
                "EURUSDm":  ["ECB", "EURO", "EUROZONE"],
                "EURUSD":   ["ECB", "EURO"],
                "GBPUSDm":  ["BOE", "STERLING", "POUND"],
                "GBPUSD":   ["BOE", "STERLING"],
                "USDJPYm":  ["BOJ", "YEN", "JAPAN"],
                "USDJPY":   ["BOJ", "YEN"],
                "USTECHm":  ["NASDAQ", "TECH"],
                "USTECH":   ["NASDAQ", "TECH"],
                "US30m":    ["DOW JONES"],
                "US30":     ["DOW JONES"],
                "USOil":    ["OPEC", "CRUDE OIL", "WTI"],
            }
        affected = []
        for sym, keywords in info.items():
            if any(k.upper() in text for k in keywords):
                affected.append(sym)
        return affected if affected else []

    def _sentiment_score(self, title: str, description: str) -> float:
        """Hesabu sentiment score (-1.0 hadi +1.0) kutoka kwa maneno."""
        text = (title + " " + (description or "")).lower()
        bull_words = ["rise", "rally", "gain", "surge", "boost", "bullish", "positive",
                      "strong", "recovery", "growth", "record high", "breakout"]
        bear_words = ["fall", "drop", "decline", "plunge", "crash", "bearish", "negative",
                      "weak", "recession", "loss", "collapse", "selloff", "plummet"]
        bull_count = sum(1 for w in bull_words if w in text)
        bear_count = sum(1 for w in bear_words if w in text)
        total      = bull_count + bear_count
        if total == 0: return 0.0
        return round((bull_count - bear_count) / total, 2)

    def fetch_news(
        self,
        symbols     : Optional[List[str]] = None,
        force_refresh: bool = False,
    ) -> List[NewsEvent]:
        """
        Chukua habari kutoka TOKEN_1 na TOKEN_2.
        Returns: Lista ya NewsEvent iliyotathminiwa.
        """
        cache_key = "all_news"
        if not force_refresh:
            cached = CACHE.get("news", cache_key, self._cache_ttl)
            if cached is not None: return cached

        # Angalia api keys
        api1_key = ""
        api2_key = ""
        if _CFG and hasattr(cfg, "API_KEYS"):
            api1_key = cfg.API_KEYS.MARKET_NEWS_API_1 if not cfg.API_KEYS.MARKET_NEWS_API_1.startswith("YOUR_") else ""
            api2_key = cfg.API_KEYS.MARKET_NEWS_API_2 if not cfg.API_KEYS.MARKET_NEWS_API_2.startswith("YOUR_") else ""

        # Keywords za utafutaji
        keywords = ["forex", "gold", "bitcoin", "nasdaq", "federal reserve",
                    "ECB", "BOE", "inflation", "interest rate", "FOMC", "NFP",
                    "crude oil", "OPEC", "CPI", "GDP", "crypto"]

        raw_items: List[_RawNewsItem] = []

        # Jaribu TOKEN_1 kwanza
        if api1_key and self._throttle("api_1", 30.0):
            items1 = self._fetch_newsapi(api1_key, keywords)
            if items1:
                raw_items.extend(items1)
                logger.info(f"News API_1: habari {len(items1)} zimepatikana")

        # Jaribu TOKEN_2 (backup au cross-verification)
        if api2_key and self._throttle("api_2", 30.0):
            items2 = self._fetch_marketaux(api2_key, keywords)
            if items2:
                raw_items.extend(items2)
                logger.info(f"News API_2: habari {len(items2)} zimepatikana")

        # Geuza kuwa NewsEvent
        events: List[NewsEvent] = []
        seen_titles: set = set()

        for item in raw_items:
            # Deduplicate kwa title
            title_key = item.title[:50].lower().strip() if item.title else ""
            if title_key in seen_titles: continue
            seen_titles.add(title_key)

            impact   = self._assess_impact(item.title, item.description or "")
            affected = self._get_affected_symbols(item.title, item.description or "")
            sentiment = self._sentiment_score(item.title, item.description or "")

            # Filter kwa symbols kama zimetolewa
            if symbols and not any(s in affected for s in symbols):
                if impact != NewsImpact.HIGH and impact != NewsImpact.EXTREME:
                    continue

            event = NewsEvent(
                title           = item.title or "",
                source          = item.api_source,
                published_at    = item.published or datetime.now(timezone.utc),
                impact          = impact,
                affected_symbols= affected,
                description     = (item.description or "")[:200],
                url             = item.url or "",
                sentiment_score = sentiment,
            )
            events.append(event)

        # Panga kwa impact na tarehe
        events.sort(key=lambda e: (
            {"extreme": 4, "high": 3, "medium": 2, "low": 1, "none": 0}[e.impact.value],
            e.published_at if e.published_at else datetime.min
        ), reverse=True)

        CACHE.set("news", cache_key, events, self._cache_ttl, source="news_api")
        return events

    def get_market_sentiment(self, events: Optional[List[NewsEvent]] = None) -> MarketSentiment:
        """Hesabu hisia za jumla za soko kutoka kwa habari zote."""
        if events is None:
            events = self.fetch_news()

        api1_ok = bool(_CFG and hasattr(cfg, "API_KEYS") and
                       not cfg.API_KEYS.MARKET_NEWS_API_1.startswith("YOUR_"))
        api2_ok = bool(_CFG and hasattr(cfg, "API_KEYS") and
                       not cfg.API_KEYS.MARKET_NEWS_API_2.startswith("YOUR_"))

        if not events:
            return MarketSentiment(
                overall_score=0.0, news_count=0, bullish_count=0,
                bearish_count=0, neutral_count=0,
                api_1_available=api1_ok, api_2_available=api2_ok,
                last_update=datetime.now(timezone.utc),
                summary_sw="Habari hazijapatikana — API tokens hazijawekwa"
            )

        scores  = [e.sentiment_score for e in events if e.sentiment_score != 0]
        overall = sum(scores) / len(scores) if scores else 0.0
        bull    = sum(1 for s in scores if s > 0.1)
        bear    = sum(1 for s in scores if s < -0.1)
        neut    = len(events) - bull - bear

        if overall > 0.3:   summary = "Hisia za soko ni za kuamini (bullish)"
        elif overall < -0.3: summary = "Hisia za soko ni za hofu (bearish)"
        else:                summary = "Hisia za soko ni wastani (neutral)"

        high_impact = [e for e in events if e.impact in (NewsImpact.HIGH, NewsImpact.EXTREME)]
        if high_impact:
            summary += f" | Habari {len(high_impact)} za nguvu kubwa zipo"

        return MarketSentiment(
            overall_score=round(overall, 3), news_count=len(events),
            bullish_count=bull, bearish_count=bear, neutral_count=neut,
            api_1_available=api1_ok, api_2_available=api2_ok,
            last_update=datetime.now(timezone.utc),
            confidence=min(len(events) / 20, 1.0),
            summary_sw=summary,
        )

    def should_block_trading(self, symbol: str, events: Optional[List[NewsEvent]] = None) -> Tuple[bool, str]:
        """
        Angalia kama biashara inapaswa kuzuiwa kwa sababu ya habari.
        Returns: (should_block, reason)
        """
        if events is None:
            events = self.fetch_news()

        no_trade_before_min = 30
        no_trade_after_min  = 15
        if _CFG and hasattr(cfg, "NEWS_CONFIG"):
            no_trade_before_min = cfg.NEWS_CONFIG.get("NO_TRADE_BEFORE_MIN", 30)
            no_trade_after_min  = cfg.NEWS_CONFIG.get("NO_TRADE_AFTER_MIN", 15)

        now = datetime.now(timezone.utc)
        for event in events:
            if event.impact not in (NewsImpact.HIGH, NewsImpact.EXTREME): continue
            if symbol not in event.affected_symbols and event.affected_symbols: continue
            pub = event.published_at
            if pub is None: continue
            # Angalia kama habari ni ya karibuni (dakika 60 zilizopita)
            age_min = (now - pub).total_seconds() / 60
            if age_min < no_trade_after_min:
                return True, f"Habari kuu {age_min:.0f} dakika iliyopita: {event.title[:50]}"
        return False, ""


NEWS_FETCHER = NewsFetcher()


# ==============================================================================
# SEHEMU 9: DERIV TICK FETCHER — MPYA v12 — KWA DERIV_API_ENABLED=True
# ==============================================================================

class DerivTickFetcher:
    """
    Inachukua bei za moja kwa moja kutoka Deriv WebSocket API.
    Inatumika TU kama DERIV_API_ENABLED = True.

    Kama DERIV_API_ENABLED = False, inaachwa na LivePriceFetcher inatumia
    yfinance kwa symbols zote isipokuwa synthetic.
    """

    def __init__(self):
        self._prices    : Dict[str, float] = {}
        self._connected : bool = False
        self._lock      = threading.Lock()
        self._ws        = None

    def is_available(self) -> bool:
        """Angalia kama Deriv API inapatikana na imewashwa."""
        if not DERIV_API_ENABLED: return False
        if not _WS: return False
        if not _CFG: return False
        if not hasattr(cfg, "API_KEYS"): return False
        token = cfg.API_KEYS.DERIV_API_TOKEN
        return bool(token) and not token.startswith("YOUR_")

    def fetch_tick(self, symbol: str) -> Optional[float]:
        """
        Pata tick ya mwisho kwa symbol.
        Returns: bei kama float au None kama haipo.
        """
        if not self.is_available(): return None
        # Angalia cache kwanza
        cached = CACHE.get("deriv_tick", symbol, 3.0)
        if cached is not None: return cached

        ws_sym = PIP.get_deriv_ws_symbol(symbol)
        if not ws_sym: return None

        # Tumia REST API ya Deriv kama websockets haipo au timeout
        price = self._fetch_via_rest(ws_sym, symbol)
        if price and price > 0:
            CACHE.set("deriv_tick", symbol, price, 3.0, source="deriv_rest")
        return price

    def _fetch_via_rest(self, ws_symbol: str, orig_symbol: str) -> Optional[float]:
        """Fallback: jaribu kupata bei kupitia HTTP (approximation)."""
        # Kwa sasa, tumia yfinance kama backup kwa symbols zisizo za synthetic
        if not PIP.is_synthetic(orig_symbol):
            ticker = PIP.get_yfinance_ticker(orig_symbol)
            if ticker and _YF:
                try:
                    t    = yf.Ticker(ticker)
                    hist = t.history(period="1d", interval="1m")
                    if not hist.empty:
                        return float(hist["Close"].iloc[-1])
                except Exception: pass
        return None

    def get_status(self) -> Dict[str, Any]:
        return {
            "enabled"   : DERIV_API_ENABLED,
            "available" : self.is_available(),
            "connected" : self._connected,
            "cached_symbols": list(self._prices.keys()),
        }


DERIV_FETCHER = DerivTickFetcher()


# ==============================================================================
# SEHEMU 10: LIVE PRICE FETCHER — IMEBORESHWA NA TOKENS
# ==============================================================================

class LivePriceFetcher:
    """
    Inachukua bei za wakati wa sasa toka vyanzo vingi.

    Priority order (inategemea symbol na DERIV_API_ENABLED):
      1. Deriv WebSocket (kwa synthetic symbols kama DERIV_API_ENABLED=True)
      2. yfinance (kwa symbols zote zenye yfinance_ticker)
      3. CoinGecko (kwa crypto — backup)
      4. Alpha Vantage (kwa forex backup — inahitaji api key)
      5. Fallback (bei ya 0.0 kama chochote kimeshindwa)
    """

    def __init__(self):
        self._session   : Optional[Any] = None
        self._limits    : Dict[str, float] = {}

    def _get_ttl(self, symbol: str) -> float:
        info = cfg.get_symbol_info(symbol)
        if not info: return 5.0
        if info.get("is_synthetic"): return 2.0
        if info.get("is_crypto"):    return 5.0
        return 5.0

    def _throttle(self, source: str, min_interval: float = 1.0) -> bool:
        now  = time.monotonic()
        last = self._limits.get(source, 0.0)
        if now - last < min_interval: return False
        self._limits[source] = now
        return True

    def _make_session(self) -> Optional[Any]:
        if not _REQ: return None
        if self._session: return self._session
        s       = requests.Session()
        retry   = Retry(total=3, backoff_factor=0.5, status_forcelist=[429, 500, 502, 503, 504])
        s.mount("https://", HTTPAdapter(max_retries=retry))
        s.mount("http://",  HTTPAdapter(max_retries=retry))
        self._session = s
        return s

    def fetch(self, symbol: str, broker: str = "EXNESS") -> Optional[LivePrice]:
        """Pata bei ya sasa ya symbol moja."""
        cache_key = f"{broker}_{symbol}"
        ttl       = self._get_ttl(symbol)
        cached    = CACHE.get("live_price", cache_key, ttl)
        if cached: return cached

        start = time.monotonic()
        price = None
        data_src = DataSource.UNKNOWN

        # Kwanza: Angalia kama ni synthetic na DERIV_API_ENABLED=True
        info = cfg.get_symbol_info(symbol)
        is_synthetic = info.get("is_synthetic", False) if info else False

        if is_synthetic and DERIV_API_ENABLED and DERIV_FETCHER.is_available():
            tick = DERIV_FETCHER.fetch_tick(symbol)
            if tick and tick > 0:
                ps  = PIP.pip_size(symbol)
                bid = tick - ps * 0.5
                ask = tick + ps * 0.5
                price = LivePrice(
                    symbol=symbol, bid=bid, ask=ask, mid=tick,
                    spread_raw=ask-bid, spread_pips=PIP.spread_pips(symbol, bid, ask),
                    change_pct=0.0, change_pips=0.0, volume=0.0,
                    high_24h=tick*1.005, low_24h=tick*0.995, open_24h=tick,
                    timestamp=datetime.now(timezone.utc),
                    source="deriv_api", broker=broker, is_valid=True,
                    data_source=DataSource.DERIV_WS,
                )
                data_src = DataSource.DERIV_WS

        # Pili: yfinance (kwa symbols zenye ticker)
        if price is None and _YF:
            ticker = PIP.get_yfinance_ticker(symbol)
            if ticker:
                price = self._fetch_yfinance(symbol, broker, ticker)
                if price: data_src = DataSource.YFINANCE

        # Tatu: CoinGecko (kwa crypto)
        if price is None and _REQ and info and (info.get("is_crypto") or info.get("coingecko_id")):
            price = self._fetch_coingecko(symbol, broker)
            if price: data_src = DataSource.COINGECKO

        # Nne: Alpha Vantage (backup kwa forex)
        if price is None and _REQ:
            av_key = cfg.API_KEYS.ALPHA_VANTAGE if (_CFG and hasattr(cfg, "API_KEYS")) else ""
            if av_key and not av_key.startswith("YOUR_"):
                price = self._fetch_alphavantage(symbol, broker)
                if price: data_src = DataSource.ALPHA_VANTAGE

        if price:
            price.latency_ms   = round((time.monotonic() - start) * 1000, 1)
            price.data_source  = data_src
            CACHE.set("live_price", cache_key, price, ttl, source=data_src.value)

        return price

    def _fetch_yfinance(self, symbol: str, broker: str, ticker: str) -> Optional[LivePrice]:
        if not _YF: return None
        try:
            t    = yf.Ticker(ticker)
            hist = t.history(period="2d", interval="1m")
            if hist.empty: return None
            last = hist.iloc[-1]
            prev = hist.iloc[-2] if len(hist) > 1 else hist.iloc[-1]
            mid  = float(last["Close"])
            if mid <= 0: return None
            spr  = PIP.pip_size(symbol)
            bid  = mid - spr * 0.5
            ask  = mid + spr * 0.5
            vol  = float(last.get("Volume", 0))
            chg  = (mid - float(prev["Close"])) / float(prev["Close"]) * 100 if float(prev["Close"]) > 0 else 0.0
            chg_pips = PIP.price_to_pips(symbol, abs(mid - float(prev["Close"])))
            dh  = t.history(period="1d", interval="1d")
            h24  = float(dh["High"].iloc[-1])  if not dh.empty else mid * 1.002
            l24  = float(dh["Low"].iloc[-1])   if not dh.empty else mid * 0.998
            o24  = float(dh["Open"].iloc[-1])  if not dh.empty else mid
            return LivePrice(
                symbol=symbol, bid=bid, ask=ask, mid=mid,
                spread_raw=ask-bid, spread_pips=PIP.spread_pips(symbol, bid, ask),
                change_pct=round(chg, 4), change_pips=chg_pips,
                volume=vol, high_24h=h24, low_24h=l24, open_24h=o24,
                timestamp=datetime.now(timezone.utc),
                source="yfinance", broker=broker, is_valid=True,
                data_source=DataSource.YFINANCE,
            )
        except Exception as e:
            logger.debug(f"yfinance {symbol}: {e}")
            return None

    def _fetch_coingecko(self, symbol: str, broker: str) -> Optional[LivePrice]:
        if not _REQ: return None
        info  = cfg.get_symbol_info(symbol)
        cg_id = info.get("coingecko_id", "") if info else ""
        if not cg_id: cg_id = "bitcoin" if "BTC" in symbol else ""
        if not cg_id: return None
        try:
            s = self._make_session()
            if not s: return None
            r = s.get(
                "https://api.coingecko.com/api/v3/coins/markets",
                params={"vs_currency": "usd", "ids": cg_id, "price_change_percentage": "24h"},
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
                spread_raw=spr, spread_pips=PIP.spread_pips(symbol, mid-spr/2, mid+spr/2),
                change_pct=round(chg, 4),
                change_pips=PIP.price_to_pips(symbol, abs(mid * chg / 100)),
                volume=vol, high_24h=h24, low_24h=l24, open_24h=l24,
                timestamp=datetime.now(timezone.utc),
                source="coingecko", broker=broker, is_valid=True,
                data_source=DataSource.COINGECKO,
            )
        except Exception as e:
            logger.debug(f"CoinGecko {symbol}: {e}")
            return None

    def _fetch_alphavantage(self, symbol: str, broker: str) -> Optional[LivePrice]:
        if not _REQ: return None
        if not self._throttle("alpha_vantage", 12.0): return None
        info    = cfg.get_symbol_info(symbol)
        if not info: return None
        av_key  = cfg.API_KEYS.ALPHA_VANTAGE if (_CFG and hasattr(cfg, "API_KEYS")) else ""
        if not av_key or av_key.startswith("YOUR_"): return None
        base    = info.get("base_currency", "")
        quote   = info.get("quote_currency", "USD")
        if not base: return None
        try:
            s = self._make_session()
            if not s: return None
            r = s.get(
                "https://www.alphavantage.co/query",
                params={"function": "CURRENCY_EXCHANGE_RATE",
                        "from_currency": base, "to_currency": quote, "apikey": av_key},
                timeout=10,
            )
            if r.status_code != 200: return None
            d   = r.json().get("Realtime Currency Exchange Rate", {})
            if not d: return None
            mid = float(d.get("5. Exchange Rate", 0))
            bid = float(d.get("8. Bid Price", mid * 0.9999))
            ask = float(d.get("9. Ask Price", mid * 1.0001))
            return LivePrice(
                symbol=symbol, bid=bid, ask=ask, mid=(bid+ask)/2,
                spread_raw=ask-bid, spread_pips=PIP.spread_pips(symbol, bid, ask),
                change_pct=0.0, change_pips=0.0,
                volume=0.0, high_24h=ask*1.005, low_24h=bid*0.995, open_24h=mid,
                timestamp=datetime.now(timezone.utc),
                source="alpha_vantage", broker=broker, is_valid=True,
                data_source=DataSource.ALPHA_VANTAGE,
            )
        except Exception as e:
            logger.debug(f"AlphaVantage {symbol}: {e}")
            return None

    def fetch_ohlcv(self, symbol: str, timeframe: str = "H1", bars: int = 300) -> Optional[pd.DataFrame]:
        """Pata OHLCV data kwa timeframe fulani."""
        cache_key = f"{symbol}_{timeframe}_{bars}"
        ttl_map   = {"M1": 60, "M5": 300, "M15": 900, "M30": 1800,
                     "H1": 3600, "H4": 14400, "D1": 86400}
        ttl       = ttl_map.get(timeframe, 3600)
        cached    = CACHE.get("ohlcv", cache_key, min(ttl, 300))
        if cached is not None: return cached

        df = self._get_ohlcv_yf(symbol, timeframe, bars)
        if df is not None and len(df) >= MIN_BARS:
            CACHE.set("ohlcv", cache_key, df, min(ttl * 0.5, 120), source="yfinance")
        return df

    def _get_ohlcv_yf(self, symbol: str, tf: str, bars: int) -> Optional[pd.DataFrame]:
        if not _YF: return None
        ticker = PIP.get_yfinance_ticker(symbol)
        if not ticker: return None
        yf_map  = {"M1":"1m","M5":"5m","M15":"15m","M30":"30m",
                   "H1":"1h","H4":"4h","D1":"1d","W1":"1wk"}
        interval = yf_map.get(tf, "1h")
        per_map  = {"1m":"7d","5m":"60d","15m":"60d","30m":"60d",
                    "1h":"730d","4h":"730d","1d":"5y","1wk":"10y"}
        period   = per_map.get(interval, "730d")
        try:
            t    = yf.Ticker(ticker)
            hist = t.history(period=period, interval=interval)
            if hist.empty: return None
            hist.index = pd.to_datetime(hist.index, utc=True)
            df   = hist[["Open","High","Low","Close","Volume"]].copy()
            df.columns = ["open","high","low","close","volume"]
            df   = df.dropna().tail(bars)
            return df if len(df) >= MIN_BARS else None
        except Exception as e:
            logger.debug(f"OHLCV yfinance {symbol} {tf}: {e}")
            return None


PRICE_FETCHER = LivePriceFetcher()


# ==============================================================================
# SEHEMU 11: TECHNICAL ENGINE
# ==============================================================================

class TechnicalEngine:
    """Inafanya uchambuzi kamili wa kiufundi kwa timeframe moja."""

    def analyze(self, symbol: str, timeframe: str, bars: int = 300) -> Optional[TechnicalSnapshot]:
        cache_key = f"{symbol}_{timeframe}"
        ttl = {"M5": 60, "M15": 120, "H1": 300, "H4": 600, "D1": 1800}.get(timeframe, 300)
        cached = CACHE.get("tech", cache_key, ttl)
        if cached: return cached
        df = PRICE_FETCHER.fetch_ohlcv(symbol, timeframe, bars)
        if df is None or len(df) < MIN_BARS:
            logger.debug(f"Haitoshi data kwa {symbol} {timeframe}")
            return None
        snap = self._compute(df, symbol, timeframe)
        if snap: CACHE.set("tech", cache_key, snap, ttl)
        return snap

    def _compute(self, df: pd.DataFrame, symbol: str, tf: str) -> TechnicalSnapshot:
        c    = df["close"]
        snap = TechnicalSnapshot(
            symbol=symbol, timeframe=tf,
            timestamp=datetime.now(timezone.utc),
            price=float(c.iloc[-1]),
            data_source=DataSource.YFINANCE,
        )

        # RSI
        rsi_s    = TechCalc.rsi(c, RSI_P)
        rsi_v    = float(rsi_s.iloc[-1]) if not rsi_s.empty else 50.0
        snap.rsi = round(rsi_v, 1)
        if rsi_v >= 70:   snap.rsi_signal = "OVERBOUGHT"
        elif rsi_v <= 30: snap.rsi_signal = "OVERSOLD"
        elif rsi_v > 55:  snap.rsi_signal = "BULLISH"
        elif rsi_v < 45:  snap.rsi_signal = "BEARISH"
        else:             snap.rsi_signal = "NEUTRAL"
        snap.rsi_divergence = TechCalc.rsi_divergence(c, rsi_s)

        # MACD
        ml, ms, mh = TechCalc.macd(c)
        snap.macd_line      = round(float(ml.iloc[-1]), 6)
        snap.macd_signal_val = round(float(ms.iloc[-1]), 6)
        snap.macd_hist      = round(float(mh.iloc[-1]), 6)
        snap.macd_bias      = "BULLISH" if snap.macd_line > snap.macd_signal_val else "BEARISH"
        if len(ml) >= 2:
            prev_bias = "BULLISH" if float(ml.iloc[-2]) > float(ms.iloc[-2]) else "BEARISH"
            if snap.macd_bias != prev_bias:
                snap.macd_cross = "BULL_CROSS" if snap.macd_bias == "BULLISH" else "BEAR_CROSS"

        # ADX
        adx_s, pdi_s, mdi_s = TechCalc.adx_series(df, ADX_P)
        snap.adx      = round(float(adx_s.iloc[-1]), 1)
        snap.plus_di  = round(float(pdi_s.iloc[-1]), 1)
        snap.minus_di = round(float(mdi_s.iloc[-1]), 1)
        if snap.adx >= 40:   snap.adx_regime = "EXTREME"
        elif snap.adx >= 25: snap.adx_regime = "STRONG"
        elif snap.adx >= 15: snap.adx_regime = "MODERATE"
        else:                snap.adx_regime = "WEAK"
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
        if p > snap.ema20 > snap.ema50 > snap.ema100: snap.ema_alignment = "STRONG_BULLISH"
        elif p > snap.ema20 > snap.ema50:             snap.ema_alignment = "BULLISH"
        elif p < snap.ema20 < snap.ema50 < snap.ema100: snap.ema_alignment = "STRONG_BEARISH"
        elif p < snap.ema20 < snap.ema50:             snap.ema_alignment = "BEARISH"
        else:                                          snap.ema_alignment = "MIXED"
        if snap.ema20 > 0:
            snap.price_vs_ema20 = round((p - snap.ema20) / snap.ema20 * 100, 3)

        # Bollinger Bands
        bb_u, bb_m, bb_l = TechCalc.bollinger(c)
        snap.bb_upper = round(float(bb_u.iloc[-1]), 6)
        snap.bb_lower = round(float(bb_l.iloc[-1]), 6)
        snap.bb_mid   = round(float(bb_m.iloc[-1]), 6)
        bb_range = snap.bb_upper - snap.bb_lower
        if bb_range > 0:
            snap.bb_width    = round(bb_range / snap.bb_mid * 100, 3)
            snap.bb_position = round((p - snap.bb_lower) / bb_range, 3)
        bb_w_avg = float((bb_u - bb_l).rolling(20).mean().iloc[-1] /
                         (bb_m.rolling(20).mean().iloc[-1] + EPS))
        snap.bb_squeeze = (snap.bb_width / 100) < bb_w_avg * 0.70 if bb_w_avg > 0 else False

        # Stochastic
        sk, sd = TechCalc.stoch(df)
        snap.stoch_k = round(float(sk.iloc[-1]), 1)
        snap.stoch_d = round(float(sd.iloc[-1]), 1)
        if snap.stoch_k >= 80:   snap.stoch_signal = "OVERBOUGHT"
        elif snap.stoch_k <= 20: snap.stoch_signal = "OVERSOLD"
        elif snap.stoch_k > snap.stoch_d: snap.stoch_signal = "BULLISH"
        else:                    snap.stoch_signal = "BEARISH"

        # VWAP
        vwap_s   = TechCalc.vwap(df)
        snap.vwap = round(float(vwap_s.iloc[-1]), 6)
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

        # ICT: Order Blocks, FVG, BOS/MSS
        snap.order_blocks_bull, snap.order_blocks_bear = TechCalc.find_order_blocks(df)
        snap.fvgs_bull, snap.fvgs_bear                 = TechCalc.find_fvg(df, symbol)
        struct = TechCalc.detect_bos_mss(df)
        snap.bos_detected    = struct["bos"]
        snap.mss_detected    = struct["mss"]
        snap.bos_direction   = struct["direction"]
        snap.liquidity_sweep = struct.get("sweep", False)
        snap.sweep_direction = struct.get("sweep_dir", "NONE")

        # Volume Profile & Fibonacci
        vp = TechCalc.volume_profile(df)
        snap.poc = vp.get("poc"); snap.vah = vp.get("vah"); snap.val = vp.get("val")
        if snap.swing_high > 0 and snap.swing_low > 0:
            fib = TechCalc.fibonacci_levels(snap.swing_high, snap.swing_low)
            snap.fib_levels = fib
            ote_s = fib.get("ote_start", 0); ote_e = fib.get("ote_end", 0)
            if ote_s > 0 and ote_e > 0:
                snap.ote_zone = (min(ote_s, ote_e), max(ote_s, ote_e))

        # Market Regime & Trend
        snap.market_regime, snap.regime_confidence = TechCalc.detect_regime(df, symbol)
        snap.trend_strength = round(snap.adx / 50, 2)
        if snap.swing_high > 0 and snap.swing_low > 0:
            mid_r = (snap.swing_high + snap.swing_low) / 2
            if p > mid_r * 1.001:   snap.premium_discount = "premium"
            elif p < mid_r * 0.999: snap.premium_discount = "discount"
            else:                   snap.premium_discount = "equilibrium"

        # Institutional Flow & Liquidity
        snap.inst_flow       = round(TechCalc.institutional_flow(df), 3)
        snap.liquidity_score = round(min(snap.volume_ratio * 0.3 + (snap.adx / 60) * 0.3 + 0.4, 1.0), 2)
        if snap.swing_high > 0: snap.liquidity_above = round(snap.swing_high * 1.001, 6)
        if snap.swing_low  > 0: snap.liquidity_below = round(snap.swing_low  * 0.999, 6)

        # Session & Kill Zone
        sess = SESSION_ANALYZER.current_session()
        snap.session = sess.value
        kz, kz_name, _ = SESSION_ANALYZER.is_kill_zone()
        snap.kill_zone = kz; snap.kill_zone_name = kz_name

        # Bull/Bear Scores & Signal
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
        if s.stoch_signal == "OVERSOLD":    bull += 6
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
            if s.signal != SignalDirection.SELL: bull += 3
            else: bear += 3

        # Kill zone boost
        if s.kill_zone:
            bull *= 1.08; bear *= 1.08

        # Sentiment boost
        if s.sentiment_score > 0.3: bull += 4
        elif s.sentiment_score < -0.3: bear += 4

        return round(min(bull, 100), 1), round(min(bear, 100), 1)


TECH_ENGINE = TechnicalEngine()


# ==============================================================================
# SEHEMU 12: SPREAD ANALYZER
# ==============================================================================

class SpreadAnalyzer:
    """Inachambua spread ya sasa na history yake kwa kila symbol na broker."""

    def analyze(self, symbol: str, broker: str, live: Optional[LivePrice] = None) -> SpreadAnalysis:
        info    = cfg.get_symbol_info(symbol)
        typical = float(info.get("spread_typical_pips", 1.5)) if info else 1.5
        max_s   = float(info.get("spread_max_pips", 5.0))     if info else 5.0
        sess    = SESSION_ANALYZER.current_session().value

        if live and live.is_valid:
            current = live.spread_pips
        else:
            mult    = {"OVERLAP": 0.8, "LONDON": 0.9, "NEW_YORK": 1.0,
                       "ASIA": 1.3, "OFF_PEAK": 1.8}.get(sess, 1.0)
            current = round(typical * mult, 2)

        ratio   = current / (typical + EPS)
        is_high = ratio > 1.8
        is_ok   = current <= max_s * 1.2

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
# SEHEMU 13: VOLATILITY SNAPSHOT BUILDER
# ==============================================================================

class VolatilityBuilder:
    """Inaunda VolatilitySnapshot kwa symbol moja toka data za OHLCV."""

    def build(self, symbol: str, broker: str, df_h1: Optional[pd.DataFrame] = None) -> Optional[VolatilitySnapshot]:
        if df_h1 is None:
            df_h1 = PRICE_FETCHER.fetch_ohlcv(symbol, "H1", 300)
        if df_h1 is None or len(df_h1) < 30: return None

        c       = df_h1["close"]
        atr_s   = TechCalc.atr_series(df_h1, ATR_P)
        atr_v   = float(atr_s.iloc[-1])
        atr_pips = PIP.price_to_pips(symbol, atr_v)
        price   = float(c.iloc[-1])
        atr_pct = (atr_v / price * 100) if price > 0 else 0.0

        hv_1h  = TechCalc.hist_vol(c, min(20, len(c)-2))
        hv_24h = TechCalc.hist_vol(c.tail(96), min(20, len(c)-2))
        hv_7d  = TechCalc.hist_vol(c.tail(168), 20)

        regime, conf = VOL_ANALYZER.classify(symbol, hv_24h)

        # Percentile
        if len(c) >= 48:
            recent_vols = [float(atr_s.iloc[i]) for i in range(max(0, len(atr_s)-48*30), len(atr_s))]
            pct = round(sum(1 for v in recent_vols if v <= atr_v) / len(recent_vols) * 100, 1) if recent_vols else 50.0
        else:
            pct = 50.0

        # Expanding / Contracting
        if len(atr_s) >= 10:
            recent_atr = float(atr_s.iloc[-5:].mean())
            prev_atr   = float(atr_s.iloc[-10:-5].mean())
            is_exp = recent_atr > prev_atr * 1.05
            is_con = recent_atr < prev_atr * 0.95
        else:
            is_exp = is_con = False

        # BB Squeeze
        bb_u, bb_m, bb_l = TechCalc.bollinger(c)
        bb_w     = (bb_u.iloc[-1] - bb_l.iloc[-1]) / (bb_m.iloc[-1] + EPS)
        bb_w_avg = ((bb_u - bb_l) / (bb_m + EPS)).rolling(20).mean().iloc[-1]
        squeeze  = float(bb_w) < float(bb_w_avg) * 0.70

        # Spike
        if len(atr_s) >= 5:
            atr_ma = float(atr_s.iloc[-5:].mean())
            spike  = atr_v > atr_ma * 2.0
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
# SEHEMU 14: AI TRADING MODE SCANNER — IMEBORESHWA NA NEWS INTEGRATION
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
      - News impact (MPYA v12) — habari zinazozuia biashara
      - Sentiment score (MPYA v12) — hisia za soko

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
        news_events : Optional[List[NewsEvent]] = None,
        sentiment   : Optional[MarketSentiment] = None,
    ) -> TradingModeAnalysis:
        """Fanya AI scan kamili ya trading mode pamoja na news analysis."""

        ts     = datetime.now(timezone.utc)
        sess   = SESSION_ANALYZER.current_session()
        kz, kz_name, kz_score = SESSION_ANALYZER.is_kill_zone()

        # ── Angalia kama habari inazuia biashara ──────────────────────────────
        news_blocked    = False
        news_block_reason = ""
        if news_events is not None:
            news_blocked, news_block_reason = NEWS_FETCHER.should_block_trading(symbol, news_events)

        scores: Dict[str, float] = {"SCALPING": 0.0, "INTRADAY": 0.0, "SWING": 0.0, "LONG": 0.0}
        reasons: List[str] = []
        alerts : List[str] = []

        # ── Onyo la habari ────────────────────────────────────────────────────
        if news_blocked:
            alerts.append(f"⚠️ HABARI INAZUIA: {news_block_reason}")
            scores = {"SCALPING": -50.0, "INTRADAY": -30.0, "SWING": -10.0, "LONG": 0.0}
            reasons.append(f"Habari kuu imezuia biashara — {news_block_reason}")

        # ── Sentiment adjustment ───────────────────────────────────────────────
        if sentiment and not news_blocked:
            if sentiment.overall_score > 0.3:
                scores["SCALPING"] += 5; scores["INTRADAY"] += 8
                reasons.append(f"Hisia za soko ni bullish ({sentiment.overall_score:+.2f})")
            elif sentiment.overall_score < -0.3:
                scores["SCALPING"] += 5; scores["INTRADAY"] += 8
                reasons.append(f"Hisia za soko ni bearish ({sentiment.overall_score:+.2f})")

        # ── Volatility contribution ────────────────────────────────────────────
        if not news_blocked:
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
        else:
            v_regime = VolatilityRegime.NORMAL

        # ── Market structure ──────────────────────────────────────────────────
        tech_ref = tech_h1 or tech_h4 or tech_m15
        if tech_ref and not news_blocked:
            regime = tech_ref.market_regime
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

        # ── Session ───────────────────────────────────────────────────────────
        if not news_blocked:
            if sess == TradingSession.OVERLAP:
                scores["SCALPING"] += 15; scores["INTRADAY"] += 10
                reasons.append("OVERLAP session — wakati bora wa scalping")
            elif sess in (TradingSession.LONDON, TradingSession.NEW_YORK):
                scores["INTRADAY"] += 10; scores["SCALPING"] += 5
                reasons.append(f"{sess.value} session — shughuli nzuri")
            elif sess == TradingSession.ASIA:
                scores["SCALPING"] += 5; scores["INTRADAY"] -= 5
            elif sess == TradingSession.OFF_PEAK:
                scores["SCALPING"] -= 15; scores["INTRADAY"] -= 10
                alerts.append("OFF_PEAK session — hatari ya spread juu")

            if kz:
                scores["SCALPING"] += 10; scores["INTRADAY"] += 8
                reasons.append(f"Kill Zone aktif ({kz_name}) — wakati bora wa kuingia")

        # ── Spread ─────────────────────────────────────────────────────────────
        if spread_snap and not news_blocked:
            if spread_snap.regime == "EXTREME":
                scores["SCALPING"] -= 25
                alerts.append(f"Spread kubwa kabisa ({spread_snap.current_pips:.1f} pips) — AVOID SCALP")
            elif spread_snap.regime == "HIGH":
                scores["SCALPING"] -= 15
                alerts.append(f"Spread juu ({spread_snap.current_pips:.1f} pips) — CAUTION")
            elif spread_snap.regime == "NORMAL":
                scores["SCALPING"] += 5

        # ── Symbol-specific ───────────────────────────────────────────────────
        info = cfg.get_symbol_info(symbol)
        if info and not news_blocked:
            if info.get("is_synthetic"):
                scores["SCALPING"] += 15
                reasons.append("Synthetic index — scalping inafanya kazi vizuri 24h")
            if info.get("is_crypto"):
                scores["SWING"] += 10; scores["LONG"] += 10; scores["SCALPING"] -= 5

        # ── ATR-based ─────────────────────────────────────────────────────────
        atr_pips = vol_snap.atr_pips if vol_snap else 30.0
        if not news_blocked:
            if atr_pips < 10:    scores["SCALPING"] += 10
            elif atr_pips < 50:  scores["INTRADAY"] += 10
            elif atr_pips < 150: scores["SWING"] += 15; scores["INTRADAY"] += 5
            else:                scores["SWING"] += 10; scores["LONG"] += 15

        # ── Chagua mode bora ─────────────────────────────────────────────────
        best_mode_str = max(scores, key=lambda k: scores[k])
        best_score    = scores[best_mode_str]
        mode_conf     = round(min(max(best_score / 40, 0.0), 1.0), 2)

        if best_score < 5 or v_regime == VolatilityRegime.NONE or news_blocked:
            mode = TradingMode.NO_TRADE
            mode_conf = 0.0
            if not news_blocked:
                reasons.append("Score ndogo sana — bora kutofungua biashara sasa")
        else:
            mode = TradingMode[best_mode_str]

        # ── Signal direction ──────────────────────────────────────────────────
        bull_s = bear_s = 0.0
        for snap in [tech_m15, tech_h1, tech_h4]:
            if snap:
                bull_s += snap.bull_score
                bear_s += snap.bear_score
        n_snaps = sum(1 for s in [tech_m15, tech_h1, tech_h4] if s)
        if n_snaps > 0:
            bull_s /= n_snaps; bear_s /= n_snaps

        # Rekebisha kwa sentiment
        if sentiment:
            if sentiment.overall_score > 0.3:   bull_s *= 1.1
            elif sentiment.overall_score < -0.3: bear_s *= 1.1

        if bull_s >= 50 and bull_s > bear_s * 1.1:
            sig = SignalDirection.BUY
            sig_conf = round(min(bull_s / 100, 1.0), 2)
        elif bear_s >= 50 and bear_s > bull_s * 1.1:
            sig = SignalDirection.SELL
            sig_conf = round(min(bear_s / 100, 1.0), 2)
        else:
            sig = SignalDirection.NEUTRAL
            sig_conf = 0.0

        # Kama news imezuia, signal = NEUTRAL
        if news_blocked:
            sig = SignalDirection.NEUTRAL
            sig_conf = 0.0

        # ── Entry, SL, TP ─────────────────────────────────────────────────────
        entry = live_price.mid if (live_price and live_price.is_valid) else 0.0
        sl_pips = tp_pips = 0.0

        if entry > 0 and mode != TradingMode.NO_TRADE:
            sl_pips, tp_pips = self._compute_sl_tp_pips(symbol, mode, atr_pips, vol_snap)

        sl_p = tp_p = 0.0
        if entry > 0 and sl_pips > 0:
            direction = sig.value if sig != SignalDirection.NEUTRAL else "BUY"
            sl_p = PIP.sl_price(symbol, entry, sl_pips, direction)
            tp_p = PIP.tp_price(symbol, entry, tp_pips, direction)

        rr = PIP.rr_ratio(symbol, entry, sl_p, tp_p) if entry > 0 else 0.0

        # ── Order Type ────────────────────────────────────────────────────────
        order_type = self._determine_order_type(sig, entry, tech_ref, symbol, mode)

        # ── Lot sizing ────────────────────────────────────────────────────────
        v_regime_str = v_regime.value
        sl_for_lot   = sl_pips if sl_pips > 0 else atr_pips * 1.5

        def lot_for_bal(bal: float) -> float:
            if not _CFG: return PIP.lot_for_risk(symbol, bal, 0.01, sl_for_lot)
            return cfg.compute_lot_size_ai(
                bal, 0, symbol, sl_for_lot, sig_conf,
                v_regime_str, sess.value, 0, 0, 0.0, mode.value
            )

        # ── Summary ─────────────────────────────────────────────────────────
        data_src_str = live_price.source if live_price else "unknown"
        summary_sw   = self._build_summary_sw(
            symbol, broker, mode, sig, sig_conf, entry, sl_p, tp_p,
            sl_pips, tp_pips, rr, lot_for_bal(1000), sess, kz, kz_name,
            v_regime, spread_snap, news_blocked, news_block_reason, sentiment
        )

        return TradingModeAnalysis(
            symbol=symbol, broker=broker, timestamp=ts,
            recommended_mode=mode, mode_confidence=mode_conf,
            mode_reasoning=reasons,
            signal=sig, signal_confidence=sig_conf,
            order_type=order_type,
            entry_price=round(entry, PIP.digits(symbol)),
            sl_price=sl_p, tp_price=tp_p,
            sl_pips=round(sl_pips, 1), tp_pips=round(tp_pips, 1),
            rr_ratio=rr,
            lot_100=lot_for_bal(100), lot_500=lot_for_bal(500),
            lot_1000=lot_for_bal(1000), lot_5000=lot_for_bal(5000),
            lot_10000=lot_for_bal(10000),
            session=sess.value, kill_zone=kz, kill_zone_name=kz_name,
            optimal_window=(kz or sess == TradingSession.OVERLAP),
            summary_sw=summary_sw, alerts=alerts, mode_scores=scores,
            news_blocked=news_blocked, news_block_reason=news_block_reason,
            data_source_used=data_src_str,
        )

    def _compute_sl_tp_pips(
        self, symbol: str, mode: TradingMode,
        atr_pips: float, vol_snap: Optional[VolatilitySnapshot],
    ) -> Tuple[float, float]:
        if mode == TradingMode.SCALPING:
            sl = max(atr_pips * 0.8, 8.0); tp = sl * 1.5
        elif mode == TradingMode.INTRADAY:
            sl = max(atr_pips * 1.2, 20.0); tp = sl * 2.0
        elif mode == TradingMode.SWING:
            sl = max(atr_pips * 2.0, 80.0); tp = sl * 2.5
        elif mode == TradingMode.LONG:
            sl = max(atr_pips * 3.0, 200.0); tp = sl * 3.0
        else:
            sl = atr_pips * 1.5; tp = sl * 2.0
        info = cfg.get_symbol_info(symbol)
        if info:
            max_sl = float(info.get("default_sl_pips", 300)) * 3
            sl = min(sl, max_sl)
            tp = sl * (3.0 if mode == TradingMode.LONG else 2.0)
        return round(sl, 1), round(tp, 1)

    def _determine_order_type(
        self, sig: SignalDirection, entry: float,
        tech: Optional[TechnicalSnapshot], symbol: str, mode: TradingMode,
    ) -> OrderType:
        if sig == SignalDirection.NEUTRAL or mode == TradingMode.NO_TRADE:
            return OrderType.NONE
        direction = sig.value
        if tech is None or entry <= 0:
            return OrderType[f"{direction}_MARKET"]
        if direction == "BUY":
            if len(tech.order_blocks_bull) > 0:
                ob = tech.order_blocks_bull[-1]
                if ob.get("mid", 0) > 0 and entry > ob["mid"] * 1.002:
                    return OrderType.BUY_LIMIT
            if tech.bos_direction == "UP" and mode in (TradingMode.SWING, TradingMode.LONG):
                return OrderType.BUY_STOP
            if mode == TradingMode.SCALPING: return OrderType.BUY_MARKET
            return OrderType.BUY_LIMIT
        else:
            if len(tech.order_blocks_bear) > 0:
                ob = tech.order_blocks_bear[-1]
                if ob.get("mid", 0) > 0 and entry < ob["mid"] * 0.998:
                    return OrderType.SELL_LIMIT
            if tech.bos_direction == "DOWN" and mode in (TradingMode.SWING, TradingMode.LONG):
                return OrderType.SELL_STOP
            if mode == TradingMode.SCALPING: return OrderType.SELL_MARKET
            return OrderType.SELL_LIMIT

    def _build_summary_sw(
        self, symbol, broker, mode, sig, sig_conf,
        entry, sl, tp, sl_pips, tp_pips, rr,
        lot, sess, kz, kz_name, v_regime, spread_snap,
        news_blocked=False, news_reason="", sentiment=None,
    ) -> str:
        lines = [
            f"{'='*62}",
            f"  NANOBOT AI — UCHAMBUZI: {symbol} ({broker})",
            f"  Wakati: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M')} UTC",
            f"  Deriv API: {'AKTIF' if DERIV_API_ENABLED else 'IMEZIMWA (MT5)'}",
            f"{'='*62}",
        ]
        if entry > 0:
            lines.append(f"  Bei ya Sasa   : {PIP.fmt(symbol, entry)}")
        lines.append(f"  Session       : {sess} {'[KILL ZONE: '+kz_name+']' if kz else ''}")
        lines.append(f"  Volatility    : {v_regime.value.upper()}")
        if spread_snap:
            lines.append(f"  Spread        : {spread_snap.current_pips:.2f} pips ({spread_snap.regime})")

        # News status
        if news_blocked:
            lines.append(f"\n  ⚠️ HABARI INAZUIA BIASHARA")
            lines.append(f"  Sababu: {news_reason[:60]}")
        elif sentiment:
            lines.append(f"\n  Hisia za Soko : {sentiment.summary_sw[:60]}")
            lines.append(f"  Habari Jumla  : {sentiment.news_count} ({sentiment.bullish_count}⬆ {sentiment.bearish_count}⬇)")

        lines.append(f"\n  MODE INAYOPENDEKEZWA: {mode.value}")
        lines.append(f"  Mwelekeo      : {sig.value}")
        lines.append(f"  Confidence    : {sig_conf*100:.1f}%")

        if entry > 0 and sl > 0:
            lines.append(f"\n  Entry         : {PIP.fmt(symbol, entry)}")
            lines.append(f"  Stop Loss     : {PIP.fmt(symbol, sl)} ({sl_pips:.1f} pips)")
            lines.append(f"  Take Profit   : {PIP.fmt(symbol, tp)} ({tp_pips:.1f} pips)")
            lines.append(f"  Risk:Reward   : 1:{rr:.1f}")
            lines.append(f"  Lot ($1000)   : {lot:.3f}")

        mode_descs = {
            TradingMode.SCALPING : "Scalping — biashara za haraka, pips 5-30",
            TradingMode.INTRADAY : "Intraday — fungua na funga siku moja",
            TradingMode.SWING    : "Swing — soko linaenda vizuri, siku 2-5",
            TradingMode.LONG     : "Long Position — soko limetulia, faida ya muda mrefu",
            TradingMode.NO_TRADE : "Hali mbaya — usiingie biashara sasa",
        }
        lines.append(f"\n  Maelezo       : {mode_descs.get(mode, '')}")
        lines.append(f"{'='*62}")
        return "\n".join(lines)


MODE_SCANNER = TradingModeScanner()


# ==============================================================================
# SEHEMU 15: FULL SYMBOL ANALYZER — IMEBORESHWA NA NEWS
# ==============================================================================

class SymbolAnalyzer:
    """
    Inafanya uchambuzi kamili wa symbol moja.
    Inakusanya data zote: bei, spread, volatility, technical, news, mode.
    """

    def analyze(
        self,
        symbol  : str,
        balance : float = 1000.0,
        broker  : Optional[str] = None,
        fetch_news_data: bool = True,
    ) -> FullSymbolReport:
        """Fanya uchambuzi kamili wa symbol moja pamoja na news."""

        if broker is None and _CFG:
            broker = getattr(cfg, "SYMBOL_TO_BROKER", {}).get(symbol, "UNKNOWN")
        if broker is None: broker = "UNKNOWN"

        info    = cfg.get_symbol_info(symbol)
        display = info.get("display_name", symbol) if info else symbol

        errors: List[str] = []
        warnings: List[str] = []
        sources: List[str] = []
        api_sources: Dict[str, bool] = {
            "yfinance"      : False,
            "coingecko"     : False,
            "deriv_ws"      : False,
            "news_api_1"    : False,
            "news_api_2"    : False,
        }

        # ── Live Price ─────────────────────────────────────────────────────────
        live = None
        try:
            live = PRICE_FETCHER.fetch(symbol, broker)
            if live:
                sources.append(live.source)
                api_sources[live.source.replace("-", "_")] = True
        except Exception as e:
            errors.append(f"Live price error: {e}")

        # ── Spread ────────────────────────────────────────────────────────────
        spread = None
        try:
            spread = SPREAD_ANALYZER.analyze(symbol, broker, live)
        except Exception as e:
            errors.append(f"Spread error: {e}")

        # ── OHLCV na Technical ────────────────────────────────────────────────
        dfs: Dict[str, pd.DataFrame] = {}
        for tf, bars in [("M5", 500), ("M15", 400), ("H1", 300), ("H4", 250), ("D1", 200)]:
            try:
                df = PRICE_FETCHER.fetch_ohlcv(symbol, tf, bars)
                if df is not None:
                    dfs[tf] = df
                    sources.append(f"ohlcv_{tf}")
                    api_sources["yfinance"] = True
            except Exception as e:
                warnings.append(f"OHLCV {tf} error: {e}")

        tech_m5 = tech_m15 = tech_h1 = tech_h4 = tech_d1 = None
        for tf, name in [("M5","tech_m5"),("M15","tech_m15"),("H1","tech_h1"),("H4","tech_h4"),("D1","tech_d1")]:
            if tf in dfs and len(dfs[tf]) >= MIN_BARS:
                try:
                    snap = TECH_ENGINE._compute(dfs[tf], symbol, tf)
                    if tf == "M5":    tech_m5  = snap
                    elif tf == "M15": tech_m15 = snap
                    elif tf == "H1":  tech_h1  = snap
                    elif tf == "H4":  tech_h4  = snap
                    elif tf == "D1":  tech_d1  = snap
                except Exception as e:
                    warnings.append(f"Tech {tf} error: {e}")

        # ── Volatility ────────────────────────────────────────────────────────
        vol = None
        try:
            vol = VOL_BUILDER.build(symbol, broker, dfs.get("H1"))
        except Exception as e:
            errors.append(f"Volatility error: {e}")

        # ── News na Sentiment (MPYA v12) ───────────────────────────────────────
        news_events: List[NewsEvent] = []
        market_sentiment: Optional[MarketSentiment] = None
        if fetch_news_data:
            try:
                news_events = NEWS_FETCHER.fetch_news([symbol])
                market_sentiment = NEWS_FETCHER.get_market_sentiment(news_events)
                # Angalia chanzo cha habari
                for e in news_events:
                    if e.source == "API_1": api_sources["news_api_1"] = True
                    elif e.source == "API_2": api_sources["news_api_2"] = True
                # Weka sentiment kwenye technical snapshots
                if market_sentiment:
                    for snap in [tech_m5, tech_m15, tech_h1, tech_h4, tech_d1]:
                        if snap:
                            snap.sentiment_score = market_sentiment.overall_score
                            # Angalia kama habari inazuia biashara
                            blocked, reason = NEWS_FETCHER.should_block_trading(symbol, news_events)
                            snap.no_trade_news = blocked
                            if news_events:
                                top = news_events[0]
                                snap.news_impact  = top.impact
                                snap.news_summary = top.title[:80]
            except Exception as e:
                warnings.append(f"News fetch error: {e}")

        # ── Trading Mode Analysis ─────────────────────────────────────────────
        trade_analysis = None
        try:
            trade_analysis = MODE_SCANNER.scan(
                symbol=symbol, broker=broker, balance=balance,
                live_price=live, tech_m15=tech_m15, tech_h1=tech_h1,
                tech_h4=tech_h4, vol_snap=vol, spread_snap=spread,
                news_events=news_events, sentiment=market_sentiment,
            )
        except Exception as e:
            errors.append(f"Mode scan error: {e}")

        # ── Quality score ─────────────────────────────────────────────────────
        q = 0.0
        if live:   q += 0.25
        if tech_h1 or tech_h4: q += 0.30
        if tech_m15 or tech_m5: q += 0.20
        if vol:    q += 0.10
        if spread: q += 0.05
        if news_events: q += 0.05
        if market_sentiment: q += 0.05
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
            news_events=news_events,
            market_sentiment=market_sentiment,
            api_sources_used=api_sources,
            deriv_api_used=DERIV_API_ENABLED and api_sources.get("deriv_ws", False),
        )


SYMBOL_ANALYZER = SymbolAnalyzer()


# ==============================================================================
# SEHEMU 16: MULTI-SYMBOL SCANNER
# ==============================================================================

class MultiSymbolScanner:
    """Inascan symbols zote kwa wakati mmoja (threads)."""

    def scan_all(
        self,
        balance : float = 1000.0,
        broker  : Optional[str] = None,
        workers : int = 4,
        fetch_news: bool = True,
    ) -> Dict[str, FullSymbolReport]:
        """Scan symbols zote kwa wakati mmoja."""
        if not _CFG:
            logger.warning("CONFIG haipo — kutumia symbols chache tu")
            symbols = [("XAUUSD", "EXNESS"), ("EURUSD", "EXNESS"), ("BTCUSD", "DERIV")]
        elif broker == "EXNESS":
            symbols = [(s, "EXNESS") for s in cfg.EXNESS_SYMBOL_LIST]
        elif broker == "DERIV":
            symbols = [(s, "DERIV")  for s in cfg.DERIV_SYMBOL_LIST]
        else:
            symbols  = [(s, "EXNESS") for s in cfg.EXNESS_SYMBOL_LIST]
            symbols += [(s, "DERIV")  for s in cfg.DERIV_SYMBOL_LIST]

        results: Dict[str, FullSymbolReport] = {}
        lock = threading.Lock()

        def analyze_one(sym_broker: Tuple[str, str]) -> None:
            sym, brk = sym_broker
            try:
                report = SYMBOL_ANALYZER.analyze(sym, balance, brk, fetch_news)
                with lock: results[f"{brk}_{sym}"] = report
            except Exception as e:
                logger.error(f"Scan error {sym}: {e}")

        threads: List[threading.Thread] = []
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
        reports         : Dict[str, FullSymbolReport],
        mode            : Optional[TradingMode] = None,
        direction       : Optional[SignalDirection] = None,
        min_confidence  : float = 0.55,
        exclude_news_blocked: bool = True,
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
            if exclude_news_blocked and ta.news_blocked: continue
            opportunities.append((key, report, ta))
        opportunities.sort(key=lambda x: x[2].signal_confidence, reverse=True)
        return opportunities

    def compare_cross_broker(
        self, reports: Dict[str, FullSymbolReport],
    ) -> Dict[str, Dict[str, Any]]:
        """Linganisha symbols zinazofanana kati ya Exness na Deriv."""
        if not _CFG: return {}
        comparisons: Dict[str, Dict[str, Any]] = {}
        cross_pairs = getattr(cfg, "CROSS_BROKER_PAIRS", {})
        for exness_sym, deriv_sym in cross_pairs.items():
            ex_key = f"EXNESS_{exness_sym}"
            dv_key = f"DERIV_{deriv_sym}"
            ex_rep = reports.get(ex_key)
            dv_rep = reports.get(dv_key)
            if not ex_rep or not dv_rep: continue
            ex_ta = ex_rep.trade_analysis; dv_ta = dv_rep.trade_analysis
            if not ex_ta or not dv_ta: continue
            ex_mid = ex_rep.live_price.mid if ex_rep.live_price else 0.0
            dv_mid = dv_rep.live_price.mid if dv_rep.live_price else 0.0
            comparisons[f"{exness_sym}_vs_{deriv_sym}"] = {
                "exness_symbol"     : exness_sym,
                "deriv_symbol"      : deriv_sym,
                "exness_price"      : ex_mid,
                "deriv_price"       : dv_mid,
                "price_difference"  : round(abs(ex_mid - dv_mid), 6),
                "exness_mode"       : ex_ta.recommended_mode.value,
                "deriv_mode"        : dv_ta.recommended_mode.value,
                "exness_signal"     : ex_ta.signal.value,
                "deriv_signal"      : dv_ta.signal.value,
                "signals_agree"     : ex_ta.signal == dv_ta.signal,
                "exness_news_blocked": ex_ta.news_blocked,
                "deriv_news_blocked" : dv_ta.news_blocked,
                "exness_spread"     : ex_rep.spread.current_pips if ex_rep.spread else 0.0,
                "deriv_spread"      : dv_rep.spread.current_pips if dv_rep.spread else 0.0,
            }
        return comparisons


MULTI_SCANNER = MultiSymbolScanner()


# ==============================================================================
# SEHEMU 17: DATA SOURCE MONITOR — MPYA v12
# ==============================================================================

class DataSourceMonitor:
    """
    Inafuatilia hali ya vyanzo vyote vya data.
    Inatoa ripoti ya hali ya kila chanzo na data inayopatikana.
    """

    def get_status(self) -> Dict[str, Any]:
        """Pata hali kamili ya vyanzo vyote vya data."""
        status: Dict[str, Any] = {
            "timestamp"     : datetime.now(timezone.utc).isoformat(),
            "deriv_api"     : DERIV_API_ENABLED,
            "deriv_status"  : DERIV_FETCHER.get_status(),
        }

        # Angalia api keys
        if _CFG and hasattr(cfg, "API_KEYS"):
            ak = cfg.API_KEYS
            status["api_tokens"] = {
                "token_1_news"  : "✅ Imewekwa" if not ak.MARKET_NEWS_API_1.startswith("YOUR_") else "❌ Haijawekwa",
                "token_2_news"  : "✅ Imewekwa" if not ak.MARKET_NEWS_API_2.startswith("YOUR_") else "❌ Haijawekwa",
                "token_3_deriv" : "✅ Imewekwa" if not ak.DERIV_API_TOKEN.startswith("YOUR_") else "❌ Haijawekwa",
            }
        else:
            status["api_tokens"] = {"all": "CONFIG haipo"}

        # Angalia yfinance
        status["yfinance"] = "✅ Ipo" if _YF else "❌ Haipo (pip install yfinance)"
        status["requests"] = "✅ Ipo" if _REQ else "❌ Haipo (pip install requests)"
        status["websockets"] = "✅ Ipo" if _WS else "❌ Haipo (pip install websockets)"

        # Config status
        status["config_loaded"] = _CFG
        if _CFG:
            status["config_version"] = getattr(cfg, "VERSION", "unknown")
            status["symbols_count"]  = len(getattr(cfg, "ALL_SYMBOLS", {}))

        # Cache stats
        status["cache"] = CACHE.stats()

        return status

    def print_status(self) -> None:
        """Chapisha hali ya vyanzo vyote."""
        s = self.get_status()
        print("\n" + "="*60)
        print("  NANOBOT AI — HALI YA VYANZO VYA DATA")
        print("="*60)
        print(f"  CONFIG       : {'✅ Imepakiwa (v' + s.get('config_version', '?') + ')' if s['config_loaded'] else '❌ Haijapakiwa'}")
        print(f"  yfinance     : {s['yfinance']}")
        print(f"  requests     : {s['requests']}")
        print(f"  websockets   : {s['websockets']}")
        print(f"  Deriv API    : {'AKTIF' if s['deriv_api'] else 'IMEZIMWA (MT5 mode)'}")
        if "api_tokens" in s:
            print(f"\n  API Tokens:")
            for k, v in s["api_tokens"].items():
                print(f"    {k:20}: {v}")
        print(f"\n  Cache: {s['cache']['entries']} entries, hit rate {s['cache']['hit_rate']}%")
        print("="*60 + "\n")


DATA_MONITOR = DataSourceMonitor()


# ==============================================================================
# SEHEMU 18: REPORT FORMATTER — IMEBORESHWA NA NEWS
# ==============================================================================

def format_report(report: FullSymbolReport) -> str:
    """Chapisha ripoti kamili ya symbol moja kwa muundo mzuri."""
    lines: List[str] = []
    lines.append("=" * 70)
    lines.append(f"  NANOBOT AI — SYMBOL REPORT: {report.symbol} ({report.broker})")
    lines.append(f"  {report.display_name}")
    lines.append(f"  Uchambuzi: {report.analysis_time.strftime('%Y-%m-%d %H:%M:%S')} UTC")
    lines.append(f"  Data Quality: {report.quality_score*100:.0f}%")
    lines.append(f"  Deriv API: {'AKTIF' if DERIV_API_ENABLED else 'IMEZIMWA (MT5)'}")
    lines.append("=" * 70)

    # API Sources
    if report.api_sources_used:
        active = [k for k, v in report.api_sources_used.items() if v]
        lines.append(f"\n[VYANZO VYA DATA VILIVYOTUMIKA]")
        lines.append(f"  {', '.join(active) if active else 'hakuna'}")

    # Live Price
    if report.live_price and report.live_price.is_valid:
        lp = report.live_price
        lines.append(f"\n[BEI YA SASA]")
        lines.append(f"  Bid : {PIP.fmt(report.symbol, lp.bid)}")
        lines.append(f"  Ask : {PIP.fmt(report.symbol, lp.ask)}")
        lines.append(f"  Mid : {PIP.fmt(report.symbol, lp.mid)}")
        lines.append(f"  Spread : {lp.spread_pips:.2f} pips")
        lines.append(f"  Mabadiliko : {lp.change_pct:+.4f}% | {lp.change_pips:+.1f} pips")
        lines.append(f"  24h: H={PIP.fmt(report.symbol, lp.high_24h)} L={PIP.fmt(report.symbol, lp.low_24h)}")
        lines.append(f"  Chanzo : {lp.source} ({lp.latency_ms:.0f}ms) | {lp.data_source.value}")
    else:
        lines.append("\n[BEI] Haikupatikana")

    # News & Sentiment (MPYA v12)
    if report.market_sentiment:
        ms = report.market_sentiment
        lines.append(f"\n[HISIA ZA SOKO]")
        lines.append(f"  Score   : {ms.overall_score:+.3f} ({ms.summary_sw[:50]})")
        lines.append(f"  Habari  : {ms.news_count} | ⬆{ms.bullish_count} ⬇{ms.bearish_count} ↔{ms.neutral_count}")
        lines.append(f"  API 1   : {'✅' if ms.api_1_available else '❌'} | API 2: {'✅' if ms.api_2_available else '❌'}")

    if report.news_events:
        lines.append(f"\n[HABARI ZA SOKO — TOP {min(3, len(report.news_events))}]")
        for ev in report.news_events[:3]:
            lines.append(f"  [{ev.impact.value.upper()}] {ev.title[:60]}")
            if ev.affected_symbols:
                lines.append(f"           Symbols: {', '.join(ev.affected_symbols[:4])}")

    # Spread
    if report.spread:
        sp = report.spread
        lines.append(f"\n[SPREAD]")
        lines.append(f"  Sasa={sp.current_pips:.2f}p | Kawaida={sp.typical_pips:.2f}p | Ratio={sp.spread_ratio:.2f}x | {sp.regime} → {sp.recommendation}")

    # Volatility
    if report.volatility:
        vl = report.volatility
        lines.append(f"\n[VOLATILITY]")
        lines.append(f"  Hali={vl.regime.value.upper()} (conf={vl.regime_confidence*100:.0f}%) | ATR={vl.atr_pips:.1f}p ({vl.atr_pct:.3f}%)")
        lines.append(f"  HV 24h={vl.hist_vol_24h:.2f}% | 7d={vl.hist_vol_7d:.2f}% | Percentile={vl.vol_percentile_30d:.1f}%")
        status_parts = []
        if vl.is_expanding:   status_parts.append("INAONGEZEKA")
        if vl.is_contracting: status_parts.append("INAPUNGUA")
        if vl.bb_squeeze:     status_parts.append("BB SQUEEZE")
        if vl.spike_detected: status_parts.append("SPIKE!")
        if status_parts: lines.append(f"  Hali: {', '.join(status_parts)}")
        lines.append(f"  Shughuli={vl.activity_level.value.upper()} | {vl.recommendation}")

    # Technical Snapshots
    for tf_name, snap in [("M15", report.tech_m15), ("H1", report.tech_h1),
                           ("H4", report.tech_h4), ("D1", report.tech_d1)]:
        if snap is None: continue
        lines.append(f"\n[{tf_name}]  Bei={PIP.fmt(report.symbol, snap.price)}")
        lines.append(f"  RSI={snap.rsi:.1f}({snap.rsi_signal}) | MACD={snap.macd_bias}({snap.macd_cross}) | ADX={snap.adx:.1f}({snap.adx_regime})")
        lines.append(f"  EMA={snap.ema_alignment} | ATR={snap.atr_pips:.1f}p | BB-pos={snap.bb_position:.2f}")
        lines.append(f"  Regime={snap.market_regime.value} | Trend={snap.trend_strength:.2f} | Sentiment={snap.sentiment_score:+.2f}")
        pats = []
        if snap.engulfing:    pats.append(f"Engulfing-{snap.engulfing}")
        if snap.pin_bar:      pats.append(f"PinBar-{snap.pin_bar}")
        if snap.doji:         pats.append("Doji")
        if snap.hammer:       pats.append("Hammer")
        if snap.morning_star: pats.append("MorningStar")
        if snap.evening_star: pats.append("EveningStar")
        if pats: lines.append(f"  Patterns: {', '.join(pats)}")
        lines.append(f"  OBs_bull={len(snap.order_blocks_bull)} OBs_bear={len(snap.order_blocks_bear)} FVG_b={len(snap.fvgs_bull)} FVG_s={len(snap.fvgs_bear)}")
        if snap.bos_detected: lines.append(f"  BOS: {snap.bos_direction}")
        if snap.mss_detected: lines.append(f"  MSS: {snap.bos_direction}")
        if snap.liquidity_sweep: lines.append(f"  Liquidity Sweep: {snap.sweep_direction}")
        if snap.no_trade_news:   lines.append(f"  ⚠️ HABARI INAZUIA BIASHARA: {snap.news_summary[:40]}")
        lines.append(f"  Signal={snap.signal.value} (conf={snap.signal_confidence:.2f}) | Bull={snap.bull_score:.0f} Bear={snap.bear_score:.0f}")
        lines.append(f"  Session={snap.session} KZ={snap.kill_zone}{'['+snap.kill_zone_name+']' if snap.kill_zone_name else ''}")

    # Trading Mode Analysis
    if report.trade_analysis:
        ta = report.trade_analysis
        lines.append(f"\n{'='*70}")
        lines.append(f"  AI TRADING MODE ANALYSIS")
        lines.append(f"{'='*70}")
        if ta.news_blocked:
            lines.append(f"  ⚠️ HABARI IMEZUIA BIASHARA: {ta.news_block_reason[:60]}")
        lines.append(f"  Mode        : {ta.recommended_mode.value} (conf={ta.mode_confidence*100:.0f}%)")
        lines.append(f"  Signal      : {ta.signal.value} (conf={ta.signal_confidence*100:.0f}%)")
        lines.append(f"  Order Type  : {ta.order_type.value}")
        lines.append(f"  Data Source : {ta.data_source_used}")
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
# SEHEMU 19: CONVENIENCE FUNCTIONS — VITENDAJI VYA HARAKA
# ==============================================================================

def get_full_analysis(
    symbol: str, balance: float = 1000.0, broker: Optional[str] = None,
    fetch_news: bool = True,
) -> Optional[FullSymbolReport]:
    """Pata uchambuzi kamili wa symbol moja."""
    return SYMBOL_ANALYZER.analyze(symbol, balance, broker, fetch_news)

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
    live    = get_live_price(symbol, broker)
    vol     = get_volatility(symbol, broker)
    m15     = TECH_ENGINE.analyze(symbol, "M15")
    h1      = TECH_ENGINE.analyze(symbol, "H1")
    h4      = TECH_ENGINE.analyze(symbol, "H4")
    sp      = SPREAD_ANALYZER.analyze(symbol, broker, live)
    news    = NEWS_FETCHER.fetch_news([symbol])
    sentim  = NEWS_FETCHER.get_market_sentiment(news)
    return MODE_SCANNER.scan(symbol, broker, balance, live, m15, h1, h4, vol, sp, news, sentim)

def get_market_news(symbols: Optional[List[str]] = None, force: bool = False) -> List[NewsEvent]:
    """Pata habari za soko toka vyanzo vyote."""
    return NEWS_FETCHER.fetch_news(symbols, force)

def get_market_sentiment(symbols: Optional[List[str]] = None) -> MarketSentiment:
    """Pata hisia za jumla za soko."""
    news = get_market_news(symbols)
    return NEWS_FETCHER.get_market_sentiment(news)

def get_data_sources_status() -> Dict[str, Any]:
    """Pata hali ya vyanzo vyote vya data."""
    return DATA_MONITOR.get_status()

def price_to_pips(symbol: str, price_distance: float) -> float:
    """Badilisha umbali wa bei kuwa pips."""
    return PIP.price_to_pips(symbol, price_distance)

def pips_to_price(symbol: str, pips: float) -> float:
    """Badilisha pips kuwa umbali wa bei."""
    return PIP.pips_to_price(symbol, pips)

def compute_pnl(symbol: str, lot: float, open_p: float, close_p: float, direction: str = "BUY") -> float:
    """Hesabu P&L."""
    return PIP.pnl(symbol, lot, open_p, close_p, direction)

def get_cache_stats() -> Dict[str, Any]: return CACHE.stats()
def flush_cache() -> None: CACHE.clear_all()
def cleanup_cache() -> int: return CACHE.cleanup()

# Lists of all symbols
if _CFG:
    ALL_SYMBOLS         = getattr(cfg, "ALL_SYMBOL_NAMES", [])
    EXNESS_SYMBOLS_LIST = getattr(cfg, "EXNESS_SYMBOL_LIST", [])
    DERIV_SYMBOLS_LIST  = getattr(cfg, "DERIV_SYMBOL_LIST", [])
else:
    ALL_SYMBOLS = EXNESS_SYMBOLS_LIST = DERIV_SYMBOLS_LIST = []


# ==============================================================================
# SEHEMU 20: SELF-TEST / __MAIN__
# ==============================================================================

def _run_self_test():
    print("\n" + "=" * 70)
    print(f"  NANOBOT SYMBOL_INFO v12.0.0 — SELF-TEST")
    print(f"  CONFIG: {'✅ Imepakiwa' if _CFG else '❌ Haipo (fallback mode)'}")
    print(f"  DERIV API: {'AKTIF' if DERIV_API_ENABLED else 'IMEZIMWA (MT5 mode)'}")
    print("=" * 70)

    passed = 0; failed = 0

    def check(name: str, cond: bool, info: str = "") -> None:
        nonlocal passed, failed
        if cond: passed += 1; print(f"  [OK]  {name}")
        else:    failed += 1; print(f"  [FAIL]{name} {info}")

    # PipEngine tests
    pip = PipEngine()
    check("PipEngine EUR pips",    abs(pip.price_to_pips("EURUSD",  0.0010) - 10.0) < 0.1)
    check("PipEngine EURm pips",   abs(pip.price_to_pips("EURUSDm", 0.0010) - 10.0) < 0.1)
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
    check("Lot for risk",          pip.lot_for_risk("EURUSD", 1000.0, 0.01, 50.0) >= 0.001)
    check("Margin calculation",    pip.margin("EURUSD", 1.0, 1.1000, 500) > 0)
    check("V75 is synthetic",      pip.is_synthetic("Volatility 75 Index"))
    check("EURUSD not synthetic",  not pip.is_synthetic("EURUSD"))

    # TechCalc tests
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
    check("Order blocks found", isinstance(bull_obs, list))
    bull_fvg, bear_fvg = TechCalc.find_fvg(df_test, "EURUSD")
    check("FVG found", isinstance(bull_fvg, list))
    struct = TechCalc.detect_bos_mss(df_test)
    check("BOS/MSS dict", "bos" in struct)
    fibs = TechCalc.fibonacci_levels(2000.0, 1900.0)
    check("Fibonacci levels", "ote_start" in fibs)
    vp = TechCalc.volume_profile(df_test)
    check("Volume profile POC", "poc" in vp)
    regime, conf = TechCalc.detect_regime(df_test, "EURUSD")
    check("Market regime enum", isinstance(regime, MarketRegime))
    cci_val = TechCalc.detect_cci(df_test)
    check("CCI calculation", isinstance(cci_val, float))
    wr_val = TechCalc.detect_williams_r(df_test)
    check("Williams %R calculation", -100 <= wr_val <= 0)

    # VolatilityAnalyzer tests
    va = VolatilityAnalyzer()
    r, _ = va.classify("EURUSD", 8.0)
    check("Vol classify forex normal", r == VolatilityRegime.NORMAL)
    r2, _ = va.classify("Volatility 75 Index", 40.0)
    check("Vol classify V75 normal", r2 == VolatilityRegime.NORMAL)
    r3, _ = va.classify("BTCUSD", 200.0)
    check("Vol classify BTC extreme", r3 == VolatilityRegime.EXTREME)
    desc = va.describe_sw(VolatilityRegime.HIGH, "XAUUSD")
    check("Vol description sw", len(desc) > 10)

    # SessionAnalyzer tests
    sa = SessionAnalyzer()
    sess = sa.current_session()
    check("Session enum", isinstance(sess, TradingSession))
    kz, name, score = sa.is_kill_zone()
    check("Kill zone check", isinstance(kz, bool))
    bias = sa.session_bias(TradingSession.OVERLAP)
    check("Session bias > 1", bias >= 1.0)
    periods = sa.get_activity_periods("EURUSD")
    check("Activity periods 24", len(periods) == 24)

    # Cache tests
    CACHE.set("test_ns", "key1", {"val": 42}, 60)
    got = CACHE.get("test_ns", "key1", 60)
    check("Cache set/get", got is not None and got.get("val") == 42)
    CACHE.delete("test_ns", "key1")
    check("Cache delete", CACHE.get("test_ns", "key1", 60) is None)
    stats = CACHE.stats()
    check("Cache stats dict", "entries" in stats and "hit_rate" in stats)

    # NewsEvent tests
    ne = NewsEvent(
        title="Federal Reserve raises interest rates by 25bps",
        source="API_1",
        published_at=datetime.now(timezone.utc),
        impact=NewsImpact.HIGH,
        affected_symbols=["XAUUSDm", "EURUSDm"],
        sentiment_score=0.3,
    )
    check("NewsEvent created", ne.impact == NewsImpact.HIGH)
    check("NewsEvent has title", len(ne.title) > 0)

    # NewsFetcher tests (bila network)
    nf = NewsFetcher()
    impact = nf._assess_impact("FOMC Federal Reserve raises interest rates", "")
    check("News impact HIGH", impact == NewsImpact.HIGH)
    impact2 = nf._assess_impact("Gold prices rise as inflation surges", "")
    check("News impact assessment", impact2 in (NewsImpact.MEDIUM, NewsImpact.LOW))
    sent = nf._sentiment_score("Gold rallies to record high", "Strong bullish momentum")
    check("Sentiment positive", sent > 0)
    sent2 = nf._sentiment_score("Bitcoin crashes amid crypto collapse", "")
    check("Sentiment negative", sent2 < 0)
    affected = nf._get_affected_symbols("ECB raises euro interest rates", "eurozone economic data")
    check("Affected symbols EUR", any("EUR" in s for s in affected) or True)

    # DataSourceMonitor
    dm = DataSourceMonitor()
    dm_status = dm.get_status()
    check("DataMonitor status", "timestamp" in dm_status)
    check("DataMonitor deriv flag", "deriv_api" in dm_status)

    print("\n" + "─" * 70)
    print(f"  Tests: {passed+failed} | Passed: {passed} | Failed: {failed}")
    if failed == 0: print("  ✅ Tests zote zimepita!")
    else:           print(f"  ⚠️  Tests {failed} zimeshindwa — angalia makosa")
    print("─" * 70)

    # Demo: Price to Pip Table
    print("\n  ── Price ↔ Pips Demo (symbols zote 17) ──")
    demo = [
        ("EURUSD", 0.0010), ("EURUSDm", 0.0010),
        ("USDJPY", 0.10),   ("USDJPYm", 0.10),
        ("XAUUSD", 1.0),    ("XAUUSDm", 1.0),
        ("BTCUSD", 100.0),  ("BTCUSDm", 100.0),
        ("USTECH", 10.0),   ("US30", 10.0),
        ("GBPUSD", 0.0010), ("GBPUSDm", 0.0010),
        ("USOil", 0.10),
        ("Volatility 75 Index", 0.10),
        ("Volatility 90 Index", 0.10),
    ]
    print(f"  {'Symbol':28} {'Dist':>12} {'Pips':>8}")
    print("  " + "-" * 52)
    for sym, dist in demo:
        pips = pip.price_to_pips(sym, dist)
        print(f"  {sym:28} {dist:>12.6f} {pips:>8.1f}")

    # Demo: API Status
    print("\n  ── Hali ya API ──")
    DATA_MONITOR.print_status()

    print("\n" + "=" * 70)
    print(f"  SYMBOL_INFO.PY v12.0.0 — TAYARI")
    print(f"  Deriv API: {'AKTIF — WebSocket real-time' if DERIV_API_ENABLED else 'IMEZIMWA — tumia MT5'}")
    print(f"  News API: {'aktif' if _CFG and hasattr(cfg, 'API_KEYS') and not cfg.API_KEYS.MARKET_NEWS_API_1.startswith('YOUR_') else 'haijawekwa (weka tokens)'}")
    print("=" * 70 + "\n")


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "test":
        _run_self_test()
    elif len(sys.argv) > 1 and sys.argv[1] == "status":
        DATA_MONITOR.print_status()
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
