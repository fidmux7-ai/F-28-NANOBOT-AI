#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
================================================================================
CONFIG.PY — NANOBOT AI INSTITUTIONAL TRADING ENGINE v12.0.0
MIPANGILIO KAMILI YA MFUMO — MASTER CONFIGURATION FILE
================================================================================
Toleo       : 12.0.0 (Dual-Broker | AI-Powered | Telegram-Ready | 3-API System)
Mwandishi   : NanoBot AI Core Team
Tarehe      : 2025

MABORESHO MAKUU v12.0.0 (toka v11.0.0):
  ✅ FIX: Kuunda saraka kunafanywa SALAMA — haisimami kama haki hazipo
  ✅ MPYA: Mfumo wa API tokens 3 kama ulivyoomba:
       TOKEN_1 (MARKET_NEWS_API_1)  — Habari za soko na matukio (chanzo #1)
       TOKEN_2 (MARKET_NEWS_API_2)  — Habari za soko na matukio (chanzo #2)
       TOKEN_3 (DERIV_API_TOKEN)    — Muunganisho wa Deriv broker API
  ✅ MPYA: DERIV_API_ENABLED = True/False — swichi ya moja kwa moja
       True  = Tumia API ya Deriv moja kwa moja kwa data za real-time
       False = Tumia MetaTrader5 kama njia ya API (broker interface)
  ✅ FIX: LOGIN errors za ACCOUNT_1/ACCOUNT_2 (int conversion imeboreshwa)
  ✅ FIX: Mipangilio yote ya API imeboreshwa kwa safety
  ✅ MPYA: API_HEALTH_CHECK — angalia API availability wakati wa kuanza
  ✅ MPYA: DATA_SOURCE_PRIORITY — mpangilio wa kuchagua chanzo cha data
  ✅ MPYA: FALLBACK_CHAIN — mfululizo wa backup kwa kila aina ya data
  ✅ MPYA: validate_config() imeboreshwa zaidi — inakagua kila kitu
  ✅ MPYA: Sehemu 29: ENVIRONMENT VARIABLES GUIDE — mwongozo wa kujua
  ✅ MPYA: Sehemu 30: STARTUP CHECKLIST — orodha ya ukaguzi kabla ya kuanza

JINSI YA KUTUMIA API TOKENS:
  Njia 1 (SALAMA — inayopendekezwa kwa production):
    Weka kwenye environment variables:
      export MARKET_NEWS_API_1="token_yako_hapa"
      export MARKET_NEWS_API_2="token_yako_hapa"
      export DERIV_API_TOKEN="token_yako_hapa"
      export EXNESS_LOGIN="12345678"
      export EXNESS_PASSWORD="nenosiri_lako"
      export DERIV_LOGIN="12345678"
      export DERIV_PASSWORD="nenosiri_lako"

  Njia 2 (kwa testing tu — si production):
    Badilisha moja kwa moja ndani ya class API_KEYS hapa chini
    Angalia: "YOUR_..." → nambari/token yako halisi

BROKERS NA SYMBOLS:
    EXNESS (7 symbols) — ACCOUNT_1 — MetaTrader 5:
        XAUUSDm, BTCUSDm, USTECHm, US30m, EURUSDm, GBPUSDm, USDJPYm

    DERIV (10 symbols) — ACCOUNT_2 — MT5 au WebSocket API:
        XAUUSD, BTCUSD, USTECH, US30, EURUSD, GBPUSD, USDJPY,
        Volatility 75 Index, Volatility 90 Index, USOil

ONYO MUHIMU:
    - ACCOUNT_1["ENABLED"] na ACCOUNT_2["ENABLED"] zinadhibiti kila akaunti
    - LIVE_MODE = False LAZIMA mpaka majaribio ya DEMO yakamilike
    - DERIV_API_ENABLED = False kwa default — tumia MT5 kwanza
    - Badilisha credentials za akaunti halisi kabla ya kutumia live
================================================================================
"""

from __future__ import annotations

import logging
import math
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

# ==============================================================================
# SEHEMU 1: MFUMO WA UENDESHAJI — SYSTEM OPERATIONAL MODE
# ==============================================================================
#
# LIVE_MODE     = True  : Biashara halisi ya kweli kwa pesa halisi
# LIVE_MODE     = False : Demo / Paper trading (SALAMA kwa kuanza)
# BACKTEST_MODE = True  : Fanya kazi ya kihistoria — haitumii API za sasa
# PAPER_TRADING = True  : Simulation kamili bila pesa halisi
#
# KANUNI: Anza na PAPER_TRADING=True, kisha LIVE_MODE=False+IS_DEMO=True,
#         hatimaye LIVE_MODE=True baada ya miezi ya demo kupita vizuri.
# ==============================================================================

LIVE_MODE       : bool = False    # ⚠️ ONYO: Weka True TU baada ya demo kupita
BACKTEST_MODE   : bool = False    # True = tumia data ya kihistoria
PAPER_TRADING   : bool = True     # True = simulation salama

# ── Toleo na taarifa za mfumo ─────────────────────────────────────────────────
VERSION         : str = "12.0.0"
ENGINE_NAME     : str = "NanoBot AI Dual-Broker Institutional Engine"
BUILD_DATE      : str = "2025"
AUTHOR          : str = "NanoBot AI Core Team"
MIN_PYTHON_VER  : Tuple[int, int] = (3, 9)   # Python 3.9+ inahitajika

# Angalia toleo la Python wakati wa kuanza
if sys.version_info < MIN_PYTHON_VER:
    raise RuntimeError(
        f"NanoBot inahitaji Python {MIN_PYTHON_VER[0]}.{MIN_PYTHON_VER[1]}+. "
        f"Una Python {sys.version_info.major}.{sys.version_info.minor}."
    )

# ==============================================================================
# SEHEMU 2: NJIA ZA FAILI NA SARAKA — FILE PATHS & DIRECTORIES (IMEBORESHWA)
# ==============================================================================
# MAREKEBISHO v12: Kuunda saraka kunafanywa SALAMA.
# Kama haki za uandishi hazipo (e.g. read-only filesystem wakati wa testing),
# mfumo utatumia /tmp kama fallback badala ya kusimama.
# ==============================================================================

def _safe_base_dir() -> str:
    """Pata BASE_DIR salama — inaweza kubadilika kulingana na mazingira."""
    # Angalia env variable kwanza (inafaa kwa deployment)
    env_dir = os.getenv("NANOBOT_BASE_DIR", "")
    if env_dir and os.path.isdir(env_dir):
        return env_dir
    # Tumia saraka ya faili hili
    try:
        d = os.path.dirname(os.path.abspath(__file__))
        return d
    except Exception:
        return os.getcwd()

def _safe_makedirs(path: str) -> str:
    """
    Unda saraka kwa usalama — haisimami kama haki hazipo.
    Kama saraka haiwezi kuundwa, inatumia /tmp kama fallback.
    Returns: njia iliyotumiwa (halisi au fallback)
    """
    try:
        os.makedirs(path, exist_ok=True)
        # Angalia kama tunaweza kuandika
        test_file = os.path.join(path, ".write_test")
        try:
            with open(test_file, "w") as f:
                f.write("ok")
            os.remove(test_file)
            return path
        except (IOError, OSError):
            # Haki za uandishi hazipo — tumia fallback
            fallback = os.path.join("/tmp", "nanobot", os.path.basename(path))
            os.makedirs(fallback, exist_ok=True)
            return fallback
    except (OSError, PermissionError):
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

# ── Faili maalum za mfumo ────────────────────────────────────────────────────
STATE_FILE          : str = os.path.join(STATE_DIR,   "bot_state.json")
TRADE_LOG_FILE      : str = os.path.join(LOGS_DIR,    "trades.csv")
PERFORMANCE_FILE    : str = os.path.join(DATA_DIR,    "performance.json")
SIGNAL_HISTORY_FILE : str = os.path.join(DATA_DIR,    "signal_history.json")
ERROR_LOG_FILE      : str = os.path.join(LOGS_DIR,    "errors.log")
LEARNING_DB_FILE    : str = os.path.join(DB_DIR,      "nanobot_learning.db")
JOURNAL_DB_FILE     : str = os.path.join(DB_DIR,      "nanobot_journal.db")
EQUITY_LOG_FILE     : str = os.path.join(DATA_DIR,    "equity_history.json")
BACKTEST_RESULTS    : str = os.path.join(REPORTS_DIR, "backtest_results.json")

# ==============================================================================
# SEHEMU 3: API KEYS NA CREDENTIALS — MFUMO WA TOKENS 3
# ==============================================================================
#
# ════════════════════════════════════════════════════════════════════════════
# MPYA v12.0.0 — MFUMO WA API TOKENS 3:
# ════════════════════════════════════════════════════════════════════════════
#
#  TOKEN 1 (MARKET_NEWS_API_1):
#    Chanzo cha kwanza cha habari za soko na matukio ya uchumi.
#    Inaweza kuwa: NewsAPI.org, Alpha Vantage News, Polygon.io News, n.k.
#    Inatoa: NFP, FOMC, CPI, GDP, habari za soko, earnings
#
#  TOKEN 2 (MARKET_NEWS_API_2):
#    Chanzo cha pili cha habari — backup na ukaguzi wa habari.
#    Inaweza kuwa: Marketaux, TheNewsAPI, GNews, Twelve Data, n.k.
#    Inatoa: Habari za backup, cross-verification ya habari za TOKEN_1
#
#  TOKEN 3 (DERIV_API_TOKEN):
#    Muunganisho wa moja kwa moja na Deriv broker API.
#    Inatumika TU kama DERIV_API_ENABLED = True
#    Kama DERIV_API_ENABLED = False → inatumia MetaTrader5 badala yake
#
# ════════════════════════════════════════════════════════════════════════════
#
# MUHIMU: API keys ZOTE zipo hapa peke yake.
# Faili zingine HAZIWEZI kuwa na API keys — zinachukua toka hapa tu.
# ==============================================================================

class API_KEYS:
    """
    Chanzo kikuu na pekee cha API keys zote za NanoBot AI.

    Jinsi ya kujaza:
      - Njia SALAMA: Weka kwenye environment variables (kwa production)
      - Njia ya haraka: Badilisha "YOUR_..." na token halisi hapa chini

    Angalia Sehemu 29 hapa chini kwa mwongozo kamili.
    """

    # ══════════════════════════════════════════════════════════════════════════
    # TOKEN 1 — HABARI ZA SOKO (Market News & Events — Chanzo #1)
    # ══════════════════════════════════════════════════════════════════════════
    # Mtumiaji: NewsAPI.org (https://newsapi.org) — API key yako
    # Mbadala:  Alpha Vantage, Polygon, Marketaux, n.k.
    # Bure:     NewsAPI ina tier ya bure (100 requests/siku)
    # Mipangilio zaidi: NEWS_CONFIG → api_1 hapa chini
    MARKET_NEWS_API_1   : str = os.getenv(
        "MARKET_NEWS_API_1",
        "YOUR_NEWS_API_1_TOKEN_HERE"
    )

    # ══════════════════════════════════════════════════════════════════════════
    # TOKEN 2 — HABARI ZA SOKO (Market News & Events — Chanzo #2 / Backup)
    # ══════════════════════════════════════════════════════════════════════════
    # Mtumiaji: Marketaux (https://marketaux.com) — AU TheNewsAPI, GNews
    # Inatumika: kama TOKEN_1 imeshindwa, au kwa cross-verification
    # Bure:     Marketaux ina tier ya bure (100 requests/siku)
    MARKET_NEWS_API_2   : str = os.getenv(
        "MARKET_NEWS_API_2",
        "YOUR_NEWS_API_2_TOKEN_HERE"
    )

    # ══════════════════════════════════════════════════════════════════════════
    # TOKEN 3 — DERIV BROKER API (Muunganisho wa moja kwa moja)
    # ══════════════════════════════════════════════════════════════════════════
    # Inatumika TU kama DERIV_API_ENABLED = True (angalia hapa chini)
    # Pata token yako: https://app.deriv.com/account/api-token
    # Ruhusa zinazohitajika: Read + Trade (kama unataka live trading)
    DERIV_API_TOKEN     : str = os.getenv(
        "DERIV_API_TOKEN",
        "YOUR_DERIV_API_TOKEN_HERE"
    )

    # ── Deriv App settings ────────────────────────────────────────────────────
    DERIV_APP_ID        : str = os.getenv("DERIV_APP_ID", "1089")
    DERIV_WS_URL        : str = "wss://ws.binaryws.com/websockets/v3"
    DERIV_REST_URL      : str = "https://api.deriv.com"

    # ── Exness MetaTrader 5 server ────────────────────────────────────────────
    # Tazama kwenye platform yako ya MT5 → Help → About
    EXNESS_MT5_SERVER   : str = os.getenv("EXNESS_MT5_SERVER", "Exness-MT5Real4")

    # ── Deriv MetaTrader 5 server ─────────────────────────────────────────────
    DERIV_MT5_SERVER    : str = os.getenv("DERIV_MT5_SERVER",  "Deriv-Server")

    # ── Alpha Vantage (Forex/Commodity data backup) ───────────────────────────
    # Bure: https://www.alphavantage.co/support/#api-key (500 requests/siku)
    ALPHA_VANTAGE       : str = os.getenv("ALPHA_VANTAGE_KEY", "")

    # ── CoinGecko (Crypto prices — free tier bila key) ────────────────────────
    COINGECKO           : str = os.getenv("COINGECKO_KEY", "")

    # ── Open Exchange Rates (Forex backup rates) ──────────────────────────────
    OPEN_EXCHANGE       : str = os.getenv("OPENEXCHANGE_KEY", "")

    # ── Twelve Data (backup OHLCV data) ──────────────────────────────────────
    TWELVE_DATA         : str = os.getenv("TWELVE_DATA_KEY", "")

    # ── Polygon.io (US market data backup) ───────────────────────────────────
    POLYGON             : str = os.getenv("POLYGON_KEY", "")

    # ── Telegram Bot (BotFather token) ────────────────────────────────────────
    # Fuata: @BotFather → /newbot → nakili token
    TELEGRAM_BOT_TOKEN  : str = os.getenv(
        "TELEGRAM_BOT_TOKEN",
        "YOUR_TELEGRAM_BOT_TOKEN_HERE"
    )
    TELEGRAM_CHAT_ID    : str = os.getenv(
        "TELEGRAM_CHAT_ID",
        "YOUR_TELEGRAM_CHAT_ID_HERE"
    )
    # Chat ID ya group (weka "" kama hutumii group)
    TELEGRAM_GROUP_ID   : str = os.getenv("TELEGRAM_GROUP_ID", "")

    # ── Helper methods ────────────────────────────────────────────────────────
    @classmethod
    def is_news_api_1_configured(cls) -> bool:
        """Angalia kama TOKEN_1 imewekwa."""
        return bool(cls.MARKET_NEWS_API_1) and not cls.MARKET_NEWS_API_1.startswith("YOUR_")

    @classmethod
    def is_news_api_2_configured(cls) -> bool:
        """Angalia kama TOKEN_2 imewekwa."""
        return bool(cls.MARKET_NEWS_API_2) and not cls.MARKET_NEWS_API_2.startswith("YOUR_")

    @classmethod
    def is_deriv_api_configured(cls) -> bool:
        """Angalia kama TOKEN_3 (Deriv) imewekwa."""
        return bool(cls.DERIV_API_TOKEN) and not cls.DERIV_API_TOKEN.startswith("YOUR_")

    @classmethod
    def is_telegram_configured(cls) -> bool:
        """Angalia kama Telegram imewekwa."""
        return (bool(cls.TELEGRAM_BOT_TOKEN) and
                not cls.TELEGRAM_BOT_TOKEN.startswith("YOUR_") and
                bool(cls.TELEGRAM_CHAT_ID) and
                not cls.TELEGRAM_CHAT_ID.startswith("YOUR_"))

    @classmethod
    def get_available_news_sources(cls) -> List[str]:
        """Pata orodha ya chanzo cha habari zilizowekwa."""
        sources = []
        if cls.is_news_api_1_configured():
            sources.append("MARKET_NEWS_API_1")
        if cls.is_news_api_2_configured():
            sources.append("MARKET_NEWS_API_2")
        if cls.ALPHA_VANTAGE:
            sources.append("ALPHA_VANTAGE")
        return sources

    @classmethod
    def summary(cls) -> Dict[str, Any]:
        """Pata muhtasari wa hali ya API keys."""
        return {
            "news_api_1"   : "✅ Imewekwa" if cls.is_news_api_1_configured() else "❌ Haijawekwa",
            "news_api_2"   : "✅ Imewekwa" if cls.is_news_api_2_configured() else "❌ Haijawekwa",
            "deriv_api"    : "✅ Imewekwa" if cls.is_deriv_api_configured()  else "❌ Haijawekwa",
            "alpha_vantage": "✅ Imewekwa" if cls.ALPHA_VANTAGE else "⚪ Haitumiki",
            "coingecko"    : "✅ Imewekwa" if cls.COINGECKO else "⚪ Free tier",
            "telegram"     : "✅ Imewekwa" if cls.is_telegram_configured()   else "❌ Haijawekwa",
            "news_sources" : cls.get_available_news_sources(),
        }


# ==============================================================================
# SEHEMU 4: DERIV API CONTROL — SWICHI YA MOJA KWA MOJA
# ==============================================================================
#
# DERIV_API_ENABLED:
#   True  = Tumia API ya Deriv WebSocket moja kwa moja kwa:
#             - Bei za real-time (tick by tick)
#             - Data ya OHLCV ya synthetic indices (V75, V90)
#             - Kutekeleza orders moja kwa moja kupitia WebSocket
#             INAHITAJI: API_KEYS.DERIV_API_TOKEN imewekwa
#
#   False = Tumia MetaTrader5 kama interface kwa Deriv:
#             - Bei na data kupitia MT5 terminal
#             - Orders kupitia MT5 (Deriv MT5 account)
#             INAHITAJI: ACCOUNT_2 credentials (LOGIN, PASSWORD, SERVER)
#
# USHAURI: Anza na False (MT5) — ni rahisi zaidi.
#          Badilisha True kama unataka V75/V90 real-time ticks
#          au kutekeleza orders moja kwa moja bila MT5 terminal.
# ==============================================================================

DERIV_API_ENABLED   : bool = False   # True = Direct API | False = MT5 interface

# ── Mipangilio ya kina ya Deriv API (inatumika tu kama DERIV_API_ENABLED=True) ─
DERIV_WS_RECONNECT_ATTEMPTS : int   = 10       # Jaribu kuunganika tena mara ngapi
DERIV_WS_RECONNECT_DELAY_SEC: float = 3.0      # Subiri sekunde ngapi kati ya majaribio
DERIV_WS_HEARTBEAT_SEC      : int   = 30       # Tuma ping kila sekunde ngapi
DERIV_WS_TIMEOUT_SEC        : int   = 20       # Timeout ya jibu (sekunde)
DERIV_WS_MAX_SUBSCRIPTIONS  : int   = 15       # Subscriptions nyingi zaidi kwa wakati mmoja
DERIV_USE_SANDBOX           : bool  = True     # True = demo, False = live production


# ==============================================================================
# SEHEMU 5: AKAUNTI YA KWANZA — EXNESS MT5 (BROKER 1)
# ==============================================================================
# Exness: broker wa Forex na Indices
# Symbols zake zina "m" mwishoni: XAUUSDm, BTCUSDm, nk.
# Inafanya kazi DAIMA kupitia MetaTrader 5 — haitegemei DERIV_API_ENABLED
# ==============================================================================

def _safe_int(val: str, default: int = 0) -> int:
    """Badilisha string kuwa int kwa usalama — haisimami kama ni maneno."""
    try:
        return int(val)
    except (ValueError, TypeError):
        return default

ACCOUNT_1: Dict[str, Any] = {
    # ── Udhibiti wa Akaunti (ON/OFF switch) ───────────────────────────────────
    "ENABLED"           : True,             # True = ON | False = OFF

    "NAME"              : "Exness_Account",
    "BROKER"            : "Exness",
    "ACCOUNT_TYPE"      : "MT5",            # MetaTrader 5 (daima)
    "INTERFACE"         : "MT5",            # Exness hutumia MT5 peke yake

    # ── Credentials za Akaunti ────────────────────────────────────────────────
    # Weka kwenye environment variables (inayopendekezwa):
    #   export EXNESS_LOGIN="12345678"
    #   export EXNESS_PASSWORD="nenosiri_lako"
    "LOGIN"             : _safe_int(os.getenv("EXNESS_LOGIN", "0")),
    "PASSWORD"          : os.getenv("EXNESS_PASSWORD", "YOUR_EXNESS_PASSWORD"),
    "SERVER"            : API_KEYS.EXNESS_MT5_SERVER,

    # ── Mipangilio ya Muunganisho ─────────────────────────────────────────────
    "TIMEOUT_SEC"       : 30,
    "RETRY_MAX"         : 5,
    "RETRY_DELAY_SEC"   : 3.0,
    "RECONNECT_DELAY"   : 10.0,
    "KEEPALIVE_INTERVAL": 60,               # Ping kila sekunde 60

    # ── Aina ya Akaunti ───────────────────────────────────────────────────────
    "IS_DEMO"           : True,             # True = Demo | False = Live
    "CURRENCY"          : "USD",
    "LEVERAGE"          : "1:500",

    # ── Symbols za Exness (zina "m" mwishoni) ────────────────────────────────
    "SYMBOLS"           : [
        "XAUUSDm",
        "BTCUSDm",
        "USTECHm",
        "US30m",
        "EURUSDm",
        "GBPUSDm",
        "USDJPYm",
    ],

    # ── Kikomo cha Positions ──────────────────────────────────────────────────
    "MAX_POSITIONS_TOTAL"       : 21,       # 3 per symbol × 7 symbols = 21
    "MAX_POSITIONS_PER_SYMBOL"  : 3,

    # ── Kikomo cha Hatari ─────────────────────────────────────────────────────
    "MAX_DAILY_LOSS_PCT"    : 0.05,         # 5% hasara ya siku → simama
    "MAX_TOTAL_DRAWDOWN"    : 0.20,         # 20% drawdown → simama kabisa
    "DAILY_PROFIT_TARGET"   : 0.05,         # 5% faida ya siku

    "NOTES"             : "Exness MT5 — Forex, Indices, Crypto symbols zenye m",
}


# ==============================================================================
# SEHEMU 6: AKAUNTI YA PILI — DERIV (BROKER 2)
# ==============================================================================
# Deriv: broker wa Synthetic Indices na Forex
# INTERFACE inategemea DERIV_API_ENABLED:
#   DERIV_API_ENABLED=False → Tumia MT5 (ACCOUNT_TYPE="MT5")
#   DERIV_API_ENABLED=True  → Tumia WebSocket API moja kwa moja
# ==============================================================================

ACCOUNT_2: Dict[str, Any] = {
    # ── Udhibiti wa Akaunti (ON/OFF switch) ───────────────────────────────────
    "ENABLED"           : True,             # True = ON | False = OFF

    "NAME"              : "Deriv_Account",
    "BROKER"            : "Deriv",
    "ACCOUNT_TYPE"      : "MT5",            # Aina ya akaunti kwenye Deriv

    # ── Interface inategemea DERIV_API_ENABLED ────────────────────────────────
    # Mfumo unaangalia DERIV_API_ENABLED wakati wa runtime na kuchagua:
    #   False → INTERFACE = "MT5"       (tumia terminal ya MT5)
    #   True  → INTERFACE = "WS_API"    (tumia WebSocket moja kwa moja)
    "INTERFACE"         : "WS_API" if DERIV_API_ENABLED else "MT5",

    # ── Credentials za MT5 (inatumika kama INTERFACE="MT5") ──────────────────
    # Weka kwenye environment variables:
    #   export DERIV_LOGIN="12345678"
    #   export DERIV_PASSWORD="nenosiri_lako"
    "LOGIN"             : _safe_int(os.getenv("DERIV_LOGIN", "0")),
    "PASSWORD"          : os.getenv("DERIV_PASSWORD", "YOUR_DERIV_PASSWORD"),
    "SERVER"            : API_KEYS.DERIV_MT5_SERVER,

    # ── API WebSocket credentials (inatumika kama INTERFACE="WS_API") ─────────
    "API_TOKEN"         : API_KEYS.DERIV_API_TOKEN,
    "APP_ID"            : API_KEYS.DERIV_APP_ID,
    "WS_URL"            : API_KEYS.DERIV_WS_URL,
    "REST_URL"          : API_KEYS.DERIV_REST_URL,

    # ── Mipangilio ya Muunganisho ─────────────────────────────────────────────
    "TIMEOUT_SEC"       : 30,
    "RETRY_MAX"         : 5,
    "RETRY_DELAY_SEC"   : 3.0,
    "RECONNECT_DELAY"   : 10.0,
    "KEEPALIVE_INTERVAL": 60,

    # ── Aina ya Akaunti ───────────────────────────────────────────────────────
    "IS_DEMO"           : True,             # True = Demo | False = Live
    "CURRENCY"          : "USD",
    "LEVERAGE"          : "1:500",

    # ── Symbols za Deriv ─────────────────────────────────────────────────────
    "SYMBOLS"           : [
        "XAUUSD",
        "BTCUSD",
        "USTECH",
        "US30",
        "EURUSD",
        "GBPUSD",
        "USDJPY",
        "Volatility 75 Index",
        "Volatility 90 Index",
        "USOil",
    ],

    # ── Kikomo cha Positions ──────────────────────────────────────────────────
    "MAX_POSITIONS_TOTAL"       : 30,       # 3 per symbol × 10 symbols = 30
    "MAX_POSITIONS_PER_SYMBOL"  : 3,

    # ── Kikomo cha Hatari ─────────────────────────────────────────────────────
    "MAX_DAILY_LOSS_PCT"    : 0.05,
    "MAX_TOTAL_DRAWDOWN"    : 0.20,
    "DAILY_PROFIT_TARGET"   : 0.05,

    # ── Deriv WebSocket Symbol Mapping ────────────────────────────────────────
    # Ramani ya symbols za MT5 → WebSocket API symbols
    "WS_SYMBOL_MAP"     : {
        "Volatility 75 Index" : "R_75",
        "Volatility 90 Index" : "R_90",
        "Volatility 10 Index" : "R_10",
        "Volatility 25 Index" : "R_25",
        "Volatility 50 Index" : "R_50",
        "Volatility 100 Index": "R_100",
        "Crash 500 Index"     : "CRASH500",
        "Boom 500 Index"      : "BOOM500",
        "Step Index"          : "STPIDX",
        "XAUUSD"              : "frxXAUUSD",
        "BTCUSD"              : "cryBTCUSD",
        "EURUSD"              : "frxEURUSD",
        "GBPUSD"              : "frxGBPUSD",
        "USDJPY"              : "frxUSDJPY",
        "USTECH"              : "OTC_NDX",
        "US30"                : "OTC_DJI",
        "USOil"               : "OTC_USOIL",
    },

    "NOTES": (
        "Deriv — Synthetic Indices, Forex, Commodities. "
        "Interface: " + ("WS_API (moja kwa moja)" if DERIV_API_ENABLED else "MT5 (kupitia terminal)")
    ),
}


# ==============================================================================
# SEHEMU 7: TELEGRAM CONFIGURATION
# ==============================================================================

TELEGRAM_CONFIG: Dict[str, Any] = {
    # ── Swichi Kuu (ON/OFF) ───────────────────────────────────────────────────
    "ENABLED"               : False,        # True = Tuma messages | False = Kimya

    # ── Credentials (zinatoka API_KEYS tu) ────────────────────────────────────
    "BOT_TOKEN"             : API_KEYS.TELEGRAM_BOT_TOKEN,
    "CHAT_ID"               : API_KEYS.TELEGRAM_CHAT_ID,
    "GROUP_ID"              : API_KEYS.TELEGRAM_GROUP_ID,

    # ── Aina za Messages ──────────────────────────────────────────────────────
    "SEND_TRADE_SIGNALS"    : True,
    "SEND_TRADE_OPEN"       : True,
    "SEND_TRADE_CLOSE"      : True,
    "SEND_TRADE_MODIFY"     : True,
    "SEND_DAILY_REPORT"     : True,
    "SEND_WEEKLY_REPORT"    : True,
    "SEND_RISK_ALERTS"      : True,
    "SEND_DRAWDOWN_ALERTS"  : True,
    "SEND_NEWS_ALERTS"      : True,
    "SEND_SESSION_START"    : False,
    "SEND_ERROR_ALERTS"     : True,
    "SEND_HEARTBEAT"        : False,
    "SEND_API_STATUS"       : True,         # MPYA: taarifa za hali ya API

    # ── Mipangilio ya Kutuma ──────────────────────────────────────────────────
    "TIMEOUT_SEC"           : 10,
    "RETRY_MAX"             : 3,
    "RETRY_DELAY_SEC"       : 2.0,
    "RATE_LIMIT_PER_MIN"    : 20,
    "MAX_MESSAGE_LENGTH"    : 4096,

    # ── Viwango vya Alert ─────────────────────────────────────────────────────
    "MIN_CONFIDENCE_TO_ALERT"   : 0.60,
    "DRAWDOWN_ALERT_THRESHOLD"  : 0.05,
    "PROFIT_ALERT_THRESHOLD"    : 0.03,

    # ── Format ya Messages ────────────────────────────────────────────────────
    "USE_MARKDOWN"          : True,
    "USE_EMOJIS"            : True,
    "PARSE_MODE"            : "Markdown",

    # ── Ratiba ya Ripoti ──────────────────────────────────────────────────────
    "DAILY_REPORT_HOUR_UTC" : 21,
    "WEEKLY_REPORT_DAY"     : 6,
    "HEARTBEAT_INTERVAL_MIN": 60,

    # ── API URLs ──────────────────────────────────────────────────────────────
    "API_URL"               : "https://api.telegram.org/bot{token}/{method}",
    "SEND_MESSAGE_ENDPOINT" : "sendMessage",
    "SEND_PHOTO_ENDPOINT"   : "sendPhoto",
    "SEND_DOCUMENT_ENDPOINT": "sendDocument",
}

# ── Telegram Message Templates ────────────────────────────────────────────────
TELEGRAM_TEMPLATES: Dict[str, str] = {
    "SIGNAL_BUY": (
        "🤖 *NANOBOT AI — BUY SIGNAL*\n"
        "─────────────────────────\n"
        "📊 Symbol  : `{symbol}`\n"
        "🏦 Broker  : `{broker}`\n"
        "📈 Direction : *BUY*\n"
        "💰 Entry   : `{entry}`\n"
        "🛡️ Stop Loss : `{sl}`\n"
        "🎯 Take Profit: `{tp}`\n"
        "📦 Lot Size : `{lot}`\n"
        "🔮 Confidence: `{confidence:.1f}%`\n"
        "⏱️ Mode    : `{trade_mode}`\n"
        "🕐 Session : `{session}`\n"
        "📡 Data Via: `{data_source}`\n"
        "📅 Time    : `{time} UTC`\n"
        "─────────────────────────\n"
        "⚠️ _Usitegemee 100% — Uchambuzi wako ni muhimu_"
    ),
    "SIGNAL_SELL": (
        "🤖 *NANOBOT AI — SELL SIGNAL*\n"
        "─────────────────────────\n"
        "📊 Symbol  : `{symbol}`\n"
        "🏦 Broker  : `{broker}`\n"
        "📉 Direction : *SELL*\n"
        "💰 Entry   : `{entry}`\n"
        "🛡️ Stop Loss : `{sl}`\n"
        "🎯 Take Profit: `{tp}`\n"
        "📦 Lot Size : `{lot}`\n"
        "🔮 Confidence: `{confidence:.1f}%`\n"
        "⏱️ Mode    : `{trade_mode}`\n"
        "🕐 Session : `{session}`\n"
        "📡 Data Via: `{data_source}`\n"
        "📅 Time    : `{time} UTC`\n"
        "─────────────────────────\n"
        "⚠️ _Usitegemee 100% — Uchambuzi wako ni muhimu_"
    ),
    "TRADE_OPENED": (
        "✅ *BIASHARA IMEFUNGULIWA*\n"
        "─────────────────────────\n"
        "🏷️ Ticket  : `#{ticket}`\n"
        "📊 Symbol  : `{symbol}`\n"
        "🏦 Broker  : `{broker}`\n"
        "📈 Aina    : `{order_type}`\n"
        "💰 Bei     : `{open_price}`\n"
        "🛡️ SL      : `{sl}`\n"
        "🎯 TP      : `{tp}`\n"
        "📦 Lot     : `{lot}`\n"
        "💵 Risk    : `${risk_usd:.2f}`\n"
        "📡 Via     : `{interface}`\n"
        "📅 Wakati  : `{time} UTC`"
    ),
    "TRADE_CLOSED": (
        "🔒 *BIASHARA IMEFUNGWA*\n"
        "─────────────────────────\n"
        "🏷️ Ticket  : `#{ticket}`\n"
        "📊 Symbol  : `{symbol}`\n"
        "📈 Aina    : `{order_type}`\n"
        "💰 Bei ya Kufunga: `{close_price}`\n"
        "💵 P/L     : `{pnl_emoji} ${pnl:.2f}`\n"
        "📊 Pips    : `{pips:+.1f} pips`\n"
        "⏱️ Muda    : `{duration}`\n"
        "📅 Wakati  : `{time} UTC`"
    ),
    "TRADE_MODIFIED": (
        "✏️ *BIASHARA IMEBADILISHWA*\n"
        "─────────────────────────\n"
        "🏷️ Ticket  : `#{ticket}`\n"
        "📊 Symbol  : `{symbol}`\n"
        "🛡️ SL Mpya : `{new_sl}`\n"
        "🎯 TP Mpya : `{new_tp}`\n"
        "📋 Sababu  : `{reason}`"
    ),
    "DAILY_REPORT": (
        "📊 *RIPOTI YA SIKU — NANOBOT AI*\n"
        "═══════════════════════════\n"
        "📅 Tarehe    : `{date}`\n"
        "─────────────────────────\n"
        "💰 Balance   : `${balance:.2f}`\n"
        "📈 Equity    : `${equity:.2f}`\n"
        "💵 P/L Leo   : `{pnl_emoji} ${daily_pnl:.2f} ({daily_pct:+.2f}%)`\n"
        "📉 Drawdown  : `{drawdown:.2f}%`\n"
        "─────────────────────────\n"
        "✅ Ushindi   : `{wins}` biashara\n"
        "❌ Hasara    : `{losses}` biashara\n"
        "📊 Win Rate  : `{win_rate:.1f}%`\n"
        "⚡ Profit Factor: `{profit_factor:.2f}`\n"
        "─────────────────────────\n"
        "🤖 Exness (MT5) : `{acc1_status}`\n"
        "🤖 Deriv ({interface}) : `{acc2_status}`\n"
        "📡 News API 1: `{news1_status}`\n"
        "📡 News API 2: `{news2_status}`\n"
        "═══════════════════════════"
    ),
    "RISK_ALERT": (
        "⚠️ *TAHADHARI YA HATARI*\n"
        "─────────────────────────\n"
        "🚨 Aina  : `{alert_type}`\n"
        "📊 Thamani: `{value}`\n"
        "🏦 Akaunti: `{account}`\n"
        "📋 Maelezo: {message}\n"
        "🕐 Wakati : `{time} UTC`"
    ),
    "EMERGENCY_STOP": (
        "🚨🚨🚨 *EMERGENCY STOP IMEWASHWA* 🚨🚨🚨\n"
        "─────────────────────────────────\n"
        "❌ Mfumo umesimamishwa moja kwa moja\n"
        "📊 Sababu     : `{reason}`\n"
        "📉 Drawdown   : `{drawdown:.2f}%`\n"
        "💰 Balance    : `${balance:.2f}`\n"
        "🕐 Wakati     : `{time} UTC`\n"
        "─────────────────────────────────\n"
        "🔧 _Angalia akaunti yako mara moja_"
    ),
    "HEARTBEAT": (
        "💓 *NANOBOT AI — MAISHA* `{time} UTC`\n"
        "Mfumo unafanya kazi vizuri ✅\n"
        "Exness: `{acc1}` | Deriv ({interface}): `{acc2}`\n"
        "News API 1: `{news1}` | News API 2: `{news2}`"
    ),
    "NEWS_ALERT": (
        "📰 *HABARI MUHIMU ZA SOKO*\n"
        "─────────────────────────\n"
        "🌍 Nchi    : `{country}`\n"
        "📋 Habari  : *{title}*\n"
        "⚡ Nguvu   : `{impact}`\n"
        "🕐 Wakati  : `{time} UTC`\n"
        "📊 Expected: `{expected}`\n"
        "📊 Previous: `{previous}`\n"
        "📡 Chanzo  : `{source}`\n"
        "─────────────────────────\n"
        "⏸️ _Epuka biashara dakika {no_trade_mins} kabla na baada_"
    ),
    "API_STATUS_ALERT": (
        "📡 *HALI YA API*\n"
        "─────────────────────────\n"
        "📰 News API 1: `{news1_status}`\n"
        "📰 News API 2: `{news2_status}`\n"
        "🔌 Deriv API: `{deriv_status}`\n"
        "📊 Data chanzo: `{data_source}`\n"
        "🕐 Wakati : `{time} UTC`"
    ),
}


# ==============================================================================
# SEHEMU 8: API CONFIGURATION — VYANZO VYA DATA (IMEBORESHWA)
# ==============================================================================

API_CONFIG: Dict[str, Any] = {

    # ── NEWS API 1 (Market News & Economic Events — Primary) ─────────────────
    # TOKEN: API_KEYS.MARKET_NEWS_API_1
    # Provider inayopendekezwa: NewsAPI.org
    "market_news_1": {
        "enabled"       : API_KEYS.is_news_api_1_configured(),
        "api_key"       : API_KEYS.MARKET_NEWS_API_1,
        "provider"      : "newsapi",           # newsapi | alphavantage | polygon
        "base_url"      : "https://newsapi.org/v2",
        "rate_limit_rpm": 10,
        "timeout_sec"   : 10,
        "retry_max"     : 3,
        "retry_delay"   : 2.0,
        "cache_ttl_sec" : 900,                 # Cache habari kwa dakika 15
        "endpoints"     : {
            "everything"    : "/everything",
            "top_headlines" : "/top-headlines",
            "sources"       : "/sources",
        },
        "notes"         : "Primary news source — NFP, FOMC, CPI, GDP, habari za soko",
    },

    # ── NEWS API 2 (Market News & Economic Events — Backup/Verification) ─────
    # TOKEN: API_KEYS.MARKET_NEWS_API_2
    # Provider inayopendekezwa: Marketaux.com (bure, rahisi)
    "market_news_2": {
        "enabled"       : API_KEYS.is_news_api_2_configured(),
        "api_key"       : API_KEYS.MARKET_NEWS_API_2,
        "provider"      : "marketaux",         # marketaux | thenewsapi | gnews
        "base_url"      : "https://api.marketaux.com/v1",
        "rate_limit_rpm": 10,
        "timeout_sec"   : 10,
        "retry_max"     : 3,
        "retry_delay"   : 2.0,
        "cache_ttl_sec" : 900,
        "endpoints"     : {
            "news"          : "/news/all",
            "similar"       : "/news/similar",
            "uuid"          : "/news/uuid",
        },
        "notes"         : "Backup news source — cross-verification, habari mbadala",
    },

    # ── Deriv WebSocket API (inatumika tu kama DERIV_API_ENABLED=True) ────────
    "deriv": {
        "enabled"           : DERIV_API_ENABLED,
        "api_key"           : API_KEYS.DERIV_API_TOKEN,
        "app_id"            : API_KEYS.DERIV_APP_ID,
        "ws_url"            : API_KEYS.DERIV_WS_URL,
        "rest_url"          : API_KEYS.DERIV_REST_URL,
        "timeout_sec"       : DERIV_WS_TIMEOUT_SEC,
        "retry_max"         : DERIV_WS_RECONNECT_ATTEMPTS,
        "retry_delay"       : DERIV_WS_RECONNECT_DELAY_SEC,
        "ping_interval"     : DERIV_WS_HEARTBEAT_SEC,
        "max_subscriptions" : DERIV_WS_MAX_SUBSCRIPTIONS,
        "use_sandbox"       : DERIV_USE_SANDBOX,
        "notes"             : (
            "AKTIF: Deriv WebSocket API moja kwa moja"
            if DERIV_API_ENABLED else
            "IMEZIMWA: Inatumia MT5 badala yake"
        ),
        "synthetic_symbols" : {
            "Volatility 75 Index"  : "R_75",
            "Volatility 90 Index"  : "R_90",
            "Volatility 10 Index"  : "R_10",
            "Volatility 25 Index"  : "R_25",
            "Volatility 50 Index"  : "R_50",
            "Volatility 100 Index" : "R_100",
            "Crash 500 Index"      : "CRASH500",
            "Boom 500 Index"       : "BOOM500",
            "Step Index"           : "STPIDX",
        },
    },

    # ── yfinance (Chanzo kikuu cha OHLCV — bure kabisa) ───────────────────────
    "yfinance": {
        "enabled"       : True,
        "timeout_sec"   : 15,
        "retry_max"     : 3,
        "retry_delay"   : 1.0,
        "auto_adjust"   : True,
        "valid_intervals": [
            "1m", "2m", "5m", "15m", "30m",
            "60m", "90m", "1h", "4h",
            "1d", "5d", "1wk", "1mo", "3mo"
        ],
        "notes"         : "Chanzo kikuu cha OHLCV — bure, halisi, kuaminika",
    },

    # ── CoinGecko (Crypto prices) ─────────────────────────────────────────────
    "coingecko": {
        "enabled"       : True,
        "api_key"       : API_KEYS.COINGECKO,
        "base_url"      : "https://api.coingecko.com/api/v3",
        "rate_limit_rpm": 10,
        "timeout_sec"   : 10,
        "retry_max"     : 3,
        "retry_delay"   : 3.0,
        "endpoints"     : {
            "price"         : "/simple/price",
            "market"        : "/coins/markets",
            "historical"    : "/coins/{id}/market_chart",
            "ohlc"          : "/coins/{id}/ohlc",
        },
        "symbol_map": {
            "BTCUSD"   : "bitcoin",
            "BTCUSDm"  : "bitcoin",
            "ETHUSD"   : "ethereum",
        },
        "notes"         : "Crypto prices — free tier inafanya kazi bila key",
    },

    # ── Alpha Vantage (Forex/Commodity backup) ────────────────────────────────
    "alpha_vantage": {
        "enabled"       : bool(API_KEYS.ALPHA_VANTAGE),
        "api_key"       : API_KEYS.ALPHA_VANTAGE,
        "base_url"      : "https://www.alphavantage.co/query",
        "rate_limit_rpm": 5,
        "timeout_sec"   : 12,
        "retry_max"     : 3,
        "retry_delay"   : 2.0,
        "endpoints"     : {
            "forex_realtime" : "CURRENCY_EXCHANGE_RATE",
            "forex_intraday" : "FX_INTRADAY",
            "forex_daily"    : "FX_DAILY",
            "global_quote"   : "GLOBAL_QUOTE",
            "rsi"            : "RSI",
            "macd"           : "MACD",
            "atr"            : "ATR",
        },
        "notes"         : "Backup ya forex na commodities — inahitaji API key",
    },

    # ── Open Exchange Rates (Currency rates backup) ───────────────────────────
    "openexchange": {
        "enabled"       : bool(API_KEYS.OPEN_EXCHANGE),
        "api_key"       : API_KEYS.OPEN_EXCHANGE,
        "base_url"      : "https://openexchangerates.org/api",
        "rate_limit_rpm": 10,
        "timeout_sec"   : 10,
        "notes"         : "Backup ya exchange rates",
    },

    # ── Cache Settings ────────────────────────────────────────────────────────
    "cache": {
        "enabled"           : True,
        "price_ttl_sec"     : 5,
        "analysis_ttl_sec"  : 60,
        "daily_ttl_sec"     : 3600,
        "news_ttl_sec"      : 900,
        "spread_ttl_sec"    : 10,
        "cache_dir"         : CACHE_DIR,
        "max_entries"       : 10000,
        "cleanup_interval_min": 30,
    },
}


# ==============================================================================
# SEHEMU 9: DATA SOURCE PRIORITY — MPANGILIO WA KUCHAGUA CHANZO CHA DATA
# ==============================================================================
# Mfumo unafuata mpangilio huu kwa kila aina ya data.
# Kama chanzo cha kwanza kimeshindwa, unajaribu kinachofuata.
# ==============================================================================

DATA_SOURCE_PRIORITY: Dict[str, List[str]] = {
    # Bei za Forex (EURUSD, GBPUSD, USDJPY, nk.)
    "forex_price"           : ["yfinance", "alpha_vantage", "openexchange"],

    # Bei za Commodity (Gold, Oil)
    "commodity_price"       : ["yfinance", "alpha_vantage"],

    # Bei za Crypto (BTC, ETH)
    "crypto_price"          : ["yfinance", "coingecko"],

    # Bei za Indices (NASDAQ, DJI)
    "index_price"           : ["yfinance", "alpha_vantage"],

    # Bei za Synthetic (V75, V90) — Deriv peke yake
    "synthetic_price"       : ["deriv_ws", "yfinance"],   # yfinance kama fallback ya testing

    # OHLCV data kwa uchambuzi wa kiufundi
    "ohlcv"                 : ["yfinance", "alpha_vantage"],

    # Habari za soko — tokens 2 zote
    "market_news"           : ["market_news_1", "market_news_2"],

    # Data ya akaunti (balance, positions)
    "account_data"          : ["mt5"],                    # MT5 daima

    # Execution ya orders
    "order_execution"       : ["mt5", "deriv_ws"],        # MT5 kwanza, Deriv WebSocket kama DERIV_API_ENABLED
}


# ==============================================================================
# SEHEMU 10: SYMBOL REGISTRY — EXNESS SYMBOLS (7 SYMBOLS)
# ==============================================================================

EXNESS_SYMBOLS: Dict[str, Dict[str, Any]] = {

    "XAUUSDm": {
        "display_name"          : "Gold / US Dollar (Exness)",
        "broker"                : "EXNESS",
        "category"              : "commodity",
        "base_currency"         : "XAU",
        "quote_currency"        : "USD",
        "pip_size"              : 0.1,
        "pip_digits"            : 2,
        "point_size"            : 0.01,
        "digits"                : 2,
        "contract_size"         : 100,
        "pip_value_per_lot"     : 10.0,
        "min_lot"               : 0.001,
        "max_lot"               : 5.0,
        "lot_step"              : 0.001,
        "spread_max_pips"       : 3.0,
        "spread_typical_pips"   : 1.5,
        "default_sl_pips"       : 150,
        "default_tp_pips"       : 300,
        "sl_atr_multiplier"     : 1.2,
        "tp_rr_ratio"           : 2.0,
        "trailing_pips"         : 100,
        "trailing_step_pips"    : 10,
        "breakeven_pips"        : 75,
        "partial_close_pips"    : 150,
        "is_jpy_pair"           : False,
        "is_crypto"             : False,
        "is_synthetic"          : False,
        "is_commodity"          : True,
        "is_24h"                : True,
        "trading_hours_utc"     : (0, 23),
        "optimal_sessions"      : ["LONDON", "NEW_YORK", "OVERLAP"],
        "avoid_sessions"        : ["ASIA", "OFF_PEAK"],
        "volatility_profile"    : "medium",
        "volatility_rank"       : 5,
        "margin_pct"            : 0.5,
        "swap_long"             : -5.5,
        "swap_short"            : 1.2,
        "correlated_with"       : ["XAUUSDm", "XAUUSD"],
        "inverse_corr"          : ["DXY", "USDJPYm"],
        "yfinance_ticker"       : "GC=F",
        "alpha_vantage_ticker"  : "XAU",
        "priority"              : 1,
        "signal_min_confidence" : 0.62,
        "max_positions"         : 3,
        "magic_number"          : 202601,
        "tags"                  : ["safe_haven", "commodity", "precious_metal", "gold"],
        "description"           : "Dhahabu dhidi ya Dola (Exness) — ishara za nguvu kubwa",
        "news_keywords"         : ["gold", "XAU", "precious metals", "safe haven", "Fed"],
        "trading_modes_allowed" : ["SCALPING", "INTRADAY", "SWING", "LONG"],
        "scalp_min_pips"        : 8,
        "intraday_min_pips"     : 50,
        "swing_min_pips"        : 150,
        "long_min_pips"         : 300,
    },

    "BTCUSDm": {
        "display_name"          : "Bitcoin / US Dollar (Exness)",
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
        "min_lot"               : 0.001,
        "max_lot"               : 2.0,
        "lot_step"              : 0.001,
        "spread_max_pips"       : 60.0,
        "spread_typical_pips"   : 30.0,
        "default_sl_pips"       : 500,
        "default_tp_pips"       : 1000,
        "sl_atr_multiplier"     : 1.5,
        "tp_rr_ratio"           : 2.0,
        "trailing_pips"         : 300,
        "trailing_step_pips"    : 30,
        "breakeven_pips"        : 250,
        "partial_close_pips"    : 500,
        "is_jpy_pair"           : False,
        "is_crypto"             : True,
        "is_synthetic"          : False,
        "is_commodity"          : False,
        "is_24h"                : True,
        "trading_hours_utc"     : (0, 23),
        "optimal_sessions"      : ["ALL"],
        "avoid_sessions"        : [],
        "volatility_profile"    : "extreme",
        "volatility_rank"       : 10,
        "margin_pct"            : 20.0,
        "swap_long"             : 0.0,
        "swap_short"            : 0.0,
        "correlated_with"       : ["BTCUSDm", "BTCUSD"],
        "inverse_corr"          : [],
        "yfinance_ticker"       : "BTC-USD",
        "coingecko_id"          : "bitcoin",
        "priority"              : 2,
        "signal_min_confidence" : 0.68,
        "max_positions"         : 2,
        "magic_number"          : 202602,
        "tags"                  : ["crypto", "bitcoin", "volatile", "digital_asset"],
        "description"           : "Bitcoin (Exness) — volatility ya juu sana, hatari ya juu",
        "news_keywords"         : ["bitcoin", "BTC", "crypto", "blockchain", "halving"],
        "trading_modes_allowed" : ["INTRADAY", "SWING", "LONG"],
        "scalp_min_pips"        : 50,
        "intraday_min_pips"     : 200,
        "swing_min_pips"        : 500,
        "long_min_pips"         : 1000,
    },

    "USTECHm": {
        "display_name"          : "NASDAQ 100 / USTECH (Exness)",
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
        "min_lot"               : 0.001,
        "max_lot"               : 5.0,
        "lot_step"              : 0.001,
        "spread_max_pips"       : 3.0,
        "spread_typical_pips"   : 1.8,
        "default_sl_pips"       : 200,
        "default_tp_pips"       : 400,
        "sl_atr_multiplier"     : 1.0,
        "tp_rr_ratio"           : 2.0,
        "trailing_pips"         : 150,
        "trailing_step_pips"    : 15,
        "breakeven_pips"        : 100,
        "partial_close_pips"    : 200,
        "is_jpy_pair"           : False,
        "is_crypto"             : False,
        "is_synthetic"          : False,
        "is_commodity"          : False,
        "is_24h"                : False,
        "trading_hours_utc"     : (13, 22),
        "optimal_sessions"      : ["NEW_YORK", "OVERLAP"],
        "avoid_sessions"        : ["ASIA", "OFF_PEAK"],
        "volatility_profile"    : "high",
        "volatility_rank"       : 7,
        "margin_pct"            : 1.0,
        "swap_long"             : -2.0,
        "swap_short"            : -1.0,
        "correlated_with"       : ["USTECHm", "US30m", "USTECH", "US30"],
        "inverse_corr"          : [],
        "yfinance_ticker"       : "NQ=F",
        "alpha_vantage_ticker"  : "NDX",
        "priority"              : 2,
        "signal_min_confidence" : 0.62,
        "max_positions"         : 3,
        "magic_number"          : 202603,
        "tags"                  : ["index", "nasdaq", "tech", "us_market"],
        "description"           : "NASDAQ 100 (Exness) — index ya teknolojia ya Marekani",
        "news_keywords"         : ["nasdaq", "tech stocks", "FAANG", "US market", "Fed"],
        "trading_modes_allowed" : ["INTRADAY", "SWING", "LONG"],
        "scalp_min_pips"        : 20,
        "intraday_min_pips"     : 100,
        "swing_min_pips"        : 300,
        "long_min_pips"         : 500,
    },

    "US30m": {
        "display_name"          : "Dow Jones Industrial Average (Exness)",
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
        "min_lot"               : 0.001,
        "max_lot"               : 5.0,
        "lot_step"              : 0.001,
        "spread_max_pips"       : 5.0,
        "spread_typical_pips"   : 2.5,
        "default_sl_pips"       : 200,
        "default_tp_pips"       : 400,
        "sl_atr_multiplier"     : 1.0,
        "tp_rr_ratio"           : 2.0,
        "trailing_pips"         : 150,
        "trailing_step_pips"    : 15,
        "breakeven_pips"        : 100,
        "partial_close_pips"    : 200,
        "is_jpy_pair"           : False,
        "is_crypto"             : False,
        "is_synthetic"          : False,
        "is_commodity"          : False,
        "is_24h"                : False,
        "trading_hours_utc"     : (13, 22),
        "optimal_sessions"      : ["NEW_YORK", "OVERLAP"],
        "avoid_sessions"        : ["ASIA", "OFF_PEAK"],
        "volatility_profile"    : "medium",
        "volatility_rank"       : 6,
        "margin_pct"            : 1.0,
        "swap_long"             : -1.5,
        "swap_short"            : -0.8,
        "correlated_with"       : ["US30m", "USTECHm", "US30", "USTECH"],
        "inverse_corr"          : [],
        "yfinance_ticker"       : "YM=F",
        "alpha_vantage_ticker"  : "DJI",
        "priority"              : 3,
        "signal_min_confidence" : 0.60,
        "max_positions"         : 3,
        "magic_number"          : 202604,
        "tags"                  : ["index", "dow", "us_market", "blue_chip"],
        "description"           : "Dow Jones (Exness) — index ya makampuni makubwa ya Marekani",
        "news_keywords"         : ["dow jones", "US30", "blue chips", "industrial"],
        "trading_modes_allowed" : ["INTRADAY", "SWING", "LONG"],
        "scalp_min_pips"        : 20,
        "intraday_min_pips"     : 100,
        "swing_min_pips"        : 300,
        "long_min_pips"         : 500,
    },

    "EURUSDm": {
        "display_name"          : "Euro / US Dollar (Exness)",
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
        "min_lot"               : 0.001,
        "max_lot"               : 5.0,
        "lot_step"              : 0.001,
        "spread_max_pips"       : 2.0,
        "spread_typical_pips"   : 0.8,
        "default_sl_pips"       : 150,
        "default_tp_pips"       : 300,
        "sl_atr_multiplier"     : 1.0,
        "tp_rr_ratio"           : 2.0,
        "trailing_pips"         : 100,
        "trailing_step_pips"    : 5,
        "breakeven_pips"        : 50,
        "partial_close_pips"    : 100,
        "is_jpy_pair"           : False,
        "is_crypto"             : False,
        "is_synthetic"          : False,
        "is_commodity"          : False,
        "is_24h"                : True,
        "trading_hours_utc"     : (0, 23),
        "optimal_sessions"      : ["LONDON", "NEW_YORK", "OVERLAP"],
        "avoid_sessions"        : ["ASIA", "OFF_PEAK"],
        "volatility_profile"    : "low",
        "volatility_rank"       : 3,
        "margin_pct"            : 0.2,
        "swap_long"             : -3.5,
        "swap_short"            : 0.5,
        "correlated_with"       : ["EURUSDm", "GBPUSDm", "EURUSD", "GBPUSD"],
        "inverse_corr"          : ["USDJPYm", "DXY"],
        "yfinance_ticker"       : "EURUSD=X",
        "alpha_vantage_ticker"  : "EUR",
        "priority"              : 1,
        "signal_min_confidence" : 0.58,
        "max_positions"         : 3,
        "magic_number"          : 202605,
        "tags"                  : ["forex", "major", "eur_usd", "european"],
        "description"           : "Euro dhidi ya Dola (Exness) — jozi kuu ya forex duniani",
        "news_keywords"         : ["ECB", "euro", "eurozone", "EUR/USD", "European"],
        "trading_modes_allowed" : ["SCALPING", "INTRADAY", "SWING"],
        "scalp_min_pips"        : 5,
        "intraday_min_pips"     : 30,
        "swing_min_pips"        : 80,
        "long_min_pips"         : 150,
    },

    "GBPUSDm": {
        "display_name"          : "British Pound / US Dollar (Exness)",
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
        "min_lot"               : 0.001,
        "max_lot"               : 5.0,
        "lot_step"              : 0.001,
        "spread_max_pips"       : 3.0,
        "spread_typical_pips"   : 1.2,
        "default_sl_pips"       : 150,
        "default_tp_pips"       : 300,
        "sl_atr_multiplier"     : 1.1,
        "tp_rr_ratio"           : 2.0,
        "trailing_pips"         : 100,
        "trailing_step_pips"    : 5,
        "breakeven_pips"        : 50,
        "partial_close_pips"    : 100,
        "is_jpy_pair"           : False,
        "is_crypto"             : False,
        "is_synthetic"          : False,
        "is_commodity"          : False,
        "is_24h"                : True,
        "trading_hours_utc"     : (0, 23),
        "optimal_sessions"      : ["LONDON", "NEW_YORK", "OVERLAP"],
        "avoid_sessions"        : ["ASIA", "OFF_PEAK"],
        "volatility_profile"    : "medium",
        "volatility_rank"       : 5,
        "margin_pct"            : 0.2,
        "swap_long"             : -3.0,
        "swap_short"            : 1.0,
        "correlated_with"       : ["GBPUSDm", "EURUSDm", "GBPUSD", "EURUSD"],
        "inverse_corr"          : ["USDJPYm", "DXY"],
        "yfinance_ticker"       : "GBPUSD=X",
        "alpha_vantage_ticker"  : "GBP",
        "priority"              : 1,
        "signal_min_confidence" : 0.60,
        "max_positions"         : 3,
        "magic_number"          : 202606,
        "tags"                  : ["forex", "major", "cable", "gbp_usd"],
        "description"           : "Pauni (Exness) — jozi ya Cable yenye volatility ya kati",
        "news_keywords"         : ["BOE", "sterling", "pound", "GBP/USD", "UK economy"],
        "trading_modes_allowed" : ["SCALPING", "INTRADAY", "SWING"],
        "scalp_min_pips"        : 5,
        "intraday_min_pips"     : 30,
        "swing_min_pips"        : 80,
        "long_min_pips"         : 150,
    },

    "USDJPYm": {
        "display_name"          : "US Dollar / Japanese Yen (Exness)",
        "broker"                : "EXNESS",
        "category"              : "forex",
        "base_currency"         : "USD",
        "quote_currency"        : "JPY",
        "pip_size"              : 0.01,
        "pip_digits"            : 3,
        "point_size"            : 0.001,
        "digits"                : 3,
        "contract_size"         : 100_000,
        "pip_value_per_lot"     : 6.85,
        "min_lot"               : 0.001,
        "max_lot"               : 5.0,
        "lot_step"              : 0.001,
        "spread_max_pips"       : 2.0,
        "spread_typical_pips"   : 0.9,
        "default_sl_pips"       : 150,
        "default_tp_pips"       : 300,
        "sl_atr_multiplier"     : 1.0,
        "tp_rr_ratio"           : 2.0,
        "trailing_pips"         : 100,
        "trailing_step_pips"    : 5,
        "breakeven_pips"        : 50,
        "partial_close_pips"    : 100,
        "is_jpy_pair"           : True,
        "is_crypto"             : False,
        "is_synthetic"          : False,
        "is_commodity"          : False,
        "is_24h"                : True,
        "trading_hours_utc"     : (0, 23),
        "optimal_sessions"      : ["ASIA", "LONDON", "NEW_YORK"],
        "avoid_sessions"        : ["OFF_PEAK"],
        "volatility_profile"    : "low",
        "volatility_rank"       : 3,
        "margin_pct"            : 0.2,
        "swap_long"             : 3.5,
        "swap_short"            : -8.5,
        "correlated_with"       : ["USDJPYm", "USDJPY"],
        "inverse_corr"          : ["EURUSDm", "GBPUSDm", "XAUUSDm"],
        "yfinance_ticker"       : "USDJPY=X",
        "alpha_vantage_ticker"  : "JPY",
        "priority"              : 2,
        "signal_min_confidence" : 0.58,
        "max_positions"         : 3,
        "magic_number"          : 202607,
        "tags"                  : ["forex", "major", "jpy", "safe_haven", "yen"],
        "description"           : "Dola dhidi ya Yen (Exness) — jozi ya salama ya Asia",
        "news_keywords"         : ["BOJ", "yen", "Japan", "JPY", "USD/JPY", "intervention"],
        "trading_modes_allowed" : ["SCALPING", "INTRADAY", "SWING"],
        "scalp_min_pips"        : 5,
        "intraday_min_pips"     : 30,
        "swing_min_pips"        : 80,
        "long_min_pips"         : 150,
    },
}


# ==============================================================================
# SEHEMU 11: SYMBOL REGISTRY — DERIV SYMBOLS (10 SYMBOLS)
# ==============================================================================

DERIV_SYMBOLS: Dict[str, Dict[str, Any]] = {

    "XAUUSD": {
        "display_name"          : "Gold / US Dollar (Deriv)",
        "broker"                : "DERIV",
        "category"              : "commodity",
        "base_currency"         : "XAU",
        "quote_currency"        : "USD",
        "pip_size"              : 0.1,
        "pip_digits"            : 2,
        "point_size"            : 0.01,
        "digits"                : 2,
        "contract_size"         : 100,
        "pip_value_per_lot"     : 10.0,
        "min_lot"               : 0.001,
        "max_lot"               : 5.0,
        "lot_step"              : 0.001,
        "spread_max_pips"       : 4.0,
        "spread_typical_pips"   : 2.0,
        "default_sl_pips"       : 150,
        "default_tp_pips"       : 300,
        "sl_atr_multiplier"     : 1.2,
        "tp_rr_ratio"           : 2.0,
        "trailing_pips"         : 100,
        "trailing_step_pips"    : 10,
        "breakeven_pips"        : 75,
        "partial_close_pips"    : 150,
        "is_jpy_pair"           : False,
        "is_crypto"             : False,
        "is_synthetic"          : False,
        "is_commodity"          : True,
        "is_24h"                : True,
        "trading_hours_utc"     : (0, 23),
        "optimal_sessions"      : ["LONDON", "NEW_YORK", "OVERLAP"],
        "avoid_sessions"        : ["ASIA", "OFF_PEAK"],
        "volatility_profile"    : "medium",
        "volatility_rank"       : 5,
        "margin_pct"            : 0.5,
        "swap_long"             : -5.0,
        "swap_short"            : 1.0,
        "correlated_with"       : ["XAUUSD", "XAUUSDm"],
        "inverse_corr"          : ["DXY", "USDJPY"],
        "yfinance_ticker"       : "GC=F",
        "deriv_ws_symbol"       : "frxXAUUSD",
        "priority"              : 1,
        "signal_min_confidence" : 0.62,
        "max_positions"         : 3,
        "magic_number"          : 202611,
        "tags"                  : ["safe_haven", "commodity", "precious_metal", "gold"],
        "description"           : "Dhahabu dhidi ya Dola (Deriv)",
        "news_keywords"         : ["gold", "XAU", "precious metals", "safe haven"],
        "trading_modes_allowed" : ["SCALPING", "INTRADAY", "SWING", "LONG"],
        "scalp_min_pips"        : 8,
        "intraday_min_pips"     : 50,
        "swing_min_pips"        : 150,
        "long_min_pips"         : 300,
    },

    "BTCUSD": {
        "display_name"          : "Bitcoin / US Dollar (Deriv)",
        "broker"                : "DERIV",
        "category"              : "crypto",
        "base_currency"         : "BTC",
        "quote_currency"        : "USD",
        "pip_size"              : 1.0,
        "pip_digits"            : 2,
        "point_size"            : 0.01,
        "digits"                : 2,
        "contract_size"         : 1,
        "pip_value_per_lot"     : 1.0,
        "min_lot"               : 0.001,
        "max_lot"               : 2.0,
        "lot_step"              : 0.001,
        "spread_max_pips"       : 80.0,
        "spread_typical_pips"   : 40.0,
        "default_sl_pips"       : 500,
        "default_tp_pips"       : 1000,
        "sl_atr_multiplier"     : 1.5,
        "tp_rr_ratio"           : 2.0,
        "trailing_pips"         : 300,
        "trailing_step_pips"    : 30,
        "breakeven_pips"        : 250,
        "partial_close_pips"    : 500,
        "is_jpy_pair"           : False,
        "is_crypto"             : True,
        "is_synthetic"          : False,
        "is_commodity"          : False,
        "is_24h"                : True,
        "trading_hours_utc"     : (0, 23),
        "optimal_sessions"      : ["ALL"],
        "avoid_sessions"        : [],
        "volatility_profile"    : "extreme",
        "volatility_rank"       : 10,
        "margin_pct"            : 20.0,
        "swap_long"             : 0.0,
        "swap_short"            : 0.0,
        "correlated_with"       : ["BTCUSD", "BTCUSDm"],
        "inverse_corr"          : [],
        "yfinance_ticker"       : "BTC-USD",
        "coingecko_id"          : "bitcoin",
        "deriv_ws_symbol"       : "cryBTCUSD",
        "priority"              : 2,
        "signal_min_confidence" : 0.68,
        "max_positions"         : 2,
        "magic_number"          : 202612,
        "tags"                  : ["crypto", "bitcoin", "volatile", "digital_asset"],
        "description"           : "Bitcoin (Deriv) — volatility ya juu sana",
        "news_keywords"         : ["bitcoin", "BTC", "crypto", "blockchain"],
        "trading_modes_allowed" : ["INTRADAY", "SWING", "LONG"],
        "scalp_min_pips"        : 50,
        "intraday_min_pips"     : 200,
        "swing_min_pips"        : 500,
        "long_min_pips"         : 1000,
    },

    "USTECH": {
        "display_name"          : "NASDAQ 100 / USTECH (Deriv)",
        "broker"                : "DERIV",
        "category"              : "index",
        "base_currency"         : "USD",
        "quote_currency"        : "USD",
        "pip_size"              : 1.0,
        "pip_digits"            : 2,
        "point_size"            : 0.01,
        "digits"                : 2,
        "contract_size"         : 1,
        "pip_value_per_lot"     : 1.0,
        "min_lot"               : 0.001,
        "max_lot"               : 5.0,
        "lot_step"              : 0.001,
        "spread_max_pips"       : 4.0,
        "spread_typical_pips"   : 2.0,
        "default_sl_pips"       : 200,
        "default_tp_pips"       : 400,
        "sl_atr_multiplier"     : 1.0,
        "tp_rr_ratio"           : 2.0,
        "trailing_pips"         : 150,
        "trailing_step_pips"    : 15,
        "breakeven_pips"        : 100,
        "partial_close_pips"    : 200,
        "is_jpy_pair"           : False,
        "is_crypto"             : False,
        "is_synthetic"          : False,
        "is_commodity"          : False,
        "is_24h"                : False,
        "trading_hours_utc"     : (13, 22),
        "optimal_sessions"      : ["NEW_YORK", "OVERLAP"],
        "avoid_sessions"        : ["ASIA", "OFF_PEAK"],
        "volatility_profile"    : "high",
        "volatility_rank"       : 7,
        "margin_pct"            : 1.0,
        "swap_long"             : -2.2,
        "swap_short"            : -1.1,
        "correlated_with"       : ["USTECH", "USTECHm", "US30", "US30m"],
        "inverse_corr"          : [],
        "yfinance_ticker"       : "NQ=F",
        "deriv_ws_symbol"       : "OTC_NDX",
        "priority"              : 2,
        "signal_min_confidence" : 0.62,
        "max_positions"         : 3,
        "magic_number"          : 202613,
        "tags"                  : ["index", "nasdaq", "tech", "us_market"],
        "description"           : "NASDAQ 100 (Deriv) — index ya teknolojia ya Marekani",
        "news_keywords"         : ["nasdaq", "tech stocks", "FAANG", "NVDA", "AAPL"],
        "trading_modes_allowed" : ["INTRADAY", "SWING", "LONG"],
        "scalp_min_pips"        : 20,
        "intraday_min_pips"     : 100,
        "swing_min_pips"        : 300,
        "long_min_pips"         : 500,
    },

    "US30": {
        "display_name"          : "Dow Jones Industrial Average (Deriv)",
        "broker"                : "DERIV",
        "category"              : "index",
        "base_currency"         : "USD",
        "quote_currency"        : "USD",
        "pip_size"              : 1.0,
        "pip_digits"            : 2,
        "point_size"            : 0.01,
        "digits"                : 2,
        "contract_size"         : 1,
        "pip_value_per_lot"     : 1.0,
        "min_lot"               : 0.001,
        "max_lot"               : 5.0,
        "lot_step"              : 0.001,
        "spread_max_pips"       : 6.0,
        "spread_typical_pips"   : 3.0,
        "default_sl_pips"       : 200,
        "default_tp_pips"       : 400,
        "sl_atr_multiplier"     : 1.0,
        "tp_rr_ratio"           : 2.0,
        "trailing_pips"         : 150,
        "trailing_step_pips"    : 15,
        "breakeven_pips"        : 100,
        "partial_close_pips"    : 200,
        "is_jpy_pair"           : False,
        "is_crypto"             : False,
        "is_synthetic"          : False,
        "is_commodity"          : False,
        "is_24h"                : False,
        "trading_hours_utc"     : (13, 22),
        "optimal_sessions"      : ["NEW_YORK", "OVERLAP"],
        "avoid_sessions"        : ["ASIA", "OFF_PEAK"],
        "volatility_profile"    : "medium",
        "volatility_rank"       : 6,
        "margin_pct"            : 1.0,
        "swap_long"             : -1.8,
        "swap_short"            : -0.9,
        "correlated_with"       : ["US30", "US30m", "USTECH", "USTECHm"],
        "inverse_corr"          : [],
        "yfinance_ticker"       : "YM=F",
        "deriv_ws_symbol"       : "OTC_DJI",
        "priority"              : 3,
        "signal_min_confidence" : 0.60,
        "max_positions"         : 3,
        "magic_number"          : 202614,
        "tags"                  : ["index", "dow", "us_market", "blue_chip"],
        "description"           : "Dow Jones (Deriv) — index ya makampuni makubwa",
        "news_keywords"         : ["dow jones", "US30", "blue chips"],
        "trading_modes_allowed" : ["INTRADAY", "SWING", "LONG"],
        "scalp_min_pips"        : 20,
        "intraday_min_pips"     : 100,
        "swing_min_pips"        : 300,
        "long_min_pips"         : 500,
    },

    "EURUSD": {
        "display_name"          : "Euro / US Dollar (Deriv)",
        "broker"                : "DERIV",
        "category"              : "forex",
        "base_currency"         : "EUR",
        "quote_currency"        : "USD",
        "pip_size"              : 0.0001,
        "pip_digits"            : 5,
        "point_size"            : 0.00001,
        "digits"                : 5,
        "contract_size"         : 100_000,
        "pip_value_per_lot"     : 10.0,
        "min_lot"               : 0.001,
        "max_lot"               : 5.0,
        "lot_step"              : 0.001,
        "spread_max_pips"       : 2.5,
        "spread_typical_pips"   : 1.0,
        "default_sl_pips"       : 150,
        "default_tp_pips"       : 300,
        "sl_atr_multiplier"     : 1.0,
        "tp_rr_ratio"           : 2.0,
        "trailing_pips"         : 100,
        "trailing_step_pips"    : 5,
        "breakeven_pips"        : 50,
        "partial_close_pips"    : 100,
        "is_jpy_pair"           : False,
        "is_crypto"             : False,
        "is_synthetic"          : False,
        "is_commodity"          : False,
        "is_24h"                : True,
        "trading_hours_utc"     : (0, 23),
        "optimal_sessions"      : ["LONDON", "NEW_YORK", "OVERLAP"],
        "avoid_sessions"        : ["ASIA", "OFF_PEAK"],
        "volatility_profile"    : "low",
        "volatility_rank"       : 3,
        "margin_pct"            : 0.2,
        "swap_long"             : -3.2,
        "swap_short"            : 0.4,
        "correlated_with"       : ["EURUSD", "EURUSDm", "GBPUSD", "GBPUSDm"],
        "inverse_corr"          : ["USDJPY", "USDJPYm"],
        "yfinance_ticker"       : "EURUSD=X",
        "deriv_ws_symbol"       : "frxEURUSD",
        "priority"              : 1,
        "signal_min_confidence" : 0.58,
        "max_positions"         : 3,
        "magic_number"          : 202615,
        "tags"                  : ["forex", "major", "eur_usd", "european"],
        "description"           : "Euro dhidi ya Dola (Deriv)",
        "news_keywords"         : ["ECB", "euro", "eurozone", "EUR/USD"],
        "trading_modes_allowed" : ["SCALPING", "INTRADAY", "SWING"],
        "scalp_min_pips"        : 5,
        "intraday_min_pips"     : 30,
        "swing_min_pips"        : 80,
        "long_min_pips"         : 150,
    },

    "GBPUSD": {
        "display_name"          : "British Pound / US Dollar (Deriv)",
        "broker"                : "DERIV",
        "category"              : "forex",
        "base_currency"         : "GBP",
        "quote_currency"        : "USD",
        "pip_size"              : 0.0001,
        "pip_digits"            : 5,
        "point_size"            : 0.00001,
        "digits"                : 5,
        "contract_size"         : 100_000,
        "pip_value_per_lot"     : 10.0,
        "min_lot"               : 0.001,
        "max_lot"               : 5.0,
        "lot_step"              : 0.001,
        "spread_max_pips"       : 3.5,
        "spread_typical_pips"   : 1.5,
        "default_sl_pips"       : 150,
        "default_tp_pips"       : 300,
        "sl_atr_multiplier"     : 1.1,
        "tp_rr_ratio"           : 2.0,
        "trailing_pips"         : 100,
        "trailing_step_pips"    : 5,
        "breakeven_pips"        : 50,
        "partial_close_pips"    : 100,
        "is_jpy_pair"           : False,
        "is_crypto"             : False,
        "is_synthetic"          : False,
        "is_commodity"          : False,
        "is_24h"                : True,
        "trading_hours_utc"     : (0, 23),
        "optimal_sessions"      : ["LONDON", "NEW_YORK", "OVERLAP"],
        "avoid_sessions"        : ["ASIA", "OFF_PEAK"],
        "volatility_profile"    : "medium",
        "volatility_rank"       : 5,
        "margin_pct"            : 0.2,
        "swap_long"             : -2.8,
        "swap_short"            : 0.8,
        "correlated_with"       : ["GBPUSD", "GBPUSDm", "EURUSD", "EURUSDm"],
        "inverse_corr"          : ["USDJPY", "USDJPYm"],
        "yfinance_ticker"       : "GBPUSD=X",
        "deriv_ws_symbol"       : "frxGBPUSD",
        "priority"              : 1,
        "signal_min_confidence" : 0.60,
        "max_positions"         : 3,
        "magic_number"          : 202616,
        "tags"                  : ["forex", "major", "cable", "gbp_usd"],
        "description"           : "Pauni dhidi ya Dola (Deriv) — jozi ya Cable",
        "news_keywords"         : ["BOE", "sterling", "pound", "GBP/USD", "UK"],
        "trading_modes_allowed" : ["SCALPING", "INTRADAY", "SWING"],
        "scalp_min_pips"        : 5,
        "intraday_min_pips"     : 30,
        "swing_min_pips"        : 80,
        "long_min_pips"         : 150,
    },

    "USDJPY": {
        "display_name"          : "US Dollar / Japanese Yen (Deriv)",
        "broker"                : "DERIV",
        "category"              : "forex",
        "base_currency"         : "USD",
        "quote_currency"        : "JPY",
        "pip_size"              : 0.01,
        "pip_digits"            : 3,
        "point_size"            : 0.001,
        "digits"                : 3,
        "contract_size"         : 100_000,
        "pip_value_per_lot"     : 6.85,
        "min_lot"               : 0.001,
        "max_lot"               : 5.0,
        "lot_step"              : 0.001,
        "spread_max_pips"       : 2.5,
        "spread_typical_pips"   : 1.0,
        "default_sl_pips"       : 150,
        "default_tp_pips"       : 300,
        "sl_atr_multiplier"     : 1.0,
        "tp_rr_ratio"           : 2.0,
        "trailing_pips"         : 100,
        "trailing_step_pips"    : 5,
        "breakeven_pips"        : 50,
        "partial_close_pips"    : 100,
        "is_jpy_pair"           : True,
        "is_crypto"             : False,
        "is_synthetic"          : False,
        "is_commodity"          : False,
        "is_24h"                : True,
        "trading_hours_utc"     : (0, 23),
        "optimal_sessions"      : ["ASIA", "LONDON", "NEW_YORK"],
        "avoid_sessions"        : ["OFF_PEAK"],
        "volatility_profile"    : "low",
        "volatility_rank"       : 3,
        "margin_pct"            : 0.2,
        "swap_long"             : 3.2,
        "swap_short"            : -8.0,
        "correlated_with"       : ["USDJPY", "USDJPYm"],
        "inverse_corr"          : ["EURUSD", "EURUSDm", "XAUUSD", "XAUUSDm"],
        "yfinance_ticker"       : "USDJPY=X",
        "deriv_ws_symbol"       : "frxUSDJPY",
        "priority"              : 2,
        "signal_min_confidence" : 0.58,
        "max_positions"         : 3,
        "magic_number"          : 202617,
        "tags"                  : ["forex", "major", "jpy", "safe_haven"],
        "description"           : "Dola dhidi ya Yen (Deriv)",
        "news_keywords"         : ["BOJ", "yen", "Japan", "JPY", "USD/JPY"],
        "trading_modes_allowed" : ["SCALPING", "INTRADAY", "SWING"],
        "scalp_min_pips"        : 5,
        "intraday_min_pips"     : 30,
        "swing_min_pips"        : 80,
        "long_min_pips"         : 150,
    },

    "Volatility 75 Index": {
        "display_name"          : "Volatility 75 Index (Deriv Synthetic)",
        "broker"                : "DERIV",
        "category"              : "synthetic",
        "base_currency"         : "USD",
        "quote_currency"        : "USD",
        "pip_size"              : 0.01,
        "pip_digits"            : 4,
        "point_size"            : 0.0001,
        "digits"                : 4,
        "contract_size"         : 1,
        "pip_value_per_lot"     : 0.01,
        "min_lot"               : 0.001,
        "max_lot"               : 5.0,
        "lot_step"              : 0.001,
        "spread_max_pips"       : 150.0,
        "spread_typical_pips"   : 80.0,
        "default_sl_pips"       : 300,
        "default_tp_pips"       : 600,
        "sl_atr_multiplier"     : 1.5,
        "tp_rr_ratio"           : 2.0,
        "trailing_pips"         : 200,
        "trailing_step_pips"    : 20,
        "breakeven_pips"        : 150,
        "partial_close_pips"    : 300,
        "is_jpy_pair"           : False,
        "is_crypto"             : False,
        "is_synthetic"          : True,
        "is_commodity"          : False,
        "is_24h"                : True,
        "trading_hours_utc"     : (0, 23),
        "optimal_sessions"      : ["ALL"],
        "avoid_sessions"        : [],
        "volatility_profile"    : "extreme",
        "volatility_rank"       : 9,
        "margin_pct"            : 5.0,
        "swap_long"             : 0.0,
        "swap_short"            : 0.0,
        "correlated_with"       : ["Volatility 75 Index", "Volatility 90 Index"],
        "inverse_corr"          : [],
        "yfinance_ticker"       : None,
        "deriv_ws_symbol"       : "R_75",
        "data_source"           : "deriv_ws",   # LAZIMA kutoka Deriv
        "priority"              : 3,
        "signal_min_confidence" : 0.70,
        "max_positions"         : 2,
        "magic_number"          : 202618,
        "tags"                  : ["synthetic", "volatility", "deriv_only", "v75"],
        "description"           : "V75 — synthetic index ya Deriv — volatility ya juu sana",
        "news_keywords"         : [],
        "trading_modes_allowed" : ["SCALPING", "INTRADAY", "SWING"],
        "scalp_min_pips"        : 10,
        "intraday_min_pips"     : 50,
        "swing_min_pips"        : 200,
        "long_min_pips"         : 500,
    },

    "Volatility 90 Index": {
        "display_name"          : "Volatility 90 Index (Deriv Synthetic)",
        "broker"                : "DERIV",
        "category"              : "synthetic",
        "base_currency"         : "USD",
        "quote_currency"        : "USD",
        "pip_size"              : 0.01,
        "pip_digits"            : 4,
        "point_size"            : 0.0001,
        "digits"                : 4,
        "contract_size"         : 1,
        "pip_value_per_lot"     : 0.01,
        "min_lot"               : 0.001,
        "max_lot"               : 5.0,
        "lot_step"              : 0.001,
        "spread_max_pips"       : 200.0,
        "spread_typical_pips"   : 120.0,
        "default_sl_pips"       : 400,
        "default_tp_pips"       : 800,
        "sl_atr_multiplier"     : 1.8,
        "tp_rr_ratio"           : 2.0,
        "trailing_pips"         : 250,
        "trailing_step_pips"    : 25,
        "breakeven_pips"        : 200,
        "partial_close_pips"    : 400,
        "is_jpy_pair"           : False,
        "is_crypto"             : False,
        "is_synthetic"          : True,
        "is_commodity"          : False,
        "is_24h"                : True,
        "trading_hours_utc"     : (0, 23),
        "optimal_sessions"      : ["ALL"],
        "avoid_sessions"        : [],
        "volatility_profile"    : "extreme",
        "volatility_rank"       : 10,
        "margin_pct"            : 5.0,
        "swap_long"             : 0.0,
        "swap_short"            : 0.0,
        "correlated_with"       : ["Volatility 90 Index", "Volatility 75 Index"],
        "inverse_corr"          : [],
        "yfinance_ticker"       : None,
        "deriv_ws_symbol"       : "R_90",
        "data_source"           : "deriv_ws",   # LAZIMA kutoka Deriv
        "priority"              : 3,
        "signal_min_confidence" : 0.72,
        "max_positions"         : 2,
        "magic_number"          : 202619,
        "tags"                  : ["synthetic", "volatility", "deriv_only", "v90"],
        "description"           : "V90 — synthetic index ya hatari kubwa zaidi ya V75",
        "news_keywords"         : [],
        "trading_modes_allowed" : ["INTRADAY", "SWING"],
        "scalp_min_pips"        : 15,
        "intraday_min_pips"     : 80,
        "swing_min_pips"        : 300,
        "long_min_pips"         : 600,
    },

    "USOil": {
        "display_name"          : "US Crude Oil / WTI (Deriv)",
        "broker"                : "DERIV",
        "category"              : "commodity",
        "base_currency"         : "XOI",
        "quote_currency"        : "USD",
        "pip_size"              : 0.01,
        "pip_digits"            : 2,
        "point_size"            : 0.001,
        "digits"                : 3,
        "contract_size"         : 100,
        "pip_value_per_lot"     : 1.0,
        "min_lot"               : 0.001,
        "max_lot"               : 5.0,
        "lot_step"              : 0.001,
        "spread_max_pips"       : 5.0,
        "spread_typical_pips"   : 3.0,
        "default_sl_pips"       : 100,
        "default_tp_pips"       : 200,
        "sl_atr_multiplier"     : 1.2,
        "tp_rr_ratio"           : 2.0,
        "trailing_pips"         : 80,
        "trailing_step_pips"    : 8,
        "breakeven_pips"        : 50,
        "partial_close_pips"    : 100,
        "is_jpy_pair"           : False,
        "is_crypto"             : False,
        "is_synthetic"          : False,
        "is_commodity"          : True,
        "is_24h"                : False,
        "trading_hours_utc"     : (1, 22),
        "optimal_sessions"      : ["LONDON", "NEW_YORK", "OVERLAP"],
        "avoid_sessions"        : ["OFF_PEAK"],
        "volatility_profile"    : "high",
        "volatility_rank"       : 8,
        "margin_pct"            : 1.0,
        "swap_long"             : -3.0,
        "swap_short"            : -1.5,
        "correlated_with"       : ["USOil"],
        "inverse_corr"          : ["EURUSD", "GBPUSD"],
        "yfinance_ticker"       : "CL=F",
        "deriv_ws_symbol"       : "OTC_USOIL",
        "priority"              : 3,
        "signal_min_confidence" : 0.65,
        "max_positions"         : 2,
        "magic_number"          : 202620,
        "tags"                  : ["commodity", "oil", "crude", "wti", "energy"],
        "description"           : "Mafuta ya Marekani (WTI) kwenye Deriv",
        "news_keywords"         : ["OPEC", "crude oil", "WTI", "oil price", "energy"],
        "trading_modes_allowed" : ["INTRADAY", "SWING"],
        "scalp_min_pips"        : 10,
        "intraday_min_pips"     : 50,
        "swing_min_pips"        : 150,
        "long_min_pips"         : 300,
    },
}


# ==============================================================================
# SEHEMU 12: SYMBOL REGISTRIES ZILIZOUNGANISHWA
# ==============================================================================

# Orodha za symbols
EXNESS_SYMBOL_LIST  : List[str] = list(EXNESS_SYMBOLS.keys())
DERIV_SYMBOL_LIST   : List[str] = list(DERIV_SYMBOLS.keys())

# Symbols zote kwa pamoja
ALL_SYMBOLS: Dict[str, Dict[str, Any]] = {
    **EXNESS_SYMBOLS,
    **DERIV_SYMBOLS,
}

# Orodha ya majina yote
ALL_SYMBOL_NAMES: List[str] = list(ALL_SYMBOLS.keys())

# Ramani za aina mbalimbali
SYMBOL_TO_BROKER: Dict[str, str] = {
    **{sym: "EXNESS" for sym in EXNESS_SYMBOL_LIST},
    **{sym: "DERIV"  for sym in DERIV_SYMBOL_LIST},
}

SYMBOL_TO_ACCOUNT: Dict[str, str] = {
    **{sym: "ACCOUNT_1" for sym in EXNESS_SYMBOL_LIST},
    **{sym: "ACCOUNT_2" for sym in DERIV_SYMBOL_LIST},
}

CROSS_BROKER_PAIRS: Dict[str, str] = {
    "XAUUSDm"   : "XAUUSD",
    "BTCUSDm"   : "BTCUSD",
    "USTECHm"   : "USTECH",
    "US30m"     : "US30",
    "EURUSDm"   : "EURUSD",
    "GBPUSDm"   : "GBPUSD",
    "USDJPYm"   : "USDJPY",
}

YFINANCE_TICKERS: Dict[str, str] = {
    sym: data.get("yfinance_ticker", "")
    for sym, data in ALL_SYMBOLS.items()
    if data.get("yfinance_ticker")
}

# Symbols za synthetic (zinahitaji Deriv API au MT5 ya Deriv)
SYNTHETIC_SYMBOLS: List[str] = [
    sym for sym, data in DERIV_SYMBOLS.items()
    if data.get("is_synthetic", False)
]


# ==============================================================================
# SEHEMU 13: LOT SIZING CONFIGURATION
# ==============================================================================

LOT_CONFIG: Dict[str, Any] = {

    "GLOBAL_MIN_LOT"            : 0.001,
    "GLOBAL_MAX_LOT"            : 5.0,
    "GLOBAL_LOT_STEP"           : 0.001,
    "LOT_DECIMAL_PLACES"        : 3,

    "BASE_RISK_PCT"             : 0.01,
    "MIN_RISK_PCT"              : 0.003,
    "MAX_RISK_PCT_PER_TRADE"    : 0.02,
    "MAX_TOTAL_EXPOSURE_PCT"    : 0.06,

    "AI_SCALING_FACTORS": {

        "balance_tiers": [
            {"min": 0,        "max": 50,      "base_lot": 0.001, "risk_pct": 0.01},
            {"min": 50,       "max": 100,     "base_lot": 0.001, "risk_pct": 0.01},
            {"min": 100,      "max": 250,     "base_lot": 0.002, "risk_pct": 0.01},
            {"min": 250,      "max": 500,     "base_lot": 0.003, "risk_pct": 0.01},
            {"min": 500,      "max": 1_000,   "base_lot": 0.005, "risk_pct": 0.01},
            {"min": 1_000,    "max": 2_500,   "base_lot": 0.010, "risk_pct": 0.01},
            {"min": 2_500,    "max": 5_000,   "base_lot": 0.020, "risk_pct": 0.01},
            {"min": 5_000,    "max": 10_000,  "base_lot": 0.050, "risk_pct": 0.01},
            {"min": 10_000,   "max": 25_000,  "base_lot": 0.100, "risk_pct": 0.01},
            {"min": 25_000,   "max": 50_000,  "base_lot": 0.200, "risk_pct": 0.01},
            {"min": 50_000,   "max": 100_000, "base_lot": 0.500, "risk_pct": 0.01},
            {"min": 100_000,  "max": 1e9,     "base_lot": 1.000, "risk_pct": 0.01},
        ],

        "confidence_multipliers": {
            "extreme"   : 1.35,
            "high"      : 1.15,
            "medium"    : 1.00,
            "low"       : 0.70,
            "minimal"   : 0.45,
        },

        "volatility_multipliers": {
            "extremely_low" : 1.25,
            "low"           : 1.10,
            "normal"        : 1.00,
            "elevated"      : 0.85,
            "high"          : 0.65,
            "extreme"       : 0.45,
        },

        "session_multipliers": {
            "OVERLAP"   : 1.10,
            "LONDON"    : 1.00,
            "NEW_YORK"  : 1.00,
            "ASIA"      : 0.75,
            "OFF_PEAK"  : 0.55,
            "ALL"       : 1.00,
        },

        "streak_multipliers": {
            "loss_streak_0"   : 1.00,
            "loss_streak_1"   : 0.90,
            "loss_streak_2"   : 0.75,
            "loss_streak_3"   : 0.60,
            "loss_streak_4+"  : 0.45,
            "win_streak_2"    : 1.03,
            "win_streak_3"    : 1.06,
            "win_streak_5+"   : 1.10,
        },

        "mode_multipliers": {
            "SCALPING"  : 0.70,
            "INTRADAY"  : 1.00,
            "SWING"     : 1.20,
            "LONG"      : 1.40,
        },

        "drawdown_reduction": {
            "dd_5pct"   : 0.80,
            "dd_10pct"  : 0.60,
            "dd_15pct"  : 0.40,
            "dd_20pct"  : 0.20,
            "dd_25pct"  : 0.10,
        },

        "reinvest_profit_pct"   : 0.50,
    },

    "SYMBOL_LOT_OVERRIDES": {
        "Volatility 75 Index": {
            "min_lot"         : 0.001,
            "lot_step"        : 0.001,
            "max_lot"         : 1.0,
            "risk_multiplier" : 0.40,
        },
        "Volatility 90 Index": {
            "min_lot"         : 0.001,
            "lot_step"        : 0.001,
            "max_lot"         : 0.5,
            "risk_multiplier" : 0.30,
        },
        "BTCUSD": {
            "min_lot"         : 0.001,
            "lot_step"        : 0.001,
            "max_lot"         : 1.0,
            "risk_multiplier" : 0.50,
        },
        "BTCUSDm": {
            "min_lot"         : 0.001,
            "lot_step"        : 0.001,
            "max_lot"         : 1.0,
            "risk_multiplier" : 0.50,
        },
        "USOil": {
            "min_lot"         : 0.001,
            "lot_step"        : 0.001,
            "max_lot"         : 3.0,
            "risk_multiplier" : 0.80,
        },
    },

    "NEVER_EXCEED_MARGIN_CALL"  : True,
    "MARGIN_SAFETY_BUFFER_PCT"  : 0.30,
    "MAX_EXPOSURE_TO_EQUITY_PCT": 0.80,
}


# ==============================================================================
# SEHEMU 14: RISK MANAGEMENT
# ==============================================================================

RISK_CONFIG: Dict[str, Any] = {

    "MAX_DAILY_LOSS_PCT"        : 0.05,
    "MAX_WEEKLY_LOSS_PCT"       : 0.10,
    "MAX_MONTHLY_LOSS_PCT"      : 0.18,
    "MAX_CONSECUTIVE_LOSSES"    : 4,
    "TRAILING_DRAWDOWN_PCT"     : 0.10,
    "CLOSE_ALL_ON_TRAILING_DD"  : True,

    "EMERGENCY_STOP"            : False,
    "EMERGENCY_DRAWDOWN_PCT"    : 0.20,
    "EMERGENCY_NOTIFY_TELEGRAM" : True,

    "DAILY_PROFIT_TARGET_PCT"   : 0.05,
    "WEEKLY_PROFIT_TARGET_PCT"  : 0.15,
    "STOP_TRADING_AFTER_TARGET" : False,

    "ANTI_MARTINGALE"           : True,
    "ANTI_MARTINGALE_FACTOR"    : 0.80,

    "DEFAULT_RR_RATIO"          : 2.0,
    "MIN_RR_RATIO"              : 1.5,
    "MAX_RR_RATIO"              : 5.0,
    "SL_ATR_MULTIPLIER"         : 1.0,
    "TP_ATR_MULTIPLIER"         : 2.0,
    "BREAKEVEN_TRIGGER_R"       : 1.0,
    "PARTIAL_CLOSE_R"           : 1.5,
    "PARTIAL_CLOSE_PCT"         : 0.50,
    "TRAILING_START_R"          : 1.5,

    "MAX_SPREAD_MULTIPLIER"     : 2.0,
    "REJECT_HIGH_SPREAD"        : True,

    "NO_TRADE_BEFORE_NEWS_MIN"  : 30,
    "NO_TRADE_AFTER_NEWS_MIN"   : 15,
    "NO_NEW_TRADES_FRIDAY_HOUR" : 16,

    "MAX_CORRELATION"           : 0.80,
    "CORRELATION_PAIRS_BLOCK"   : [
        ("EURUSDm", "GBPUSDm"),
        ("EURUSD",  "GBPUSD"),
        ("USTECHm", "US30m"),
        ("USTECH",  "US30"),
        ("Volatility 75 Index", "Volatility 90 Index"),
    ],
}


# ==============================================================================
# SEHEMU 15: POSITION MANAGEMENT
# ==============================================================================

POSITION_CONFIG: Dict[str, Any] = {
    "MAX_POSITIONS_PER_SYMBOL"      : 3,
    "MAX_TOTAL_POSITIONS_EXNESS"    : 21,
    "MAX_TOTAL_POSITIONS_DERIV"     : 30,
    "MAX_TOTAL_POSITIONS_ALL"       : 51,

    "MAX_HOLD_TIME_SCALP_MIN"   : 60,
    "MAX_HOLD_TIME_INTRADAY_H"  : 8,
    "MAX_HOLD_TIME_SWING_DAYS"  : 5,
    "MAX_HOLD_TIME_LONG_DAYS"   : 30,

    "ALLOW_SCALE_IN"            : True,
    "SCALE_IN_MIN_PROFIT_PIPS"  : 20,
    "SCALE_IN_MAX_ADDITIONS"    : 2,
    "SCALE_IN_LOT_REDUCTION"    : 0.5,

    "ALLOW_PARTIAL_CLOSE"       : True,
    "PARTIAL_CLOSE_PCT"         : 0.50,
    "PARTIAL_CLOSE_AT_R"        : 1.5,

    "AUTO_BREAKEVEN"            : True,
    "BREAKEVEN_AT_R"            : 1.0,
    "BREAKEVEN_BUFFER_PIPS"     : 3,
}


# ==============================================================================
# SEHEMU 16: TRADING MODES
# ==============================================================================

TRADING_MODE_CONFIG: Dict[str, Any] = {

    "SCALPING": {
        "enabled"               : True,
        "description"           : "Scalping — biashara za haraka, faida ndogo nyingi",
        "description_sw"        : "Scalping wa haraka — signals za kasi sana",
        "min_confidence"        : 0.65,
        "timeframes"            : ["M1", "M5", "M15"],
        "primary_tf"            : "M5",
        "secondary_tf"          : "M1",
        "confirm_tf"            : "M15",
        "min_sl_pips"           : 5,
        "max_sl_pips"           : 30,
        "min_tp_pips"           : 5,
        "max_tp_pips"           : 50,
        "default_rr"            : 1.5,
        "max_hold_minutes"      : 60,
        "lot_multiplier"        : 0.70,
        "max_spread_pips"       : 2.0,
        "best_sessions"         : ["LONDON", "OVERLAP", "NEW_YORK"],
        "avoid_sessions"        : ["ASIA", "OFF_PEAK"],
        "allowed_symbols"       : [
            "EURUSDm", "GBPUSDm", "USDJPYm",
            "EURUSD",  "GBPUSD",  "USDJPY",
            "XAUUSDm", "XAUUSD",
            "Volatility 75 Index",
        ],
        "emoji"                 : "⚡",
        "signals_per_day_max"   : 20,
    },

    "INTRADAY": {
        "enabled"               : True,
        "description"           : "Intraday — biashara za siku moja, faida nzuri",
        "description_sw"        : "Intraday — kufungua na kufunga siku moja moja",
        "min_confidence"        : 0.60,
        "timeframes"            : ["M15", "H1", "H4"],
        "primary_tf"            : "H1",
        "secondary_tf"          : "M15",
        "confirm_tf"            : "H4",
        "min_sl_pips"           : 20,
        "max_sl_pips"           : 100,
        "min_tp_pips"           : 40,
        "max_tp_pips"           : 200,
        "default_rr"            : 2.0,
        "max_hold_hours"        : 8,
        "lot_multiplier"        : 1.00,
        "max_spread_pips"       : 3.0,
        "best_sessions"         : ["LONDON", "NEW_YORK", "OVERLAP"],
        "avoid_sessions"        : ["OFF_PEAK"],
        "allowed_symbols"       : ALL_SYMBOL_NAMES,
        "emoji"                 : "📊",
        "signals_per_day_max"   : 8,
        "close_before_weekend"  : True,
    },

    "SWING": {
        "enabled"               : True,
        "description"           : "Swing — biashara za siku 2-5, faida kubwa",
        "description_sw"        : "Swing Trading — soko linaenda vizuri, faida nzuri zaidi",
        "min_confidence"        : 0.65,
        "timeframes"            : ["H1", "H4", "D1"],
        "primary_tf"            : "H4",
        "secondary_tf"          : "H1",
        "confirm_tf"            : "D1",
        "min_sl_pips"           : 80,
        "max_sl_pips"           : 300,
        "min_tp_pips"           : 160,
        "max_tp_pips"           : 600,
        "default_rr"            : 2.5,
        "max_hold_days"         : 5,
        "lot_multiplier"        : 1.20,
        "max_spread_pips"       : 4.0,
        "best_sessions"         : ["LONDON", "NEW_YORK"],
        "avoid_sessions"        : [],
        "allowed_symbols"       : ALL_SYMBOL_NAMES,
        "emoji"                 : "🌊",
        "signals_per_week_max"  : 10,
        "hold_over_weekend"     : False,
    },

    "LONG": {
        "enabled"               : True,
        "description"           : "Long Position — biashara ya muda mrefu",
        "description_sw"        : "Long Position — soko limetulia, kitaenda juu baadaye",
        "min_confidence"        : 0.70,
        "timeframes"            : ["H4", "D1", "W1"],
        "primary_tf"            : "D1",
        "secondary_tf"          : "H4",
        "confirm_tf"            : "W1",
        "min_sl_pips"           : 200,
        "max_sl_pips"           : 800,
        "min_tp_pips"           : 400,
        "max_tp_pips"           : 2000,
        "default_rr"            : 3.0,
        "max_hold_days"         : 30,
        "lot_multiplier"        : 1.40,
        "max_spread_pips"       : 5.0,
        "best_sessions"         : ["ALL"],
        "avoid_sessions"        : [],
        "allowed_symbols"       : [
            "XAUUSDm", "XAUUSD",
            "BTCUSDm", "BTCUSD",
            "USTECHm", "USTECH",
            "US30m",   "US30",
            "EURUSDm", "EURUSD",
            "GBPUSDm", "GBPUSD",
            "USOil",
        ],
        "emoji"                 : "🏔️",
        "signals_per_month_max" : 8,
        "hold_over_weekend"     : True,
    },
}

TRADING_MODES_LIST: List[str] = ["SCALPING", "INTRADAY", "SWING", "LONG"]


# ==============================================================================
# SEHEMU 17: ORDER TYPES
# ==============================================================================

ORDER_TYPE_CONFIG: Dict[str, Any] = {
    "BUY_MARKET": {
        "description"   : "Nunua mara moja kwa bei ya soko ya sasa",
        "mt5_type"      : "ORDER_TYPE_BUY",
        "min_confidence": 0.65,
        "slippage_max"  : 5,
        "emoji"         : "📈🟢",
    },
    "SELL_MARKET": {
        "description"   : "Uza mara moja kwa bei ya soko ya sasa",
        "mt5_type"      : "ORDER_TYPE_SELL",
        "min_confidence": 0.65,
        "slippage_max"  : 5,
        "emoji"         : "📉🔴",
    },
    "BUY_LIMIT": {
        "description"       : "Amri ya kununua kwa bei iliyowekwa chini ya bei ya sasa",
        "mt5_type"          : "ORDER_TYPE_BUY_LIMIT",
        "entry_offset_pips" : 5,
        "min_confidence"    : 0.60,
        "max_wait_hours"    : 24,
        "cancel_if_broken"  : True,
        "emoji"             : "📈⬇️",
    },
    "BUY_STOP": {
        "description"       : "Amri ya kununua kwa bei iliyowekwa juu ya bei ya sasa",
        "mt5_type"          : "ORDER_TYPE_BUY_STOP",
        "entry_offset_pips" : 5,
        "min_confidence"    : 0.65,
        "max_wait_hours"    : 12,
        "cancel_if_broken"  : False,
        "emoji"             : "📈⬆️",
    },
    "SELL_LIMIT": {
        "description"       : "Amri ya kuuza kwa bei iliyowekwa juu ya bei ya sasa",
        "mt5_type"          : "ORDER_TYPE_SELL_LIMIT",
        "entry_offset_pips" : 5,
        "min_confidence"    : 0.60,
        "max_wait_hours"    : 24,
        "cancel_if_broken"  : True,
        "emoji"             : "📉⬆️",
    },
    "SELL_STOP": {
        "description"       : "Amri ya kuuza kwa bei iliyowekwa chini ya bei ya sasa",
        "mt5_type"          : "ORDER_TYPE_SELL_STOP",
        "entry_offset_pips" : 5,
        "min_confidence"    : 0.65,
        "max_wait_hours"    : 12,
        "cancel_if_broken"  : False,
        "emoji"             : "📉⬇️",
    },
}


# ==============================================================================
# SEHEMU 18: SESSION NA KILL ZONE CONFIGURATION
# ==============================================================================

SESSION_CONFIG: Dict[str, Any] = {

    "sessions": {
        "ASIA": {
            "start_utc"     : 0,
            "end_utc"       : 9,
            "peak_start"    : 0,
            "peak_end"      : 6,
            "description"   : "Tokyo & Sydney Session",
            "liquidity"     : "LOW",
            "best_symbols"  : ["USDJPYm", "USDJPY"],
        },
        "LONDON": {
            "start_utc"     : 7,
            "end_utc"       : 16,
            "peak_start"    : 8,
            "peak_end"      : 12,
            "description"   : "London Session — soko kubwa zaidi duniani",
            "liquidity"     : "HIGH",
            "best_symbols"  : [
                "EURUSDm", "GBPUSDm", "USDJPYm", "XAUUSDm",
                "EURUSD",  "GBPUSD",  "USDJPY",  "XAUUSD",
            ],
        },
        "NEW_YORK": {
            "start_utc"     : 13,
            "end_utc"       : 22,
            "peak_start"    : 13,
            "peak_end"      : 17,
            "description"   : "New York Session",
            "liquidity"     : "HIGH",
            "best_symbols"  : [
                "EURUSDm", "GBPUSDm", "USTECHm", "US30m", "XAUUSDm",
                "EURUSD",  "GBPUSD",  "USTECH",  "US30",  "XAUUSD",
                "USOil",
            ],
        },
        "OVERLAP": {
            "start_utc"     : 13,
            "end_utc"       : 16,
            "description"   : "London + New York Overlap — biashara nyingi sana",
            "liquidity"     : "VERY_HIGH",
            "best_symbols"  : [
                "EURUSDm", "GBPUSDm", "XAUUSDm",
                "EURUSD",  "GBPUSD",  "XAUUSD",
            ],
        },
        "OFF_PEAK": {
            "start_utc"     : 22,
            "end_utc"       : 0,
            "description"   : "Off-peak — epuka biashara",
            "liquidity"     : "VERY_LOW",
            "best_symbols"  : ["Volatility 75 Index", "Volatility 90 Index", "BTCUSDm", "BTCUSD"],
        },
        "ALL": {
            "description"   : "Masaa yote (crypto na synthetic tu)",
            "liquidity"     : "VARIABLE",
            "best_symbols"  : ["Volatility 75 Index", "Volatility 90 Index", "BTCUSDm", "BTCUSD"],
        },
    },

    "kill_zones": {
        "ASIAN_KZ":       {"start": (0, 0),   "end": (4, 0),   "priority": "MEDIUM",    "activity_score": 0.40},
        "LONDON_OPEN_KZ": {"start": (7, 0),   "end": (9, 30),  "priority": "VERY_HIGH", "activity_score": 0.95},
        "LONDON_PEAK_KZ": {"start": (9, 30),  "end": (11, 0),  "priority": "HIGH",      "activity_score": 0.85},
        "NY_OPEN_KZ":     {"start": (13, 30), "end": (15, 0),  "priority": "VERY_HIGH", "activity_score": 0.90},
        "NY_LUNCH_KZ":    {"start": (17, 0),  "end": (18, 30), "priority": "LOW",       "activity_score": 0.30},
        "NY_PM_KZ":       {"start": (19, 0),  "end": (21, 0),  "priority": "MEDIUM",    "activity_score": 0.55},
        "LONDON_CLOSE":   {"start": (15, 0),  "end": (16, 30), "priority": "HIGH",      "activity_score": 0.80},
    },

    "weekly_rules": {
        "MONDAY":    {"caution": True,  "reason": "Gap risk kutoka wikendi",         "start_trading_utc": 8,  "lot_reduction": 0.80},
        "TUESDAY":   {"caution": False, "best_day": True,                            "lot_reduction": 1.00},
        "WEDNESDAY": {"caution": False, "best_day": True, "fomc_risk": True,         "lot_reduction": 0.90},
        "THURSDAY":  {"caution": False, "best_day": True,                            "lot_reduction": 1.00},
        "FRIDAY":    {"caution": True,  "no_new_trades_after_utc": 16, "close_all_by_utc": 17, "lot_reduction": 0.70},
        "SATURDAY":  {"trading_allowed": False, "allowed_symbols": ["Volatility 75 Index", "Volatility 90 Index"]},
        "SUNDAY":    {"trading_allowed": False, "resume_utc": 22,     "allowed_symbols": ["Volatility 75 Index", "Volatility 90 Index"]},
    },
}


# ==============================================================================
# SEHEMU 19: TIMEFRAME CONFIGURATION
# ==============================================================================

TIMEFRAME_CONFIG: Dict[str, Any] = {
    "supported": {
        "M1"  : {"label": "1 Dakika",  "seconds": 60,     "yf": "1m",  "mt5": 1},
        "M5"  : {"label": "5 Dakika",  "seconds": 300,    "yf": "5m",  "mt5": 5},
        "M15" : {"label": "15 Dakika", "seconds": 900,    "yf": "15m", "mt5": 15},
        "M30" : {"label": "30 Dakika", "seconds": 1800,   "yf": "30m", "mt5": 30},
        "H1"  : {"label": "Saa 1",     "seconds": 3600,   "yf": "1h",  "mt5": 60},
        "H4"  : {"label": "Saa 4",     "seconds": 14400,  "yf": "4h",  "mt5": 240},
        "D1"  : {"label": "Siku 1",    "seconds": 86400,  "yf": "1d",  "mt5": 1440},
        "W1"  : {"label": "Wiki 1",    "seconds": 604800, "yf": "1wk", "mt5": 10080},
    },
    "cascades": {
        "SCALPING" : {"primary": "M15", "secondary": "M5",  "entry": "M1"},
        "INTRADAY" : {"primary": "H4",  "secondary": "H1",  "entry": "M15"},
        "SWING"    : {"primary": "D1",  "secondary": "H4",  "entry": "H1"},
        "LONG"     : {"primary": "W1",  "secondary": "D1",  "entry": "H4"},
    },
    "fetch_bars": {
        "M1": 500, "M5": 500, "M15": 400, "M30": 300,
        "H1": 300, "H4": 250, "D1": 200,  "W1": 100,
    },
}


# ==============================================================================
# SEHEMU 20: SIGNAL ENGINE CONFIGURATION
# ==============================================================================

SIGNAL_CONFIG: Dict[str, Any] = {
    "CONFIDENCE_FULL"       : 0.70,
    "CONFIDENCE_REDUCED"    : 0.55,
    "CONFIDENCE_PROBE"      : 0.45,
    "MIN_CONFIDENCE"        : 0.40,

    "feature_weights": {
        "mss"               : 2.0,
        "bos"               : 1.5,
        "fvg"               : 1.2,
        "ifvg"              : 1.2,
        "bpr"               : 1.5,
        "liquidity_sweep"   : 2.0,
        "order_block"       : 1.5,
        "breaker_block"     : 1.3,
        "fair_value_gap"    : 1.2,
        "volume_spike"      : 1.0,
        "institutional_flow": 1.3,
        "mtf_alignment"     : 1.0,
        "mtf_confluence"    : 1.2,
        "kill_zone"         : 0.8,
        "premium_discount"  : 0.7,
        "rsi_divergence"    : 0.8,
        "macd_cross"        : 0.7,
        "rejection_candle"  : 0.9,
        "news_alignment"    : 0.5,
        "session_alignment" : 0.6,
    },

    "ENABLE_MTF_ANALYSIS"   : True,
    "MTF_MIN_CONFLUENCE"    : 0.55,
    "H4_REQUIRED"           : True,
    "ALLOW_COUNTER_TREND"   : False,

    "RSI_PERIOD"            : 14,
    "RSI_OB"                : 70.0,
    "RSI_OS"                : 30.0,
    "ATR_PERIOD"            : 14,
    "MACD_FAST"             : 12,
    "MACD_SLOW"             : 26,
    "MACD_SIGNAL"           : 9,
    "EMA_FAST"              : 20,
    "EMA_SLOW"              : 50,
    "EMA_TREND"             : 100,
    "BB_PERIOD"             : 20,
    "BB_STD"                : 2.0,
    "ADX_PERIOD"            : 14,
    "ADX_TREND_THRESHOLD"   : 25.0,
    "ADX_STRONG_THRESHOLD"  : 40.0,
    "STOCH_K"               : 14,
    "STOCH_D"               : 3,
    "STOCH_SMOOTH"          : 3,
}


# ==============================================================================
# SEHEMU 21: FIBONACCI NA SMT
# ==============================================================================

FIBONACCI_LEVELS: Dict[float, str] = {
    0.0   : "Kiwango cha Chini / Mwanzo",
    0.236 : "23.6%",
    0.382 : "38.2% (Retracement ya Kawaida)",
    0.500 : "50.0% (Equilibrium / Kati)",
    0.618 : "61.8% (Golden Ratio / OTE Start)",
    0.705 : "70.5%",
    0.786 : "78.6% (OTE End)",
    1.000 : "Kiwango cha Juu / Mwisho",
    1.272 : "127.2% Extension",
    1.618 : "161.8% Extension",
    2.000 : "200.0% Extension",
    2.618 : "261.8% Extension",
}

SMT_CORRELATION_GROUPS: Dict[str, List[str]] = {
    "US_INDICES_EXNESS" : ["USTECHm", "US30m"],
    "US_INDICES_DERIV"  : ["USTECH",  "US30"],
    "EUR_PAIRS_EXNESS"  : ["EURUSDm", "GBPUSDm"],
    "EUR_PAIRS_DERIV"   : ["EURUSD",  "GBPUSD"],
    "JPY_PAIRS"         : ["USDJPYm", "USDJPY"],
    "GOLD_PAIRS"        : ["XAUUSDm", "XAUUSD"],
    "CRYPTO_PAIRS"      : ["BTCUSDm", "BTCUSD"],
    "SYNTHETIC_DERIV"   : ["Volatility 75 Index", "Volatility 90 Index"],
    "OIL_COMMODITY"     : ["USOil"],
    "CROSS_BROKER_GOLD" : ["XAUUSDm", "XAUUSD"],
    "CROSS_BROKER_BTC"  : ["BTCUSDm", "BTCUSD"],
    "CROSS_BROKER_FOREX": ["EURUSDm", "GBPUSDm", "EURUSD", "GBPUSD"],
}


# ==============================================================================
# SEHEMU 22: MAGIC NUMBERS
# ==============================================================================

MAGIC_NUMBERS: Dict[str, int] = {
    "XAUUSDm"              : 202601,
    "BTCUSDm"              : 202602,
    "USTECHm"              : 202603,
    "US30m"                : 202604,
    "EURUSDm"              : 202605,
    "GBPUSDm"              : 202606,
    "USDJPYm"              : 202607,
    "XAUUSD"               : 202611,
    "BTCUSD"               : 202612,
    "USTECH"               : 202613,
    "US30"                 : 202614,
    "EURUSD"               : 202615,
    "GBPUSD"               : 202616,
    "USDJPY"               : 202617,
    "Volatility 75 Index"  : 202618,
    "Volatility 90 Index"  : 202619,
    "USOil"                : 202620,
    "BACKTEST"             : 999998,
    "MANUAL"               : 999999,
}

MAGIC_TO_SYMBOL: Dict[int, str] = {v: k for k, v in MAGIC_NUMBERS.items()}


# ==============================================================================
# SEHEMU 23: CHECK INTERVALS
# ==============================================================================

CHECK_INTERVALS: Dict[str, int] = {
    "EXTREME_VOLATILITY": 3,
    "HIGH_VOLATILITY"   : 5,
    "NORMAL"            : 10,
    "LOW_VOLATILITY"    : 30,
    "WEEKEND"           : 120,
    "OFF_PEAK"          : 60,
    "SYNTHETIC_LIVE"    : 5,
}


# ==============================================================================
# SEHEMU 24: NEWS FILTER CONFIGURATION (IMEBORESHWA NA TOKENS 2)
# ==============================================================================

NEWS_CONFIG: Dict[str, Any] = {
    "ENABLED"               : True,

    # ── Token 1 (Primary) ─────────────────────────────────────────────────────
    "API_KEY_1"             : API_KEYS.MARKET_NEWS_API_1,
    "API_1_PROVIDER"        : "newsapi",           # newsapi | alphavantage | polygon
    "API_1_BASE_URL"        : "https://newsapi.org/v2",
    "API_1_ENABLED"         : API_KEYS.is_news_api_1_configured(),

    # ── Token 2 (Backup/Verification) ─────────────────────────────────────────
    "API_KEY_2"             : API_KEYS.MARKET_NEWS_API_2,
    "API_2_PROVIDER"        : "marketaux",         # marketaux | thenewsapi | gnews
    "API_2_BASE_URL"        : "https://api.marketaux.com/v1",
    "API_2_ENABLED"         : API_KEYS.is_news_api_2_configured(),

    # ── Fallback chain kwa habari ─────────────────────────────────────────────
    "FALLBACK_ORDER"        : ["API_1", "API_2"],  # Jaribu API_1 kwanza, kisha API_2

    # ── Muda wa ukimya kabla/baada ya habari ──────────────────────────────────
    "CHECK_INTERVAL_MIN"    : 15,
    "NO_TRADE_BEFORE_MIN"   : 30,
    "NO_TRADE_AFTER_MIN"    : 15,

    # ── Habari za nguvu kubwa — zinasimamisha biashara ────────────────────────
    "HIGH_IMPACT_KEYWORDS"  : [
        "Non-Farm Payroll", "NFP", "FOMC", "Federal Reserve", "interest rate decision",
        "CPI", "inflation", "GDP", "unemployment", "ECB", "BOE", "BOJ", "BOC",
        "OPEC", "oil production", "gold demand", "crypto regulation",
        "market crash", "recession", "emergency rate",
    ],

    "MEDIUM_IMPACT_KEYWORDS": [
        "retail sales", "manufacturing", "PMI", "trade balance",
        "consumer confidence", "housing", "industrial production",
    ],

    # ── Ramani ya habari kwa kila symbol ──────────────────────────────────────
    "SYMBOL_NEWS_MAP"       : {
        "XAUUSDm"   : ["gold", "XAU", "safe haven", "inflation", "Fed"],
        "XAUUSD"    : ["gold", "XAU", "safe haven", "inflation", "Fed"],
        "BTCUSDm"   : ["bitcoin", "BTC", "crypto", "SEC", "ETF"],
        "BTCUSD"    : ["bitcoin", "BTC", "crypto", "SEC", "ETF"],
        "EURUSDm"   : ["ECB", "euro", "eurozone", "EUR"],
        "EURUSD"    : ["ECB", "euro", "eurozone", "EUR"],
        "GBPUSDm"   : ["BOE", "sterling", "pound", "UK"],
        "GBPUSD"    : ["BOE", "sterling", "pound", "UK"],
        "USDJPYm"   : ["BOJ", "yen", "Japan", "JPY"],
        "USDJPY"    : ["BOJ", "yen", "Japan", "JPY"],
        "USTECHm"   : ["nasdaq", "tech", "FAANG", "Fed"],
        "USTECH"    : ["nasdaq", "tech", "FAANG", "Fed"],
        "US30m"     : ["dow jones", "industrial", "US economy"],
        "US30"      : ["dow jones", "industrial", "US economy"],
        "USOil"     : ["OPEC", "crude oil", "WTI", "energy", "oil"],
    },
}


# ==============================================================================
# SEHEMU 25: ADAPTIVE LEARNING CONFIGURATION
# ==============================================================================

ADAPTIVE_CONFIG: Dict[str, Any] = {
    "ENABLED"               : True,
    "LEARNING_RATE"         : 0.01,
    "LOOKBACK_DAYS"         : 30,
    "MIN_TRADES_TO_ADAPT"   : 20,
    "UPDATE_INTERVAL_HOURS" : 6,
    "DB_FILE"               : LEARNING_DB_FILE,

    "ADJUST_CONFIDENCE_WEIGHTS" : True,
    "ADJUST_SESSION_WEIGHTS"    : True,
    "ADJUST_LOT_SIZES"          : True,
    "ADJUST_SL_TP"              : True,

    "PERFORMANCE_METRICS"   : [
        "win_rate",
        "profit_factor",
        "avg_rr_achieved",
        "max_drawdown",
        "sharpe_ratio",
    ],

    "STATE_FILE"            : STATE_FILE,
    "PERFORMANCE_FILE"      : PERFORMANCE_FILE,
}


# ==============================================================================
# SEHEMU 26: LOGGING CONFIGURATION
# ==============================================================================

LOGGING_CONFIG: Dict[str, Any] = {
    "LEVEL"             : "INFO",
    "FORMAT"            : "%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    "DATE_FORMAT"       : "%Y-%m-%d %H:%M:%S",
    "LOG_TO_FILE"       : True,
    "LOG_FILE"          : os.path.join(LOGS_DIR, "nanobot.log"),
    "ERROR_LOG_FILE"    : ERROR_LOG_FILE,
    "TRADE_LOG_FILE"    : TRADE_LOG_FILE,
    "MAX_FILE_BYTES"    : 10 * 1024 * 1024,
    "BACKUP_COUNT"      : 5,
    "LOG_TO_CONSOLE"    : True,
    "VERBOSE_MODE"      : False,
    "LOG_SIGNALS"       : True,
    "LOG_ORDERS"        : True,
    "LOG_API_CALLS"     : False,
    "LOG_NEWS_FETCH"    : True,
}


# ==============================================================================
# SEHEMU 27: PERFORMANCE SETTINGS
# ==============================================================================

PERFORMANCE_CONFIG: Dict[str, Any] = {
    "ENABLE_THREADING"          : True,
    "MAX_THREADS"               : 8,
    "ASYNC_API_CALLS"           : True,
    "BATCH_SIZE"                : 5,
    "REQUEST_TIMEOUT_SEC"       : 15,
    "GLOBAL_RATE_LIMIT_RPM"     : 60,
    "CACHE_ENABLED"             : True,
    "CACHE_DIR"                 : CACHE_DIR,
    "MEMORY_LIMIT_MB"           : 512,
    "CPU_LIMIT_PCT"             : 80,
}


# ==============================================================================
# SEHEMU 28: HELPER FUNCTIONS — VITENDAJI VYA MSAADA
# ==============================================================================

def get_symbol_info(symbol: str) -> Optional[Dict[str, Any]]:
    """Pata mipangilio kamili ya symbol moja."""
    return ALL_SYMBOLS.get(symbol, None)

def get_broker_for_symbol(symbol: str) -> Optional[str]:
    """Pata broker wa symbol fulani."""
    return SYMBOL_TO_BROKER.get(symbol, None)

def get_account_for_symbol(symbol: str) -> Optional[str]:
    """Pata akaunti (ACCOUNT_1 au ACCOUNT_2) ya symbol fulani."""
    return SYMBOL_TO_ACCOUNT.get(symbol, None)

def get_active_accounts() -> List[str]:
    """Pata orodha ya akaunti zilizowashwa."""
    active = []
    if ACCOUNT_1.get("ENABLED", False): active.append("ACCOUNT_1")
    if ACCOUNT_2.get("ENABLED", False): active.append("ACCOUNT_2")
    return active

def get_active_symbols() -> List[str]:
    """Pata orodha ya symbols zote zinazopigia kazi."""
    active = []
    if ACCOUNT_1.get("ENABLED", False): active.extend(ACCOUNT_1.get("SYMBOLS", []))
    if ACCOUNT_2.get("ENABLED", False): active.extend(ACCOUNT_2.get("SYMBOLS", []))
    return active

def get_deriv_interface() -> str:
    """Pata interface inayotumiwa na Deriv sasa hivi."""
    return "WS_API" if DERIV_API_ENABLED else "MT5"

def is_synthetic_symbol(symbol: str) -> bool:
    """Angalia kama symbol ni synthetic (Deriv only)."""
    info = get_symbol_info(symbol)
    return bool(info and info.get("is_synthetic", False))

def get_data_source_for_symbol(symbol: str) -> str:
    """Pata chanzo bora cha data kwa symbol fulani."""
    info = get_symbol_info(symbol)
    if info:
        # Synthetic zinahitaji Deriv moja kwa moja
        if info.get("is_synthetic") and DERIV_API_ENABLED:
            return "deriv_ws"
        if info.get("is_crypto"):
            return "yfinance"  # au coingecko
        if info.get("yfinance_ticker"):
            return "yfinance"
    return "yfinance"  # default fallback

def get_pip_value(symbol: str, lot: float = 1.0) -> float:
    """Hesabu pip value kwa lot maalum."""
    info = get_symbol_info(symbol)
    if not info:
        return 10.0
    base = float(info.get("pip_value_per_lot", 10.0))
    return base * lot

def get_lot_bounds(symbol: str) -> Tuple[float, float, float]:
    """Pata (min_lot, max_lot, lot_step) ya symbol."""
    info    = get_symbol_info(symbol)
    override = LOT_CONFIG["SYMBOL_LOT_OVERRIDES"].get(symbol, {})
    if info:
        min_l = float(override.get("min_lot",  info.get("min_lot",  0.001)))
        max_l = float(override.get("max_lot",  info.get("max_lot",  5.0)))
        step  = float(override.get("lot_step", info.get("lot_step", 0.001)))
    else:
        min_l, max_l, step = 0.001, 5.0, 0.001
    return (min_l, max_l, step)

def price_to_pips(symbol: str, price_distance: float) -> float:
    """Badilisha umbali wa bei kuwa pips."""
    info = get_symbol_info(symbol)
    if not info:
        return price_distance * 10000.0
    pip_size = float(info.get("pip_size", 0.0001))
    if pip_size <= 0:
        return 0.0
    return abs(price_distance) / pip_size

def pips_to_price(symbol: str, pips: float) -> float:
    """Badilisha pips kuwa umbali wa bei."""
    info = get_symbol_info(symbol)
    if not info:
        return pips * 0.0001
    pip_size = float(info.get("pip_size", 0.0001))
    return abs(pips) * pip_size

def compute_pnl(
    symbol      : str,
    lot         : float,
    open_price  : float,
    close_price : float,
    direction   : str = "BUY"
) -> float:
    """Hesabu P&L ya biashara."""
    info = get_symbol_info(symbol)
    if not info:
        return 0.0
    pip_size        = float(info.get("pip_size", 0.0001))
    pip_val_per_lot = float(info.get("pip_value_per_lot", 10.0))
    contract_size   = float(info.get("contract_size", 100_000))
    price_diff = close_price - open_price
    if direction.upper() == "SELL":
        price_diff = -price_diff
    pips = price_diff / pip_size
    pnl  = pips * pip_val_per_lot * lot
    if info.get("is_jpy_pair", False) and close_price > 0:
        pnl = (price_diff * contract_size * lot) / close_price
    return round(float(pnl), 2)

def compute_margin(
    symbol      : str,
    lot         : float,
    open_price  : float,
    leverage    : int = 500
) -> float:
    """Hesabu margin inayohitajika."""
    info = get_symbol_info(symbol)
    if not info:
        return 0.0
    contract_size = float(info.get("contract_size", 100_000))
    margin_pct    = float(info.get("margin_pct", 1.0)) / 100.0
    notional      = lot * contract_size * open_price
    if leverage > 0:
        margin = notional / leverage
    else:
        margin = notional * margin_pct
    return round(float(margin), 2)

def compute_lot_size_ai(
    balance             : float,
    profit_pnl          : float,
    symbol              : str,
    sl_pips             : float,
    signal_confidence   : float   = 0.65,
    volatility_regime   : str     = "normal",
    session             : str     = "LONDON",
    consecutive_losses  : int     = 0,
    consecutive_wins    : int     = 0,
    drawdown_pct        : float   = 0.0,
    trade_mode          : str     = "INTRADAY",
) -> float:
    """
    AI Dynamic Lot Size Calculator.
    Inazingatia: balance, confidence, volatility, session, streak, drawdown, mode.
    Returns: float — lot size (min 0.001, max 5.0)
    """
    if balance <= 0 or sl_pips <= 0:
        min_l, _, _ = get_lot_bounds(symbol)
        return float(min_l)

    sym_override    = LOT_CONFIG["SYMBOL_LOT_OVERRIDES"].get(symbol, {})
    risk_multiplier = float(sym_override.get("risk_multiplier", 1.0))
    ai_factors      = LOT_CONFIG["AI_SCALING_FACTORS"]
    tiers           = ai_factors["balance_tiers"]
    selected        = tiers[0]
    for tier in tiers:
        if float(tier["min"]) <= balance < float(tier["max"]):
            selected = tier
            break

    risk_pct = float(selected["risk_pct"]) * risk_multiplier

    dd_rules = ai_factors["drawdown_reduction"]
    if drawdown_pct >= 0.25:    risk_pct *= float(dd_rules["dd_25pct"])
    elif drawdown_pct >= 0.20:  risk_pct *= float(dd_rules["dd_20pct"])
    elif drawdown_pct >= 0.15:  risk_pct *= float(dd_rules["dd_15pct"])
    elif drawdown_pct >= 0.10:  risk_pct *= float(dd_rules["dd_10pct"])
    elif drawdown_pct >= 0.05:  risk_pct *= float(dd_rules["dd_5pct"])

    risk_pct = max(LOT_CONFIG["MIN_RISK_PCT"], min(LOT_CONFIG["MAX_RISK_PCT_PER_TRADE"], risk_pct))
    equity   = balance + profit_pnl if profit_pnl > 0 else balance
    risk_amt = equity * risk_pct

    pip_val = get_pip_value(symbol, 1.0)
    if pip_val <= 0: pip_val = 10.0

    if sl_pips * pip_val > 0:
        raw_lot = risk_amt / (sl_pips * pip_val)
    else:
        min_l, _, _ = get_lot_bounds(symbol)
        return float(min_l)

    conf_m = ai_factors["confidence_multipliers"]
    if signal_confidence >= 0.85:       conf_factor = float(conf_m["extreme"])
    elif signal_confidence >= 0.75:     conf_factor = float(conf_m["high"])
    elif signal_confidence >= 0.60:     conf_factor = float(conf_m["medium"])
    elif signal_confidence >= 0.45:     conf_factor = float(conf_m["low"])
    else:                               conf_factor = float(conf_m["minimal"])

    vol_factor  = float(ai_factors["volatility_multipliers"].get(volatility_regime, 1.0))
    sess_factor = float(ai_factors["session_multipliers"].get(session, 1.0))

    streak_m = ai_factors["streak_multipliers"]
    if consecutive_losses >= 4:         streak_factor = float(streak_m["loss_streak_4+"])
    elif consecutive_losses == 3:       streak_factor = float(streak_m["loss_streak_3"])
    elif consecutive_losses == 2:       streak_factor = float(streak_m["loss_streak_2"])
    elif consecutive_losses == 1:       streak_factor = float(streak_m["loss_streak_1"])
    elif consecutive_wins >= 5:         streak_factor = float(streak_m["win_streak_5+"])
    elif consecutive_wins >= 3:         streak_factor = float(streak_m["win_streak_3"])
    elif consecutive_wins >= 2:         streak_factor = float(streak_m["win_streak_2"])
    else:                               streak_factor = float(streak_m["loss_streak_0"])

    mode_factor = float(ai_factors["mode_multipliers"].get(trade_mode.upper(), 1.0))
    final_lot   = raw_lot * conf_factor * vol_factor * sess_factor * streak_factor * mode_factor

    min_l, max_l, lot_step = get_lot_bounds(symbol)
    dp = LOT_CONFIG["LOT_DECIMAL_PLACES"]
    if lot_step > 0:
        final_lot = round(round(final_lot / lot_step) * lot_step, dp)
    final_lot = max(min_l, min(max_l, final_lot))
    return float(final_lot)

def compute_sl_tp_from_pips(
    entry_price : float,
    sl_pips     : float,
    tp_pips     : float,
    symbol      : str,
    direction   : str = "BUY"
) -> Tuple[float, float]:
    """Hesabu SL na TP kutoka kwa pips na bei ya entry."""
    sl_dist = pips_to_price(symbol, sl_pips)
    tp_dist = pips_to_price(symbol, tp_pips)
    info    = get_symbol_info(symbol) or {}
    digits  = int(info.get("pip_digits", 5))
    if direction.upper() == "BUY":
        return (round(entry_price - sl_dist, digits), round(entry_price + tp_dist, digits))
    else:
        return (round(entry_price + sl_dist, digits), round(entry_price - tp_dist, digits))

def compute_order_type_recommendation(
    signal_direction    : str,
    current_price       : float,
    ideal_entry_price   : float,
    symbol              : str,
    trade_mode          : str = "INTRADAY",
) -> str:
    """Pendekeza aina ya order (MARKET/LIMIT/STOP)."""
    if current_price <= 0 or ideal_entry_price <= 0:
        return f"{signal_direction.upper()}_MARKET"
    diff_pips = price_to_pips(symbol, abs(current_price - ideal_entry_price))
    if diff_pips < 3.0:
        return f"{signal_direction.upper()}_MARKET"
    direction = signal_direction.upper()
    if direction == "BUY":
        return "BUY_LIMIT" if ideal_entry_price < current_price else "BUY_STOP"
    else:
        return "SELL_LIMIT" if ideal_entry_price > current_price else "SELL_STOP"

def format_telegram_signal(
    symbol       : str,
    direction    : str,
    entry        : float,
    sl           : float,
    tp           : float,
    lot          : float,
    confidence   : float,
    trade_mode   : str,
    session      : str,
    broker       : str,
    data_source  : str = "yfinance",
) -> str:
    """Tengeneza ujumbe wa Telegram kwa signal mpya."""
    template_key = f"SIGNAL_{direction.upper()}"
    template     = TELEGRAM_TEMPLATES.get(template_key, "")
    if not template:
        return f"Signal: {direction} {symbol} @ {entry}"
    return template.format(
        symbol      = symbol,
        broker      = broker,
        entry       = entry,
        sl          = sl,
        tp          = tp,
        lot         = lot,
        confidence  = confidence * 100,
        trade_mode  = trade_mode,
        session     = session,
        data_source = data_source,
        time        = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
    )


# ==============================================================================
# SEHEMU 29: ENVIRONMENT VARIABLES GUIDE — MWONGOZO WA KUJAZA
# ==============================================================================
# Nakili na ubandike kwenye terminal yako kabla ya kuanza mfumo:
#
# # ── Habari za Soko (TOKENS 1 na 2) ──────────────────────────────────────────
# export MARKET_NEWS_API_1="token_yako_ya_newsapi_au_chanzo_kingine"
# export MARKET_NEWS_API_2="token_yako_ya_marketaux_au_chanzo_kingine"
#
# # ── Deriv API (TOKEN 3) — inahitajika tu kama DERIV_API_ENABLED=True ────────
# export DERIV_API_TOKEN="token_yako_ya_deriv"
# export DERIV_APP_ID="1089"
#
# # ── Exness MT5 Credentials ────────────────────────────────────────────────
# export EXNESS_LOGIN="12345678"          # Nambari ya akaunti yako
# export EXNESS_PASSWORD="nenosiri_lako"  # Nenosiri la MT5
# export EXNESS_MT5_SERVER="Exness-MT5Real4"  # Server (tazama kwenye MT5)
#
# # ── Deriv MT5 Credentials (kama DERIV_API_ENABLED=False) ─────────────────
# export DERIV_LOGIN="12345678"
# export DERIV_PASSWORD="nenosiri_lako"
# export DERIV_MT5_SERVER="Deriv-Server"
#
# # ── Telegram Bot ─────────────────────────────────────────────────────────
# export TELEGRAM_BOT_TOKEN="1234567890:ABCDEFghijklmnop"
# export TELEGRAM_CHAT_ID="123456789"
#
# ==============================================================================

ENV_VARS_REQUIRED: Dict[str, str] = {
    "MARKET_NEWS_API_1" : "Token 1 — Habari za Soko (chanzo #1)",
    "MARKET_NEWS_API_2" : "Token 2 — Habari za Soko (chanzo #2/backup)",
    "EXNESS_LOGIN"      : "Nambari ya akaunti ya Exness MT5",
    "EXNESS_PASSWORD"   : "Nenosiri la Exness MT5",
    "DERIV_LOGIN"       : "Nambari ya akaunti ya Deriv MT5",
    "DERIV_PASSWORD"    : "Nenosiri la Deriv MT5",
}

ENV_VARS_OPTIONAL: Dict[str, str] = {
    "DERIV_API_TOKEN"   : "Token 3 — Deriv API (kama DERIV_API_ENABLED=True)",
    "TELEGRAM_BOT_TOKEN": "Telegram bot token",
    "TELEGRAM_CHAT_ID"  : "Telegram chat ID yako",
    "ALPHA_VANTAGE_KEY" : "Alpha Vantage API key (backup data)",
}


# ==============================================================================
# SEHEMU 30: VALIDATE CONFIG — UKAGUZI KAMILI
# ==============================================================================

def validate_config() -> List[str]:
    """
    Kagua mipangilio yote na rudisha orodha ya makosa/maonyo.
    Returns: List ya makosa (tupu = hakuna makosa)
    """
    errors: List[str] = []
    warnings_list: List[str] = []

    # ── Angalia symbols ────────────────────────────────────────────────────────
    if len(EXNESS_SYMBOLS) != 7:
        errors.append(f"Exness: symbols {len(EXNESS_SYMBOLS)}/7")
    if len(DERIV_SYMBOLS) != 10:
        errors.append(f"Deriv: symbols {len(DERIV_SYMBOLS)}/10")

    # ── Angalia API tokens ─────────────────────────────────────────────────────
    if not API_KEYS.is_news_api_1_configured():
        warnings_list.append("MARKET_NEWS_API_1 haijawekwa — habari zisitafutwe")
    if not API_KEYS.is_news_api_2_configured():
        warnings_list.append("MARKET_NEWS_API_2 haijawekwa — hakuna backup ya habari")
    if DERIV_API_ENABLED and not API_KEYS.is_deriv_api_configured():
        errors.append("DERIV_API_ENABLED=True lakini DERIV_API_TOKEN haijawekwa!")

    # ── Angalia akaunti ────────────────────────────────────────────────────────
    for acc_name, acc in [("ACCOUNT_1", ACCOUNT_1), ("ACCOUNT_2", ACCOUNT_2)]:
        if acc.get("ENABLED", False):
            login = acc.get("LOGIN", 0)
            pwd   = acc.get("PASSWORD", "")
            srv   = acc.get("SERVER", "")
            if not login or login == 0:
                errors.append(f"{acc_name}: LOGIN haijawekwa (ni 0)")
            if str(pwd).startswith("YOUR_"):
                errors.append(f"{acc_name}: PASSWORD haijawekwa")
            if str(srv).startswith("YOUR_"):
                errors.append(f"{acc_name}: SERVER haijawekwa")

    # ── Angalia Telegram ───────────────────────────────────────────────────────
    if TELEGRAM_CONFIG.get("ENABLED", False):
        if not API_KEYS.is_telegram_configured():
            errors.append("Telegram ENABLED=True lakini token/chat_id haijawekwa")

    # ── Angalia lot config ─────────────────────────────────────────────────────
    if LOT_CONFIG["GLOBAL_MIN_LOT"] < 0.001:
        errors.append("GLOBAL_MIN_LOT haiwezi kuwa ndogo kuliko 0.001")
    if LOT_CONFIG["GLOBAL_MAX_LOT"] > 5.0:
        errors.append("GLOBAL_MAX_LOT haiwezi kuzidi 5.0")
    if LOT_CONFIG["GLOBAL_MIN_LOT"] > LOT_CONFIG["GLOBAL_MAX_LOT"]:
        errors.append("GLOBAL_MIN_LOT > GLOBAL_MAX_LOT — kosa!")

    # ── Angalia risk config ────────────────────────────────────────────────────
    if RISK_CONFIG["MAX_DAILY_LOSS_PCT"] > 0.20:
        errors.append("MAX_DAILY_LOSS_PCT > 20% — hatari kubwa sana")
    if LOT_CONFIG["MAX_RISK_PCT_PER_TRADE"] > 0.05:
        warnings_list.append("MAX_RISK_PCT_PER_TRADE > 5% — angalia")

    # ── Angalia kila symbol ─────────────────────────────────────────────────────
    for sym, data in ALL_SYMBOLS.items():
        min_l = float(data.get("min_lot", 0.001))
        max_l = float(data.get("max_lot", 5.0))
        step  = float(data.get("lot_step", 0.001))
        if min_l < 0.001:
            errors.append(f"{sym}: min_lot ({min_l}) < 0.001")
        if max_l > 5.0:
            errors.append(f"{sym}: max_lot ({max_l}) > 5.0")
        if step <= 0:
            errors.append(f"{sym}: lot_step ({step}) lazima > 0")
        if min_l > max_l:
            errors.append(f"{sym}: min_lot > max_lot")

    # ── Angalia magic numbers (zisiwe sawa) ────────────────────────────────────
    magic_vals = [m for m in MAGIC_NUMBERS.values() if m < 999000]
    if len(magic_vals) != len(set(magic_vals)):
        errors.append("Magic numbers zinazorudiwa — kila symbol lazima iwe na nambari yake")

    # Ongeza maonyo kwenye orodha
    all_issues = errors + [f"⚠️  {w}" for w in warnings_list]
    return all_issues

def get_config_summary() -> Dict[str, Any]:
    """Pata muhtasari kamili wa mipangilio ya mfumo."""
    api_status = API_KEYS.summary()
    return {
        "version"               : VERSION,
        "engine_name"           : ENGINE_NAME,
        "live_mode"             : LIVE_MODE,
        "paper_trading"         : PAPER_TRADING,
        "deriv_api_enabled"     : DERIV_API_ENABLED,
        "deriv_interface"       : get_deriv_interface(),
        "account_1_enabled"     : ACCOUNT_1.get("ENABLED", False),
        "account_1_broker"      : ACCOUNT_1.get("BROKER", ""),
        "account_1_login_ok"    : ACCOUNT_1.get("LOGIN", 0) != 0,
        "account_2_enabled"     : ACCOUNT_2.get("ENABLED", False),
        "account_2_broker"      : ACCOUNT_2.get("BROKER", ""),
        "account_2_interface"   : ACCOUNT_2.get("INTERFACE", "MT5"),
        "account_2_login_ok"    : ACCOUNT_2.get("LOGIN", 0) != 0,
        "exness_symbols"        : len(EXNESS_SYMBOLS),
        "deriv_symbols"         : len(DERIV_SYMBOLS),
        "total_symbols"         : len(ALL_SYMBOLS),
        "active_symbols"        : len(get_active_symbols()),
        "synthetic_symbols"     : SYNTHETIC_SYMBOLS,
        "telegram_enabled"      : TELEGRAM_CONFIG.get("ENABLED", False),
        "global_min_lot"        : LOT_CONFIG["GLOBAL_MIN_LOT"],
        "global_max_lot"        : LOT_CONFIG["GLOBAL_MAX_LOT"],
        "max_daily_loss"        : f"{RISK_CONFIG['MAX_DAILY_LOSS_PCT']*100:.1f}%",
        "max_total_pos"         : POSITION_CONFIG["MAX_TOTAL_POSITIONS_ALL"],
        "trading_modes"         : TRADING_MODES_LIST,
        "active_accounts"       : get_active_accounts(),
        "news_api_1_status"     : api_status["news_api_1"],
        "news_api_2_status"     : api_status["news_api_2"],
        "deriv_api_status"      : api_status["deriv_api"],
        "base_dir"              : BASE_DIR,
        "logs_dir"              : LOGS_DIR,
        "data_dir"              : DATA_DIR,
    }


# ==============================================================================
# SEHEMU 31: STARTUP CHECKLIST — UKAGUZI KABLA YA KUANZA
# ==============================================================================

def startup_checklist() -> Tuple[bool, List[str]]:
    """
    Fanya ukaguzi kamili kabla ya kuanza mfumo.
    Returns: (ok_to_start: bool, issues: List[str])
    """
    issues = validate_config()
    critical_errors = [i for i in issues if not i.startswith("⚠️")]
    ok_to_start = len(critical_errors) == 0
    return ok_to_start, issues


# ==============================================================================
# SEHEMU 32: DEMO FUNCTIONS
# ==============================================================================

def print_lot_table(symbol: str = "XAUUSDm", sl_pips: int = 150) -> None:
    """Chapisha jedwali la lot sizes kwa balances tofauti."""
    print(f"\n  {'Balance':>10}  {'Lot 1%':>10}  {'Lot 70%conf':>12}  {'Lot Swing':>10}")
    print("  " + "-" * 48)
    for bal in [50, 100, 200, 500, 1000, 2500, 5000, 10000, 25000]:
        l1 = compute_lot_size_ai(bal, 0, symbol, sl_pips, 0.65, "normal", "LONDON")
        l2 = compute_lot_size_ai(bal, 0, symbol, sl_pips, 0.75, "normal", "LONDON")
        l3 = compute_lot_size_ai(bal, 0, symbol, sl_pips, 0.70, "normal", "LONDON", trade_mode="SWING")
        print(f"  ${bal:>9}  {l1:>10.3f}  {l2:>12.3f}  {l3:>10.3f}")


# ==============================================================================
# SEHEMU 33: MAIN — UTHIBITISHO NA DEMO
# ==============================================================================

if __name__ == "__main__":
    print("=" * 76)
    print(f"  {ENGINE_NAME}")
    print(f"  CONFIG.PY v{VERSION} — Uthibitisho wa Mfumo")
    print("=" * 76)

    summary = get_config_summary()

    print(f"\n  ── Hali ya Mfumo ──")
    print(f"  Live Mode      : {summary['live_mode']}")
    print(f"  Paper Trading  : {summary['paper_trading']}")
    print(f"  Deriv API      : {'AKTIF (WS_API)' if DERIV_API_ENABLED else 'IMEZIMWA (MT5)'}")
    print(f"\n  ── Akaunti ──")
    print(f"  Account 1 (Exness): {'ON' if summary['account_1_enabled'] else 'OFF'} | Login: {'✅' if summary['account_1_login_ok'] else '❌ HAIJAWEKWA'}")
    print(f"  Account 2 (Deriv) : {'ON' if summary['account_2_enabled'] else 'OFF'} | Interface: {summary['account_2_interface']} | Login: {'✅' if summary['account_2_login_ok'] else '❌ HAIJAWEKWA'}")

    print(f"\n  ── API Tokens ──")
    print(f"  Token 1 (News #1): {summary['news_api_1_status']}")
    print(f"  Token 2 (News #2): {summary['news_api_2_status']}")
    print(f"  Token 3 (Deriv)  : {summary['deriv_api_status']}")

    print(f"\n  ── Symbols ──")
    print(f"  Exness   : {summary['exness_symbols']} symbols ({', '.join(EXNESS_SYMBOL_LIST)})")
    print(f"  Deriv    : {summary['deriv_symbols']} symbols ({', '.join(DERIV_SYMBOL_LIST[:5])}...)")
    print(f"  Synthetic: {summary['synthetic_symbols']}")
    print(f"  Jumla    : {summary['total_symbols']}")

    print(f"\n  ── Mipangilio ──")
    print(f"  Min/Max Lot    : {summary['global_min_lot']} / {summary['global_max_lot']}")
    print(f"  Max Daily DD   : {summary['max_daily_loss']}")
    print(f"  Telegram       : {'ON' if summary['telegram_enabled'] else 'OFF'}")

    print(f"\n  ── Saraka ──")
    print(f"  BASE  : {summary['base_dir']}")
    print(f"  LOGS  : {summary['logs_dir']}")
    print(f"  DATA  : {summary['data_dir']}")

    print(f"\n  ── Validation ──")
    ok, issues = startup_checklist()
    if issues:
        print(f"  {'✅ OK' if ok else '❌ MAKOSA YALIYOPATIKANA'}:")
        for issue in issues:
            prefix = "     ⚠️ " if issue.startswith("⚠️") else "     ❌ "
            print(f"{prefix}{issue.lstrip('⚠️  ')}")
    else:
        print("  ✅ Validation imepita — mfumo uko tayari!")

    print(f"\n  ── P&L Demo ──")
    tests = [
        ("EURUSDm", 1.0, 1.10000, 1.10500, "BUY"),
        ("XAUUSDm", 0.1, 2000.00, 2015.00, "BUY"),
        ("USDJPYm", 1.0, 150.000, 149.500, "SELL"),
    ]
    print(f"  {'Symbol':15} {'Lot':>5} {'Open':>10} {'Close':>10} {'Dir':>5} → {'P&L':>10}")
    print("  " + "-" * 58)
    for sym, lot, op, cl, dr in tests:
        pnl = compute_pnl(sym, lot, op, cl, dr)
        print(f"  {sym:15} {lot:>5.3f} {op:>10.3f} {cl:>10.3f} {dr:>5} → ${pnl:>9.2f}")

    print(f"\n  ── Lot Size Table (XAUUSDm, SL=150 pips) ──")
    print_lot_table("XAUUSDm", 150)

    print("\n" + "=" * 76)
    print(f"  ✅ CONFIG.PY v{VERSION} imepakiwa")
    print(f"  {'DERIV API: AKTIF (WebSocket)' if DERIV_API_ENABLED else 'DERIV API: IMEZIMWA (tumia MT5)'}")
    print(f"  ⚠️  ONYO: Weka credentials za akaunti halisi kabla ya kutumia live!")
    print(f"  ⚠️  ONYO: LIVE_MODE=True TU baada ya demo kupita vizuri!")
    print("=" * 76)
