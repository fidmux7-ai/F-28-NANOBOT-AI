#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
╔══════════════════════════════════════════════════════════════════════════════════╗
║        NANOBOT AI INSTITUTIONAL TRADING ENGINE — MASTER CONFIGURATION          ║
║        Version : 11.0.0  |  Upgraded & Optimized                               ║
║                                                                                  ║
║  MAELEZO:                                                                        ║
║    Faili hili ndilo CHANZO KIKUU cha mipangilio yote ya NanoBot AI.              ║
║    Moduli zote zingine zinaagiza (import) kutoka hapa TU.                        ║
║    Credentials ZOTE za API, Telegram, MT5 accounts — ZIPO HAPA TU.              ║
║                                                                                  ║
║  BROKERS ZINAZOSAIDIWA:                                                          ║
║    • Exness (MT5) — Symbols zenye suffix "m"                                    ║
║    • Deriv  (MT5) — Symbols standard + Synthetic Indices                        ║
║                                                                                  ║
║  SYMBOLS (11 Total):                                                             ║
║    EXNESS : XAUUSDm, BTCUSDm, USTECHm, US30m, EURUSDm, GBPUSDm, USDJPYm       ║
║    DERIV  : XAUUSD, BTCUSD, USTECH, US30, EURUSD, GBPUSD, USDJPY,              ║
║             Volatility 75 Index, Volatility 90 Index, OIL_WTI (US Oil)         ║
║                                                                                  ║
║  VIPENGELE VIKUU:                                                                ║
║    ✓ Dual-account control (ON/OFF kwa kila account)                             ║
║    ✓ Telegram notifications (Enabled/Disabled)                                   ║
║    ✓ AI Dynamic Lot Sizing (0.001 ~ 5.0)                                        ║
║    ✓ Price-to-Pip engine kwa TP/SL sahihi                                       ║
║    ✓ Multi-mode trading: SCALPING / INTRADAY / SWING / LONG                     ║
║    ✓ Kill zones, sessions, news filters                                          ║
║    ✓ Full risk management & drawdown protection                                  ║
╚══════════════════════════════════════════════════════════════════════════════════╝
"""

from __future__ import annotations
import os
import math
import logging
from typing import Dict, Any, List, Tuple, Optional
from dataclasses import dataclass, field
from enum import Enum

# ──────────────────────────────────────────────────────────────────────────────
#  LOGGING SETUP
# ──────────────────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("NanoBot_CONFIG")

# ══════════════════════════════════════════════════════════════════════════════
#  SEHEMU 1: ENUMERATIONS
# ══════════════════════════════════════════════════════════════════════════════

class BrokerType(str, Enum):
    EXNESS = "Exness"
    DERIV  = "Deriv"

class TradingMode(str, Enum):
    """Hali za biashara — AI inachagua inayofaa au unaweza kuweka mwenyewe."""
    SCALPING  = "SCALPING"        # Haraka sana — M1/M5
    INTRADAY  = "INTRADAY"        # Ndani ya siku — M15/H1
    SWING     = "SWING"           # Siku 2–5 — H4/D1
    LONG      = "LONG_POSITION"   # Wiki/miezi — D1/W1
    AUTO      = "AUTO"            # AI inachagua yenyewe

class OrderType(str, Enum):
    MARKET     = "MARKET"
    BUY_LIMIT  = "BUY_LIMIT"
    BUY_STOP   = "BUY_STOP"
    SELL_LIMIT = "SELL_LIMIT"
    SELL_STOP  = "SELL_STOP"
    BUY_STOP_LIMIT  = "BUY_STOP_LIMIT"
    SELL_STOP_LIMIT = "SELL_STOP_LIMIT"

class RiskModel(str, Enum):
    FIXED_LOT       = "FIXED_LOT"
    PERCENT_BALANCE = "PERCENT_BALANCE"
    PERCENT_EQUITY  = "PERCENT_EQUITY"
    KELLY           = "KELLY_CRITERION"
    DYNAMIC_AI      = "DYNAMIC_AI"

class VolatilityRegime(str, Enum):
    EXTREMELY_LOW = "extremely_low"
    LOW           = "low"
    NORMAL        = "normal"
    ELEVATED      = "elevated"
    HIGH          = "high"
    EXTREME       = "extreme"

class TradingSession(str, Enum):
    ASIA     = "ASIA"
    LONDON   = "LONDON"
    NEW_YORK = "NEW_YORK"
    OVERLAP  = "OVERLAP"
    OFF_PEAK = "OFF_PEAK"
    ALL      = "ALL"

class SignalStrength(str, Enum):
    """Nguvu ya signal — inaathiri lot size na entry approval."""
    VERY_STRONG = "VERY_STRONG"   # Confidence ≥ 0.85
    STRONG      = "STRONG"        # Confidence 0.75–0.85
    MODERATE    = "MODERATE"      # Confidence 0.60–0.75
    WEAK        = "WEAK"          # Confidence 0.45–0.60
    TOO_WEAK    = "TOO_WEAK"      # Confidence < 0.45  → Reject

# ══════════════════════════════════════════════════════════════════════════════
#  SEHEMU 2: MFUMO WA UENDESHAJI
# ══════════════════════════════════════════════════════════════════════════════

VERSION      : str  = "11.0.0"
ENGINE_NAME  : str  = "NanoBot AI Institutional Engine"
BUILD_DATE   : str  = "2025"

# Hali ya uendeshaji
LIVE_MODE    : bool = True          # True = Live trading, False = Paper/Demo
BACKTEST_MODE: bool = False         # True = Backtest tu, hakuna live orders
PAPER_TRADING: bool = False         # True = Simulate orders bila execution

# Njia za saraka
BASE_DIR  : str = os.path.dirname(os.path.abspath(__file__))
LOGS_DIR  : str = os.path.join(BASE_DIR, "logs")
DATA_DIR  : str = os.path.join(BASE_DIR, "data")
MODELS_DIR: str = os.path.join(BASE_DIR, "models")
STATE_DIR : str = os.path.join(BASE_DIR, "state")
REPORTS_DIR: str = os.path.join(BASE_DIR, "reports")

for _d in [LOGS_DIR, DATA_DIR, MODELS_DIR, STATE_DIR, REPORTS_DIR]:
    os.makedirs(_d, exist_ok=True)

# Default trading mode — AI inabadilisha hii moja kwa moja
DEFAULT_TRADING_MODE: str = TradingMode.AUTO.value

# ══════════════════════════════════════════════════════════════════════════════
#  SEHEMU 3: TELEGRAM NOTIFICATIONS
# ══════════════════════════════════════════════════════════════════════════════
#
#  HOW TO ENABLE:
#    1. Unda bot kwenye Telegram via @BotFather → kupata BOT_TOKEN
#    2. Tuma ujumbe kwa bot yako → nenda https://api.telegram.org/bot<TOKEN>/getUpdates
#       kupata CHAT_ID yako
#    3. Weka ENABLED = True hapa chini
#
# ──────────────────────────────────────────────────────────────────────────────

TELEGRAM_CONFIG: Dict[str, Any] = {

    # ── MASTER SWITCH ── Weka True kuanza kutuma ujumbe ──────────────────────
    "ENABLED": False,   # ← Badilisha kuwa True ukitaka notifications

    # ── CREDENTIALS ── Weka hapa tu — moduli zingine ZISIWE na hizi ──────────
    "BOT_TOKEN"  : os.getenv("TELEGRAM_BOT_TOKEN", "YOUR_BOT_TOKEN_HERE"),
    "CHAT_ID"    : os.getenv("TELEGRAM_CHAT_ID",   "YOUR_CHAT_ID_HERE"),

    # ── ADMIN / GROUP CHAT (optional — kwa alerts za dharura) ─────────────────
    "ADMIN_CHAT_ID"     : os.getenv("TELEGRAM_ADMIN_CHAT_ID", ""),
    "ALERT_CHAT_ID"     : os.getenv("TELEGRAM_ALERT_CHAT_ID", ""),

    # ── API ───────────────────────────────────────────────────────────────────
    "API_BASE_URL"      : "https://api.telegram.org/bot",
    "TIMEOUT_SEC"       : 10,
    "RETRY_MAX"         : 3,
    "RETRY_DELAY_SEC"   : 2.0,
    "PARSE_MODE"        : "HTML",       # "HTML" au "Markdown"

    # ── NINI KITUMWE ─────────────────────────────────────────────────────────
    "NOTIFY_ON": {
        "trade_opened"          : True,     # Trade mpya imefunguliwa
        "trade_closed"          : True,     # Trade imefungwa (TP/SL/manual)
        "trade_modified"        : True,     # TP/SL imebadilishwa
        "breakeven_set"         : True,     # Breakeven imewekwa
        "trailing_stop_update"  : False,    # Trailing stop kila update (noisy)
        "signal_detected"       : True,     # Signal ya nguvu imepatikana
        "signal_rejected"       : False,    # Signal iliyokataliwa (noisy)
        "daily_summary"         : True,     # Ripoti ya kila siku
        "weekly_summary"        : True,     # Ripoti ya kila wiki
        "drawdown_warning"      : True,     # Onyo la drawdown
        "emergency_stop"        : True,     # LAZIMA — emergency alerts
        "account_balance"       : True,     # Balance update
        "connection_status"     : True,     # MT5 connection status
        "news_filter_active"    : True,     # Habari inayoathiri trading
        "session_start"         : True,     # Mwanzo wa session
        "session_end"           : False,    # Mwisho wa session (noisy)
        "kill_zone_start"       : True,     # Kill zone imeanza
        "partial_close"         : True,     # Partial close imefanywa
        "system_error"          : True,     # Kosa la mfumo
        "lot_size_alert"        : False,    # Lot size kubwa imetumika
    },

    # ── MINIMUM PROFIT/LOSS KWA NOTIFICATION ──────────────────────────────────
    "MIN_PROFIT_NOTIFY_USD"     : 1.0,      # Notify tu kama TP ≥ $1
    "MIN_LOSS_NOTIFY_USD"       : 0.5,      # Notify tu kama SL ≥ $0.50

    # ── RATE LIMITING (si spam) ───────────────────────────────────────────────
    "MAX_MESSAGES_PER_MINUTE"   : 20,
    "MAX_MESSAGES_PER_HOUR"     : 200,
    "COOLDOWN_SAME_TYPE_SEC"    : 5,        # Dakika 5 kati ya messages za aina moja

    # ── FORMAT YA UJUMBE ─────────────────────────────────────────────────────
    "EMOJI_MAP": {
        "BUY"           : "🟢",
        "SELL"          : "🔴",
        "TP_HIT"        : "✅",
        "SL_HIT"        : "❌",
        "BREAKEVEN"     : "🔒",
        "WARNING"       : "⚠️",
        "EMERGENCY"     : "🚨",
        "INFO"          : "ℹ️",
        "PROFIT"        : "💰",
        "LOSS"          : "📉",
        "SIGNAL"        : "📡",
        "SESSION"       : "🕐",
        "ACCOUNT"       : "🏦",
        "SCALPING"      : "⚡",
        "SWING"         : "🌊",
        "INTRADAY"      : "📊",
        "LONG"          : "🚀",
    },
}

# ── Helper function kwa moduli zingine kutuma Telegram message ─────────────
def send_telegram(message: str, chat_id: Optional[str] = None, silent: bool = False) -> bool:
    """
    Tuma ujumbe kwa Telegram.
    Returns True kama imefanikiwa, False kama imeshindwa au ENABLED=False.
    """
    if not TELEGRAM_CONFIG["ENABLED"]:
        return False
    try:
        import requests as _req
        token = TELEGRAM_CONFIG["BOT_TOKEN"]
        _cid  = chat_id or TELEGRAM_CONFIG["CHAT_ID"]
        if not token or token == "YOUR_BOT_TOKEN_HERE":
            logger.warning("Telegram: BOT_TOKEN haijawekwa!")
            return False
        if not _cid or _cid == "YOUR_CHAT_ID_HERE":
            logger.warning("Telegram: CHAT_ID haijawekwa!")
            return False
        url  = f"{TELEGRAM_CONFIG['API_BASE_URL']}{token}/sendMessage"
        data = {
            "chat_id"              : _cid,
            "text"                 : message,
            "parse_mode"           : TELEGRAM_CONFIG["PARSE_MODE"],
            "disable_notification" : silent,
        }
        resp = _req.post(url, json=data, timeout=TELEGRAM_CONFIG["TIMEOUT_SEC"])
        return resp.status_code == 200
    except Exception as e:
        logger.error(f"Telegram send failed: {e}")
        return False


# ══════════════════════════════════════════════════════════════════════════════
#  SEHEMU 4: AKAUNTI ZA MT5 — EXNESS & DERIV
# ══════════════════════════════════════════════════════════════════════════════
#
#  JINSI YA KUANZISHA:
#    • Weka credentials zako za kweli hapa au weka kwenye environment variables
#    • Badilisha ENABLED kuwa True kwa account unayotaka kuanzisha
#    • UNAWEZA kuwasha zote mbili kwa wakati mmoja au moja tu
#
# ──────────────────────────────────────────────────────────────────────────────

@dataclass
class MT5AccountConfig:
    """Mipangilio ya akaunti moja ya MT5."""
    name         : str
    broker       : str
    enabled      : bool          # Master ON/OFF switch
    login        : int           # MT5 account number
    password     : str           # MT5 password
    server       : str           # MT5 server name
    environment  : str           # "LIVE" au "DEMO"
    leverage     : int           # e.g. 500 = 1:500
    currency     : str           # Account currency, e.g. "USD"
    symbols      : List[str]     # Symbols zinazobiashariwa kwenye akaunti hii
    magic_base   : int           # Base number kwa magic numbers
    max_positions: int           # Max positions kwa akaunti hii
    description  : str = ""


# ── ACCOUNT 1: EXNESS ────────────────────────────────────────────────────────
EXNESS_ACCOUNT = MT5AccountConfig(
    name         = "Exness_Account_1",
    broker       = BrokerType.EXNESS.value,

    # ── MASTER SWITCH — Weka True kuanza trading ─────────────────────────────
    enabled      = True,   # ← ON/OFF: True = Washa, False = Zima

    # ── CREDENTIALS — Weka zako za kweli hapa ────────────────────────────────
    login        = int(os.getenv("EXNESS_LOGIN",    "0")),         # Nambari ya akaunti
    password     = os.getenv("EXNESS_PASSWORD",     "YOUR_EXNESS_PASSWORD"),
    server       = os.getenv("EXNESS_SERVER",       "Exness-MT5Trial6"),

    # ── MAELEZO YA AKAUNTI ────────────────────────────────────────────────────
    environment  = "LIVE",      # "LIVE" au "DEMO"
    leverage     = 2000,        # 1:2000 (Exness max leverage)
    currency     = "USD",
    magic_base   = 300000,      # Magic numbers zitaanza 300001, 300002, ...

    # ── SYMBOLS ZA EXNESS (suffix "m") ───────────────────────────────────────
    symbols      = [
        "XAUUSDm",    # Gold
        "BTCUSDm",    # Bitcoin
        "USTECHm",    # NASDAQ 100
        "US30m",      # Dow Jones
        "EURUSDm",    # Euro/USD
        "GBPUSDm",    # GBP/USD
        "USDJPYm",    # USD/JPY
    ],

    max_positions = 21,    # 7 symbols × 3 positions kila moja
    description  = "Exness MT5 — Forex, Gold, Crypto, Indices",
)


# ── ACCOUNT 2: DERIV ─────────────────────────────────────────────────────────
DERIV_ACCOUNT = MT5AccountConfig(
    name         = "Deriv_Account_1",
    broker       = BrokerType.DERIV.value,

    # ── MASTER SWITCH — Weka True kuanza trading ─────────────────────────────
    enabled      = True,   # ← ON/OFF: True = Washa, False = Zima

    # ── CREDENTIALS — Weka zako za kweli hapa ────────────────────────────────
    login        = int(os.getenv("DERIV_LOGIN",    "0")),          # Nambari ya akaunti
    password     = os.getenv("DERIV_PASSWORD",     "YOUR_DERIV_PASSWORD"),
    server       = os.getenv("DERIV_SERVER",       "DerivSVG-Server"),

    # ── MAELEZO YA AKAUNTI ────────────────────────────────────────────────────
    environment  = "LIVE",      # "LIVE" au "DEMO"
    leverage     = 1000,        # 1:1000
    currency     = "USD",
    magic_base   = 400000,      # Magic numbers zitaanza 400001, 400002, ...

    # ── SYMBOLS ZA DERIV (standard + synthetics) ──────────────────────────────
    symbols      = [
        "XAUUSD",              # Gold
        "BTCUSD",              # Bitcoin
        "USTECH",              # NASDAQ 100
        "US30",                # Dow Jones
        "EURUSD",              # Euro/USD
        "GBPUSD",              # GBP/USD
        "USDJPY",              # USD/JPY
        "Volatility 75 Index", # V75 Synthetic
        "Volatility 90 Index", # V90 Synthetic
        "OIL_WTI",             # US Oil (West Texas Intermediate)
    ],

    max_positions = 30,    # 10 symbols × 3 positions kila moja
    description  = "Deriv MT5 — Forex, Indices, Synthetics, Oil",
)

# ── DAFTAR LA ACCOUNTS ZOTE ───────────────────────────────────────────────────
ALL_ACCOUNTS: List[MT5AccountConfig] = [EXNESS_ACCOUNT, DERIV_ACCOUNT]
ACTIVE_ACCOUNTS: List[MT5AccountConfig] = [a for a in ALL_ACCOUNTS if a.enabled]


# ══════════════════════════════════════════════════════════════════════════════
#  SEHEMU 5: SYMBOLS REGISTRY — EXNESS BROKER
# ══════════════════════════════════════════════════════════════════════════════

EXNESS_SYMBOLS: Dict[str, Dict[str, Any]] = {

    # ─── GOLD (Exness) ────────────────────────────────────────────────────────
    "XAUUSDm": {
        "display_name"          : "Gold / US Dollar (Exness)",
        "base_symbol"           : "XAUUSD",
        "broker"                : "Exness",
        "category"              : "commodity",
        "base_currency"         : "XAU",
        "quote_currency"        : "USD",
        "digits"                : 2,
        "pip_size"              : 0.1,
        "pip_digits"            : 2,
        "point_size"            : 0.01,
        "contract_size"         : 100,
        "pip_value_per_lot"     : 10.0,
        "min_lot"               : 0.01,
        "max_lot"               : 5.0,
        "lot_step"              : 0.01,
        "spread_typical_pips"   : 1.5,
        "spread_max_pips"       : 4.0,
        "default_sl_pips"       : 150,
        "default_tp_pips"       : 300,
        "sl_atr_multiplier"     : 1.2,
        "tp_rr_ratio"           : 2.0,
        "trailing_pips"         : 100,
        "trailing_step_pips"    : 10,
        "is_jpy_pair"           : False,
        "is_crypto"             : False,
        "is_synthetic"          : False,
        "is_24h"                : True,
        "optimal_sessions"      : ["LONDON", "NEW_YORK", "OVERLAP"],
        "avoid_sessions"        : ["ASIA"],
        "volatility_profile"    : "medium",
        "margin_pct"            : 0.5,
        "swap_long"             : -5.5,
        "swap_short"            : 1.2,
        "correlated_with"       : ["GBPUSDm", "EURUSDm"],
        "yfinance_ticker"       : "GC=F",
        "priority"              : 1,
        "signal_min_confidence" : 0.62,
        "max_positions"         : 3,
        "magic_number"          : 300001,
        "tags"                  : ["safe_haven", "commodity", "gold"],
        # ── Scalping parameters ───────────────────────────────────────────────
        "scalp_sl_pips"         : 30,
        "scalp_tp_pips"         : 50,
        "scalp_max_spread"      : 2.0,
        # ── Swing parameters ──────────────────────────────────────────────────
        "swing_sl_pips"         : 250,
        "swing_tp_pips"         : 600,
        # ── Long position parameters ──────────────────────────────────────────
        "long_sl_pips"          : 500,
        "long_tp_pips"          : 1500,
    },

    # ─── BITCOIN (Exness) ─────────────────────────────────────────────────────
    "BTCUSDm": {
        "display_name"          : "Bitcoin / US Dollar (Exness)",
        "base_symbol"           : "BTCUSD",
        "broker"                : "Exness",
        "category"              : "crypto",
        "base_currency"         : "BTC",
        "quote_currency"        : "USD",
        "digits"                : 2,
        "pip_size"              : 1.0,
        "pip_digits"            : 2,
        "point_size"            : 0.01,
        "contract_size"         : 1,
        "pip_value_per_lot"     : 1.0,
        "min_lot"               : 0.001,
        "max_lot"               : 1.0,
        "lot_step"              : 0.001,
        "spread_typical_pips"   : 20.0,
        "spread_max_pips"       : 80.0,
        "default_sl_pips"       : 500,
        "default_tp_pips"       : 1000,
        "sl_atr_multiplier"     : 1.5,
        "tp_rr_ratio"           : 2.0,
        "trailing_pips"         : 300,
        "trailing_step_pips"    : 30,
        "is_jpy_pair"           : False,
        "is_crypto"             : True,
        "is_synthetic"          : False,
        "is_24h"                : True,
        "optimal_sessions"      : ["ALL"],
        "avoid_sessions"        : [],
        "volatility_profile"    : "extreme",
        "margin_pct"            : 10.0,
        "swap_long"             : 0.0,
        "swap_short"            : 0.0,
        "correlated_with"       : [],
        "yfinance_ticker"       : "BTC-USD",
        "coingecko_id"          : "bitcoin",
        "priority"              : 2,
        "signal_min_confidence" : 0.68,
        "max_positions"         : 3,
        "magic_number"          : 300002,
        "tags"                  : ["crypto", "bitcoin", "volatile"],
        "scalp_sl_pips"         : 150,
        "scalp_tp_pips"         : 250,
        "scalp_max_spread"      : 40.0,
        "swing_sl_pips"         : 800,
        "swing_tp_pips"         : 2000,
        "long_sl_pips"          : 1500,
        "long_tp_pips"          : 5000,
    },

    # ─── USTECH / NASDAQ (Exness) ──────────────────────────────────────────────
    "USTECHm": {
        "display_name"          : "NASDAQ 100 / USTECH (Exness)",
        "base_symbol"           : "USTECH",
        "broker"                : "Exness",
        "category"              : "index",
        "base_currency"         : "USD",
        "quote_currency"        : "USD",
        "digits"                : 2,
        "pip_size"              : 1.0,
        "pip_digits"            : 2,
        "point_size"            : 0.01,
        "contract_size"         : 1,
        "pip_value_per_lot"     : 1.0,
        "min_lot"               : 0.01,
        "max_lot"               : 5.0,
        "lot_step"              : 0.01,
        "spread_typical_pips"   : 1.5,
        "spread_max_pips"       : 5.0,
        "default_sl_pips"       : 200,
        "default_tp_pips"       : 400,
        "sl_atr_multiplier"     : 1.0,
        "tp_rr_ratio"           : 2.0,
        "trailing_pips"         : 150,
        "trailing_step_pips"    : 15,
        "is_jpy_pair"           : False,
        "is_crypto"             : False,
        "is_synthetic"          : False,
        "is_24h"                : False,
        "trading_hours_utc"     : (13, 22),
        "optimal_sessions"      : ["NEW_YORK", "OVERLAP"],
        "avoid_sessions"        : ["ASIA"],
        "volatility_profile"    : "high",
        "margin_pct"            : 1.0,
        "swap_long"             : -2.0,
        "swap_short"            : -1.0,
        "correlated_with"       : ["US30m"],
        "yfinance_ticker"       : "NQ=F",
        "priority"              : 2,
        "signal_min_confidence" : 0.62,
        "max_positions"         : 3,
        "magic_number"          : 300003,
        "tags"                  : ["index", "nasdaq", "tech", "us_market"],
        "scalp_sl_pips"         : 60,
        "scalp_tp_pips"         : 100,
        "scalp_max_spread"      : 3.0,
        "swing_sl_pips"         : 300,
        "swing_tp_pips"         : 800,
        "long_sl_pips"          : 600,
        "long_tp_pips"          : 2000,
    },

    # ─── US30 / DOW JONES (Exness) ────────────────────────────────────────────
    "US30m": {
        "display_name"          : "Dow Jones Industrial Average (Exness)",
        "base_symbol"           : "US30",
        "broker"                : "Exness",
        "category"              : "index",
        "base_currency"         : "USD",
        "quote_currency"        : "USD",
        "digits"                : 2,
        "pip_size"              : 1.0,
        "pip_digits"            : 2,
        "point_size"            : 0.01,
        "contract_size"         : 1,
        "pip_value_per_lot"     : 1.0,
        "min_lot"               : 0.01,
        "max_lot"               : 5.0,
        "lot_step"              : 0.01,
        "spread_typical_pips"   : 3.0,
        "spread_max_pips"       : 8.0,
        "default_sl_pips"       : 200,
        "default_tp_pips"       : 400,
        "sl_atr_multiplier"     : 1.0,
        "tp_rr_ratio"           : 2.0,
        "trailing_pips"         : 150,
        "trailing_step_pips"    : 15,
        "is_jpy_pair"           : False,
        "is_crypto"             : False,
        "is_synthetic"          : False,
        "is_24h"                : False,
        "trading_hours_utc"     : (13, 22),
        "optimal_sessions"      : ["NEW_YORK", "OVERLAP"],
        "avoid_sessions"        : ["ASIA"],
        "volatility_profile"    : "medium",
        "margin_pct"            : 1.0,
        "swap_long"             : -1.5,
        "swap_short"            : -0.8,
        "correlated_with"       : ["USTECHm"],
        "yfinance_ticker"       : "YM=F",
        "priority"              : 2,
        "signal_min_confidence" : 0.62,
        "max_positions"         : 3,
        "magic_number"          : 300004,
        "tags"                  : ["index", "dow", "us_market"],
        "scalp_sl_pips"         : 60,
        "scalp_tp_pips"         : 100,
        "scalp_max_spread"      : 4.0,
        "swing_sl_pips"         : 300,
        "swing_tp_pips"         : 800,
        "long_sl_pips"          : 600,
        "long_tp_pips"          : 2000,
    },

    # ─── EURUSD (Exness) ──────────────────────────────────────────────────────
    "EURUSDm": {
        "display_name"          : "Euro / US Dollar (Exness)",
        "base_symbol"           : "EURUSD",
        "broker"                : "Exness",
        "category"              : "forex",
        "base_currency"         : "EUR",
        "quote_currency"        : "USD",
        "digits"                : 5,
        "pip_size"              : 0.0001,
        "pip_digits"            : 5,
        "point_size"            : 0.00001,
        "contract_size"         : 100_000,
        "pip_value_per_lot"     : 10.0,
        "min_lot"               : 0.01,
        "max_lot"               : 10.0,
        "lot_step"              : 0.01,
        "spread_typical_pips"   : 0.8,
        "spread_max_pips"       : 3.0,
        "default_sl_pips"       : 150,
        "default_tp_pips"       : 300,
        "sl_atr_multiplier"     : 1.0,
        "tp_rr_ratio"           : 2.0,
        "trailing_pips"         : 100,
        "trailing_step_pips"    : 5,
        "is_jpy_pair"           : False,
        "is_crypto"             : False,
        "is_synthetic"          : False,
        "is_24h"                : True,
        "optimal_sessions"      : ["LONDON", "NEW_YORK", "OVERLAP"],
        "avoid_sessions"        : ["ASIA"],
        "volatility_profile"    : "low",
        "margin_pct"            : 0.2,
        "swap_long"             : -3.5,
        "swap_short"            : 0.5,
        "correlated_with"       : ["GBPUSDm"],
        "yfinance_ticker"       : "EURUSD=X",
        "priority"              : 1,
        "signal_min_confidence" : 0.58,
        "max_positions"         : 3,
        "magic_number"          : 300005,
        "tags"                  : ["forex", "major", "eur_usd"],
        "scalp_sl_pips"         : 15,
        "scalp_tp_pips"         : 25,
        "scalp_max_spread"      : 1.5,
        "swing_sl_pips"         : 200,
        "swing_tp_pips"         : 500,
        "long_sl_pips"          : 400,
        "long_tp_pips"          : 1000,
    },

    # ─── GBPUSD (Exness) ──────────────────────────────────────────────────────
    "GBPUSDm": {
        "display_name"          : "British Pound / US Dollar (Exness)",
        "base_symbol"           : "GBPUSD",
        "broker"                : "Exness",
        "category"              : "forex",
        "base_currency"         : "GBP",
        "quote_currency"        : "USD",
        "digits"                : 5,
        "pip_size"              : 0.0001,
        "pip_digits"            : 5,
        "point_size"            : 0.00001,
        "contract_size"         : 100_000,
        "pip_value_per_lot"     : 10.0,
        "min_lot"               : 0.01,
        "max_lot"               : 10.0,
        "lot_step"              : 0.01,
        "spread_typical_pips"   : 1.0,
        "spread_max_pips"       : 4.0,
        "default_sl_pips"       : 150,
        "default_tp_pips"       : 300,
        "sl_atr_multiplier"     : 1.0,
        "tp_rr_ratio"           : 2.0,
        "trailing_pips"         : 100,
        "trailing_step_pips"    : 5,
        "is_jpy_pair"           : False,
        "is_crypto"             : False,
        "is_synthetic"          : False,
        "is_24h"                : True,
        "optimal_sessions"      : ["LONDON", "NEW_YORK", "OVERLAP"],
        "avoid_sessions"        : [],
        "volatility_profile"    : "medium",
        "margin_pct"            : 0.2,
        "swap_long"             : -3.0,
        "swap_short"            : 1.0,
        "correlated_with"       : ["EURUSDm"],
        "yfinance_ticker"       : "GBPUSD=X",
        "priority"              : 1,
        "signal_min_confidence" : 0.60,
        "max_positions"         : 3,
        "magic_number"          : 300006,
        "tags"                  : ["forex", "major", "cable"],
        "scalp_sl_pips"         : 18,
        "scalp_tp_pips"         : 30,
        "scalp_max_spread"      : 2.0,
        "swing_sl_pips"         : 220,
        "swing_tp_pips"         : 550,
        "long_sl_pips"          : 450,
        "long_tp_pips"          : 1200,
    },

    # ─── USDJPY (Exness) ──────────────────────────────────────────────────────
    "USDJPYm": {
        "display_name"          : "US Dollar / Japanese Yen (Exness)",
        "base_symbol"           : "USDJPY",
        "broker"                : "Exness",
        "category"              : "forex",
        "base_currency"         : "USD",
        "quote_currency"        : "JPY",
        "digits"                : 3,
        "pip_size"              : 0.01,
        "pip_digits"            : 3,
        "point_size"            : 0.001,
        "contract_size"         : 100_000,
        "pip_value_per_lot"     : 9.09,     # approximate (varies with USDJPY rate)
        "min_lot"               : 0.01,
        "max_lot"               : 10.0,
        "lot_step"              : 0.01,
        "spread_typical_pips"   : 0.9,
        "spread_max_pips"       : 3.0,
        "default_sl_pips"       : 150,
        "default_tp_pips"       : 300,
        "sl_atr_multiplier"     : 1.0,
        "tp_rr_ratio"           : 2.0,
        "trailing_pips"         : 100,
        "trailing_step_pips"    : 5,
        "is_jpy_pair"           : True,
        "is_crypto"             : False,
        "is_synthetic"          : False,
        "is_24h"                : True,
        "optimal_sessions"      : ["ASIA", "LONDON", "NEW_YORK"],
        "avoid_sessions"        : [],
        "volatility_profile"    : "low",
        "margin_pct"            : 0.2,
        "swap_long"             : 3.5,
        "swap_short"            : -5.5,
        "correlated_with"       : [],
        "yfinance_ticker"       : "JPY=X",
        "priority"              : 1,
        "signal_min_confidence" : 0.58,
        "max_positions"         : 3,
        "magic_number"          : 300007,
        "tags"                  : ["forex", "major", "jpy", "safe_haven"],
        "scalp_sl_pips"         : 15,
        "scalp_tp_pips"         : 25,
        "scalp_max_spread"      : 1.5,
        "swing_sl_pips"         : 200,
        "swing_tp_pips"         : 500,
        "long_sl_pips"          : 400,
        "long_tp_pips"          : 1000,
    },
}

# ══════════════════════════════════════════════════════════════════════════════
#  SEHEMU 6: SYMBOLS REGISTRY — DERIV BROKER
# ══════════════════════════════════════════════════════════════════════════════

DERIV_SYMBOLS: Dict[str, Dict[str, Any]] = {

    # ─── GOLD (Deriv) ─────────────────────────────────────────────────────────
    "XAUUSD": {
        "display_name"          : "Gold / US Dollar (Deriv)",
        "base_symbol"           : "XAUUSD",
        "broker"                : "Deriv",
        "category"              : "commodity",
        "base_currency"         : "XAU",
        "quote_currency"        : "USD",
        "digits"                : 2,
        "pip_size"              : 0.1,
        "pip_digits"            : 2,
        "point_size"            : 0.01,
        "contract_size"         : 100,
        "pip_value_per_lot"     : 10.0,
        "min_lot"               : 0.01,
        "max_lot"               : 5.0,
        "lot_step"              : 0.01,
        "spread_typical_pips"   : 2.0,
        "spread_max_pips"       : 5.0,
        "default_sl_pips"       : 150,
        "default_tp_pips"       : 300,
        "sl_atr_multiplier"     : 1.2,
        "tp_rr_ratio"           : 2.0,
        "trailing_pips"         : 100,
        "trailing_step_pips"    : 10,
        "is_jpy_pair"           : False,
        "is_crypto"             : False,
        "is_synthetic"          : False,
        "is_24h"                : True,
        "optimal_sessions"      : ["LONDON", "NEW_YORK", "OVERLAP"],
        "avoid_sessions"        : ["ASIA"],
        "volatility_profile"    : "medium",
        "margin_pct"            : 0.5,
        "swap_long"             : -5.8,
        "swap_short"            : 1.0,
        "correlated_with"       : ["GBPUSD", "EURUSD"],
        "yfinance_ticker"       : "GC=F",
        "priority"              : 1,
        "signal_min_confidence" : 0.62,
        "max_positions"         : 3,
        "magic_number"          : 400001,
        "tags"                  : ["safe_haven", "commodity", "gold"],
        "scalp_sl_pips"         : 30,
        "scalp_tp_pips"         : 55,
        "scalp_max_spread"      : 3.0,
        "swing_sl_pips"         : 250,
        "swing_tp_pips"         : 600,
        "long_sl_pips"          : 500,
        "long_tp_pips"          : 1500,
    },

    # ─── BITCOIN (Deriv) ──────────────────────────────────────────────────────
    "BTCUSD": {
        "display_name"          : "Bitcoin / US Dollar (Deriv)",
        "base_symbol"           : "BTCUSD",
        "broker"                : "Deriv",
        "category"              : "crypto",
        "base_currency"         : "BTC",
        "quote_currency"        : "USD",
        "digits"                : 2,
        "pip_size"              : 1.0,
        "pip_digits"            : 2,
        "point_size"            : 0.01,
        "contract_size"         : 1,
        "pip_value_per_lot"     : 1.0,
        "min_lot"               : 0.001,
        "max_lot"               : 1.0,
        "lot_step"              : 0.001,
        "spread_typical_pips"   : 30.0,
        "spread_max_pips"       : 100.0,
        "default_sl_pips"       : 500,
        "default_tp_pips"       : 1000,
        "sl_atr_multiplier"     : 1.5,
        "tp_rr_ratio"           : 2.0,
        "trailing_pips"         : 300,
        "trailing_step_pips"    : 30,
        "is_jpy_pair"           : False,
        "is_crypto"             : True,
        "is_synthetic"          : False,
        "is_24h"                : True,
        "optimal_sessions"      : ["ALL"],
        "avoid_sessions"        : [],
        "volatility_profile"    : "extreme",
        "margin_pct"            : 10.0,
        "swap_long"             : 0.0,
        "swap_short"            : 0.0,
        "correlated_with"       : [],
        "yfinance_ticker"       : "BTC-USD",
        "coingecko_id"          : "bitcoin",
        "priority"              : 2,
        "signal_min_confidence" : 0.68,
        "max_positions"         : 3,
        "magic_number"          : 400002,
        "tags"                  : ["crypto", "bitcoin", "volatile"],
        "scalp_sl_pips"         : 150,
        "scalp_tp_pips"         : 280,
        "scalp_max_spread"      : 50.0,
        "swing_sl_pips"         : 800,
        "swing_tp_pips"         : 2000,
        "long_sl_pips"          : 1500,
        "long_tp_pips"          : 5000,
    },

    # ─── USTECH / NASDAQ (Deriv) ──────────────────────────────────────────────
    "USTECH": {
        "display_name"          : "NASDAQ 100 (Deriv)",
        "base_symbol"           : "USTECH",
        "broker"                : "Deriv",
        "category"              : "index",
        "base_currency"         : "USD",
        "quote_currency"        : "USD",
        "digits"                : 2,
        "pip_size"              : 1.0,
        "pip_digits"            : 2,
        "point_size"            : 0.01,
        "contract_size"         : 1,
        "pip_value_per_lot"     : 1.0,
        "min_lot"               : 0.01,
        "max_lot"               : 5.0,
        "lot_step"              : 0.01,
        "spread_typical_pips"   : 2.0,
        "spread_max_pips"       : 6.0,
        "default_sl_pips"       : 200,
        "default_tp_pips"       : 400,
        "sl_atr_multiplier"     : 1.0,
        "tp_rr_ratio"           : 2.0,
        "trailing_pips"         : 150,
        "trailing_step_pips"    : 15,
        "is_jpy_pair"           : False,
        "is_crypto"             : False,
        "is_synthetic"          : False,
        "is_24h"                : False,
        "trading_hours_utc"     : (13, 22),
        "optimal_sessions"      : ["NEW_YORK", "OVERLAP"],
        "avoid_sessions"        : ["ASIA"],
        "volatility_profile"    : "high",
        "margin_pct"            : 1.0,
        "swap_long"             : -2.0,
        "swap_short"            : -1.0,
        "correlated_with"       : ["US30"],
        "yfinance_ticker"       : "NQ=F",
        "priority"              : 2,
        "signal_min_confidence" : 0.62,
        "max_positions"         : 3,
        "magic_number"          : 400003,
        "tags"                  : ["index", "nasdaq", "tech", "us_market"],
        "scalp_sl_pips"         : 60,
        "scalp_tp_pips"         : 110,
        "scalp_max_spread"      : 3.5,
        "swing_sl_pips"         : 300,
        "swing_tp_pips"         : 800,
        "long_sl_pips"          : 600,
        "long_tp_pips"          : 2000,
    },

    # ─── US30 / DOW JONES (Deriv) ─────────────────────────────────────────────
    "US30": {
        "display_name"          : "Dow Jones Industrial Average (Deriv)",
        "base_symbol"           : "US30",
        "broker"                : "Deriv",
        "category"              : "index",
        "base_currency"         : "USD",
        "quote_currency"        : "USD",
        "digits"                : 2,
        "pip_size"              : 1.0,
        "pip_digits"            : 2,
        "point_size"            : 0.01,
        "contract_size"         : 1,
        "pip_value_per_lot"     : 1.0,
        "min_lot"               : 0.01,
        "max_lot"               : 5.0,
        "lot_step"              : 0.01,
        "spread_typical_pips"   : 4.0,
        "spread_max_pips"       : 10.0,
        "default_sl_pips"       : 200,
        "default_tp_pips"       : 400,
        "sl_atr_multiplier"     : 1.0,
        "tp_rr_ratio"           : 2.0,
        "trailing_pips"         : 150,
        "trailing_step_pips"    : 15,
        "is_jpy_pair"           : False,
        "is_crypto"             : False,
        "is_synthetic"          : False,
        "is_24h"                : False,
        "trading_hours_utc"     : (13, 22),
        "optimal_sessions"      : ["NEW_YORK", "OVERLAP"],
        "avoid_sessions"        : ["ASIA"],
        "volatility_profile"    : "medium",
        "margin_pct"            : 1.0,
        "swap_long"             : -1.5,
        "swap_short"            : -0.8,
        "correlated_with"       : ["USTECH"],
        "yfinance_ticker"       : "YM=F",
        "priority"              : 2,
        "signal_min_confidence" : 0.62,
        "max_positions"         : 3,
        "magic_number"          : 400004,
        "tags"                  : ["index", "dow", "us_market"],
        "scalp_sl_pips"         : 60,
        "scalp_tp_pips"         : 110,
        "scalp_max_spread"      : 5.0,
        "swing_sl_pips"         : 300,
        "swing_tp_pips"         : 800,
        "long_sl_pips"          : 600,
        "long_tp_pips"          : 2000,
    },

    # ─── EURUSD (Deriv) ───────────────────────────────────────────────────────
    "EURUSD": {
        "display_name"          : "Euro / US Dollar (Deriv)",
        "base_symbol"           : "EURUSD",
        "broker"                : "Deriv",
        "category"              : "forex",
        "base_currency"         : "EUR",
        "quote_currency"        : "USD",
        "digits"                : 5,
        "pip_size"              : 0.0001,
        "pip_digits"            : 5,
        "point_size"            : 0.00001,
        "contract_size"         : 100_000,
        "pip_value_per_lot"     : 10.0,
        "min_lot"               : 0.01,
        "max_lot"               : 10.0,
        "lot_step"              : 0.01,
        "spread_typical_pips"   : 1.0,
        "spread_max_pips"       : 4.0,
        "default_sl_pips"       : 150,
        "default_tp_pips"       : 300,
        "sl_atr_multiplier"     : 1.0,
        "tp_rr_ratio"           : 2.0,
        "trailing_pips"         : 100,
        "trailing_step_pips"    : 5,
        "is_jpy_pair"           : False,
        "is_crypto"             : False,
        "is_synthetic"          : False,
        "is_24h"                : True,
        "optimal_sessions"      : ["LONDON", "NEW_YORK", "OVERLAP"],
        "avoid_sessions"        : ["ASIA"],
        "volatility_profile"    : "low",
        "margin_pct"            : 0.2,
        "swap_long"             : -3.5,
        "swap_short"            : 0.5,
        "correlated_with"       : ["GBPUSD"],
        "yfinance_ticker"       : "EURUSD=X",
        "priority"              : 1,
        "signal_min_confidence" : 0.58,
        "max_positions"         : 3,
        "magic_number"          : 400005,
        "tags"                  : ["forex", "major", "eur_usd"],
        "scalp_sl_pips"         : 15,
        "scalp_tp_pips"         : 28,
        "scalp_max_spread"      : 2.0,
        "swing_sl_pips"         : 200,
        "swing_tp_pips"         : 500,
        "long_sl_pips"          : 400,
        "long_tp_pips"          : 1000,
    },

    # ─── GBPUSD (Deriv) ───────────────────────────────────────────────────────
    "GBPUSD": {
        "display_name"          : "British Pound / US Dollar (Deriv)",
        "base_symbol"           : "GBPUSD",
        "broker"                : "Deriv",
        "category"              : "forex",
        "base_currency"         : "GBP",
        "quote_currency"        : "USD",
        "digits"                : 5,
        "pip_size"              : 0.0001,
        "pip_digits"            : 5,
        "point_size"            : 0.00001,
        "contract_size"         : 100_000,
        "pip_value_per_lot"     : 10.0,
        "min_lot"               : 0.01,
        "max_lot"               : 10.0,
        "lot_step"              : 0.01,
        "spread_typical_pips"   : 1.2,
        "spread_max_pips"       : 5.0,
        "default_sl_pips"       : 150,
        "default_tp_pips"       : 300,
        "sl_atr_multiplier"     : 1.0,
        "tp_rr_ratio"           : 2.0,
        "trailing_pips"         : 100,
        "trailing_step_pips"    : 5,
        "is_jpy_pair"           : False,
        "is_crypto"             : False,
        "is_synthetic"          : False,
        "is_24h"                : True,
        "optimal_sessions"      : ["LONDON", "NEW_YORK", "OVERLAP"],
        "avoid_sessions"        : [],
        "volatility_profile"    : "medium",
        "margin_pct"            : 0.2,
        "swap_long"             : -3.0,
        "swap_short"            : 1.0,
        "correlated_with"       : ["EURUSD"],
        "yfinance_ticker"       : "GBPUSD=X",
        "priority"              : 1,
        "signal_min_confidence" : 0.60,
        "max_positions"         : 3,
        "magic_number"          : 400006,
        "tags"                  : ["forex", "major", "cable"],
        "scalp_sl_pips"         : 18,
        "scalp_tp_pips"         : 32,
        "scalp_max_spread"      : 2.5,
        "swing_sl_pips"         : 220,
        "swing_tp_pips"         : 550,
        "long_sl_pips"          : 450,
        "long_tp_pips"          : 1200,
    },

    # ─── USDJPY (Deriv) ───────────────────────────────────────────────────────
    "USDJPY": {
        "display_name"          : "US Dollar / Japanese Yen (Deriv)",
        "base_symbol"           : "USDJPY",
        "broker"                : "Deriv",
        "category"              : "forex",
        "base_currency"         : "USD",
        "quote_currency"        : "JPY",
        "digits"                : 3,
        "pip_size"              : 0.01,
        "pip_digits"            : 3,
        "point_size"            : 0.001,
        "contract_size"         : 100_000,
        "pip_value_per_lot"     : 9.09,
        "min_lot"               : 0.01,
        "max_lot"               : 10.0,
        "lot_step"              : 0.01,
        "spread_typical_pips"   : 1.0,
        "spread_max_pips"       : 3.5,
        "default_sl_pips"       : 150,
        "default_tp_pips"       : 300,
        "sl_atr_multiplier"     : 1.0,
        "tp_rr_ratio"           : 2.0,
        "trailing_pips"         : 100,
        "trailing_step_pips"    : 5,
        "is_jpy_pair"           : True,
        "is_crypto"             : False,
        "is_synthetic"          : False,
        "is_24h"                : True,
        "optimal_sessions"      : ["ASIA", "LONDON", "NEW_YORK"],
        "avoid_sessions"        : [],
        "volatility_profile"    : "low",
        "margin_pct"            : 0.2,
        "swap_long"             : 3.5,
        "swap_short"            : -5.5,
        "correlated_with"       : [],
        "yfinance_ticker"       : "JPY=X",
        "priority"              : 1,
        "signal_min_confidence" : 0.58,
        "max_positions"         : 3,
        "magic_number"          : 400007,
        "tags"                  : ["forex", "major", "jpy"],
        "scalp_sl_pips"         : 15,
        "scalp_tp_pips"         : 28,
        "scalp_max_spread"      : 1.8,
        "swing_sl_pips"         : 200,
        "swing_tp_pips"         : 500,
        "long_sl_pips"          : 400,
        "long_tp_pips"          : 1000,
    },

    # ─── VOLATILITY 75 INDEX (Deriv Synthetic) ────────────────────────────────
    "Volatility 75 Index": {
        "display_name"          : "Volatility 75 Index (Deriv Synthetic)",
        "base_symbol"           : "Volatility 75 Index",
        "broker"                : "Deriv",
        "category"              : "synthetic",
        "base_currency"         : "USD",
        "quote_currency"        : "USD",
        "digits"                : 4,
        "pip_size"              : 0.01,
        "pip_digits"            : 3,
        "point_size"            : 0.001,
        "contract_size"         : 1,
        "pip_value_per_lot"     : 0.001,
        "min_lot"               : 0.001,   # ← MUHIMU: min lot ya V75
        "max_lot"               : 2.0,
        "lot_step"              : 0.001,
        "spread_typical_pips"   : 0.0,     # No spread (synthetic)
        "spread_max_pips"       : 0.0,
        "default_sl_pips"       : 300,
        "default_tp_pips"       : 600,
        "sl_atr_multiplier"     : 1.5,
        "tp_rr_ratio"           : 2.0,
        "trailing_pips"         : 200,
        "trailing_step_pips"    : 20,
        "is_jpy_pair"           : False,
        "is_crypto"             : False,
        "is_synthetic"          : True,
        "is_24h"                : True,
        "optimal_sessions"      : ["ALL"],
        "avoid_sessions"        : [],
        "volatility_profile"    : "extreme",
        "margin_pct"            : 5.0,
        "swap_long"             : 0.0,
        "swap_short"            : 0.0,
        "correlated_with"       : ["Volatility 90 Index"],
        "deriv_symbol"          : "R_75",
        "priority"              : 3,
        "signal_min_confidence" : 0.72,
        "max_positions"         : 3,
        "magic_number"          : 400008,
        "tags"                  : ["synthetic", "v75", "deriv", "volatile"],
        "scalp_sl_pips"         : 100,
        "scalp_tp_pips"         : 180,
        "scalp_max_spread"      : 1.0,
        "swing_sl_pips"         : 500,
        "swing_tp_pips"         : 1200,
        "long_sl_pips"          : 1000,
        "long_tp_pips"          : 3000,
    },

    # ─── VOLATILITY 90 INDEX (Deriv Synthetic) ────────────────────────────────
    "Volatility 90 Index": {
        "display_name"          : "Volatility 90 Index (Deriv Synthetic)",
        "base_symbol"           : "Volatility 90 Index",
        "broker"                : "Deriv",
        "category"              : "synthetic",
        "base_currency"         : "USD",
        "quote_currency"        : "USD",
        "digits"                : 4,
        "pip_size"              : 0.01,
        "pip_digits"            : 3,
        "point_size"            : 0.001,
        "contract_size"         : 1,
        "pip_value_per_lot"     : 0.001,
        "min_lot"               : 0.001,
        "max_lot"               : 1.0,
        "lot_step"              : 0.001,
        "spread_typical_pips"   : 0.0,
        "spread_max_pips"       : 0.0,
        "default_sl_pips"       : 400,
        "default_tp_pips"       : 800,
        "sl_atr_multiplier"     : 1.8,
        "tp_rr_ratio"           : 2.0,
        "trailing_pips"         : 250,
        "trailing_step_pips"    : 25,
        "is_jpy_pair"           : False,
        "is_crypto"             : False,
        "is_synthetic"          : True,
        "is_24h"                : True,
        "optimal_sessions"      : ["ALL"],
        "avoid_sessions"        : [],
        "volatility_profile"    : "extreme",
        "margin_pct"            : 8.0,
        "swap_long"             : 0.0,
        "swap_short"            : 0.0,
        "correlated_with"       : ["Volatility 75 Index"],
        "deriv_symbol"          : "R_90",
        "priority"              : 3,
        "signal_min_confidence" : 0.75,    # V90 ni hatari zaidi — confidence ya juu zaidi
        "max_positions"         : 2,        # Max 2 tu kwa V90 (risk ya juu)
        "magic_number"          : 400009,
        "tags"                  : ["synthetic", "v90", "deriv", "very_volatile"],
        "scalp_sl_pips"         : 130,
        "scalp_tp_pips"         : 230,
        "scalp_max_spread"      : 1.0,
        "swing_sl_pips"         : 600,
        "swing_tp_pips"         : 1500,
        "long_sl_pips"          : 1200,
        "long_tp_pips"          : 4000,
    },

    # ─── OIL_WTI / US OIL (Deriv) ────────────────────────────────────────────
    "OIL_WTI": {
        "display_name"          : "US Oil / West Texas Intermediate (Deriv)",
        "base_symbol"           : "OIL_WTI",
        "broker"                : "Deriv",
        "category"              : "commodity",
        "base_currency"         : "OIL",
        "quote_currency"        : "USD",
        "digits"                : 3,
        "pip_size"              : 0.01,
        "pip_digits"            : 3,
        "point_size"            : 0.001,
        "contract_size"         : 100,
        "pip_value_per_lot"     : 1.0,
        "min_lot"               : 0.01,
        "max_lot"               : 5.0,
        "lot_step"              : 0.01,
        "spread_typical_pips"   : 3.0,
        "spread_max_pips"       : 10.0,
        "default_sl_pips"       : 200,
        "default_tp_pips"       : 400,
        "sl_atr_multiplier"     : 1.3,
        "tp_rr_ratio"           : 2.0,
        "trailing_pips"         : 150,
        "trailing_step_pips"    : 15,
        "is_jpy_pair"           : False,
        "is_crypto"             : False,
        "is_synthetic"          : False,
        "is_24h"                : True,
        "optimal_sessions"      : ["LONDON", "NEW_YORK", "OVERLAP"],
        "avoid_sessions"        : ["ASIA"],
        "volatility_profile"    : "high",
        "margin_pct"            : 2.0,
        "swap_long"             : -8.0,
        "swap_short"            : 2.0,
        "correlated_with"       : [],
        "yfinance_ticker"       : "CL=F",
        "priority"              : 2,
        "signal_min_confidence" : 0.65,
        "max_positions"         : 3,
        "magic_number"          : 400010,
        "tags"                  : ["commodity", "oil", "energy", "wti"],
        "scalp_sl_pips"         : 60,
        "scalp_tp_pips"         : 110,
        "scalp_max_spread"      : 5.0,
        "swing_sl_pips"         : 300,
        "swing_tp_pips"         : 750,
        "long_sl_pips"          : 600,
        "long_tp_pips"          : 2000,
    },
}

# ══════════════════════════════════════════════════════════════════════════════
#  SEHEMU 7: DAFTAR LA SYMBOLS — MERGED ZOTE
# ══════════════════════════════════════════════════════════════════════════════

# Symbols zote — exness + deriv
ACTIVE_SYMBOLS: Dict[str, Dict[str, Any]] = {
    **EXNESS_SYMBOLS,
    **DERIV_SYMBOLS,
}

# Daftar kwa broker
ALL_EXNESS_SYMBOLS : List[str] = list(EXNESS_SYMBOLS.keys())
ALL_DERIV_SYMBOLS  : List[str] = list(DERIV_SYMBOLS.keys())
ALL_SYMBOLS        : List[str] = list(ACTIVE_SYMBOLS.keys())

# Daftar kwa category (zote brokers pamoja)
FOREX_SYMBOLS     : List[str] = [s for s,v in ACTIVE_SYMBOLS.items() if v["category"] == "forex"]
CRYPTO_SYMBOLS    : List[str] = [s for s,v in ACTIVE_SYMBOLS.items() if v["category"] == "crypto"]
INDEX_SYMBOLS     : List[str] = [s for s,v in ACTIVE_SYMBOLS.items() if v["category"] == "index"]
COMMODITY_SYMBOLS : List[str] = [s for s,v in ACTIVE_SYMBOLS.items() if v["category"] == "commodity"]
SYNTHETIC_SYMBOLS : List[str] = [s for s,v in ACTIVE_SYMBOLS.items() if v["category"] == "synthetic"]

# ══════════════════════════════════════════════════════════════════════════════
#  SEHEMU 8: POSITIONS CONFIG
# ══════════════════════════════════════════════════════════════════════════════

POSITION_CONFIG: Dict[str, Any] = {
    "MAX_POSITIONS_PER_SYMBOL"      : 3,
    "MAX_TOTAL_POSITIONS"           : 51,   # 17 symbols × 3 = 51 max theoretical
    "MAX_POSITIONS_PER_ACCOUNT"     : {
        "Exness_Account_1"  : 21,   # 7 symbols × 3
        "Deriv_Account_1"   : 30,   # 10 symbols × 3
    },
    "MAX_POSITIONS_PER_CATEGORY"    : {
        "forex"     : 12,
        "commodity" : 6,
        "crypto"    : 6,
        "index"     : 12,
        "synthetic" : 6,
    },
    "MAX_POSITIONS_PER_SESSION"     : 20,
    "ALLOW_SAME_DIRECTION_MULTI"    : True,
    "SAME_DIRECTION_MAX"            : 3,
    "OPPOSITE_DIRECTION_ALLOWED"    : False,
    "MIN_BARS_BETWEEN_ENTRIES"      : 3,
    "ENTRY_STAGGER_SECONDS"         : 30,
    "MAX_ENTRY_SLIPPAGE_PIPS"       : 2.0,
    "MAX_CORRELATED_POSITIONS"      : 4,    # Usifungue pairs zinazohusiana zaidi ya 4
    "CORRELATION_THRESHOLD"         : 0.80,
}

# ══════════════════════════════════════════════════════════════════════════════
#  SEHEMU 9: TRADING MODE PARAMETERS
# ══════════════════════════════════════════════════════════════════════════════
#
#  AI inachagua mode inayofaa kulingana na:
#    1. Volatility ya soko sasa hivi
#    2. Session ya sasa (London/NY/Asia)
#    3. ADX (nguvu ya trend)
#    4. ATR relative to average ATR
#    5. Time of day
#
# ──────────────────────────────────────────────────────────────────────────────

TRADING_MODE_CONFIG: Dict[str, Any] = {

    # ─── AUTO MODE — AI inachagua ────────────────────────────────────────────
    "AUTO_SELECT_MODE"  : True,      # True = AI inachagua mode yenyewe

    # ─── SCALPING ──────────────────────────────────────────────────────────────
    TradingMode.SCALPING.value: {
        "enabled"               : True,
        "description"           : "Biashara za haraka sana — M1/M5",
        "timeframes"            : ["M1", "M5"],
        "confirmation_tf"       : "M15",
        "min_adx"               : 25,
        "max_adx"               : 80,
        "min_atr_percentile"    : 40,       # ATR ya wastani au zaidi
        "max_spread_pips"       : 3.0,      # Usifanye scalp kama spread kubwa
        "min_signal_confidence" : 0.62,
        "max_hold_time_min"     : 60,       # Funga ndani ya saa 1
        "sessions_allowed"      : ["LONDON", "NEW_YORK", "OVERLAP"],
        "kill_zones_preferred"  : ["LONDON_KZ", "NY_AM_KZ"],
        "lot_multiplier"        : 0.8,      # Punguza lots kidogo kwa scalping
        "use_order_types"       : [OrderType.MARKET.value, OrderType.BUY_LIMIT.value,
                                   OrderType.SELL_LIMIT.value],
        "comments"              : "⚡ SCALPING — ishara za haraka, faida ndogo lakini nyingi",
    },

    # ─── INTRADAY ─────────────────────────────────────────────────────────────
    TradingMode.INTRADAY.value: {
        "enabled"               : True,
        "description"           : "Biashara ndani ya siku moja — M15/H1",
        "timeframes"            : ["M15", "H1"],
        "confirmation_tf"       : "H4",
        "min_adx"               : 20,
        "max_adx"               : 70,
        "min_atr_percentile"    : 30,
        "max_spread_pips"       : 4.0,
        "min_signal_confidence" : 0.60,
        "max_hold_time_hours"   : 24,
        "sessions_allowed"      : ["LONDON", "NEW_YORK", "OVERLAP", "ASIA"],
        "kill_zones_preferred"  : ["LONDON_KZ", "NY_AM_KZ", "NY_PM_KZ"],
        "lot_multiplier"        : 1.0,
        "use_order_types"       : [OrderType.MARKET.value, OrderType.BUY_LIMIT.value,
                                   OrderType.SELL_LIMIT.value, OrderType.BUY_STOP.value,
                                   OrderType.SELL_STOP.value],
        "comments"              : "📊 INTRADAY — faida nzuri ndani ya siku",
    },

    # ─── SWING ────────────────────────────────────────────────────────────────
    TradingMode.SWING.value: {
        "enabled"               : True,
        "description"           : "Biashara za siku 2–5 — H4/D1",
        "timeframes"            : ["H4", "D1"],
        "confirmation_tf"       : "W1",
        "min_adx"               : 18,
        "max_adx"               : 60,
        "min_atr_percentile"    : 20,
        "max_spread_pips"       : 6.0,
        "min_signal_confidence" : 0.65,
        "max_hold_time_days"    : 5,
        "sessions_allowed"      : ["ALL"],
        "kill_zones_preferred"  : [],       # Session haiathiri swing
        "lot_multiplier"        : 1.1,      # Ongeza lots kidogo kwa swing
        "use_order_types"       : [OrderType.MARKET.value, OrderType.BUY_LIMIT.value,
                                   OrderType.SELL_LIMIT.value, OrderType.BUY_STOP.value,
                                   OrderType.SELL_STOP.value],
        "comments"              : "🌊 SWING — faida nzuri zaidi kwa mtaji wetu",
    },

    # ─── LONG POSITION ────────────────────────────────────────────────────────
    TradingMode.LONG.value: {
        "enabled"               : True,
        "description"           : "Biashara za wiki au miezi — D1/W1",
        "timeframes"            : ["D1", "W1"],
        "confirmation_tf"       : "MN",
        "min_adx"               : 15,
        "max_adx"               : 50,
        "min_atr_percentile"    : 10,
        "max_spread_pips"       : 10.0,
        "min_signal_confidence" : 0.70,
        "max_hold_time_weeks"   : 8,
        "sessions_allowed"      : ["ALL"],
        "kill_zones_preferred"  : [],
        "lot_multiplier"        : 1.3,      # Long term = lots kubwa zaidi
        "use_order_types"       : [OrderType.MARKET.value, OrderType.BUY_LIMIT.value,
                                   OrderType.SELL_LIMIT.value],
        "comments"              : "🚀 LONG POSITION — kukusanya faida kubwa kwa muda mrefu",
    },

    # ─── AUTO MODE SELECTION RULES ────────────────────────────────────────────
    "AUTO_MODE_RULES": {
        # Kama ADX ≥ 30 na ATR percentile ≥ 60 na OVERLAP session → SCALPING
        "scalping_conditions": {
            "min_adx"           : 28,
            "min_atr_pct"       : 55,
            "preferred_sessions": ["OVERLAP", "LONDON_KZ", "NY_AM_KZ"],
            "max_spread_pips"   : 2.5,
        },
        # Kama ADX ≥ 20 na session ya London/NY → INTRADAY
        "intraday_conditions": {
            "min_adx"           : 20,
            "preferred_sessions": ["LONDON", "NEW_YORK", "OVERLAP"],
            "max_spread_pips"   : 4.0,
        },
        # Kama trend ya H4/D1 iko wazi na ADX ≥ 18 → SWING
        "swing_conditions": {
            "min_adx"           : 18,
            "min_trend_strength": 0.60,
            "h4_d1_alignment"   : True,     # H4 na D1 lazima ziwe aligned
        },
        # Soko limetulia, thamani za chini, trend ya D1/W1 iko → LONG
        "long_conditions": {
            "min_adx"           : 15,
            "market_calm"       : True,     # Vol ya chini
            "d1_w1_alignment"   : True,
        },
        # Kama hakuna kinachofaa → INTRADAY kwa default
        "default_mode"          : TradingMode.INTRADAY.value,
    },
}

# ══════════════════════════════════════════════════════════════════════════════
#  SEHEMU 10: LOT SIZING ENGINE — AI DYNAMIC + PRICE-TO-PIP
# ══════════════════════════════════════════════════════════════════════════════

LOT_CONFIG: Dict[str, Any] = {
    "SIZING_METHOD"         : RiskModel.DYNAMIC_AI.value,
    "BASE_RISK_PCT"         : 0.010,    # 1.0% ya balance kwa kila trade
    "MAX_RISK_PCT_PER_TRADE": 0.020,    # Kamwe usizidi 2.0% kwa trade moja
    "MAX_RISK_PCT_ALL_OPEN" : 0.060,    # Jumla ya juu ya risk: 6.0%
    "MIN_RISK_PCT"          : 0.005,    # Minimum: 0.5%

    # ─── Mipaka ya Lots (Global) ──────────────────────────────────────────────
    "GLOBAL_MIN_LOT"        : 0.001,    # Lot ndogo kabisa (V75/V90)
    "GLOBAL_MAX_LOT"        : 5.0,      # Lot kubwa kabisa
    "LOT_DECIMAL_PLACES"    : 3,

    # ─── AI Dynamic Scaling Factors ───────────────────────────────────────────
    "AI_SCALING_FACTORS": {

        # Balance tiers → risk percentage
        "balance_tiers": [
            {"min": 0,        "max": 50,      "base_lot": 0.001, "risk_pct": 0.008},
            {"min": 50,       "max": 100,     "base_lot": 0.001, "risk_pct": 0.010},
            {"min": 100,      "max": 250,     "base_lot": 0.01,  "risk_pct": 0.010},
            {"min": 250,      "max": 500,     "base_lot": 0.02,  "risk_pct": 0.010},
            {"min": 500,      "max": 1_000,   "base_lot": 0.03,  "risk_pct": 0.010},
            {"min": 1_000,    "max": 2_500,   "base_lot": 0.05,  "risk_pct": 0.010},
            {"min": 2_500,    "max": 5_000,   "base_lot": 0.10,  "risk_pct": 0.010},
            {"min": 5_000,    "max": 10_000,  "base_lot": 0.25,  "risk_pct": 0.010},
            {"min": 10_000,   "max": 25_000,  "base_lot": 0.50,  "risk_pct": 0.010},
            {"min": 25_000,   "max": 1e9,     "base_lot": 1.00,  "risk_pct": 0.010},
        ],

        # Signal confidence → lot multiplier
        "confidence_multipliers": {
            "very_strong": 1.30,    # ≥ 0.85
            "strong"     : 1.15,    # 0.75–0.85
            "moderate"   : 1.00,    # 0.60–0.75
            "weak"       : 0.70,    # 0.45–0.60
            "too_weak"   : 0.00,    # < 0.45 → reject trade
        },

        # Volatility regime → lot multiplier
        "volatility_multipliers": {
            VolatilityRegime.EXTREMELY_LOW.value : 1.20,
            VolatilityRegime.LOW.value           : 1.10,
            VolatilityRegime.NORMAL.value        : 1.00,
            VolatilityRegime.ELEVATED.value      : 0.85,
            VolatilityRegime.HIGH.value          : 0.70,
            VolatilityRegime.EXTREME.value       : 0.50,
        },

        # Session → lot multiplier
        "session_multipliers": {
            TradingSession.OVERLAP.value   : 1.10,
            TradingSession.LONDON.value    : 1.00,
            TradingSession.NEW_YORK.value  : 1.00,
            TradingSession.ASIA.value      : 0.80,
            TradingSession.OFF_PEAK.value  : 0.60,
            TradingSession.ALL.value       : 1.00,
        },

        # Trading mode → lot multiplier
        "mode_multipliers": {
            TradingMode.SCALPING.value  : 0.80,
            TradingMode.INTRADAY.value  : 1.00,
            TradingMode.SWING.value     : 1.10,
            TradingMode.LONG.value      : 1.30,
            TradingMode.AUTO.value      : 1.00,
        },

        # Consecutive losses → lot reduction
        "streak_multipliers": {
            "loss_streak_0"  : 1.00,
            "loss_streak_1"  : 0.90,
            "loss_streak_2"  : 0.80,
            "loss_streak_3"  : 0.65,
            "loss_streak_4+" : 0.50,
            "win_streak_3"   : 1.05,
            "win_streak_5+"  : 1.10,
        },

        # Drawdown reduction
        "drawdown_reduction": {
            "dd_5pct"   : 0.80,
            "dd_10pct"  : 0.60,
            "dd_15pct"  : 0.40,
            "dd_20pct"  : 0.20,
            "dd_25pct"  : 0.00,    # 25% DD → stop completely
        },

        # Profit reinvestment (compound profits)
        "reinvest_profit_pct": 0.50,    # Reinvest 50% ya profit iliyoongezeka
    },

    # ─── Symbol-Specific Lot Overrides ───────────────────────────────────────
    "SYMBOL_LOT_OVERRIDES": {
        "Volatility 75 Index": {
            "min_lot"         : 0.001,
            "lot_step"        : 0.001,
            "max_lot"         : 2.0,
            "risk_multiplier" : 0.40,
        },
        "Volatility 90 Index": {
            "min_lot"         : 0.001,
            "lot_step"        : 0.001,
            "max_lot"         : 1.0,
            "risk_multiplier" : 0.30,   # V90 ni hatari zaidi — punguza zaidi
        },
        "BTCUSDm": {
            "min_lot"         : 0.001,
            "lot_step"        : 0.001,
            "max_lot"         : 0.5,
            "risk_multiplier" : 0.50,
        },
        "BTCUSD": {
            "min_lot"         : 0.001,
            "lot_step"        : 0.001,
            "max_lot"         : 0.5,
            "risk_multiplier" : 0.50,
        },
    },

    # ─── Margin Protection ────────────────────────────────────────────────────
    "NEVER_EXCEED_MARGIN_CALL_THRESHOLD": True,
    "MARGIN_SAFETY_BUFFER_PCT"          : 0.35,
    "MAX_EXPOSURE_TO_EQUITY_PCT"        : 0.80,
}

# ──────────────────────────────────────────────────────────────────────────────
#  PRICE-TO-PIP ENGINE — Helper functions
# ──────────────────────────────────────────────────────────────────────────────

def price_to_pips(symbol: str, price_distance: float) -> float:
    """
    Badilisha umbali wa bei (price distance) kuwa pips.

    Mfano:
        EURUSD: distance=0.0050 → 50 pips
        XAUUSD: distance=5.0   → 50 pips
        USDJPY: distance=0.50  → 50 pips
    """
    spec = ACTIVE_SYMBOLS.get(symbol, {})
    pip_size = spec.get("pip_size", 0.0001)
    if pip_size <= 0:
        pip_size = 0.0001
    return round(abs(price_distance) / pip_size, 2)


def pips_to_price(symbol: str, pips: float) -> float:
    """
    Badilisha pips kuwa umbali wa bei (price distance).

    Mfano:
        EURUSD: pips=50 → 0.0050
        XAUUSD: pips=50 → 5.0
        USDJPY: pips=50 → 0.50
    """
    spec = ACTIVE_SYMBOLS.get(symbol, {})
    pip_size = spec.get("pip_size", 0.0001)
    return round(abs(pips) * pip_size, 8)


def get_pip_value(symbol: str, lot_size: float = 1.0, account_currency: str = "USD") -> float:
    """
    Hesabu thamani ya pip moja kwa lot_size iliyotolewa.
    Returns: USD value per pip.
    """
    spec = ACTIVE_SYMBOLS.get(symbol, {})
    pip_val_per_lot = spec.get("pip_value_per_lot", 10.0)
    # JPY pairs: adjust for current rate (approx)
    if spec.get("is_jpy_pair", False):
        # Pip value varies — use approximate
        pip_val_per_lot = 9.09  # at ~110 JPY/USD
    return round(pip_val_per_lot * lot_size, 6)


def compute_tp_sl_prices(
    symbol   : str,
    entry    : float,
    direction: str,        # "BUY" au "SELL"
    sl_pips  : float,
    tp_pips  : Optional[float] = None,
    rr_ratio : float = 2.0,
) -> Tuple[float, float]:
    """
    Hesabu bei za TP na SL kutoka kwa entry price na pips.

    Returns:
        (tp_price, sl_price)
    """
    sl_dist = pips_to_price(symbol, sl_pips)
    tp_dist = pips_to_price(symbol, tp_pips) if tp_pips else sl_dist * rr_ratio

    spec   = ACTIVE_SYMBOLS.get(symbol, {})
    digits = spec.get("digits", 5)

    if direction.upper() == "BUY":
        sl_price = round(entry - sl_dist, digits)
        tp_price = round(entry + tp_dist, digits)
    else:  # SELL
        sl_price = round(entry + sl_dist, digits)
        tp_price = round(entry - tp_dist, digits)

    return (tp_price, sl_price)


def compute_atr_sl_tp(
    symbol   : str,
    entry    : float,
    direction: str,
    atr_value: float,
    sl_mult  : Optional[float] = None,
    tp_mult  : Optional[float] = None,
    rr_ratio : float = 2.0,
) -> Tuple[float, float, float, float]:
    """
    Hesabu SL/TP ukitumia ATR (Average True Range).

    Returns:
        (sl_price, tp_price, sl_pips, tp_pips)
    """
    spec    = ACTIVE_SYMBOLS.get(symbol, {})
    _sl_m   = sl_mult or spec.get("sl_atr_multiplier", 1.0)
    _tp_m   = tp_mult or (spec.get("tp_rr_ratio", 2.0) * _sl_m)
    digits  = spec.get("digits", 5)

    sl_dist = atr_value * _sl_m
    tp_dist = atr_value * _tp_m

    if direction.upper() == "BUY":
        sl_price = round(entry - sl_dist, digits)
        tp_price = round(entry + tp_dist, digits)
    else:
        sl_price = round(entry + sl_dist, digits)
        tp_price = round(entry - tp_dist, digits)

    sl_pips = price_to_pips(symbol, sl_dist)
    tp_pips = price_to_pips(symbol, tp_dist)

    return (sl_price, tp_price, sl_pips, tp_pips)


def get_lot_bounds(symbol: str) -> Tuple[float, float, float]:
    """
    Pata mipaka ya lot kwa symbol.
    Returns: (min_lot, max_lot, lot_step)
    """
    spec       = ACTIVE_SYMBOLS.get(symbol, {})
    overrides  = LOT_CONFIG["SYMBOL_LOT_OVERRIDES"].get(symbol, {})
    min_lot  = float(overrides.get("min_lot",  spec.get("min_lot",  0.01)))
    max_lot  = float(overrides.get("max_lot",  spec.get("max_lot",  5.0)))
    lot_step = float(overrides.get("lot_step", spec.get("lot_step", 0.01)))
    # Global bounds
    min_lot = max(LOT_CONFIG["GLOBAL_MIN_LOT"], min_lot)
    max_lot = min(LOT_CONFIG["GLOBAL_MAX_LOT"], max_lot)
    return (min_lot, max_lot, lot_step)


def compute_lot_size_ai(
    balance            : float,
    profit_pnl         : float,
    symbol             : str,
    sl_pips            : float,
    signal_confidence  : float     = 0.65,
    volatility_regime  : str       = VolatilityRegime.NORMAL.value,
    session            : str       = TradingSession.LONDON.value,
    trading_mode       : str       = TradingMode.INTRADAY.value,
    consecutive_losses : int       = 0,
    consecutive_wins   : int       = 0,
    drawdown_pct       : float     = 0.0,
    account_currency   : str       = "USD",
) -> float:
    """
    ══════════════════════════════════════════════════════════════════════
    AI DYNAMIC LOT SIZE CALCULATOR — NanoBot v11.0
    ══════════════════════════════════════════════════════════════════════
    Hatua:
      1. Angalia balance tier → pata risk_pct ya msingi
      2. Hesabu risk_amount = equity × risk_pct
      3. Hesabu raw_lot = risk_amount / (sl_pips × pip_value)
      4. Rekebisha kwa: confidence, volatility, session, mode, streak, drawdown
      5. Rekebisha kwa symbol-specific override
      6. Clamp ndani ya min/max ya symbol
      7. Round kwa lot_step

    Args:
        balance           : Saldo la akaunti (USD)
        profit_pnl        : Profit/loss ya leo (kwa compound)
        symbol            : Jina la symbol
        sl_pips           : Stop loss kwa pips
        signal_confidence : Confidence (0.0–1.0)
        volatility_regime : Hali ya volatility
        session           : Session ya sasa
        trading_mode      : Aina ya biashara
        consecutive_losses: Hasara mfululizo
        consecutive_wins  : Ushindi mfululizo
        drawdown_pct      : Drawdown ya sasa (0.05 = 5%)
        account_currency  : Sarafu ya akaunti

    Returns:
        float: Lot size iliyohesabiwa na AI
    """
    # ── Usalama wa msingi ───────────────────────────────────────────────────
    if balance <= 0 or sl_pips <= 0:
        min_lot, _, _ = get_lot_bounds(symbol)
        return min_lot

    # ── Symbol override ─────────────────────────────────────────────────────
    sym_override     = LOT_CONFIG["SYMBOL_LOT_OVERRIDES"].get(symbol, {})
    risk_multiplier  = float(sym_override.get("risk_multiplier", 1.0))

    # ── Balance tier ────────────────────────────────────────────────────────
    ai_factors  = LOT_CONFIG["AI_SCALING_FACTORS"]
    tiers       = ai_factors["balance_tiers"]
    risk_pct    = tiers[0]["risk_pct"]
    for tier in tiers:
        if tier["min"] <= balance < tier["max"]:
            risk_pct = tier["risk_pct"]
            break

    risk_pct *= risk_multiplier

    # ── Drawdown reduction ──────────────────────────────────────────────────
    dd_rules = ai_factors["drawdown_reduction"]
    if drawdown_pct >= 0.25:
        return get_lot_bounds(symbol)[0]    # Stop completely
    elif drawdown_pct >= 0.20:
        risk_pct *= float(dd_rules["dd_20pct"])
    elif drawdown_pct >= 0.15:
        risk_pct *= float(dd_rules["dd_15pct"])
    elif drawdown_pct >= 0.10:
        risk_pct *= float(dd_rules["dd_10pct"])
    elif drawdown_pct >= 0.05:
        risk_pct *= float(dd_rules["dd_5pct"])

    # ── Clamp risk_pct ──────────────────────────────────────────────────────
    risk_pct = max(LOT_CONFIG["MIN_RISK_PCT"], min(LOT_CONFIG["MAX_RISK_PCT_PER_TRADE"], risk_pct))

    # ── Equity (compound ikiwa profit) ──────────────────────────────────────
    reinvest = ai_factors.get("reinvest_profit_pct", 0.5)
    equity   = balance + (profit_pnl * reinvest) if profit_pnl > 0 else balance
    risk_amt = equity * risk_pct

    # ── Pip value ───────────────────────────────────────────────────────────
    pip_val = get_pip_value(symbol, 1.0, account_currency)
    if pip_val <= 0:
        pip_val = 10.0

    # ── Raw lot ─────────────────────────────────────────────────────────────
    raw_lot = risk_amt / (sl_pips * pip_val)

    # ── Confidence multiplier ────────────────────────────────────────────────
    conf_m = ai_factors["confidence_multipliers"]
    if signal_confidence >= 0.85:
        conf_factor = conf_m["very_strong"]
    elif signal_confidence >= 0.75:
        conf_factor = conf_m["strong"]
    elif signal_confidence >= 0.60:
        conf_factor = conf_m["moderate"]
    elif signal_confidence >= 0.45:
        conf_factor = conf_m["weak"]
    else:
        return get_lot_bounds(symbol)[0]    # Signal too weak — min lot

    # ── Volatility multiplier ────────────────────────────────────────────────
    vol_factor  = float(ai_factors["volatility_multipliers"].get(volatility_regime, 1.0))

    # ── Session multiplier ────────────────────────────────────────────────────
    sess_factor = float(ai_factors["session_multipliers"].get(session, 1.0))

    # ── Mode multiplier ────────────────────────────────────────────────────────
    mode_factor = float(ai_factors["mode_multipliers"].get(trading_mode, 1.0))

    # ── Streak multiplier ─────────────────────────────────────────────────────
    streak_m = ai_factors["streak_multipliers"]
    if consecutive_losses >= 4:
        streak_factor = streak_m["loss_streak_4+"]
    elif consecutive_losses == 3:
        streak_factor = streak_m["loss_streak_3"]
    elif consecutive_losses == 2:
        streak_factor = streak_m["loss_streak_2"]
    elif consecutive_losses == 1:
        streak_factor = streak_m["loss_streak_1"]
    elif consecutive_wins >= 5:
        streak_factor = streak_m["win_streak_5+"]
    elif consecutive_wins >= 3:
        streak_factor = streak_m["win_streak_3"]
    else:
        streak_factor = streak_m["loss_streak_0"]

    # ── Final lot calculation ─────────────────────────────────────────────────
    final_lot = raw_lot * conf_factor * vol_factor * sess_factor * mode_factor * streak_factor

    # ── Clamp & round ─────────────────────────────────────────────────────────
    min_lot, max_lot, lot_step = get_lot_bounds(symbol)
    if lot_step > 0:
        final_lot = round(round(final_lot / lot_step) * lot_step, LOT_CONFIG["LOT_DECIMAL_PLACES"])
    final_lot = max(min_lot, min(max_lot, final_lot))

    return float(final_lot)

# ══════════════════════════════════════════════════════════════════════════════
#  SEHEMU 11: RISK MANAGEMENT
# ══════════════════════════════════════════════════════════════════════════════

RISK_CONFIG: Dict[str, Any] = {
    # ─── Daily / Weekly / Monthly Drawdown Limits ─────────────────────────────
    "MAX_DAILY_LOSS_PCT"        : 0.05,     # 5% hasara ya siku → simama
    "MAX_WEEKLY_LOSS_PCT"       : 0.10,     # 10% wiki
    "MAX_MONTHLY_LOSS_PCT"      : 0.18,     # 18% mwezi
    "MAX_CONSECUTIVE_LOSSES"    : 5,        # Hasara 5 mfululizo → simama kupumzika

    # ─── Trailing Drawdown ────────────────────────────────────────────────────
    "TRAILING_DRAWDOWN_PCT"     : 0.10,     # 10% toka peak equity
    "CLOSE_ALL_ON_TRAILING_DD"  : True,

    # ─── Emergency ────────────────────────────────────────────────────────────
    "EMERGENCY_STOP"            : False,
    "EMERGENCY_DRAWDOWN_PCT"    : 0.20,
    "EMERGENCY_NOTIFY"          : True,

    # ─── Profit Targets ───────────────────────────────────────────────────────
    "DAILY_PROFIT_TARGET_PCT"   : 0.06,     # 6% profit leo → pumzika
    "WEEKLY_PROFIT_TARGET_PCT"  : 0.15,
    "STOP_TRADING_AFTER_TARGET" : False,

    # ─── Anti-Martingale (muhimu!) ────────────────────────────────────────────
    "ANTI_MARTINGALE"           : True,
    "ANTI_MARTINGALE_FACTOR"    : 0.80,     # Punguza 20% kila hasara

    # ─── Correlation Guard ────────────────────────────────────────────────────
    "MAX_CORRELATION"           : 0.80,
    "CORRELATION_PAIRS_BLOCK"   : [
        ("EURUSDm", "GBPUSDm"),
        ("EURUSD",  "GBPUSD"),
        ("USTECHm", "US30m"),
        ("USTECH",  "US30"),
        ("Volatility 75 Index", "Volatility 90 Index"),
    ],

    # ─── SL / TP / RR Defaults ────────────────────────────────────────────────
    "DEFAULT_RR_RATIO"          : 2.0,
    "MIN_RR_RATIO"              : 1.5,
    "MAX_RR_RATIO"              : 5.0,
    "SL_ATR_MULTIPLIER"         : 1.0,
    "TP_ATR_MULTIPLIER"         : 2.0,
    "BREAKEVEN_TRIGGER_R"       : 1.0,      # Hamia breakeven baada ya 1R
    "PARTIAL_CLOSE_R"           : 1.5,
    "PARTIAL_CLOSE_PCT"         : 0.50,
    "TRAILING_START_R"          : 1.5,

    # ─── Spread & Slippage ────────────────────────────────────────────────────
    "MAX_SPREAD_MULTIPLIER"     : 2.5,
    "REJECT_HIGH_SPREAD"        : True,
    "MAX_SLIPPAGE_PIPS"         : 3.0,

    # ─── News & Time Filters ─────────────────────────────────────────────────
    "NO_TRADE_MINUTES_BEFORE_NEWS"  : 30,
    "NO_TRADE_MINUTES_AFTER_NEWS"   : 15,
    "NO_NEW_TRADES_FRIDAY_AFTER_UTC": 16,
    "CLOSE_ALL_FRIDAY_UTC"          : 17,

    # ─── Per-Symbol Risk Override ─────────────────────────────────────────────
    "SYMBOL_RISK_OVERRIDE": {
        "Volatility 75 Index": {"max_daily_loss_pct": 0.03},  # Punguza kwa V75
        "Volatility 90 Index": {"max_daily_loss_pct": 0.02},  # Punguza zaidi kwa V90
        "BTCUSDm"            : {"max_daily_loss_pct": 0.03},
        "BTCUSD"             : {"max_daily_loss_pct": 0.03},
    },
}

# ══════════════════════════════════════════════════════════════════════════════
#  SEHEMU 12: API CONFIGURATION
# ══════════════════════════════════════════════════════════════════════════════
#
#  MUHIMU: Keys ZOTE za API zipo HAPA TU.
#  Moduli zingine zinapata keys zao kutoka hapa (CONFIG.API_CONFIG)
#  na SIWEZI kuwa na keys ngapi katika files nyingine.
#
# ──────────────────────────────────────────────────────────────────────────────

API_CONFIG: Dict[str, Any] = {

    # ─── Alpha Vantage (Forex, Commodities, Technical Indicators) ────────────
    "alpha_vantage": {
        "enabled"       : True,
        "api_key"       : os.getenv("ALPHA_VANTAGE_KEY", "demo"),
        "base_url"      : "https://www.alphavantage.co/query",
        "rate_limit_rpm": 5,
        "timeout_sec"   : 10,
        "retry_max"     : 3,
        "retry_delay"   : 2.0,
    },

    # ─── CoinGecko (Cryptocurrency data — Free tier) ──────────────────────────
    "coingecko": {
        "enabled"       : True,
        "api_key"       : os.getenv("COINGECKO_KEY", ""),
        "base_url"      : "https://api.coingecko.com/api/v3",
        "rate_limit_rpm": 10,
        "timeout_sec"   : 10,
        "retry_max"     : 3,
        "retry_delay"   : 3.0,
        "symbol_map"    : {
            "BTCUSDm": "bitcoin",
            "BTCUSD" : "bitcoin",
        },
    },

    # ─── yfinance (Yahoo Finance — indices, forex, gold backup) ──────────────
    "yfinance": {
        "enabled"       : True,
        "timeout_sec"   : 15,
        "retry_max"     : 3,
        "retry_delay"   : 1.0,
        "auto_adjust"   : True,
        "valid_intervals": [
            "1m", "2m", "5m", "15m", "30m", "60m", "90m",
            "1h", "4h", "1d", "5d", "1wk", "1mo", "3mo",
        ],
    },

    # ─── Deriv API (Synthetic Indices — V75, V90) ─────────────────────────────
    "deriv": {
        "enabled"       : True,
        "api_key"       : os.getenv("DERIV_API_TOKEN", ""),
        "app_id"        : os.getenv("DERIV_APP_ID",    "1089"),
        "ws_url"        : "wss://ws.binaryws.com/websockets/v3",
        "rest_url"      : "https://api.deriv.com",
        "timeout_sec"   : 15,
        "retry_max"     : 3,
        "retry_delay"   : 2.0,
        "synthetic_map" : {
            "Volatility 75 Index"  : "R_75",
            "Volatility 90 Index"  : "R_90",
            "Volatility 10 Index"  : "R_10",
            "Volatility 25 Index"  : "R_25",
            "Volatility 50 Index"  : "R_50",
            "Volatility 100 Index" : "R_100",
        },
    },

    # ─── NewsAPI (Market news filter) ────────────────────────────────────────
    "newsapi": {
        "enabled"       : True,
        "api_key"       : os.getenv("NEWS_API_KEY", ""),
        "base_url"      : "https://newsapi.org/v2",
        "rate_limit_rpm": 10,
        "timeout_sec"   : 10,
        "keywords"      : [
            "forex", "gold", "bitcoin", "nasdaq", "dow jones",
            "federal reserve", "ECB", "inflation", "interest rate",
            "oil price", "crude oil", "OPEC",
        ],
    },

    # ─── Open Exchange Rates (Forex backup) ──────────────────────────────────
    "openexchange": {
        "enabled"       : False,
        "api_key"       : os.getenv("OPENEXCHANGE_KEY", ""),
        "base_url"      : "https://openexchangerates.org/api",
        "rate_limit_rpm": 10,
        "timeout_sec"   : 10,
    },

    # ─── Cache Settings ───────────────────────────────────────────────────────
    "cache": {
        "enabled"           : True,
        "price_ttl_sec"     : 5,
        "analysis_ttl_sec"  : 60,
        "daily_ttl_sec"     : 3600,
    },
}

# ══════════════════════════════════════════════════════════════════════════════
#  SEHEMU 13: SESSION & KILL ZONE CONFIGURATION
# ══════════════════════════════════════════════════════════════════════════════

SESSION_CONFIG: Dict[str, Any] = {
    "sessions": {
        "ASIA": {
            "start_utc"   : 0,
            "end_utc"     : 9,
            "peak_start"  : 1,
            "peak_end"    : 7,
            "liquidity"   : "LOW",
            "best_symbols": ["USDJPYm", "USDJPY"],
        },
        "LONDON": {
            "start_utc"   : 7,
            "end_utc"     : 16,
            "peak_start"  : 8,
            "peak_end"    : 12,
            "liquidity"   : "HIGH",
            "best_symbols": ["EURUSDm", "GBPUSDm", "USDJPYm",
                             "XAUUSDm", "EURUSD", "GBPUSD", "XAUUSD"],
        },
        "NEW_YORK": {
            "start_utc"   : 13,
            "end_utc"     : 22,
            "peak_start"  : 13,
            "peak_end"    : 17,
            "liquidity"   : "HIGH",
            "best_symbols": ["EURUSDm", "GBPUSDm", "USTECHm", "US30m",
                             "XAUUSDm", "EURUSD", "GBPUSD", "USTECH",
                             "US30", "XAUUSD", "OIL_WTI"],
        },
        "OVERLAP": {
            "start_utc"   : 13,
            "end_utc"     : 16,
            "liquidity"   : "VERY_HIGH",
            "best_symbols": ["EURUSDm", "GBPUSDm", "XAUUSDm",
                             "EURUSD", "GBPUSD", "XAUUSD"],
        },
        "OFF_PEAK": {
            "start_utc"   : 22,
            "end_utc"     : 0,
            "liquidity"   : "VERY_LOW",
            "best_symbols": [],
        },
        "ALL": {
            "liquidity"   : "VARIABLE",
            "best_symbols": ["BTCUSDm", "BTCUSD",
                             "Volatility 75 Index", "Volatility 90 Index"],
        },
    },

    "kill_zones": {
        "ASIAN_KZ": {
            "start"      : (0,  0),
            "end"        : (4,  0),
            "priority"   : "MEDIUM",
            "bias"       : "NEUTRAL",
        },
        "LONDON_KZ": {
            "start"      : (7,  0),
            "end"        : (11, 0),
            "priority"   : "HIGH",
            "bias"       : "DIRECTIONAL",
        },
        "NY_AM_KZ": {
            "start"      : (13, 30),
            "end"        : (16, 0),
            "priority"   : "HIGH",
            "bias"       : "DIRECTIONAL",
        },
        "NY_PM_KZ": {
            "start"      : (18, 0),
            "end"        : (20, 0),
            "priority"   : "LOW",
            "bias"       : "REVERSAL",
        },
        "LONDON_CLOSE": {
            "start"      : (15, 0),
            "end"        : (16, 30),
            "priority"   : "MEDIUM",
            "bias"       : "REVERSAL",
        },
    },

    "weekly_rules": {
        "MONDAY"   : {"caution": True,  "start_hour_utc": 8,  "reason": "Gap risk"},
        "TUESDAY"  : {"caution": False, "best_day": True},
        "WEDNESDAY": {"caution": False, "best_day": True},
        "THURSDAY" : {"caution": False, "best_day": True},
        "FRIDAY"   : {
            "no_new_trades_after": 16,
            "close_all_by"       : 17,
            "caution"            : True,
        },
        "SATURDAY" : {"trading_allowed": False},
        "SUNDAY"   : {"trading_allowed": False, "resume_hour": 22},
    },
}

# ══════════════════════════════════════════════════════════════════════════════
#  SEHEMU 14: TIMEFRAME CONFIGURATION
# ══════════════════════════════════════════════════════════════════════════════

TIMEFRAME_CONFIG: Dict[str, Any] = {
    "supported": {
        "M1"  : {"label": "1 Minute",   "seconds": 60,     "yf": "1m",  "mt5": 1},
        "M5"  : {"label": "5 Minutes",  "seconds": 300,    "yf": "5m",  "mt5": 5},
        "M15" : {"label": "15 Minutes", "seconds": 900,    "yf": "15m", "mt5": 15},
        "M30" : {"label": "30 Minutes", "seconds": 1800,   "yf": "30m", "mt5": 30},
        "H1"  : {"label": "1 Hour",     "seconds": 3600,   "yf": "1h",  "mt5": 60},
        "H4"  : {"label": "4 Hours",    "seconds": 14400,  "yf": "4h",  "mt5": 240},
        "D1"  : {"label": "1 Day",      "seconds": 86400,  "yf": "1d",  "mt5": 1440},
        "W1"  : {"label": "1 Week",     "seconds": 604800, "yf": "1wk", "mt5": 10080},
        "MN"  : {"label": "1 Month",    "seconds": 2592000,"yf": "1mo", "mt5": 43200},
    },
    # MTF Analysis — timeframes zinazotumiwa kwa kila mode
    "mtf_analysis": {
        TradingMode.SCALPING.value : ["M1", "M5", "M15"],
        TradingMode.INTRADAY.value : ["M15", "H1", "H4"],
        TradingMode.SWING.value    : ["H4", "D1", "W1"],
        TradingMode.LONG.value     : ["D1", "W1", "MN"],
    },
    "primary_analysis_tf" : "H4",
    "execution_tf"        : "M15",
    "trend_tf"            : "D1",
}

# ══════════════════════════════════════════════════════════════════════════════
#  SEHEMU 15: FIBONACCI & SMT CORRELATION GROUPS
# ══════════════════════════════════════════════════════════════════════════════

FIBONACCI_LEVELS: Dict[float, str] = {
    0.000 : "Swing Low / Start",
    0.236 : "23.6% Retracement",
    0.382 : "38.2% Retracement",
    0.500 : "50.0% Equilibrium",
    0.618 : "61.8% — Golden Ratio / OTE Start",
    0.705 : "70.5%",
    0.786 : "78.6% — OTE End",
    0.886 : "88.6%",
    1.000 : "Swing High / End",
    1.272 : "127.2% Extension",
    1.414 : "141.4% Extension",
    1.618 : "161.8% Extension (Golden Ext.)",
    2.000 : "200% Extension",
    2.618 : "261.8% Extension",
}

SMT_CORRELATION_GROUPS: Dict[str, List[str]] = {
    "US_INDICES_EXNESS" : ["USTECHm", "US30m"],
    "US_INDICES_DERIV"  : ["USTECH", "US30"],
    "USD_PAIRS_EXNESS"  : ["EURUSDm", "GBPUSDm"],
    "USD_PAIRS_DERIV"   : ["EURUSD", "GBPUSD"],
    "JPY_SAFE_EXNESS"   : ["USDJPYm", "XAUUSDm"],
    "JPY_SAFE_DERIV"    : ["USDJPY", "XAUUSD"],
    "CRYPTO"            : ["BTCUSDm", "BTCUSD"],
    "SYNTHETICS"        : ["Volatility 75 Index", "Volatility 90 Index"],
    "COMMODITIES"       : ["XAUUSDm", "XAUUSD", "OIL_WTI"],
}

# ══════════════════════════════════════════════════════════════════════════════
#  SEHEMU 16: MAGIC NUMBERS
# ══════════════════════════════════════════════════════════════════════════════

MAGIC_NUMBERS: Dict[str, int] = {
    # ─── Exness ───────────────────────────────────────────────────────────────
    "XAUUSDm"   : 300001,
    "BTCUSDm"   : 300002,
    "USTECHm"   : 300003,
    "US30m"     : 300004,
    "EURUSDm"   : 300005,
    "GBPUSDm"   : 300006,
    "USDJPYm"   : 300007,
    # ─── Deriv ───────────────────────────────────────────────────────────────
    "XAUUSD"               : 400001,
    "BTCUSD"               : 400002,
    "USTECH"               : 400003,
    "US30"                 : 400004,
    "EURUSD"               : 400005,
    "GBPUSD"               : 400006,
    "USDJPY"               : 400007,
    "Volatility 75 Index"  : 400008,
    "Volatility 90 Index"  : 400009,
    "OIL_WTI"              : 400010,
    # ─── Special ─────────────────────────────────────────────────────────────
    "BACKTEST"  : 999999,
    "MANUAL"    : 999998,
}

CHECK_INTERVALS: Dict[str, int] = {
    "HIGH_VOLATILITY": 5,
    "NORMAL"         : 10,
    "LOW_VOLATILITY" : 30,
    "WEEKEND"        : 60,
}

# ══════════════════════════════════════════════════════════════════════════════
#  SEHEMU 17: SYMBOL ALIASES (kwa normalization)
# ══════════════════════════════════════════════════════════════════════════════

SYMBOL_ALIASES: Dict[str, str] = {
    # Gold
    "GOLD"     : "XAUUSDm",  "XAU"     : "XAUUSDm",  "XAUUSD"  : "XAUUSDm",
    # Bitcoin
    "BTC"      : "BTCUSDm",  "BITCOIN" : "BTCUSDm",
    # NASDAQ
    "NASDAQ"   : "USTECHm",  "NAS100"  : "USTECHm",  "NDX"     : "USTECHm",
    "NQ"       : "USTECHm",  "USTEC"   : "USTECHm",
    # Dow Jones
    "DOW"      : "US30m",    "DJI"     : "US30m",     "DOWJONES": "US30m",
    # Forex
    "EUR"      : "EURUSDm",  "GBP"     : "GBPUSDm",  "JPY"     : "USDJPYm",
    "CABLE"    : "GBPUSDm",
    # Synthetic
    "V75"      : "Volatility 75 Index",
    "VOL75"    : "Volatility 75 Index",
    "R_75"     : "Volatility 75 Index",
    "VIX75"    : "Volatility 75 Index",
    "V90"      : "Volatility 90 Index",
    "VOL90"    : "Volatility 90 Index",
    "R_90"     : "Volatility 90 Index",
    # Oil
    "OIL"      : "OIL_WTI",  "WTI"     : "OIL_WTI",  "CRUDE"   : "OIL_WTI",
    "USOIL"    : "OIL_WTI",
}


def normalize_symbol(raw: str, prefer_broker: Optional[str] = None) -> Optional[str]:
    """
    Geuza alias au jina la kawaida kuwa jina kamili la symbol.

    Args:
        raw           : Jina la awali (e.g. "gold", "BTC", "V75")
        prefer_broker : "Exness" au "Deriv" — kama ZOTE zipo, chagua broker

    Returns:
        str au None kama haijapatikana
    """
    upper = raw.strip().upper()
    # Direct match kwanza
    for sym in ALL_SYMBOLS:
        if sym.upper() == upper:
            return sym
    # Alias lookup
    alias_result = SYMBOL_ALIASES.get(upper)
    if alias_result and alias_result in ACTIVE_SYMBOLS:
        if prefer_broker:
            spec = ACTIVE_SYMBOLS.get(alias_result, {})
            if spec.get("broker", "") == prefer_broker:
                return alias_result
            # Tafuta equivalent kwa broker mwingine
            base = spec.get("base_symbol", alias_result)
            for sym, info in ACTIVE_SYMBOLS.items():
                if info.get("base_symbol", "") == base and info.get("broker", "") == prefer_broker:
                    return sym
        return alias_result
    return None


# ══════════════════════════════════════════════════════════════════════════════
#  SEHEMU 18: CONFIG VALIDATION
# ══════════════════════════════════════════════════════════════════════════════

def validate_config() -> List[str]:
    """Angalia usahihi wa config. Rudisha orodha ya makosa (ikiwa ipo)."""
    errors: List[str] = []

    # Angalia accounts
    for acc in ALL_ACCOUNTS:
        if acc.enabled:
            if acc.login == 0:
                errors.append(f"{acc.name}: LOGIN haijawekwa (iko 0)")
            if "YOUR_" in acc.password:
                errors.append(f"{acc.name}: PASSWORD haijawekwa")
            if "YOUR_" in acc.server or not acc.server:
                errors.append(f"{acc.name}: SERVER haijawekwa")

    # Angalia Telegram
    tg = TELEGRAM_CONFIG
    if tg["ENABLED"]:
        if "YOUR_BOT_TOKEN" in tg["BOT_TOKEN"]:
            errors.append("Telegram: BOT_TOKEN haijawekwa!")
        if "YOUR_CHAT_ID" in tg["CHAT_ID"]:
            errors.append("Telegram: CHAT_ID haijawekwa!")

    # Angalia symbols
    for sym, info in ACTIVE_SYMBOLS.items():
        if info.get("min_lot", 0) <= 0:
            errors.append(f"{sym}: min_lot lazima iwe > 0")
        if info.get("max_lot", 0) <= info.get("min_lot", 0):
            errors.append(f"{sym}: max_lot lazima iwe > min_lot")
        if info.get("pip_size", 0) <= 0:
            errors.append(f"{sym}: pip_size lazima iwe > 0")

    # Angalia risk
    if LOT_CONFIG["BASE_RISK_PCT"] > 0.05:
        errors.append("BASE_RISK_PCT ni kubwa mno (> 5%)!")
    if RISK_CONFIG["MAX_DAILY_LOSS_PCT"] > 0.15:
        errors.append("MAX_DAILY_LOSS_PCT ni kubwa mno (> 15%)!")

    return errors


# ══════════════════════════════════════════════════════════════════════════════
#  SEHEMU 19: QUICK HELPERS
# ══════════════════════════════════════════════════════════════════════════════

def get_symbol_info(symbol: str) -> Optional[Dict[str, Any]]:
    """Pata taarifa zote za symbol."""
    return ACTIVE_SYMBOLS.get(symbol)


def get_symbols_by_broker(broker: str) -> List[str]:
    """Pata symbols za broker fulani."""
    return [s for s,v in ACTIVE_SYMBOLS.items() if v.get("broker","") == broker]


def get_symbols_by_category(category: str) -> List[str]:
    """Pata symbols za category fulani."""
    return [s for s,v in ACTIVE_SYMBOLS.items() if v.get("category","") == category]


def get_magic_number(symbol: str) -> int:
    """Pata magic number ya symbol."""
    return MAGIC_NUMBERS.get(symbol, 999000)


def is_trading_allowed_now(symbol: str, current_hour_utc: int, day_of_week: int) -> bool:
    """
    Angalia kama biashara inaruhusiwa kwa wakati huu.
    day_of_week: 0=Monday ... 6=Sunday
    """
    # Weekend check
    if day_of_week in (5, 6):  # Saturday, Sunday
        spec = ACTIVE_SYMBOLS.get(symbol, {})
        return spec.get("is_synthetic", False) or spec.get("is_crypto", False)

    # Friday close
    if day_of_week == 4 and current_hour_utc >= SESSION_CONFIG["weekly_rules"]["FRIDAY"]["no_new_trades_after"]:
        return False

    # Symbol-specific hours
    spec  = ACTIVE_SYMBOLS.get(symbol, {})
    hours = spec.get("trading_hours_utc")
    if hours:
        start_h, end_h = hours
        if not (start_h <= current_hour_utc < end_h):
            return False

    return True


# ══════════════════════════════════════════════════════════════════════════════
#  MWISHO — SELF TEST
# ══════════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    print("=" * 72)
    print(f"  {ENGINE_NAME} — CONFIG v{VERSION}")
    print("=" * 72)
    print(f"  LIVE_MODE         : {LIVE_MODE}")
    print(f"  Active Accounts   : {len(ACTIVE_ACCOUNTS)} "
          f"({', '.join(a.name for a in ACTIVE_ACCOUNTS)})")
    print(f"  Exness Symbols    : {len(ALL_EXNESS_SYMBOLS)} "
          f"({', '.join(ALL_EXNESS_SYMBOLS)})")
    print(f"  Deriv Symbols     : {len(ALL_DERIV_SYMBOLS)} "
          f"({', '.join(ALL_DERIV_SYMBOLS)})")
    print(f"  Total Symbols     : {len(ALL_SYMBOLS)}")
    print(f"  Forex Symbols     : {FOREX_SYMBOLS}")
    print(f"  Index Symbols     : {INDEX_SYMBOLS}")
    print(f"  Commodity Symbols : {COMMODITY_SYMBOLS}")
    print(f"  Crypto Symbols    : {CRYPTO_SYMBOLS}")
    print(f"  Synthetic Symbols : {SYNTHETIC_SYMBOLS}")
    print(f"  Telegram Enabled  : {TELEGRAM_CONFIG['ENABLED']}")
    print()

    # Validation
    errs = validate_config()
    if errs:
        print("⚠️  CONFIG VALIDATION WARNINGS:")
        for e in errs:
            print(f"   ✗ {e}")
    else:
        print("✅  Config validation: PASSED — hakuna makosa!")

    print()
    print("── PRICE-TO-PIP ENGINE TEST ──")
    tests_pip = [
        ("XAUUSDm",  5.0,      "distance=5.0"),
        ("EURUSDm",  0.0050,   "distance=0.0050"),
        ("USDJPYm",  0.50,     "distance=0.50"),
        ("USTECHm",  20.0,     "distance=20.0"),
        ("Volatility 75 Index", 0.5, "distance=0.5"),
    ]
    for sym, dist, label in tests_pip:
        pips = price_to_pips(sym, dist)
        back = pips_to_price(sym, pips)
        print(f"   {sym:25} {label} → {pips:.1f} pips → back={back}")

    print()
    print("── AI LOT SIZE DEMO ──")
    header = f"  {'Symbol':25} {'Bal':>7}  {'SL':>5}p  {'Conf':>5}  {'Mode':10} → {'Lot':>7}"
    print(header)
    print("  " + "-" * 72)
    test_cases = [
        (50,    "XAUUSDm",             30,  0.65, TradingMode.SCALPING.value),
        (100,   "EURUSDm",             15,  0.70, TradingMode.INTRADAY.value),
        (500,   "BTCUSDm",            150,  0.72, TradingMode.INTRADAY.value),
        (1000,  "USTECHm",             60,  0.68, TradingMode.INTRADAY.value),
        (1000,  "Volatility 75 Index", 100, 0.75, TradingMode.SCALPING.value),
        (5000,  "GBPUSDm",             18,  0.80, TradingMode.SWING.value),
        (10000, "XAUUSDm",            250,  0.82, TradingMode.SWING.value),
        (10000, "OIL_WTI",             60,  0.70, TradingMode.INTRADAY.value),
        (500,   "Volatility 90 Index", 130, 0.76, TradingMode.SCALPING.value),
    ]
    for bal, sym, sl, conf, mode in test_cases:
        lot = compute_lot_size_ai(
            balance=bal, profit_pnl=0, symbol=sym,
            sl_pips=sl, signal_confidence=conf, trading_mode=mode,
        )
        print(f"  {sym:25} ${bal:>6}  {sl:>5}  {conf:.2f}  {mode:10} → {lot:.3f}")

    print()
    print("── TP/SL PRICE CALCULATION ──")
    tp, sl = compute_tp_sl_prices("XAUUSDm", 2650.50, "BUY", sl_pips=150, rr_ratio=2.0)
    print(f"   XAUUSDm BUY @ 2650.50 | SL=150p → TP={tp}  SL={sl}")
    tp, sl = compute_tp_sl_prices("EURUSDm", 1.08500, "SELL", sl_pips=80, rr_ratio=2.5)
    print(f"   EURUSDm SELL @ 1.08500 | SL=80p → TP={tp}  SL={sl}")

    print()
    print("=" * 72)
    print("  ONYO: Weka LIVE_MODE=True TU baada ya majaribio ya DEMO!")
    print("  ONYO: Weka login/password za kweli kabla ya kuanza!")
    print("=" * 72)
