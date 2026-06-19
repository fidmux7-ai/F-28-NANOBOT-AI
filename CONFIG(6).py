#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
╔══════════════════════════════════════════════════════════════════════════════╗
║                                                                              ║
║   ███╗   ██╗ █████╗ ███╗   ██╗ ██████╗ ██████╗  ██████╗ ████████╗           ║
║   ████╗  ██║██╔══██╗████╗  ██║██╔═══██╗██╔══██╗██╔═══██╗╚══██╔══╝           ║
║   ██╔██╗ ██║███████║██╔██╗ ██║██║   ██║██████╔╝██║   ██║   ██║              ║
║   ██║╚██╗██║██╔══██║██║╚██╗██║██║   ██║██╔══██╗██║   ██║   ██║              ║
║   ██║ ╚████║██║  ██║██║ ╚████║╚██████╔╝██████╔╝╚██████╔╝   ██║              ║
║   ╚═╝  ╚═══╝╚═╝  ╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═════╝  ╚═════╝   ╚═╝              ║
║                                                                              ║
║  🤖  NANOBOT AI — INSTITUTIONAL TRADING ENGINE  v15.0.0                     ║
║  ⚡  CONFIG.PY — MIPANGILIO KUU KAMILI YA MFUMO WOTE                         ║
║  🗓️  2026 | Dual-Broker | MT5×2 + MT4×1 | Bridge | Telegram | FXStreet     ║
║                                                                              ║
╠══════════════════════════════════════════════════════════════════════════════╣
║                                                                              ║
║  MABORESHO MAKUU v15.0.0 (ULTIMATE EDITION):                                 ║
║  ─────────────────────────────────────────────────────────────────────────  ║
║  ✅ SYMBOLS 80+   — Forex majors/minors/exotics, Metals, Energy,            ║
║                     Indices, Crypto, Synthetic (Deriv exclusive)            ║
║  ✅ ACCOUNTS 3    — Exness MT5 | Deriv MT5 | MT4 Universal                  ║
║  ✅ BRIDGE CONFIG — ZeroMQ ports kamili kwa MT5 na MT4                      ║
║  ✅ TELEGRAM ONLY — Alerts za hali ya juu, templates nzuri za kuvutia       ║
║  ✅ FXSTREET NEWS — Habari za real-time (badala ya APIs za nje)             ║
║  ✅ RISK ENGINE   — 15-layer protection ya kitaasisi                        ║
║  ✅ LOT SIZING v5 — Kelly + Fixed Fractional + ATR + Confluence             ║
║  ✅ ICT/SMC FULL  — OB, FVG, BPR, MSS, CHoCH, AMD, Wyckoff                 ║
║  ✅ SESSION IQ    — Kill zones, Silver Bullet, AMD cycle                    ║
║  ✅ VOLATILITY    — 8 regimes, ATR percentile kwa kila symbol               ║
║  ✅ CORRELATION   — Matrix kamili 80+ symbols                               ║
║  ✅ MAGIC NUMS    — Systematic: broker × symbol × mode                      ║
║  ✅ COMPUTE FNS   — P&L, pips, lots, SL/TP, margin, equity scaling         ║
║  ✅ VALIDATION    — Startup checklist 30+ checks                            ║
║  ✅ MERGED        — config.py + CONFIG_1..5 + CONFIG_EXECUTORS kamili       ║
║                                                                              ║
╠══════════════════════════════════════════════════════════════════════════════╣
║                                                                              ║
║  JINSI YA KUTUMIA (HATUA 4):                                                 ║
║  1. Weka credentials za accounts: LOGIN, PASSWORD, SERVER                   ║
║  2. Weka Telegram token: TELEGRAM_CONFIG["BOT_TOKEN"] + "CHAT_ID"          ║
║  3. LIVE_MODE = False kwanza (demo) → wiki 2 → LIVE_MODE = True            ║
║  4. Endesha: python CONFIG.py → angalia validation                          ║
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
from typing import Any, Dict, FrozenSet, List, Optional, Set, Tuple, Union

# ─────────────────────────────────────────────────────────────────────────────
# PYTHON VERSION CHECK
# ─────────────────────────────────────────────────────────────────────────────
_MIN_PY = (3, 9)
if sys.version_info < _MIN_PY:
    raise RuntimeError(
        f"NanoBot v15 inahitaji Python {_MIN_PY[0]}.{_MIN_PY[1]}+. "
        f"Una {sys.version_info.major}.{sys.version_info.minor}."
    )

# ══════════════════════════════════════════════════════════════════════════════
# §1 ║ MFUMO — OPERATIONAL MODE
# ══════════════════════════════════════════════════════════════════════════════
#
#  KANUNI YA USALAMA — Fuata hatua hizi:
#  ──────────────────────────────────────
#  Hatua 1: LIVE_MODE=False  PAPER_TRADING=True   → Simulation kamili
#  Hatua 2: LIVE_MODE=False  PAPER_TRADING=False  → Demo account halisi
#  Hatua 3: LIVE_MODE=True   IS_DEMO=True          → Live terminal, demo funds
#  Hatua 4: LIVE_MODE=True   IS_DEMO=False         → ⚠️ PESA HALISI!
#
# ══════════════════════════════════════════════════════════════════════════════

VERSION         : str  = "15.0.0"
ENGINE_NAME     : str  = "NanoBot AI Institutional Engine"
BUILD_DATE      : str  = "2026"
AUTHOR          : str  = "NanoBot AI Core Team"

LIVE_MODE       : bool = False   # ⚠️  False = salama | True = pesa halisi
PAPER_TRADING   : bool = True    # True = simulation (hakuna orders)
BACKTEST_MODE   : bool = False   # True = historia tu
DEBUG_MODE      : bool = False   # True = log kina zaidi

# ══════════════════════════════════════════════════════════════════════════════
# §2 ║ ACCOUNT SELECTOR — SWICHI KUU
# ══════════════════════════════════════════════════════════════════════════════
#
#  ┌──────────────────────────────────────────────────────────────┐
#  │              📊 ACCOUNT SELECTOR                             │
#  │                                                              │
#  │  ACCOUNT = 0  →  Exness MT5 peke yake   (ACCOUNT_1)        │
#  │  ACCOUNT = 1  →  Deriv  MT5 peke yake   (ACCOUNT_2)        │
#  │  ACCOUNT = 2  →  Wote:  Exness + Deriv  (ACCOUNT_1 + 2)    │
#  │                                                              │
#  │  MT4_ENABLED = True  → Ongeza ACCOUNT_3 (MT4 universal)    │
#  └──────────────────────────────────────────────────────────────┘
#
# ══════════════════════════════════════════════════════════════════════════════

ACCOUNT     : int  = 0      # 0=Exness | 1=Deriv | 2=Wote
MT5_ENABLED : bool = True   # MetaTrader 5 enabled
MT4_ENABLED : bool = False  # MetaTrader 4 enabled (bridge)

# ══════════════════════════════════════════════════════════════════════════════
# §3 ║ ACCOUNT_1 — EXNESS BROKER (MetaTrader 5)
# ══════════════════════════════════════════════════════════════════════════════
#
#  JINSI YA KUPATA CREDENTIALS:
#  ──────────────────────────────
#  1. Ingia https://www.exness.com
#  2. My Accounts → MT5 Accounts → angalia Login na Server
#  3. Password: ile uliyoweka ukiunda akaunti
#
#  SERVERS ZA EXNESS:
#    Demo:  Exness-MT5Trial  |  Exness-MT5Trial4
#    Live:  Exness-MT5Real   |  Exness-MT5Real4  |  Exness-MT5Real8
#
#  JINSI YA KUWEKA CREDENTIALS (njia mbili):
#  Njia SALAMA → Environment variables (inayopendekezwa):
#    Windows: set EXNESS_LOGIN=12345678
#    Linux  : export EXNESS_LOGIN=12345678
#  Njia ya haraka → Badilisha moja kwa moja hapa chini
#
# ══════════════════════════════════════════════════════════════════════════════

def _int(v: str, d: int = 0) -> int:
    """Badilisha string → int kwa usalama."""
    try:    return int(str(v).strip())
    except: return d

ACCOUNT_1: Dict[str, Any] = {

    # ── 🔴 Swichi ────────────────────────────────────────────────────────────
    "ENABLED"           : True,           # True = ON | False = OFF kabisa

    # ── 🏦 Platform ──────────────────────────────────────────────────────────
    "PLATFORM"          : "MT5",
    "BROKER"            : "EXNESS",
    "BRIDGE_TYPE"       : "MT5",          # "MT5" = moja kwa moja via MetaTrader5 lib

    # ── 🔑 MT5 CREDENTIALS — Weka hapa au kwa environment variables ──────────
    "LOGIN"             : _int(os.getenv("EXNESS_LOGIN",    "0")),
    "PASSWORD"          : os.getenv("EXNESS_PASSWORD",      ""),
    "SERVER"            : os.getenv("EXNESS_SERVER",         "Exness-MT5Real4"),

    # ── ⚙️  Aina ya Akaunti ───────────────────────────────────────────────────
    "IS_DEMO"           : True,           # True = Demo | False = Live
    "ACCOUNT_TYPE"      : "Standard",     # Standard | Raw Spread | Pro | Zero
    "CURRENCY"          : "USD",
    "LEVERAGE"          : "1:2000",

    # ── 🔌 Mipangilio ya Muunganisho ─────────────────────────────────────────
    "TIMEOUT_SEC"       : 30,
    "RETRY_MAX"         : 5,
    "RETRY_DELAY_SEC"   : 3.0,
    "RECONNECT_DELAY"   : 10.0,
    "HEARTBEAT_SEC"     : 60,
    "MT5_PATH"          : os.getenv("EXNESS_MT5_PATH", ""),  # Wazi = auto-detect

    # ── 🌉 ZeroMQ Bridge Ports ───────────────────────────────────────────────
    "BRIDGE_PORTS"      : {
        "data_in"    : 32768,    # PUSH — EA → Python (OHLCV, ticks)
        "cmd_out"    : 32769,    # PULL — Python → EA (commands)
        "signal"     : 32770,    # PUB  — Python broadcast
        "rpc"        : 32771,    # REP  — Status queries
    },

    # ── 📊 Vikwazo vya Positions ─────────────────────────────────────────────
    "MAX_POSITIONS_TOTAL"       : 21,     # Max positions kwa wakati mmoja
    "MAX_POSITIONS_PER_SYMBOL"  : 3,
    "MAX_DAILY_LOSS_PCT"        : 0.05,   # 5% hasara ya siku → simama
    "MAX_DRAWDOWN_PCT"          : 0.15,   # 15% drawdown → simama kabisa
    "DAILY_PROFIT_TARGET_PCT"   : 0.05,   # 5% faida → simama (hiari)

    # ── 📈 Symbols za Exness ─────────────────────────────────────────────────
    # Forex Majors
    "SYMBOLS_FOREX_MAJOR" : ["EURUSDm","GBPUSDm","USDJPYm","USDCHFm",
                              "AUDUSDm","NZDUSDm","USDCADm"],
    # Forex Minors
    "SYMBOLS_FOREX_MINOR" : ["EURGBPm","EURJPYm","GBPJPYm","AUDJPYm",
                              "EURAUDm","GBPAUDm","EURCADm","GBPCADm",
                              "CHFJPYm","NZDJPYm","EURCHFm","GBPCHFm"],
    # Metals / Commodities
    "SYMBOLS_METALS"      : ["XAUUSDm","XAGUSDm"],
    # Energy
    "SYMBOLS_ENERGY"      : ["USOILm","UKOILm"],
    # Indices
    "SYMBOLS_INDICES"     : ["USTECHm","US30m","SPX500m","UK100m","GER40m",
                              "FRA40m","JP225m","AUS200m","HK50m"],
    # Crypto
    "SYMBOLS_CRYPTO"      : ["BTCUSDm","ETHUSDm","LTCUSDm","XRPUSDm"],

    "NOTES" : (
        "Exness MT5 — Symbols zote zina 'm' mwishoni. "
        "Bridge: ZeroMQ ports 32768-32771."
    ),
}

# ══════════════════════════════════════════════════════════════════════════════
# §4 ║ ACCOUNT_2 — DERIV BROKER (MetaTrader 5)
# ══════════════════════════════════════════════════════════════════════════════
#
#  JINSI YA KUPATA CREDENTIALS:
#  ──────────────────────────────
#  1. Ingia https://app.deriv.com
#  2. Settings → MT5 Accounts → angalia credentials
#  3. Server: Deriv-Server (live) | Deriv-Demo (demo)
#
#  SERVERS ZA DERIV MT5:
#    Demo:  Deriv-Demo
#    Live:  Deriv-Server  |  DerivLimited-Server
#
# ══════════════════════════════════════════════════════════════════════════════

ACCOUNT_2: Dict[str, Any] = {

    # ── 🔴 Swichi ────────────────────────────────────────────────────────────
    "ENABLED"           : True,

    # ── 🏦 Platform ──────────────────────────────────────────────────────────
    "PLATFORM"          : "MT5",
    "BROKER"            : "DERIV",
    "BRIDGE_TYPE"       : "MT5",

    # ── 🔑 MT5 CREDENTIALS ───────────────────────────────────────────────────
    "LOGIN"             : _int(os.getenv("DERIV_MT5_LOGIN",    "0")),
    "PASSWORD"          : os.getenv("DERIV_MT5_PASSWORD",      ""),
    "SERVER"            : os.getenv("DERIV_MT5_SERVER",         "Deriv-Server"),

    # ── ⚙️  Aina ya Akaunti ───────────────────────────────────────────────────
    "IS_DEMO"           : True,
    "ACCOUNT_TYPE"      : "Financial",    # Financial | Synthetic
    "CURRENCY"          : "USD",
    "LEVERAGE"          : "1:1000",

    # ── 🔌 Mipangilio ya Muunganisho ─────────────────────────────────────────
    "TIMEOUT_SEC"       : 30,
    "RETRY_MAX"         : 5,
    "RETRY_DELAY_SEC"   : 3.0,
    "RECONNECT_DELAY"   : 10.0,
    "HEARTBEAT_SEC"     : 60,
    "MT5_PATH"          : os.getenv("DERIV_MT5_PATH", ""),

    # ── 🌉 ZeroMQ Bridge Ports (+10 from Exness) ─────────────────────────────
    "BRIDGE_PORTS"      : {
        "data_in"    : 32778,    # PUSH — EA → Python
        "cmd_out"    : 32779,    # PULL — Python → EA
        "signal"     : 32780,    # PUB
        "rpc"        : 32781,    # REP
    },

    # ── 📊 Vikwazo ───────────────────────────────────────────────────────────
    "MAX_POSITIONS_TOTAL"       : 30,
    "MAX_POSITIONS_PER_SYMBOL"  : 3,
    "MAX_DAILY_LOSS_PCT"        : 0.05,
    "MAX_DRAWDOWN_PCT"          : 0.15,
    "DAILY_PROFIT_TARGET_PCT"   : 0.05,

    # ── 📈 Symbols za Deriv MT5 ───────────────────────────────────────────────
    # Forex Majors (bila 'm')
    "SYMBOLS_FOREX_MAJOR" : ["EURUSD","GBPUSD","USDJPY","USDCHF",
                              "AUDUSD","NZDUSD","USDCAD"],
    # Forex Minors
    "SYMBOLS_FOREX_MINOR" : ["EURGBP","EURJPY","GBPJPY","AUDJPY",
                              "EURAUD","GBPAUD","EURCAD"],
    # Metals / Commodities
    "SYMBOLS_METALS"      : ["XAUUSD","XAGUSD"],
    # Energy
    "SYMBOLS_ENERGY"      : ["USOil","UKOil"],
    # Indices
    "SYMBOLS_INDICES"     : ["USTECH","US30","SPX500","UK100","GER40"],
    # Crypto
    "SYMBOLS_CRYPTO"      : ["BTCUSD","ETHUSD"],
    # Synthetic Indices — KIPEKEE KWA DERIV PEKE YAKE!
    "SYMBOLS_SYNTHETIC"   : [
        # Volatility Indices
        "Volatility 10 Index",
        "Volatility 25 Index",
        "Volatility 50 Index",
        "Volatility 75 Index",
        "Volatility 100 Index",
        "Volatility 150 Index",
        "Volatility 250 Index",
        # Volatility 1s
        "Volatility 10 (1s) Index",
        "Volatility 25 (1s) Index",
        "Volatility 50 (1s) Index",
        "Volatility 75 (1s) Index",
        "Volatility 100 (1s) Index",
        # Crash / Boom Indices
        "Crash 300 Index",
        "Crash 500 Index",
        "Crash 1000 Index",
        "Boom 300 Index",
        "Boom 500 Index",
        "Boom 1000 Index",
        # Range Break
        "Range Break 100 Index",
        "Range Break 200 Index",
        # Step Index
        "Step Index",
        # Jump Indices
        "Jump 10 Index",
        "Jump 25 Index",
        "Jump 50 Index",
        "Jump 75 Index",
        "Jump 100 Index",
        # DEX
        "DEX 600 UP Index",
        "DEX 600 DOWN Index",
        "DEX 900 UP Index",
        "DEX 900 DOWN Index",
    ],

    # Deriv WebSocket Symbol Map (MT5 name → WS API name)
    "WS_SYMBOL_MAP"     : {
        "Volatility 10 Index"     : "R_10",
        "Volatility 25 Index"     : "R_25",
        "Volatility 50 Index"     : "R_50",
        "Volatility 75 Index"     : "R_75",
        "Volatility 100 Index"    : "R_100",
        "Volatility 150 Index"    : "R_150",
        "Volatility 250 Index"    : "R_250",
        "Volatility 10 (1s) Index": "1HZ10V",
        "Volatility 25 (1s) Index": "1HZ25V",
        "Volatility 50 (1s) Index": "1HZ50V",
        "Volatility 75 (1s) Index": "1HZ75V",
        "Volatility 100 (1s) Index":"1HZ100V",
        "Crash 300 Index"         : "CRASH300N",
        "Crash 500 Index"         : "CRASH500",
        "Crash 1000 Index"        : "CRASH1000",
        "Boom 300 Index"          : "BOOM300N",
        "Boom 500 Index"          : "BOOM500",
        "Boom 1000 Index"         : "BOOM1000",
        "Range Break 100 Index"   : "RBREAKEVEN100N",
        "Range Break 200 Index"   : "RBREAKEVEN200N",
        "Step Index"              : "STPIDX",
        "Jump 10 Index"           : "JD10",
        "Jump 25 Index"           : "JD25",
        "Jump 50 Index"           : "JD50",
        "Jump 75 Index"           : "JD75",
        "Jump 100 Index"          : "JD100",
        "XAUUSD"                  : "frxXAUUSD",
        "BTCUSD"                  : "cryBTCUSD",
        "ETHUSD"                  : "cryETHUSD",
        "EURUSD"                  : "frxEURUSD",
        "GBPUSD"                  : "frxGBPUSD",
        "USDJPY"                  : "frxUSDJPY",
        "USTECH"                  : "OTC_NDX",
        "US30"                    : "OTC_DJI",
        "USOil"                   : "OTC_USOIL",
    },

    "NOTES" : "Deriv MT5 — Forex, Metals, Indices, Crypto + Synthetic (kipekee).",
}

# ══════════════════════════════════════════════════════════════════════════════
# §5 ║ ACCOUNT_3 — MT4 UNIVERSAL (Broker Yoyote)
# ══════════════════════════════════════════════════════════════════════════════
#
#  ⚠️  MT4 inahitaji ZeroMQ Bridge kuwa tayari:
#     1. libzmq.dll + mql4zmq.dll → MT4\MQL4\Libraries\
#     2. NanoBot_EA_MT4.mq4 → MT4\MQL4\Experts\
#     3. Wezesha "Allow DLL imports"
#
#  AKAUNTI INAWEZA KUWA YA:
#    ✅ Exness MT4
#    ✅ Deriv MT4
#    ✅ IC Markets MT4
#    ✅ FBS, XM, HotForex, Pepperstone, au broker yoyote
#
#  KWA MT4 UNAHITAJI TU: LOGIN + PASSWORD + SERVER
#
# ══════════════════════════════════════════════════════════════════════════════

ACCOUNT_3: Dict[str, Any] = {

    # ── 🔴 Swichi ────────────────────────────────────────────────────────────
    "ENABLED"           : False,          # OFF kwa default — washa kama unahitaji

    # ── 🏦 Platform ──────────────────────────────────────────────────────────
    "PLATFORM"          : "MT4",
    "BROKER"            : "AUTO",         # AUTO = EA inagundua yenyewe
    "BRIDGE_TYPE"       : "MT4_ZMQ",      # MT4 kupitia ZeroMQ bridge

    # ── 🔑 MT4 CREDENTIALS (Weka LOGIN, PASSWORD, SERVER tu!) ────────────────
    "LOGIN"             : _int(os.getenv("MT4_LOGIN",    "0")),
    "PASSWORD"          : os.getenv("MT4_PASSWORD",      ""),
    "SERVER"            : os.getenv("MT4_SERVER",         ""),

    # ── ⚙️  Akaunti ───────────────────────────────────────────────────────────
    "IS_DEMO"           : True,
    "CURRENCY"          : "USD",
    "ACCOUNT_LABEL"     : os.getenv("MT4_ACCOUNT_LABEL", "MT4_ACCOUNT"),

    # ── 🌉 ZeroMQ Bridge Ports (+20 from Exness) ─────────────────────────────
    "BRIDGE_PORTS"      : {
        "data_in"    : 32788,    # PUSH — EA → Python
        "cmd_out"    : 32789,    # PULL — Python → EA
        "signal"     : 32790,    # PUB
        "rpc"        : 32791,    # REP
    },

    # ── ⚙️  Bridge Settings ───────────────────────────────────────────────────
    "BRIDGE_HOST"       : "localhost",
    "BRIDGE_TIMEOUT"    : 10,
    "HEARTBEAT_SEC"     : 10,

    # ── 📊 Vikwazo ───────────────────────────────────────────────────────────
    "MAX_POSITIONS_TOTAL"       : 10,
    "MAX_POSITIONS_PER_SYMBOL"  : 2,
    "MAX_DAILY_LOSS_PCT"        : 0.05,
    "MAX_DRAWDOWN_PCT"          : 0.15,

    # ── 📈 Symbols (zinazopatikana kwa MT4 — inategemea broker) ──────────────
    "SYMBOLS"           : [
        "XAUUSD","EURUSD","GBPUSD","USDJPY","USDCHF",
        "AUDUSD","NZDUSD","USDCAD","EURGBP","EURJPY",
        "GBPJPY","BTCUSD","ETHUSD","US30","USTECH",
    ],

    "NOTES" : (
        "MT4 Universal — broker yoyote. "
        "Bridge: ZeroMQ ports 32788-32791. "
        "Weka LOGIN + PASSWORD + SERVER tu."
    ),
}

# ══════════════════════════════════════════════════════════════════════════════
# §6 ║ ACCOUNT HELPER FUNCTIONS
# ══════════════════════════════════════════════════════════════════════════════

def get_active_accounts() -> List[Dict[str, Any]]:
    """Rudisha accounts zinazofanya kazi kulingana na ACCOUNT selector."""
    active: List[Dict[str, Any]] = []
    if ACCOUNT == 0:
        if ACCOUNT_1["ENABLED"]: active.append(ACCOUNT_1)
    elif ACCOUNT == 1:
        if ACCOUNT_2["ENABLED"]: active.append(ACCOUNT_2)
    elif ACCOUNT == 2:
        if ACCOUNT_1["ENABLED"]: active.append(ACCOUNT_1)
        if ACCOUNT_2["ENABLED"]: active.append(ACCOUNT_2)
    if MT4_ENABLED and ACCOUNT_3["ENABLED"]:
        active.append(ACCOUNT_3)
    return active

def get_account_by_broker(broker: str) -> Optional[Dict[str, Any]]:
    """Pata account ya broker maalum."""
    broker_up = broker.upper()
    for acct in [ACCOUNT_1, ACCOUNT_2, ACCOUNT_3]:
        if acct.get("BROKER", "").upper() == broker_up and acct["ENABLED"]:
            return acct
    return None

def get_account_label(acct: Dict[str, Any]) -> str:
    """Pata jina fupi la account."""
    broker   = acct.get("BROKER", "UNKNOWN")
    platform = acct.get("PLATFORM", "MT5")
    return f"{broker}_{platform}"

def get_account_selector_label() -> str:
    labels = {0: "EXNESS MT5", 1: "DERIV MT5", 2: "EXNESS + DERIV MT5"}
    base = labels.get(ACCOUNT, f"ACCOUNT={ACCOUNT}")
    if MT4_ENABLED and ACCOUNT_3["ENABLED"]:
        base += f" + MT4({ACCOUNT_3.get('BROKER','ANY')})"
    return base

def get_bridge_ports(broker: str = "EXNESS") -> Dict[str, int]:
    """Pata ZeroMQ ports kwa broker maalum."""
    acct = get_account_by_broker(broker) or ACCOUNT_1
    return acct.get("BRIDGE_PORTS", ACCOUNT_1["BRIDGE_PORTS"])

# ══════════════════════════════════════════════════════════════════════════════
# §7 ║ SARAKA NA FAILI
# ══════════════════════════════════════════════════════════════════════════════

def _safe_dir(path: str) -> str:
    """Unda saraka kwa usalama — fallback /tmp kama haki hazipo."""
    try:
        os.makedirs(path, exist_ok=True)
        test = os.path.join(path, ".write_test")
        with open(test, "w") as f: f.write("ok")
        os.remove(test)
        return path
    except Exception:
        fb = os.path.join("/tmp", "nanobot", os.path.basename(path))
        try: os.makedirs(fb, exist_ok=True)
        except Exception: pass
        return fb

def _base_dir() -> str:
    env = os.getenv("NANOBOT_BASE_DIR", "")
    if env and os.path.isdir(env): return env
    try:    return os.path.dirname(os.path.abspath(__file__))
    except: return os.getcwd()

BASE_DIR    = _base_dir()
LOGS_DIR    = _safe_dir(os.path.join(BASE_DIR, "logs"))
DATA_DIR    = _safe_dir(os.path.join(BASE_DIR, "data"))
MODELS_DIR  = _safe_dir(os.path.join(BASE_DIR, "models"))
STATE_DIR   = _safe_dir(os.path.join(BASE_DIR, "state"))
REPORTS_DIR = _safe_dir(os.path.join(BASE_DIR, "reports"))
CACHE_DIR   = _safe_dir(os.path.join(BASE_DIR, "cache"))
DB_DIR      = _safe_dir(os.path.join(BASE_DIR, "db"))
BACKTEST_DIR= _safe_dir(os.path.join(BASE_DIR, "backtest_results"))
EXPORTS_DIR = _safe_dir(os.path.join(BASE_DIR, "exports"))

