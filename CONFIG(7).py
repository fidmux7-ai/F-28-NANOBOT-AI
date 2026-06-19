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
║  🤖  NANOBOT AI — INSTITUTIONAL TRADING ENGINE  v16.0.0  (ULTIMATE EDITION)     ║
║  ⚡  CONFIG.PY — CHANZO KIKUU CHA MIPANGILIO YOTE                               ║
║  🗓️  2026 | Dual-Broker | MT5×2 + MT4×1 | Bridge | Telegram | FXStreet         ║
║                                                                                  ║
╠══════════════════════════════════════════════════════════════════════════════════╣
║                                                                                  ║
║  MABORESHO MAKUU v16.0.0 (ULTIMATE EDITION):                                     ║
║  ──────────────────────────────────────────────────────────────────────────────  ║
║  ✅ SYMBOLS 100+  — Forex majors/minors/exotics (50+), Metals, Energy,          ║
║                     Indices (15+), Crypto (10+), Synthetic Deriv (35+)          ║
║  ✅ ACCOUNTS 3    — Exness MT5 | Deriv MT5 | MT4 Universal (broker yoyote)      ║
║  ✅ BRIDGE CONFIG — ZeroMQ ports kamili kwa MT5 na MT4, heartbeat, auto-reconnect║
║  ✅ TELEGRAM ONLY — Alerts za hali ya juu, templates 10+ nzuri                  ║
║  ✅ FXSTREET NEWS — Real-time economic calendar (badala ya yfinance/API za nje)  ║
║  ✅ RISK ENGINE   — 15-layer institutional protection                            ║
║  ✅ LOT SIZING v5 — Kelly + Fixed Fractional + ATR + Confluence + DD Scaling    ║
║  ✅ ICT/SMC FULL  — OB, FVG, BPR, MSS, CHoCH, AMD, Wyckoff, Silver Bullet      ║
║  ✅ SESSION IQ    — Kill zones, Silver Bullet windows, AMD cycle                 ║
║  ✅ VOLATILITY    — 8 regimes, ATR percentile kwa kila symbol                   ║
║  ✅ CORRELATION   — Matrix kamili 100+ symbols, known corr groups                ║
║  ✅ MAGIC NUMS    — Systematic: broker × symbol × mode (no collisions)          ║
║  ✅ COMPUTE FNS   — P&L, pips, lots, SL/TP x3, margin, equity scaling           ║
║  ✅ VALIDATION    — Startup checklist 40+ checks                                 ║
║  ✅ DERIV WS MAP  — WebSocket symbol names kwa Deriv API                         ║
║  ✅ PERFORMANCE   — Sharpe, Calmar, win rate, profit factor tracking             ║
║  ✅ ADAPTIVE AI   — Auto-calibration kila trades 50, mistake learning            ║
║  ✅ FILTER CHAIN  — 20-step signal filter pipeline                               ║
║  ✅ DASHBOARD     — Real-time terminal monitoring config                         ║
║  ✅ BACKTEST      — Historical replay configuration                              ║
║  ✅ LEGACY COMPAT — Backward compatible na CONFIG versions za zamani             ║
║                                                                                  ║
╠══════════════════════════════════════════════════════════════════════════════════╣
║                                                                                  ║
║  JINSI YA KUTUMIA (HATUA 4):                                                     ║
║  1. Weka credentials: ACCOUNT_1/2/3 → LOGIN, PASSWORD, SERVER                   ║
║  2. Weka Telegram: TELEGRAM_CONFIG["BOT_TOKEN"] + "CHAT_ID"                     ║
║  3. Weka LIVE_MODE = False kwanza (demo) → wiki 2 → LIVE_MODE = True            ║
║  4. Endesha: python CONFIG.py → angalia startup_checklist()                     ║
║                                                                                  ║
║  USALAMA:                                                                        ║
║    Weka credentials kwa environment variables (njia bora):                       ║
║    export EXNESS_LOGIN="12345678"                                                ║
║    export EXNESS_PASSWORD="nenosiri_hapa"                                        ║
║    export TELEGRAM_BOT_TOKEN="1234567890:ABCdef..."                              ║
║                                                                                  ║
╚══════════════════════════════════════════════════════════════════════════════════╝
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
        f"NanoBot v16 inahitaji Python {_MIN_PY[0]}.{_MIN_PY[1]}+. "
        f"Una {sys.version_info.major}.{sys.version_info.minor}."
    )

# ══════════════════════════════════════════════════════════════════════════════
# §1 ║ MFUMO — OPERATIONAL MODE
# ══════════════════════════════════════════════════════════════════════════════
#
#  KANUNI YA USALAMA — Fuata hatua hizi kwa mpangilio:
#  ────────────────────────────────────────────────────
#  Hatua 1: LIVE_MODE=False  PAPER_TRADING=True   → Simulation kamili (salama)
#  Hatua 2: LIVE_MODE=False  PAPER_TRADING=False  → Demo account halisi
#  Hatua 3: LIVE_MODE=True   IS_DEMO=True          → Live terminal, demo funds
#  Hatua 4: LIVE_MODE=True   IS_DEMO=False         → ⚠️  PESA HALISI!
#
# ══════════════════════════════════════════════════════════════════════════════

VERSION         : str  = "16.0.0"
ENGINE_NAME     : str  = "NanoBot AI Institutional Engine"
BUILD_DATE      : str  = "2026"
AUTHOR          : str  = "NanoBot AI Core Team"
CONFIG_FILE_ID  : str  = "CONFIG_MASTER_v16"

LIVE_MODE       : bool = False   # ⚠️  False = salama | True = pesa halisi
PAPER_TRADING   : bool = True    # True = simulation (hakuna orders za kweli)
BACKTEST_MODE   : bool = False   # True = historia tu, hakuna live connection
DEBUG_MODE      : bool = bool(os.getenv("NANOBOT_DEBUG", "0") == "1")

# ══════════════════════════════════════════════════════════════════════════════
# §2 ║ ACCOUNT SELECTOR — SWICHI KUU YA ACCOUNTS
# ══════════════════════════════════════════════════════════════════════════════
#
#  ┌────────────────────────────────────────────────────────────┐
#  │              📊 ACCOUNT SELECTOR                           │
#  │                                                            │
#  │  ACCOUNT = 0  → Exness MT5 peke yake    (ACCOUNT_1)      │
#  │  ACCOUNT = 1  → Deriv  MT5 peke yake    (ACCOUNT_2)      │
#  │  ACCOUNT = 2  → Wote:  Exness + Deriv   (ACCOUNT_1 + 2)  │
#  │                                                            │
#  │  MT4_ENABLED = True  → Ongeza ACCOUNT_3 (MT4 universal)  │
#  └────────────────────────────────────────────────────────────┘
#
# ══════════════════════════════════════════════════════════════════════════════

ACCOUNT     : int  = 2      # 0=Exness | 1=Deriv | 2=Wote
MT5_ENABLED : bool = True   # MetaTrader 5 enabled
MT4_ENABLED : bool = False  # MetaTrader 4 enabled (bridge inahitajika)

# ══════════════════════════════════════════════════════════════════════════════
# §3 ║ ACCOUNT_1 — EXNESS BROKER (MetaTrader 5)
# ══════════════════════════════════════════════════════════════════════════════
#
#  JINSI YA KUPATA CREDENTIALS:
#  ─────────────────────────────
#  1. Ingia https://www.exness.com
#  2. My Accounts → MT5 Accounts → angalia Login na Server
#  3. Password: ile uliyoweka ukiunda akaunti
#
#  SERVERS ZA EXNESS:
#    Demo:  Exness-MT5Trial  |  Exness-MT5Trial4  |  Exness-MT5Trial8
#    Live:  Exness-MT5Real   |  Exness-MT5Real4   |  Exness-MT5Real8
#           Exness-MT5Real14 |  Exness-MT5Real16
#
#  NJIA SALAMA YA KUWEKA CREDENTIALS (env variables):
#    Linux/Mac : export EXNESS_LOGIN="12345678"
#    Windows   : set EXNESS_LOGIN=12345678
#    PowerShell: $env:EXNESS_LOGIN = "12345678"
#
# ══════════════════════════════════════════════════════════════════════════════

def _int(v: Any, d: int = 0) -> int:
    """Badilisha thamani → int kwa usalama bila exception."""
    try:    return int(str(v).strip())
    except: return d

ACCOUNT_1: Dict[str, Any] = {

    # ── 🔴 Swichi Kuu ─────────────────────────────────────────────────────────
    "ENABLED"                   : True,           # True = ON | False = OFF kabisa

    # ── 🏦 Platform na Broker ─────────────────────────────────────────────────
    "PLATFORM"                  : "MT5",
    "BROKER"                    : "EXNESS",
    "BROKER_FULL_NAME"          : "Exness Group",
    "BRIDGE_TYPE"               : "MT5",          # Moja kwa moja via MetaTrader5 lib

    # ── 🔑 MT5 CREDENTIALS ─────────────────────────────────────────────────────
    # Njia SALAMA: weka kwa environment variables
    # Njia ya haraka: badilisha moja kwa moja hapa (si salama kwa production)
    "LOGIN"                     : _int(os.getenv("EXNESS_LOGIN",     "0")),
    "PASSWORD"                  : os.getenv("EXNESS_PASSWORD",        ""),
    "SERVER"                    : os.getenv("EXNESS_SERVER",           "Exness-MT5Real4"),

    # ── ⚙️  Aina ya Akaunti ─────────────────────────────────────────────────────
    "IS_DEMO"                   : True,           # True = Demo | False = Live (⚠️)
    "ACCOUNT_TYPE"              : "Standard",     # Standard | Raw Spread | Pro | Zero
    "CURRENCY"                  : "USD",
    "LEVERAGE"                  : "1:2000",       # Exness max leverage

    # ── 🔌 Mipangilio ya Muunganisho ────────────────────────────────────────────
    "TIMEOUT_SEC"               : 30,
    "RETRY_MAX"                 : 5,
    "RETRY_DELAY_SEC"           : 3.0,
    "RECONNECT_DELAY"           : 10.0,
    "HEARTBEAT_SEC"             : 60,
    "MT5_PATH"                  : os.getenv("EXNESS_MT5_PATH", ""),  # "" = auto-detect
    # Windows path mfano: "C:\\Program Files\\Exness MT5 Terminal\\terminal64.exe"
    # Linux path mfano  : "/home/user/.wine/drive_c/Program Files/Exness MT5/terminal64.exe"

    # ── 🌉 ZeroMQ Bridge Ports (kwa EA communication) ──────────────────────────
    # Funga MetaTrader 5 EA na Python engine kupitia ZeroMQ
    "BRIDGE_PORTS"              : {
        "data_in"    : 32768,    # PUSH socket — EA → Python (OHLCV, ticks, account)
        "cmd_out"    : 32769,    # PULL socket — Python → EA (order commands)
        "signal"     : 32770,    # PUB socket  — Python broadcast signals
        "rpc"        : 32771,    # REP socket  — Status queries (ping/pong)
    },
    "BRIDGE_HOST"               : "localhost",
    "BRIDGE_TIMEOUT_SEC"        : 10,
    "BRIDGE_HEARTBEAT_SEC"      : 5,

    # ── 📊 Vikwazo vya Positions ────────────────────────────────────────────────
    "MAX_POSITIONS_TOTAL"       : 21,     # Max positions zote wazi
    "MAX_POSITIONS_PER_SYMBOL"  : 3,      # Max kwa symbol moja
    "MAX_DAILY_LOSS_PCT"        : 0.05,   # 5% hasara ya siku → simama
    "MAX_DRAWDOWN_PCT"          : 0.15,   # 15% total drawdown → simama kabisa
    "DAILY_PROFIT_TARGET_PCT"   : 0.05,   # 5% faida → simama (optional)

    # ── 📈 Symbols za Exness (symbols zote zina 'm' suffix) ────────────────────
    "SYMBOLS_FOREX_MAJOR"       : [
        "EURUSDm", "GBPUSDm", "USDJPYm", "USDCHFm",
        "AUDUSDm", "NZDUSDm", "USDCADm",
    ],
    "SYMBOLS_FOREX_MINOR"       : [
        "EURGBPm", "EURJPYm", "GBPJPYm", "AUDJPYm",
        "EURAUDm", "GBPAUDm", "EURCADm", "GBPCADm",
        "CHFJPYm", "NZDJPYm", "EURCHFm", "GBPCHFm",
        "CADJPYm", "NZDCADm", "AUDCADm", "AUDNZDm",
    ],
    "SYMBOLS_FOREX_EXOTIC"      : [
        "USDMXNm", "USDZARm", "USDSEKm", "USDNOKm",
        "EURPLNm", "USDTRYm", "USDSGDm", "USDHKDm",
        "USDCNHm", "EURNOKm", "EURSEKm",
    ],
    "SYMBOLS_METALS"            : ["XAUUSDm", "XAGUSDm", "XPDUSDm", "XPTUSDm"],
    "SYMBOLS_ENERGY"            : ["USOILm", "UKOILm", "NGASm"],
    "SYMBOLS_INDICES"           : [
        "USTECHm", "US30m", "SPX500m", "UK100m", "GER40m",
        "FRA40m",  "JP225m", "AUS200m", "HK50m",  "ESPA35m",
    ],
    "SYMBOLS_CRYPTO"            : [
        "BTCUSDm", "ETHUSDm", "LTCUSDm", "XRPUSDm",
        "BCHUSDm", "ADAUSDm", "DOTUSDm", "SOLUSDm",
    ],

    # ── 🔢 Magic Number Base ─────────────────────────────────────────────────────
    "MAGIC_BASE"                : 130001,  # 130001 → 130999

    "NOTES"                     : (
        "Exness MT5 — Symbols zote zina 'm' mwishoni. "
        "Bridge: ZeroMQ ports 32768-32771. "
        "Leverage max 1:2000 kwa forex."
    ),
}

# ══════════════════════════════════════════════════════════════════════════════
# §4 ║ ACCOUNT_2 — DERIV BROKER (MetaTrader 5)
# ══════════════════════════════════════════════════════════════════════════════
#
#  JINSI YA KUPATA CREDENTIALS:
#  ─────────────────────────────
#  1. Ingia https://app.deriv.com
#  2. Settings → MT5 Accounts → angalia credentials
#  3. API Token: Settings → Security & Safety → API Token
#
#  SERVERS ZA DERIV MT5:
#    Demo:  Deriv-Demo
#    Live:  Deriv-Server  |  DerivLimited-Server  |  Deriv-Server-02
#
#  NJIA SALAMA YA KUWEKA CREDENTIALS (env variables):
#    export DERIV_MT5_LOGIN="87654321"
#    export DERIV_MT5_PASSWORD="nenosiri_la_deriv"
#    export DERIV_MT5_SERVER="Deriv-Server"
#    export DERIV_API_TOKEN="pat_..."
#
# ══════════════════════════════════════════════════════════════════════════════

ACCOUNT_2: Dict[str, Any] = {

    # ── 🔴 Swichi Kuu ─────────────────────────────────────────────────────────
    "ENABLED"                   : True,

    # ── 🏦 Platform na Broker ─────────────────────────────────────────────────
    "PLATFORM"                  : "MT5",
    "BROKER"                    : "DERIV",
    "BROKER_FULL_NAME"          : "Deriv (SVG) LLC",
    "BRIDGE_TYPE"               : "MT5",

    # ── 🔑 MT5 CREDENTIALS ─────────────────────────────────────────────────────
    "LOGIN"                     : _int(os.getenv("DERIV_MT5_LOGIN",    "0")),
    "PASSWORD"                  : os.getenv("DERIV_MT5_PASSWORD",       ""),
    "SERVER"                    : os.getenv("DERIV_MT5_SERVER",          "Deriv-Server"),

    # ── 🔑 Deriv API (kwa WebSocket — inahitajika kwa synthetic indices) ────────
    "DERIV_API_TOKEN"           : os.getenv("DERIV_API_TOKEN", ""),
    "DERIV_APP_ID"              : os.getenv("DERIV_APP_ID",    "1089"),
    "DERIV_WS_URL"              : "wss://ws.binaryws.com/websockets/v3",
    "DERIV_REST_URL"            : "https://api.deriv.com",

    # ── ⚙️  Aina ya Akaunti ─────────────────────────────────────────────────────
    "IS_DEMO"                   : True,
    "ACCOUNT_TYPE"              : "Financial",    # Financial | Synthetic | Financial STP
    "CURRENCY"                  : "USD",
    "LEVERAGE"                  : "1:1000",

    # ── 🔌 Mipangilio ya Muunganisho ────────────────────────────────────────────
    "TIMEOUT_SEC"               : 30,
    "RETRY_MAX"                 : 5,
    "RETRY_DELAY_SEC"           : 3.0,
    "RECONNECT_DELAY"           : 10.0,
    "HEARTBEAT_SEC"             : 60,
    "MT5_PATH"                  : os.getenv("DERIV_MT5_PATH", ""),

    # ── 🌉 ZeroMQ Bridge Ports (+10 kutoka Exness ili kuepuka mgongano) ─────────
    "BRIDGE_PORTS"              : {
        "data_in"    : 32778,    # PUSH — EA → Python
        "cmd_out"    : 32779,    # PULL — Python → EA
        "signal"     : 32780,    # PUB  — broadcast
        "rpc"        : 32781,    # REP  — queries
    },
    "BRIDGE_HOST"               : "localhost",
    "BRIDGE_TIMEOUT_SEC"        : 10,
    "BRIDGE_HEARTBEAT_SEC"      : 5,

    # ── 📊 Vikwazo ──────────────────────────────────────────────────────────────
    "MAX_POSITIONS_TOTAL"       : 30,
    "MAX_POSITIONS_PER_SYMBOL"  : 3,
    "MAX_DAILY_LOSS_PCT"        : 0.05,
    "MAX_DRAWDOWN_PCT"          : 0.15,
    "DAILY_PROFIT_TARGET_PCT"   : 0.05,

    # ── 📈 Symbols za Deriv MT5 ─────────────────────────────────────────────────
    "SYMBOLS_FOREX_MAJOR"       : [
        "EURUSD", "GBPUSD", "USDJPY", "USDCHF",
        "AUDUSD", "NZDUSD", "USDCAD",
    ],
    "SYMBOLS_FOREX_MINOR"       : [
        "EURGBP", "EURJPY", "GBPJPY", "AUDJPY",
        "EURAUD", "GBPAUD", "EURCAD",
    ],
    "SYMBOLS_METALS"            : ["XAUUSD", "XAGUSD"],
    "SYMBOLS_ENERGY"            : ["USOil", "UKOil"],
    "SYMBOLS_INDICES"           : ["USTECH", "US30", "SPX500", "UK100", "GER40"],
    "SYMBOLS_CRYPTO"            : ["BTCUSD", "ETHUSD", "LTCUSD", "XRPUSD"],

    # ── 🎲 Synthetic Indices — KIPEKEE KWA DERIV PEKE YAKE ──────────────────────
    "SYMBOLS_SYNTHETIC"         : [
        # Volatility Indices (kawaida)
        "Volatility 10 Index",
        "Volatility 25 Index",
        "Volatility 50 Index",
        "Volatility 75 Index",
        "Volatility 100 Index",
        "Volatility 150 Index",
        "Volatility 250 Index",
        # Volatility 1s (tick ya haraka)
        "Volatility 10 (1s) Index",
        "Volatility 25 (1s) Index",
        "Volatility 50 (1s) Index",
        "Volatility 75 (1s) Index",
        "Volatility 100 (1s) Index",
        # Crash Indices (ukweli: 1 crash kila N ticks)
        "Crash 300 Index",
        "Crash 500 Index",
        "Crash 1000 Index",
        # Boom Indices (ukweli: 1 boom kila N ticks)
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
        # DEX Indices
        "DEX 600 UP Index",
        "DEX 600 DOWN Index",
        "DEX 900 UP Index",
        "DEX 900 DOWN Index",
    ],

    # ── 🔄 Deriv WebSocket Symbol Map (MT5 name → WS API symbol) ────────────────
    "WS_SYMBOL_MAP"             : {
        "Volatility 10 Index"      : "R_10",
        "Volatility 25 Index"      : "R_25",
        "Volatility 50 Index"      : "R_50",
        "Volatility 75 Index"      : "R_75",
        "Volatility 100 Index"     : "R_100",
        "Volatility 150 Index"     : "R_150",
        "Volatility 250 Index"     : "R_250",
        "Volatility 10 (1s) Index" : "1HZ10V",
        "Volatility 25 (1s) Index" : "1HZ25V",
        "Volatility 50 (1s) Index" : "1HZ50V",
        "Volatility 75 (1s) Index" : "1HZ75V",
        "Volatility 100 (1s) Index": "1HZ100V",
        "Crash 300 Index"          : "CRASH300N",
        "Crash 500 Index"          : "CRASH500",
        "Crash 1000 Index"         : "CRASH1000",
        "Boom 300 Index"           : "BOOM300N",
        "Boom 500 Index"           : "BOOM500",
        "Boom 1000 Index"          : "BOOM1000",
        "Range Break 100 Index"    : "RBREAKEVEN100N",
        "Range Break 200 Index"    : "RBREAKEVEN200N",
        "Step Index"               : "STPIDX",
        "Jump 10 Index"            : "JD10",
        "Jump 25 Index"            : "JD25",
        "Jump 50 Index"            : "JD50",
        "Jump 75 Index"            : "JD75",
        "Jump 100 Index"           : "JD100",
        "DEX 600 UP Index"         : "DEX600UP",
        "DEX 600 DOWN Index"       : "DEX600DN",
        "DEX 900 UP Index"         : "DEX900UP",
        "DEX 900 DOWN Index"       : "DEX900DN",
        "XAUUSD"                   : "frxXAUUSD",
        "XAGUSD"                   : "frxXAGUSD",
        "BTCUSD"                   : "cryBTCUSD",
        "ETHUSD"                   : "cryETHUSD",
        "LTCUSD"                   : "cryLTCUSD",
        "XRPUSD"                   : "cryXRPUSD",
        "EURUSD"                   : "frxEURUSD",
        "GBPUSD"                   : "frxGBPUSD",
        "USDJPY"                   : "frxUSDJPY",
        "USDCHF"                   : "frxUSDCHF",
        "AUDUSD"                   : "frxAUDUSD",
        "NZDUSD"                   : "frxNZDUSD",
        "USDCAD"                   : "frxUSDCAD",
        "EURGBP"                   : "frxEURGBP",
        "EURJPY"                   : "frxEURJPY",
        "GBPJPY"                   : "frxGBPJPY",
        "USTECH"                   : "OTC_NDX",
        "US30"                     : "OTC_DJI",
        "SPX500"                   : "OTC_SPC",
        "UK100"                    : "OTC_UKX",
        "GER40"                    : "OTC_GDAXI",
        "USOil"                    : "OTC_USOIL",
        "UKOil"                    : "OTC_BRENT",
    },

    "MAGIC_BASE"                : 141001,  # 141001 → 141999

    "NOTES"                     : (
        "Deriv MT5 — Forex, Metals, Indices, Crypto + Synthetic (kipekee). "
        "Bridge: ZeroMQ ports 32778-32781. "
        "WebSocket API inahitaji DERIV_API_TOKEN kwa synthetic data."
    ),
}

# ══════════════════════════════════════════════════════════════════════════════
# §5 ║ ACCOUNT_3 — MT4 UNIVERSAL (Broker Yoyote)
# ══════════════════════════════════════════════════════════════════════════════
#
#  MT4 inahitaji ZeroMQ Bridge kuwa tayari kwanza:
#  ──────────────────────────────────────────────
#  1. Download libzmq.dll + mql4zmq.dll
#  2. Nakili faili hizo → MT4 installation folder\MQL4\Libraries\
#  3. Nakili NanoBot_EA_MT4.mq4 → MT4\MQL4\Experts\
#  4. Compile EA kwenye MetaEditor
#  5. Drag EA kwenye chart yoyote
#  6. Wezesha: Tools → Options → Expert Advisors → "Allow DLL imports"
#
#  AKAUNTI INAWEZA KUWA YA BROKER YOYOTE:
#    Exness MT4   |  Deriv MT4  |  IC Markets MT4
#    FBS MT4      |  XM MT4     |  HotForex MT4
#    Pepperstone  |  FxPro      |  RoboForex  |  n.k.
#
#  UNAHITAJI TU: LOGIN + PASSWORD + SERVER (na MT4_PATH kama auto-detect haifanyi kazi)
#
# ══════════════════════════════════════════════════════════════════════════════

ACCOUNT_3: Dict[str, Any] = {

    # ── 🔴 Swichi Kuu ─────────────────────────────────────────────────────────
    "ENABLED"                   : False,          # OFF kwa default — washa unapohitaji

    # ── 🏦 Platform na Broker ─────────────────────────────────────────────────
    "PLATFORM"                  : "MT4",
    "BROKER"                    : "AUTO",         # AUTO = EA inagundua broker yenyewe
    "BROKER_FULL_NAME"          : "",             # Jaza kama unataka metatags
    "BRIDGE_TYPE"               : "MT4_ZMQ",      # MT4 kupitia ZeroMQ bridge

    # ── 🔑 MT4 CREDENTIALS (Weka LOGIN, PASSWORD, SERVER tu!) ──────────────────
    "LOGIN"                     : _int(os.getenv("MT4_LOGIN",    "0")),
    "PASSWORD"                  : os.getenv("MT4_PASSWORD",       ""),
    "SERVER"                    : os.getenv("MT4_SERVER",          ""),
    # Mifano ya servers:
    #   Exness MT4 : "Exness-MT4Real4"
    #   Deriv MT4  : "Deriv-Demo"  au "Deriv-MT4Real"
    #   IC Markets : "ICMarketsSC-MT4"
    #   XM         : "XMGlobal-MT4"

    # ── ⚙️  Akaunti ─────────────────────────────────────────────────────────────
    "IS_DEMO"                   : True,
    "CURRENCY"                  : "USD",
    "ACCOUNT_LABEL"             : os.getenv("MT4_ACCOUNT_LABEL", "MT4_UNIVERSAL"),
    "MT4_PATH"                  : os.getenv("MT4_PATH", ""),

    # ── 🌉 ZeroMQ Bridge Ports (+20 kutoka Exness, +10 kutoka Deriv) ────────────
    "BRIDGE_PORTS"              : {
        "data_in"    : 32788,    # PUSH — EA → Python
        "cmd_out"    : 32789,    # PULL — Python → EA
        "signal"     : 32790,    # PUB  — broadcast
        "rpc"        : 32791,    # REP  — queries
    },
    "BRIDGE_HOST"               : "localhost",
    "BRIDGE_TIMEOUT_SEC"        : 10,
    "BRIDGE_HEARTBEAT_SEC"      : 10,

    # ── 📊 Vikwazo ──────────────────────────────────────────────────────────────
    "MAX_POSITIONS_TOTAL"       : 10,
    "MAX_POSITIONS_PER_SYMBOL"  : 2,
    "MAX_DAILY_LOSS_PCT"        : 0.05,
    "MAX_DRAWDOWN_PCT"          : 0.15,

    # ── 📈 Symbols za MT4 (zinazopatikana — inategemea broker) ──────────────────
    "SYMBOLS"                   : [
        "XAUUSD", "EURUSD", "GBPUSD", "USDJPY", "USDCHF",
        "AUDUSD", "NZDUSD", "USDCAD", "EURGBP", "EURJPY",
        "GBPJPY", "BTCUSD", "ETHUSD", "US30",   "USTECH",
        "SPX500", "UK100",  "GER40",  "XAGUSD",
    ],

    "MAGIC_BASE"                : 150001,  # 150001 → 150999

    "NOTES"                     : (
        "MT4 Universal — broker yoyote. "
        "Bridge: ZeroMQ ports 32788-32791. "
        "Weka LOGIN + PASSWORD + SERVER tu. "
        "Inahitaji libzmq.dll na NanoBot_EA_MT4.mq4."
    ),
}

