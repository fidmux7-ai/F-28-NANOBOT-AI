#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
╔══════════════════════════════════════════════════════════════════════════════╗
║                                                                              ║
║    🤖 NANOBOT AI — INSTITUTIONAL TRADING ENGINE v14.0.0                     ║
║    ⚡ DUAL BROKER | MT5 + MT4 | REAL-TIME | AI-POWERED                      ║
║                                                                              ║
╠══════════════════════════════════════════════════════════════════════════════╣
║  CONFIG.PY — MIPANGILIO KUU YA MFUMO WOTE                                   ║
║  Toleo  : 14.0.0                                                             ║
║  Tarehe : 2026                                                               ║
╠══════════════════════════════════════════════════════════════════════════════╣
║                                                                              ║
║  BROKERS ZINAZOTUMIKA:                                                       ║
║  ┌─────────────────────────────────────────────────────────────────────┐    ║
║  │  BROKER 0 — EXNESS    (MT5)  → ACCOUNT_0  → XAUUSDm, EURUSDm...   │    ║
║  │  BROKER 1 — DERIV     (MT5)  → ACCOUNT_1  → XAUUSD, V75, V90...   │    ║
║  │  BROKER 2 — DERIV MT4 (MT4)  → ACCOUNT_MT4→ XAUUSD (MT4 only)    │    ║
║  └─────────────────────────────────────────────────────────────────────┘    ║
║                                                                              ║
║  SWICHI KUU — ACCOUNT:                                                       ║
║    ACCOUNT = 0  → Tumia EXNESS tu                                            ║
║    ACCOUNT = 1  → Tumia DERIV MT5 tu                                         ║
║    ACCOUNT = 2  → Tumia WOTE (Exness + Deriv MT5) kwa pamoja               ║
║                                                                              ║
║  NOTIFICATIONS:                                                              ║
║    🔔 Telegram  → ENABLED = True/False  (KALI — arifa za moja kwa moja)    ║
║    📧 Email     → ENABLED = True/False  (Backup + Daily report tu)          ║
║                                                                              ║
╚══════════════════════════════════════════════════════════════════════════════╝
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
from typing import Any, Dict, List, Optional, Tuple, Union

# ── Python version check ───────────────────────────────────────────────────────
_MIN_PY = (3, 9)
if sys.version_info < _MIN_PY:
    raise RuntimeError(
        f"NanoBot v14 inahitaji Python {_MIN_PY[0]}.{_MIN_PY[1]}+. "
        f"Una {sys.version_info.major}.{sys.version_info.minor}."
    )

# ──────────────────────────────────────────────────────────────────────────────
#  SEHEMU 1 ║ HALI YA MFUMO
# ──────────────────────────────────────────────────────────────────────────────
#
#  HATUA ZA KUANZA (kwa mara ya kwanza):
#    1. LIVE_MODE   = False   ← ANZA HAPA — paper/demo
#    2. PAPER_TRADING = True  ← Haitumii orders halisi
#    3. Weka credentials za broker chini (ACCOUNT_0, ACCOUNT_1)
#    4. Jaribu kwa demo → angalia matokeo → kisha LIVE_MODE = True
#
# ──────────────────────────────────────────────────────────────────────────────

LIVE_MODE     : bool = False   # ⚠️  False = salama | True = pesa halisi
PAPER_TRADING : bool = True    # True = simulation kamili
BACKTEST_MODE : bool = False   # True = tumia data ya historia
DEBUG_MODE    : bool = False   # True = log kina zaidi

VERSION       : str  = "14.0.0"
ENGINE_NAME   : str  = "NanoBot AI Dual-Broker Institutional Engine"

# ──────────────────────────────────────────────────────────────────────────────
#  SEHEMU 2 ║ SWICHI KUU — BROKER SELECTOR
# ──────────────────────────────────────────────────────────────────────────────
#
#  ┌─────────────────────────────────────────────────────────────────────────┐
#  │                     📊 ACCOUNT SELECTOR                                 │
#  │                                                                         │
#  │  ACCOUNT = 0  →  Tumia EXNESS tu  (MT5)                                │
#  │  ACCOUNT = 1  →  Tumia DERIV tu   (MT5)                                │
#  │  ACCOUNT = 2  →  Tumia WOTE       (Exness + Deriv MT5 pamoja)          │
#  │                                                                         │
#  │  Mfano: Weka 0 → hii inamaanisha unatumia EXNESS ACCOUNT sasa         │
#  │         Weka 1 → hii inamaanisha unatumia DERIV ACCOUNT sasa          │
#  │         Weka 2 → broker wote wanafanya kazi kwa wakati mmoja          │
#  └─────────────────────────────────────────────────────────────────────────┘
#
# ──────────────────────────────────────────────────────────────────────────────

ACCOUNT : int = 0   # 0 = EXNESS | 1 = DERIV MT5 | 2 = WOTE

# ──────────────────────────────────────────────────────────────────────────────
#  SEHEMU 3 ║ MT5 PLATFORM SWITCH
# ──────────────────────────────────────────────────────────────────────────────
#
#  MT5_ENABLED = True/False  → Ruhusu/Zuia muunganisho wa MetaTrader 5
#  MT4_ENABLED = True/False  → Ruhusu/Zuia muunganisho wa MetaTrader 4
#
#  NOTE: MT4 inahitaji bridge ya tatu (DWX Connect au mfano wake)
#        kwa sababu MT4 haina Python library ya moja kwa moja.
# ──────────────────────────────────────────────────────────────────────────────

MT5_ENABLED : bool = True    # MetaTrader 5 — moja kwa moja (MetaTrader5 package)
MT4_ENABLED : bool = False   # MetaTrader 4 — inahitaji bridge (DWX/ZMQ)

# ──────────────────────────────────────────────────────────────────────────────
#  SEHEMU 4 ║ ACCOUNT_0 — EXNESS (MT5)
# ──────────────────────────────────────────────────────────────────────────────
#
#  Jinsi ya kujaza credentials:
#    Njia SALAMA (inayopendekezwa):
#      Weka kwenye environment variables (terminal/command prompt):
#        Windows: set EXNESS_LOGIN=12345678
#        Linux:   export EXNESS_LOGIN=12345678
#
#    Njia ya haraka (kwa testing — si production):
#      Badilisha "0" na nambari yako ya login moja kwa moja hapa
#
#  SERVERS ZA EXNESS:
#    Demo:  Exness-MT5Trial  |  Exness-MT5Trial4
#    Live:  Exness-MT5Real   |  Exness-MT5Real4  |  Exness-MT5Real8
#
# ──────────────────────────────────────────────────────────────────────────────

def _int(v: str, d: int = 0) -> int:
    try:    return int(str(v).strip())
    except: return d

ACCOUNT_0 : Dict[str, Any] = {

    # ── Swichi za Akaunti ─────────────────────────────────────────────────────
    "ENABLED"       : True,          # True = ON | False = OFF kabisa
    "BROKER"        : "EXNESS",
    "PLATFORM"      : "MT5",

    # ── Credentials ───────────────────────────────────────────────────────────
    # 🔑 Weka nambari yako ya LOGIN hapa au kwa env variable EXNESS_LOGIN
    "LOGIN"         : _int(os.getenv("EXNESS_LOGIN",    "0")),
    "PASSWORD"      : os.getenv("EXNESS_PASSWORD",      ""),   # ← Weka password yako
    "SERVER"        : os.getenv("EXNESS_SERVER",         "Exness-MT5Real4"),

    # ── Aina ya Akaunti ───────────────────────────────────────────────────────
    "IS_DEMO"       : True,          # True = Demo | False = Live (pesa halisi)
    "ACCOUNT_TYPE"  : "Standard",    # Standard | Raw Spread | Pro | Zero
    "CURRENCY"      : "USD",
    "LEVERAGE"      : "1:2000",

    # ── Mipangilio ya Muunganisho ──────────────────────────────────────────────
    "TIMEOUT_SEC"   : 30,
    "RETRY_MAX"     : 5,
    "RETRY_DELAY"   : 3.0,
    "MT5_PATH"      : os.getenv("EXNESS_MT5_PATH", ""),  # Wazi = auto-detect

    # ── Vikwazo vya Risk ──────────────────────────────────────────────────────
    "MAX_POSITIONS_TOTAL"       : 21,   # max trades wazi kwa wakati mmoja
    "MAX_POSITIONS_PER_SYMBOL"  : 3,
    "MAX_DAILY_LOSS_PCT"        : 0.05,
    "MAX_DRAWDOWN_PCT"          : 0.15,

    # ── Symbols za Exness ─────────────────────────────────────────────────────
    "SYMBOLS" : [
        "XAUUSDm",  # Gold
        "EURUSDm",  # Euro/Dollar
        "GBPUSDm",  # Pound/Dollar
        "USDJPYm",  # Dollar/Yen
        "BTCUSDm",  # Bitcoin
        "USTECHm",  # NASDAQ
        "US30m",    # Dow Jones
    ],

    "NOTES" : "Exness MT5 — Forex, Crypto, Indices (symbols na 'm' mwisho)",
}

# ──────────────────────────────────────────────────────────────────────────────
#  SEHEMU 5 ║ ACCOUNT_1 — DERIV (MT5)
# ──────────────────────────────────────────────────────────────────────────────
#
#  JINSI YA KUPATA DERIV MT5 CREDENTIALS:
#    1. Ingia https://app.deriv.com
#    2. Nenda: Settings → MT5 Accounts
#    3. Unda au angalia account yako ya MT5
#    4. Pata: Login number, Password, Server name
#
#  SERVERS ZA DERIV MT5:
#    Demo:  Deriv-Demo   |  DerivDemo-Server
#    Live:  Deriv-Server |  DerivLimited-Server
#
# ──────────────────────────────────────────────────────────────────────────────

ACCOUNT_1 : Dict[str, Any] = {

    # ── Swichi za Akaunti ─────────────────────────────────────────────────────
    "ENABLED"       : True,          # True = ON | False = OFF
    "BROKER"        : "DERIV",
    "PLATFORM"      : "MT5",

    # ── Credentials ───────────────────────────────────────────────────────────
    # 🔑 Weka nambari yako ya DERIV MT5 LOGIN hapa au kwa env variable
    "LOGIN"         : _int(os.getenv("DERIV_MT5_LOGIN",    "0")),
    "PASSWORD"      : os.getenv("DERIV_MT5_PASSWORD",      ""),   # ← Weka password yako
    "SERVER"        : os.getenv("DERIV_MT5_SERVER",         "Deriv-Server"),

    # ── Aina ya Akaunti ───────────────────────────────────────────────────────
    "IS_DEMO"       : True,
    "ACCOUNT_TYPE"  : "Financial",   # Financial | Synthetic
    "CURRENCY"      : "USD",
    "LEVERAGE"      : "1:1000",

    # ── Mipangilio ya Muunganisho ──────────────────────────────────────────────
    "TIMEOUT_SEC"   : 30,
    "RETRY_MAX"     : 5,
    "RETRY_DELAY"   : 3.0,
    "MT5_PATH"      : os.getenv("DERIV_MT5_PATH", ""),  # Wazi = auto-detect

    # ── Vikwazo vya Risk ──────────────────────────────────────────────────────
    "MAX_POSITIONS_TOTAL"       : 30,   # Deriv ina symbols nyingi zaidi
    "MAX_POSITIONS_PER_SYMBOL"  : 3,
    "MAX_DAILY_LOSS_PCT"        : 0.05,
    "MAX_DRAWDOWN_PCT"          : 0.15,

    # ── Symbols za Deriv MT5 ──────────────────────────────────────────────────
    "SYMBOLS" : [
        # Forex (bila 'm' — Deriv format)
        "XAUUSD",           # Gold
        "EURUSD",           # Euro/Dollar
        "GBPUSD",           # Pound/Dollar
        "USDJPY",           # Dollar/Yen
        "BTCUSD",           # Bitcoin
        "USTECH",           # NASDAQ
        "US30",             # Dow Jones
        # Synthetic Indices — kipekee kwa Deriv
        "Volatility 75 Index",
        "Volatility 90 Index",
        "Volatility 25 Index",
        "Volatility 50 Index",
        "Volatility 100 Index",
        "Crash 500 Index",
        "Boom 500 Index",
        "Step Index",
        "USOil",            # Oil
    ],

    # ── Deriv WebSocket Symbol Mapping (MT5 → WS) ────────────────────────────
    "WS_SYMBOL_MAP" : {
        "Volatility 75 Index"  : "R_75",
        "Volatility 90 Index"  : "R_90",
        "Volatility 25 Index"  : "R_25",
        "Volatility 50 Index"  : "R_50",
        "Volatility 100 Index" : "R_100",
        "Crash 500 Index"      : "CRASH500",
        "Boom 500 Index"       : "BOOM500",
        "Step Index"           : "STPIDX",
        "XAUUSD"               : "frxXAUUSD",
        "BTCUSD"               : "cryBTCUSD",
        "EURUSD"               : "frxEURUSD",
        "GBPUSD"               : "frxGBPUSD",
        "USDJPY"               : "frxUSDJPY",
        "USTECH"               : "OTC_NDX",
        "US30"                 : "OTC_DJI",
        "USOil"                : "OTC_USOIL",
    },

    "NOTES" : "Deriv MT5 — Forex + Synthetic Indices (Volatility, Crash, Boom)",
}

# ──────────────────────────────────────────────────────────────────────────────
#  SEHEMU 6 ║ ACCOUNT_MT4 — DERIV (MT4) — BRIDGE ONLY
# ──────────────────────────────────────────────────────────────────────────────
#
#  ⚠️  MT4 HAIHITAJI METATRADER4 IWE IMEFUNGULIWA kwa mfumo huu.
#     Unatumia bridge ya DWX Connect (au ZeroMQ) kupeleka amri.
#     Mfumo unahitaji DWX_Bridge kuwa ikiimbia kwenye MT4 yako.
#
#  JINSI YA KUANZISHA MT4 BRIDGE:
#    1. Pakua DWX Connect: https://github.com/darwinex/dwx-zeromq-connector
#    2. Weka Expert Advisor "DWX_ZeroMQ_Server" kwenye MT4 yako
#    3. Wezesha EA (Allow DLL + Allow WebRequests)
#    4. Bridge itasikiliza kwa localhost:32768
#
#  KWA MT4 UNAHITAJI TU:
#    LOGIN  → nambari ya akaunti yako ya Deriv MT4
#    PASSWORD → password yako
#    SERVER   → server ya Deriv MT4
#
# ──────────────────────────────────────────────────────────────────────────────

ACCOUNT_MT4 : Dict[str, Any] = {

    # ── Swichi ────────────────────────────────────────────────────────────────
    "ENABLED"       : False,         # True = ON | False = OFF (default OFF)
    "BROKER"        : "DERIV",
    "PLATFORM"      : "MT4",

    # ── Credentials — WEKA LOGIN, PASSWORD, SERVER TU ─────────────────────────
    # 🔑 Hizi tu ndizo unahitaji kujaza kwa MT4
    "LOGIN"         : _int(os.getenv("DERIV_MT4_LOGIN",    "0")),
    "PASSWORD"      : os.getenv("DERIV_MT4_PASSWORD",      ""),
    "SERVER"        : os.getenv("DERIV_MT4_SERVER",         "Deriv-Demo"),

    # ── MT4 Bridge Settings (DWX Connect / ZeroMQ) ────────────────────────────
    "BRIDGE_HOST"   : "localhost",
    "BRIDGE_PORT_PUSH"   : 32768,   # Kutuma amri → MT4
    "BRIDGE_PORT_PULL"   : 32769,   # Kupokea matokeo ← MT4
    "BRIDGE_PORT_SUB"    : 32770,   # Subscribe taarifa za soko
    "BRIDGE_TIMEOUT_SEC" : 10,

    "IS_DEMO"       : True,
    "CURRENCY"      : "USD",

    # ── Symbols za MT4 ────────────────────────────────────────────────────────
    "SYMBOLS" : ["XAUUSD", "EURUSD", "GBPUSD", "USDJPY"],

    "NOTES" : (
        "Deriv MT4 — Bridge kupitia DWX Connect/ZeroMQ. "
        "Huhitaji MT4 iwe wazi SIKU ZOTE — bridge inafanya kazi. "
        "Weka LOGIN, PASSWORD, SERVER tu — mfumo unajua kinachofuata."
    ),
}