MAIN_LOG_FILE   = os.path.join(LOGS_DIR,    "nanobot.log")
ERROR_LOG_FILE  = os.path.join(LOGS_DIR,    "errors.log")
TRADE_LOG_CSV   = os.path.join(LOGS_DIR,    "trades.csv")
STATE_FILE      = os.path.join(STATE_DIR,   "bot_state.json")
LEARNING_DB     = os.path.join(DB_DIR,      "learning.db")
JOURNAL_DB      = os.path.join(DB_DIR,      "journal.db")
EQUITY_LOG      = os.path.join(DATA_DIR,    "equity_curve.json")
PERFORMANCE_FILE= os.path.join(DATA_DIR,    "performance.json")
DAILY_REPORT    = os.path.join(REPORTS_DIR, "daily_report.json")
CONFIG_SNAPSHOT = os.path.join(STATE_DIR,   "config_snapshot.json")

# ══════════════════════════════════════════════════════════════════════════════
# §8 ║ TELEGRAM CONFIG — ALERTS ZA HALI YA JUU (TU TELEGRAM)
# ══════════════════════════════════════════════════════════════════════════════
#
#  JINSI YA KUPATA BOT_TOKEN:
#    1. Fungua Telegram → tafuta @BotFather
#    2. /newbot → weka jina → pata token
#    3. Kwa CHAT_ID: tafuta @userinfobot → tuma /start → pata ID yako
#
#  JINSI YA KUWEKA KWA USALAMA:
#    export TELEGRAM_BOT_TOKEN="1234567890:ABCdefGHI..."
#    export TELEGRAM_CHAT_ID="-1001234567890"
#
# ══════════════════════════════════════════════════════════════════════════════

TELEGRAM_CONFIG: Dict[str, Any] = {

    # ── 🔴 Swichi ─────────────────────────────────────────────────────────────
    "ENABLED"               : True,

    # ── 🔑 Credentials ───────────────────────────────────────────────────────
    "BOT_TOKEN"             : os.getenv("TELEGRAM_BOT_TOKEN", ""),
    "CHAT_ID"               : os.getenv("TELEGRAM_CHAT_ID",   ""),
    "BACKUP_CHAT_ID"        : os.getenv("TELEGRAM_BACKUP_CHAT_ID", ""),

    # ── ⚙️  Mipangilio ────────────────────────────────────────────────────────
    "PARSE_MODE"            : "HTML",         # HTML | Markdown
    "DISABLE_PREVIEW"       : True,
    "TIMEOUT_SEC"           : 10,
    "RETRY_MAX"             : 3,
    "RETRY_DELAY_SEC"       : 2.0,
    "MAX_MSG_LENGTH"        : 4096,

    # ── 📢 Aina za Arifa (True = tuma, False = puuza) ─────────────────────────
    "SEND_SIGNAL_OPEN"      : True,     # Signal mpya imefunguliwa
    "SEND_SIGNAL_CLOSE"     : True,     # Signal imefungwa
    "SEND_PARTIAL_CLOSE"    : True,     # Partial close (TP1/TP2)
    "SEND_BREAKEVEN"        : True,     # SL → breakeven
    "SEND_TRAILING_UPDATE"  : False,    # Kila trailing stop update
    "SEND_DAILY_SUMMARY"    : True,     # Ripoti ya kila siku
    "SEND_WEEKLY_SUMMARY"   : True,     # Ripoti ya wiki
    "SEND_ERROR_ALERTS"     : True,     # Makosa ya mfumo
    "SEND_SYSTEM_STATUS"    : True,     # Hali ya mfumo (kuanza/kusimama)
    "SEND_DAILY_LOSS_ALERT" : True,     # Onyo la daily loss limit
    "SEND_HIGH_IMPACT_NEWS" : True,     # Habari za nguvu kubwa (FXStreet)
    "SEND_ACCOUNT_UPDATE"   : True,     # Balance/equity updates
    "SEND_CONNECTION_ALERT" : True,     # Muunganisho umevunjika/kurejea
    "SEND_KILL_ZONE_ALERT"  : False,    # Arifa ya kill zone kuanza

    # ── ⏰ Ratiba ya Ripoti ────────────────────────────────────────────────────
    "DAILY_SUMMARY_TIME_UTC": "21:00",  # Wakati wa ripoti ya kila siku
    "WEEKLY_SUMMARY_DAY"    : "Sunday", # Siku ya ripoti ya wiki

    # ── 🎨 Emoji za Status ────────────────────────────────────────────────────
    "EMOJI" : {
        "BUY"       : "🟢",   "SELL"     : "🔴",
        "WIN"       : "✅",   "LOSS"     : "❌",
        "BE"        : "🔒",   "PARTIAL"  : "📊",
        "ALERT"     : "🚨",   "INFO"     : "ℹ️",
        "ROCKET"    : "🚀",   "MONEY"    : "💰",
        "CHART"     : "📈",   "DOWN"     : "📉",
        "CLOCK"     : "⏰",   "FIRE"     : "🔥",
        "GOLD"      : "🥇",   "SHIELD"   : "🛡️",
        "BOT"       : "🤖",   "NEWS"     : "📰",
        "WARNING"   : "⚠️",   "STAR"     : "⭐",
        "DIAMOND"   : "💎",   "THUNDER"  : "⚡",
        "TARGET"    : "🎯",   "TROPHY"   : "🏆",
        "LOCK"      : "🔐",   "KEY"      : "🔑",
    },
}

# ── Telegram Message Templates ─────────────────────────────────────────────────
TELEGRAM_TEMPLATES: Dict[str, str] = {

    # ── Signal Imefunguliwa ───────────────────────────────────────────────────
    "SIGNAL_OPEN": (
        "╔══════════════════════════════╗\n"
        "║  🤖 <b>NANOBOT AI SIGNAL</b>        ║\n"
        "╚══════════════════════════════╝\n\n"
        "{DIR_EMOJI}  <b>{DIRECTION}</b> — <b>{SYMBOL}</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "📌 <b>Entry</b>   : <code>{ENTRY}</code>\n"
        "🛑 <b>Stop Loss</b>: <code>{SL}</code>  (<i>{SL_PIPS}p</i>)\n"
        "🎯 <b>TP 1</b>    : <code>{TP1}</code>  (<i>{TP1_PIPS}p</i>)\n"
        "🎯 <b>TP 2</b>    : <code>{TP2}</code>  (<i>{TP2_PIPS}p</i>)\n"
        "🎯 <b>TP 3</b>    : <code>{TP3}</code>  (<i>{TP3_PIPS}p</i>)\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "📦 <b>Lot</b>     : <code>{LOT}</code>  |  R:R = <b>{RR}</b>\n"
        "🏦 <b>Broker</b>  : {BROKER}  |  {ACCOUNT_TYPE}\n"
        "⏱️  <b>TF</b>      : {TIMEFRAME}  |  🕐 {SESSION}\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "🧠 <b>Confluence</b>: {REASONS}\n"
        "📊 <b>Score</b>   : <b>{SCORE}/100</b>  |  "
        "🎯 Conf: <b>{CONFIDENCE}%</b>\n"
        "📡 <b>HTF Bias</b>: {HTF_BIAS}\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "⏰ {DATETIME} UTC  |  #NanoBot #AI\n"
        "🛡️  <i>Trade responsibly. DYOR.</i>"
    ),

    # ── Signal Imefungwa (Win) ────────────────────────────────────────────────
    "SIGNAL_CLOSE_WIN": (
        "╔══════════════════════════════╗\n"
        "║  ✅ <b>TRADE IMEFUNGWA — FAIDA</b>  ║\n"
        "╚══════════════════════════════╝\n\n"
        "💰 <b>{SYMBOL}</b> {DIRECTION} → <b>+{PNL_USD}$</b> "
        "(<i>+{PNL_PIPS}p</i>)\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "📌 Entry   : <code>{ENTRY}</code>\n"
        "📌 Close   : <code>{CLOSE_PRICE}</code>\n"
        "⏱️  Hold    : {HOLD_TIME}\n"
        "🏦 Broker  : {BROKER}\n"
        "📋 Sababu  : {CLOSE_REASON}\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "💼 Balance : <b>${BALANCE}</b>\n"
        "📊 Equity  : <b>${EQUITY}</b>\n"
        "⏰ {DATETIME} UTC"
    ),

    # ── Signal Imefungwa (Loss) ───────────────────────────────────────────────
    "SIGNAL_CLOSE_LOSS": (
        "╔══════════════════════════════╗\n"
        "║  ❌ <b>TRADE IMEFUNGWA — HASARA</b> ║\n"
        "╚══════════════════════════════╝\n\n"
        "📉 <b>{SYMBOL}</b> {DIRECTION} → <b>-{PNL_USD}$</b> "
        "(<i>-{PNL_PIPS}p</i>)\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "📌 Entry   : <code>{ENTRY}</code>\n"
        "📌 Close   : <code>{CLOSE_PRICE}</code>\n"
        "⏱️  Hold    : {HOLD_TIME}\n"
        "🏦 Broker  : {BROKER}\n"
        "📋 Sababu  : {CLOSE_REASON}\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "💼 Balance : <b>${BALANCE}</b>\n"
        "📊 Equity  : <b>${EQUITY}</b>\n"
        "⏰ {DATETIME} UTC"
    ),

    # ── Partial Close ─────────────────────────────────────────────────────────
    "PARTIAL_CLOSE": (
        "📊 <b>PARTIAL CLOSE — {SYMBOL}</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "TP{TP_LEVEL} ✅ imefikiwa!\n"
        "💰 Lot iliyofungwa : <code>{CLOSED_LOT}</code>\n"
        "💰 P/L             : <b>+{PNL_USD}$</b>\n"
        "📦 Lot iliyobaki   : <code>{REMAINING_LOT}</code>\n"
        "🔒 SL imesogezwa   : <code>{NEW_SL}</code>\n"
        "⏰ {DATETIME} UTC"
    ),

    # ── Breakeven ─────────────────────────────────────────────────────────────
    "BREAKEVEN": (
        "🔒 <b>BREAKEVEN — {SYMBOL}</b>\n"
        "SL imesogezwa → Entry <code>{ENTRY}</code>\n"
        "Capital ilindwa: <b>{PROTECTED_USD}$</b>\n"
        "⏰ {DATETIME} UTC"
    ),

    # ── Daily Summary ─────────────────────────────────────────────────────────
    "DAILY_SUMMARY": (
        "╔══════════════════════════════╗\n"
        "║  📊 <b>RIPOTI YA SIKU</b>            ║\n"
        "╚══════════════════════════════╝\n\n"
        "📅 <b>{DATE}</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "📈 Trades    : <b>{TOTAL_TRADES}</b> "
        "(✅ {WINS}W / ❌ {LOSSES}L / 🔒 {BE}BE)\n"
        "💰 P/L Leo   : <b>{DAILY_PNL}$</b>\n"
        "📊 Win Rate  : <b>{WIN_RATE}%</b>\n"
        "⚖️  Profit F  : <b>{PROFIT_FACTOR}</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "💼 Balance   : <b>${BALANCE}</b>\n"
        "📊 Equity    : <b>${EQUITY}</b>\n"
        "📉 Max DD    : <b>{MAX_DD}%</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "🏆 Symbol bora : <b>{BEST_SYMBOL}</b> (+{BEST_PNL}$)\n"
        "📅 Session bora: <b>{BEST_SESSION}</b>\n"
        "💡 Somo la leo : <i>{LESSON}</i>\n"
        "⏰ {DATETIME} UTC  |  #DailyReport"
    ),

    # ── Habari za FXStreet ───────────────────────────────────────────────────
    "NEWS_ALERT": (
        "📰 <b>HABARI ZA SOKO — {IMPACT} IMPACT</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "🌍 <b>{CURRENCY}</b> — {EVENT}\n"
        "⏰ Wakati : <code>{TIME} UTC</code>\n"
        "📊 Actual  : <b>{ACTUAL}</b>\n"
        "📊 Forecast: {FORECAST}\n"
        "📊 Previous: {PREVIOUS}\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "⚠️  <i>Tahadhari biashara wakati wa habari!</i>\n"
        "🔗 <a href='{URL}'>FXStreet →</a>"
    ),

    # ── System Status ─────────────────────────────────────────────────────────
    "SYSTEM_START": (
        "🤖 <b>NANOBOT AI IMEANZA</b> 🚀\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "✅ Accounts   : {ACCOUNTS}\n"
        "✅ Symbols    : {SYMBOL_COUNT}\n"
        "✅ Bridge     : {BRIDGE_STATUS}\n"
        "✅ Telegram   : Connected\n"
        "✅ FXStreet   : {NEWS_STATUS}\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "⏰ {DATETIME} UTC  |  v{VERSION}"
    ),

    # ── Error Alert ───────────────────────────────────────────────────────────
    "ERROR_ALERT": (
        "🚨 <b>NANOBOT ERROR</b> 🚨\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "❌ <b>{ERROR_TYPE}</b>\n"
        "<code>{ERROR_MSG}</code>\n"
        "📍 Context: {CONTEXT}\n"
        "⏰ {DATETIME} UTC"
    ),

    # ── Daily Loss Limit ──────────────────────────────────────────────────────
    "DAILY_LOSS_LIMIT": (
        "🚨 <b>DAILY LOSS LIMIT IMEFIKIWA!</b> 🚨\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "📉 Hasara ya leo  : <b>-{LOSS_USD}$ ({LOSS_PCT}%)</b>\n"
        "💼 Balance        : <b>${BALANCE}</b>\n"
        "🛑 <b>Biashara ZOTE zimesimama</b>\n"
        "⏰ {DATETIME} UTC\n"
        "⚠️  <i>Pumzika na tathmini mkakati wako.</i>"
    ),
}


# ══════════════════════════════════════════════════════════════════════════════
# §9 ║ FXSTREET NEWS CONFIG — HABARI ZA REAL-TIME
# ══════════════════════════════════════════════════════════════════════════════
#
#  FXStreet inatoa kalenda ya kiuchumi ya wakati halisi.
#  Hakuna API token inayohitajika — inatumia web scraping ya kawaida.
#
# ══════════════════════════════════════════════════════════════════════════════

FXSTREET_CONFIG: Dict[str, Any] = {
    "ENABLED"               : True,
    "BASE_URL"              : "https://www.fxstreet.com/economic-calendar",
    "CALENDAR_API_URL"      : "https://calendar.fxstreet.com/globalcalendarevents",
    "UPDATE_INTERVAL_MIN"   : 15,
    "PREFETCH_HOURS_AHEAD"  : 4,
    "CACHE_TTL_MIN"         : 10,
    "REQUEST_TIMEOUT_SEC"   : 15,
    "RETRY_MAX"             : 3,
    "USER_AGENT"            : (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),

    # Impact levels
    "HIGH_IMPACT_KEYWORDS"  : ["NFP","CPI","GDP","FOMC","Interest Rate",
                               "Employment","Unemployment","PCE","PMI",
                               "Inflation","Fed","ECB","BOE","BOJ","RBA",
                               "Nonfarm","Retail Sales","Trade Balance"],
    "IMPACT_LEVELS"         : {"HIGH":"🔴","MEDIUM":"🟡","LOW":"⚪"},
    "BLOCK_HIGH_IMPACT_MIN" : 30,     # Zuia biashara dakika 30 kabla/baada
    "BLOCK_MEDIUM_IMPACT_MIN": 10,
    "ALERT_BEFORE_MIN"      : 15,     # Tuma arifa dakika 15 kabla ya habari

    # Currencies za kufuatilia
    "WATCHED_CURRENCIES"    : ["USD","EUR","GBP","JPY","AUD","NZD","CAD",
                               "CHF","CNY","XAU"],

    # Ignore events za hizi
    "IGNORE_EVENTS"         : ["Holiday","Auction","Speech (Low)"],
}

# ══════════════════════════════════════════════════════════════════════════════
# §10 ║ EXNESS SYMBOLS DATABASE — Kamili na specs za kila symbol
# ══════════════════════════════════════════════════════════════════════════════

def _sym(
    display: str, category: str,
    pip: float, digits: int, contract: float, pv: float,
    min_lot: float, max_lot: float, step: float,
    spread_typ: float, spread_max: float,
    sl_pips: int, tp_pips: int,
    sl_atr: float = 1.2, tp_rr: float = 2.0,
    trailing: int = 0, breakeven: int = 0,
    is_jpy: bool = False, is_crypto: bool = False,
    is_synthetic: bool = False, is_commodity: bool = False,
    is_index: bool = False, is_energy: bool = False,
    confidence_min: float = 0.58, atr_typical: float = 0.0,
) -> Dict[str, Any]:
    """Builder function kwa symbol entry — fupi na safi."""
    return {
        "display_name"        : display,
        "broker"              : "EXNESS",
        "category"            : category,
        "pip_size"            : pip,
        "pip_digits"          : len(str(pip).rstrip("0").split(".")[-1]),
        "point_size"          : pip / 10,
        "digits"              : digits,
        "contract_size"       : contract,
        "pip_value_per_lot"   : pv,
        "min_lot"             : min_lot,
        "max_lot"             : max_lot,
        "lot_step"            : step,
        "spread_typical_pips" : spread_typ,
        "spread_max_pips"     : spread_max,
        "default_sl_pips"     : sl_pips,
        "default_tp_pips"     : tp_pips,
        "sl_atr_multiplier"   : sl_atr,
        "tp_rr_ratio"         : tp_rr,
        "trailing_pips"       : trailing if trailing else sl_pips,
        "breakeven_pips"      : breakeven if breakeven else int(sl_pips * 0.5),
        "is_jpy_pair"         : is_jpy,
        "is_crypto"           : is_crypto,
        "is_synthetic"        : is_synthetic,
        "is_commodity"        : is_commodity,
        "is_index"            : is_index,
        "is_energy"           : is_energy,
        "confidence_min"      : confidence_min,
        "atr_typical"         : atr_typical if atr_typical else pip * sl_pips,
    }

EXNESS_SYMBOLS: Dict[str, Dict[str, Any]] = {

    # ── 🥇 METALS ─────────────────────────────────────────────────────────────
    "XAUUSDm": _sym("Gold / USD",          "metal",
        pip=0.1, digits=2, contract=100, pv=1.0,
        min_lot=0.001, max_lot=50.0, step=0.001,
        spread_typ=1.5, spread_max=8.0,
        sl_pips=150, tp_pips=300, sl_atr=1.2, tp_rr=2.0,
        trailing=100, breakeven=75, is_commodity=True,
        confidence_min=0.60, atr_typical=15.0),

    "XAGUSDm": _sym("Silver / USD",        "metal",
        pip=0.01, digits=3, contract=5000, pv=5.0,
        min_lot=0.001, max_lot=50.0, step=0.001,
        spread_typ=2.0, spread_max=10.0,
        sl_pips=200, tp_pips=400, sl_atr=1.5, tp_rr=2.0,
        is_commodity=True, confidence_min=0.60),

    # ── 💱 FOREX MAJORS ───────────────────────────────────────────────────────
    "EURUSDm": _sym("EUR / USD",           "forex_major",
        pip=0.0001, digits=5, contract=100000, pv=10.0,
        min_lot=0.001, max_lot=10.0, step=0.001,
        spread_typ=0.8, spread_max=4.0,
        sl_pips=80, tp_pips=160, sl_atr=1.2, tp_rr=2.0,
        trailing=60, breakeven=40, confidence_min=0.58),

    "GBPUSDm": _sym("GBP / USD",           "forex_major",
        pip=0.0001, digits=5, contract=100000, pv=10.0,
        min_lot=0.001, max_lot=10.0, step=0.001,
        spread_typ=1.2, spread_max=6.0,
        sl_pips=100, tp_pips=200, sl_atr=1.3, tp_rr=2.0,
        trailing=70, breakeven=50, confidence_min=0.58),

    "USDJPYm": _sym("USD / JPY",           "forex_major",
        pip=0.01, digits=3, contract=100000, pv=6.6,
        min_lot=0.001, max_lot=10.0, step=0.001,
        spread_typ=0.8, spread_max=4.0,
        sl_pips=80, tp_pips=160, sl_atr=1.2, tp_rr=2.0,
        is_jpy=True, confidence_min=0.58),

    "USDCHFm": _sym("USD / CHF",           "forex_major",
        pip=0.0001, digits=5, contract=100000, pv=11.0,
        min_lot=0.001, max_lot=10.0, step=0.001,
        spread_typ=1.0, spread_max=5.0,
        sl_pips=80, tp_pips=160, sl_atr=1.2, tp_rr=2.0,
        confidence_min=0.58),

    "AUDUSDm": _sym("AUD / USD",           "forex_major",
        pip=0.0001, digits=5, contract=100000, pv=10.0,
        min_lot=0.001, max_lot=10.0, step=0.001,
        spread_typ=0.9, spread_max=5.0,
        sl_pips=80, tp_pips=160, sl_atr=1.2, tp_rr=2.0,
        confidence_min=0.58),

    "NZDUSDm": _sym("NZD / USD",           "forex_major",
        pip=0.0001, digits=5, contract=100000, pv=10.0,
        min_lot=0.001, max_lot=10.0, step=0.001,
        spread_typ=1.2, spread_max=6.0,
        sl_pips=80, tp_pips=160, sl_atr=1.2, tp_rr=2.0,
        confidence_min=0.58),

    "USDCADm": _sym("USD / CAD",           "forex_major",
        pip=0.0001, digits=5, contract=100000, pv=7.8,
        min_lot=0.001, max_lot=10.0, step=0.001,
        spread_typ=1.0, spread_max=5.0,
        sl_pips=80, tp_pips=160, sl_atr=1.2, tp_rr=2.0,
        confidence_min=0.58),

    # ── 💱 FOREX MINORS ───────────────────────────────────────────────────────
    "EURGBPm": _sym("EUR / GBP",           "forex_minor",
        pip=0.0001, digits=5, contract=100000, pv=13.0,
        min_lot=0.001, max_lot=10.0, step=0.001,
        spread_typ=1.0, spread_max=5.0,
        sl_pips=60, tp_pips=120, sl_atr=1.2, tp_rr=2.0,
        confidence_min=0.60),

    "EURJPYm": _sym("EUR / JPY",           "forex_minor",
        pip=0.01, digits=3, contract=100000, pv=6.6,
        min_lot=0.001, max_lot=10.0, step=0.001,
        spread_typ=1.5, spread_max=7.0,
        sl_pips=100, tp_pips=200, sl_atr=1.3, tp_rr=2.0,
        is_jpy=True, confidence_min=0.60),

    "GBPJPYm": _sym("GBP / JPY",           "forex_minor",
        pip=0.01, digits=3, contract=100000, pv=6.6,
        min_lot=0.001, max_lot=10.0, step=0.001,
        spread_typ=2.0, spread_max=10.0,
        sl_pips=130, tp_pips=260, sl_atr=1.5, tp_rr=2.0,
        is_jpy=True, confidence_min=0.62),

    "AUDJPYm": _sym("AUD / JPY",           "forex_minor",
        pip=0.01, digits=3, contract=100000, pv=6.6,
        min_lot=0.001, max_lot=10.0, step=0.001,
        spread_typ=1.8, spread_max=8.0,
        sl_pips=100, tp_pips=200, sl_atr=1.3, tp_rr=2.0,
        is_jpy=True, confidence_min=0.60),

    "EURAUDm": _sym("EUR / AUD",           "forex_minor",
        pip=0.0001, digits=5, contract=100000, pv=7.0,
        min_lot=0.001, max_lot=10.0, step=0.001,
        spread_typ=2.0, spread_max=9.0,
        sl_pips=100, tp_pips=200, sl_atr=1.3, tp_rr=2.0,
        confidence_min=0.60),

    "GBPAUDm": _sym("GBP / AUD",           "forex_minor",
        pip=0.0001, digits=5, contract=100000, pv=7.0,
        min_lot=0.001, max_lot=10.0, step=0.001,
        spread_typ=2.5, spread_max=12.0,
        sl_pips=120, tp_pips=240, sl_atr=1.5, tp_rr=2.0,
        confidence_min=0.62),

    "EURCADm": _sym("EUR / CAD",           "forex_minor",
        pip=0.0001, digits=5, contract=100000, pv=7.8,
        min_lot=0.001, max_lot=10.0, step=0.001,
        spread_typ=1.8, spread_max=8.0,
        sl_pips=90, tp_pips=180, sl_atr=1.3, tp_rr=2.0,
        confidence_min=0.60),

    "GBPCADm": _sym("GBP / CAD",           "forex_minor",
        pip=0.0001, digits=5, contract=100000, pv=7.8,
        min_lot=0.001, max_lot=10.0, step=0.001,
        spread_typ=2.5, spread_max=11.0,
        sl_pips=110, tp_pips=220, sl_atr=1.4, tp_rr=2.0,
        confidence_min=0.62),

    "CHFJPYm": _sym("CHF / JPY",           "forex_minor",
        pip=0.01, digits=3, contract=100000, pv=6.6,
        min_lot=0.001, max_lot=10.0, step=0.001,
        spread_typ=2.5, spread_max=12.0,
        sl_pips=110, tp_pips=220, sl_atr=1.4, tp_rr=2.0,
        is_jpy=True, confidence_min=0.62),

    "NZDJPYm": _sym("NZD / JPY",           "forex_minor",
        pip=0.01, digits=3, contract=100000, pv=6.6,
        min_lot=0.001, max_lot=10.0, step=0.001,
        spread_typ=2.0, spread_max=10.0,
        sl_pips=100, tp_pips=200, sl_atr=1.3, tp_rr=2.0,
        is_jpy=True, confidence_min=0.60),

    "EURCHFm": _sym("EUR / CHF",           "forex_minor",
        pip=0.0001, digits=5, contract=100000, pv=11.0,
        min_lot=0.001, max_lot=10.0, step=0.001,
        spread_typ=1.5, spread_max=7.0,
        sl_pips=80, tp_pips=160, sl_atr=1.2, tp_rr=2.0,
        confidence_min=0.60),

    "GBPCHFm": _sym("GBP / CHF",           "forex_minor",
        pip=0.0001, digits=5, contract=100000, pv=11.0,
        min_lot=0.001, max_lot=10.0, step=0.001,
        spread_typ=2.5, spread_max=11.0,
        sl_pips=110, tp_pips=220, sl_atr=1.4, tp_rr=2.0,
        confidence_min=0.62),

    # ── 💱 FOREX EXOTICS ──────────────────────────────────────────────────────
    "USDMXNm": _sym("USD / MXN",           "forex_exotic",
        pip=0.0001, digits=4, contract=100000, pv=5.5,
        min_lot=0.001, max_lot=5.0, step=0.001,
        spread_typ=5.0, spread_max=25.0,
        sl_pips=200, tp_pips=400, sl_atr=1.5, tp_rr=2.0,
        confidence_min=0.65),

    "USDZARm": _sym("USD / ZAR",           "forex_exotic",
        pip=0.0001, digits=4, contract=100000, pv=5.2,
        min_lot=0.001, max_lot=5.0, step=0.001,
        spread_typ=8.0, spread_max=40.0,
        sl_pips=300, tp_pips=600, sl_atr=2.0, tp_rr=2.0,
        confidence_min=0.68),

    "USDSEKm": _sym("USD / SEK",           "forex_exotic",
        pip=0.0001, digits=4, contract=100000, pv=9.5,
        min_lot=0.001, max_lot=5.0, step=0.001,
        spread_typ=6.0, spread_max=30.0,
        sl_pips=200, tp_pips=400, sl_atr=1.5, tp_rr=2.0,
        confidence_min=0.65),

    "USDNOKm": _sym("USD / NOK",           "forex_exotic",
        pip=0.0001, digits=4, contract=100000, pv=9.2,
        min_lot=0.001, max_lot=5.0, step=0.001,
        spread_typ=7.0, spread_max=35.0,
        sl_pips=200, tp_pips=400, sl_atr=1.5, tp_rr=2.0,
        confidence_min=0.65),

    "EURPLNm": _sym("EUR / PLN",           "forex_exotic",
        pip=0.0001, digits=4, contract=100000, pv=2.5,
        min_lot=0.001, max_lot=5.0, step=0.001,
        spread_typ=5.0, spread_max=25.0,
        sl_pips=200, tp_pips=400, sl_atr=1.5, tp_rr=2.0,
        confidence_min=0.65),

    "USDTRYm": _sym("USD / TRY",           "forex_exotic",
        pip=0.0001, digits=4, contract=100000, pv=3.0,
        min_lot=0.001, max_lot=3.0, step=0.001,
        spread_typ=10.0, spread_max=50.0,
        sl_pips=400, tp_pips=800, sl_atr=2.0, tp_rr=2.0,
        confidence_min=0.70),

    "USDSGDm": _sym("USD / SGD",           "forex_exotic",
        pip=0.0001, digits=5, contract=100000, pv=7.4,
        min_lot=0.001, max_lot=5.0, step=0.001,
        spread_typ=4.0, spread_max=20.0,
        sl_pips=150, tp_pips=300, sl_atr=1.5, tp_rr=2.0,
        confidence_min=0.65),

    # ── 📊 INDICES ────────────────────────────────────────────────────────────
    "USTECHm": _sym("US Tech 100 (Nasdaq)", "index",
        pip=1.0, digits=2, contract=1, pv=1.0,
        min_lot=0.001, max_lot=5.0, step=0.001,
        spread_typ=1.5, spread_max=8.0,
        sl_pips=200, tp_pips=400, sl_atr=1.2, tp_rr=2.0,
        trailing=150, breakeven=100,
        is_index=True, confidence_min=0.62),

    "US30m": _sym("US Wall Street 30",     "index",
        pip=1.0, digits=2, contract=1, pv=1.0,
        min_lot=0.001, max_lot=5.0, step=0.001,
        spread_typ=2.0, spread_max=10.0,
        sl_pips=200, tp_pips=400, sl_atr=1.2, tp_rr=2.0,
        trailing=150, breakeven=100,
        is_index=True, confidence_min=0.62),

    "SPX500m": _sym("S&P 500",             "index",
        pip=0.1, digits=2, contract=1, pv=1.0,
        min_lot=0.001, max_lot=5.0, step=0.001,
        spread_typ=0.5, spread_max=3.0,
        sl_pips=150, tp_pips=300, sl_atr=1.2, tp_rr=2.0,
        is_index=True, confidence_min=0.62),

    "UK100m": _sym("UK 100 (FTSE)",        "index",
        pip=1.0, digits=2, contract=1, pv=1.28,
        min_lot=0.001, max_lot=5.0, step=0.001,
        spread_typ=1.5, spread_max=8.0,
        sl_pips=150, tp_pips=300, sl_atr=1.2, tp_rr=2.0,
        is_index=True, confidence_min=0.62),

    "GER40m": _sym("Germany 40 (DAX)",     "index",
        pip=1.0, digits=2, contract=1, pv=1.09,
        min_lot=0.001, max_lot=5.0, step=0.001,
        spread_typ=1.5, spread_max=8.0,
        sl_pips=200, tp_pips=400, sl_atr=1.2, tp_rr=2.0,
        is_index=True, confidence_min=0.62),

    "FRA40m": _sym("France 40 (CAC)",      "index",
        pip=1.0, digits=2, contract=1, pv=1.09,
        min_lot=0.001, max_lot=5.0, step=0.001,
        spread_typ=2.0, spread_max=10.0,
        sl_pips=200, tp_pips=400, sl_atr=1.2, tp_rr=2.0,
        is_index=True, confidence_min=0.63),

    "JP225m": _sym("Japan 225 (Nikkei)",   "index",
        pip=1.0, digits=2, contract=1, pv=0.007,
        min_lot=0.001, max_lot=5.0, step=0.001,
        spread_typ=3.0, spread_max=15.0,
        sl_pips=300, tp_pips=600, sl_atr=1.5, tp_rr=2.0,
        is_index=True, is_jpy=True, confidence_min=0.63),

    "AUS200m": _sym("Australia 200",       "index",
        pip=1.0, digits=2, contract=1, pv=0.65,
        min_lot=0.001, max_lot=5.0, step=0.001,
        spread_typ=2.0, spread_max=10.0,
        sl_pips=150, tp_pips=300, sl_atr=1.2, tp_rr=2.0,
        is_index=True, confidence_min=0.63),

    "HK50m": _sym("Hong Kong 50",          "index",
        pip=1.0, digits=2, contract=1, pv=0.13,
        min_lot=0.001, max_lot=5.0, step=0.001,
        spread_typ=4.0, spread_max=20.0,
        sl_pips=250, tp_pips=500, sl_atr=1.5, tp_rr=2.0,
        is_index=True, confidence_min=0.65),

    # ── ⚡ ENERGY ─────────────────────────────────────────────────────────────
    "USOILm": _sym("US Crude Oil (WTI)",   "energy",
        pip=0.01, digits=3, contract=100, pv=1.0,
        min_lot=0.001, max_lot=10.0, step=0.001,
        spread_typ=3.0, spread_max=15.0,
        sl_pips=200, tp_pips=400, sl_atr=1.5, tp_rr=2.0,
        is_energy=True, is_commodity=True, confidence_min=0.63),

    "UKOILm": _sym("UK Brent Oil",         "energy",
        pip=0.01, digits=3, contract=100, pv=1.0,
        min_lot=0.001, max_lot=10.0, step=0.001,
        spread_typ=3.5, spread_max=18.0,
        sl_pips=200, tp_pips=400, sl_atr=1.5, tp_rr=2.0,
        is_energy=True, is_commodity=True, confidence_min=0.63),

    "XNGUSDm": _sym("Natural Gas",         "energy",
        pip=0.001, digits=4, contract=10000, pv=1.0,
        min_lot=0.001, max_lot=10.0, step=0.001,
        spread_typ=5.0, spread_max=25.0,
        sl_pips=300, tp_pips=600, sl_atr=2.0, tp_rr=2.0,
        is_energy=True, is_commodity=True, confidence_min=0.65),

    # ── ₿ CRYPTO ──────────────────────────────────────────────────────────────
    "BTCUSDm": _sym("Bitcoin / USD",        "crypto",
        pip=1.0, digits=2, contract=1, pv=1.0,
        min_lot=0.001, max_lot=2.0, step=0.001,
        spread_typ=15.0, spread_max=80.0,
        sl_pips=500, tp_pips=1000, sl_atr=1.5, tp_rr=2.0,
        trailing=350, breakeven=250,
        is_crypto=True, confidence_min=0.65),

    "ETHUSDm": _sym("Ethereum / USD",       "crypto",
        pip=0.1, digits=2, contract=1, pv=1.0,
        min_lot=0.001, max_lot=5.0, step=0.001,
        spread_typ=5.0, spread_max=30.0,
        sl_pips=400, tp_pips=800, sl_atr=1.5, tp_rr=2.0,
        is_crypto=True, confidence_min=0.65),

    "LTCUSDm": _sym("Litecoin / USD",       "crypto",
        pip=0.01, digits=3, contract=1, pv=1.0,
        min_lot=0.001, max_lot=10.0, step=0.001,
        spread_typ=3.0, spread_max=15.0,
        sl_pips=300, tp_pips=600, sl_atr=1.5, tp_rr=2.0,
        is_crypto=True, confidence_min=0.65),

    "XRPUSDm": _sym("Ripple / USD",         "crypto",
        pip=0.0001, digits=5, contract=1, pv=1.0,
        min_lot=0.001, max_lot=10.0, step=0.001,
        spread_typ=2.0, spread_max=10.0,
        sl_pips=300, tp_pips=600, sl_atr=1.5, tp_rr=2.0,
        is_crypto=True, confidence_min=0.65),
}