# ── Account Helper Lists ────────────────────────────────────────────────────────
ALL_ACCOUNTS    : List[Dict[str, Any]] = [ACCOUNT_1, ACCOUNT_2, ACCOUNT_3]
ACTIVE_ACCOUNTS : List[Dict[str, Any]] = [a for a in ALL_ACCOUNTS if a["ENABLED"]]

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
    """Pata account ya broker fulani (case-insensitive)."""
    broker_up = broker.upper()
    for acct in [ACCOUNT_1, ACCOUNT_2, ACCOUNT_3]:
        if acct.get("BROKER", "").upper() == broker_up and acct["ENABLED"]:
            return acct
    return None

def get_account_label(acct: Dict[str, Any]) -> str:
    """Pata jina fupi la account kwa matumizi ya logi na Telegram."""
    broker   = acct.get("BROKER",   "UNKNOWN")
    platform = acct.get("PLATFORM", "MT5")
    demo     = "_DEMO" if acct.get("IS_DEMO") else "_LIVE"
    return f"{broker}_{platform}{demo}"

def get_account_selector_label() -> str:
    """Pata maelezo ya account selector kwa startup checklist."""
    labels = {0: "EXNESS MT5", 1: "DERIV MT5", 2: "EXNESS + DERIV MT5"}
    base = labels.get(ACCOUNT, f"ACCOUNT={ACCOUNT}")
    if MT4_ENABLED and ACCOUNT_3["ENABLED"]:
        base += f" + MT4({ACCOUNT_3.get('BROKER','ANY')})"
    return base

def get_bridge_ports(broker: str = "EXNESS") -> Dict[str, int]:
    """Pata ZeroMQ ports kwa broker maalum."""
    acct = get_account_by_broker(broker) or ACCOUNT_1
    return acct.get("BRIDGE_PORTS", ACCOUNT_1["BRIDGE_PORTS"])

def is_account_ready(acct: Dict[str, Any]) -> bool:
    """Angalia kama account ina credentials kamili."""
    if not acct.get("ENABLED"):
        return False
    if acct.get("LOGIN", 0) == 0:
        return False
    if not acct.get("PASSWORD", ""):
        return False
    if not acct.get("SERVER", ""):
        return False
    return True

# ══════════════════════════════════════════════════════════════════════════════
# §7 ║ SARAKA NA FAILI — DIRECTORIES AND FILE PATHS
# ══════════════════════════════════════════════════════════════════════════════

def _safe_dir(path: str) -> str:
    """
    Unda saraka kwa usalama.
    Kama haki hazipo (permission denied), rudisha /tmp/nanobot/... badala yake.
    """
    try:
        os.makedirs(path, exist_ok=True)
        test_file = os.path.join(path, ".write_test")
        with open(test_file, "w") as f:
            f.write("ok")
        os.remove(test_file)
        return path
    except Exception:
        fallback = os.path.join("/tmp", "nanobot", os.path.basename(path))
        try:
            os.makedirs(fallback, exist_ok=True)
        except Exception:
            pass
        return fallback

def _base_dir() -> str:
    """Pata base directory ya project."""
    env_dir = os.getenv("NANOBOT_BASE_DIR", "")
    if env_dir and os.path.isdir(env_dir):
        return env_dir
    try:
        return os.path.dirname(os.path.abspath(__file__))
    except Exception:
        return os.getcwd()

BASE_DIR     = _base_dir()
LOGS_DIR     = _safe_dir(os.path.join(BASE_DIR, "logs"))
DATA_DIR     = _safe_dir(os.path.join(BASE_DIR, "data"))
MODELS_DIR   = _safe_dir(os.path.join(BASE_DIR, "models"))
STATE_DIR    = _safe_dir(os.path.join(BASE_DIR, "state"))
REPORTS_DIR  = _safe_dir(os.path.join(BASE_DIR, "reports"))
CACHE_DIR    = _safe_dir(os.path.join(BASE_DIR, "cache"))
DB_DIR       = _safe_dir(os.path.join(BASE_DIR, "db"))
BACKTEST_DIR = _safe_dir(os.path.join(BASE_DIR, "backtest_results"))
EXPORTS_DIR  = _safe_dir(os.path.join(BASE_DIR, "exports"))
CHARTS_DIR   = _safe_dir(os.path.join(BASE_DIR, "charts"))
SIGNALS_DIR  = _safe_dir(os.path.join(BASE_DIR, "signals"))

# Faili maalum
MAIN_LOG_FILE    = os.path.join(LOGS_DIR,    "nanobot.log")
ERROR_LOG_FILE   = os.path.join(LOGS_DIR,    "errors.log")
TRADE_LOG_CSV    = os.path.join(LOGS_DIR,    "trades.csv")
TRADE_LOG_JSON   = os.path.join(LOGS_DIR,    "trades.json")
STATE_FILE       = os.path.join(STATE_DIR,   "bot_state.json")
LEARNING_DB      = os.path.join(DB_DIR,      "learning.db")
JOURNAL_DB       = os.path.join(DB_DIR,      "journal.db")
EQUITY_LOG       = os.path.join(DATA_DIR,    "equity_curve.json")
PERFORMANCE_FILE = os.path.join(DATA_DIR,    "performance.json")
DAILY_REPORT     = os.path.join(REPORTS_DIR, "daily_report.json")
WEEKLY_REPORT    = os.path.join(REPORTS_DIR, "weekly_report.json")
CONFIG_SNAPSHOT  = os.path.join(STATE_DIR,   "config_snapshot.json")
SIGNAL_HISTORY   = os.path.join(DATA_DIR,    "signal_history.json")
NEWS_CACHE       = os.path.join(CACHE_DIR,   "fxstreet_news.json")

# ══════════════════════════════════════════════════════════════════════════════
# §8 ║ TELEGRAM CONFIG — ARIFA ZA HALI YA JUU (TELEGRAM TU)
# ══════════════════════════════════════════════════════════════════════════════
#
#  JINSI YA KUPATA BOT_TOKEN:
#  ──────────────────────────
#  1. Fungua Telegram → tafuta @BotFather
#  2. Andika /newbot → fuata maelekezo → pata token
#  3. Kwa CHAT_ID yako binafsi: tafuta @userinfobot → tuma /start
#  4. Kwa group chat: ongeza bot kwenye group → tuma ujumbe
#     → tembelea: https://api.telegram.org/bot<TOKEN>/getUpdates
#
#  NJIA SALAMA YA KUWEKA CREDENTIALS:
#    export TELEGRAM_BOT_TOKEN="1234567890:ABCdefGHIjklMNOpqrSTUvwxYZ"
#    export TELEGRAM_CHAT_ID="-1001234567890"
#
# ══════════════════════════════════════════════════════════════════════════════

TELEGRAM_CONFIG: Dict[str, Any] = {

    # ── 🔴 Swichi Kuu ─────────────────────────────────────────────────────────
    "ENABLED"                   : True,

    # ── 🔑 Credentials ──────────────────────────────────────────────────────────
    "BOT_TOKEN"                 : os.getenv("TELEGRAM_BOT_TOKEN", ""),
    "CHAT_ID"                   : os.getenv("TELEGRAM_CHAT_ID",   ""),
    "BACKUP_CHAT_ID"            : os.getenv("TELEGRAM_BACKUP_CHAT_ID", ""),
    "SIGNALS_CHAT_ID"           : os.getenv("TELEGRAM_SIGNALS_CHAT_ID", ""),
    "ALERTS_CHAT_ID"            : os.getenv("TELEGRAM_ALERTS_CHAT_ID", ""),

    # ── ⚙️  API Settings ────────────────────────────────────────────────────────
    "API_BASE_URL"              : "https://api.telegram.org/bot",
    "PARSE_MODE"                : "HTML",         # HTML (inayopendekezwa) au Markdown
    "DISABLE_PREVIEW"           : True,           # Zuia URL preview
    "TIMEOUT_SEC"               : 10,
    "RETRY_MAX"                 : 3,
    "RETRY_DELAY_SEC"           : 2.0,
    "MAX_MSG_LENGTH"            : 4096,           # Telegram limit
    "MAX_MESSAGES_PER_MINUTE"   : 20,             # Rate limiting
    "COOLDOWN_SAME_TYPE_SEC"    : 5,              # Kati ya messages za aina moja

    # ── 📢 Aina za Arifa (True = tuma, False = puuza) ───────────────────────────
    "SEND_SIGNAL_OPEN"          : True,     # Signal mpya imefunguliwa
    "SEND_SIGNAL_CLOSE_WIN"     : True,     # Trade imefungwa kwa faida
    "SEND_SIGNAL_CLOSE_LOSS"    : True,     # Trade imefungwa kwa hasara
    "SEND_PARTIAL_CLOSE"        : True,     # Partial close (TP1/TP2 imefikiwa)
    "SEND_BREAKEVEN"            : True,     # SL imesogezwa → breakeven
    "SEND_TRAILING_UPDATE"      : False,    # Kila trailing stop update (wengi mno)
    "SEND_DAILY_SUMMARY"        : True,     # Ripoti ya kila siku (saa 21:00 UTC)
    "SEND_WEEKLY_SUMMARY"       : True,     # Ripoti ya kila Jumapili
    "SEND_MONTHLY_SUMMARY"      : True,     # Ripoti ya kila mwisho wa mwezi
    "SEND_ERROR_ALERTS"         : True,     # Makosa ya mfumo — MUHIMU
    "SEND_SYSTEM_START"         : True,     # Mfumo umeanza
    "SEND_SYSTEM_STOP"          : True,     # Mfumo umesimama
    "SEND_DAILY_LOSS_ALERT"     : True,     # Daily loss limit imefikiwa — MUHIMU
    "SEND_DRAWDOWN_WARNING"     : True,     # Drawdown warning
    "SEND_HIGH_IMPACT_NEWS"     : True,     # Habari za nguvu (FXStreet) — MUHIMU
    "SEND_MEDIUM_IMPACT_NEWS"   : False,    # Habari za nguvu za kati (wengi)
    "SEND_ACCOUNT_UPDATE"       : True,     # Balance/equity ilipobadilika
    "SEND_CONNECTION_ALERT"     : True,     # Muunganisho umevunjika/kurejea
    "SEND_KILL_ZONE_ALERT"      : False,    # Kill zone kuanza (wengi mno)
    "SEND_SESSION_START"        : False,    # Session mpya kuanza (wengi mno)
    "SEND_SIGNAL_REJECTED"      : False,    # Signal iliyokataliwa (wengi mno)
    "SEND_LOT_SIZE_ALERT"       : False,    # Lot kubwa sana (wengi)
    "SEND_EMERGENCY_STOP"       : True,     # Emergency stop — LAZIMA TRUE

    # ── ⏰ Ratiba ya Ripoti ──────────────────────────────────────────────────────
    "DAILY_SUMMARY_TIME_UTC"    : "21:00",  # Wakati wa ripoti ya kila siku
    "WEEKLY_SUMMARY_DAY"        : "Sunday", # Siku ya ripoti ya wiki
    "WEEKLY_SUMMARY_TIME_UTC"   : "21:30",

    # ── 📊 Kiwango cha Chini kwa Notification ──────────────────────────────────
    "MIN_PROFIT_NOTIFY_USD"     : 0.50,     # Notify kama faida ≥ $0.50
    "MIN_LOSS_NOTIFY_USD"       : 0.50,     # Notify kama hasara ≥ $0.50
    "MIN_SIGNAL_CONF_TO_SEND"   : 0.60,     # Notify tu signals ≥ 60% confidence
    "DRAWDOWN_ALERT_PCT"        : 0.05,     # Alert kama drawdown ≥ 5%

    # ── 🎨 Emoji Map ─────────────────────────────────────────────────────────────
    "EMOJI"                     : {
        "BUY"        : "🟢",   "SELL"      : "🔴",
        "WIN"        : "✅",   "LOSS"      : "❌",
        "BE"         : "🔒",   "PARTIAL"   : "📊",
        "ALERT"      : "🚨",   "INFO"      : "ℹ️",
        "ROCKET"     : "🚀",   "MONEY"     : "💰",
        "CHART_UP"   : "📈",   "CHART_DOWN": "📉",
        "CLOCK"      : "⏰",   "FIRE"      : "🔥",
        "GOLD"       : "🥇",   "SHIELD"    : "🛡️",
        "BOT"        : "🤖",   "NEWS"      : "📰",
        "WARNING"    : "⚠️",   "STAR"      : "⭐",
        "DIAMOND"    : "💎",   "THUNDER"   : "⚡",
        "TARGET"     : "🎯",   "TROPHY"    : "🏆",
        "LOCK"       : "🔐",   "KEY"       : "🔑",
        "SIGNAL"     : "📡",   "ACCOUNT"   : "🏦",
        "SCALPING"   : "⚡",   "SWING"     : "🌊",
        "INTRADAY"   : "📊",   "LONG"      : "🚀",
        "CANDLE"     : "🕯️",   "CALENDAR"  : "📅",
        "GRAPH"      : "📉",   "UP"        : "🔼",
        "DOWN"       : "🔽",   "PROFIT"    : "💸",
    },
}

# ── Telegram Message Templates (HTML format) ────────────────────────────────────

TELEGRAM_TEMPLATES: Dict[str, str] = {

    # ── Signal Imefunguliwa ──────────────────────────────────────────────────────
    "SIGNAL_OPEN": (
        "╔══════════════════════════════╗\n"
        "║  🤖 <b>NANOBOT AI SIGNAL</b>        ║\n"
        "╚══════════════════════════════╝\n\n"
        "{DIR_EMOJI}  <b>{DIRECTION}</b> — <b>{SYMBOL}</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "📌 <b>Entry</b>    : <code>{ENTRY}</code>\n"
        "🛑 <b>Stop Loss</b> : <code>{SL}</code>  (<i>{SL_PIPS}p</i>)\n"
        "🎯 <b>TP 1</b>     : <code>{TP1}</code>  (<i>{TP1_PIPS}p</i>)\n"
        "🎯 <b>TP 2</b>     : <code>{TP2}</code>  (<i>{TP2_PIPS}p</i>)\n"
        "🎯 <b>TP 3</b>     : <code>{TP3}</code>  (<i>{TP3_PIPS}p</i>)\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "📦 <b>Lot</b>      : <code>{LOT}</code>  |  R:R = <b>{RR}</b>\n"
        "🏦 <b>Broker</b>   : {BROKER}  |  {ACCOUNT_TYPE}\n"
        "⏱️  <b>TF</b>       : {TIMEFRAME}  |  🕐 {SESSION}\n"
        "📐 <b>Mode</b>     : {TRADING_MODE}\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "🧠 <b>Confluence</b>: {REASONS}\n"
        "📊 <b>Score</b>    : <b>{SCORE}/100</b>  |  "
        "🎯 Conf: <b>{CONFIDENCE}%</b>\n"
        "📡 <b>HTF Bias</b> : {HTF_BIAS}\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "⏰ {DATETIME} UTC  |  #NanoBotAI\n"
        "🛡️  <i>Trade responsibly. Manage your risk.</i>"
    ),

    # ── Trade Imefungwa kwa Faida ────────────────────────────────────────────────
    "SIGNAL_CLOSE_WIN": (
        "╔══════════════════════════════╗\n"
        "║  ✅ <b>TRADE IMEFUNGWA — FAIDA</b>   ║\n"
        "╚══════════════════════════════╝\n\n"
        "💰 <b>{SYMBOL}</b> {DIRECTION} → <b>+{PNL_USD}$</b> "
        "(<i>+{PNL_PIPS}p</i>)\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "📌 Entry    : <code>{ENTRY}</code>\n"
        "📌 Funga    : <code>{CLOSE_PRICE}</code>\n"
        "⏱️  Muda     : {HOLD_TIME}\n"
        "🏦 Broker   : {BROKER}\n"
        "📋 Sababu   : {CLOSE_REASON}\n"
        "📦 Lot      : <code>{LOT}</code>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "💼 Balance  : <b>${BALANCE}</b>\n"
        "📊 Equity   : <b>${EQUITY}</b>\n"
        "📈 Leo P/L  : <b>{DAILY_PNL}$</b>\n"
        "⏰ {DATETIME} UTC"
    ),

    # ── Trade Imefungwa kwa Hasara ───────────────────────────────────────────────
    "SIGNAL_CLOSE_LOSS": (
        "╔══════════════════════════════╗\n"
        "║  ❌ <b>TRADE IMEFUNGWA — HASARA</b>  ║\n"
        "╚══════════════════════════════╝\n\n"
        "📉 <b>{SYMBOL}</b> {DIRECTION} → <b>-{PNL_USD}$</b> "
        "(<i>-{PNL_PIPS}p</i>)\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "📌 Entry    : <code>{ENTRY}</code>\n"
        "📌 Funga    : <code>{CLOSE_PRICE}</code>\n"
        "⏱️  Muda     : {HOLD_TIME}\n"
        "🏦 Broker   : {BROKER}\n"
        "📋 Sababu   : {CLOSE_REASON}\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "💼 Balance  : <b>${BALANCE}</b>\n"
        "📊 Equity   : <b>${EQUITY}</b>\n"
        "📉 Leo P/L  : <b>{DAILY_PNL}$</b>\n"
        "⏰ {DATETIME} UTC"
    ),

    # ── Partial Close ────────────────────────────────────────────────────────────
    "PARTIAL_CLOSE": (
        "📊 <b>PARTIAL CLOSE — {SYMBOL}</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "🎯 TP{TP_LEVEL} imefikiwa!\n"
        "💰 Lot iliyofungwa : <code>{CLOSED_LOT}</code>\n"
        "💰 P/L             : <b>+{PNL_USD}$</b>\n"
        "📦 Lot iliyobaki   : <code>{REMAINING_LOT}</code>\n"
        "🔒 SL mpya         : <code>{NEW_SL}</code>\n"
        "⏰ {DATETIME} UTC"
    ),

    # ── Breakeven ────────────────────────────────────────────────────────────────
    "BREAKEVEN": (
        "🔒 <b>BREAKEVEN — {SYMBOL}</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "SL imesogezwa → Entry <code>{ENTRY}</code>\n"
        "Capital ilindwa : <b>{PROTECTED_USD}$</b>\n"
        "Lot iliyobaki   : <code>{LOT}</code>\n"
        "⏰ {DATETIME} UTC"
    ),

    # ── Ripoti ya Kila Siku ──────────────────────────────────────────────────────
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
        "📉 Max DD leo: <b>{MAX_DD}%</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "🏆 Symbol bora  : <b>{BEST_SYMBOL}</b> (+{BEST_PNL}$)\n"
        "📅 Session bora : <b>{BEST_SESSION}</b>\n"
        "💡 Somo la leo  : <i>{LESSON}</i>\n"
        "⏰ {DATETIME} UTC  |  #DailyReport"
    ),

    # ── Ripoti ya Wiki ───────────────────────────────────────────────────────────
    "WEEKLY_SUMMARY": (
        "╔══════════════════════════════╗\n"
        "║  🗓️  <b>RIPOTI YA WIKI</b>           ║\n"
        "╚══════════════════════════════╝\n\n"
        "📅 Wiki: <b>{WEEK_DATES}</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "📈 Trades    : <b>{TOTAL_TRADES}</b> ({WIN_RATE}% WR)\n"
        "💰 P/L Wiki  : <b>{WEEKLY_PNL}$</b>\n"
        "⚖️  Profit F  : <b>{PROFIT_FACTOR}</b>\n"
        "📉 Max DD    : <b>{MAX_DD}%</b>\n"
        "🏆 Sharpe    : <b>{SHARPE}</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "💼 Balance   : <b>${BALANCE}</b>\n"
        "🔝 Top Symbol: <b>{TOP_SYMBOL}</b>\n"
        "⏰ {DATETIME} UTC  |  #WeeklyReport"
    ),

    # ── Habari za Soko (FXStreet) ───────────────────────────────────────────────
    "NEWS_ALERT": (
        "📰 <b>HABARI ZA SOKO — {IMPACT} IMPACT</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "🌍 <b>{CURRENCY}</b> — {EVENT}\n"
        "⏰ Wakati    : <code>{TIME} UTC</code>\n"
        "📊 Actual    : <b>{ACTUAL}</b>\n"
        "📊 Forecast  : {FORECAST}\n"
        "📊 Previous  : {PREVIOUS}\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "⚠️  <i>Tahadhari: acha biashara {BLOCK_MIN} dakika!</i>\n"
        "🔗 <a href='{URL}'>FXStreet →</a>"
    ),

    # ── Habari Dakika 15 Kabla ───────────────────────────────────────────────────
    "NEWS_APPROACHING": (
        "⚠️  <b>HABARI INAKUJA — {IMPACT}</b>\n"
        "🌍 <b>{CURRENCY}</b> — {EVENT}\n"
        "⏰ Dakika {MINUTES_LEFT} zinabaki\n"
        "🛑 Usifungue biashara mpya!"
    ),

    # ── System Start ────────────────────────────────────────────────────────────
    "SYSTEM_START": (
        "🤖 <b>NANOBOT AI v{VERSION} IMEANZA</b> 🚀\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "✅ Mode      : {MODE}\n"
        "✅ Accounts  : {ACCOUNTS}\n"
        "✅ Symbols   : {SYMBOL_COUNT} (E:{EXNESS_COUNT} + D:{DERIV_COUNT})\n"
        "✅ Bridge    : {BRIDGE_STATUS}\n"
        "✅ Telegram  : Connected ✅\n"
        "✅ FXStreet  : {NEWS_STATUS}\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "⏰ {DATETIME} UTC  |  NanoBot AI"
    ),

    # ── System Stop ─────────────────────────────────────────────────────────────
    "SYSTEM_STOP": (
        "🛑 <b>NANOBOT AI IMESIMAMA</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "📋 Sababu    : {REASON}\n"
        "📈 Trades leo: {TRADES_TODAY}\n"
        "💰 P/L leo   : {PNL_TODAY}$\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "⏰ {DATETIME} UTC"
    ),

    # ── Error Alert ──────────────────────────────────────────────────────────────
    "ERROR_ALERT": (
        "🚨 <b>NANOBOT ERROR</b> 🚨\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "❌ <b>{ERROR_TYPE}</b>\n"
        "<code>{ERROR_MSG}</code>\n"
        "📍 Context   : {CONTEXT}\n"
        "🔁 Retry     : {RETRY_COUNT}/{RETRY_MAX}\n"
        "⏰ {DATETIME} UTC"
    ),

    # ── Daily Loss Limit ─────────────────────────────────────────────────────────
    "DAILY_LOSS_LIMIT": (
        "🚨 <b>DAILY LOSS LIMIT IMEFIKIWA!</b> 🚨\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "📉 Hasara ya leo   : <b>-{LOSS_USD}$ ({LOSS_PCT}%)</b>\n"
        "💼 Balance          : <b>${BALANCE}</b>\n"
        "🏦 Account          : {ACCOUNT}\n"
        "🛑 <b>Biashara ZOTE zimesimama kwa leo</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "⏰ {DATETIME} UTC\n"
        "⚠️  <i>Pumzika. Tathmini mkakati. Rudi kesho.</i>"
    ),

    # ── Drawdown Warning ─────────────────────────────────────────────────────────
    "DRAWDOWN_WARNING": (
        "⚠️  <b>DRAWDOWN WARNING</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "📉 Drawdown sasa : <b>{DD_PCT}%</b>\n"
        "💼 Balance        : <b>${BALANCE}</b>\n"
        "📊 Limit          : {LIMIT_PCT}%\n"
        "⚠️  Punguza lot sizes na uwe makini!\n"
        "⏰ {DATETIME} UTC"
    ),

    # ── Connection Alert ─────────────────────────────────────────────────────────
    "CONNECTION_LOST": (
        "🔌 <b>CONNECTION IMEVUNJIKA</b> ⚠️\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "🏦 Account   : {ACCOUNT}\n"
        "📋 Sababu    : {REASON}\n"
        "🔁 Jaribu tena kwa sekunde {RECONNECT_SEC}...\n"
        "⏰ {DATETIME} UTC"
    ),

    "CONNECTION_RESTORED": (
        "✅ <b>CONNECTION IMEREJEA</b>\n"
        "🏦 {ACCOUNT} imeunganika tena\n"
        "⏰ {DATETIME} UTC"
    ),
}

# ── send_telegram() — Helper function kwa moduli zingine ───────────────────────

def send_telegram(
    message    : str,
    chat_id    : Optional[str] = None,
    silent     : bool = False,
    parse_mode : Optional[str] = None,
) -> bool:
    """
    Tuma ujumbe kwa Telegram.

    Args:
        message    : Ujumbe wa HTML au text
        chat_id    : Chat ID (None = tumia default kutoka config)
        silent     : True = tuma bila sauti
        parse_mode : "HTML" | "Markdown" | None (default kutoka config)

    Returns:
        True kama imefanikiwa, False kama imeshindwa au ENABLED=False.
    """
    if not TELEGRAM_CONFIG["ENABLED"]:
        return False
    token = TELEGRAM_CONFIG.get("BOT_TOKEN", "")
    _cid  = chat_id or TELEGRAM_CONFIG.get("CHAT_ID", "")
    if not token:
        return False
    if not _cid:
        return False
    try:
        import urllib.request
        import json as _json
        url     = f"{TELEGRAM_CONFIG['API_BASE_URL']}{token}/sendMessage"
        payload = {
            "chat_id"              : str(_cid),
            "text"                 : message[:TELEGRAM_CONFIG["MAX_MSG_LENGTH"]],
            "parse_mode"           : parse_mode or TELEGRAM_CONFIG["PARSE_MODE"],
            "disable_web_page_preview": TELEGRAM_CONFIG["DISABLE_PREVIEW"],
            "disable_notification" : silent,
        }
        data    = _json.dumps(payload).encode("utf-8")
        req     = urllib.request.Request(url, data=data,
                      headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=TELEGRAM_CONFIG["TIMEOUT_SEC"]) as resp:
            return resp.status == 200
    except Exception:
        return False

# ══════════════════════════════════════════════════════════════════════════════
# §9 ║ FXSTREET NEWS CONFIG — HABARI ZA REAL-TIME
# ══════════════════════════════════════════════════════════════════════════════
#
#  FXStreet inatoa kalenda ya kiuchumi ya wakati halisi.
#  Hakuna API key inayohitajika — inatumia web scraping ya kawaida.
#  Endpoint ya JSON inapatikana bila usajili.
#
# ══════════════════════════════════════════════════════════════════════════════