# ──────────────────────────────────────────────────────────────────────────────
#  SEHEMU 7 ║ ACTIVE BROKER RESOLVER
# ──────────────────────────────────────────────────────────────────────────────
#
#  Kulingana na ACCOUNT value (0/1/2), mfumo unachagua broker wa kutumia.
#
# ──────────────────────────────────────────────────────────────────────────────

def get_active_accounts() -> List[Dict[str, Any]]:
    """
    Rudisha orodha ya accounts zinazofanya kazi sasa.

    Returns
    -------
    list ya ACCOUNT dicts zinazofanya kazi kulingana na ACCOUNT selector.
    """
    if ACCOUNT == 0:
        accts = [ACCOUNT_0] if ACCOUNT_0["ENABLED"] else []
    elif ACCOUNT == 1:
        accts = [ACCOUNT_1] if ACCOUNT_1["ENABLED"] else []
    elif ACCOUNT == 2:
        accts = [a for a in [ACCOUNT_0, ACCOUNT_1] if a["ENABLED"]]
    else:
        accts = []

    # Ongeza MT4 kama imewezeshwa
    if MT4_ENABLED and ACCOUNT_MT4["ENABLED"]:
        accts.append(ACCOUNT_MT4)

    return accts


def get_active_symbols() -> List[str]:
    """Pata symbols zote za accounts zinazofanya kazi."""
    seen = set()
    syms = []
    for acct in get_active_accounts():
        for s in acct.get("SYMBOLS", []):
            if s not in seen:
                seen.add(s)
                syms.append(s)
    return syms


def get_broker_for_symbol(symbol: str) -> str:
    """Pata broker inayomiliki symbol fulani."""
    for acct in get_active_accounts():
        if symbol in acct.get("SYMBOLS", []):
            return acct["BROKER"]
    return "UNKNOWN"


def get_platform_for_symbol(symbol: str) -> str:
    """Pata platform (MT5/MT4) inayomiliki symbol fulani."""
    for acct in get_active_accounts():
        if symbol in acct.get("SYMBOLS", []):
            return acct["PLATFORM"]
    return "MT5"


def get_account_selector_label() -> str:
    """Pata maelezo ya selector ya sasa."""
    labels = {
        0: "📊 EXNESS tu (MT5)",
        1: "📊 DERIV tu (MT5)",
        2: "📊 EXNESS + DERIV wote (MT5 × 2)",
    }
    base = labels.get(ACCOUNT, f"? (ACCOUNT={ACCOUNT})")
    if MT4_ENABLED and ACCOUNT_MT4["ENABLED"]:
        base += " + DERIV MT4"
    return base


# ──────────────────────────────────────────────────────────────────────────────
#  SEHEMU 8 ║ SARAKA NA FAILI
# ──────────────────────────────────────────────────────────────────────────────

def _safe_dir(path: str) -> str:
    try:
        os.makedirs(path, exist_ok=True)
        test = os.path.join(path, ".test")
        open(test, "w").close()
        os.remove(test)
        return path
    except Exception:
        fb = os.path.join("/tmp", "nanobot", os.path.basename(path))
        os.makedirs(fb, exist_ok=True)
        return fb

def _base_dir() -> str:
    env = os.getenv("NANOBOT_BASE_DIR", "")
    if env and os.path.isdir(env):
        return env
    try:    return os.path.dirname(os.path.abspath(__file__))
    except: return os.getcwd()

BASE_DIR    = _base_dir()
LOGS_DIR    = _safe_dir(os.path.join(BASE_DIR, "logs"))
DATA_DIR    = _safe_dir(os.path.join(BASE_DIR, "data"))
MODELS_DIR  = _safe_dir(os.path.join(BASE_DIR, "models"))
STATE_DIR   = _safe_dir(os.path.join(BASE_DIR, "state"))
EXPORTS_DIR = _safe_dir(os.path.join(BASE_DIR, "exports"))
REPORTS_DIR = _safe_dir(os.path.join(BASE_DIR, "reports"))
CACHE_DIR   = _safe_dir(os.path.join(BASE_DIR, "cache"))
DB_DIR      = _safe_dir(os.path.join(BASE_DIR, "db"))

STATE_FILE          = os.path.join(STATE_DIR,   "bot_state.json")
TRADE_LOG_CSV       = os.path.join(LOGS_DIR,    "trades.csv")
TRADE_LOG_JSON      = os.path.join(DATA_DIR,    "trades.json")
PERFORMANCE_FILE    = os.path.join(DATA_DIR,    "performance.json")
ERROR_LOG_FILE      = os.path.join(LOGS_DIR,    "errors.log")
MAIN_LOG_FILE       = os.path.join(LOGS_DIR,    "nanobot.log")
LEARNING_DB_FILE    = os.path.join(DB_DIR,      "learning.db")
JOURNAL_DB_FILE     = os.path.join(DB_DIR,      "journal.db")
EQUITY_LOG_FILE     = os.path.join(DATA_DIR,    "equity_curve.json")
DAILY_REPORT_FILE   = os.path.join(REPORTS_DIR, "daily_report.json")
BACKTEST_FILE       = os.path.join(REPORTS_DIR, "backtest.json")

# ──────────────────────────────────────────────────────────────────────────────
#  SEHEMU 9 ║ 🔔 TELEGRAM — ARIFA ZA MOJA KWA MOJA (KALI NA REAL-TIME)
# ──────────────────────────────────────────────────────────────────────────────
#
#  JINSI YA KUPATA BOT TOKEN:
#    1. Fungua Telegram → tafuta @BotFather
#    2. Tuma /newbot → fuata maelekezo → pata TOKEN
#    3. Tuma ujumbe mwowote kwa bot yako
#    4. Nenda: https://api.telegram.org/bot{TOKEN}/getUpdates
#    5. Tafuta "chat":{"id": ← hiyo ndiyo CHAT_ID yako
#
#  JINSI YA KUWEKA:
#    Njia salama (env variable):
#      export TELEGRAM_TOKEN="1234567890:ABCdefGHIjklMNOpqrSTUvwxYZ"
#      export TELEGRAM_CHAT_ID="123456789"
#    Au weka moja kwa moja hapa chini
#
# ──────────────────────────────────────────────────────────────────────────────

TELEGRAM_CONFIG : Dict[str, Any] = {

    # ── 🔴 Swichi Kuu ─────────────────────────────────────────────────────────
    "ENABLED"               : False,   # ← Badilisha True kama token umeweka

    # ── 🔑 Credentials ────────────────────────────────────────────────────────
    "BOT_TOKEN"             : os.getenv("TELEGRAM_TOKEN",   ""),
    "CHAT_ID"               : os.getenv("TELEGRAM_CHAT_ID", ""),
    "GROUP_ID"              : os.getenv("TELEGRAM_GROUP_ID",""),  # Wazi = hapana group

    # ── 📬 Aina za Arifa (kila moja inaweza kuzimwa peke yake) ────────────────
    "ALERTS" : {
        "TRADE_OPEN"        : True,   # 🟢 Biashara imefunguliwa
        "TRADE_CLOSE"       : True,   # 🔴 Biashara imefungwa
        "TRADE_MODIFY"      : True,   # ✏️  SL/TP imebadilishwa
        "BREAKEVEN"         : True,   # 🔒 SL → Break Even
        "PARTIAL_CLOSE"     : True,   # 📊 Sehemu imefungwa (TP1/TP2)
        "TRAILING_STOP"     : False,  # 🏃 Trailing update (nyingi sana — OFF)
        "SIGNAL_FOUND"      : True,   # 🎯 Signal mpya imepatikana
        "SIGNAL_REJECTED"   : False,  # ❌ Signal ilikataliwa (OFF kwa default)
        "DAILY_REPORT"      : True,   # 📊 Ripoti ya siku (saa 21 UTC)
        "WEEKLY_REPORT"     : True,   # 📈 Ripoti ya wiki (Jumamosi)
        "RISK_ALERT"        : True,   # ⚠️  Onyo la hatari
        "DRAWDOWN_ALERT"    : True,   # 📉 Drawdown imezidi
        "EMERGENCY_STOP"    : True,   # 🚨 Emergency stop
        "MT5_STATUS"        : True,   # 🔌 MT5 connect/disconnect
        "ACCOUNT_UPDATE"    : True,   # 💰 Balance imebadilika sana
        "HEARTBEAT"         : False,  # 💓 Ping ya maisha (OFF default)
        "SESSION_START"     : False,  # 🕐 Session imeanza (OFF)
        "ERROR"             : True,   # 🔴 Makosa ya mfumo
    },

    # ── ⚙️  Mipangilio ya Kutuma ────────────────────────────────────────────────
    "TIMEOUT_SEC"           : 10,
    "RETRY_MAX"             : 3,
    "RETRY_DELAY_SEC"       : 2.0,
    "RATE_LIMIT_PER_MIN"    : 20,
    "MAX_MSG_LENGTH"        : 4096,
    "PARSE_MODE"            : "HTML",   # HTML | Markdown
    "DISABLE_PREVIEW"       : True,     # Zima URL preview

    # ── 📅 Ratiba za Ripoti ────────────────────────────────────────────────────
    "DAILY_REPORT_HOUR_UTC" : 21,       # Tuma ripoti saa 21:00 UTC
    "WEEKLY_REPORT_DAY"     : 6,        # 6 = Jumamosi
    "HEARTBEAT_INTERVAL_MIN": 60,       # Ping kila saa (kama ENABLED)

    # ── 📏 Thresholds za Kutuma ─────────────────────────────────────────────────
    "MIN_CONFIDENCE_ALERT"  : 0.60,     # Tuma signal kama confidence ≥ 60%
    "DRAWDOWN_ALERT_PCT"    : 0.05,     # Tuma onyo kama drawdown ≥ 5%
    "BALANCE_CHANGE_ALERT_PCT": 0.03,   # Tuma kama balance inabadilika ≥ 3%
}

# ──────────────────────────────────────────────────────────────────────────────
#  SEHEMU 10 ║ 💬 TELEGRAM MESSAGES — TEMPLATES ZA ARIFA
# ──────────────────────────────────────────────────────────────────────────────
#
#  Emoji zilizochaguliwa kwa makini — kila moja ina maana:
#  🤖 = NanoBot AI        ⚡ = Signal nguvu     🎯 = Target/TP
#  🟢 = BUY / Faida       🔴 = SELL / Hasara    🛡️ = Stop Loss
#  📊 = Takwimu           💰 = Pesa/Bei          🏆 = Ushindi mkubwa
#  🚨 = Dharura           ⚠️  = Onyo              💓 = Maisha ya mfumo
#  🔌 = Muunganisho       🔒 = Break Even         📈 = Juu
#  📉 = Chini             💎 = Signal ya hali ya juu
#
# ──────────────────────────────────────────────────────────────────────────────

