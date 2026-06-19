#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
================================================================================
CONFIG.PY — NANOBOT AI INSTITUTIONAL TRADING ENGINE v11.0.0
MIPANGILIO KAMILI YA MFUMO — MASTER CONFIGURATION FILE
================================================================================
Toleo       : 11.0.0 (Dual-Broker | AI-Powered | Telegram-Ready)
Mwandishi   : NanoBot AI Core Team
Tarehe      : 2025

MAELEZO — SWAHILI:
    Faili hili ndilo chanzo kikuu cha mipangilio yote ya NanoBot AI.
    FAILI ZOTE NYINGINE zinachukua mipangilio yake hapa tu.
    API keys, credentials, na tokens zote zipo hapa peke yake.

    Mfumo huu unasaidia:
      - Akaunti MBILI (Exness + Deriv) kila moja na swichi ya ON/OFF
      - Telegram bot yenye uwezo wa kutuma ripoti, alerts, na signals
      - Symbols 17 zilizogawanywa kwa brokers wao (Exness 7 + Deriv 10)
      - Lot sizing ya kisasa: min 0.001 hadi max 5.0
      - Trading modes 4: SCALPING, INTRADAY, SWING, LONG
      - Order types zote: BUY/SELL LIMIT na BUY/SELL STOP

DESCRIPTION — ENGLISH:
    This is the single source of truth for all NanoBot AI configurations.
    ALL other modules import exclusively from this file.
    API keys, credentials, and tokens live here only.

    Capabilities:
      - TWO broker accounts (Exness + Deriv) each with ON/OFF toggle
      - Telegram bot for signals, alerts, and trade reports
      - 17 symbols split by broker (Exness 7 + Deriv 10)
      - Dynamic lot sizing: min 0.001 to max 5.0
      - 4 trading modes: SCALPING, INTRADAY, SWING, LONG POSITION
      - All order types: BUY/SELL LIMIT and BUY/SELL STOP

BROKERS NA SYMBOLS:
    EXNESS (7 symbols):
        XAUUSDm   — Gold vs USD
        BTCUSDm   — Bitcoin vs USD
        USTECHm   — NASDAQ 100
        US30m     — Dow Jones
        EURUSDm   — Euro vs USD
        GBPUSDm   — GBP vs USD
        USDJPYm   — USD vs JPY

    DERIV (10 symbols):
        XAUUSD            — Gold vs USD
        BTCUSD            — Bitcoin vs USD
        USTECH            — NASDAQ 100
        US30              — Dow Jones
        EURUSD            — Euro vs USD
        GBPUSD            — GBP vs USD
        USDJPY            — USD vs JPY
        Volatility 75 Index  — Synthetic V75
        Volatility 90 Index  — Synthetic V90
        USOil             — US Crude Oil

ONYO MUHIMU:
    - ACCOUNT_1["ENABLED"] na ACCOUNT_2["ENABLED"] zinadhibiti kila akaunti
    - LIVE_MODE = False mpaka majaribio ya DEMO yakamilike
    - Badilisha credentials za akaunti halisi kabla ya kutumia
