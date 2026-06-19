#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
╔══════════════════════════════════════════════════════════════════════════════════╗
║                                                                                  ║
║  ███╗   ██╗ █████╗ ███╗   ██╗ ██████╗ ██████╗  ██████╗ ████████╗               ║
║  ████╗  ██║██╔══██╗████╗  ██║██╔═══██╗██╔══██╗██╔═══██╗╚══██╔══╝               ║
║  ██╔██╗ ██║███████║██╔██╗ ██║██║   ██║██████╔╝██║   ██║   ██║                  ║
║  ██║╚██╗██║██╔══██║██║╚██╗██║██║   ██║██╔══██╗██║   ██║   ██║                  ║
║  ██║ ╚████║██║  ██║██║ ╚████║╚██████╔╝██████╔╝╚██████╔╝   ██║                  ║
║  ╚═╝  ╚═══╝╚═╝  ╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═════╝  ╚═════╝   ╚═╝                  ║
║                                                                                  ║
║  🤖  NANOBOT AI — INSTITUTIONAL TRADING ENGINE  v17.0.0  (ULTIMATE EDITION)     ║
║  ⚡  CONFIG.PY — CHANZO KIKUU CHA MIPANGILIO YOTE                               ║
║  🗓️  2026 | Dual-Broker | MT5×2 + MT4×1 | Bridge | Telegram | FXStreet         ║
║                                                                                  ║
╠══════════════════════════════════════════════════════════════════════════════════╣
║                                                                                  ║
║  CHANZO CHA MIPANGILIO HII:                                                      ║
║  Imechanganywa kutoka versions zote (v1→v16) — CONFIG + CONFIG_1..7 + EXECUTORS  ║
║                                                                                  ║
║  YALIYOMO MAKUU (SEHEMU 60+):                                                    ║
║  ✅ HALI YA MFUMO — Live/Paper/Debug/Backtest                                    ║
║  ✅ ACCOUNTS 3    — Exness MT5 | Deriv MT5 | MT4 Universal (zote na login)       ║
║  ✅ BRIDGE ZeroMQ — Ports MT5×2 + MT4×1, heartbeat, auto-reconnect              ║
║  ✅ TELEGRAM TU   — Arifa za hali ya juu, templates 15+, alerts kali             ║
║  ✅ FXSTREET NEWS — Habari za real-time (hakuna yfinance, hakuna API za nje)     ║
║  ✅ SYMBOLS 130+  — Forex majors/minors/exotics (55+), Metals (6),              ║
║                     Energy (4), Indices (12), Crypto (10),                      ║
║                     Synthetic Deriv (50+ — V10→V250, Crash, Boom, Jump, DEX)   ║
║  ✅ RISK ENGINE   — 15-Layer institutional protection                            ║
║  ✅ LOT SIZING v5 — Kelly + Fixed Fractional + ATR + Confluence + DD Scaling    ║
║  ✅ POSITION MGMT — Trailing, Breakeven × 2 levels, Partial Close TP1/TP2/TP3   ║
║  ✅ ICT/SMC FULL  — OB, FVG, BPR, MSS, CHoCH, AMD, Wyckoff, Silver Bullet      ║
║  ✅ SESSION IQ    — Kill zones 5, Silver Bullet 3 windows, AMD cycle             ║
║  ✅ VOLATILITY    — 8 regimes (NONE→EXTREME), ATR percentile                    ║
║  ✅ CORRELATION   — Matrix 130+ symbols, zuia overexposure                       ║
║  ✅ MAGIC NUMBERS — Systematic per broker × symbol × mode (no collisions)       ║
║  ✅ INDICATORS    — ATR(Wilder), RSI×2, MACD, EMA×6, SMA×4, BB, ADX, VWAP,    ║
║                     Stochastic, CCI, Williams%R, Volume Delta                   ║
║  ✅ FILTER CHAIN  — 20-step signal filter pipeline                               ║
║  ✅ COMPUTE FNS   — P&L, pips, lots, SL/TP×3, margin, equity scaling            ║
║  ✅ VALIDATION    — Startup checklist 40+ checks                                 ║
║  ✅ LEGACY COMPAT — Backward compatible na versions zote za zamani               ║
║  ✅ ADAPTIVE AI   — Auto-calibration kila trades 50, mistake learning            ║
║  ✅ DASHBOARD     — Real-time terminal monitoring                                ║
║  ✅ BACKTEST      — Historical replay configuration                              ║
║  ✅ EXECUTOR CFG  — Mipangilio ya TRADE_EXECUTOR.py kamili                       ║
║                                                                                  ║
╠══════════════════════════════════════════════════════════════════════════════════╣
║                                                                                  ║
║  JINSI YA KUTUMIA (HATUA 4):                                                     ║
║  1. Weka credentials: ACCOUNT_0/1/MT4 → LOGIN, PASSWORD, SERVER                 ║
║  2. Weka Telegram: TELEGRAM_CONFIG["BOT_TOKEN"] + "CHAT_ID"                     ║
║  3. Weka LIVE_MODE = False kwanza (demo) → wiki 2 → LIVE_MODE = True            ║
║  4. Endesha: python CONFIG.py → angalia startup_checklist()                     ║
║                                                                                  ║
║  CREDENTIALS (njia salama — env variables):                                      ║
║    export EXNESS_LOGIN="12345678"                                                ║
║    export EXNESS_PASSWORD="YourPassword"                                         ║
║    export EXNESS_SERVER="Exness-MT5Real4"                                        ║
║    export DERIV_MT5_LOGIN="87654321"                                             ║
║    export DERIV_MT5_PASSWORD="YourPassword"                                      ║
║    export DERIV_MT5_SERVER="Deriv-Server"                                        ║
║    export TELEGRAM_TOKEN="1234567890:ABCdefGHI..."                               ║
║    export TELEGRAM_CHAT_ID="123456789"                                           ║
║                                                                                  ║
╚══════════════════════════════════════════════════════════════════════════════════╝
"""
from __future__ import annotations

import hashlib
import logging
import math
import os
import platform
import sys
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any, Dict, FrozenSet, List, Optional, Set, Tuple, Union

# ─────────────────────────────────────────────────────────────────────────────
# Python version check
# ─────────────────────────────────────────────────────────────────────────────
_MIN_PY = (3, 9)
if sys.version_info < _MIN_PY:
    raise RuntimeError(
        f"NanoBot v17 inahitaji Python {_MIN_PY[0]}.{_MIN_PY[1]}+. "
        f"Una {sys.version_info.major}.{sys.version_info.minor}."
    )

# ─────────────────────────────────────────────────────────────────────────────
# Helper ndogo ya ndani
# ─────────────────────────────────────────────────────────────────────────────

def _int(v: str, d: int = 0) -> int:
    try:    return int(str(v).strip())
    except: return d

def _flt(v: str, d: float = 0.0) -> float:
    try:    return float(str(v).strip())
    except: return d

def _bool_env(name: str, default: bool = False) -> bool:
    val = os.getenv(name, "").strip().lower()
    if val in ("1","true","yes","on"):  return True
    if val in ("0","false","no","off"): return False
    return default

def _safe_dir(path: str) -> str:
    try:    Path(path).mkdir(parents=True, exist_ok=True)
    except: pass
    return path

# ══════════════════════════════════════════════════════════════════════════════
# §1 ║ MFUMO — OPERATIONAL MODE
# ══════════════════════════════════════════════════════════════════════════════
#
#  HATUA ZA KWANZA (usisahau!):
#    1. LIVE_MODE   = False   ← ANZA HAPA — salama kabisa
#    2. PAPER_TRADING = True  ← Haitumii orders halisi — kwa mazoezi
#    3. Jaza credentials za broker chini (ACCOUNT_0, ACCOUNT_1)
#    4. Jaribu demo angalau wiki 2 → angalia matokeo
#    5. Kisha tu: LIVE_MODE = True  na  IS_DEMO = False
# ══════════════════════════════════════════════════════════════════════════════

LIVE_MODE       : bool = False   # ⚠️  False=salama | True=pesa halisi!
PAPER_TRADING   : bool = True    # True=simulation (hakuna orders kwenda broker)
BACKTEST_MODE   : bool = False   # True=tumia data ya historia
DEBUG_MODE      : bool = _bool_env("NANOBOT_DEBUG", False)

VERSION         : str  = "17.0.0"
ENGINE_NAME     : str  = "NanoBot AI Dual-Broker Institutional Engine"
BUILD_DATE      : str  = "2026"

# ══════════════════════════════════════════════════════════════════════════════
# §2 ║ ACCOUNT SELECTOR — SWICHI KUU YA ACCOUNTS
# ══════════════════════════════════════════════════════════════════════════════
#
#  ACCOUNT = 0  →  Tumia EXNESS tu  (MT5)
#  ACCOUNT = 1  →  Tumia DERIV tu   (MT5)
#  ACCOUNT = 2  →  Tumia WOTE       (Exness + Deriv MT5 pamoja, parallel)
# ══════════════════════════════════════════════════════════════════════════════

ACCOUNT         : int  = 0   # 0=EXNESS | 1=DERIV MT5 | 2=WOTE PAMOJA

MT5_ENABLED     : bool = True    # MetaTrader 5 — direct via MetaTrader5 package
MT4_ENABLED     : bool = False   # MetaTrader 4 — via ZeroMQ Bridge

# ══════════════════════════════════════════════════════════════════════════════
# §3 ║ ACCOUNT_0 — EXNESS BROKER (MetaTrader 5)
# ══════════════════════════════════════════════════════════════════════════════
#
#  🔑 JINSI YA KUJAZA:
#    Njia SALAMA (inayopendekezwa): Weka kwenye environment variables:
#      Linux:   export EXNESS_LOGIN=12345678
#      Windows: set EXNESS_LOGIN=12345678
#
#    Njia ya haraka (testing): Badilisha "0" na nambari yako hapa chini
#
#  SERVERS ZA EXNESS:
#    Demo:  Exness-MT5Trial  |  Exness-MT5Trial4
#    Live:  Exness-MT5Real   |  Exness-MT5Real4  |  Exness-MT5Real8
# ══════════════════════════════════════════════════════════════════════════════

ACCOUNT_0 : Dict[str, Any] = {

    # ── ACCESS CONTROL ─────────────────────────────────────────────────────────
    "ENABLED"                   : True,         # True=ON | False=OFF kabisa
    "BROKER"                    : "EXNESS",
    "PLATFORM"                  : "MT5",

    # ── 🔑 CREDENTIALS — WEKA HAPA ─────────────────────────────────────────────
    "LOGIN"                     : _int(os.getenv("EXNESS_LOGIN",       "0")),
    "PASSWORD"                  : os.getenv("EXNESS_PASSWORD",         ""),
    "SERVER"                    : os.getenv("EXNESS_SERVER",            "Exness-MT5Real4"),

    # ── Account Type ───────────────────────────────────────────────────────────
    "IS_DEMO"                   : True,         # True=Demo | False=LIVE (pesa halisi!)
    "ACCOUNT_TYPE"              : "Standard",   # Standard | Raw Spread | Pro | Zero
    "CURRENCY"                  : "USD",
    "LEVERAGE"                  : "1:2000",

    # ── Muunganisho ─────────────────────────────────────────────────────────────
    "TIMEOUT_SEC"               : 30,
    "RETRY_MAX"                 : 5,
    "RETRY_DELAY"               : 3.0,
    "MT5_PATH"                  : os.getenv("EXNESS_MT5_PATH", ""),

    # ── Risk kwa Account Hii ────────────────────────────────────────────────────
    "MAX_POSITIONS_TOTAL"       : 21,
    "MAX_POSITIONS_PER_SYMBOL"  : 3,
    "MAX_DAILY_LOSS_PCT"        : 0.05,
    "MAX_DRAWDOWN_PCT"          : 0.15,
    "DEFAULT_RISK_PCT"          : 0.01,

    # ── Symbols za Exness ───────────────────────────────────────────────────────
    "SYMBOLS"                   : [
        # Metals
        "XAUUSDm", "XAGUSDm", "XPDUSDm", "XPTUSDm",
        # Energy
        "USOILm", "UKOILm", "NGASm",
        # Forex Majors
        "EURUSDm", "GBPUSDm", "USDJPYm", "USDCHFm",
        "AUDUSDm", "NZDUSDm", "USDCADm",
        # Forex Minors
        "EURGBPm", "EURJPYm", "GBPJPYm", "AUDJPYm",
        "EURAUDm", "GBPAUDm", "EURCADm", "GBPCADm",
        "CHFJPYm", "NZDJPYm", "EURCHFm", "GBPCHFm",
        "AUDCADm", "NZDCADm", "AUDNZDm", "AUDCHF",
        # Forex Exotics
        "USDMXNm", "USDBRLm", "USDZARm", "USDSGDm",
        "USDHKDm", "USDCNHm", "USDNOKm", "USDSEKm",
        "EURNOKm", "EURSEKm", "EURPLNm",
        # Crypto
        "BTCUSDm", "ETHUSDm", "LTCUSDm", "XRPUSDm",
        "BNBUSDm", "SOLUSDm", "ADAUSDm", "DOGEUSDm",
        # Indices
        "USTECHm", "US30m", "SP500m", "UK100m",
        "GER40m", "JPN225m", "AUS200m", "FRA40m",
    ],

    "NOTES": "Exness MT5 — symbols na 'm' mwisho. Forex + Metals + Crypto + Indices",
}

# ══════════════════════════════════════════════════════════════════════════════
# §4 ║ ACCOUNT_1 — DERIV BROKER (MetaTrader 5)
# ══════════════════════════════════════════════════════════════════════════════
#
#  JINSI YA KUPATA DERIV MT5 CREDENTIALS:
#    1. Ingia https://app.deriv.com
#    2. Nenda: Settings → MT5 Accounts
#    3. Unda au angalia account yako ya MT5
#    4. Pata: Login number, Password, Server name
#
#  SERVERS ZA DERIV MT5:
#    Demo:  Deriv-Demo | DerivDemo-Server
#    Live:  Deriv-Server | DerivLimited-Server
# ══════════════════════════════════════════════════════════════════════════════

ACCOUNT_1 : Dict[str, Any] = {

    # ── ACCESS CONTROL ─────────────────────────────────────────────────────────
    "ENABLED"                   : True,
    "BROKER"                    : "DERIV",
    "PLATFORM"                  : "MT5",

    # ── 🔑 CREDENTIALS — WEKA HAPA ─────────────────────────────────────────────
    "LOGIN"                     : _int(os.getenv("DERIV_MT5_LOGIN",    "0")),
    "PASSWORD"                  : os.getenv("DERIV_MT5_PASSWORD",      ""),
    "SERVER"                    : os.getenv("DERIV_MT5_SERVER",         "Deriv-Server"),

    # ── Account Type ───────────────────────────────────────────────────────────
    "IS_DEMO"                   : True,
    "ACCOUNT_TYPE"              : "Financial",  # Financial | Synthetic
    "CURRENCY"                  : "USD",
    "LEVERAGE"                  : "1:1000",

    # ── Muunganisho ─────────────────────────────────────────────────────────────
    "TIMEOUT_SEC"               : 30,
    "RETRY_MAX"                 : 5,
    "RETRY_DELAY"               : 3.0,
    "MT5_PATH"                  : os.getenv("DERIV_MT5_PATH", ""),

    # ── Risk kwa Account Hii ────────────────────────────────────────────────────
    "MAX_POSITIONS_TOTAL"       : 30,
    "MAX_POSITIONS_PER_SYMBOL"  : 3,
    "MAX_DAILY_LOSS_PCT"        : 0.05,
    "MAX_DRAWDOWN_PCT"          : 0.15,
    "DEFAULT_RISK_PCT"          : 0.01,

    # ── Symbols za Deriv MT5 ────────────────────────────────────────────────────
    "SYMBOLS"                   : [
        # Metals
        "XAUUSD", "XAGUSD",
        # Energy
        "USOil", "UKOil",
        # Forex Majors
        "EURUSD", "GBPUSD", "USDJPY", "USDCHF",
        "AUDUSD", "NZDUSD", "USDCAD",
        # Forex Minors
        "EURGBP", "EURJPY", "GBPJPY", "AUDJPY",
        "EURAUD", "GBPAUD", "EURCAD",
        # Indices
        "USTECH", "US30", "SPX500", "UK100", "GER40",
        # Crypto
        "BTCUSD", "ETHUSD", "LTCUSD", "XRPUSD",
        # Synthetic — Volatility (standard)
        "Volatility 10 Index",   "Volatility 25 Index",
        "Volatility 50 Index",   "Volatility 75 Index",
        "Volatility 100 Index",  "Volatility 150 Index",
        "Volatility 250 Index",
        # Synthetic — Volatility 1s (tick-based)
        "Volatility 10 (1s) Index",  "Volatility 25 (1s) Index",
        "Volatility 50 (1s) Index",  "Volatility 75 (1s) Index",
        "Volatility 100 (1s) Index",
        # Synthetic — Crash
        "Crash 300 Index", "Crash 500 Index", "Crash 1000 Index",
        # Synthetic — Boom
        "Boom 300 Index",  "Boom 500 Index",  "Boom 1000 Index",
        # Synthetic — Step
        "Step Index",
        # Synthetic — Range Break
        "Range Break 100 Index", "Range Break 200 Index",
        # Synthetic — Jump
        "Jump 10 Index", "Jump 25 Index", "Jump 50 Index",
        "Jump 75 Index", "Jump 100 Index",
        # Synthetic — DEX
        "DEX 600 UP Index", "DEX 600 DOWN Index",
        "DEX 900 UP Index", "DEX 900 DOWN Index",
    ],

    # ── Deriv WebSocket Symbol Mapping (MT5 name → WS API name) ────────────────
    "WS_SYMBOL_MAP"             : {
        "XAUUSD"                    : "frxXAUUSD",
        "XAGUSD"                    : "frxXAGUSD",
        "USOil"                     : "OTC_USOIL",
        "UKOil"                     : "OTC_BRENT",
        "EURUSD"                    : "frxEURUSD",
        "GBPUSD"                    : "frxGBPUSD",
        "USDJPY"                    : "frxUSDJPY",
        "USDCHF"                    : "frxUSDCHF",
        "AUDUSD"                    : "frxAUDUSD",
        "NZDUSD"                    : "frxNZDUSD",
        "USDCAD"                    : "frxUSDCAD",
        "EURGBP"                    : "frxEURGBP",
        "EURJPY"                    : "frxEURJPY",
        "GBPJPY"                    : "frxGBPJPY",
        "AUDJPY"                    : "frxAUDJPY",
        "EURAUD"                    : "frxEURAUD",
        "GBPAUD"                    : "frxGBPAUD",
        "EURCAD"                    : "frxEURCAD",
        "USTECH"                    : "OTC_NDX",
        "US30"                      : "OTC_DJI",
        "SPX500"                    : "OTC_SPC",
        "UK100"                     : "OTC_UKX",
        "GER40"                     : "OTC_GDAXI",
        "BTCUSD"                    : "cryBTCUSD",
        "ETHUSD"                    : "cryETHUSD",
        "LTCUSD"                    : "cryLTCUSD",
        "XRPUSD"                    : "cryXRPUSD",
        "Volatility 10 Index"       : "R_10",
        "Volatility 25 Index"       : "R_25",
        "Volatility 50 Index"       : "R_50",
        "Volatility 75 Index"       : "R_75",
        "Volatility 100 Index"      : "R_100",
        "Volatility 150 Index"      : "R_150",
        "Volatility 250 Index"      : "R_250",
        "Volatility 10 (1s) Index"  : "1HZ10V",
        "Volatility 25 (1s) Index"  : "1HZ25V",
        "Volatility 50 (1s) Index"  : "1HZ50V",
        "Volatility 75 (1s) Index"  : "1HZ75V",
        "Volatility 100 (1s) Index" : "1HZ100V",
        "Crash 300 Index"           : "CRASH300N",
        "Crash 500 Index"           : "CRASH500",
        "Crash 1000 Index"          : "CRASH1000",
        "Boom 300 Index"            : "BOOM300N",
        "Boom 500 Index"            : "BOOM500",
        "Boom 1000 Index"           : "BOOM1000",
        "Step Index"                : "STPIDX",
        "Range Break 100 Index"     : "RBREAKEVEN100N",
        "Range Break 200 Index"     : "RBREAKEVEN200N",
        "Jump 10 Index"             : "JD10",
        "Jump 25 Index"             : "JD25",
        "Jump 50 Index"             : "JD50",
        "Jump 75 Index"             : "JD75",
        "Jump 100 Index"            : "JD100",
        "DEX 600 UP Index"          : "DEX600UP",
        "DEX 600 DOWN Index"        : "DEX600DN",
        "DEX 900 UP Index"          : "DEX900UP",
        "DEX 900 DOWN Index"        : "DEX900DN",
    },

    "NOTES": "Deriv MT5 — Forex + Synthetic Indices (Volatility, Crash, Boom, Jump, DEX, Range Break)",
}

# ══════════════════════════════════════════════════════════════════════════════
# §5 ║ ACCOUNT_MT4 — MT4 UNIVERSAL (Broker Yoyote)
# ══════════════════════════════════════════════════════════════════════════════
#
#  ⚠️  MT4 HAIHITAJI MetaTrader4 Python library — inatumia ZeroMQ Bridge
#     EA: NanoBot_EA_MT4.mq4 lazima ifanye kazi kwenye MT4 yako.
#
#  SERVERS ZA DERIV MT4:
#    Demo:  Deriv-Demo
#    Live:  Deriv-Server
#
#  KWA BROKER NYINGINE (XM, IC Markets, Exness MT4, n.k.):
#    Weka server sahihi ya broker yako
# ══════════════════════════════════════════════════════════════════════════════

ACCOUNT_MT4 : Dict[str, Any] = {

    # ── ACCESS CONTROL ─────────────────────────────────────────────────────────
    "ENABLED"                   : False,        # OFF kwa default — washa kama unatumia MT4
    "BROKER"                    : "DERIV",      # au "EXNESS", "XM", "ICMarkets" nk
    "PLATFORM"                  : "MT4",

    # ── 🔑 CREDENTIALS — WEKA HAPA ─────────────────────────────────────────────
    "LOGIN"                     : _int(os.getenv("DERIV_MT4_LOGIN",    "0")),
    "PASSWORD"                  : os.getenv("DERIV_MT4_PASSWORD",      ""),
    "SERVER"                    : os.getenv("DERIV_MT4_SERVER",         "Deriv-Demo"),

    # ── Account Type ───────────────────────────────────────────────────────────
    "IS_DEMO"                   : True,
    "CURRENCY"                  : "USD",
    "LEVERAGE"                  : "1:500",

    # ── Risk ───────────────────────────────────────────────────────────────────
    "MAX_POSITIONS_TOTAL"       : 15,
    "MAX_POSITIONS_PER_SYMBOL"  : 2,
    "MAX_DAILY_LOSS_PCT"        : 0.05,
    "MAX_DRAWDOWN_PCT"          : 0.15,
    "DEFAULT_RISK_PCT"          : 0.01,

    # ── Symbols za MT4 ─────────────────────────────────────────────────────────
    "SYMBOLS"                   : [
        "XAUUSD", "EURUSD", "GBPUSD", "USDJPY", "USDCHF",
        "AUDUSD", "NZDUSD", "USDCAD",
        "EURGBP", "EURJPY", "GBPJPY",
        "Volatility 75 Index", "Volatility 25 Index",
        "Crash 500 Index",     "Boom 500 Index",
    ],

    "NOTES": "MT4 Universal — via ZeroMQ Bridge (NanoBot_EA_MT4.mq4). Broker yoyote.",
}

# ══════════════════════════════════════════════════════════════════════════════
# §6 ║ BRIDGE CONFIG — ZeroMQ Ports (MT5 + MT4)
# ══════════════════════════════════════════════════════════════════════════════
#
#  ZeroMQ socket architecture:
#    PORT data_in  (PUSH/PULL) — EA → Python : OHLCV + Tick data
#    PORT cmd_out  (PULL/PUSH) — Python → EA : Commands (BUY/SELL/CLOSE)
#    PORT signal   (PUB/SUB)  — Python → EA : Live signals broadcast
#    PORT rpc      (REQ/REP)  — Python ↔ EA : Status queries
#
#  Multi-account ports:
#    EXNESS_MT5 → 32768-32771 (base)
#    DERIV_MT5  → 32778-32781 (base + 10)
#    DERIV_MT4  → 32788-32791 (base + 20)
# ══════════════════════════════════════════════════════════════════════════════

BRIDGE_CONFIG : Dict[str, Any] = {

    # ── EXNESS MT5 ─────────────────────────────────────────────────────────────
    "EXNESS_MT5"                : {
        "data_in"               : 32768,        # EA → Python (OHLCV, ticks)
        "cmd_out"               : 32769,        # Python → EA (commands)
        "signal"                : 32770,        # Python → EA (broadcast)
        "rpc"                   : 32771,        # REQ/REP status queries
        "account_id"            : "EXNESS_MT5",
    },

    # ── DERIV MT5 ──────────────────────────────────────────────────────────────
    "DERIV_MT5"                 : {
        "data_in"               : 32778,
        "cmd_out"               : 32779,
        "signal"                : 32780,
        "rpc"                   : 32781,
        "account_id"            : "DERIV_MT5",
    },

    # ── DERIV MT4 (au broker yoyote ya MT4) ────────────────────────────────────
    "DERIV_MT4"                 : {
        "data_in"               : 32788,
        "cmd_out"               : 32789,
        "signal"                : 32790,
        "rpc"                   : 32791,
        "account_id"            : "DERIV_MT4",
    },

    # ── Mipangilio ya Jumla ─────────────────────────────────────────────────────
    "HOST"                      : "localhost",
    "SOCKET_TIMEOUT_MS"         : 5000,
    "HEARTBEAT_INTERVAL_SEC"    : 10,
    "MAX_QUEUE_SIZE"            : 10000,
    "RECONNECT_DELAY_SEC"       : 3.0,
    "MAX_RECONNECTS"            : 10,
    "MSG_ENCODING"              : "utf-8",
    "SEND_TICKS"                : True,
    "SEND_OHLCV"                : True,
    "TIMEFRAMES_TO_SEND"        : "M5,M15,H1,H4,D1",
    "MAX_BARS_PER_SEND"         : 100,

    # ── Health Check ───────────────────────────────────────────────────────────
    "HEALTH_CHECK_ENABLED"      : True,
    "HEALTH_CHECK_INTERVAL_SEC" : 15,
    "HEARTBEAT_TIMEOUT_SEC"     : 30,
    "AUTO_RECONNECT"            : True,
    "ALERT_ON_DISCONNECT"       : True,
    "DATA_FRESHNESS_SEC"        : {
        "TICK"                  : 10,
        "BAR_M5"                : 60,
        "BAR_H1"                : 300,
        "ACCOUNT_INFO"          : 60,
    },
    "CIRCUIT_BREAKER"           : {
        "ENABLED"               : True,
        "MAX_ERRORS_PER_MIN"    : 10,
        "COOLDOWN_SEC"          : 60,
    },

    # ── Account-specific info ──────────────────────────────────────────────────
    "ACCOUNT_INFO_INTERVAL_SEC" : 30,
    "POSITION_SYNC_INTERVAL_SEC": 5,
    "COMMAND_TIMEOUT_SEC"       : 10,
    "CONFIRMATION_TIMEOUT_SEC"  : 30,
    "MAX_RETRIES_PER_COMMAND"   : 3,
}


# ══════════════════════════════════════════════════════════════════════════════
# §7 ║ SARAKA NA FAILI — DIRECTORIES AND FILE PATHS
# ══════════════════════════════════════════════════════════════════════════════

BASE_DIR        = _safe_dir(os.getenv("NANOBOT_BASE", os.path.expanduser("~/nanobot")))
LOGS_DIR        = _safe_dir(os.path.join(BASE_DIR, "logs"))
DATA_DIR        = _safe_dir(os.path.join(BASE_DIR, "data"))
STATE_DIR       = _safe_dir(os.path.join(BASE_DIR, "state"))
EXPORTS_DIR     = _safe_dir(os.path.join(BASE_DIR, "exports"))
REPORTS_DIR     = _safe_dir(os.path.join(BASE_DIR, "reports"))
CACHE_DIR       = _safe_dir(os.path.join(BASE_DIR, "cache"))
DB_DIR          = _safe_dir(os.path.join(BASE_DIR, "db"))
MODELS_DIR      = _safe_dir(os.path.join(BASE_DIR, "models"))
BACKUPS_DIR     = _safe_dir(os.path.join(BASE_DIR, "backups"))

STATE_FILE          = os.path.join(STATE_DIR,   "bot_state.json")
TRADE_LOG_CSV       = os.path.join(LOGS_DIR,    "trades.csv")
TRADE_LOG_JSON      = os.path.join(DATA_DIR,    "trades.json")
PERFORMANCE_FILE    = os.path.join(DATA_DIR,    "performance.json")
ERROR_LOG_FILE      = os.path.join(LOGS_DIR,    "errors.log")
MAIN_LOG_FILE       = os.path.join(LOGS_DIR,    "nanobot.log")
BRIDGE_LOG_FILE     = os.path.join(LOGS_DIR,    "bridge.log")
SIGNALS_LOG_FILE    = os.path.join(LOGS_DIR,    "signals.log")
LEARNING_DB_FILE    = os.path.join(DB_DIR,      "learning.db")
JOURNAL_DB_FILE     = os.path.join(DB_DIR,      "journal.db")
ADAPTOR_DB_FILE     = os.path.join(DB_DIR,      "adaptor.db")
EQUITY_LOG_FILE     = os.path.join(DATA_DIR,    "equity_curve.json")
DAILY_REPORT_FILE   = os.path.join(REPORTS_DIR, "daily_report.json")
WEEKLY_REPORT_FILE  = os.path.join(REPORTS_DIR, "weekly_report.json")
BACKTEST_FILE       = os.path.join(REPORTS_DIR, "backtest.json")
SYMBOL_CACHE_FILE   = os.path.join(CACHE_DIR,   "symbol_info.json")
NEWS_CACHE_FILE     = os.path.join(CACHE_DIR,   "news_cache.json")

# ══════════════════════════════════════════════════════════════════════════════
# §8 ║ TELEGRAM CONFIG — ARIFA ZA HALI YA JUU (TELEGRAM TU)
# ══════════════════════════════════════════════════════════════════════════════
#
#  JINSI YA KUPATA BOT TOKEN:
#    1. Fungua Telegram → tafuta @BotFather
#    2. Tuma /newbot → fuata maelekezo → pata TOKEN
#    3. Tuma ujumbe mwowote kwa bot yako kwanza
#    4. Nenda: https://api.telegram.org/bot{TOKEN}/getUpdates
#    5. Tafuta "chat":{"id": ← hiyo ndiyo CHAT_ID yako
#
#  JINSI YA KUWEKA (salama):
#    export TELEGRAM_TOKEN="1234567890:ABCdefGHI..."
#    export TELEGRAM_CHAT_ID="123456789"
# ══════════════════════════════════════════════════════════════════════════════

TELEGRAM_CONFIG : Dict[str, Any] = {

    # ── 🔴 Swichi Kuu ─────────────────────────────────────────────────────────
    "ENABLED"                   : False,        # ← Badilisha True kama token umeweka
    "PRIMARY_ONLY"              : True,         # Tumia Telegram TU (hakuna email)

    # ── 🔑 Credentials ────────────────────────────────────────────────────────
    "BOT_TOKEN"                 : os.getenv("TELEGRAM_TOKEN",    ""),
    "CHAT_ID"                   : os.getenv("TELEGRAM_CHAT_ID",  ""),
    "GROUP_ID"                  : os.getenv("TELEGRAM_GROUP_ID", ""),   # Group signals (hiari)
    "ADMIN_CHAT_ID"             : os.getenv("TELEGRAM_ADMIN_ID", ""),   # Admin alerts

    # ── 📬 Aina za Arifa (kila moja inaweza kuzimwa peke yake) ────────────────
    "ALERTS"                    : {
        "TRADE_OPEN"            : True,    # 🟢 Biashara imefunguliwa
        "TRADE_CLOSE"           : True,    # 🔴 Biashara imefungwa
        "TRADE_MODIFY"          : True,    # ✏️  SL/TP imebadilishwa
        "BREAKEVEN"             : True,    # 🔒 SL → Break Even
        "PARTIAL_CLOSE"         : True,    # 📊 Sehemu imefungwa (TP1/TP2)
        "TRAILING_STOP"         : False,   # 🏃 Trailing update (nyingi — OFF)
        "SIGNAL_FOUND"          : True,    # 🎯 Signal mpya imepatikana
        "PREMIUM_SIGNAL"        : True,    # 💎 Premium signal (confidence ≥ 80%)
        "SIGNAL_REJECTED"       : False,   # ❌ Signal ilikataliwa
        "DAILY_REPORT"          : True,    # 📊 Ripoti ya siku saa 21 UTC
        "WEEKLY_REPORT"         : True,    # 📈 Ripoti ya wiki Jumamosi
        "MONTHLY_REPORT"        : True,    # 📅 Ripoti ya mwezi
        "RISK_ALERT"            : True,    # ⚠️  Onyo la hatari
        "DRAWDOWN_ALERT"        : True,    # 📉 Drawdown imezidi
        "CONSECUTIVE_LOSSES"    : True,    # 📛 Hasara mfululizo
        "EMERGENCY_STOP"        : True,    # 🚨 Emergency stop
        "MT5_CONNECTED"         : True,    # 🔌 MT5 imeunganika
        "MT5_DISCONNECTED"      : True,    # ⚡ MT5 imekatika
        "BRIDGE_STATUS"         : True,    # 🌉 Bridge status
        "ACCOUNT_UPDATE"        : True,    # 💰 Balance imebadilika sana
        "BOT_STARTED"           : True,    # 🤖 Bot imeanza
        "BOT_STOPPED"           : True,    # 🛑 Bot imesimama
        "NEWS_ALERT"            : True,    # 📰 High-impact news inakuja
        "KILL_ZONE_START"       : False,   # 🕐 Kill zone imeanza (OFF default)
        "SESSION_START"         : False,   # 🕐 Session imeanza (OFF)
        "HEARTBEAT"             : False,   # 💓 Ping ya maisha (OFF default)
        "ERROR"                 : True,    # 🔴 Makosa ya mfumo
        "SYNTHETIC_ALERT"       : True,    # 🎲 Synthetic signal maalum
    },

    # ── ⚙️  Mipangilio ya Kutuma ────────────────────────────────────────────────
    "TIMEOUT_SEC"               : 10,
    "RETRY_MAX"                 : 3,
    "RETRY_DELAY_SEC"           : 2.0,
    "RATE_LIMIT_PER_MIN"        : 20,
    "MAX_MSG_LENGTH"            : 4096,
    "PARSE_MODE"                : "HTML",
    "DISABLE_PREVIEW"           : True,

    # ── 📅 Ratiba za Ripoti ────────────────────────────────────────────────────
    "DAILY_REPORT_HOUR_UTC"     : 21,      # Tuma saa 21:00 UTC kila siku
    "WEEKLY_REPORT_DAY"         : 6,       # 6=Jumamosi
    "MONTHLY_REPORT_DAY"        : 1,       # Siku ya 1 ya mwezi
    "HEARTBEAT_INTERVAL_MIN"    : 60,      # Ping kila saa (kama ON)

    # ── 📏 Thresholds za Kutuma ─────────────────────────────────────────────────
    "MIN_CONFIDENCE_ALERT"      : 0.60,    # Tuma signal kama confidence ≥ 60%
    "PREMIUM_CONFIDENCE"        : 0.80,    # Premium signal template
    "DRAWDOWN_ALERT_PCT"        : 0.05,    # Onyo kama drawdown ≥ 5%
    "BALANCE_CHANGE_ALERT_PCT"  : 0.03,    # Tuma kama balance inabadilika ≥ 3%
    "CONSECUTIVE_LOSSES_ALERT"  : 3,       # Onyo baada ya hasara 3 mfululizo
}

# ── Telegram Message Templates (HTML format) ───────────────────────────────────
TG_MSGS : Dict[str, str] = {

    "TRADE_OPEN": (
        "╔══════════════════════════╗\n"
        "║  🤖 <b>NANOBOT AI</b> — <b>BIASHARA MPYA</b>  ║\n"
        "╚══════════════════════════╝\n\n"
        "{direction_icon} <b>{direction}</b> — <code>{symbol}</code>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "🏷️  Ticket    : <code>#{ticket}</code>\n"
        "🏦  Broker    : <code>{broker}</code>\n"
        "💰  Entry     : <code>{entry}</code>\n"
        "🛡️  Stop Loss  : <code>{sl}</code>  <i>({sl_pips:.0f} pips)</i>\n"
        "🎯  TP1       : <code>{tp1}</code>  <i>({tp1_pips:.0f} pips | {rr1:.1f}R)</i>\n"
        "🎯  TP2       : <code>{tp2}</code>  <i>({tp2_pips:.0f} pips | {rr2:.1f}R)</i>\n"
        "🎯  TP3       : <code>{tp3}</code>  <i>({tp3_pips:.0f} pips | {rr3:.1f}R)</i>\n"
        "📦  Lot       : <code>{lot}</code>\n"
        "💵  Risk      : <code>${risk_usd:.2f}</code>  <i>({risk_pct:.1f}%)</i>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "⚡  Confidence : <code>{confidence:.0f}%</code>\n"
        "🏅  Score     : <code>{score:.1f}/100</code>\n"
        "🔎  Ishara    : <code>{signals}</code>\n"
        "📡  Timeframe : <code>{timeframe}</code>\n"
        "🕐  Session   : <code>{session}</code>\n"
        "⏱️  Mode      : <code>{mode}</code>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "📅  <i>{time} UTC</i>\n"
        "<i>⚠️ Angalia akaunti yako kila wakati</i>"
    ),

    "TRADE_CLOSE": (
        "╔══════════════════════════╗\n"
        "║  🤖 <b>NANOBOT AI</b> — <b>BIASHARA IMEFUNGWA</b>  ║\n"
        "╚══════════════════════════╝\n\n"
        "{pnl_icon} <b>{pnl_label}</b> — <code>{symbol}</code>  {direction_icon}\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "🏷️  Ticket    : <code>#{ticket}</code>\n"
        "💵  P / L     : <b>{pnl_sign}${pnl_abs:.2f}</b>  <i>({pips:+.1f} pips)</i>\n"
        "📋  Sababu    : <code>{reason}</code>\n"
        "💰  Bei Kufunga: <code>{close_price}</code>\n"
        "⏱️  Muda      : <code>{duration}</code>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "💰  Balance   : <code>${balance:.2f}</code>\n"
        "📊  Equity    : <code>${equity:.2f}</code>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "📅  <i>{time} UTC</i>"
    ),

    "SIGNAL": (
        "╔══════════════════════════╗\n"
        "║  🤖 <b>NANOBOT AI — SIGNAL {direction}</b>  ║\n"
        "╚══════════════════════════╝\n\n"
        "{direction_icon} <b>{direction}</b> — <code>{symbol}</code>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "💰  Entry     : <code>{entry}</code>\n"
        "🛡️  Stop Loss  : <code>{sl}</code>  <i>({sl_pips:.0f} pips)</i>\n"
        "🎯  TP1       : <code>{tp1}</code>  <i>({rr1:.1f}R)</i>\n"
        "🎯  TP2       : <code>{tp2}</code>  <i>({rr2:.1f}R)</i>\n"
        "🎯  TP3       : <code>{tp3}</code>  <i>({rr3:.1f}R)</i>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "⚡  Confidence : <code>{confidence:.0f}%</code>\n"
        "🏅  Score     : <code>{score:.1f}/100</code>\n"
        "📡  Timeframe : <code>{timeframe}</code>\n"
        "🕐  Session   : <code>{session}</code>\n"
        "🔎  Ishara    : <code>{signals}</code>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "📅  <i>{time} UTC</i>"
    ),

    "PREMIUM_SIGNAL": (
        "╔══════════════════════════════════╗\n"
        "║  💎 <b>NANOBOT AI — PREMIUM SIGNAL!</b>  ║\n"
        "╚══════════════════════════════════╝\n\n"
        "{direction_icon}  <b>{direction}</b> — <code>{symbol}</code>  {direction_icon}\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "💰  Entry     : <code>{entry}</code>\n"
        "🛡️  Stop Loss  : <code>{sl}</code>  <i>({sl_pips:.0f} pips)</i>\n"
        "🎯  TP1       : <code>{tp1}</code>  <i>({rr1:.1f}R)</i>\n"
        "🎯  TP2       : <code>{tp2}</code>  <i>({rr2:.1f}R)</i>\n"
        "🎯  TP3       : <code>{tp3}</code>  <i>({rr3:.1f}R)</i>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "⚡  Confidence : <b>{confidence:.0f}%</b> 🔥\n"
        "🏅  Score     : <b>{score:.1f}/100</b>\n"
        "🔎  Ishara    : <code>{signals}</code>\n"
        "📡  Timeframe : <code>{timeframe}</code>\n"
        "🕐  Session   : <code>{session}</code>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "💎 <b>SIGNAL YA HALI YA JUU!</b> 💎\n"
        "📅  <i>{time} UTC</i>"
    ),

    "BREAKEVEN": (
        "🔒  <b>BREAK EVEN — Capital Inalindwa!</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "📊  <code>{symbol}</code>  {direction_icon}  |  <code>#{ticket}</code>\n"
        "🛡️  SL mpya   : <code>{new_sl}</code>\n"
        "📝  Ilikuwa   : <code>{old_sl}</code>\n"
        "📊  Faida     : <code>+{profit_pips:.0f} pips</code>\n"
        "💚  Faida imelindwa ✅\n"
        "📅  <i>{time} UTC</i>"
    ),

    "PARTIAL_CLOSE": (
        "📊  <b>SEHEMU IMEFUNGWA — TP{tp_level}</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "📊  <code>{symbol}</code>  |  <code>#{ticket}</code>\n"
        "📦  Lot iliyofungwa  : <code>{closed_lot}</code>  <i>({pct:.0f}%)</i>\n"
        "💵  P/L sehemu      : <b>{pnl_sign}${partial_pnl:.2f}</b>\n"
        "📦  Lot iliyobaki   : <code>{remaining_lot}</code>\n"
        "🛡️  SL imesogezwa   : <code>{new_sl}</code>\n"
        "📅  <i>{time} UTC</i>"
    ),

    "DAILY_REPORT": (
        "╔══════════════════════════════════╗\n"
        "║  📊 <b>RIPOTI YA SIKU — NANOBOT AI</b>  ║\n"
        "╚══════════════════════════════════╝\n\n"
        "📅  Tarehe       : <b>{date}</b>\n"
        "🏦  Broker       : <code>{broker}</code>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "💰  Balance      : <b>${balance:.2f}</b>\n"
        "📈  Equity       : <b>${equity:.2f}</b>\n"
        "💵  P/L Leo      : {pnl_icon} <b>{pnl_sign}${daily_pnl:.2f}</b>  <i>({daily_pct:+.2f}%)</i>\n"
        "📉  Drawdown     : <code>{drawdown:.2f}%</code>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "📊  Biashara Zote : <code>{total_trades}</code>\n"
        "✅  Zilishinda    : <code>{wins}</code>  <i>({win_rate:.1f}%)</i>\n"
        "❌  Zilishindwa   : <code>{losses}</code>\n"
        "⚡  Profit Factor : <code>{profit_factor:.2f}</code>\n"
        "📊  Sharpe Ratio  : <code>{sharpe:.2f}</code>\n"
        "📈  Biashara Bora : <b>+${best_trade:.2f}</b>\n"
        "📉  Mbaya Zaidi   : <b>-${worst_trade:.2f}</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "{symbols_breakdown}"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "🔌  MT5 Status    : <code>{mt5_status}</code>\n"
        "🤖  <i>NanoBot AI v{version} — Uptime: {uptime}</i>"
    ),

    "WEEKLY_REPORT": (
        "╔══════════════════════════════════╗\n"
        "║  📈 <b>RIPOTI YA WIKI — NANOBOT AI</b>  ║\n"
        "╚══════════════════════════════════╝\n\n"
        "📅  Wiki         : <b>{week_start} → {week_end}</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "💰  Balance Mwanzo : <code>${start_balance:.2f}</code>\n"
        "💰  Balance Mwisho : <b>${end_balance:.2f}</b>\n"
        "💵  P/L Wiki       : {pnl_icon} <b>{pnl_sign}${weekly_pnl:.2f}</b>  <i>({weekly_pct:+.2f}%)</i>\n"
        "📉  Max Drawdown   : <code>{max_dd:.2f}%</code>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "📊  Biashara Zote  : <code>{total_trades}</code>\n"
        "✅  Win Rate       : <code>{win_rate:.1f}%</code>\n"
        "⚡  Profit Factor  : <code>{profit_factor:.2f}</code>\n"
        "📊  Sharpe Ratio   : <code>{sharpe:.2f}</code>\n"
        "📊  Calmar Ratio   : <code>{calmar:.2f}</code>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "🏆  Top Symbol     : <b>{top_symbol} ({top_pnl:+.2f}$)</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "🤖  <i>NanoBot AI v{version}</i>"
    ),

    "RISK_ALERT": (
        "⚠️  <b>ONYO LA HATARI — NanoBot AI</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "🚨  Aina       : <code>{alert_type}</code>\n"
        "📊  Thamani    : <b>{value}</b>\n"
        "📋  Maelezo    : {message}\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "🔧  Hatua      : <i>{action}</i>\n"
        "💰  Balance    : <code>${balance:.2f}</code>\n"
        "📅  <i>{time} UTC</i>"
    ),

    "DRAWDOWN": (
        "📉  <b>DRAWDOWN ALERT — NanoBot AI</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "📊  Drawdown sasa  : <b>{drawdown:.2f}%</b>\n"
        "📊  Kiwango        : <code>{level}</code>\n"
        "💰  Balance        : <code>${balance:.2f}</code>\n"
        "📊  Equity         : <code>${equity:.2f}</code>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "🔧  <i>Mfumo umepunguza lot size otomatiki</i>\n"
        "📅  <i>{time} UTC</i>"
    ),

    "CONSECUTIVE_LOSSES": (
        "📛  <b>HASARA MFULULIZO — NanoBot AI</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "❌  Hasara     : <b>{count} mfululizo</b>\n"
        "💰  P/L Jumla  : <b>-${total_loss:.2f}</b>\n"
        "📉  Drawdown   : <code>{drawdown:.2f}%</code>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "🔧  <i>Lot imepunguzwa kwa 50%</i>\n"
        "⏸️  <i>Pumzika — tathmini strategy</i>\n"
        "📅  <i>{time} UTC</i>"
    ),

    "EMERGENCY": (
        "🚨🚨🚨  <b>EMERGENCY STOP — NANOBOT AI</b>  🚨🚨🚨\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "❌  Mfumo umesimamishwa MOJA KWA MOJA!\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "📋  Sababu          : <b>{reason}</b>\n"
        "📉  Drawdown        : <code>{drawdown:.2f}%</code>\n"
        "💰  Balance         : <code>${balance:.2f}</code>\n"
        "📊  Positions Wazi  : <code>{open_positions}</code>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "🔧  <b>ANGALIA MT5 YAKO SASA HIVI!</b>\n"
        "📅  <i>{time} UTC</i>"
    ),

    "MT5_CONNECTED": (
        "🔌  <b>MT5 IMEUNGANIKA ✅</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "🏦  Broker     : <code>{broker}</code>\n"
        "🖥️  Server     : <code>{server}</code>\n"
        "👤  Login      : <code>{login}</code>\n"
        "💰  Balance    : <code>${balance:.2f}</code>\n"
        "📊  Leverage   : <code>{leverage}</code>\n"
        "⚙️  Mode       : <code>{mode}</code>\n"
        "📅  <i>{time} UTC</i>"
    ),

    "MT5_DISCONNECTED": (
        "⚡  <b>MT5 IMEKATIKA</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "🔄  Inajaribu kuunganika upya...\n"
        "🏦  Broker     : <code>{broker}</code>\n"
        "🕐  Wakati     : <code>{time} UTC</code>\n"
        "<i>Itajaribu {retry_max} mara</i>"
    ),

    "BOT_STARTED": (
        "╔══════════════════════════════════╗\n"
        "║  🤖 <b>NANOBOT AI v{version} IMEANZA!</b>  ║\n"
        "╚══════════════════════════════════╝\n\n"
        "⚡  Toleo        : <b>v{version}</b>\n"
        "📊  Mode         : <code>{mode}</code>\n"
        "🏦  Broker(s)    : <code>{brokers}</code>\n"
        "💰  Balance      : <code>${balance:.2f}</code>\n"
        "📡  Symbols      : <code>{symbol_count}</code> zinafuatiliwa\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "📊  {symbols_list}\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "🕐  <i>{time} UTC</i>\n"
        "🤖  <i>NanoBot AI inafanya kazi kwa ajili yako!</i> 💪"
    ),

    "BOT_STOPPED": (
        "🛑  <b>NANOBOT AI IMESIMAMA</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "📋  Sababu     : <code>{reason}</code>\n"
        "⏱️  Uptime     : <code>{uptime}</code>\n"
        "📊  Biashara   : <code>{total_trades}</code> leo\n"
        "💵  P/L Leo    : <code>{daily_pnl:+.2f}$</code>\n"
        "📅  <i>{time} UTC</i>"
    ),

    "NEWS_ALERT": (
        "📰  <b>NEWS INAKUJA — {impact} IMPACT</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "📋  Tukio      : <code>{event}</code>\n"
        "🌍  Nchi       : <code>{country}</code>\n"
        "💱  Currency   : <code>{currency}</code>\n"
        "🕐  Wakati     : <code>{event_time} UTC</code>\n"
        "⏰  Inakuja kwa : <code>{minutes_left} dakika</code>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "⚠️  <i>Biashara mpya zimesimamishwa kwa dakika 30</i>\n"
        "📅  <i>{time} UTC</i>"
    ),

    "HEARTBEAT": (
        "💓  <b>NANOBOT AI — MAISHA</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "✅  Mfumo unafanya kazi vizuri\n"
        "💰  Balance    : <code>${balance:.2f}</code>\n"
        "📊  Positions  : <code>{open_pos}</code> wazi\n"
        "🔌  MT5        : <code>{mt5_status}</code>\n"
        "⏱️  Uptime     : <code>{uptime}</code>\n"
        "📅  <i>{time} UTC</i>"
    ),

    "ERROR": (
        "🔴  <b>ERROR — NanoBot AI</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "📋  Aina       : <code>{error_type}</code>\n"
        "💬  Ujumbe     : <code>{message}</code>\n"
        "📍  Mahali     : <code>{location}</code>\n"
        "📅  <i>{time} UTC</i>"
    ),
}

def send_telegram(text: str, level: str = "INFO",
                  token: str = "", chat_id: str = "") -> bool:
    """Helper function ya kutuma Telegram message kutoka moduli zingine."""
    tok = token  or TELEGRAM_CONFIG.get("BOT_TOKEN",  "")
    cid = chat_id or TELEGRAM_CONFIG.get("CHAT_ID",   "")
    if not tok or not cid:
        return False
    if not TELEGRAM_CONFIG.get("ENABLED"):
        return False
    try:
        import urllib.request, json as _json
        url  = f"https://api.telegram.org/bot{tok}/sendMessage"
        data = _json.dumps({
            "chat_id"                  : cid,
            "text"                     : text[:4096],
            "parse_mode"               : TELEGRAM_CONFIG["PARSE_MODE"],
            "disable_web_page_preview" : TELEGRAM_CONFIG["DISABLE_PREVIEW"],
        }).encode("utf-8")
        req = urllib.request.Request(url, data=data,
            headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status == 200
    except Exception:
        return False


# ══════════════════════════════════════════════════════════════════════════════
# §9 ║ FXSTREET NEWS CONFIG — HABARI ZA REAL-TIME (HAKUNA yfinance!)
# ══════════════════════════════════════════════════════════════════════════════
#
#  Mfumo huu unatumia FXStreet RSS na Economic Calendar PEKE YAKE.
#  HAKUNA yfinance. HAKUNA API keys za nje. HAKUNA malipo yoyote.
#  FXStreet inatoa habari na kalenda bure kwa RSS.
# ══════════════════════════════════════════════════════════════════════════════

NEWS_CONFIG : Dict[str, Any] = {

    # ── 🔴 Swichi Kuu ─────────────────────────────────────────────────────────
    "ENABLED"                   : True,
    "SOURCE"                    : "FXSTREET_ONLY",   # FXStreet peke yake

    # ── FXStreet RSS Feeds ────────────────────────────────────────────────────
    "FXSTREET_FEEDS"            : [
        "https://www.fxstreet.com/rss/news",
        "https://www.fxstreet.com/rss/analysis",
        "https://www.fxstreet.com/rss/news/forex",
        "https://www.fxstreet.com/rss/news/commodities",
        "https://www.fxstreet.com/rss/news/cryptocurrency",
    ],

    # ── Economic Calendar (JSON format) ───────────────────────────────────────
    "CALENDAR_URL"              : "https://nfs.faireconomy.media/ff_calendar_thisweek.json",
    "CALENDAR_BACKUP_URL"       : "https://www.fxstreet.com/economic-calendar",

    # ── Cache Settings ────────────────────────────────────────────────────────
    "CACHE_MINUTES"             : 15,          # Cache habari kwa dakika 15
    "CALENDAR_CACHE_MIN"        : 60,          # Cache calendar kwa saa 1
    "MAX_NEWS_AGE_HOURS"        : 6,           # Habari za zaidi ya masaa 6 → puuza

    # ── Impact Levels ─────────────────────────────────────────────────────────
    "HIGH_IMPACT_KEYWORDS"      : [
        "nfp", "non-farm payroll", "fomc", "fed decision", "rate decision",
        "cpi report", "gdp", "inflation data", "unemployment", "jobs report",
        "interest rate", "central bank", "emergency", "crisis", "war",
        "geopolitical", "surprise", "shock", "unexpected", "recession",
        "banking crisis", "quantitative easing", "quantitative tightening",
        "ecb decision", "boe decision", "boj decision", "rba decision",
    ],

    "MEDIUM_IMPACT_KEYWORDS"    : [
        "pmi", "retail sales", "trade balance", "consumer confidence",
        "housing data", "industrial production", "manufacturing",
        "services sector", "employment", "wages", "output",
    ],

    # ── Trading Blocks ─────────────────────────────────────────────────────────
    "BLOCK_BEFORE_HIGH_NEWS_MIN": 30,
    "BLOCK_AFTER_HIGH_NEWS_MIN" : 15,
    "BLOCK_MEDIUM_NEWS_MIN"     : 10,
    "ALLOW_SYNTHETIC_DURING_NEWS": True,       # Synthetic haziathiriwi na news

    # ── Sentiment Analysis ────────────────────────────────────────────────────
    "SENTIMENT_ENABLED"         : True,
    "SENTIMENT_WORDS_BULLISH"   : [
        "gain", "rise", "strong", "surge", "rally", "support", "higher",
        "bullish", "positive", "robust", "recover", "rebound", "boost",
        "hawkish", "hike", "increase", "uptick", "optimism", "beat", "exceed",
    ],
    "SENTIMENT_WORDS_BEARISH"   : [
        "fall", "drop", "weak", "decline", "slip", "slump", "lower",
        "bearish", "negative", "concern", "pressure", "sell", "dovish",
        "cut", "decrease", "pessimism", "crisis", "crash", "fear", "miss",
    ],

    # ── Mipangilio ya Misc ─────────────────────────────────────────────────────
    "SEND_ALERT_BEFORE_MIN"     : 15,          # Telegram dakika 15 kabla
    "BROWSER_URL"               : "https://www.fxstreet.com/economic-calendar",
    "PARSER_LIBRARY"            : "feedparser", # feedparser | requests
    "MAX_ARTICLES_PER_FEED"     : 20,
    "DEDUPLICATE_BY_URL"        : True,
    "MIN_CONFIDENCE_FOR_BIAS"   : 0.40,
    "MIN_NEWS_FOR_BIAS"         : 2,
}

# ══════════════════════════════════════════════════════════════════════════════
# §10 ║ ACCOUNT HELPER FUNCTIONS
# ══════════════════════════════════════════════════════════════════════════════

_ACCOUNT_LIST = [ACCOUNT_0, ACCOUNT_1]

def get_active_accounts() -> List[Dict[str, Any]]:
    """Pata accounts zote zilizo ON (ENABLED=True)."""
    if ACCOUNT == 0:
        return [ACCOUNT_0] if ACCOUNT_0["ENABLED"] else []
    elif ACCOUNT == 1:
        return [ACCOUNT_1] if ACCOUNT_1["ENABLED"] else []
    else:
        return [a for a in _ACCOUNT_LIST if a.get("ENABLED")]

def get_active_symbols() -> List[str]:
    """Pata symbols zote za accounts zinazofanya kazi."""
    seen : Set[str] = set()
    result: List[str] = []
    for acct in get_active_accounts():
        for sym in acct.get("SYMBOLS", []):
            if sym not in seen:
                seen.add(sym)
                result.append(sym)
    return result

def get_broker_for_symbol(symbol: str) -> str:
    """Tambua broker kwa symbol."""
    sym_up = symbol.upper()
    if symbol.endswith("m") and len(symbol) > 1:
        return "EXNESS"
    synthetic_keywords = [
        "volatility", "crash", "boom", "step", "jump", "range break",
        "dex", "r_", "1hz",
    ]
    for kw in synthetic_keywords:
        if kw in sym_up.lower():
            return "DERIV"
    if sym_up in {
        "XAUUSD","XAGUSD","EURUSD","GBPUSD","USDJPY","USDCHF",
        "AUDUSD","NZDUSD","USDCAD","EURGBP","EURJPY","GBPJPY",
        "AUDJPY","EURAUD","GBPAUD","EURCAD","USTECH","US30",
        "SPX500","UK100","GER40","BTCUSD","ETHUSD","LTCUSD",
        "XRPUSD","USOOIL","UKOIL",
    }:
        return "DERIV"
    return "EXNESS"

def get_magic(symbol: str, mode: str = "INTRADAY") -> int:
    """Pata magic number kwa symbol na mode."""
    return MAGIC_NUMBERS.get(symbol, {}).get(mode, 140001)

def get_account_selector_label() -> str:
    labels = {0: "EXNESS MT5 tu", 1: "DERIV MT5 tu", 2: "WOTE pamoja"}
    return labels.get(ACCOUNT, f"ACCOUNT={ACCOUNT}")


# ══════════════════════════════════════════════════════════════════════════════
# §11 ║ EXNESS SYMBOLS DATABASE — Specs kamili kwa kila symbol
# ══════════════════════════════════════════════════════════════════════════════

def _sym(
    display: str, category: str, pip: float, digits: int,
    contract: float, pv: float, min_lot: float, max_lot: float, step: float,
    spread_typ: float, spread_max: float, sl_pips: int, tp_pips: int,
    sl_atr: float = 1.2, tp_rr: float = 2.0, trailing: int = 0, breakeven: int = 0,
    is_jpy: bool = False, is_crypto: bool = False, is_synthetic: bool = False,
    is_commodity: bool = False, is_index: bool = False, is_energy: bool = False,
    confidence_min: float = 0.58, atr_typical: float = 0.0,
    swap_long: float = 0.0, swap_short: float = 0.0,
    sessions: Optional[List[str]] = None,
    magic: int = 140001, priority: int = 3, description: str = "",
) -> Dict[str, Any]:
    """Builder function ya Exness symbol entry."""
    pip_d = len(str(pip).rstrip("0").split(".")[-1]) if "." in str(pip) else 0
    return {
        "display_name"           : display,
        "broker"                 : "EXNESS",
        "category"               : category,
        "pip_size"               : pip,
        "pip_digits"             : pip_d,
        "point_size"             : pip / 10,
        "digits"                 : digits,
        "contract_size"          : contract,
        "pip_value_per_lot"      : pv,
        "min_lot"                : min_lot,
        "max_lot"                : max_lot,
        "lot_step"               : step,
        "spread_typical_pips"    : spread_typ,
        "spread_max_pips"        : spread_max,
        "spread_alert_pips"      : spread_typ * 2.5,
        "default_sl_pips"        : sl_pips,
        "default_tp_pips"        : tp_pips,
        "sl_atr_multiplier"      : sl_atr,
        "tp_rr_ratio"            : tp_rr,
        "trailing_pips"          : trailing if trailing else sl_pips,
        "breakeven_pips"         : breakeven if breakeven else int(sl_pips * 0.5),
        "is_jpy_pair"            : is_jpy,
        "is_crypto"              : is_crypto,
        "is_synthetic"           : is_synthetic,
        "is_commodity"           : is_commodity,
        "is_index"               : is_index,
        "is_energy"              : is_energy,
        "is_24h"                 : is_crypto or is_synthetic,
        "confidence_min"         : confidence_min,
        "atr_typical"            : atr_typical if atr_typical else pip * sl_pips,
        "swap_long"              : swap_long,
        "swap_short"             : swap_short,
        "optimal_sessions"       : sessions or ["LONDON", "NEW_YORK"],
        "magic"                  : magic,
        "priority"               : priority,
        "description"            : description,
    }

EXNESS_SYMBOLS: Dict[str, Dict[str, Any]] = {

    # ════════════════════════════════════════════════════════════════
    # 🥇 METALS
    # ════════════════════════════════════════════════════════════════
    "XAUUSDm": _sym("Gold / USD (Exness)",     "metal",
        pip=0.1, digits=2, contract=100, pv=1.0,
        min_lot=0.001, max_lot=50.0, step=0.001,
        spread_typ=1.5, spread_max=8.0,
        sl_pips=150, tp_pips=300, sl_atr=1.2, tp_rr=2.0,
        trailing=100, breakeven=75,
        is_commodity=True, confidence_min=0.60, atr_typical=15.0,
        swap_long=-2.5, swap_short=0.5,
        sessions=["LONDON","NEW_YORK","NY_LONDON_OVL"],
        magic=140001, priority=1,
        description="Gold Exness — symbol kuu, liquidity kubwa sana"),

    "XAGUSDm": _sym("Silver / USD (Exness)",   "metal",
        pip=0.01, digits=3, contract=5000, pv=5.0,
        min_lot=0.001, max_lot=50.0, step=0.001,
        spread_typ=2.0, spread_max=12.0,
        sl_pips=200, tp_pips=400, sl_atr=1.5, tp_rr=2.0,
        trailing=150, breakeven=100,
        is_commodity=True, confidence_min=0.60, atr_typical=20.0,
        swap_long=-3.0, swap_short=0.3,
        sessions=["LONDON","NEW_YORK"],
        magic=140010, priority=3,
        description="Silver Exness — inafuata Gold lakini na volatility zaidi"),

    "XPDUSDm": _sym("Palladium / USD (Exness)","metal",
        pip=0.1, digits=2, contract=100, pv=1.0,
        min_lot=0.001, max_lot=10.0, step=0.001,
        spread_typ=5.0, spread_max=30.0,
        sl_pips=300, tp_pips=600, sl_atr=2.0, tp_rr=2.0,
        is_commodity=True, confidence_min=0.65, atr_typical=50.0,
        sessions=["LONDON","NEW_YORK"],
        magic=140011, priority=5,
        description="Palladium — spread kubwa, huhitaji patience"),

    "XPTUSDm": _sym("Platinum / USD (Exness)", "metal",
        pip=0.1, digits=2, contract=100, pv=1.0,
        min_lot=0.001, max_lot=10.0, step=0.001,
        spread_typ=4.0, spread_max=20.0,
        sl_pips=250, tp_pips=500, sl_atr=1.8, tp_rr=2.0,
        is_commodity=True, confidence_min=0.65, atr_typical=30.0,
        sessions=["LONDON","NEW_YORK"],
        magic=140012, priority=5,
        description="Platinum — inafuata Gold kwa takriban 70%"),

    # ════════════════════════════════════════════════════════════════
    # ⛽ ENERGY
    # ════════════════════════════════════════════════════════════════
    "USOILm": _sym("US Oil WTI (Exness)",      "energy",
        pip=0.01, digits=3, contract=1000, pv=1.0,
        min_lot=0.001, max_lot=10.0, step=0.001,
        spread_typ=3.0, spread_max=15.0,
        sl_pips=300, tp_pips=600, sl_atr=1.5, tp_rr=2.0,
        trailing=200, breakeven=150,
        is_energy=True, confidence_min=0.62, atr_typical=1.5,
        swap_long=-5.0, swap_short=-2.0,
        sessions=["LONDON","NEW_YORK"],
        magic=140020, priority=3,
        description="US WTI Crude Oil — inathiriwa na OPEC na geopolitics"),

    "UKOILm": _sym("UK Oil Brent (Exness)",    "energy",
        pip=0.01, digits=3, contract=1000, pv=1.0,
        min_lot=0.001, max_lot=10.0, step=0.001,
        spread_typ=4.0, spread_max=18.0,
        sl_pips=300, tp_pips=600, sl_atr=1.5, tp_rr=2.0,
        is_energy=True, confidence_min=0.62, atr_typical=1.5,
        sessions=["LONDON"],
        magic=140021, priority=4,
        description="UK Brent Crude — spread kidogo zaidi kuliko WTI"),

    "NGASm":  _sym("Natural Gas (Exness)",     "energy",
        pip=0.001, digits=3, contract=10000, pv=1.0,
        min_lot=0.001, max_lot=5.0, step=0.001,
        spread_typ=5.0, spread_max=30.0,
        sl_pips=400, tp_pips=800, sl_atr=2.0, tp_rr=2.0,
        is_energy=True, confidence_min=0.68, atr_typical=0.1,
        sessions=["NEW_YORK"],
        magic=140022, priority=5,
        description="Natural Gas — volatility kali sana, huhitaji uzoefu"),

    # ════════════════════════════════════════════════════════════════
    # 💱 FOREX MAJORS
    # ════════════════════════════════════════════════════════════════
    "EURUSDm": _sym("EUR / USD (Exness)",       "forex_major",
        pip=0.0001, digits=5, contract=100000, pv=10.0,
        min_lot=0.001, max_lot=10.0, step=0.001,
        spread_typ=0.8, spread_max=4.0,
        sl_pips=80, tp_pips=160, sl_atr=1.2, tp_rr=2.0,
        trailing=60, breakeven=40,
        confidence_min=0.58, atr_typical=0.0080,
        swap_long=-3.5, swap_short=0.5,
        sessions=["LONDON","NEW_YORK","NY_LONDON_OVL"],
        magic=140005, priority=1,
        description="EUR/USD — jozi maarufu zaidi duniani, liquidity bora"),

    "GBPUSDm": _sym("GBP / USD (Exness)",       "forex_major",
        pip=0.0001, digits=5, contract=100000, pv=10.0,
        min_lot=0.001, max_lot=10.0, step=0.001,
        spread_typ=1.2, spread_max=6.0,
        sl_pips=100, tp_pips=200, sl_atr=1.3, tp_rr=2.0,
        trailing=70, breakeven=50,
        confidence_min=0.58, atr_typical=0.0100,
        swap_long=-3.0, swap_short=1.0,
        sessions=["LONDON","NEW_YORK","NY_LONDON_OVL"],
        magic=140006, priority=1,
        description="GBP/USD — Cable, BOE + BOJ inathiri sana"),

    "USDJPYm": _sym("USD / JPY (Exness)",       "forex_major",
        pip=0.01, digits=3, contract=100000, pv=6.6,
        min_lot=0.001, max_lot=10.0, step=0.001,
        spread_typ=0.8, spread_max=4.0,
        sl_pips=80, tp_pips=160, sl_atr=1.2, tp_rr=2.0,
        trailing=60, breakeven=40,
        is_jpy=True, confidence_min=0.58, atr_typical=0.80,
        swap_long=2.0, swap_short=-5.0,
        sessions=["TOKYO","LONDON","NEW_YORK"],
        magic=140007, priority=2,
        description="USD/JPY — carry trade, BOJ inathiri mno"),

    "USDCHFm": _sym("USD / CHF (Exness)",       "forex_major",
        pip=0.0001, digits=5, contract=100000, pv=11.0,
        min_lot=0.001, max_lot=10.0, step=0.001,
        spread_typ=1.0, spread_max=5.0,
        sl_pips=80, tp_pips=160, sl_atr=1.2, tp_rr=2.0,
        confidence_min=0.58, atr_typical=0.0080,
        swap_long=-2.0, swap_short=0.5,
        sessions=["LONDON","NEW_YORK"],
        magic=140008, priority=2,
        description="USD/CHF — safe haven pair, SNB inathiri"),

    "AUDUSDm": _sym("AUD / USD (Exness)",       "forex_major",
        pip=0.0001, digits=5, contract=100000, pv=10.0,
        min_lot=0.001, max_lot=10.0, step=0.001,
        spread_typ=0.9, spread_max=5.0,
        sl_pips=80, tp_pips=160, sl_atr=1.2, tp_rr=2.0,
        confidence_min=0.58, atr_typical=0.0075,
        swap_long=-2.0, swap_short=0.3,
        sessions=["TOKYO","LONDON"],
        magic=140030, priority=2,
        description="AUD/USD — Aussie, inathiriwa na China data na RBA"),

    "NZDUSDm": _sym("NZD / USD (Exness)",       "forex_major",
        pip=0.0001, digits=5, contract=100000, pv=10.0,
        min_lot=0.001, max_lot=10.0, step=0.001,
        spread_typ=1.2, spread_max=6.0,
        sl_pips=80, tp_pips=160, sl_atr=1.2, tp_rr=2.0,
        confidence_min=0.58, atr_typical=0.0070,
        swap_long=-1.8, swap_short=0.2,
        sessions=["TOKYO","LONDON"],
        magic=140031, priority=3,
        description="NZD/USD — Kiwi, inafuata AUD kwa karibu"),

    "USDCADm": _sym("USD / CAD (Exness)",       "forex_major",
        pip=0.0001, digits=5, contract=100000, pv=7.8,
        min_lot=0.001, max_lot=10.0, step=0.001,
        spread_typ=1.0, spread_max=5.0,
        sl_pips=80, tp_pips=160, sl_atr=1.2, tp_rr=2.0,
        confidence_min=0.58, atr_typical=0.0080,
        swap_long=-3.0, swap_short=0.8,
        sessions=["LONDON","NEW_YORK"],
        magic=140032, priority=2,
        description="USD/CAD — Loonie, inathiriwa na oil na BOC"),

    # ════════════════════════════════════════════════════════════════
    # 💱 FOREX MINORS
    # ════════════════════════════════════════════════════════════════
    "EURGBPm": _sym("EUR / GBP (Exness)",       "forex_minor",
        pip=0.0001, digits=5, contract=100000, pv=13.0,
        min_lot=0.001, max_lot=10.0, step=0.001,
        spread_typ=1.0, spread_max=5.0,
        sl_pips=60, tp_pips=120, sl_atr=1.2, tp_rr=2.0,
        confidence_min=0.60, atr_typical=0.0050,
        sessions=["LONDON"],
        magic=140040, priority=3,
        description="EUR/GBP — inathiriwa sana na ECB na BOE"),

    "EURJPYm": _sym("EUR / JPY (Exness)",       "forex_minor",
        pip=0.01, digits=3, contract=100000, pv=6.6,
        min_lot=0.001, max_lot=10.0, step=0.001,
        spread_typ=1.5, spread_max=7.0,
        sl_pips=100, tp_pips=200, sl_atr=1.3, tp_rr=2.0,
        is_jpy=True, confidence_min=0.60, atr_typical=1.0,
        sessions=["TOKYO","LONDON","NY_LONDON_OVL"],
        magic=140041, priority=2,
        description="EUR/JPY — cross maarufu, risk-on/off indicator"),

    "GBPJPYm": _sym("GBP / JPY (Exness)",       "forex_minor",
        pip=0.01, digits=3, contract=100000, pv=6.6,
        min_lot=0.001, max_lot=10.0, step=0.001,
        spread_typ=2.0, spread_max=10.0,
        sl_pips=130, tp_pips=260, sl_atr=1.5, tp_rr=2.0,
        is_jpy=True, confidence_min=0.62, atr_typical=1.3,
        sessions=["TOKYO","LONDON","NY_LONDON_OVL"],
        magic=140042, priority=2,
        description="GBP/JPY — 'The Beast', volatile sana"),

    "AUDJPYm": _sym("AUD / JPY (Exness)",       "forex_minor",
        pip=0.01, digits=3, contract=100000, pv=6.6,
        min_lot=0.001, max_lot=10.0, step=0.001,
        spread_typ=1.8, spread_max=8.0,
        sl_pips=100, tp_pips=200, sl_atr=1.3, tp_rr=2.0,
        is_jpy=True, confidence_min=0.60, atr_typical=0.9,
        sessions=["TOKYO","LONDON"],
        magic=140043, priority=3,
        description="AUD/JPY — risk-on indicator, inafuata sentiment"),

    "EURAUDm": _sym("EUR / AUD (Exness)",       "forex_minor",
        pip=0.0001, digits=5, contract=100000, pv=7.0,
        min_lot=0.001, max_lot=10.0, step=0.001,
        spread_typ=2.0, spread_max=9.0,
        sl_pips=100, tp_pips=200, sl_atr=1.3, tp_rr=2.0,
        confidence_min=0.60, atr_typical=0.0090,
        sessions=["LONDON","TOKYO"],
        magic=140044, priority=4,
        description="EUR/AUD — spread kidogo zaidi, sessions za Tokyo-London"),

    "GBPAUDm": _sym("GBP / AUD (Exness)",       "forex_minor",
        pip=0.0001, digits=5, contract=100000, pv=7.0,
        min_lot=0.001, max_lot=10.0, step=0.001,
        spread_typ=2.5, spread_max=12.0,
        sl_pips=120, tp_pips=240, sl_atr=1.5, tp_rr=2.0,
        confidence_min=0.62, atr_typical=0.0120,
        sessions=["LONDON","TOKYO"],
        magic=140045, priority=4,
        description="GBP/AUD — harakati kubwa, huhitaji SL pana"),

    "EURCADm": _sym("EUR / CAD (Exness)",       "forex_minor",
        pip=0.0001, digits=5, contract=100000, pv=7.8,
        min_lot=0.001, max_lot=10.0, step=0.001,
        spread_typ=1.8, spread_max=8.0,
        sl_pips=90, tp_pips=180, sl_atr=1.3, tp_rr=2.0,
        confidence_min=0.60, atr_typical=0.0090,
        sessions=["LONDON","NEW_YORK"],
        magic=140046, priority=4,
        description="EUR/CAD — inathiriwa na ECB, BOC na oil"),

    "GBPCADm": _sym("GBP / CAD (Exness)",       "forex_minor",
        pip=0.0001, digits=5, contract=100000, pv=7.8,
        min_lot=0.001, max_lot=10.0, step=0.001,
        spread_typ=2.5, spread_max=11.0,
        sl_pips=110, tp_pips=220, sl_atr=1.4, tp_rr=2.0,
        confidence_min=0.62, atr_typical=0.0110,
        sessions=["LONDON","NEW_YORK"],
        magic=140047, priority=4,
        description="GBP/CAD — medium liquidity, huhitaji macOS zaidi"),

    "CHFJPYm": _sym("CHF / JPY (Exness)",       "forex_minor",
        pip=0.01, digits=3, contract=100000, pv=6.6,
        min_lot=0.001, max_lot=10.0, step=0.001,
        spread_typ=2.5, spread_max=12.0,
        sl_pips=110, tp_pips=220, sl_atr=1.4, tp_rr=2.0,
        is_jpy=True, confidence_min=0.62, atr_typical=1.1,
        sessions=["TOKYO","LONDON"],
        magic=140048, priority=4,
        description="CHF/JPY — safe haven vs safe haven"),

    "NZDJPYm": _sym("NZD / JPY (Exness)",       "forex_minor",
        pip=0.01, digits=3, contract=100000, pv=6.6,
        min_lot=0.001, max_lot=10.0, step=0.001,
        spread_typ=2.0, spread_max=10.0,
        sl_pips=100, tp_pips=200, sl_atr=1.3, tp_rr=2.0,
        is_jpy=True, confidence_min=0.60, atr_typical=0.9,
        sessions=["TOKYO","LONDON"],
        magic=140049, priority=4,
        description="NZD/JPY — risk barometer"),

    "EURCHFm": _sym("EUR / CHF (Exness)",       "forex_minor",
        pip=0.0001, digits=5, contract=100000, pv=11.0,
        min_lot=0.001, max_lot=10.0, step=0.001,
        spread_typ=1.5, spread_max=8.0,
        sl_pips=80, tp_pips=160, sl_atr=1.2, tp_rr=2.0,
        confidence_min=0.58, atr_typical=0.0060,
        sessions=["LONDON"],
        magic=140050, priority=4,
        description="EUR/CHF — SNB intervention risk"),

    "GBPCHFm": _sym("GBP / CHF (Exness)",       "forex_minor",
        pip=0.0001, digits=5, contract=100000, pv=11.0,
        min_lot=0.001, max_lot=10.0, step=0.001,
        spread_typ=2.0, spread_max=10.0,
        sl_pips=100, tp_pips=200, sl_atr=1.3, tp_rr=2.0,
        confidence_min=0.60, atr_typical=0.0090,
        sessions=["LONDON"],
        magic=140051, priority=4,
        description="GBP/CHF — medium liquidity"),

    "AUDCADm": _sym("AUD / CAD (Exness)",       "forex_minor",
        pip=0.0001, digits=5, contract=100000, pv=7.8,
        min_lot=0.001, max_lot=10.0, step=0.001,
        spread_typ=2.0, spread_max=10.0,
        sl_pips=90, tp_pips=180, sl_atr=1.3, tp_rr=2.0,
        confidence_min=0.60, atr_typical=0.0080,
        sessions=["TOKYO","LONDON"],
        magic=140052, priority=4,
        description="AUD/CAD — commodity pair, oil + iron ore"),

    "NZDCADm": _sym("NZD / CAD (Exness)",       "forex_minor",
        pip=0.0001, digits=5, contract=100000, pv=7.8,
        min_lot=0.001, max_lot=10.0, step=0.001,
        spread_typ=2.5, spread_max=12.0,
        sl_pips=90, tp_pips=180, sl_atr=1.3, tp_rr=2.0,
        confidence_min=0.60, atr_typical=0.0070,
        sessions=["TOKYO","LONDON"],
        magic=140053, priority=5,
        description="NZD/CAD — low liquidity pair"),

    "AUDNZDm": _sym("AUD / NZD (Exness)",       "forex_minor",
        pip=0.0001, digits=5, contract=100000, pv=7.0,
        min_lot=0.001, max_lot=10.0, step=0.001,
        spread_typ=2.0, spread_max=10.0,
        sl_pips=80, tp_pips=160, sl_atr=1.2, tp_rr=2.0,
        confidence_min=0.60, atr_typical=0.0060,
        sessions=["TOKYO","LONDON"],
        magic=140054, priority=5,
        description="AUD/NZD — Oceania pair, inafuata RBA vs RBNZ"),

    # ════════════════════════════════════════════════════════════════
    # 🌍 FOREX EXOTICS (selected liquid ones)
    # ════════════════════════════════════════════════════════════════
    "USDMXNm": _sym("USD / MXN (Exness)",       "forex_exotic",
        pip=0.0001, digits=5, contract=100000, pv=5.0,
        min_lot=0.001, max_lot=5.0, step=0.001,
        spread_typ=30.0, spread_max=150.0,
        sl_pips=500, tp_pips=1000, sl_atr=2.0, tp_rr=2.0,
        confidence_min=0.68, atr_typical=0.05,
        swap_long=-15.0, swap_short=10.0,
        sessions=["NEW_YORK"],
        magic=140060, priority=5,
        description="USD/MXN — Peso, swap tofauti sana"),

    "USDBRLm": _sym("USD / BRL (Exness)",       "forex_exotic",
        pip=0.0001, digits=5, contract=100000, pv=2.0,
        min_lot=0.001, max_lot=5.0, step=0.001,
        spread_typ=40.0, spread_max=200.0,
        sl_pips=600, tp_pips=1200, sl_atr=2.0, tp_rr=2.0,
        confidence_min=0.70, atr_typical=0.06,
        sessions=["NEW_YORK"],
        magic=140061, priority=5,
        description="USD/BRL — Real ya Brazil"),

    "USDZARm": _sym("USD / ZAR (Exness)",       "forex_exotic",
        pip=0.0001, digits=5, contract=100000, pv=5.5,
        min_lot=0.001, max_lot=5.0, step=0.001,
        spread_typ=25.0, spread_max=120.0,
        sl_pips=400, tp_pips=800, sl_atr=2.0, tp_rr=2.0,
        confidence_min=0.68, atr_typical=0.04,
        sessions=["LONDON"],
        magic=140062, priority=5,
        description="USD/ZAR — Rand ya Afrika Kusini"),

    "USDSGDm": _sym("USD / SGD (Exness)",       "forex_exotic",
        pip=0.0001, digits=5, contract=100000, pv=7.4,
        min_lot=0.001, max_lot=5.0, step=0.001,
        spread_typ=8.0, spread_max=40.0,
        sl_pips=150, tp_pips=300, sl_atr=1.5, tp_rr=2.0,
        confidence_min=0.65, atr_typical=0.003,
        sessions=["TOKYO","LONDON"],
        magic=140063, priority=5,
        description="USD/SGD — Singapore Dollar, stable"),

    "USDHKDm": _sym("USD / HKD (Exness)",       "forex_exotic",
        pip=0.0001, digits=5, contract=100000, pv=12.8,
        min_lot=0.001, max_lot=5.0, step=0.001,
        spread_typ=3.0, spread_max=15.0,
        sl_pips=100, tp_pips=200, sl_atr=1.5, tp_rr=2.0,
        confidence_min=0.65, atr_typical=0.001,
        sessions=["TOKYO","LONDON"],
        magic=140064, priority=5,
        description="USD/HKD — Pegged kwa USD, harakati ndogo"),

    "USDCNHm": _sym("USD / CNH (Exness)",       "forex_exotic",
        pip=0.0001, digits=5, contract=100000, pv=1.4,
        min_lot=0.001, max_lot=5.0, step=0.001,
        spread_typ=10.0, spread_max=50.0,
        sl_pips=200, tp_pips=400, sl_atr=1.5, tp_rr=2.0,
        confidence_min=0.68, atr_typical=0.003,
        sessions=["TOKYO","LONDON"],
        magic=140065, priority=5,
        description="USD/CNH — Yuan ya China offshore"),

    "USDNOKm": _sym("USD / NOK (Exness)",       "forex_exotic",
        pip=0.0001, digits=5, contract=100000, pv=9.5,
        min_lot=0.001, max_lot=5.0, step=0.001,
        spread_typ=15.0, spread_max=80.0,
        sl_pips=300, tp_pips=600, sl_atr=1.8, tp_rr=2.0,
        confidence_min=0.65, atr_typical=0.012,
        sessions=["LONDON"],
        magic=140066, priority=5,
        description="USD/NOK — Norwegian Krone, inathiriwa na oil"),

    "USDSEKm": _sym("USD / SEK (Exness)",       "forex_exotic",
        pip=0.0001, digits=5, contract=100000, pv=9.5,
        min_lot=0.001, max_lot=5.0, step=0.001,
        spread_typ=15.0, spread_max=80.0,
        sl_pips=300, tp_pips=600, sl_atr=1.8, tp_rr=2.0,
        confidence_min=0.65, atr_typical=0.010,
        sessions=["LONDON"],
        magic=140067, priority=5,
        description="USD/SEK — Swedish Krona"),

    "EURNOKm": _sym("EUR / NOK (Exness)",       "forex_exotic",
        pip=0.0001, digits=5, contract=100000, pv=10.0,
        min_lot=0.001, max_lot=5.0, step=0.001,
        spread_typ=20.0, spread_max=100.0,
        sl_pips=400, tp_pips=800, sl_atr=2.0, tp_rr=2.0,
        confidence_min=0.68, atr_typical=0.015,
        sessions=["LONDON"],
        magic=140068, priority=5,
        description="EUR/NOK — inathiriwa sana na oil"),

    "EURSEKm": _sym("EUR / SEK (Exness)",       "forex_exotic",
        pip=0.0001, digits=5, contract=100000, pv=10.0,
        min_lot=0.001, max_lot=5.0, step=0.001,
        spread_typ=20.0, spread_max=100.0,
        sl_pips=400, tp_pips=800, sl_atr=2.0, tp_rr=2.0,
        confidence_min=0.68, atr_typical=0.012,
        sessions=["LONDON"],
        magic=140069, priority=5,
        description="EUR/SEK — Scandinavian cross"),

    "EURPLNm": _sym("EUR / PLN (Exness)",       "forex_exotic",
        pip=0.0001, digits=5, contract=100000, pv=2.5,
        min_lot=0.001, max_lot=5.0, step=0.001,
        spread_typ=20.0, spread_max=100.0,
        sl_pips=400, tp_pips=800, sl_atr=2.0, tp_rr=2.0,
        confidence_min=0.68, atr_typical=0.015,
        sessions=["LONDON"],
        magic=140070, priority=5,
        description="EUR/PLN — Polish Zloty"),

    # ════════════════════════════════════════════════════════════════
    # ₿ CRYPTO (EXNESS)
    # ════════════════════════════════════════════════════════════════
    "BTCUSDm": _sym("Bitcoin / USD (Exness)",   "crypto",
        pip=1.0, digits=2, contract=1, pv=1.0,
        min_lot=0.001, max_lot=2.0, step=0.001,
        spread_typ=30.0, spread_max=150.0,
        sl_pips=500, tp_pips=1000, sl_atr=1.5, tp_rr=2.0,
        trailing=300, breakeven=250,
        is_crypto=True, confidence_min=0.65, atr_typical=2000.0,
        sessions=["NEW_YORK","NY_LONDON_OVL"],
        magic=140002, priority=2,
        description="Bitcoin — volatility kubwa, 24/7, pattern imara"),

    "ETHUSDm": _sym("Ethereum / USD (Exness)",  "crypto",
        pip=0.1, digits=2, contract=1, pv=0.1,
        min_lot=0.001, max_lot=2.0, step=0.001,
        spread_typ=5.0, spread_max=25.0,
        sl_pips=400, tp_pips=800, sl_atr=1.5, tp_rr=2.0,
        is_crypto=True, confidence_min=0.65, atr_typical=100.0,
        sessions=["NEW_YORK"],
        magic=140080, priority=3,
        description="Ethereum — inafuata BTC kwa karibu 0.85"),

    "LTCUSDm": _sym("Litecoin / USD (Exness)",  "crypto",
        pip=0.01, digits=3, contract=1, pv=0.01,
        min_lot=0.001, max_lot=2.0, step=0.001,
        spread_typ=5.0, spread_max=30.0,
        sl_pips=500, tp_pips=1000, sl_atr=1.5, tp_rr=2.0,
        is_crypto=True, confidence_min=0.65, atr_typical=5.0,
        sessions=["NEW_YORK"],
        magic=140081, priority=4,
        description="Litecoin"),

    "XRPUSDm": _sym("Ripple / USD (Exness)",    "crypto",
        pip=0.0001, digits=5, contract=10000, pv=1.0,
        min_lot=0.001, max_lot=2.0, step=0.001,
        spread_typ=2.0, spread_max=10.0,
        sl_pips=500, tp_pips=1000, sl_atr=1.5, tp_rr=2.0,
        is_crypto=True, confidence_min=0.65, atr_typical=0.05,
        sessions=["NEW_YORK"],
        magic=140082, priority=4,
        description="Ripple XRP"),

    "BNBUSDm": _sym("BNB / USD (Exness)",       "crypto",
        pip=0.01, digits=3, contract=1, pv=0.01,
        min_lot=0.001, max_lot=2.0, step=0.001,
        spread_typ=3.0, spread_max=15.0,
        sl_pips=400, tp_pips=800, sl_atr=1.5, tp_rr=2.0,
        is_crypto=True, confidence_min=0.65, atr_typical=20.0,
        sessions=["NEW_YORK"],
        magic=140083, priority=4,
        description="Binance Coin"),

    "SOLUSDm": _sym("Solana / USD (Exness)",    "crypto",
        pip=0.01, digits=3, contract=1, pv=0.01,
        min_lot=0.001, max_lot=2.0, step=0.001,
        spread_typ=3.0, spread_max=15.0,
        sl_pips=400, tp_pips=800, sl_atr=1.5, tp_rr=2.0,
        is_crypto=True, confidence_min=0.65, atr_typical=15.0,
        sessions=["NEW_YORK"],
        magic=140084, priority=4,
        description="Solana"),

    "ADAUSDm": _sym("Cardano / USD (Exness)",   "crypto",
        pip=0.0001, digits=5, contract=10000, pv=1.0,
        min_lot=0.001, max_lot=2.0, step=0.001,
        spread_typ=2.0, spread_max=10.0,
        sl_pips=500, tp_pips=1000, sl_atr=1.5, tp_rr=2.0,
        is_crypto=True, confidence_min=0.65, atr_typical=0.03,
        sessions=["NEW_YORK"],
        magic=140085, priority=5,
        description="Cardano ADA"),

    "DOGEUSDm": _sym("Dogecoin / USD (Exness)", "crypto",
        pip=0.00001, digits=6, contract=100000, pv=1.0,
        min_lot=0.001, max_lot=2.0, step=0.001,
        spread_typ=2.0, spread_max=10.0,
        sl_pips=500, tp_pips=1000, sl_atr=1.5, tp_rr=2.0,
        is_crypto=True, confidence_min=0.65, atr_typical=0.005,
        sessions=["NEW_YORK"],
        magic=140086, priority=5,
        description="Dogecoin — sentiment-driven, memes"),

    # ════════════════════════════════════════════════════════════════
    # 📊 INDICES (EXNESS)
    # ════════════════════════════════════════════════════════════════
    "USTECHm": _sym("NASDAQ 100 (Exness)",      "index",
        pip=1.0, digits=2, contract=1, pv=1.0,
        min_lot=0.001, max_lot=5.0, step=0.001,
        spread_typ=1.8, spread_max=10.0,
        sl_pips=200, tp_pips=400, sl_atr=1.2, tp_rr=2.0,
        trailing=150, breakeven=100,
        is_index=True, confidence_min=0.62, atr_typical=200.0,
        swap_long=-2.0, swap_short=-1.0,
        sessions=["NEW_YORK","NY_LONDON_OVL"],
        magic=140003, priority=2,
        description="NASDAQ 100 — tech stocks, inafungua 13:30 UTC"),

    "US30m":   _sym("Dow Jones (Exness)",       "index",
        pip=1.0, digits=2, contract=1, pv=1.0,
        min_lot=0.001, max_lot=5.0, step=0.001,
        spread_typ=2.5, spread_max=12.0,
        sl_pips=200, tp_pips=400, sl_atr=1.2, tp_rr=2.0,
        trailing=150, breakeven=100,
        is_index=True, confidence_min=0.60, atr_typical=200.0,
        swap_long=-1.5, swap_short=-0.8,
        sessions=["NEW_YORK","NY_LONDON_OVL"],
        magic=140004, priority=2,
        description="Dow Jones 30 — blue chip index"),

    "SP500m":  _sym("S&P 500 (Exness)",         "index",
        pip=0.1, digits=2, contract=1, pv=1.0,
        min_lot=0.001, max_lot=5.0, step=0.001,
        spread_typ=0.8, spread_max=4.0,
        sl_pips=150, tp_pips=300, sl_atr=1.2, tp_rr=2.0,
        is_index=True, confidence_min=0.62, atr_typical=50.0,
        swap_long=-1.8, swap_short=-0.9,
        sessions=["NEW_YORK","NY_LONDON_OVL"],
        magic=140009, priority=2,
        description="S&P 500 — index broadest ya US"),

    "UK100m":  _sym("FTSE 100 (Exness)",        "index",
        pip=1.0, digits=2, contract=1, pv=1.28,
        min_lot=0.001, max_lot=5.0, step=0.001,
        spread_typ=2.0, spread_max=10.0,
        sl_pips=150, tp_pips=300, sl_atr=1.2, tp_rr=2.0,
        is_index=True, confidence_min=0.62, atr_typical=50.0,
        sessions=["LONDON"],
        magic=140090, priority=3,
        description="FTSE 100 — UK index, hufungua asubuhi"),

    "GER40m":  _sym("DAX 40 (Exness)",          "index",
        pip=1.0, digits=2, contract=1, pv=1.1,
        min_lot=0.001, max_lot=5.0, step=0.001,
        spread_typ=2.0, spread_max=10.0,
        sl_pips=180, tp_pips=360, sl_atr=1.2, tp_rr=2.0,
        is_index=True, confidence_min=0.62, atr_typical=80.0,
        sessions=["LONDON","NY_LONDON_OVL"],
        magic=140091, priority=3,
        description="DAX 40 — Germany index, volatile sana"),

    "JPN225m": _sym("Nikkei 225 (Exness)",      "index",
        pip=1.0, digits=2, contract=1, pv=0.65,
        min_lot=0.001, max_lot=5.0, step=0.001,
        spread_typ=5.0, spread_max=25.0,
        sl_pips=250, tp_pips=500, sl_atr=1.5, tp_rr=2.0,
        is_index=True, confidence_min=0.62, atr_typical=150.0,
        sessions=["TOKYO"],
        magic=140092, priority=3,
        description="Nikkei 225 — Japan index, BOJ inathiri"),

    "AUS200m": _sym("ASX 200 (Exness)",         "index",
        pip=1.0, digits=2, contract=1, pv=0.65,
        min_lot=0.001, max_lot=5.0, step=0.001,
        spread_typ=3.0, spread_max=15.0,
        sl_pips=150, tp_pips=300, sl_atr=1.2, tp_rr=2.0,
        is_index=True, confidence_min=0.62, atr_typical=60.0,
        sessions=["TOKYO"],
        magic=140093, priority=4,
        description="ASX 200 — Australia index"),

    "FRA40m":  _sym("CAC 40 (Exness)",          "index",
        pip=1.0, digits=2, contract=1, pv=1.1,
        min_lot=0.001, max_lot=5.0, step=0.001,
        spread_typ=2.5, spread_max=12.0,
        sl_pips=150, tp_pips=300, sl_atr=1.2, tp_rr=2.0,
        is_index=True, confidence_min=0.62, atr_typical=60.0,
        sessions=["LONDON"],
        magic=140094, priority=4,
        description="CAC 40 — France index"),
}


# ══════════════════════════════════════════════════════════════════════════════
# §12 ║ DERIV SYMBOLS DATABASE — Specs kamili kwa kila symbol
# ══════════════════════════════════════════════════════════════════════════════

def _dsym(
    display: str, category: str, pip: float, digits: int,
    contract: float, pv: float, min_lot: float, max_lot: float, step: float,
    spread_typ: float, spread_max: float, sl_pips: int, tp_pips: int,
    sl_atr: float = 1.2, tp_rr: float = 2.0, trailing: int = 0, breakeven: int = 0,
    is_jpy: bool = False, is_crypto: bool = False, is_synthetic: bool = False,
    is_commodity: bool = False, is_index: bool = False, is_energy: bool = False,
    confidence_min: float = 0.58, atr_typical: float = 0.0,
    ws_symbol: str = "", swap_long: float = 0.0, swap_short: float = 0.0,
    sessions: Optional[List[str]] = None,
    magic: int = 141001, priority: int = 3,
    best_direction: str = "",
    description: str = "",
) -> Dict[str, Any]:
    """Builder function ya Deriv symbol entry."""
    pip_d = len(str(pip).rstrip("0").split(".")[-1]) if "." in str(pip) else 0
    return {
        "display_name"           : display,
        "broker"                 : "DERIV",
        "category"               : category,
        "pip_size"               : pip,
        "pip_digits"             : pip_d,
        "point_size"             : pip / 10,
        "digits"                 : digits,
        "contract_size"          : contract,
        "pip_value_per_lot"      : pv,
        "min_lot"                : min_lot,
        "max_lot"                : max_lot,
        "lot_step"               : step,
        "spread_typical_pips"    : spread_typ,
        "spread_max_pips"        : spread_max,
        "spread_alert_pips"      : spread_typ * 2.5,
        "default_sl_pips"        : sl_pips,
        "default_tp_pips"        : tp_pips,
        "sl_atr_multiplier"      : sl_atr,
        "tp_rr_ratio"            : tp_rr,
        "trailing_pips"          : trailing if trailing else sl_pips,
        "breakeven_pips"         : breakeven if breakeven else int(sl_pips * 0.5),
        "is_jpy_pair"            : is_jpy,
        "is_crypto"              : is_crypto,
        "is_synthetic"           : is_synthetic,
        "is_commodity"           : is_commodity,
        "is_index"               : is_index,
        "is_energy"              : is_energy,
        "is_24h"                 : is_crypto or is_synthetic,
        "confidence_min"         : confidence_min,
        "atr_typical"            : atr_typical if atr_typical else pip * sl_pips,
        "ws_symbol"              : ws_symbol,
        "swap_long"              : swap_long,
        "swap_short"             : swap_short,
        "optimal_sessions"       : sessions or ["LONDON", "NEW_YORK"],
        "magic"                  : magic,
        "priority"               : priority,
        "best_direction"         : best_direction,
        "description"            : description,
    }

DERIV_SYMBOLS: Dict[str, Dict[str, Any]] = {

    # ════════════════════════════════════════════════════════════════
    # 🥇 METALS (DERIV)
    # ════════════════════════════════════════════════════════════════
    "XAUUSD": _dsym("Gold / USD (Deriv)",       "metal",
        pip=0.01, digits=2, contract=100, pv=1.0,
        min_lot=0.01, max_lot=50.0, step=0.01,
        spread_typ=2.0, spread_max=10.0,
        sl_pips=150, tp_pips=300, sl_atr=1.2, tp_rr=2.0,
        trailing=100, breakeven=75,
        is_commodity=True, confidence_min=0.60, atr_typical=15.0,
        ws_symbol="frxXAUUSD",
        sessions=["LONDON","NEW_YORK","NY_LONDON_OVL"],
        magic=141001, priority=1,
        description="Gold Deriv MT5 — sawa na XAUUSDm Exness"),

    "XAGUSD": _dsym("Silver / USD (Deriv)",     "metal",
        pip=0.001, digits=3, contract=5000, pv=5.0,
        min_lot=0.01, max_lot=50.0, step=0.01,
        spread_typ=2.5, spread_max=15.0,
        sl_pips=200, tp_pips=400, sl_atr=1.5, tp_rr=2.0,
        is_commodity=True, confidence_min=0.60, atr_typical=20.0,
        ws_symbol="frxXAGUSD",
        sessions=["LONDON","NEW_YORK"],
        magic=141010, priority=3,
        description="Silver Deriv MT5"),

    # ════════════════════════════════════════════════════════════════
    # ⛽ ENERGY (DERIV)
    # ════════════════════════════════════════════════════════════════
    "USOil": _dsym("US Oil WTI (Deriv)",        "energy",
        pip=0.01, digits=2, contract=1000, pv=1.0,
        min_lot=0.01, max_lot=10.0, step=0.01,
        spread_typ=3.0, spread_max=15.0,
        sl_pips=300, tp_pips=600, sl_atr=1.5, tp_rr=2.0,
        is_energy=True, confidence_min=0.62, atr_typical=1.5,
        ws_symbol="OTC_USOIL",
        sessions=["LONDON","NEW_YORK"],
        magic=141020, priority=3,
        description="WTI Crude Oil Deriv"),

    "UKOil": _dsym("UK Oil Brent (Deriv)",      "energy",
        pip=0.01, digits=2, contract=1000, pv=1.0,
        min_lot=0.01, max_lot=10.0, step=0.01,
        spread_typ=4.0, spread_max=20.0,
        sl_pips=300, tp_pips=600, sl_atr=1.5, tp_rr=2.0,
        is_energy=True, confidence_min=0.62, atr_typical=1.5,
        ws_symbol="OTC_BRENT",
        sessions=["LONDON"],
        magic=141021, priority=4,
        description="Brent Crude Deriv"),

    # ════════════════════════════════════════════════════════════════
    # 💱 FOREX MAJORS (DERIV)
    # ════════════════════════════════════════════════════════════════
    "EURUSD": _dsym("EUR / USD (Deriv)",         "forex_major",
        pip=0.0001, digits=5, contract=100000, pv=10.0,
        min_lot=0.01, max_lot=10.0, step=0.01,
        spread_typ=1.0, spread_max=5.0,
        sl_pips=80, tp_pips=160, sl_atr=1.2, tp_rr=2.0,
        confidence_min=0.58, atr_typical=0.0080,
        ws_symbol="frxEURUSD",
        sessions=["LONDON","NEW_YORK","NY_LONDON_OVL"],
        magic=141005, priority=1,
        description="EUR/USD Deriv"),

    "GBPUSD": _dsym("GBP / USD (Deriv)",         "forex_major",
        pip=0.0001, digits=5, contract=100000, pv=10.0,
        min_lot=0.01, max_lot=10.0, step=0.01,
        spread_typ=1.5, spread_max=7.0,
        sl_pips=100, tp_pips=200, sl_atr=1.3, tp_rr=2.0,
        confidence_min=0.58, atr_typical=0.0100,
        ws_symbol="frxGBPUSD",
        sessions=["LONDON","NEW_YORK","NY_LONDON_OVL"],
        magic=141006, priority=1,
        description="GBP/USD Deriv"),

    "USDJPY": _dsym("USD / JPY (Deriv)",         "forex_major",
        pip=0.01, digits=3, contract=100000, pv=6.6,
        min_lot=0.01, max_lot=10.0, step=0.01,
        spread_typ=1.0, spread_max=5.0,
        sl_pips=80, tp_pips=160, sl_atr=1.2, tp_rr=2.0,
        is_jpy=True, confidence_min=0.58, atr_typical=0.80,
        ws_symbol="frxUSDJPY",
        sessions=["TOKYO","LONDON","NEW_YORK"],
        magic=141007, priority=2,
        description="USD/JPY Deriv"),

    "USDCHF": _dsym("USD / CHF (Deriv)",         "forex_major",
        pip=0.0001, digits=5, contract=100000, pv=11.0,
        min_lot=0.01, max_lot=10.0, step=0.01,
        spread_typ=1.2, spread_max=6.0,
        sl_pips=80, tp_pips=160, sl_atr=1.2, tp_rr=2.0,
        confidence_min=0.58, atr_typical=0.0080,
        ws_symbol="frxUSDCHF",
        sessions=["LONDON","NEW_YORK"],
        magic=141008, priority=2,
        description="USD/CHF Deriv"),

    "AUDUSD": _dsym("AUD / USD (Deriv)",         "forex_major",
        pip=0.0001, digits=5, contract=100000, pv=10.0,
        min_lot=0.01, max_lot=10.0, step=0.01,
        spread_typ=1.2, spread_max=6.0,
        sl_pips=80, tp_pips=160, sl_atr=1.2, tp_rr=2.0,
        confidence_min=0.58, atr_typical=0.0075,
        ws_symbol="frxAUDUSD",
        sessions=["TOKYO","LONDON"],
        magic=141030, priority=2,
        description="AUD/USD Deriv"),

    "NZDUSD": _dsym("NZD / USD (Deriv)",         "forex_major",
        pip=0.0001, digits=5, contract=100000, pv=10.0,
        min_lot=0.01, max_lot=10.0, step=0.01,
        spread_typ=1.5, spread_max=7.0,
        sl_pips=80, tp_pips=160, sl_atr=1.2, tp_rr=2.0,
        confidence_min=0.58, atr_typical=0.0070,
        ws_symbol="frxNZDUSD",
        sessions=["TOKYO","LONDON"],
        magic=141031, priority=3,
        description="NZD/USD Deriv"),

    "USDCAD": _dsym("USD / CAD (Deriv)",         "forex_major",
        pip=0.0001, digits=5, contract=100000, pv=7.8,
        min_lot=0.01, max_lot=10.0, step=0.01,
        spread_typ=1.2, spread_max=6.0,
        sl_pips=80, tp_pips=160, sl_atr=1.2, tp_rr=2.0,
        confidence_min=0.58, atr_typical=0.0080,
        ws_symbol="frxUSDCAD",
        sessions=["LONDON","NEW_YORK"],
        magic=141032, priority=2,
        description="USD/CAD Deriv"),

    # ════════════════════════════════════════════════════════════════
    # 💱 FOREX MINORS (DERIV)
    # ════════════════════════════════════════════════════════════════
    "EURGBP": _dsym("EUR / GBP (Deriv)",         "forex_minor",
        pip=0.0001, digits=5, contract=100000, pv=13.0,
        min_lot=0.01, max_lot=10.0, step=0.01,
        spread_typ=1.2, spread_max=6.0,
        sl_pips=60, tp_pips=120, sl_atr=1.2, tp_rr=2.0,
        confidence_min=0.60, atr_typical=0.0050,
        ws_symbol="frxEURGBP",
        sessions=["LONDON"],
        magic=141040, priority=3,
        description="EUR/GBP Deriv"),

    "EURJPY": _dsym("EUR / JPY (Deriv)",         "forex_minor",
        pip=0.01, digits=3, contract=100000, pv=6.6,
        min_lot=0.01, max_lot=10.0, step=0.01,
        spread_typ=1.8, spread_max=8.0,
        sl_pips=100, tp_pips=200, sl_atr=1.3, tp_rr=2.0,
        is_jpy=True, confidence_min=0.60, atr_typical=1.0,
        ws_symbol="frxEURJPY",
        sessions=["TOKYO","LONDON"],
        magic=141041, priority=2,
        description="EUR/JPY Deriv"),

    "GBPJPY": _dsym("GBP / JPY (Deriv)",         "forex_minor",
        pip=0.01, digits=3, contract=100000, pv=6.6,
        min_lot=0.01, max_lot=10.0, step=0.01,
        spread_typ=2.5, spread_max=12.0,
        sl_pips=130, tp_pips=260, sl_atr=1.5, tp_rr=2.0,
        is_jpy=True, confidence_min=0.62, atr_typical=1.3,
        ws_symbol="frxGBPJPY",
        sessions=["TOKYO","LONDON","NY_LONDON_OVL"],
        magic=141042, priority=2,
        description="GBP/JPY — The Beast"),

    "AUDJPY": _dsym("AUD / JPY (Deriv)",         "forex_minor",
        pip=0.01, digits=3, contract=100000, pv=6.6,
        min_lot=0.01, max_lot=10.0, step=0.01,
        spread_typ=2.0, spread_max=10.0,
        sl_pips=100, tp_pips=200, sl_atr=1.3, tp_rr=2.0,
        is_jpy=True, confidence_min=0.60, atr_typical=0.9,
        ws_symbol="frxAUDJPY",
        sessions=["TOKYO","LONDON"],
        magic=141043, priority=3,
        description="AUD/JPY Deriv"),

    "EURAUD": _dsym("EUR / AUD (Deriv)",         "forex_minor",
        pip=0.0001, digits=5, contract=100000, pv=7.0,
        min_lot=0.01, max_lot=10.0, step=0.01,
        spread_typ=2.2, spread_max=10.0,
        sl_pips=100, tp_pips=200, sl_atr=1.3, tp_rr=2.0,
        confidence_min=0.60, atr_typical=0.0090,
        ws_symbol="frxEURAUD",
        sessions=["TOKYO","LONDON"],
        magic=141044, priority=4,
        description="EUR/AUD Deriv"),

    "GBPAUD": _dsym("GBP / AUD (Deriv)",         "forex_minor",
        pip=0.0001, digits=5, contract=100000, pv=7.0,
        min_lot=0.01, max_lot=10.0, step=0.01,
        spread_typ=2.8, spread_max=13.0,
        sl_pips=120, tp_pips=240, sl_atr=1.5, tp_rr=2.0,
        confidence_min=0.62, atr_typical=0.0120,
        ws_symbol="frxGBPAUD",
        sessions=["LONDON","TOKYO"],
        magic=141045, priority=4,
        description="GBP/AUD Deriv"),

    "EURCAD": _dsym("EUR / CAD (Deriv)",         "forex_minor",
        pip=0.0001, digits=5, contract=100000, pv=7.8,
        min_lot=0.01, max_lot=10.0, step=0.01,
        spread_typ=2.0, spread_max=9.0,
        sl_pips=90, tp_pips=180, sl_atr=1.3, tp_rr=2.0,
        confidence_min=0.60, atr_typical=0.0090,
        ws_symbol="frxEURCAD",
        sessions=["LONDON","NEW_YORK"],
        magic=141046, priority=4,
        description="EUR/CAD Deriv"),

    # ════════════════════════════════════════════════════════════════
    # 📊 INDICES (DERIV)
    # ════════════════════════════════════════════════════════════════
    "USTECH": _dsym("US Tech 100 / Nasdaq (Deriv)", "index",
        pip=1.0, digits=2, contract=1, pv=1.0,
        min_lot=0.01, max_lot=5.0, step=0.01,
        spread_typ=2.0, spread_max=10.0,
        sl_pips=200, tp_pips=400, sl_atr=1.2, tp_rr=2.0,
        is_index=True, confidence_min=0.62, atr_typical=200.0,
        ws_symbol="OTC_NDX",
        sessions=["NEW_YORK","NY_LONDON_OVL"],
        magic=141003, priority=2,
        description="NASDAQ 100 Deriv"),

    "US30": _dsym("US Wall Street 30 (Deriv)",   "index",
        pip=1.0, digits=2, contract=1, pv=1.0,
        min_lot=0.01, max_lot=5.0, step=0.01,
        spread_typ=3.0, spread_max=15.0,
        sl_pips=200, tp_pips=400, sl_atr=1.2, tp_rr=2.0,
        is_index=True, confidence_min=0.62, atr_typical=200.0,
        ws_symbol="OTC_DJI",
        sessions=["NEW_YORK","NY_LONDON_OVL"],
        magic=141004, priority=2,
        description="Dow Jones 30 Deriv"),

    "SPX500": _dsym("S&P 500 (Deriv)",           "index",
        pip=0.1, digits=2, contract=1, pv=1.0,
        min_lot=0.01, max_lot=5.0, step=0.01,
        spread_typ=0.8, spread_max=4.0,
        sl_pips=150, tp_pips=300, sl_atr=1.2, tp_rr=2.0,
        is_index=True, confidence_min=0.62, atr_typical=50.0,
        ws_symbol="OTC_SPC",
        sessions=["NEW_YORK","NY_LONDON_OVL"],
        magic=141009, priority=2,
        description="S&P 500 Deriv"),

    "UK100": _dsym("UK 100 / FTSE (Deriv)",      "index",
        pip=1.0, digits=2, contract=1, pv=1.28,
        min_lot=0.01, max_lot=5.0, step=0.01,
        spread_typ=2.0, spread_max=10.0,
        sl_pips=150, tp_pips=300, sl_atr=1.2, tp_rr=2.0,
        is_index=True, confidence_min=0.62, atr_typical=50.0,
        ws_symbol="OTC_UKX",
        sessions=["LONDON"],
        magic=141090, priority=3,
        description="FTSE 100 Deriv"),

    "GER40": _dsym("Germany 40 / DAX (Deriv)",   "index",
        pip=1.0, digits=2, contract=1, pv=1.1,
        min_lot=0.01, max_lot=5.0, step=0.01,
        spread_typ=2.0, spread_max=10.0,
        sl_pips=180, tp_pips=360, sl_atr=1.2, tp_rr=2.0,
        is_index=True, confidence_min=0.62, atr_typical=80.0,
        ws_symbol="OTC_GDAXI",
        sessions=["LONDON","NY_LONDON_OVL"],
        magic=141091, priority=3,
        description="DAX 40 Deriv"),

    # ════════════════════════════════════════════════════════════════
    # ₿ CRYPTO (DERIV)
    # ════════════════════════════════════════════════════════════════
    "BTCUSD": _dsym("Bitcoin / USD (Deriv)",     "crypto",
        pip=1.0, digits=2, contract=1, pv=1.0,
        min_lot=0.01, max_lot=2.0, step=0.01,
        spread_typ=15.0, spread_max=80.0,
        sl_pips=500, tp_pips=1000, sl_atr=1.5, tp_rr=2.0,
        is_crypto=True, confidence_min=0.62, atr_typical=2000.0,
        ws_symbol="cryBTCUSD",
        sessions=["NEW_YORK","NY_LONDON_OVL"],
        magic=142002, priority=2,
        description="Bitcoin Deriv"),

    "ETHUSD": _dsym("Ethereum / USD (Deriv)",    "crypto",
        pip=0.1, digits=2, contract=1, pv=0.1,
        min_lot=0.01, max_lot=2.0, step=0.01,
        spread_typ=5.0, spread_max=25.0,
        sl_pips=400, tp_pips=800, sl_atr=1.5, tp_rr=2.0,
        is_crypto=True, confidence_min=0.62, atr_typical=100.0,
        ws_symbol="cryETHUSD",
        sessions=["NEW_YORK"],
        magic=142003, priority=3,
        description="Ethereum Deriv"),

    "LTCUSD": _dsym("Litecoin / USD (Deriv)",    "crypto",
        pip=0.01, digits=3, contract=1, pv=0.01,
        min_lot=0.01, max_lot=2.0, step=0.01,
        spread_typ=5.0, spread_max=30.0,
        sl_pips=500, tp_pips=1000, sl_atr=1.5, tp_rr=2.0,
        is_crypto=True, confidence_min=0.65, atr_typical=5.0,
        ws_symbol="cryLTCUSD",
        sessions=["NEW_YORK"],
        magic=142004, priority=4,
        description="Litecoin Deriv"),

    "XRPUSD": _dsym("Ripple / USD (Deriv)",      "crypto",
        pip=0.0001, digits=5, contract=10000, pv=1.0,
        min_lot=0.01, max_lot=2.0, step=0.01,
        spread_typ=2.0, spread_max=10.0,
        sl_pips=500, tp_pips=1000, sl_atr=1.5, tp_rr=2.0,
        is_crypto=True, confidence_min=0.65, atr_typical=0.05,
        ws_symbol="cryXRPUSD",
        sessions=["NEW_YORK"],
        magic=142005, priority=4,
        description="Ripple Deriv"),

    # ════════════════════════════════════════════════════════════════
    # 🎲 SYNTHETIC — VOLATILITY INDICES (standard)
    # ════════════════════════════════════════════════════════════════
    "Volatility 10 Index": _dsym("Volatility 10 Index",   "synthetic",
        pip=0.001, digits=4, contract=1, pv=0.01,
        min_lot=0.001, max_lot=1000.0, step=0.001,
        spread_typ=0.3, spread_max=1.5,
        sl_pips=200, tp_pips=400, sl_atr=1.0, tp_rr=2.0,
        is_synthetic=True, confidence_min=0.58, atr_typical=0.3,
        ws_symbol="R_10", sessions=["ALL"],
        magic=142101, priority=4,
        description="V10 — laini sana, inafaa kwa wanaoanza"),

    "Volatility 25 Index": _dsym("Volatility 25 Index",   "synthetic",
        pip=0.001, digits=4, contract=1, pv=0.01,
        min_lot=0.001, max_lot=500.0, step=0.001,
        spread_typ=0.5, spread_max=2.5,
        sl_pips=250, tp_pips=500, sl_atr=1.0, tp_rr=2.0,
        is_synthetic=True, confidence_min=0.58, atr_typical=0.5,
        ws_symbol="R_25", sessions=["ALL"],
        magic=142102, priority=3,
        description="V25 — laini, inafaa kwa intraday"),

    "Volatility 50 Index": _dsym("Volatility 50 Index",   "synthetic",
        pip=0.001, digits=4, contract=1, pv=0.01,
        min_lot=0.001, max_lot=500.0, step=0.001,
        spread_typ=0.8, spread_max=4.0,
        sl_pips=300, tp_pips=600, sl_atr=1.0, tp_rr=2.0,
        is_synthetic=True, confidence_min=0.60, atr_typical=0.8,
        ws_symbol="R_50", sessions=["ALL"],
        magic=142103, priority=3,
        description="V50 — kati, inafaa kwa kila mtu"),

    "Volatility 75 Index": _dsym("Volatility 75 Index",   "synthetic",
        pip=0.01, digits=3, contract=1, pv=0.1,
        min_lot=0.001, max_lot=200.0, step=0.001,
        spread_typ=1.5, spread_max=8.0,
        sl_pips=400, tp_pips=800, sl_atr=1.2, tp_rr=2.0,
        trailing=300, breakeven=200,
        is_synthetic=True, confidence_min=0.62, atr_typical=5.0,
        ws_symbol="R_75", sessions=["ALL"],
        magic=142104, priority=1,
        description="V75 — maarufu zaidi kwa Watanzania! Volatility 75%"),

    "Volatility 100 Index": _dsym("Volatility 100 Index", "synthetic",
        pip=0.01, digits=3, contract=1, pv=0.1,
        min_lot=0.001, max_lot=100.0, step=0.001,
        spread_typ=2.0, spread_max=10.0,
        sl_pips=500, tp_pips=1000, sl_atr=1.3, tp_rr=2.0,
        is_synthetic=True, confidence_min=0.63, atr_typical=10.0,
        ws_symbol="R_100", sessions=["ALL"],
        magic=142105, priority=2,
        description="V100 — kubwa, huhitaji uzoefu zaidi"),

    "Volatility 150 Index": _dsym("Volatility 150 Index", "synthetic",
        pip=0.01, digits=3, contract=1, pv=0.1,
        min_lot=0.001, max_lot=50.0, step=0.001,
        spread_typ=2.5, spread_max=15.0,
        sl_pips=600, tp_pips=1200, sl_atr=1.5, tp_rr=2.0,
        is_synthetic=True, confidence_min=0.65, atr_typical=20.0,
        ws_symbol="R_150", sessions=["ALL"],
        magic=142106, priority=3,
        description="V150 — kubwa sana"),

    "Volatility 250 Index": _dsym("Volatility 250 Index", "synthetic",
        pip=0.01, digits=3, contract=1, pv=0.1,
        min_lot=0.001, max_lot=30.0, step=0.001,
        spread_typ=3.0, spread_max=20.0,
        sl_pips=700, tp_pips=1400, sl_atr=1.5, tp_rr=2.0,
        is_synthetic=True, confidence_min=0.68, atr_typical=30.0,
        ws_symbol="R_250", sessions=["ALL"],
        magic=142107, priority=4,
        description="V250 — kubwa mno, kwa wataalam tu"),

    # ════════════════════════════════════════════════════════════════
    # 🎲 SYNTHETIC — VOLATILITY 1s (TICK-BASED)
    # ════════════════════════════════════════════════════════════════
    "Volatility 10 (1s) Index": _dsym("Volatility 10 (1s) Index", "synthetic",
        pip=0.001, digits=4, contract=1, pv=0.01,
        min_lot=0.001, max_lot=1000.0, step=0.001,
        spread_typ=0.2, spread_max=1.0,
        sl_pips=200, tp_pips=400, sl_atr=1.0, tp_rr=2.0,
        is_synthetic=True, confidence_min=0.58, atr_typical=0.3,
        ws_symbol="1HZ10V", sessions=["ALL"],
        magic=142110, priority=4,
        description="V10 1s — tick kila sekunde, scalping"),

    "Volatility 25 (1s) Index": _dsym("Volatility 25 (1s) Index", "synthetic",
        pip=0.001, digits=4, contract=1, pv=0.01,
        min_lot=0.001, max_lot=500.0, step=0.001,
        spread_typ=0.5, spread_max=2.5,
        sl_pips=300, tp_pips=600, sl_atr=1.0, tp_rr=2.0,
        is_synthetic=True, confidence_min=0.60, atr_typical=0.5,
        ws_symbol="1HZ25V", sessions=["ALL"],
        magic=142111, priority=4,
        description="V25 1s — tick kila sekunde"),

    "Volatility 50 (1s) Index": _dsym("Volatility 50 (1s) Index", "synthetic",
        pip=0.001, digits=4, contract=1, pv=0.01,
        min_lot=0.001, max_lot=500.0, step=0.001,
        spread_typ=0.8, spread_max=4.0,
        sl_pips=400, tp_pips=800, sl_atr=1.2, tp_rr=2.0,
        is_synthetic=True, confidence_min=0.60, atr_typical=0.8,
        ws_symbol="1HZ50V", sessions=["ALL"],
        magic=142112, priority=3,
        description="V50 1s — tick kila sekunde"),

    "Volatility 75 (1s) Index": _dsym("Volatility 75 (1s) Index", "synthetic",
        pip=0.01, digits=3, contract=1, pv=0.1,
        min_lot=0.001, max_lot=200.0, step=0.001,
        spread_typ=1.5, spread_max=8.0,
        sl_pips=500, tp_pips=1000, sl_atr=1.5, tp_rr=2.0,
        is_synthetic=True, confidence_min=0.63, atr_typical=5.0,
        ws_symbol="1HZ75V", sessions=["ALL"],
        magic=142113, priority=2,
        description="V75 1s — tick kila sekunde, scalping inawezekana"),

    "Volatility 100 (1s) Index": _dsym("Volatility 100 (1s) Index", "synthetic",
        pip=0.01, digits=3, contract=1, pv=0.1,
        min_lot=0.001, max_lot=100.0, step=0.001,
        spread_typ=2.0, spread_max=10.0,
        sl_pips=600, tp_pips=1200, sl_atr=1.5, tp_rr=2.0,
        is_synthetic=True, confidence_min=0.65, atr_typical=10.0,
        ws_symbol="1HZ100V", sessions=["ALL"],
        magic=142114, priority=3,
        description="V100 1s — tick kila sekunde"),

    # ════════════════════════════════════════════════════════════════
    # 🎲 SYNTHETIC — CRASH INDICES
    # Crash ina "crash" (kushuka ghafla) kila ticks X
    # Strategy: SELL direction bora zaidi
    # ════════════════════════════════════════════════════════════════
    "Crash 300 Index": _dsym("Crash 300 Index", "synthetic",
        pip=1.0, digits=2, contract=1, pv=0.1,
        min_lot=0.001, max_lot=20.0, step=0.001,
        spread_typ=0.5, spread_max=3.0,
        sl_pips=400, tp_pips=800, sl_atr=1.5, tp_rr=2.0,
        is_synthetic=True, confidence_min=0.68, atr_typical=50.0,
        ws_symbol="CRASH300N", sessions=["ALL"],
        magic=142201, priority=3,
        best_direction="SELL",
        description="Crash 300 — crash kila ticks 300, trend ya kushuka"),

    "Crash 500 Index": _dsym("Crash 500 Index", "synthetic",
        pip=1.0, digits=2, contract=1, pv=0.1,
        min_lot=0.001, max_lot=20.0, step=0.001,
        spread_typ=0.5, spread_max=3.0,
        sl_pips=500, tp_pips=1000, sl_atr=1.5, tp_rr=2.0,
        trailing=300, breakeven=250,
        is_synthetic=True, confidence_min=0.68, atr_typical=80.0,
        ws_symbol="CRASH500", sessions=["ALL"],
        magic=142202, priority=2,
        best_direction="SELL",
        description="Crash 500 — maarufu sana, crash kila ticks 500, SELL kawaida"),

    "Crash 1000 Index": _dsym("Crash 1000 Index","synthetic",
        pip=1.0, digits=2, contract=1, pv=0.1,
        min_lot=0.001, max_lot=20.0, step=0.001,
        spread_typ=0.5, spread_max=3.0,
        sl_pips=600, tp_pips=1200, sl_atr=1.5, tp_rr=2.0,
        is_synthetic=True, confidence_min=0.68, atr_typical=100.0,
        ws_symbol="CRASH1000", sessions=["ALL"],
        magic=142203, priority=3,
        best_direction="SELL",
        description="Crash 1000 — crash kila ticks 1000, polepole zaidi"),

    # ════════════════════════════════════════════════════════════════
    # 🎲 SYNTHETIC — BOOM INDICES
    # Boom ina "boom" (kupanda ghafla) kila ticks X
    # Strategy: BUY direction bora zaidi
    # ════════════════════════════════════════════════════════════════
    "Boom 300 Index": _dsym("Boom 300 Index",   "synthetic",
        pip=1.0, digits=2, contract=1, pv=0.1,
        min_lot=0.001, max_lot=20.0, step=0.001,
        spread_typ=0.5, spread_max=3.0,
        sl_pips=400, tp_pips=800, sl_atr=1.5, tp_rr=2.0,
        is_synthetic=True, confidence_min=0.68, atr_typical=50.0,
        ws_symbol="BOOM300N", sessions=["ALL"],
        magic=142301, priority=3,
        best_direction="BUY",
        description="Boom 300 — boom kila ticks 300, trend ya kupanda"),

    "Boom 500 Index": _dsym("Boom 500 Index",   "synthetic",
        pip=1.0, digits=2, contract=1, pv=0.1,
        min_lot=0.001, max_lot=20.0, step=0.001,
        spread_typ=0.5, spread_max=3.0,
        sl_pips=500, tp_pips=1000, sl_atr=1.5, tp_rr=2.0,
        trailing=300, breakeven=250,
        is_synthetic=True, confidence_min=0.68, atr_typical=80.0,
        ws_symbol="BOOM500", sessions=["ALL"],
        magic=142302, priority=2,
        best_direction="BUY",
        description="Boom 500 — maarufu sana, BUY kawaida"),

    "Boom 1000 Index": _dsym("Boom 1000 Index", "synthetic",
        pip=1.0, digits=2, contract=1, pv=0.1,
        min_lot=0.001, max_lot=20.0, step=0.001,
        spread_typ=0.5, spread_max=3.0,
        sl_pips=600, tp_pips=1200, sl_atr=1.5, tp_rr=2.0,
        is_synthetic=True, confidence_min=0.68, atr_typical=100.0,
        ws_symbol="BOOM1000", sessions=["ALL"],
        magic=142303, priority=3,
        best_direction="BUY",
        description="Boom 1000 — boom kila ticks 1000"),

    # ════════════════════════════════════════════════════════════════
    # 🎲 SYNTHETIC — STEP INDEX
    # ════════════════════════════════════════════════════════════════
    "Step Index": _dsym("Step Index",           "synthetic",
        pip=0.1, digits=2, contract=1, pv=0.1,
        min_lot=0.001, max_lot=200.0, step=0.001,
        spread_typ=0.1, spread_max=0.5,
        sl_pips=100, tp_pips=200, sl_atr=1.0, tp_rr=2.0,
        trailing=80, breakeven=50,
        is_synthetic=True, confidence_min=0.58, atr_typical=0.5,
        ws_symbol="STPIDX", sessions=["ALL"],
        magic=142401, priority=3,
        description="Step Index — harakati ndogo +/-0.1, scalping bora"),

    # ════════════════════════════════════════════════════════════════
    # 🎲 SYNTHETIC — RANGE BREAK INDICES
    # ════════════════════════════════════════════════════════════════
    "Range Break 100 Index": _dsym("Range Break 100 Index", "synthetic",
        pip=1.0, digits=2, contract=1, pv=0.1,
        min_lot=0.001, max_lot=50.0, step=0.001,
        spread_typ=1.0, spread_max=5.0,
        sl_pips=400, tp_pips=800, sl_atr=1.5, tp_rr=2.0,
        is_synthetic=True, confidence_min=0.65, atr_typical=30.0,
        ws_symbol="RBREAKEVEN100N", sessions=["ALL"],
        magic=142501, priority=4,
        description="Range Break 100 — breakout kila bars 100"),

    "Range Break 200 Index": _dsym("Range Break 200 Index", "synthetic",
        pip=1.0, digits=2, contract=1, pv=0.1,
        min_lot=0.001, max_lot=50.0, step=0.001,
        spread_typ=1.5, spread_max=8.0,
        sl_pips=500, tp_pips=1000, sl_atr=1.5, tp_rr=2.0,
        is_synthetic=True, confidence_min=0.65, atr_typical=50.0,
        ws_symbol="RBREAKEVEN200N", sessions=["ALL"],
        magic=142502, priority=4,
        description="Range Break 200 — breakout kila bars 200"),

    # ════════════════════════════════════════════════════════════════
    # 🎲 SYNTHETIC — JUMP INDICES
    # Jump ina "jump" (kuruka ghafla, BUY au SELL) kila wakati bila mpangilio
    # ════════════════════════════════════════════════════════════════
    "Jump 10 Index": _dsym("Jump 10 Index",     "synthetic",
        pip=1.0, digits=2, contract=1, pv=0.1,
        min_lot=0.001, max_lot=100.0, step=0.001,
        spread_typ=0.5, spread_max=3.0,
        sl_pips=300, tp_pips=600, sl_atr=1.5, tp_rr=2.0,
        is_synthetic=True, confidence_min=0.62, atr_typical=20.0,
        ws_symbol="JD10", sessions=["ALL"],
        magic=142601, priority=4,
        description="Jump 10 — kuruka kila sekunde 10 kwa wastani"),

    "Jump 25 Index": _dsym("Jump 25 Index",     "synthetic",
        pip=1.0, digits=2, contract=1, pv=0.1,
        min_lot=0.001, max_lot=100.0, step=0.001,
        spread_typ=0.5, spread_max=3.0,
        sl_pips=400, tp_pips=800, sl_atr=1.5, tp_rr=2.0,
        is_synthetic=True, confidence_min=0.63, atr_typical=30.0,
        ws_symbol="JD25", sessions=["ALL"],
        magic=142602, priority=4,
        description="Jump 25 — kuruka kila sekunde 25"),

    "Jump 50 Index": _dsym("Jump 50 Index",     "synthetic",
        pip=1.0, digits=2, contract=1, pv=0.1,
        min_lot=0.001, max_lot=100.0, step=0.001,
        spread_typ=0.5, spread_max=3.0,
        sl_pips=500, tp_pips=1000, sl_atr=1.5, tp_rr=2.0,
        is_synthetic=True, confidence_min=0.65, atr_typical=40.0,
        ws_symbol="JD50", sessions=["ALL"],
        magic=142603, priority=4,
        description="Jump 50 — kuruka kila sekunde 50"),

    "Jump 75 Index": _dsym("Jump 75 Index",     "synthetic",
        pip=1.0, digits=2, contract=1, pv=0.1,
        min_lot=0.001, max_lot=50.0, step=0.001,
        spread_typ=0.8, spread_max=4.0,
        sl_pips=600, tp_pips=1200, sl_atr=1.5, tp_rr=2.0,
        is_synthetic=True, confidence_min=0.65, atr_typical=60.0,
        ws_symbol="JD75", sessions=["ALL"],
        magic=142604, priority=4,
        description="Jump 75 — kuruka kila sekunde 75"),

    "Jump 100 Index": _dsym("Jump 100 Index",   "synthetic",
        pip=1.0, digits=2, contract=1, pv=0.1,
        min_lot=0.001, max_lot=50.0, step=0.001,
        spread_typ=1.0, spread_max=5.0,
        sl_pips=700, tp_pips=1400, sl_atr=2.0, tp_rr=2.0,
        is_synthetic=True, confidence_min=0.68, atr_typical=80.0,
        ws_symbol="JD100", sessions=["ALL"],
        magic=142605, priority=4,
        description="Jump 100 — kuruka kila sekunde 100"),

    # ════════════════════════════════════════════════════════════════
    # 🎲 SYNTHETIC — DEX INDICES
    # DEX ina mwelekeo maalum (UP au DOWN)
    # ════════════════════════════════════════════════════════════════
    "DEX 600 UP Index": _dsym("DEX 600 UP Index", "synthetic",
        pip=0.01, digits=3, contract=1, pv=0.1,
        min_lot=0.001, max_lot=100.0, step=0.001,
        spread_typ=0.5, spread_max=3.0,
        sl_pips=300, tp_pips=600, sl_atr=1.5, tp_rr=2.0,
        is_synthetic=True, confidence_min=0.65, atr_typical=5.0,
        ws_symbol="DEX600UP", sessions=["ALL"],
        magic=142701, priority=4,
        best_direction="BUY",
        description="DEX 600 UP — trend ya kupanda, BUY peke yake"),

    "DEX 600 DOWN Index": _dsym("DEX 600 DOWN Index", "synthetic",
        pip=0.01, digits=3, contract=1, pv=0.1,
        min_lot=0.001, max_lot=100.0, step=0.001,
        spread_typ=0.5, spread_max=3.0,
        sl_pips=300, tp_pips=600, sl_atr=1.5, tp_rr=2.0,
        is_synthetic=True, confidence_min=0.65, atr_typical=5.0,
        ws_symbol="DEX600DN", sessions=["ALL"],
        magic=142702, priority=4,
        best_direction="SELL",
        description="DEX 600 DOWN — trend ya kushuka, SELL peke yake"),

    "DEX 900 UP Index": _dsym("DEX 900 UP Index", "synthetic",
        pip=0.01, digits=3, contract=1, pv=0.1,
        min_lot=0.001, max_lot=50.0, step=0.001,
        spread_typ=0.5, spread_max=3.0,
        sl_pips=400, tp_pips=800, sl_atr=1.5, tp_rr=2.0,
        is_synthetic=True, confidence_min=0.65, atr_typical=8.0,
        ws_symbol="DEX900UP", sessions=["ALL"],
        magic=142703, priority=4,
        best_direction="BUY",
        description="DEX 900 UP — trend ya kupanda"),

    "DEX 900 DOWN Index": _dsym("DEX 900 DOWN Index", "synthetic",
        pip=0.01, digits=3, contract=1, pv=0.1,
        min_lot=0.001, max_lot=50.0, step=0.001,
        spread_typ=0.5, spread_max=3.0,
        sl_pips=400, tp_pips=800, sl_atr=1.5, tp_rr=2.0,
        is_synthetic=True, confidence_min=0.65, atr_typical=8.0,
        ws_symbol="DEX900DN", sessions=["ALL"],
        magic=142704, priority=4,
        best_direction="SELL",
        description="DEX 900 DOWN — trend ya kushuka"),
}


# ══════════════════════════════════════════════════════════════════════════════
# §13 ║ ALL_SYMBOLS — Muunganisho wa Symbols Zote + Lookup Functions
# ══════════════════════════════════════════════════════════════════════════════

ALL_SYMBOLS : Dict[str, Any] = {**EXNESS_SYMBOLS, **DERIV_SYMBOLS}

def get_symbol_info(symbol: str) -> Dict[str, Any]:
    """Pata taarifa za symbol yoyote (Exness au Deriv)."""
    return ALL_SYMBOLS.get(symbol, {})

def get_pip_size(symbol: str) -> float:
    return float(ALL_SYMBOLS.get(symbol, {}).get("pip_size", 0.0001))

def get_pip_value(symbol: str, lot: float = 1.0) -> float:
    v = float(ALL_SYMBOLS.get(symbol, {}).get("pip_value_per_lot", 10.0))
    return v * lot

def get_contract_size(symbol: str) -> float:
    return float(ALL_SYMBOLS.get(symbol, {}).get("contract_size", 100000.0))

def is_synthetic(symbol: str) -> bool:
    return bool(ALL_SYMBOLS.get(symbol, {}).get("is_synthetic", False))

def is_jpy_pair(symbol: str) -> bool:
    return bool(ALL_SYMBOLS.get(symbol, {}).get("is_jpy_pair", False))

def is_crypto(symbol: str) -> bool:
    return bool(ALL_SYMBOLS.get(symbol, {}).get("is_crypto", False))

def is_24h(symbol: str) -> bool:
    return bool(ALL_SYMBOLS.get(symbol, {}).get("is_24h", False))

def get_spread_max(symbol: str) -> float:
    return float(ALL_SYMBOLS.get(symbol, {}).get("spread_max_pips", 20.0))

def get_ws_symbol(symbol: str) -> str:
    return str(ALL_SYMBOLS.get(symbol, {}).get("ws_symbol", ""))

def get_confidence_min(symbol: str) -> float:
    return float(ALL_SYMBOLS.get(symbol, {}).get("confidence_min", 0.58))

def get_default_sl_pips(symbol: str) -> int:
    return int(ALL_SYMBOLS.get(symbol, {}).get("default_sl_pips", 100))

def get_magic_for_symbol(symbol: str) -> int:
    return int(ALL_SYMBOLS.get(symbol, {}).get("magic", 140001))

def price_to_pips(symbol: str, price_distance: float) -> float:
    ps = get_pip_size(symbol)
    return abs(price_distance) / ps if ps > 1e-10 else 0.0

def pips_to_price(symbol: str, pips: float) -> float:
    return abs(pips) * get_pip_size(symbol)

def get_symbols_by_category(category: str) -> List[str]:
    return [s for s, d in ALL_SYMBOLS.items() if d.get("category") == category]

def get_symbols_by_broker(broker: str) -> List[str]:
    return [s for s, d in ALL_SYMBOLS.items()
            if d.get("broker","").upper() == broker.upper()]

def get_synthetic_symbols() -> List[str]:
    return [s for s, d in ALL_SYMBOLS.items() if d.get("is_synthetic")]

def get_24h_symbols() -> List[str]:
    return [s for s, d in ALL_SYMBOLS.items() if d.get("is_24h")]

# ══════════════════════════════════════════════════════════════════════════════
# §14 ║ MAGIC NUMBER SYSTEM — Systematic kwa broker × symbol × mode
# ══════════════════════════════════════════════════════════════════════════════
#
#  Mpangilio:
#    130001-139999 → Exness MT5 (kawaida)
#    140001-149999 → Exness MT5 (symbols maalum)
#    141001-141999 → Deriv MT5 (standard pairs)
#    142001-142999 → Deriv MT5 (synthetic)
#    150001-159999 → MT4 Universal
# ══════════════════════════════════════════════════════════════════════════════

MAGIC_NUMBER_CONFIG : Dict[str, Any] = {
    "EXNESS_BASE"   : 140001,
    "DERIV_MT5_BASE": 141001,
    "DERIV_SYNTH"   : 142001,
    "MT4_BASE"      : 150001,
}

# Magic number ya jumla ya mfumo — inayotumika kama default
MAGIC_NUMBER : int = 987654

MAGIC_NUMBERS : Dict[str, Dict[str, int]] = {}
for _sym_name, _sym_data in ALL_SYMBOLS.items():
    _m = _sym_data.get("magic", 140001)
    MAGIC_NUMBERS[_sym_name] = {
        "SCALPING" : _m,
        "INTRADAY" : _m + 1,
        "SWING"    : _m + 2,
        "LONG"     : _m + 3,
    }

# ══════════════════════════════════════════════════════════════════════════════
# §15 ║ RISK MANAGEMENT — 15-Layer Institutional Protection
# ══════════════════════════════════════════════════════════════════════════════

RISK_CONFIG : Dict[str, Any] = {

    # ── LAYER 1: Risk kwa Trade Moja ──────────────────────────────────────────
    "RISK_PCT_PER_TRADE"             : 0.01,    # 1% ya balance
    "RISK_PCT_AGGRESSIVE"            : 0.02,    # 2% kwa signals ≥85%
    "RISK_PCT_CONSERVATIVE"          : 0.005,   # 0.5% kwa hali za tahadhari
    "RISK_PCT_SCALPING"              : 0.008,
    "RISK_PCT_SWING"                 : 0.015,
    "DEFAULT_RISK_PCT"               : 0.01,

    # ── LAYER 2: Daily Loss Limit ─────────────────────────────────────────────
    "MAX_DAILY_LOSS_PCT"             : 0.05,    # 5% → simama biashara leo
    "MAX_DAILY_LOSS_WARNING"         : 0.03,    # 3% → onyo
    "DAILY_LOSS_LOT_REDUCTION"       : 0.50,    # Punguza lot 50%
    "RESUME_NEXT_DAY"                : True,

    # ── LAYER 3: Weekly Drawdown ──────────────────────────────────────────────
    "MAX_WEEKLY_LOSS_PCT"            : 0.10,
    "MAX_WEEKLY_WARNING_PCT"         : 0.07,

    # ── LAYER 4: Total Drawdown ───────────────────────────────────────────────
    "MAX_TOTAL_DRAWDOWN_PCT"         : 0.20,    # Emergency stop
    "MAX_TOTAL_WARNING_PCT"          : 0.15,

    # ── LAYER 5: Position Limits ──────────────────────────────────────────────
    "MAX_TOTAL_POSITIONS"            : 21,
    "MAX_POSITIONS_PER_SYMBOL"       : 3,
    "MAX_POSITIONS_PER_DIRECTION"    : 5,
    "MAX_POSITIONS_SAME_CATEGORY"    : 5,
    "MAX_TOTAL_LOT"                  : 10.0,

    # ── LAYER 6: Lot Size Limits ──────────────────────────────────────────────
    "MAX_LOT_PER_ORDER"              : 5.0,
    "MIN_LOT_PER_ORDER"              : 0.001,
    "MAX_SINGLE_TRADE_RISK_USD"      : 500.0,
    "MAX_LOT_SCALING_FACTOR"         : 2.0,

    # ── LAYER 7: Consecutive Loss Guard ───────────────────────────────────────
    "MAX_CONSECUTIVE_LOSSES"         : 4,
    "COOLDOWN_AFTER_MAX_LOSS_MIN"    : 120,
    "LOT_REDUCTION_AFTER_LOSS"       : 0.50,

    # ── LAYER 8: Correlation Guard ────────────────────────────────────────────
    "MAX_CORRELATION_EXPOSURE"       : 0.70,
    "CORRELATION_THRESHOLD"          : 0.80,

    # ── LAYER 9: Spread Filter ────────────────────────────────────────────────
    "MAX_SPREAD_MULT_TYPICAL"        : 3.0,
    "SPREAD_SPIKE_MULT"              : 5.0,

    # ── LAYER 10: News Filter ─────────────────────────────────────────────────
    "BLOCK_BEFORE_HIGH_NEWS_MIN"     : 30,
    "BLOCK_AFTER_HIGH_NEWS_MIN"      : 15,
    "BLOCK_MEDIUM_NEWS_MIN"          : 10,

    # ── LAYER 11: Session Filter ──────────────────────────────────────────────
    "BLOCK_OFF_PEAK_TRADING"         : True,
    "BLOCK_WEEKEND_TRADING"          : True,
    "SYNTHETIC_ALLOW_WEEKEND"        : True,

    # ── LAYER 12: Margin Protection ───────────────────────────────────────────
    "MIN_FREE_MARGIN_PCT"            : 0.30,
    "MARGIN_LEVEL_WARNING"           : 200.0,
    "MARGIN_LEVEL_STOP"              : 100.0,

    # ── LAYER 13: Time-in-Trade Limits ────────────────────────────────────────
    "MAX_HOLD_HOURS_SCALPING"        : 4.0,
    "MAX_HOLD_HOURS_INTRADAY"        : 24.0,
    "MAX_HOLD_HOURS_SWING"           : 168.0,
    "MAX_HOLD_HOURS_LONG"            : 720.0,

    # ── LAYER 14: Slippage Filter ─────────────────────────────────────────────
    "MAX_SLIPPAGE_PIPS"              : 5.0,
    "MAX_SLIPPAGE_POINTS"            : 30,
    "RETRY_ON_REQUOTE"               : True,

    # ── LAYER 15: Emergency Stop ──────────────────────────────────────────────
    "EMERGENCY_STOP_ENABLED"         : True,
    "EMERGENCY_STOP_ON_CRITICAL"     : True,
    "EMERGENCY_CLOSE_ALL_ON_STOP"    : True,
    "EMERGENCY_TELEGRAM_ALERT"       : True,
}

# ══════════════════════════════════════════════════════════════════════════════
# §16 ║ LOT SIZING ENGINE v5 — Adaptive + Kelly + ATR + Confluence
# ══════════════════════════════════════════════════════════════════════════════

LOT_SIZING_CONFIG : Dict[str, Any] = {

    "METHOD"                     : "ADAPTIVE",   # FIXED|RISK_PCT|KELLY|ATR|ADAPTIVE

    "FIXED_LOT"                  : 0.01,
    "RISK_PCT"                   : 0.01,
    "RISK_PCT_MAX"               : 0.03,

    "KELLY_FRACTION"             : 0.25,
    "KELLY_LOOKBACK_TRADES"      : 50,
    "KELLY_MIN_TRADES"           : 20,

    "ATR_RISK_MULT"              : 1.5,
    "ATR_PERIOD"                 : 14,

    "ADAPTIVE_BASE_RISK"         : 0.01,
    "ADAPTIVE_SCALE_TABLE"       : {
        (0,  50): 0.50,
        (50, 60): 0.75,
        (60, 70): 1.00,
        (70, 80): 1.25,
        (80, 90): 1.50,
        (90,101): 1.75,
    },

    "CONFIDENCE_LOT_SCALE"       : True,
    "CONFIDENCE_TABLE"           : {
        (0.55, 0.60): 0.75,
        (0.60, 0.70): 1.00,
        (0.70, 0.80): 1.25,
        (0.80, 0.90): 1.50,
        (0.90, 1.01): 1.75,
    },

    "SESSION_LOT_SCALE"          : True,
    "SESSION_TABLE"              : {
        "NY_LONDON_OVL" : 1.20,
        "LONDON"        : 1.10,
        "NEW_YORK"      : 1.05,
        "TOKYO"         : 0.90,
        "ASIA"          : 0.80,
        "SYDNEY"        : 0.80,
        "OFF_PEAK"      : 0.50,
        "WEEKEND"       : 0.00,
    },

    "KILL_ZONE_LOT_BONUS"        : 0.10,

    "DRAWDOWN_LOT_SCALE"         : True,
    "DRAWDOWN_SCALE_TABLE"       : {
        (0.00, 0.05): 1.00,
        (0.05, 0.10): 0.80,
        (0.10, 0.15): 0.60,
        (0.15, 0.20): 0.40,
        (0.20, 1.00): 0.00,
    },

    # Balance Tiers — lot ya msingi kulingana na balance
    "BALANCE_TIERS"              : [
        (10,    0.001),
        (50,    0.005),
        (100,   0.01),
        (200,   0.02),
        (500,   0.03),
        (1000,  0.05),
        (2000,  0.08),
        (5000,  0.10),
        (10000, 0.20),
        (20000, 0.40),
        (50000, 0.80),
        (100000,1.50),
    ],

    "AI_DYNAMIC_LOT_ENABLED"     : True,
    "AI_MIN_TRADES_FOR_LEARNING" : 30,
    "AI_LOT_ADJUST_STEP"         : 0.005,
    "AI_MAX_LOT_ADJUSTMENT"      : 0.50,
}

# ══════════════════════════════════════════════════════════════════════════════
# §17 ║ POSITION MANAGEMENT — Trailing, Breakeven, Partial Close
# ══════════════════════════════════════════════════════════════════════════════

POSITION_CONFIG : Dict[str, Any] = {

    # ── Breakeven ─────────────────────────────────────────────────────────────
    "BREAKEVEN_ENABLED"              : True,
    "BREAKEVEN_TRIGGER_RR"           : 1.0,     # Sogeza SL → BE baada ya 1R profit
    "BREAKEVEN_BUFFER_PIPS"          : 3,        # Buffer ya pips 3 juu ya entry

    # ── Partial Close ─────────────────────────────────────────────────────────
    "PARTIAL_CLOSE_ENABLED"          : True,
    "PARTIAL_AT_TP1"                 : True,     # Funga 30% kwa TP1
    "PARTIAL_AT_TP2"                 : True,     # Funga 40% kwa TP2
    "PARTIAL_PCT_TP1"                : 0.30,     # 30% ya lot
    "PARTIAL_PCT_TP2"                : 0.40,     # 40% ya lot (nabaki 30% runner)
    "MOVE_BE_AFTER_TP1"              : True,
    "TRAIL_AFTER_TP2"                : True,

    # ── Trailing Stop ─────────────────────────────────────────────────────────
    "TRAILING_ENABLED"               : True,
    "TRAILING_ATR_MULT"              : 0.60,     # Trail kwa 0.6 × ATR
    "TRAILING_ACTIVATE_RR"           : 1.0,      # Washa baada ya 1R profit
    "TRAILING_STEP_PIPS"             : 5,        # Sogeza kila pips 5 angalau

    # ── TP Levels (3 targets) ─────────────────────────────────────────────────
    "TP_LEVELS"                      : 3,
    "TP1_RR"                         : 1.5,
    "TP2_RR"                         : 2.5,
    "TP3_RR"                         : 4.0,

    # ── Time-based Exit ───────────────────────────────────────────────────────
    "TIME_EXIT_ENABLED"              : True,
    "TIME_EXIT_HOURS"                : {
        "SCALPING"  : 4.0,
        "INTRADAY"  : 24.0,
        "SWING"     : 168.0,
        "LONG"      : 720.0,
    },

    "CLOSE_SCALP_ON_SESSION_END"     : True,
    "CLOSE_INTRADAY_AT_UTC"          : 21,
    "CLOSE_BEFORE_WEEKEND_H"         : 1,
}

# ══════════════════════════════════════════════════════════════════════════════
# §18 ║ SIGNAL ENGINE — ICT/SMC + Confluence Config
# ══════════════════════════════════════════════════════════════════════════════

SIGNAL_CONFIG : Dict[str, Any] = {

    "MIN_CONFIDENCE"                 : 0.58,
    "MIN_SCORE"                      : 55.0,
    "MIN_RR_RATIO"                   : 1.5,
    "MIN_CONFLUENCE_FACTORS"         : 3,

    "WEIGHTS"                        : {
        "HTF_BIAS"                   : 25,
        "MSS_OR_BOS"                 : 20,
        "ORDER_BLOCK"                : 15,
        "FVG_OR_BPR"                 : 10,
        "KILL_ZONE"                  : 10,
        "VWAP_POSITION"              : 5,
        "OTE_ZONE"                   : 5,
        "LIQUIDITY_SWEEP"            : 5,
        "VOLUME_CONFIRM"             : 3,
        "SESSION_QUALITY"            : 2,
    },

    "HTF_TIMEFRAMES"                 : ["H4", "D1"],
    "LTF_TIMEFRAMES"                 : ["M5", "M15"],
    "ENTRY_TIMEFRAMES"               : ["M5", "M15"],
    "STRUCTURE_TIMEFRAMES"           : ["H1", "H4"],
    "TREND_TIMEFRAME"                : "D1",
    "MIN_BARS_REQUIRED"              : 80,

    "ENABLED_SIGNAL_TYPES"           : [
        "MSS", "BOS", "CHoCH",
        "OB_BULLISH", "OB_BEARISH",
        "FVG_BULLISH", "FVG_BEARISH",
        "BPR",
        "LIQUIDITY_SWEEP_HIGH",
        "LIQUIDITY_SWEEP_LOW",
        "OTE",
        "AMD_ACCUMULATION",
        "AMD_MANIPULATION",
        "AMD_DISTRIBUTION",
        "VWAP_BOUNCE",
        "EMA_CROSSOVER",
        "DMR_DISPLACEMENT",
        "SILVER_BULLET",
        "INDUCEMENT",
        "EQUAL_HIGHS",
        "EQUAL_LOWS",
        "INVERSE_FVG",
        "PROPULSION_BLOCK",
        "REJECTION_BLOCK",
        "WYCKOFF_SPRING",
        "WYCKOFF_UPTHRUST",
        "BSL_SWEEP",
        "SSL_SWEEP",
    ],

    "ICT_CONFIG"                     : {
        "SWING_LEFT"                 : 5,
        "SWING_RIGHT"                : 5,
        "OB_MIN_SIZE_PIPS"           : 3.0,
        "OB_BODY_MULT"               : 1.6,
        "FVG_MIN_GAP_ATR_MULT"       : 0.1,
        "FVG_MAX_VISITS"             : 3,
        "BPR_MIN_OVERLAP_PIPS"       : 2.0,
        "LIQUIDITY_EQ_THRESHOLD"     : 3.0,
        "OTE_ZONE_START"             : 0.618,
        "OTE_ZONE_END"               : 0.786,
        "PREMIUM_ZONE_PCT"           : 0.618,
        "DISCOUNT_ZONE_PCT"          : 0.382,
        "DMR_LOOKBACK"               : 5,
        "MSS_LOOKBACK"               : 10,
        "BOS_LOOKBACK"               : 50,
        "INDUCEMENT_PIPS"            : 5.0,
        "STOP_RUN_VOLUME_MULT"       : 1.5,
        "ICEBERG_VOLUME_SPIKE"       : 2.0,
        "ABSORPTION_VOLUME_MULT"     : 1.5,
        "DISPLACEMENT_CANDLES"       : 3,
        "BSL_SSL_LOOKBACK"           : 20,
        "EQUAL_HL_THRESHOLD"         : 3.0,
    },

    "MODE_SETTINGS"                  : {
        "SCALPING"  : {"min_score": 70, "min_conf": 0.70, "max_spread_mult": 2.0, "min_rr": 1.5},
        "INTRADAY"  : {"min_score": 60, "min_conf": 0.60, "max_spread_mult": 3.0, "min_rr": 1.5},
        "SWING"     : {"min_score": 55, "min_conf": 0.55, "max_spread_mult": 4.0, "min_rr": 2.0},
        "LONG"      : {"min_score": 50, "min_conf": 0.50, "max_spread_mult": 5.0, "min_rr": 2.5},
    },

    "HTF_ALIGNMENT_MIN"              : 0.45,
    "HTF_STRONG_ALIGNMENT"           : 0.70,
    "REVERSAL_RCM_THRESHOLD"         : 65.0,
    "REVERSAL_SL_MULT"               : 1.2,
    "VOLUME_PROFILE_BINS"            : 80,
    "IMBALANCE_GRID_BINS"            : 50,
    "SWEEP_WICK_THRESHOLD"           : 0.5,
    "DEFAULT_LOOKBACK"               : 80,
}

# ══════════════════════════════════════════════════════════════════════════════
# §19 ║ SESSION INTELLIGENCE — Kill Zones, AMD, Silver Bullet
# ══════════════════════════════════════════════════════════════════════════════

SESSION_CONFIG : Dict[str, Any] = {

    "SESSIONS"                       : {
        "SYDNEY"         : {"open": 21, "close": 6,  "priority": 1, "lot_mult": 0.80},
        "TOKYO"          : {"open": 0,  "close": 9,  "priority": 2, "lot_mult": 0.90},
        "ASIA"           : {"open": 0,  "close": 9,  "priority": 2, "lot_mult": 0.80},
        "PRE_LONDON"     : {"open": 10, "close": 13, "priority": 3, "lot_mult": 0.90},
        "LONDON"         : {"open": 7,  "close": 16, "priority": 4, "lot_mult": 1.10},
        "NY_LONDON_OVL"  : {"open": 12, "close": 16, "priority": 5, "lot_mult": 1.20},
        "NEW_YORK"       : {"open": 12, "close": 21, "priority": 4, "lot_mult": 1.05},
        "OFF_PEAK"       : {"open": 21, "close": 0,  "priority": 0, "lot_mult": 0.50},
        "WEEKEND"        : {"open": 0,  "close": 0,  "priority": 0, "lot_mult": 0.00},
    },

    "KILL_ZONES"                     : {
        "LONDON_OPEN"    : {"start": (7, 0),  "end": (9,  0),  "priority": 5},
        "NY_OPEN"        : {"start": (13, 0), "end": (14, 30), "priority": 5},
        "LONDON_CLOSE"   : {"start": (14,30), "end": (16, 0),  "priority": 4},
        "TOKYO_OPEN"     : {"start": (0, 0),  "end": (2,  0),  "priority": 3},
        "SYDNEY_OPEN"    : {"start": (21, 0), "end": (22, 0),  "priority": 2},
    },

    "AMD_CYCLE"                      : {
        "ENABLED"                    : True,
        "ACCUMULATION_HOURS_UTC"     : [(0, 6), (12, 14)],
        "MANIPULATION_HOURS_UTC"     : [(6, 8), (12, 13)],
        "DISTRIBUTION_HOURS_UTC"     : [(8, 12),(14, 17)],
        "AMD_LOOKBACK_BARS"          : 20,
    },

    "SILVER_BULLET"                  : {
        "ENABLED"                    : True,
        "WINDOWS_UTC"                : [(3,0,4,0), (10,0,11,0), (14,30,15,30)],
        "REQUIRE_FVG"                : True,
        "REQUIRE_MSS"                : True,
        "MIN_CONFIDENCE"             : 0.70,
        "LOT_MULT"                   : 1.15,
    },

    "VWAP_SESSION_START_UTC"         : 7,

    "BLOCK_WEEKEND_FOREX"            : True,
    "ALLOW_WEEKEND_SYNTHETIC"        : True,
    "WEEKEND_DAYS"                   : [5, 6],

    "SESSION_LOT_MULT"               : {
        "NY_LONDON_OVL" : 1.20,
        "LONDON"        : 1.10,
        "NEW_YORK"      : 1.05,
        "TOKYO"         : 0.90,
        "ASIA"          : 0.80,
        "SYDNEY"        : 0.80,
        "OFF_PEAK"      : 0.50,
        "WEEKEND"       : 0.00,
    },
}

# ══════════════════════════════════════════════════════════════════════════════
# §20 ║ TIMEFRAME CONFIG — Bars na Analysis Depths
# ══════════════════════════════════════════════════════════════════════════════

TIMEFRAME_CONFIG : Dict[str, Any] = {
    "M1"  : {"bars": 1000, "htf": "M15", "cache_ttl": 10,    "role": "scalp_entry"},
    "M5"  : {"bars": 800,  "htf": "H1",  "cache_ttl": 20,    "role": "intraday_entry"},
    "M15" : {"bars": 600,  "htf": "H1",  "cache_ttl": 45,    "role": "intraday_confirm"},
    "M30" : {"bars": 500,  "htf": "H4",  "cache_ttl": 90,    "role": "swing_entry"},
    "H1"  : {"bars": 400,  "htf": "H4",  "cache_ttl": 300,   "role": "swing_confirm"},
    "H4"  : {"bars": 300,  "htf": "D1",  "cache_ttl": 900,   "role": "htf_trend"},
    "H12" : {"bars": 200,  "htf": "D1",  "cache_ttl": 1800,  "role": "htf_bias"},
    "D1"  : {"bars": 150,  "htf": "W1",  "cache_ttl": 3600,  "role": "macro_trend"},
    "W1"  : {"bars": 100,  "htf": "MN1", "cache_ttl": 86400, "role": "macro_structure"},
    "MN1" : {"bars": 60,   "htf": None,  "cache_ttl": 259200,"role": "macro_bias"},
}

DEFAULT_ENTRY_TF   : str = "H1"
DEFAULT_HTF_TF     : str = "H4"
DEFAULT_EXTRA_HTF  : str = "D1"

# ══════════════════════════════════════════════════════════════════════════════
# §21 ║ INDICATOR PARAMETERS — Viashiria vya Uchambuzi
# ══════════════════════════════════════════════════════════════════════════════

INDICATOR_CONFIG : Dict[str, Any] = {
    "ATR"       : {"period": 14, "method": "WILDER_RMA"},
    "RSI"       : {"period_fast": 14, "period_slow": 21,
                   "overbought": 70,  "oversold": 30,
                   "strong_ob": 80,   "strong_os": 20},
    "MACD"      : {"fast": 12, "slow": 26, "signal": 9},
    "EMA"       : {"periods": [8, 13, 20, 50, 100, 200]},
    "SMA"       : {"periods": [20, 50, 100, 200]},
    "BB"        : {"period": 20, "std": 2.0, "squeeze_mult": 0.70},
    "ADX"       : {"period": 14, "strong_trend": 40, "trending": 25, "ranging": 20},
    "STOCH"     : {"k": 14, "d": 3, "slow": 3,
                   "overbought": 80, "oversold": 20},
    "VWAP"      : {"session_start_h": 7, "bands_std": [1.0, 2.0, 3.0]},
    "CCI"       : {"period": 20},
    "WILLR"     : {"period": 14},
    "VOL_DELTA" : {"lookback": 20},
    "ICHIMOKU"  : {"tenkan": 9, "kijun": 26, "senkou_b": 52},
    "PIVOT"     : {"method": "STANDARD"},   # STANDARD | CAMARILLA | WOODIE
}

# ══════════════════════════════════════════════════════════════════════════════
# §22 ║ VOLATILITY PROFILES — 8 Regimes
# ══════════════════════════════════════════════════════════════════════════════

VOLATILITY_CONFIG : Dict[str, Any] = {
    "DETECTION_METHOD"               : "ATR_PERCENTILE",
    "ATR_PERCENTILE_LOOKBACK"        : 100,
    "REGIMES"                        : {
        "NONE"       : {"pct_max": 0.05, "lot_mult": 0.00, "sl_mult": 1.0, "color": "black"},
        "VERY_LOW"   : {"pct_max": 0.15, "lot_mult": 1.30, "sl_mult": 0.8, "color": "blue"},
        "LOW"        : {"pct_max": 0.35, "lot_mult": 1.15, "sl_mult": 0.9, "color": "cyan"},
        "NORMAL"     : {"pct_max": 0.65, "lot_mult": 1.00, "sl_mult": 1.0, "color": "green"},
        "ELEVATED"   : {"pct_max": 0.80, "lot_mult": 0.85, "sl_mult": 1.2, "color": "yellow"},
        "HIGH"       : {"pct_max": 0.92, "lot_mult": 0.70, "sl_mult": 1.4, "color": "orange"},
        "VERY_HIGH"  : {"pct_max": 0.98, "lot_mult": 0.50, "sl_mult": 1.6, "color": "red"},
        "EXTREME"    : {"pct_max": 1.00, "lot_mult": 0.00, "sl_mult": 2.0, "color": "dark_red"},
    },
    "SYNTHETIC_REGIMES_OFFSET"       : 0.10,
    "NEWS_SPIKE_MULTIPLIER"          : 2.0,
    "UPDATE_INTERVAL_SEC"            : 60,
}

# ══════════════════════════════════════════════════════════════════════════════
# §23 ║ CORRELATION MATRIX CONFIG
# ══════════════════════════════════════════════════════════════════════════════

CORRELATION_GROUPS : Dict[str, List[str]] = {
    "USD_POSITIVE"       : ["USDJPYm","USDCADm","USDCHFm","USDJPY","USDCAD","USDCHF"],
    "USD_NEGATIVE"       : ["EURUSDm","GBPUSDm","AUDUSDm","NZDUSDm",
                            "EURUSD","GBPUSD","AUDUSD","NZDUSD",
                            "XAUUSDm","XAUUSD"],
    "EUR_POSITIVE"       : ["EURUSDm","EURJPYm","EURAUDm","EURCADm","EURGBPm",
                            "EURUSD","EURJPY","EURAUD","EURCAD","EURGBP"],
    "GBP_POSITIVE"       : ["GBPUSDm","GBPJPYm","GBPAUDm","GBPCADm",
                            "GBPUSD","GBPJPY","GBPAUD"],
    "SAFE_HAVEN"         : ["XAUUSDm","USDJPYm","USDCHFm","XAUUSD","USDJPY","USDCHF"],
    "RISK_ON"            : ["AUDUSDm","NZDUSDm","EURUSDm","AUDUSD","NZDUSD"],
    "INDICES_US"         : ["USTECHm","US30m","SP500m","USTECH","US30","SPX500"],
    "INDICES_EU"         : ["GER40m","UK100m","FRA40m","GER40","UK100"],
    "CRASH_BOOM"         : ["Crash 300 Index","Crash 500 Index","Crash 1000 Index",
                            "Boom 300 Index","Boom 500 Index","Boom 1000 Index"],
    "VOLATILITY_HIGH"    : ["Volatility 75 Index","Volatility 100 Index",
                            "Volatility 150 Index","Volatility 250 Index"],
    "VOLATILITY_LOW"     : ["Volatility 10 Index","Volatility 25 Index",
                            "Volatility 50 Index","Step Index"],
}

KNOWN_CORRELATIONS : List[Tuple[str, str, float]] = [
    ("EURUSDm",  "GBPUSDm",  0.88),
    ("EURUSDm",  "AUDUSDm",  0.75),
    ("EURUSDm",  "USDJPYm", -0.80),
    ("EURUSDm",  "USDCHFm", -0.85),
    ("GBPUSDm",  "AUDUSDm",  0.70),
    ("GBPUSDm",  "EURJPYm",  0.72),
    ("AUDUSDm",  "NZDUSDm",  0.92),
    ("XAUUSDm",  "USDJPYm", -0.75),
    ("XAUUSDm",  "USDCHFm", -0.70),
    ("USTECHm",  "US30m",    0.90),
    ("USTECHm",  "SP500m",   0.95),
    ("US30m",    "SP500m",   0.92),
    ("BTCUSDm",  "ETHUSDm",  0.88),
    ("BTCUSDm",  "USTECHm",  0.70),
    ("Crash 500 Index", "Boom 500 Index", -0.65),
    ("Volatility 75 Index","Volatility 100 Index", 0.80),
    ("EURUSD",   "GBPUSD",   0.86),
    ("XAUUSD",   "XAUUSDm",  0.98),
]

# ══════════════════════════════════════════════════════════════════════════════
# §24 ║ SLIPPAGE MODEL
# ══════════════════════════════════════════════════════════════════════════════

SLIPPAGE_MODEL : Dict[str, Any] = {
    "DEFAULT_PIPS"                   : 0.5,
    "NEWS_PIPS"                      : 5.0,
    "OFF_PEAK_PIPS"                  : 2.0,
    "MAX_ALLOWED_PIPS"               : 5.0,
    "RETRY_ON_EXCESSIVE"             : True,
    "COMMISSION_PIPS"                : 1.0,
    "COMMISSION_MODEL"               : "PER_LOT",
    "SYMBOL_OVERRIDES"               : {
        "XAUUSDm"                    : 0.5,
        "BTCUSDm"                    : 10.0,
        "Volatility 75 Index"        : 0.0,
        "Crash 500 Index"            : 0.0,
        "Boom 500 Index"             : 0.0,
    },
}

# ══════════════════════════════════════════════════════════════════════════════
# §25 ║ SPIKE DETECTION — Zuia amri wakati wa price spikes
# ══════════════════════════════════════════════════════════════════════════════

SPIKE_CONFIG : Dict[str, Any] = {
    "ENABLED"                        : True,
    "SPIKE_ATR_MULT"                 : 3.0,
    "SPIKE_LOOKBACK"                 : 10,
    "COOLDOWN_BARS"                  : 3,
    "SKIP_SYNTHETIC"                 : True,
    "LOG_SPIKES"                     : True,
}

# ══════════════════════════════════════════════════════════════════════════════
# §26 ║ FIBONACCI NA OTE CONFIG
# ══════════════════════════════════════════════════════════════════════════════

FIBONACCI_CONFIG : Dict[str, Any] = {
    "LEVELS"                         : [0.0, 0.236, 0.382, 0.500, 0.618, 0.705, 0.786, 1.0],
    "OTE_ZONE_START"                 : 0.618,
    "OTE_ZONE_END"                   : 0.786,
    "PREMIUM_ZONE"                   : 0.618,
    "DISCOUNT_ZONE"                  : 0.382,
    "EQUILIBRIUM"                    : 0.500,
    "EXTENSION_LEVELS"               : [1.272, 1.618, 2.0, 2.618],
    "MIN_SWING_SIZE_PIPS"            : 20,
    "LOOKBACK_BARS"                  : 100,
}

# ══════════════════════════════════════════════════════════════════════════════
# §27 ║ TRADING MODES — Scalping, Intraday, Swing, Long
# ══════════════════════════════════════════════════════════════════════════════

TRADING_MODES : Dict[str, Any] = {
    "SCALPING"  : {
        "entry_tf": "M1",  "structure_tf": "M5",  "htf_tf": "M15",
        "min_score": 70, "min_conf": 0.70,
        "sl_atr_mult": 0.8, "tp_rr": [1.5, 2.0],
        "max_hold_hours": 4,  "lot_mult": 1.10,
        "sessions": ["LONDON","NEW_YORK","NY_LONDON_OVL"],
        "description": "Scalping — intraday haraka, risk ndogo",
    },
    "INTRADAY"  : {
        "entry_tf": "M15", "structure_tf": "H1",  "htf_tf": "H4",
        "min_score": 60, "min_conf": 0.60,
        "sl_atr_mult": 1.2, "tp_rr": [1.5, 2.0, 3.0],
        "max_hold_hours": 24, "lot_mult": 1.00,
        "sessions": ["LONDON","NEW_YORK","NY_LONDON_OVL","TOKYO"],
        "description": "Intraday — biashara za siku moja, kawaida",
    },
    "SWING"     : {
        "entry_tf": "H1",  "structure_tf": "H4",  "htf_tf": "D1",
        "min_score": 55, "min_conf": 0.55,
        "sl_atr_mult": 1.8, "tp_rr": [2.0, 3.0, 4.0],
        "max_hold_hours": 168, "lot_mult": 0.90,
        "sessions": ["ALL"],
        "description": "Swing — biashara za siku 2-7",
    },
    "LONG"      : {
        "entry_tf": "H4",  "structure_tf": "D1",  "htf_tf": "W1",
        "min_score": 50, "min_conf": 0.50,
        "sl_atr_mult": 2.5, "tp_rr": [2.5, 4.0, 6.0],
        "max_hold_hours": 720, "lot_mult": 0.70,
        "sessions": ["ALL"],
        "description": "Long term — wiki moja au zaidi",
    },
}

DEFAULT_TRADING_MODE : str = "INTRADAY"

# ══════════════════════════════════════════════════════════════════════════════
# §28 ║ PERFORMANCE TRACKING — Institutional Grade Metrics
# ══════════════════════════════════════════════════════════════════════════════

PERFORMANCE_CONFIG : Dict[str, Any] = {
    "TRACK_ENABLED"                  : True,
    "METRICS"                        : [
        "win_rate", "profit_factor", "sharpe_ratio", "calmar_ratio",
        "sortino_ratio", "max_drawdown", "avg_win", "avg_loss",
        "expectancy", "recovery_factor", "ulcer_index",
    ],
    "REPORT_PERIODS"                 : ["daily", "weekly", "monthly"],
    "MIN_TRADES_FOR_METRICS"         : 20,
    "ROLLING_WINDOW_TRADES"          : 50,
    "TARGET_WIN_RATE"                : 0.55,
    "TARGET_PROFIT_FACTOR"           : 1.5,
    "TARGET_SHARPE"                  : 1.0,
    "DAILY_REPORT_HOUR_UTC"          : 21,
}

# ══════════════════════════════════════════════════════════════════════════════
# §29 ║ ADAPTIVE LEARNING CONFIG
# ══════════════════════════════════════════════════════════════════════════════

ADAPTIVE_CONFIG : Dict[str, Any] = {
    "ENABLED"                        : True,
    "CALIBRATE_EVERY_TRADES"         : 50,
    "MIN_TRADES_FOR_CALIBRATION"     : 30,
    "LEARNING_RATE"                  : 0.01,
    "DECAY_FACTOR"                   : 0.93,
    "MAX_BOOST"                      : 0.40,
    "MAX_MALUS"                      : -0.35,
    "DIMENSIONS"                     : [
        "symbol", "session", "signal_type", "timeframe",
        "hour", "confidence_bucket", "direction",
        "volatility_regime", "htf_bias", "day_of_week",
    ],
    "DANGER_DETECTOR_ENABLED"        : True,
    "DANGER_CONSECUTIVE_LOSSES"      : 4,
    "DANGER_OVERTRADING_HOURLY"      : 6,
    "PATTERN_FINGERPRINT_ENABLED"    : True,
    "PATTERN_MIN_MATCHES"            : 5,
    "CONFIDENCE_CALIBRATION"         : True,
    "SLTP_OPTIMIZATION"              : True,
}

# ══════════════════════════════════════════════════════════════════════════════
# §30 ║ BACKTEST CONFIG
# ══════════════════════════════════════════════════════════════════════════════

BACKTEST_CONFIG : Dict[str, Any] = {
    "ENABLED"                        : False,
    "INITIAL_CAPITAL"                : 10000.0,
    "COMMISSION_PIPS"                : 1.5,
    "SLIPPAGE_PIPS"                  : 0.5,
    "START_DATE"                     : "2024-01-01",
    "END_DATE"                       : "2025-12-31",
    "SYMBOLS"                        : ["XAUUSDm", "EURUSDm"],
    "TIMEFRAME"                      : "H1",
    "MIN_BARS"                       : 200,
    "VECTORIZED"                     : True,
    "OUTPUT_FILE"                    : BACKTEST_FILE,
}

# ══════════════════════════════════════════════════════════════════════════════
# §31 ║ LOGGING CONFIG
# ══════════════════════════════════════════════════════════════════════════════

LOGGING_CONFIG : Dict[str, Any] = {
    "LEVEL"                          : "DEBUG" if DEBUG_MODE else "INFO",
    "LOG_TO_FILE"                    : True,
    "LOG_TO_CONSOLE"                 : True,
    "MAX_BYTES"                      : 10 * 1024 * 1024,   # 10 MB
    "BACKUP_COUNT"                   : 5,
    "FORMAT"                         : "[%(asctime)s] %(levelname)-8s %(name)s: %(message)s",
    "DATE_FORMAT"                    : "%Y-%m-%d %H:%M:%S",
    "LOG_SIGNALS"                    : True,
    "LOG_TRADES"                     : True,
    "LOG_INDICATORS"                 : DEBUG_MODE,
    "LOG_BRIDGE"                     : True,
    "LOG_NEWS"                       : True,
}

# ══════════════════════════════════════════════════════════════════════════════
# §32 ║ DASHBOARD CONFIG — Terminal Monitoring ya Wakati Halisi
# ══════════════════════════════════════════════════════════════════════════════

DASHBOARD_CONFIG : Dict[str, Any] = {
    "ENABLED"                        : True,
    "UPDATE_INTERVAL_SEC"            : 5,
    "SHOW_OPEN_POSITIONS"            : True,
    "SHOW_DAILY_PNL"                 : True,
    "SHOW_WIN_RATE"                  : True,
    "SHOW_ACTIVE_SIGNALS"            : True,
    "SHOW_BRIDGE_STATUS"             : True,
    "SHOW_NEWS_UPCOMING"             : True,
    "SHOW_KILL_ZONES"                : True,
    "SHOW_SESSION"                   : True,
    "CONSOLE_WIDTH"                  : 90,
    "USE_COLORS"                     : True,
    "REFRESH_HEADER"                 : True,
}

# ══════════════════════════════════════════════════════════════════════════════
# §33 ║ EXPORT CONFIG — Reports na Analytics
# ══════════════════════════════════════════════════════════════════════════════

EXPORT_CONFIG : Dict[str, Any] = {
    "ENABLED"                        : True,
    "FORMATS"                        : ["CSV", "JSON"],
    "AUTO_EXPORT_DAILY"              : True,
    "AUTO_EXPORT_WEEKLY"             : True,
    "EXPORT_DIR"                     : EXPORTS_DIR,
    "INCLUDE_INDICATORS"             : True,
    "INCLUDE_STRUCTURE"              : True,
    "INCLUDE_AI_SCORES"              : True,
    "COMPRESS_EXPORTS"               : False,
}

# ══════════════════════════════════════════════════════════════════════════════
# §34 ║ SIGNAL FILTER CHAIN — 20-Step Pipeline ya Kuchuja Signals
# ══════════════════════════════════════════════════════════════════════════════

FILTER_CHAIN : List[Dict[str, Any]] = [
    {"name": "LIVE_MODE_CHECK",         "enabled": True,  "priority": 1,
     "description": "Angalia LIVE_MODE/PAPER_TRADING imewekwa vizuri"},
    {"name": "ACCOUNT_CONNECTED",       "enabled": True,  "priority": 2,
     "description": "Angalia account imeunganika na MT5"},
    {"name": "DAILY_LOSS_LIMIT",        "enabled": True,  "priority": 3,
     "description": "Zuia kama daily loss limit imefikiwa"},
    {"name": "EMERGENCY_STOP",          "enabled": True,  "priority": 4,
     "description": "Zuia kama emergency stop imewaka"},
    {"name": "WEEKEND_FILTER",          "enabled": True,  "priority": 5,
     "description": "Zuia forex wikendi (synthetic zinaendelea)"},
    {"name": "NEWS_FILTER",             "enabled": True,  "priority": 6,
     "description": "Zuia wakati wa high-impact news ±30 dakika"},
    {"name": "SPREAD_FILTER",           "enabled": True,  "priority": 7,
     "description": "Zuia kama spread > 3× typical"},
    {"name": "SPIKE_FILTER",            "enabled": True,  "priority": 8,
     "description": "Zuia kama kuna price spike > 3× ATR"},
    {"name": "SESSION_FILTER",          "enabled": True,  "priority": 9,
     "description": "Angalia symbol inaruhusiwa katika session hii"},
    {"name": "CONFIDENCE_FILTER",       "enabled": True,  "priority": 10,
     "description": "Zuia kama confidence < threshold ya symbol"},
    {"name": "SCORE_FILTER",            "enabled": True,  "priority": 11,
     "description": "Zuia kama score < MIN_SCORE ya mode"},
    {"name": "RR_FILTER",               "enabled": True,  "priority": 12,
     "description": "Zuia kama R:R < MIN_RR_RATIO"},
    {"name": "HTF_BIAS_FILTER",         "enabled": True,  "priority": 13,
     "description": "Angalia HTF bias alignment ≥ 45%"},
    {"name": "CORRELATION_FILTER",      "enabled": True,  "priority": 14,
     "description": "Zuia overexposure kwa symbols zilizo correlated"},
    {"name": "POSITION_LIMIT_FILTER",   "enabled": True,  "priority": 15,
     "description": "Zuia kama max positions imefikiwa"},
    {"name": "MARGIN_FILTER",           "enabled": True,  "priority": 16,
     "description": "Zuia kama free margin < 30%"},
    {"name": "CONSECUTIVE_LOSS_FILTER", "enabled": True,  "priority": 17,
     "description": "Zuia kama hasara mfululizo ≥ 4"},
    {"name": "DUPLICATE_SIGNAL_FILTER", "enabled": True,  "priority": 18,
     "description": "Zuia duplicate signals kwa symbol moja"},
    {"name": "CONFLUENCE_FILTER",       "enabled": True,  "priority": 19,
     "description": "Lazima angalau confluence factors 3+"},
    {"name": "FINAL_VALIDATION",        "enabled": True,  "priority": 20,
     "description": "Ukaguzi wa mwisho wa SL/TP/Lot kabla ya kutuma amri"},
]

# ══════════════════════════════════════════════════════════════════════════════
# §35 ║ EXECUTOR CONFIG — Mipangilio ya TRADE_EXECUTOR.py kamili
# ══════════════════════════════════════════════════════════════════════════════

EXECUTOR_CONFIG : Dict[str, Any] = {
    "LIVE_MODE"                      : LIVE_MODE,
    "DEBUG_MODE"                     : DEBUG_MODE,
    "BACKTEST_MODE"                  : BACKTEST_MODE,
    "PAPER_TRADING"                  : PAPER_TRADING,

    "SYMBOL"                         : "XAUUSDm",
    "ENTRY_TIMEFRAME"                : DEFAULT_ENTRY_TF,
    "HTF_TIMEFRAME"                  : DEFAULT_HTF_TF,
    "EXTRA_HTF_TIMEFRAME"            : DEFAULT_EXTRA_HTF,
    "FETCH_BARS"                     : 800,
    "HTF_FETCH_BARS"                 : 400,

    "RISK_PCT"                       : RISK_CONFIG["DEFAULT_RISK_PCT"],
    "LOT_SIZE"                       : None,
    "LAYER_LOTS"                     : [0.01, 0.01, 0.02],
    "SL_ATR_MULT"                    : 1.2,
    "MIN_REWARD_RATIO"               : SIGNAL_CONFIG["MIN_RR_RATIO"],
    "MAX_REWARD_RATIO"               : 4.0,
    "ABSOLUTE_MAX_LOT_PER_ORDER"     : RISK_CONFIG["MAX_LOT_PER_ORDER"],
    "ABSOLUTE_MAX_OPEN_LOTS"         : RISK_CONFIG["MAX_TOTAL_LOT"],
    "MAX_OPEN_PER_SETUP"             : RISK_CONFIG["MAX_POSITIONS_PER_SYMBOL"],

    "CONFIDENCE_THRESHOLD"           : SIGNAL_CONFIG["MIN_CONFIDENCE"],
    "HTF_ALIGNMENT_MIN"              : 0.45,
    "STRONG_CONFIDENCE"              : 0.70,
    "WEAK_CONFIDENCE"                : 0.55,
    "REVERSAL_RCM_THRESHOLD"         : 65.0,

    "ATR_PERIOD"                     : INDICATOR_CONFIG["ATR"]["period"],
    "RSI_PERIOD"                     : INDICATOR_CONFIG["RSI"]["period_fast"],
    "RSI_OVERBOUGHT"                 : float(INDICATOR_CONFIG["RSI"]["overbought"]),
    "RSI_OVERSOLD"                   : float(INDICATOR_CONFIG["RSI"]["oversold"]),
    "DEFAULT_LOOKBACK"               : 80,
    "MIN_BARS_REQUIRED"              : SIGNAL_CONFIG["MIN_BARS_REQUIRED"],

    "VOLUME_PROFILE_BINS"            : 80,
    "IMBALANCE_GRID_BINS"            : 50,
    "SWEEP_WICK_THRESHOLD"           : 0.5,
    "OB_BODY_MULTIPLIER"             : float(SIGNAL_CONFIG["ICT_CONFIG"]["OB_BODY_MULT"]),
    "FVG_MIN_GAP_ATR_MULT"           : float(SIGNAL_CONFIG["ICT_CONFIG"]["FVG_MIN_GAP_ATR_MULT"]),
    "FVG_VISIT_LIMIT"                : SIGNAL_CONFIG["ICT_CONFIG"]["FVG_MAX_VISITS"],

    "MAGIC"                          : MAGIC_NUMBER_CONFIG["EXNESS_BASE"],
    "TRADE_COMMENT"                  : f"NB_v{VERSION}",
    "CHECK_INTERVAL_SEC"             : 10,
    "SCAN_INTERVAL_SEC"              : 60,
    "MONITOR_INTERVAL_SEC"           : 1,
    "HEALTH_INTERVAL_SEC"            : 30,
    "TRAILING_ATR_MULT"              : POSITION_CONFIG["TRAILING_ATR_MULT"],
    "KILL_ZONE_SESSIONS"             : [(7,10),(13,16),(8,17)],
    "ACCOUNT_CURRENCY"               : "USD",
    "MAX_WORKERS"                    : 9,

    "LOG_DIR"                        : LOGS_DIR,
    "LOG_LEVEL"                      : LOGGING_CONFIG["LEVEL"],
    "LOG_TO_FILE"                    : LOGGING_CONFIG["LOG_TO_FILE"],
    "LOG_FILENAME"                   : MAIN_LOG_FILE,
    "DB_PATH"                        : JOURNAL_DB_FILE,
    "TELEGRAM_TOKEN"                 : TELEGRAM_CONFIG["BOT_TOKEN"],
    "TELEGRAM_CHAT"                  : TELEGRAM_CONFIG["CHAT_ID"],
}


# ══════════════════════════════════════════════════════════════════════════════
# §36 ║ COMPUTE FUNCTIONS — Hesabu za P&L, Lot, SL/TP, Margin
# ══════════════════════════════════════════════════════════════════════════════

def compute_pnl(
    symbol      : str,
    lot         : float,
    open_price  : float,
    close_price : float,
    direction   : str,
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


def compute_pips(
    symbol          : str,
    open_price      : float,
    close_price     : float,
    direction       : str,
) -> float:
    """Hesabu pips kati ya bei mbili."""
    diff = (
        (close_price - open_price) if direction.upper() == "BUY"
        else (open_price - close_price)
    )
    ps = get_pip_size(symbol)
    return round(diff / ps, 1) if ps > 1e-10 else 0.0


def compute_lot_from_risk(
    symbol      : str,
    balance     : float,
    risk_pct    : float,
    sl_pips     : float,
) -> float:
    """Hesabu lot size kutoka risk percentage na SL pips."""
    if sl_pips <= 0 or balance <= 0:
        return 0.01

    risk_usd    = balance * risk_pct
    pv          = get_pip_value(symbol, 1.0)

    if pv <= 1e-10:
        return 0.01

    raw_lot     = risk_usd / (sl_pips * pv)

    # Clamp kwa mipaka ya symbol
    s           = get_symbol_info(symbol)
    min_lot     = float(s.get("min_lot", 0.001))
    max_lot     = float(s.get("max_lot", 5.0))
    step        = float(s.get("lot_step", 0.001))

    lot         = max(min_lot, min(max_lot, raw_lot))

    if step > 0:
        lot     = math.floor(lot / step) * step
        lot     = max(min_lot, lot)

    return round(lot, 3)


def compute_lot_from_balance(
    balance     : float,
    symbol      : str = "",
    confidence  : float = 0.65,
    signal_score: float = 60.0,
    vol_regime  : str   = "NORMAL",
    session     : str   = "LONDON",
    drawdown_pct: float = 0.0,
) -> float:
    """Hesabu lot size kamili ukitumia ADAPTIVE method."""
    # Base lot kutoka balance tiers
    base = 0.01
    for tier_bal, tier_lot in LOT_SIZING_CONFIG["BALANCE_TIERS"]:
        if balance >= tier_bal:
            base = tier_lot

    # Score multiplier
    sm = 1.0
    for (smin, smax), mult in LOT_SIZING_CONFIG["ADAPTIVE_SCALE_TABLE"].items():
        if smin <= signal_score < smax:
            sm = mult
            break

    # Confidence multiplier
    cm = 1.0
    for (cmin, cmax), mult in LOT_SIZING_CONFIG["CONFIDENCE_TABLE"].items():
        if cmin <= confidence < cmax:
            cm = mult
            break

    # Session multiplier
    ssm = LOT_SIZING_CONFIG["SESSION_TABLE"].get(session, 1.0)

    # Drawdown scaling
    dm = 1.0
    for (dmin, dmax), mult in LOT_SIZING_CONFIG["DRAWDOWN_SCALE_TABLE"].items():
        if dmin <= drawdown_pct < dmax:
            dm = mult
            break

    # Volatility scaling
    vm = 1.0
    if vol_regime in VOLATILITY_CONFIG["REGIMES"]:
        vm = VOLATILITY_CONFIG["REGIMES"][vol_regime].get("lot_mult", 1.0)

    lot = base * sm * cm * ssm * dm * vm

    # Clamp kwa mipaka
    lot = max(RISK_CONFIG["MIN_LOT_PER_ORDER"],
              min(RISK_CONFIG["MAX_LOT_PER_ORDER"], lot))

    # Round kwa symbol
    if symbol:
        s = get_symbol_info(symbol)
        step = float(s.get("lot_step", 0.001))
        if step > 0:
            lot = math.floor(lot / step) * step
            lot = max(float(s.get("min_lot", 0.001)), lot)

    return round(lot, 3)


def compute_sl_tp(
    symbol      : str,
    entry_price : float,
    direction   : str,
    atr         : float,
    sl_atr_mult : float = 1.2,
    rr1         : float = 1.5,
    rr2         : float = 2.5,
    rr3         : float = 4.0,
) -> Tuple[float, float, float, float]:
    """
    Hesabu SL na TP1/2/3 kutoka ATR.
    Returns: (sl, tp1, tp2, tp3)
    """
    pip_size = get_pip_size(symbol)
    digits   = get_symbol_info(symbol).get("digits", 5)

    sl_distance = atr * sl_atr_mult
    sl_distance = max(sl_distance, pip_size * get_default_sl_pips(symbol))

    if direction.upper() == "BUY":
        sl  = entry_price - sl_distance
        tp1 = entry_price + sl_distance * rr1
        tp2 = entry_price + sl_distance * rr2
        tp3 = entry_price + sl_distance * rr3
    else:
        sl  = entry_price + sl_distance
        tp1 = entry_price - sl_distance * rr1
        tp2 = entry_price - sl_distance * rr2
        tp3 = entry_price - sl_distance * rr3

    return (
        round(sl,  digits),
        round(tp1, digits),
        round(tp2, digits),
        round(tp3, digits),
    )


def compute_margin(
    symbol      : str,
    lot         : float,
    price       : float,
    leverage    : int = 100,
) -> float:
    """Hesabu margin inayohitajika (USD)."""
    contract = get_contract_size(symbol)
    s        = get_symbol_info(symbol)
    margin_pct = float(s.get("margin_pct", 1.0)) / 100.0
    if leverage > 0:
        margin_pct = max(margin_pct, 1.0 / leverage)
    return round(lot * contract * price * margin_pct, 2)


def compute_risk_usd(
    symbol      : str,
    lot         : float,
    entry_price : float,
    sl_price    : float,
    direction   : str,
) -> float:
    """Hesabu risk ya USD kwa trade moja."""
    pip_size    = get_pip_size(symbol)
    sl_pips     = price_to_pips(symbol, abs(entry_price - sl_price))
    pip_val     = get_pip_value(symbol, lot)
    return round(sl_pips * pip_val, 2)


def compute_rr(
    entry_price : float,
    sl_price    : float,
    tp_price    : float,
) -> float:
    """Hesabu Risk:Reward ratio."""
    sl_dist = abs(entry_price - sl_price)
    tp_dist = abs(tp_price - entry_price)
    if sl_dist <= 1e-10:
        return 0.0
    return round(tp_dist / sl_dist, 2)


def get_base_lot_from_balance(balance: float) -> float:
    """Pata lot ya msingi kutoka balance bila multipliers."""
    base = 0.001
    for tier_bal, tier_lot in LOT_SIZING_CONFIG["BALANCE_TIERS"]:
        if balance >= tier_bal:
            base = tier_lot
    return base


# ══════════════════════════════════════════════════════════════════════════════
# §37 ║ FXSTREET HELPERS — Functions za News Engine
# ══════════════════════════════════════════════════════════════════════════════

FXSTREET_FEEDS_LIST : List[str] = NEWS_CONFIG["FXSTREET_FEEDS"]
FXSTREET_CALENDAR_URL : str     = NEWS_CONFIG["CALENDAR_URL"]


def get_news_feeds() -> List[str]:
    """Pata orodha ya RSS feeds za FXStreet."""
    return NEWS_CONFIG["FXSTREET_FEEDS"]


def is_high_impact_keyword(text: str) -> bool:
    """Angalia kama text ina neno la high-impact news."""
    text_lower = text.lower()
    return any(kw in text_lower for kw in NEWS_CONFIG["HIGH_IMPACT_KEYWORDS"])


def get_news_block_minutes(impact: str = "HIGH") -> int:
    """Pata dakika za kuzuia biashara kabla/baada ya news."""
    if impact.upper() == "HIGH":
        return NEWS_CONFIG["BLOCK_BEFORE_HIGH_NEWS_MIN"]
    return NEWS_CONFIG["BLOCK_MEDIUM_NEWS_MIN"]


# ══════════════════════════════════════════════════════════════════════════════
# §38 ║ ANTI-REVENGE TRADING CONFIG
# ══════════════════════════════════════════════════════════════════════════════

ANTI_REVENGE_CONFIG : Dict[str, Any] = {
    "ENABLED"                        : True,
    "COOLDOWN_AFTER_LOSS_MIN"        : 30,
    "COOLDOWN_AFTER_CONSEC_LOSSES"   : 120,
    "LOT_REDUCTION_AFTER_LOSS_PCT"   : 0.50,
    "REQUIRE_HTF_CONFIRMATION"       : True,
    "MIN_CONFIDENCE_AFTER_LOSS"      : 0.70,
    "MAX_SYMBOLS_AFTER_LOSS"         : 3,
}

# ══════════════════════════════════════════════════════════════════════════════
# §39 ║ WYCKOFF CONFIG
# ══════════════════════════════════════════════════════════════════════════════

WYCKOFF_CONFIG : Dict[str, Any] = {
    "ENABLED"                        : True,
    "DETECT_PHASES"                  : ["ACCUMULATION","MARKUP","DISTRIBUTION","MARKDOWN"],
    "SPRING_THRESHOLD_PCT"           : 0.02,
    "UPTHRUST_THRESHOLD_PCT"         : 0.02,
    "VOLUME_SURGE_MULT"              : 1.5,
    "CAUSE_MIN_BARS"                 : 10,
    "LOOKBACK_BARS"                  : 50,
    "WYCKOFF_CONFIDENCE_BOOST"       : 0.05,
}

# ══════════════════════════════════════════════════════════════════════════════
# §40 ║ MTF MANAGER CONFIG
# ══════════════════════════════════════════════════════════════════════════════

MTF_CONFIG : Dict[str, Any] = {
    "ENABLED"                        : True,
    "CHAIN"                          : {
        "M1"  : ["M5",  "M15"],
        "M5"  : ["M15", "H1"],
        "M15" : ["H1",  "H4"],
        "M30" : ["H1",  "H4"],
        "H1"  : ["H4",  "D1"],
        "H4"  : ["D1",  "W1"],
        "D1"  : ["W1",  "MN1"],
    },
    "MIN_ALIGNMENT_SCORE"            : 0.45,
    "STRONG_ALIGNMENT_SCORE"         : 0.70,
    "ALIGNMENT_BONUS"                : 0.10,
    "CONFLICT_PENALTY"               : -0.18,
    "AUTO_TF_DETECT"                 : True,
}

# ══════════════════════════════════════════════════════════════════════════════
# §41 ║ ENVIRONMENT VARIABLES GUIDE
# ══════════════════════════════════════════════════════════════════════════════
#
#  ORODHA KAMILI YA ENVIRONMENT VARIABLES:
#
#  # Exness MT5
#  EXNESS_LOGIN=12345678
#  EXNESS_PASSWORD=YourPassword
#  EXNESS_SERVER=Exness-MT5Real4
#  EXNESS_MT5_PATH=/path/to/terminal64.exe  (optional)
#
#  # Deriv MT5
#  DERIV_MT5_LOGIN=87654321
#  DERIV_MT5_PASSWORD=YourPassword
#  DERIV_MT5_SERVER=Deriv-Server
#  DERIV_MT5_PATH=/path/to/terminal64.exe   (optional)
#
#  # Deriv MT4 (kama unatumia MT4)
#  DERIV_MT4_LOGIN=11223344
#  DERIV_MT4_PASSWORD=YourPassword
#  DERIV_MT4_SERVER=Deriv-Demo
#
#  # Telegram (REQUIRED kwa alerts)
#  TELEGRAM_TOKEN=1234567890:ABCdefGHI...
#  TELEGRAM_CHAT_ID=123456789
#  TELEGRAM_GROUP_ID=               (optional)
#  TELEGRAM_ADMIN_ID=               (optional)
#
#  # Debug
#  NANOBOT_DEBUG=0    (0 au 1)
#  NANOBOT_BASE=~/nanobot  (optional — path ya base directory)
#
# ══════════════════════════════════════════════════════════════════════════════

# ══════════════════════════════════════════════════════════════════════════════
# §42 ║ LEGACY COMPATIBILITY — Backward Compatible na Versions Za Zamani
# ══════════════════════════════════════════════════════════════════════════════

# Majina ya zamani → mapya (kwa moduli zinazotumia majina ya zamani)
SYMBOL          : str  = ACCOUNT_0["SYMBOLS"][0] if ACCOUNT_0["SYMBOLS"] else "XAUUSDm"
TIMEFRAME       : str  = DEFAULT_ENTRY_TF
FETCH_BARS      : int  = 800
HTF_BARS        : int  = 400
CONFIDENCE_THRESHOLD : float = SIGNAL_CONFIG["MIN_CONFIDENCE"]
MIN_SIGNAL_SCORE     : float = SIGNAL_CONFIG["MIN_SCORE"]
DEFAULT_RISK_PCT     : float = RISK_CONFIG["DEFAULT_RISK_PCT"]
MAX_DAILY_LOSS_PCT   : float = RISK_CONFIG["MAX_DAILY_LOSS_PCT"]
MAX_CONSECUTIVE_LOSSES: int  = RISK_CONFIG["MAX_CONSECUTIVE_LOSSES"]
MAX_POSITIONS_PER_SYMBOL: int= RISK_CONFIG["MAX_POSITIONS_PER_SYMBOL"]
MAX_TOTAL_POSITIONS  : int   = RISK_CONFIG["MAX_TOTAL_POSITIONS"]
BALANCE_TIERS        : List  = LOT_SIZING_CONFIG["BALANCE_TIERS"]
ACTIVE_SYMBOLS       : List[str] = get_active_symbols()

# Telegram quick access
TELEGRAM_TOKEN       : str = TELEGRAM_CONFIG["BOT_TOKEN"]
TELEGRAM_CHAT_ID     : str = TELEGRAM_CONFIG["CHAT_ID"]

# ══════════════════════════════════════════════════════════════════════════════
# §43 ║ FULL CONFIG DICT — Kwa faili zinazohitaji dict moja
# ══════════════════════════════════════════════════════════════════════════════

def get_full_config() -> Dict[str, Any]:
    """Pata CONFIG yote kama dict moja kubwa."""
    return {
        "version"               : VERSION,
        "live_mode"             : LIVE_MODE,
        "paper_trading"         : PAPER_TRADING,
        "debug_mode"            : DEBUG_MODE,
        "account_selector"      : ACCOUNT,
        "accounts"              : {
            "exness_mt5"        : ACCOUNT_0,
            "deriv_mt5"         : ACCOUNT_1,
            "mt4"               : ACCOUNT_MT4,
        },
        "bridge"                : BRIDGE_CONFIG,
        "telegram"              : TELEGRAM_CONFIG,
        "news"                  : NEWS_CONFIG,
        "symbols_exness"        : EXNESS_SYMBOLS,
        "symbols_deriv"         : DERIV_SYMBOLS,
        "risk"                  : RISK_CONFIG,
        "lot_sizing"            : LOT_SIZING_CONFIG,
        "position"              : POSITION_CONFIG,
        "signal"                : SIGNAL_CONFIG,
        "session"               : SESSION_CONFIG,
        "timeframes"            : TIMEFRAME_CONFIG,
        "indicators"            : INDICATOR_CONFIG,
        "volatility"            : VOLATILITY_CONFIG,
        "correlation_groups"    : CORRELATION_GROUPS,
        "fibonacci"             : FIBONACCI_CONFIG,
        "trading_modes"         : TRADING_MODES,
        "adaptive"              : ADAPTIVE_CONFIG,
        "backtest"              : BACKTEST_CONFIG,
        "logging"               : LOGGING_CONFIG,
        "dashboard"             : DASHBOARD_CONFIG,
        "export"                : EXPORT_CONFIG,
        "filter_chain"          : FILTER_CHAIN,
        "executor"              : EXECUTOR_CONFIG,
        "wyckoff"               : WYCKOFF_CONFIG,
        "mtf"                   : MTF_CONFIG,
        "anti_revenge"          : ANTI_REVENGE_CONFIG,
        "magic_numbers"         : MAGIC_NUMBERS,
        "paths"                 : {
            "base"              : BASE_DIR,
            "logs"              : LOGS_DIR,
            "db"                : DB_DIR,
            "exports"           : EXPORTS_DIR,
        },
    }


# ══════════════════════════════════════════════════════════════════════════════
# §44 ║ VALIDATE CONFIG — Ukaguzi wa Mipangilio
# ══════════════════════════════════════════════════════════════════════════════

def validate_config() -> List[str]:
    """Fanya ukaguzi kamili — rudisha orodha ya makosa/maonyo."""
    errors   : List[str] = []
    warnings : List[str] = []

    # ── Angalia Python version ────────────────────────────────────────────────
    if sys.version_info < _MIN_PY:
        errors.append(f"❌ Python {_MIN_PY[0]}.{_MIN_PY[1]}+ inahitajika")

    # ── Angalia LIVE_MODE ─────────────────────────────────────────────────────
    if LIVE_MODE and PAPER_TRADING:
        errors.append("❌ LIVE_MODE=True na PAPER_TRADING=True haiwezekani pamoja")

    if LIVE_MODE:
        warnings.append("⚠️  LIVE_MODE=True — orders za kweli zitatumwa kwa broker!")
        for name, acct in [("ACCOUNT_0/Exness", ACCOUNT_0), ("ACCOUNT_1/Deriv", ACCOUNT_1)]:
            if acct["ENABLED"] and acct.get("IS_DEMO"):
                warnings.append(f"⚠️  {name}: LIVE_MODE=True lakini IS_DEMO=True")

    # ── Angalia Accounts ──────────────────────────────────────────────────────
    active = get_active_accounts()
    if not active:
        errors.append("❌ Hakuna account yenye ENABLED=True — weka angalau moja")

    for name, acct in [("ACCOUNT_0 (Exness)", ACCOUNT_0), ("ACCOUNT_1 (Deriv)", ACCOUNT_1)]:
        if not acct["ENABLED"]:
            continue
        if not acct["LOGIN"] or acct["LOGIN"] == 0:
            errors.append(f"❌ {name}: LOGIN haijawekwa — weka {name.lower().replace(' ','_')}_LOGIN env variable")
        if not acct["PASSWORD"]:
            errors.append(f"❌ {name}: PASSWORD haijawekwa")
        if not acct["SERVER"]:
            errors.append(f"❌ {name}: SERVER haijawekwa")

    if MT4_ENABLED and ACCOUNT_MT4["ENABLED"]:
        if not ACCOUNT_MT4["LOGIN"] or ACCOUNT_MT4["LOGIN"] == 0:
            errors.append("❌ ACCOUNT_MT4: LOGIN haijawekwa")
        if not ACCOUNT_MT4["PASSWORD"]:
            errors.append("❌ ACCOUNT_MT4: PASSWORD haijawekwa")

    # ── Angalia Telegram ──────────────────────────────────────────────────────
    if TELEGRAM_CONFIG["ENABLED"]:
        if not TELEGRAM_CONFIG["BOT_TOKEN"]:
            errors.append("❌ TELEGRAM_CONFIG: BOT_TOKEN haijawekwa (weka TELEGRAM_TOKEN env)")
        if not TELEGRAM_CONFIG["CHAT_ID"]:
            errors.append("❌ TELEGRAM_CONFIG: CHAT_ID haijawekwa (weka TELEGRAM_CHAT_ID env)")
    else:
        warnings.append("⚠️  Telegram imezimwa — hutapata arifa za biashara")

    # ── Angalia Risk ──────────────────────────────────────────────────────────
    if RISK_CONFIG["MAX_DAILY_LOSS_PCT"] > 0.20:
        errors.append("❌ MAX_DAILY_LOSS_PCT > 20% — hatari kubwa sana")
    if RISK_CONFIG["DEFAULT_RISK_PCT"] > 0.05:
        warnings.append("⚠️  DEFAULT_RISK_PCT > 5% — angalia")
    if RISK_CONFIG["MAX_TOTAL_POSITIONS"] > 50:
        warnings.append("⚠️  MAX_TOTAL_POSITIONS > 50 — inaweza kusababisha overexposure")

    # ── Angalia Magic Numbers ─────────────────────────────────────────────────
    magic_vals = [get_magic_for_symbol(s) for s in ALL_SYMBOLS]
    if len(magic_vals) != len(set(magic_vals)):
        warnings.append("⚠️  Kuna magic numbers zinazorudiwa — angalia ALL_SYMBOLS")

    # ── Angalia Symbols ───────────────────────────────────────────────────────
    if not ALL_SYMBOLS:
        errors.append("❌ ALL_SYMBOLS ni tupu — tatizo kubwa")

    syms = get_active_symbols()
    if not syms:
        errors.append("❌ Hakuna active symbols — angalia ACCOUNT_0/1 SYMBOLS")

    # ── Angalia Directories ───────────────────────────────────────────────────
    for d_name, d_path in [
        ("BASE_DIR", BASE_DIR), ("LOGS_DIR", LOGS_DIR), ("DB_DIR", DB_DIR),
    ]:
        if not os.path.isdir(d_path):
            warnings.append(f"⚠️  {d_name} hipo: {d_path}")

    # ── Angalia Bridge Config ─────────────────────────────────────────────────
    ports_used = set()
    for acct_name, cfg_b in [
        ("EXNESS_MT5", BRIDGE_CONFIG["EXNESS_MT5"]),
        ("DERIV_MT5",  BRIDGE_CONFIG["DERIV_MT5"]),
        ("DERIV_MT4",  BRIDGE_CONFIG["DERIV_MT4"]),
    ]:
        for port_type in ["data_in","cmd_out","signal","rpc"]:
            p = cfg_b[port_type]
            if p in ports_used:
                errors.append(f"❌ Bridge: port {p} ({acct_name}/{port_type}) inatumika mara mbili")
            ports_used.add(p)

    return errors + [f"⚠️  {w}" for w in warnings]


# ══════════════════════════════════════════════════════════════════════════════
# §45 ║ STARTUP CHECKLIST — Ukaguzi Kamili wa Kuanzisha
# ══════════════════════════════════════════════════════════════════════════════

def startup_checklist() -> Tuple[bool, List[str]]:
    """
    Fanya ukaguzi kamili wa startup.
    Returns: (ok, issues) — ok=True kama hakuna makosa (warnings zinakubalika)
    """
    issues   = validate_config()
    critical = [i for i in issues if i.startswith("❌")]
    return len(critical) == 0, issues


def get_config_summary() -> Dict[str, Any]:
    """Pata muhtasari wa mipangilio kwa uchunguzi wa haraka."""
    active = get_active_accounts()
    syms   = get_active_symbols()
    exn    = [s for s in syms if s in EXNESS_SYMBOLS]
    drv    = [s for s in syms if s in DERIV_SYMBOLS]
    synth  = [s for s in drv  if is_synthetic(s)]

    ok, issues = startup_checklist()
    errors   = [i for i in issues if i.startswith("❌")]
    warnings = [i for i in issues if i.startswith("⚠️")]

    return {
        "version"               : VERSION,
        "engine_name"           : ENGINE_NAME,
        "live_mode"             : LIVE_MODE,
        "paper_trading"         : PAPER_TRADING,
        "debug_mode"            : DEBUG_MODE,
        "account_selector"      : ACCOUNT,
        "account_label"         : get_account_selector_label(),
        "active_accounts"       : len(active),
        "active_brokers"        : [a["BROKER"] for a in active],
        "mt5_enabled"           : MT5_ENABLED,
        "mt4_enabled"           : MT4_ENABLED,
        "active_symbols"        : len(syms),
        "exness_symbols"        : len(exn),
        "deriv_symbols"         : len(drv),
        "synthetic_symbols"     : len(synth),
        "total_symbols_db"      : len(ALL_SYMBOLS),
        "telegram_enabled"      : TELEGRAM_CONFIG["ENABLED"],
        "news_enabled"          : NEWS_CONFIG["ENABLED"],
        "bridge_exness_port"    : BRIDGE_CONFIG["EXNESS_MT5"]["data_in"],
        "bridge_deriv_port"     : BRIDGE_CONFIG["DERIV_MT5"]["data_in"],
        "validation_ok"         : ok,
        "errors"                : len(errors),
        "warnings"              : len(warnings),
        "python_version"        : f"{sys.version_info.major}.{sys.version_info.minor}",
        "platform"              : platform.system(),
        "base_dir"              : BASE_DIR,
    }


# ══════════════════════════════════════════════════════════════════════════════
# §46 ║ HELPER FUNCTIONS — Zana za Ziada
# ══════════════════════════════════════════════════════════════════════════════

def print_symbol_table(broker: str = "") -> None:
    """Chapisha jedwali la symbols kwa terminal."""
    syms = (
        EXNESS_SYMBOLS if broker.upper() == "EXNESS"
        else DERIV_SYMBOLS if broker.upper() == "DERIV"
        else ALL_SYMBOLS
    )
    hdr = f"  {'Symbol':30} {'Broker':7} {'Category':14} {'Pip':10} {'Spread':8} {'Lot Min':9} {'Conf':6}"
    print(f"\n{hdr}")
    print("  " + "─" * 90)
    for sym, d in sorted(syms.items(), key=lambda x: x[1].get("priority", 9)):
        print(
            f"  {sym:30} {d.get('broker',''):7} {d.get('category',''):14} "
            f"{d.get('pip_size',0):10.5f} {d.get('spread_typical_pips',0):8.1f} "
            f"{d.get('min_lot',0):9.3f} {d.get('confidence_min',0):6.0%}"
        )
    print(f"\n  Jumla: {len(syms)} symbols\n")


def print_pnl_examples() -> None:
    """Chapisha mifano ya P&L."""
    tests = [
        ("XAUUSDm", 0.01, 2400.0, 2415.0, "BUY"),
        ("EURUSDm", 0.1,  1.0900, 1.0950, "BUY"),
        ("USDJPYm", 0.1,  150.00, 151.50, "BUY"),
        ("BTCUSDm", 0.001,65000.0,65500.0,"BUY"),
        ("Volatility 75 Index", 0.001, 500.0, 510.0, "BUY"),
        ("Crash 500 Index",     0.001, 800.0, 785.0, "SELL"),
        ("Boom 500 Index",      0.001, 300.0, 315.0, "BUY"),
    ]
    print(f"\n  {'Symbol':30} {'Lot':>7} {'Open':>10} {'Close':>10} {'Dir':>5} {'P&L':>12}")
    print("  " + "─" * 80)
    for sym, lot, op, cl, dr in tests:
        pnl  = compute_pnl(sym, lot, op, cl, dr)
        pips = compute_pips(sym, op, cl, dr)
        icon = "✅" if pnl >= 0 else "❌"
        print(f"  {sym:30} {lot:>7.3f} {op:>10.3f} {cl:>10.3f} {dr:>5}  "
              f"{icon} ${pnl:>8.2f}  ({pips:+.1f}p)")


def print_lot_examples() -> None:
    """Chapisha mifano ya lot sizes."""
    print(f"\n  {'Balance':>12} {'Base Lot':>10} {'Exness BTC':>12} {'Deriv V75':>12}")
    print("  " + "─" * 50)
    for bal in [100, 500, 1000, 2000, 5000, 10000, 20000, 50000]:
        base  = get_base_lot_from_balance(bal)
        btc   = compute_lot_from_risk("BTCUSDm",  bal, 0.01, 500)
        v75   = compute_lot_from_risk("Volatility 75 Index", bal, 0.01, 400)
        print(f"  ${bal:>11,.0f} {base:>10.3f} {btc:>12.3f} {v75:>12.3f}")


# ══════════════════════════════════════════════════════════════════════════════
# §47 ║ FINAL ASSERTIONS — Hakikisha config ni sahihi kabla ya runtime
# ══════════════════════════════════════════════════════════════════════════════

assert len(ALL_SYMBOLS) >= 50, \
    f"ALL_SYMBOLS inahitaji angalau 50 symbols, ina {len(ALL_SYMBOLS)}"

assert MAGIC_NUMBER_CONFIG["EXNESS_BASE"] > 0, \
    "EXNESS_BASE magic number lazima iwe > 0"

assert RISK_CONFIG["MAX_DAILY_LOSS_PCT"] < 0.30, \
    "MAX_DAILY_LOSS_PCT kubwa sana — hatari ya kufilisika"

assert RISK_CONFIG["DEFAULT_RISK_PCT"] <= 0.10, \
    "DEFAULT_RISK_PCT kubwa sana (> 10%)"

assert POSITION_CONFIG["TP1_RR"] < POSITION_CONFIG["TP2_RR"] < POSITION_CONFIG["TP3_RR"], \
    "TP levels lazima ziwe kwa mpangilio TP1 < TP2 < TP3"

# ══════════════════════════════════════════════════════════════════════════════
# §48 ║ CONFIG LOADED MESSAGE — Thibitisho mfumo umepakia
# ══════════════════════════════════════════════════════════════════════════════

_EXNESS_COUNT   = len(EXNESS_SYMBOLS)
_DERIV_COUNT    = len(DERIV_SYMBOLS)
_SYNTH_COUNT    = len(get_synthetic_symbols())
_TOTAL_COUNT    = len(ALL_SYMBOLS)

logging.getLogger("NanoBot_Config").info(
    "✅ CONFIG.py v%s imepakiwa | "
    "Exness=%d Deriv=%d (Synthetic=%d) Jumla=%d | "
    "Mode=%s | Account=%d→%s | Telegram=%s",
    VERSION,
    _EXNESS_COUNT, _DERIV_COUNT, _SYNTH_COUNT, _TOTAL_COUNT,
    "LIVE" if LIVE_MODE else "PAPER",
    ACCOUNT, get_account_selector_label(),
    "ON" if TELEGRAM_CONFIG["ENABLED"] else "OFF",
)


# ══════════════════════════════════════════════════════════════════════════════
# §49 ║ MAIN BLOCK — Endesha CONFIG.py Moja kwa Moja kwa Ukaguzi
# ══════════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":

    print("\n" + "═" * 82)
    print("  🤖  NANOBOT AI — CONFIG.PY  v17.0.0  (ULTIMATE EDITION)")
    print("  ⚡  Dual-Broker | MT5×2 + MT4×1 | Telegram | FXStreet | 130+ Symbols")
    print("═" * 82)

    s = get_config_summary()

    print(f"\n  ── 🎛️  Hali ya Mfumo ──────────────────────────────────────────────────────")
    print(f"  Version    : v{s['version']}")
    print(f"  Mode       : {'⚡ LIVE  — PESA HALISI!' if LIVE_MODE else '📄 Paper / Demo (salama)'}")
    print(f"  Python     : {s['python_version']}")
    print(f"  Platform   : {s['platform']}")
    print(f"  Base Dir   : {BASE_DIR}")

    print(f"\n  ── 📊 Broker Selector ────────────────────────────────────────────────────")
    print(f"  ACCOUNT    = {ACCOUNT}  →  {get_account_selector_label()}")
    print(f"  MT5        : {'✅ Enabled' if MT5_ENABLED else '❌ Disabled'}")
    print(f"  MT4 Bridge : {'✅ Enabled' if MT4_ENABLED else '⚪ Disabled'}")

    print(f"\n  ── 🔐 Accounts ───────────────────────────────────────────────────────────")
    for acct, name in [
        (ACCOUNT_0, "Exness MT5  (ACCOUNT_0)"),
        (ACCOUNT_1, "Deriv  MT5  (ACCOUNT_1)"),
    ]:
        st  = "✅ ON " if acct["ENABLED"] else "⚪ OFF"
        lg  = f"✅ {acct['LOGIN']}" if acct["LOGIN"] else "❌ HAIJAWEKWA"
        pwd = "✅ Imewekwa" if acct["PASSWORD"] else "❌ HAIJAWEKWA"
        dm  = "DEMO" if acct.get("IS_DEMO") else "🔴 LIVE"
        sv  = acct.get("SERVER","?")
        print(f"  {name:22}: {st} | Login: {lg} | Pass: {pwd} | {dm} | Server: {sv}")

    mt4_st  = "✅ ON" if (MT4_ENABLED and ACCOUNT_MT4["ENABLED"]) else "⚪ OFF"
    mt4_lg  = f"✅ {ACCOUNT_MT4['LOGIN']}" if ACCOUNT_MT4["LOGIN"] else "❌ HAIJAWEKWA"
    mt4_pwd = "✅ Imewekwa" if ACCOUNT_MT4["PASSWORD"] else "❌ HAIJAWEKWA"
    print(f"  {'Deriv  MT4  (ACCOUNT_MT4)':22}: {mt4_st} | Login: {mt4_lg} | Pass: {mt4_pwd}")

    print(f"\n  ── 🌉 Bridge ZeroMQ Ports ────────────────────────────────────────────────")
    for bname, bcfg in [
        ("EXNESS_MT5", BRIDGE_CONFIG["EXNESS_MT5"]),
        ("DERIV_MT5 ", BRIDGE_CONFIG["DERIV_MT5"]),
        ("DERIV_MT4 ", BRIDGE_CONFIG["DERIV_MT4"]),
    ]:
        print(f"  {bname}: data={bcfg['data_in']} cmd={bcfg['cmd_out']} "
              f"sig={bcfg['signal']} rpc={bcfg['rpc']}")

    print(f"\n  ── 🔔 Notifications ──────────────────────────────────────────────────────")
    tg = TELEGRAM_CONFIG
    tg_st  = "✅ ON " if tg["ENABLED"] else "⚪ OFF"
    tg_tok = "✅ Imewekwa" if tg["BOT_TOKEN"] else "❌ HAIJAWEKWA (weka TELEGRAM_TOKEN)"
    tg_cid = "✅ Imewekwa" if tg["CHAT_ID"]   else "❌ HAIJAWEKWA (weka TELEGRAM_CHAT_ID)"
    print(f"  Telegram   : {tg_st} | Token: {tg_tok} | Chat: {tg_cid}")
    print(f"  Email      : ⚪ OFF (hakuna email — Telegram TU)")
    print(f"  News Source: FXStreet RSS (hakuna yfinance, hakuna API za nje)")

    print(f"\n  ── 📊 Symbols Database ───────────────────────────────────────────────────")
    print(f"  Exness     : {_EXNESS_COUNT} symbols  (Metals 4, Energy 3, Majors 7, Minors 12, Exotics 11, Crypto 8, Indices 8)")
    print(f"  Deriv      : {_DERIV_COUNT} symbols  (Metals 2, Energy 2, Majors 7, Minors 7, Indices 5, Crypto 4, Synthetic {_SYNTH_COUNT})")
    print(f"  Synthetic  : {_SYNTH_COUNT} symbols  (V10→V250×7, V1s×5, Crash×3, Boom×3, Step×1, RB×2, Jump×5, DEX×4)")
    print(f"  Jumla DB   : {_TOTAL_COUNT} symbols  katika database")
    print(f"  Zinafanya  : {s['active_symbols']} symbols  zinazofanya kazi (kulingana na ACCOUNT={ACCOUNT})")

    print(f"\n  ── 📋 Mfumo wa Uchambuzi ─────────────────────────────────────────────────")
    print(f"  Risk/Trade : {RISK_CONFIG['DEFAULT_RISK_PCT']*100:.1f}%")
    print(f"  Max Daily  : {RISK_CONFIG['MAX_DAILY_LOSS_PCT']*100:.0f}%")
    print(f"  Max Consec : {RISK_CONFIG['MAX_CONSECUTIVE_LOSSES']} hasara mfululizo")
    print(f"  Lot Method : {LOT_SIZING_CONFIG['METHOD']}")
    print(f"  Signals    : ICT/SMC + {len(SIGNAL_CONFIG['ENABLED_SIGNAL_TYPES'])} aina")
    print(f"  Sessions   : {', '.join(SESSION_CONFIG['SESSIONS'].keys())}")
    print(f"  Kill Zones : {', '.join(SESSION_CONFIG['KILL_ZONES'].keys())}")
    print(f"  Indicators : ATR, RSI×2, MACD, EMA×6, BB, ADX, VWAP, Stoch, CCI, WillR")

    print(f"\n  ── 📋 Symbol Table (Active Symbols) ─────────────────────────────────────")
    active_syms = get_active_symbols()
    # Group by category
    cats: Dict[str, List[str]] = {}
    for sym in active_syms:
        cat = ALL_SYMBOLS.get(sym, {}).get("category", "other")
        cats.setdefault(cat, []).append(sym)
    for cat, symlist in sorted(cats.items()):
        print(f"  {cat:16}: {', '.join(symlist[:8])}" +
              (f" ... (+{len(symlist)-8})" if len(symlist) > 8 else ""))

    print(f"\n  ── 💵 P&L Examples ───────────────────────────────────────────────────────")
    print_pnl_examples()

    print(f"\n  ── 📦 Lot Size Examples (Risk 1%) ───────────────────────────────────────")
    print_lot_examples()

    print(f"\n  ── ✅ Validation ─────────────────────────────────────────────────────────")
    ok, issues = startup_checklist()
    crit = [i for i in issues if i.startswith("❌")]
    warn = [i for i in issues if i.startswith("⚠️")]
    if not issues:
        print("  ✅ Validation imepita kabisa — mfumo uko tayari 100%!")
    else:
        if crit:
            print(f"  ❌ Makosa {len(crit)} yaliyopatikana:")
            for e in crit:
                print(f"     {e}")
        if warn:
            print(f"  ⚠️  Maonyo {len(warn)}:")
            for w in warn:
                print(f"     {w}")
        if ok and not crit:
            print("  ✅ Maonyo tu — mfumo unaweza kuanza (angalia maonyo kwanza)")

    print(f"\n{'═' * 82}")
    print(f"  ✅  CONFIG.py v{VERSION} imepakiwa vizuri!")
    print(f"  📊  ACCOUNT = {ACCOUNT} → {get_account_selector_label()}")
    print(f"  {'⚡ LIVE_MODE=True — Biashara za kweli!' if LIVE_MODE else '📄 LIVE_MODE=False — Demo/Paper (salama)'}")
    print(f"  🔔  Telegram: {'ON ✅' if TELEGRAM_CONFIG['ENABLED'] else 'OFF ⚪ (weka TELEGRAM_TOKEN + CHAT_ID)'}")
    print(f"  📡  Symbols: {_TOTAL_COUNT} katika DB | {s['active_symbols']} zinafanya kazi sasa")
    print(f"  🌉  Bridge: Exness:{BRIDGE_CONFIG['EXNESS_MT5']['data_in']} "
          f"Deriv:{BRIDGE_CONFIG['DERIV_MT5']['data_in']} "
          f"MT4:{BRIDGE_CONFIG['DERIV_MT4']['data_in']}")
    print("═" * 82 + "\n")