TG_MSGS : Dict[str, str] = {

    # ── 🟢 Biashara Imefunguliwa ───────────────────────────────────────────────
    "TRADE_OPEN" : (
        "╔══════════════════════════╗\n"
        "║  🤖 <b>NANOBOT AI</b> — <b>BIASHARA MPYA</b>  ║\n"
        "╚══════════════════════════╝\n"
        "\n"
        "{direction_icon} <b>{direction}</b> — <code>{symbol}</code>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "🏷️  Ticket    : <code>#{ticket}</code>\n"
        "🏦  Broker    : <code>{broker}</code>\n"
        "💰  Bei ya Kuingia : <code>{entry}</code>\n"
        "🛡️  Stop Loss  : <code>{sl}</code>  <i>({sl_pips:.0f} pips)</i>\n"
        "🎯  TP1       : <code>{tp1}</code>  <i>({tp1_pips:.0f} pips)</i>\n"
        "🎯  TP2       : <code>{tp2}</code>\n"
        "🎯  TP3       : <code>{tp3}</code>\n"
        "📦  Lot       : <code>{lot}</code>\n"
        "💵  Risk      : <code>${risk_usd:.2f}</code>  <i>({risk_pct:.1f}%)</i>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "⚡  Confidence : <code>{confidence:.0f}%</code>\n"
        "🏅  Score     : <code>{score:.1f}/100</code>\n"
        "📡  Timeframe : <code>{timeframe}</code>\n"
        "🕐  Session   : <code>{session}</code>\n"
        "⏱️  Mode      : <code>{mode}</code>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "📅  <i>{time} UTC</i>\n"
        "<i>⚠️ Angalia akaunti yako kila wakati</i>"
    ),

    # ── 🔴 Biashara Imefungwa ──────────────────────────────────────────────────
    "TRADE_CLOSE" : (
        "╔══════════════════════════╗\n"
        "║  🤖 <b>NANOBOT AI</b> — <b>BIASHARA IMEFUNGWA</b>  ║\n"
        "╚══════════════════════════╝\n"
        "\n"
        "{pnl_icon} <b>{pnl_label}</b> — <code>{symbol}</code>  {direction_icon}\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "🏷️  Ticket    : <code>#{ticket}</code>\n"
        "💵  P / L     : <b>{pnl_sign}${pnl_abs:.2f}</b>  <i>({pips:+.1f} pips)</i>\n"
        "📋  Sababu    : <code>{reason}</code>\n"
        "💰  Bei ya Kufunga : <code>{close_price}</code>\n"
        "⏱️  Muda      : <code>{duration}</code>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "💰  Balance   : <code>${balance:.2f}</code>\n"
        "📊  Equity    : <code>${equity:.2f}</code>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "📅  <i>{time} UTC</i>"
    ),

    # ── 🎯 Signal Imepatikana ──────────────────────────────────────────────────
    "SIGNAL" : (
        "╔══════════════════════════╗\n"
        "║  🤖 <b>NANOBOT AI</b> — <b>SIGNAL {direction}</b>  ║\n"
        "╚══════════════════════════╝\n"
        "\n"
        "{direction_icon} <b>{direction}</b> — <code>{symbol}</code>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "💰  Entry     : <code>{entry}</code>\n"
        "🛡️  Stop Loss  : <code>{sl}</code>  <i>({sl_pips:.0f} pips)</i>\n"
        "🎯  TP1       : <code>{tp1}</code>\n"
        "🎯  TP2       : <code>{tp2}</code>\n"
        "📦  Lot Inayopendekeza : <code>{lot}</code>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "⚡  Confidence : <code>{confidence:.0f}%</code>\n"
        "🏅  Score     : <code>{score:.1f}/100</code>\n"
        "📡  Timeframe : <code>{timeframe}</code>\n"
        "🕐  Session   : <code>{session}</code>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "🔎  Ishara    : <code>{signals}</code>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "📅  <i>{time} UTC</i>"
    ),

    # ── 🔒 Break Even ─────────────────────────────────────────────────────────
    "BREAKEVEN" : (
        "🔒  <b>BREAK EVEN — Capital Inalindwa!</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "📊  <code>{symbol}</code>  {direction_icon}  |  <code>#{ticket}</code>\n"
        "🛡️  SL mpya   : <code>{new_sl}</code>\n"
        "📝  Ilikuwa   : <code>{old_sl}</code>\n"
        "💚  Faida imelindwa ✅\n"
        "📅  <i>{time} UTC</i>"
    ),

    # ── 📊 Partial Close ──────────────────────────────────────────────────────
    "PARTIAL_CLOSE" : (
        "📊  <b>SEHEMU IMEFUNGWA — TP{tp_level}</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "📊  <code>{symbol}</code>  |  <code>#{ticket}</code>\n"
        "📦  Lot iliyofungwa : <code>{closed_lot}</code>  <i>({pct:.0f}%)</i>\n"
        "💵  P/L sehemu     : <b>{pnl_sign}${partial_pnl:.2f}</b>\n"
        "📦  Lot iliyobaki  : <code>{remaining_lot}</code>\n"
        "🛡️  SL imesogezwa  : <code>{new_sl}</code>\n"
        "📅  <i>{time} UTC</i>"
    ),

    # ── 📊 Ripoti ya Siku ──────────────────────────────────────────────────────
    "DAILY_REPORT" : (
        "╔══════════════════════════════════╗\n"
        "║  📊 <b>RIPOTI YA SIKU — NANOBOT AI</b>  ║\n"
        "╚══════════════════════════════════╝\n"
        "\n"
        "📅  Tarehe    : <b>{date}</b>\n"
        "🏦  Broker    : <code>{broker}</code>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "💰  Balance   : <b>${balance:.2f}</b>\n"
        "📈  Equity    : <b>${equity:.2f}</b>\n"
        "💵  P/L Leo   : {pnl_icon} <b>{pnl_sign}${daily_pnl:.2f}</b>  <i>({daily_pct:+.2f}%)</i>\n"
        "📉  Drawdown  : <code>{drawdown:.2f}%</code>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "📊  Biashara Zote : <code>{total_trades}</code>\n"
        "✅  Zilishinda   : <code>{wins}</code>  <i>({win_rate:.1f}%)</i>\n"
        "❌  Zilishindwa  : <code>{losses}</code>\n"
        "⚡  Profit Factor : <code>{profit_factor:.2f}</code>\n"
        "📈  Biashara Bora : <b>${best_trade:.2f}</b>\n"
        "📉  Mbaya Zaidi   : <b>-${worst_trade:.2f}</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "{symbols_breakdown}"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "🔌  MT5 Status    : <code>{mt5_status}</code>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "🤖  <i>NanoBot AI v{version} — Imefanya kazi {uptime}</i>"
    ),

    # ── 📈 Ripoti ya Wiki ──────────────────────────────────────────────────────
    "WEEKLY_REPORT" : (
        "╔══════════════════════════════════╗\n"
        "║  📈 <b>RIPOTI YA WIKI — NANOBOT AI</b>  ║\n"
        "╚══════════════════════════════════╝\n"
        "\n"
        "📅  Wiki      : <b>{week_start} → {week_end}</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "💰  Balance ya Mwanzo : <code>${start_balance:.2f}</code>\n"
        "💰  Balance ya Mwisho : <b>${end_balance:.2f}</b>\n"
        "💵  P/L Wiki          : {pnl_icon} <b>{pnl_sign}${weekly_pnl:.2f}</b>  <i>({weekly_pct:+.2f}%)</i>\n"
        "📉  Max Drawdown      : <code>{max_dd:.2f}%</code>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "📊  Biashara Zote     : <code>{total_trades}</code>\n"
        "✅  Win Rate          : <code>{win_rate:.1f}%</code>\n"
        "⚡  Profit Factor     : <code>{profit_factor:.2f}</code>\n"
        "📊  Sharpe Ratio      : <code>{sharpe:.2f}</code>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "🏆  <b>Top Symbol     : {top_symbol} ({top_pnl:+.2f}$)</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "🤖  <i>NanoBot AI v{version}</i>"
    ),

    # ── ⚠️ Onyo la Hatari ──────────────────────────────────────────────────────
    "RISK_ALERT" : (
        "⚠️  <b>ONYO LA HATARI — NanoBot AI</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "🚨  Aina      : <code>{alert_type}</code>\n"
        "📊  Thamani   : <b>{value}</b>\n"
        "📋  Maelezo   : {message}\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "🔧  Hatua     : <i>{action}</i>\n"
        "💰  Balance   : <code>${balance:.2f}</code>\n"
        "📅  <i>{time} UTC</i>"
    ),

    # ── 🚨 Emergency Stop ─────────────────────────────────────────────────────
    "EMERGENCY" : (
        "🚨🚨🚨  <b>EMERGENCY STOP — NANOBOT AI</b>  🚨🚨🚨\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "❌  Mfumo umesimamishwa MOJA KWA MOJA!\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "📋  Sababu    : <b>{reason}</b>\n"
        "📉  Drawdown  : <code>{drawdown:.2f}%</code>\n"
        "💰  Balance   : <code>${balance:.2f}</code>\n"
        "📊  Positions Wazi : <code>{open_positions}</code>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "🔧  <b>ANGALIA MT5 YAKO SASA HIVI!</b>\n"
        "📅  <i>{time} UTC</i>"
    ),

    # ── 📉 Drawdown Alert ─────────────────────────────────────────────────────
    "DRAWDOWN" : (
        "📉  <b>DRAWDOWN ALERT — NanoBot AI</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "📊  Drawdown sasa : <b>{drawdown:.2f}%</b>\n"
        "📊  Kiwango       : <code>{level}</code>\n"
        "💰  Balance       : <code>${balance:.2f}</code>\n"
        "📊  Equity        : <code>${equity:.2f}</code>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "🔧  <i>Mfumo umepunguza lot size otomatiki</i>\n"
        "📅  <i>{time} UTC</i>"
    ),

    # ── 🔌 MT5 Status ─────────────────────────────────────────────────────────
    "MT5_CONNECTED" : (
        "🔌  <b>MT5 IMEUNGANIKA ✅</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "🏦  Broker    : <code>{broker}</code>\n"
        "🖥️  Server    : <code>{server}</code>\n"
        "👤  Login     : <code>{login}</code>\n"
        "💰  Balance   : <code>${balance:.2f}</code>\n"
        "📊  Leverage  : <code>{leverage}</code>\n"
        "⚙️  Mode      : <code>{'DEMO' if is_demo else 'LIVE'}</code>\n"
        "📅  <i>{time} UTC</i>"
    ),

    "MT5_DISCONNECTED" : (
        "⚠️  <b>MT5 IMEKATIKA</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "🔄  Inajaribu kuunganika upya...\n"
        "🏦  Broker    : <code>{broker}</code>\n"
        "🕐  Wakati    : <code>{time} UTC</code>\n"
        "<i>Itajaribu {retry_max} mara</i>"
    ),

    # ── 🤖 Bot Imeanzishwa ────────────────────────────────────────────────────
    "BOT_STARTED" : (
        "╔══════════════════════════════════╗\n"
        "║  🤖 <b>NANOBOT AI IMEANZA!</b>          ║\n"
        "╚══════════════════════════════════╝\n"
        "\n"
        "⚡  Toleo     : <b>v{version}</b>\n"
        "📊  Mode      : <code>{mode}</code>\n"
        "🏦  Broker(s) : <code>{brokers}</code>\n"
        "💰  Balance   : <code>${balance:.2f}</code>\n"
        "📡  Symbols   : <code>{symbol_count}</code> zinafuatiliwa\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "📊  {symbols_list}\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "🕐  <i>{time} UTC</i>\n"
        "🤖  <i>NanoBot AI inafanya kazi kwa ajili yako!</i> 💪"
    ),

    # ── 💓 Heartbeat ──────────────────────────────────────────────────────────
    "HEARTBEAT" : (
        "💓  <b>NANOBOT AI — MAISHA</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "✅  Mfumo unafanya kazi vizuri\n"
        "💰  Balance   : <code>${balance:.2f}</code>\n"
        "📊  Positions : <code>{open_pos}</code> wazi\n"
        "🔌  MT5       : <code>{mt5_status}</code>\n"
        "⏱️  Uptime    : <code>{uptime}</code>\n"
        "📅  <i>{time} UTC</i>"
    ),

    # ── 🔴 Error ──────────────────────────────────────────────────────────────
    "ERROR" : (
        "🔴  <b>ERROR — NanoBot AI</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "📋  Aina    : <code>{error_type}</code>\n"
        "💬  Ujumbe  : <code>{message}</code>\n"
        "📍  Mahali  : <code>{location}</code>\n"
        "📅  <i>{time} UTC</i>"
    ),

    # ── 💎 High Confidence Signal ─────────────────────────────────────────────
    "PREMIUM_SIGNAL" : (
        "╔══════════════════════════════════╗\n"
        "║  💎 <b>NANOBOT AI — PREMIUM SIGNAL!</b>  ║\n"
        "╚══════════════════════════════════╝\n"
        "\n"
        "{direction_icon}  <b>{direction}</b> — <code>{symbol}</code>  {direction_icon}\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "⚡  Confidence : <b>{confidence:.0f}%</b> 🔥\n"
        "🏅  Score     : <b>{score:.1f}/100</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "💰  Entry     : <code>{entry}</code>\n"
        "🛡️  Stop Loss  : <code>{sl}</code>  <i>({sl_pips:.0f} pips)</i>\n"
        "🎯  TP1       : <code>{tp1}</code>  <i>(R:R {rr1:.1f})</i>\n"
        "🎯  TP2       : <code>{tp2}</code>  <i>(R:R {rr2:.1f})</i>\n"
        "🎯  TP3       : <code>{tp3}</code>  <i>(R:R {rr3:.1f})</i>\n"
        "📦  Lot       : <code>{lot}</code>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "🔎  Ishara    : <code>{signals}</code>\n"
        "📡  TF        : <code>{timeframe}</code>\n"
        "🕐  Session   : <code>{session}</code>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "📅  <i>{time} UTC</i>"
    ),
}

# ──────────────────────────────────────────────────────────────────────────────
#  SEHEMU 11 ║ 📧 EMAIL — BACKUP NA DAILY LOGS
# ──────────────────────────────────────────────────────────────────────────────
#
#  Telegram ndiyo KALI — inafanya kazi real-time.
#  Email ni BACKUP tu — inatuma ripoti moja ya siku nzima usiku.
#
#  GMAIL SETUP:
#    1. Wezesha 2-Factor Authentication kwenye Gmail yako
#    2. Nenda: myaccount.google.com/apppasswords
#    3. Tengeneza "App Password" kwa "Mail"
#    4. Tumia password hiyo hapa (si password ya kawaida)
#
#  SMTP SETTINGS:
#    Gmail:   smtp.gmail.com  port 587 (TLS)
#    Outlook: smtp-mail.outlook.com port 587
#    Yahoo:   smtp.mail.yahoo.com port 465 (SSL)
#
# ──────────────────────────────────────────────────────────────────────────────

EMAIL_CONFIG : Dict[str, Any] = {

    # ── 🔴 Swichi Kuu ─────────────────────────────────────────────────────────
    "ENABLED"           : False,   # ← Badilisha True kama email umeweka

    # ── 📮 SMTP Settings ──────────────────────────────────────────────────────
    "SMTP_HOST"         : os.getenv("EMAIL_SMTP_HOST",  "smtp.gmail.com"),
    "SMTP_PORT"         : int(os.getenv("EMAIL_SMTP_PORT", "587")),
    "USE_TLS"           : True,
    "USE_SSL"           : False,

    # ── 🔑 Credentials ────────────────────────────────────────────────────────
    "SENDER_EMAIL"      : os.getenv("EMAIL_SENDER",     ""),
    "SENDER_PASSWORD"   : os.getenv("EMAIL_PASSWORD",   ""),
    "SENDER_NAME"       : "🤖 NanoBot AI v14",

    # ── 📬 Wapokeaji ──────────────────────────────────────────────────────────
    "TO_EMAILS"         : [e for e in [os.getenv("EMAIL_TO", "")] if e],
    "CC_EMAILS"         : [],

    # ── 📬 Aina za Emails ─────────────────────────────────────────────────────
    #  Email ni kwa backup na logs — SIKU ZA BIASHARA za juu tu na ripoti
    "SENDS" : {
        "DAILY_REPORT"      : True,    # ← KUU — ripoti kamili ya siku nzima
        "WEEKLY_REPORT"     : True,    # ← Ripoti ya wiki
        "EMERGENCY_STOP"    : True,    # ← Dharura
        "RISK_ALERT"        : True,    # ← Onyo la hatari
        "TRADE_OPEN"        : False,   # OFF — Telegram inafanya hii vizuri zaidi
        "TRADE_CLOSE"       : False,   # OFF — Telegram inafanya hii vizuri zaidi
        "ERROR"             : False,   # OFF — Nyingi sana kwa email
        "MONTHLY_REPORT"    : True,    # ← Ripoti ya mwezi
    },

    # ── ⚙️  Mipangilio ────────────────────────────────────────────────────────
    "TIMEOUT_SEC"       : 30,
    "RETRY_MAX"         : 2,
    "USE_HTML"          : True,

    # ── 📅 Ratiba za Ripoti ────────────────────────────────────────────────────
    "DAILY_REPORT_HOUR_UTC"  : 22,    # Tuma ripoti saa 22:00 UTC (baada ya Telegram)
    "WEEKLY_REPORT_DAY"      : 6,     # Jumamosi

    # ── 📝 Subject Templates ──────────────────────────────────────────────────
    "SUBJECTS" : {
        "DAILY_REPORT"   : "🤖 NanoBot AI | Ripoti ya Siku {date} | P/L: {pnl_sign}${pnl:.2f}",
        "WEEKLY_REPORT"  : "🤖 NanoBot AI | Ripoti ya Wiki {week} | Win: {wr:.0f}%",
        "MONTHLY_REPORT" : "🤖 NanoBot AI | Ripoti ya Mwezi {month} | ROI: {roi:+.1f}%",
        "RISK_ALERT"     : "⚠️ NanoBot AI | ONYO: {alert_type}",
        "EMERGENCY"      : "🚨 NanoBot AI | EMERGENCY STOP — Angalia Mara Moja!",
    },
}

# ──────────────────────────────────────────────────────────────────────────────
#  SEHEMU 12 ║ SYMBOLS DATABASE — EXNESS (MT5)
# ──────────────────────────────────────────────────────────────────────────────
#
#  Kila symbol ina mipangilio kamili ya kisayansi:
#  pip_size, digits, contract_size, spread, SL/TP defaults, n.k.
#
# ──────────────────────────────────────────────────────────────────────────────