================================================================================
"""

from __future__ import annotations
import os
import math
import logging
from typing import Dict, Any, List, Tuple, Optional, Union
from datetime import datetime, timezone

# ==============================================================================
# SEHEMU 1: MFUMO WA UENDESHAJI — SYSTEM OPERATIONAL MODE
# ==============================================================================
#
# LIVE_MODE     = True  : Biashara halisi ya kweli kwa pesa halisi
# LIVE_MODE     = False : Demo / Backtest tu
# BACKTEST_MODE = True  : Fanya kazi ya kihistoria (haitumii API za wakati wa sasa)
# PAPER_TRADING = True  : Simulation ya biashara bila pesa halisi
# ==============================================================================

LIVE_MODE       : bool = False    # ONYO: Weka True TU baada ya demo kupita
BACKTEST_MODE   : bool = False    # True = tumia data ya kihistoria
PAPER_TRADING   : bool = True     # True = simulation

# Toleo na taarifa za mfumo
VERSION         : str = "11.0.0"
ENGINE_NAME     : str = "NanoBot AI Dual-Broker Institutional Engine"
BUILD_DATE      : str = "2025"
AUTHOR          : str = "NanoBot AI Core Team"

# ==============================================================================
# SEHEMU 2: NJIA ZA FAILI NA SARAKA — FILE PATHS & DIRECTORIES
# ==============================================================================

BASE_DIR    : str = os.path.dirname(os.path.abspath(__file__))
LOGS_DIR    : str = os.path.join(BASE_DIR, "logs")
DATA_DIR    : str = os.path.join(BASE_DIR, "data")
MODELS_DIR  : str = os.path.join(BASE_DIR, "models")
STATE_DIR   : str = os.path.join(BASE_DIR, "state")
EXPORTS_DIR : str = os.path.join(BASE_DIR, "exports")
REPORTS_DIR : str = os.path.join(BASE_DIR, "reports")
CACHE_DIR   : str = os.path.join(BASE_DIR, "cache")

# Unda saraka zote zinazohitajika moja kwa moja
for _directory in [LOGS_DIR, DATA_DIR, MODELS_DIR, STATE_DIR,
                   EXPORTS_DIR, REPORTS_DIR, CACHE_DIR]:
    os.makedirs(_directory, exist_ok=True)

# Faili maalum za mfumo
STATE_FILE          : str = os.path.join(STATE_DIR, "bot_state.json")
TRADE_LOG_FILE      : str = os.path.join(LOGS_DIR,  "trades.csv")
PERFORMANCE_FILE    : str = os.path.join(DATA_DIR,  "performance.json")
SIGNAL_HISTORY_FILE : str = os.path.join(DATA_DIR,  "signal_history.json")
ERROR_LOG_FILE      : str = os.path.join(LOGS_DIR,  "errors.log")

# ==============================================================================
# SEHEMU 3: API KEYS NA CREDENTIALS — CHANZO KIKUU (CENTRALIZED)
# ==============================================================================
# MUHIMU: API keys ZOTE zipo hapa peke yake.
# Faili zingine HAZIWEZI kuwa na API keys — zinachukua toka hapa tu.
# Badilisha maneno kama "YOUR_..." kwa keys halisi zako.
# ==============================================================================

class API_KEYS:
    """Chanzo kikuu cha API keys zote za mfumo."""

    # ── Alpha Vantage (Forex, Stocks, Commodities) ───────────────────────────
    ALPHA_VANTAGE       : str = os.getenv("ALPHA_VANTAGE_KEY",  "YOUR_ALPHA_VANTAGE_KEY_HERE")

    # ── CoinGecko (Crypto prices — free tier inafanya kazi bila key) ─────────
    COINGECKO           : str = os.getenv("COINGECKO_KEY",      "")

    # ── Open Exchange Rates (Forex backup rates) ──────────────────────────────
    OPEN_EXCHANGE       : str = os.getenv("OPENEXCHANGE_KEY",   "YOUR_OPENEXCHANGE_KEY_HERE")

    # ── NewsAPI (Habari za soko) ───────────────────────────────────────────────
    NEWS_API            : str = os.getenv("NEWS_API_KEY",       "YOUR_NEWSAPI_KEY_HERE")

    # ── Deriv API Token (kwa WebSocket connection ya Deriv) ───────────────────
    DERIV_API_TOKEN     : str = os.getenv(
        "DERIV_API_TOKEN",
        "YOUR_DERIV_API_TOKEN_HERE"
    )
    DERIV_APP_ID        : str = os.getenv("DERIV_APP_ID",       "1089")
    DERIV_WS_URL        : str = "wss://ws.binaryws.com/websockets/v3"
    DERIV_REST_URL      : str = "https://api.deriv.com"

    # ── Telegram Bot (Token ya bot yako iliyoundwa kwa BotFather) ─────────────
    TELEGRAM_BOT_TOKEN  : str = os.getenv(
        "TELEGRAM_BOT_TOKEN",
        "YOUR_TELEGRAM_BOT_TOKEN_HERE"
    )
    TELEGRAM_CHAT_ID    : str = os.getenv(
        "TELEGRAM_CHAT_ID",
        "YOUR_TELEGRAM_CHAT_ID_HERE"
    )
    # Chat ID ya group (kama unatuma kwa group) — weka "" kama hutumii group
    TELEGRAM_GROUP_ID   : str = os.getenv("TELEGRAM_GROUP_ID", "")

    # ── Exness MetaTrader 5 (zitumika na ACCOUNT_1 hapa chini) ───────────────
    # Keys hizi zimetunzwa hapa kwa usalama — ACCOUNT_1 inazirejelea
    EXNESS_MT5_SERVER   : str = os.getenv("EXNESS_MT5_SERVER", "Exness-MT5Real4")

    # ── Deriv MetaTrader 5 (zitumika na ACCOUNT_2 hapa chini) ────────────────
    DERIV_MT5_SERVER    : str = os.getenv("DERIV_MT5_SERVER",  "Deriv-Server")

    # ── Twelve Data (backup data source) ──────────────────────────────────────
    TWELVE_DATA         : str = os.getenv("TWELVE_DATA_KEY",   "")

    # ── Polygon.io (US market data backup) ────────────────────────────────────
    POLYGON             : str = os.getenv("POLYGON_KEY",       "")

    # ── FCS API (Forex backup) ────────────────────────────────────────────────
    FCS_API             : str = os.getenv("FCS_API_KEY",        "")

# ==============================================================================
# SEHEMU 4: AKAUNTI YA KWANZA — EXNESS (BROKER 1)
# ==============================================================================
# Exness: broker wa Forex na Indices — symbols zake zina "m" mwishoni
# Mfano: XAUUSDm, BTCUSDm, USTECHm, US30m, EURUSDm, GBPUSDm, USDJPYm
# ==============================================================================

ACCOUNT_1: Dict[str, Any] = {
    # ── Udhibiti wa Akaunti (ON/OFF switch) ───────────────────────────────────
    "ENABLED"           : True,             # True = ON | False = OFF
    "NAME"              : "Exness_Account",
    "BROKER"            : "Exness",
    "ACCOUNT_TYPE"      : "MT5",            # MetaTrader 5

    # ── Credentials za Akaunti ────────────────────────────────────────────────
    # Weka nambari ya akaunti yako ya Exness MT5 hapa
    "LOGIN"             : int(os.getenv("EXNESS_LOGIN",    "YOUR_EXNESS_LOGIN_NUMBER")),
    # Weka nenosiri lako la Exness MT5 hapa
    "PASSWORD"          : os.getenv("EXNESS_PASSWORD",     "YOUR_EXNESS_PASSWORD"),
    # Server ya Exness — tazama kwenye platform yako ya MT5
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
    "MAX_POSITIONS_TOTAL" : 21,            # 3 per symbol × 7 symbols = 21
    "MAX_POSITIONS_PER_SYMBOL": 3,

    # ── Kikomo cha Hatari kwa Akaunti Hii ─────────────────────────────────────
    "MAX_DAILY_LOSS_PCT"  : 0.05,          # 5% hasara ya siku → simama
    "MAX_TOTAL_DRAWDOWN"  : 0.20,          # 20% drawdown → simama kabisa
    "DAILY_PROFIT_TARGET" : 0.05,          # 5% faida ya siku

    # ── Notes ─────────────────────────────────────────────────────────────────
    "NOTES"             : "Exness MT5 — Forex, Indices, Crypto symbols zenye m",
}

# ==============================================================================
# SEHEMU 5: AKAUNTI YA PILI — DERIV (BROKER 2)
# ==============================================================================
# Deriv: broker wa Synthetic Indices na Forex
# Symbols: XAUUSD, BTCUSD, USTECH, US30, EURUSD, GBPUSD, USDJPY,
#          Volatility 75 Index, Volatility 90 Index, USOil
# ==============================================================================

ACCOUNT_2: Dict[str, Any] = {
    # ── Udhibiti wa Akaunti (ON/OFF switch) ───────────────────────────────────
    "ENABLED"           : True,             # True = ON | False = OFF
    "NAME"              : "Deriv_Account",
    "BROKER"            : "Deriv",
    "ACCOUNT_TYPE"      : "MT5",            # MetaTrader 5

    # ── Credentials za Akaunti ────────────────────────────────────────────────
    # Weka nambari ya akaunti yako ya Deriv MT5 hapa
    "LOGIN"             : int(os.getenv("DERIV_LOGIN",     "YOUR_DERIV_LOGIN_NUMBER")),
    # Weka nenosiri lako la Deriv MT5 hapa
    "PASSWORD"          : os.getenv("DERIV_PASSWORD",      "YOUR_DERIV_PASSWORD"),
    # Server ya Deriv — tazama kwenye platform yako ya MT5
    "SERVER"            : API_KEYS.DERIV_MT5_SERVER,

    # ── API Token ya Deriv WebSocket ──────────────────────────────────────────
    "API_TOKEN"         : API_KEYS.DERIV_API_TOKEN,
    "APP_ID"            : API_KEYS.DERIV_APP_ID,
    "WS_URL"            : API_KEYS.DERIV_WS_URL,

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
    "MAX_POSITIONS_TOTAL"     : 30,         # 3 per symbol × 10 symbols = 30
    "MAX_POSITIONS_PER_SYMBOL": 3,

    # ── Kikomo cha Hatari kwa Akaunti Hii ─────────────────────────────────────
    "MAX_DAILY_LOSS_PCT"  : 0.05,
    "MAX_TOTAL_DRAWDOWN"  : 0.20,
    "DAILY_PROFIT_TARGET" : 0.05,

    # ── Deriv WebSocket Symbol Mapping ────────────────────────────────────────
    "WS_SYMBOL_MAP"     : {
        "Volatility 75 Index" : "R_75",
        "Volatility 90 Index" : "R_90",
        "XAUUSD"              : "frxXAUUSD",
        "BTCUSD"              : "cryBTCUSD",
        "EURUSD"              : "frxEURUSD",
        "GBPUSD"              : "frxGBPUSD",
        "USDJPY"              : "frxUSDJPY",
        "USTECH"              : "OTC_NDX",
        "US30"                : "OTC_DJI",
        "USOil"               : "OTC_USOIL",
    },

    # ── Notes ─────────────────────────────────────────────────────────────────
    "NOTES"             : "Deriv MT5 — Synthetic Indices, Forex, Commodities",
}

# ==============================================================================
# SEHEMU 6: TELEGRAM CONFIGURATION
# ==============================================================================
# Telegram bot inatuma alerts, signals, na ripoti za biashara kwa simu yako.
# Fuata hatua hizi ili kupata tokens:
#   1. Nenda Telegram, tafuta @BotFather
#   2. Andika /newbot na fuata maelekezo
#   3. Nakili token uliyopewa, weka kwenye API_KEYS.TELEGRAM_BOT_TOKEN
#   4. Tafuta @userinfobot ili kupata CHAT_ID yako
#   5. Weka CHAT_ID kwenye API_KEYS.TELEGRAM_CHAT_ID
# ==============================================================================

TELEGRAM_CONFIG: Dict[str, Any] = {
    # ── Swichi Kuu (ON/OFF) ───────────────────────────────────────────────────
    "ENABLED"               : False,        # True = Tuma messages | False = Kimya

    # ── Credentials (zinatoka API_KEYS tu) ────────────────────────────────────
    "BOT_TOKEN"             : API_KEYS.TELEGRAM_BOT_TOKEN,
    "CHAT_ID"               : API_KEYS.TELEGRAM_CHAT_ID,
    "GROUP_ID"              : API_KEYS.TELEGRAM_GROUP_ID,

    # ── Aina za Messages (kila aina inaweza kuwashwa au kuzimwa) ──────────────
    "SEND_TRADE_SIGNALS"    : True,         # Signals mpya za biashara
    "SEND_TRADE_OPEN"       : True,         # Biashara imefunguliwa
    "SEND_TRADE_CLOSE"      : True,         # Biashara imefungwa
    "SEND_TRADE_MODIFY"     : True,         # SL/TP imebadilishwa
    "SEND_DAILY_REPORT"     : True,         # Ripoti ya kila siku
    "SEND_WEEKLY_REPORT"    : True,         # Ripoti ya kila wiki
    "SEND_RISK_ALERTS"      : True,         # Tahadhari za hatari
    "SEND_DRAWDOWN_ALERTS"  : True,         # Drawdown alerts
    "SEND_NEWS_ALERTS"      : True,         # Habari muhimu za soko
    "SEND_SESSION_START"    : False,        # Mwanzo wa session
    "SEND_ERROR_ALERTS"     : True,         # Makosa ya mfumo
    "SEND_HEARTBEAT"        : False,        # Ping ya maisha (kila saa)

    # ── Mipangilio ya Kutuma ──────────────────────────────────────────────────
    "TIMEOUT_SEC"           : 10,
    "RETRY_MAX"             : 3,
    "RETRY_DELAY_SEC"       : 2.0,
    "RATE_LIMIT_PER_MIN"    : 20,           # Telegram inaruhusu 30/sec, tumia kidogo
    "MAX_MESSAGE_LENGTH"    : 4096,         # Kikomo cha Telegram

    # ── Viwango vya Alert (punguza spam) ──────────────────────────────────────
    "MIN_CONFIDENCE_TO_ALERT" : 0.60,       # Tuma signal kama confidence >= 60%
    "DRAWDOWN_ALERT_THRESHOLD": 0.05,       # Tuma alert kama drawdown >= 5%
    "PROFIT_ALERT_THRESHOLD"  : 0.03,       # Tuma alert kama faida >= 3%

    # ── Format ya Messages ────────────────────────────────────────────────────
    "USE_MARKDOWN"          : True,
    "USE_EMOJIS"            : True,
    "PARSE_MODE"            : "Markdown",

    # ── Ratiba ya Ripoti ──────────────────────────────────────────────────────
    "DAILY_REPORT_HOUR_UTC" : 21,           # Tuma ripoti saa 21:00 UTC (usiku)
    "WEEKLY_REPORT_DAY"     : 6,            # 6 = Jumamosi (0=Jumatatu...6=Jumamosi)
    "HEARTBEAT_INTERVAL_MIN": 60,           # Ping kila dakika 60

    # ── API URL (usibadilishe) ────────────────────────────────────────────────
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
        "🤖 Akaunti 1 (Exness): `{acc1_status}`\n"
        "🤖 Akaunti 2 (Deriv) : `{acc2_status}`\n"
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
        "Exness: `{acc1}` | Deriv: `{acc2}`"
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
        "─────────────────────────\n"
        "⏸️ _Epuka biashara dakika {no_trade_mins} kabla na baada_"
    ),
}

# ==============================================================================
# SEHEMU 7: API CONFIGURATION — MIPANGILIO YA VYANZO VYA DATA
# ==============================================================================

API_CONFIG: Dict[str, Any] = {

    # ── Alpha Vantage ──────────────────────────────────────────────────────────
    "alpha_vantage": {
        "enabled"           : True,
        "api_key"           : API_KEYS.ALPHA_VANTAGE,
        "base_url"          : "https://www.alphavantage.co/query",
        "rate_limit_rpm"    : 5,
        "timeout_sec"       : 12,
        "retry_max"         : 3,
        "retry_delay"       : 2.0,
        "endpoints": {
            "forex_realtime"  : "CURRENCY_EXCHANGE_RATE",
            "forex_intraday"  : "FX_INTRADAY",
            "forex_daily"     : "FX_DAILY",
            "forex_weekly"    : "FX_WEEKLY",
            "global_quote"    : "GLOBAL_QUOTE",
            "commodity"       : "COMMODITY_MONTHLY",
            "rsi"             : "RSI",
            "macd"            : "MACD",
            "bbands"          : "BBANDS",
            "atr"             : "ATR",
            "adx"             : "ADX",
            "ema"             : "EMA",
        },
    },

    # ── CoinGecko ─────────────────────────────────────────────────────────────
    "coingecko": {
        "enabled"           : True,
        "api_key"           : API_KEYS.COINGECKO,
        "base_url"          : "https://api.coingecko.com/api/v3",
        "rate_limit_rpm"    : 10,
        "timeout_sec"       : 10,
        "retry_max"         : 3,
        "retry_delay"       : 3.0,
        "endpoints": {
            "price"           : "/simple/price",
            "market"          : "/coins/markets",
            "historical"      : "/coins/{id}/market_chart",
            "ohlc"            : "/coins/{id}/ohlc",
            "global"          : "/global",
            "trending"        : "/search/trending",
        },
        "symbol_map": {
            "BTCUSD"   : "bitcoin",
            "BTCUSDm"  : "bitcoin",
            "ETHUSD"   : "ethereum",
        },
    },

    # ── yfinance ──────────────────────────────────────────────────────────────
    "yfinance": {
        "enabled"           : True,
        "timeout_sec"       : 15,
        "retry_max"         : 3,
        "retry_delay"       : 1.0,
        "auto_adjust"       : True,
        "valid_intervals"   : [
            "1m", "2m", "5m", "15m", "30m",
            "60m", "90m", "1h", "4h",
            "1d", "5d", "1wk", "1mo", "3mo"
        ],
    },

    # ── Deriv WebSocket API ────────────────────────────────────────────────────
    "deriv": {
        "enabled"           : True,
        "api_key"           : API_KEYS.DERIV_API_TOKEN,
        "app_id"            : API_KEYS.DERIV_APP_ID,
        "ws_url"            : API_KEYS.DERIV_WS_URL,
        "rest_url"          : API_KEYS.DERIV_REST_URL,
        "timeout_sec"       : 15,
        "retry_max"         : 5,
        "retry_delay"       : 2.0,
        "ping_interval"     : 30,
        "synthetic_symbols" : {
            "Volatility 75 Index" : "R_75",
            "Volatility 90 Index" : "R_90",
            "Volatility 10 Index" : "R_10",
            "Volatility 25 Index" : "R_25",
            "Volatility 50 Index" : "R_50",
            "Volatility 100 Index": "R_100",
            "Crash 500 Index"     : "CRASH500",
            "Boom 500 Index"      : "BOOM500",
            "Step Index"          : "STPIDX",
        },
    },

    # ── Open Exchange Rates ────────────────────────────────────────────────────
    "openexchange": {
        "enabled"           : True,
        "api_key"           : API_KEYS.OPEN_EXCHANGE,
        "base_url"          : "https://openexchangerates.org/api",
        "rate_limit_rpm"    : 10,
        "timeout_sec"       : 10,
    },

    # ── NewsAPI ───────────────────────────────────────────────────────────────
    "newsapi": {
        "enabled"           : True,
        "api_key"           : API_KEYS.NEWS_API,
        "base_url"          : "https://newsapi.org/v2",
        "rate_limit_rpm"    : 10,
        "timeout_sec"       : 10,
        "keywords"          : [
            "forex", "gold", "bitcoin", "nasdaq", "dow jones",
            "federal reserve", "ECB", "BOE", "BOJ", "inflation",
            "interest rate", "FOMC", "NFP", "CPI", "GDP",
            "oil price", "crude oil", "OPEC",
        ],
    },

    # ── Twelve Data (backup) ───────────────────────────────────────────────────
    "twelve_data": {
        "enabled"           : False,
        "api_key"           : API_KEYS.TWELVE_DATA,
        "base_url"          : "https://api.twelvedata.com",
        "rate_limit_rpm"    : 8,
        "timeout_sec"       : 10,
    },

    # ── Cache Settings ─────────────────────────────────────────────────────────
    "cache": {
        "enabled"           : True,
        "price_ttl_sec"     : 5,
        "analysis_ttl_sec"  : 60,
        "daily_ttl_sec"     : 3600,
        "news_ttl_sec"      : 900,
        "spread_ttl_sec"    : 10,
        "cache_dir"         : CACHE_DIR,
    },
}

# ==============================================================================
# SEHEMU 8: SYMBOL REGISTRY — EXNESS SYMBOLS (7 SYMBOLS)
# ==============================================================================
# Kila symbol ina mipangilio yake kamili:
# - Taarifa za bei (pip size, contract size, pip value)
# - Lot sizing (min 0.001, max 5.0)
# - SL/TP defaults
# - Sessions zinazofaa
# - Volatility profile
# ==============================================================================

EXNESS_SYMBOLS: Dict[str, Dict[str, Any]] = {

    # ── GOLD (Exness) ──────────────────────────────────────────────────────────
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
        "news_keywords"         : ["gold", "XAU", "precious metals", "safe haven"],
        "trading_modes_allowed" : ["SCALPING", "INTRADAY", "SWING", "LONG"],
        "scalp_min_pips"        : 8,
        "intraday_min_pips"     : 50,
        "swing_min_pips"        : 150,
        "long_min_pips"         : 300,
    },

    # ── BITCOIN (Exness) ───────────────────────────────────────────────────────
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

    # ── NASDAQ 100 / USTECH (Exness) ──────────────────────────────────────────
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
        "news_keywords"         : ["nasdaq", "tech stocks", "FAANG", "US market"],
        "trading_modes_allowed" : ["INTRADAY", "SWING", "LONG"],
        "scalp_min_pips"        : 20,
        "intraday_min_pips"     : 100,
        "swing_min_pips"        : 300,
        "long_min_pips"         : 500,
    },

    # ── DOW JONES / US30 (Exness) ─────────────────────────────────────────────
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

    # ── EURUSD (Exness) ────────────────────────────────────────────────────────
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

    # ── GBPUSD (Exness) ────────────────────────────────────────────────────────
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

    # ── USDJPY (Exness) ────────────────────────────────────────────────────────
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
        "pip_value_per_lot"     : 6.85,     # Approximate — inabadilika na rate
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
# SEHEMU 9: SYMBOL REGISTRY — DERIV SYMBOLS (10 SYMBOLS)
# ==============================================================================

DERIV_SYMBOLS: Dict[str, Dict[str, Any]] = {

    # ── GOLD (Deriv) ──────────────────────────────────────────────────────────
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

    # ── BITCOIN (Deriv) ───────────────────────────────────────────────────────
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

    # ── NASDAQ 100 / USTECH (Deriv) ───────────────────────────────────────────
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

    # ── DOW JONES / US30 (Deriv) ──────────────────────────────────────────────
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

    # ── EURUSD (Deriv) ────────────────────────────────────────────────────────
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

    # ── GBPUSD (Deriv) ────────────────────────────────────────────────────────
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

    # ── USDJPY (Deriv) ────────────────────────────────────────────────────────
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

    # ── VOLATILITY 75 INDEX (Deriv Synthetic) ─────────────────────────────────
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

    # ── VOLATILITY 90 INDEX (Deriv Synthetic) ─────────────────────────────────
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

    # ── US OIL (Deriv) ────────────────────────────────────────────────────────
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
# SEHEMU 10: SYMBOL REGISTRIES ZILIZOUNGANISHWA
# ==============================================================================

# Symbols zote za Exness peke yake
EXNESS_SYMBOL_LIST  : List[str] = list(EXNESS_SYMBOLS.keys())

# Symbols zote za Deriv peke yake
DERIV_SYMBOL_LIST   : List[str] = list(DERIV_SYMBOLS.keys())

# Symbols zote kwa pamoja (itumike kwa uchambuzi wa jumla)
ALL_SYMBOLS: Dict[str, Dict[str, Any]] = {
    **EXNESS_SYMBOLS,
    **DERIV_SYMBOLS,
}

# Orodha ya majina yote
ALL_SYMBOL_NAMES: List[str] = list(ALL_SYMBOLS.keys())

# Ramani ya broker kwa symbol (symbol → broker)
SYMBOL_TO_BROKER: Dict[str, str] = {
    **{sym: "EXNESS" for sym in EXNESS_SYMBOL_LIST},
    **{sym: "DERIV"  for sym in DERIV_SYMBOL_LIST},
}

# Ramani ya symbol kwa akaunti (symbol → account key)
SYMBOL_TO_ACCOUNT: Dict[str, str] = {
    **{sym: "ACCOUNT_1" for sym in EXNESS_SYMBOL_LIST},
    **{sym: "ACCOUNT_2" for sym in DERIV_SYMBOL_LIST},
}

# Ramani ya symbol zinazofanana kati ya brokers
CROSS_BROKER_PAIRS: Dict[str, str] = {
    "XAUUSDm"   : "XAUUSD",
    "BTCUSDm"   : "BTCUSD",
    "USTECHm"   : "USTECH",
    "US30m"     : "US30",
    "EURUSDm"   : "EURUSD",
    "GBPUSDm"   : "GBPUSD",
    "USDJPYm"   : "USDJPY",
}

# yfinance tickers kwa kila symbol
YFINANCE_TICKERS: Dict[str, str] = {
    sym: data.get("yfinance_ticker", "")
    for sym, data in ALL_SYMBOLS.items()
    if data.get("yfinance_ticker")
}

# ==============================================================================
# SEHEMU 11: LOT SIZING CONFIGURATION (MIN 0.001 — MAX 5.0)
# ==============================================================================
# Mfumo wa AI wa kuhesabu lot size unafanya kazi kama ifuatavyo:
#   1. Chagua balance tier inayofaa
#   2. Hesabu risk amount (balance × risk_pct)
#   3. Gawanya kwa (sl_pips × pip_value)
#   4. Rekebisha kwa confidence, volatility, session, streak, drawdown
#   5. Clamp ndani ya min/max ya symbol (0.001 hadi 5.0)
# ==============================================================================

LOT_CONFIG: Dict[str, Any] = {

    # ── Vikomo vya Kimsingi (Global Defaults) ─────────────────────────────────
    "GLOBAL_MIN_LOT"            : 0.001,    # Lot ndogo kabisa kwa mfumo wote
    "GLOBAL_MAX_LOT"            : 5.0,      # Lot kubwa kabisa kwa mfumo wote
    "GLOBAL_LOT_STEP"           : 0.001,    # Hatua ndogo ya lot
    "LOT_DECIMAL_PLACES"        : 3,        # Nambari za desimali za lot

    # ── Risk Percentages (kwa kila trade) ─────────────────────────────────────
    "BASE_RISK_PCT"             : 0.01,     # 1% ya balance kwa kila biashara
    "MIN_RISK_PCT"              : 0.003,    # 0.3% ndogo kabisa
    "MAX_RISK_PCT_PER_TRADE"    : 0.02,     # 2% kubwa kabisa kwa trade moja
    "MAX_TOTAL_EXPOSURE_PCT"    : 0.06,     # 6% ya exposure ya jumla

    # ── AI Scaling Factors ────────────────────────────────────────────────────
    "AI_SCALING_FACTORS": {

        # Balance tiers → risk percentage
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

        # Confidence multipliers
        "confidence_multipliers": {
            "extreme"   : 1.35,     # Confidence > 0.85
            "high"      : 1.15,     # Confidence 0.75-0.85
            "medium"    : 1.00,     # Confidence 0.60-0.75
            "low"       : 0.70,     # Confidence 0.45-0.60
            "minimal"   : 0.45,     # Confidence < 0.45 — karibu usifungue
        },

        # Volatility multipliers
        "volatility_multipliers": {
            "extremely_low" : 1.25,
            "low"           : 1.10,
            "normal"        : 1.00,
            "elevated"      : 0.85,
            "high"          : 0.65,
            "extreme"       : 0.45,
        },

        # Session multipliers
        "session_multipliers": {
            "OVERLAP"   : 1.10,
            "LONDON"    : 1.00,
            "NEW_YORK"  : 1.00,
            "ASIA"      : 0.75,
            "OFF_PEAK"  : 0.55,
            "ALL"       : 1.00,
        },

        # Streak multipliers (consecutive wins/losses)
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

        # Trading mode multipliers
        "mode_multipliers": {
            "SCALPING"  : 0.70,     # Scalping — lots ndogo (biashara nyingi)
            "INTRADAY"  : 1.00,     # Intraday — lots za kawaida
            "SWING"     : 1.20,     # Swing — lots kubwa kidogo (SL kubwa)
            "LONG"      : 1.40,     # Long position — lots kubwa (conviction kubwa)
        },

        # Drawdown reduction
        "drawdown_reduction": {
            "dd_5pct"   : 0.80,
            "dd_10pct"  : 0.60,
            "dd_15pct"  : 0.40,
            "dd_20pct"  : 0.20,
            "dd_25pct"  : 0.10,     # Karibu kusimama kabisa
        },

        # Profit reinvestment
        "reinvest_profit_pct"   : 0.50,     # Reinvest 50% ya profit
    },

    # ── Symbol-Specific Lot Overrides ─────────────────────────────────────────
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

    # ── Ulinzi wa Margin ──────────────────────────────────────────────────────
    "NEVER_EXCEED_MARGIN_CALL"  : True,
    "MARGIN_SAFETY_BUFFER_PCT"  : 0.30,
    "MAX_EXPOSURE_TO_EQUITY_PCT": 0.80,
}

# ==============================================================================
# SEHEMU 12: RISK MANAGEMENT KAMILI
# ==============================================================================

RISK_CONFIG: Dict[str, Any] = {

    # ── Drawdown Limits ────────────────────────────────────────────────────────
    "MAX_DAILY_LOSS_PCT"        : 0.05,     # 5% hasara leo → simama
    "MAX_WEEKLY_LOSS_PCT"       : 0.10,     # 10% wiki
    "MAX_MONTHLY_LOSS_PCT"      : 0.18,     # 18% mwezi
    "MAX_CONSECUTIVE_LOSSES"    : 4,        # Hasara 4 mfululizo → simama
    "TRAILING_DRAWDOWN_PCT"     : 0.10,     # 10% toka peak → simama
    "CLOSE_ALL_ON_TRAILING_DD"  : True,

    # ── Emergency Protection ───────────────────────────────────────────────────
    "EMERGENCY_STOP"            : False,
    "EMERGENCY_DRAWDOWN_PCT"    : 0.20,     # 20% → funga kila kitu
    "EMERGENCY_NOTIFY_TELEGRAM" : True,

    # ── Profit Targets ────────────────────────────────────────────────────────
    "DAILY_PROFIT_TARGET_PCT"   : 0.05,     # 5% faida leo
    "WEEKLY_PROFIT_TARGET_PCT"  : 0.15,
    "STOP_TRADING_AFTER_TARGET" : False,    # Endelea baada ya target

    # ── Anti-Martingale ───────────────────────────────────────────────────────
    "ANTI_MARTINGALE"           : True,
    "ANTI_MARTINGALE_FACTOR"    : 0.80,

    # ── SL/TP Management ──────────────────────────────────────────────────────
    "DEFAULT_RR_RATIO"          : 2.0,
    "MIN_RR_RATIO"              : 1.5,
    "MAX_RR_RATIO"              : 5.0,
    "SL_ATR_MULTIPLIER"         : 1.0,
    "TP_ATR_MULTIPLIER"         : 2.0,
    "BREAKEVEN_TRIGGER_R"       : 1.0,
    "PARTIAL_CLOSE_R"           : 1.5,
    "PARTIAL_CLOSE_PCT"         : 0.50,
    "TRAILING_START_R"          : 1.5,

    # ── Spread Guard ──────────────────────────────────────────────────────────
    "MAX_SPREAD_MULTIPLIER"     : 2.0,
    "REJECT_HIGH_SPREAD"        : True,

    # ── Time Filters ──────────────────────────────────────────────────────────
    "NO_TRADE_BEFORE_NEWS_MIN"  : 30,
    "NO_TRADE_AFTER_NEWS_MIN"   : 15,
    "NO_NEW_TRADES_FRIDAY_HOUR" : 16,

    # ── Correlation Guard ─────────────────────────────────────────────────────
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
# SEHEMU 13: POSITION MANAGEMENT
# ==============================================================================

POSITION_CONFIG: Dict[str, Any] = {
    # ── Kikomo cha Global ──────────────────────────────────────────────────────
    "MAX_POSITIONS_PER_SYMBOL"  : 3,
    "MAX_TOTAL_POSITIONS_EXNESS": 21,       # 3 × 7 symbols
    "MAX_TOTAL_POSITIONS_DERIV" : 30,       # 3 × 10 symbols
    "MAX_TOTAL_POSITIONS_ALL"   : 51,       # Jumla ya akaunti zote

    # ── Muda wa Kushikilia ─────────────────────────────────────────────────────
    "MAX_HOLD_TIME_SCALP_MIN"   : 60,       # Scalp: max dakika 60
    "MAX_HOLD_TIME_INTRADAY_H"  : 8,        # Intraday: max saa 8
    "MAX_HOLD_TIME_SWING_DAYS"  : 5,        # Swing: max siku 5
    "MAX_HOLD_TIME_LONG_DAYS"   : 30,       # Long: max siku 30

    # ── Scaling (Kuongeza positions) ──────────────────────────────────────────
    "ALLOW_SCALE_IN"            : True,     # Ruhusu kuongeza positions
    "SCALE_IN_MIN_PROFIT_PIPS"  : 20,       # Ongeza position baada ya pips 20 za faida
    "SCALE_IN_MAX_ADDITIONS"    : 2,        # Max additions 2 kwa kila biashara
    "SCALE_IN_LOT_REDUCTION"    : 0.5,      # Kila addition = 50% ya lot ya awali

    # ── Partial Close ─────────────────────────────────────────────────────────
    "ALLOW_PARTIAL_CLOSE"       : True,
    "PARTIAL_CLOSE_PCT"         : 0.50,
    "PARTIAL_CLOSE_AT_R"        : 1.5,

    # ── Breakeven ─────────────────────────────────────────────────────────────
    "AUTO_BREAKEVEN"            : True,
    "BREAKEVEN_AT_R"            : 1.0,
    "BREAKEVEN_BUFFER_PIPS"     : 3,
}

# ==============================================================================
# SEHEMU 14: TRADING MODES — SCALPING, INTRADAY, SWING, LONG
# ==============================================================================
# Kila mode ina mipangilio yake ya SL/TP, session, na confidence minimum
# AI inachagua mode inayofaa zaidi kulingana na uchambuzi wa soko
# ==============================================================================

TRADING_MODE_CONFIG: Dict[str, Any] = {

    # ── SCALPING ──────────────────────────────────────────────────────────────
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
        "scalp_entry_types"     : ["MARKET", "LIMIT"],
    },

    # ── INTRADAY ──────────────────────────────────────────────────────────────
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
        "entry_types"           : ["MARKET", "LIMIT", "STOP"],
    },

    # ── SWING ─────────────────────────────────────────────────────────────────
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
        "entry_types"           : ["LIMIT", "STOP", "MARKET"],
    },

    # ── LONG POSITION ─────────────────────────────────────────────────────────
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
        "entry_types"           : ["LIMIT", "STOP"],
    },
}

# Orodha ya modes zinazosaidiwa
TRADING_MODES_LIST: List[str] = ["SCALPING", "INTRADAY", "SWING", "LONG"]

# ==============================================================================
# SEHEMU 15: ORDER TYPES — BUY/SELL LIMIT na BUY/SELL STOP
# ==============================================================================
# Maelezo ya kila aina ya order na mipangilio yake
# ==============================================================================

ORDER_TYPE_CONFIG: Dict[str, Any] = {

    # ── BUY MARKET (Soko moja kwa moja) ──────────────────────────────────────
    "BUY_MARKET": {
        "description"   : "Nunua mara moja kwa bei ya soko ya sasa",
        "mt5_type"      : "ORDER_TYPE_BUY",
        "use_when"      : "Signal ya nguvu, soko liko sawa sana, kasi ya kuingia",
        "min_confidence": 0.65,
        "slippage_max"  : 5,
        "emoji"         : "📈🟢",
    },

    # ── SELL MARKET ────────────────────────────────────────────────────────────
    "SELL_MARKET": {
        "description"   : "Uza mara moja kwa bei ya soko ya sasa",
        "mt5_type"      : "ORDER_TYPE_SELL",
        "use_when"      : "Signal ya nguvu ya kushuka, kasi ya kuingia",
        "min_confidence": 0.65,
        "slippage_max"  : 5,
        "emoji"         : "📉🔴",
    },

    # ── BUY LIMIT ─────────────────────────────────────────────────────────────
    # Nunua kwa bei ndogo KULIKO ya soko ya sasa
    # Utumie: Unadhani bei itashuka kidogo kwanza, kisha itapanda
    "BUY_LIMIT": {
        "description"   : "Amri ya kununua kwa bei iliyowekwa chini ya bei ya sasa",
        "mt5_type"      : "ORDER_TYPE_BUY_LIMIT",
        "use_when"      : (
            "Soko liko juu, unataka kusubiri kurudi kwa bei ya chini "
            "(pullback) kwenye support/OB/FVG kabla ya kupanda zaidi"
        ),
        "entry_offset_pips" : 5,        # Weka limit pips 5 chini ya OB/support
        "min_confidence"    : 0.60,
        "max_wait_hours"    : 24,        # Kama haijafikiwa ndani ya saa 24, futa
        "cancel_if_broken"  : True,      # Futa kama support imevunjwa
        "emoji"             : "📈⬇️",
    },

    # ── BUY STOP ──────────────────────────────────────────────────────────────
    # Nunua kwa bei KUBWA KULIKO ya soko ya sasa
    # Utumie: Unadhani soko litavunja resistance na kupanda zaidi
    "BUY_STOP": {
        "description"   : "Amri ya kununua kwa bei iliyowekwa juu ya bei ya sasa",
        "mt5_type"      : "ORDER_TYPE_BUY_STOP",
        "use_when"      : (
            "Soko linakaribia resistance ya nguvu. "
            "Ukivunjwa, bei itapanda sana (breakout). "
            "Weka buy stop juu ya resistance"
        ),
        "entry_offset_pips" : 5,        # Weka stop pips 5 juu ya resistance
        "min_confidence"    : 0.65,
        "max_wait_hours"    : 12,
        "cancel_if_broken"  : False,
        "emoji"             : "📈⬆️",
    },

    # ── SELL LIMIT ────────────────────────────────────────────────────────────
    # Uza kwa bei KUBWA KULIKO ya soko ya sasa
    # Utumie: Unadhani bei itapanda kidogo kwanza, kisha itashuka
    "SELL_LIMIT": {
        "description"   : "Amri ya kuuza kwa bei iliyowekwa juu ya bei ya sasa",
        "mt5_type"      : "ORDER_TYPE_SELL_LIMIT",
        "use_when"      : (
            "Soko liko chini, unataka kusubiri kurudi kwa bei ya juu "
            "(pullback) kwenye resistance/OB/FVG kabla ya kushuka zaidi"
        ),
        "entry_offset_pips" : 5,        # Weka limit pips 5 juu ya OB/resistance
        "min_confidence"    : 0.60,
        "max_wait_hours"    : 24,
        "cancel_if_broken"  : True,
        "emoji"             : "📉⬆️",
    },

    # ── SELL STOP ─────────────────────────────────────────────────────────────
    # Uza kwa bei NDOGO KULIKO ya soko ya sasa
    # Utumie: Unadhani soko litavunja support na kushuka zaidi
    "SELL_STOP": {
        "description"   : "Amri ya kuuza kwa bei iliyowekwa chini ya bei ya sasa",
        "mt5_type"      : "ORDER_TYPE_SELL_STOP",
        "use_when"      : (
            "Soko linakaribia support ya nguvu. "
            "Ukivunjwa, bei itashuka sana (breakdown). "
            "Weka sell stop chini ya support"
        ),
        "entry_offset_pips" : 5,        # Weka stop pips 5 chini ya support
        "min_confidence"    : 0.65,
        "max_wait_hours"    : 12,
        "cancel_if_broken"  : False,
        "emoji"             : "📉⬇️",
    },
}

# ==============================================================================
# SEHEMU 16: SESSION NA KILL ZONE CONFIGURATION
# ==============================================================================

SESSION_CONFIG: Dict[str, Any] = {

    # ── Sessions (UTC) ──────────────────────────────────────────────────────
    "sessions": {
        "ASIA": {
            "start_utc"     : 0,
            "end_utc"       : 9,
            "peak_start"    : 0,
            "peak_end"      : 6,
            "description"   : "Tokyo & Sydney Session",
            "liquidity"     : "LOW",
            "activity"      : "KIDOGO",
            "best_symbols"  : ["USDJPYm", "USDJPY"],
        },
        "LONDON": {
            "start_utc"     : 7,
            "end_utc"       : 16,
            "peak_start"    : 8,
            "peak_end"      : 12,
            "description"   : "London Session — soko kubwa zaidi duniani",
            "liquidity"     : "HIGH",
            "activity"      : "KUBWA SANA",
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
            "activity"      : "KUBWA SANA",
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
            "activity"      : "KUBWA KABISA",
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
            "activity"      : "HAKUNA",
            "best_symbols"  : [
                "Volatility 75 Index", "Volatility 90 Index",
                "BTCUSDm", "BTCUSD",
            ],
        },
        "ALL": {
            "description"   : "Masaa yote (crypto na synthetic tu)",
            "liquidity"     : "VARIABLE",
            "activity"      : "INATEGEMEA",
            "best_symbols"  : [
                "Volatility 75 Index", "Volatility 90 Index",
                "BTCUSDm", "BTCUSD",
            ],
        },
    },

    # ── Kill Zones (ICT Concept) ──────────────────────────────────────────────
    "kill_zones": {
        "ASIAN_KZ": {
            "start"         : (0, 0),
            "end"           : (4, 0),
            "priority"      : "MEDIUM",
            "bias"          : "NEUTRAL",
            "description"   : "Asian KZ — mkusanyo wa liquidity kwa London",
            "activity_score": 0.4,
        },
        "LONDON_OPEN_KZ": {
            "start"         : (7, 0),
            "end"           : (9, 30),
            "priority"      : "VERY_HIGH",
            "bias"          : "DIRECTIONAL",
            "description"   : "London Open — sweep kubwa ya kila siku",
            "activity_score": 0.95,
        },
        "LONDON_PEAK_KZ": {
            "start"         : (9, 30),
            "end"           : (11, 0),
            "priority"      : "HIGH",
            "bias"          : "CONTINUATION",
            "description"   : "London Peak — mwelekeo wa siku",
            "activity_score": 0.85,
        },
        "NY_OPEN_KZ": {
            "start"         : (13, 30),
            "end"           : (15, 0),
            "priority"      : "VERY_HIGH",
            "bias"          : "DIRECTIONAL",
            "description"   : "NY Open — reversals na continuations",
            "activity_score": 0.90,
        },
        "NY_LUNCH_KZ": {
            "start"         : (17, 0),
            "end"           : (18, 30),
            "priority"      : "LOW",
            "bias"          : "CHOPPY",
            "description"   : "NY Lunch — epuka biashara",
            "activity_score": 0.30,
        },
        "NY_PM_KZ": {
            "start"         : (19, 0),
            "end"           : (21, 0),
            "priority"      : "MEDIUM",
            "bias"          : "REVERSAL",
            "description"   : "NY PM — mara nyingi reversal",
            "activity_score": 0.55,
        },
        "LONDON_CLOSE": {
            "start"         : (15, 0),
            "end"           : (16, 30),
            "priority"      : "HIGH",
            "bias"          : "REVERSAL",
            "description"   : "London Close — kufunga positions, reversals",
            "activity_score": 0.80,
        },
    },

    # ── Weekly Rules ──────────────────────────────────────────────────────────
    "weekly_rules": {
        "MONDAY": {
            "caution"               : True,
            "reason"                : "Gap risk kutoka wikendi",
            "start_trading_utc"     : 8,
            "lot_reduction"         : 0.80,
        },
        "TUESDAY": {
            "caution"               : False,
            "best_day"              : True,
            "lot_reduction"         : 1.00,
        },
        "WEDNESDAY": {
            "caution"               : False,
            "best_day"              : True,
            "fomc_risk"             : True,
            "lot_reduction"         : 0.90,
        },
        "THURSDAY": {
            "caution"               : False,
            "best_day"              : True,
            "lot_reduction"         : 1.00,
        },
        "FRIDAY": {
            "no_new_trades_after_utc": 16,
            "close_all_by_utc"       : 17,
            "caution"               : True,
            "reason"                : "Wikendi risk — funga positions",
            "lot_reduction"         : 0.70,
        },
        "SATURDAY": {
            "trading_allowed"       : False,
            "allowed_symbols"       : ["Volatility 75 Index", "Volatility 90 Index"],
        },
        "SUNDAY": {
            "trading_allowed"       : False,
            "resume_utc"            : 22,
            "allowed_symbols"       : ["Volatility 75 Index", "Volatility 90 Index"],
        },
    },
}

# ==============================================================================
# SEHEMU 17: TIMEFRAME CONFIGURATION
# ==============================================================================

TIMEFRAME_CONFIG: Dict[str, Any] = {
    "supported": {
        "M1"  : {"label": "1 Dakika",    "seconds": 60,      "yf": "1m",  "mt5": 1},
        "M5"  : {"label": "5 Dakika",    "seconds": 300,     "yf": "5m",  "mt5": 5},
        "M15" : {"label": "15 Dakika",   "seconds": 900,     "yf": "15m", "mt5": 15},
        "M30" : {"label": "30 Dakika",   "seconds": 1800,    "yf": "30m", "mt5": 30},
        "H1"  : {"label": "Saa 1",       "seconds": 3600,    "yf": "1h",  "mt5": 60},
        "H4"  : {"label": "Saa 4",       "seconds": 14400,   "yf": "4h",  "mt5": 240},
        "D1"  : {"label": "Siku 1",      "seconds": 86400,   "yf": "1d",  "mt5": 1440},
        "W1"  : {"label": "Wiki 1",      "seconds": 604800,  "yf": "1wk", "mt5": 10080},
    },
    "cascades": {
        "SCALPING": {
            "primary"   : "M15",
            "secondary" : "M5",
            "entry"     : "M1",
        },
        "INTRADAY": {
            "primary"   : "H4",
            "secondary" : "H1",
            "entry"     : "M15",
        },
        "SWING": {
            "primary"   : "D1",
            "secondary" : "H4",
            "entry"     : "H1",
        },
        "LONG": {
            "primary"   : "W1",
            "secondary" : "D1",
            "entry"     : "H4",
        },
    },
    "fetch_bars": {
        "M1"  : 500,
        "M5"  : 500,
        "M15" : 400,
        "M30" : 300,
        "H1"  : 300,
        "H4"  : 250,
        "D1"  : 200,
        "W1"  : 100,
    },
}

# ==============================================================================
# SEHEMU 18: SIGNAL ENGINE CONFIGURATION
# ==============================================================================

SIGNAL_CONFIG: Dict[str, Any] = {
    "CONFIDENCE_FULL"       : 0.70,
    "CONFIDENCE_REDUCED"    : 0.55,
    "CONFIDENCE_PROBE"      : 0.45,
    "MIN_CONFIDENCE"        : 0.40,

    "feature_weights": {
        "mss"                   : 2.0,
        "bos"                   : 1.5,
        "fvg"                   : 1.2,
        "ifvg"                  : 1.2,
        "bpr"                   : 1.5,
        "crt"                   : 1.0,
        "engulf"                : 1.0,
        "cisd"                  : -0.7,
        "liquidity_sweep"       : 2.0,
        "order_block"           : 1.5,
        "breaker_block"         : 1.3,
        "fair_value_gap"        : 1.2,
        "liquidity_void"        : 0.8,
        "volume_spike"          : 1.0,
        "volatility"            : 0.6,
        "institutional_flow"    : 1.3,
        "mtf_alignment"         : 1.0,
        "mtf_confluence"        : 1.2,
        "kill_zone"             : 0.8,
        "premium_discount"      : 0.7,
        "support_resistance"    : 0.9,
        "rsi_divergence"        : 0.8,
        "macd_cross"            : 0.7,
        "rejection_candle"      : 0.9,
        "news_alignment"        : 0.5,
        "session_alignment"     : 0.6,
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
# SEHEMU 19: FIBONACCI NA SMT CONFIGURATION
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
# SEHEMU 20: MAGIC NUMBERS — VITAMBULISHO VYA BIASHARA
# ==============================================================================

MAGIC_NUMBERS: Dict[str, int] = {
    # ── Exness Symbols ─────────────────────────────────────────────────────────
    "XAUUSDm"           : 202601,
    "BTCUSDm"           : 202602,
    "USTECHm"           : 202603,
    "US30m"             : 202604,
    "EURUSDm"           : 202605,
    "GBPUSDm"           : 202606,
    "USDJPYm"           : 202607,

    # ── Deriv Symbols ──────────────────────────────────────────────────────────
    "XAUUSD"            : 202611,
    "BTCUSD"            : 202612,
    "USTECH"            : 202613,
    "US30"              : 202614,
    "EURUSD"            : 202615,
    "GBPUSD"            : 202616,
    "USDJPY"            : 202617,
    "Volatility 75 Index": 202618,
    "Volatility 90 Index": 202619,
    "USOil"             : 202620,

    # ── Maalum ────────────────────────────────────────────────────────────────
    "BACKTEST"          : 999998,
    "MANUAL"            : 999999,
}

# Ramani ya nyuma (magic number → symbol)
MAGIC_TO_SYMBOL: Dict[int, str] = {v: k for k, v in MAGIC_NUMBERS.items()}

# ==============================================================================
# SEHEMU 21: CHECK INTERVALS — MUDA WA KUANGALIA SOKO
# ==============================================================================

CHECK_INTERVALS: Dict[str, int] = {
    "EXTREME_VOLATILITY"    : 3,        # Sekunde 3 kwa hali ya hatari
    "HIGH_VOLATILITY"       : 5,        # Sekunde 5
    "NORMAL"                : 10,       # Sekunde 10
    "LOW_VOLATILITY"        : 30,       # Sekunde 30
    "WEEKEND"               : 120,      # Dakika 2 wikendi
    "OFF_PEAK"              : 60,       # Dakika 1 off-peak
    "SYNTHETIC_LIVE"        : 5,        # V75/V90 zinaenda kila wakati
}

# ==============================================================================
# SEHEMU 22: NEWS FILTER CONFIGURATION
# ==============================================================================

NEWS_CONFIG: Dict[str, Any] = {
    "ENABLED"               : True,
    "API_KEY"               : API_KEYS.NEWS_API,
    "CHECK_INTERVAL_MIN"    : 15,
    "NO_TRADE_BEFORE_MIN"   : 30,
    "NO_TRADE_AFTER_MIN"    : 15,

    "HIGH_IMPACT_KEYWORDS"  : [
        "Non-Farm Payroll", "NFP", "FOMC", "Federal Reserve", "interest rate decision",
        "CPI", "inflation", "GDP", "unemployment", "ECB", "BOE", "BOJ", "BOC",
        "OPEC", "oil production", "gold demand", "crypto regulation",
        "market crash", "recession", "emergency rate",
    ],

    "MEDIUM_IMPACT_KEYWORDS": [
        "retail sales", "manufacturing", "PMI", "trade balance",
        "consumer confidence", "housing", "industrial production",
        "earnings", "quarterly results",
    ],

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
# SEHEMU 23: ADAPTIVE LEARNING CONFIGURATION
# ==============================================================================

ADAPTIVE_CONFIG: Dict[str, Any] = {
    "ENABLED"               : True,
    "LEARNING_RATE"         : 0.01,
    "LOOKBACK_DAYS"         : 30,
    "MIN_TRADES_TO_ADAPT"   : 20,
    "UPDATE_INTERVAL_HOURS" : 6,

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
# SEHEMU 24: LOGGING CONFIGURATION
# ==============================================================================

LOGGING_CONFIG: Dict[str, Any] = {
    "LEVEL"             : "INFO",
    "FORMAT"            : "%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    "DATE_FORMAT"       : "%Y-%m-%d %H:%M:%S",
    "LOG_TO_FILE"       : True,
    "LOG_FILE"          : os.path.join(LOGS_DIR, "nanobot.log"),
    "ERROR_LOG_FILE"    : ERROR_LOG_FILE,
    "TRADE_LOG_FILE"    : TRADE_LOG_FILE,
    "MAX_FILE_BYTES"    : 10 * 1024 * 1024,    # 10 MB
    "BACKUP_COUNT"      : 5,
    "LOG_TO_CONSOLE"    : True,
    "VERBOSE_MODE"      : False,
    "LOG_SIGNALS"       : True,
    "LOG_ORDERS"        : True,
    "LOG_API_CALLS"     : False,
}

# ==============================================================================
# SEHEMU 25: UTENDAJI WA MFUMO — PERFORMANCE SETTINGS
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
# SEHEMU 26: HELPER FUNCTIONS — VITENDAJI VYA MSAADA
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
    if ACCOUNT_1.get("ENABLED", False):
        active.append("ACCOUNT_1")
    if ACCOUNT_2.get("ENABLED", False):
        active.append("ACCOUNT_2")
    return active

def get_active_symbols() -> List[str]:
    """Pata orodha ya symbols zote zinazopigia kazi kulingana na akaunti zilizowashwa."""
    active = []
    if ACCOUNT_1.get("ENABLED", False):
        active.extend(ACCOUNT_1.get("SYMBOLS", []))
    if ACCOUNT_2.get("ENABLED", False):
        active.extend(ACCOUNT_2.get("SYMBOLS", []))
    return active

def get_pip_value(symbol: str, lot: float = 1.0) -> float:
    """Hesabu pip value kwa standard lot."""
    info = get_symbol_info(symbol)
    if not info:
        return 10.0
    base = float(info.get("pip_value_per_lot", 10.0))
    if info.get("is_jpy_pair", False):
        # JPY pip value inategemea rate ya sasa — approximation
        return base * lot
    return base * lot

def get_lot_bounds(symbol: str) -> Tuple[float, float, float]:
    """Pata (min_lot, max_lot, lot_step) ya symbol."""
    info = get_symbol_info(symbol)
    override = LOT_CONFIG["SYMBOL_LOT_OVERRIDES"].get(symbol, {})
    if info:
        min_l  = float(override.get("min_lot",  info.get("min_lot",  0.001)))
        max_l  = float(override.get("max_lot",  info.get("max_lot",  5.0)))
        step   = float(override.get("lot_step", info.get("lot_step", 0.001)))
    else:
        min_l, max_l, step = 0.001, 5.0, 0.001
    return (min_l, max_l, step)

def price_to_pips(symbol: str, price_distance: float) -> float:
    """
    Badilisha umbali wa bei kuwa pips.
    Mfano: EURUSD — distance 0.0010 = 10 pips
           USDJPY — distance 0.10   = 10 pips
           XAUUSD — distance 1.0    = 10 pips
    """
    info = get_symbol_info(symbol)
    if not info:
        return price_distance * 10000.0
    pip_size = float(info.get("pip_size", 0.0001))
    if pip_size <= 0:
        return 0.0
    return abs(price_distance) / pip_size

def pips_to_price(symbol: str, pips: float) -> float:
    """
    Badilisha pips kuwa umbali wa bei.
    Mfano: EURUSD — 10 pips = 0.0010
           XAUUSD — 10 pips = 1.0
    """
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
    """
    Hesabu P&L (profit au loss) ya biashara.

    Args:
        symbol      : Jina la symbol
        lot         : Ukubwa wa lot
        open_price  : Bei ya kufungua
        close_price : Bei ya kufunga
        direction   : 'BUY' au 'SELL'

    Returns:
        float: P&L kwa USD (positive = faida, negative = hasara)
    """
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
    """
    Hesabu margin inayohitajika kufungua biashara.

    Args:
        symbol      : Jina la symbol
        lot         : Ukubwa wa lot
        open_price  : Bei ya kufungua
        leverage    : Leverage (default 1:500)

    Returns:
        float: Margin inayohitajika (USD)
    """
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
    AI Dynamic Lot Size Calculator — inazingatia mambo mengi:

    1. Balance tier inayofaa → risk_pct
    2. Risk amount = equity × risk_pct
    3. Base lot = risk_amount / (sl_pips × pip_value)
    4. Rekebisha kwa: confidence, volatility, session, streak, drawdown, mode
    5. Clamp ndani ya min/max ya symbol (GLOBAL_MIN_LOT=0.001, GLOBAL_MAX_LOT=5.0)

    Args:
        balance             : Saldo la akaunti (USD)
        profit_pnl          : Profit/loss iliyopatikana leo
        symbol              : Jina la symbol
        sl_pips             : Stop loss kwa pips
        signal_confidence   : Confidence ya signal (0.0 hadi 1.0)
        volatility_regime   : Hali ya volatility (extremely_low/low/normal/elevated/high/extreme)
        session             : Session ya sasa (LONDON/NEW_YORK/OVERLAP/ASIA/OFF_PEAK/ALL)
        consecutive_losses  : Hasara mfululizo (anti-martingale)
        consecutive_wins    : Ushindi mfululizo
        drawdown_pct        : Drawdown ya sasa (0.05 = 5%)
        trade_mode          : Mode ya biashara (SCALPING/INTRADAY/SWING/LONG)

    Returns:
        float: Lot size iliyohesabiwa (min 0.001, max 5.0)
    """
    # ── Usalama wa kwanza ──────────────────────────────────────────────────────
    if balance <= 0 or sl_pips <= 0:
        min_l, _, _ = get_lot_bounds(symbol)
        return float(min_l)

    # ── Symbol override ────────────────────────────────────────────────────────
    sym_override     = LOT_CONFIG["SYMBOL_LOT_OVERRIDES"].get(symbol, {})
    risk_multiplier  = float(sym_override.get("risk_multiplier", 1.0))

    # ── Balance tier ───────────────────────────────────────────────────────────
    ai_factors  = LOT_CONFIG["AI_SCALING_FACTORS"]
    tiers       = ai_factors["balance_tiers"]
    selected    = tiers[0]
    for tier in tiers:
        if float(tier["min"]) <= balance < float(tier["max"]):
            selected = tier
            break

    risk_pct = float(selected["risk_pct"]) * risk_multiplier

    # ── Drawdown reduction ─────────────────────────────────────────────────────
    dd_rules = ai_factors["drawdown_reduction"]
    if drawdown_pct >= 0.25:
        risk_pct *= float(dd_rules["dd_25pct"])
    elif drawdown_pct >= 0.20:
        risk_pct *= float(dd_rules["dd_20pct"])
    elif drawdown_pct >= 0.15:
        risk_pct *= float(dd_rules["dd_15pct"])
    elif drawdown_pct >= 0.10:
        risk_pct *= float(dd_rules["dd_10pct"])
    elif drawdown_pct >= 0.05:
        risk_pct *= float(dd_rules["dd_5pct"])

    # ── Clamp risk_pct ────────────────────────────────────────────────────────
    risk_pct = max(
        LOT_CONFIG["MIN_RISK_PCT"],
        min(LOT_CONFIG["MAX_RISK_PCT_PER_TRADE"], risk_pct)
    )

    # ── Equity na risk amount ─────────────────────────────────────────────────
    equity      = balance + profit_pnl if profit_pnl > 0 else balance
    risk_amount = equity * risk_pct

    # ── Pip value ─────────────────────────────────────────────────────────────
    pip_val = get_pip_value(symbol, 1.0)
    if pip_val <= 0:
        pip_val = 10.0

    # ── Base lot ──────────────────────────────────────────────────────────────
    if sl_pips * pip_val > 0:
        raw_lot = risk_amount / (sl_pips * pip_val)
    else:
        min_l, _, _ = get_lot_bounds(symbol)
        return float(min_l)

    # ── Confidence factor ──────────────────────────────────────────────────────
    conf_m = ai_factors["confidence_multipliers"]
    if signal_confidence >= 0.85:
        conf_factor = float(conf_m["extreme"])
    elif signal_confidence >= 0.75:
        conf_factor = float(conf_m["high"])
    elif signal_confidence >= 0.60:
        conf_factor = float(conf_m["medium"])
    elif signal_confidence >= 0.45:
        conf_factor = float(conf_m["low"])
    else:
        conf_factor = float(conf_m["minimal"])

    # ── Volatility factor ──────────────────────────────────────────────────────
    vol_factor  = float(ai_factors["volatility_multipliers"].get(volatility_regime, 1.0))

    # ── Session factor ────────────────────────────────────────────────────────
    sess_factor = float(ai_factors["session_multipliers"].get(session, 1.0))

    # ── Streak factor ─────────────────────────────────────────────────────────
    streak_m    = ai_factors["streak_multipliers"]
    if consecutive_losses >= 4:
        streak_factor = float(streak_m["loss_streak_4+"])
    elif consecutive_losses == 3:
        streak_factor = float(streak_m["loss_streak_3"])
    elif consecutive_losses == 2:
        streak_factor = float(streak_m["loss_streak_2"])
    elif consecutive_losses == 1:
        streak_factor = float(streak_m["loss_streak_1"])
    elif consecutive_wins >= 5:
        streak_factor = float(streak_m["win_streak_5+"])
    elif consecutive_wins >= 3:
        streak_factor = float(streak_m["win_streak_3"])
    elif consecutive_wins >= 2:
        streak_factor = float(streak_m["win_streak_2"])
    else:
        streak_factor = float(streak_m["loss_streak_0"])

    # ── Mode factor ───────────────────────────────────────────────────────────
    mode_factor = float(ai_factors["mode_multipliers"].get(trade_mode.upper(), 1.0))

    # ── Final lot ─────────────────────────────────────────────────────────────
    final_lot = raw_lot * conf_factor * vol_factor * sess_factor * streak_factor * mode_factor

    # ── Clamp kwa symbol bounds ───────────────────────────────────────────────
    min_l, max_l, lot_step = get_lot_bounds(symbol)
    decimal_places = LOT_CONFIG["LOT_DECIMAL_PLACES"]

    if lot_step > 0:
        final_lot = round(round(final_lot / lot_step) * lot_step, decimal_places)

    final_lot = max(min_l, min(max_l, final_lot))

    return float(final_lot)