# ══════════════════════════════════════════════════════════════════════════════
# §11 ║ DERIV SYMBOLS DATABASE — Forex + Synthetic (kipekee)
# ══════════════════════════════════════════════════════════════════════════════

def _dsym(
    display: str, category: str,
    pip: float, digits: int, contract: float, pv: float,
    min_lot: float, max_lot: float, step: float,
    spread_typ: float, spread_max: float,
    sl_pips: int, tp_pips: int,
    sl_atr: float = 1.2, tp_rr: float = 2.0,
    trailing: int = 0, breakeven: int = 0,
    is_jpy: bool = False, is_crypto: bool = False,
    is_synthetic: bool = False, is_commodity: bool = False,
    is_index: bool = False, is_energy: bool = False,
    confidence_min: float = 0.58, atr_typical: float = 0.0,
    ws_symbol: str = "",
) -> Dict[str, Any]:
    d = _sym(display, category, pip, digits, contract, pv, min_lot, max_lot, step,
             spread_typ, spread_max, sl_pips, tp_pips, sl_atr, tp_rr,
             trailing, breakeven, is_jpy, is_crypto, is_synthetic,
             is_commodity, is_index, is_energy, confidence_min, atr_typical)
    d["broker"] = "DERIV"
    d["ws_symbol"] = ws_symbol
    return d

DERIV_SYMBOLS: Dict[str, Dict[str, Any]] = {

    # ── 🥇 METALS ─────────────────────────────────────────────────────────────
    "XAUUSD": _dsym("Gold / USD (Deriv)",  "metal",
        pip=0.1, digits=2, contract=100, pv=1.0,
        min_lot=0.001, max_lot=5.0, step=0.001,
        spread_typ=2.0, spread_max=10.0,
        sl_pips=150, tp_pips=300, sl_atr=1.2, tp_rr=2.0,
        is_commodity=True, confidence_min=0.60, ws_symbol="frxXAUUSD"),

    "XAGUSD": _dsym("Silver / USD (Deriv)","metal",
        pip=0.01, digits=3, contract=5000, pv=5.0,
        min_lot=0.001, max_lot=5.0, step=0.001,
        spread_typ=2.5, spread_max=12.0,
        sl_pips=200, tp_pips=400, sl_atr=1.5, tp_rr=2.0,
        is_commodity=True, confidence_min=0.60, ws_symbol="frxXAGUSD"),

    # ── 💱 FOREX MAJORS ───────────────────────────────────────────────────────
    "EURUSD": _dsym("EUR / USD (Deriv)",   "forex_major",
        pip=0.0001, digits=5, contract=100000, pv=10.0,
        min_lot=0.001, max_lot=5.0, step=0.001,
        spread_typ=1.0, spread_max=5.0,
        sl_pips=80, tp_pips=160, sl_atr=1.2, tp_rr=2.0,
        confidence_min=0.58, ws_symbol="frxEURUSD"),

    "GBPUSD": _dsym("GBP / USD (Deriv)",   "forex_major",
        pip=0.0001, digits=5, contract=100000, pv=10.0,
        min_lot=0.001, max_lot=5.0, step=0.001,
        spread_typ=1.5, spread_max=7.0,
        sl_pips=100, tp_pips=200, sl_atr=1.3, tp_rr=2.0,
        confidence_min=0.58, ws_symbol="frxGBPUSD"),

    "USDJPY": _dsym("USD / JPY (Deriv)",   "forex_major",
        pip=0.01, digits=3, contract=100000, pv=6.6,
        min_lot=0.001, max_lot=5.0, step=0.001,
        spread_typ=1.0, spread_max=5.0,
        sl_pips=80, tp_pips=160, sl_atr=1.2, tp_rr=2.0,
        is_jpy=True, confidence_min=0.58, ws_symbol="frxUSDJPY"),

    "USDCHF": _dsym("USD / CHF (Deriv)",   "forex_major",
        pip=0.0001, digits=5, contract=100000, pv=11.0,
        min_lot=0.001, max_lot=5.0, step=0.001,
        spread_typ=1.2, spread_max=6.0,
        sl_pips=80, tp_pips=160, sl_atr=1.2, tp_rr=2.0,
        confidence_min=0.58, ws_symbol="frxUSDCHF"),

    "AUDUSD": _dsym("AUD / USD (Deriv)",   "forex_major",
        pip=0.0001, digits=5, contract=100000, pv=10.0,
        min_lot=0.001, max_lot=5.0, step=0.001,
        spread_typ=1.2, spread_max=6.0,
        sl_pips=80, tp_pips=160, sl_atr=1.2, tp_rr=2.0,
        confidence_min=0.58, ws_symbol="frxAUDUSD"),

    "NZDUSD": _dsym("NZD / USD (Deriv)",   "forex_major",
        pip=0.0001, digits=5, contract=100000, pv=10.0,
        min_lot=0.001, max_lot=5.0, step=0.001,
        spread_typ=1.5, spread_max=7.0,
        sl_pips=80, tp_pips=160, sl_atr=1.2, tp_rr=2.0,
        confidence_min=0.58, ws_symbol="frxNZDUSD"),

    "USDCAD": _dsym("USD / CAD (Deriv)",   "forex_major",
        pip=0.0001, digits=5, contract=100000, pv=7.8,
        min_lot=0.001, max_lot=5.0, step=0.001,
        spread_typ=1.2, spread_max=6.0,
        sl_pips=80, tp_pips=160, sl_atr=1.2, tp_rr=2.0,
        confidence_min=0.58, ws_symbol="frxUSDCAD"),

    # ── 💱 FOREX MINORS ───────────────────────────────────────────────────────
    "EURGBP": _dsym("EUR / GBP (Deriv)",   "forex_minor",
        pip=0.0001, digits=5, contract=100000, pv=13.0,
        min_lot=0.001, max_lot=5.0, step=0.001,
        spread_typ=1.2, spread_max=6.0,
        sl_pips=60, tp_pips=120, sl_atr=1.2, tp_rr=2.0,
        confidence_min=0.60, ws_symbol="frxEURGBP"),

    "EURJPY": _dsym("EUR / JPY (Deriv)",   "forex_minor",
        pip=0.01, digits=3, contract=100000, pv=6.6,
        min_lot=0.001, max_lot=5.0, step=0.001,
        spread_typ=2.0, spread_max=9.0,
        sl_pips=100, tp_pips=200, sl_atr=1.3, tp_rr=2.0,
        is_jpy=True, confidence_min=0.60, ws_symbol="frxEURJPY"),

    "GBPJPY": _dsym("GBP / JPY (Deriv)",   "forex_minor",
        pip=0.01, digits=3, contract=100000, pv=6.6,
        min_lot=0.001, max_lot=5.0, step=0.001,
        spread_typ=2.5, spread_max=12.0,
        sl_pips=130, tp_pips=260, sl_atr=1.5, tp_rr=2.0,
        is_jpy=True, confidence_min=0.62, ws_symbol="frxGBPJPY"),

    "AUDJPY": _dsym("AUD / JPY (Deriv)",   "forex_minor",
        pip=0.01, digits=3, contract=100000, pv=6.6,
        min_lot=0.001, max_lot=5.0, step=0.001,
        spread_typ=2.0, spread_max=9.0,
        sl_pips=100, tp_pips=200, sl_atr=1.3, tp_rr=2.0,
        is_jpy=True, confidence_min=0.60, ws_symbol="frxAUDJPY"),

    # ── 📊 INDICES ────────────────────────────────────────────────────────────
    "USTECH": _dsym("US Tech 100 (Deriv)", "index",
        pip=1.0, digits=2, contract=1, pv=1.0,
        min_lot=0.001, max_lot=3.0, step=0.001,
        spread_typ=2.0, spread_max=10.0,
        sl_pips=200, tp_pips=400, sl_atr=1.2, tp_rr=2.0,
        is_index=True, confidence_min=0.62, ws_symbol="OTC_NDX"),

    "US30": _dsym("US Wall Street 30 (Deriv)","index",
        pip=1.0, digits=2, contract=1, pv=1.0,
        min_lot=0.001, max_lot=3.0, step=0.001,
        spread_typ=2.5, spread_max=12.0,
        sl_pips=200, tp_pips=400, sl_atr=1.2, tp_rr=2.0,
        is_index=True, confidence_min=0.62, ws_symbol="OTC_DJI"),

    "SPX500": _dsym("S&P 500 (Deriv)",     "index",
        pip=0.1, digits=2, contract=1, pv=1.0,
        min_lot=0.001, max_lot=3.0, step=0.001,
        spread_typ=0.8, spread_max=4.0,
        sl_pips=150, tp_pips=300, sl_atr=1.2, tp_rr=2.0,
        is_index=True, confidence_min=0.62, ws_symbol="OTC_SPC"),

    "UK100": _dsym("UK 100 (Deriv)",       "index",
        pip=1.0, digits=2, contract=1, pv=1.28,
        min_lot=0.001, max_lot=3.0, step=0.001,
        spread_typ=2.0, spread_max=10.0,
        sl_pips=150, tp_pips=300, sl_atr=1.2, tp_rr=2.0,
        is_index=True, confidence_min=0.62, ws_symbol="OTC_UKX"),

    "GER40": _dsym("Germany 40 (Deriv)",   "index",
        pip=1.0, digits=2, contract=1, pv=1.09,
        min_lot=0.001, max_lot=3.0, step=0.001,
        spread_typ=2.0, spread_max=10.0,
        sl_pips=200, tp_pips=400, sl_atr=1.2, tp_rr=2.0,
        is_index=True, confidence_min=0.62, ws_symbol="OTC_DAX"),

    # ── ⚡ ENERGY ─────────────────────────────────────────────────────────────
    "USOil": _dsym("US Crude Oil (Deriv)", "energy",
        pip=0.01, digits=3, contract=100, pv=1.0,
        min_lot=0.001, max_lot=5.0, step=0.001,
        spread_typ=4.0, spread_max=20.0,
        sl_pips=200, tp_pips=400, sl_atr=1.5, tp_rr=2.0,
        is_energy=True, is_commodity=True,
        confidence_min=0.63, ws_symbol="OTC_USOIL"),

    "UKOil": _dsym("UK Brent Oil (Deriv)", "energy",
        pip=0.01, digits=3, contract=100, pv=1.0,
        min_lot=0.001, max_lot=5.0, step=0.001,
        spread_typ=4.5, spread_max=22.0,
        sl_pips=200, tp_pips=400, sl_atr=1.5, tp_rr=2.0,
        is_energy=True, is_commodity=True,
        confidence_min=0.63, ws_symbol="OTC_BRENTOIL"),

    # ── ₿ CRYPTO ──────────────────────────────────────────────────────────────
    "BTCUSD": _dsym("Bitcoin / USD (Deriv)","crypto",
        pip=1.0, digits=2, contract=1, pv=1.0,
        min_lot=0.001, max_lot=1.0, step=0.001,
        spread_typ=20.0, spread_max=100.0,
        sl_pips=500, tp_pips=1000, sl_atr=1.5, tp_rr=2.0,
        is_crypto=True, confidence_min=0.65, ws_symbol="cryBTCUSD"),

    "ETHUSD": _dsym("Ethereum / USD (Deriv)","crypto",
        pip=0.1, digits=2, contract=1, pv=1.0,
        min_lot=0.001, max_lot=2.0, step=0.001,
        spread_typ=8.0, spread_max=40.0,
        sl_pips=400, tp_pips=800, sl_atr=1.5, tp_rr=2.0,
        is_crypto=True, confidence_min=0.65, ws_symbol="cryETHUSD"),

    # ── 🎲 SYNTHETIC INDICES — DERIV PEKE YAKE! ───────────────────────────────
    "Volatility 10 Index": _dsym("Volatility 10 Index", "synthetic",
        pip=0.001, digits=4, contract=1, pv=0.01,
        min_lot=0.001, max_lot=500.0, step=0.001,
        spread_typ=0.5, spread_max=3.0,
        sl_pips=200, tp_pips=400, sl_atr=1.2, tp_rr=2.0,
        is_synthetic=True, confidence_min=0.60, ws_symbol="R_10"),

    "Volatility 25 Index": _dsym("Volatility 25 Index", "synthetic",
        pip=0.001, digits=4, contract=1, pv=0.01,
        min_lot=0.001, max_lot=500.0, step=0.001,
        spread_typ=0.8, spread_max=4.0,
        sl_pips=300, tp_pips=600, sl_atr=1.2, tp_rr=2.0,
        is_synthetic=True, confidence_min=0.60, ws_symbol="R_25"),

    "Volatility 50 Index": _dsym("Volatility 50 Index", "synthetic",
        pip=0.001, digits=4, contract=1, pv=0.01,
        min_lot=0.001, max_lot=500.0, step=0.001,
        spread_typ=1.0, spread_max=5.0,
        sl_pips=400, tp_pips=800, sl_atr=1.3, tp_rr=2.0,
        is_synthetic=True, confidence_min=0.60, ws_symbol="R_50"),

    "Volatility 75 Index": _dsym("Volatility 75 Index", "synthetic",
        pip=0.01, digits=3, contract=1, pv=0.1,
        min_lot=0.001, max_lot=200.0, step=0.001,
        spread_typ=1.5, spread_max=8.0,
        sl_pips=500, tp_pips=1000, sl_atr=1.5, tp_rr=2.0,
        trailing=350, breakeven=250,
        is_synthetic=True, confidence_min=0.63, ws_symbol="R_75"),

    "Volatility 100 Index": _dsym("Volatility 100 Index","synthetic",
        pip=0.01, digits=3, contract=1, pv=0.1,
        min_lot=0.001, max_lot=100.0, step=0.001,
        spread_typ=2.0, spread_max=10.0,
        sl_pips=600, tp_pips=1200, sl_atr=1.5, tp_rr=2.0,
        is_synthetic=True, confidence_min=0.65, ws_symbol="R_100"),

    "Volatility 150 Index": _dsym("Volatility 150 Index","synthetic",
        pip=0.01, digits=3, contract=1, pv=0.1,
        min_lot=0.001, max_lot=100.0, step=0.001,
        spread_typ=3.0, spread_max=15.0,
        sl_pips=700, tp_pips=1400, sl_atr=1.5, tp_rr=2.0,
        is_synthetic=True, confidence_min=0.65, ws_symbol="R_150"),

    "Volatility 250 Index": _dsym("Volatility 250 Index","synthetic",
        pip=0.01, digits=3, contract=1, pv=0.1,
        min_lot=0.001, max_lot=50.0, step=0.001,
        spread_typ=4.0, spread_max=20.0,
        sl_pips=800, tp_pips=1600, sl_atr=2.0, tp_rr=2.0,
        is_synthetic=True, confidence_min=0.68, ws_symbol="R_250"),

    "Volatility 10 (1s) Index": _dsym("Volatility 10 (1s)","synthetic",
        pip=0.001, digits=4, contract=1, pv=0.01,
        min_lot=0.001, max_lot=500.0, step=0.001,
        spread_typ=0.5, spread_max=3.0,
        sl_pips=200, tp_pips=400, sl_atr=1.2, tp_rr=2.0,
        is_synthetic=True, confidence_min=0.60, ws_symbol="1HZ10V"),

    "Volatility 25 (1s) Index": _dsym("Volatility 25 (1s)","synthetic",
        pip=0.001, digits=4, contract=1, pv=0.01,
        min_lot=0.001, max_lot=500.0, step=0.001,
        spread_typ=0.8, spread_max=4.0,
        sl_pips=300, tp_pips=600, sl_atr=1.2, tp_rr=2.0,
        is_synthetic=True, confidence_min=0.60, ws_symbol="1HZ25V"),

    "Volatility 50 (1s) Index": _dsym("Volatility 50 (1s)","synthetic",
        pip=0.001, digits=4, contract=1, pv=0.01,
        min_lot=0.001, max_lot=500.0, step=0.001,
        spread_typ=1.0, spread_max=5.0,
        sl_pips=400, tp_pips=800, sl_atr=1.3, tp_rr=2.0,
        is_synthetic=True, confidence_min=0.60, ws_symbol="1HZ50V"),

    "Volatility 75 (1s) Index": _dsym("Volatility 75 (1s)","synthetic",
        pip=0.01, digits=3, contract=1, pv=0.1,
        min_lot=0.001, max_lot=200.0, step=0.001,
        spread_typ=1.5, spread_max=8.0,
        sl_pips=500, tp_pips=1000, sl_atr=1.5, tp_rr=2.0,
        is_synthetic=True, confidence_min=0.63, ws_symbol="1HZ75V"),

    "Volatility 100 (1s) Index": _dsym("Volatility 100 (1s)","synthetic",
        pip=0.01, digits=3, contract=1, pv=0.1,
        min_lot=0.001, max_lot=100.0, step=0.001,
        spread_typ=2.0, spread_max=10.0,
        sl_pips=600, tp_pips=1200, sl_atr=1.5, tp_rr=2.0,
        is_synthetic=True, confidence_min=0.65, ws_symbol="1HZ100V"),

    "Crash 300 Index": _dsym("Crash 300 Index",  "synthetic",
        pip=1.0, digits=2, contract=1, pv=0.1,
        min_lot=0.001, max_lot=20.0, step=0.001,
        spread_typ=0.5, spread_max=3.0,
        sl_pips=400, tp_pips=800, sl_atr=1.5, tp_rr=2.0,
        is_synthetic=True, confidence_min=0.68, ws_symbol="CRASH300N"),

    "Crash 500 Index": _dsym("Crash 500 Index",  "synthetic",
        pip=1.0, digits=2, contract=1, pv=0.1,
        min_lot=0.001, max_lot=20.0, step=0.001,
        spread_typ=0.5, spread_max=3.0,
        sl_pips=500, tp_pips=1000, sl_atr=1.5, tp_rr=2.0,
        is_synthetic=True, confidence_min=0.68, ws_symbol="CRASH500"),

    "Crash 1000 Index": _dsym("Crash 1000 Index", "synthetic",
        pip=1.0, digits=2, contract=1, pv=0.1,
        min_lot=0.001, max_lot=20.0, step=0.001,
        spread_typ=0.5, spread_max=3.0,
        sl_pips=600, tp_pips=1200, sl_atr=1.5, tp_rr=2.0,
        is_synthetic=True, confidence_min=0.68, ws_symbol="CRASH1000"),

    "Boom 300 Index": _dsym("Boom 300 Index",    "synthetic",
        pip=1.0, digits=2, contract=1, pv=0.1,
        min_lot=0.001, max_lot=20.0, step=0.001,
        spread_typ=0.5, spread_max=3.0,
        sl_pips=400, tp_pips=800, sl_atr=1.5, tp_rr=2.0,
        is_synthetic=True, confidence_min=0.68, ws_symbol="BOOM300N"),

    "Boom 500 Index": _dsym("Boom 500 Index",    "synthetic",
        pip=1.0, digits=2, contract=1, pv=0.1,
        min_lot=0.001, max_lot=20.0, step=0.001,
        spread_typ=0.5, spread_max=3.0,
        sl_pips=500, tp_pips=1000, sl_atr=1.5, tp_rr=2.0,
        is_synthetic=True, confidence_min=0.68, ws_symbol="BOOM500"),

    "Boom 1000 Index": _dsym("Boom 1000 Index",  "synthetic",
        pip=1.0, digits=2, contract=1, pv=0.1,
        min_lot=0.001, max_lot=20.0, step=0.001,
        spread_typ=0.5, spread_max=3.0,
        sl_pips=600, tp_pips=1200, sl_atr=1.5, tp_rr=2.0,
        is_synthetic=True, confidence_min=0.68, ws_symbol="BOOM1000"),

    "Range Break 100 Index": _dsym("Range Break 100","synthetic",
        pip=1.0, digits=2, contract=1, pv=0.1,
        min_lot=0.001, max_lot=50.0, step=0.001,
        spread_typ=1.0, spread_max=5.0,
        sl_pips=400, tp_pips=800, sl_atr=1.5, tp_rr=2.0,
        is_synthetic=True, confidence_min=0.65, ws_symbol="RBREAKEVEN100N"),

    "Range Break 200 Index": _dsym("Range Break 200","synthetic",
        pip=1.0, digits=2, contract=1, pv=0.1,
        min_lot=0.001, max_lot=50.0, step=0.001,
        spread_typ=1.5, spread_max=8.0,
        sl_pips=500, tp_pips=1000, sl_atr=1.5, tp_rr=2.0,
        is_synthetic=True, confidence_min=0.65, ws_symbol="RBREAKEVEN200N"),

    "Step Index": _dsym("Step Index",          "synthetic",
        pip=0.1, digits=2, contract=1, pv=0.1,
        min_lot=0.001, max_lot=200.0, step=0.001,
        spread_typ=0.1, spread_max=0.5,
        sl_pips=100, tp_pips=200, sl_atr=1.0, tp_rr=2.0,
        is_synthetic=True, confidence_min=0.58, ws_symbol="STPIDX"),

    "Jump 10 Index": _dsym("Jump 10 Index",     "synthetic",
        pip=1.0, digits=2, contract=1, pv=0.1,
        min_lot=0.001, max_lot=100.0, step=0.001,
        spread_typ=0.5, spread_max=3.0,
        sl_pips=300, tp_pips=600, sl_atr=1.5, tp_rr=2.0,
        is_synthetic=True, confidence_min=0.62, ws_symbol="JD10"),

    "Jump 25 Index": _dsym("Jump 25 Index",     "synthetic",
        pip=1.0, digits=2, contract=1, pv=0.1,
        min_lot=0.001, max_lot=100.0, step=0.001,
        spread_typ=0.5, spread_max=3.0,
        sl_pips=400, tp_pips=800, sl_atr=1.5, tp_rr=2.0,
        is_synthetic=True, confidence_min=0.63, ws_symbol="JD25"),

    "Jump 50 Index": _dsym("Jump 50 Index",     "synthetic",
        pip=1.0, digits=2, contract=1, pv=0.1,
        min_lot=0.001, max_lot=100.0, step=0.001,
        spread_typ=0.5, spread_max=3.0,
        sl_pips=500, tp_pips=1000, sl_atr=1.5, tp_rr=2.0,
        is_synthetic=True, confidence_min=0.65, ws_symbol="JD50"),

    "Jump 75 Index": _dsym("Jump 75 Index",     "synthetic",
        pip=1.0, digits=2, contract=1, pv=0.1,
        min_lot=0.001, max_lot=50.0, step=0.001,
        spread_typ=0.8, spread_max=4.0,
        sl_pips=600, tp_pips=1200, sl_atr=1.5, tp_rr=2.0,
        is_synthetic=True, confidence_min=0.65, ws_symbol="JD75"),

    "Jump 100 Index": _dsym("Jump 100 Index",   "synthetic",
        pip=1.0, digits=2, contract=1, pv=0.1,
        min_lot=0.001, max_lot=50.0, step=0.001,
        spread_typ=1.0, spread_max=5.0,
        sl_pips=700, tp_pips=1400, sl_atr=2.0, tp_rr=2.0,
        is_synthetic=True, confidence_min=0.68, ws_symbol="JD100"),

    "DEX 600 UP Index": _dsym("DEX 600 UP",     "synthetic",
        pip=0.01, digits=3, contract=1, pv=0.1,
        min_lot=0.001, max_lot=100.0, step=0.001,
        spread_typ=0.5, spread_max=3.0,
        sl_pips=300, tp_pips=600, sl_atr=1.5, tp_rr=2.0,
        is_synthetic=True, confidence_min=0.65, ws_symbol="DEX600UP"),

    "DEX 600 DOWN Index": _dsym("DEX 600 DOWN",  "synthetic",
        pip=0.01, digits=3, contract=1, pv=0.1,
        min_lot=0.001, max_lot=100.0, step=0.001,
        spread_typ=0.5, spread_max=3.0,
        sl_pips=300, tp_pips=600, sl_atr=1.5, tp_rr=2.0,
        is_synthetic=True, confidence_min=0.65, ws_symbol="DEX600DN"),

    "DEX 900 UP Index": _dsym("DEX 900 UP",     "synthetic",
        pip=0.01, digits=3, contract=1, pv=0.1,
        min_lot=0.001, max_lot=50.0, step=0.001,
        spread_typ=0.5, spread_max=3.0,
        sl_pips=400, tp_pips=800, sl_atr=1.5, tp_rr=2.0,
        is_synthetic=True, confidence_min=0.65, ws_symbol="DEX900UP"),

    "DEX 900 DOWN Index": _dsym("DEX 900 DOWN",  "synthetic",
        pip=0.01, digits=3, contract=1, pv=0.1,
        min_lot=0.001, max_lot=50.0, step=0.001,
        spread_typ=0.5, spread_max=3.0,
        sl_pips=400, tp_pips=800, sl_atr=1.5, tp_rr=2.0,
        is_synthetic=True, confidence_min=0.65, ws_symbol="DEX900DN"),
}