EXNESS_SYMBOLS : Dict[str, Any] = {

    # ════════════════════════════════════════════════════════════════
    # 🥇 XAUUSDm — GOLD (DHAHABU)
    # ════════════════════════════════════════════════════════════════
    "XAUUSDm" : {
        "display"           : "Gold / US Dollar",
        "broker"            : "EXNESS",
        "category"          : "commodity",
        "base"              : "XAU", "quote": "USD",

        # Pip/Point — MUHIMU sana kwa hesabu sahihi
        "pip_size"          : 0.10,    # 1 pip = $0.10 movement
        "point_size"        : 0.01,    # Smallest movement
        "digits"            : 2,       # Decimal places ya bei
        "pip_digits"        : 1,       # Decimal places za pips

        # Contract
        "contract_size"     : 100.0,   # 100 troy ounces kwa 1 lot
        "pip_value_lot1"    : 1.0,     # $1.00 kwa kila pip kwa lot 1.0
        "tick_value"        : 0.01,    # Thamani ya smallest movement

        # Lot sizes
        "lot_min"           : 0.01,
        "lot_max"           : 50.0,
        "lot_step"          : 0.01,

        # Spread (pips)
        "spread_typical"    : 2.5,     # Spread ya kawaida
        "spread_max"        : 15.0,    # Spread ya juu zaidi
        "spread_alert"      : 8.0,     # Toa onyo kama > hii

        # SL/TP defaults
        "sl_pips_default"   : 200,
        "tp_pips_default"   : 400,
        "sl_pips_min"       : 30,
        "tp_pips_min"       : 50,
        "sl_atr_mult"       : 1.5,
        "rr_1"              : 2.0,
        "rr_2"              : 3.0,
        "rr_3"              : 4.0,

        # Trailing
        "trail_pips"        : 120,
        "trail_step"        : 10,
        "trail_atr_mult"    : 0.8,
        "breakeven_pips"    : 80,
        "breakeven_buffer"  : 5,
        "partial_pips"      : 160,
        "partial_pct"       : 0.50,

        # Session
        "is_24h"            : True,
        "sessions_best"     : ["LONDON", "NY_LONDON_OVL", "NEW_YORK"],
        "sessions_avoid"    : ["OFF_PEAK"],
        "kill_zones"        : ["LONDON_OPEN", "NY_OPEN"],

        # Trading
        "modes"             : ["SCALPING", "INTRADAY", "SWING"],
        "mode_best"         : "INTRADAY",

        # Volatility
        "vol_profile"       : "high",
        "vol_rank"          : 8,
        "atr_typical"       : 150,     # pips
        "atr_high"          : 300,
        "atr_low"           : 50,

        # Risk
        "confidence_min"    : 0.62,
        "positions_max"     : 3,
        "risk_pct_max"      : 0.02,
        "magic"             : 140001,

        # Margin
        "margin_pct"        : 0.50,    # 0.5% margin requirement
        "swap_long"         : -2.50,
        "swap_short"        : 0.80,

        # Correlation
        "corr_positive"     : ["XAUUSDm"],
        "corr_negative"     : ["USDJPYm"],

        # Slippage
        "slip_normal"       : 0.5,
        "slip_news"         : 8.0,
        "slip_max"          : 3.0,

        "is_jpy"            : False,
        "is_crypto"         : False,
        "is_synthetic"      : False,
        "priority"          : 1,
        "description"       : "Dhahabu — safe haven, inathiriwa na Fed, DXY, jiografia",
    },

    # ════════════════════════════════════════════════════════════════
    # 💱 EURUSDm — EURO / US DOLLAR
    # ════════════════════════════════════════════════════════════════
    "EURUSDm" : {
        "display"           : "Euro / US Dollar",
        "broker"            : "EXNESS",
        "category"          : "forex",
        "base"              : "EUR", "quote": "USD",
        "pip_size"          : 0.0001,
        "point_size"        : 0.00001,
        "digits"            : 5,
        "pip_digits"        : 1,
        "contract_size"     : 100_000.0,
        "pip_value_lot1"    : 10.0,
        "tick_value"        : 0.00001,
        "lot_min"           : 0.001,
        "lot_max"           : 5.0,
        "lot_step"          : 0.001,
        "spread_typical"    : 0.8,
        "spread_max"        : 5.0,
        "spread_alert"      : 2.5,
        "sl_pips_default"   : 150,
        "tp_pips_default"   : 300,
        "sl_pips_min"       : 15,
        "tp_pips_min"       : 20,
        "sl_atr_mult"       : 1.2,
        "rr_1"              : 2.0, "rr_2": 3.0, "rr_3": 4.0,
        "trail_pips"        : 80, "trail_step": 5, "trail_atr_mult": 0.7,
        "breakeven_pips"    : 50, "breakeven_buffer": 3,
        "partial_pips"      : 100, "partial_pct": 0.50,
        "is_24h"            : True,
        "sessions_best"     : ["LONDON", "NY_LONDON_OVL", "NEW_YORK"],
        "sessions_avoid"    : ["OFF_PEAK"],
        "kill_zones"        : ["LONDON_OPEN", "NY_OPEN"],
        "modes"             : ["SCALPING", "INTRADAY", "SWING"],
        "mode_best"         : "INTRADAY",
        "vol_profile"       : "normal",
        "vol_rank"          : 4,
        "atr_typical"       : 80,
        "atr_high"          : 200, "atr_low": 20,
        "confidence_min"    : 0.58,
        "positions_max"     : 3,
        "risk_pct_max"      : 0.02,
        "magic"             : 140005,
        "margin_pct"        : 0.05,
        "swap_long"         : -0.8, "swap_short": 0.3,
        "corr_positive"     : ["GBPUSDm"],
        "corr_negative"     : ["USDJPYm"],
        "slip_normal"       : 0.1, "slip_news": 3.0, "slip_max": 1.0,
        "is_jpy"            : False, "is_crypto": False, "is_synthetic": False,
        "priority"          : 1,
        "description"       : "EUR/USD — jozi maarufu zaidi duniani",
    },

    # ════════════════════════════════════════════════════════════════
    # 💱 GBPUSDm — BRITISH POUND / US DOLLAR
    # ════════════════════════════════════════════════════════════════
    "GBPUSDm" : {
        "display"           : "British Pound / US Dollar",
        "broker"            : "EXNESS",
        "category"          : "forex",
        "base"              : "GBP", "quote": "USD",
        "pip_size"          : 0.0001,
        "point_size"        : 0.00001,
        "digits"            : 5,
        "pip_digits"        : 1,
        "contract_size"     : 100_000.0,
        "pip_value_lot1"    : 10.0,
        "tick_value"        : 0.00001,
        "lot_min"           : 0.001,
        "lot_max"           : 5.0,
        "lot_step"          : 0.001,
        "spread_typical"    : 1.2,
        "spread_max"        : 8.0,
        "spread_alert"      : 3.5,
        "sl_pips_default"   : 180,
        "tp_pips_default"   : 360,
        "sl_pips_min"       : 20,
        "tp_pips_min"       : 30,
        "sl_atr_mult"       : 1.3,
        "rr_1"              : 2.0, "rr_2": 3.0, "rr_3": 4.0,
        "trail_pips"        : 100, "trail_step": 8, "trail_atr_mult": 0.7,
        "breakeven_pips"    : 60, "breakeven_buffer": 5,
        "partial_pips"      : 120, "partial_pct": 0.50,
        "is_24h"            : True,
        "sessions_best"     : ["LONDON", "NY_LONDON_OVL"],
        "sessions_avoid"    : ["OFF_PEAK"],
        "kill_zones"        : ["LONDON_OPEN", "NY_OPEN", "LONDON_CLOSE"],
        "modes"             : ["SCALPING", "INTRADAY", "SWING"],
        "mode_best"         : "INTRADAY",
        "vol_profile"       : "normal",
        "vol_rank"          : 5,
        "atr_typical"       : 100,
        "atr_high"          : 250, "atr_low": 30,
        "confidence_min"    : 0.60,
        "positions_max"     : 3,
        "risk_pct_max"      : 0.02,
        "magic"             : 140006,
        "margin_pct"        : 0.05,
        "swap_long"         : -1.2, "swap_short": 0.5,
        "corr_positive"     : ["EURUSDm"],
        "corr_negative"     : ["USDJPYm"],
        "slip_normal"       : 0.2, "slip_news": 4.0, "slip_max": 1.5,
        "is_jpy"            : False, "is_crypto": False, "is_synthetic": False,
        "priority"          : 2,
        "description"       : "GBP/USD — Cable, inathiriwa sana na BOE na UK data",
    },

    # ════════════════════════════════════════════════════════════════
    # 💱 USDJPYm — US DOLLAR / JAPANESE YEN
    # ════════════════════════════════════════════════════════════════
    "USDJPYm" : {
        "display"           : "US Dollar / Japanese Yen",
        "broker"            : "EXNESS",
        "category"          : "forex",
        "base"              : "USD", "quote": "JPY",
        "pip_size"          : 0.01,
        "point_size"        : 0.001,
        "digits"            : 3,
        "pip_digits"        : 1,
        "contract_size"     : 100_000.0,
        "pip_value_lot1"    : 6.60,    # ~$6.60 kwa 150 JPY/USD — inabadilika
        "tick_value"        : 0.001,
        "lot_min"           : 0.001,
        "lot_max"           : 5.0,
        "lot_step"          : 0.001,
        "spread_typical"    : 1.0,
        "spread_max"        : 6.0,
        "spread_alert"      : 3.0,
        "sl_pips_default"   : 150,
        "tp_pips_default"   : 300,
        "sl_pips_min"       : 15,
        "tp_pips_min"       : 20,
        "sl_atr_mult"       : 1.2,
        "rr_1"              : 2.0, "rr_2": 3.0, "rr_3": 4.0,
        "trail_pips"        : 80, "trail_step": 5, "trail_atr_mult": 0.7,
        "breakeven_pips"    : 50, "breakeven_buffer": 3,
        "partial_pips"      : 100, "partial_pct": 0.50,
        "is_24h"            : True,
        "sessions_best"     : ["TOKYO", "LONDON", "NY_LONDON_OVL"],
        "sessions_avoid"    : ["OFF_PEAK"],
        "kill_zones"        : ["TOKYO_OPEN", "LONDON_OPEN", "NY_OPEN"],
        "modes"             : ["SCALPING", "INTRADAY", "SWING"],
        "mode_best"         : "INTRADAY",
        "vol_profile"       : "normal",
        "vol_rank"          : 4,
        "atr_typical"       : 70,
        "atr_high"          : 180, "atr_low": 20,
        "confidence_min"    : 0.58,
        "positions_max"     : 3,
        "risk_pct_max"      : 0.02,
        "magic"             : 140007,
        "margin_pct"        : 0.05,
        "swap_long"         : 1.50,    # Positive! — carry trade
        "swap_short"        : -2.80,
        "corr_positive"     : [],
        "corr_negative"     : ["EURUSDm", "GBPUSDm", "XAUUSDm"],
        "slip_normal"       : 0.1, "slip_news": 3.0, "slip_max": 1.0,
        "is_jpy"            : True,
        "is_crypto"         : False, "is_synthetic": False,
        "priority"          : 2,
        "description"       : "USD/JPY — yen carry trade, inathiriwa na BOJ na Fed",
    },

    # ════════════════════════════════════════════════════════════════
    # ₿ BTCUSDm — BITCOIN
    # ════════════════════════════════════════════════════════════════
    "BTCUSDm" : {
        "display"           : "Bitcoin / US Dollar",
        "broker"            : "EXNESS",
        "category"          : "crypto",
        "base"              : "BTC", "quote": "USD",
        "pip_size"          : 1.0,
        "point_size"        : 0.01,
        "digits"            : 2,
        "pip_digits"        : 0,
        "contract_size"     : 1.0,
        "pip_value_lot1"    : 1.0,
        "tick_value"        : 0.01,
        "lot_min"           : 0.001,
        "lot_max"           : 2.0,
        "lot_step"          : 0.001,
        "spread_typical"    : 30.0,
        "spread_max"        : 150.0,
        "spread_alert"      : 80.0,
        "sl_pips_default"   : 500,
        "tp_pips_default"   : 1000,
        "sl_pips_min"       : 100,
        "tp_pips_min"       : 200,
        "sl_atr_mult"       : 1.5,
        "rr_1"              : 2.0, "rr_2": 3.0, "rr_3": 5.0,
        "trail_pips"        : 300, "trail_step": 30, "trail_atr_mult": 1.0,
        "breakeven_pips"    : 250, "breakeven_buffer": 20,
        "partial_pips"      : 500, "partial_pct": 0.50,
        "is_24h"            : True,
        "sessions_best"     : ["LONDON", "NEW_YORK", "NY_LONDON_OVL"],
        "sessions_avoid"    : [],
        "kill_zones"        : ["LONDON_OPEN", "NY_OPEN"],
        "modes"             : ["INTRADAY", "SWING", "LONG"],
        "mode_best"         : "SWING",
        "vol_profile"       : "extreme",
        "vol_rank"          : 10,
        "atr_typical"       : 800,
        "atr_high"          : 2000, "atr_low": 300,
        "confidence_min"    : 0.68,
        "positions_max"     : 2,
        "risk_pct_max"      : 0.015,
        "magic"             : 140002,
        "margin_pct"        : 20.0,
        "swap_long"         : 0.0, "swap_short": 0.0,
        "corr_positive"     : [],
        "corr_negative"     : [],
        "slip_normal"       : 5.0, "slip_news": 80.0, "slip_max": 30.0,
        "is_jpy"            : False, "is_crypto": True, "is_synthetic": False,
        "priority"          : 3,
        "description"       : "Bitcoin — volatility kubwa sana, masaa yote",
    },

    # ════════════════════════════════════════════════════════════════
    # 📊 USTECHm — NASDAQ 100
    # ════════════════════════════════════════════════════════════════
    "USTECHm" : {
        "display"           : "NASDAQ 100 Index",
        "broker"            : "EXNESS",
        "category"          : "index",
        "base"              : "USD", "quote": "USD",
        "pip_size"          : 1.0,
        "point_size"        : 0.01,
        "digits"            : 2,
        "pip_digits"        : 0,
        "contract_size"     : 1.0,
        "pip_value_lot1"    : 1.0,
        "tick_value"        : 0.01,
        "lot_min"           : 0.001,
        "lot_max"           : 5.0,
        "lot_step"          : 0.001,
        "spread_typical"    : 1.8,
        "spread_max"        : 10.0,
        "spread_alert"      : 5.0,
        "sl_pips_default"   : 200,
        "tp_pips_default"   : 400,
        "sl_pips_min"       : 40,
        "tp_pips_min"       : 60,
        "sl_atr_mult"       : 1.0,
        "rr_1"              : 2.0, "rr_2": 3.0, "rr_3": 4.0,
        "trail_pips"        : 150, "trail_step": 15, "trail_atr_mult": 0.7,
        "breakeven_pips"    : 100, "breakeven_buffer": 8,
        "partial_pips"      : 200, "partial_pct": 0.50,
        "is_24h"            : False,
        "sessions_best"     : ["NEW_YORK", "NY_LONDON_OVL"],
        "sessions_avoid"    : ["ASIA", "OFF_PEAK"],
        "kill_zones"        : ["NY_OPEN"],
        "modes"             : ["INTRADAY", "SWING"],
        "mode_best"         : "INTRADAY",
        "vol_profile"       : "high",
        "vol_rank"          : 7,
        "atr_typical"       : 250,
        "atr_high"          : 600, "atr_low": 80,
        "confidence_min"    : 0.62,
        "positions_max"     : 3,
        "risk_pct_max"      : 0.02,
        "magic"             : 140003,
        "margin_pct"        : 1.0,
        "swap_long"         : -2.0, "swap_short": -1.0,
        "corr_positive"     : ["US30m"],
        "corr_negative"     : [],
        "slip_normal"       : 0.3, "slip_news": 5.0, "slip_max": 2.0,
        "is_jpy"            : False, "is_crypto": False, "is_synthetic": False,
        "priority"          : 2,
        "description"       : "NASDAQ 100 — inafungua 13:30 UTC, inathiriwa na tech earnings",
    },

    # ════════════════════════════════════════════════════════════════
    # 📊 US30m — DOW JONES
    # ════════════════════════════════════════════════════════════════
    "US30m" : {
        "display"           : "Dow Jones Industrial Average",
        "broker"            : "EXNESS",
        "category"          : "index",
        "base"              : "USD", "quote": "USD",
        "pip_size"          : 1.0,
        "point_size"        : 0.01,
        "digits"            : 2,
        "pip_digits"        : 0,
        "contract_size"     : 1.0,
        "pip_value_lot1"    : 1.0,
        "tick_value"        : 0.01,
        "lot_min"           : 0.001,
        "lot_max"           : 5.0,
        "lot_step"          : 0.001,
        "spread_typical"    : 2.5,
        "spread_max"        : 12.0,
        "spread_alert"      : 6.0,
        "sl_pips_default"   : 200,
        "tp_pips_default"   : 400,
        "sl_pips_min"       : 40,
        "tp_pips_min"       : 60,
        "sl_atr_mult"       : 1.0,
        "rr_1"              : 2.0, "rr_2": 3.0, "rr_3": 4.0,
        "trail_pips"        : 150, "trail_step": 15, "trail_atr_mult": 0.7,
        "breakeven_pips"    : 100, "breakeven_buffer": 8,
        "partial_pips"      : 200, "partial_pct": 0.50,
        "is_24h"            : False,
        "sessions_best"     : ["NEW_YORK", "NY_LONDON_OVL"],
        "sessions_avoid"    : ["ASIA", "OFF_PEAK"],
        "kill_zones"        : ["NY_OPEN"],
        "modes"             : ["INTRADAY", "SWING"],
        "mode_best"         : "INTRADAY",
        "vol_profile"       : "medium",
        "vol_rank"          : 6,
        "atr_typical"       : 200,
        "atr_high"          : 500, "atr_low": 60,
        "confidence_min"    : 0.60,
        "positions_max"     : 3,
        "risk_pct_max"      : 0.02,
        "magic"             : 140004,
        "margin_pct"        : 1.0,
        "swap_long"         : -1.5, "swap_short": -0.8,
        "corr_positive"     : ["USTECHm"],
        "corr_negative"     : [],
        "slip_normal"       : 0.3, "slip_news": 5.0, "slip_max": 2.0,
        "is_jpy"            : False, "is_crypto": False, "is_synthetic": False,
        "priority"          : 3,
        "description"       : "Dow Jones — blue chips 30, inafungua NY 13:30 UTC",
    },
}