FXSTREET_CONFIG: Dict[str, Any] = {

    # ── Swichi ──────────────────────────────────────────────────────────────────
    "ENABLED"                   : True,

    # ── URLs za FXStreet ────────────────────────────────────────────────────────
    "BASE_URL"                  : "https://www.fxstreet.com/economic-calendar",
    "CALENDAR_API_URL"          : "https://calendar.fxstreet.com/globalcalendarevents",
    "CALENDAR_JSON_URL"         : "https://calendar.fxstreet.com/eventdate/?culture=en",
    "NEWS_URL"                  : "https://www.fxstreet.com/news",

    # ── Mipangilio ya Fetching ───────────────────────────────────────────────────
    "UPDATE_INTERVAL_MIN"       : 15,     # Refresh kila dakika 15
    "PREFETCH_HOURS_AHEAD"      : 4,      # Pata habari za masaa 4 yanayokuja
    "CACHE_TTL_MIN"             : 10,     # Cache inakaa dakika 10
    "CACHE_FILE"                : NEWS_CACHE,
    "REQUEST_TIMEOUT_SEC"       : 15,
    "RETRY_MAX"                 : 3,
    "RETRY_DELAY_SEC"           : 5.0,
    "USER_AGENT"                : (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/122.0.0.0 Safari/537.36"
    ),

    # ── Ngazi za Impact ──────────────────────────────────────────────────────────
    "IMPACT_LEVELS"             : {
        "HIGH"   : {"emoji": "🔴", "block_min": 30, "alert_before_min": 15},
        "MEDIUM" : {"emoji": "🟡", "block_min": 10, "alert_before_min": 5},
        "LOW"    : {"emoji": "⚪", "block_min": 0,  "alert_before_min": 0},
    },

    # Maneno yanayoashiria HIGH impact
    "HIGH_IMPACT_KEYWORDS"      : [
        "NFP", "Nonfarm", "Nonfarm Payroll",
        "CPI", "Inflation", "Core CPI",
        "GDP", "Gross Domestic",
        "FOMC", "Fed Decision", "Interest Rate Decision",
        "Federal Funds Rate",
        "Employment Change", "Unemployment Rate",
        "PCE", "Personal Consumption",
        "PMI", "Manufacturing PMI", "Services PMI",
        "Retail Sales",
        "Trade Balance", "Current Account",
        "Fed", "ECB", "BOE", "BOJ", "RBA", "SNB", "BOC", "RBNZ",
        "Powell", "Lagarde", "Bailey",
        "Flash Crash", "Emergency",
    ],

    # ── Sarafu za Kufuatilia ─────────────────────────────────────────────────────
    "WATCHED_CURRENCIES"        : [
        "USD", "EUR", "GBP", "JPY",
        "AUD", "NZD", "CAD", "CHF",
        "CNY", "XAU", "ALL",
    ],

    # Events za kupuuza
    "IGNORE_EVENTS"             : [
        "Holiday", "Bank Holiday", "Market Closed",
        "Auction", "Bill Auction", "Bond Auction",
        "Speech (Low Impact)", "Testimony (Low)",
    ],

    # ── Zuia Trading Kabla/Baada ya Habari ──────────────────────────────────────
    "BLOCK_HIGH_IMPACT_BEFORE_MIN"  : 30,   # Dakika 30 kabla
    "BLOCK_HIGH_IMPACT_AFTER_MIN"   : 15,   # Dakika 15 baada
    "BLOCK_MEDIUM_IMPACT_BEFORE_MIN": 10,
    "BLOCK_MEDIUM_IMPACT_AFTER_MIN" : 5,
    "SEND_ALERT_BEFORE_MIN"         : 15,   # Tuma Telegram dakika 15 kabla

    # ── URL ya Calendar kwa browser ─────────────────────────────────────────────
    "BROWSER_URL"               : "https://www.fxstreet.com/economic-calendar",
}


# ══════════════════════════════════════════════════════════════════════════════
# §10 ║ EXNESS SYMBOLS DATABASE — Specs kamili kwa kila symbol
# ══════════════════════════════════════════════════════════════════════════════