def compute_sl_tp_from_pips(
    entry_price : float,
    sl_pips     : float,
    tp_pips     : float,
    symbol      : str,
    direction   : str = "BUY"
) -> Tuple[float, float]:
    """
    Hesabu SL na TP kutoka kwa pips na bei ya entry.

    Args:
        entry_price : Bei ya kuingia
        sl_pips     : Stop loss kwa pips
        tp_pips     : Take profit kwa pips
        symbol      : Jina la symbol
        direction   : 'BUY' au 'SELL'

    Returns:
        Tuple[float, float]: (stop_loss_price, take_profit_price)
    """
    sl_distance = pips_to_price(symbol, sl_pips)
    tp_distance = pips_to_price(symbol, tp_pips)

    info    = get_symbol_info(symbol) or {}
    digits  = int(info.get("pip_digits", 5))

    if direction.upper() == "BUY":
        sl_price = round(entry_price - sl_distance, digits)
        tp_price = round(entry_price + tp_distance, digits)
    else:
        sl_price = round(entry_price + sl_distance, digits)
        tp_price = round(entry_price - tp_distance, digits)

    return (sl_price, tp_price)

def compute_order_type_recommendation(
    signal_direction    : str,
    current_price       : float,
    ideal_entry_price   : float,
    symbol              : str,
    trade_mode          : str = "INTRADAY",
) -> str:
    """
    Pendekeza aina ya order (MARKET/LIMIT/STOP) kulingana na bei za sasa na entry.

    Args:
        signal_direction  : 'BUY' au 'SELL'
        current_price     : Bei ya soko sasa
        ideal_entry_price : Bei ya bora ya kuingia
        symbol            : Jina la symbol
        trade_mode        : Mode ya biashara

    Returns:
        str: 'BUY_MARKET', 'BUY_LIMIT', 'BUY_STOP', 'SELL_MARKET', 'SELL_LIMIT', au 'SELL_STOP'
    """
    if current_price <= 0 or ideal_entry_price <= 0:
        return f"{signal_direction.upper()}_MARKET"

    diff_pips = price_to_pips(symbol, abs(current_price - ideal_entry_price))
    threshold_pips = 3.0   # Kama tofauti ni ndogo ya pips 3, tumia MARKET

    direction = signal_direction.upper()

    if diff_pips < threshold_pips:
        return f"{direction}_MARKET"

    if direction == "BUY":
        if ideal_entry_price < current_price:
            return "BUY_LIMIT"      # Nunua kwa bei ndogo (subiri pullback)
        else:
            return "BUY_STOP"       # Nunua kwa bei kubwa (breakout)
    else:
        if ideal_entry_price > current_price:
            return "SELL_LIMIT"     # Uza kwa bei kubwa (subiri pullback up)
        else:
            return "SELL_STOP"      # Uza kwa bei ndogo (breakdown)