# ──────────────────────────────────────────────────────────────────────────────
#  SEHEMU 13 ║ SYMBOLS DATABASE — DERIV (MT5)
# ──────────────────────────────────────────────────────────────────────────────

DERIV_SYMBOLS : Dict[str, Any] = {

    # ════════════════════════════════════════════════════════════════
    # 🥇 XAUUSD — GOLD (DERIV VERSION)
    # ════════════════════════════════════════════════════════════════
    "XAUUSD" : {
        "display"           : "Gold / US Dollar (Deriv)",
        "broker"            : "DERIV",
        "category"          : "commodity",
        "base"              : "XAU", "quote": "USD",
        "pip_size"          : 0.10,
        "point_size"        : 0.01,
        "digits"            : 2,
        "pip_digits"        : 1,
        "contract_size"     : 100.0,
        "pip_value_lot1"    : 1.0,
        "tick_value"        : 0.01,
        "lot_min"           : 0.01,
        "lot_max"           : 50.0,
        "lot_step"          : 0.01,
        "spread_typical"    : 3.0,    # Deriv kwa kawaida na spread kidogo zaidi
        "spread_max"        : 18.0,
        "spread_alert"      : 10.0,
        "sl_pips_default"   : 200,
        "tp_pips_default"   : 400,
        "sl_pips_min"       : 30,
        "tp_pips_min"       : 50,
        "sl_atr_mult"       : 1.5,
        "rr_1"              : 2.0, "rr_2": 3.0, "rr_3": 4.0,
        "trail_pips"        : 120, "trail_step": 10, "trail_atr_mult": 0.8,
        "breakeven_pips"    : 80, "breakeven_buffer": 5,
        "partial_pips"      : 160, "partial_pct": 0.50,
        "is_24h"            : True,
        "sessions_best"     : ["LONDON", "NY_LONDON_OVL", "NEW_YORK"],
        "sessions_avoid"    : ["OFF_PEAK"],
        "kill_zones"        : ["LONDON_OPEN", "NY_OPEN"],
        "modes"             : ["SCALPING", "INTRADAY", "SWING"],
        "mode_best"         : "INTRADAY",
        "vol_profile"       : "high",
        "vol_rank"          : 8,
        "atr_typical"       : 150,
        "atr_high"          : 300, "atr_low": 50,
        "confidence_min"    : 0.62,
        "positions_max"     : 3,
        "risk_pct_max"      : 0.02,
        "magic"             : 141001,
        "margin_pct"        : 0.50,
        "swap_long"         : -2.50, "swap_short": 0.80,
        "corr_positive"     : ["XAUUSD"],
        "corr_negative"     : ["USDJPY"],
        "slip_normal"       : 0.5, "slip_news": 8.0, "slip_max": 3.0,
        "is_jpy"            : False, "is_crypto": False,
        "is_synthetic"      : False,
        "ws_symbol"         : "frxXAUUSD",
        "priority"          : 1,
        "description"       : "Gold Deriv MT5 — sawa na XAUUSDm lakini Deriv broker",
    },

    # ════════════════════════════════════════════════════════════════
    # 💱 EURUSD — EURO (DERIV)
    # ════════════════════════════════════════════════════════════════
    "EURUSD" : {
        "display"           : "Euro / US Dollar (Deriv)",
        "broker"            : "DERIV",
        "category"          : "forex",
        "base"              : "EUR", "quote": "USD",
        "pip_size"          : 0.0001,
        "point_size"        : 0.00001,
        "digits"            : 5,
        "pip_digits"        : 1,
        "contract_size"     : 100_000.0,
        "pip_value_lot1"    : 10.0,
        "tick_value"        : 0.00001,
        "lot_min"           : 0.001,
        "lot_max"           : 5.0,
        "lot_step"          : 0.001,
        "spread_typical"    : 0.9,
        "spread_max"        : 5.0,
        "spread_alert"      : 2.5,
        "sl_pips_default"   : 150, "tp_pips_default": 300,
        "sl_pips_min"       : 15, "tp_pips_min": 20,
        "sl_atr_mult"       : 1.2,
        "rr_1"              : 2.0, "rr_2": 3.0, "rr_3": 4.0,
        "trail_pips"        : 80, "trail_step": 5, "trail_atr_mult": 0.7,
        "breakeven_pips"    : 50, "breakeven_buffer": 3,
        "partial_pips"      : 100, "partial_pct": 0.50,
        "is_24h"            : True,
        "sessions_best"     : ["LONDON", "NY_LONDON_OVL", "NEW_YORK"],
        "sessions_avoid"    : ["OFF_PEAK"],
        "kill_zones"        : ["LONDON_OPEN", "NY_OPEN"],
        "modes"             : ["SCALPING", "INTRADAY", "SWING"],
        "mode_best"         : "INTRADAY",
        "vol_profile"       : "normal", "vol_rank": 4,
        "atr_typical"       : 80, "atr_high": 200, "atr_low": 20,
        "confidence_min"    : 0.58,
        "positions_max"     : 3, "risk_pct_max": 0.02,
        "magic"             : 141005,
        "margin_pct"        : 0.05,
        "swap_long"         : -0.8, "swap_short": 0.3,
        "corr_positive"     : ["GBPUSD"],
        "corr_negative"     : ["USDJPY"],
        "slip_normal"       : 0.1, "slip_news": 3.0, "slip_max": 1.0,
        "is_jpy"            : False, "is_crypto": False, "is_synthetic": False,
        "ws_symbol"         : "frxEURUSD",
        "priority"          : 1,
        "description"       : "EUR/USD Deriv MT5",
    },

    # ════════════════════════════════════════════════════════════════
    # 💱 GBPUSD — POUND (DERIV)
    # ════════════════════════════════════════════════════════════════
    "GBPUSD" : {
        "display"           : "British Pound / US Dollar (Deriv)",
        "broker"            : "DERIV",
        "category"          : "forex",
        "base"              : "GBP", "quote": "USD",
        "pip_size"          : 0.0001, "point_size": 0.00001,
        "digits"            : 5, "pip_digits": 1,
        "contract_size"     : 100_000.0, "pip_value_lot1": 10.0, "tick_value": 0.00001,
        "lot_min"           : 0.001, "lot_max": 5.0, "lot_step": 0.001,
        "spread_typical"    : 1.3, "spread_max": 8.0, "spread_alert": 3.5,
        "sl_pips_default"   : 180, "tp_pips_default": 360,
        "sl_pips_min"       : 20, "tp_pips_min": 30,
        "sl_atr_mult"       : 1.3,
        "rr_1": 2.0, "rr_2": 3.0, "rr_3": 4.0,
        "trail_pips": 100, "trail_step": 8, "trail_atr_mult": 0.7,
        "breakeven_pips": 60, "breakeven_buffer": 5,
        "partial_pips": 120, "partial_pct": 0.50,
        "is_24h": True,
        "sessions_best": ["LONDON", "NY_LONDON_OVL"],
        "sessions_avoid": ["OFF_PEAK"],
        "kill_zones": ["LONDON_OPEN", "NY_OPEN"],
        "modes": ["SCALPING", "INTRADAY", "SWING"],
        "mode_best": "INTRADAY",
        "vol_profile": "normal", "vol_rank": 5,
        "atr_typical": 100, "atr_high": 250, "atr_low": 30,
        "confidence_min": 0.60, "positions_max": 3, "risk_pct_max": 0.02,
        "magic": 141006, "margin_pct": 0.05,
        "swap_long": -1.2, "swap_short": 0.5,
        "corr_positive": ["EURUSD"], "corr_negative": ["USDJPY"],
        "slip_normal": 0.2, "slip_news": 4.0, "slip_max": 1.5,
        "is_jpy": False, "is_crypto": False, "is_synthetic": False,
        "ws_symbol": "frxGBPUSD",
        "priority": 2,
        "description": "GBP/USD Deriv MT5",
    },

    # ════════════════════════════════════════════════════════════════
    # 💱 USDJPY (DERIV)
    # ════════════════════════════════════════════════════════════════
    "USDJPY" : {
        "display"           : "US Dollar / Japanese Yen (Deriv)",
        "broker"            : "DERIV",
        "category"          : "forex",
        "base"              : "USD", "quote": "JPY",
        "pip_size"          : 0.01, "point_size": 0.001,
        "digits"            : 3, "pip_digits": 1,
        "contract_size"     : 100_000.0, "pip_value_lot1": 6.60, "tick_value": 0.001,
        "lot_min"           : 0.001, "lot_max": 5.0, "lot_step": 0.001,
        "spread_typical"    : 1.1, "spread_max": 6.0, "spread_alert": 3.0,
        "sl_pips_default"   : 150, "tp_pips_default": 300,
        "sl_pips_min"       : 15, "tp_pips_min": 20,
        "sl_atr_mult"       : 1.2,
        "rr_1": 2.0, "rr_2": 3.0, "rr_3": 4.0,
        "trail_pips": 80, "trail_step": 5, "trail_atr_mult": 0.7,
        "breakeven_pips": 50, "breakeven_buffer": 3,
        "partial_pips": 100, "partial_pct": 0.50,
        "is_24h": True,
        "sessions_best": ["TOKYO", "LONDON", "NY_LONDON_OVL"],
        "sessions_avoid": ["OFF_PEAK"],
        "kill_zones": ["TOKYO_OPEN", "LONDON_OPEN"],
        "modes": ["SCALPING", "INTRADAY", "SWING"],
        "mode_best": "INTRADAY",
        "vol_profile": "normal", "vol_rank": 4,
        "atr_typical": 70, "atr_high": 180, "atr_low": 20,
        "confidence_min": 0.58, "positions_max": 3, "risk_pct_max": 0.02,
        "magic": 141007, "margin_pct": 0.05,
        "swap_long": 1.50, "swap_short": -2.80,
        "corr_positive": [], "corr_negative": ["EURUSD", "GBPUSD", "XAUUSD"],
        "slip_normal": 0.1, "slip_news": 3.0, "slip_max": 1.0,
        "is_jpy": True, "is_crypto": False, "is_synthetic": False,
        "ws_symbol": "frxUSDJPY",
        "priority": 2,
        "description": "USD/JPY Deriv MT5 — carry trade",
    },

    # ════════════════════════════════════════════════════════════════
    # ₿ BTCUSD (DERIV)
    # ════════════════════════════════════════════════════════════════
    "BTCUSD" : {
        "display"           : "Bitcoin / US Dollar (Deriv)",
        "broker"            : "DERIV",
        "category"          : "crypto",
        "base"              : "BTC", "quote": "USD",
        "pip_size"          : 1.0, "point_size": 0.01,
        "digits"            : 2, "pip_digits": 0,
        "contract_size"     : 1.0, "pip_value_lot1": 1.0, "tick_value": 0.01,
        "lot_min"           : 0.001, "lot_max": 2.0, "lot_step": 0.001,
        "spread_typical"    : 30.0, "spread_max": 150.0, "spread_alert": 80.0,
        "sl_pips_default"   : 500, "tp_pips_default": 1000,
        "sl_pips_min"       : 100, "tp_pips_min": 200,
        "sl_atr_mult"       : 1.5,
        "rr_1": 2.0, "rr_2": 3.0, "rr_3": 5.0,
        "trail_pips": 300, "trail_step": 30, "trail_atr_mult": 1.0,
        "breakeven_pips": 250, "breakeven_buffer": 20,
        "partial_pips": 500, "partial_pct": 0.50,
        "is_24h": True,
        "sessions_best": ["LONDON", "NEW_YORK"],
        "sessions_avoid": [],
        "kill_zones": ["LONDON_OPEN", "NY_OPEN"],
        "modes": ["INTRADAY", "SWING"],
        "mode_best": "SWING",
        "vol_profile": "extreme", "vol_rank": 10,
        "atr_typical": 800, "atr_high": 2000, "atr_low": 300,
        "confidence_min": 0.68, "positions_max": 2, "risk_pct_max": 0.015,
        "magic": 141002, "margin_pct": 20.0,
        "swap_long": 0.0, "swap_short": 0.0,
        "corr_positive": [], "corr_negative": [],
        "slip_normal": 5.0, "slip_news": 80.0, "slip_max": 30.0,
        "is_jpy": False, "is_crypto": True, "is_synthetic": False,
        "ws_symbol": "cryBTCUSD",
        "priority": 3,
        "description": "Bitcoin Deriv MT5",
    },

    # ════════════════════════════════════════════════════════════════
    # 🎲 Volatility 75 Index — V75 (DERIV SYNTHETIC)
    # ════════════════════════════════════════════════════════════════
    "Volatility 75 Index" : {
        "display"           : "Volatility 75 Index (V75)",
        "broker"            : "DERIV",
        "category"          : "synthetic",
        "base"              : "V75", "quote": "USD",

        # V75 ina pip size tofauti na forex — inaanzia $0.01 per pip
        "pip_size"          : 0.01,
        "point_size"        : 0.001,
        "digits"            : 3,
        "pip_digits"        : 2,
        "contract_size"     : 1.0,
        "pip_value_lot1"    : 0.10,   # $0.10 kwa kila pip kwa lot 1.0
        "tick_value"        : 0.001,

        "lot_min"           : 0.001,
        "lot_max"           : 50.0,
        "lot_step"          : 0.001,

        "spread_typical"    : 0.5,    # Spread ndogo sana — synthetic
        "spread_max"        : 3.0,
        "spread_alert"      : 1.5,

        "sl_pips_default"   : 300,
        "tp_pips_default"   : 600,
        "sl_pips_min"       : 50,
        "tp_pips_min"       : 100,
        "sl_atr_mult"       : 2.0,
        "rr_1"              : 2.0, "rr_2": 3.0, "rr_3": 5.0,

        "trail_pips"        : 200, "trail_step": 20, "trail_atr_mult": 1.0,
        "breakeven_pips"    : 150, "breakeven_buffer": 10,
        "partial_pips"      : 300, "partial_pct": 0.50,

        # V75 inafanya kazi 24/7 — hakuna session
        "is_24h"            : True,
        "sessions_best"     : ["ALL"],  # Saa zote zinafaa
        "sessions_avoid"    : [],
        "kill_zones"        : [],       # Hakuna kill zones — synthetic

        "modes"             : ["SCALPING", "INTRADAY", "SWING"],
        "mode_best"         : "INTRADAY",

        "vol_profile"       : "extreme",
        "vol_rank"          : 10,
        "atr_typical"       : 300,     # V75 ina volatility ya 75%
        "atr_high"          : 800,
        "atr_low"           : 100,

        "confidence_min"    : 0.65,
        "positions_max"     : 3,
        "risk_pct_max"      : 0.015,   # Punguza risk kwa synthetic
        "magic"             : 142001,

        "margin_pct"        : 5.0,
        "swap_long"         : 0.0,     # Hakuna swap kwa synthetic
        "swap_short"        : 0.0,

        "corr_positive"     : ["Volatility 100 Index"],
        "corr_negative"     : [],

        "slip_normal"       : 0.0,     # Hakuna slippage ya kweli — synthetic
        "slip_news"         : 0.0,
        "slip_max"          : 0.5,

        "is_jpy"            : False,
        "is_crypto"         : False,
        "is_synthetic"      : True,    # ← SYNTHETIC INDEX
        "ws_symbol"         : "R_75",  # Deriv WebSocket symbol

        "priority"          : 1,
        "description"       : "V75 — Synthetic, volatility 75%, saa zote 24/7, hakuna fundamentals",
    },

    # ════════════════════════════════════════════════════════════════
    # 🎲 Volatility 90 Index — V90 (DERIV SYNTHETIC)
    # ════════════════════════════════════════════════════════════════
    "Volatility 90 Index" : {
        "display"           : "Volatility 90 Index (V90)",
        "broker"            : "DERIV",
        "category"          : "synthetic",
        "base"              : "V90", "quote": "USD",
        "pip_size"          : 0.01,
        "point_size"        : 0.001,
        "digits"            : 3,
        "pip_digits"        : 2,
        "contract_size"     : 1.0,
        "pip_value_lot1"    : 0.10,
        "tick_value"        : 0.001,
        "lot_min"           : 0.001,
        "lot_max"           : 50.0,
        "lot_step"          : 0.001,
        "spread_typical"    : 0.5, "spread_max": 3.0, "spread_alert": 1.5,
        "sl_pips_default"   : 400, "tp_pips_default": 800,
        "sl_pips_min"       : 60, "tp_pips_min": 120,
        "sl_atr_mult"       : 2.0,
        "rr_1": 2.0, "rr_2": 3.0, "rr_3": 5.0,
        "trail_pips": 250, "trail_step": 25, "trail_atr_mult": 1.2,
        "breakeven_pips": 200, "breakeven_buffer": 15,
        "partial_pips": 400, "partial_pct": 0.50,
        "is_24h": True,
        "sessions_best": ["ALL"],
        "sessions_avoid": [],
        "kill_zones": [],
        "modes": ["INTRADAY", "SWING"],
        "mode_best": "INTRADAY",
        "vol_profile": "extreme", "vol_rank": 10,
        "atr_typical": 400, "atr_high": 1000, "atr_low": 150,
        "confidence_min": 0.68, "positions_max": 2, "risk_pct_max": 0.015,
        "magic": 142002, "margin_pct": 5.0,
        "swap_long": 0.0, "swap_short": 0.0,
        "corr_positive": ["Volatility 75 Index"],
        "corr_negative": [],
        "slip_normal": 0.0, "slip_news": 0.0, "slip_max": 0.5,
        "is_jpy": False, "is_crypto": False, "is_synthetic": True,
        "ws_symbol": "R_90",
        "priority": 2,
        "description": "V90 — Volatility 90% synthetic, ya juu kuliko V75",
    },

    # ════════════════════════════════════════════════════════════════
    # 🎲 Volatility 25 Index — V25 (DERIV SYNTHETIC)
    # ════════════════════════════════════════════════════════════════
    "Volatility 25 Index" : {
        "display"           : "Volatility 25 Index (V25)",
        "broker"            : "DERIV",
        "category"          : "synthetic",
        "base"              : "V25", "quote": "USD",
        "pip_size"          : 0.001,
        "point_size"        : 0.0001,
        "digits"            : 4,
        "pip_digits"        : 3,
        "contract_size"     : 1.0,
        "pip_value_lot1"    : 0.01,
        "tick_value"        : 0.0001,
        "lot_min"           : 0.001, "lot_max": 50.0, "lot_step": 0.001,
        "spread_typical"    : 0.3, "spread_max": 2.0, "spread_alert": 1.0,
        "sl_pips_default"   : 200, "tp_pips_default": 400,
        "sl_pips_min"       : 30, "tp_pips_min": 60,
        "sl_atr_mult"       : 1.5,
        "rr_1": 2.0, "rr_2": 3.0, "rr_3": 4.0,
        "trail_pips": 100, "trail_step": 10, "trail_atr_mult": 0.8,
        "breakeven_pips": 80, "breakeven_buffer": 5,
        "partial_pips": 160, "partial_pct": 0.50,
        "is_24h": True, "sessions_best": ["ALL"], "sessions_avoid": [],
        "kill_zones": [],
        "modes": ["SCALPING", "INTRADAY"],
        "mode_best": "INTRADAY",
        "vol_profile": "high", "vol_rank": 6,
        "atr_typical": 150, "atr_high": 400, "atr_low": 50,
        "confidence_min": 0.62, "positions_max": 3, "risk_pct_max": 0.02,
        "magic": 142003, "margin_pct": 5.0,
        "swap_long": 0.0, "swap_short": 0.0,
        "corr_positive": [], "corr_negative": [],
        "slip_normal": 0.0, "slip_news": 0.0, "slip_max": 0.3,
        "is_jpy": False, "is_crypto": False, "is_synthetic": True,
        "ws_symbol": "R_25",
        "priority": 3,
        "description": "V25 — Volatility 25% synthetic, laini zaidi",
    },

    # ════════════════════════════════════════════════════════════════
    # 🎲 Crash 500 Index (DERIV SYNTHETIC)
    # ════════════════════════════════════════════════════════════════
    "Crash 500 Index" : {
        "display"           : "Crash 500 Index",
        "broker"            : "DERIV",
        "category"          : "synthetic",
        "base"              : "CRASH500", "quote": "USD",
        "pip_size"          : 1.0,
        "point_size"        : 0.01,
        "digits"            : 2,
        "pip_digits"        : 0,
        "contract_size"     : 1.0,
        "pip_value_lot1"    : 0.10,
        "tick_value"        : 0.01,
        "lot_min"           : 0.001, "lot_max": 20.0, "lot_step": 0.001,
        "spread_typical"    : 0.5, "spread_max": 3.0, "spread_alert": 1.5,
        "sl_pips_default"   : 500, "tp_pips_default": 1000,
        "sl_pips_min"       : 100, "tp_pips_min": 200,
        "sl_atr_mult"       : 2.0,
        "rr_1": 2.0, "rr_2": 3.0, "rr_3": 5.0,
        "trail_pips": 300, "trail_step": 30, "trail_atr_mult": 1.5,
        "breakeven_pips": 250, "breakeven_buffer": 20,
        "partial_pips": 500, "partial_pct": 0.50,
        "is_24h": True, "sessions_best": ["ALL"], "sessions_avoid": [],
        "kill_zones": [],
        # Crash 500 ina crash moja kila "ticks 500" — SELL tu kawaida
        "modes": ["INTRADAY", "SWING"],
        "mode_best": "INTRADAY",
        "best_direction": "SELL",      # Inashuka haraka (crashes)
        "vol_profile": "extreme", "vol_rank": 10,
        "atr_typical": 500, "atr_high": 1500, "atr_low": 200,
        "confidence_min": 0.70, "positions_max": 2, "risk_pct_max": 0.01,
        "magic": 142004, "margin_pct": 5.0,
        "swap_long": 0.0, "swap_short": 0.0,
        "corr_positive": [], "corr_negative": ["Boom 500 Index"],
        "slip_normal": 0.0, "slip_news": 0.0, "slip_max": 1.0,
        "is_jpy": False, "is_crypto": False, "is_synthetic": True,
        "ws_symbol": "CRASH500",
        "priority": 2,
        "description": "Crash 500 — crash moja kila ticks 500, trend ya kushuka",
    },

    # ════════════════════════════════════════════════════════════════
    # 🎲 Boom 500 Index (DERIV SYNTHETIC)
    # ════════════════════════════════════════════════════════════════
    "Boom 500 Index" : {
        "display"           : "Boom 500 Index",
        "broker"            : "DERIV",
        "category"          : "synthetic",
        "base"              : "BOOM500", "quote": "USD",
        "pip_size"          : 1.0, "point_size": 0.01,
        "digits"            : 2, "pip_digits": 0,
        "contract_size"     : 1.0, "pip_value_lot1": 0.10, "tick_value": 0.01,
        "lot_min"           : 0.001, "lot_max": 20.0, "lot_step": 0.001,
        "spread_typical"    : 0.5, "spread_max": 3.0, "spread_alert": 1.5,
        "sl_pips_default"   : 500, "tp_pips_default": 1000,
        "sl_pips_min"       : 100, "tp_pips_min": 200,
        "sl_atr_mult"       : 2.0,
        "rr_1": 2.0, "rr_2": 3.0, "rr_3": 5.0,
        "trail_pips": 300, "trail_step": 30, "trail_atr_mult": 1.5,
        "breakeven_pips": 250, "breakeven_buffer": 20,
        "partial_pips": 500, "partial_pct": 0.50,
        "is_24h": True, "sessions_best": ["ALL"], "sessions_avoid": [],
        "kill_zones": [],
        # Boom 500 ina boom moja kila ticks 500 — BUY tu kawaida
        "modes": ["INTRADAY", "SWING"],
        "mode_best": "INTRADAY",
        "best_direction": "BUY",       # Inapanda haraka (booms)
        "vol_profile": "extreme", "vol_rank": 10,
        "atr_typical": 500, "atr_high": 1500, "atr_low": 200,
        "confidence_min": 0.70, "positions_max": 2, "risk_pct_max": 0.01,
        "magic": 142005, "margin_pct": 5.0,
        "swap_long": 0.0, "swap_short": 0.0,
        "corr_positive": [], "corr_negative": ["Crash 500 Index"],
        "slip_normal": 0.0, "slip_news": 0.0, "slip_max": 1.0,
        "is_jpy": False, "is_crypto": False, "is_synthetic": True,
        "ws_symbol": "BOOM500",
        "priority": 2,
        "description": "Boom 500 — boom moja kila ticks 500, trend ya kupanda",
    },

    # ════════════════════════════════════════════════════════════════
    # 🎲 Step Index (DERIV SYNTHETIC)
    # ════════════════════════════════════════════════════════════════
    "Step Index" : {
        "display"           : "Step Index",
        "broker"            : "DERIV",
        "category"          : "synthetic",
        "base"              : "STEP", "quote": "USD",
        "pip_size"          : 0.10,
        "point_size"        : 0.01,
        "digits"            : 2, "pip_digits": 1,
        "contract_size"     : 1.0, "pip_value_lot1": 0.10, "tick_value": 0.01,
        "lot_min"           : 0.001, "lot_max": 200.0, "lot_step": 0.001,
        "spread_typical"    : 0.1, "spread_max": 0.5, "spread_alert": 0.3,
        "sl_pips_default"   : 30, "tp_pips_default": 60,
        "sl_pips_min"       : 5, "tp_pips_min": 10,
        "sl_atr_mult"       : 1.5,
        "rr_1": 2.0, "rr_2": 3.0, "rr_3": 4.0,
        "trail_pips": 20, "trail_step": 2, "trail_atr_mult": 0.8,
        "breakeven_pips": 15, "breakeven_buffer": 2,
        "partial_pips": 30, "partial_pct": 0.50,
        "is_24h": True, "sessions_best": ["ALL"], "sessions_avoid": [],
        "kill_zones": [],
        "modes": ["SCALPING", "INTRADAY"],
        "mode_best": "SCALPING",
        "vol_profile": "low", "vol_rank": 2,  # Hapo chini — inasogea polepole
        "atr_typical": 20, "atr_high": 50, "atr_low": 5,
        "confidence_min": 0.60, "positions_max": 5, "risk_pct_max": 0.02,
        "magic": 142006, "margin_pct": 5.0,
        "swap_long": 0.0, "swap_short": 0.0,
        "corr_positive": [], "corr_negative": [],
        "slip_normal": 0.0, "slip_news": 0.0, "slip_max": 0.1,
        "is_jpy": False, "is_crypto": False, "is_synthetic": True,
        "ws_symbol": "STPIDX",
        "priority": 3,
        "description": "Step Index — harakati ndogo za +/-0.1, inafaa kwa scalping",
    },

    # ════════════════════════════════════════════════════════════════
    # 🛢️ USOil — OIL (DERIV)
    # ════════════════════════════════════════════════════════════════
    "USOil" : {
        "display"           : "US Crude Oil",
        "broker"            : "DERIV",
        "category"          : "commodity",
        "base"              : "OIL", "quote": "USD",
        "pip_size"          : 0.01,
        "point_size"        : 0.001,
        "digits"            : 3, "pip_digits": 2,
        "contract_size"     : 100.0,
        "pip_value_lot1"    : 1.0,
        "tick_value"        : 0.001,
        "lot_min"           : 0.001, "lot_max": 10.0, "lot_step": 0.001,
        "spread_typical"    : 3.0, "spread_max": 15.0, "spread_alert": 8.0,
        "sl_pips_default"   : 200, "tp_pips_default": 400,
        "sl_pips_min"       : 30, "tp_pips_min": 60,
        "sl_atr_mult"       : 1.5,
        "rr_1": 2.0, "rr_2": 3.0, "rr_3": 4.0,
        "trail_pips": 100, "trail_step": 10, "trail_atr_mult": 0.8,
        "breakeven_pips": 80, "breakeven_buffer": 5,
        "partial_pips": 160, "partial_pct": 0.50,
        "is_24h": False,
        "sessions_best": ["LONDON", "NEW_YORK", "NY_LONDON_OVL"],
        "sessions_avoid": ["ASIA_LATE", "OFF_PEAK"],
        "kill_zones": ["NY_OPEN"],
        "modes": ["INTRADAY", "SWING"],
        "mode_best": "INTRADAY",
        "vol_profile": "high", "vol_rank": 7,
        "atr_typical": 150, "atr_high": 400, "atr_low": 50,
        "confidence_min": 0.62, "positions_max": 3, "risk_pct_max": 0.02,
        "magic": 142007, "margin_pct": 1.0,
        "swap_long": -2.0, "swap_short": -1.0,
        "corr_positive": [], "corr_negative": [],
        "slip_normal": 0.5, "slip_news": 10.0, "slip_max": 3.0,
        "is_jpy": False, "is_crypto": False, "is_synthetic": False,
        "ws_symbol": "OTC_USOIL",
        "priority": 3,
        "description": "US Crude Oil Deriv — inathiriwa na OPEC, geopolitics",
    },

    # USTECH na US30 kwa Deriv
    "USTECH" : {
        "display": "NASDAQ 100 (Deriv)", "broker": "DERIV", "category": "index",
        "base": "USD", "quote": "USD",
        "pip_size": 1.0, "point_size": 0.01, "digits": 2, "pip_digits": 0,
        "contract_size": 1.0, "pip_value_lot1": 1.0, "tick_value": 0.01,
        "lot_min": 0.001, "lot_max": 5.0, "lot_step": 0.001,
        "spread_typical": 2.0, "spread_max": 12.0, "spread_alert": 6.0,
        "sl_pips_default": 200, "tp_pips_default": 400,
        "sl_pips_min": 40, "tp_pips_min": 60,
        "sl_atr_mult": 1.0, "rr_1": 2.0, "rr_2": 3.0, "rr_3": 4.0,
        "trail_pips": 150, "trail_step": 15, "trail_atr_mult": 0.7,
        "breakeven_pips": 100, "breakeven_buffer": 8,
        "partial_pips": 200, "partial_pct": 0.50,
        "is_24h": False,
        "sessions_best": ["NEW_YORK", "NY_LONDON_OVL"],
        "sessions_avoid": ["ASIA", "OFF_PEAK"],
        "kill_zones": ["NY_OPEN"],
        "modes": ["INTRADAY", "SWING"], "mode_best": "INTRADAY",
        "vol_profile": "high", "vol_rank": 7,
        "atr_typical": 250, "atr_high": 600, "atr_low": 80,
        "confidence_min": 0.62, "positions_max": 3, "risk_pct_max": 0.02,
        "magic": 141003, "margin_pct": 1.0,
        "swap_long": -2.0, "swap_short": -1.0,
        "corr_positive": ["US30"], "corr_negative": [],
        "slip_normal": 0.3, "slip_news": 5.0, "slip_max": 2.0,
        "is_jpy": False, "is_crypto": False, "is_synthetic": False,
        "ws_symbol": "OTC_NDX",
        "priority": 2, "description": "NASDAQ Deriv MT5",
    },

    "US30" : {
        "display": "Dow Jones (Deriv)", "broker": "DERIV", "category": "index",
        "base": "USD", "quote": "USD",
        "pip_size": 1.0, "point_size": 0.01, "digits": 2, "pip_digits": 0,
        "contract_size": 1.0, "pip_value_lot1": 1.0, "tick_value": 0.01,
        "lot_min": 0.001, "lot_max": 5.0, "lot_step": 0.001,
        "spread_typical": 3.0, "spread_max": 15.0, "spread_alert": 7.0,
        "sl_pips_default": 200, "tp_pips_default": 400,
        "sl_pips_min": 40, "tp_pips_min": 60,
        "sl_atr_mult": 1.0, "rr_1": 2.0, "rr_2": 3.0, "rr_3": 4.0,
        "trail_pips": 150, "trail_step": 15, "trail_atr_mult": 0.7,
        "breakeven_pips": 100, "breakeven_buffer": 8,
        "partial_pips": 200, "partial_pct": 0.50,
        "is_24h": False,
        "sessions_best": ["NEW_YORK", "NY_LONDON_OVL"],
        "sessions_avoid": ["ASIA", "OFF_PEAK"],
        "kill_zones": ["NY_OPEN"],
        "modes": ["INTRADAY", "SWING"], "mode_best": "INTRADAY",
        "vol_profile": "medium", "vol_rank": 6,
        "atr_typical": 200, "atr_high": 500, "atr_low": 60,
        "confidence_min": 0.60, "positions_max": 3, "risk_pct_max": 0.02,
        "magic": 141004, "margin_pct": 1.0,
        "swap_long": -1.5, "swap_short": -0.8,
        "corr_positive": ["USTECH"], "corr_negative": [],
        "slip_normal": 0.3, "slip_news": 5.0, "slip_max": 2.0,
        "is_jpy": False, "is_crypto": False, "is_synthetic": False,
        "ws_symbol": "OTC_DJI",
        "priority": 3, "description": "Dow Jones Deriv MT5",
    },
}