def _sym(
    display     : str,
    category    : str,
    pip         : float,
    digits      : int,
    contract    : float,
    pv          : float,
    min_lot     : float,
    max_lot     : float,
    step        : float,
    spread_typ  : float,
    spread_max  : float,
    sl_pips     : int,
    tp_pips     : int,
    sl_atr      : float = 1.2,
    tp_rr       : float = 2.0,
    trailing    : int   = 0,
    breakeven   : int   = 0,
    is_jpy      : bool  = False,
    is_crypto   : bool  = False,
    is_synthetic: bool  = False,
    is_commodity: bool  = False,
    is_index    : bool  = False,
    is_energy   : bool  = False,
    confidence_min: float = 0.58,
    atr_typical : float = 0.0,
    swap_long   : float = 0.0,
    swap_short  : float = 0.0,
    sessions    : Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Builder function kwa Exness symbol entry."""
    pip_d = len(str(pip).rstrip("0").split(".")[-1]) if "." in str(pip) else 0
    return {
        "display_name"          : display,
        "broker"                : "EXNESS",
        "category"              : category,
        "pip_size"              : pip,
        "pip_digits"            : pip_d,
        "point_size"            : pip / 10,
        "digits"                : digits,
        "contract_size"         : contract,
        "pip_value_per_lot"     : pv,
        "min_lot"               : min_lot,
        "max_lot"               : max_lot,
        "lot_step"              : step,
        "spread_typical_pips"   : spread_typ,
        "spread_max_pips"       : spread_max,
        "default_sl_pips"       : sl_pips,
        "default_tp_pips"       : tp_pips,
        "sl_atr_multiplier"     : sl_atr,
        "tp_rr_ratio"           : tp_rr,
        "trailing_pips"         : trailing if trailing else sl_pips,
        "breakeven_pips"        : breakeven if breakeven else int(sl_pips * 0.5),
        "is_jpy_pair"           : is_jpy,
        "is_crypto"             : is_crypto,
        "is_synthetic"          : is_synthetic,
        "is_commodity"          : is_commodity,
        "is_index"              : is_index,
        "is_energy"             : is_energy,
        "is_24h"                : is_crypto or is_synthetic,
        "confidence_min"        : confidence_min,
        "atr_typical"           : atr_typical if atr_typical else pip * sl_pips,
        "swap_long"             : swap_long,
        "swap_short"            : swap_short,
        "optimal_sessions"      : sessions or ["LONDON", "NEW_YORK"],
    }

EXNESS_SYMBOLS: Dict[str, Dict[str, Any]] = {

    # ── 🥇 METALS ─────────────────────────────────────────────────────────────
    "XAUUSDm": _sym("Gold / USD (Exness)",       "metal",
        pip=0.1,    digits=2, contract=100,    pv=1.0,
        min_lot=0.001, max_lot=50.0, step=0.001,
        spread_typ=1.5, spread_max=8.0,
        sl_pips=150, tp_pips=300, sl_atr=1.2, tp_rr=2.0,
        trailing=100, breakeven=75,
        is_commodity=True, confidence_min=0.60, atr_typical=15.0,
        swap_long=-2.5, swap_short=0.5,
        sessions=["LONDON", "NEW_YORK", "NY_LONDON_OVL"]),

    "XAGUSDm": _sym("Silver / USD (Exness)",     "metal",
        pip=0.01,   digits=3, contract=5000,   pv=5.0,
        min_lot=0.001, max_lot=50.0, step=0.001,
        spread_typ=2.0, spread_max=12.0,
        sl_pips=200, tp_pips=400, sl_atr=1.5, tp_rr=2.0,
        is_commodity=True, confidence_min=0.60, atr_typical=20.0,
        swap_long=-3.0, swap_short=0.3,
        sessions=["LONDON", "NEW_YORK"]),

    "XPDUSDm": _sym("Palladium / USD (Exness)",  "metal",
        pip=0.1,    digits=2, contract=100,    pv=1.0,
        min_lot=0.001, max_lot=10.0, step=0.001,
        spread_typ=5.0, spread_max=30.0,
        sl_pips=300, tp_pips=600, sl_atr=2.0, tp_rr=2.0,
        is_commodity=True, confidence_min=0.65, atr_typical=50.0,
        sessions=["LONDON", "NEW_YORK"]),

    "XPTUSDm": _sym("Platinum / USD (Exness)",   "metal",
        pip=0.1,    digits=2, contract=100,    pv=1.0,
        min_lot=0.001, max_lot=10.0, step=0.001,
        spread_typ=4.0, spread_max=20.0,
        sl_pips=250, tp_pips=500, sl_atr=1.8, tp_rr=2.0,
        is_commodity=True, confidence_min=0.65, atr_typical=30.0,
        sessions=["LONDON", "NEW_YORK"]),

    # ── ⛽ ENERGY ──────────────────────────────────────────────────────────────
    "USOILm": _sym("US Oil WTI (Exness)",        "energy",
        pip=0.01,   digits=3, contract=1000,   pv=1.0,
        min_lot=0.001, max_lot=10.0, step=0.001,
        spread_typ=3.0, spread_max=15.0,
        sl_pips=300, tp_pips=600, sl_atr=1.5, tp_rr=2.0,
        is_energy=True, confidence_min=0.62, atr_typical=1.5,
        swap_long=-5.0, swap_short=-2.0,
        sessions=["LONDON", "NEW_YORK"]),

    "UKOILm": _sym("UK Oil Brent (Exness)",      "energy",
        pip=0.01,   digits=3, contract=1000,   pv=1.0,
        min_lot=0.001, max_lot=10.0, step=0.001,
        spread_typ=4.0, spread_max=18.0,
        sl_pips=300, tp_pips=600, sl_atr=1.5, tp_rr=2.0,
        is_energy=True, confidence_min=0.62, atr_typical=1.5,
        sessions=["LONDON"]),

    "NGASm":  _sym("Natural Gas (Exness)",       "energy",
        pip=0.001,  digits=3, contract=10000,  pv=1.0,
        min_lot=0.001, max_lot=5.0, step=0.001,
        spread_typ=5.0, spread_max=30.0,
        sl_pips=400, tp_pips=800, sl_atr=2.0, tp_rr=2.0,
        is_energy=True, confidence_min=0.68, atr_typical=0.1,
        sessions=["NEW_YORK"]),

    # ── 💱 FOREX MAJORS ───────────────────────────────────────────────────────
    "EURUSDm": _sym("EUR / USD (Exness)",         "forex_major",
        pip=0.0001, digits=5, contract=100000, pv=10.0,
        min_lot=0.001, max_lot=10.0, step=0.001,
        spread_typ=0.8, spread_max=4.0,
        sl_pips=80, tp_pips=160, sl_atr=1.2, tp_rr=2.0,
        trailing=60, breakeven=40, confidence_min=0.58, atr_typical=0.0080,
        swap_long=-3.5, swap_short=0.5,
        sessions=["LONDON", "NEW_YORK", "NY_LONDON_OVL"]),

    "GBPUSDm": _sym("GBP / USD (Exness)",         "forex_major",
        pip=0.0001, digits=5, contract=100000, pv=10.0,
        min_lot=0.001, max_lot=10.0, step=0.001,
        spread_typ=1.2, spread_max=6.0,
        sl_pips=100, tp_pips=200, sl_atr=1.3, tp_rr=2.0,
        trailing=70, breakeven=50, confidence_min=0.58, atr_typical=0.0100,
        swap_long=-3.0, swap_short=1.0,
        sessions=["LONDON", "NEW_YORK", "NY_LONDON_OVL"]),

    "USDJPYm": _sym("USD / JPY (Exness)",         "forex_major",
        pip=0.01,   digits=3, contract=100000, pv=6.6,
        min_lot=0.001, max_lot=10.0, step=0.001,
        spread_typ=0.8, spread_max=4.0,
        sl_pips=80, tp_pips=160, sl_atr=1.2, tp_rr=2.0,
        trailing=60, breakeven=40,
        is_jpy=True, confidence_min=0.58, atr_typical=0.80,
        swap_long=2.0, swap_short=-5.0,
        sessions=["TOKYO", "LONDON", "NEW_YORK"]),

    "USDCHFm": _sym("USD / CHF (Exness)",         "forex_major",
        pip=0.0001, digits=5, contract=100000, pv=11.0,
        min_lot=0.001, max_lot=10.0, step=0.001,
        spread_typ=1.0, spread_max=5.0,
        sl_pips=80, tp_pips=160, sl_atr=1.2, tp_rr=2.0,
        confidence_min=0.58, atr_typical=0.0080,
        swap_long=-2.0, swap_short=0.5,
        sessions=["LONDON", "NEW_YORK"]),

    "AUDUSDm": _sym("AUD / USD (Exness)",         "forex_major",
        pip=0.0001, digits=5, contract=100000, pv=10.0,
        min_lot=0.001, max_lot=10.0, step=0.001,
        spread_typ=0.9, spread_max=5.0,
        sl_pips=80, tp_pips=160, sl_atr=1.2, tp_rr=2.0,
        confidence_min=0.58, atr_typical=0.0075,
        swap_long=-2.0, swap_short=0.3,
        sessions=["TOKYO", "LONDON"]),

    "NZDUSDm": _sym("NZD / USD (Exness)",         "forex_major",
        pip=0.0001, digits=5, contract=100000, pv=10.0,
        min_lot=0.001, max_lot=10.0, step=0.001,
        spread_typ=1.2, spread_max=6.0,
        sl_pips=80, tp_pips=160, sl_atr=1.2, tp_rr=2.0,
        confidence_min=0.58, atr_typical=0.0070,
        swap_long=-1.8, swap_short=0.2,
        sessions=["TOKYO", "LONDON"]),

    "USDCADm": _sym("USD / CAD (Exness)",         "forex_major",
        pip=0.0001, digits=5, contract=100000, pv=7.8,
        min_lot=0.001, max_lot=10.0, step=0.001,
        spread_typ=1.0, spread_max=5.0,
        sl_pips=80, tp_pips=160, sl_atr=1.2, tp_rr=2.0,
        confidence_min=0.58, atr_typical=0.0080,
        swap_long=-3.0, swap_short=0.8,
        sessions=["LONDON", "NEW_YORK"]),

    # ── 💱 FOREX MINORS ───────────────────────────────────────────────────────
    "EURGBPm": _sym("EUR / GBP (Exness)",         "forex_minor",
        pip=0.0001, digits=5, contract=100000, pv=13.0,
        min_lot=0.001, max_lot=10.0, step=0.001,
        spread_typ=1.0, spread_max=5.0,
        sl_pips=60, tp_pips=120, sl_atr=1.2, tp_rr=2.0,
        confidence_min=0.60, atr_typical=0.0050,
        sessions=["LONDON"]),

    "EURJPYm": _sym("EUR / JPY (Exness)",         "forex_minor",
        pip=0.01,   digits=3, contract=100000, pv=6.6,
        min_lot=0.001, max_lot=10.0, step=0.001,
        spread_typ=1.5, spread_max=7.0,
        sl_pips=100, tp_pips=200, sl_atr=1.3, tp_rr=2.0,
        is_jpy=True, confidence_min=0.60, atr_typical=1.0,
        sessions=["TOKYO", "LONDON", "NY_LONDON_OVL"]),

    "GBPJPYm": _sym("GBP / JPY (Exness)",         "forex_minor",
        pip=0.01,   digits=3, contract=100000, pv=6.6,
        min_lot=0.001, max_lot=10.0, step=0.001,
        spread_typ=2.0, spread_max=10.0,
        sl_pips=130, tp_pips=260, sl_atr=1.5, tp_rr=2.0,
        is_jpy=True, confidence_min=0.62, atr_typical=1.3,
        sessions=["TOKYO", "LONDON", "NY_LONDON_OVL"]),

    "AUDJPYm": _sym("AUD / JPY (Exness)",         "forex_minor",
        pip=0.01,   digits=3, contract=100000, pv=6.6,
        min_lot=0.001, max_lot=10.0, step=0.001,
        spread_typ=1.8, spread_max=8.0,
        sl_pips=100, tp_pips=200, sl_atr=1.3, tp_rr=2.0,
        is_jpy=True, confidence_min=0.60, atr_typical=0.9,
        sessions=["TOKYO", "LONDON"]),

    "EURAUDm": _sym("EUR / AUD (Exness)",         "forex_minor",
        pip=0.0001, digits=5, contract=100000, pv=7.0,
        min_lot=0.001, max_lot=10.0, step=0.001,
        spread_typ=2.0, spread_max=9.0,
        sl_pips=100, tp_pips=200, sl_atr=1.3, tp_rr=2.0,
        confidence_min=0.60, atr_typical=0.0090,
        sessions=["LONDON", "TOKYO"]),

    "GBPAUDm": _sym("GBP / AUD (Exness)",         "forex_minor",
        pip=0.0001, digits=5, contract=100000, pv=7.0,
        min_lot=0.001, max_lot=10.0, step=0.001,
        spread_typ=2.5, spread_max=12.0,
        sl_pips=120, tp_pips=240, sl_atr=1.5, tp_rr=2.0,
        confidence_min=0.62, atr_typical=0.0120,
        sessions=["LONDON", "TOKYO"]),

    "EURCADm": _sym("EUR / CAD (Exness)",         "forex_minor",
        pip=0.0001, digits=5, contract=100000, pv=7.8,
        min_lot=0.001, max_lot=10.0, step=0.001,
        spread_typ=1.8, spread_max=8.0,
        sl_pips=90, tp_pips=180, sl_atr=1.3, tp_rr=2.0,
        confidence_min=0.60, atr_typical=0.0090,
        sessions=["LONDON", "NEW_YORK"]),

    "GBPCADm": _sym("GBP / CAD (Exness)",         "forex_minor",
        pip=0.0001, digits=5, contract=100000, pv=7.8,
        min_lot=0.001, max_lot=10.0, step=0.001,
        spread_typ=2.5, spread_max=11.0,
        sl_pips=110, tp_pips=220, sl_atr=1.4, tp_rr=2.0,
        confidence_min=0.62, atr_typical=0.0110,
        sessions=["LONDON", "NEW_YORK"]),

    "CHFJPYm": _sym("CHF / JPY (Exness)",         "forex_minor",
        pip=0.01,   digits=3, contract=100000, pv=6.6,
        min_lot=0.001, max_lot=10.0, step=0.001,
        spread_typ=2.5, spread_max=12.0,
        sl_pips=110, tp_pips=220, sl_atr=1.4, tp_rr=2.0,
        is_jpy=True, confidence_min=0.62, atr_typical=1.1,
        sessions=["TOKYO", "LONDON"]),

    "NZDJPYm": _sym("NZD / JPY (Exness)",         "forex_minor",
        pip=0.01,   digits=3, contract=100000, pv=6.6,
        min_lot=0.001, max_lot=10.0, step=0.001,
        spread_typ=2.0, spread_max=10.0,
        sl_pips=100, tp_pips=200, sl_atr=1.3, tp_rr=2.0,
        is_jpy=True, confidence_min=0.60, atr_typical=0.9,
        sessions=["TOKYO", "LONDON"]),

    "EURCHFm": _sym("EUR / CHF (Exness)",         "forex_minor",
        pip=0.0001, digits=5, contract=100000, pv=11.0,
        min_lot=0.001, max_lot=10.0, step=0.001,
        spread_typ=1.5, spread_max=7.0,
        sl_pips=80, tp_pips=160, sl_atr=1.2, tp_rr=2.0,
        confidence_min=0.60, atr_typical=0.0060,
        sessions=["LONDON"]),

    "GBPCHFm": _sym("GBP / CHF (Exness)",         "forex_minor",
        pip=0.0001, digits=5, contract=100000, pv=11.0,
        min_lot=0.001, max_lot=10.0, step=0.001,
        spread_typ=2.5, spread_max=11.0,
        sl_pips=110, tp_pips=220, sl_atr=1.4, tp_rr=2.0,
        confidence_min=0.62, atr_typical=0.0100,
        sessions=["LONDON"]),

    "CADJPYm": _sym("CAD / JPY (Exness)",         "forex_minor",
        pip=0.01,   digits=3, contract=100000, pv=6.6,
        min_lot=0.001, max_lot=10.0, step=0.001,
        spread_typ=2.5, spread_max=12.0,
        sl_pips=100, tp_pips=200, sl_atr=1.3, tp_rr=2.0,
        is_jpy=True, confidence_min=0.62, atr_typical=0.9,
        sessions=["TOKYO", "LONDON"]),

    "NZDCADm": _sym("NZD / CAD (Exness)",         "forex_minor",
        pip=0.0001, digits=5, contract=100000, pv=7.8,
        min_lot=0.001, max_lot=10.0, step=0.001,
        spread_typ=2.0, spread_max=9.0,
        sl_pips=90, tp_pips=180, sl_atr=1.3, tp_rr=2.0,
        confidence_min=0.62, atr_typical=0.0080,
        sessions=["LONDON"]),

    "AUDCADm": _sym("AUD / CAD (Exness)",         "forex_minor",
        pip=0.0001, digits=5, contract=100000, pv=7.8,
        min_lot=0.001, max_lot=10.0, step=0.001,
        spread_typ=1.8, spread_max=8.0,
        sl_pips=80, tp_pips=160, sl_atr=1.2, tp_rr=2.0,
        confidence_min=0.60, atr_typical=0.0075,
        sessions=["LONDON"]),

    "AUDNZDm": _sym("AUD / NZD (Exness)",         "forex_minor",
        pip=0.0001, digits=5, contract=100000, pv=7.0,
        min_lot=0.001, max_lot=10.0, step=0.001,
        spread_typ=1.5, spread_max=7.0,
        sl_pips=70, tp_pips=140, sl_atr=1.2, tp_rr=2.0,
        confidence_min=0.60, atr_typical=0.0060,
        sessions=["TOKYO"]),

    # ── 💱 FOREX EXOTICS ──────────────────────────────────────────────────────
    "USDMXNm": _sym("USD / MXN (Exness)",         "forex_exotic",
        pip=0.0001, digits=4, contract=100000, pv=5.5,
        min_lot=0.001, max_lot=5.0, step=0.001,
        spread_typ=5.0, spread_max=25.0,
        sl_pips=200, tp_pips=400, sl_atr=1.5, tp_rr=2.0,
        confidence_min=0.65, atr_typical=0.02,
        sessions=["NEW_YORK"]),

    "USDZARm": _sym("USD / ZAR (Exness)",         "forex_exotic",
        pip=0.0001, digits=4, contract=100000, pv=5.2,
        min_lot=0.001, max_lot=5.0, step=0.001,
        spread_typ=8.0, spread_max=40.0,
        sl_pips=300, tp_pips=600, sl_atr=2.0, tp_rr=2.0,
        confidence_min=0.68, atr_typical=0.04,
        sessions=["LONDON", "NEW_YORK"]),

    "USDSEKm": _sym("USD / SEK (Exness)",         "forex_exotic",
        pip=0.0001, digits=4, contract=100000, pv=9.5,
        min_lot=0.001, max_lot=5.0, step=0.001,
        spread_typ=6.0, spread_max=30.0,
        sl_pips=200, tp_pips=400, sl_atr=1.5, tp_rr=2.0,
        confidence_min=0.65, atr_typical=0.02,
        sessions=["LONDON"]),

    "USDNOKm": _sym("USD / NOK (Exness)",         "forex_exotic",
        pip=0.0001, digits=4, contract=100000, pv=9.2,
        min_lot=0.001, max_lot=5.0, step=0.001,
        spread_typ=7.0, spread_max=35.0,
        sl_pips=200, tp_pips=400, sl_atr=1.5, tp_rr=2.0,
        confidence_min=0.65, atr_typical=0.02,
        sessions=["LONDON"]),

    "EURPLNm": _sym("EUR / PLN (Exness)",         "forex_exotic",
        pip=0.0001, digits=4, contract=100000, pv=2.5,
        min_lot=0.001, max_lot=5.0, step=0.001,
        spread_typ=5.0, spread_max=25.0,
        sl_pips=200, tp_pips=400, sl_atr=1.5, tp_rr=2.0,
        confidence_min=0.65, atr_typical=0.02,
        sessions=["LONDON"]),

    "USDTRYm": _sym("USD / TRY (Exness)",         "forex_exotic",
        pip=0.0001, digits=4, contract=100000, pv=3.0,
        min_lot=0.001, max_lot=3.0, step=0.001,
        spread_typ=10.0, spread_max=50.0,
        sl_pips=400, tp_pips=800, sl_atr=2.0, tp_rr=2.0,
        confidence_min=0.70, atr_typical=0.05,
        sessions=["LONDON", "NEW_YORK"]),

    "USDSGDm": _sym("USD / SGD (Exness)",         "forex_exotic",
        pip=0.0001, digits=5, contract=100000, pv=7.4,
        min_lot=0.001, max_lot=5.0, step=0.001,
        spread_typ=4.0, spread_max=20.0,
        sl_pips=150, tp_pips=300, sl_atr=1.5, tp_rr=2.0,
        confidence_min=0.65, atr_typical=0.008,
        sessions=["TOKYO", "LONDON"]),

    "USDHKDm": _sym("USD / HKD (Exness)",         "forex_exotic",
        pip=0.0001, digits=4, contract=100000, pv=1.3,
        min_lot=0.001, max_lot=5.0, step=0.001,
        spread_typ=3.0, spread_max=15.0,
        sl_pips=100, tp_pips=200, sl_atr=1.5, tp_rr=2.0,
        confidence_min=0.65, atr_typical=0.005,
        sessions=["TOKYO"]),

    "USDCNHm": _sym("USD / CNH (Exness)",         "forex_exotic",
        pip=0.0001, digits=4, contract=100000, pv=1.4,
        min_lot=0.001, max_lot=5.0, step=0.001,
        spread_typ=4.0, spread_max=20.0,
        sl_pips=150, tp_pips=300, sl_atr=1.5, tp_rr=2.0,
        confidence_min=0.65, atr_typical=0.008,
        sessions=["TOKYO"]),

    "EURNOKm": _sym("EUR / NOK (Exness)",         "forex_exotic",
        pip=0.0001, digits=4, contract=100000, pv=9.0,
        min_lot=0.001, max_lot=5.0, step=0.001,
        spread_typ=7.0, spread_max=35.0,
        sl_pips=200, tp_pips=400, sl_atr=1.5, tp_rr=2.0,
        confidence_min=0.65, atr_typical=0.025,
        sessions=["LONDON"]),

    "EURSEKm": _sym("EUR / SEK (Exness)",         "forex_exotic",
        pip=0.0001, digits=4, contract=100000, pv=9.5,
        min_lot=0.001, max_lot=5.0, step=0.001,
        spread_typ=6.0, spread_max=30.0,
        sl_pips=200, tp_pips=400, sl_atr=1.5, tp_rr=2.0,
        confidence_min=0.65, atr_typical=0.020,
        sessions=["LONDON"]),

    # ── 📊 INDICES ────────────────────────────────────────────────────────────
    "USTECHm": _sym("US Tech 100 / Nasdaq (Exness)", "index",
        pip=1.0,    digits=2, contract=1,      pv=1.0,
        min_lot=0.001, max_lot=5.0, step=0.001,
        spread_typ=1.5, spread_max=8.0,
        sl_pips=200, tp_pips=400, sl_atr=1.2, tp_rr=2.0,
        trailing=150, breakeven=100,
        is_index=True, confidence_min=0.62, atr_typical=200.0,
        sessions=["NEW_YORK", "NY_LONDON_OVL"]),

    "US30m":  _sym("US Wall Street 30 / Dow (Exness)", "index",
        pip=1.0,    digits=2, contract=1,      pv=1.0,
        min_lot=0.001, max_lot=5.0, step=0.001,
        spread_typ=2.0, spread_max=10.0,
        sl_pips=200, tp_pips=400, sl_atr=1.2, tp_rr=2.0,
        trailing=150, breakeven=100,
        is_index=True, confidence_min=0.62, atr_typical=200.0,
        sessions=["NEW_YORK", "NY_LONDON_OVL"]),

    "SPX500m": _sym("S&P 500 (Exness)",           "index",
        pip=0.1,    digits=2, contract=1,      pv=1.0,
        min_lot=0.001, max_lot=5.0, step=0.001,
        spread_typ=0.5, spread_max=3.0,
        sl_pips=150, tp_pips=300, sl_atr=1.2, tp_rr=2.0,
        is_index=True, confidence_min=0.62, atr_typical=50.0,
        sessions=["NEW_YORK", "NY_LONDON_OVL"]),

    "UK100m": _sym("UK 100 / FTSE (Exness)",      "index",
        pip=1.0,    digits=2, contract=1,      pv=1.28,
        min_lot=0.001, max_lot=5.0, step=0.001,
        spread_typ=1.5, spread_max=7.0,
        sl_pips=150, tp_pips=300, sl_atr=1.2, tp_rr=2.0,
        is_index=True, confidence_min=0.62, atr_typical=50.0,
        sessions=["LONDON"]),

    "GER40m": _sym("Germany 40 / DAX (Exness)",   "index",
        pip=1.0,    digits=2, contract=1,      pv=1.1,
        min_lot=0.001, max_lot=5.0, step=0.001,
        spread_typ=1.5, spread_max=7.0,
        sl_pips=180, tp_pips=360, sl_atr=1.2, tp_rr=2.0,
        is_index=True, confidence_min=0.62, atr_typical=80.0,
        sessions=["LONDON", "NY_LONDON_OVL"]),

    "FRA40m": _sym("France 40 / CAC (Exness)",    "index",
        pip=1.0,    digits=2, contract=1,      pv=1.1,
        min_lot=0.001, max_lot=5.0, step=0.001,
        spread_typ=1.8, spread_max=8.0,
        sl_pips=150, tp_pips=300, sl_atr=1.2, tp_rr=2.0,
        is_index=True, confidence_min=0.62, atr_typical=50.0,
        sessions=["LONDON"]),

    "JP225m": _sym("Japan 225 / Nikkei (Exness)", "index",
        pip=1.0,    digits=2, contract=1,      pv=0.0065,
        min_lot=0.001, max_lot=5.0, step=0.001,
        spread_typ=3.0, spread_max=15.0,
        sl_pips=200, tp_pips=400, sl_atr=1.3, tp_rr=2.0,
        is_index=True, confidence_min=0.63, atr_typical=200.0,
        sessions=["TOKYO"]),

    "AUS200m": _sym("Australia 200 / ASX (Exness)", "index",
        pip=1.0,    digits=2, contract=1,      pv=0.65,
        min_lot=0.001, max_lot=5.0, step=0.001,
        spread_typ=2.0, spread_max=10.0,
        sl_pips=150, tp_pips=300, sl_atr=1.2, tp_rr=2.0,
        is_index=True, confidence_min=0.62, atr_typical=50.0,
        sessions=["TOKYO"]),

    "HK50m":  _sym("Hong Kong 50 / HSI (Exness)", "index",
        pip=1.0,    digits=2, contract=1,      pv=0.13,
        min_lot=0.001, max_lot=5.0, step=0.001,
        spread_typ=5.0, spread_max=25.0,
        sl_pips=200, tp_pips=400, sl_atr=1.5, tp_rr=2.0,
        is_index=True, confidence_min=0.65, atr_typical=150.0,
        sessions=["TOKYO"]),

    "ESPA35m": _sym("Spain 35 / IBEX (Exness)",   "index",
        pip=1.0,    digits=2, contract=1,      pv=1.1,
        min_lot=0.001, max_lot=5.0, step=0.001,
        spread_typ=3.0, spread_max=15.0,
        sl_pips=150, tp_pips=300, sl_atr=1.3, tp_rr=2.0,
        is_index=True, confidence_min=0.63, atr_typical=60.0,
        sessions=["LONDON"]),

    # ── ₿ CRYPTO ──────────────────────────────────────────────────────────────
    "BTCUSDm": _sym("Bitcoin / USD (Exness)",      "crypto",
        pip=1.0,    digits=2, contract=1,      pv=1.0,
        min_lot=0.001, max_lot=5.0, step=0.001,
        spread_typ=10.0, spread_max=50.0,
        sl_pips=500, tp_pips=1000, sl_atr=1.5, tp_rr=2.0,
        trailing=400, breakeven=250,
        is_crypto=True, confidence_min=0.62, atr_typical=2000.0,
        sessions=["NEW_YORK", "NY_LONDON_OVL"]),

    "ETHUSDm": _sym("Ethereum / USD (Exness)",     "crypto",
        pip=0.1,    digits=2, contract=1,      pv=0.1,
        min_lot=0.001, max_lot=5.0, step=0.001,
        spread_typ=3.0, spread_max=15.0,
        sl_pips=400, tp_pips=800, sl_atr=1.5, tp_rr=2.0,
        is_crypto=True, confidence_min=0.62, atr_typical=100.0,
        sessions=["NEW_YORK"]),

    "LTCUSDm": _sym("Litecoin / USD (Exness)",     "crypto",
        pip=0.01,   digits=3, contract=1,      pv=0.01,
        min_lot=0.001, max_lot=5.0, step=0.001,
        spread_typ=5.0, spread_max=25.0,
        sl_pips=500, tp_pips=1000, sl_atr=1.5, tp_rr=2.0,
        is_crypto=True, confidence_min=0.65, atr_typical=5.0,
        sessions=["NEW_YORK"]),

    "XRPUSDm": _sym("Ripple / USD (Exness)",       "crypto",
        pip=0.0001, digits=5, contract=10000, pv=1.0,
        min_lot=0.001, max_lot=5.0, step=0.001,
        spread_typ=2.0, spread_max=10.0,
        sl_pips=500, tp_pips=1000, sl_atr=1.5, tp_rr=2.0,
        is_crypto=True, confidence_min=0.65, atr_typical=0.05,
        sessions=["NEW_YORK"]),

    "BCHUSDm": _sym("Bitcoin Cash / USD (Exness)", "crypto",
        pip=0.1,    digits=2, contract=1,      pv=0.1,
        min_lot=0.001, max_lot=5.0, step=0.001,
        spread_typ=4.0, spread_max=20.0,
        sl_pips=500, tp_pips=1000, sl_atr=1.5, tp_rr=2.0,
        is_crypto=True, confidence_min=0.65, atr_typical=10.0,
        sessions=["NEW_YORK"]),

    "ADAUSDm": _sym("Cardano / USD (Exness)",      "crypto",
        pip=0.0001, digits=5, contract=10000, pv=1.0,
        min_lot=0.001, max_lot=5.0, step=0.001,
        spread_typ=3.0, spread_max=15.0,
        sl_pips=500, tp_pips=1000, sl_atr=1.5, tp_rr=2.0,
        is_crypto=True, confidence_min=0.65, atr_typical=0.03,
        sessions=["NEW_YORK"]),

    "DOTUSDm": _sym("Polkadot / USD (Exness)",     "crypto",
        pip=0.001,  digits=3, contract=100,   pv=0.1,
        min_lot=0.001, max_lot=5.0, step=0.001,
        spread_typ=4.0, spread_max=20.0,
        sl_pips=500, tp_pips=1000, sl_atr=1.5, tp_rr=2.0,
        is_crypto=True, confidence_min=0.65, atr_typical=0.5,
        sessions=["NEW_YORK"]),

    "SOLUSDm": _sym("Solana / USD (Exness)",       "crypto",
        pip=0.01,   digits=3, contract=10,    pv=0.1,
        min_lot=0.001, max_lot=5.0, step=0.001,
        spread_typ=3.0, spread_max=15.0,
        sl_pips=500, tp_pips=1000, sl_atr=1.5, tp_rr=2.0,
        is_crypto=True, confidence_min=0.65, atr_typical=5.0,
        sessions=["NEW_YORK"]),
}


# ══════════════════════════════════════════════════════════════════════════════
# §11 ║ DERIV SYMBOLS DATABASE — Specs kamili kwa kila symbol
# ══════════════════════════════════════════════════════════════════════════════

def _dsym(
    display     : str,
    category    : str,
    pip         : float,
    digits      : int,
    contract    : float,
    pv          : float,
    min_lot     : float,
    max_lot     : float,
    step        : float,
    spread_typ  : float,
    spread_max  : float,
    sl_pips     : int,
    tp_pips     : int,
    sl_atr      : float = 1.2,
    tp_rr       : float = 2.0,
    trailing    : int   = 0,
    breakeven   : int   = 0,
    is_jpy      : bool  = False,
    is_crypto   : bool  = False,
    is_synthetic: bool  = False,
    is_commodity: bool  = False,
    is_index    : bool  = False,
    is_energy   : bool  = False,
    confidence_min: float = 0.58,
    atr_typical : float = 0.0,
    ws_symbol   : str   = "",
    swap_long   : float = 0.0,
    swap_short  : float = 0.0,
    sessions    : Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Builder function kwa Deriv symbol entry."""
    pip_d = len(str(pip).rstrip("0").split(".")[-1]) if "." in str(pip) else 0
    return {
        "display_name"          : display,
        "broker"                : "DERIV",
        "category"              : category,
        "pip_size"              : pip,
        "pip_digits"            : pip_d,
        "point_size"            : pip / 10,
        "digits"                : digits,
        "contract_size"         : contract,
        "pip_value_per_lot"     : pv,
        "min_lot"               : min_lot,
        "max_lot"               : max_lot,
        "lot_step"              : step,
        "spread_typical_pips"   : spread_typ,
        "spread_max_pips"       : spread_max,
        "default_sl_pips"       : sl_pips,
        "default_tp_pips"       : tp_pips,
        "sl_atr_multiplier"     : sl_atr,
        "tp_rr_ratio"           : tp_rr,
        "trailing_pips"         : trailing if trailing else sl_pips,
        "breakeven_pips"        : breakeven if breakeven else int(sl_pips * 0.5),
        "is_jpy_pair"           : is_jpy,
        "is_crypto"             : is_crypto,
        "is_synthetic"          : is_synthetic,
        "is_commodity"          : is_commodity,
        "is_index"              : is_index,
        "is_energy"             : is_energy,
        "is_24h"                : is_crypto or is_synthetic,
        "confidence_min"        : confidence_min,
        "atr_typical"           : atr_typical if atr_typical else pip * sl_pips,
        "ws_symbol"             : ws_symbol,
        "swap_long"             : swap_long,
        "swap_short"            : swap_short,
        "optimal_sessions"      : sessions or ["LONDON", "NEW_YORK"],
    }


DERIV_SYMBOLS: Dict[str, Dict[str, Any]] = {

    # ── 🥇 METALS ─────────────────────────────────────────────────────────────
    "XAUUSD": _dsym("Gold / USD (Deriv)",         "metal",
        pip=0.01, digits=2, contract=100, pv=1.0,
        min_lot=0.01, max_lot=50.0, step=0.01,
        spread_typ=2.0, spread_max=10.0,
        sl_pips=150, tp_pips=300, sl_atr=1.2, tp_rr=2.0,
        is_commodity=True, confidence_min=0.60, atr_typical=15.0,
        ws_symbol="frxXAUUSD",
        sessions=["LONDON", "NEW_YORK", "NY_LONDON_OVL"]),

    "XAGUSD": _dsym("Silver / USD (Deriv)",       "metal",
        pip=0.001, digits=3, contract=5000, pv=5.0,
        min_lot=0.01, max_lot=50.0, step=0.01,
        spread_typ=2.5, spread_max=15.0,
        sl_pips=200, tp_pips=400, sl_atr=1.5, tp_rr=2.0,
        is_commodity=True, confidence_min=0.60, atr_typical=20.0,
        ws_symbol="frxXAGUSD",
        sessions=["LONDON", "NEW_YORK"]),

    # ── ⛽ ENERGY ──────────────────────────────────────────────────────────────
    "USOil":  _dsym("US Oil WTI (Deriv)",         "energy",
        pip=0.01, digits=2, contract=1000, pv=1.0,
        min_lot=0.01, max_lot=10.0, step=0.01,
        spread_typ=3.0, spread_max=15.0,
        sl_pips=300, tp_pips=600, sl_atr=1.5, tp_rr=2.0,
        is_energy=True, confidence_min=0.62, atr_typical=1.5,
        ws_symbol="OTC_USOIL",
        sessions=["LONDON", "NEW_YORK"]),

    "UKOil":  _dsym("UK Oil Brent (Deriv)",       "energy",
        pip=0.01, digits=2, contract=1000, pv=1.0,
        min_lot=0.01, max_lot=10.0, step=0.01,
        spread_typ=4.0, spread_max=20.0,
        sl_pips=300, tp_pips=600, sl_atr=1.5, tp_rr=2.0,
        is_energy=True, confidence_min=0.62, atr_typical=1.5,
        ws_symbol="OTC_BRENT",
        sessions=["LONDON"]),

    # ── 💱 FOREX MAJORS ───────────────────────────────────────────────────────
    "EURUSD": _dsym("EUR / USD (Deriv)",          "forex_major",
        pip=0.0001, digits=5, contract=100000, pv=10.0,
        min_lot=0.01, max_lot=10.0, step=0.01,
        spread_typ=1.0, spread_max=5.0,
        sl_pips=80, tp_pips=160, sl_atr=1.2, tp_rr=2.0,
        confidence_min=0.58, atr_typical=0.0080,
        ws_symbol="frxEURUSD",
        sessions=["LONDON", "NEW_YORK", "NY_LONDON_OVL"]),

    "GBPUSD": _dsym("GBP / USD (Deriv)",          "forex_major",
        pip=0.0001, digits=5, contract=100000, pv=10.0,
        min_lot=0.01, max_lot=10.0, step=0.01,
        spread_typ=1.5, spread_max=7.0,
        sl_pips=100, tp_pips=200, sl_atr=1.3, tp_rr=2.0,
        confidence_min=0.58, atr_typical=0.0100,
        ws_symbol="frxGBPUSD",
        sessions=["LONDON", "NEW_YORK", "NY_LONDON_OVL"]),

    "USDJPY": _dsym("USD / JPY (Deriv)",          "forex_major",
        pip=0.01,   digits=3, contract=100000, pv=6.6,
        min_lot=0.01, max_lot=10.0, step=0.01,
        spread_typ=1.0, spread_max=5.0,
        sl_pips=80, tp_pips=160, sl_atr=1.2, tp_rr=2.0,
        is_jpy=True, confidence_min=0.58, atr_typical=0.80,
        ws_symbol="frxUSDJPY",
        sessions=["TOKYO", "LONDON", "NEW_YORK"]),

    "USDCHF": _dsym("USD / CHF (Deriv)",          "forex_major",
        pip=0.0001, digits=5, contract=100000, pv=11.0,
        min_lot=0.01, max_lot=10.0, step=0.01,
        spread_typ=1.2, spread_max=6.0,
        sl_pips=80, tp_pips=160, sl_atr=1.2, tp_rr=2.0,
        confidence_min=0.58, atr_typical=0.0080,
        ws_symbol="frxUSDCHF",
        sessions=["LONDON", "NEW_YORK"]),

    "AUDUSD": _dsym("AUD / USD (Deriv)",          "forex_major",
        pip=0.0001, digits=5, contract=100000, pv=10.0,
        min_lot=0.01, max_lot=10.0, step=0.01,
        spread_typ=1.2, spread_max=6.0,
        sl_pips=80, tp_pips=160, sl_atr=1.2, tp_rr=2.0,
        confidence_min=0.58, atr_typical=0.0075,
        ws_symbol="frxAUDUSD",
        sessions=["TOKYO", "LONDON"]),

    "NZDUSD": _dsym("NZD / USD (Deriv)",          "forex_major",
        pip=0.0001, digits=5, contract=100000, pv=10.0,
        min_lot=0.01, max_lot=10.0, step=0.01,
        spread_typ=1.5, spread_max=7.0,
        sl_pips=80, tp_pips=160, sl_atr=1.2, tp_rr=2.0,
        confidence_min=0.58, atr_typical=0.0070,
        ws_symbol="frxNZDUSD",
        sessions=["TOKYO", "LONDON"]),

    "USDCAD": _dsym("USD / CAD (Deriv)",          "forex_major",
        pip=0.0001, digits=5, contract=100000, pv=7.8,
        min_lot=0.01, max_lot=10.0, step=0.01,
        spread_typ=1.2, spread_max=6.0,
        sl_pips=80, tp_pips=160, sl_atr=1.2, tp_rr=2.0,
        confidence_min=0.58, atr_typical=0.0080,
        ws_symbol="frxUSDCAD",
        sessions=["LONDON", "NEW_YORK"]),

    # ── 💱 FOREX MINORS ───────────────────────────────────────────────────────
    "EURGBP": _dsym("EUR / GBP (Deriv)",          "forex_minor",
        pip=0.0001, digits=5, contract=100000, pv=13.0,
        min_lot=0.01, max_lot=10.0, step=0.01,
        spread_typ=1.2, spread_max=6.0,
        sl_pips=60, tp_pips=120, sl_atr=1.2, tp_rr=2.0,
        confidence_min=0.60, atr_typical=0.0050,
        ws_symbol="frxEURGBP",
        sessions=["LONDON"]),

    "EURJPY": _dsym("EUR / JPY (Deriv)",          "forex_minor",
        pip=0.01,   digits=3, contract=100000, pv=6.6,
        min_lot=0.01, max_lot=10.0, step=0.01,
        spread_typ=1.8, spread_max=8.0,
        sl_pips=100, tp_pips=200, sl_atr=1.3, tp_rr=2.0,
        is_jpy=True, confidence_min=0.60, atr_typical=1.0,
        ws_symbol="frxEURJPY",
        sessions=["TOKYO", "LONDON"]),

    "GBPJPY": _dsym("GBP / JPY (Deriv)",          "forex_minor",
        pip=0.01,   digits=3, contract=100000, pv=6.6,
        min_lot=0.01, max_lot=10.0, step=0.01,
        spread_typ=2.5, spread_max=12.0,
        sl_pips=130, tp_pips=260, sl_atr=1.5, tp_rr=2.0,
        is_jpy=True, confidence_min=0.62, atr_typical=1.3,
        ws_symbol="frxGBPJPY",
        sessions=["TOKYO", "LONDON", "NY_LONDON_OVL"]),

    "AUDJPY": _dsym("AUD / JPY (Deriv)",          "forex_minor",
        pip=0.01,   digits=3, contract=100000, pv=6.6,
        min_lot=0.01, max_lot=10.0, step=0.01,
        spread_typ=2.0, spread_max=10.0,
        sl_pips=100, tp_pips=200, sl_atr=1.3, tp_rr=2.0,
        is_jpy=True, confidence_min=0.60, atr_typical=0.9,
        ws_symbol="frxAUDJPY",
        sessions=["TOKYO", "LONDON"]),

    "EURAUD": _dsym("EUR / AUD (Deriv)",          "forex_minor",
        pip=0.0001, digits=5, contract=100000, pv=7.0,
        min_lot=0.01, max_lot=10.0, step=0.01,
        spread_typ=2.2, spread_max=10.0,
        sl_pips=100, tp_pips=200, sl_atr=1.3, tp_rr=2.0,
        confidence_min=0.60, atr_typical=0.0090,
        ws_symbol="frxEURAUD",
        sessions=["TOKYO", "LONDON"]),

    "GBPAUD": _dsym("GBP / AUD (Deriv)",          "forex_minor",
        pip=0.0001, digits=5, contract=100000, pv=7.0,
        min_lot=0.01, max_lot=10.0, step=0.01,
        spread_typ=2.8, spread_max=13.0,
        sl_pips=120, tp_pips=240, sl_atr=1.5, tp_rr=2.0,
        confidence_min=0.62, atr_typical=0.0120,
        ws_symbol="frxGBPAUD",
        sessions=["LONDON", "TOKYO"]),

    "EURCAD": _dsym("EUR / CAD (Deriv)",          "forex_minor",
        pip=0.0001, digits=5, contract=100000, pv=7.8,
        min_lot=0.01, max_lot=10.0, step=0.01,
        spread_typ=2.0, spread_max=9.0,
        sl_pips=90, tp_pips=180, sl_atr=1.3, tp_rr=2.0,
        confidence_min=0.60, atr_typical=0.0090,
        ws_symbol="frxEURCAD",
        sessions=["LONDON", "NEW_YORK"]),

    # ── 📊 INDICES ────────────────────────────────────────────────────────────
    "USTECH": _dsym("US Tech 100 / Nasdaq (Deriv)", "index",
        pip=1.0,    digits=2, contract=1, pv=1.0,
        min_lot=0.01, max_lot=5.0, step=0.01,
        spread_typ=2.0, spread_max=10.0,
        sl_pips=200, tp_pips=400, sl_atr=1.2, tp_rr=2.0,
        is_index=True, confidence_min=0.62, atr_typical=200.0,
        ws_symbol="OTC_NDX",
        sessions=["NEW_YORK", "NY_LONDON_OVL"]),

    "US30":   _dsym("US Wall Street 30 (Deriv)",  "index",
        pip=1.0,    digits=2, contract=1, pv=1.0,
        min_lot=0.01, max_lot=5.0, step=0.01,
        spread_typ=3.0, spread_max=15.0,
        sl_pips=200, tp_pips=400, sl_atr=1.2, tp_rr=2.0,
        is_index=True, confidence_min=0.62, atr_typical=200.0,
        ws_symbol="OTC_DJI",
        sessions=["NEW_YORK", "NY_LONDON_OVL"]),

    "SPX500": _dsym("S&P 500 (Deriv)",            "index",
        pip=0.1,    digits=2, contract=1, pv=1.0,
        min_lot=0.01, max_lot=5.0, step=0.01,
        spread_typ=0.8, spread_max=4.0,
        sl_pips=150, tp_pips=300, sl_atr=1.2, tp_rr=2.0,
        is_index=True, confidence_min=0.62, atr_typical=50.0,
        ws_symbol="OTC_SPC",
        sessions=["NEW_YORK", "NY_LONDON_OVL"]),

    "UK100":  _dsym("UK 100 / FTSE (Deriv)",      "index",
        pip=1.0,    digits=2, contract=1, pv=1.28,
        min_lot=0.01, max_lot=5.0, step=0.01,
        spread_typ=2.0, spread_max=10.0,
        sl_pips=150, tp_pips=300, sl_atr=1.2, tp_rr=2.0,
        is_index=True, confidence_min=0.62, atr_typical=50.0,
        ws_symbol="OTC_UKX",
        sessions=["LONDON"]),

    "GER40":  _dsym("Germany 40 / DAX (Deriv)",   "index",
        pip=1.0,    digits=2, contract=1, pv=1.1,
        min_lot=0.01, max_lot=5.0, step=0.01,
        spread_typ=2.0, spread_max=10.0,
        sl_pips=180, tp_pips=360, sl_atr=1.2, tp_rr=2.0,
        is_index=True, confidence_min=0.62, atr_typical=80.0,
        ws_symbol="OTC_GDAXI",
        sessions=["LONDON", "NY_LONDON_OVL"]),

    # ── ₿ CRYPTO ──────────────────────────────────────────────────────────────
    "BTCUSD": _dsym("Bitcoin / USD (Deriv)",       "crypto",
        pip=1.0,    digits=2, contract=1, pv=1.0,
        min_lot=0.01, max_lot=2.0, step=0.01,
        spread_typ=15.0, spread_max=80.0,
        sl_pips=500, tp_pips=1000, sl_atr=1.5, tp_rr=2.0,
        is_crypto=True, confidence_min=0.62, atr_typical=2000.0,
        ws_symbol="cryBTCUSD",
        sessions=["NEW_YORK", "NY_LONDON_OVL"]),

    "ETHUSD": _dsym("Ethereum / USD (Deriv)",      "crypto",
        pip=0.1,    digits=2, contract=1, pv=0.1,
        min_lot=0.01, max_lot=2.0, step=0.01,
        spread_typ=5.0, spread_max=25.0,
        sl_pips=400, tp_pips=800, sl_atr=1.5, tp_rr=2.0,
        is_crypto=True, confidence_min=0.62, atr_typical=100.0,
        ws_symbol="cryETHUSD",
        sessions=["NEW_YORK"]),

    "LTCUSD": _dsym("Litecoin / USD (Deriv)",      "crypto",
        pip=0.01,   digits=3, contract=1, pv=0.01,
        min_lot=0.01, max_lot=2.0, step=0.01,
        spread_typ=5.0, spread_max=30.0,
        sl_pips=500, tp_pips=1000, sl_atr=1.5, tp_rr=2.0,
        is_crypto=True, confidence_min=0.65, atr_typical=5.0,
        ws_symbol="cryLTCUSD",
        sessions=["NEW_YORK"]),

    "XRPUSD": _dsym("Ripple / USD (Deriv)",        "crypto",
        pip=0.0001, digits=5, contract=10000, pv=1.0,
        min_lot=0.01, max_lot=2.0, step=0.01,
        spread_typ=2.0, spread_max=10.0,
        sl_pips=500, tp_pips=1000, sl_atr=1.5, tp_rr=2.0,
        is_crypto=True, confidence_min=0.65, atr_typical=0.05,
        ws_symbol="cryXRPUSD",
        sessions=["NEW_YORK"]),

    # ── 🎲 SYNTHETIC — VOLATILITY INDICES ─────────────────────────────────────
    "Volatility 10 Index": _dsym("Volatility 10 Index (Deriv)", "synthetic",
        pip=0.001,  digits=4, contract=1, pv=0.01,
        min_lot=0.001, max_lot=1000.0, step=0.001,
        spread_typ=0.3, spread_max=1.5,
        sl_pips=200, tp_pips=400, sl_atr=1.0, tp_rr=2.0,
        is_synthetic=True, confidence_min=0.58, atr_typical=0.3,
        ws_symbol="R_10"),

    "Volatility 25 Index": _dsym("Volatility 25 Index (Deriv)", "synthetic",
        pip=0.001,  digits=4, contract=1, pv=0.01,
        min_lot=0.001, max_lot=500.0, step=0.001,
        spread_typ=0.5, spread_max=2.5,
        sl_pips=250, tp_pips=500, sl_atr=1.0, tp_rr=2.0,
        is_synthetic=True, confidence_min=0.58, atr_typical=0.5,
        ws_symbol="R_25"),

    "Volatility 50 Index": _dsym("Volatility 50 Index (Deriv)", "synthetic",
        pip=0.001,  digits=4, contract=1, pv=0.01,
        min_lot=0.001, max_lot=500.0, step=0.001,
        spread_typ=0.8, spread_max=4.0,
        sl_pips=300, tp_pips=600, sl_atr=1.0, tp_rr=2.0,
        is_synthetic=True, confidence_min=0.60, atr_typical=0.8,
        ws_symbol="R_50"),

    "Volatility 75 Index": _dsym("Volatility 75 Index (Deriv)", "synthetic",
        pip=0.01,   digits=3, contract=1, pv=0.1,
        min_lot=0.001, max_lot=200.0, step=0.001,
        spread_typ=1.5, spread_max=8.0,
        sl_pips=400, tp_pips=800, sl_atr=1.2, tp_rr=2.0,
        trailing=300, breakeven=200,
        is_synthetic=True, confidence_min=0.62, atr_typical=5.0,
        ws_symbol="R_75"),

    "Volatility 100 Index": _dsym("Volatility 100 Index (Deriv)", "synthetic",
        pip=0.01,   digits=3, contract=1, pv=0.1,
        min_lot=0.001, max_lot=100.0, step=0.001,
        spread_typ=2.0, spread_max=10.0,
        sl_pips=500, tp_pips=1000, sl_atr=1.3, tp_rr=2.0,
        is_synthetic=True, confidence_min=0.63, atr_typical=10.0,
        ws_symbol="R_100"),

    "Volatility 150 Index": _dsym("Volatility 150 Index (Deriv)", "synthetic",
        pip=0.01,   digits=3, contract=1, pv=0.1,
        min_lot=0.001, max_lot=50.0, step=0.001,
        spread_typ=2.5, spread_max=15.0,
        sl_pips=600, tp_pips=1200, sl_atr=1.5, tp_rr=2.0,
        is_synthetic=True, confidence_min=0.65, atr_typical=20.0,
        ws_symbol="R_150"),

    "Volatility 250 Index": _dsym("Volatility 250 Index (Deriv)", "synthetic",
        pip=0.01,   digits=3, contract=1, pv=0.1,
        min_lot=0.001, max_lot=30.0, step=0.001,
        spread_typ=3.0, spread_max=20.0,
        sl_pips=700, tp_pips=1400, sl_atr=1.5, tp_rr=2.0,
        is_synthetic=True, confidence_min=0.68, atr_typical=30.0,
        ws_symbol="R_250"),

    # ── 🎲 SYNTHETIC — VOLATILITY 1s (TICK-BASED) ──────────────────────────────
    "Volatility 10 (1s) Index": _dsym("Volatility 10 (1s) Index", "synthetic",
        pip=0.001,  digits=4, contract=1, pv=0.01,
        min_lot=0.001, max_lot=1000.0, step=0.001,
        spread_typ=0.2, spread_max=1.0,
        sl_pips=200, tp_pips=400, sl_atr=1.0, tp_rr=2.0,
        is_synthetic=True, confidence_min=0.58, atr_typical=0.3,
        ws_symbol="1HZ10V"),

    "Volatility 25 (1s) Index": _dsym("Volatility 25 (1s) Index", "synthetic",
        pip=0.001,  digits=4, contract=1, pv=0.01,
        min_lot=0.001, max_lot=500.0, step=0.001,
        spread_typ=0.5, spread_max=2.5,
        sl_pips=300, tp_pips=600, sl_atr=1.0, tp_rr=2.0,
        is_synthetic=True, confidence_min=0.58, atr_typical=0.5,
        ws_symbol="1HZ25V"),

    "Volatility 50 (1s) Index": _dsym("Volatility 50 (1s) Index", "synthetic",
        pip=0.001,  digits=4, contract=1, pv=0.01,
        min_lot=0.001, max_lot=500.0, step=0.001,
        spread_typ=0.8, spread_max=4.0,
        sl_pips=400, tp_pips=800, sl_atr=1.2, tp_rr=2.0,
        is_synthetic=True, confidence_min=0.60, atr_typical=0.8,
        ws_symbol="1HZ50V"),

    "Volatility 75 (1s) Index": _dsym("Volatility 75 (1s) Index", "synthetic",
        pip=0.01,   digits=3, contract=1, pv=0.1,
        min_lot=0.001, max_lot=200.0, step=0.001,
        spread_typ=1.5, spread_max=8.0,
        sl_pips=500, tp_pips=1000, sl_atr=1.5, tp_rr=2.0,
        is_synthetic=True, confidence_min=0.63, atr_typical=5.0,
        ws_symbol="1HZ75V"),

    "Volatility 100 (1s) Index": _dsym("Volatility 100 (1s) Index", "synthetic",
        pip=0.01,   digits=3, contract=1, pv=0.1,
        min_lot=0.001, max_lot=100.0, step=0.001,
        spread_typ=2.0, spread_max=10.0,
        sl_pips=600, tp_pips=1200, sl_atr=1.5, tp_rr=2.0,
        is_synthetic=True, confidence_min=0.65, atr_typical=10.0,
        ws_symbol="1HZ100V"),

    # ── 🎲 SYNTHETIC — CRASH INDICES ──────────────────────────────────────────
    "Crash 300 Index": _dsym("Crash 300 Index (Deriv)",  "synthetic",
        pip=1.0, digits=2, contract=1, pv=0.1,
        min_lot=0.001, max_lot=20.0, step=0.001,
        spread_typ=0.5, spread_max=3.0,
        sl_pips=400, tp_pips=800, sl_atr=1.5, tp_rr=2.0,
        is_synthetic=True, confidence_min=0.68, atr_typical=50.0,
        ws_symbol="CRASH300N"),

    "Crash 500 Index": _dsym("Crash 500 Index (Deriv)",  "synthetic",
        pip=1.0, digits=2, contract=1, pv=0.1,
        min_lot=0.001, max_lot=20.0, step=0.001,
        spread_typ=0.5, spread_max=3.0,
        sl_pips=500, tp_pips=1000, sl_atr=1.5, tp_rr=2.0,
        is_synthetic=True, confidence_min=0.68, atr_typical=80.0,
        ws_symbol="CRASH500"),

    "Crash 1000 Index": _dsym("Crash 1000 Index (Deriv)", "synthetic",
        pip=1.0, digits=2, contract=1, pv=0.1,
        min_lot=0.001, max_lot=20.0, step=0.001,
        spread_typ=0.5, spread_max=3.0,
        sl_pips=600, tp_pips=1200, sl_atr=1.5, tp_rr=2.0,
        is_synthetic=True, confidence_min=0.68, atr_typical=100.0,
        ws_symbol="CRASH1000"),

    # ── 🎲 SYNTHETIC — BOOM INDICES ───────────────────────────────────────────
    "Boom 300 Index": _dsym("Boom 300 Index (Deriv)",   "synthetic",
        pip=1.0, digits=2, contract=1, pv=0.1,
        min_lot=0.001, max_lot=20.0, step=0.001,
        spread_typ=0.5, spread_max=3.0,
        sl_pips=400, tp_pips=800, sl_atr=1.5, tp_rr=2.0,
        is_synthetic=True, confidence_min=0.68, atr_typical=50.0,
        ws_symbol="BOOM300N"),

    "Boom 500 Index": _dsym("Boom 500 Index (Deriv)",   "synthetic",
        pip=1.0, digits=2, contract=1, pv=0.1,
        min_lot=0.001, max_lot=20.0, step=0.001,
        spread_typ=0.5, spread_max=3.0,
        sl_pips=500, tp_pips=1000, sl_atr=1.5, tp_rr=2.0,
        is_synthetic=True, confidence_min=0.68, atr_typical=80.0,
        ws_symbol="BOOM500"),

    "Boom 1000 Index": _dsym("Boom 1000 Index (Deriv)",  "synthetic",
        pip=1.0, digits=2, contract=1, pv=0.1,
        min_lot=0.001, max_lot=20.0, step=0.001,
        spread_typ=0.5, spread_max=3.0,
        sl_pips=600, tp_pips=1200, sl_atr=1.5, tp_rr=2.0,
        is_synthetic=True, confidence_min=0.68, atr_typical=100.0,
        ws_symbol="BOOM1000"),

    # ── 🎲 SYNTHETIC — RANGE BREAK ────────────────────────────────────────────
    "Range Break 100 Index": _dsym("Range Break 100 (Deriv)", "synthetic",
        pip=1.0, digits=2, contract=1, pv=0.1,
        min_lot=0.001, max_lot=50.0, step=0.001,
        spread_typ=1.0, spread_max=5.0,
        sl_pips=400, tp_pips=800, sl_atr=1.5, tp_rr=2.0,
        is_synthetic=True, confidence_min=0.65, atr_typical=30.0,
        ws_symbol="RBREAKEVEN100N"),

    "Range Break 200 Index": _dsym("Range Break 200 (Deriv)", "synthetic",
        pip=1.0, digits=2, contract=1, pv=0.1,
        min_lot=0.001, max_lot=50.0, step=0.001,
        spread_typ=1.5, spread_max=8.0,
        sl_pips=500, tp_pips=1000, sl_atr=1.5, tp_rr=2.0,
        is_synthetic=True, confidence_min=0.65, atr_typical=50.0,
        ws_symbol="RBREAKEVEN200N"),

    # ── 🎲 SYNTHETIC — STEP INDEX ─────────────────────────────────────────────
    "Step Index": _dsym("Step Index (Deriv)",         "synthetic",
        pip=0.1, digits=2, contract=1, pv=0.1,
        min_lot=0.001, max_lot=200.0, step=0.001,
        spread_typ=0.1, spread_max=0.5,
        sl_pips=100, tp_pips=200, sl_atr=1.0, tp_rr=2.0,
        is_synthetic=True, confidence_min=0.58, atr_typical=0.5,
        ws_symbol="STPIDX"),

    # ── 🎲 SYNTHETIC — JUMP INDICES ───────────────────────────────────────────
    "Jump 10 Index": _dsym("Jump 10 Index (Deriv)",   "synthetic",
        pip=1.0, digits=2, contract=1, pv=0.1,
        min_lot=0.001, max_lot=100.0, step=0.001,
        spread_typ=0.5, spread_max=3.0,
        sl_pips=300, tp_pips=600, sl_atr=1.5, tp_rr=2.0,
        is_synthetic=True, confidence_min=0.62, atr_typical=20.0,
        ws_symbol="JD10"),

    "Jump 25 Index": _dsym("Jump 25 Index (Deriv)",   "synthetic",
        pip=1.0, digits=2, contract=1, pv=0.1,
        min_lot=0.001, max_lot=100.0, step=0.001,
        spread_typ=0.5, spread_max=3.0,
        sl_pips=400, tp_pips=800, sl_atr=1.5, tp_rr=2.0,
        is_synthetic=True, confidence_min=0.63, atr_typical=30.0,
        ws_symbol="JD25"),

    "Jump 50 Index": _dsym("Jump 50 Index (Deriv)",   "synthetic",
        pip=1.0, digits=2, contract=1, pv=0.1,
        min_lot=0.001, max_lot=100.0, step=0.001,
        spread_typ=0.5, spread_max=3.0,
        sl_pips=500, tp_pips=1000, sl_atr=1.5, tp_rr=2.0,
        is_synthetic=True, confidence_min=0.65, atr_typical=40.0,
        ws_symbol="JD50"),

    "Jump 75 Index": _dsym("Jump 75 Index (Deriv)",   "synthetic",
        pip=1.0, digits=2, contract=1, pv=0.1,
        min_lot=0.001, max_lot=50.0, step=0.001,
        spread_typ=0.8, spread_max=4.0,
        sl_pips=600, tp_pips=1200, sl_atr=1.5, tp_rr=2.0,
        is_synthetic=True, confidence_min=0.65, atr_typical=60.0,
        ws_symbol="JD75"),

    "Jump 100 Index": _dsym("Jump 100 Index (Deriv)",  "synthetic",
        pip=1.0, digits=2, contract=1, pv=0.1,
        min_lot=0.001, max_lot=50.0, step=0.001,
        spread_typ=1.0, spread_max=5.0,
        sl_pips=700, tp_pips=1400, sl_atr=2.0, tp_rr=2.0,
        is_synthetic=True, confidence_min=0.68, atr_typical=80.0,
        ws_symbol="JD100"),

    # ── 🎲 SYNTHETIC — DEX INDICES ────────────────────────────────────────────
    "DEX 600 UP Index": _dsym("DEX 600 UP (Deriv)",   "synthetic",
        pip=0.01, digits=3, contract=1, pv=0.1,
        min_lot=0.001, max_lot=100.0, step=0.001,
        spread_typ=0.5, spread_max=3.0,
        sl_pips=300, tp_pips=600, sl_atr=1.5, tp_rr=2.0,
        is_synthetic=True, confidence_min=0.65, atr_typical=5.0,
        ws_symbol="DEX600UP"),

    "DEX 600 DOWN Index": _dsym("DEX 600 DOWN (Deriv)", "synthetic",
        pip=0.01, digits=3, contract=1, pv=0.1,
        min_lot=0.001, max_lot=100.0, step=0.001,
        spread_typ=0.5, spread_max=3.0,
        sl_pips=300, tp_pips=600, sl_atr=1.5, tp_rr=2.0,
        is_synthetic=True, confidence_min=0.65, atr_typical=5.0,
        ws_symbol="DEX600DN"),

    "DEX 900 UP Index": _dsym("DEX 900 UP (Deriv)",   "synthetic",
        pip=0.01, digits=3, contract=1, pv=0.1,
        min_lot=0.001, max_lot=50.0, step=0.001,
        spread_typ=0.5, spread_max=3.0,
        sl_pips=400, tp_pips=800, sl_atr=1.5, tp_rr=2.0,
        is_synthetic=True, confidence_min=0.65, atr_typical=8.0,
        ws_symbol="DEX900UP"),

    "DEX 900 DOWN Index": _dsym("DEX 900 DOWN (Deriv)", "synthetic",
        pip=0.01, digits=3, contract=1, pv=0.1,
        min_lot=0.001, max_lot=50.0, step=0.001,
        spread_typ=0.5, spread_max=3.0,
        sl_pips=400, tp_pips=800, sl_atr=1.5, tp_rr=2.0,
        is_synthetic=True, confidence_min=0.65, atr_typical=8.0,
        ws_symbol="DEX900DN"),
}


# ══════════════════════════════════════════════════════════════════════════════
# §12 ║ ALL_SYMBOLS — Muunganisho + Symbol Lookup Functions
# ══════════════════════════════════════════════════════════════════════════════

# Muunganisho mkuu wa symbols zote
ALL_SYMBOLS: Dict[str, Dict[str, Any]] = {
    **EXNESS_SYMBOLS,
    **DERIV_SYMBOLS,
}

# Orodha za haraka
EXNESS_SYMBOL_LIST  : List[str] = list(EXNESS_SYMBOLS.keys())
DERIV_SYMBOL_LIST   : List[str] = list(DERIV_SYMBOLS.keys())
ALL_SYMBOL_NAMES    : List[str] = list(ALL_SYMBOLS.keys())

# Orodha zilizogawanywa kwa category
SYNTHETIC_SYMBOLS   : List[str] = [s for s,d in ALL_SYMBOLS.items() if d.get("is_synthetic")]
CRYPTO_SYMBOLS      : List[str] = [s for s,d in ALL_SYMBOLS.items() if d.get("is_crypto")]
METAL_SYMBOLS       : List[str] = [s for s,d in ALL_SYMBOLS.items()
                                    if d.get("is_commodity") and not d.get("is_energy")]
INDEX_SYMBOLS       : List[str] = [s for s,d in ALL_SYMBOLS.items() if d.get("is_index")]
ENERGY_SYMBOLS      : List[str] = [s for s,d in ALL_SYMBOLS.items() if d.get("is_energy")]
FOREX_SYMBOLS       : List[str] = [s for s,d in ALL_SYMBOLS.items()
                                    if d.get("category","").startswith("forex")]
FOREX_MAJOR_SYMBOLS : List[str] = [s for s,d in ALL_SYMBOLS.items()
                                    if d.get("category") == "forex_major"]
FOREX_MINOR_SYMBOLS : List[str] = [s for s,d in ALL_SYMBOLS.items()
                                    if d.get("category") == "forex_minor"]
FOREX_EXOTIC_SYMBOLS: List[str] = [s for s,d in ALL_SYMBOLS.items()
                                    if d.get("category") == "forex_exotic"]
JPY_SYMBOLS         : List[str] = [s for s,d in ALL_SYMBOLS.items() if d.get("is_jpy_pair")]
ALWAYS_OPEN_SYMBOLS : List[str] = [s for s,d in ALL_SYMBOLS.items() if d.get("is_24h")]

# Ramani: symbol → broker
SYMBOL_TO_BROKER: Dict[str, str] = {
    **{s: "EXNESS" for s in EXNESS_SYMBOL_LIST},
    **{s: "DERIV"  for s in DERIV_SYMBOL_LIST},
}

# ── Symbol Lookup Functions ───────────────────────────────────────────────────

def get_symbol_info(symbol: str) -> Optional[Dict[str, Any]]:
    """Pata taarifa zote za symbol moja."""
    return ALL_SYMBOLS.get(symbol)

def get_broker_for_symbol(symbol: str) -> str:
    """Pata broker ya symbol ('EXNESS' | 'DERIV' | '')."""
    return SYMBOL_TO_BROKER.get(symbol, "")

def get_pip_size(symbol: str) -> float:
    """Pata pip size ya symbol."""
    d = ALL_SYMBOLS.get(symbol, {})
    return float(d.get("pip_size", 0.0001))

def get_pip_value(symbol: str, lot: float = 1.0) -> float:
    """Pata pip value kwa lot maalum (USD)."""
    d  = ALL_SYMBOLS.get(symbol, {})
    pv = float(d.get("pip_value_per_lot", 10.0))
    return pv * lot

def get_lot_bounds(symbol: str) -> Tuple[float, float, float]:
    """Rudisha (min_lot, max_lot, lot_step) ya symbol."""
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
    """Angalia kama symbol ni synthetic (Deriv tu)."""
    return bool(ALL_SYMBOLS.get(symbol, {}).get("is_synthetic", False))

def is_crypto_symbol(symbol: str) -> bool:
    """Angalia kama symbol ni crypto."""
    return bool(ALL_SYMBOLS.get(symbol, {}).get("is_crypto", False))

def is_jpy_pair(symbol: str) -> bool:
    """Angalia kama symbol ina JPY."""
    return bool(ALL_SYMBOLS.get(symbol, {}).get("is_jpy_pair", False))

def is_weekend_tradable(symbol: str) -> bool:
    """Angalia kama symbol inaweza kubiashariwa wikendi."""
    d = ALL_SYMBOLS.get(symbol, {})
    return bool(d.get("is_synthetic") or d.get("is_crypto"))

def get_ws_symbol(symbol: str) -> str:
    """Pata Deriv WebSocket symbol name (kwa synthetic)."""
    return str(ALL_SYMBOLS.get(symbol, {}).get("ws_symbol", ""))

def get_confidence_min(symbol: str) -> float:
    """Pata confidence threshold ya chini kwa symbol."""
    return float(ALL_SYMBOLS.get(symbol, {}).get("confidence_min", 0.58))

def get_digits(symbol: str) -> int:
    """Pata decimal digits za symbol."""
    return int(ALL_SYMBOLS.get(symbol, {}).get("digits", 5))

def get_spread_typical(symbol: str) -> float:
    """Pata typical spread ya symbol kwa pips."""
    return float(ALL_SYMBOLS.get(symbol, {}).get("spread_typical_pips", 1.0))

def get_atr_typical(symbol: str) -> float:
    """Pata ATR ya kawaida ya symbol."""
    return float(ALL_SYMBOLS.get(symbol, {}).get("atr_typical", 0.0))

def get_active_symbols() -> List[str]:
    """Pata symbols zinazofanya kazi kulingana na account selector."""
    active: List[str] = []
    if ACCOUNT in (0, 2): active.extend(EXNESS_SYMBOL_LIST)
    if ACCOUNT in (1, 2): active.extend(DERIV_SYMBOL_LIST)
    if MT4_ENABLED and ACCOUNT_3["ENABLED"]:
        mt4_syms = ACCOUNT_3.get("SYMBOLS", [])
        for s in mt4_syms:
            if s not in active:
                active.append(s)
    return active

def get_symbols_by_broker(broker: str) -> List[str]:
    """Pata symbols za broker fulani."""
    broker_up = broker.upper()
    return [s for s,v in ALL_SYMBOLS.items() if v.get("broker","").upper() == broker_up]

def get_symbols_by_category(category: str) -> List[str]:
    """Pata symbols za category fulani."""
    return [s for s,v in ALL_SYMBOLS.items() if v.get("category","") == category]

def get_symbol_summary(symbol: str) -> str:
    """Pata muhtasari mfupi wa symbol kwa matumizi ya debug."""
    d = ALL_SYMBOLS.get(symbol, {})
    if not d:
        return f"Symbol '{symbol}' haipatikani kwenye ALL_SYMBOLS"
    return (
        f"{symbol}: broker={d.get('broker')} cat={d.get('category')} "
        f"pip={d.get('pip_size')} min_lot={d.get('min_lot')} "
        f"max_lot={d.get('max_lot')} conf_min={d.get('confidence_min')}"
    )

# ══════════════════════════════════════════════════════════════════════════════
# §13 ║ MAGIC NUMBER SYSTEM — Systematic kwa broker × symbol × mode
# ══════════════════════════════════════════════════════════════════════════════

MAGIC_NUMBER_CONFIG: Dict[str, Any] = {
    # Ranges kwa kila broker (hakuna mgongano)
    "EXNESS_BASE"               : 130001,    # 130001 → 130999
    "DERIV_BASE"                : 141001,    # 141001 → 142999
    "MT4_BASE"                  : 150001,    # 150001 → 150999

    # Mode offsets (0-9 kwa kila symbol)
    "MODE_OFFSET"               : {
        "SCALPING"  : 0,
        "INTRADAY"  : 1,
        "SWING"     : 2,
        "LONG"      : 3,
        "HEDGE"     : 4,
        "REVERSAL"  : 5,
        "BREAKOUT"  : 6,
        "RETEST"    : 7,
    },

    # NanoBot range ya jumla (isiingiliane na mikono)
    "NANOBOT_MIN"               : 130001,
    "NANOBOT_MAX"               : 159999,

    # Legacy magic (kwa backward compatibility na config za zamani)
    "LEGACY_MAGIC"              : 987654,
}

def get_magic(symbol: str, mode: str = "INTRADAY") -> int:
    """
    Pata magic number ya kipekee kwa symbol na mode.

    Fomula: base + (symbol_index × 10) + mode_offset
    """
    mode_off = MAGIC_NUMBER_CONFIG["MODE_OFFSET"].get(mode.upper(), 1)
    broker   = get_broker_for_symbol(symbol)
    if broker == "EXNESS":
        names = EXNESS_SYMBOL_LIST
        base  = MAGIC_NUMBER_CONFIG["EXNESS_BASE"]
    elif broker == "DERIV":
        names = DERIV_SYMBOL_LIST
        base  = MAGIC_NUMBER_CONFIG["DERIV_BASE"]
    else:
        names = ALL_SYMBOL_NAMES
        base  = MAGIC_NUMBER_CONFIG["MT4_BASE"]
    idx = names.index(symbol) if symbol in names else 0
    return base + idx * 10 + mode_off

# ══════════════════════════════════════════════════════════════════════════════
# §14 ║ RISK MANAGEMENT — 15-Layer Institutional Protection
# ══════════════════════════════════════════════════════════════════════════════

RISK_CONFIG: Dict[str, Any] = {

    # ── LAYER 1: Risk kwa Trade Moja ──────────────────────────────────────────
    "RISK_PCT_PER_TRADE"            : 0.01,    # 1% ya balance kwa kila trade
    "RISK_PCT_AGGRESSIVE"           : 0.02,    # 2% kwa signals za nguvu sana (≥85%)
    "RISK_PCT_CONSERVATIVE"         : 0.005,   # 0.5% kwa hali za tahadhari
    "RISK_PCT_SCALPING"             : 0.008,   # 0.8% kwa scalping
    "RISK_PCT_SWING"                : 0.015,   # 1.5% kwa swing trades

    # ── LAYER 2: Daily Loss Limit ────────────────────────────────────────────
    "MAX_DAILY_LOSS_PCT"            : 0.05,    # 5% → simama biashara leo kabisa
    "MAX_DAILY_LOSS_WARNING"        : 0.03,    # 3% → onyo (punguza lot 50%)
    "DAILY_LOSS_LOT_REDUCTION"      : 0.50,    # Punguza lot 50% baada ya onyo
    "RESUME_NEXT_DAY"               : True,    # Anza tena siku inayofuata

    # ── LAYER 3: Weekly Drawdown ─────────────────────────────────────────────
    "MAX_WEEKLY_LOSS_PCT"           : 0.10,    # 10% ya wiki → simama
    "MAX_WEEKLY_WARNING_PCT"        : 0.07,    # 7% → onyo wa wiki

    # ── LAYER 4: Total Drawdown ───────────────────────────────────────────────
    "MAX_TOTAL_DRAWDOWN_PCT"        : 0.20,    # 20% → simama kabisa (emergency)
    "MAX_TOTAL_WARNING_PCT"         : 0.15,    # 15% → onyo kali

    # ── LAYER 5: Position Limits ─────────────────────────────────────────────
    "MAX_TOTAL_POSITIONS"           : 21,      # Positions zote wazi
    "MAX_POSITIONS_PER_SYMBOL"      : 3,       # Kwa symbol moja
    "MAX_POSITIONS_PER_DIRECTION"   : 5,       # BUY au SELL zote
    "MAX_POSITIONS_SAME_CATEGORY"   : 5,       # Kwa aina moja (forex, crypto, n.k.)
    "MAX_TOTAL_LOT"                 : 10.0,    # Lots zote wazi wakati mmoja

    # ── LAYER 6: Lot Size Limits ─────────────────────────────────────────────
    "MAX_LOT_PER_ORDER"             : 5.0,     # Max kwa order moja
    "MIN_LOT_PER_ORDER"             : 0.001,   # Min kwa order moja
    "MAX_SINGLE_TRADE_RISK_USD"     : 500.0,   # Max $500 risk kwa trade moja
    "MAX_LOT_SCALING_FACTOR"        : 2.0,     # Scaling max × 2 kutoka base

    # ── LAYER 7: Consecutive Loss Guard ──────────────────────────────────────
    "MAX_CONSECUTIVE_LOSSES"        : 4,       # Simama baada ya hasara 4 mfululizo
    "COOLDOWN_AFTER_MAX_LOSS_MIN"   : 120,     # Dakika 120 za kupumzika
    "LOT_REDUCTION_AFTER_LOSS"      : 0.50,    # Punguza lot 50% baada ya hasara

    # ── LAYER 8: Correlation Guard ────────────────────────────────────────────
    "MAX_CORRELATION_EXPOSURE"      : 0.70,    # Max jumla ya correlated exposure
    "CORRELATION_THRESHOLD"         : 0.80,    # Zuia symbol mpya kama >0.80 corr

    # ── LAYER 9: Spread Filter ────────────────────────────────────────────────
    "MAX_SPREAD_MULT_TYPICAL"       : 3.0,     # Zuia kama spread > 3× typical
    "SPREAD_SPIKE_MULT"             : 5.0,     # Spike: spread > 5× typical

    # ── LAYER 10: News Filter ─────────────────────────────────────────────────
    "BLOCK_BEFORE_HIGH_NEWS_MIN"    : 30,      # Dakika 30 kabla ya high-impact news
    "BLOCK_AFTER_HIGH_NEWS_MIN"     : 15,      # Dakika 15 baada ya high-impact news
    "BLOCK_MEDIUM_NEWS_MIN"         : 10,      # Kwa medium-impact news

    # ── LAYER 11: Session Filter ──────────────────────────────────────────────
    "BLOCK_OFF_PEAK_TRADING"        : True,    # Zuia trading nje ya sessions
    "BLOCK_WEEKEND_TRADING"         : True,    # Zuia wikendi (isipokuwa synthetic)
    "SYNTHETIC_ALLOW_WEEKEND"       : True,    # Synthetic zinaendelea wikendi

    # ── LAYER 12: Margin Protection ───────────────────────────────────────────
    "MIN_FREE_MARGIN_PCT"           : 0.30,    # Angalau 30% margin libre
    "MARGIN_LEVEL_WARNING"          : 200.0,   # Onyo kama margin level < 200%
    "MARGIN_LEVEL_STOP"             : 100.0,   # Simama kama < 100%

    # ── LAYER 13: Time-in-Trade Limits ────────────────────────────────────────
    "MAX_HOLD_HOURS_SCALPING"       : 4.0,     # Scalping: max masaa 4
    "MAX_HOLD_HOURS_INTRADAY"       : 24.0,    # Intraday: max siku 1
    "MAX_HOLD_HOURS_SWING"          : 168.0,   # Swing: max wiki 1
    "MAX_HOLD_HOURS_LONG"           : 720.0,   # Long: max mwezi 1

    # ── LAYER 14: Slippage Filter ─────────────────────────────────────────────
    "MAX_SLIPPAGE_PIPS"             : 5.0,     # Reject kama slippage > 5 pips
    "MAX_SLIPPAGE_POINTS"           : 30,      # MT4/MT5 points
    "RETRY_ON_REQUOTE"              : True,    # Jaribu tena kama requote

    # ── LAYER 15: Emergency Stop ──────────────────────────────────────────────
    "EMERGENCY_STOP_ENABLED"        : True,
    "EMERGENCY_STOP_ON_CRITICAL_ERROR": True,  # Simama kwa makosa makubwa
    "EMERGENCY_CLOSE_ALL_ON_STOP"   : True,    # Funga positions zote ukisimama
    "EMERGENCY_TELEGRAM_ALERT"      : True,    # Tuma Telegram ukisimama
}

# ══════════════════════════════════════════════════════════════════════════════
# §15 ║ LOT SIZING ENGINE v5 — Adaptive + Kelly + ATR + Confluence
# ══════════════════════════════════════════════════════════════════════════════

LOT_SIZING_CONFIG: Dict[str, Any] = {

    # ── Method (moja kwa moja) ─────────────────────────────────────────────────
    "METHOD"                    : "ADAPTIVE",  # FIXED|RISK_PCT|KELLY|ATR|ADAPTIVE

    # ── Fixed Lot (kama METHOD=FIXED) ─────────────────────────────────────────
    "FIXED_LOT"                 : 0.01,

    # ── Risk % (kama METHOD=RISK_PCT) ─────────────────────────────────────────
    "RISK_PCT"                  : 0.01,        # 1% kwa default
    "RISK_PCT_MAX"              : 0.03,        # Max 3% hata kwa signals kali

    # ── Kelly Criterion ───────────────────────────────────────────────────────
    "KELLY_FRACTION"            : 0.25,        # 25% Kelly (conservative — salama)
    "KELLY_LOOKBACK_TRADES"     : 50,          # Angalia trades 50 za mwisho
    "KELLY_MIN_TRADES"          : 20,          # Huhitaji trades 20 kabla ya Kelly

    # ── ATR-Based Sizing ─────────────────────────────────────────────────────
    "ATR_RISK_MULT"             : 1.5,         # Risk = ATR × 1.5
    "ATR_PERIOD"                : 14,

    # ── Adaptive Confluence Scaling ───────────────────────────────────────────
    "ADAPTIVE_BASE_RISK"        : 0.01,
    "ADAPTIVE_SCALE_TABLE"      : {
        # (score_min, score_max) → lot_multiplier
        (0,  50): 0.50,    # Weak signal → punguza lot
        (50, 60): 0.75,
        (60, 70): 1.00,    # Normal → lot ya kawaida
        (70, 80): 1.25,
        (80, 90): 1.50,
        (90,101): 1.75,    # Very strong → ongeza lot
    },

    # ── Confidence Scaling ────────────────────────────────────────────────────
    "CONFIDENCE_LOT_SCALE"      : True,
    "CONFIDENCE_TABLE"          : {
        # (conf_min, conf_max) → lot_multiplier
        (0.55, 0.60): 0.75,
        (0.60, 0.70): 1.00,
        (0.70, 0.80): 1.25,
        (0.80, 0.90): 1.50,
        (0.90, 1.01): 1.75,
    },

    # ── Session Scaling ───────────────────────────────────────────────────────
    "SESSION_LOT_SCALE"         : True,
    "SESSION_TABLE"             : {
        "NY_LONDON_OVL" : 1.20,   # Overlap = wakati bora
        "LONDON"        : 1.10,
        "NEW_YORK"      : 1.05,
        "TOKYO"         : 0.90,
        "ASIA"          : 0.80,
        "SYDNEY"        : 0.80,
        "OFF_PEAK"      : 0.50,
        "WEEKEND"       : 0.00,   # Hakuna forex wikendi
    },

    # ── Kill Zone Bonus ───────────────────────────────────────────────────────
    "KILL_ZONE_LOT_BONUS"       : 0.10,        # +10% wakati wa kill zone

    # ── Drawdown Scaling ─────────────────────────────────────────────────────
    "DD_SCALE_ENABLED"          : True,
    "DD_TABLE"                  : {
        # drawdown_pct → lot_multiplier
        0.00 : 1.00,
        0.05 : 0.80,   # 5% DD → punguza 20%
        0.10 : 0.60,   # 10% DD → punguza 40%
        0.15 : 0.40,   # 15% DD → punguza 60%
        0.20 : 0.00,   # 20% DD → simama kabisa!
    },

    # ── Precision ────────────────────────────────────────────────────────────
    "LOT_ROUNDING"              : 3,           # Decimal places

    # ── Min/Max Overrides ────────────────────────────────────────────────────
    "GLOBAL_MIN_LOT"            : 0.001,
    "GLOBAL_MAX_LOT"            : 5.0,
}

# ══════════════════════════════════════════════════════════════════════════════
# §16 ║ POSITION MANAGEMENT — Trailing, Breakeven, Partial Close, TP Levels
# ══════════════════════════════════════════════════════════════════════════════

POSITION_CONFIG: Dict[str, Any] = {

    # ── Trailing Stop ─────────────────────────────────────────────────────────
    "TRAILING_METHOD"               : "HYBRID",  # ATR|FIXED|STRUCTURE|HYBRID
    "TRAILING_ATR_MULT"             : 0.8,        # Trailing = ATR × 0.8
    "TRAILING_FIXED_PIPS"           : 50.0,
    "TRAILING_ACTIVATION_PIPS"      : 30.0,       # Anza trailing baada ya pips hizi
    "TRAILING_STEP_MIN_PIPS"        : 5.0,        # Sogeza tu kama kubwa ya pips 5

    # ── Breakeven ─────────────────────────────────────────────────────────────
    "BREAKEVEN_ENABLED"             : True,
    "BREAKEVEN_ACTIVATION_PIPS"     : 50.0,       # Sogeza SL → BE baada ya pips 50
    "BREAKEVEN_BUFFER_PIPS"         : 3.0,        # Buffer ya pips 3 juu ya entry
    "BREAKEVEN_ATR_BASED"           : True,
    "BREAKEVEN_ATR_MULT"            : 0.5,        # BE activation = ATR × 0.5

    # ── Partial Close ─────────────────────────────────────────────────────────
    "PARTIAL_CLOSE_ENABLED"         : True,
    "PARTIAL_CLOSE_PCT_AT_TP1"      : 0.50,       # Funga 50% kwa TP1
    "PARTIAL_CLOSE_PCT_AT_TP2"      : 0.50,       # Funga 50% ya iliyobaki kwa TP2
    "MOVE_BE_AFTER_TP1"             : True,       # Sogeza SL → BE baada ya TP1
    "TRAIL_AFTER_TP2"               : True,       # Washa trailing baada ya TP2

    # ── TP Levels (3 targets) ─────────────────────────────────────────────────
    "TP_LEVELS"                     : 3,
    "TP1_RR"                        : 1.5,        # TP1 = 1.5× SL distance
    "TP2_RR"                        : 2.5,        # TP2 = 2.5× SL distance
    "TP3_RR"                        : 4.0,        # TP3 = 4.0× SL distance (runner)

    # ── Time-based Exit ───────────────────────────────────────────────────────
    "TIME_EXIT_ENABLED"             : True,
    "TIME_EXIT_HOURS"               : {
        "SCALPING"  : 4.0,
        "INTRADAY"  : 24.0,
        "SWING"     : 168.0,
        "LONG"      : 720.0,
    },

    # ── End of Day Close ──────────────────────────────────────────────────────
    "CLOSE_SCALP_ON_SESSION_END"    : True,
    "CLOSE_INTRADAY_AT_UTC"         : 21,         # Funga intraday saa 21:00 UTC
    "CLOSE_BEFORE_WEEKEND_H"        : 1,          # Funga saa 1 kabla ya wikendi
}

# ══════════════════════════════════════════════════════════════════════════════
# §17 ║ SIGNAL ENGINE — ICT/SMC + Confluence Config
# ══════════════════════════════════════════════════════════════════════════════

SIGNAL_CONFIG: Dict[str, Any] = {

    # ── Minimum Thresholds ────────────────────────────────────────────────────
    "MIN_CONFIDENCE"                : 0.58,    # Chini ya hii → puuza signal
    "MIN_SCORE"                     : 55.0,    # Score 0-100
    "MIN_RR_RATIO"                  : 1.5,     # Risk:Reward minimum
    "MIN_CONFLUENCE_FACTORS"        : 3,       # Angalau factors 3 lazima

    # ── Score Weights (jumla = 100) ───────────────────────────────────────────
    "WEIGHTS"                       : {
        "HTF_BIAS"                  : 25,      # H4/D1 mwelekeo mkuu
        "MSS_OR_BOS"                : 20,      # Market Structure Shift / Break
        "ORDER_BLOCK"               : 15,      # OB ya kitaasisi (mitigation)
        "FVG_OR_BPR"                : 10,      # Fair Value Gap / Balanced Price Range
        "KILL_ZONE"                 : 10,      # Timing ya kill zone
        "VWAP_POSITION"             : 5,       # Mahali pa bei vs VWAP
        "OTE_ZONE"                  : 5,       # Fibonacci OTE (61.8%-78.6%)
        "LIQUIDITY_SWEEP"           : 5,       # Sweep ya buyside/sellside liquidity
        "VOLUME_CONFIRM"            : 3,       # Volume confirmation
        "SESSION_QUALITY"           : 2,       # Session multiplier
    },

    # ── HTF Analysis ─────────────────────────────────────────────────────────
    "HTF_TIMEFRAMES"                : ["H4", "D1"],
    "LTF_TIMEFRAMES"                : ["M5", "M15"],
    "ENTRY_TIMEFRAMES"              : ["M5", "M15"],
    "STRUCTURE_TIMEFRAMES"          : ["H1", "H4"],
    "TREND_TIMEFRAME"               : "D1",

    # ── Bars kwa kila TF ──────────────────────────────────────────────────────
    "BARS_CONFIG"                   : {
        "M1": 1000, "M5": 800, "M15": 600, "M30": 500,
        "H1": 400,  "H4": 300, "D1":  200, "W1":  100,
    },
    "MIN_BARS_REQUIRED"             : 80,

    # ── Signal Types ──────────────────────────────────────────────────────────
    "ENABLED_SIGNAL_TYPES"          : [
        "MSS", "BOS", "CHoCH",              # Market structure
        "OB_BULLISH", "OB_BEARISH",          # Order Blocks
        "FVG_BULLISH", "FVG_BEARISH",        # Fair Value Gaps
        "BPR",                               # Balanced Price Range
        "LIQUIDITY_SWEEP_HIGH",              # Sweep ya highs
        "LIQUIDITY_SWEEP_LOW",               # Sweep ya lows
        "OTE",                               # Optimal Trade Entry (Fibonacci)
        "AMD_ACCUMULATION",                  # Accumulation phase
        "AMD_MANIPULATION",                  # Manipulation phase
        "AMD_DISTRIBUTION",                  # Distribution phase
        "VWAP_BOUNCE",                       # VWAP support/resistance bounce
        "EMA_CROSSOVER",                     # EMA confluence
        "DMR_DISPLACEMENT",                  # Displacement after sweep
        "SILVER_BULLET",                     # ICT Silver Bullet setup
        "INDUCEMENT",                        # Inducement sweep
        "EQUAL_HIGHS",                       # Equal highs liquidity
        "EQUAL_LOWS",                        # Equal lows liquidity
        "INVERSE_FVG",                       # Inverted FVG
        "PROPULSION_BLOCK",                  # Propulsion / breaker block
        "REJECTION_BLOCK",                   # Rejection block
    ],

    # ── ICT/SMC Core Parameters ───────────────────────────────────────────────
    "ICT_CONFIG"                    : {
        "SWING_LEFT"                : 5,      # Bars kushoto kwa swing detection
        "SWING_RIGHT"               : 5,      # Bars kulia kwa swing detection
        "OB_MIN_SIZE_PIPS"          : 3.0,    # OB ndogo kuliko hii → puuza
        "OB_BODY_MULT"              : 1.6,    # OB body lazima iwe > 1.6 × avg
        "FVG_MIN_GAP_ATR_MULT"      : 0.1,    # FVG gap ≥ 0.1 × ATR
        "FVG_MAX_VISITS"            : 3,      # FVG valid kwa visits 3 tu
        "BPR_MIN_OVERLAP_PIPS"      : 2.0,    # BPR overlap ya pips 2
        "LIQUIDITY_EQ_THRESHOLD"    : 3.0,    # Equal highs/lows ndani ya pips 3
        "OTE_ZONE_START"            : 0.618,  # OTE kuanza
        "OTE_ZONE_END"              : 0.786,  # OTE kuisha
        "PREMIUM_ZONE_PCT"          : 0.618,  # Premium juu ya 61.8%
        "DISCOUNT_ZONE_PCT"         : 0.382,  # Discount chini ya 38.2%
        "DMR_LOOKBACK"              : 5,      # Displacement lookback bars
        "MSS_LOOKBACK"              : 10,     # MSS detection lookback
        "BOS_LOOKBACK"              : 50,     # BOS detection lookback
        "INDUCEMENT_PIPS"           : 5.0,    # Inducement kwa pips hizi
        "STOP_RUN_VOLUME_MULT"      : 1.5,    # Volume spike kwa stop run
        "ICEBERG_VOLUME_SPIKE"      : 2.0,    # Volume spike kwa iceberg orders
        "ABSORPTION_VOLUME_MULT"    : 1.5,    # Volume kwa absorption
        "DISPLACEMENT_CANDLES"      : 3,      # Mishumaa ya displacement
    },

    # ── Mode-Specific Settings ─────────────────────────────────────────────
    "MODE_SETTINGS"                 : {
        "SCALPING"  : {"min_score": 70, "min_conf": 0.70, "max_spread_mult": 2.0,
                       "min_rr": 1.5, "max_sl_pips": 50},
        "INTRADAY"  : {"min_score": 60, "min_conf": 0.60, "max_spread_mult": 3.0,
                       "min_rr": 1.5, "max_sl_pips": 200},
        "SWING"     : {"min_score": 55, "min_conf": 0.55, "max_spread_mult": 4.0,
                       "min_rr": 2.0, "max_sl_pips": 400},
        "LONG"      : {"min_score": 50, "min_conf": 0.50, "max_spread_mult": 5.0,
                       "min_rr": 2.5, "max_sl_pips": 800},
    },

    # ── HTF Alignment ─────────────────────────────────────────────────────────
    "HTF_ALIGNMENT_MIN"             : 0.45,   # Chini ya hii → reject signal
    "HTF_STRONG_ALIGNMENT"          : 0.70,   # Juu ya hii → nguvu ya HTF

    # ── Reversal RCM Threshold ───────────────────────────────────────────────
    "REVERSAL_RCM_THRESHOLD"        : 65.0,
    "REVERSAL_SL_MULT"              : 1.2,

    # ── VWAP na Indicators ────────────────────────────────────────────────────
    "VOLUME_PROFILE_BINS"           : 80,
    "IMBALANCE_GRID_BINS"           : 50,
    "SWEEP_WICK_THRESHOLD"          : 0.5,
    "DEFAULT_LOOKBACK"              : 80,
}

# ══════════════════════════════════════════════════════════════════════════════
# §18 ║ SESSION INTELLIGENCE — Kill Zones, AMD, Silver Bullet
# ══════════════════════════════════════════════════════════════════════════════

SESSION_CONFIG: Dict[str, Any] = {

    # ── Trading Sessions (masaa ya UTC) ──────────────────────────────────────
    "SESSIONS"                      : {
        "SYDNEY"         : {"open": 21, "close": 6,  "priority": 1},
        "TOKYO"          : {"open": 0,  "close": 9,  "priority": 2},
        "LONDON"         : {"open": 7,  "close": 16, "priority": 4},
        "NEW_YORK"       : {"open": 12, "close": 21, "priority": 4},
        "NY_LONDON_OVL"  : {"open": 12, "close": 16, "priority": 5},
        "ASIA"           : {"open": 0,  "close": 7,  "priority": 2},
        "OFF_PEAK"       : {"open": 21, "close": 0,  "priority": 0},
    },

    # ── Kill Zones (UTC start_h:start_m → end_h:end_m) ──────────────────────
    # Hizi ni nyakati bora zaidi kwa entries za ICT
    "KILL_ZONES"                    : {
        "LONDON_OPEN"       : {"start": (7,0),  "end": (9,0),   "mult": 1.20, "priority": 5},
        "NY_OPEN"           : {"start": (12,0), "end": (14,0),  "mult": 1.20, "priority": 5},
        "LONDON_CLOSE"      : {"start": (15,30),"end": (16,30), "mult": 1.10, "priority": 4},
        "TOKYO_OPEN"        : {"start": (0,0),  "end": (2,0),   "mult": 1.05, "priority": 3},
        "SILVER_BULLET_AM"  : {"start": (3,0),  "end": (4,0),   "mult": 1.15, "priority": 4},
        "SILVER_BULLET_LDNP": {"start": (10,0), "end": (11,0),  "mult": 1.15, "priority": 4},
        "SILVER_BULLET_NY"  : {"start": (14,30),"end": (15,30), "mult": 1.10, "priority": 4},
        "VWAP_RESET"        : {"start": (7,0),  "end": (7,30),  "mult": 1.05, "priority": 3},
        "ASIA_RANGE"        : {"start": (0,0),  "end": (3,0),   "mult": 0.90, "priority": 2},
    },

    # ── AMD Cycle (Accumulation, Manipulation, Distribution) ─────────────────
    "AMD_CONFIG"                    : {
        "ENABLED"                   : True,
        "ACCUMULATION_HOURS_UTC"    : [(0, 6), (12, 14)],
        "MANIPULATION_HOURS_UTC"    : [(6, 8), (12, 13)],
        "DISTRIBUTION_HOURS_UTC"    : [(8, 12),(14, 17)],
        "AMD_LOOKBACK_BARS"         : 20,
    },

    # ── Silver Bullet Strategy ────────────────────────────────────────────────
    "SILVER_BULLET"                 : {
        "ENABLED"                   : True,
        # Madirisha ya Silver Bullet (UTC): (start_h, start_m, end_h, end_m)
        "WINDOWS_UTC"               : [
            (3, 0,  4, 0),      # London pre-market
            (10, 0, 11, 0),     # Mid-morning London
            (14, 30, 15, 30),   # NY afternoon (power hour)
        ],
        "REQUIRE_FVG"               : True,    # Lazima FVG iwepo
        "REQUIRE_MSS"               : True,    # Lazima MSS iwepo
        "MIN_CONFIDENCE"            : 0.70,    # Confidence ya juu zaidi
        "LOT_MULT"                  : 1.15,    # +15% lot kwa Silver Bullet
    },

    # ── VWAP Settings ────────────────────────────────────────────────────────
    "VWAP_SESSION_START_UTC"        : 7,       # London open = anchor point

    # ── Weekend Trading ──────────────────────────────────────────────────────
    "BLOCK_WEEKEND_FOREX"           : True,
    "ALLOW_WEEKEND_SYNTHETIC"       : True,
    "WEEKEND_DAYS"                  : [5, 6],  # Sat=5, Sun=6

    # ── Lot Multipliers kwa Session ──────────────────────────────────────────
    "SESSION_LOT_MULT"              : {
        "NY_LONDON_OVL" : 1.20,
        "LONDON"        : 1.10,
        "NEW_YORK"      : 1.05,
        "TOKYO"         : 0.90,
        "ASIA"          : 0.80,
        "SYDNEY"        : 0.80,
        "OFF_PEAK"      : 0.50,
        "WEEKEND"       : 0.00,
    },

    # ── Friday Rules ─────────────────────────────────────────────────────────
    "FRIDAY_NO_NEW_TRADES_AFTER_UTC": 20,      # Usifungue trade mpya baada ya saa 20
    "FRIDAY_CLOSE_SWING_BEFORE"     : True,    # Funga swing trades kabla ya wikendi
}

# ══════════════════════════════════════════════════════════════════════════════
# §19 ║ TIMEFRAME CONFIG — Bars na Analysis Depths
# ══════════════════════════════════════════════════════════════════════════════

TIMEFRAME_CONFIG: Dict[str, Any] = {
    "M1"  : {"bars": 1000, "htf": "M15", "role": "scalp_entry",           "minutes": 1},
    "M5"  : {"bars": 800,  "htf": "H1",  "role": "intraday_entry",        "minutes": 5},
    "M15" : {"bars": 600,  "htf": "H1",  "role": "intraday_confirmation", "minutes": 15},
    "M30" : {"bars": 500,  "htf": "H4",  "role": "swing_entry",           "minutes": 30},
    "H1"  : {"bars": 400,  "htf": "H4",  "role": "swing_confirmation",    "minutes": 60},
    "H4"  : {"bars": 300,  "htf": "D1",  "role": "htf_trend",             "minutes": 240},
    "H12" : {"bars": 200,  "htf": "D1",  "role": "htf_bias",              "minutes": 720},
    "D1"  : {"bars": 150,  "htf": "W1",  "role": "macro_trend",           "minutes": 1440},
    "W1"  : {"bars": 100,  "htf": "MN1", "role": "macro_structure",       "minutes": 10080},
    "MN1" : {"bars": 60,   "htf": None,  "role": "macro_bias",            "minutes": 43200},
}

VALID_TIMEFRAMES    : List[str] = list(TIMEFRAME_CONFIG.keys())
DEFAULT_ENTRY_TF    : str       = "M5"
DEFAULT_HTF_TF      : str       = "H1"
DEFAULT_EXTRA_HTF   : str       = "H4"


# ══════════════════════════════════════════════════════════════════════════════
# §20 ║ INDICATOR PARAMETERS — Viashiria Vyote vya Uchambuzi
# ══════════════════════════════════════════════════════════════════════════════

INDICATOR_CONFIG: Dict[str, Any] = {
    "ATR"       : {"period": 14, "method": "WILDER_RMA"},
    "RSI"       : {"period_fast": 14, "period_slow": 21,
                   "overbought": 70,  "oversold": 30,
                   "strong_ob":  80,  "strong_os": 20},
    "MACD"      : {"fast": 12,  "slow": 26, "signal": 9},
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
    "ICHIMOKU"  : {"tenkan": 9, "kijun": 26, "senkou_b": 52, "displacement": 26},
    "PIVOT"     : {"method": "CLASSIC"},   # CLASSIC | FIBONACCI | CAMARILLA | WOODIE
    "DONCHIAN"  : {"period": 20},
    "KELTNER"   : {"period": 20, "atr_mult": 1.5},
    "SUPERTREND": {"period": 10, "multiplier": 3.0},
    "SQUEEZE_MOMENTUM": {"bb_len": 20, "kc_len": 20, "mom_len": 12},
}

# ══════════════════════════════════════════════════════════════════════════════
# §21 ║ VOLATILITY PROFILES — 8 Regimes kwa kila symbol
# ══════════════════════════════════════════════════════════════════════════════

VOLATILITY_CONFIG: Dict[str, Any] = {
    "DETECTION_METHOD"              : "ATR_PERCENTILE",
    "ATR_PERCENTILE_LOOKBACK"       : 100,
    "REGIMES"                       : {
        "NONE"       : {"pct_max": 0.05, "lot_mult": 0.00, "sl_mult": 1.0},
        "VERY_LOW"   : {"pct_max": 0.15, "lot_mult": 1.30, "sl_mult": 0.8},
        "LOW"        : {"pct_max": 0.35, "lot_mult": 1.15, "sl_mult": 0.9},
        "NORMAL"     : {"pct_max": 0.65, "lot_mult": 1.00, "sl_mult": 1.0},
        "ELEVATED"   : {"pct_max": 0.80, "lot_mult": 0.85, "sl_mult": 1.2},
        "HIGH"       : {"pct_max": 0.92, "lot_mult": 0.70, "sl_mult": 1.4},
        "VERY_HIGH"  : {"pct_max": 0.98, "lot_mult": 0.50, "sl_mult": 1.6},
        "EXTREME"    : {"pct_max": 1.00, "lot_mult": 0.00, "sl_mult": 2.0},
    },
    "SYNTHETIC_REGIMES_OFFSET"      : 0.10,
    "CRYPTO_REGIMES_OFFSET"         : 0.05,
}

# ══════════════════════════════════════════════════════════════════════════════
# §22 ║ CORRELATION MATRIX CONFIG
# ══════════════════════════════════════════════════════════════════════════════

CORRELATION_CONFIG: Dict[str, Any] = {
    "LOOKBACK_PERIODS"              : 60,
    "TIMEFRAME"                     : "D1",
    "MAX_CORR_EXPOSURE"             : 0.70,
    "CORR_BLOCK_THRESHOLD"          : 0.80,
    "UPDATE_INTERVAL_HOURS"         : 24,
    "KNOWN_CORR_GROUPS"             : {
        "USD_POSITIVES"  : ["USDJPYm","USDCHFm","USDCADm","USDJPY","USDCHF","USDCAD"],
        "USD_NEGATIVES"  : ["EURUSDm","GBPUSDm","AUDUSDm","NZDUSDm",
                            "EURUSD","GBPUSD","AUDUSD","NZDUSD","XAUUSDm","XAUUSD"],
        "RISK_ON"        : ["AUDUSDm","NZDUSDm","AUDUSD","NZDUSD","BTCUSDm","BTCUSD"],
        "RISK_OFF"       : ["XAUUSDm","XAUUSD","USDJPYm","USDCHFm","USDJPY","USDCHF"],
        "GBP_GROUP"      : ["GBPUSDm","GBPJPYm","GBPAUDm","GBPCHFm","GBPCADm",
                            "GBPUSD","GBPJPY","GBPAUD"],
        "EUR_GROUP"      : ["EURUSDm","EURJPYm","EURGBPm","EURAUDm","EURCADm",
                            "EURUSD","EURJPY","EURGBP","EURAUD","EURCAD"],
        "SYNTHETIC_V"    : ["Volatility 75 Index","Volatility 100 Index",
                            "Volatility 50 Index","Volatility 75 (1s) Index"],
        "CRASH_BOOM"     : ["Crash 500 Index","Crash 1000 Index",
                            "Boom 500 Index","Boom 1000 Index"],
        "INDICES_US"     : ["USTECHm","US30m","SPX500m","USTECH","US30","SPX500"],
        "INDICES_EU"     : ["GER40m","UK100m","FRA40m","GER40","UK100"],
        "JUMP_GROUP"     : ["Jump 75 Index","Jump 100 Index","Jump 50 Index"],
        "METALS_GROUP"   : ["XAUUSDm","XAGUSDm","XAUUSD","XAGUSD"],
        "ENERGY_GROUP"   : ["USOILm","UKOILm","USOil","UKOil"],
        "CRYPTO_GROUP"   : ["BTCUSDm","ETHUSDm","BTCUSD","ETHUSD"],
    },
}

# ══════════════════════════════════════════════════════════════════════════════
# §23 ║ SLIPPAGE MODEL
# ══════════════════════════════════════════════════════════════════════════════

SLIPPAGE_CONFIG: Dict[str, Any] = {
    "MAX_SLIPPAGE_POINTS"           : 30,
    "WARN_SLIPPAGE_PIPS"            : 3.0,
    "REJECT_SLIPPAGE_PIPS"          : 5.0,
    "RETRY_ON_REQUOTE"              : True,
    "MAX_RETRIES"                   : 3,
    "RETRY_DELAY_MS"                : 200,
    "FILL_MODE"                     : "IOC",     # IOC | FOK | RETURN
    "SYMBOL_SLIPPAGE_OVERRIDES"     : {
        "BTCUSDm"               : 50,
        "ETHUSDm"               : 40,
        "BTCUSD"                : 50,
        "ETHUSD"                : 40,
        "Volatility 75 Index"   : 5,
        "Volatility 100 Index"  : 5,
        "Crash 500 Index"       : 10,
        "Boom 500 Index"        : 10,
        "USDTRYm"               : 50,
        "USDZARm"               : 40,
    },
}

# ══════════════════════════════════════════════════════════════════════════════
# §24 ║ SPIKE DETECTION — Zuia amri wakati wa spikes
# ══════════════════════════════════════════════════════════════════════════════

SPIKE_CONFIG: Dict[str, Any] = {
    "ENABLED"                       : True,
    "DEFAULT_SPIKE_PIPS"            : 50.0,
    "SYMBOL_SPIKE_THRESHOLDS"       : {
        "XAUUSDm"               : 50.0,   "XAUUSD"               : 50.0,
        "BTCUSDm"               : 500.0,  "BTCUSD"               : 500.0,
        "ETHUSDm"               : 100.0,  "ETHUSD"               : 100.0,
        "EURUSDm"               : 30.0,   "EURUSD"               : 30.0,
        "GBPUSDm"               : 40.0,   "GBPUSD"               : 40.0,
        "USDJPYm"               : 30.0,   "USDJPY"               : 30.0,
        "USTECHm"               : 50.0,   "USTECH"               : 50.0,
        "US30m"                 : 80.0,   "US30"                 : 80.0,
        "Volatility 75 Index"   : 100.0,
        "Volatility 100 Index"  : 150.0,
        "Crash 500 Index"       : 200.0,  "Boom 500 Index"       : 200.0,
        "Crash 1000 Index"      : 300.0,  "Boom 1000 Index"      : 300.0,
        "USDTRYm"               : 200.0,  "USDZARm"              : 150.0,
    },
    "CONSECUTIVE_SPIKE_LIMIT"       : 3,
    "BLOCK_AFTER_SPIKE_MIN"         : 5,
    "SPIKE_VOLUME_MULT"             : 3.0,
}

# ══════════════════════════════════════════════════════════════════════════════
# §25 ║ SYMBOL HEALTH CHECKER
# ══════════════════════════════════════════════════════════════════════════════

HEALTH_CONFIG: Dict[str, Any] = {
    "CHECK_INTERVAL_MIN"            : 5,
    "STALE_TICK_SEC"                : 30,
    "STALE_BAR_SEC"                 : 300,
    "MIN_DATA_QUALITY"              : 0.70,
    "MAX_ERROR_RATE"                : 0.10,
    "RECONNECT_ON_STALE"            : True,
    "ALERT_ON_HEALTH_ISSUE"         : True,
    "MAX_DATA_GAPS"                 : 5,
    "CHECK_SPREAD_ANOMALY"          : True,
}

# ══════════════════════════════════════════════════════════════════════════════
# §26 ║ FIBONACCI NA OTE CONFIG
# ══════════════════════════════════════════════════════════════════════════════

FIB_CONFIG: Dict[str, Any] = {
    "LEVELS"        : [0.0, 0.236, 0.382, 0.500, 0.618, 0.705, 0.786, 1.0, 1.272, 1.618],
    "OTE_ZONE"      : {"start": 0.618, "end": 0.786},
    "DISCOUNT"      : {"start": 0.0,   "end": 0.382},
    "EQUILIBRIUM"   : {"start": 0.382, "end": 0.618},
    "PREMIUM"       : {"start": 0.618, "end": 1.0},
    "EXTENSIONS"    : [1.272, 1.414, 1.618, 2.0, 2.618, 3.0, 4.236],
    "SWING_LOOKBACK": 100,
    "FIB_TOLERANCE" : 0.005,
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
        "description"       : "Trades za dakika 1-60, SL ndogo",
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
        "description"       : "Trades za masaa 1-24, inafungwa kabla ya usiku",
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
        "description"       : "Trades za siku 2-7, inafuata mwelekeo mkuu",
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
        "description"       : "Positions za wiki 1 - mwezi 1",
    },
}

