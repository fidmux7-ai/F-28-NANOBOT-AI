#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
================================================================================
 ███╗   ██╗ █████╗ ███╗   ██╗ ██████╗ ██████╗  ██████╗ ████████╗
 ████╗  ██║██╔══██╗████╗  ██║██╔═══██╗██╔══██╗██╔═══██╗╚══██╔══╝
 ██╔██╗ ██║███████║██╔██╗ ██║██║   ██║██████╔╝██║   ██║   ██║
 ██║╚██╗██║██╔══██║██║╚██╗██║██║   ██║██╔══██╗██║   ██║   ██║
 ██║ ╚████║██║  ██║██║ ╚████║╚██████╔╝██████╔╝╚██████╔╝   ██║
 ╚═╝  ╚═══╝╚═╝  ╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═════╝  ╚═════╝    ╚═╝
================================================================================
CONFIG.PY — NANOBOT AI INSTITUTIONAL ENGINE v13.0.0
REAL-TIME METATRADER 5 | SINGLE BROKER | FULL LIVE DATA | ADVANCED AI
================================================================================
Toleo       : 13.0.0
Tarehe      : 2026
Lugha       : Swahili + English

MABORESHO MAKUU v13.0.0 (toka v12.0.0):
  ✅ SIMPLIFICATION: Broker moja tu — MetaTrader 5 (EXNESS) moja kwa moja
  ✅ REMOVED: API tokens za nje (News APIs, Deriv WebSocket tokens)
  ✅ REMOVED: Deriv broker — MT5 tu inayofanya kazi
  ✅ KEPT: Telegram + Email + SMS (ENABLE/DISABLE switches zote)
  ✅ UPGRADED: Real-time MT5 data feed — live prices za kweli
  ✅ UPGRADED: Advanced lot sizing engine v3 (Kelly + Fixed Fractional + ATR)
  ✅ UPGRADED: Risk architecture 12-layer ya hali ya juu
  ✅ UPGRADED: Symbol database kamili — 7 symbols kwa Exness
  ✅ UPGRADED: Session intelligence — London/NY/Asia/Overlap
  ✅ UPGRADED: ATR-based dynamic SL/TP calculator
  ✅ UPGRADED: Correlation matrix ya kina — zuia overexposure
  ✅ UPGRADED: Drawdown protection — multi-level circuit breakers
  ✅ UPGRADED: Magic number system — kila symbol/mode ina nambari yake
  ✅ UPGRADED: Performance tracking thresholds
  ✅ NEW: MT5 connection pool manager
  ✅ NEW: Real-time price validator (spike detection)
  ✅ NEW: Trading session calendar (public holidays)
  ✅ NEW: Slippage model per symbol
  ✅ NEW: Position sizing tiers based on account equity
  ✅ NEW: News-based trading pause (internal — bila external API)
  ✅ NEW: Equity curve protection (scale down on drawdown)
  ✅ NEW: Multi-timeframe data request manager
  ✅ NEW: Symbol health checker (spread, volume validation)
  ✅ NEW: Alert escalation system (Telegram → Email → SMS)

MFUMO WA NOTIFICATIONS (ENABLE/DISABLE kwa kila moja):
  TELEGRAM_CONFIG["ENABLED"] = True/False
  EMAIL_CONFIG["ENABLED"]    = True/False
  SMS_CONFIG["ENABLED"]      = True/False

JINSI YA KUTUMIA:
  1. Weka MT5 terminal yako ikiendesha
  2. Weka ACCOUNT_1["LOGIN"] na ["PASSWORD"] na ["SERVER"]
  3. Weka LIVE_MODE = False kwanza kwa demo
  4. Baada ya demo kupita vizuri → LIVE_MODE = True