# ──────────────────────────────────────────────────────────────────────────────
#  SEHEMU 14 ║ ALL SYMBOLS — COMBINED LOOKUP
# ──────────────────────────────────────────────────────────────────────────────

ALL_SYMBOLS : Dict[str, Any] = {**EXNESS_SYMBOLS, **DERIV_SYMBOLS}

def get_symbol_info(symbol: str) -> Dict[str, Any]:
    """Pata taarifa za symbol yoyote (Exness au Deriv)."""
    return ALL_SYMBOLS.get(symbol, {})

def is_synthetic(symbol: str) -> bool:
    """Angalia kama symbol ni synthetic index ya Deriv."""
    return bool(ALL_SYMBOLS.get(symbol, {}).get("is_synthetic", False))

def is_jpy_pair(symbol: str) -> bool:
    return bool(ALL_SYMBOLS.get(symbol, {}).get("is_jpy", False))

def get_pip_size(symbol: str) -> float:
    return float(ALL_SYMBOLS.get(symbol, {}).get("pip_size", 0.0001))

def get_pip_value(symbol: str, lot: float = 1.0) -> float:
    v = float(ALL_SYMBOLS.get(symbol, {}).get("pip_value_lot1", 10.0))
    return v * lot

def price_to_pips(symbol: str, price_distance: float) -> float:
    ps = get_pip_size(symbol)
    return abs(price_distance) / ps if ps > 1e-10 else 0.0