# ══════════════════════════════════════════════════════════════════════════════
# §28 ║ PERFORMANCE TRACKING — Institutional Grade Metrics
# ══════════════════════════════════════════════════════════════════════════════

PERFORMANCE_CONFIG: Dict[str, Any] = {
    "TARGET_WIN_RATE"               : 0.55,    # 55% win rate
    "TARGET_PROFIT_FACTOR"          : 1.50,    # Profit factor 1.5+
    "TARGET_MONTHLY_RETURN"         : 0.08,    # 8% kwa mwezi
    "TARGET_MAX_DRAWDOWN"           : 0.10,    # Max DD 10%
    "TARGET_SHARPE_RATIO"           : 1.50,    # Sharpe ratio 1.5+
    "TARGET_CALMAR_RATIO"           : 2.00,    # Calmar ratio 2.0+
    "TARGET_EXPECTANCY"             : 0.50,    # $0.50 kwa kila $1 ya risk

    "EVAL_LOOKBACK_TRADES"          : 50,
    "EVAL_LOOKBACK_DAYS"            : 30,
    "MIN_TRADES_FOR_STATS"          : 20,

    "CALIBRATE_EVERY_N_TRADES"      : 50,
    "AUTO_ADJUST_CONFIDENCE"        : True,
    "AUTO_ADJUST_LOT"               : True,
    "AUTO_ADJUST_SL"                : True,

    "DAILY_REPORT_UTC"              : "21:00",
    "WEEKLY_REPORT_DAY"             : "Sunday",
    "SAVE_TRADE_JOURNAL"            : True,
    "SAVE_EQUITY_CURVE"             : True,
    "SAVE_SIGNAL_HISTORY"           : True,
    "PERFORMANCE_FILE"              : PERFORMANCE_FILE,
    "EQUITY_LOG_FILE"               : EQUITY_LOG,
}