# ══════════════════════════════════════════════════════════════════════════════
# §12 ║ ALL_SYMBOLS — Muunganisho wa Symbols Zote + Lookup Functions
# ══════════════════════════════════════════════════════════════════════════════

# Muunganisho mkuu
ALL_SYMBOLS: Dict[str, Dict[str, Any]] = {
    **EXNESS_SYMBOLS,
    **DERIV_SYMBOLS,
}

# Orodha za haraka
EXNESS_SYMBOL_LIST : List[str] = list(EXNESS_SYMBOLS.keys())
DERIV_SYMBOL_LIST  : List[str] = list(DERIV_SYMBOLS.keys())
ALL_SYMBOL_NAMES   : List[str] = list(ALL_SYMBOLS.keys())

# Orodha kwa category
SYNTHETIC_SYMBOLS  : List[str] = [s for s,d in ALL_SYMBOLS.items() if d.get("is_synthetic")]
CRYPTO_SYMBOLS     : List[str] = [s for s,d in ALL_SYMBOLS.items() if d.get("is_crypto")]
METAL_SYMBOLS      : List[str] = [s for s,d in ALL_SYMBOLS.items() if d.get("is_commodity") and not d.get("is_energy")]
INDEX_SYMBOLS      : List[str] = [s for s,d in ALL_SYMBOLS.items() if d.get("is_index")]
ENERGY_SYMBOLS     : List[str] = [s for s,d in ALL_SYMBOLS.items() if d.get("is_energy")]
FOREX_SYMBOLS      : List[str] = [s for s,d in ALL_SYMBOLS.items()
                                   if d.get("category","").startswith("forex")]
JPY_SYMBOLS        : List[str] = [s for s,d in ALL_SYMBOLS.items() if d.get("is_jpy_pair")]

# Ramani za broker
SYMBOL_TO_BROKER: Dict[str, str] = {
    **{s: "EXNESS" for s in EXNESS_SYMBOL_LIST},
    **{s: "DERIV"  for s in DERIV_SYMBOL_LIST},
}

# ── Lookup Functions ───────────────────────────────────────────────────────────

def get_symbol_info(symbol: str) -> Optional[Dict[str, Any]]:
    """Pata taarifa zote za symbol."""
    return ALL_SYMBOLS.get(symbol)

def get_broker_for_symbol(symbol: str) -> str:
    """Pata broker ya symbol ('EXNESS' | 'DERIV' | '')."""
    return SYMBOL_TO_BROKER.get(symbol, "")

def get_pip_size(symbol: str) -> float:
    """Pata pip size ya symbol."""
    d = ALL_SYMBOLS.get(symbol, {})
    return float(d.get("pip_size", 0.0001))

def get_pip_value(symbol: str, lot: float = 1.0) -> float:
    """Pata pip value kwa lot maalum."""
    d = ALL_SYMBOLS.get(symbol, {})
    pv = float(d.get("pip_value_per_lot", 10.0))
    return pv * lot

def get_lot_bounds(symbol: str) -> Tuple[float, float, float]:
    """Rudisha (min_lot, max_lot, lot_step)."""
    d = ALL_SYMBOLS.get(symbol, {})
    return (
        float(d.get("min_lot",  0.001)),
        float(d.get("max_lot",  5.0)),
        float(d.get("lot_step", 0.001)),
    )

def price_to_pips(symbol: str, price_distance: float) -> float:
    """Badilisha umbali wa bei → pips."""
    ps = get_pip_size(symbol)
    return abs(price_distance) / ps if ps > 0 else 0.0

def pips_to_price(symbol: str, pips: float) -> float:
    """Badilisha pips → umbali wa bei."""
    return abs(pips) * get_pip_size(symbol)

def is_synthetic_symbol(symbol: str) -> bool:
    return ALL_SYMBOLS.get(symbol, {}).get("is_synthetic", False)

def is_crypto_symbol(symbol: str) -> bool:
    return ALL_SYMBOLS.get(symbol, {}).get("is_crypto", False)

def is_jpy_pair(symbol: str) -> bool:
    return ALL_SYMBOLS.get(symbol, {}).get("is_jpy_pair", False)

def get_ws_symbol(symbol: str) -> str:
    """Pata Deriv WebSocket symbol name."""
    return ALL_SYMBOLS.get(symbol, {}).get("ws_symbol", "")

def get_active_symbols() -> List[str]:
    """Pata symbols zinazofanya kazi kulingana na account selector."""
    active: List[str] = []
    if ACCOUNT in (0, 2): active.extend(EXNESS_SYMBOL_LIST)
    if ACCOUNT in (1, 2): active.extend(DERIV_SYMBOL_LIST)
    if MT4_ENABLED and ACCOUNT_3["ENABLED"]:
        active.extend(ACCOUNT_3.get("SYMBOLS", []))
    return list(dict.fromkeys(active))  # Ondoa duplicates

def get_confidence_min(symbol: str) -> float:
    """Pata confidence threshold ya chini kwa symbol."""
    return float(ALL_SYMBOLS.get(symbol, {}).get("confidence_min", 0.58))

def get_magic(symbol: str, mode: str = "INTRADAY") -> int:
    """Pata magic number kwa symbol na mode."""
    _MODE_OFF = {"SCALPING":0,"INTRADAY":1,"SWING":2,"LONG":3}
    mo = _MODE_OFF.get(mode.upper(), 1)
    broker = get_broker_for_symbol(symbol)
    names  = list(EXNESS_SYMBOL_LIST) if broker == "EXNESS" else list(DERIV_SYMBOL_LIST)
    idx    = names.index(symbol) if symbol in names else 0
    base   = MAGIC_NUMBER_CONFIG["EXNESS_BASE"] if broker == "EXNESS" \
             else MAGIC_NUMBER_CONFIG["DERIV_BASE"]
    return base + idx * 10 + mo

# ══════════════════════════════════════════════════════════════════════════════
# §13 ║ RISK MANAGEMENT — 15 LAYERS OF PROTECTION
# ══════════════════════════════════════════════════════════════════════════════

RISK_CONFIG: Dict[str, Any] = {

    # ── LAYER 1: Risk kwa Trade ───────────────────────────────────────────────
    "RISK_PCT_PER_TRADE"        : 0.01,    # 1% ya balance kwa kila trade
    "RISK_PCT_AGGRESSIVE"       : 0.02,    # 2% kwa signals za nguvu sana
    "RISK_PCT_CONSERVATIVE"     : 0.005,   # 0.5% kwa hali za tahadhari

    # ── LAYER 2: Daily Loss Limit ────────────────────────────────────────────
    "MAX_DAILY_LOSS_PCT"        : 0.05,    # 5% → simama biashara leo
    "MAX_DAILY_LOSS_WARNING"    : 0.03,    # 3% → onyo (punguza lot)
    "DAILY_LOSS_LOT_REDUCTION"  : 0.50,   # Punguza lot 50% baada ya onyo

    # ── LAYER 3: Weekly Drawdown ─────────────────────────────────────────────
    "MAX_WEEKLY_LOSS_PCT"       : 0.10,    # 10% wiki → simama
    "MAX_WEEKLY_WARNING_PCT"    : 0.07,    # 7% → onyo

    # ── LAYER 4: Total Drawdown ───────────────────────────────────────────────
    "MAX_TOTAL_DRAWDOWN_PCT"    : 0.20,    # 20% → simama kabisa
    "MAX_TOTAL_WARNING_PCT"     : 0.15,    # 15% → onyo kali

    # ── LAYER 5: Position Limits ─────────────────────────────────────────────
    "MAX_TOTAL_POSITIONS"       : 21,
    "MAX_POSITIONS_PER_SYMBOL"  : 3,
    "MAX_POSITIONS_PER_DIRECTION": 5,
    "MAX_POSITIONS_SAME_CATEGORY": 5,     # Kwa aina moja (forex, crypto, n.k.)
    "MAX_TOTAL_LOT"             : 10.0,   # Lots zote wazi

    # ── LAYER 6: Lot Size Limits ─────────────────────────────────────────────
    "MAX_LOT_PER_ORDER"         : 5.0,
    "MIN_LOT_PER_ORDER"         : 0.001,
    "MAX_SINGLE_TRADE_RISK_USD" : 500.0,  # Max $500 risk kwa trade moja

    # ── LAYER 7: Consecutive Loss Guard ──────────────────────────────────────
    "MAX_CONSECUTIVE_LOSSES"    : 4,       # Simama baada ya hasara 4 mfululizo
    "COOLDOWN_AFTER_MAX_LOSS_MIN": 120,   # Subiri dakika 120
    "LOT_REDUCTION_AFTER_LOSS"  : 0.50,   # Punguza lot 50% baada ya hasara

    # ── LAYER 8: Correlation Guard ────────────────────────────────────────────
    "MAX_CORRELATION_EXPOSURE"  : 0.70,   # Max correlation kati ya positions
    "CORRELATION_THRESHOLD"     : 0.80,   # Zuia symbol mpya kama >0.80

    # ── LAYER 9: Spread Filter ────────────────────────────────────────────────
    "MAX_SPREAD_MULT_TYPICAL"   : 3.0,    # Zuia kama spread > 3× typical
    "SPREAD_SPIKE_MULT"         : 5.0,    # Spike: spread > 5× typical

    # ── LAYER 10: News Filter ─────────────────────────────────────────────────
    "BLOCK_BEFORE_HIGH_NEWS_MIN": 30,     # Dakika 30 kabla ya habari kali
    "BLOCK_AFTER_HIGH_NEWS_MIN" : 15,     # Dakika 15 baada ya habari kali
    "BLOCK_MEDIUM_NEWS_MIN"     : 10,

    # ── LAYER 11: Session Filter ──────────────────────────────────────────────
    "BLOCK_OFF_PEAK_TRADING"    : True,
    "BLOCK_WEEKEND_TRADING"     : True,   # Isipokuwa synthetic
    "SYNTHETIC_ALLOW_WEEKEND"   : True,   # Synthetic zinaendelea wikendi

    # ── LAYER 12: Margin Protection ───────────────────────────────────────────
    "MIN_FREE_MARGIN_PCT"       : 0.30,   # Angalau 30% margin libre
    "MARGIN_LEVEL_WARNING"      : 200.0,  # Onyo kama margin level < 200%
    "MARGIN_LEVEL_STOP"         : 100.0,  # Simama kama < 100%

    # ── LAYER 13: Time-in-Trade Limits ────────────────────────────────────────
    "MAX_HOLD_HOURS_SCALPING"   : 4.0,
    "MAX_HOLD_HOURS_INTRADAY"   : 24.0,
    "MAX_HOLD_HOURS_SWING"      : 168.0,  # Wiki 1
    "MAX_HOLD_HOURS_LONG"       : 720.0,  # Mwezi 1

    # ── LAYER 14: Slippage Filter ─────────────────────────────────────────────
    "MAX_SLIPPAGE_PIPS"         : 5.0,    # Reject kama slippage > 5 pips
    "MAX_SLIPPAGE_POINTS"       : 30,     # MT4/MT5 points

    # ── LAYER 15: Emergency Stop ──────────────────────────────────────────────
    "EMERGENCY_STOP_ENABLED"    : True,
    "EMERGENCY_STOP_ON_ERROR"   : True,   # Simama kama kuna error kubwa
    "EMERGENCY_CLOSE_ALL_ON_STOP": True,  # Funga positions zote ukisimama
}

# ══════════════════════════════════════════════════════════════════════════════
# §14 ║ LOT SIZING ENGINE v5 — Adaptive + Kelly + ATR
# ══════════════════════════════════════════════════════════════════════════════

LOT_SIZING_CONFIG: Dict[str, Any] = {

    # ── Method ───────────────────────────────────────────────────────────────
    "METHOD"                : "ADAPTIVE",  # FIXED|RISK_PCT|KELLY|ATR|ADAPTIVE

    # ── Fixed Lot (kama METHOD=FIXED) ─────────────────────────────────────────
    "FIXED_LOT"             : 0.01,

    # ── Risk % (kama METHOD=RISK_PCT) ─────────────────────────────────────────
    "RISK_PCT"              : 0.01,        # 1% kwa default
    "RISK_PCT_MAX"          : 0.03,        # Max 3%

    # ── Kelly Criterion ───────────────────────────────────────────────────────
    "KELLY_FRACTION"        : 0.25,        # 25% Kelly (conservative)
    "KELLY_LOOKBACK_TRADES" : 50,
    "KELLY_MIN_TRADES"      : 20,

    # ── ATR-Based Sizing ─────────────────────────────────────────────────────
    "ATR_RISK_MULT"         : 1.5,         # Risk = ATR × 1.5
    "ATR_PERIOD"            : 14,

    # ── Adaptive (Confluence Scaling) ─────────────────────────────────────────
    "ADAPTIVE_BASE_RISK"    : 0.01,        # Msingi wa risk
    "ADAPTIVE_SCALE_TABLE"  : {
        # score → multiplier (kadri score inavyoongezeka, lot inakua)
        (0,  50): 0.50,
        (50, 60): 0.75,
        (60, 70): 1.00,
        (70, 80): 1.25,
        (80, 90): 1.50,
        (90,101): 1.75,
    },

    # ── Confidence Scaling ────────────────────────────────────────────────────
    "CONFIDENCE_LOT_SCALE"  : True,
    "CONFIDENCE_TABLE"      : {
        # (min, max) → multiplier
        (0.55, 0.60): 0.75,
        (0.60, 0.70): 1.00,
        (0.70, 0.80): 1.25,
        (0.80, 0.90): 1.50,
        (0.90, 1.01): 1.75,
    },

    # ── Session Scaling ───────────────────────────────────────────────────────
    "SESSION_LOT_SCALE"     : True,
    "SESSION_TABLE"         : {
        "NY_LONDON_OVL" : 1.20,
        "LONDON"        : 1.10,
        "NEW_YORK"      : 1.05,
        "TOKYO"         : 0.90,
        "ASIA"          : 0.80,
        "OFF_PEAK"      : 0.50,
        "WEEKEND"       : 0.00,   # Isipokuwa synthetic
    },

    # ── Kill Zone Bonus ───────────────────────────────────────────────────────
    "KILL_ZONE_LOT_BONUS"   : 0.10,        # +10% kwa kill zone

    # ── Drawdown Scaling ─────────────────────────────────────────────────────
    "DD_SCALE_ENABLED"      : True,
    "DD_TABLE"              : {
        # drawdown_pct → lot_multiplier
        0.00: 1.00,
        0.05: 0.80,
        0.10: 0.60,
        0.15: 0.40,
        0.20: 0.00,   # Stop!
    },

    # ── Precision ────────────────────────────────────────────────────────────
    "LOT_ROUNDING"          : 3,           # Decimal places kwa lot
}

# ══════════════════════════════════════════════════════════════════════════════
# §15 ║ POSITION MANAGEMENT — Trailing, Breakeven, Partial Close
# ══════════════════════════════════════════════════════════════════════════════

POSITION_CONFIG: Dict[str, Any] = {

    # ── Trailing Stop ─────────────────────────────────────────────────────────
    "TRAILING_METHOD"           : "HYBRID",  # ATR|FIXED|STRUCTURE|HYBRID
    "TRAILING_ATR_MULT"         : 0.8,
    "TRAILING_FIXED_PIPS"       : 50.0,
    "TRAILING_ACTIVATION_PIPS"  : 30.0,
    "TRAILING_STEP_MIN_PIPS"    : 5.0,      # Sogeza tu kama > pips hizi

    # ── Breakeven ─────────────────────────────────────────────────────────────
    "BREAKEVEN_ENABLED"         : True,
    "BREAKEVEN_ACTIVATION_PIPS" : 50.0,
    "BREAKEVEN_BUFFER_PIPS"     : 3.0,
    "BREAKEVEN_ATR_BASED"       : True,
    "BREAKEVEN_ATR_MULT"        : 0.5,

    # ── Partial Close ─────────────────────────────────────────────────────────
    "PARTIAL_CLOSE_ENABLED"     : True,
    "PARTIAL_CLOSE_PCT_AT_TP1"  : 0.50,    # Funga 50% kwa TP1
    "PARTIAL_CLOSE_PCT_AT_TP2"  : 0.50,    # Funga 50% ya iliyobaki kwa TP2
    "MOVE_BE_AFTER_TP1"         : True,    # Sogeza SL → BE baada ya TP1

    # ── TP Levels ─────────────────────────────────────────────────────────────
    "TP_LEVELS"                 : 3,       # TP1, TP2, TP3
    "TP1_RR"                    : 1.5,     # TP1 = 1.5R
    "TP2_RR"                    : 2.5,     # TP2 = 2.5R
    "TP3_RR"                    : 4.0,     # TP3 = 4.0R (runner)

    # ── Time-based Exit ───────────────────────────────────────────────────────
    "TIME_EXIT_ENABLED"         : True,
    "TIME_EXIT_HOURS"           : {
        "SCALPING"  : 4.0,
        "INTRADAY"  : 24.0,
        "SWING"     : 168.0,
        "LONG"      : 720.0,
    },
}

# ══════════════════════════════════════════════════════════════════════════════
# §16 ║ SIGNAL ENGINE — ICT/SMC + Confluence Settings
# ══════════════════════════════════════════════════════════════════════════════

SIGNAL_CONFIG: Dict[str, Any] = {

    # ── Minimum Thresholds ────────────────────────────────────────────────────
    "MIN_CONFIDENCE"            : 0.58,    # Chini ya hii → puuza signal
    "MIN_SCORE"                 : 55.0,    # Score 0-100
    "MIN_RR_RATIO"              : 1.5,     # Risk:Reward minimum
    "MIN_CONFLUENCE_FACTORS"    : 3,       # Angalau factors 3 lazima

    # ── Score Weights (jumla = 100) ───────────────────────────────────────────
    "WEIGHTS"                   : {
        "HTF_BIAS"              : 25,      # H4/D1 mwelekeo
        "MSS_OR_BOS"            : 20,      # Market Structure Shift / Break
        "ORDER_BLOCK"           : 15,      # OB ya kitaasisi
        "FVG_OR_BPR"            : 10,      # Fair Value Gap / BPR
        "KILL_ZONE"             : 10,      # Kill zone timing
        "VWAP_POSITION"         : 5,       # Mahali pa VWAP
        "OTE_ZONE"              : 5,       # Fibonacci OTE
        "LIQUIDITY_SWEEP"       : 5,       # Sweep ya liquidity
        "VOLUME_CONFIRM"        : 3,       # Volume confirmation
        "SESSION_QUALITY"       : 2,       # Session multiplier
    },

    # ── HTF Analysis Timeframes ───────────────────────────────────────────────
    "HTF_TIMEFRAMES"            : ["H4", "D1"],
    "LTF_TIMEFRAMES"            : ["M5", "M15"],
    "ENTRY_TIMEFRAMES"          : ["M5", "M15"],
    "STRUCTURE_TIMEFRAMES"      : ["H1", "H4"],
    "TREND_TIMEFRAME"           : "D1",

    # ── Bars kwa kila TF ──────────────────────────────────────────────────────
    "BARS_CONFIG"               : {
        "M1": 1000, "M5": 800, "M15": 600, "M30": 500,
        "H1": 400,  "H4": 300, "D1":  200, "W1":  100,
    },
    "MIN_BARS_REQUIRED"         : 80,

    # ── Signal Types ──────────────────────────────────────────────────────────
    "ENABLED_SIGNAL_TYPES"      : [
        "MSS", "BOS", "CHoCH",      # Structure
        "OB_BULLISH", "OB_BEARISH", # Order Blocks
        "FVG_BULLISH", "FVG_BEARISH",# Fair Value Gaps
        "BPR",                       # Balanced Price Range
        "LIQUIDITY_SWEEP",           # Liquidity sweeps
        "OTE",                       # Optimal Trade Entry (Fib)
        "AMD_ACCUMULATION",          # Accumulation phase
        "AMD_DISTRIBUTION",          # Distribution phase
        "VWAP_BOUNCE",               # VWAP support/resistance
        "EMA_CROSSOVER",             # EMA confirmations
        "DMR_DISPLACEMENT",          # Displacement signal
        "SILVER_BULLET",             # ICT Silver Bullet
    ],

    # ── ICT Structures ────────────────────────────────────────────────────────
    "ICT_CONFIG"                : {
        "SWING_LEFT"            : 5,
        "SWING_RIGHT"           : 5,
        "OB_MIN_SIZE_PIPS"      : 3.0,
        "OB_BODY_MULT"          : 1.6,
        "FVG_MIN_GAP_ATR_MULT"  : 0.1,
        "FVG_MAX_VISITS"        : 3,
        "BPR_MIN_OVERLAP_PIPS"  : 2.0,
        "LIQUIDITY_EQ_THRESHOLD": 3.0,   # Pips kwa Equal Highs/Lows
        "OTE_ZONE_START"        : 0.618,
        "OTE_ZONE_END"          : 0.786,
        "PREMIUM_ZONE_PCT"      : 0.618,  # Premium juu ya 61.8%
        "DISCOUNT_ZONE_PCT"     : 0.382,  # Discount chini ya 38.2%
        "DMR_LOOKBACK"          : 5,
        "MSS_LOOKBACK"          : 10,
        "BOS_LOOKBACK"          : 50,
    },

    # ── Mode-Specific Settings ─────────────────────────────────────────────
    "MODE_SETTINGS"             : {
        "SCALPING"  : {"min_score": 70, "min_conf": 0.70, "max_spread_mult": 2.0},
        "INTRADAY"  : {"min_score": 60, "min_conf": 0.60, "max_spread_mult": 3.0},
        "SWING"     : {"min_score": 55, "min_conf": 0.55, "max_spread_mult": 4.0},
        "LONG"      : {"min_score": 50, "min_conf": 0.50, "max_spread_mult": 5.0},
    },
}