def pips_to_price(symbol: str, pips: float) -> float:
    return abs(pips) * get_pip_size(symbol)

def compute_pnl(
    symbol: str,
    lot: float,
    open_price: float,
    close_price: float,
    direction: str,
) -> float:
    """Hesabu P&L kwa USD."""
    pip_diff = (
        (close_price - open_price) if direction.upper() == "BUY"
        else (open_price - close_price)
    )
    pip_size = get_pip_size(symbol)
    if pip_size <= 1e-10:
        return 0.0
    pips = pip_diff / pip_size
    return round(pips * get_pip_value(symbol, lot), 2)

def compute_lot_size(
    symbol:      str,
    balance:     float,
    risk_pct:    float,
    sl_pips:     float,
    confidence:  float = 0.65,
    mode:        str   = "INTRADAY",
    session:     str   = "LONDON",
) -> float:
    """
    Hesabu lot size kwa Fixed Fractional + Confidence scaling.
    """
    if sl_pips <= 0 or balance <= 0:
        return float(ALL_SYMBOLS.get(symbol, {}).get("lot_min", 0.001))

    sym     = ALL_SYMBOLS.get(symbol, {})
    pip_val = float(sym.get("pip_value_lot1", 10.0))
    min_lot = float(sym.get("lot_min", 0.001))
    max_lot = float(sym.get("lot_max", 5.0))
    lot_step= float(sym.get("lot_step", 0.001))

    # 1. Base lot
    risk_usd = balance * risk_pct
    base_lot = risk_usd / (sl_pips * pip_val) if (sl_pips * pip_val) > 0 else min_lot

    # 2. Confidence scaling
    cf_table = [
        (0.85, 1.35), (0.80, 1.25), (0.75, 1.15),
        (0.70, 1.05), (0.65, 1.00), (0.60, 0.90),
        (0.55, 0.75), (0.00, 0.60),
    ]
    cf_mult = 0.60
    for thresh, mult in cf_table:
        if confidence >= thresh:
            cf_mult = mult
            break
    base_lot *= cf_mult

    # 3. Session scaling
    sess_mult = {
        "NY_LONDON_OVL": 1.20, "LONDON": 1.10, "NEW_YORK": 1.05,
        "TOKYO": 0.90, "ASIA": 0.80, "OFF_PEAK": 0.50,
    }.get(session, 1.0)
    base_lot *= sess_mult

    # 4. Clamp + round
    base_lot = max(min_lot, min(max_lot, base_lot))
    if lot_step > 0:
        base_lot = math.floor(base_lot / lot_step) * lot_step

    return round(max(min_lot, base_lot), 3)

def compute_sl_tp(
    symbol:     str,
    entry:      float,
    direction:  str,
    atr:        float,
    mode:       str   = "INTRADAY",
    confidence: float = 0.65,
) -> Dict[str, float]:
    """Hesabu SL na TP kwa ATR-based method."""
    sym      = ALL_SYMBOLS.get(symbol, {})
    pip_size = float(sym.get("pip_size", 0.0001))
    sl_mult  = float(sym.get("sl_atr_mult", 1.5))
    rr1      = float(sym.get("rr_1", 2.0))
    rr2      = float(sym.get("rr_2", 3.0))
    rr3      = float(sym.get("rr_3", 4.0))
    min_sl   = float(sym.get("sl_pips_min", 15)) * pip_size

    sl_dist  = max(atr * sl_mult, min_sl)
    tp1_dist = sl_dist * rr1
    tp2_dist = sl_dist * rr2
    tp3_dist = sl_dist * rr3

    if direction.upper() == "BUY":
        sl  = entry - sl_dist
        tp1 = entry + tp1_dist
        tp2 = entry + tp2_dist
        tp3 = entry + tp3_dist
    else:
        sl  = entry + sl_dist
        tp1 = entry - tp1_dist
        tp2 = entry - tp2_dist
        tp3 = entry - tp3_dist

    return {
        "sl"      : round(sl, 8),
        "tp1"     : round(tp1, 8),
        "tp2"     : round(tp2, 8),
        "tp3"     : round(tp3, 8),
        "sl_pips" : round(sl_dist / pip_size, 1) if pip_size > 0 else 0,
        "tp1_pips": round(tp1_dist / pip_size, 1) if pip_size > 0 else 0,
        "rr"      : round(rr1, 2),
        "atr"     : round(atr, 8),
    }

# ──────────────────────────────────────────────────────────────────────────────
#  SEHEMU 15 ║ RISK MANAGEMENT
# ──────────────────────────────────────────────────────────────────────────────

RISK_CONFIG : Dict[str, Any] = {
    "MAX_DAILY_LOSS_PCT"        : 0.05,
    "MAX_WEEKLY_LOSS_PCT"       : 0.12,
    "MAX_TOTAL_DRAWDOWN_PCT"    : 0.20,
    "DAILY_PROFIT_TARGET_PCT"   : 0.05,
    "MAX_TOTAL_POSITIONS"       : 21,
    "MAX_POSITIONS_PER_SYMBOL"  : 3,
    "DEFAULT_RISK_PCT"          : 0.02,
    "MAX_RISK_PCT"              : 0.03,
    "MIN_RISK_PCT"              : 0.005,
    "MAX_CONSECUTIVE_LOSSES"    : 4,
    "COOLDOWN_MINUTES"          : 60,
    "SPREAD_FILTER_ENABLED"     : True,
    "CORRELATION_FILTER_ENABLED": True,
    "MAX_CORR_THRESHOLD"        : 0.80,
    "MIN_BALANCE"               : 50.0,
    "MIN_FREE_MARGIN_PCT"       : 0.30,
    "EQUITY_SCALING": [
        (0.05, 0.75),
        (0.10, 0.50),
        (0.15, 0.25),
        (0.20, 0.00),
    ],
}

# ──────────────────────────────────────────────────────────────────────────────
#  SEHEMU 16 ║ SESSION INTELLIGENCE
# ──────────────────────────────────────────────────────────────────────────────

SESSION_CONFIG : Dict[str, Any] = {
    "SESSIONS" : {
        "TOKYO"         : {"start": 0,  "end": 9,  "priority": 2},
        "ASIA"          : {"start": 0,  "end": 9,  "priority": 2},
        "LONDON"        : {"start": 7,  "end": 16, "priority": 4},
        "NY_LONDON_OVL" : {"start": 12, "end": 16, "priority": 5},
        "NEW_YORK"      : {"start": 12, "end": 21, "priority": 4},
        "LONDON_CLOSE"  : {"start": 15, "end": 16, "priority": 3},
        "OFF_PEAK"      : {"start": 21, "end": 24, "priority": 0},
    },
    "KILL_ZONES" : {
        "TOKYO_OPEN"    : {"h": 0,  "m": 0,  "dur": 120, "score": 1.05},
        "LONDON_OPEN"   : {"h": 7,  "m": 0,  "dur": 120, "score": 1.20},
        "NY_OPEN"       : {"h": 12, "m": 0,  "dur": 120, "score": 1.20},
        "LONDON_CLOSE"  : {"h": 15, "m": 30, "dur": 60,  "score": 1.10},
        "SILVER_BULLET_1": {"h": 3, "m": 0,  "dur": 60,  "score": 1.15},
        "SILVER_BULLET_2": {"h": 10,"m": 0,  "dur": 60,  "score": 1.15},
        "SILVER_BULLET_3": {"h": 14,"m": 30, "dur": 60,  "score": 1.10},
    },
    "LOT_MULTIPLIERS" : {
        "NY_LONDON_OVL" : 1.20,
        "LONDON_OPEN"   : 1.15,
        "NY_OPEN"       : 1.15,
        "LONDON"        : 1.10,
        "NEW_YORK"      : 1.05,
        "TOKYO"         : 0.90,
        "ASIA"          : 0.80,
        "OFF_PEAK"      : 0.50,
    },
}

# ──────────────────────────────────────────────────────────────────────────────
#  SEHEMU 17 ║ TIMEFRAMES
# ──────────────────────────────────────────────────────────────────────────────

TIMEFRAME_CONFIG : Dict[str, Any] = {
    "M1"  : {"min": 1,     "bars": 500, "cache_sec": 10,    "label": "1 Dakika"},
    "M5"  : {"min": 5,     "bars": 500, "cache_sec": 20,    "label": "5 Dakika"},
    "M15" : {"min": 15,    "bars": 500, "cache_sec": 45,    "label": "15 Dakika"},
    "M30" : {"min": 30,    "bars": 500, "cache_sec": 90,    "label": "30 Dakika"},
    "H1"  : {"min": 60,    "bars": 500, "cache_sec": 300,   "label": "1 Saa"},
    "H4"  : {"min": 240,   "bars": 500, "cache_sec": 900,   "label": "4 Masaa"},
    "D1"  : {"min": 1440,  "bars": 365, "cache_sec": 3600,  "label": "1 Siku"},
    "W1"  : {"min": 10080, "bars": 200, "cache_sec": 86400, "label": "1 Wiki"},
    "MN1" : {"min": 43200, "bars": 60,  "cache_sec": 259200,"label": "1 Mwezi"},
}

# MT5 Timeframe constants
MT5_TIMEFRAMES : Dict[str, int] = {
    "M1": 1, "M5": 5, "M15": 15, "M30": 30,
    "H1": 16385, "H4": 16388, "D1": 16408,
    "W1": 32769, "MN1": 49153,
}

# ──────────────────────────────────────────────────────────────────────────────
#  SEHEMU 18 ║ MAGIC NUMBERS
# ──────────────────────────────────────────────────────────────────────────────

MAGIC_NUMBERS : Dict[str, int] = {
    sym: int(data.get("magic", 999999))
    for sym, data in ALL_SYMBOLS.items()
}

def get_magic(symbol: str, mode: str = "") -> int:
    base = MAGIC_NUMBERS.get(symbol, 999999)
    if mode == "SCALPING":  return base + 10
    if mode == "SWING":     return base + 20
    if mode == "LONG":      return base + 30
    return base

# ──────────────────────────────────────────────────────────────────────────────
#  SEHEMU 19 ║ CORRELATION MATRIX
# ──────────────────────────────────────────────────────────────────────────────

CORRELATION_MATRIX : Dict[str, Dict[str, float]] = {
    "EURUSDm" : {"GBPUSDm": 0.85, "EURUSD": 0.99, "GBPUSD": 0.85, "USDJPYm": -0.75},
    "GBPUSDm" : {"EURUSDm": 0.85, "GBPUSD": 0.99, "EURUSD": 0.85, "USDJPYm": -0.70},
    "USDJPYm" : {"EURUSDm": -0.75, "GBPUSDm": -0.70, "XAUUSDm": -0.70},
    "XAUUSDm" : {"XAUUSD": 0.98, "USDJPYm": -0.70, "USDJPY": -0.68},
    "XAUUSD"  : {"XAUUSDm": 0.98, "USDJPY": -0.70},
    "USTECHm" : {"US30m": 0.88, "USTECH": 0.99, "US30": 0.85},
    "US30m"   : {"USTECHm": 0.88, "US30": 0.99},
    "Volatility 75 Index" : {"Volatility 90 Index": 0.70, "Volatility 100 Index": 0.80},
    "Crash 500 Index" : {"Boom 500 Index": -0.90},  # Inverse!
    "Boom 500 Index"  : {"Crash 500 Index": -0.90},
}

def get_correlation(s1: str, s2: str) -> float:
    r = CORRELATION_MATRIX.get(s1, {})
    v = r.get(s2, 0.0)
    if v == 0.0:
        r2 = CORRELATION_MATRIX.get(s2, {})
        v  = r2.get(s1, 0.0)
    return v