# ══════════════════════════════════════════════════════════════════════════════
# §29 ║ ADAPTIVE LEARNING CONFIG
# ══════════════════════════════════════════════════════════════════════════════

LEARNING_CONFIG: Dict[str, Any] = {
    "ENABLED"                       : True,
    "DB_FILE"                       : LEARNING_DB,
    "JOURNAL_DB_FILE"               : JOURNAL_DB,
    "CALIBRATE_EVERY"               : 50,
    "MIN_TRADES_CALIBRATE"          : 30,
    "PATTERN_MIN_MATCHES"           : 5,
    "PATTERN_MAX_AGE_DAYS"          : 90,
    "WIN_RATE_TARGET"               : 0.55,
    "CONFIDENCE_STEP"               : 0.01,
    "SL_ADJUST_RANGE"               : 0.30,
    "MISTAKE_TYPES"                 : [
        "SL_TOO_TIGHT", "SL_TOO_WIDE",
        "WRONG_SESSION", "AGAINST_HTF_BIAS",
        "OVERTRADING", "LOW_CONFIDENCE",
        "SPREAD_IGNORED", "FALSE_BOS",
        "NO_STRUCTURE", "MISSING_CONFLUENCE",
        "REVENGE_TRADE", "CHASING_PRICE",
        "NEWS_VIOLATION", "WEEKEND_TRADE",
    ],
}