# ══════════════════════════════════════════════════════════════════════════════
# §17 ║ SESSION INTELLIGENCE — Kill Zones, AMD, Silver Bullet
# ══════════════════════════════════════════════════════════════════════════════

SESSION_CONFIG: Dict[str, Any] = {

    # ── Trading Sessions (UTC hours) ──────────────────────────────────────────
    "SESSIONS"                  : {
        "SYDNEY"    : {"open": 21, "close": 6,  "priority": 1},
        "TOKYO"     : {"open": 0,  "close": 9,  "priority": 2},
        "LONDON"    : {"open": 7,  "close": 16, "priority": 4},
        "NEW_YORK"  : {"open": 12, "close": 21, "priority": 4},
        "NY_LONDON_OVL": {"open": 12, "close": 16, "priority": 5},
        "ASIA"      : {"open": 0,  "close": 7,  "priority": 2},
        "OFF_PEAK"  : {"open": 21, "close": 0,  "priority": 0},
    },

    # ── Kill Zones (UTC start_h:start_m → end_h:end_m) ────────────────────────
    "KILL_ZONES"                : {
        "LONDON_OPEN"    : {"start": (7,0),  "end": (9,0),  "mult": 1.20, "priority": 5},
        "NY_OPEN"        : {"start": (12,0), "end": (14,0), "mult": 1.20, "priority": 5},
        "LONDON_CLOSE"   : {"start": (15,30),"end": (16,30),"mult": 1.10, "priority": 4},
        "TOKYO_OPEN"     : {"start": (0,0),  "end": (2,0),  "mult": 1.05, "priority": 3},
        "SILVER_BULLET_1": {"start": (3,0),  "end": (4,0),  "mult": 1.15, "priority": 4},
        "SILVER_BULLET_2": {"start": (10,0), "end": (11,0), "mult": 1.15, "priority": 4},
        "SILVER_BULLET_3": {"start": (14,30),"end": (15,30),"mult": 1.10, "priority": 4},
        "VWAP_RESET"     : {"start": (7,0),  "end": (7,30), "mult": 1.05, "priority": 3},
    },

    # ── AMD (Accumulation, Manipulation, Distribution) ────────────────────────
    "AMD_CONFIG"                : {
        "ENABLED"               : True,
        "ACCUMULATION_HOURS_UTC": [(0, 6), (12, 14)],    # Wakati wa AMD
        "MANIPULATION_HOURS_UTC": [(6, 8), (12, 13)],
        "DISTRIBUTION_HOURS_UTC": [(8, 12),(14, 17)],
        "AMD_LOOKBACK_BARS"     : 20,
    },

    # ── Silver Bullet Strategy ────────────────────────────────────────────────
    "SILVER_BULLET"             : {
        "ENABLED"               : True,
        "WINDOWS_UTC"           : [(3,0,4,0), (10,0,11,0), (14,30,15,30)],
        "REQUIRE_FVG"           : True,
        "REQUIRE_MSS"           : True,
        "MIN_CONFIDENCE"        : 0.70,
        "LOT_MULT"              : 1.15,
    },

    # ── VWAP Session ─────────────────────────────────────────────────────────
    "VWAP_SESSION_START_UTC"    : 7,       # London open = VWAP anchor

    # ── Weekend ──────────────────────────────────────────────────────────────
    "BLOCK_WEEKEND_FOREX"       : True,
    "ALLOW_WEEKEND_SYNTHETIC"   : True,
    "WEEKEND_DAYS"              : [5, 6],  # Sat=5, Sun=6

    # ── Lot Multipliers kwa Session ───────────────────────────────────────────
    "SESSION_LOT_MULT"          : {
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
# §18 ║ TIMEFRAME CONFIG — Bars na Analysis Depths
# ══════════════════════════════════════════════════════════════════════════════

TIMEFRAME_CONFIG: Dict[str, Any] = {
    "M1"  : {"bars": 1000, "htf": "M15", "role": "scalp_entry"},
    "M5"  : {"bars": 800,  "htf": "H1",  "role": "intraday_entry"},
    "M15" : {"bars": 600,  "htf": "H1",  "role": "intraday_confirmation"},
    "M30" : {"bars": 500,  "htf": "H4",  "role": "swing_entry"},
    "H1"  : {"bars": 400,  "htf": "H4",  "role": "swing_confirmation"},
    "H4"  : {"bars": 300,  "htf": "D1",  "role": "htf_trend"},
    "H12" : {"bars": 200,  "htf": "D1",  "role": "htf_bias"},
    "D1"  : {"bars": 150,  "htf": "W1",  "role": "macro_trend"},
    "W1"  : {"bars": 100,  "htf": "MN1", "role": "macro_structure"},
    "MN1" : {"bars": 60,   "htf": None,  "role": "macro_bias"},
}

# ══════════════════════════════════════════════════════════════════════════════
# §19 ║ INDICATOR PARAMETERS
# ══════════════════════════════════════════════════════════════════════════════

INDICATOR_CONFIG: Dict[str, Any] = {
    "ATR"     : {"period": 14, "method": "WILDER_RMA"},
    "RSI"     : {"period_fast": 14, "period_slow": 21,
                 "overbought": 70, "oversold": 30,
                 "strong_ob": 80,  "strong_os": 20},
    "MACD"    : {"fast": 12, "slow": 26, "signal": 9},
    "EMA"     : {"periods": [8, 13, 20, 50, 100, 200]},
    "SMA"     : {"periods": [20, 50, 100, 200]},
    "BB"      : {"period": 20, "std": 2.0, "squeeze_mult": 0.70},
    "ADX"     : {"period": 14,
                 "strong_trend": 40, "trending": 25, "ranging": 20},
    "STOCH"   : {"k": 14, "d": 3, "slow": 3,
                 "overbought": 80, "oversold": 20},
    "VWAP"    : {"session_start_h": 7, "bands_std": [1.0, 2.0, 3.0]},
    "CCI"     : {"period": 20},
    "WILLR"   : {"period": 14},
    "VOL_DELTA": {"lookback": 20},
}

# ══════════════════════════════════════════════════════════════════════════════
# §20 ║ VOLATILITY PROFILES — 8 Regimes kwa kila symbol
# ══════════════════════════════════════════════════════════════════════════════

VOLATILITY_CONFIG: Dict[str, Any] = {
    "DETECTION_METHOD"          : "ATR_PERCENTILE",
    "ATR_PERCENTILE_LOOKBACK"   : 100,
    "REGIMES"                   : {
        "NONE"      : {"pct_max": 0.05, "lot_mult": 0.0,  "sl_mult": 1.0},
        "VERY_LOW"  : {"pct_max": 0.15, "lot_mult": 1.30, "sl_mult": 0.8},
        "LOW"       : {"pct_max": 0.35, "lot_mult": 1.15, "sl_mult": 0.9},
        "NORMAL"    : {"pct_max": 0.65, "lot_mult": 1.00, "sl_mult": 1.0},
        "ELEVATED"  : {"pct_max": 0.80, "lot_mult": 0.85, "sl_mult": 1.2},
        "HIGH"      : {"pct_max": 0.92, "lot_mult": 0.70, "sl_mult": 1.4},
        "VERY_HIGH" : {"pct_max": 0.98, "lot_mult": 0.50, "sl_mult": 1.6},
        "EXTREME"   : {"pct_max": 1.00, "lot_mult": 0.00, "sl_mult": 2.0},
    },
    "SYNTHETIC_REGIMES_OFFSET"  : 0.10,  # Synthetic ina ATR kubwa kwa kawaida
}

# ══════════════════════════════════════════════════════════════════════════════
# §21 ║ CORRELATION MATRIX CONFIGURATION
# ══════════════════════════════════════════════════════════════════════════════

CORRELATION_CONFIG: Dict[str, Any] = {
    "LOOKBACK_PERIODS"          : 60,
    "TIMEFRAME"                 : "D1",
    "MAX_CORR_EXPOSURE"         : 0.70,
    "CORR_BLOCK_THRESHOLD"      : 0.80,
    "UPDATE_INTERVAL_HOURS"     : 24,

    # Vikundi vya correlation vilivyojulikana
    "KNOWN_CORR_GROUPS"         : {
        "USD_POSITIVES"  : ["USDJPYm","USDCHFm","USDCADm","USDJPY","USDCHF","USDCAD"],
        "USD_NEGATIVES"  : ["EURUSDm","GBPUSDm","AUDUSDm","NZDUSDm",
                            "EURUSD","GBPUSD","AUDUSD","NZDUSD","XAUUSDm","XAUUSD"],
        "RISK_ON"        : ["AUDUSDm","NZDUSDm","AUDUSD","NZDUSD","BTCUSD","BTCUSDm"],
        "RISK_OFF"       : ["XAUUSDm","XAUUSD","USDJPYm","USDCHFm","USDJPY","USDCHF"],
        "GBP_GROUP"      : ["GBPUSDm","GBPJPYm","GBPAUDm","GBPCHFm","GBPCADm",
                            "GBPUSD","GBPJPY"],
        "EUR_GROUP"      : ["EURUSDm","EURJPYm","EURGBPm","EURAUDm","EURCADm",
                            "EURUSD","EURJPY","EURGBP"],
        "SYNTHETIC_V"    : ["Volatility 75 Index","Volatility 100 Index",
                            "Volatility 50 Index"],
        "CRASH_BOOM"     : ["Crash 500 Index","Crash 1000 Index",
                            "Boom 500 Index","Boom 1000 Index"],
        "INDICES_US"     : ["USTECHm","US30m","SPX500m","USTECH","US30","SPX500"],
    },
}

# ══════════════════════════════════════════════════════════════════════════════
# §22 ║ MAGIC NUMBER SYSTEM
# ══════════════════════════════════════════════════════════════════════════════

MAGIC_NUMBER_CONFIG: Dict[str, Any] = {
    # Ranges kwa kila broker
    "EXNESS_BASE"   : 130001,    # 130001 → 130999 (Exness)
    "DERIV_BASE"    : 141001,    # 141001 → 142999 (Deriv MT5)
    "MT4_BASE"      : 150001,    # 150001 → 150999 (MT4 universal)

    # Mode offsets (0-9 per symbol)
    "MODE_OFFSET"   : {
        "SCALPING"  : 0,
        "INTRADAY"  : 1,
        "SWING"     : 2,
        "LONG"      : 3,
        "HEDGE"     : 4,
    },

    # NanoBot range ya jumla
    "NANOBOT_MIN"   : 130001,
    "NANOBOT_MAX"   : 159999,

    # Legacy magic (kwa backward compatibility)
    "LEGACY_MAGIC"  : 987654,
}

# ══════════════════════════════════════════════════════════════════════════════
# §23 ║ SLIPPAGE MODEL
# ══════════════════════════════════════════════════════════════════════════════

SLIPPAGE_CONFIG: Dict[str, Any] = {
    "MAX_SLIPPAGE_POINTS"       : 30,
    "WARN_SLIPPAGE_PIPS"        : 3.0,
    "REJECT_SLIPPAGE_PIPS"      : 5.0,
    "RETRY_ON_REQUOTE"          : True,
    "MAX_RETRIES"               : 3,
    "RETRY_DELAY_MS"            : 200,
    "FILL_MODE"                 : "IOC",     # IOC | FOK | RETURN
    "SYMBOL_SLIPPAGE_OVERRIDES" : {
        "BTCUSDm"               : 50,        # Crypto ina slippage kubwa
        "ETHUSDm"               : 40,
        "Volatility 75 Index"   : 5,
        "Volatility 100 Index"  : 5,
    },
}

# ══════════════════════════════════════════════════════════════════════════════
# §24 ║ SPIKE DETECTION
# ══════════════════════════════════════════════════════════════════════════════

SPIKE_CONFIG: Dict[str, Any] = {
    "ENABLED"                   : True,
    "DEFAULT_SPIKE_PIPS"        : 50.0,
    "SYMBOL_SPIKE_THRESHOLDS"   : {
        "XAUUSDm"               : 50.0,
        "XAUUSD"                : 50.0,
        "BTCUSDm"               : 500.0,
        "BTCUSD"                : 500.0,
        "EURUSDm"               : 30.0,
        "EURUSD"                : 30.0,
        "GBPUSDm"               : 40.0,
        "GBPUSD"                : 40.0,
        "USDJPYm"               : 30.0,
        "USDJPY"                : 30.0,
        "USTECHm"               : 50.0,
        "US30m"                 : 80.0,
        "Volatility 75 Index"   : 100.0,
        "Volatility 100 Index"  : 150.0,
        "Crash 500 Index"       : 200.0,
        "Boom 500 Index"        : 200.0,
    },
    "CONSECUTIVE_SPIKE_LIMIT"   : 3,
    "BLOCK_AFTER_SPIKE_MIN"     : 5,
}

# ══════════════════════════════════════════════════════════════════════════════
# §25 ║ SYMBOL HEALTH CHECKER
# ══════════════════════════════════════════════════════════════════════════════

HEALTH_CONFIG: Dict[str, Any] = {
    "CHECK_INTERVAL_MIN"        : 5,
    "STALE_TICK_SEC"            : 30,
    "STALE_BAR_SEC"             : 300,
    "MIN_DATA_QUALITY"          : 0.70,
    "MAX_ERROR_RATE"            : 0.10,
    "RECONNECT_ON_STALE"        : True,
    "ALERT_ON_HEALTH_ISSUE"     : True,
}

# ══════════════════════════════════════════════════════════════════════════════
# §26 ║ FIBONACCI NA OTE CONFIG
# ══════════════════════════════════════════════════════════════════════════════

FIB_CONFIG: Dict[str, Any] = {
    "LEVELS"    : [0.0, 0.236, 0.382, 0.500, 0.618, 0.705, 0.786, 1.0, 1.272, 1.618],
    "OTE_ZONE"  : {"start": 0.618, "end": 0.786},
    "DISCOUNT"  : {"start": 0.0,   "end": 0.382},
    "EQUILIBRIUM": {"start": 0.382,"end": 0.618},
    "PREMIUM"   : {"start": 0.618, "end": 1.0},
    "EXTENSIONS": [1.272, 1.414, 1.618, 2.0, 2.618],
    "SWING_LOOKBACK": 100,
}

# ══════════════════════════════════════════════════════════════════════════════
# §27 ║ TRADING MODES — Scalping, Intraday, Swing, Long
# ══════════════════════════════════════════════════════════════════════════════

TRADING_MODES: Dict[str, Any] = {
    "DEFAULT_MODE"  : "INTRADAY",
    "ALLOWED_MODES" : ["SCALPING", "INTRADAY", "SWING", "LONG"],

    "SCALPING"      : {
        "min_score"         : 70,
        "min_confidence"    : 0.70,
        "max_spread_mult"   : 2.0,
        "min_rr"            : 1.5,
        "max_hold_hours"    : 4.0,
        "preferred_tfs"     : ["M1", "M5"],
        "max_sl_pips"       : 50,
        "lot_mult"          : 0.75,
    },
    "INTRADAY"      : {
        "min_score"         : 60,
        "min_confidence"    : 0.60,
        "max_spread_mult"   : 3.0,
        "min_rr"            : 1.5,
        "max_hold_hours"    : 24.0,
        "preferred_tfs"     : ["M5", "M15", "H1"],
        "max_sl_pips"       : 200,
        "lot_mult"          : 1.00,
    },
    "SWING"         : {
        "min_score"         : 55,
        "min_confidence"    : 0.55,
        "max_spread_mult"   : 4.0,
        "min_rr"            : 2.0,
        "max_hold_hours"    : 168.0,
        "preferred_tfs"     : ["H1", "H4"],
        "max_sl_pips"       : 400,
        "lot_mult"          : 1.20,
    },
    "LONG"          : {
        "min_score"         : 50,
        "min_confidence"    : 0.50,
        "max_spread_mult"   : 5.0,
        "min_rr"            : 2.5,
        "max_hold_hours"    : 720.0,
        "preferred_tfs"     : ["H4", "D1"],
        "max_sl_pips"       : 800,
        "lot_mult"          : 1.50,
    },
}

# ══════════════════════════════════════════════════════════════════════════════
# §28 ║ PERFORMANCE TRACKING — Institutional Grade
# ══════════════════════════════════════════════════════════════════════════════

PERFORMANCE_CONFIG: Dict[str, Any] = {
    # Malengo
    "TARGET_WIN_RATE"           : 0.55,
    "TARGET_PROFIT_FACTOR"      : 1.50,
    "TARGET_MONTHLY_RETURN"     : 0.08,    # 8% kwa mwezi
    "TARGET_MAX_DRAWDOWN"       : 0.10,    # Max DD 10%
    "TARGET_SHARPE_RATIO"       : 1.50,
    "TARGET_CALMAR_RATIO"       : 2.00,

    # Tathmini
    "EVAL_LOOKBACK_TRADES"      : 50,
    "EVAL_LOOKBACK_DAYS"        : 30,
    "MIN_TRADES_FOR_STATS"      : 20,

    # Adaptive calibration
    "CALIBRATE_EVERY_N_TRADES"  : 50,
    "AUTO_ADJUST_CONFIDENCE"    : True,
    "AUTO_ADJUST_LOT"           : True,
    "AUTO_ADJUST_SL"            : True,

    # Reporting
    "DAILY_REPORT_UTC"          : "21:00",
    "WEEKLY_REPORT_DAY"         : "Sunday",
    "SAVE_TRADE_JOURNAL"        : True,
    "SAVE_EQUITY_CURVE"         : True,
}


# ══════════════════════════════════════════════════════════════════════════════
# §29 ║ ADAPTIVE LEARNING CONFIG
# ══════════════════════════════════════════════════════════════════════════════

LEARNING_CONFIG: Dict[str, Any] = {
    "ENABLED"                   : True,
    "DB_FILE"                   : LEARNING_DB,
    "JOURNAL_DB_FILE"           : JOURNAL_DB,
    "CALIBRATE_EVERY"           : 50,
    "MIN_TRADES_CALIBRATE"      : 30,
    "PATTERN_MIN_MATCHES"       : 5,
    "PATTERN_MAX_AGE_DAYS"      : 90,
    "WIN_RATE_TARGET"           : 0.55,
    "CONFIDENCE_STEP"           : 0.01,
    "SL_ADJUST_RANGE"           : 0.30,
    "MISTAKE_TYPES"             : [
        "SL_TOO_TIGHT", "SL_TOO_WIDE", "WRONG_SESSION",
        "AGAINST_HTF_BIAS", "OVERTRADING", "LOW_CONFIDENCE",
        "SPREAD_IGNORED", "FALSE_BOS", "NO_STRUCTURE",
        "MISSING_CONFLUENCE", "REVENGE_TRADE", "CHASING_PRICE",
    ],
}

# ══════════════════════════════════════════════════════════════════════════════
# §30 ║ BACKTEST CONFIG
# ══════════════════════════════════════════════════════════════════════════════

BACKTEST_CONFIG: Dict[str, Any] = {
    "ENABLED"                   : False,
    "START_DATE"                : "2024-01-01",
    "END_DATE"                  : "2025-01-01",
    "INITIAL_BALANCE"           : 10000.0,
    "COMMISSION_PER_LOT"        : 7.0,
    "SPREAD_SIMULATION"         : True,
    "SLIPPAGE_SIMULATION"       : True,
    "USE_TICK_DATA"             : False,
    "SAVE_RESULTS"              : True,
    "RESULTS_DIR"               : BACKTEST_DIR,
    "GENERATE_EQUITY_CURVE"     : True,
    "GENERATE_TRADE_LOG"        : True,
}

# ══════════════════════════════════════════════════════════════════════════════
# §31 ║ LOGGING CONFIG
# ══════════════════════════════════════════════════════════════════════════════

LOGGING_CONFIG: Dict[str, Any] = {
    "LEVEL"                     : "DEBUG" if DEBUG_MODE else "INFO",
    "FORMAT"                    : "%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    "DATE_FORMAT"               : "%Y-%m-%d %H:%M:%S",
    "MAIN_LOG"                  : MAIN_LOG_FILE,
    "ERROR_LOG"                 : ERROR_LOG_FILE,
    "TRADE_LOG"                 : TRADE_LOG_CSV,
    "MAX_LOG_SIZE_MB"           : 50,
    "BACKUP_COUNT"              : 5,
    "LOG_TO_CONSOLE"            : True,
    "LOG_TO_FILE"               : True,
    "LOG_TRADE_DETAILS"         : True,
    "LOG_INDICATORS"            : DEBUG_MODE,
    "LOG_BRIDGE_MESSAGES"       : DEBUG_MODE,
}

# ══════════════════════════════════════════════════════════════════════════════
# §32 ║ COMPUTE FUNCTIONS — Hesabu za P&L, Lot, SL/TP, Margin
# ══════════════════════════════════════════════════════════════════════════════

def compute_pnl(
    symbol     : str,
    lot        : float,
    open_price : float,
    close_price: float,
    direction  : str,        # "BUY" | "SELL"
) -> float:
    """
    Hesabu P&L ($) kwa biashara moja.

    Returns: P&L katika sarafu ya akaunti (USD)
    """
    pip_size = get_pip_size(symbol)
    pip_val  = get_pip_value(symbol, lot)
    if pip_size <= 0:
        return 0.0
    if direction.upper() == "BUY":
        pips = (close_price - open_price) / pip_size
    else:
        pips = (open_price - close_price) / pip_size
    return round(pips * pip_val, 2)

def compute_margin(
    symbol     : str,
    lot        : float,
    price      : float,
    leverage   : int = 500,
) -> float:
    """Hesabu margin inayohitajika ($)."""
    d          = ALL_SYMBOLS.get(symbol, {})
    contract   = float(d.get("contract_size", 100000))
    notional   = lot * contract * price
    margin     = notional / leverage if leverage > 0 else notional
    return round(margin, 2)

def compute_lot_size_risk(
    balance    : float,
    risk_pct   : float,
    sl_pips    : float,
    symbol     : str,
    leverage   : int = 500,
) -> float:
    """
    Hesabu lot size kutoka risk percentage na SL pips.

    Formula: lot = (balance × risk_pct) / (sl_pips × pip_value_per_lot)
    """
    if sl_pips <= 0 or balance <= 0:
        return get_lot_bounds(symbol)[0]

    risk_usd = balance * risk_pct
    pv       = get_pip_value(symbol, 1.0)   # pip value kwa lot 1
    if pv <= 0:
        return get_lot_bounds(symbol)[0]

    raw_lot  = risk_usd / (sl_pips * pv)
    min_lot, max_lot, lot_step = get_lot_bounds(symbol)

    # Clamp
    raw_lot  = max(min_lot, min(max_lot, raw_lot))

    # Round kwa lot step
    if lot_step > 0:
        raw_lot = math.floor(raw_lot / lot_step) * lot_step
        raw_lot = max(min_lot, raw_lot)

    return round(raw_lot, 3)

def compute_lot_size_ai(
    balance        : float,
    risk_pct       : float,
    sl_pips        : float,
    symbol         : str,
    confidence     : float = 0.65,
    signal_score   : float = 60.0,
    session        : str   = "INTRADAY",
    drawdown_pct   : float = 0.0,
    mode           : str   = "INTRADAY",
) -> float:
    """
    AI Lot Sizing — inazingatia factors nyingi.

    Inaunganisha: risk %, confidence scaling, session multiplier,
    score scaling, drawdown scaling.
    """
    # Base lot
    base = compute_lot_size_risk(balance, risk_pct, sl_pips, symbol)

    # Confidence multiplier
    cfg_c = LOT_SIZING_CONFIG["CONFIDENCE_TABLE"]
    conf_mult = 1.0
    for (lo, hi), mult in cfg_c.items():
        if lo <= confidence < hi:
            conf_mult = mult
            break

    # Score multiplier
    cfg_s = LOT_SIZING_CONFIG["ADAPTIVE_SCALE_TABLE"]
    score_mult = 1.0
    for (lo, hi), mult in cfg_s.items():
        if lo <= signal_score < hi:
            score_mult = mult
            break

    # Session multiplier
    sess_mult = SESSION_CONFIG["SESSION_LOT_MULT"].get(session.upper(), 1.0)

    # Drawdown scaling
    dd_mult = 1.0
    dd_table = LOT_SIZING_CONFIG["DD_TABLE"]
    for dd_pct, mult in sorted(dd_table.items(), reverse=True):
        if drawdown_pct >= dd_pct:
            dd_mult = mult
            break

    # Mode multiplier
    mode_mult = TRADING_MODES.get(mode.upper(), {}).get("lot_mult", 1.0)

    final = base * conf_mult * score_mult * sess_mult * dd_mult * mode_mult
    min_lot, max_lot, lot_step = get_lot_bounds(symbol)
    if lot_step > 0:
        final = math.floor(final / lot_step) * lot_step
    final = max(min_lot, min(max_lot, final))
    return round(final, 3)

def compute_sl_tp(
    symbol      : str,
    entry_price : float,
    direction   : str,
    sl_pips     : Optional[float] = None,
    tp_rr       : Optional[float] = None,
    atr         : Optional[float] = None,
    atr_sl_mult : float = 1.2,
    tp_levels   : int   = 3,
) -> Dict[str, float]:
    """
    Hesabu SL na TP levels kutoka entry price.

    Returns: {sl, tp1, tp2, tp3, sl_pips, tp1_pips, tp2_pips, tp3_pips}
    """
    sym_data = ALL_SYMBOLS.get(symbol, {})
    pip_size = get_pip_size(symbol)
    is_buy   = direction.upper() == "BUY"

    # SL distance
    if sl_pips is None:
        if atr and atr > 0:
            sl_pips = (atr * atr_sl_mult) / pip_size if pip_size > 0 else \
                      float(sym_data.get("default_sl_pips", 150))
        else:
            sl_pips = float(sym_data.get("default_sl_pips", 150))

    sl_price_dist = sl_pips * pip_size

    # TP ratios
    rr = tp_rr or float(sym_data.get("tp_rr_ratio", 2.0))
    cfg_tp = POSITION_CONFIG
    tp1_rr = cfg_tp.get("TP1_RR", 1.5)
    tp2_rr = cfg_tp.get("TP2_RR", 2.5)
    tp3_rr = cfg_tp.get("TP3_RR", 4.0)

    if is_buy:
        sl   = round(entry_price - sl_price_dist, ALL_SYMBOLS.get(symbol, {}).get("digits", 5))
        tp1  = round(entry_price + sl_price_dist * tp1_rr, ALL_SYMBOLS.get(symbol, {}).get("digits", 5))
        tp2  = round(entry_price + sl_price_dist * tp2_rr, ALL_SYMBOLS.get(symbol, {}).get("digits", 5))
        tp3  = round(entry_price + sl_price_dist * tp3_rr, ALL_SYMBOLS.get(symbol, {}).get("digits", 5))
    else:
        sl   = round(entry_price + sl_price_dist, ALL_SYMBOLS.get(symbol, {}).get("digits", 5))
        tp1  = round(entry_price - sl_price_dist * tp1_rr, ALL_SYMBOLS.get(symbol, {}).get("digits", 5))
        tp2  = round(entry_price - sl_price_dist * tp2_rr, ALL_SYMBOLS.get(symbol, {}).get("digits", 5))
        tp3  = round(entry_price - sl_price_dist * tp3_rr, ALL_SYMBOLS.get(symbol, {}).get("digits", 5))

    return {
        "sl"        : sl,
        "tp1"       : tp1,
        "tp2"       : tp2,
        "tp3"       : tp3,
        "sl_pips"   : round(sl_pips, 1),
        "tp1_pips"  : round(sl_pips * tp1_rr, 1),
        "tp2_pips"  : round(sl_pips * tp2_rr, 1),
        "tp3_pips"  : round(sl_pips * tp3_rr, 1),
        "rr1"       : round(tp1_rr, 2),
        "rr2"       : round(tp2_rr, 2),
        "rr3"       : round(tp3_rr, 2),
    }

def compute_pip_value_usd(
    symbol  : str,
    lot     : float,
    price   : float = 0.0,
    account_currency: str = "USD",
) -> float:
    """Hesabu pip value kamili katika USD."""
    return get_pip_value(symbol, lot)

def format_telegram_signal(
    symbol      : str,
    direction   : str,
    entry       : float,
    sl          : float,
    tp1         : float,
    tp2         : float,
    tp3         : float,
    lot         : float,
    sl_pips     : float,
    tp1_pips    : float,
    score       : float,
    confidence  : float,
    reasons     : List[str],
    broker      : str       = "EXNESS",
    timeframe   : str       = "H1",
    session     : str       = "LONDON",
    htf_bias    : str       = "BULLISH",
    account_type: str       = "Standard",
) -> str:
    """Tengeneza Telegram message kamili kwa signal."""
    dir_emoji = "🟢" if direction.upper() == "BUY" else "🔴"
    pip_size  = get_pip_size(symbol)
    tp2_pips  = price_to_pips(symbol, abs(tp2 - entry)) if pip_size > 0 else 0
    tp3_pips  = price_to_pips(symbol, abs(tp3 - entry)) if pip_size > 0 else 0
    rr_val    = round(tp1_pips / sl_pips, 1) if sl_pips > 0 else 0.0
    reasons_str = " | ".join(reasons[:5]) if reasons else "AI Analysis"
    digits    = ALL_SYMBOLS.get(symbol, {}).get("digits", 5)
    now       = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M")

    tmpl = TELEGRAM_TEMPLATES["SIGNAL_OPEN"]
    return tmpl.format(
        DIR_EMOJI    = dir_emoji,
        DIRECTION    = direction.upper(),
        SYMBOL       = symbol,
        ENTRY        = f"{entry:.{digits}f}",
        SL           = f"{sl:.{digits}f}",
        SL_PIPS      = f"{sl_pips:.0f}",
        TP1          = f"{tp1:.{digits}f}",
        TP1_PIPS     = f"{tp1_pips:.0f}",
        TP2          = f"{tp2:.{digits}f}",
        TP2_PIPS     = f"{tp2_pips:.0f}",
        TP3          = f"{tp3:.{digits}f}",
        TP3_PIPS     = f"{tp3_pips:.0f}",
        LOT          = f"{lot:.3f}",
        RR           = f"{rr_val:.1f}",
        BROKER       = broker,
        ACCOUNT_TYPE = account_type,
        TIMEFRAME    = timeframe,
        SESSION      = session,
        REASONS      = reasons_str,
        SCORE        = f"{score:.0f}",
        CONFIDENCE   = f"{confidence*100:.0f}",
        HTF_BIAS     = htf_bias,
        DATETIME     = now,
    )

# ══════════════════════════════════════════════════════════════════════════════
# §33 ║ EXECUTOR CONFIG — Muunganisho wa Mipangilio yote (kwa backward compat)
# ══════════════════════════════════════════════════════════════════════════════

EXECUTOR_CONFIG: Dict[str, Any] = {
    # Runtime
    "LIVE_MODE"                 : LIVE_MODE,
    "PAPER_TRADING"             : PAPER_TRADING,
    "DEBUG_MODE"                : DEBUG_MODE,
    "BACKTEST_MODE"             : BACKTEST_MODE,

    # Account
    "ACCOUNT_SELECTOR"          : ACCOUNT,
    "MT5_ENABLED"               : MT5_ENABLED,
    "MT4_ENABLED"               : MT4_ENABLED,

    # Symbols
    "DEFAULT_SYMBOL"            : "XAUUSDm",
    "ENTRY_TIMEFRAME"           : "M5",
    "HTF_TIMEFRAME"             : "H1",
    "EXTRA_HTF_TIMEFRAME"       : "H4",

    # Risk
    "RISK_PCT"                  : RISK_CONFIG["RISK_PCT_PER_TRADE"],
    "SL_ATR_MULT"               : INDICATOR_CONFIG["ATR"]["period"],
    "MIN_REWARD_RATIO"          : SIGNAL_CONFIG["MIN_RR_RATIO"],
    "MAX_REWARD_RATIO"          : 4.0,
    "ABSOLUTE_MAX_LOT_PER_ORDER": RISK_CONFIG["MAX_LOT_PER_ORDER"],
    "ABSOLUTE_MAX_OPEN_LOTS"    : RISK_CONFIG["MAX_TOTAL_LOT"],
    "MAX_OPEN_PER_SETUP"        : RISK_CONFIG["MAX_POSITIONS_PER_SYMBOL"],

    # Signal
    "CONFIDENCE_THRESHOLD"      : SIGNAL_CONFIG["MIN_CONFIDENCE"],
    "HTF_ALIGNMENT_MIN"         : 0.45,
    "STRONG_CONFIDENCE"         : 0.70,
    "WEAK_CONFIDENCE"           : 0.55,

    # Indicators
    "ATR_PERIOD"                : INDICATOR_CONFIG["ATR"]["period"],
    "RSI_PERIOD"                : INDICATOR_CONFIG["RSI"]["period_fast"],
    "RSI_OVERBOUGHT"            : INDICATOR_CONFIG["RSI"]["overbought"],
    "RSI_OVERSOLD"              : INDICATOR_CONFIG["RSI"]["oversold"],
    "DEFAULT_LOOKBACK"          : 80,
    "MIN_BARS_REQUIRED"         : SIGNAL_CONFIG["MIN_BARS_REQUIRED"],

    # Executor
    "MAGIC"                     : MAGIC_NUMBER_CONFIG["EXNESS_BASE"],
    "TRADE_COMMENT"             : "NanoBot_AI_v15",
    "CHECK_INTERVAL_SEC"        : 10,
    "TRAILING_ATR_MULT"         : POSITION_CONFIG["TRAILING_ATR_MULT"],
    "KILL_ZONE_SESSIONS"        : list(SESSION_CONFIG["KILL_ZONES"].keys()),

    # Logging
    "LOG_DIR"                   : LOGS_DIR,
    "LOG_LEVEL"                 : LOGGING_CONFIG["LEVEL"],
    "LOG_TO_FILE"               : LOGGING_CONFIG["LOG_TO_FILE"],
    "LOG_FILENAME"              : MAIN_LOG_FILE,
    "ACCOUNT_CURRENCY"          : "USD",
}


# ══════════════════════════════════════════════════════════════════════════════
# §34 ║ FXSTREET SCRAPER HELPERS
# ══════════════════════════════════════════════════════════════════════════════

def get_fxstreet_url(date_str: str = "") -> str:
    """Pata URL ya FXStreet calendar kwa siku maalum."""
    base = FXSTREET_CONFIG["CALENDAR_API_URL"]
    if date_str:
        return f"{base}?dateFrom={date_str}"
    return base

def is_high_impact_event(event_name: str) -> bool:
    """Angalia kama event ni ya high impact."""
    kws = FXSTREET_CONFIG["HIGH_IMPACT_KEYWORDS"]
    evt = event_name.upper()
    return any(k.upper() in evt for k in kws)

def get_news_block_minutes(impact: str) -> int:
    """Pata dakika za kuzuia biashara kabla/baada ya habari."""
    cfg = FXSTREET_CONFIG
    if impact.upper() == "HIGH":
        return cfg["BLOCK_HIGH_IMPACT_MIN"]
    elif impact.upper() == "MEDIUM":
        return cfg["BLOCK_MEDIUM_IMPACT_MIN"]
    return 0

# ══════════════════════════════════════════════════════════════════════════════
# §35 ║ ADDITIONAL COMPUTE FUNCTIONS
# ══════════════════════════════════════════════════════════════════════════════

def get_lot_for_risk_usd(
    risk_usd    : float,
    sl_pips     : float,
    symbol      : str,
) -> float:
    """Hesabu lot kutoka risk amount katika USD."""
    if sl_pips <= 0 or risk_usd <= 0:
        return get_lot_bounds(symbol)[0]
    pv  = get_pip_value(symbol, 1.0)
    if pv <= 0:
        return get_lot_bounds(symbol)[0]
    raw = risk_usd / (sl_pips * pv)
    min_l, max_l, step = get_lot_bounds(symbol)
    raw = max(min_l, min(max_l, raw))
    if step > 0:
        raw = math.floor(raw / step) * step
        raw = max(min_l, raw)
    return round(raw, 3)

def get_risk_usd_from_lot(
    lot         : float,
    sl_pips     : float,
    symbol      : str,
) -> float:
    """Hesabu risk katika USD kutoka lot na SL pips."""
    return round(sl_pips * get_pip_value(symbol, lot), 2)

def get_position_size_table(
    symbol      : str,
    balance     : float,
    sl_pips_list: List[int] = None,
    risk_pcts   : List[float] = None,
) -> List[Dict[str, Any]]:
    """
    Tengeneza jedwali la lot sizes kwa SL na risk tofauti.

    Returns: List ya {sl_pips, risk_pct, lot, risk_usd}
    """
    if sl_pips_list is None:
        sl_pips_list = [50, 100, 150, 200, 300]
    if risk_pcts is None:
        risk_pcts = [0.005, 0.01, 0.02, 0.03]

    rows = []
    for sl_p in sl_pips_list:
        for rp in risk_pcts:
            lot     = compute_lot_size_risk(balance, rp, sl_p, symbol)
            risk_usd= get_risk_usd_from_lot(lot, sl_p, symbol)
            rows.append({
                "sl_pips"  : sl_p,
                "risk_pct" : f"{rp*100:.1f}%",
                "lot"      : lot,
                "risk_usd" : risk_usd,
            })
    return rows

def normalize_price(symbol: str, price: float) -> float:
    """Normalize bei kwa digits za symbol."""
    digits = int(ALL_SYMBOLS.get(symbol, {}).get("digits", 5))
    return round(price, digits)

def get_spread_status(symbol: str, current_spread: float) -> str:
    """Angalia hali ya spread: NORMAL | HIGH | SPIKE."""
    d = ALL_SYMBOLS.get(symbol, {})
    typ = float(d.get("spread_typical_pips", 2.0))
    mx  = float(d.get("spread_max_pips", 10.0))
    if current_spread > mx:
        return "SPIKE"
    if current_spread > typ * SLIPPAGE_CONFIG.get("MAX_SLIPPAGE_PIPS", 5):
        return "HIGH"
    return "NORMAL"

def get_atr_typical(symbol: str) -> float:
    """Pata ATR ya kawaida kwa symbol."""
    d = ALL_SYMBOLS.get(symbol, {})
    return float(d.get("atr_typical", 0.0))

def is_trading_session_open(
    session     : str,
    now_utc     : Optional[datetime] = None,
) -> bool:
    """Angalia kama session fulani iko wazi sasa."""
    if now_utc is None:
        now_utc = datetime.now(timezone.utc)
    h   = now_utc.hour
    wd  = now_utc.weekday()

    # Wikendi — angalia
    if wd >= 5 and SESSION_CONFIG["BLOCK_WEEKEND_FOREX"]:
        return False

    sess = SESSION_CONFIG["SESSIONS"].get(session.upper(), {})
    if not sess:
        return False
    o = sess["open"]
    c = sess["close"]
    if o < c:
        return o <= h < c
    else:  # Crosses midnight
        return h >= o or h < c

def get_current_session(now_utc: Optional[datetime] = None) -> str:
    """Pata session inayofanya kazi sasa hivi."""
    if now_utc is None:
        now_utc = datetime.now(timezone.utc)
    h  = now_utc.hour
    m  = now_utc.minute

    # Angalia NY/London overlap kwanza (priority 5)
    if 12 <= h < 16:
        return "NY_LONDON_OVL"
    if 7 <= h < 16:
        return "LONDON"
    if 12 <= h < 21:
        return "NEW_YORK"
    if 0 <= h < 9:
        return "TOKYO"
    return "OFF_PEAK"

def is_kill_zone(now_utc: Optional[datetime] = None) -> Tuple[bool, str, float]:
    """Angalia kama sasa ni kill zone. Returns (is_kz, name, lot_mult)."""
    if now_utc is None:
        now_utc = datetime.now(timezone.utc)
    h  = now_utc.hour
    m  = now_utc.minute
    now_mins = h * 60 + m

    for kz_name, kz_data in SESSION_CONFIG["KILL_ZONES"].items():
        sh, sm = kz_data["start"]
        eh, em = kz_data["end"]
        start_mins = sh * 60 + sm
        end_mins   = eh * 60 + em
        if start_mins <= now_mins < end_mins:
            return True, kz_name, kz_data["mult"]
    return False, "", 1.0

def get_account_summary() -> Dict[str, Any]:
    """Pata muhtasari wa mipangilio ya accounts zote."""
    active = get_active_accounts()
    return {
        "selector"          : get_account_selector_label(),
        "account_count"     : len(active),
        "accounts"          : [
            {
                "label"     : get_account_label(a),
                "platform"  : a.get("PLATFORM", "?"),
                "broker"    : a.get("BROKER", "?"),
                "is_demo"   : a.get("IS_DEMO", True),
                "enabled"   : a.get("ENABLED", False),
            }
            for a in active
        ],
        "bridge_ports"      : {
            "EXNESS_MT5"    : ACCOUNT_1["BRIDGE_PORTS"],
            "DERIV_MT5"     : ACCOUNT_2["BRIDGE_PORTS"],
            "MT4_UNIVERSAL" : ACCOUNT_3["BRIDGE_PORTS"] if MT4_ENABLED else None,
        },
    }

def get_symbol_summary(symbol: str) -> str:
    """Pata muhtasari wa symbol kwa urahisi wa kusoma."""
    d = ALL_SYMBOLS.get(symbol)
    if not d:
        return f"{symbol}: Haijulikani"
    return (
        f"{symbol} | {d['display_name']} | "
        f"pip={d['pip_size']} | "
        f"pv={d['pip_value_per_lot']}$/lot | "
        f"spread={d['spread_typical_pips']}p | "
        f"SL={d['default_sl_pips']}p TP={d['default_tp_pips']}p"
    )

# ══════════════════════════════════════════════════════════════════════════════
# §36 ║ VALIDATION — Startup Checklist 30+ Checks
# ══════════════════════════════════════════════════════════════════════════════

def validate_config() -> List[str]:
    """
    Thibitisha mipangilio yote na rudisha orodha ya makosa.
    Inafanya ukaguzi 35+ wa kina.
    """
    errors: List[str] = []
    warnings: List[str] = []

    # ── Account checks ─────────────────────────────────────────────────────────
    active = get_active_accounts()
    if not active:
        errors.append("❌ Hakuna account iliyowezeshwa (check ACCOUNT selector)")

    for acct in [ACCOUNT_1, ACCOUNT_2]:
        if acct["ENABLED"]:
            label = get_account_label(acct)
            if acct["LOGIN"] == 0:
                errors.append(f"❌ {label}: LOGIN haijawekwa (0)")
            if not acct["PASSWORD"]:
                errors.append(f"❌ {label}: PASSWORD haijawekwa")
            if not acct["SERVER"]:
                errors.append(f"❌ {label}: SERVER haijawekwa")

    if MT4_ENABLED and ACCOUNT_3["ENABLED"]:
        if ACCOUNT_3["LOGIN"] == 0:
            errors.append("❌ ACCOUNT_3 (MT4): LOGIN haijawekwa")
        if not ACCOUNT_3["PASSWORD"]:
            errors.append("❌ ACCOUNT_3 (MT4): PASSWORD haijawekwa")
        if not ACCOUNT_3["SERVER"]:
            errors.append("❌ ACCOUNT_3 (MT4): SERVER haijawekwa")

    # ── Telegram checks ────────────────────────────────────────────────────────
    if TELEGRAM_CONFIG["ENABLED"]:
        if not TELEGRAM_CONFIG["BOT_TOKEN"]:
            errors.append("❌ TELEGRAM: BOT_TOKEN haijawekwa")
        if not TELEGRAM_CONFIG["CHAT_ID"]:
            errors.append("❌ TELEGRAM: CHAT_ID haijawekwa")
        tok = TELEGRAM_CONFIG["BOT_TOKEN"]
        if tok and ":" not in tok:
            errors.append("❌ TELEGRAM: BOT_TOKEN inaonekana si sahihi (lazima iwe na ':')")

    # ── Risk checks ────────────────────────────────────────────────────────────
    rp = RISK_CONFIG["RISK_PCT_PER_TRADE"]
    if not 0 < rp <= 0.10:
        errors.append(f"❌ RISK_PCT_PER_TRADE {rp} lazima iwe kati ya 0 na 0.10")

    if RISK_CONFIG["MAX_DAILY_LOSS_PCT"] > 0.20:
        warnings.append(f"⚠️  MAX_DAILY_LOSS_PCT={RISK_CONFIG['MAX_DAILY_LOSS_PCT']:.0%} ni kubwa sana")

    if RISK_CONFIG["MAX_TOTAL_POSITIONS"] > 50:
        warnings.append("⚠️  MAX_TOTAL_POSITIONS > 50 — hatari ya overexposure")

    # ── Symbol checks ──────────────────────────────────────────────────────────
    if not ALL_SYMBOLS:
        errors.append("❌ ALL_SYMBOLS ni tupu")

    for sym, data in ALL_SYMBOLS.items():
        if data.get("pip_size", 0) <= 0:
            errors.append(f"❌ Symbol {sym}: pip_size={data.get('pip_size')} si sahihi")
        if data.get("min_lot", 0) <= 0:
            errors.append(f"❌ Symbol {sym}: min_lot si sahihi")
        if data.get("max_lot", 0) <= data.get("min_lot", 0):
            errors.append(f"❌ Symbol {sym}: max_lot lazima iwe > min_lot")

    # ── Bridge port checks ─────────────────────────────────────────────────────
    all_ports: List[int] = []
    for acct in [ACCOUNT_1, ACCOUNT_2, ACCOUNT_3]:
        for port in acct["BRIDGE_PORTS"].values():
            if port in all_ports:
                errors.append(f"❌ Bridge port {port} inatumika mara mbili!")
            all_ports.append(port)
            if not (1024 <= port <= 65535):
                errors.append(f"❌ Bridge port {port} si sahihi")

    # ── Signal config checks ───────────────────────────────────────────────────
    sc = SIGNAL_CONFIG
    if sc["MIN_CONFIDENCE"] < 0.40 or sc["MIN_CONFIDENCE"] > 0.99:
        errors.append(f"❌ MIN_CONFIDENCE={sc['MIN_CONFIDENCE']} si sahihi")
    if sc["MIN_RR_RATIO"] < 1.0:
        errors.append(f"❌ MIN_RR_RATIO={sc['MIN_RR_RATIO']} lazima iwe >= 1.0")

    weights_sum = sum(sc["WEIGHTS"].values())
    if abs(weights_sum - 100) > 5:
        warnings.append(f"⚠️  Signal WEIGHTS jumla={weights_sum} (ilipaswa kuwa 100)")

    # ── Position config checks ─────────────────────────────────────────────────
    pc = POSITION_CONFIG
    if pc["PARTIAL_CLOSE_PCT_AT_TP1"] + pc["PARTIAL_CLOSE_PCT_AT_TP2"] > 1.5:
        warnings.append("⚠️  Partial close percentages zinaweza kuzidi lot")

    # ── Live mode safety ───────────────────────────────────────────────────────
    if LIVE_MODE and not PAPER_TRADING:
        has_demo = any(
            a.get("IS_DEMO", True) for a in active
        )
        if has_demo:
            warnings.append(
                "⚠️  LIVE_MODE=True lakini IS_DEMO=True — "
                "utakuwa ukifanya biashara kwenye demo hata LIVE_MODE=True"
            )

    if LIVE_MODE and any(a["LOGIN"] == 0 for a in active if a["ENABLED"]):
        errors.append("❌ LIVE_MODE=True lakini LOGIN ya account ni 0")

    # ── FXStreet checks ────────────────────────────────────────────────────────
    if FXSTREET_CONFIG["ENABLED"]:
        if not FXSTREET_CONFIG["BASE_URL"]:
            errors.append("❌ FXSTREET: BASE_URL haijawekwa")

    # ── Directory checks ───────────────────────────────────────────────────────
    for dname, dpath in [("LOGS", LOGS_DIR), ("DATA", DATA_DIR),
                          ("DB", DB_DIR), ("STATE", STATE_DIR)]:
        if not os.path.isdir(dpath):
            warnings.append(f"⚠️  Saraka {dname} ({dpath}) haipo — itaundwa")

    # Rudisha matokeo
    all_issues = errors + warnings
    return all_issues

def get_config_summary() -> Dict[str, Any]:
    """Pata muhtasari wa mipangilio."""
    active = get_active_accounts()
    return {
        "version"               : VERSION,
        "live_mode"             : LIVE_MODE,
        "paper_trading"         : PAPER_TRADING,
        "accounts_active"       : len(active),
        "account_selector"      : get_account_selector_label(),
        "symbols_total"         : len(ALL_SYMBOLS),
        "symbols_exness"        : len(EXNESS_SYMBOLS),
        "symbols_deriv"         : len(DERIV_SYMBOLS),
        "symbols_synthetic"     : len(SYNTHETIC_SYMBOLS),
        "telegram_enabled"      : TELEGRAM_CONFIG["ENABLED"],
        "fxstreet_enabled"      : FXSTREET_CONFIG["ENABLED"],
        "risk_per_trade"        : f"{RISK_CONFIG['RISK_PCT_PER_TRADE']*100:.1f}%",
        "max_daily_loss"        : f"{RISK_CONFIG['MAX_DAILY_LOSS_PCT']*100:.1f}%",
        "min_confidence"        : SIGNAL_CONFIG["MIN_CONFIDENCE"],
        "min_rr"                : SIGNAL_CONFIG["MIN_RR_RATIO"],
        "bridge_ports"          : {
            "exness_mt5"        : ACCOUNT_1["BRIDGE_PORTS"],
            "deriv_mt5"         : ACCOUNT_2["BRIDGE_PORTS"],
            "mt4"               : ACCOUNT_3["BRIDGE_PORTS"],
        },
        "base_dir"              : BASE_DIR,
    }

def startup_checklist() -> Tuple[bool, List[str]]:
    """
    Fanya startup checklist kamili.

    Returns:
        (all_ok: bool, messages: List[str])
    """
    issues   = validate_config()
    errors   = [i for i in issues if i.startswith("❌")]
    warnings = [i for i in issues if i.startswith("⚠️")]

    msgs: List[str] = []
    msgs.append(f"{'='*60}")
    msgs.append(f"  🤖 NanoBot AI v{VERSION} — Startup Checklist")
    msgs.append(f"{'='*60}")

    # Account status
    active = get_active_accounts()
    msgs.append(f"\n📋 ACCOUNTS ({get_account_selector_label()}):")
    for a in active:
        label   = get_account_label(a)
        login   = a.get("LOGIN", 0)
        demo    = " [DEMO]" if a.get("IS_DEMO") else " [LIVE ⚠️]"
        has_creds = login != 0 and bool(a.get("PASSWORD"))
        creds_ok  = "✅" if has_creds else "❌"
        msgs.append(f"  {creds_ok} {label} Login={login}{demo}")

    # Symbol counts
    msgs.append(f"\n📊 SYMBOLS:")
    msgs.append(f"  ✅ Exness symbols : {len(EXNESS_SYMBOLS)}")
    msgs.append(f"  ✅ Deriv symbols  : {len(DERIV_SYMBOLS)}")
    msgs.append(f"  ✅ Synthetic      : {len(SYNTHETIC_SYMBOLS)}")
    msgs.append(f"  ✅ Total          : {len(ALL_SYMBOLS)}")

    # Bridge ports
    msgs.append(f"\n🌉 BRIDGE PORTS:")
    msgs.append(f"  Exness MT5  : {ACCOUNT_1['BRIDGE_PORTS']}")
    msgs.append(f"  Deriv  MT5  : {ACCOUNT_2['BRIDGE_PORTS']}")
    msgs.append(f"  MT4 Univ    : {ACCOUNT_3['BRIDGE_PORTS']}")

    # Telegram
    tg_ok = bool(TELEGRAM_CONFIG["BOT_TOKEN"] and TELEGRAM_CONFIG["CHAT_ID"])
    msgs.append(f"\n📱 TELEGRAM: {'✅ Configured' if tg_ok else '❌ Not configured'}")

    # FXStreet
    msgs.append(f"📰 FXSTREET: {'✅ Enabled' if FXSTREET_CONFIG['ENABLED'] else '❌ Disabled'}")

    # Risk
    msgs.append(f"\n⚠️  RISK:")
    msgs.append(f"  Risk/trade  : {RISK_CONFIG['RISK_PCT_PER_TRADE']*100:.1f}%")
    msgs.append(f"  Daily limit : {RISK_CONFIG['MAX_DAILY_LOSS_PCT']*100:.1f}%")
    msgs.append(f"  Max DD      : {RISK_CONFIG['MAX_TOTAL_DRAWDOWN_PCT']*100:.1f}%")

    # Live mode warning
    msgs.append(f"\n🚦 MODE:")
    if LIVE_MODE and not PAPER_TRADING:
        msgs.append(f"  ⚡ LIVE MODE — PESA HALISI!")
    elif LIVE_MODE and PAPER_TRADING:
        msgs.append(f"  📄 Paper Trading (LIVE_MODE=True lakini PAPER=True)")
    else:
        msgs.append(f"  🧪 Simulation / Demo Mode")

    # Errors and warnings
    if errors:
        msgs.append(f"\n❌ MAKOSA ({len(errors)}):")
        for e in errors:
            msgs.append(f"  {e}")
    if warnings:
        msgs.append(f"\n⚠️  MAONYO ({len(warnings)}):")
        for w in warnings:
            msgs.append(f"  {w}")

    all_ok = len(errors) == 0
    status = "✅ TAYARI KUANZA" if all_ok else f"❌ FIX MAKOSA {len(errors)} KWANZA"
    msgs.append(f"\n{'='*60}")
    msgs.append(f"  {status}")
    msgs.append(f"{'='*60}\n")

    return all_ok, msgs

# ══════════════════════════════════════════════════════════════════════════════
# §37 ║ PRINT HELPERS — Demo na Debug Functions
# ══════════════════════════════════════════════════════════════════════════════

def print_lot_table(
    symbol      : str = "XAUUSDm",
    balance     : float = 10000.0,
    sl_pips_list: Optional[List[int]] = None,
) -> None:
    """Chapisha jedwali la lot sizes."""
    if sl_pips_list is None:
        sl_pips_list = [50, 100, 150, 200, 300]
    risk_pcts = [0.005, 0.01, 0.02, 0.03]

    print(f"\n{'='*70}")
    print(f"  LOT TABLE: {symbol} | Balance: ${balance:,.0f}")
    print(f"{'='*70}")
    header = f"{'SL(pips)':>10}"
    for rp in risk_pcts:
        header += f"  Risk {rp*100:.1f}%"
    print(header)
    print("-" * 70)
    for sl_p in sl_pips_list:
        row = f"{sl_p:>10}"
        for rp in risk_pcts:
            lot = compute_lot_size_risk(balance, rp, sl_p, symbol)
            row += f"  {lot:>9.3f}"
        print(row)
    print(f"{'='*70}\n")

def print_symbol_info(symbol: str) -> None:
    """Chapisha taarifa za symbol."""
    print(get_symbol_summary(symbol))

def print_all_symbols_by_category() -> None:
    """Chapisha symbols zote zimegawanywa kwa category."""
    categories: Dict[str, List[str]] = {}
    for sym, data in ALL_SYMBOLS.items():
        cat = data.get("category", "other")
        categories.setdefault(cat, []).append(sym)

    print(f"\n{'='*60}")
    print(f"  ALL SYMBOLS ({len(ALL_SYMBOLS)} total)")
    print(f"{'='*60}")
    for cat, syms in sorted(categories.items()):
        broker_marks = {}
        for s in syms:
            b = data.get("broker","?")
            broker_marks[s] = "E" if get_broker_for_symbol(s)=="EXNESS" else "D"
        print(f"\n  [{cat.upper()}] ({len(syms)} symbols):")
        for s in sorted(syms):
            mark = "E" if get_broker_for_symbol(s) == "EXNESS" else "D"
            info = ALL_SYMBOLS[s]
            print(f"    [{mark}] {s:<35} pip={info['pip_size']}")
    print(f"\n  E=Exness | D=Deriv\n{'='*60}\n")


# ══════════════════════════════════════════════════════════════════════════════
# §38 ║ LEGACY COMPATIBILITY — Backward compatible na version za zamani
# ══════════════════════════════════════════════════════════════════════════════
#
#  Hii inasaidia faili za zamani (SIGNAL_ENGINE.py, TRADE_EXECUTOR.py, n.k.)
#  ziendelee kufanya kazi bila mabadiliko makubwa.
#

# Legacy symbol list (kutoka config.py ya zamani)
ALLOWED_SYMBOLS: List[str] = ALL_SYMBOL_NAMES

DEFAULT_SYMBOL      : str   = "XAUUSDm"
ENTRY_TIMEFRAME     : str   = "M5"
HTF_TIMEFRAME       : str   = "H1"
EXTRA_HTF_TIMEFRAME : str   = "H4"
FETCH_BARS          : int   = 800
HTF_FETCH_BARS      : int   = 400
VALID_TIMEFRAMES    : List[str] = list(TIMEFRAME_CONFIG.keys())
BARS_CONFIG         : Dict[str, int] = {
    tf: d["bars"] for tf, d in TIMEFRAME_CONFIG.items()
}

# Legacy risk vars
RISK_PCT            : float = RISK_CONFIG["RISK_PCT_PER_TRADE"]
LOT_SIZE            : Optional[float] = None
LAYER_LOTS          : List[float] = [0.01, 0.01, 0.02]
SL_ATR_MULT         : float = 1.2
MIN_REWARD_RATIO    : float = SIGNAL_CONFIG["MIN_RR_RATIO"]
MAX_REWARD_RATIO    : float = 4.0
ABSOLUTE_MAX_LOT_PER_ORDER  : float = RISK_CONFIG["MAX_LOT_PER_ORDER"]
ABSOLUTE_MAX_OPEN_LOTS      : float = RISK_CONFIG["MAX_TOTAL_LOT"]
MAX_OPEN_PER_SETUP          : int   = RISK_CONFIG["MAX_POSITIONS_PER_SYMBOL"]

# Legacy signal vars
CONFIDENCE_THRESHOLD: float = SIGNAL_CONFIG["MIN_CONFIDENCE"]
HTF_ALIGNMENT_MIN   : float = 0.45
STRONG_CONFIDENCE   : float = 0.70
WEAK_CONFIDENCE     : float = 0.55
REVERSAL_RCM_THRESHOLD: float = 65.0

# Legacy indicator vars
ATR_PERIOD          : int   = INDICATOR_CONFIG["ATR"]["period"]
RSI_PERIOD          : int   = INDICATOR_CONFIG["RSI"]["period_fast"]
RSI_OVERBOUGHT      : float = float(INDICATOR_CONFIG["RSI"]["overbought"])
RSI_OVERSOLD        : float = float(INDICATOR_CONFIG["RSI"]["oversold"])
EMA_HTF_PERIOD      : int   = 50
SMA_HTF_PERIOD      : int   = 100
DEFAULT_LOOKBACK    : int   = 80
MIN_BARS_REQUIRED   : int   = SIGNAL_CONFIG["MIN_BARS_REQUIRED"]

# Legacy liquidity vars
VOLUME_PROFILE_BINS     : int   = 80
IMBALANCE_GRID_BINS     : int   = 50
SWEEP_WICK_THRESHOLD    : float = 0.5
STOP_RUN_VOLUME_MULT    : float = 1.5
ICEBERG_VOLUME_SPIKE    : float = 2.0
OB_BODY_MULTIPLIER      : float = float(SIGNAL_CONFIG["ICT_CONFIG"]["OB_BODY_MULT"])
FVG_MIN_GAP_ATR_MULT    : float = float(SIGNAL_CONFIG["ICT_CONFIG"]["FVG_MIN_GAP_ATR_MULT"])
FVG_VISIT_LIMIT         : int   = SIGNAL_CONFIG["ICT_CONFIG"]["FVG_MAX_VISITS"]

# Legacy executor vars
MAGIC               : int   = MAGIC_NUMBER_CONFIG["EXNESS_BASE"]
TRADE_COMMENT       : str   = "NanoBot_AI_v15"
CHECK_INTERVAL_SEC  : int   = 10
TRAILING_ATR_MULT   : float = POSITION_CONFIG["TRAILING_ATR_MULT"]
KILL_ZONE_SESSIONS  : List[Tuple[int,int]] = [(7,10),(13,16),(8,17)]
ACCOUNT_CURRENCY    : str   = "USD"

# Legacy logging vars
LOG_DIR             : str   = LOGS_DIR
BACKTEST_DIR_LEGACY : str   = BACKTEST_DIR
LOG_FORMAT          : str   = LOGGING_CONFIG["FORMAT"]
LOG_LEVEL           : str   = LOGGING_CONFIG["LEVEL"]
LOG_TO_FILE         : bool  = LOGGING_CONFIG["LOG_TO_FILE"]
LOG_FILENAME        : str   = MAIN_LOG_FILE

# Legacy advanced vars
CONFIDENCE_TEMP         : float = 6.0
REVERSAL_SL_MULT        : float = 1.2
ABSORPTION_VOLUME_MULT  : float = 1.5
DISPLACEMENT_PRICE_MULT : float = 0.8
VOLATILITY_LOW_RATIO    : float = 0.7
VOLATILITY_HIGH_RATIO   : float = 1.3
MIN_CLUSTER_VOLUME_PCT  : float = 0.1

# ══════════════════════════════════════════════════════════════════════════════
# §39 ║ ENVIRONMENT VARIABLES GUIDE
# ══════════════════════════════════════════════════════════════════════════════
#
#  JINSI YA KUWEKA ENV VARIABLES (Njia Salama):
#  ─────────────────────────────────────────────
#
#  Linux / macOS (weka kwenye ~/.bashrc au ~/.zshrc):
#    export EXNESS_LOGIN="12345678"
#    export EXNESS_PASSWORD="nenosiri_lako_hapa"
#    export EXNESS_SERVER="Exness-MT5Real4"
#    export DERIV_MT5_LOGIN="87654321"
#    export DERIV_MT5_PASSWORD="nenosiri_la_deriv"
#    export DERIV_MT5_SERVER="Deriv-Server"
#    export MT4_LOGIN="11223344"
#    export MT4_PASSWORD="nenosiri_mt4"
#    export MT4_SERVER="Exness-MT4Real4"
#    export TELEGRAM_BOT_TOKEN="1234567890:ABCdefGHIjklMNOpqrSTUvwxYZ"
#    export TELEGRAM_CHAT_ID="-1001234567890"
#
#  Windows (Command Prompt):
#    set EXNESS_LOGIN=12345678
#    set EXNESS_PASSWORD=nenosiri_lako
#    setx EXNESS_LOGIN "12345678"   (permanent)
#
#  Windows (PowerShell):
#    $env:EXNESS_LOGIN = "12345678"
#    [System.Environment]::SetEnvironmentVariable("EXNESS_LOGIN","12345678","User")
#
#  Docker / docker-compose:
#    environment:
#      - EXNESS_LOGIN=12345678
#      - EXNESS_PASSWORD=nenosiri
#
#  .env file (kwa python-dotenv):
#    pip install python-dotenv
#    Unda .env file:
#      EXNESS_LOGIN=12345678
#      EXNESS_PASSWORD=nenosiri_lako
#    Ongeza kwenye config au main.py:
#      from dotenv import load_dotenv
#      load_dotenv()
#
# ENV_VARIABLES_REQUIRED kama (dict ya mwongozo):
ENV_VARIABLES_GUIDE: Dict[str, Dict[str, str]] = {
    "EXNESS_LOGIN"          : {"required": "kama Exness enabled", "example": "12345678"},
    "EXNESS_PASSWORD"       : {"required": "kama Exness enabled", "example": "••••••••"},
    "EXNESS_SERVER"         : {"required": "kama Exness enabled", "example": "Exness-MT5Real4"},
    "DERIV_MT5_LOGIN"       : {"required": "kama Deriv MT5 enabled","example": "87654321"},
    "DERIV_MT5_PASSWORD"    : {"required": "kama Deriv enabled",   "example": "••••••••"},
    "DERIV_MT5_SERVER"      : {"required": "kama Deriv enabled",   "example": "Deriv-Server"},
    "MT4_LOGIN"             : {"required": "kama MT4 enabled",     "example": "11223344"},
    "MT4_PASSWORD"          : {"required": "kama MT4 enabled",     "example": "••••••••"},
    "MT4_SERVER"            : {"required": "kama MT4 enabled",     "example": "Exness-MT4Real4"},
    "TELEGRAM_BOT_TOKEN"    : {"required": "daima",                "example": "1234567890:ABC..."},
    "TELEGRAM_CHAT_ID"      : {"required": "daima",                "example": "-1001234567890"},
    "TELEGRAM_BACKUP_CHAT_ID":{"required": "hiari",               "example": "-1009876543210"},
    "NANOBOT_BASE_DIR"      : {"required": "hiari",                "example": "/home/user/nanobot"},
    "NANOBOT_DEBUG"         : {"required": "hiari",                "example": "1"},
}

# ══════════════════════════════════════════════════════════════════════════════
# §40 ║ FULL CONFIG DICT — Kwa faili zinazohitaji dict moja
# ══════════════════════════════════════════════════════════════════════════════

FULL_CONFIG: Dict[str, Any] = {
    "version"               : VERSION,
    "live_mode"             : LIVE_MODE,
    "paper_trading"         : PAPER_TRADING,
    "account_selector"      : ACCOUNT,
    "mt5_enabled"           : MT5_ENABLED,
    "mt4_enabled"           : MT4_ENABLED,
    "account_1"             : ACCOUNT_1,
    "account_2"             : ACCOUNT_2,
    "account_3"             : ACCOUNT_3,
    "telegram"              : TELEGRAM_CONFIG,
    "fxstreet"              : FXSTREET_CONFIG,
    "risk"                  : RISK_CONFIG,
    "lot_sizing"            : LOT_SIZING_CONFIG,
    "position"              : POSITION_CONFIG,
    "signal"                : SIGNAL_CONFIG,
    "session"               : SESSION_CONFIG,
    "indicators"            : INDICATOR_CONFIG,
    "volatility"            : VOLATILITY_CONFIG,
    "correlation"           : CORRELATION_CONFIG,
    "magic_numbers"         : MAGIC_NUMBER_CONFIG,
    "slippage"              : SLIPPAGE_CONFIG,
    "spike"                 : SPIKE_CONFIG,
    "health"                : HEALTH_CONFIG,
    "fibonacci"             : FIB_CONFIG,
    "trading_modes"         : TRADING_MODES,
    "performance"           : PERFORMANCE_CONFIG,
    "learning"              : LEARNING_CONFIG,
    "backtest"              : BACKTEST_CONFIG,
    "logging"               : LOGGING_CONFIG,
    "timeframes"            : TIMEFRAME_CONFIG,
    "symbols"               : {
        "exness"            : EXNESS_SYMBOLS,
        "deriv"             : DERIV_SYMBOLS,
        "all"               : ALL_SYMBOLS,
    },
    "paths"                 : {
        "base"              : BASE_DIR,
        "logs"              : LOGS_DIR,
        "data"              : DATA_DIR,
        "db"                : DB_DIR,
        "state"             : STATE_DIR,
        "reports"           : REPORTS_DIR,
        "cache"             : CACHE_DIR,
        "backtest"          : BACKTEST_DIR,
        "exports"           : EXPORTS_DIR,
    },
}

def get_full_config() -> Dict[str, Any]:
    """Rudisha config dict nzima iliyosasishwa."""
    return FULL_CONFIG.copy()

def get_config(
    symbol      : str   = None,
    entry_tf    : str   = None,
    htf_tf      : str   = None,
) -> Dict[str, Any]:
    """
    Pata mipangilio iliyobinafsishwa kwa symbol na timeframe.
    (Backward compatible na config.py ya zamani)
    """
    cfg = EXECUTOR_CONFIG.copy()
    if symbol:
        if symbol not in ALL_SYMBOLS:
            raise ValueError(f"Symbol '{symbol}' haipo kwenye ALL_SYMBOLS")
        cfg["SYMBOL"] = symbol
    if entry_tf:
        if entry_tf not in VALID_TIMEFRAMES:
            raise ValueError(f"Timeframe '{entry_tf}' si sahihi")
        cfg["ENTRY_TIMEFRAME"] = entry_tf
        cfg["FETCH_BARS"] = BARS_CONFIG.get(entry_tf, 800)
    if htf_tf:
        cfg["HTF_TIMEFRAME"] = htf_tf
        cfg["HTF_FETCH_BARS"] = BARS_CONFIG.get(htf_tf, 400)
    return cfg

# ══════════════════════════════════════════════════════════════════════════════
# §41 ║ MAIN BLOCK — Endesha moja kwa moja kwa ukaguzi
# ══════════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    import sys
    args = sys.argv[1:]

    if not args or args[0] == "check":
        # Fanya startup checklist
        ok, msgs = startup_checklist()
        for m in msgs:
            print(m)
        sys.exit(0 if ok else 1)

    elif args[0] == "symbols":
        print_all_symbols_by_category()

    elif args[0] == "lots":
        sym = args[1] if len(args) > 1 else "XAUUSDm"
        bal = float(args[2]) if len(args) > 2 else 10000.0
        print_lot_table(sym, bal)

    elif args[0] == "symbol":
        sym = args[1] if len(args) > 1 else "XAUUSDm"
        print_symbol_info(sym)

    elif args[0] == "sl-tp":
        sym   = args[1] if len(args) > 1 else "XAUUSDm"
        entry = float(args[2]) if len(args) > 2 else 2400.0
        dirn  = args[3] if len(args) > 3 else "BUY"
        sl_p  = float(args[4]) if len(args) > 4 else 150.0
        result= compute_sl_tp(sym, entry, dirn, sl_pips=sl_p)
        print(f"\nSL/TP kwa {sym} {dirn} @ {entry}")
        for k, v in result.items():
            print(f"  {k:12} : {v}")

    elif args[0] == "summary":
        s = get_config_summary()
        print("\n=== CONFIG SUMMARY ===")
        for k, v in s.items():
            print(f"  {k:25}: {v}")

    elif args[0] == "account":
        s = get_account_summary()
        print("\n=== ACCOUNT SUMMARY ===")
        print(f"  Selector: {s['selector']}")
        print(f"  Count   : {s['account_count']}")
        for a in s["accounts"]:
            print(f"  - {a['label']} ({a['platform']}) demo={a['is_demo']}")

    else:
        print("MATUMIZI:")
        print("  python CONFIG.py check          → Startup checklist")
        print("  python CONFIG.py symbols        → Symbols zote")
        print("  python CONFIG.py lots XAUUSDm 10000")
        print("  python CONFIG.py symbol XAUUSDm")
        print("  python CONFIG.py sl-tp XAUUSDm 2400 BUY 150")
        print("  python CONFIG.py summary")
        print("  python CONFIG.py account")


# ══════════════════════════════════════════════════════════════════════════════
# §42 ║ SYMBOL SCORING WEIGHTS — Per category multipliers
# ══════════════════════════════════════════════════════════════════════════════

SYMBOL_SCORING: Dict[str, Any] = {
    # Category-based confidence multipliers
    "CATEGORY_MULT": {
        "metal"         : 1.10,   # Gold/Silver ina signals nzuri
        "forex_major"   : 1.00,   # Standard
        "forex_minor"   : 0.95,   # Minor ina liquidity kidogo
        "forex_exotic"  : 0.85,   # Exotic ina spread kubwa
        "index"         : 1.05,   # Indices ina trend nzuri
        "energy"        : 0.90,   # Energy ina volatility kubwa
        "crypto"        : 0.80,   # Crypto ina noise nyingi
        "synthetic"     : 1.00,   # Synthetic — inategemea aina
    },

    # Session quality multipliers kwa category
    "SESSION_CATEGORY_MULT": {
        "forex_major"   : {"LONDON": 1.2, "NY_LONDON_OVL": 1.3, "NEW_YORK": 1.1},
        "forex_minor"   : {"LONDON": 1.15,"NY_LONDON_OVL": 1.2, "NEW_YORK": 1.0},
        "metal"         : {"LONDON": 1.1, "NY_LONDON_OVL": 1.2, "NEW_YORK": 1.2},
        "index"         : {"NEW_YORK": 1.3,"NY_LONDON_OVL": 1.2, "LONDON": 1.0},
        "energy"        : {"NEW_YORK": 1.2,"NY_LONDON_OVL": 1.1, "LONDON": 1.0},
        "crypto"        : {"NEW_YORK": 1.1,"NY_LONDON_OVL": 1.1, "LONDON": 1.0},
        "synthetic"     : {"ANY": 1.0},  # Synthetic hazitegemei session
    },

    # Minimum confluence factors kwa category
    "MIN_CONFLUENCE_BY_CATEGORY": {
        "metal"         : 3,
        "forex_major"   : 3,
        "forex_minor"   : 4,   # Zinahitaji zaidi
        "forex_exotic"  : 5,   # Zaidi sana
        "index"         : 3,
        "energy"        : 4,
        "crypto"        : 4,
        "synthetic"     : 2,   # Synthetic zina structure tofauti
    },
}

# ══════════════════════════════════════════════════════════════════════════════
# §43 ║ ANTI-REVENGE TRADING CONFIG
# ══════════════════════════════════════════════════════════════════════════════

ANTI_REVENGE_CONFIG: Dict[str, Any] = {
    "ENABLED"               : True,
    "MAX_CONSECUTIVE_LOSSES": 3,
    "COOLDOWN_MINUTES"      : 60,      # Subiri dakika 60 baada ya hasara 3
    "LOT_REDUCTION_PCT"     : 0.50,    # Punguza lot 50% baada ya cooldown
    "FULL_RESTORE_AFTER_N_WINS": 2,    # Rejesha lot baada ya wins 2
    "SAME_SYMBOL_BLOCK"     : True,    # Zui symbol iliyopoteza
    "SAME_SYMBOL_COOLDOWN_MIN": 30,    # Subiri dakika 30 kwa symbol iliyopoteza
    "MAX_SAME_DAY_RETRIES"  : 2,       # Max jaribu tena kwa symbol moja siku moja
}

# ══════════════════════════════════════════════════════════════════════════════
# §44 ║ EXECUTION QUALITY MONITOR
# ══════════════════════════════════════════════════════════════════════════════

EXEC_QUALITY_CONFIG: Dict[str, Any] = {
    "TRACK_SLIPPAGE"        : True,
    "TRACK_FILL_TIME"       : True,
    "TRACK_SPREAD_AT_ENTRY" : True,
    "ALERT_ON_HIGH_SLIPPAGE": True,
    "HIGH_SLIPPAGE_PIPS"    : 3.0,
    "TARGET_FILL_TIME_MS"   : 100,    # Target < 100ms
    "MAX_FILL_TIME_MS"       : 1000,  # Alert kama > 1000ms
    "QUALITY_SCORE_WEIGHTS" : {
        "slippage"          : 0.40,
        "fill_time"         : 0.30,
        "spread"            : 0.30,
    },
}

# ══════════════════════════════════════════════════════════════════════════════
# §45 ║ HTF BIAS TRACKER — Kufuatilia HTF mwelekeo
# ══════════════════════════════════════════════════════════════════════════════

HTF_BIAS_CONFIG: Dict[str, Any] = {
    "ENABLED"               : True,
    "PRIMARY_TF"            : "H4",
    "SECONDARY_TF"          : "D1",
    "TERTIARY_TF"           : "W1",
    "EMA_PERIODS"           : [20, 50, 200],
    "BIAS_METHODS"          : ["EMA_STACK", "STRUCTURE", "VWAP"],
    "REQUIRE_CONFLUENCE"    : True,    # Lazima njia 2+ zikubaliane
    "BIAS_STRENGTH_TABLE"   : {
        # (methods_agreeing / total_methods) → strength
        1.0: "STRONG",
        0.7: "MODERATE",
        0.5: "WEAK",
        0.0: "NEUTRAL",
    },
    "BLOCK_COUNTER_BIAS"    : True,    # Zuia signals zinazopinga HTF
    "COUNTER_BIAS_PENALTY"  : 0.15,    # Punguza confidence 15% kwa counter
}

# ══════════════════════════════════════════════════════════════════════════════
# §46 ║ MTF MANAGER CONFIG — Multi-Timeframe Analysis
# ══════════════════════════════════════════════════════════════════════════════

MTF_CONFIG: Dict[str, Any] = {
    "ENABLED"               : True,
    "TIMEFRAME_STACK"       : ["M5", "M15", "H1", "H4", "D1"],
    "ENTRY_TF"              : "M5",
    "CONFIRMATION_TF"       : "M15",
    "BIAS_TF"               : "H1",
    "HTF_1"                 : "H4",
    "HTF_2"                 : "D1",
    "MIN_ALIGNMENT"         : 3,       # Angalau TF 3 lazima zikubaliane
    "ALIGNMENT_WEIGHTS"     : {
        "D1": 0.30,
        "H4": 0.25,
        "H1": 0.20,
        "M15": 0.15,
        "M5": 0.10,
    },
    "CONFLUENCE_THRESHOLD"  : 0.60,   # MTF alignment 60%+ = valid
}

# ══════════════════════════════════════════════════════════════════════════════
# §47 ║ POSITION SYNC CONFIG — Sync kati ya Python na EA
# ══════════════════════════════════════════════════════════════════════════════

SYNC_CONFIG: Dict[str, Any] = {
    "ENABLED"               : True,
    "SYNC_INTERVAL_SEC"     : 30,
    "FULL_SYNC_INTERVAL_SEC": 300,    # Full sync kila dakika 5
    "MAX_SYNC_RETRIES"      : 3,
    "SYNC_ON_STARTUP"       : True,
    "DETECT_EXTERNAL_CLOSE" : True,   # Gundua positions zilizofungwa nje
    "RECONCILE_ON_MISMATCH" : True,   # Rekebisha kama Python na EA hazilingani
    "LOG_SYNC_EVENTS"       : False,  # Log sync events (verbose)
}

# ══════════════════════════════════════════════════════════════════════════════
# §48 ║ CANDLE PATTERN CONFIG — Mifumo ya mishumaa
# ══════════════════════════════════════════════════════════════════════════════

CANDLE_CONFIG: Dict[str, Any] = {
    "ENABLED"               : True,
    "PATTERNS"              : [
        "HAMMER", "INVERTED_HAMMER", "SHOOTING_STAR", "HANGING_MAN",
        "DOJI", "DRAGONFLY_DOJI", "GRAVESTONE_DOJI", "LONG_LEGGED_DOJI",
        "BULLISH_ENGULFING", "BEARISH_ENGULFING",
        "MORNING_STAR", "EVENING_STAR",
        "THREE_WHITE_SOLDIERS", "THREE_BLACK_CROWS",
        "PINBAR_BULLISH", "PINBAR_BEARISH",
        "INSIDE_BAR", "OUTSIDE_BAR",
        "MARUBOZU_BULLISH", "MARUBOZU_BEARISH",
    ],
    "MIN_WICK_BODY_RATIO"   : 2.0,    # Wick lazima iwe 2× mwili kwa pinbar
    "MIN_BODY_RANGE_PCT"    : 0.60,   # Mwili lazima uwe 60%+ ya range kwa engulfing
    "WEIGHT_IN_SIGNAL"      : 10,     # Points kwa signal scoring
    "REQUIRE_WITH_STRUCTURE": True,   # Tumia pamoja na OB/FVG tu
}

# ══════════════════════════════════════════════════════════════════════════════
# §49 ║ WYCKOFF CONFIG — Accumulation/Distribution Analysis
# ══════════════════════════════════════════════════════════════════════════════

WYCKOFF_CONFIG: Dict[str, Any] = {
    "ENABLED"               : True,
    "PHASES"                : ["A", "B", "C", "D", "E"],
    "DETECT_SPRING"         : True,
    "DETECT_UPTHRUST"       : True,
    "DETECT_SOS"            : True,   # Sign of Strength
    "DETECT_SOW"            : True,   # Sign of Weakness
    "DETECT_LPS"            : True,   # Last Point of Support
    "DETECT_LPSY"           : True,   # Last Point of Supply
    "MIN_ACCUMULATION_BARS" : 20,
    "MIN_DISTRIBUTION_BARS" : 20,
    "VOLUME_CONFIRM"        : True,
    "WEIGHT_IN_SIGNAL"      : 15,
}

# ══════════════════════════════════════════════════════════════════════════════
# §50 ║ COMPLETE SYMBOL COUNT VERIFICATION
# ══════════════════════════════════════════════════════════════════════════════

_EXNESS_COUNT   = len(EXNESS_SYMBOLS)
_DERIV_COUNT    = len(DERIV_SYMBOLS)
_SYNTH_COUNT    = len(SYNTHETIC_SYMBOLS)
_TOTAL_COUNT    = len(ALL_SYMBOLS)

# Assertion — lazima tuwe na symbols za kutosha
assert _EXNESS_COUNT >= 25,  f"Exness symbols {_EXNESS_COUNT} — zinapaswa kuwa 25+"
assert _DERIV_COUNT  >= 30,  f"Deriv symbols {_DERIV_COUNT} — zinapaswa kuwa 30+"
assert _SYNTH_COUNT  >= 20,  f"Synthetic symbols {_SYNTH_COUNT} — zinapaswa kuwa 20+"
assert _TOTAL_COUNT  >= 55,  f"Total symbols {_TOTAL_COUNT} — zinapaswa kuwa 55+"

# ══════════════════════════════════════════════════════════════════════════════
# §51 ║ CONFIG LOCK — Zui mabadiliko ya bahati mbaya wakati wa runtime
# ══════════════════════════════════════════════════════════════════════════════

_CONFIG_LOADED_AT : float = time.time()
_CONFIG_VERSION   : str   = VERSION

def config_age_seconds() -> float:
    """Muda tangu config ilipakiwa (sekunde)."""
    return time.time() - _CONFIG_LOADED_AT

def is_config_stale(max_age_hours: float = 12.0) -> bool:
    """Angalia kama config imekaa muda mrefu sana."""
    return config_age_seconds() > max_age_hours * 3600

def get_config_fingerprint() -> str:
    """Pata fingerprint ya config (kwa debugging)."""
    import hashlib
    data = f"{VERSION}{_TOTAL_COUNT}{RISK_CONFIG['RISK_PCT_PER_TRADE']}"
    return hashlib.md5(data.encode()).hexdigest()[:8]


# ══════════════════════════════════════════════════════════════════════════════
# §52 ║ CORRELATION PAIRS — Known correlations kwa haraka
# ══════════════════════════════════════════════════════════════════════════════

KNOWN_CORRELATIONS: Dict[str, Dict[str, float]] = {
    # Positive correlations (zinasogea pamoja)
    "XAUUSDm"   : {"XAUUSD": 0.99, "XAGUSDm": 0.85, "EURUSDm": 0.65,
                   "AUDUSDm": 0.55, "GBPUSDm": 0.50},
    "EURUSDm"   : {"EURUSD": 0.99, "GBPUSDm": 0.85, "AUDUSDm": 0.75,
                   "NZDUSDm": 0.70, "XAUUSDm": 0.65},
    "GBPUSDm"   : {"GBPUSD": 0.99, "EURUSDm": 0.85, "GBPJPYm": 0.80,
                   "EURGBPm": -0.90},
    "USDJPYm"   : {"USDJPY": 0.99, "EURJPYm": 0.85, "GBPJPYm": 0.80,
                   "USDCHFm": 0.75},
    "BTCUSDm"   : {"BTCUSD": 0.99, "ETHUSDm": 0.85},
    "USTECHm"   : {"US30m": 0.90, "SPX500m": 0.95, "USTECH": 0.99},
    "Volatility 75 Index": {
        "Volatility 100 Index": 0.60,
        "Volatility 50 Index": 0.55,
    },
    "Crash 500 Index": {"Crash 1000 Index": 0.70, "Boom 500 Index": -0.80},
    "Boom 500 Index":  {"Boom 1000 Index":  0.70, "Crash 500 Index":-0.80},
}

def are_correlated(sym1: str, sym2: str, threshold: float = 0.70) -> bool:
    """Angalia kama symbols mbili zina correlation kubwa."""
    if sym1 == sym2:
        return True
    corr = KNOWN_CORRELATIONS.get(sym1, {}).get(sym2, 0.0)
    if abs(corr) >= threshold:
        return True
    # Angalia kwa upande mwingine
    corr2 = KNOWN_CORRELATIONS.get(sym2, {}).get(sym1, 0.0)
    return abs(corr2) >= threshold

def get_correlation(sym1: str, sym2: str) -> float:
    """Pata correlation kati ya symbols mbili."""
    if sym1 == sym2:
        return 1.0
    c = KNOWN_CORRELATIONS.get(sym1, {}).get(sym2, 0.0)
    if c != 0.0:
        return c
    return KNOWN_CORRELATIONS.get(sym2, {}).get(sym1, 0.0)

# ══════════════════════════════════════════════════════════════════════════════
# §53 ║ RISK PER SYMBOL OVERRIDES — Mipangilio maalum kwa kila symbol
# ══════════════════════════════════════════════════════════════════════════════

SYMBOL_RISK_OVERRIDES: Dict[str, Dict[str, float]] = {
    # Symbols zenye risk zaidi — punguza lot
    "BTCUSDm"               : {"risk_mult": 0.50, "max_lot": 0.01},
    "ETHUSDm"               : {"risk_mult": 0.60, "max_lot": 0.05},
    "BTCUSD"                : {"risk_mult": 0.50, "max_lot": 0.01},
    "ETHUSD"                : {"risk_mult": 0.60, "max_lot": 0.05},
    "USDTRYm"               : {"risk_mult": 0.40, "max_lot": 0.01},
    "USDZARm"               : {"risk_mult": 0.40, "max_lot": 0.01},
    "Volatility 250 Index"  : {"risk_mult": 0.30, "max_lot": 0.01},
    "Volatility 150 Index"  : {"risk_mult": 0.40, "max_lot": 0.05},
    "Jump 100 Index"        : {"risk_mult": 0.35, "max_lot": 0.01},
    "DEX 900 UP Index"      : {"risk_mult": 0.35, "max_lot": 0.01},
    "DEX 900 DOWN Index"    : {"risk_mult": 0.35, "max_lot": 0.01},

    # Symbols nzuri — ongeza kidogo (kama strategy imefanya kazi vizuri)
    "XAUUSDm"               : {"risk_mult": 1.00, "max_lot": 5.0},
    "Volatility 75 Index"   : {"risk_mult": 0.80, "max_lot": 1.0},
    "Step Index"            : {"risk_mult": 1.10, "max_lot": 5.0},
}

def get_symbol_risk_mult(symbol: str) -> float:
    """Pata risk multiplier kwa symbol."""
    override = SYMBOL_RISK_OVERRIDES.get(symbol, {})
    return float(override.get("risk_mult", 1.0))

def get_symbol_max_lot(symbol: str) -> float:
    """Pata max lot override kwa symbol."""
    override = SYMBOL_RISK_OVERRIDES.get(symbol, {})
    base_max = ALL_SYMBOLS.get(symbol, {}).get("max_lot", 5.0)
    return float(override.get("max_lot", base_max))

# ══════════════════════════════════════════════════════════════════════════════
# §54 ║ QUICK REFERENCE — Mwongozo wa haraka wa kutumia CONFIG
# ══════════════════════════════════════════════════════════════════════════════
#
#  JINSI YA KUTUMIA CONFIG KUTOKA FAILI NYINGINE:
#  ─────────────────────────────────────────────────
#
#  1. KUANZISHA:
#     from CONFIG import *
#     # au
#     import CONFIG as cfg
#
#  2. PATA SYMBOL INFO:
#     info = cfg.get_symbol_info("XAUUSDm")
#     pip  = cfg.get_pip_size("XAUUSDm")        # → 0.1
#     pv   = cfg.get_pip_value("XAUUSDm", 0.01) # → 0.01
#
#  3. HESABU LOT:
#     lot = cfg.compute_lot_size_risk(10000, 0.01, 150, "XAUUSDm")
#     lot = cfg.compute_lot_size_ai(10000, 0.01, 150, "XAUUSDm",
#               confidence=0.75, signal_score=72, session="NY_LONDON_OVL")
#
#  4. HESABU SL/TP:
#     sltp = cfg.compute_sl_tp("XAUUSDm", 2400.0, "BUY", sl_pips=150)
#     # Returns: {sl, tp1, tp2, tp3, sl_pips, tp1_pips, ...}
#
#  5. TELEGRAM MESSAGE:
#     msg = cfg.format_telegram_signal("XAUUSDm", "BUY", 2400, 2385, 2430, ...)
#
#  6. PATA ACCOUNTS ZINAZOFANYA KAZI:
#     accounts = cfg.get_active_accounts()
#     label    = cfg.get_account_selector_label()
#
#  7. ANGALIA SESSION:
#     session  = cfg.get_current_session()
#     is_kz, kz_name, mult = cfg.is_kill_zone()
#
#  8. STARTUP CHECK:
#     ok, msgs = cfg.startup_checklist()
#     if not ok: sys.exit(1)
#
#  9. BROKER KWA SYMBOL:
#     broker  = cfg.get_broker_for_symbol("XAUUSDm")    # → "EXNESS"
#     broker2 = cfg.get_broker_for_symbol("XAUUSD")      # → "DERIV"
#
# 10. MAGIC NUMBER:
#     magic = cfg.get_magic("XAUUSDm", "INTRADAY")  # → 130001
#
#  QUICK CHECKS MUHIMU:
#  ──────────────────────
#  cfg.is_synthetic_symbol("Volatility 75 Index")   # → True
#  cfg.is_jpy_pair("USDJPYm")                        # → True
#  cfg.are_correlated("XAUUSDm", "EURUSDm")          # → True
#  cfg.get_symbol_risk_mult("BTCUSDm")               # → 0.50
#  cfg.get_symbol_max_lot("BTCUSDm")                 # → 0.01
#  cfg.get_confidence_min("Volatility 100 Index")    # → 0.65
#

# ══════════════════════════════════════════════════════════════════════════════
# §55 ║ FINAL ASSERTIONS — Hakikisha config ni sahihi kabla ya runtime
# ══════════════════════════════════════════════════════════════════════════════

def _final_assertions() -> None:
    """Fanya assertions za mwisho wakati wa import."""
    # Symbols zinazolingana na broker
    for sym in EXNESS_SYMBOL_LIST:
        assert sym in ALL_SYMBOLS, f"Exness symbol {sym} haipatikani ALL_SYMBOLS"
        assert ALL_SYMBOLS[sym].get("broker") == "EXNESS", \
            f"{sym} broker si EXNESS: {ALL_SYMBOLS[sym].get('broker')}"

    for sym in DERIV_SYMBOL_LIST:
        assert sym in ALL_SYMBOLS, f"Deriv symbol {sym} haipatikani ALL_SYMBOLS"
        assert ALL_SYMBOLS[sym].get("broker") == "DERIV", \
            f"{sym} broker si DERIV: {ALL_SYMBOLS[sym].get('broker')}"

    # Bridge ports hazifanani
    all_ports: List[int] = []
    for acct in [ACCOUNT_1, ACCOUNT_2, ACCOUNT_3]:
        for p in acct["BRIDGE_PORTS"].values():
            assert p not in all_ports, f"Port {p} inatumika mara mbili!"
            all_ports.append(p)

    # Risk config ni sahihi
    assert 0 < RISK_CONFIG["RISK_PCT_PER_TRADE"] <= 0.10, "RISK_PCT ni nje ya mipaka"
    assert RISK_CONFIG["MAX_LOT_PER_ORDER"] > 0, "MAX_LOT_PER_ORDER lazima > 0"

    # Signal config
    assert 0 < SIGNAL_CONFIG["MIN_CONFIDENCE"] < 1.0, "MIN_CONFIDENCE nje ya mipaka"

_final_assertions()

# ══════════════════════════════════════════════════════════════════════════════
# §56 ║ CONFIG LOADED MESSAGE
# ══════════════════════════════════════════════════════════════════════════════

_log = logging.getLogger("NanoBot_CONFIG")
if not _log.handlers:
    _h = logging.StreamHandler()
    _h.setFormatter(logging.Formatter("[%(asctime)s] %(levelname)s %(name)s: %(message)s",
                                       "%Y-%m-%d %H:%M:%S"))
    _log.addHandler(_h)
_log.setLevel(logging.DEBUG if DEBUG_MODE else logging.INFO)

_log.info(
    "✅ NanoBot AI CONFIG v%s loaded | "
    "Account: %s | Symbols: %d (Ex:%d Dr:%d Synth:%d) | "
    "Mode: %s | Fingerprint: %s",
    VERSION,
    get_account_selector_label(),
    _TOTAL_COUNT, _EXNESS_COUNT, _DERIV_COUNT, _SYNTH_COUNT,
    "LIVE" if LIVE_MODE and not PAPER_TRADING else "DEMO/PAPER",
    get_config_fingerprint(),
)


# ══════════════════════════════════════════════════════════════════════════════
# §57 ║ EXTENDED SYMBOL PROFILES — Taarifa za kina kwa kila symbol
# ══════════════════════════════════════════════════════════════════════════════

SYMBOL_PROFILES: Dict[str, Dict[str, Any]] = {
    "XAUUSDm": {
        "nickname"          : "Gold",
        "description"       : "Dhahabu dhidi ya Dola ya Marekani — symbol inayofuatiliwa zaidi duniani",
        "best_sessions"     : ["NY_LONDON_OVL", "NEW_YORK", "LONDON"],
        "best_kill_zones"   : ["NY_OPEN", "LONDON_OPEN", "SILVER_BULLET_2"],
        "typical_daily_range_pips": 150,
        "high_volatility_days": ["NFP_DAY", "FOMC_DAY", "CPI_DAY"],
        "correlated_news"   : ["USD", "XAU", "INFLATION", "FED"],
        "trading_notes"     : (
            "Gold inapenda kuua stops kabla ya kwenda mwelekeo halisi. "
            "Tafuta liquidity sweeps na uthibitishe BOS. "
            "Usifungue trade dakika 30 kabla ya NFP au CPI."
        ),
        "htf_bias_timeframe": "H4",
        "entry_timeframes"  : ["M5", "M15"],
        "atr_range"         : (8.0, 25.0),    # (min_atr_pips, max_atr_pips) kawaida
        "sl_recommendation" : "ATR × 1.2 au angalau 100p",
        "difficulty"        : "INTERMEDIATE",
        "popularity_rank"   : 1,
    },
    "EURUSDm": {
        "nickname"          : "Fiber",
        "description"       : "Euro dhidi ya Dola — jozi inayofanywa biashara zaidi duniani",
        "best_sessions"     : ["LONDON", "NY_LONDON_OVL"],
        "best_kill_zones"   : ["LONDON_OPEN", "NY_OPEN"],
        "typical_daily_range_pips": 80,
        "high_volatility_days": ["ECB_DAY", "FOMC_DAY", "NFP_DAY", "CPI_DAY"],
        "correlated_news"   : ["EUR", "USD", "ECB", "FED"],
        "trading_notes"     : (
            "EURUSD ina liquidity kubwa — spread ndogo. "
            "Inafuata USD index kwa nguvu kubwa. "
            "FVG na OB zinafanya kazi vizuri sana kwenye H1."
        ),
        "htf_bias_timeframe": "H4",
        "entry_timeframes"  : ["M5", "M15"],
        "atr_range"         : (4.0, 12.0),
        "sl_recommendation" : "ATR × 1.2 au angalau 50p",
        "difficulty"        : "BEGINNER",
        "popularity_rank"   : 2,
    },
    "GBPUSDm": {
        "nickname"          : "Cable",
        "description"       : "Pound Sterling dhidi ya Dola — maarufu kwa volatility kubwa",
        "best_sessions"     : ["LONDON", "NY_LONDON_OVL"],
        "best_kill_zones"   : ["LONDON_OPEN", "NY_OPEN", "LONDON_CLOSE"],
        "typical_daily_range_pips": 100,
        "high_volatility_days": ["BOE_DAY", "FOMC_DAY", "UK_CPI_DAY"],
        "correlated_news"   : ["GBP", "USD", "BOE", "FED"],
        "trading_notes"     : (
            "Cable ina moves kubwa — inahitaji SL pana zaidi. "
            "London Open kill zone ni bora kabisa. "
            "Fuata GBP news kwa makini."
        ),
        "htf_bias_timeframe": "H4",
        "entry_timeframes"  : ["M5", "M15"],
        "atr_range"         : (6.0, 18.0),
        "sl_recommendation" : "ATR × 1.3 au angalau 70p",
        "difficulty"        : "INTERMEDIATE",
        "popularity_rank"   : 3,
    },
    "BTCUSDm": {
        "nickname"          : "Bitcoin",
        "description"       : "Bitcoin dhidi ya Dola — crypto kubwa zaidi duniani",
        "best_sessions"     : ["NEW_YORK", "NY_LONDON_OVL"],
        "best_kill_zones"   : ["NY_OPEN"],
        "typical_daily_range_pips": 2000,
        "high_volatility_days": ["ALL"],
        "correlated_news"   : ["CRYPTO", "SEC", "TECH", "RISK"],
        "trading_notes"     : (
            "Bitcoin inahitaji SL pana sana. "
            "Lot lazima iwe ndogo sana (0.001-0.01). "
            "Correlation na USTECH ni kubwa. "
            "Usifungue position kubwa bila stop loss."
        ),
        "htf_bias_timeframe": "H4",
        "entry_timeframes"  : ["M15", "H1"],
        "atr_range"         : (500.0, 3000.0),
        "sl_recommendation" : "ATR × 1.5 au angalau 500p",
        "difficulty"        : "ADVANCED",
        "popularity_rank"   : 8,
    },
    "Volatility 75 Index": {
        "nickname"          : "VIX75",
        "description"       : "Synthetic — Inaendelea 24/7, volatility ya 75%",
        "best_sessions"     : ["ANY"],
        "best_kill_zones"   : ["LONDON_OPEN", "NY_OPEN"],
        "typical_daily_range_pips": 5000,
        "high_volatility_days": ["ALWAYS"],
        "correlated_news"   : [],
        "trading_notes"     : (
            "V75 inaendelea 24/7 bila breaks. "
            "Inapenda kuua stops haraka — tumia SL kubwa. "
            "AMD pattern inafanya kazi vizuri sana. "
            "Fuata structural levels za H1/H4."
        ),
        "htf_bias_timeframe": "H1",
        "entry_timeframes"  : ["M1", "M5"],
        "atr_range"         : (300.0, 1500.0),
        "sl_recommendation" : "ATR × 1.5 au angalau 500p",
        "difficulty"        : "ADVANCED",
        "popularity_rank"   : 5,
    },
    "Step Index": {
        "nickname"          : "Step",
        "description"       : "Synthetic — Inasogea kwa hatua ndogo za random",
        "best_sessions"     : ["ANY"],
        "best_kill_zones"   : [],
        "typical_daily_range_pips": 500,
        "high_volatility_days": ["ALWAYS"],
        "correlated_news"   : [],
        "trading_notes"     : (
            "Step Index ina spread ndogo sana. "
            "Inasogea kwa patterns za kurudia. "
            "Scalping inafanya kazi vizuri."
        ),
        "htf_bias_timeframe": "M15",
        "entry_timeframes"  : ["M1", "M5"],
        "atr_range"         : (50.0, 200.0),
        "sl_recommendation" : "50-100 pips",
        "difficulty"        : "BEGINNER",
        "popularity_rank"   : 6,
    },
}

def get_symbol_profile(symbol: str) -> Optional[Dict[str, Any]]:
    """Pata profile ya kina ya symbol."""
    return SYMBOL_PROFILES.get(symbol)

def get_best_session_for_symbol(symbol: str) -> str:
    """Pata session bora kwa symbol."""
    profile = SYMBOL_PROFILES.get(symbol)
    if profile and profile.get("best_sessions"):
        return profile["best_sessions"][0]
    # Fallback: angalia category
    d = ALL_SYMBOLS.get(symbol, {})
    if d.get("is_synthetic"):
        return "ANY"
    if d.get("is_index"):
        return "NY_LONDON_OVL"
    if d.get("is_crypto"):
        return "NEW_YORK"
    return "NY_LONDON_OVL"

# ══════════════════════════════════════════════════════════════════════════════
# §58 ║ BRIDGE HEALTH CONFIG — Monitor afya ya connections
# ══════════════════════════════════════════════════════════════════════════════

BRIDGE_HEALTH_CONFIG: Dict[str, Any] = {
    "ENABLED"               : True,
    "CHECK_INTERVAL_SEC"    : 15,
    "HEARTBEAT_TIMEOUT_SEC" : 30,
    "MAX_RECONNECT_ATTEMPTS": 5,
    "RECONNECT_DELAY_SEC"   : 5.0,
    "ALERT_ON_DISCONNECT"   : True,
    "AUTO_RECONNECT"        : True,
    "DATA_FRESHNESS_SEC"    : {
        "TICK"              : 10,    # Tick lazima iwe fresh ndani ya sekunde 10
        "BAR_M5"            : 60,
        "BAR_H1"            : 300,
        "ACCOUNT_INFO"      : 60,
    },
    "CIRCUIT_BREAKER"       : {
        "ENABLED"           : True,
        "MAX_ERRORS_PER_MIN": 10,
        "COOLDOWN_SEC"      : 60,
    },
}

# ══════════════════════════════════════════════════════════════════════════════
# §59 ║ SIGNAL FILTER CHAIN — Pipeline ya kuchuja signals
# ══════════════════════════════════════════════════════════════════════════════

FILTER_CHAIN: List[Dict[str, Any]] = [
    {
        "name"      : "LIVE_MODE_CHECK",
        "enabled"   : True,
        "priority"  : 1,
        "description": "Angalia kama LIVE_MODE/PAPER_TRADING imewekwa vizuri",
    },
    {
        "name"      : "ACCOUNT_CONNECTED",
        "enabled"   : True,
        "priority"  : 2,
        "description": "Angalia kama account imeunganika",
    },
    {
        "name"      : "DAILY_LOSS_LIMIT",
        "enabled"   : True,
        "priority"  : 3,
        "description": "Zuia kama daily loss limit imefikiwa",
    },
    {
        "name"      : "EMERGENCY_STOP",
        "enabled"   : True,
        "priority"  : 4,
        "description": "Zuia kama emergency stop imewaka",
    },
    {
        "name"      : "WEEKEND_FILTER",
        "enabled"   : True,
        "priority"  : 5,
        "description": "Zuia forex wikendi (isipokuwa synthetic)",
    },
    {
        "name"      : "NEWS_FILTER",
        "enabled"   : True,
        "priority"  : 6,
        "description": "Zuia wakati wa high-impact news",
    },
    {
        "name"      : "SPREAD_FILTER",
        "enabled"   : True,
        "priority"  : 7,
        "description": "Zuia kama spread ni kubwa sana",
    },
    {
        "name"      : "SESSION_FILTER",
        "enabled"   : True,
        "priority"  : 8,
        "description": "Angalia session na kill zone",
    },
    {
        "name"      : "CONFIDENCE_FILTER",
        "enabled"   : True,
        "priority"  : 9,
        "description": "Zuia kama confidence < threshold",
    },
    {
        "name"      : "SCORE_FILTER",
        "enabled"   : True,
        "priority"  : 10,
        "description": "Zuia kama score < MIN_SCORE",
    },
    {
        "name"      : "RR_FILTER",
        "enabled"   : True,
        "priority"  : 11,
        "description": "Zuia kama R:R < MIN_RR_RATIO",
    },
    {
        "name"      : "HTF_BIAS_FILTER",
        "enabled"   : True,
        "priority"  : 12,
        "description": "Angalia HTF bias alignment",
    },
    {
        "name"      : "CORRELATION_FILTER",
        "enabled"   : True,
        "priority"  : 13,
        "description": "Zuia overexposure kwa symbols zilizo correlated",
    },
    {
        "name"      : "POSITION_LIMIT_FILTER",
        "enabled"   : True,
        "priority"  : 14,
        "description": "Zuia kama max positions imefikiwa",
    },
    {
        "name"      : "MARGIN_FILTER",
        "enabled"   : True,
        "priority"  : 15,
        "description": "Zuia kama margin haifai",
    },
    {
        "name"      : "PATTERN_DANGER_FILTER",
        "enabled"   : True,
        "priority"  : 16,
        "description": "Zuia kama pattern imekuwa na hasara nyingi (Adaptor)",
    },
    {
        "name"      : "CONSECUTIVE_LOSS_FILTER",
        "enabled"   : True,
        "priority"  : 17,
        "description": "Zuia kama hasara mfululizo imefikiwa",
    },
    {
        "name"      : "DUPLICATE_SIGNAL_FILTER",
        "enabled"   : True,
        "priority"  : 18,
        "description": "Zuia duplicate signals kwa symbol moja",
    },
    {
        "name"      : "CONFLUENCE_FILTER",
        "enabled"   : True,
        "priority"  : 19,
        "description": "Lazima angalau confluence factors 3+",
    },
    {
        "name"      : "FINAL_VALIDATION",
        "enabled"   : True,
        "priority"  : 20,
        "description": "Ukaguzi wa mwisho wa SL/TP/Lot",
    },
]

# ══════════════════════════════════════════════════════════════════════════════
# §60 ║ DASHBOARD CONFIG — Kwa monitoring ya wakati halisi
# ══════════════════════════════════════════════════════════════════════════════

DASHBOARD_CONFIG: Dict[str, Any] = {
    "ENABLED"               : True,
    "UPDATE_INTERVAL_SEC"   : 5,
    "SHOW_OPEN_POSITIONS"   : True,
    "SHOW_DAILY_PNL"        : True,
    "SHOW_WIN_RATE"         : True,
    "SHOW_ACTIVE_SIGNALS"   : True,
    "SHOW_BRIDGE_STATUS"    : True,
    "SHOW_NEWS_UPCOMING"    : True,
    "SHOW_KILL_ZONES"       : True,
    "CONSOLE_WIDTH"         : 80,
    "USE_COLORS"            : True,
    "REFRESH_HEADER"        : True,
    "LOG_TO_FILE"           : False,
}

# ══════════════════════════════════════════════════════════════════════════════
# §61 ║ EXPORT CONFIG — Kwa reports na analytics
# ══════════════════════════════════════════════════════════════════════════════

EXPORT_CONFIG: Dict[str, Any] = {
    "ENABLED"               : True,
    "FORMATS"               : ["CSV", "JSON"],
    "AUTO_EXPORT_DAILY"     : True,
    "AUTO_EXPORT_WEEKLY"    : True,
    "EXPORT_DIR"            : EXPORTS_DIR,
    "INCLUDE_INDICATORS"    : True,
    "INCLUDE_STRUCTURE"     : True,
    "INCLUDE_AI_SCORES"     : True,
    "COMPRESS_EXPORTS"      : False,
}