# ──────────────────────────────────────────────────────────────────────────────
#  SEHEMU 20 ║ FIBONACCI LEVELS
# ──────────────────────────────────────────────────────────────────────────────

FIBONACCI_LEVELS : Dict[float, str] = {
    0.000 : "Mwanzo (Swing Low)",
    0.236 : "Retracement ndogo 23.6%",
    0.382 : "Retracement ya kina 38.2%",
    0.500 : "Usawa (Equilibrium 50%)",
    0.618 : "Golden ratio 61.8% ← OTE inaanza",
    0.705 : "OTE katikati 70.5%",
    0.786 : "Deep retracement 78.6% ← OTE inaisha",
    1.000 : "Mwisho (Swing High)",
    1.272 : "Extension 127.2%",
    1.618 : "Golden extension 161.8%",
    2.000 : "Extension 200%",
    2.618 : "Extension 261.8%",
}

OTE_ZONE : Dict[str, float] = {
    "start" : 0.618,  # Optimal Trade Entry inaanza hapa
    "mid"   : 0.705,
    "end"   : 0.786,  # Na kuisha hapa
}

# ──────────────────────────────────────────────────────────────────────────────
#  SEHEMU 21 ║ LOGGING
# ──────────────────────────────────────────────────────────────────────────────

LOG_CONFIG : Dict[str, Any] = {
    "LEVEL"          : "DEBUG" if DEBUG_MODE else "INFO",
    "FORMAT"         : "[%(asctime)s] %(levelname)-8s %(name)s: %(message)s",
    "DATE_FORMAT"    : "%Y-%m-%d %H:%M:%S",
    "FILE"           : MAIN_LOG_FILE,
    "FILE_MAX_MB"    : 10,
    "FILE_BACKUPS"   : 5,
    "CONSOLE"        : True,
    "ERROR_FILE"     : ERROR_LOG_FILE,
    "TRADE_CSV"      : TRADE_LOG_CSV,
}

# ──────────────────────────────────────────────────────────────────────────────
#  SEHEMU 22 ║ PERFORMANCE TRACKING
# ──────────────────────────────────────────────────────────────────────────────

PERFORMANCE_CONFIG : Dict[str, Any] = {
    "MIN_WIN_RATE"              : 0.50,
    "MIN_PROFIT_FACTOR"         : 1.30,
    "MIN_SHARPE"                : 0.50,
    "MAX_DD_WARNING"            : 0.10,
    "MAX_DD_CRITICAL"           : 0.15,
    "TRACK_PER_SYMBOL"          : True,
    "TRACK_PER_SESSION"         : True,
    "TRACK_PER_MODE"            : True,
    "EQUITY_LOG_INTERVAL_MIN"   : 5,
    "DAILY_REPORT_HOUR_UTC"     : 21,
    "WEEKLY_REPORT_DAY"         : 6,
    "GENERATE_CSV"              : True,
    "GENERATE_JSON"             : True,
}

# ──────────────────────────────────────────────────────────────────────────────
#  SEHEMU 23 ║ VALIDATION NA STARTUP CHECK
# ──────────────────────────────────────────────────────────────────────────────

def validate_config() -> List[str]:
    """
    Kagua mipangilio yote na rudisha orodha ya matatizo.
    ❌ = Kosa kubwa (lazima irekebishwe)
    ⚠️  = Onyo (inashauriwa kurekebishwa)
    """
    errors  : List[str] = []
    warnings: List[str] = []

    # ── Angalia ACCOUNT value ─────────────────────────────────────────────────
    if ACCOUNT not in (0, 1, 2):
        errors.append(f"ACCOUNT = {ACCOUNT} si sahihi — tumia 0, 1, au 2")

    # ── Angalia ACCOUNT_0 (Exness) ────────────────────────────────────────────
    if ACCOUNT in (0, 2) and ACCOUNT_0["ENABLED"]:
        if not ACCOUNT_0["LOGIN"] or ACCOUNT_0["LOGIN"] == 0:
            errors.append("ACCOUNT_0 (Exness): LOGIN haijawekwa — weka EXNESS_LOGIN env variable")
        if not ACCOUNT_0["PASSWORD"]:
            errors.append("ACCOUNT_0 (Exness): PASSWORD haijawekwa — weka EXNESS_PASSWORD env variable")
        if not ACCOUNT_0["SERVER"]:
            warnings.append("ACCOUNT_0 (Exness): SERVER haijawekwa vizuri")

    # ── Angalia ACCOUNT_1 (Deriv MT5) ─────────────────────────────────────────
    if ACCOUNT in (1, 2) and ACCOUNT_1["ENABLED"]:
        if not ACCOUNT_1["LOGIN"] or ACCOUNT_1["LOGIN"] == 0:
            errors.append("ACCOUNT_1 (Deriv MT5): LOGIN haijawekwa — weka DERIV_MT5_LOGIN env variable")
        if not ACCOUNT_1["PASSWORD"]:
            errors.append("ACCOUNT_1 (Deriv MT5): PASSWORD haijawekwa — weka DERIV_MT5_PASSWORD env variable")

    # ── Angalia ACCOUNT_MT4 ───────────────────────────────────────────────────
    if MT4_ENABLED and ACCOUNT_MT4["ENABLED"]:
        if not ACCOUNT_MT4["LOGIN"] or ACCOUNT_MT4["LOGIN"] == 0:
            errors.append("ACCOUNT_MT4: LOGIN haijawekwa — weka DERIV_MT4_LOGIN env variable")
        if not ACCOUNT_MT4["PASSWORD"]:
            errors.append("ACCOUNT_MT4: PASSWORD haijawekwa — weka DERIV_MT4_PASSWORD env variable")

    # ── Angalia Telegram ──────────────────────────────────────────────────────
    if TELEGRAM_CONFIG["ENABLED"]:
        if not TELEGRAM_CONFIG["BOT_TOKEN"]:
            errors.append("TELEGRAM_CONFIG ENABLED=True lakini BOT_TOKEN haijawekwa")
        if not TELEGRAM_CONFIG["CHAT_ID"]:
            errors.append("TELEGRAM_CONFIG ENABLED=True lakini CHAT_ID haijawekwa")

    # ── Angalia Email ─────────────────────────────────────────────────────────
    if EMAIL_CONFIG["ENABLED"]:
        if not EMAIL_CONFIG["SENDER_EMAIL"]:
            errors.append("EMAIL_CONFIG ENABLED=True lakini SENDER_EMAIL haijawekwa")
        if not EMAIL_CONFIG["SENDER_PASSWORD"]:
            errors.append("EMAIL_CONFIG ENABLED=True lakini SENDER_PASSWORD haijawekwa")
        if not [e for e in EMAIL_CONFIG["TO_EMAILS"] if e]:
            errors.append("EMAIL_CONFIG ENABLED=True lakini TO_EMAILS haijawekwa")

    # ── Angalia LIVE_MODE ─────────────────────────────────────────────────────
    if LIVE_MODE and PAPER_TRADING:
        errors.append("LIVE_MODE=True na PAPER_TRADING=True haiwezekani pamoja")
    if LIVE_MODE:
        for acct_name, acct in [("ACCOUNT_0", ACCOUNT_0), ("ACCOUNT_1", ACCOUNT_1)]:
            if acct["ENABLED"] and acct.get("IS_DEMO"):
                warnings.append(
                    f"LIVE_MODE=True lakini {acct_name} IS_DEMO=True — "
                    "orders zitaenda Demo account"
                )

    # ── Angalia Risk ──────────────────────────────────────────────────────────
    if RISK_CONFIG["MAX_DAILY_LOSS_PCT"] > 0.20:
        errors.append("RISK MAX_DAILY_LOSS_PCT > 20% — hatari kubwa sana")
    if RISK_CONFIG["DEFAULT_RISK_PCT"] > 0.05:
        warnings.append("RISK DEFAULT_RISK_PCT > 5% — angalia")

    # ── Angalia Magic Numbers (zisiwe sawa) ────────────────────────────────────
    magic_vals = list(MAGIC_NUMBERS.values())
    if len(magic_vals) != len(set(magic_vals)):
        errors.append("Magic numbers zinazorudiwa — kila symbol lazima iwe na nambari yake")

    return errors + [f"⚠️  {w}" for w in warnings]


def startup_checklist() -> Tuple[bool, List[str]]:
    """Fanya ukaguzi kamili — rudisha (ok, issues)."""
    issues = validate_config()
    ok     = all(not i.startswith("❌") and not (i and not i.startswith("⚠️")) for i in issues)
    # Simpler: ok = no errors (only warnings are ok)
    critical = [i for i in issues if not i.startswith("⚠️")]
    return len(critical) == 0, issues


def get_config_summary() -> Dict[str, Any]:
    """Pata muhtasari kamili wa mipangilio."""
    active = get_active_accounts()
    return {
        "version"           : VERSION,
        "live_mode"         : LIVE_MODE,
        "paper_trading"     : PAPER_TRADING,
        "account_selector"  : ACCOUNT,
        "account_label"     : get_account_selector_label(),
        "active_accounts"   : len(active),
        "active_brokers"    : [a["BROKER"] for a in active],
        "mt5_enabled"       : MT5_ENABLED,
        "mt4_enabled"       : MT4_ENABLED,
        "active_symbols"    : get_active_symbols(),
        "total_symbols"     : len(ALL_SYMBOLS),
        "exness_symbols"    : len(EXNESS_SYMBOLS),
        "deriv_symbols"     : len(DERIV_SYMBOLS),
        "telegram"          : TELEGRAM_CONFIG["ENABLED"],
        "email"             : EMAIL_CONFIG["ENABLED"],
        "base_dir"          : BASE_DIR,
        "python"            : f"{sys.version_info.major}.{sys.version_info.minor}",
        "platform"          : platform.system(),
    }

# ──────────────────────────────────────────────────────────────────────────────
#  SEHEMU 24 ║ DEMO HELPERS
# ──────────────────────────────────────────────────────────────────────────────

def print_symbol_table(broker: str = "") -> None:
    syms = EXNESS_SYMBOLS if broker.upper() == "EXNESS" else (
           DERIV_SYMBOLS if broker.upper() == "DERIV" else ALL_SYMBOLS)
    hdr = f"{'Symbol':25} {'Broker':7} {'Cat':10} {'Pip':8} {'Spread':8} {'Lot Min':9} {'Magic':8}"
    print(f"\n  {hdr}")
    print("  " + "─" * 80)
    for sym, d in syms.items():
        print(
            f"  {sym:25} {d.get('broker',''):7} {d.get('category',''):10} "
            f"{d.get('pip_size',0):8.5f} {d.get('spread_typical',0):8.1f} "
            f"{d.get('lot_min',0):9.3f} {d.get('magic',0):8}"
        )

def print_pnl_table() -> None:
    tests = [
        ("XAUUSDm",  0.01, 2400.0, 2415.0, "BUY"),
        ("EURUSDm",  0.1,  1.0900, 1.0950, "BUY"),
        ("USDJPYm",  0.1,  150.00, 151.50, "BUY"),
        ("Volatility 75 Index", 0.01, 500.0, 510.0, "BUY"),
        ("Crash 500 Index",     0.01, 800.0, 785.0, "SELL"),
    ]
    print(f"\n  {'Symbol':25} {'Lot':>7} {'Open':>10} {'Close':>10} {'Dir':>5} {'P&L':>12}")
    print("  " + "─" * 72)
    for sym, lot, op, cl, dr in tests:
        pnl  = compute_pnl(sym, lot, op, cl, dr)
        icon = "✅" if pnl >= 0 else "❌"
        print(f"  {sym:25} {lot:>7.3f} {op:>10.4f} {cl:>10.4f} {dr:>5}  {icon} ${pnl:>9.2f}")

# ──────────────────────────────────────────────────────────────────────────────
#  MAIN — UTHIBITISHO
# ──────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import platform as _plt

    print("\n" + "═" * 76)
    print("  🤖 NANOBOT AI — CONFIG.PY v14.0.0")
    print("  ⚡ Dual Broker | MT5 + MT4 | Real-Time | AI-Powered")
    print("═" * 76)

    s = get_config_summary()

    print(f"\n  ── 🎛️  Hali ya Mfumo ──")
    print(f"  Mode       : {'⚡ LIVE' if LIVE_MODE else '📄 Paper/Demo'}")
    print(f"  Python     : {s['python']}")
    print(f"  Platform   : {s['platform']}")

    print(f"\n  ── 📊 Broker Selector ──")
    print(f"  ACCOUNT    = {ACCOUNT}  →  {get_account_selector_label()}")
    print(f"  MT5        : {'✅ Enabled' if MT5_ENABLED else '❌ Disabled'}")
    print(f"  MT4 Bridge : {'✅ Enabled' if MT4_ENABLED else '⚪ Disabled'}")

    print(f"\n  ── 🔐 Accounts ──")
    for acct, name in [(ACCOUNT_0, "Exness MT5"), (ACCOUNT_1, "Deriv MT5")]:
        status = "✅ ON" if acct["ENABLED"] else "⚪ OFF"
        login  = "✅ Imewekwa" if acct["LOGIN"] else "❌ HAIJAWEKWA"
        demo   = "Demo" if acct.get("IS_DEMO") else "LIVE"
        print(f"  {name:15}: {status} | Login: {login} | {demo}")
    mt4_st = "✅ ON" if (MT4_ENABLED and ACCOUNT_MT4["ENABLED"]) else "⚪ OFF"
    mt4_lg = "✅ Imewekwa" if ACCOUNT_MT4["LOGIN"] else "❌ HAIJAWEKWA"
    print(f"  {'Deriv MT4':15}: {mt4_st} | Login: {mt4_lg}")

    print(f"\n  ── 🔔 Notifications ──")
    print(f"  Telegram   : {'✅ ON' if TELEGRAM_CONFIG['ENABLED'] else '⚪ OFF (weka ENABLED=True + token)'}")
    print(f"  Email      : {'✅ ON' if EMAIL_CONFIG['ENABLED'] else '⚪ OFF (weka ENABLED=True + credentials)'}")

    print(f"\n  ── 📊 Symbols ──")
    print(f"  Exness     : {len(EXNESS_SYMBOLS)} symbols")
    print(f"  Deriv      : {len(DERIV_SYMBOLS)} symbols")
    print(f"  Jumla      : {len(ALL_SYMBOLS)} symbols")
    print(f"  Zinazofanya kazi sasa: {len(get_active_symbols())}")

    print(f"\n  ── 📋 Symbol Table ──")
    print_symbol_table()

    print(f"\n  ── 💵 P&L Examples ──")
    print_pnl_table()

    print(f"\n  ── ✅ Validation ──")
    ok, issues = startup_checklist()
    if not issues:
        print("  ✅ Validation imepita kabisa — mfumo uko tayari!")
    else:
        print(f"  {'✅ Maonyo tu' if ok else '❌ MAKOSA YALIYOPATIKANA'}:")
        for issue in issues:
            pre = "     ⚠️  " if issue.startswith("⚠️") else "     ❌  "
            print(f"{pre}{issue.lstrip('⚠️❌ ')}")

    print("\n" + "═" * 76)
    print(f"  ✅ CONFIG.PY v14.0.0 imepakiwa")
    print(f"  📊 ACCOUNT = {ACCOUNT} → {get_account_selector_label()}")
    print(f"  ⚠️  LIVE_MODE = {LIVE_MODE}")
    print(f"  🔔 Telegram: {'ON' if TELEGRAM_CONFIG['ENABLED'] else 'OFF'}")
    print(f"  📧 Email:    {'ON' if EMAIL_CONFIG['ENABLED'] else 'OFF'}")
    print("═" * 76 + "\n")