# ══════════════════════════════════════════════════════════════════════════════
# §30 ║ BACKTEST CONFIG
# ══════════════════════════════════════════════════════════════════════════════

BACKTEST_CONFIG: Dict[str, Any] = {
    "ENABLED"                       : BACKTEST_MODE,
    "START_DATE"                    : "2023-01-01",
    "END_DATE"                      : "2024-12-31",
    "INITIAL_BALANCE"               : 10000.0,
    "COMMISSION_PER_LOT"            : 7.0,
    "SPREAD_SIMULATION"             : True,
    "SLIPPAGE_SIMULATION"           : True,
    "USE_TICK_DATA"                 : False,
    "SAVE_RESULTS"                  : True,
    "RESULTS_DIR"                   : BACKTEST_DIR,
    "GENERATE_EQUITY_CURVE"         : True,
    "GENERATE_TRADE_LOG"            : True,
    "GENERATE_STATISTICS_REPORT"    : True,
    "SYMBOL"                        : "XAUUSDm",
    "TIMEFRAME"                     : "M5",
    "HTF"                           : "H1",
}

# ══════════════════════════════════════════════════════════════════════════════
# §31 ║ LOGGING CONFIG
# ══════════════════════════════════════════════════════════════════════════════

LOGGING_CONFIG: Dict[str, Any] = {
    "LEVEL"                         : "DEBUG" if DEBUG_MODE else "INFO",
    "FORMAT"                        : "%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    "DATE_FORMAT"                   : "%Y-%m-%d %H:%M:%S",
    "MAIN_LOG"                      : MAIN_LOG_FILE,
    "ERROR_LOG"                     : ERROR_LOG_FILE,
    "TRADE_LOG"                     : TRADE_LOG_CSV,
    "MAX_LOG_SIZE_MB"               : 50,
    "BACKUP_COUNT"                  : 5,
    "LOG_TO_CONSOLE"                : True,
    "LOG_TO_FILE"                   : True,
    "LOG_TRADE_DETAILS"             : True,
    "LOG_INDICATORS"                : DEBUG_MODE,
    "LOG_BRIDGE_MESSAGES"           : DEBUG_MODE,
    "LOG_SIGNAL_DETAILS"            : True,
    "ROTATE_LOGS_DAILY"             : True,
}

# ══════════════════════════════════════════════════════════════════════════════
# §32 ║ DASHBOARD CONFIG — Terminal Monitoring ya Wakati Halisi
# ══════════════════════════════════════════════════════════════════════════════

DASHBOARD_CONFIG: Dict[str, Any] = {
    "ENABLED"                       : True,
    "UPDATE_INTERVAL_SEC"           : 5,
    "SHOW_OPEN_POSITIONS"           : True,
    "SHOW_DAILY_PNL"                : True,
    "SHOW_WIN_RATE"                 : True,
    "SHOW_ACTIVE_SIGNALS"           : True,
    "SHOW_BRIDGE_STATUS"            : True,
    "SHOW_NEWS_UPCOMING"            : True,
    "SHOW_KILL_ZONES"               : True,
    "SHOW_ACCOUNT_BALANCE"          : True,
    "SHOW_DRAWDOWN"                 : True,
    "CONSOLE_WIDTH"                 : 90,
    "USE_COLORS"                    : True,
    "REFRESH_HEADER"                : True,
    "LOG_TO_FILE"                   : False,
}

# ══════════════════════════════════════════════════════════════════════════════
# §33 ║ EXPORT CONFIG — Reports na Analytics
# ══════════════════════════════════════════════════════════════════════════════

EXPORT_CONFIG: Dict[str, Any] = {
    "ENABLED"                       : True,
    "FORMATS"                       : ["CSV", "JSON"],
    "AUTO_EXPORT_DAILY"             : True,
    "AUTO_EXPORT_WEEKLY"            : True,
    "EXPORT_DIR"                    : EXPORTS_DIR,
    "INCLUDE_INDICATORS"            : True,
    "INCLUDE_STRUCTURE"             : True,
    "INCLUDE_AI_SCORES"             : True,
    "COMPRESS_EXPORTS"              : False,
}

# ══════════════════════════════════════════════════════════════════════════════
# §34 ║ BRIDGE HEALTH CONFIG — Monitor Afya ya Connections
# ══════════════════════════════════════════════════════════════════════════════

BRIDGE_HEALTH_CONFIG: Dict[str, Any] = {
    "ENABLED"                       : True,
    "CHECK_INTERVAL_SEC"            : 15,
    "HEARTBEAT_TIMEOUT_SEC"         : 30,
    "MAX_RECONNECT_ATTEMPTS"        : 5,
    "RECONNECT_DELAY_SEC"           : 5.0,
    "ALERT_ON_DISCONNECT"           : True,
    "AUTO_RECONNECT"                : True,
    "DATA_FRESHNESS_SEC"            : {
        "TICK"          : 10,
        "BAR_M5"        : 60,
        "BAR_H1"        : 300,
        "ACCOUNT_INFO"  : 60,
    },
    "CIRCUIT_BREAKER"               : {
        "ENABLED"               : True,
        "MAX_ERRORS_PER_MIN"    : 10,
        "COOLDOWN_SEC"          : 60,
    },
}

# ══════════════════════════════════════════════════════════════════════════════
# §35 ║ SIGNAL FILTER CHAIN — 20-Step Pipeline ya Kuchuja Signals
# ══════════════════════════════════════════════════════════════════════════════

FILTER_CHAIN: List[Dict[str, Any]] = [
    {"name": "LIVE_MODE_CHECK",         "enabled": True,  "priority": 1,
     "description": "Angalia LIVE_MODE/PAPER_TRADING imewekwa vizuri"},
    {"name": "ACCOUNT_CONNECTED",       "enabled": True,  "priority": 2,
     "description": "Angalia account imeunganika"},
    {"name": "DAILY_LOSS_LIMIT",        "enabled": True,  "priority": 3,
     "description": "Zuia kama daily loss limit imefikiwa"},
    {"name": "EMERGENCY_STOP",          "enabled": True,  "priority": 4,
     "description": "Zuia kama emergency stop imewaka"},
    {"name": "WEEKEND_FILTER",          "enabled": True,  "priority": 5,
     "description": "Zuia forex wikendi (isipokuwa synthetic)"},
    {"name": "NEWS_FILTER",             "enabled": True,  "priority": 6,
     "description": "Zuia wakati wa high-impact news"},
    {"name": "SPREAD_FILTER",           "enabled": True,  "priority": 7,
     "description": "Zuia kama spread ni kubwa sana"},
    {"name": "SPIKE_FILTER",            "enabled": True,  "priority": 8,
     "description": "Zuia kama kuna price spike"},
    {"name": "SESSION_FILTER",          "enabled": True,  "priority": 9,
     "description": "Angalia session na kill zone"},
    {"name": "CONFIDENCE_FILTER",       "enabled": True,  "priority": 10,
     "description": "Zuia kama confidence < threshold"},
    {"name": "SCORE_FILTER",            "enabled": True,  "priority": 11,
     "description": "Zuia kama score < MIN_SCORE"},
    {"name": "RR_FILTER",               "enabled": True,  "priority": 12,
     "description": "Zuia kama R:R < MIN_RR_RATIO"},
    {"name": "HTF_BIAS_FILTER",         "enabled": True,  "priority": 13,
     "description": "Angalia HTF bias alignment"},
    {"name": "CORRELATION_FILTER",      "enabled": True,  "priority": 14,
     "description": "Zuia overexposure kwa symbols zilizo correlated"},
    {"name": "POSITION_LIMIT_FILTER",   "enabled": True,  "priority": 15,
     "description": "Zuia kama max positions imefikiwa"},
    {"name": "MARGIN_FILTER",           "enabled": True,  "priority": 16,
     "description": "Zuia kama margin haifai"},
    {"name": "CONSECUTIVE_LOSS_FILTER", "enabled": True,  "priority": 17,
     "description": "Zuia kama hasara mfululizo imefikiwa"},
    {"name": "DUPLICATE_SIGNAL_FILTER", "enabled": True,  "priority": 18,
     "description": "Zuia duplicate signals kwa symbol moja"},
    {"name": "CONFLUENCE_FILTER",       "enabled": True,  "priority": 19,
     "description": "Lazima angalau confluence factors 3+"},
    {"name": "FINAL_VALIDATION",        "enabled": True,  "priority": 20,
     "description": "Ukaguzi wa mwisho wa SL/TP/Lot kabla ya kutuma amri"},
]

# ══════════════════════════════════════════════════════════════════════════════
# §36 ║ EXECUTOR CONFIG — Mipangilio ya TRADE_EXECUTOR.py
# ══════════════════════════════════════════════════════════════════════════════

EXECUTOR_CONFIG: Dict[str, Any] = {
    "LIVE_MODE"                     : LIVE_MODE,
    "DEBUG_MODE"                    : DEBUG_MODE,
    "BACKTEST_MODE"                 : BACKTEST_MODE,
    "PAPER_TRADING"                 : PAPER_TRADING,

    "SYMBOL"                        : "XAUUSDm",
    "ENTRY_TIMEFRAME"               : DEFAULT_ENTRY_TF,
    "HTF_TIMEFRAME"                 : DEFAULT_HTF_TF,
    "EXTRA_HTF_TIMEFRAME"           : DEFAULT_EXTRA_HTF,
    "FETCH_BARS"                    : 800,
    "HTF_FETCH_BARS"                : 400,

    "RISK_PCT"                      : RISK_CONFIG["RISK_PCT_PER_TRADE"],
    "LOT_SIZE"                      : None,
    "LAYER_LOTS"                    : [0.01, 0.01, 0.02],
    "SL_ATR_MULT"                   : 1.2,
    "MIN_REWARD_RATIO"              : SIGNAL_CONFIG["MIN_RR_RATIO"],
    "MAX_REWARD_RATIO"              : 4.0,
    "ABSOLUTE_MAX_LOT_PER_ORDER"    : RISK_CONFIG["MAX_LOT_PER_ORDER"],
    "ABSOLUTE_MAX_OPEN_LOTS"        : RISK_CONFIG["MAX_TOTAL_LOT"],
    "MAX_OPEN_PER_SETUP"            : RISK_CONFIG["MAX_POSITIONS_PER_SYMBOL"],

    "CONFIDENCE_THRESHOLD"          : SIGNAL_CONFIG["MIN_CONFIDENCE"],
    "HTF_ALIGNMENT_MIN"             : 0.45,
    "STRONG_CONFIDENCE"             : 0.70,
    "WEAK_CONFIDENCE"               : 0.55,
    "REVERSAL_RCM_THRESHOLD"        : 65.0,

    "ATR_PERIOD"                    : INDICATOR_CONFIG["ATR"]["period"],
    "RSI_PERIOD"                    : INDICATOR_CONFIG["RSI"]["period_fast"],
    "RSI_OVERBOUGHT"                : float(INDICATOR_CONFIG["RSI"]["overbought"]),
    "RSI_OVERSOLD"                  : float(INDICATOR_CONFIG["RSI"]["oversold"]),
    "DEFAULT_LOOKBACK"              : 80,
    "MIN_BARS_REQUIRED"             : SIGNAL_CONFIG["MIN_BARS_REQUIRED"],

    "VOLUME_PROFILE_BINS"           : 80,
    "IMBALANCE_GRID_BINS"           : 50,
    "SWEEP_WICK_THRESHOLD"          : 0.5,
    "OB_BODY_MULTIPLIER"            : float(SIGNAL_CONFIG["ICT_CONFIG"]["OB_BODY_MULT"]),
    "FVG_MIN_GAP_ATR_MULT"          : float(SIGNAL_CONFIG["ICT_CONFIG"]["FVG_MIN_GAP_ATR_MULT"]),
    "FVG_VISIT_LIMIT"               : SIGNAL_CONFIG["ICT_CONFIG"]["FVG_MAX_VISITS"],

    "MAGIC"                         : MAGIC_NUMBER_CONFIG["EXNESS_BASE"],
    "TRADE_COMMENT"                 : f"NanoBot_AI_v{VERSION}",
    "CHECK_INTERVAL_SEC"            : 10,
    "TRAILING_ATR_MULT"             : POSITION_CONFIG["TRAILING_ATR_MULT"],
    "KILL_ZONE_SESSIONS"            : [(7,10),(13,16),(8,17)],
    "ACCOUNT_CURRENCY"              : "USD",

    "LOG_DIR"                       : LOGS_DIR,
    "LOG_LEVEL"                     : LOGGING_CONFIG["LEVEL"],
    "LOG_TO_FILE"                   : LOGGING_CONFIG["LOG_TO_FILE"],
    "LOG_FILENAME"                  : MAIN_LOG_FILE,
}


# ══════════════════════════════════════════════════════════════════════════════
# §37 ║ COMPUTE FUNCTIONS — Hesabu za P&L, Lot, SL/TP, Margin
# ══════════════════════════════════════════════════════════════════════════════