================================================================================
"""
from __future__ import annotations

import logging
import math
import os
import platform
import sys
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any, Dict, FrozenSet, List, Optional, Set, Tuple, Union

# ==============================================================================
# ANGALIA TOLEO LA PYTHON
# ==============================================================================
_MIN_PY = (3, 9)
if sys.version_info < _MIN_PY:
    raise RuntimeError(
        f"NanoBot v13 inahitaji Python {_MIN_PY[0]}.{_MIN_PY[1]}+. "
        f"Una Python {sys.version_info.major}.{sys.version_info.minor}."
    )

# ==============================================================================
# SEHEMU 1: HALI YA MFUMO — OPERATIONAL MODE
# ==============================================================================
#
# LIVE_MODE = False  → Demo/Paper trading (ANZA HAPA)
# LIVE_MODE = True   → Biashara halisi kwa pesa halisi (HATARI — angalia)
#
# KANUNI YA USALAMA:
#   Hatua 1: LIVE_MODE=False + IS_DEMO=True   → Demo account ya MT5
#   Hatua 2: LIVE_MODE=False + IS_DEMO=False  → Live account, paper orders
#   Hatua 3: LIVE_MODE=True  + IS_DEMO=False  → Live trading kamili
# ==============================================================================

LIVE_MODE       : bool = False   # ⚠️ ANZA NA False — badilisha True baada ya demo
BACKTEST_MODE   : bool = False   # True = tumia data ya historia tu
PAPER_TRADING   : bool = True    # True = simulation (haitumii MT5 orders halisi)
DEBUG_MODE      : bool = False   # True = log kila kitu kwa undani

VERSION         : str  = "13.0.0"
ENGINE_NAME     : str  = "NanoBot AI Institutional Engine"
BUILD_DATE      : str  = "2026"
AUTHOR          : str  = "NanoBot AI Core Team"

# ==============================================================================
# SEHEMU 2: NJIA ZA FAILI NA SARAKA
# ==============================================================================

def _safe_base_dir() -> str:
    """Pata BASE_DIR salama."""
    env_dir = os.getenv("NANOBOT_BASE_DIR", "")
    if env_dir and os.path.isdir(env_dir):
        return env_dir
    try:
        return os.path.dirname(os.path.abspath(__file__))
    except Exception:
        return os.getcwd()

def _safe_makedirs(path: str) -> str:
    """Unda saraka kwa usalama — fallback kwa /tmp kama haki hazipo."""
    try:
        os.makedirs(path, exist_ok=True)
        test = os.path.join(path, ".write_test")
        try:
            with open(test, "w") as f:
                f.write("ok")
            os.remove(test)
            return path
        except (IOError, OSError):
            pass
    except (OSError, PermissionError):
        pass
    fallback = os.path.join("/tmp", "nanobot", os.path.basename(path))
    try:
        os.makedirs(fallback, exist_ok=True)
        return fallback
    except Exception:
        return "/tmp"

BASE_DIR    : str = _safe_base_dir()
LOGS_DIR    : str = _safe_makedirs(os.path.join(BASE_DIR, "logs"))
DATA_DIR    : str = _safe_makedirs(os.path.join(BASE_DIR, "data"))
MODELS_DIR  : str = _safe_makedirs(os.path.join(BASE_DIR, "models"))
STATE_DIR   : str = _safe_makedirs(os.path.join(BASE_DIR, "state"))
EXPORTS_DIR : str = _safe_makedirs(os.path.join(BASE_DIR, "exports"))
REPORTS_DIR : str = _safe_makedirs(os.path.join(BASE_DIR, "reports"))
CACHE_DIR   : str = _safe_makedirs(os.path.join(BASE_DIR, "cache"))
DB_DIR      : str = _safe_makedirs(os.path.join(BASE_DIR, "db"))

# Faili muhimu
STATE_FILE          : str = os.path.join(STATE_DIR,   "bot_state.json")
TRADE_LOG_CSV       : str = os.path.join(LOGS_DIR,    "trades.csv")
TRADE_LOG_JSON      : str = os.path.join(DATA_DIR,    "trades.json")
PERFORMANCE_FILE    : str = os.path.join(DATA_DIR,    "performance.json")
SIGNAL_HISTORY_FILE : str = os.path.join(DATA_DIR,    "signal_history.json")
ERROR_LOG_FILE      : str = os.path.join(LOGS_DIR,    "errors.log")
MAIN_LOG_FILE       : str = os.path.join(LOGS_DIR,    "nanobot.log")
LEARNING_DB_FILE    : str = os.path.join(DB_DIR,      "learning.db")
JOURNAL_DB_FILE     : str = os.path.join(DB_DIR,      "journal.db")
EQUITY_LOG_FILE     : str = os.path.join(DATA_DIR,    "equity_curve.json")
DAILY_REPORT_FILE   : str = os.path.join(REPORTS_DIR, "daily_report.json")
BACKTEST_FILE       : str = os.path.join(REPORTS_DIR, "backtest.json")
CONFIG_SNAPSHOT     : str = os.path.join(STATE_DIR,   "config_snapshot.json")
PRICE_CACHE_FILE    : str = os.path.join(CACHE_DIR,   "price_cache.json")
SESSION_LOG_FILE    : str = os.path.join(LOGS_DIR,    "sessions.log")

# ==============================================================================
# SEHEMU 3: MT5 ACCOUNT — CREDENTIALS NA MIPANGILIO
# ==============================================================================
#
# JINSI YA KUJAZA:
#   Njia SALAMA (inayopendekezwa kwa production):
#     Weka kwenye environment variables:
#       export MT5_LOGIN="12345678"
#       export MT5_PASSWORD="nenosiri_lako"
#       export MT5_SERVER="Exness-MT5Real4"
#
#   Njia ya haraka (kwa testing tu):
#     Badilisha moja kwa moja hapa chini
#
# KUPATA SERVER NAME:
#   Fungua MT5 → Help → About → angalia "Server"
#   Au: MT5 → Tools → Options → Server
#
# SERVERS ZA EXNESS ZINAZOJULIKANA:
#   Demo:  Exness-MT5Trial  | Exness-MT5Trial4
#   Live:  Exness-MT5Real   | Exness-MT5Real4  | Exness-MT5Real8
# ==============================================================================

def _safe_int(val: str, default: int = 0) -> int:
    """Badilisha string → int kwa usalama."""
    try:
        return int(str(val).strip())
    except (ValueError, TypeError):
        return default

ACCOUNT_1: Dict[str, Any] = {
    # ── Swichi kuu (ON/OFF) ───────────────────────────────────────────────────
    "ENABLED"           : True,              # True = ON | False = OFF kabisa

    # ── Taarifa za Akaunti ────────────────────────────────────────────────────
    "NAME"              : "Exness_Main",
    "BROKER"            : "EXNESS",
    "PLATFORM"          : "MT5",             # MetaTrader 5 — pekee inayotumika

    # ── Credentials za MT5 ────────────────────────────────────────────────────
    # Weka kwa environment variables (salama zaidi) au hapa moja kwa moja
    "LOGIN"             : _safe_int(os.getenv("MT5_LOGIN",    "0")),
    "PASSWORD"          : os.getenv("MT5_PASSWORD", "YOUR_MT5_PASSWORD_HERE"),
    "SERVER"            : os.getenv("MT5_SERVER",   "Exness-MT5Real4"),

    # ── Aina ya Akaunti ───────────────────────────────────────────────────────
    "IS_DEMO"           : True,              # True = Demo | False = Live
    "ACCOUNT_TYPE"      : "Standard",        # Standard | Raw Spread | Pro | Zero
    "CURRENCY"          : "USD",
    "LEVERAGE"          : "1:2000",          # Leverage inayotolewa na Exness

    # ── Mipangilio ya Muunganisho ──────────────────────────────────────────────
    "TIMEOUT_SEC"       : 30,               # Sekunde za kusubiri muunganisho
    "RETRY_MAX"         : 5,                # Idadi ya kujaribu upya
    "RETRY_DELAY_SEC"   : 3.0,
    "RECONNECT_DELAY"   : 10.0,             # Sekunde kabla ya kuunganika upya
    "HEARTBEAT_SEC"     : 60,               # Ping kila sekunde N

    # ── MT5 Path (kawaida inapatikana otomatiki) ──────────────────────────────
    # Weka kamwe kama MT5 ipo mahali maalum tu
    "MT5_PATH"          : os.getenv("MT5_PATH", ""),

    # ── Vikwazo vya Akaunti ───────────────────────────────────────────────────
    "MAX_POSITIONS_TOTAL"       : 21,        # Positions nyingi zaidi (3 × 7 symbols)
    "MAX_POSITIONS_PER_SYMBOL"  : 3,
    "MAX_DAILY_LOSS_PCT"        : 0.05,      # 5% hasara ya siku → simama
    "MAX_TOTAL_DRAWDOWN_PCT"    : 0.15,      # 15% drawdown → simama kabisa
    "DAILY_PROFIT_TARGET_PCT"   : 0.05,      # 5% faida ya siku (optional)

    # ── Symbols zinazoruhusiwa kwa akaunti hii ────────────────────────────────
    "SYMBOLS"           : [
        "XAUUSDm",
        "BTCUSDm",
        "USTECHm",
        "US30m",
        "EURUSDm",
        "GBPUSDm",
        "USDJPYm",
    ],

    "NOTES": "Exness MT5 — Primary broker. Forex, Crypto, Indices.",
}


# ==============================================================================
# SEHEMU 4: MT5 CONNECTION POOL MANAGER
# ==============================================================================
#
# Mipangilio ya jinsi MT5 inavyounganika na kuendesha data
# ==============================================================================

MT5_CONNECTION: Dict[str, Any] = {
    # ── Pool ya Muunganisho ───────────────────────────────────────────────────
    "MAX_CONNECTIONS"           : 1,         # MT5 inaruhusu connection moja tu
    "CONNECTION_TIMEOUT_SEC"    : 30,
    "PING_INTERVAL_SEC"         : 60,        # Angalia muunganisho kila dakika
    "AUTO_RECONNECT"            : True,

    # ── Data Request Manager ──────────────────────────────────────────────────
    "MAX_BARS_PER_REQUEST"      : 5000,      # Bars nyingi zaidi kwa ombi moja
    "MIN_BARS_REQUIRED"         : 200,       # Bars kidogo zaidi kwa uchambuzi
    "OHLCV_CACHE_ENABLED"       : True,
    "OHLCV_CACHE_TTL": {                     # Sekunde za cache kwa timeframe
        "M1"  : 10,
        "M5"  : 20,
        "M15" : 45,
        "M30" : 90,
        "H1"  : 300,
        "H4"  : 900,
        "D1"  : 3600,
        "W1"  : 86400,
        "MN1" : 259200,
    },

    # ── Real-time Tick Data ───────────────────────────────────────────────────
    "TICK_DATA_ENABLED"         : True,      # Chukua tick data za wakati halisi
    "TICK_BUFFER_SIZE"          : 1000,      # Ticks za kuhifadhi kwenye memory
    "TICK_LATENCY_MAX_MS"       : 500,       # Latency ya juu zaidi inayokubalika

    # ── Price Validation ──────────────────────────────────────────────────────
    "PRICE_SPIKE_DETECTION"     : True,      # Gundua bei zisizo za kawaida
    "SPIKE_THRESHOLD_PIPS"      : 50,        # Mabadiliko makubwa kuliko hii = spike
    "STALE_PRICE_MAX_SEC"       : 30,        # Bei ya zamani kuliko hii = tatizo

    # ── Timeframes zinazoombwa ────────────────────────────────────────────────
    "REQUIRED_TIMEFRAMES"       : ["M5", "M15", "H1", "H4", "D1"],
    "ENTRY_TIMEFRAMES"          : ["M5", "M15", "H1"],
    "HTF_TIMEFRAMES"            : ["H4", "D1"],
    "MONITOR_TIMEFRAMES"        : ["M1", "M5"],

    # ── MT5 Filling Mode ──────────────────────────────────────────────────────
    # Exness kawaida inatumia IOC au Return
    "ORDER_FILLING_MODE"        : "IOC",     # FOK | IOC | Return
    "ORDER_DEVIATION_POINTS"    : 30,        # Ukosefu unaokubalika kwa bei

    # ── Volume ya Tick Validation ─────────────────────────────────────────────
    "MIN_TICK_VOLUME"           : 10,        # Volume kidogo zaidi inayokubalika
    "LOW_VOLUME_WARNING_MULT"   : 0.3,       # < 30% ya avg = volume ndogo
}


# ==============================================================================
# SEHEMU 5: SYMBOLS DATABASE — EXNESS MT5 (7 SYMBOLS)
# ==============================================================================
#
# Kila symbol ina mipangilio yake kamili:
#   - Pip/point values za kweli
#   - SL/TP defaults
#   - Sessions bora
#   - Correlation info
#   - Volatility profile
#   - Trading modes zinazoruhusiwa
# ==============================================================================

EXNESS_SYMBOLS: Dict[str, Any] = {

    # ==========================================================================
    # XAUUSD (GOLD) — Dhahabu dhidi ya Dola
    # ==========================================================================
    "XAUUSDm": {
        # ── Taarifa za Msingi ─────────────────────────────────────────────────
        "display_name"          : "Gold / US Dollar",
        "broker"                : "EXNESS",
        "category"              : "commodity",
        "base_currency"         : "XAU",
        "quote_currency"        : "USD",

        # ── Pip na Point Values ───────────────────────────────────────────────
        "pip_size"              : 0.1,       # 1 pip = $0.10 kwa XAU/USD
        "pip_digits"            : 2,         # Decimal places za pips
        "point_size"            : 0.01,      # 1 point = $0.01
        "digits"                : 2,         # Decimal places za bei
        "contract_size"         : 100,       # Troy ounces 100 kwa lot 1.0
        "pip_value_per_lot"     : 1.0,       # $1 kwa kila pip kwa lot 1.0
        "tick_value"            : 0.01,      # Thamani ya tick moja

        # ── Lot Sizes ─────────────────────────────────────────────────────────
        "min_lot"               : 0.01,
        "max_lot"               : 50.0,
        "lot_step"              : 0.01,

        # ── Spread ───────────────────────────────────────────────────────────
        "spread_typical_pips"   : 2.5,       # Spread ya kawaida kwa pips
        "spread_max_pips"       : 15.0,      # Spread ya juu zaidi inayokubalika
        "spread_alert_pips"     : 8.0,       # Toa onyo kama spread > hii

        # ── Default SL/TP ─────────────────────────────────────────────────────
        "default_sl_pips"       : 200,
        "default_tp_pips"       : 400,
        "min_sl_pips"           : 30,        # SL kidogo zaidi inayoruhusiwa
        "min_tp_pips"           : 50,

        # ── ATR-Based SL/TP ───────────────────────────────────────────────────
        "sl_atr_multiplier"     : 1.5,       # SL = ATR × 1.5
        "tp_rr_ratio"           : 2.0,       # TP = SL × 2.0 (1:2 R:R)
        "tp2_rr_ratio"          : 3.0,       # TP2 = SL × 3.0
        "tp3_rr_ratio"          : 4.0,       # TP3 = SL × 4.0

        # ── Trailing Stop ─────────────────────────────────────────────────────
        "trailing_enabled"      : True,
        "trailing_pips"         : 120,
        "trailing_step_pips"    : 10,
        "trailing_atr_mult"     : 0.8,

        # ── Break Even ────────────────────────────────────────────────────────
        "breakeven_enabled"     : True,
        "breakeven_pips"        : 80,        # Sogeza SL → entry baada ya pips hizi
        "breakeven_buffer_pips" : 5,

        # ── Partial Close ─────────────────────────────────────────────────────
        "partial_close_enabled" : True,
        "partial_close_pips"    : 160,       # Funga sehemu baada ya pips hizi
        "partial_close_pct"     : 0.50,      # Funga 50% ya position

        # ── Session Info ──────────────────────────────────────────────────────
        "is_24h"                : True,
        "trading_hours_utc"     : (0, 23),
        "optimal_sessions"      : ["LONDON", "NEW_YORK", "NY_LONDON_OVL"],
        "avoid_sessions"        : ["ASIA_LATE", "OFF_PEAK"],
        "kill_zones"            : ["LONDON_OPEN", "NY_OPEN", "LONDON_CLOSE"],

        # ── Aina za Biashara ──────────────────────────────────────────────────
        "trading_modes_allowed" : ["SCALPING", "INTRADAY", "SWING"],
        "best_trading_mode"     : "INTRADAY",
        "scalp_min_pips"        : 20,
        "intraday_min_pips"     : 80,
        "swing_min_pips"        : 200,
        "long_min_pips"         : 500,

        # ── Volatility ────────────────────────────────────────────────────────
        "volatility_profile"    : "high",    # low | normal | high | extreme
        "volatility_rank"       : 8,         # 1=chini, 10=juu
        "atr_typical_pips"      : 150,       # ATR ya kawaida kwa M15
        "atr_high_threshold"    : 300,
        "atr_low_threshold"     : 50,

        # ── Margin na Swap ────────────────────────────────────────────────────
        "margin_pct"            : 0.5,       # 0.5% margin requirement
        "swap_long_daily"       : -2.5,      # Swap kwa long kwa usiku
        "swap_short_daily"      : 0.8,
        "swap_3x_day"           : 3,         # Siku ya swap × 3 (Jumatano)

        # ── Correlation ───────────────────────────────────────────────────────
        "positively_correlated" : ["XAUUSDm"],
        "negatively_correlated" : ["USDJPYm", "EURUSDm"],
        "dxy_correlation"       : -0.75,     # Correlation hasi na DXY

        # ── Hatua za Risk ─────────────────────────────────────────────────────
        "signal_min_confidence" : 0.62,
        "max_positions"         : 3,
        "max_risk_pct_per_trade": 0.02,      # Hatari 2% kwa biashara moja
        "magic_number"          : 130001,

        # ── MT5 na Data ───────────────────────────────────────────────────────
        "mt5_symbol"            : "XAUUSDm",
        "yfinance_ticker"       : "GC=F",
        "is_jpy_pair"           : False,
        "is_crypto"             : False,
        "is_synthetic"          : False,
        "is_commodity"          : True,

        # ── Slippage Model ────────────────────────────────────────────────────
        "slippage_typical_pips" : 0.5,
        "slippage_max_pips"     : 3.0,
        "slippage_news_pips"    : 8.0,

        # ── Habari Muhimu ─────────────────────────────────────────────────────
        "news_keywords"         : [
            "gold", "XAU", "federal reserve", "Fed", "interest rates",
            "inflation", "CPI", "NFP", "FOMC", "DXY", "dollar",
            "safe haven", "geopolitical", "war", "crisis"
        ],
        "high_impact_news"      : ["NFP", "FOMC", "CPI", "GDP", "Fed_Speech"],
        "news_pause_min"        : 30,        # Simama biashara dakika 30 kabla ya habari

        "description"           : "Dhahabu — bidhaa ya usalama, inathiriwa na Fed na DXY",
        "priority"              : 1,
        "tags"                  : ["gold", "safe_haven", "commodity", "anti_dollar"],
    },

    # ==========================================================================
    # BTCUSD (BITCOIN)
    # ==========================================================================
    "BTCUSDm": {
        "display_name"          : "Bitcoin / US Dollar",
        "broker"                : "EXNESS",
        "category"              : "crypto",
        "base_currency"         : "BTC",
        "quote_currency"        : "USD",
        "pip_size"              : 1.0,
        "pip_digits"            : 2,
        "point_size"            : 0.01,
        "digits"                : 2,
        "contract_size"         : 1,
        "pip_value_per_lot"     : 1.0,
        "tick_value"            : 0.01,
        "min_lot"               : 0.001,
        "max_lot"               : 2.0,
        "lot_step"              : 0.001,
        "spread_typical_pips"   : 30.0,
        "spread_max_pips"       : 150.0,
        "spread_alert_pips"     : 80.0,
        "default_sl_pips"       : 500,
        "default_tp_pips"       : 1000,
        "min_sl_pips"           : 100,
        "min_tp_pips"           : 200,
        "sl_atr_multiplier"     : 1.5,
        "tp_rr_ratio"           : 2.0,
        "tp2_rr_ratio"          : 3.0,
        "tp3_rr_ratio"          : 5.0,
        "trailing_enabled"      : True,
        "trailing_pips"         : 300,
        "trailing_step_pips"    : 30,
        "trailing_atr_mult"     : 1.0,
        "breakeven_enabled"     : True,
        "breakeven_pips"        : 250,
        "breakeven_buffer_pips" : 20,
        "partial_close_enabled" : True,
        "partial_close_pips"    : 500,
        "partial_close_pct"     : 0.50,
        "is_24h"                : True,
        "trading_hours_utc"     : (0, 23),
        "optimal_sessions"      : ["ALL"],
        "avoid_sessions"        : [],
        "kill_zones"            : ["LONDON_OPEN", "NY_OPEN"],
        "trading_modes_allowed" : ["INTRADAY", "SWING", "LONG"],
        "best_trading_mode"     : "SWING",
        "scalp_min_pips"        : 50,
        "intraday_min_pips"     : 200,
        "swing_min_pips"        : 500,
        "long_min_pips"         : 1000,
        "volatility_profile"    : "extreme",
        "volatility_rank"       : 10,
        "atr_typical_pips"      : 800,
        "atr_high_threshold"    : 2000,
        "atr_low_threshold"     : 300,
        "margin_pct"            : 20.0,
        "swap_long_daily"       : 0.0,
        "swap_short_daily"      : 0.0,
        "swap_3x_day"           : 3,
        "positively_correlated" : ["BTCUSDm"],
        "negatively_correlated" : [],
        "dxy_correlation"       : -0.30,
        "signal_min_confidence" : 0.68,
        "max_positions"         : 2,
        "max_risk_pct_per_trade": 0.015,
        "magic_number"          : 130002,
        "mt5_symbol"            : "BTCUSDm",
        "yfinance_ticker"       : "BTC-USD",
        "is_jpy_pair"           : False,
        "is_crypto"             : True,
        "is_synthetic"          : False,
        "is_commodity"          : False,
        "slippage_typical_pips" : 5.0,
        "slippage_max_pips"     : 30.0,
        "slippage_news_pips"    : 80.0,
        "news_keywords"         : [
            "bitcoin", "BTC", "crypto", "blockchain", "halving",
            "Coinbase", "Binance", "ETF", "SEC", "regulation"
        ],
        "high_impact_news"      : ["SEC_Crypto", "ETF_Approval", "Exchange_Hack"],
        "news_pause_min"        : 15,
        "description"           : "Bitcoin — crypto ya kwanza, volatility kubwa sana",
        "priority"              : 2,
        "tags"                  : ["crypto", "bitcoin", "volatile", "digital_asset"],
    },

    # ==========================================================================
    # USTECH (NASDAQ 100)
    # ==========================================================================
    "USTECHm": {
        "display_name"          : "NASDAQ 100 Index",
        "broker"                : "EXNESS",
        "category"              : "index",
        "base_currency"         : "USD",
        "quote_currency"        : "USD",
        "pip_size"              : 1.0,
        "pip_digits"            : 2,
        "point_size"            : 0.01,
        "digits"                : 2,
        "contract_size"         : 1,
        "pip_value_per_lot"     : 1.0,
        "tick_value"            : 0.01,
        "min_lot"               : 0.001,
        "max_lot"               : 5.0,
        "lot_step"              : 0.001,
        "spread_typical_pips"   : 1.8,
        "spread_max_pips"       : 10.0,
        "spread_alert_pips"     : 5.0,
        "default_sl_pips"       : 200,
        "default_tp_pips"       : 400,
        "min_sl_pips"           : 40,
        "min_tp_pips"           : 60,
        "sl_atr_multiplier"     : 1.0,
        "tp_rr_ratio"           : 2.0,
        "tp2_rr_ratio"          : 3.0,
        "tp3_rr_ratio"          : 4.0,
        "trailing_enabled"      : True,
        "trailing_pips"         : 150,
        "trailing_step_pips"    : 15,
        "trailing_atr_mult"     : 0.7,
        "breakeven_enabled"     : True,
        "breakeven_pips"        : 100,
        "breakeven_buffer_pips" : 8,
        "partial_close_enabled" : True,
        "partial_close_pips"    : 200,
        "partial_close_pct"     : 0.50,
        "is_24h"                : False,
        "trading_hours_utc"     : (13, 22),
        "optimal_sessions"      : ["NEW_YORK", "NY_LONDON_OVL"],
        "avoid_sessions"        : ["ASIA", "OFF_PEAK"],
        "kill_zones"            : ["NY_OPEN"],
        "trading_modes_allowed" : ["INTRADAY", "SWING"],
        "best_trading_mode"     : "INTRADAY",
        "scalp_min_pips"        : 20,
        "intraday_min_pips"     : 100,
        "swing_min_pips"        : 300,
        "long_min_pips"         : 600,
        "volatility_profile"    : "high",
        "volatility_rank"       : 7,
        "atr_typical_pips"      : 250,
        "atr_high_threshold"    : 600,
        "atr_low_threshold"     : 80,
        "margin_pct"            : 1.0,
        "swap_long_daily"       : -2.0,
        "swap_short_daily"      : -1.0,
        "swap_3x_day"           : 3,
        "positively_correlated" : ["USTECHm", "US30m"],
        "negatively_correlated" : [],
        "dxy_correlation"       : -0.40,
        "signal_min_confidence" : 0.62,
        "max_positions"         : 3,
        "max_risk_pct_per_trade": 0.02,
        "magic_number"          : 130003,
        "mt5_symbol"            : "USTECHm",
        "yfinance_ticker"       : "NQ=F",
        "is_jpy_pair"           : False,
        "is_crypto"             : False,
        "is_synthetic"          : False,
        "is_commodity"          : False,
        "slippage_typical_pips" : 0.3,
        "slippage_max_pips"     : 2.0,
        "slippage_news_pips"    : 5.0,
        "news_keywords"         : [
            "nasdaq", "tech stocks", "FAANG", "Apple", "Microsoft",
            "Google", "Amazon", "Meta", "NVDA", "Fed", "rate hike"
        ],
        "high_impact_news"      : ["NFP", "FOMC", "CPI", "Tech_Earnings"],
        "news_pause_min"        : 30,
        "description"           : "NASDAQ 100 — index ya teknolojia ya Marekani",
        "priority"              : 2,
        "tags"                  : ["index", "nasdaq", "tech", "us_market"],
    },

    # ==========================================================================
    # US30 (DOW JONES)
    # ==========================================================================
    "US30m": {
        "display_name"          : "Dow Jones Industrial Average",
        "broker"                : "EXNESS",
        "category"              : "index",
        "base_currency"         : "USD",
        "quote_currency"        : "USD",
        "pip_size"              : 1.0,
        "pip_digits"            : 2,
        "point_size"            : 0.01,
        "digits"                : 2,
        "contract_size"         : 1,
        "pip_value_per_lot"     : 1.0,
        "tick_value"            : 0.01,
        "min_lot"               : 0.001,
        "max_lot"               : 5.0,
        "lot_step"              : 0.001,
        "spread_typical_pips"   : 2.5,
        "spread_max_pips"       : 12.0,
        "spread_alert_pips"     : 6.0,
        "default_sl_pips"       : 200,
        "default_tp_pips"       : 400,
        "min_sl_pips"           : 40,
        "min_tp_pips"           : 60,
        "sl_atr_multiplier"     : 1.0,
        "tp_rr_ratio"           : 2.0,
        "tp2_rr_ratio"          : 3.0,
        "tp3_rr_ratio"          : 4.0,
        "trailing_enabled"      : True,
        "trailing_pips"         : 150,
        "trailing_step_pips"    : 15,
        "trailing_atr_mult"     : 0.7,
        "breakeven_enabled"     : True,
        "breakeven_pips"        : 100,
        "breakeven_buffer_pips" : 8,
        "partial_close_enabled" : True,
        "partial_close_pips"    : 200,
        "partial_close_pct"     : 0.50,
        "is_24h"                : False,
        "trading_hours_utc"     : (13, 22),
        "optimal_sessions"      : ["NEW_YORK", "NY_LONDON_OVL"],
        "avoid_sessions"        : ["ASIA", "OFF_PEAK"],
        "kill_zones"            : ["NY_OPEN"],
        "trading_modes_allowed" : ["INTRADAY", "SWING"],
        "best_trading_mode"     : "INTRADAY",
        "scalp_min_pips"        : 20,
        "intraday_min_pips"     : 80,
        "swing_min_pips"        : 250,
        "long_min_pips"         : 600,
        "volatility_profile"    : "medium",
        "volatility_rank"       : 6,
        "atr_typical_pips"      : 200,
        "atr_high_threshold"    : 500,
        "atr_low_threshold"     : 60,
        "margin_pct"            : 1.0,
        "swap_long_daily"       : -1.5,
        "swap_short_daily"      : -0.8,
        "swap_3x_day"           : 3,
        "positively_correlated" : ["US30m", "USTECHm"],
        "negatively_correlated" : [],
        "dxy_correlation"       : -0.35,
        "signal_min_confidence" : 0.60,
        "max_positions"         : 3,
        "max_risk_pct_per_trade": 0.02,
        "magic_number"          : 130004,
        "mt5_symbol"            : "US30m",
        "yfinance_ticker"       : "YM=F",
        "is_jpy_pair"           : False,
        "is_crypto"             : False,
        "is_synthetic"          : False,
        "is_commodity"          : False,
        "slippage_typical_pips" : 0.3,
        "slippage_max_pips"     : 2.0,
        "slippage_news_pips"    : 5.0,
        "news_keywords"         : [
            "dow jones", "US30", "DJI", "blue chips", "industrial",
            "Fed", "NFP", "earnings", "US economy"
        ],
        "high_impact_news"      : ["NFP", "FOMC", "CPI", "ISM"],
        "news_pause_min"        : 30,
        "description"           : "Dow Jones — index ya makampuni 30 makubwa ya Marekani",
        "priority"              : 3,
        "tags"                  : ["index", "dow", "us_market", "blue_chip"],
    },

    # ==========================================================================
    # EURUSD
    # ==========================================================================
    "EURUSDm": {
        "display_name"          : "Euro / US Dollar",
        "broker"                : "EXNESS",
        "category"              : "forex",
        "base_currency"         : "EUR",
        "quote_currency"        : "USD",
        "pip_size"              : 0.0001,
        "pip_digits"            : 5,
        "point_size"            : 0.00001,
        "digits"                : 5,
        "contract_size"         : 100_000,
        "pip_value_per_lot"     : 10.0,
        "tick_value"            : 0.00001,
        "min_lot"               : 0.001,
        "max_lot"               : 5.0,
        "lot_step"              : 0.001,
        "spread_typical_pips"   : 0.8,
        "spread_max_pips"       : 5.0,
        "spread_alert_pips"     : 2.5,
        "default_sl_pips"       : 150,
        "default_tp_pips"       : 300,
        "min_sl_pips"           : 15,
        "min_tp_pips"           : 20,
        "sl_atr_multiplier"     : 1.2,
        "tp_rr_ratio"           : 2.0,
        "tp2_rr_ratio"          : 3.0,
        "tp3_rr_ratio"          : 4.0,
        "trailing_enabled"      : True,
        "trailing_pips"         : 80,
        "trailing_step_pips"    : 5,
        "trailing_atr_mult"     : 0.7,
        "breakeven_enabled"     : True,
        "breakeven_pips"        : 50,
        "breakeven_buffer_pips" : 3,
        "partial_close_enabled" : True,
        "partial_close_pips"    : 100,
        "partial_close_pct"     : 0.50,
        "is_24h"                : True,
        "trading_hours_utc"     : (0, 22),
        "optimal_sessions"      : ["LONDON", "NEW_YORK", "NY_LONDON_OVL"],
        "avoid_sessions"        : ["ASIA_LATE", "OFF_PEAK"],
        "kill_zones"            : ["LONDON_OPEN", "NY_OPEN"],
        "trading_modes_allowed" : ["SCALPING", "INTRADAY", "SWING"],
        "best_trading_mode"     : "INTRADAY",
        "scalp_min_pips"        : 8,
        "intraday_min_pips"     : 30,
        "swing_min_pips"        : 100,
        "long_min_pips"         : 300,
        "volatility_profile"    : "normal",
        "volatility_rank"       : 4,
        "atr_typical_pips"      : 80,
        "atr_high_threshold"    : 200,
        "atr_low_threshold"     : 20,
        "margin_pct"            : 0.05,
        "swap_long_daily"       : -0.8,
        "swap_short_daily"      : 0.3,
        "swap_3x_day"           : 3,
        "positively_correlated" : ["EURUSDm", "GBPUSDm"],
        "negatively_correlated" : ["USDJPYm"],
        "dxy_correlation"       : -0.85,
        "signal_min_confidence" : 0.58,
        "max_positions"         : 3,
        "max_risk_pct_per_trade": 0.02,
        "magic_number"          : 130005,
        "mt5_symbol"            : "EURUSDm",
        "yfinance_ticker"       : "EURUSD=X",
        "is_jpy_pair"           : False,
        "is_crypto"             : False,
        "is_synthetic"          : False,
        "is_commodity"          : False,
        "slippage_typical_pips" : 0.1,
        "slippage_max_pips"     : 1.0,
        "slippage_news_pips"    : 3.0,
        "news_keywords"         : [
            "EUR", "euro", "ECB", "European Central Bank", "inflation eurozone",
            "EU economy", "eurozone GDP", "Lagarde", "Germany", "France"
        ],
        "high_impact_news"      : ["ECB_Rate", "EU_GDP", "EU_CPI", "EU_PMI"],
        "news_pause_min"        : 30,
        "description"           : "EUR/USD — jozi maarufu zaidi duniani",
        "priority"              : 1,
        "tags"                  : ["forex", "major", "eur", "liquid"],
    },

    # ==========================================================================
    # GBPUSD
    # ==========================================================================
    "GBPUSDm": {
        "display_name"          : "British Pound / US Dollar",
        "broker"                : "EXNESS",
        "category"              : "forex",
        "base_currency"         : "GBP",
        "quote_currency"        : "USD",
        "pip_size"              : 0.0001,
        "pip_digits"            : 5,
        "point_size"            : 0.00001,
        "digits"                : 5,
        "contract_size"         : 100_000,
        "pip_value_per_lot"     : 10.0,
        "tick_value"            : 0.00001,
        "min_lot"               : 0.001,
        "max_lot"               : 5.0,
        "lot_step"              : 0.001,
        "spread_typical_pips"   : 1.2,
        "spread_max_pips"       : 8.0,
        "spread_alert_pips"     : 3.5,
        "default_sl_pips"       : 180,
        "default_tp_pips"       : 360,
        "min_sl_pips"           : 20,
        "min_tp_pips"           : 30,
        "sl_atr_multiplier"     : 1.3,
        "tp_rr_ratio"           : 2.0,
        "tp2_rr_ratio"          : 3.0,
        "tp3_rr_ratio"          : 4.0,
        "trailing_enabled"      : True,
        "trailing_pips"         : 100,
        "trailing_step_pips"    : 8,
        "trailing_atr_mult"     : 0.7,
        "breakeven_enabled"     : True,
        "breakeven_pips"        : 60,
        "breakeven_buffer_pips" : 5,
        "partial_close_enabled" : True,
        "partial_close_pips"    : 120,
        "partial_close_pct"     : 0.50,
        "is_24h"                : True,
        "trading_hours_utc"     : (0, 22),
        "optimal_sessions"      : ["LONDON", "NY_LONDON_OVL"],
        "avoid_sessions"        : ["ASIA_LATE", "OFF_PEAK"],
        "kill_zones"            : ["LONDON_OPEN", "NY_OPEN", "LONDON_CLOSE"],
        "trading_modes_allowed" : ["SCALPING", "INTRADAY", "SWING"],
        "best_trading_mode"     : "INTRADAY",
        "scalp_min_pips"        : 10,
        "intraday_min_pips"     : 40,
        "swing_min_pips"        : 120,
        "long_min_pips"         : 350,
        "volatility_profile"    : "normal",
        "volatility_rank"       : 5,
        "atr_typical_pips"      : 100,
        "atr_high_threshold"    : 250,
        "atr_low_threshold"     : 30,
        "margin_pct"            : 0.05,
        "swap_long_daily"       : -1.2,
        "swap_short_daily"      : 0.5,
        "swap_3x_day"           : 3,
        "positively_correlated" : ["GBPUSDm", "EURUSDm"],
        "negatively_correlated" : ["USDJPYm"],
        "dxy_correlation"       : -0.78,
        "signal_min_confidence" : 0.60,
        "max_positions"         : 3,
        "max_risk_pct_per_trade": 0.02,
        "magic_number"          : 130006,
        "mt5_symbol"            : "GBPUSDm",
        "yfinance_ticker"       : "GBPUSD=X",
        "is_jpy_pair"           : False,
        "is_crypto"             : False,
        "is_synthetic"          : False,
        "is_commodity"          : False,
        "slippage_typical_pips" : 0.2,
        "slippage_max_pips"     : 1.5,
        "slippage_news_pips"    : 4.0,
        "news_keywords"         : [
            "GBP", "pound", "Bank of England", "BOE", "UK economy",
            "Brexit", "UK CPI", "UK GDP", "Bailey", "UK PMI"
        ],
        "high_impact_news"      : ["BOE_Rate", "UK_GDP", "UK_CPI", "UK_PMI"],
        "news_pause_min"        : 30,
        "description"           : "GBP/USD — Cable, jozi ya pili kwa utumiaji",
        "priority"              : 2,
        "tags"                  : ["forex", "major", "gbp", "cable"],
    },

    # ==========================================================================
    # USDJPY
    # ==========================================================================
    "USDJPYm": {
        "display_name"          : "US Dollar / Japanese Yen",
        "broker"                : "EXNESS",
        "category"              : "forex",
        "base_currency"         : "USD",
        "quote_currency"        : "JPY",
        "pip_size"              : 0.01,
        "pip_digits"            : 3,
        "point_size"            : 0.001,
        "digits"                : 3,
        "contract_size"         : 100_000,
        "pip_value_per_lot"     : 6.5,       # Approximate — inategemea bei ya JPY
        "tick_value"            : 0.001,
        "min_lot"               : 0.001,
        "max_lot"               : 5.0,
        "lot_step"              : 0.001,
        "spread_typical_pips"   : 1.0,
        "spread_max_pips"       : 6.0,
        "spread_alert_pips"     : 3.0,
        "default_sl_pips"       : 150,
        "default_tp_pips"       : 300,
        "min_sl_pips"           : 15,
        "min_tp_pips"           : 20,
        "sl_atr_multiplier"     : 1.2,
        "tp_rr_ratio"           : 2.0,
        "tp2_rr_ratio"          : 3.0,
        "tp3_rr_ratio"          : 4.0,
        "trailing_enabled"      : True,
        "trailing_pips"         : 80,
        "trailing_step_pips"    : 5,
        "trailing_atr_mult"     : 0.7,
        "breakeven_enabled"     : True,
        "breakeven_pips"        : 50,
        "breakeven_buffer_pips" : 3,
        "partial_close_enabled" : True,
        "partial_close_pips"    : 100,
        "partial_close_pct"     : 0.50,
        "is_24h"                : True,
        "trading_hours_utc"     : (0, 22),
        "optimal_sessions"      : ["TOKYO", "LONDON", "NY_LONDON_OVL"],
        "avoid_sessions"        : ["OFF_PEAK"],
        "kill_zones"            : ["TOKYO_OPEN", "LONDON_OPEN", "NY_OPEN"],
        "trading_modes_allowed" : ["SCALPING", "INTRADAY", "SWING"],
        "best_trading_mode"     : "INTRADAY",
        "scalp_min_pips"        : 8,
        "intraday_min_pips"     : 30,
        "swing_min_pips"        : 100,
        "long_min_pips"         : 300,
        "volatility_profile"    : "normal",
        "volatility_rank"       : 4,
        "atr_typical_pips"      : 70,
        "atr_high_threshold"    : 180,
        "atr_low_threshold"     : 20,
        "margin_pct"            : 0.05,
        "swap_long_daily"       : 1.5,       # Positive swap kwa long (yen carry)
        "swap_short_daily"      : -2.8,
        "swap_3x_day"           : 3,
        "positively_correlated" : ["USDJPYm"],
        "negatively_correlated" : ["EURUSDm", "GBPUSDm", "XAUUSDm"],
        "dxy_correlation"       : 0.75,
        "signal_min_confidence" : 0.58,
        "max_positions"         : 3,
        "max_risk_pct_per_trade": 0.02,
        "magic_number"          : 130007,
        "mt5_symbol"            : "USDJPYm",
        "yfinance_ticker"       : "USDJPY=X",
        "is_jpy_pair"           : True,
        "is_crypto"             : False,
        "is_synthetic"          : False,
        "is_commodity"          : False,
        "slippage_typical_pips" : 0.1,
        "slippage_max_pips"     : 1.0,
        "slippage_news_pips"    : 3.0,
        "news_keywords"         : [
            "JPY", "yen", "BOJ", "Bank of Japan", "Japan economy",
            "Ueda", "intervention", "carry trade", "Japan CPI", "Nikkei"
        ],
        "high_impact_news"      : ["BOJ_Rate", "Japan_CPI", "BOJ_Intervention"],
        "news_pause_min"        : 30,
        "description"           : "USD/JPY — yen carry trade, inathiriwa na Fed na BOJ",
        "priority"              : 2,
        "tags"                  : ["forex", "major", "jpy", "carry_trade"],
    },
}

# Orodha rahisi ya symbols
SYMBOL_LIST         : List[str] = list(EXNESS_SYMBOLS.keys())
ALL_SYMBOLS         : Dict[str, Any] = EXNESS_SYMBOLS   # alias
SYMBOL_TO_BROKER    : Dict[str, str] = {s: "EXNESS" for s in SYMBOL_LIST}

# Magic numbers lookup
MAGIC_NUMBERS: Dict[str, int] = {
    sym: data["magic_number"]
    for sym, data in EXNESS_SYMBOLS.items()
}

# ==============================================================================
# SEHEMU 6: RISK MANAGEMENT — ULINZI WA MTAJI (12 LAYERS)
# ==============================================================================

RISK_CONFIG: Dict[str, Any] = {

    # ── Layer 1: Capital Protection ───────────────────────────────────────────
    "MAX_DAILY_LOSS_PCT"        : 0.05,      # 5% hasara ya siku → simama siku nzima
    "MAX_WEEKLY_LOSS_PCT"       : 0.12,      # 12% hasara ya wiki → simama wiki nzima
    "MAX_MONTHLY_LOSS_PCT"      : 0.20,      # 20% hasara ya mwezi → tathmini upya
    "MAX_TOTAL_DRAWDOWN_PCT"    : 0.20,      # 20% drawdown → simama kabisa

    # ── Layer 2: Daily Profit Target ──────────────────────────────────────────
    "DAILY_PROFIT_TARGET_PCT"   : 0.05,      # Kama umefika 5% faida → simama siku
    "PROFIT_PROTECT_ENABLED"    : True,      # Lindwa faida baada ya target
    "PROFIT_PROTECT_PCT"        : 0.50,      # Lindwa 50% ya faida ya siku

    # ── Layer 3: Position Limits ──────────────────────────────────────────────
    "MAX_TOTAL_POSITIONS"       : 21,        # Positions nyingi zaidi kwa wakati mmoja
    "MAX_POSITIONS_PER_SYMBOL"  : 3,
    "MAX_POSITIONS_PER_SESSION" : 5,         # Positions mpya kwa session moja
    "MAX_POSITIONS_PER_HOUR"    : 3,         # Positions mpya kwa saa moja

    # ── Layer 4: Risk Per Trade ───────────────────────────────────────────────
    "DEFAULT_RISK_PCT_PER_TRADE": 0.02,      # 2% ya equity kwa biashara moja
    "MAX_RISK_PCT_PER_TRADE"    : 0.03,      # Hatari kubwa zaidi inayoruhusiwa
    "MIN_RISK_PCT_PER_TRADE"    : 0.005,     # Hatari ndogo zaidi (ili iwe na maana)
    "TOTAL_OPEN_RISK_MAX_PCT"   : 0.10,      # Jumla ya hatari ya positions wazi

    # ── Layer 5: Equity Curve Protection ──────────────────────────────────────
    # Punguza lot size kwa automatiki kama equity inashuka
    "EQUITY_SCALING_ENABLED"    : True,
    "EQUITY_SCALE_DOWN_AT"      : [
        (0.05, 0.75),   # Drawdown 5%  → tumia 75% ya lot ya kawaida
        (0.10, 0.50),   # Drawdown 10% → tumia 50%
        (0.15, 0.25),   # Drawdown 15% → tumia 25%
        (0.20, 0.00),   # Drawdown 20% → simama biashara
    ],

    # ── Layer 6: Consecutive Loss Protection ──────────────────────────────────
    "MAX_CONSECUTIVE_LOSSES"    : 4,         # Hasara 4 mfululizo → pumzika
    "COOLDOWN_AFTER_LOSSES_MIN" : 60,        # Pumzika dakika 60
    "REDUCE_SIZE_AFTER_LOSS"    : True,
    "SIZE_REDUCTION_PER_LOSS"   : 0.20,      # Punguza 20% kwa kila hasara

    # ── Layer 7: Spread Filter ────────────────────────────────────────────────
    "SPREAD_FILTER_ENABLED"     : True,
    "MAX_SPREAD_MULTIPLIER"     : 3.0,       # Usiingie kama spread > typical × 3

    # ── Layer 8: Volatility Gate ──────────────────────────────────────────────
    "VOLATILITY_GATE_ENABLED"   : True,
    "HIGH_VOLATILITY_THRESHOLD" : 3.0,       # ATR × hii = juu sana
    "LOW_VOLATILITY_THRESHOLD"  : 0.3,       # ATR × hii = chini sana

    # ── Layer 9: Correlation Filter ───────────────────────────────────────────
    "CORRELATION_FILTER_ENABLED": True,
    "MAX_CORR_THRESHOLD"        : 0.80,      # Usiingie kama corr > 80%
    "CORR_DIRECTION_CHECK"      : True,      # Angalia mwelekeo wa correlation

    # ── Layer 10: News Guard (internal — bila external API) ───────────────────
    "NEWS_GUARD_ENABLED"        : True,
    # Masaa ya kawaida ya habari muhimu (UTC) — manual schedule
    "HIGH_IMPACT_TIMES_UTC"     : [
        {"day": "mon_fri", "hours": [8, 9],   "description": "European data"},
        {"day": "mon_fri", "hours": [13, 14], "description": "US market open + data"},
        {"day": "fri",     "hours": [13, 14], "description": "NFP Fridays"},
        {"day": "mon_fri", "hours": [21, 22], "description": "Fed speeches"},
    ],
    "NEWS_PAUSE_BEFORE_MIN"     : 15,        # Simama dakika 15 kabla
    "NEWS_PAUSE_AFTER_MIN"      : 15,        # Simama dakika 15 baada

    # ── Layer 11: Session Gate ────────────────────────────────────────────────
    "SESSION_GATE_ENABLED"      : True,
    "ALLOWED_SESSIONS"          : ["LONDON", "NEW_YORK", "NY_LONDON_OVL", "TOKYO"],
    "AVOID_OFF_PEAK"            : True,
    "AVOID_WEEKENDS"            : True,

    # ── Layer 12: Capital Gate ────────────────────────────────────────────────
    "MIN_BALANCE_TO_TRADE"      : 50.0,      # Balance ya chini zaidi inayoruhusiwa
    "MIN_FREE_MARGIN_PCT"       : 0.30,      # Free margin lazima iwe > 30% ya equity
    "MARGIN_LEVEL_MIN_PCT"      : 200.0,     # Margin level lazima > 200%
}

# ==============================================================================
# SEHEMU 7: LOT SIZING ENGINE v3
# ==============================================================================

LOT_CONFIG: Dict[str, Any] = {

    # ── Method ya Lot Sizing ──────────────────────────────────────────────────
    # "fixed"          = Lot moja bila kubadilika
    # "fixed_fractional" = risk% ya balance (inayopendekezwa)
    # "kelly"          = Kelly Criterion (kwa wataalam)
    # "atr_based"      = Lot kulingana na ATR ya symbol
    # "adaptive"       = Mchanganyiko wa yote (BORA ZAIDI)
    "METHOD"                    : "adaptive",

    # ── Global Limits ─────────────────────────────────────────────────────────
    "GLOBAL_MIN_LOT"            : 0.001,
    "GLOBAL_MAX_LOT"            : 5.0,

    # ── Fixed Risk Method ─────────────────────────────────────────────────────
    "DEFAULT_RISK_PCT"          : 0.02,      # 2% ya equity
    "MIN_RISK_PCT"              : 0.005,
    "MAX_RISK_PCT"              : 0.03,

    # ── Fixed Lot ─────────────────────────────────────────────────────────────
    "FIXED_LOT"                 : 0.01,

    # ── Kelly Criterion ───────────────────────────────────────────────────────
    "KELLY_FRACTION"            : 0.25,      # Tumia 25% ya Kelly (salama zaidi)
    "KELLY_WIN_RATE_DEFAULT"    : 0.55,
    "KELLY_RR_DEFAULT"          : 2.0,
    "KELLY_MAX_PCT"             : 0.05,      # Kelly limit ya 5%

    # ── Confidence-Based Scaling ──────────────────────────────────────────────
    # Lot size inazidi kulingana na nguvu ya signal
    "CONFIDENCE_SCALING_ENABLED": True,
    "CONFIDENCE_SCALE_TABLE"    : [
        (0.55, 0.70),   # Confidence 55-60% → 70% ya lot
        (0.60, 0.85),   # 60-65% → 85%
        (0.65, 1.00),   # 65-70% → 100% (kawaida)
        (0.70, 1.15),   # 70-75% → 115%
        (0.75, 1.25),   # 75-80% → 125%
        (0.80, 1.35),   # 80%+   → 135%
    ],

    # ── Session-Based Scaling ─────────────────────────────────────────────────
    "SESSION_SCALING_ENABLED"   : True,
    "SESSION_MULTIPLIERS"       : {
        "LONDON"        : 1.10,
        "NY_LONDON_OVL" : 1.20,   # Wakati bora zaidi
        "NEW_YORK"      : 1.05,
        "TOKYO"         : 0.90,
        "ASIA"          : 0.80,
        "OFF_PEAK"      : 0.50,
    },

    # ── Equity Tiers ─────────────────────────────────────────────────────────
    # Ongeza risk kidogo kama equity inazidi (progressive sizing)
    "EQUITY_TIERS"              : [
        (0,      1000,   0.015),  # $0-$1k    → risk 1.5%
        (1000,   5000,   0.020),  # $1k-$5k   → risk 2.0%
        (5000,   10000,  0.020),  # $5k-$10k  → risk 2.0%
        (10000,  50000,  0.025),  # $10k-$50k → risk 2.5%
        (50000,  999999, 0.020),  # $50k+     → risk 2.0% (lindwa)
    ],

    # ── ATR-Based Sizing ──────────────────────────────────────────────────────
    "ATR_SIZING_ENABLED"        : True,
    "ATR_LOOKBACK"              : 20,        # Bars za ATR
    "ATR_RISK_MULTIPLIER"       : 1.5,       # SL = ATR × 1.5

    # ── Volume Rounding ───────────────────────────────────────────────────────
    "ROUND_LOT_DECIMALS"        : 3,
    "ROUND_LOT_DOWN"            : True,      # Daima piga chini kwa usalama

    # ── Maximum Lot Per Symbol ────────────────────────────────────────────────
    "MAX_LOT_BY_SYMBOL"         : {
        "XAUUSDm"  : 2.0,
        "BTCUSDm"  : 0.1,
        "USTECHm"  : 1.0,
        "US30m"    : 1.0,
        "EURUSDm"  : 3.0,
        "GBPUSDm"  : 2.0,
        "USDJPYm"  : 3.0,
    },
}

# ==============================================================================
# SEHEMU 8: POSITION MANAGEMENT
# ==============================================================================

POSITION_CONFIG: Dict[str, Any] = {

    # ── Trailing Stop ─────────────────────────────────────────────────────────
    "TRAILING_ENABLED"          : True,
    "TRAILING_METHOD"           : "atr",     # "fixed" | "atr" | "structure"
    "TRAILING_ATR_MULT"         : 0.8,
    "TRAILING_FIXED_PIPS"       : 100,
    "TRAILING_ACTIVATION_PIPS"  : 50,        # Anza trailing baada ya pips hizi

    # ── Break Even ────────────────────────────────────────────────────────────
    "BREAKEVEN_ENABLED"         : True,
    "BREAKEVEN_ACTIVATION_PIPS" : 60,        # Sogeza SL → entry baada ya pips hizi
    "BREAKEVEN_BUFFER_PIPS"     : 5,         # Ongeza buffer pips kidogo

    # ── Partial Close ─────────────────────────────────────────────────────────
    "PARTIAL_CLOSE_ENABLED"     : True,
    "PARTIAL_CLOSE_AT_TP1"      : True,
    "PARTIAL_CLOSE_PCT_AT_TP1"  : 0.50,      # Funga 50% kwa TP1
    "PARTIAL_CLOSE_PCT_AT_TP2"  : 0.30,      # Funga 30% kwa TP2 (20% imebaki)
    "MOVE_SL_TO_BE_AFTER_TP1"   : True,      # Sogeza SL → BE baada ya TP1

    # ── Position Monitoring Interval ─────────────────────────────────────────
    "MONITOR_INTERVAL_SEC"      : 1,         # Angalia positions kila sekunde

    # ── Maximum Hold Time ─────────────────────────────────────────────────────
    "MAX_HOLD_HOURS"            : {
        "SCALPING"      : 4,
        "INTRADAY"      : 24,
        "SWING"         : 168,    # Wiki moja
        "LONG"          : 720,    # Mwezi mmoja
    },

    # ── Close On Reversal Signal ──────────────────────────────────────────────
    "CLOSE_ON_OPPOSITE_SIGNAL"  : True,
    "OPPOSITE_SIGNAL_THRESHOLD" : 0.70,      # Confidence ya signal ya opposite
}

# ==============================================================================
# SEHEMU 9: SIGNAL ENGINE CONFIGURATION
# ==============================================================================

SIGNAL_CONFIG: Dict[str, Any] = {

    # ── Confidence Thresholds ─────────────────────────────────────────────────
    "MIN_CONFIDENCE"            : 0.55,      # Confidence ya chini zaidi
    "HIGH_CONFIDENCE"           : 0.75,      # Confidence ya juu
    "VERY_HIGH_CONFIDENCE"      : 0.85,      # Confidence ya juu sana

    # ── Signal Score ─────────────────────────────────────────────────────────
    "MIN_SIGNAL_SCORE"          : 55.0,      # Score ya chini zaidi (0-100)
    "HIGH_SIGNAL_SCORE"         : 75.0,
    "VERY_HIGH_SIGNAL_SCORE"    : 85.0,

    # ── Weights za Signals ────────────────────────────────────────────────────
    "SIGNAL_WEIGHTS"            : {
        "MSS"           : 20,    # Market Structure Shift
        "BOS"           : 15,    # Break of Structure
        "CHoCH"         : 18,    # Change of Character
        "FVG"           : 12,    # Fair Value Gap
        "IFVG"          : 10,    # Internal FVG
        "BPR"           : 14,    # Balanced Price Range
        "OB_BULL"       : 16,    # Bullish Order Block
        "OB_BEAR"       : 16,    # Bearish Order Block
        "BREAKER"       : 14,    # Breaker Block
        "ENG_BULL"      : 8,     # Bullish Engulfing
        "ENG_BEAR"      : 8,     # Bearish Engulfing
        "CISD_BULL"     : 6,     # Consecutive in Same Direction Bull
        "CISD_BEAR"     : 6,
        "LIQ_SWEEP_BUY" : 15,    # Liquidity Sweep (buy-side)
        "LIQ_SWEEP_SELL": 15,
        "VWAP_BOUNCE"   : 10,    # VWAP rejection
        "OTE_ZONE"      : 12,    # Optimal Trade Entry zone
        "WYCKOFF_ACC"   : 14,    # Wyckoff Accumulation
        "WYCKOFF_DIST"  : 14,    # Wyckoff Distribution
        "AMD_SETUP"     : 18,    # Accumulation/Manipulation/Distribution
        "DMR"           : 8,     # Displacement Momentum Ratio
        "RVI"           : 8,     # Reaction Velocity Index
        "HTF_ALIGN"     : 20,    # Higher TF alignment bonus
        "SESSION_BONUS" : 10,    # Kill zone bonus
    },

    # ── HTF Alignment ─────────────────────────────────────────────────────────
    "HTF_BIAS_REQUIRED"         : True,      # Lazima HTF iwe inashauriwa
    "HTF_TIMEFRAMES"            : ["H4", "D1"],
    "HTF_WEIGHT"                : 0.30,      # 30% ya score inatoka HTF

    # ── Confluence Required ───────────────────────────────────────────────────
    "MIN_CONFLUENCE_FACTORS"    : 3,         # Angalau factors 3 lazima ziwe
    "STRONG_CONFLUENCE"         : 5,

    # ── Lookback Windows ─────────────────────────────────────────────────────
    "MSS_LOOKBACK"              : 10,
    "BOS_LOOKBACK"              : 50,
    "FVG_LOOKBACK"              : 5,
    "OB_LOOKBACK"               : 100,
    "LIQ_LOOKBACK"              : 80,
    "SWING_LEFT"                : 5,
    "SWING_RIGHT"               : 5,
}

# ==============================================================================
# SEHEMU 10: SESSION INTELLIGENCE
# ==============================================================================

SESSION_CONFIG: Dict[str, Any] = {

    # ── Trading Sessions (UTC hours) ──────────────────────────────────────────
    "SESSIONS": {
        "SYDNEY"        : {"start": 21, "end": 6,  "next_day": True,  "priority": 1},
        "TOKYO"         : {"start": 0,  "end": 9,  "next_day": False, "priority": 2},
        "ASIA"          : {"start": 0,  "end": 9,  "next_day": False, "priority": 2},
        "LONDON"        : {"start": 7,  "end": 16, "next_day": False, "priority": 4},
        "NY_LONDON_OVL" : {"start": 12, "end": 16, "next_day": False, "priority": 5},
        "NEW_YORK"      : {"start": 12, "end": 21, "next_day": False, "priority": 4},
        "LONDON_CLOSE"  : {"start": 15, "end": 16, "next_day": False, "priority": 3},
        "ASIA_LATE"     : {"start": 17, "end": 21, "next_day": False, "priority": 1},
        "OFF_PEAK"      : {"start": 21, "end": 24, "next_day": False, "priority": 0},
    },

    # ── Kill Zones (wakati bora zaidi wa kuingia) ──────────────────────────────
    "KILL_ZONES": {
        "LONDON_OPEN"   : {"start_h": 7,  "start_m": 0,  "end_h": 9,  "end_m": 0,  "score": 1.20},
        "NY_OPEN"       : {"start_h": 12, "start_m": 0,  "end_h": 14, "end_m": 0,  "score": 1.20},
        "LONDON_CLOSE"  : {"start_h": 15, "start_m": 30, "end_h": 16, "end_m": 30, "score": 1.10},
        "TOKYO_OPEN"    : {"start_h": 0,  "start_m": 0,  "end_h": 2,  "end_m": 0,  "score": 1.05},
        "SILVER_BULLET_1": {"start_h": 3, "start_m": 0,  "end_h": 4,  "end_m": 0,  "score": 1.15},
        "SILVER_BULLET_2": {"start_h": 10,"start_m": 0,  "end_h": 11, "end_m": 0,  "score": 1.15},
        "SILVER_BULLET_3": {"start_h": 14,"start_m": 30, "end_h": 15, "end_m": 30, "score": 1.10},
    },

    # ── Session Multipliers (kwa lot sizing) ──────────────────────────────────
    "SESSION_LOT_MULTIPLIERS"   : {
        "NY_LONDON_OVL" : 1.20,
        "LONDON_OPEN"   : 1.15,
        "NY_OPEN"       : 1.15,
        "LONDON"        : 1.10,
        "NEW_YORK"      : 1.05,
        "TOKYO"         : 0.90,
        "SYDNEY"        : 0.85,
        "ASIA"          : 0.80,
        "OFF_PEAK"      : 0.50,
    },

    # ── Vikwazo ───────────────────────────────────────────────────────────────
    "NO_TRADE_BEFORE_OPEN_MIN"  : 5,         # Epuka dakika 5 kabla ya session kufunguliwa
    "NO_TRADE_BEFORE_CLOSE_MIN" : 10,        # Epuka dakika 10 kabla ya soko kufungwa
    "WEEKEND_CLOSE_HOUR_UTC"    : 21,        # Funga positions Friday saa hii
    "WEEKEND_OPEN_HOUR_UTC"     : 22,        # Anza kuangalia Sunday saa hii
}

# ==============================================================================
# SEHEMU 11: TELEGRAM NOTIFICATIONS
# ==============================================================================
#
# JINSI YA KUJAZA:
#   1. Nenda kwa @BotFather kwenye Telegram → /newbot → pata token
#   2. Pata Chat ID yako: tuma ujumbe kwa bot yako kisha angalia:
#      https://api.telegram.org/bot{TOKEN}/getUpdates
#   3. Weka hapa au kwa environment variables
# ==============================================================================

TELEGRAM_CONFIG: Dict[str, Any] = {
    # ── Swichi Kuu ────────────────────────────────────────────────────────────
    "ENABLED"               : False,         # True = ON | False = Kimya kabisa

    # ── Credentials (weka ENV variables kwa usalama) ──────────────────────────
    "BOT_TOKEN"             : os.getenv("TELEGRAM_BOT_TOKEN", ""),
    "CHAT_ID"               : os.getenv("TELEGRAM_CHAT_ID", ""),
    "GROUP_ID"              : os.getenv("TELEGRAM_GROUP_ID", ""),

    # ── Aina za Arifa (kila moja inaweza kuzimwa) ─────────────────────────────
    "SEND_TRADE_SIGNALS"    : True,      # Signal mpya inayopatikana
    "SEND_TRADE_OPEN"       : True,      # Biashara imefunguliwa
    "SEND_TRADE_CLOSE"      : True,      # Biashara imefungwa
    "SEND_TRADE_MODIFY"     : True,      # SL/TP imebadilishwa
    "SEND_DAILY_REPORT"     : True,      # Ripoti ya kila siku
    "SEND_WEEKLY_REPORT"    : True,      # Ripoti ya kila wiki
    "SEND_RISK_ALERTS"      : True,      # Onyo la hatari
    "SEND_DRAWDOWN_ALERTS"  : True,      # Drawdown alert
    "SEND_SESSION_START"    : False,     # Session imeanza
    "SEND_ERROR_ALERTS"     : True,      # Makosa ya mfumo
    "SEND_HEARTBEAT"        : False,     # Ping ya maisha (kila saa)
    "SEND_EMERGENCY_STOP"   : True,      # Emergency stop
    "SEND_BREAKEVEN_MOVE"   : True,      # SL imesogezwa break even
    "SEND_PARTIAL_CLOSE"    : True,      # Sehemu ya position imefungwa
    "SEND_TRAILING_STOP"    : False,     # Trailing stop update
    "SEND_BALANCE_UPDATE"   : True,      # Balance imebadilika sana

    # ── Mipangilio ya Kutuma ──────────────────────────────────────────────────
    "TIMEOUT_SEC"           : 10,
    "RETRY_MAX"             : 3,
    "RETRY_DELAY_SEC"       : 2.0,
    "RATE_LIMIT_PER_MIN"    : 20,
    "MAX_MESSAGE_LENGTH"    : 4096,
    "USE_MARKDOWN"          : True,
    "PARSE_MODE"            : "Markdown",

    # ── Thresholds ────────────────────────────────────────────────────────────
    "MIN_CONFIDENCE_TO_ALERT"   : 0.60,
    "DRAWDOWN_ALERT_THRESHOLD"  : 0.05,  # Toa onyo kama drawdown > 5%

    # ── Ratiba ────────────────────────────────────────────────────────────────
    "DAILY_REPORT_HOUR_UTC" : 21,        # Tuma ripoti saa 21 UTC
    "WEEKLY_REPORT_DAY"     : 6,         # 6 = Jumamosi
    "HEARTBEAT_INTERVAL_MIN": 60,

    # ── URL ya API ────────────────────────────────────────────────────────────
    "API_URL"               : "https://api.telegram.org/bot{token}/{method}",
}

# Templates za Telegram
TELEGRAM_TEMPLATES: Dict[str, str] = {
    "TRADE_OPENED": (
        "✅ *BIASHARA IMEFUNGULIWA*\n"
        "━━━━━━━━━━━━━━━━━━━━━\n"
        "🏷️ Ticket   : `#{ticket}`\n"
        "📊 Symbol   : `{symbol}`\n"
        "📈 Mwelekeo : *{direction}*\n"
        "💰 Bei      : `{entry_price}`\n"
        "🛡️ Stop Loss : `{sl}` ({sl_pips:.0f} pips)\n"
        "🎯 TP1      : `{tp1}` ({tp1_pips:.0f} pips)\n"
        "🎯 TP2      : `{tp2}`\n"
        "📦 Lot      : `{lot}`\n"
        "💵 Risk     : `${risk_usd:.2f}` ({risk_pct:.1f}%)\n"
        "🔮 Confidence: `{confidence:.0f}%`\n"
        "⚡ Score    : `{signal_score:.1f}/100`\n"
        "🕐 Session  : `{session}`\n"
        "⏱️ Mode     : `{trade_mode}`\n"
        "📡 Timeframe: `{timeframe}`\n"
        "📅 Wakati   : `{time} UTC`\n"
        "━━━━━━━━━━━━━━━━━━━━━\n"
        "⚠️ _Biashara halisi — angalia account yako_"
    ),
    "TRADE_CLOSED": (
        "🔒 *BIASHARA IMEFUNGWA*\n"
        "━━━━━━━━━━━━━━━━━━━━━\n"
        "🏷️ Ticket    : `#{ticket}`\n"
        "📊 Symbol    : `{symbol}` {direction}\n"
        "💵 P/L       : `{pnl_emoji} ${pnl:.2f}` ({pips:+.1f} pips)\n"
        "📋 Sababu    : `{close_reason}`\n"
        "⏱️ Muda      : `{duration}`\n"
        "📅 Wakati    : `{time} UTC`\n"
        "💰 Balance   : `${balance:.2f}`"
    ),
    "SIGNAL_ALERT": (
        "🤖 *NANOBOT AI — {direction} SIGNAL*\n"
        "━━━━━━━━━━━━━━━━━━━━━\n"
        "📊 Symbol    : `{symbol}`\n"
        "📈 Mwelekeo  : *{direction}*\n"
        "💰 Entry     : `{entry}`\n"
        "🛡️ Stop Loss : `{sl}`\n"
        "🎯 TP1       : `{tp1}`\n"
        "🎯 TP2       : `{tp2}`\n"
        "📦 Lot       : `{lot}`\n"
        "🔮 Confidence: `{confidence:.1f}%`\n"
        "⚡ Score     : `{score:.1f}/100`\n"
        "📡 Timeframe : `{timeframe}`\n"
        "🕐 Session   : `{session}`\n"
        "📅 Wakati    : `{time} UTC`"
    ),
    "DAILY_REPORT": (
        "📊 *RIPOTI YA SIKU — NANOBOT AI v13*\n"
        "═══════════════════════════\n"
        "📅 Tarehe    : `{date}`\n"
        "━━━━━━━━━━━━━━━━━━━━━\n"
        "💰 Balance   : `${balance:.2f}`\n"
        "📈 Equity    : `${equity:.2f}`\n"
        "💵 P/L Leo   : `{pnl_emoji} ${daily_pnl:.2f}` ({daily_pct:+.2f}%)\n"
        "📉 Drawdown  : `{drawdown:.2f}%`\n"
        "━━━━━━━━━━━━━━━━━━━━━\n"
        "✅ Ushindi   : `{wins}` ({win_rate:.1f}%)\n"
        "❌ Hasara    : `{losses}`\n"
        "📊 Biashara  : `{total_trades}`\n"
        "⚡ Profit Factor: `{profit_factor:.2f}`\n"
        "📈 Best trade: `${best_trade:.2f}`\n"
        "📉 Worst trade: `${worst_trade:.2f}`\n"
        "━━━━━━━━━━━━━━━━━━━━━\n"
        "🤖 MT5 Status: `{mt5_status}`\n"
        "═══════════════════════════"
    ),
    "RISK_ALERT": (
        "⚠️ *TAHADHARI YA HATARI — NanoBot AI*\n"
        "━━━━━━━━━━━━━━━━━━━━━\n"
        "🚨 Aina     : `{alert_type}`\n"
        "📊 Thamani  : `{value}`\n"
        "📋 Maelezo  : {message}\n"
        "🕐 Wakati   : `{time} UTC`\n"
        "━━━━━━━━━━━━━━━━━━━━━\n"
        "🔧 _Hatua inayohitajika: {action}_"
    ),
    "EMERGENCY_STOP": (
        "🚨🚨 *EMERGENCY STOP — NanoBot AI* 🚨🚨\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "❌ Mfumo umesimamishwa moja kwa moja!\n"
        "📊 Sababu    : `{reason}`\n"
        "📉 Drawdown  : `{drawdown:.2f}%`\n"
        "💰 Balance   : `${balance:.2f}`\n"
        "📋 Positions : `{open_positions}` wazi\n"
        "🕐 Wakati    : `{time} UTC`\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "🔧 _Angalia MT5 yako mara moja!_"
    ),
    "BREAKEVEN_MOVE": (
        "🔒 *SL IMESOGEZWA — BREAK EVEN*\n"
        "📊 {symbol} | #{ticket}\n"
        "🛡️ SL mpya: `{new_sl}` (ilikuwa: `{old_sl}`)\n"
        "💵 Trade: Profit-protected ✅"
    ),
    "PARTIAL_CLOSE": (
        "📊 *SEHEMU IMEFUNGWA — TP{tp_level}*\n"
        "📊 {symbol} | #{ticket}\n"
        "📦 Lot iliyofungwa: `{closed_lot}` ({pct:.0f}%)\n"
        "💵 P/L sehemu: `${partial_pnl:.2f}`\n"
        "📦 Lot iliyobaki: `{remaining_lot}`"
    ),
    "MT5_CONNECTED": (
        "🔌 *MT5 IMEUNGANIKA*\n"
        "🏦 Server : `{server}`\n"
        "👤 Account: `{login}`\n"
        "💰 Balance: `${balance:.2f}`\n"
        "📊 Mode   : `{'DEMO' if is_demo else 'LIVE'}`"
    ),
    "MT5_DISCONNECTED": (
        "⚠️ *MT5 IMEKATIKA*\n"
        "🔄 Inajaribu kuunganika upya...\n"
        "🕐 Wakati: `{time} UTC`"
    ),
}

# ==============================================================================
# SEHEMU 12: EMAIL NOTIFICATIONS
# ==============================================================================
#
# Tumia SMTP ya Gmail, Outlook, au provider yoyote
# Gmail: https://myaccount.google.com/apppasswords (app password)
# ==============================================================================

EMAIL_CONFIG: Dict[str, Any] = {
    # ── Swichi Kuu ────────────────────────────────────────────────────────────
    "ENABLED"               : False,         # True = ON | False = Kimya

    # ── SMTP Settings ─────────────────────────────────────────────────────────
    "SMTP_HOST"             : os.getenv("EMAIL_SMTP_HOST", "smtp.gmail.com"),
    "SMTP_PORT"             : int(os.getenv("EMAIL_SMTP_PORT", "587")),
    "USE_TLS"               : True,          # True = STARTTLS | False = SSL
    "USE_SSL"               : False,         # Tumia SSL badala ya TLS

    # ── Credentials ───────────────────────────────────────────────────────────
    "SENDER_EMAIL"          : os.getenv("EMAIL_SENDER",   ""),
    "SENDER_PASSWORD"       : os.getenv("EMAIL_PASSWORD", ""),
    "SENDER_NAME"           : "NanoBot AI v13",

    # ── Recipients ────────────────────────────────────────────────────────────
    "TO_EMAILS"             : [os.getenv("EMAIL_TO", "")],
    "CC_EMAILS"             : [],
    "BCC_EMAILS"            : [],

    # ── Aina za Emails (kila moja inaweza kuzimwa) ────────────────────────────
    "SEND_TRADE_OPEN"       : True,
    "SEND_TRADE_CLOSE"      : True,
    "SEND_DAILY_REPORT"     : True,
    "SEND_WEEKLY_REPORT"    : True,
    "SEND_RISK_ALERTS"      : True,
    "SEND_EMERGENCY_STOP"   : True,
    "SEND_ERROR_ALERTS"     : False,         # Mengi sana — zima kwa default

    # ── Thresholds ────────────────────────────────────────────────────────────
    "MIN_TRADE_PNL_TO_SEND"     : 0.0,       # Tuma email kwa kila biashara
    "DRAWDOWN_ALERT_THRESHOLD"  : 0.08,      # Tuma kama drawdown > 8%
    "MIN_CONFIDENCE_TO_SEND"    : 0.70,

    # ── Ratiba ────────────────────────────────────────────────────────────────
    "DAILY_REPORT_HOUR_UTC" : 21,
    "WEEKLY_REPORT_DAY"     : 6,

    # ── Mipangilio ────────────────────────────────────────────────────────────
    "TIMEOUT_SEC"           : 30,
    "RETRY_MAX"             : 2,
    "MAX_BODY_LENGTH"       : 50_000,
    "USE_HTML"              : True,          # True = HTML emails | False = plain text

    # ── Subject Templates ─────────────────────────────────────────────────────
    "SUBJECTS"              : {
        "TRADE_OPEN"    : "NanoBot AI — {symbol} {direction} Biashara #{ticket}",
        "TRADE_CLOSE"   : "NanoBot AI — {symbol} Imefungwa: {pnl_emoji} ${pnl:.2f}",
        "DAILY_REPORT"  : "NanoBot AI — Ripoti ya Siku {date}",
        "WEEKLY_REPORT" : "NanoBot AI — Ripoti ya Wiki {week}",
        "RISK_ALERT"    : "NanoBot AI ⚠️ ONYO: {alert_type}",
        "EMERGENCY"     : "NanoBot AI 🚨 EMERGENCY STOP — Angalia mara moja!",
    },
}

# ==============================================================================
# SEHEMU 13: SMS NOTIFICATIONS
# ==============================================================================
#
# Provider zinazotumika: Twilio (inayopendekezwa) | Africa's Talking | Vonage
#
# TWILIO:
#   1. Tengeneza account: https://www.twilio.com
#   2. Pata nambari ya simu ya Twilio
#   3. Pata Account SID na Auth Token
#
# AFRICA'S TALKING:
#   1. Tengeneza account: https://africastalking.com
#   2. Inafaa vizuri kwa Afrika Mashariki (Tanzania, Kenya, Uganda)
# ==============================================================================

SMS_CONFIG: Dict[str, Any] = {
    # ── Swichi Kuu ────────────────────────────────────────────────────────────
    "ENABLED"               : False,         # True = ON | False = Kimya

    # ── Provider ──────────────────────────────────────────────────────────────
    "PROVIDER"              : "twilio",      # "twilio" | "africastalking" | "vonage"

    # ── Twilio Settings ───────────────────────────────────────────────────────
    "TWILIO_ACCOUNT_SID"    : os.getenv("TWILIO_SID",      ""),
    "TWILIO_AUTH_TOKEN"     : os.getenv("TWILIO_TOKEN",    ""),
    "TWILIO_FROM_NUMBER"    : os.getenv("TWILIO_FROM",     ""),

    # ── Africa's Talking Settings ─────────────────────────────────────────────
    "AT_USERNAME"           : os.getenv("AT_USERNAME",     ""),
    "AT_API_KEY"            : os.getenv("AT_API_KEY",      ""),
    "AT_SENDER_ID"          : os.getenv("AT_SENDER_ID",    "NanoBot"),

    # ── Vonage (Nexmo) Settings ───────────────────────────────────────────────
    "VONAGE_API_KEY"        : os.getenv("VONAGE_KEY",      ""),
    "VONAGE_API_SECRET"     : os.getenv("VONAGE_SECRET",   ""),
    "VONAGE_FROM"           : os.getenv("VONAGE_FROM",     "NanoBot"),

    # ── Nambari za Kupokea ─────────────────────────────────────────────────────
    # Format: "+255712345678" (Tanzania), "+254712345678" (Kenya)
    "TO_NUMBERS"            : [os.getenv("SMS_TO_NUMBER", "")],

    # ── Aina za SMS (SMS ni ghali — zima nyingi kwa default) ──────────────────
    "SEND_TRADE_OPEN"       : False,         # Biashara nyingi → SMS nyingi = gharama
    "SEND_TRADE_CLOSE"      : False,
    "SEND_DAILY_REPORT"     : True,          # Muhtasari moja kwa siku
    "SEND_RISK_ALERTS"      : True,
    "SEND_EMERGENCY_STOP"   : True,          # MUHIMU — daima tuma

    # ── Thresholds ────────────────────────────────────────────────────────────
    "DRAWDOWN_ALERT_THRESHOLD"  : 0.10,      # Tuma SMS kama drawdown > 10%
    "EMERGENCY_ONLY_SMS"        : True,      # SMS kwa hali za dharura tu

    # ── Mipangilio ────────────────────────────────────────────────────────────
    "TIMEOUT_SEC"           : 15,
    "RETRY_MAX"             : 2,
    "MAX_SMS_LENGTH"        : 160,
    "RATE_LIMIT_PER_HOUR"   : 5,             # SMS 5 kwa saa (gharama)

    # ── SMS Templates (fupi — max 160 chars) ──────────────────────────────────
    "TEMPLATES"             : {
        "DAILY_REPORT"  : "NanoBot: {date} P/L:{pnl_emoji}${pnl:.0f} Win:{wr:.0f}% Trades:{trades} Bal:${bal:.0f}",
        "RISK_ALERT"    : "NanoBot ONYO: {alert_type} | {value} | {time} UTC",
        "EMERGENCY"     : "NanoBot HARAKA: EMERGENCY STOP. DD:{dd:.1f}% Bal:${bal:.0f}. Angalia MT5 SASA!",
        "DRAWDOWN"      : "NanoBot: Drawdown {dd:.1f}% imefikiwa. Balance:${bal:.0f}. Angalia akaunti.",
    },

    # ── API URLs ──────────────────────────────────────────────────────────────
    "TWILIO_URL"            : "https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json",
    "AT_URL"                : "https://api.africastalking.com/version1/messaging",
    "VONAGE_URL"            : "https://rest.nexmo.com/sms/json",
}

# ==============================================================================
# SEHEMU 14: PERFORMANCE TRACKING
# ==============================================================================

PERFORMANCE_CONFIG: Dict[str, Any] = {
    # ── Vipimo vya Utendaji ───────────────────────────────────────────────────
    "MIN_WIN_RATE"              : 0.50,      # Win rate ya chini zaidi (50%)
    "MIN_PROFIT_FACTOR"         : 1.30,      # Profit factor ya chini zaidi
    "MIN_SHARPE_RATIO"          : 0.50,
    "MAX_DRAWDOWN_WARNING"      : 0.10,      # Toa onyo kama > 10%
    "MAX_DRAWDOWN_CRITICAL"     : 0.15,      # Hatua ya dharura kama > 15%

    # ── Ufuatiliaji wa Kila Siku ──────────────────────────────────────────────
    "TRACK_DAILY_EQUITY"        : True,
    "TRACK_WIN_RATE_ROLLING"    : 20,        # Rolling window ya trades 20
    "TRACK_PROFIT_FACTOR_ROLLING": 20,

    # ── Tathmini ya Mfumo ─────────────────────────────────────────────────────
    "PERFORMANCE_REVIEW_DAYS"   : 30,        # Tathmini kila siku 30
    "MIN_TRADES_FOR_REVIEW"     : 50,        # Biashara 50 kabla ya tathmini

    # ── Equity High Water Mark ────────────────────────────────────────────────
    "TRACK_HIGH_WATER_MARK"     : True,
    "RECORD_EQUITY_INTERVAL_MIN": 5,         # Hifadhi equity kila dakika 5

    # ── Symbol Performance ─────────────────────────────────────────────────────
    "TRACK_PER_SYMBOL"          : True,
    "TRACK_PER_SESSION"         : True,
    "TRACK_PER_TIMEFRAME"       : True,
    "TRACK_PER_SIGNAL_TYPE"     : True,

    # ── Reporting ─────────────────────────────────────────────────────────────
    "GENERATE_DAILY_REPORT"     : True,
    "GENERATE_WEEKLY_REPORT"    : True,
    "GENERATE_MONTHLY_REPORT"   : True,
    "EXPORT_TRADES_CSV"         : True,
    "EXPORT_EQUITY_CURVE"       : True,
}

# ==============================================================================
# SEHEMU 15: ADAPTIVE LEARNING CONFIGURATION
# ==============================================================================

LEARNING_CONFIG: Dict[str, Any] = {
    # ── Uwezo wa Kujifunza ────────────────────────────────────────────────────
    "ENABLED"                   : True,

    # ── Database ──────────────────────────────────────────────────────────────
    "DB_PATH"                   : LEARNING_DB_FILE,

    # ── Self-Calibration ──────────────────────────────────────────────────────
    "CALIBRATION_ENABLED"       : True,
    "CALIBRATION_INTERVAL_TRADES": 50,       # Jikagua kila biashara 50
    "CALIBRATION_MIN_TRADES"    : 30,

    # ── Confidence Threshold Adaptation ──────────────────────────────────────
    "ADAPT_CONFIDENCE_THRESHOLD": True,
    "MIN_THRESHOLD"             : 0.50,
    "MAX_THRESHOLD"             : 0.85,
    "THRESHOLD_STEP"            : 0.01,

    # ── SL/TP Learning ───────────────────────────────────────────────────────
    "LEARN_SL_TP"               : True,
    "SL_ADJUSTMENT_RANGE"       : (-0.30, 0.50),  # Badilisha ±30-50% ya SL
    "TP_ADJUSTMENT_RANGE"       : (-0.20, 0.80),

    # ── Cooldown ──────────────────────────────────────────────────────────────
    "COOLDOWN_ENABLED"          : True,
    "COOLDOWN_ON_LOSSES"        : 4,         # Simama baada ya hasara 4
    "COOLDOWN_MINUTES"          : 60,

    # ── Pattern Memory ────────────────────────────────────────────────────────
    "PATTERN_MEMORY_ENABLED"    : True,
    "MAX_PATTERNS_STORED"       : 1000,

    # ── Danger Detection ──────────────────────────────────────────────────────
    "DANGER_DETECTION_ENABLED"  : True,
    "DANGER_THRESHOLD"          : 0.70,      # Score ya hatari > hii = zuia
}

# ==============================================================================
# SEHEMU 16: BACKTEST CONFIGURATION
# ==============================================================================

BACKTEST_CONFIG: Dict[str, Any] = {
    "ENABLED"                   : BACKTEST_MODE,
    "INITIAL_CAPITAL"           : 10_000.0,
    "COMMISSION_PIPS"           : 1.5,
    "SLIPPAGE_PIPS"             : 0.5,
    "RISK_PCT"                  : 0.02,
    "MIN_BARS"                  : 500,
    "MAX_BARS"                  : 10_000,
    "START_DATE"                : "2023-01-01",
    "END_DATE"                  : "",         # Wazi = hadi leo
    "SYMBOLS"                   : ["XAUUSDm", "EURUSDm"],
    "TIMEFRAME"                 : "H1",
    "VERBOSE"                   : False,
    "SAVE_RESULTS"              : True,
    "RESULTS_FILE"              : BACKTEST_FILE,
    "MONTE_CARLO_ENABLED"       : False,
    "MONTE_CARLO_RUNS"          : 1000,
    "WALK_FORWARD_ENABLED"      : False,
    "WALK_FORWARD_PERIODS"      : 4,
}

# ==============================================================================
# SEHEMU 17: LOGGING CONFIGURATION
# ==============================================================================

LOG_CONFIG: Dict[str, Any] = {
    "LEVEL"                     : "DEBUG" if DEBUG_MODE else "INFO",
    "FORMAT"                    : "[%(asctime)s] %(levelname)-8s %(name)s: %(message)s",
    "DATE_FORMAT"               : "%Y-%m-%d %H:%M:%S",
    "FILE_ENABLED"              : True,
    "FILE_PATH"                 : MAIN_LOG_FILE,
    "FILE_MAX_BYTES"            : 10 * 1024 * 1024,  # 10MB
    "FILE_BACKUP_COUNT"         : 5,
    "CONSOLE_ENABLED"           : True,
    "CONSOLE_COLOR"             : True,
    "ERROR_FILE"                : ERROR_LOG_FILE,
    "TRADE_LOG_CSV"             : TRADE_LOG_CSV,
    "SESSION_LOG"               : SESSION_LOG_FILE,
}

# ==============================================================================
# SEHEMU 18: HEALTH MONITOR
# ==============================================================================

HEALTH_CONFIG: Dict[str, Any] = {
    "CHECK_INTERVAL_SEC"        : 30,
    "MAX_CONSECUTIVE_ERRORS"    : 10,
    "DATA_STALENESS_MAX_SEC"    : 120,
    "MT5_PING_INTERVAL_SEC"     : 60,
    "MEMORY_WARNING_MB"         : 500,
    "MEMORY_CRITICAL_MB"        : 800,
    "CPU_WARNING_PCT"           : 80,
    "RESTART_ON_CRITICAL"       : False,     # True = restart mfumo kiotomatiki
    "RESTART_MAX_TIMES"         : 3,
}

# ==============================================================================
# SEHEMU 19: CORRELATION MATRIX
# ==============================================================================

CORRELATION_MATRIX: Dict[str, Dict[str, float]] = {
    "EURUSDm" : {"GBPUSDm": 0.85, "USDJPYm": -0.75, "XAUUSDm": -0.30},
    "GBPUSDm" : {"EURUSDm": 0.85, "USDJPYm": -0.70, "XAUUSDm": -0.25},
    "USDJPYm" : {"EURUSDm": -0.75, "GBPUSDm": -0.70, "XAUUSDm": -0.70},
    "XAUUSDm" : {"USDJPYm": -0.70, "EURUSDm": -0.30, "BTCUSDm": 0.25},
    "USTECHm" : {"US30m": 0.88, "BTCUSDm": 0.72},
    "US30m"   : {"USTECHm": 0.88},
    "BTCUSDm" : {"USTECHm": 0.72, "XAUUSDm": 0.25},
}

# ==============================================================================
# SEHEMU 20: TRADING MODES
# ==============================================================================

TRADING_MODE_CONFIG: Dict[str, Any] = {
    "SCALPING": {
        "enabled"               : True,
        "timeframes"            : ["M1", "M5", "M15"],
        "htf_timeframes"        : ["H1", "H4"],
        "min_confidence"        : 0.62,
        "min_signal_score"      : 60.0,
        "max_trade_duration_min": 60,
        "risk_multiplier"       : 0.75,      # Punguza risk kwa scalping
        "sl_atr_multiplier"     : 1.0,
        "tp_rr_min"             : 1.5,
        "tp_rr_max"             : 2.5,
        "sessions_allowed"      : ["LONDON", "NY_LONDON_OVL", "NEW_YORK"],
        "max_spread_multiplier" : 2.0,
        "description"           : "Biashara za haraka — dakika 5-60",
    },
    "INTRADAY": {
        "enabled"               : True,
        "timeframes"            : ["M15", "M30", "H1"],
        "htf_timeframes"        : ["H4", "D1"],
        "min_confidence"        : 0.58,
        "min_signal_score"      : 58.0,
        "max_trade_duration_min": 1440,      # Siku moja
        "risk_multiplier"       : 1.00,
        "sl_atr_multiplier"     : 1.5,
        "tp_rr_min"             : 2.0,
        "tp_rr_max"             : 3.5,
        "sessions_allowed"      : ["LONDON", "NY_LONDON_OVL", "NEW_YORK", "TOKYO"],
        "max_spread_multiplier" : 2.5,
        "description"           : "Biashara za siku moja — masaa 1-24",
    },
    "SWING": {
        "enabled"               : True,
        "timeframes"            : ["H4", "D1"],
        "htf_timeframes"        : ["D1", "W1"],
        "min_confidence"        : 0.65,
        "min_signal_score"      : 65.0,
        "max_trade_duration_min": 10080,     # Wiki moja
        "risk_multiplier"       : 1.20,      # Ongeza kidogo kwa swing
        "sl_atr_multiplier"     : 2.0,
        "tp_rr_min"             : 2.5,
        "tp_rr_max"             : 5.0,
        "sessions_allowed"      : ["ALL"],
        "max_spread_multiplier" : 3.0,
        "description"           : "Biashara za siku kadhaa — siku 2-14",
    },
    "LONG_POSITION": {
        "enabled"               : False,     # Imezimwa kwa default
        "timeframes"            : ["D1", "W1"],
        "htf_timeframes"        : ["W1", "MN1"],
        "min_confidence"        : 0.75,
        "min_signal_score"      : 75.0,
        "max_trade_duration_min": 43200,     # Mwezi mmoja
        "risk_multiplier"       : 1.50,
        "sl_atr_multiplier"     : 3.0,
        "tp_rr_min"             : 3.0,
        "tp_rr_max"             : 8.0,
        "sessions_allowed"      : ["ALL"],
        "max_spread_multiplier" : 4.0,
        "description"           : "Biashara za muda mrefu — wiki hadi miezi",
    },
}

# ==============================================================================
# SEHEMU 21: SLIPPAGE MODEL PER SYMBOL
# ==============================================================================

SLIPPAGE_MODEL: Dict[str, Any] = {
    "ENABLED"                   : True,
    "APPLY_IN_BACKTEST"         : True,
    "APPLY_IN_LIVE"             : False,     # MT5 inashughulikia slippage yenyewe

    "PER_SYMBOL": {
        "XAUUSDm"  : {"normal_pips": 0.5, "news_pips": 8.0,  "max_pips": 3.0},
        "BTCUSDm"  : {"normal_pips": 5.0, "news_pips": 80.0, "max_pips": 30.0},
        "USTECHm"  : {"normal_pips": 0.3, "news_pips": 5.0,  "max_pips": 2.0},
        "US30m"    : {"normal_pips": 0.3, "news_pips": 5.0,  "max_pips": 2.0},
        "EURUSDm"  : {"normal_pips": 0.1, "news_pips": 3.0,  "max_pips": 1.0},
        "GBPUSDm"  : {"normal_pips": 0.2, "news_pips": 4.0,  "max_pips": 1.5},
        "USDJPYm"  : {"normal_pips": 0.1, "news_pips": 3.0,  "max_pips": 1.0},
    },

    "SESSION_MULTIPLIERS"       : {
        "NY_LONDON_OVL" : 0.8,
        "LONDON"        : 0.9,
        "NEW_YORK"      : 0.9,
        "TOKYO"         : 1.2,
        "ASIA"          : 1.5,
        "OFF_PEAK"      : 2.0,
    },
}

# ==============================================================================
# SEHEMU 22: PRICE SPIKE DETECTION
# ==============================================================================

SPIKE_DETECTION: Dict[str, Any] = {
    "ENABLED"                   : True,
    "METHOD"                    : "zscore",  # "zscore" | "iqr" | "fixed_pips"

    # Z-Score method
    "ZSCORE_WINDOW"             : 20,        # Candles za window
    "ZSCORE_THRESHOLD"          : 4.0,       # Z-score > 4 = spike

    # Fixed pips method
    "FIXED_SPIKE_PIPS"          : {
        "XAUUSDm"  : 50,
        "BTCUSDm"  : 500,
        "USTECHm"  : 100,
        "US30m"    : 100,
        "EURUSDm"  : 30,
        "GBPUSDm"  : 40,
        "USDJPYm"  : 30,
    },

    "ACTION_ON_SPIKE"           : "skip",    # "skip" | "wait" | "reject"
    "WAIT_AFTER_SPIKE_SEC"      : 30,
}

# ==============================================================================
# SEHEMU 23: SYMBOL HEALTH CHECKER
# ==============================================================================

SYMBOL_HEALTH: Dict[str, Any] = {
    "CHECK_ENABLED"             : True,
    "CHECK_INTERVAL_SEC"        : 60,

    # Spread health
    "MAX_SPREAD_TYPICAL_MULT"   : 5.0,       # Alert kama spread > typical × 5
    "MAX_SPREAD_ALERT_PCT"      : 0.50,      # Alert kama 50% ya wakati spread ni juu

    # Volume health
    "MIN_TICK_VOLUME"           : 5,
    "LOW_VOLUME_WARNING_PIPS"   : 3,

    # Price health
    "MAX_PRICE_JUMP_PIPS"       : {
        "XAUUSDm"  : 50,
        "BTCUSDm"  : 1000,
        "USTECHm"  : 200,
        "US30m"    : 200,
        "EURUSDm"  : 50,
        "GBPUSDm"  : 60,
        "USDJPYm"  : 50,
    },

    # Stale data
    "MAX_DATA_STALE_SEC"        : 30,

    # Action on unhealthy
    "SKIP_UNHEALTHY_SYMBOLS"    : True,
    "ALERT_ON_UNHEALTHY"        : True,
}

# ==============================================================================
# SEHEMU 24: FIBONACCI LEVELS
# ==============================================================================

FIBONACCI_LEVELS: Dict[float, str] = {
    0.000 : "Swing Low / Start",
    0.236 : "Minor retracement 23.6%",
    0.382 : "Shallow retracement 38.2%",
    0.500 : "Equilibrium (50%)",
    0.618 : "Golden ratio 61.8% — OTE start",
    0.705 : "OTE midpoint 70.5%",
    0.786 : "Deep retracement 78.6% — OTE end",
    1.000 : "Swing High / End",
    1.272 : "Extension 127.2%",
    1.414 : "Extension 141.4%",
    1.618 : "Golden extension 161.8%",
    2.000 : "Extension 200%",
    2.618 : "Extension 261.8%",
}

OTE_ZONE: Dict[str, float] = {
    "start" : 0.618,
    "mid"   : 0.705,
    "end"   : 0.786,
}

# ==============================================================================
# SEHEMU 25: TIMEFRAME DEFINITIONS
# ==============================================================================

TIMEFRAME_CONFIG: Dict[str, Any] = {
    "M1"  : {"minutes":    1, "bars_typical": 500,  "cache_sec":  10, "label": "1 Dakika"},
    "M5"  : {"minutes":    5, "bars_typical": 500,  "cache_sec":  20, "label": "5 Dakika"},
    "M15" : {"minutes":   15, "bars_typical": 500,  "cache_sec":  45, "label": "15 Dakika"},
    "M30" : {"minutes":   30, "bars_typical": 500,  "cache_sec":  90, "label": "30 Dakika"},
    "H1"  : {"minutes":   60, "bars_typical": 500,  "cache_sec": 300, "label": "1 Saa"},
    "H4"  : {"minutes":  240, "bars_typical": 500,  "cache_sec": 900, "label": "4 Masaa"},
    "D1"  : {"minutes": 1440, "bars_typical": 500,  "cache_sec": 3600,"label": "1 Siku"},
    "W1"  : {"minutes": 10080,"bars_typical": 200,  "cache_sec":86400,"label": "1 Wiki"},
    "MN1" : {"minutes": 43200,"bars_typical": 60,   "cache_sec":259200,"label":"1 Mwezi"},
}

# MT5 timeframe constants (zinahesabiwa runtime kama MT5 ipo)
MT5_TIMEFRAMES: Dict[str, Any] = {
    "M1" : 1, "M5": 5, "M15": 15, "M30": 30,
    "H1" : 16385, "H4": 16388,
    "D1" : 16408, "W1": 32769, "MN1": 49153,
}

# ==============================================================================
# SEHEMU 26: COMPUTE FUNCTIONS
# ==============================================================================

def compute_pnl(
    symbol: str,
    lot: float,
    open_price: float,
    close_price: float,
    direction: str,
    account_currency: str = "USD",
) -> float:
    """
    Hesabu P&L ya biashara kwa usahihi.

    Parameters
    ----------
    symbol : str — Jina la symbol (e.g., "XAUUSDm")
    lot    : float — Lot size
    open_price : float — Bei ya kuingia
    close_price: float — Bei ya kutoka
    direction  : str — "BUY" au "SELL"
    account_currency : str — Sarafu ya akaunti

    Returns
    -------
    float : P&L kwa USD
    """
    sym_data = EXNESS_SYMBOLS.get(symbol, {})
    pip_size = float(sym_data.get("pip_size", 0.0001))
    contract = float(sym_data.get("contract_size", 100_000))
    pip_val  = float(sym_data.get("pip_value_per_lot", 10.0))
    is_jpy   = bool(sym_data.get("is_jpy_pair", False))

    price_diff = close_price - open_price if direction.upper() == "BUY" else open_price - close_price

    if pip_size <= 0:
        return 0.0

    pips   = price_diff / pip_size
    pnl    = pips * pip_val * lot

    return round(pnl, 2)


def compute_lot_size(
    symbol: str,
    balance: float,
    risk_pct: float,
    sl_pips: float,
    confidence: float = 0.65,
    mode: str = "INTRADAY",
    session: str = "LONDON",
    equity: float = 0.0,
    drawdown_pct: float = 0.0,
) -> float:
    """
    Hesabu lot size kwa usahihi kamili.

    Inatumia: Fixed Fractional + Confidence Scaling + Session + Equity Scaling

    Parameters
    ----------
    symbol      : str — Symbol
    balance     : float — Balance ya akaunti ($)
    risk_pct    : float — Hatari kama decimal (0.02 = 2%)
    sl_pips     : float — Umbali wa SL kwa pips
    confidence  : float — Nguvu ya signal (0.5-1.0)
    mode        : str — "SCALPING"|"INTRADAY"|"SWING"
    session     : str — Session ya biashara
    equity      : float — Equity ya sasa (0 = tumia balance)
    drawdown_pct: float — Drawdown ya sasa (0.10 = 10%)

    Returns
    -------
    float : Lot size iliyohesabiwa (imepigiwa chini)
    """
    if equity <= 0:
        equity = balance
    if sl_pips <= 0:
        return LOT_CONFIG["GLOBAL_MIN_LOT"]

    sym_data   = EXNESS_SYMBOLS.get(symbol, {})
    pip_val    = float(sym_data.get("pip_value_per_lot", 10.0))
    min_lot    = float(sym_data.get("min_lot", 0.001))
    max_lot    = float(sym_data.get("max_lot", 5.0))
    lot_step   = float(sym_data.get("lot_step", 0.001))
    sym_max    = LOT_CONFIG["MAX_LOT_BY_SYMBOL"].get(symbol, max_lot)
    max_lot    = min(max_lot, sym_max)

    # 1. Base risk amount
    base_risk  = equity * risk_pct

    # 2. Equity curve scaling kwa drawdown
    if RISK_CONFIG["EQUITY_SCALING_ENABLED"] and drawdown_pct > 0:
        for dd_thresh, scale in RISK_CONFIG["EQUITY_SCALE_DOWN_AT"]:
            if drawdown_pct >= dd_thresh:
                base_risk *= scale

    if base_risk <= 0:
        return 0.0

    # 3. Lot ya msingi
    risk_per_pip = pip_val if pip_val > 0 else 10.0
    base_lot     = base_risk / (sl_pips * risk_per_pip)

    # 4. Confidence scaling
    if LOT_CONFIG["CONFIDENCE_SCALING_ENABLED"]:
        cf_mult = 1.0
        for cf_thresh, mult in LOT_CONFIG["CONFIDENCE_SCALE_TABLE"]:
            if confidence >= cf_thresh:
                cf_mult = mult
        base_lot *= cf_mult

    # 5. Session scaling
    if LOT_CONFIG["SESSION_SCALING_ENABLED"]:
        sess_mult = LOT_CONFIG["SESSION_MULTIPLIERS"].get(session, 1.0)
        base_lot *= sess_mult

    # 6. Mode scaling
    mode_cfg  = TRADING_MODE_CONFIG.get(mode, {})
    mode_mult = float(mode_cfg.get("risk_multiplier", 1.0))
    base_lot *= mode_mult

    # 7. Clamp kwa limits
    base_lot  = max(min_lot, min(max_lot, base_lot))

    # 8. Round down kwa lot step
    if lot_step > 0:
        steps    = math.floor(base_lot / lot_step)
        base_lot = steps * lot_step

    return round(base_lot, LOT_CONFIG["ROUND_LOT_DECIMALS"])


def compute_sl_tp(
    symbol: str,
    entry_price: float,
    direction: str,
    atr: float,
    mode: str = "INTRADAY",
    confidence: float = 0.65,
) -> Dict[str, float]:
    """
    Hesabu SL na TP kwa kutumia ATR na mipangilio ya symbol.

    Parameters
    ----------
    symbol      : str — Symbol
    entry_price : float — Bei ya kuingia
    direction   : str — "BUY" au "SELL"
    atr         : float — ATR ya sasa (kwa bei units, si pips)
    mode        : str — Trading mode
    confidence  : float — Nguvu ya signal

    Returns
    -------
    dict : {"sl": float, "tp1": float, "tp2": float, "tp3": float,
            "sl_pips": float, "tp1_pips": float, "rr_ratio": float}
    """
    sym_data    = EXNESS_SYMBOLS.get(symbol, {})
    pip_size    = float(sym_data.get("pip_size", 0.0001))
    sl_atr_mult = float(sym_data.get("sl_atr_multiplier", 1.5))
    rr1         = float(sym_data.get("tp_rr_ratio", 2.0))
    rr2         = float(sym_data.get("tp2_rr_ratio", 3.0))
    rr3         = float(sym_data.get("tp3_rr_ratio", 4.0))
    min_sl_pips = float(sym_data.get("min_sl_pips", 15))

    mode_cfg    = TRADING_MODE_CONFIG.get(mode, {})
    rr_min      = float(mode_cfg.get("tp_rr_min", 2.0))
    rr_max      = float(mode_cfg.get("tp_rr_max", 3.5))

    # Confidence-based RR — juu zaidi = RR kubwa
    rr_dynamic  = rr_min + (confidence - 0.55) / 0.45 * (rr_max - rr_min)
    rr_dynamic  = max(rr_min, min(rr_max, rr_dynamic))

    # SL distance
    sl_distance = max(atr * sl_atr_mult, min_sl_pips * pip_size)
    tp1_distance= sl_distance * rr_dynamic
    tp2_distance= sl_distance * rr2
    tp3_distance= sl_distance * rr3

    if direction.upper() == "BUY":
        sl   = entry_price - sl_distance
        tp1  = entry_price + tp1_distance
        tp2  = entry_price + tp2_distance
        tp3  = entry_price + tp3_distance
    else:
        sl   = entry_price + sl_distance
        tp1  = entry_price - tp1_distance
        tp2  = entry_price - tp2_distance
        tp3  = entry_price - tp3_distance

    sl_pips  = sl_distance / pip_size if pip_size > 0 else 0
    tp1_pips = tp1_distance / pip_size if pip_size > 0 else 0

    return {
        "sl"        : round(sl,  8),
        "tp1"       : round(tp1, 8),
        "tp2"       : round(tp2, 8),
        "tp3"       : round(tp3, 8),
        "sl_dist"   : round(sl_distance,  8),
        "tp1_dist"  : round(tp1_distance, 8),
        "sl_pips"   : round(sl_pips,  1),
        "tp1_pips"  : round(tp1_pips, 1),
        "rr_ratio"  : round(rr_dynamic, 2),
        "atr_used"  : round(atr, 8),
    }


def get_symbol_info(symbol: str) -> Dict[str, Any]:
    """Pata taarifa za symbol — fallback kwa dict tupu."""
    return EXNESS_SYMBOLS.get(symbol, {})


def get_active_symbols() -> List[str]:
    """Pata symbols zote zinazofanya kazi."""
    if not ACCOUNT_1.get("ENABLED", False):
        return []
    return [s for s in ACCOUNT_1.get("SYMBOLS", []) if s in EXNESS_SYMBOLS]


def get_magic_number(symbol: str, mode: str = "") -> int:
    """Pata magic number ya symbol."""
    base = MAGIC_NUMBERS.get(symbol, 999999)
    if mode == "SCALPING":
        return base + 10
    elif mode == "SWING":
        return base + 20
    return base


def is_symbol_tradeable(symbol: str, session: str = "") -> Tuple[bool, str]:
    """
    Angalia kama symbol inaweza kufanyiwa biashara sasa.

    Returns
    -------
    (bool, str) — (inaweza, sababu)
    """
    sym_data = EXNESS_SYMBOLS.get(symbol)
    if sym_data is None:
        return False, f"Symbol {symbol} haipo katika database"

    # Angalia masaa ya biashara
    if not sym_data.get("is_24h", False) and session:
        optimal = sym_data.get("optimal_sessions", [])
        avoid   = sym_data.get("avoid_sessions", [])
        if session in avoid:
            return False, f"{symbol}: session {session} inaepukwa"
        if optimal and session not in optimal and "ALL" not in optimal:
            return False, f"{symbol}: session {session} si bora kwa symbol hii"

    return True, "OK"


def get_correlation(sym1: str, sym2: str) -> float:
    """Pata correlation kati ya symbols mbili."""
    row = CORRELATION_MATRIX.get(sym1, {})
    return row.get(sym2, 0.0)


def check_correlation_conflict(
    new_symbol: str,
    new_direction: str,
    open_positions: List[Dict[str, Any]],
) -> Tuple[bool, str]:
    """
    Angalia kama symbol mpya ina conflict ya correlation na positions zilizo wazi.

    Returns
    -------
    (allowed: bool, reason: str)
    """
    if not RISK_CONFIG["CORRELATION_FILTER_ENABLED"]:
        return True, ""

    threshold = RISK_CONFIG["MAX_CORR_THRESHOLD"]
    open_syms = {p.get("symbol", ""): p.get("direction", "") for p in open_positions}

    for open_sym, open_dir in open_syms.items():
        corr = get_correlation(new_symbol, open_sym)
        if abs(corr) < threshold:
            continue
        if corr > 0 and new_direction == open_dir:
            return False, (
                f"Correlation ya juu ({corr:.0%}) kati ya {new_symbol} na "
                f"{open_sym} — wote {new_direction}"
            )
        if corr < 0:
            opp_dir = "SELL" if new_direction == "BUY" else "BUY"
            if open_dir == opp_dir:
                return False, (
                    f"Correlation hasi ({corr:.0%}) kati ya {new_symbol} na {open_sym}"
                )

    return True, ""


# ==============================================================================
# SEHEMU 27: VALIDATION
# ==============================================================================

def validate_config() -> List[str]:
    """
    Kagua mipangilio yote — rudisha orodha ya makosa na maonyo.

    Returns
    -------
    list : Makosa (❌) na maonyo (⚠️)
    """
    errors:   List[str] = []
    warnings: List[str] = []

    # ── MT5 Credentials ────────────────────────────────────────────────────────
    if ACCOUNT_1.get("ENABLED"):
        login = ACCOUNT_1.get("LOGIN", 0)
        pwd   = ACCOUNT_1.get("PASSWORD", "")
        srv   = ACCOUNT_1.get("SERVER",   "")

        if not login or login == 0:
            errors.append("ACCOUNT_1 LOGIN haijawekwa — weka MT5_LOGIN env variable")
        if not pwd or pwd.startswith("YOUR_"):
            errors.append("ACCOUNT_1 PASSWORD haijawekwa — weka MT5_PASSWORD env variable")
        if not srv or srv.startswith("YOUR_"):
            warnings.append("ACCOUNT_1 SERVER haijawekwa vizuri — angalia Exness-MT5Real4")

    # ── Telegram ───────────────────────────────────────────────────────────────
    if TELEGRAM_CONFIG.get("ENABLED"):
        tok = TELEGRAM_CONFIG.get("BOT_TOKEN", "")
        cid = TELEGRAM_CONFIG.get("CHAT_ID", "")
        if not tok:
            errors.append("TELEGRAM_CONFIG ENABLED=True lakini BOT_TOKEN haijawekwa")
        if not cid:
            errors.append("TELEGRAM_CONFIG ENABLED=True lakini CHAT_ID haijawekwa")

    # ── Email ──────────────────────────────────────────────────────────────────
    if EMAIL_CONFIG.get("ENABLED"):
        if not EMAIL_CONFIG.get("SENDER_EMAIL"):
            errors.append("EMAIL_CONFIG ENABLED=True lakini SENDER_EMAIL haijawekwa")
        if not EMAIL_CONFIG.get("SENDER_PASSWORD"):
            errors.append("EMAIL_CONFIG ENABLED=True lakini SENDER_PASSWORD haijawekwa")
        to_list = [e for e in EMAIL_CONFIG.get("TO_EMAILS", []) if e]
        if not to_list:
            errors.append("EMAIL_CONFIG ENABLED=True lakini TO_EMAILS haijawekwa")

    # ── SMS ────────────────────────────────────────────────────────────────────
    if SMS_CONFIG.get("ENABLED"):
        prov = SMS_CONFIG.get("PROVIDER", "twilio")
        if prov == "twilio":
            if not SMS_CONFIG.get("TWILIO_ACCOUNT_SID"):
                errors.append("SMS_CONFIG ENABLED=True (twilio) lakini TWILIO_SID haijawekwa")
            if not SMS_CONFIG.get("TWILIO_AUTH_TOKEN"):
                errors.append("SMS_CONFIG ENABLED=True (twilio) lakini TWILIO_TOKEN haijawekwa")
            if not SMS_CONFIG.get("TWILIO_FROM_NUMBER"):
                errors.append("SMS_CONFIG ENABLED=True (twilio) lakini TWILIO_FROM haijawekwa")
        elif prov == "africastalking":
            if not SMS_CONFIG.get("AT_USERNAME"):
                errors.append("SMS Africa's Talking: AT_USERNAME haijawekwa")
            if not SMS_CONFIG.get("AT_API_KEY"):
                errors.append("SMS Africa's Talking: AT_API_KEY haijawekwa")

    # ── Risk Config ────────────────────────────────────────────────────────────
    if RISK_CONFIG["MAX_DAILY_LOSS_PCT"] > 0.20:
        errors.append("MAX_DAILY_LOSS_PCT > 20% — hatari kubwa sana")
    if RISK_CONFIG["DEFAULT_RISK_PCT_PER_TRADE"] > 0.05:
        warnings.append("DEFAULT_RISK_PCT_PER_TRADE > 5% — angalia vizuri")
    if RISK_CONFIG["MAX_RISK_PCT_PER_TRADE"] > 0.05:
        warnings.append("MAX_RISK_PCT_PER_TRADE > 5% — hatari")

    # ── Symbols ────────────────────────────────────────────────────────────────
    for sym, data in EXNESS_SYMBOLS.items():
        min_l = float(data.get("min_lot", 0.001))
        max_l = float(data.get("max_lot", 5.0))
        step  = float(data.get("lot_step", 0.001))
        if min_l < 0.001:
            errors.append(f"{sym}: min_lot ({min_l}) < 0.001")
        if step <= 0:
            errors.append(f"{sym}: lot_step ({step}) lazima > 0")
        if min_l > max_l:
            errors.append(f"{sym}: min_lot > max_lot")

    # ── Magic Numbers (zisiwe sawa) ────────────────────────────────────────────
    magic_vals = list(MAGIC_NUMBERS.values())
    if len(magic_vals) != len(set(magic_vals)):
        errors.append("Magic numbers zinazorudiwa — kila symbol lazima iwe na nambari yake")

    # ── Mode ───────────────────────────────────────────────────────────────────
    if LIVE_MODE and PAPER_TRADING:
        errors.append("LIVE_MODE=True na PAPER_TRADING=True haiwezekani wakati mmoja")
    if LIVE_MODE and ACCOUNT_1.get("IS_DEMO"):
        warnings.append("LIVE_MODE=True lakini IS_DEMO=True — biashara halisi zinaenda demo")

    all_issues = errors + [f"⚠️ {w}" for w in warnings]
    return all_issues


def startup_checklist() -> Tuple[bool, List[str]]:
    """
    Fanya ukaguzi kamili kabla ya kuanza mfumo.

    Returns
    -------
    (ok_to_start: bool, issues: List[str])
    """
    issues         = validate_config()
    critical_errors= [i for i in issues if not i.startswith("⚠️")]
    ok_to_start    = len(critical_errors) == 0
    return ok_to_start, issues


def get_config_summary() -> Dict[str, Any]:
    """Pata muhtasari kamili wa mipangilio."""
    return {
        "version"               : VERSION,
        "engine_name"           : ENGINE_NAME,
        "live_mode"             : LIVE_MODE,
        "paper_trading"         : PAPER_TRADING,
        "account_enabled"       : ACCOUNT_1.get("ENABLED", False),
        "account_broker"        : ACCOUNT_1.get("BROKER", ""),
        "account_server"        : ACCOUNT_1.get("SERVER", ""),
        "account_login_set"     : ACCOUNT_1.get("LOGIN", 0) != 0,
        "account_is_demo"       : ACCOUNT_1.get("IS_DEMO", True),
        "total_symbols"         : len(EXNESS_SYMBOLS),
        "active_symbols"        : get_active_symbols(),
        "telegram_enabled"      : TELEGRAM_CONFIG.get("ENABLED", False),
        "email_enabled"         : EMAIL_CONFIG.get("ENABLED", False),
        "sms_enabled"           : SMS_CONFIG.get("ENABLED", False),
        "global_min_lot"        : LOT_CONFIG["GLOBAL_MIN_LOT"],
        "global_max_lot"        : LOT_CONFIG["GLOBAL_MAX_LOT"],
        "max_daily_loss"        : f"{RISK_CONFIG['MAX_DAILY_LOSS_PCT']*100:.1f}%",
        "max_total_positions"   : RISK_CONFIG["MAX_TOTAL_POSITIONS"],
        "default_risk_pct"      : f"{RISK_CONFIG['DEFAULT_RISK_PCT_PER_TRADE']*100:.1f}%",
        "base_dir"              : BASE_DIR,
        "logs_dir"              : LOGS_DIR,
        "db_dir"                : DB_DIR,
        "python_version"        : f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}",
        "platform"              : platform.system(),
    }


# ==============================================================================
# SEHEMU 28: DEMO FUNCTIONS
# ==============================================================================

def print_symbol_table() -> None:
    """Chapisha jedwali la symbols na mipangilio yake."""
    print(f"\n  {'Symbol':12} {'Category':12} {'Pip':8} {'Min Lot':8} {'Max Lot':8} {'Spread':8} {'Priority':8}")
    print("  " + "─" * 72)
    for sym, data in EXNESS_SYMBOLS.items():
        print(
            f"  {sym:12} "
            f"{data.get('category',''):12} "
            f"{data.get('pip_size', 0):8.5f} "
            f"{data.get('min_lot', 0):8.3f} "
            f"{data.get('max_lot', 0):8.3f} "
            f"{data.get('spread_typical_pips', 0):8.1f} "
            f"{data.get('priority', 0):8}"
        )


def print_lot_table(symbol: str = "XAUUSDm", sl_pips: float = 150) -> None:
    """Chapisha jedwali la lot sizes kwa balances tofauti."""
    print(f"\n  Jedwali la Lot Sizes — {symbol} (SL = {sl_pips} pips)")
    print(f"\n  {'Balance':>12}  {'Lot 55%':>10}  {'Lot 65%':>10}  {'Lot 75%':>10}  {'Lot 85%':>10}")
    print("  " + "─" * 58)
    for bal in [100, 200, 500, 1000, 2500, 5000, 10000, 25000, 50000]:
        l1 = compute_lot_size(symbol, bal, 0.02, sl_pips, 0.55, "INTRADAY", "LONDON")
        l2 = compute_lot_size(symbol, bal, 0.02, sl_pips, 0.65, "INTRADAY", "LONDON")
        l3 = compute_lot_size(symbol, bal, 0.02, sl_pips, 0.75, "INTRADAY", "NY_LONDON_OVL")
        l4 = compute_lot_size(symbol, bal, 0.02, sl_pips, 0.85, "INTRADAY", "NY_LONDON_OVL")
        print(f"  ${bal:>10,.0f}  {l1:>10.3f}  {l2:>10.3f}  {l3:>10.3f}  {l4:>10.3f}")


def print_pnl_examples() -> None:
    """Chapisha mifano ya P&L hesabu."""
    tests = [
        ("XAUUSDm",  0.01, 2000.00, 2015.00, "BUY"),
        ("XAUUSDm",  0.01, 2000.00, 1985.00, "BUY"),
        ("EURUSDm",  0.1,  1.10000, 1.10500, "BUY"),
        ("GBPUSDm",  0.1,  1.25000, 1.24500, "SELL"),
        ("USDJPYm",  0.1,  150.000, 151.500, "BUY"),
        ("BTCUSDm",  0.001,60000.0, 61000.0, "BUY"),
    ]
    print(f"\n  {'Symbol':12} {'Lot':>7} {'Open':>12} {'Close':>12} {'Dir':>5} {'P&L':>12}")
    print("  " + "─" * 64)
    for sym, lot, op, cl, dr in tests:
        pnl = compute_pnl(sym, lot, op, cl, dr)
        icon = "✅" if pnl >= 0 else "❌"
        print(f"  {sym:12} {lot:>7.3f} {op:>12.5f} {cl:>12.5f} {dr:>5}  {icon} ${pnl:>9.2f}")


# ==============================================================================
# MAIN — UTHIBITISHO NA DEMO
# ==============================================================================

if __name__ == "__main__":
    print("=" * 76)
    print(f"  {ENGINE_NAME}")
    print(f"  CONFIG.PY v{VERSION} — Uthibitisho wa Mfumo")
    print("=" * 76)

    summary = get_config_summary()

    print(f"\n  ── Hali ya Mfumo ──")
    print(f"  Live Mode      : {'⚡ LIVE' if summary['live_mode'] else '📄 Paper/Demo'}")
    print(f"  Paper Trading  : {summary['paper_trading']}")
    print(f"  Python         : {summary['python_version']}")
    print(f"  Platform       : {summary['platform']}")

    print(f"\n  ── Akaunti (MT5) ──")
    print(f"  Akaunti 1 (Exness): {'ON ✅' if summary['account_enabled'] else 'OFF ❌'}")
    print(f"    Broker  : {summary['account_broker']}")
    print(f"    Server  : {summary['account_server']}")
    print(f"    Login   : {'✅ Imewekwa' if summary['account_login_set'] else '❌ Haijawekwa'}")
    print(f"    Mode    : {'Demo' if summary['account_is_demo'] else 'Live'}")

    print(f"\n  ── Arifa ──")
    print(f"  Telegram : {'ON ✅' if summary['telegram_enabled'] else 'OFF (weka ENABLED=True + BOT_TOKEN + CHAT_ID)'}")
    print(f"  Email    : {'ON ✅' if summary['email_enabled'] else 'OFF (weka ENABLED=True + credentials)'}")
    print(f"  SMS      : {'ON ✅' if summary['sms_enabled'] else 'OFF (weka ENABLED=True + provider credentials)'}")

    print(f"\n  ── Symbols ({summary['total_symbols']}) ──")
    print_symbol_table()

    print(f"\n  ── P&L Mifano ──")
    print_pnl_examples()

    print(f"\n  ── Lot Size Table (XAUUSDm, SL=150 pips) ──")
    print_lot_table("XAUUSDm", 150)

    print(f"\n  ── Lot Size Table (EURUSDm, SL=50 pips) ──")
    print_lot_table("EURUSDm", 50)

    print(f"\n  ── Validation ──")
    ok, issues = startup_checklist()
    if not issues:
        print("  ✅ Validation imepita — mfumo uko tayari!")
    else:
        status = "✅ MAONYO TU" if ok else "❌ MAKOSA YALIYOPATIKANA"
        print(f"  {status}:")
        for issue in issues:
            prefix = "     ⚠️  " if issue.startswith("⚠️") else "     ❌  "
            print(f"{prefix}{issue.lstrip('⚠️ ')}")

    print(f"\n  ── Saraka ──")
    print(f"  BASE    : {summary['base_dir']}")
    print(f"  LOGS    : {summary['logs_dir']}")
    print(f"  DB      : {summary['db_dir']}")

    print("\n" + "=" * 76)
    print(f"  ✅ CONFIG.PY v{VERSION} imepakiwa vizuri")
    print(f"  ⚠️  LIVE_MODE = {LIVE_MODE} — {'BIASHARA HALISI INAWEZA KUTOKEA!' if LIVE_MODE else 'Demo mode — salama'}")
    print(f"  📡 Broker: EXNESS MT5 tu (single broker)")
    print(f"  🔔 Telegram: {'ON' if TELEGRAM_CONFIG['ENABLED'] else 'OFF'} | Email: {'ON' if EMAIL_CONFIG['ENABLED'] else 'OFF'} | SMS: {'ON' if SMS_CONFIG['ENABLED'] else 'OFF'}")
    print("=" * 76 + "\n")