def format_telegram_signal(
    symbol          : str,
    direction       : str,
    entry           : float,
    sl              : float,
    tp              : float,
    lot             : float,
    confidence      : float,
    trade_mode      : str,
    session         : str,
    broker          : str,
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
        time        = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
    )

def validate_config() -> List[str]:
    """
    Kagua mipangilio yote na rudisha orodha ya makosa.
    Returns: List ya makosa (tupu = hakuna makosa)
    """
    errors: List[str] = []

    # ── Angalia symbols ────────────────────────────────────────────────────────
    if len(EXNESS_SYMBOLS) != 7:
        errors.append(f"Exness inapaswa kuwa na symbols 7, ina {len(EXNESS_SYMBOLS)}")

    if len(DERIV_SYMBOLS) != 10:
        errors.append(f"Deriv inapaswa kuwa na symbols 10, ina {len(DERIV_SYMBOLS)}")

    # ── Angalia lot config ─────────────────────────────────────────────────────
    if LOT_CONFIG["GLOBAL_MIN_LOT"] > LOT_CONFIG["GLOBAL_MAX_LOT"]:
        errors.append("GLOBAL_MIN_LOT lazima iwe ndogo kuliko GLOBAL_MAX_LOT")

    if LOT_CONFIG["GLOBAL_MIN_LOT"] < 0.001:
        errors.append("GLOBAL_MIN_LOT haiwezi kuwa ndogo kuliko 0.001")

    if LOT_CONFIG["GLOBAL_MAX_LOT"] > 5.0:
        errors.append("GLOBAL_MAX_LOT haiwezi kuzidi 5.0")

    # ── Angalia risk config ────────────────────────────────────────────────────
    if RISK_CONFIG["MAX_DAILY_LOSS_PCT"] > 0.20:
        errors.append("MAX_DAILY_LOSS_PCT ya juu sana (> 20%) — hatari")

    if LOT_CONFIG["MAX_RISK_PCT_PER_TRADE"] > 0.05:
        errors.append("MAX_RISK_PCT_PER_TRADE ya juu sana (> 5%) — hatari")

    # ── Angalia akaunti ────────────────────────────────────────────────────────
    for acc_name, acc in [("ACCOUNT_1", ACCOUNT_1), ("ACCOUNT_2", ACCOUNT_2)]:
        if acc.get("ENABLED", False):
            login = acc.get("LOGIN", "")
            pwd   = acc.get("PASSWORD", "")
            srv   = acc.get("SERVER", "")
            if str(login).startswith("YOUR_"):
                errors.append(f"{acc_name}: LOGIN haijawekwa")
            if str(pwd).startswith("YOUR_"):
                errors.append(f"{acc_name}: PASSWORD haijawekwa")
            if str(srv).startswith("YOUR_"):
                errors.append(f"{acc_name}: SERVER haijawekwa")

    # ── Angalia Telegram ───────────────────────────────────────────────────────
    if TELEGRAM_CONFIG.get("ENABLED", False):
        token   = TELEGRAM_CONFIG.get("BOT_TOKEN", "")
        chat_id = TELEGRAM_CONFIG.get("CHAT_ID", "")
        if str(token).startswith("YOUR_"):
            errors.append("Telegram: BOT_TOKEN haijawekwa")
        if str(chat_id).startswith("YOUR_"):
            errors.append("Telegram: CHAT_ID haijawekwa")

    # ── Angalia API keys ────────────────────────────────────────────────────────
    if API_KEYS.ALPHA_VANTAGE.startswith("YOUR_"):
        errors.append("ALPHA_VANTAGE_KEY haijawekwa — yfinance itatumika badala yake")

    # ── Angalia kila symbol ─────────────────────────────────────────────────────
    for sym, data in ALL_SYMBOLS.items():
        min_l = float(data.get("min_lot", 0.001))
        max_l = float(data.get("max_lot", 5.0))
        step  = float(data.get("lot_step", 0.001))

        if min_l < 0.001:
            errors.append(f"{sym}: min_lot ({min_l}) chini ya 0.001")
        if max_l > 5.0:
            errors.append(f"{sym}: max_lot ({max_l}) zaidi ya 5.0")
        if step <= 0:
            errors.append(f"{sym}: lot_step ({step}) lazima iwe > 0")
        if min_l > max_l:
            errors.append(f"{sym}: min_lot > max_lot — kosa kubwa")

    # ── Angalia magic numbers (zisiwe sawa) ────────────────────────────────────
    magic_values = list(MAGIC_NUMBERS.values())
    real_magics  = [m for m in magic_values if m < 999000]
    if len(real_magics) != len(set(real_magics)):
        errors.append("Kuna magic numbers zinazofanana — kila symbol lazima iwe na nambari yake")

    return errors