def compute_pnl(
    symbol      : str,
    lot         : float,
    open_price  : float,
    close_price : float,
    direction   : str,
) -> float:
    """
    Hesabu P&L (USD) kwa biashara moja.

    Args:
        symbol      : Jina la symbol (e.g. "XAUUSDm")
        lot         : Ukubwa wa lot (e.g. 0.10)
        open_price  : Bei ya kuingia
        close_price : Bei ya kutoka
        direction   : "BUY" au "SELL"

    Returns:
        P&L katika USD (nambari chanya = faida, hasi = hasara)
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
    symbol      : str,
    lot         : float,
    price       : float,
    leverage    : int = 500,
) -> float:
    """Hesabu margin inayohitajika kwa trade moja (USD)."""
    d          = ALL_SYMBOLS.get(symbol, {})
    contract   = float(d.get("contract_size", 100000))
    notional   = lot * contract * price
    margin     = notional / leverage if leverage > 0 else notional
    return round(margin, 2)


def compute_lot_size_risk(
    balance     : float,
    risk_pct    : float,
    sl_pips     : float,
    symbol      : str,
) -> float:
    """
    Hesabu lot size kutoka risk percentage na SL pips.

    Formula: lot = (balance × risk_pct) / (sl_pips × pip_value_per_lot)
    """
    if sl_pips <= 0 or balance <= 0:
        return get_lot_bounds(symbol)[0]
    risk_usd = balance * risk_pct
    pv       = get_pip_value(symbol, 1.0)
    if pv <= 0:
        return get_lot_bounds(symbol)[0]
    raw_lot  = risk_usd / (sl_pips * pv)
    min_lot, max_lot, lot_step = get_lot_bounds(symbol)
    raw_lot  = max(min_lot, min(max_lot, raw_lot))
    if lot_step > 0:
        raw_lot = math.floor(raw_lot / lot_step) * lot_step
        raw_lot = max(min_lot, raw_lot)
    return round(raw_lot, 3)


def compute_lot_size_ai(
    balance         : float,
    risk_pct        : float,
    sl_pips         : float,
    symbol          : str,
    confidence      : float = 0.65,
    signal_score    : float = 60.0,
    session         : str   = "INTRADAY",
    drawdown_pct    : float = 0.0,
    mode            : str   = "INTRADAY",
    in_kill_zone    : bool  = False,
) -> float:
    """
    AI Lot Sizing — inazingatia mambo mengi pamoja.

    Inaunganisha: risk %, confidence, score, session,
    drawdown, mode, na kill zone bonus.
    """
    base = compute_lot_size_risk(balance, risk_pct, sl_pips, symbol)

    # Confidence multiplier
    conf_mult = 1.0
    for (lo, hi), mult in LOT_SIZING_CONFIG["CONFIDENCE_TABLE"].items():
        if lo <= confidence < hi:
            conf_mult = mult
            break

    # Score multiplier
    score_mult = 1.0
    for (lo, hi), mult in LOT_SIZING_CONFIG["ADAPTIVE_SCALE_TABLE"].items():
        if lo <= signal_score < hi:
            score_mult = mult
            break

    # Session multiplier
    sess_mult = SESSION_CONFIG["SESSION_LOT_MULT"].get(session.upper(), 1.0)

    # Kill zone bonus
    kz_bonus = LOT_SIZING_CONFIG["KILL_ZONE_LOT_BONUS"] if in_kill_zone else 0.0

    # Drawdown scaling
    dd_mult = 1.0
    for dd_pct, mult in sorted(LOT_SIZING_CONFIG["DD_TABLE"].items(), reverse=True):
        if drawdown_pct >= dd_pct:
            dd_mult = mult
            break

    # Mode multiplier
    mode_mult = TRADING_MODES.get(mode.upper(), {}).get("lot_mult", 1.0)

    final = base * conf_mult * score_mult * sess_mult * dd_mult * mode_mult
    final = final * (1 + kz_bonus)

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
) -> Dict[str, float]:
    """
    Hesabu SL na TP levels 3 kutoka entry price.

    Returns: {sl, tp1, tp2, tp3, sl_pips, tp1_pips, tp2_pips, tp3_pips, rr1, rr2, rr3}
    """
    sym_data = ALL_SYMBOLS.get(symbol, {})
    pip_size = get_pip_size(symbol)
    digits   = get_digits(symbol)
    is_buy   = direction.upper() == "BUY"

    if sl_pips is None:
        if atr and atr > 0:
            sl_pips = (atr * atr_sl_mult) / pip_size if pip_size > 0 else \
                      float(sym_data.get("default_sl_pips", 150))
        else:
            sl_pips = float(sym_data.get("default_sl_pips", 150))

    sl_price_dist = sl_pips * pip_size
    rr            = tp_rr or float(sym_data.get("tp_rr_ratio", 2.0))

    tp1_rr = POSITION_CONFIG["TP1_RR"]
    tp2_rr = POSITION_CONFIG["TP2_RR"]
    tp3_rr = POSITION_CONFIG["TP3_RR"]

    if is_buy:
        sl  = round(entry_price - sl_price_dist, digits)
        tp1 = round(entry_price + sl_price_dist * tp1_rr, digits)
        tp2 = round(entry_price + sl_price_dist * tp2_rr, digits)
        tp3 = round(entry_price + sl_price_dist * tp3_rr, digits)
    else:
        sl  = round(entry_price + sl_price_dist, digits)
        tp1 = round(entry_price - sl_price_dist * tp1_rr, digits)
        tp2 = round(entry_price - sl_price_dist * tp2_rr, digits)
        tp3 = round(entry_price - sl_price_dist * tp3_rr, digits)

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


def compute_breakeven_price(
    symbol      : str,
    entry_price : float,
    direction   : str,
    buffer_pips : float = 3.0,
) -> float:
    """Hesabu bei ya breakeven na buffer."""
    pip_size = get_pip_size(symbol)
    digits   = get_digits(symbol)
    buffer   = buffer_pips * pip_size
    if direction.upper() == "BUY":
        return round(entry_price + buffer, digits)
    return round(entry_price - buffer, digits)


def compute_position_size_kelly(
    balance         : float,
    win_rate        : float,
    avg_win_pips    : float,
    avg_loss_pips   : float,
    symbol          : str,
    kelly_fraction  : float = 0.25,
) -> float:
    """
    Hesabu lot size kwa Kelly Criterion (conservative fraction).

    Kelly % = W - ((1-W) / R) ambapo W=win_rate, R=reward/risk ratio
    """
    if avg_loss_pips <= 0 or win_rate <= 0:
        return get_lot_bounds(symbol)[0]
    rr      = avg_win_pips / avg_loss_pips
    kelly   = win_rate - ((1 - win_rate) / rr)
    kelly   = max(0.0, min(kelly * kelly_fraction, 0.25))
    risk_amt = balance * kelly
    pv       = get_pip_value(symbol, 1.0)
    if pv <= 0:
        return get_lot_bounds(symbol)[0]
    lot = risk_amt / (avg_loss_pips * pv)
    min_lot, max_lot, lot_step = get_lot_bounds(symbol)
    lot = max(min_lot, min(max_lot, lot))
    if lot_step > 0:
        lot = math.floor(lot / lot_step) * lot_step
        lot = max(min_lot, lot)
    return round(lot, 3)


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
    broker      : str = "EXNESS",
    timeframe   : str = "H1",
    session     : str = "LONDON",
    htf_bias    : str = "BULLISH",
    trading_mode: str = "INTRADAY",
    account_type: str = "Standard",
) -> str:
    """Tengeneza Telegram message kamili kwa signal mpya."""
    dir_emoji  = "🟢" if direction.upper() == "BUY" else "🔴"
    pip_size   = get_pip_size(symbol)
    tp2_pips   = price_to_pips(symbol, abs(tp2 - entry)) if pip_size > 0 else 0
    tp3_pips   = price_to_pips(symbol, abs(tp3 - entry)) if pip_size > 0 else 0
    rr_val     = round(tp1_pips / sl_pips, 1) if sl_pips > 0 else 0.0
    reasons_str = " | ".join(reasons[:5]) if reasons else "AI Confluence"
    digits     = get_digits(symbol)
    now        = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M")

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
        TRADING_MODE = trading_mode,
        REASONS      = reasons_str,
        SCORE        = f"{score:.1f}",
        CONFIDENCE   = f"{confidence * 100:.1f}",
        HTF_BIAS     = htf_bias,
        DATETIME     = now,
    )


# ══════════════════════════════════════════════════════════════════════════════
# §38 ║ ENVIRONMENT VARIABLES GUIDE — Jinsi ya Kuweka Credentials
# ══════════════════════════════════════════════════════════════════════════════
#
#  NJIA SALAMA ZAIDI: Weka credentials kwa environment variables
#  Hizi zinaepuka kuacha passwords kwenye source code
#
#  Linux / macOS — weka kwenye ~/.bashrc au ~/.zshrc au ~/.profile:
#    export EXNESS_LOGIN="12345678"
#    export EXNESS_PASSWORD="nenosiri_lako_hapa"
#    export EXNESS_SERVER="Exness-MT5Real4"
#
#    export DERIV_MT5_LOGIN="87654321"
#    export DERIV_MT5_PASSWORD="nenosiri_la_deriv"
#    export DERIV_MT5_SERVER="Deriv-Server"
#    export DERIV_API_TOKEN="pat_xxxxxxxxxxxx"
#
#    export MT4_LOGIN="11223344"
#    export MT4_PASSWORD="nenosiri_mt4"
#    export MT4_SERVER="Exness-MT4Real4"
#
#    export TELEGRAM_BOT_TOKEN="1234567890:ABCdefGHIjklMNOpqrSTUvwxYZ"
#    export TELEGRAM_CHAT_ID="-1001234567890"
#    export TELEGRAM_BACKUP_CHAT_ID="-1009876543210"
#
#  Windows — Command Prompt (ya muda):
#    set EXNESS_LOGIN=12345678
#    set EXNESS_PASSWORD=nenosiri_lako
#
#  Windows — setx (ya kudumu):
#    setx EXNESS_LOGIN "12345678"
#    setx EXNESS_PASSWORD "nenosiri_lako"
#
#  Windows — PowerShell (ya muda):
#    $env:EXNESS_LOGIN = "12345678"
#
#  Windows — PowerShell (ya kudumu):
#    [System.Environment]::SetEnvironmentVariable("EXNESS_LOGIN","12345678","User")
#
#  Docker / docker-compose.yml:
#    environment:
#      EXNESS_LOGIN: "12345678"
#      EXNESS_PASSWORD: "nenosiri"
#      TELEGRAM_BOT_TOKEN: "1234567890:ABCdef..."
#
#  .env file (kwa python-dotenv):
#    pip install python-dotenv
#    Unda .env:
#      EXNESS_LOGIN=12345678
#      EXNESS_PASSWORD=nenosiri_lako
#    Kwenye main.py au config.py:
#      from dotenv import load_dotenv; load_dotenv()
#
# ══════════════════════════════════════════════════════════════════════════════

ENV_VARIABLES_GUIDE: Dict[str, Dict[str, str]] = {
    "EXNESS_LOGIN"              : {"required": "kama Exness enabled",     "example": "12345678"},
    "EXNESS_PASSWORD"           : {"required": "kama Exness enabled",     "example": "••••••••"},
    "EXNESS_SERVER"             : {"required": "kama Exness enabled",     "example": "Exness-MT5Real4"},
    "EXNESS_MT5_PATH"           : {"required": "hiari",                   "example": "C:\\...\\terminal64.exe"},
    "DERIV_MT5_LOGIN"           : {"required": "kama Deriv MT5 enabled",  "example": "87654321"},
    "DERIV_MT5_PASSWORD"        : {"required": "kama Deriv enabled",      "example": "••••••••"},
    "DERIV_MT5_SERVER"          : {"required": "kama Deriv enabled",      "example": "Deriv-Server"},
    "DERIV_API_TOKEN"           : {"required": "kwa synthetic WS",        "example": "pat_..."},
    "DERIV_APP_ID"              : {"required": "kwa synthetic WS",        "example": "1089"},
    "MT4_LOGIN"                 : {"required": "kama MT4 enabled",        "example": "11223344"},
    "MT4_PASSWORD"              : {"required": "kama MT4 enabled",        "example": "••••••••"},
    "MT4_SERVER"                : {"required": "kama MT4 enabled",        "example": "Exness-MT4Real4"},
    "MT4_PATH"                  : {"required": "hiari",                   "example": "C:\\...\\terminal.exe"},
    "TELEGRAM_BOT_TOKEN"        : {"required": "daima kwa Telegram",      "example": "1234567890:ABC..."},
    "TELEGRAM_CHAT_ID"          : {"required": "daima kwa Telegram",      "example": "-1001234567890"},
    "TELEGRAM_BACKUP_CHAT_ID"   : {"required": "hiari",                   "example": "-1009876543210"},
    "TELEGRAM_SIGNALS_CHAT_ID"  : {"required": "hiari",                   "example": "-1007654321098"},
    "NANOBOT_BASE_DIR"          : {"required": "hiari",                   "example": "/home/user/nanobot"},
    "NANOBOT_DEBUG"             : {"required": "hiari (debug mode)",      "example": "1"},
}


# ══════════════════════════════════════════════════════════════════════════════
# §39 ║ LEGACY COMPATIBILITY — Backward Compatible na Versions Za Zamani
# ══════════════════════════════════════════════════════════════════════════════
# Sehemu hii inasaidia faili za zamani (SIGNALS.py, LIQUIDITY.py,
# TRADE_EXECUTOR.py) ziendelee kufanya kazi bila mabadiliko.

# Legacy symbol lists
ALLOWED_SYMBOLS     : List[str]       = ALL_SYMBOL_NAMES
DEFAULT_SYMBOL      : str             = "XAUUSDm"
ENTRY_TIMEFRAME     : str             = DEFAULT_ENTRY_TF
HTF_TIMEFRAME       : str             = DEFAULT_HTF_TF
EXTRA_HTF_TIMEFRAME : str             = DEFAULT_EXTRA_HTF
FETCH_BARS          : int             = 800
HTF_FETCH_BARS      : int             = 400
BARS_CONFIG         : Dict[str, int]  = {tf: d["bars"] for tf, d in TIMEFRAME_CONFIG.items()}

# Legacy risk
RISK_PCT                : float       = RISK_CONFIG["RISK_PCT_PER_TRADE"]
LOT_SIZE                : Optional[float] = None
LAYER_LOTS              : List[float] = [0.01, 0.01, 0.02]
SL_ATR_MULT             : float       = 1.2
MIN_REWARD_RATIO        : float       = SIGNAL_CONFIG["MIN_RR_RATIO"]
MAX_REWARD_RATIO        : float       = 4.0
ABSOLUTE_MAX_LOT_PER_ORDER : float   = RISK_CONFIG["MAX_LOT_PER_ORDER"]
ABSOLUTE_MAX_OPEN_LOTS  : float       = RISK_CONFIG["MAX_TOTAL_LOT"]
MAX_OPEN_PER_SETUP      : int         = RISK_CONFIG["MAX_POSITIONS_PER_SYMBOL"]

# Legacy signal
CONFIDENCE_THRESHOLD    : float       = SIGNAL_CONFIG["MIN_CONFIDENCE"]
HTF_ALIGNMENT_MIN       : float       = 0.45
STRONG_CONFIDENCE       : float       = 0.70
WEAK_CONFIDENCE         : float       = 0.55
REVERSAL_RCM_THRESHOLD  : float       = 65.0

# Legacy indicators
ATR_PERIOD              : int         = INDICATOR_CONFIG["ATR"]["period"]
RSI_PERIOD              : int         = INDICATOR_CONFIG["RSI"]["period_fast"]
RSI_OVERBOUGHT          : float       = float(INDICATOR_CONFIG["RSI"]["overbought"])
RSI_OVERSOLD            : float       = float(INDICATOR_CONFIG["RSI"]["oversold"])
EMA_HTF_PERIOD          : int         = 50
SMA_HTF_PERIOD          : int         = 100
DEFAULT_LOOKBACK        : int         = 80
MIN_BARS_REQUIRED       : int         = SIGNAL_CONFIG["MIN_BARS_REQUIRED"]

# Legacy liquidity
VOLUME_PROFILE_BINS     : int         = 80
IMBALANCE_GRID_BINS     : int         = 50
SWEEP_WICK_THRESHOLD    : float       = 0.5
STOP_RUN_VOLUME_MULT    : float       = 1.5
ICEBERG_VOLUME_SPIKE    : float       = 2.0
OB_BODY_MULTIPLIER      : float       = float(SIGNAL_CONFIG["ICT_CONFIG"]["OB_BODY_MULT"])
FVG_MIN_GAP_ATR_MULT    : float       = float(SIGNAL_CONFIG["ICT_CONFIG"]["FVG_MIN_GAP_ATR_MULT"])
FVG_VISIT_LIMIT         : int         = SIGNAL_CONFIG["ICT_CONFIG"]["FVG_MAX_VISITS"]

# Legacy executor
MAGIC                   : int         = MAGIC_NUMBER_CONFIG["EXNESS_BASE"]
TRADE_COMMENT           : str         = f"NanoBot_AI_v{VERSION}"
CHECK_INTERVAL_SEC      : int         = 10
TRAILING_ATR_MULT       : float       = POSITION_CONFIG["TRAILING_ATR_MULT"]
KILL_ZONE_SESSIONS      : List[Tuple[int,int]] = [(7,10),(13,16),(8,17)]
ACCOUNT_CURRENCY        : str         = "USD"

# Legacy logging
LOG_DIR                 : str         = LOGS_DIR
LOG_FORMAT              : str         = LOGGING_CONFIG["FORMAT"]
LOG_LEVEL               : str         = LOGGING_CONFIG["LEVEL"]
LOG_TO_FILE             : bool        = LOGGING_CONFIG["LOG_TO_FILE"]
LOG_FILENAME            : str         = MAIN_LOG_FILE

# Legacy advanced
CONFIDENCE_TEMP         : float       = 6.0
REVERSAL_SL_MULT        : float       = 1.2
ABSORPTION_VOLUME_MULT  : float       = 1.5
DISPLACEMENT_PRICE_MULT : float       = 0.8
VOLATILITY_LOW_RATIO    : float       = 0.7
VOLATILITY_HIGH_RATIO   : float       = 1.3
MIN_CLUSTER_VOLUME_PCT  : float       = 0.1

# ══════════════════════════════════════════════════════════════════════════════
# §40 ║ FULL CONFIG DICT — Kwa Faili Zinazohitaji Dict Moja
# ══════════════════════════════════════════════════════════════════════════════

FULL_CONFIG: Dict[str, Any] = {
    "version"               : VERSION,
    "live_mode"             : LIVE_MODE,
    "paper_trading"         : PAPER_TRADING,
    "backtest_mode"         : BACKTEST_MODE,
    "debug_mode"            : DEBUG_MODE,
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
    "dashboard"             : DASHBOARD_CONFIG,
    "export"                : EXPORT_CONFIG,
    "bridge_health"         : BRIDGE_HEALTH_CONFIG,
    "filter_chain"          : FILTER_CHAIN,
    "executor"              : EXECUTOR_CONFIG,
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
    symbol   : str = None,
    entry_tf : str = None,
    htf_tf   : str = None,
) -> Dict[str, Any]:
    """
    Pata mipangilio iliyobinafsishwa kwa symbol na timeframe.
    Backward compatible na config.py ya zamani.
    """
    cfg = EXECUTOR_CONFIG.copy()
    if symbol:
        if symbol not in ALL_SYMBOLS:
            raise ValueError(f"Symbol '{symbol}' haipo kwenye ALL_SYMBOLS")
        cfg["SYMBOL"] = symbol
        sym_d = ALL_SYMBOLS[symbol]
        if sym_d.get("is_crypto") or sym_d.get("is_synthetic"):
            cfg["FETCH_BARS"] = max(1000, cfg["FETCH_BARS"])
    if entry_tf:
        if entry_tf not in VALID_TIMEFRAMES:
            raise ValueError(f"Timeframe '{entry_tf}' si sahihi. Chagua: {VALID_TIMEFRAMES}")
        cfg["ENTRY_TIMEFRAME"] = entry_tf
        cfg["FETCH_BARS"]      = BARS_CONFIG.get(entry_tf, 800)
    if htf_tf:
        if htf_tf not in VALID_TIMEFRAMES:
            raise ValueError(f"HTF Timeframe '{htf_tf}' si sahihi.")
        cfg["HTF_TIMEFRAME"]   = htf_tf
        cfg["HTF_FETCH_BARS"]  = BARS_CONFIG.get(htf_tf, 400)
    return cfg


# ══════════════════════════════════════════════════════════════════════════════
# §41 ║ VALIDATE CONFIG — Ukaguzi wa Mipangilio
# ══════════════════════════════════════════════════════════════════════════════

def validate_config() -> List[str]:
    """
    Angalia usahihi wa config.
    Rudisha orodha ya makosa (❌) na maonyo (⚠️).
    Tupu ikiwa hakuna tatizo lolote.
    """
    issues: List[str] = []
    active = get_active_accounts()

    # ── Angalia accounts ──────────────────────────────────────────────────────
    if not active:
        issues.append("❌ Hakuna account iliyowashwa! Weka ENABLED=True")

    for acct in active:
        label = get_account_label(acct)
        if acct.get("LOGIN", 0) == 0:
            issues.append(f"❌ {label}: LOGIN haijawekwa (iko 0)")
        if not acct.get("PASSWORD", ""):
            issues.append(f"❌ {label}: PASSWORD haijawekwa")
        if not acct.get("SERVER", ""):
            issues.append(f"❌ {label}: SERVER haijawekwa")
        if LIVE_MODE and acct.get("IS_DEMO", True):
            issues.append(
                f"⚠️  {label}: LIVE_MODE=True lakini IS_DEMO=True — "
                "utafanya biashara kwenye DEMO account"
            )
        if LIVE_MODE and not PAPER_TRADING and acct.get("LOGIN", 0) == 0:
            issues.append(f"❌ LIVE_MODE=True lakini {label} LOGIN ni 0")

    # ── Angalia Telegram ──────────────────────────────────────────────────────
    if TELEGRAM_CONFIG["ENABLED"]:
        if not TELEGRAM_CONFIG.get("BOT_TOKEN", ""):
            issues.append("❌ Telegram: BOT_TOKEN haijawekwa!")
        if not TELEGRAM_CONFIG.get("CHAT_ID", ""):
            issues.append("❌ Telegram: CHAT_ID haijawekwa!")

    # ── Angalia symbols ───────────────────────────────────────────────────────
    if len(ALL_SYMBOLS) == 0:
        issues.append("❌ ALL_SYMBOLS ni tupu!")

    for sym, info in ALL_SYMBOLS.items():
        if info.get("min_lot", 0) <= 0:
            issues.append(f"⚠️  {sym}: min_lot lazima iwe > 0")
        if info.get("max_lot", 0) <= info.get("min_lot", 0):
            issues.append(f"⚠️  {sym}: max_lot lazima iwe > min_lot")
        if info.get("pip_size", 0) <= 0:
            issues.append(f"⚠️  {sym}: pip_size lazima iwe > 0")

    # ── Angalia risk ──────────────────────────────────────────────────────────
    if RISK_CONFIG["RISK_PCT_PER_TRADE"] > 0.05:
        issues.append("⚠️  RISK_PCT_PER_TRADE > 5% — hatari sana!")
    if RISK_CONFIG["MAX_DAILY_LOSS_PCT"] > 0.15:
        issues.append("⚠️  MAX_DAILY_LOSS_PCT > 15% — hatari!")
    if RISK_CONFIG["MAX_TOTAL_DRAWDOWN_PCT"] > 0.30:
        issues.append("⚠️  MAX_TOTAL_DRAWDOWN_PCT > 30% — hatari sana!")

    # ── Angalia FXStreet ──────────────────────────────────────────────────────
    if FXSTREET_CONFIG["ENABLED"] and not FXSTREET_CONFIG.get("BASE_URL"):
        issues.append("❌ FXSTREET: BASE_URL haijawekwa")

    # ── Angalia ACCOUNT selector ──────────────────────────────────────────────
    if ACCOUNT not in (0, 1, 2):
        issues.append(f"❌ ACCOUNT={ACCOUNT} si sahihi. Tumia 0, 1, au 2")

    # ── Angalia directories ───────────────────────────────────────────────────
    for dname, dpath in [("LOGS", LOGS_DIR), ("DATA", DATA_DIR), ("STATE", STATE_DIR)]:
        if not os.path.isdir(dpath):
            issues.append(f"⚠️  Saraka {dname} ({dpath}) haipatikani — itaundwa")

    # ── Angalia signal weights ────────────────────────────────────────────────
    weights_sum = sum(SIGNAL_CONFIG["WEIGHTS"].values())
    if weights_sum != 100:
        issues.append(f"⚠️  Signal WEIGHTS jumla = {weights_sum} (lazima iwe 100)")

    return issues


# ══════════════════════════════════════════════════════════════════════════════
# §42 ║ STARTUP CHECKLIST — Ukaguzi Kamili wa Kuanzisha
# ══════════════════════════════════════════════════════════════════════════════

def startup_checklist() -> Tuple[bool, List[str]]:
    """
    Fanya startup checklist kamili.

    Returns:
        (all_ok: bool, messages: List[str])
        all_ok = True kama hakuna makosa, False kama kuna makosa.
    """
    issues   = validate_config()
    errors   = [i for i in issues if i.startswith("❌")]
    warnings = [i for i in issues if i.startswith("⚠️")]
    active   = get_active_accounts()

    msgs: List[str] = []
    msgs.append("=" * 72)
    msgs.append(f"  🤖 {ENGINE_NAME} — CONFIG v{VERSION}")
    msgs.append("=" * 72)

    # Mode
    msgs.append(f"\n🚦 MODE:")
    if LIVE_MODE and not PAPER_TRADING:
        msgs.append("  ⚡ LIVE MODE — PESA HALISI! Kuwa makini sana!")
    elif LIVE_MODE and PAPER_TRADING:
        msgs.append("  📄 Paper Trading (LIVE_MODE=True lakini PAPER_TRADING=True)")
    else:
        msgs.append("  🧪 Simulation / Demo Mode — SALAMA")

    # Account status
    msgs.append(f"\n📋 ACCOUNTS ({get_account_selector_label()}):")
    for a in active:
        label   = get_account_label(a)
        login   = a.get("LOGIN", 0)
        demo_s  = " [DEMO]" if a.get("IS_DEMO") else " [LIVE ⚠️]"
        creds_ok = login != 0 and bool(a.get("PASSWORD")) and bool(a.get("SERVER"))
        icon    = "✅" if creds_ok else "❌"
        msgs.append(f"  {icon} {label} — Login: {login}{demo_s}")

    # Symbol counts
    msgs.append(f"\n📊 SYMBOLS ({len(ALL_SYMBOLS)} total):")
    msgs.append(f"  ✅ Exness   : {len(EXNESS_SYMBOLS)} symbols")
    msgs.append(f"  ✅ Deriv    : {len(DERIV_SYMBOLS)} symbols")
    msgs.append(f"  ✅ Synthetic: {len(SYNTHETIC_SYMBOLS)} symbols")
    msgs.append(f"  ✅ Forex    : {len(FOREX_SYMBOLS)} symbols")
    msgs.append(f"  ✅ Crypto   : {len(CRYPTO_SYMBOLS)} symbols")
    msgs.append(f"  ✅ Indices  : {len(INDEX_SYMBOLS)} symbols")
    msgs.append(f"  ✅ Metals   : {len(METAL_SYMBOLS)} symbols")
    msgs.append(f"  ✅ Energy   : {len(ENERGY_SYMBOLS)} symbols")

    # Bridge ports
    msgs.append(f"\n🌉 BRIDGE PORTS (ZeroMQ):")
    msgs.append(f"  Exness MT5  : {ACCOUNT_1['BRIDGE_PORTS']}")
    msgs.append(f"  Deriv  MT5  : {ACCOUNT_2['BRIDGE_PORTS']}")
    msgs.append(f"  MT4 Universal: {ACCOUNT_3['BRIDGE_PORTS']}")

    # Telegram
    tg_token = bool(TELEGRAM_CONFIG.get("BOT_TOKEN"))
    tg_chat  = bool(TELEGRAM_CONFIG.get("CHAT_ID"))
    tg_ok    = TELEGRAM_CONFIG["ENABLED"] and tg_token and tg_chat
    tg_icon  = "✅" if tg_ok else ("⚠️" if TELEGRAM_CONFIG["ENABLED"] else "🔴")
    msgs.append(f"\n📱 TELEGRAM: {tg_icon} {'Configured' if tg_ok else 'Not fully configured'}")

    # FXStreet
    fx_ok = FXSTREET_CONFIG["ENABLED"]
    msgs.append(f"📰 FXSTREET: {'✅ Enabled' if fx_ok else '🔴 Disabled'}")

    # Risk summary
    msgs.append(f"\n⚠️  RISK MANAGEMENT:")
    msgs.append(f"  Risk/trade  : {RISK_CONFIG['RISK_PCT_PER_TRADE']*100:.1f}%")
    msgs.append(f"  Daily limit : {RISK_CONFIG['MAX_DAILY_LOSS_PCT']*100:.1f}%")
    msgs.append(f"  Weekly limit: {RISK_CONFIG['MAX_WEEKLY_LOSS_PCT']*100:.1f}%")
    msgs.append(f"  Max drawdown: {RISK_CONFIG['MAX_TOTAL_DRAWDOWN_PCT']*100:.1f}%")
    msgs.append(f"  Max positions: {RISK_CONFIG['MAX_TOTAL_POSITIONS']}")

    # Directories
    msgs.append(f"\n📁 DIRECTORIES:")
    msgs.append(f"  Base: {BASE_DIR}")
    msgs.append(f"  Logs: {LOGS_DIR}")
    msgs.append(f"  DB  : {DB_DIR}")

    # Errors and warnings
    if errors:
        msgs.append(f"\n❌ MAKOSA ({len(errors)}) — LAZIMA YASHUGHULIKIWE:")
        for e in errors:
            msgs.append(f"  {e}")
    if warnings:
        msgs.append(f"\n⚠️  MAONYO ({len(warnings)}):")
        for w in warnings:
            msgs.append(f"  {w}")

    all_ok = len(errors) == 0
    status = "✅ TAYARI KUANZA" if all_ok else f"❌ REKEBISHA MAKOSA {len(errors)} KWANZA"
    msgs.append(f"\n{'='*72}")
    msgs.append(f"  {status}")
    msgs.append(f"{'='*72}\n")

    return all_ok, msgs


def get_config_summary() -> Dict[str, Any]:
    """Pata muhtasari mfupi wa mipangilio kwa matumizi ya haraka."""
    active = get_active_accounts()
    return {
        "version"           : VERSION,
        "live_mode"         : LIVE_MODE,
        "paper_trading"     : PAPER_TRADING,
        "accounts_active"   : len(active),
        "account_selector"  : get_account_selector_label(),
        "symbols_total"     : len(ALL_SYMBOLS),
        "symbols_exness"    : len(EXNESS_SYMBOLS),
        "symbols_deriv"     : len(DERIV_SYMBOLS),
        "symbols_synthetic" : len(SYNTHETIC_SYMBOLS),
        "telegram_enabled"  : TELEGRAM_CONFIG["ENABLED"],
        "fxstreet_enabled"  : FXSTREET_CONFIG["ENABLED"],
        "risk_per_trade"    : f"{RISK_CONFIG['RISK_PCT_PER_TRADE']*100:.1f}%",
        "max_daily_loss"    : f"{RISK_CONFIG['MAX_DAILY_LOSS_PCT']*100:.1f}%",
        "min_confidence"    : SIGNAL_CONFIG["MIN_CONFIDENCE"],
        "min_rr"            : SIGNAL_CONFIG["MIN_RR_RATIO"],
        "base_dir"          : BASE_DIR,
    }


# ══════════════════════════════════════════════════════════════════════════════
# §43 ║ HELPER FUNCTIONS — Zana za Ziada
# ══════════════════════════════════════════════════════════════════════════════

def is_trading_allowed_now(
    symbol          : str,
    current_hour_utc: int,
    day_of_week     : int,
) -> bool:
    """
    Angalia kama biashara inaruhusiwa kwa symbol na wakati huu.

    Args:
        symbol           : Jina la symbol
        current_hour_utc : Saa ya sasa (UTC)
        day_of_week      : 0=Monday, 1=Tuesday, ..., 5=Saturday, 6=Sunday

    Returns:
        True kama biashara inaruhusiwa
    """
    # Wikendi
    if day_of_week in SESSION_CONFIG["WEEKEND_DAYS"]:
        return is_weekend_tradable(symbol)

    # Ijumaa — simama baada ya saa
    if day_of_week == 4:  # Friday
        if current_hour_utc >= SESSION_CONFIG["FRIDAY_NO_NEW_TRADES_AFTER_UTC"]:
            return False

    # Synthetic zinafanya kazi siku zote
    if is_synthetic_symbol(symbol):
        return True

    # Crypto zinafanya kazi siku zote
    if is_crypto_symbol(symbol):
        return True

    return True


def get_current_session(current_hour_utc: int) -> str:
    """Pata jina la session inayoendelea sasa hivi."""
    sessions = SESSION_CONFIG["SESSIONS"]
    # NY-London Overlap kwanza (priority kubwa)
    if 12 <= current_hour_utc < 16:
        return "NY_LONDON_OVL"
    if 7 <= current_hour_utc < 16:
        return "LONDON"
    if 12 <= current_hour_utc < 21:
        return "NEW_YORK"
    if 0 <= current_hour_utc < 9:
        return "TOKYO"
    if 21 <= current_hour_utc or current_hour_utc < 6:
        return "SYDNEY"
    return "OFF_PEAK"


def is_in_kill_zone(current_hour_utc: int, current_minute: int = 0) -> Tuple[bool, str]:
    """
    Angalia kama sasa ni wakati wa kill zone.

    Returns:
        (True/False, jina_la_kill_zone)
    """
    for name, kz in SESSION_CONFIG["KILL_ZONES"].items():
        sh, sm = kz["start"]
        eh, em = kz["end"]
        current_mins  = current_hour_utc * 60 + current_minute
        start_mins    = sh * 60 + sm
        end_mins      = eh * 60 + em
        if start_mins <= current_mins < end_mins:
            return True, name
    return False, ""


def print_lot_table(
    symbol          : str  = "XAUUSDm",
    balance         : float = 10000.0,
    sl_pips_list    : Optional[List[int]] = None,
) -> None:
    """Chapisha jedwali la lot sizes kwa risk percentages tofauti."""
    if sl_pips_list is None:
        sl_pips_list = [50, 100, 150, 200, 300, 500]
    risk_pcts = [0.005, 0.01, 0.02, 0.03]

    print(f"\n{'='*75}")
    print(f"  LOT TABLE: {symbol} | Balance: ${balance:,.0f}")
    print(f"{'='*75}")
    header = f"{'SL(pips)':>10}"
    for rp in risk_pcts:
        header += f"  Risk {rp*100:.1f}%"
    print(header)
    print("-" * 75)
    for sl_p in sl_pips_list:
        row = f"{sl_p:>10}"
        for rp in risk_pcts:
            lot = compute_lot_size_risk(balance, rp, sl_p, symbol)
            row += f"  {lot:>9.3f}"
        print(row)
    print(f"{'='*75}\n")


def print_all_symbols_by_category() -> None:
    """Chapisha symbols zote zimegawanywa kwa category na broker."""
    categories: Dict[str, List[str]] = {}
    for sym, data in ALL_SYMBOLS.items():
        cat = data.get("category", "other")
        categories.setdefault(cat, []).append(sym)

    print(f"\n{'='*72}")
    print(f"  ALL SYMBOLS ({len(ALL_SYMBOLS)} total)")
    print(f"{'='*72}")
    for cat in sorted(categories.keys()):
        syms = categories[cat]
        print(f"\n  [{cat.upper()}] ({len(syms)} symbols):")
        for s in sorted(syms):
            broker_mark = "E" if get_broker_for_symbol(s) == "EXNESS" else "D"
            info = ALL_SYMBOLS[s]
            print(f"    [{broker_mark}] {s:<38} pip={info['pip_size']}")
    print(f"\n  E=Exness | D=Deriv | Total={len(ALL_SYMBOLS)}")
    print(f"{'='*72}\n")


# ══════════════════════════════════════════════════════════════════════════════
# §44 ║ MAIN BLOCK — Endesha CONFIG.py Moja kwa Moja kwa Ukaguzi
# ══════════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    import sys
    args = sys.argv[1:]

    if not args or args[0] in ("check", "validate"):
        # Fanya startup checklist kamili
        ok, msgs = startup_checklist()
        for m in msgs:
            print(m)
        sys.exit(0 if ok else 1)

    elif args[0] == "symbols":
        # Onyesha symbols zote
        print_all_symbols_by_category()

    elif args[0] == "lots":
        # Onyesha jedwali la lot sizes
        sym = args[1] if len(args) > 1 else "XAUUSDm"
        bal = float(args[2]) if len(args) > 2 else 10000.0
        print_lot_table(sym, bal)

    elif args[0] == "summary":
        # Onyesha muhtasari
        s = get_config_summary()
        print(f"\n{'='*50}")
        print(f"  CONFIG SUMMARY — NanoBot AI v{VERSION}")
        print(f"{'='*50}")
        for k, v in s.items():
            print(f"  {k:<22} : {v}")
        print(f"{'='*50}\n")

    elif args[0] == "telegram_test":
        # Jaribu kutuma Telegram message
        msg = (
            f"🤖 <b>NanoBot AI v{VERSION} — CONFIG TEST</b>\n"
            f"✅ Telegram inafanya kazi!\n"
            f"📊 Symbols: {len(ALL_SYMBOLS)}\n"
            f"🏦 Accounts: {get_account_selector_label()}\n"
            f"⏰ {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M')} UTC"
        )
        result = send_telegram(msg)
        print(f"Telegram test: {'✅ Imefanikiwa' if result else '❌ Imeshindwa'}")
        if not result:
            print("Angalia: BOT_TOKEN na CHAT_ID zimewekwa vizuri?")

    elif args[0] == "compute_test":
        # Jaribu hesabu za msingi
        print(f"\n{'='*60}")
        print("  COMPUTE FUNCTIONS TEST")
        print(f"{'='*60}")
        tests = [
            ("XAUUSDm",  "BUY",  2650.0, 150, 2.0),
            ("EURUSDm",  "SELL", 1.0850,  80, 2.0),
            ("BTCUSDm",  "BUY",  65000.0, 500, 2.0),
            ("Volatility 75 Index", "BUY", 500.0, 400, 2.0),
        ]
        for sym, dir_, price, sl_p, rr in tests:
            lot   = compute_lot_size_risk(10000, 0.01, sl_p, sym)
            sltp  = compute_sl_tp(sym, price, dir_, sl_pips=sl_p, tp_rr=rr)
            pips  = price_to_pips(sym, abs(sltp["sl"] - price))
            print(f"  {sym:<28} {dir_:<4} lot={lot:.3f} SL={sltp['sl']} "
                  f"TP1={sltp['tp1']} ({pips:.0f}p)")
        print(f"{'='*60}\n")

    else:
        print(f"Amri isiyojulikana: {args[0]}")
        print("Amri zinazopatikana: check | symbols | lots | summary | telegram_test | compute_test")
        sys.exit(1)