def get_config_summary() -> Dict[str, Any]:
    """Pata muhtasari wa mipangilio ya mfumo."""
    return {
        "version"           : VERSION,
        "engine_name"       : ENGINE_NAME,
        "live_mode"         : LIVE_MODE,
        "paper_trading"     : PAPER_TRADING,
        "account_1_enabled" : ACCOUNT_1.get("ENABLED", False),
        "account_1_broker"  : ACCOUNT_1.get("BROKER", ""),
        "account_2_enabled" : ACCOUNT_2.get("ENABLED", False),
        "account_2_broker"  : ACCOUNT_2.get("BROKER", ""),
        "exness_symbols"    : len(EXNESS_SYMBOLS),
        "deriv_symbols"     : len(DERIV_SYMBOLS),
        "total_symbols"     : len(ALL_SYMBOLS),
        "active_symbols"    : len(get_active_symbols()),
        "telegram_enabled"  : TELEGRAM_CONFIG.get("ENABLED", False),
        "global_min_lot"    : LOT_CONFIG["GLOBAL_MIN_LOT"],
        "global_max_lot"    : LOT_CONFIG["GLOBAL_MAX_LOT"],
        "max_daily_loss"    : f"{RISK_CONFIG['MAX_DAILY_LOSS_PCT']*100:.1f}%",
        "max_total_pos"     : POSITION_CONFIG["MAX_TOTAL_POSITIONS_ALL"],
        "trading_modes"     : TRADING_MODES_LIST,
        "active_accounts"   : get_active_accounts(),
    }

# ==============================================================================
# SEHEMU 27: DEMO NA LOT SIZE TABLES
# ==============================================================================

def print_lot_table(symbol: str = "XAUUSDm", sl_pips: int = 150) -> None:
    """Chapisha jedwali la lot sizes kwa balances tofauti."""
    print(f"\n  {'Balance':>10}  {'Lot (1%)':>10}  {'Lot Conf70%':>12}  {'Lot Swing':>10}")
    print("  " + "-" * 50)
    for bal in [50, 100, 200, 500, 1000, 2500, 5000, 10000, 25000]:
        lot_base  = compute_lot_size_ai(bal, 0, symbol, sl_pips, 0.65, "normal", "LONDON")
        lot_high  = compute_lot_size_ai(bal, 0, symbol, sl_pips, 0.75, "normal", "LONDON")
        lot_swing = compute_lot_size_ai(bal, 0, symbol, sl_pips, 0.70, "normal", "LONDON",
                                        trade_mode="SWING")
        print(f"  ${bal:>9}  {lot_base:>10.3f}  {lot_high:>12.3f}  {lot_swing:>10.3f}")

# ==============================================================================
# SEHEMU 28: MAIN — UTHIBITISHO NA DEMO
# ==============================================================================

if __name__ == "__main__":
    print("=" * 72)
    print(f"  {ENGINE_NAME}")
    print(f"  CONFIG.PY v{VERSION} — Uthibitisho")
    print("=" * 72)

    # Muhtasari wa mfumo
    summary = get_config_summary()
    print(f"\n  Live Mode    : {summary['live_mode']}")
    print(f"  Paper Trade  : {summary['paper_trading']}")
    print(f"  Account 1    : {summary['account_1_broker']} ({'ON' if summary['account_1_enabled'] else 'OFF'})")
    print(f"  Account 2    : {summary['account_2_broker']} ({'ON' if summary['account_2_enabled'] else 'OFF'})")
    print(f"  Exness Syms  : {summary['exness_symbols']} ({', '.join(EXNESS_SYMBOL_LIST)})")
    print(f"  Deriv Syms   : {summary['deriv_symbols']} ({', '.join(DERIV_SYMBOL_LIST[:5])}...)")
    print(f"  Total Symbols: {summary['total_symbols']}")
    print(f"  Active Syms  : {summary['active_symbols']}")
    print(f"  Telegram     : {'ON' if summary['telegram_enabled'] else 'OFF'}")
    print(f"  Min/Max Lot  : {summary['global_min_lot']} / {summary['global_max_lot']}")
    print(f"  Max Daily DD : {summary['max_daily_loss']}")
    print(f"  Trading Modes: {', '.join(summary['trading_modes'])}")

    # Validation
    print("\n  ── Validation ──")
    errs = validate_config()
    if errs:
        print("  ⚠️  CONFIG WARNINGS:")
        for e in errs:
            print(f"     ! {e}")
    else:
        print("  ✅ Validation imepita — hakuna makosa makubwa!")

    # Pip/Price conversion demo
    print("\n  ── Price ↔ Pips Demo ──")
    pairs = [
        ("EURUSDm", 0.0010),
        ("USDJPYm", 0.10),
        ("XAUUSDm", 1.0),
        ("GBPUSDm", 0.0010),
        ("USOil",   0.10),
    ]
    for sym, dist in pairs:
        pips    = price_to_pips(sym, dist)
        back    = pips_to_price(sym, pips)
        pip_v   = get_pip_value(sym)
        print(f"  {sym:20} dist={dist:.5f} → {pips:.1f} pips → back={back:.5f}  pip_value=${pip_v:.2f}")

    # P&L Demo
    print("\n  ── P&L Demo ──")
    pnl_tests = [
        ("EURUSDm", 1.0, 1.10000, 1.10500, "BUY"),
        ("XAUUSDm", 0.1, 2000.00, 2015.00, "BUY"),
        ("USDJPYm", 1.0, 150.000, 149.500, "SELL"),
        ("BTCUSDm", 0.01, 60000.0, 61000.0, "BUY"),
        ("USOil",   0.1, 80.00, 81.50, "BUY"),
    ]
    print(f"  {'Symbol':15} {'Lot':>6} {'Open':>10} {'Close':>10} {'Dir':>5} → {'P&L':>10}")
    print("  " + "-" * 65)
    for sym, lot, op, cl, dr in pnl_tests:
        pnl = compute_pnl(sym, lot, op, cl, dr)
        print(f"  {sym:15} {lot:>6.3f} {op:>10.3f} {cl:>10.3f} {dr:>5} → ${pnl:>9.2f}")

    # Order Type Demo
    print("\n  ── Order Type Recommendations ──")
    order_tests = [
        ("EURUSD",  "BUY",  1.1000, 1.0990),
        ("EURUSD",  "BUY",  1.1000, 1.1010),
        ("XAUUSD",  "SELL", 2000.0, 2005.0),
        ("XAUUSD",  "SELL", 2000.0, 1995.0),
        ("GBPUSDm", "BUY",  1.2500, 1.2500),
    ]
    for sym, dr, curr, ideal in order_tests:
        ot = compute_order_type_recommendation(dr, curr, ideal, sym)
        info_text = ORDER_TYPE_CONFIG.get(ot, {}).get("description", "")
        print(f"  {sym:10} {dr:4} curr={curr:.4f} ideal={ideal:.4f} → {ot:15} [{info_text[:30]}]")

    # Lot Size Table
    print("\n  ── Lot Size Table (XAUUSDm, SL=150 pips) ──")
    print_lot_table("XAUUSDm", 150)

    print("\n  ── Lot Size Table (EURUSDm, SL=80 pips) ──")
    print_lot_table("EURUSDm", 80)

    print("\n  ── Lot Size Table (Volatility 75 Index, SL=300 pips) ──")
    print_lot_table("Volatility 75 Index", 300)

    # Summary
    print("\n" + "=" * 72)
    print("  ✅ CONFIG.PY v11.0.0 imepakiwa")
    print("  ⚠️  ONYO: Weka LIVE_MODE=True TU baada ya majaribio ya DEMO!")
    print("  ⚠️  BADILISHA credentials za akaunti halisi kabla ya kutumia!")
    print("=" * 72)
