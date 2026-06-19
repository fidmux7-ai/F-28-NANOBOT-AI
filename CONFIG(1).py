#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
================================================================================
CONFIG.PY — NANOBOT AI INSTITUTIONAL TRADING ENGINE v11.0.0
================================================================================
Toleo    : 11.0.0 (Dual-Broker | Telegram | Advanced AI Lot Sizing)
Mwandishi: NanoBot AI Core Team
Tarehe   : 2025-2026

MAELEZO (Swahili):
    Faili hili ndilo MOYO wa mipangilio yote ya NanoBot AI Trading Engine.
    Linajumuisha:
      ✅ Akaunti MBILI za broker (Exness + Deriv) — kila moja na ON/OFF switch
      ✅ Telegram Bot integration — enabled/disabled kwa swichi moja
      ✅ API keys ZOTE zimewekwa hapa tu — hakuna kwingineko
      ✅ Symbols zimegawanywa kwa broker (Exness "m" symbols vs Deriv symbols)
      ✅ AI Dynamic Lot Sizing (0.001 hadi 5.0) — auto-calculate
      ✅ Price-to-Pip Engine kamili kwa kila symbol
      ✅ Trading modes: SCALPING, INTRADAY, SWING, LONG POSITION
      ✅ Pending orders: BUY/SELL LIMIT na STOP
      ✅ Volatility 75, Volatility 90, US Oil, na nyingine zote
      ✅ Risk Management wa kiwango cha institutional
      ✅ Kill Zones, Sessions, MTF Configuration

DESCRIPTION (English):
    Master configuration file for NanoBot AI Trading Engine.
    All modules MUST import ONLY from here.

BROKERS:
    BROKER_1: Exness (symbols zenye "m" suffix)
    BROKER_2: Deriv  (symbols bila "m" suffix + synthetic indices)

SYMBOLS:
    EXNESS: XAUUSDm, BTCUSDm, USTECHm, US30m, EURUSDm, GBPUSDm, USDJPYm
    DERIV : XAUUSD, BTCUSD, USTECH, US30, EURUSD, GBPUSD, USDJPY,
            Volatility 75 Index, Volatility 90 Index, OIL_CRUDE

ONYO MUHIMU:
    - LIVE_MODE = False mpaka DEMO imefaulu
    - TELEGRAM_ENABLED = False mpaka token imewekwa sahihi
    - Weka ACCOUNT_1/2 ENABLED = False kwa ile usiyotumia sasa
================================================================================
"""

from __future__ import annotations
import os, math, logging
from typing import Dict, Any, List, Tuple, Optional

# ==============================================================================
# SEHEMU 1: MFUMO WA UENDESHAJI — SYSTEM OPERATION MODE
# ==============================================================================

LIVE_MODE       : bool = False    # ⚠️  True = PESA HALISI! Demo kwanza!
BACKTEST_MODE   : bool = False    # True = backtesting mode (hatutumii broker)
PAPER_TRADING   : bool = True     # True = simulate bila pesa halisi

VERSION         : str  = "11.0.0"
ENGINE_NAME     : str  = "NanoBot AI Institutional Engine"
BUILD_DATE      : str  = "2025-2026"

# Saraka za mfumo
BASE_DIR   : str = os.path.dirname(os.path.abspath(__file__))
LOGS_DIR   : str = os.path.join(BASE_DIR, "logs")
DATA_DIR   : str = os.path.join(BASE_DIR, "data")
MODELS_DIR : str = os.path.join(BASE_DIR, "models")
STATE_DIR  : str = os.path.join(BASE_DIR, "state")
CACHE_DIR  : str = os.path.join(BASE_DIR, "cache")

for _d in [LOGS_DIR, DATA_DIR, MODELS_DIR, STATE_DIR, CACHE_DIR]:
    os.makedirs(_d, exist_ok=True)

# ==============================================================================
# SEHEMU 2: TELEGRAM CONFIGURATION — UJUMBE WA ARIFA
# ==============================================================================
# 📢 TELEGRAM: Weka token yako ya kweli hapa kisha weka ENABLED = True
# Jinsi ya kupata token: Ongea na @BotFather kwenye Telegram
# Jinsi ya kupata chat_id: Ongea na @userinfobot au @getmyid_bot

TELEGRAM_CONFIG: Dict[str, Any] = {
    # ─── SWITCH KUVUNJA TELEGRAM ─────────────────────────────────────────────
    "ENABLED"               : False,    # 🔴 False = zima, True = washa

    # ─── BOT CREDENTIALS (Weka hapa tu — hakuna faili nyingine) ──────────────
    "BOT_TOKEN"             : os.getenv("TELEGRAM_BOT_TOKEN",
                                "1234567890:AABBccDDeeFFggHHiiJJkkLLmmNNooPP"),
    # Pata chat_id yako: ongea na bot yako kisha tembelea:
    # https://api.telegram.org/bot<TOKEN>/getUpdates
    "CHAT_ID"               : os.getenv("TELEGRAM_CHAT_ID", "123456789"),
    "CHAT_ID_ALERTS"        : os.getenv("TELEGRAM_CHAT_ID_ALERTS", ""),  # Kama una channel tofauti
    "CHAT_ID_SIGNALS"       : os.getenv("TELEGRAM_CHAT_ID_SIGNALS", ""),  # Channel ya signals

    # ─── MAUDHUI YA UJUMBE ───────────────────────────────────────────────────
    "SEND_TRADE_OPENED"     : True,     # Tuma ujumbe kila biashara inafunguliwa
    "SEND_TRADE_CLOSED"     : True,     # Tuma ujumbe kila biashara inafungwa
    "SEND_TP_HIT"           : True,     # Take Profit imefikiwa
    "SEND_SL_HIT"           : True,     # Stop Loss imeguswa
    "SEND_DAILY_REPORT"     : True,     # Ripoti ya kila siku
    "SEND_WEEKLY_REPORT"    : True,     # Ripoti ya wiki
    "SEND_DRAWDOWN_ALERT"   : True,     # Tahadhari ya drawdown
    "SEND_ERROR_ALERTS"     : True,     # Makosa ya mfumo
    "SEND_SIGNAL_ALERTS"    : True,     # Signals zote (kabla ya kufungua)
    "SEND_NEWS_ALERTS"      : True,     # Habari muhimu za soko
    "SEND_SESSION_START"    : False,    # Mwanzo wa kila session (wengi mno)
    "SEND_MARKET_SCAN"      : False,    # Kila scan (wengi mno — disable default)

    # ─── VIWANGO VYA TAHADHARI ────────────────────────────────────────────────
    "MIN_SIGNAL_CONFIDENCE_TO_SEND" : 0.60,  # Ipeleke tu signals zenye confidence ≥ 60%
    "DRAWDOWN_ALERT_PCT"            : 0.05,  # Tuma tahadhari kama drawdown ≥ 5%
    "PROFIT_ALERT_PCT"              : 0.03,  # Tuma arifa kama profit ≥ 3%

    # ─── MUUNDO WA UJUMBE ─────────────────────────────────────────────────────
    "USE_EMOJIS"            : True,
    "USE_HTML_FORMAT"       : True,     # HTML formatting (bold, italic n.k.)
    "INCLUDE_CHART_LINK"    : False,    # Weka kiungo cha grafu (inahitaji setup)
    "MAX_MSG_LENGTH"        : 4096,     # Telegram max message length

    # ─── KASI YA KUTUMA ──────────────────────────────────────────────────────
    "RETRY_MAX"             : 3,
    "RETRY_DELAY_SEC"       : 2.0,
    "TIMEOUT_SEC"           : 10,
    "RATE_LIMIT_PER_MIN"    : 20,       # Usiwe zaidi ya 20 messages/minute

    # ─── BASE URL ─────────────────────────────────────────────────────────────
    "API_BASE_URL"          : "https://api.telegram.org/bot{token}",
    "SEND_MESSAGE_ENDPOINT" : "/sendMessage",
    "SEND_PHOTO_ENDPOINT"   : "/sendPhoto",

    # ─── DAILY REPORT TIME (UTC) ─────────────────────────────────────────────
    "DAILY_REPORT_HOUR_UTC" : 22,       # Tuma ripoti saa 10 usiku UTC
    "DAILY_REPORT_MIN_UTC"  : 0,
}

# ==============================================================================
# SEHEMU 3: BROKER ACCOUNTS — AKAUNTI MBILI ZA TRADING
# ==============================================================================
# 🔑 CREDENTIALS ZAKO: Weka login, password, na server hapa peke yake.
# Faili nyingine ZOTE zitatumia tu BROKER_ACCOUNTS dict hii.
# USIWEKE credentials popote pengine kwenye code!

BROKER_ACCOUNTS: Dict[str, Any] = {

    # ─── AKAUNTI YA 1: EXNESS ─────────────────────────────────────────────────
    "ACCOUNT_1": {
        # ── SWITCH ─────────────────────────────────────────────────────────
        "ENABLED"           : True,     # 🟢 True = washa, False = zima akaunti hii

        # ── MAELEZO ────────────────────────────────────────────────────────
        "NAME"              : "Exness Primary",
        "BROKER"            : "Exness",
        "ACCOUNT_TYPE"      : "ECN",    # ECN, Standard, Pro, Raw

        # ── LOGIN CREDENTIALS ──────────────────────────────────────────────
        "LOGIN"             : os.getenv("EXNESS_LOGIN_1", "12345678"),
        "PASSWORD"          : os.getenv("EXNESS_PASSWORD_1", "YourPasswordHere"),
        "SERVER"            : os.getenv("EXNESS_SERVER_1", "Exness-MT5Real"),
        # Mifano ya servers: "Exness-MT5Real", "Exness-MT5Real8", "Exness-MT5Trial8"
        # Angalia server sahihi kwenye platform yako ya MT5

        # ── MT5 SETTINGS ───────────────────────────────────────────────────
        "MT5_TIMEOUT"       : 60000,    # milliseconds
        "MT5_PATH"          : "",       # Weka path kama auto-detect haifanyi kazi
        # Mfano Windows: "C:\\Program Files\\Exness MT5\\terminal64.exe"
        # Mfano Linux  : "/home/user/.wine/drive_c/Program Files/Exness MT5/terminal64.exe"

        # ── CURRENCY ────────────────────────────────────────────────────────
        "ACCOUNT_CURRENCY"  : "USD",

        # ── SYMBOLS (Exness hutumia "m" suffix kwa baadhi ya symbols) ──────
        "SYMBOL_PREFIX"     : "",       # Exness kawaida haina prefix
        "SYMBOL_SUFFIX"     : "m",      # "m" suffix: XAUUSDm, BTCUSDm n.k.
        # Symbols za kweli kwa akaunti hii:
        "ACTIVE_SYMBOLS"    : [
            "XAUUSDm",    # Gold
            "BTCUSDm",    # Bitcoin
            "USTECHm",    # NASDAQ 100
            "US30m",      # Dow Jones
            "EURUSDm",    # EUR/USD
            "GBPUSDm",    # GBP/USD
            "USDJPYm",    # USD/JPY
        ],

        # ── RISK LIMITS KWA AKAUNTI HII ────────────────────────────────────
        "MAX_RISK_PCT"      : 0.01,     # 1% risk kwa kila trade
        "MAX_DAILY_LOSS_PCT": 0.05,     # 5% hasara ya siku → simama
        "MAX_TOTAL_POSITIONS": 21,      # Max positions zote (7 symbols × 3)

        # ── MAGIC NUMBERS (kwa kutofautisha trades za bot) ──────────────────
        "MAGIC_BASE"        : 110000,   # Magic numbers: 110001, 110002 ...
    },

    # ─── AKAUNTI YA 2: DERIV ──────────────────────────────────────────────────
    "ACCOUNT_2": {
        # ── SWITCH ─────────────────────────────────────────────────────────
        "ENABLED"           : True,     # 🟢 True = washa, False = zima akaunti hii

        # ── MAELEZO ────────────────────────────────────────────────────────
        "NAME"              : "Deriv Primary",
        "BROKER"            : "Deriv",
        "ACCOUNT_TYPE"      : "Financial",  # Financial, Synthetic, Financial STP

        # ── LOGIN CREDENTIALS ──────────────────────────────────────────────
        "LOGIN"             : os.getenv("DERIV_LOGIN_1", "87654321"),
        "PASSWORD"          : os.getenv("DERIV_PASSWORD_1", "YourDerivPasswordHere"),
        "SERVER"            : os.getenv("DERIV_SERVER_1", "Deriv-Server"),
        # Mifano ya servers: "Deriv-Server", "Deriv-Demo", "Deriv-Server-02"
        # Angalia server katika MT5 ya Deriv yako

        # ── MT5 SETTINGS ───────────────────────────────────────────────────
        "MT5_TIMEOUT"       : 60000,
        "MT5_PATH"          : "",

        # ── CURRENCY ────────────────────────────────────────────────────────
        "ACCOUNT_CURRENCY"  : "USD",

        # ── SYMBOLS (Deriv haina "m" suffix) ──────────────────────────────
        "SYMBOL_PREFIX"     : "",
        "SYMBOL_SUFFIX"     : "",       # Deriv haina suffix
        # Symbols za kweli kwa akaunti hii:
        "ACTIVE_SYMBOLS"    : [
            "XAUUSD",               # Gold
            "BTCUSD",               # Bitcoin
            "USTECH",               # NASDAQ 100
            "US30",                 # Dow Jones
            "EURUSD",               # EUR/USD
            "GBPUSD",               # GBP/USD
            "USDJPY",               # USD/JPY
            "Volatility 75 Index",  # V75 — Synthetic
            "Volatility 90 Index",  # V90 — Synthetic
            "OIL_CRUDE",            # US Oil (WTI)
        ],

        # ── RISK LIMITS KWA AKAUNTI HII ────────────────────────────────────
        "MAX_RISK_PCT"      : 0.01,
        "MAX_DAILY_LOSS_PCT": 0.05,
        "MAX_TOTAL_POSITIONS": 30,      # 10 symbols × 3

        # ── MAGIC NUMBERS ──────────────────────────────────────────────────
        "MAGIC_BASE"        : 220000,   # Magic numbers: 220001, 220002 ...

        # ── DERIV API TOKEN (kwa WebSocket — kwa synthetic indices) ─────────
        "DERIV_API_TOKEN"   : os.getenv("DERIV_API_TOKEN",
                                "pat_6a1f091e73e26859ee049c90985f574e020e4424bba68a69a16310004ad27bc"),
        "DERIV_APP_ID"      : os.getenv("DERIV_APP_ID", "1089"),
        "DERIV_WS_URL"      : "wss://ws.binaryws.com/websockets/v3",
    },
}

# ==============================================================================
# SEHEMU 4: API KEYS — FUNGUO ZOTE ZA API (HAPA TU!)
# ==============================================================================
# 🔑 MUHIMU: API keys ZOTE zimewekwa hapa peke yake.
# Faili nyingine LAZIMA ziimport API_KEYS kutoka hapa.
# USIWEKE api keys popote pengine kwenye code!

API_KEYS: Dict[str, str] = {
    # ─── ALPHA VANTAGE (Forex, Commodities, Technical Indicators) ─────────────
    # Pata free key: https://www.alphavantage.co/support/#api-key
    "ALPHA_VANTAGE"         : os.getenv("ALPHA_VANTAGE_KEY", "demo"),

    # ─── COINGECKO (Crypto prices — free tier) ────────────────────────────────
    # Pata key: https://www.coingecko.com/en/api
    "COINGECKO"             : os.getenv("COINGECKO_KEY", ""),

    # ─── NEWSAPI (Habari za soko) ─────────────────────────────────────────────
    # Pata free key: https://newsapi.org/register
    "NEWSAPI"               : os.getenv("NEWS_API_KEY", ""),

    # ─── OPEN EXCHANGE RATES (Forex backup) ──────────────────────────────────
    # Pata key: https://openexchangerates.org/signup/free
    "OPENEXCHANGE"          : os.getenv("OPENEXCHANGE_KEY", ""),

    # ─── FINNHUB (Real-time stock/forex data) ────────────────────────────────
    # Pata free key: https://finnhub.io/register
    "FINNHUB"               : os.getenv("FINNHUB_KEY", ""),

    # ─── POLYGON.IO (US markets — stocks, options, forex) ───────────────────
    # Pata free key: https://polygon.io/dashboard/signup
    "POLYGON"               : os.getenv("POLYGON_KEY", ""),

    # ─── TWELVE DATA (Technical indicators, forex, crypto) ──────────────────
    # Pata free key: https://twelvedata.com/account/apikey
    "TWELVE_DATA"           : os.getenv("TWELVE_DATA_KEY", ""),

    # ─── TELEGRAM (imehamia TELEGRAM_CONFIG hapo juu) ────────────────────────
    "TELEGRAM_BOT_TOKEN"    : os.getenv("TELEGRAM_BOT_TOKEN",
                                "1234567890:AABBccDDeeFFggHHiiJJkkLLmmNNooPP"),
    "TELEGRAM_CHAT_ID"      : os.getenv("TELEGRAM_CHAT_ID", "123456789"),

    # ─── DERIV API (imehamia BROKER_ACCOUNTS hapo juu) ──────────────────────
    "DERIV_API_TOKEN"       : os.getenv("DERIV_API_TOKEN",
                                "pat_6a1f091e73e26859ee049c90985f574e020e4424bba68a69a16310004ad27bc"),
    "DERIV_APP_ID"          : os.getenv("DERIV_APP_ID", "1089"),
}

# ==============================================================================
# SEHEMU 5: SYMBOLS REGISTRY — SYMBOLS ZOTE ZIMEGAWANYWA KWA BROKERS
# ==============================================================================

# ─── EXNESS SYMBOLS (hutumia "m" suffix) ──────────────────────────────────────
EXNESS_SYMBOLS: Dict[str, Dict[str, Any]] = {

    "XAUUSDm": {
        # ── Maelezo ya Msingi ───────────────────────────────────────────────
        "display_name"          : "Gold / USD (Exness)",
        "canonical"             : "XAUUSD",     # Jina la kawaida bila suffix
        "broker"                : "exness",
        "category"              : "commodity",
        "base_currency"         : "XAU",
        "quote_currency"        : "USD",
        # ── Pip/Point Specification ────────────────────────────────────────
        "pip_size"              : 0.1,          # 1 pip = 0.1 (Gold)
        "pip_digits"            : 2,            # Decimal places kwenye quote
        "point_size"            : 0.01,         # 1 point = 0.01
        "digits"                : 2,            # MT5 digits
        "pip_value_per_lot"     : 10.0,         # $10 kwa 1 standard lot kwa pip 1
        "contract_size"         : 100,          # Troy oz kwa standard lot
        # ── Lot Specification ─────────────────────────────────────────────
        "min_lot"               : 0.001,        # ✅ Ndogo zaidi: 0.001
        "max_lot"               : 5.0,          # ✅ Kubwa zaidi: 5.0
        "lot_step"              : 0.001,
        # ── Spread & Margin ───────────────────────────────────────────────
        "spread_typical_pips"   : 1.5,
        "spread_max_pips"       : 4.0,
        "margin_pct"            : 0.5,
        # ── Default SL/TP kwa Pips ────────────────────────────────────────
        "default_sl_pips"       : 150,
        "default_tp_pips"       : 300,
        "sl_atr_multiplier"     : 1.2,
        "tp_rr_ratio"           : 2.0,
        "trailing_pips"         : 100,
        "trailing_step_pips"    : 10,
        # ── Properties ────────────────────────────────────────────────────
        "is_jpy_pair"           : False,
        "is_crypto"             : False,
        "is_synthetic"          : False,
        "is_24h"                : True,
        # ── Sessions ──────────────────────────────────────────────────────
        "optimal_sessions"      : ["LONDON", "NEW_YORK", "OVERLAP"],
        "avoid_sessions"        : ["ASIA"],
        "volatility_profile"    : "medium",
        # ── Swap ──────────────────────────────────────────────────────────
        "swap_long"             : -5.5,
        "swap_short"            : 1.2,
        # ── External Data Sources ─────────────────────────────────────────
        "yfinance_ticker"       : "GC=F",
        "alpha_vantage_ticker"  : "XAU",
        "coingecko_id"          : None,
        # ── Signal Configuration ──────────────────────────────────────────
        "priority"              : 1,
        "signal_min_confidence" : 0.62,
        "max_positions"         : 3,
        "magic_number"          : 110001,
        # ── Correlation ───────────────────────────────────────────────────
        "correlated_with"       : ["GBPUSDm", "EURUSDm"],
        "tags"                  : ["safe_haven", "commodity", "precious_metal"],
    },

    "BTCUSDm": {
        "display_name"          : "Bitcoin / USD (Exness)",
        "canonical"             : "BTCUSD",
        "broker"                : "exness",
        "category"              : "crypto",
        "base_currency"         : "BTC",
        "quote_currency"        : "USD",
        "pip_size"              : 1.0,
        "pip_digits"            : 2,
        "point_size"            : 0.01,
        "digits"                : 2,
        "pip_value_per_lot"     : 1.0,
        "contract_size"         : 1,
        "min_lot"               : 0.001,
        "max_lot"               : 1.0,
        "lot_step"              : 0.001,
        "spread_typical_pips"   : 30.0,
        "spread_max_pips"       : 80.0,
        "margin_pct"            : 20.0,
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
        "swap_long"             : 0.0,
        "swap_short"            : 0.0,
        "yfinance_ticker"       : "BTC-USD",
        "alpha_vantage_ticker"  : None,
        "coingecko_id"          : "bitcoin",
        "priority"              : 2,
        "signal_min_confidence" : 0.68,
        "max_positions"         : 2,
        "magic_number"          : 110002,
        "correlated_with"       : [],
        "tags"                  : ["crypto", "bitcoin", "volatile", "digital_asset"],
    },

    "USTECHm": {
        "display_name"          : "NASDAQ 100 / USTECH (Exness)",
        "canonical"             : "USTECH",
        "broker"                : "exness",
        "category"              : "index",
        "base_currency"         : "USD",
        "quote_currency"        : "USD",
        "pip_size"              : 1.0,
        "pip_digits"            : 2,
        "point_size"            : 0.01,
        "digits"                : 2,
        "pip_value_per_lot"     : 1.0,
        "contract_size"         : 1,
        "min_lot"               : 0.001,
        "max_lot"               : 5.0,
        "lot_step"              : 0.001,
        "spread_typical_pips"   : 1.5,
        "spread_max_pips"       : 5.0,
        "margin_pct"            : 1.0,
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
        "swap_long"             : -2.0,
        "swap_short"            : -1.0,
        "yfinance_ticker"       : "NQ=F",
        "alpha_vantage_ticker"  : "NDX",
        "coingecko_id"          : None,
        "priority"              : 2,
        "signal_min_confidence" : 0.62,
        "max_positions"         : 3,
        "magic_number"          : 110003,
        "correlated_with"       : ["US30m"],
        "tags"                  : ["index", "nasdaq", "tech", "us_market"],
    },

    "US30m": {
        "display_name"          : "Dow Jones / US30 (Exness)",
        "canonical"             : "US30",
        "broker"                : "exness",
        "category"              : "index",
        "base_currency"         : "USD",
        "quote_currency"        : "USD",
        "pip_size"              : 1.0,
        "pip_digits"            : 2,
        "point_size"            : 0.01,
        "digits"                : 2,
        "pip_value_per_lot"     : 1.0,
        "contract_size"         : 1,
        "min_lot"               : 0.001,
        "max_lot"               : 5.0,
        "lot_step"              : 0.001,
        "spread_typical_pips"   : 3.0,
        "spread_max_pips"       : 8.0,
        "margin_pct"            : 1.0,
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
        "swap_long"             : -1.5,
        "swap_short"            : -0.8,
        "yfinance_ticker"       : "YM=F",
        "alpha_vantage_ticker"  : "DJI",
        "coingecko_id"          : None,
        "priority"              : 2,
        "signal_min_confidence" : 0.60,
        "max_positions"         : 3,
        "magic_number"          : 110004,
        "correlated_with"       : ["USTECHm"],
        "tags"                  : ["index", "dow", "us_market"],
    },

    "EURUSDm": {
        "display_name"          : "Euro / USD (Exness)",
        "canonical"             : "EURUSD",
        "broker"                : "exness",
        "category"              : "forex",
        "base_currency"         : "EUR",
        "quote_currency"        : "USD",
        "pip_size"              : 0.0001,
        "pip_digits"            : 5,
        "point_size"            : 0.00001,
        "digits"                : 5,
        "pip_value_per_lot"     : 10.0,
        "contract_size"         : 100_000,
        "min_lot"               : 0.001,
        "max_lot"               : 5.0,
        "lot_step"              : 0.001,
        "spread_typical_pips"   : 0.8,
        "spread_max_pips"       : 3.0,
        "margin_pct"            : 0.2,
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
        "swap_long"             : -3.5,
        "swap_short"            : 0.5,
        "yfinance_ticker"       : "EURUSD=X",
        "alpha_vantage_ticker"  : "EUR",
        "coingecko_id"          : None,
        "priority"              : 1,
        "signal_min_confidence" : 0.58,
        "max_positions"         : 3,
        "magic_number"          : 110005,
        "correlated_with"       : ["GBPUSDm"],
        "tags"                  : ["forex", "major", "eur_usd"],
    },

    "GBPUSDm": {
        "display_name"          : "GBP / USD (Exness)",
        "canonical"             : "GBPUSD",
        "broker"                : "exness",
        "category"              : "forex",
        "base_currency"         : "GBP",
        "quote_currency"        : "USD",
        "pip_size"              : 0.0001,
        "pip_digits"            : 5,
        "point_size"            : 0.00001,
        "digits"                : 5,
        "pip_value_per_lot"     : 10.0,
        "contract_size"         : 100_000,
        "min_lot"               : 0.001,
        "max_lot"               : 5.0,
        "lot_step"              : 0.001,
        "spread_typical_pips"   : 1.2,
        "spread_max_pips"       : 4.0,
        "margin_pct"            : 0.2,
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
        "swap_long"             : -3.0,
        "swap_short"            : 1.0,
        "yfinance_ticker"       : "GBPUSD=X",
        "alpha_vantage_ticker"  : "GBP",
        "coingecko_id"          : None,
        "priority"              : 1,
        "signal_min_confidence" : 0.58,
        "max_positions"         : 3,
        "magic_number"          : 110006,
        "correlated_with"       : ["EURUSDm"],
        "tags"                  : ["forex", "major", "cable"],
    },

    "USDJPYm": {
        "display_name"          : "USD / JPY (Exness)",
        "canonical"             : "USDJPY",
        "broker"                : "exness",
        "category"              : "forex",
        "base_currency"         : "USD",
        "quote_currency"        : "JPY",
        "pip_size"              : 0.01,
        "pip_digits"            : 3,
        "point_size"            : 0.001,
        "digits"                : 3,
        "pip_value_per_lot"     : 9.09,         # Approximate — recalculate kila siku
        "contract_size"         : 100_000,
        "min_lot"               : 0.001,
        "max_lot"               : 5.0,
        "lot_step"              : 0.001,
        "spread_typical_pips"   : 0.8,
        "spread_max_pips"       : 3.0,
        "margin_pct"            : 0.2,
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
        "optimal_sessions"      : ["ASIA", "LONDON"],
        "avoid_sessions"        : [],
        "volatility_profile"    : "low",
        "swap_long"             : 3.5,
        "swap_short"            : -5.5,
        "yfinance_ticker"       : "JPY=X",
        "alpha_vantage_ticker"  : "JPY",
        "coingecko_id"          : None,
        "priority"              : 1,
        "signal_min_confidence" : 0.58,
        "max_positions"         : 3,
        "magic_number"          : 110007,
        "correlated_with"       : [],
        "tags"                  : ["forex", "major", "jpy", "safe_haven"],
    },
}

# ─── DERIV SYMBOLS (bila "m" suffix + synthetic indices) ──────────────────────
DERIV_SYMBOLS: Dict[str, Dict[str, Any]] = {

    "XAUUSD": {
        "display_name"          : "Gold / USD (Deriv)",
        "canonical"             : "XAUUSD",
        "broker"                : "deriv",
        "category"              : "commodity",
        "base_currency"         : "XAU",
        "quote_currency"        : "USD",
        "pip_size"              : 0.1,
        "pip_digits"            : 2,
        "point_size"            : 0.01,
        "digits"                : 2,
        "pip_value_per_lot"     : 10.0,
        "contract_size"         : 100,
        "min_lot"               : 0.001,
        "max_lot"               : 5.0,
        "lot_step"              : 0.001,
        "spread_typical_pips"   : 2.0,
        "spread_max_pips"       : 5.0,
        "margin_pct"            : 0.5,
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
        "swap_long"             : -5.0,
        "swap_short"            : 1.0,
        "yfinance_ticker"       : "GC=F",
        "alpha_vantage_ticker"  : "XAU",
        "coingecko_id"          : None,
        "priority"              : 1,
        "signal_min_confidence" : 0.62,
        "max_positions"         : 3,
        "magic_number"          : 220001,
        "correlated_with"       : ["GBPUSD", "EURUSD"],
        "tags"                  : ["safe_haven", "commodity"],
    },

    "BTCUSD": {
        "display_name"          : "Bitcoin / USD (Deriv)",
        "canonical"             : "BTCUSD",
        "broker"                : "deriv",
        "category"              : "crypto",
        "base_currency"         : "BTC",
        "quote_currency"        : "USD",
        "pip_size"              : 1.0,
        "pip_digits"            : 2,
        "point_size"            : 0.01,
        "digits"                : 2,
        "pip_value_per_lot"     : 1.0,
        "contract_size"         : 1,
        "min_lot"               : 0.001,
        "max_lot"               : 1.0,
        "lot_step"              : 0.001,
        "spread_typical_pips"   : 40.0,
        "spread_max_pips"       : 100.0,
        "margin_pct"            : 20.0,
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
        "swap_long"             : 0.0,
        "swap_short"            : 0.0,
        "yfinance_ticker"       : "BTC-USD",
        "alpha_vantage_ticker"  : None,
        "coingecko_id"          : "bitcoin",
        "priority"              : 2,
        "signal_min_confidence" : 0.68,
        "max_positions"         : 2,
        "magic_number"          : 220002,
        "correlated_with"       : [],
        "tags"                  : ["crypto", "bitcoin", "volatile"],
    },

    "USTECH": {
        "display_name"          : "NASDAQ 100 (Deriv)",
        "canonical"             : "USTECH",
        "broker"                : "deriv",
        "category"              : "index",
        "base_currency"         : "USD",
        "quote_currency"        : "USD",
        "pip_size"              : 1.0,
        "pip_digits"            : 2,
        "point_size"            : 0.01,
        "digits"                : 2,
        "pip_value_per_lot"     : 1.0,
        "contract_size"         : 1,
        "min_lot"               : 0.001,
        "max_lot"               : 5.0,
        "lot_step"              : 0.001,
        "spread_typical_pips"   : 2.0,
        "spread_max_pips"       : 6.0,
        "margin_pct"            : 1.0,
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
        "swap_long"             : -2.0,
        "swap_short"            : -1.0,
        "yfinance_ticker"       : "NQ=F",
        "alpha_vantage_ticker"  : "NDX",
        "coingecko_id"          : None,
        "priority"              : 2,
        "signal_min_confidence" : 0.62,
        "max_positions"         : 3,
        "magic_number"          : 220003,
        "correlated_with"       : ["US30"],
        "tags"                  : ["index", "nasdaq", "tech"],
    },

    "US30": {
        "display_name"          : "Dow Jones / US30 (Deriv)",
        "canonical"             : "US30",
        "broker"                : "deriv",
        "category"              : "index",
        "base_currency"         : "USD",
        "quote_currency"        : "USD",
        "pip_size"              : 1.0,
        "pip_digits"            : 2,
        "point_size"            : 0.01,
        "digits"                : 2,
        "pip_value_per_lot"     : 1.0,
        "contract_size"         : 1,
        "min_lot"               : 0.001,
        "max_lot"               : 5.0,
        "lot_step"              : 0.001,
        "spread_typical_pips"   : 4.0,
        "spread_max_pips"       : 10.0,
        "margin_pct"            : 1.0,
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
        "swap_long"             : -1.5,
        "swap_short"            : -0.8,
        "yfinance_ticker"       : "YM=F",
        "alpha_vantage_ticker"  : "DJI",
        "coingecko_id"          : None,
        "priority"              : 2,
        "signal_min_confidence" : 0.60,
        "max_positions"         : 3,
        "magic_number"          : 220004,
        "correlated_with"       : ["USTECH"],
        "tags"                  : ["index", "dow", "us_market"],
    },

    "EURUSD": {
        "display_name"          : "Euro / USD (Deriv)",
        "canonical"             : "EURUSD",
        "broker"                : "deriv",
        "category"              : "forex",
        "base_currency"         : "EUR",
        "quote_currency"        : "USD",
        "pip_size"              : 0.0001,
        "pip_digits"            : 5,
        "point_size"            : 0.00001,
        "digits"                : 5,
        "pip_value_per_lot"     : 10.0,
        "contract_size"         : 100_000,
        "min_lot"               : 0.001,
        "max_lot"               : 5.0,
        "lot_step"              : 0.001,
        "spread_typical_pips"   : 1.0,
        "spread_max_pips"       : 3.5,
        "margin_pct"            : 0.2,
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
        "swap_long"             : -3.5,
        "swap_short"            : 0.5,
        "yfinance_ticker"       : "EURUSD=X",
        "alpha_vantage_ticker"  : "EUR",
        "coingecko_id"          : None,
        "priority"              : 1,
        "signal_min_confidence" : 0.58,
        "max_positions"         : 3,
        "magic_number"          : 220005,
        "correlated_with"       : ["GBPUSD"],
        "tags"                  : ["forex", "major", "eur_usd"],
    },

    "GBPUSD": {
        "display_name"          : "GBP / USD (Deriv)",
        "canonical"             : "GBPUSD",
        "broker"                : "deriv",
        "category"              : "forex",
        "base_currency"         : "GBP",
        "quote_currency"        : "USD",
        "pip_size"              : 0.0001,
        "pip_digits"            : 5,
        "point_size"            : 0.00001,
        "digits"                : 5,
        "pip_value_per_lot"     : 10.0,
        "contract_size"         : 100_000,
        "min_lot"               : 0.001,
        "max_lot"               : 5.0,
        "lot_step"              : 0.001,
        "spread_typical_pips"   : 1.5,
        "spread_max_pips"       : 5.0,
        "margin_pct"            : 0.2,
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
        "swap_long"             : -3.0,
        "swap_short"            : 1.0,
        "yfinance_ticker"       : "GBPUSD=X",
        "alpha_vantage_ticker"  : "GBP",
        "coingecko_id"          : None,
        "priority"              : 1,
        "signal_min_confidence" : 0.58,
        "max_positions"         : 3,
        "magic_number"          : 220006,
        "correlated_with"       : ["EURUSD"],
        "tags"                  : ["forex", "major", "cable"],
    },

    "USDJPY": {
        "display_name"          : "USD / JPY (Deriv)",
        "canonical"             : "USDJPY",
        "broker"                : "deriv",
        "category"              : "forex",
        "base_currency"         : "USD",
        "quote_currency"        : "JPY",
        "pip_size"              : 0.01,
        "pip_digits"            : 3,
        "point_size"            : 0.001,
        "digits"                : 3,
        "pip_value_per_lot"     : 9.09,
        "contract_size"         : 100_000,
        "min_lot"               : 0.001,
        "max_lot"               : 5.0,
        "lot_step"              : 0.001,
        "spread_typical_pips"   : 1.0,
        "spread_max_pips"       : 3.5,
        "margin_pct"            : 0.2,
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
        "optimal_sessions"      : ["ASIA", "LONDON"],
        "avoid_sessions"        : [],
        "volatility_profile"    : "low",
        "swap_long"             : 3.5,
        "swap_short"            : -5.5,
        "yfinance_ticker"       : "JPY=X",
        "alpha_vantage_ticker"  : "JPY",
        "coingecko_id"          : None,
        "priority"              : 1,
        "signal_min_confidence" : 0.58,
        "max_positions"         : 3,
        "magic_number"          : 220007,
        "correlated_with"       : [],
        "tags"                  : ["forex", "major", "jpy"],
    },

    # ─── SYNTHETIC INDICES (Deriv exclusive) ──────────────────────────────────
    "Volatility 75 Index": {
        "display_name"          : "Volatility 75 Index (V75 Synthetic)",
        "canonical"             : "Volatility 75 Index",
        "broker"                : "deriv",
        "category"              : "synthetic",
        "base_currency"         : "USD",
        "quote_currency"        : "USD",
        "pip_size"              : 0.01,
        "pip_digits"            : 4,
        "point_size"            : 0.001,
        "digits"                : 4,
        # V75 pip value imefungwa na bei ya soko — hii ni approximate
        # Kwa bei 1000: pip_value ≈ 0.001 USD per 0.01 lot
        "pip_value_per_lot"     : 0.10,         # Approximate kwa bei ya kawaida
        "contract_size"         : 1,
        "min_lot"               : 0.001,        # ✅ Min lot 0.001
        "max_lot"               : 5.0,          # ✅ Max lot 5.0
        "lot_step"              : 0.001,
        "spread_typical_pips"   : 0.0,          # V75 haina fixed spread
        "spread_max_pips"       : 0.0,
        "margin_pct"            : 5.0,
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
        "swap_long"             : 0.0,
        "swap_short"            : 0.0,
        "yfinance_ticker"       : None,
        "alpha_vantage_ticker"  : None,
        "coingecko_id"          : None,
        "deriv_symbol"          : "R_75",       # Deriv WebSocket symbol
        "priority"              : 3,
        "signal_min_confidence" : 0.72,         # V75 inahitaji confidence ya juu zaidi
        "max_positions"         : 2,            # Punguza max positions — hatari sana
        "magic_number"          : 220008,
        "correlated_with"       : ["Volatility 90 Index"],
        "tags"                  : ["synthetic", "v75", "deriv", "extreme_volatility"],
        "risk_warning"          : "⚠️ HATARI SANA — V75 inaweza kupanda/kushuka haraka sana",
    },

    "Volatility 90 Index": {
        "display_name"          : "Volatility 90 Index (V90 Synthetic)",
        "canonical"             : "Volatility 90 Index",
        "broker"                : "deriv",
        "category"              : "synthetic",
        "base_currency"         : "USD",
        "quote_currency"        : "USD",
        "pip_size"              : 0.01,
        "pip_digits"            : 4,
        "point_size"            : 0.001,
        "digits"                : 4,
        "pip_value_per_lot"     : 0.10,
        "contract_size"         : 1,
        "min_lot"               : 0.001,
        "max_lot"               : 5.0,
        "lot_step"              : 0.001,
        "spread_typical_pips"   : 0.0,
        "spread_max_pips"       : 0.0,
        "margin_pct"            : 5.0,
        "default_sl_pips"       : 400,
        "default_tp_pips"       : 800,
        "sl_atr_multiplier"     : 2.0,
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
        "swap_long"             : 0.0,
        "swap_short"            : 0.0,
        "yfinance_ticker"       : None,
        "alpha_vantage_ticker"  : None,
        "coingecko_id"          : None,
        "deriv_symbol"          : "R_90",
        "priority"              : 4,
        "signal_min_confidence" : 0.75,         # V90 inahitaji confidence ya juu sana
        "max_positions"         : 1,            # Max 1 position — hatari kubwa sana
        "magic_number"          : 220009,
        "correlated_with"       : ["Volatility 75 Index"],
        "tags"                  : ["synthetic", "v90", "deriv", "ultra_volatile"],
        "risk_warning"          : "⚠️⚠️ HATARI KUBWA SANA — V90 ni ya wataalamu tu",
    },

    "OIL_CRUDE": {
        "display_name"          : "US Crude Oil / WTI (Deriv)",
        "canonical"             : "OIL_CRUDE",
        "broker"                : "deriv",
        "category"              : "commodity",
        "base_currency"         : "OIL",
        "quote_currency"        : "USD",
        "pip_size"              : 0.01,
        "pip_digits"            : 3,
        "point_size"            : 0.001,
        "digits"                : 3,
        "pip_value_per_lot"     : 10.0,         # $10 per pip kwa standard lot
        "contract_size"         : 1000,         # 1000 bareli kwa standard lot
        "min_lot"               : 0.001,
        "max_lot"               : 5.0,
        "lot_step"              : 0.001,
        "spread_typical_pips"   : 3.0,
        "spread_max_pips"       : 10.0,
        "margin_pct"            : 2.0,
        "default_sl_pips"       : 100,
        "default_tp_pips"       : 200,
        "sl_atr_multiplier"     : 1.2,
        "tp_rr_ratio"           : 2.0,
        "trailing_pips"         : 80,
        "trailing_step_pips"    : 8,
        "is_jpy_pair"           : False,
        "is_crypto"             : False,
        "is_synthetic"          : False,
        "is_24h"                : False,
        "trading_hours_utc"     : (0, 23),      # Mon-Fri karibu saa zote
        "optimal_sessions"      : ["LONDON", "NEW_YORK", "OVERLAP"],
        "avoid_sessions"        : [],
        "volatility_profile"    : "high",
        "swap_long"             : -3.0,
        "swap_short"            : -2.0,
        "yfinance_ticker"       : "CL=F",
        "alpha_vantage_ticker"  : "WTI",
        "coingecko_id"          : None,
        "deriv_symbol"          : "OIL_CRUDE",
        "priority"              : 3,
        "signal_min_confidence" : 0.65,
        "max_positions"         : 2,
        "magic_number"          : 220010,
        "correlated_with"       : ["USDJPY"],
        "tags"                  : ["commodity", "oil", "crude", "energy", "wti"],
    },
}

# ─── Symbols zote zilizojumlishwa ──────────────────────────────────────────────
ALL_SYMBOLS: List[str] = list(EXNESS_SYMBOLS.keys()) + list(DERIV_SYMBOLS.keys())
ALL_EXNESS_SYMBOLS: List[str] = list(EXNESS_SYMBOLS.keys())
ALL_DERIV_SYMBOLS: List[str]  = list(DERIV_SYMBOLS.keys())

# Dictionary moja inayojumuisha zote (kwa upatikanaji wa haraka)
ACTIVE_SYMBOLS: Dict[str, Dict[str, Any]] = {**EXNESS_SYMBOLS, **DERIV_SYMBOLS}

# Makundi kwa aina
FOREX_SYMBOLS     : List[str] = [s for s, d in ACTIVE_SYMBOLS.items() if d["category"] == "forex"]
CRYPTO_SYMBOLS    : List[str] = [s for s, d in ACTIVE_SYMBOLS.items() if d["category"] == "crypto"]
INDEX_SYMBOLS     : List[str] = [s for s, d in ACTIVE_SYMBOLS.items() if d["category"] == "index"]
COMMODITY_SYMBOLS : List[str] = [s for s, d in ACTIVE_SYMBOLS.items() if d["category"] == "commodity"]
SYNTHETIC_SYMBOLS : List[str] = [s for s, d in ACTIVE_SYMBOLS.items() if d["category"] == "synthetic"]

# Magic numbers registry
MAGIC_NUMBERS: Dict[str, int] = {s: d["magic_number"] for s, d in ACTIVE_SYMBOLS.items()}

# ==============================================================================
# SEHEMU 6: PRICE-TO-PIP ENGINE — MAHESABU YA PIP KWA KILA SYMBOL
# ==============================================================================
"""
PRICE-TO-PIP ENGINE:
Kazi ya sehemu hii ni kubadilisha umbali wa bei (price distance) kuwa pips
na kinyume chake — kubadilisha pips kuwa umbali wa bei (price distance).

MFUMO:
    price_distance_to_pips(symbol, price_distance)  → pips (float)
    pips_to_price_distance(symbol, pips)            → price distance (float)
    pip_value_usd(symbol, lot_size, current_price)  → USD value per pip (float)
    calculate_sl_tp_prices(symbol, entry, direction, sl_pips, tp_pips) → (sl_price, tp_price)
    price_distance_to_money(symbol, lot, price_dist, direction) → USD profit/loss
"""

def price_distance_to_pips(symbol: str, price_distance: float) -> float:
    """
    Badilisha umbali wa bei (price distance) kuwa pips.
    Mfano: EURUSD, price_distance=0.0050 → 50.0 pips
    Mfano: USDJPY, price_distance=0.50   → 50.0 pips
    Mfano: XAUUSD(m), price_distance=15.0 → 150.0 pips
    """
    spec = ACTIVE_SYMBOLS.get(symbol, {})
    pip_size = float(spec.get("pip_size", 0.0001))
    if pip_size <= 0:
        return 0.0
    return abs(price_distance) / pip_size

def pips_to_price_distance(symbol: str, pips: float) -> float:
    """
    Badilisha pips kuwa umbali wa bei (price distance).
    Mfano: EURUSD, 50 pips → 0.0050
    Mfano: USDJPY, 50 pips → 0.50
    Mfano: XAUUSD(m), 150 pips → 15.0
    """
    spec = ACTIVE_SYMBOLS.get(symbol, {})
    pip_size = float(spec.get("pip_size", 0.0001))
    return abs(pips) * pip_size

def pip_value_usd(symbol: str, lot_size: float = 1.0,
                  current_price: float = 0.0,
                  account_currency: str = "USD") -> float:
    """
    Hesabu thamani ya pip moja kwa USD kwa lot maalum.
    
    Kanuni za kuhesabu:
    - Quote currency = USD (EURUSD, GBPUSD, XAUUSD):
        pip_value = pip_size × contract_size × lot_size
    - Quote currency = JPY (USDJPY):
        pip_value = (pip_size × contract_size × lot_size) / current_price
    - Synthetic/Index (USD/USD):
        pip_value = pip_size × contract_size × lot_size
    """
    spec = ACTIVE_SYMBOLS.get(symbol, {})
    if not spec:
        return 0.0

    pip_size      = float(spec.get("pip_size", 0.0001))
    contract_size = float(spec.get("contract_size", 100_000))
    is_jpy        = bool(spec.get("is_jpy_pair", False))
    is_synthetic  = bool(spec.get("is_synthetic", False))

    # Kwa JPY pairs: divide na current price kugeuza JPY → USD
    if is_jpy and current_price > 0:
        pv = (pip_size * contract_size * lot_size) / current_price
    elif is_synthetic:
        # Synthetic indices: pip_value imewekwa moja kwa moja
        pv = float(spec.get("pip_value_per_lot", 0.10)) * lot_size
    else:
        # Quote = USD: moja kwa moja
        pv = pip_size * contract_size * lot_size

    return round(pv, 6)

def calculate_sl_tp_prices(
    symbol: str,
    entry_price: float,
    direction: str,               # "BUY" au "SELL"
    sl_pips: float,
    tp_pips: float,
    use_rr: bool = False,         # True = tumia RR ratio badala ya tp_pips
    rr_ratio: float = 2.0,        # Risk:Reward ratio
) -> Tuple[float, float]:
    """
    Hesabu bei halisi za SL na TP kutoka kwa pips.
    Inarudisha (sl_price, tp_price).
    
    Mfano BUY EURUSD @ 1.10000, SL=50pips, TP=100pips:
        SL = 1.10000 - 0.0050 = 1.09500
        TP = 1.10000 + 0.0100 = 1.11000
    """
    if use_rr:
        tp_pips = sl_pips * rr_ratio

    sl_dist = pips_to_price_distance(symbol, sl_pips)
    tp_dist = pips_to_price_distance(symbol, tp_pips)

    spec = ACTIVE_SYMBOLS.get(symbol, {})
    digits = int(spec.get("pip_digits", 5))

    if direction.upper() == "BUY":
        sl_price = round(entry_price - sl_dist, digits)
        tp_price = round(entry_price + tp_dist, digits)
    else:  # SELL
        sl_price = round(entry_price + sl_dist, digits)
        tp_price = round(entry_price - tp_dist, digits)

    return sl_price, tp_price

def calculate_pending_order_price(
    symbol: str,
    current_price: float,
    order_type: str,              # "BUY_LIMIT", "BUY_STOP", "SELL_LIMIT", "SELL_STOP"
    pips_away: float,             # Pips kutoka kwa bei ya sasa
) -> float:
    """
    Hesabu bei ya pending order kutoka pips.
    
    BUY_LIMIT   → Chini ya bei ya sasa (unataka kununua bei nafuu)
    BUY_STOP    → Juu ya bei ya sasa (unataka kununua baada ya kuvunja)
    SELL_LIMIT  → Juu ya bei ya sasa (unataka kuuza bei ya juu)
    SELL_STOP   → Chini ya bei ya sasa (unataka kuuza baada ya kuvunjwa chini)
    """
    dist = pips_to_price_distance(symbol, abs(pips_away))
    spec = ACTIVE_SYMBOLS.get(symbol, {})
    digits = int(spec.get("pip_digits", 5))

    ot = order_type.upper()
    if ot == "BUY_LIMIT":
        return round(current_price - dist, digits)
    elif ot == "BUY_STOP":
        return round(current_price + dist, digits)
    elif ot == "SELL_LIMIT":
        return round(current_price + dist, digits)
    elif ot == "SELL_STOP":
        return round(current_price - dist, digits)
    else:
        return current_price

def price_to_money(
    symbol: str,
    lot_size: float,
    price_distance: float,
    current_price: float = 0.0,
) -> float:
    """
    Badilisha price distance kuwa pesa (USD).
    
    Mfano: EURUSD, lot=0.1, price_distance=0.0050 → $5.00
    Mfano: XAUUSD, lot=0.01, price_distance=10.0 → $10.00
    """
    pips = price_distance_to_pips(symbol, price_distance)
    pv   = pip_value_usd(symbol, lot_size, current_price)
    return round(pips * pv, 4)

def pips_to_money(
    symbol: str,
    lot_size: float,
    pips: float,
    current_price: float = 0.0,
) -> float:
    """
    Badilisha pips kuwa pesa (USD).
    Mfano: EURUSD, lot=1.0, pips=100 → $100.00
    """
    pv = pip_value_usd(symbol, lot_size, current_price)
    return round(abs(pips) * pv, 4)

# ==============================================================================
# SEHEMU 7: AI DYNAMIC LOT SIZING — HESABU YA LOT KWA AKILI
# ==============================================================================

LOT_CONFIG: Dict[str, Any] = {
    # ─── Mipaka ya Lot ────────────────────────────────────────────────────────
    "GLOBAL_MIN_LOT"            : 0.001,    # ✅ Ndogo kabisa duniani
    "GLOBAL_MAX_LOT"            : 5.0,      # ✅ Kubwa kabisa
    "LOT_DECIMAL_PLACES"        : 3,        # 0.001 precision

    # ─── Risk Percentages ─────────────────────────────────────────────────────
    "BASE_RISK_PCT"             : 0.01,     # 1% ya balance kwa trade moja
    "MIN_RISK_PCT"              : 0.005,    # 0.5% minimum
    "MAX_RISK_PCT_PER_TRADE"    : 0.02,     # 2% maximum kwa trade moja
    "MAX_TOTAL_RISK_PCT"        : 0.06,     # 6% ya equity kwa positions zote

    # ─── AI Scaling — Balance Tiers ───────────────────────────────────────────
    # Kila tier ina risk_pct tofauti kulingana na balance
    "AI_SCALING_FACTORS": {
        "balance_tiers": [
            # min balance, max balance, base_lot, risk_pct
            {"min": 0,       "max": 50,      "base_lot": 0.001, "risk_pct": 0.010},
            {"min": 50,      "max": 100,     "base_lot": 0.001, "risk_pct": 0.010},
            {"min": 100,     "max": 200,     "base_lot": 0.002, "risk_pct": 0.010},
            {"min": 200,     "max": 500,     "base_lot": 0.003, "risk_pct": 0.010},
            {"min": 500,     "max": 1_000,   "base_lot": 0.005, "risk_pct": 0.010},
            {"min": 1_000,   "max": 2_500,   "base_lot": 0.010, "risk_pct": 0.010},
            {"min": 2_500,   "max": 5_000,   "base_lot": 0.020, "risk_pct": 0.010},
            {"min": 5_000,   "max": 10_000,  "base_lot": 0.050, "risk_pct": 0.010},
            {"min": 10_000,  "max": 25_000,  "base_lot": 0.100, "risk_pct": 0.010},
            {"min": 25_000,  "max": 1e9,     "base_lot": 0.200, "risk_pct": 0.010},
        ],

        # ── Multipliers za Signal Confidence ─────────────────────────────────
        "confidence_multipliers": {
            "ultra"    : 1.40,  # Confidence ≥ 0.90 — ishara bora kabisa
            "extreme"  : 1.25,  # Confidence ≥ 0.85
            "high"     : 1.10,  # Confidence ≥ 0.75
            "medium"   : 1.00,  # Confidence ≥ 0.60
            "low"      : 0.75,  # Confidence ≥ 0.45
            "minimal"  : 0.50,  # Confidence < 0.45 (karibu usifungue)
        },

        # ── Multipliers za Volatility ─────────────────────────────────────────
        "volatility_multipliers": {
            "extremely_low" : 1.20,  # Volatility ndogo sana → ongeza lot kidogo
            "low"           : 1.10,
            "normal"        : 1.00,
            "elevated"      : 0.85,
            "high"          : 0.70,
            "extreme"       : 0.50,  # Volatility kubwa sana → punguza sana
        },

        # ── Multipliers za Session ────────────────────────────────────────────
        "session_multipliers": {
            "OVERLAP"   : 1.10,  # London+NY overlap: liquidity kubwa
            "LONDON"    : 1.00,
            "NEW_YORK"  : 1.00,
            "ASIA"      : 0.80,  # Asia: liquidity ndogo
            "OFF_PEAK"  : 0.60,  # Off-peak: punguza sana
            "ALL"       : 1.00,  # Crypto na synthetic
        },

        # ── Multipliers za Win/Loss Streak ────────────────────────────────────
        "streak_multipliers": {
            "loss_4_plus" : 0.40,  # Hasara 4+: simama karibu
            "loss_3"      : 0.55,
            "loss_2"      : 0.70,
            "loss_1"      : 0.85,
            "neutral"     : 1.00,
            "win_3"       : 1.05,
            "win_5_plus"  : 1.10,
        },

        # ── Punguzo la Drawdown ───────────────────────────────────────────────
        "drawdown_reduction": {
            "dd_5pct"  : 0.80,  # Drawdown 5%  → lots -20%
            "dd_10pct" : 0.60,  # Drawdown 10% → lots -40%
            "dd_15pct" : 0.40,  # Drawdown 15% → lots -60%
            "dd_20pct" : 0.20,  # Drawdown 20% → karibu kusimama
        },
    },

    # ─── Symbol-Specific Overrides ────────────────────────────────────────────
    "SYMBOL_LOT_OVERRIDES": {
        "Volatility 75 Index": {
            "min_lot"         : 0.001,
            "lot_step"        : 0.001,
            "max_lot"         : 2.0,
            "risk_multiplier" : 0.40,   # V75 ni hatari — punguza lot sana
        },
        "Volatility 90 Index": {
            "min_lot"         : 0.001,
            "lot_step"        : 0.001,
            "max_lot"         : 1.0,
            "risk_multiplier" : 0.25,   # V90 ni hatari zaidi — punguza zaidi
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
        "OIL_CRUDE": {
            "min_lot"         : 0.001,
            "lot_step"        : 0.001,
            "max_lot"         : 3.0,
            "risk_multiplier" : 0.70,
        },
    },

    # ─── Usalama wa Margin ────────────────────────────────────────────────────
    "MARGIN_SAFETY_BUFFER_PCT"          : 0.30,
    "MAX_EXPOSURE_TO_EQUITY_PCT"        : 0.80,
    "NEVER_EXCEED_MARGIN_CALL_THRESHOLD": True,
}

def get_lot_bounds(symbol: str) -> Tuple[float, float, float]:
    """Rudisha (min_lot, max_lot, lot_step) kwa symbol fulani."""
    spec = ACTIVE_SYMBOLS.get(symbol, {})
    overrides = LOT_CONFIG["SYMBOL_LOT_OVERRIDES"].get(symbol, {})

    min_lot  = float(overrides.get("min_lot",  spec.get("min_lot",  0.001)))
    max_lot  = float(overrides.get("max_lot",  spec.get("max_lot",  5.0)))
    lot_step = float(overrides.get("lot_step", spec.get("lot_step", 0.001)))

    # Enforce global bounds
    min_lot  = max(min_lot,  LOT_CONFIG["GLOBAL_MIN_LOT"])
    max_lot  = min(max_lot,  LOT_CONFIG["GLOBAL_MAX_LOT"])

    return min_lot, max_lot, lot_step

def compute_lot_size_ai(
    balance            : float,
    profit_pnl         : float    = 0.0,
    symbol             : str      = "EURUSD",
    sl_pips            : float    = 100.0,
    signal_confidence  : float    = 0.65,
    volatility_regime  : str      = "normal",
    session            : str      = "LONDON",
    consecutive_losses : int      = 0,
    consecutive_wins   : int      = 0,
    drawdown_pct       : float    = 0.0,
    current_price      : float    = 0.0,
    trading_mode       : str      = "INTRADAY",
) -> float:
    """
    AI Dynamic Lot Size Calculator — hesabu lot size kwa akili kamili.

    Mchakato:
        1. Pata tier ya balance
        2. Hesabu risk amount (balance × risk_pct)
        3. Hesabu base lot = risk_amount / (sl_pips × pip_value)
        4. Weka multipliers: confidence, volatility, session, streak, drawdown
        5. Weka punguzo la trading_mode (scalp=ndogo, swing=kubwa zaidi)
        6. Clamp ndani ya min/max ya symbol

    Returns:
        float: Lot size iliyohesabiwa kwa usahihi
    """
    # ── Usalama wa Msingi ───────────────────────────────────────────────────
    if balance <= 0 or sl_pips <= 0:
        return get_lot_bounds(symbol)[0]  # Rudisha min lot

    # ── Override ya Symbol ──────────────────────────────────────────────────
    overrides = LOT_CONFIG["SYMBOL_LOT_OVERRIDES"].get(symbol, {})
    risk_mult = float(overrides.get("risk_multiplier", 1.0))

    # ── Pata Tier ya Balance ────────────────────────────────────────────────
    ai = LOT_CONFIG["AI_SCALING_FACTORS"]
    tiers = ai["balance_tiers"]
    selected_tier = tiers[0]
    for tier in tiers:
        if tier["min"] <= balance < tier["max"]:
            selected_tier = tier
            break

    risk_pct = float(selected_tier["risk_pct"]) * risk_mult

    # ── Punguzo la Drawdown ─────────────────────────────────────────────────
    dd_r = ai["drawdown_reduction"]
    if drawdown_pct >= 0.20:
        risk_pct *= float(dd_r["dd_20pct"])
    elif drawdown_pct >= 0.15:
        risk_pct *= float(dd_r["dd_15pct"])
    elif drawdown_pct >= 0.10:
        risk_pct *= float(dd_r["dd_10pct"])
    elif drawdown_pct >= 0.05:
        risk_pct *= float(dd_r["dd_5pct"])

    # ── Clamp Risk PCT ──────────────────────────────────────────────────────
    risk_pct = max(LOT_CONFIG["MIN_RISK_PCT"],
                   min(LOT_CONFIG["MAX_RISK_PCT_PER_TRADE"], risk_pct))

    # ── Equity na Risk Amount ───────────────────────────────────────────────
    equity      = balance + max(profit_pnl, 0)  # Ongeza profit ikiwa ipo
    risk_amount = equity * risk_pct

    # ── Pip Value ───────────────────────────────────────────────────────────
    pv = pip_value_usd(symbol, 1.0, current_price)
    if pv <= 0:
        # Fallback pip values
        spec = ACTIVE_SYMBOLS.get(symbol, {})
        pv = float(spec.get("pip_value_per_lot", 10.0))
    if pv <= 0:
        pv = 10.0

    # ── Base Lot ────────────────────────────────────────────────────────────
    raw_lot = risk_amount / (sl_pips * pv)

    # ── Multiplier za Confidence ────────────────────────────────────────────
    cm = ai["confidence_multipliers"]
    if signal_confidence >= 0.90:
        conf_factor = float(cm["ultra"])
    elif signal_confidence >= 0.85:
        conf_factor = float(cm["extreme"])
    elif signal_confidence >= 0.75:
        conf_factor = float(cm["high"])
    elif signal_confidence >= 0.60:
        conf_factor = float(cm["medium"])
    elif signal_confidence >= 0.45:
        conf_factor = float(cm["low"])
    else:
        conf_factor = float(cm["minimal"])

    # ── Multiplier za Volatility ────────────────────────────────────────────
    vol_factor = float(ai["volatility_multipliers"].get(volatility_regime, 1.0))

    # ── Multiplier za Session ───────────────────────────────────────────────
    sess_factor = float(ai["session_multipliers"].get(session, 1.0))

    # ── Multiplier za Streak ────────────────────────────────────────────────
    sm = ai["streak_multipliers"]
    if consecutive_losses >= 4:
        streak_factor = float(sm["loss_4_plus"])
    elif consecutive_losses == 3:
        streak_factor = float(sm["loss_3"])
    elif consecutive_losses == 2:
        streak_factor = float(sm["loss_2"])
    elif consecutive_losses == 1:
        streak_factor = float(sm["loss_1"])
    elif consecutive_wins >= 5:
        streak_factor = float(sm["win_5_plus"])
    elif consecutive_wins >= 3:
        streak_factor = float(sm["win_3"])
    else:
        streak_factor = float(sm["neutral"])

    # ── Trading Mode Multiplier ─────────────────────────────────────────────
    mode_multipliers = {
        "SCALPING"      : 0.80,   # Scalp: lots ndogo (haraka, hatari)
        "INTRADAY"      : 1.00,   # Intraday: standard
        "SWING"         : 1.15,   # Swing: lot kubwa zaidi (SL kubwa pia)
        "LONG_POSITION" : 1.30,   # Long term: lot kubwa (SL kubwa sana)
    }
    mode_factor = float(mode_multipliers.get(trading_mode.upper(), 1.0))

    # ── Hesabu ya Final Lot ─────────────────────────────────────────────────
    final_lot = (raw_lot
                 * conf_factor
                 * vol_factor
                 * sess_factor
                 * streak_factor
                 * mode_factor)

    # ── Clamp kwa Symbol Bounds ─────────────────────────────────────────────
    min_lot, max_lot, lot_step = get_lot_bounds(symbol)

    # Round to nearest lot_step
    if lot_step > 0:
        final_lot = round(round(final_lot / lot_step) * lot_step,
                          LOT_CONFIG["LOT_DECIMAL_PLACES"])

    final_lot = max(min_lot, min(max_lot, final_lot))

    return float(final_lot)

# ==============================================================================
# SEHEMU 8: TRADING MODES — SCALP, INTRADAY, SWING, LONG POSITION
# ==============================================================================

TRADING_MODES: Dict[str, Dict[str, Any]] = {

    # ─── SCALPING: Ishara za Haraka ───────────────────────────────────────────
    "SCALPING": {
        "description"           : "Scalping — biashara ndogo za haraka (dakika 1-15)",
        "min_timeframe"         : "M1",
        "primary_timeframe"     : "M5",
        "secondary_timeframe"   : "M15",
        "max_trade_duration_min": 30,       # Max dakika 30
        "typical_sl_pips"       : {
            "forex"     : 10,   # Pips 10 kwa forex
            "gold"      : 50,   # Pips 50 kwa gold
            "index"     : 30,   # Pips 30 kwa index
            "crypto"    : 200,  # Pips 200 kwa crypto
            "synthetic" : 200,
            "oil"       : 30,
        },
        "typical_tp_pips"       : {
            "forex"     : 15,
            "gold"      : 80,
            "index"     : 50,
            "crypto"    : 350,
            "synthetic" : 350,
            "oil"       : 50,
        },
        "rr_ratio"              : 1.5,      # 1:1.5 RR kwa scalp
        "min_confidence"        : 0.65,     # Confidence ya juu inahitajika
        "lot_multiplier"        : 0.80,
        "required_conditions"   : [
            "kill_zone_active",             # Lazima iwe kwenye kill zone
            "spread_acceptable",            # Spread si kubwa sana
            "volume_above_average",         # Volume ya juu ya wastani
        ],
        "best_symbols"          : ["EURUSDm", "EURUSD", "GBPUSDm", "GBPUSD",
                                   "XAUUSDm", "XAUUSD", "Volatility 75 Index"],
        "avoid_conditions"      : ["news_within_30min", "low_liquidity", "weekend"],
        "entry_types"           : ["MARKET", "LIMIT"],
        "emoji"                 : "⚡",
    },

    # ─── INTRADAY: Biashara za Siku ────────────────────────────────────────────
    "INTRADAY": {
        "description"           : "Intraday — biashara za siku moja (saa 1-8)",
        "min_timeframe"         : "M15",
        "primary_timeframe"     : "H1",
        "secondary_timeframe"   : "H4",
        "max_trade_duration_min": 480,      # Max saa 8
        "typical_sl_pips"       : {
            "forex"     : 30,
            "gold"      : 150,
            "index"     : 80,
            "crypto"    : 500,
            "synthetic" : 500,
            "oil"       : 80,
        },
        "typical_tp_pips"       : {
            "forex"     : 60,
            "gold"      : 300,
            "index"     : 160,
            "crypto"    : 1000,
            "synthetic" : 1000,
            "oil"       : 160,
        },
        "rr_ratio"              : 2.0,
        "min_confidence"        : 0.58,
        "lot_multiplier"        : 1.00,
        "required_conditions"   : [
            "mtf_alignment",
            "session_active",
            "spread_acceptable",
        ],
        "best_symbols"          : [
            "XAUUSDm", "XAUUSD", "EURUSDm", "EURUSD",
            "GBPUSDm", "GBPUSD", "USTECHm", "USTECH",
            "US30m", "US30", "USDJPYm", "USDJPY",
        ],
        "avoid_conditions"      : ["high_impact_news_active", "weekend"],
        "entry_types"           : ["MARKET", "LIMIT", "BUY_STOP", "SELL_STOP"],
        "emoji"                 : "📊",
    },

    # ─── SWING TRADING: Biashara za Siku Kadhaa ─────────────────────────────
    "SWING": {
        "description"           : "Swing Trading — biashara za siku 2-10",
        "min_timeframe"         : "H4",
        "primary_timeframe"     : "H4",
        "secondary_timeframe"   : "D1",
        "max_trade_duration_min": 14400,    # Max siku 10
        "typical_sl_pips"       : {
            "forex"     : 80,
            "gold"      : 300,
            "index"     : 200,
            "crypto"    : 1500,
            "synthetic" : 1000,
            "oil"       : 200,
        },
        "typical_tp_pips"       : {
            "forex"     : 200,
            "gold"      : 750,
            "index"     : 500,
            "crypto"    : 4000,
            "synthetic" : 2500,
            "oil"       : 500,
        },
        "rr_ratio"              : 2.5,
        "min_confidence"        : 0.62,
        "lot_multiplier"        : 1.15,
        "required_conditions"   : [
            "h4_trend_confirmed",
            "daily_bias_aligned",
            "major_support_resistance",
        ],
        "best_symbols"          : [
            "XAUUSDm", "XAUUSD", "BTCUSDm", "BTCUSD",
            "EURUSDm", "EURUSD", "GBPUSDm", "GBPUSD",
            "USTECHm", "USTECH", "US30m", "US30",
        ],
        "avoid_conditions"      : ["choppy_market", "no_clear_structure"],
        "entry_types"           : ["LIMIT", "BUY_LIMIT", "SELL_LIMIT",
                                   "BUY_STOP", "SELL_STOP"],
        "emoji"                 : "🔄",
    },

    # ─── LONG POSITION: Biashara za Muda Mrefu ────────────────────────────────
    "LONG_POSITION": {
        "description"           : "Long Position — biashara za wiki hadi miezi (position trading)",
        "min_timeframe"         : "D1",
        "primary_timeframe"     : "D1",
        "secondary_timeframe"   : "W1",
        "max_trade_duration_min": 43200,    # Max miezi 1 (30 days)
        "typical_sl_pips"       : {
            "forex"     : 200,
            "gold"      : 800,
            "index"     : 500,
            "crypto"    : 5000,
            "synthetic" : 2000,
            "oil"       : 500,
        },
        "typical_tp_pips"       : {
            "forex"     : 600,
            "gold"      : 2500,
            "index"     : 1500,
            "crypto"    : 15000,
            "synthetic" : 6000,
            "oil"       : 1500,
        },
        "rr_ratio"              : 3.0,
        "min_confidence"        : 0.70,
        "lot_multiplier"        : 1.30,
        "required_conditions"   : [
            "weekly_trend_confirmed",
            "macro_bias_aligned",
            "strong_fundamental_case",
        ],
        "best_symbols"          : [
            "XAUUSDm", "XAUUSD", "BTCUSDm", "BTCUSD",
            "EURUSDm", "EURUSD", "USTECHm", "USTECH",
        ],
        "avoid_conditions"      : ["high_uncertainty", "central_bank_meetings_soon"],
        "entry_types"           : ["LIMIT", "BUY_LIMIT", "SELL_LIMIT"],
        "emoji"                 : "🏔️",
    },
}

# ─── Mipangilio ya Pending Orders ─────────────────────────────────────────────
PENDING_ORDER_CONFIG: Dict[str, Any] = {
    # Aina za pending orders zinazosaidiwa
    "SUPPORTED_TYPES"           : [
        "BUY_LIMIT",   # Nunua chini ya bei ya sasa
        "BUY_STOP",    # Nunua juu ya bei ya sasa (breakout)
        "SELL_LIMIT",  # Uza juu ya bei ya sasa
        "SELL_STOP",   # Uza chini ya bei ya sasa (breakdown)
    ],

    # Umbali wa chini kabisa kutoka bei ya sasa (kwa pips) kwa pending order
    "MIN_DISTANCE_PIPS"         : {
        "forex"     : 5.0,
        "gold"      : 20.0,
        "index"     : 10.0,
        "crypto"    : 100.0,
        "synthetic" : 50.0,
        "oil"       : 15.0,
    },

    # Muda wa kuisha kwa pending order
    "DEFAULT_EXPIRY_HOURS"      : 24,
    "SCALP_EXPIRY_HOURS"        : 4,
    "SWING_EXPIRY_HOURS"        : 72,

    # Weka au la SL/TP moja kwa moja kwenye pending order
    "SET_SL_ON_PENDING"         : True,
    "SET_TP_ON_PENDING"         : True,

    # Auto-manage pending orders
    "AUTO_CANCEL_IF_OBSOLETE"   : True,   # Futa kama market imeenda mbali
    "OBSOLETE_DISTANCE_MULT"    : 3.0,    # Futa kama pending iko ≥ 3x umbali wake
}

# ==============================================================================
# SEHEMU 9: POSITION MANAGEMENT
# ==============================================================================

POSITION_CONFIG: Dict[str, Any] = {
    # ─── Mipaka ya Positions ──────────────────────────────────────────────────
    "MAX_POSITIONS_PER_SYMBOL"  : 3,
    "MAX_TOTAL_POSITIONS"       : 30,   # Zote kwa brokers wote wawili
    "MAX_POSITIONS_PER_BROKER"  : 20,   # Max kwa broker mmoja

    # ─── Mipaka ya Exposure ───────────────────────────────────────────────────
    "MAX_EXPOSURE_SAME_DIRECTION": 4,   # Max BUY au SELL positions moja wakati

    # ─── Partial Close ────────────────────────────────────────────────────────
    "ENABLE_PARTIAL_CLOSE"      : True,
    "PARTIAL_CLOSE_AT_R"        : 1.5,  # Funga 50% baada ya 1.5R
    "PARTIAL_CLOSE_PCT"         : 0.50,

    # ─── Break Even ───────────────────────────────────────────────────────────
    "ENABLE_BREAKEVEN"          : True,
    "BREAKEVEN_TRIGGER_R"       : 1.0,  # Move SL to entry baada ya 1R
    "BREAKEVEN_BUFFER_PIPS"     : 2.0,  # Buffer pips 2 kuzuia stop-out

    # ─── Trailing Stop ────────────────────────────────────────────────────────
    "ENABLE_TRAILING_STOP"      : True,
    "TRAILING_START_R"          : 1.5,
    "TRAILING_STEP_PIPS"        : {
        "forex"     : 5,
        "gold"      : 10,
        "index"     : 15,
        "crypto"    : 50,
        "synthetic" : 30,
        "oil"       : 10,
    },
}

# ==============================================================================
# SEHEMU 10: RISK MANAGEMENT — USIMAMIZI WA HATARI
# ==============================================================================

RISK_CONFIG: Dict[str, Any] = {
    # ─── Daily Drawdown Limits ────────────────────────────────────────────────
    "MAX_DAILY_LOSS_PCT"        : 0.05,     # 5% → simama biashara
    "MAX_WEEKLY_LOSS_PCT"       : 0.10,
    "MAX_MONTHLY_LOSS_PCT"      : 0.18,
    "MAX_CONSECUTIVE_LOSSES"    : 4,

    # ─── Trailing Drawdown (Prop Firm friendly) ───────────────────────────────
    "TRAILING_DRAWDOWN_PCT"     : 0.10,
    "CLOSE_ALL_ON_TRAILING_DD"  : True,

    # ─── Emergency Stop ───────────────────────────────────────────────────────
    "EMERGENCY_STOP"            : False,
    "EMERGENCY_DRAWDOWN_PCT"    : 0.20,
    "EMERGENCY_NOTIFY"          : True,

    # ─── Profit Targets ───────────────────────────────────────────────────────
    "DAILY_PROFIT_TARGET_PCT"   : 0.05,
    "WEEKLY_PROFIT_TARGET_PCT"  : 0.12,
    "STOP_TRADING_AFTER_TARGET" : False,

    # ─── Anti-Martingale ──────────────────────────────────────────────────────
    "ANTI_MARTINGALE"           : True,
    "ANTI_MARTINGALE_FACTOR"    : 0.80,

    # ─── Correlation Guard ────────────────────────────────────────────────────
    "MAX_CORRELATION_ALLOWED"   : 0.80,
    "CORRELATION_BLOCK_PAIRS"   : [
        ("EURUSDm", "GBPUSDm"),
        ("EURUSD",  "GBPUSD"),
        ("USTECHm", "US30m"),
        ("USTECH",  "US30"),
        ("Volatility 75 Index", "Volatility 90 Index"),
    ],

    # ─── RR na SL/TP Defaults ─────────────────────────────────────────────────
    "DEFAULT_RR_RATIO"          : 2.0,
    "MIN_RR_RATIO"              : 1.5,
    "MAX_RR_RATIO"              : 4.0,
    "SL_ATR_MULTIPLIER"         : 1.0,
    "TP_ATR_MULTIPLIER"         : 2.0,

    # ─── Spread Guard ─────────────────────────────────────────────────────────
    "MAX_SPREAD_MULTIPLIER"     : 2.5,
    "REJECT_HIGH_SPREAD"        : True,

    # ─── Time Filters ─────────────────────────────────────────────────────────
    "NO_TRADE_MINS_BEFORE_NEWS" : 30,
    "NO_TRADE_MINS_AFTER_NEWS"  : 20,
    "NO_NEW_TRADES_FRIDAY_AFTER": 16,   # UTC

    # ─── Synthetic Index Extra Safety ─────────────────────────────────────────
    "SYNTHETIC_MAX_RISK_PCT"    : 0.005,    # 0.5% kwa V75/V90 — punguza sana
    "OIL_MAX_RISK_PCT"          : 0.008,    # 0.8% kwa oil
}

# ==============================================================================
# SEHEMU 11: API CONFIGURATION — MIPANGILIO YA DATA SOURCES
# ==============================================================================

API_CONFIG: Dict[str, Any] = {
    # ─── Alpha Vantage ────────────────────────────────────────────────────────
    "alpha_vantage": {
        "enabled"       : True,
        "api_key"       : API_KEYS["ALPHA_VANTAGE"],
        "base_url"      : "https://www.alphavantage.co/query",
        "rate_limit_rpm": 5,
        "timeout_sec"   : 10,
        "retry_max"     : 3,
        "retry_delay"   : 2.0,
        "endpoints": {
            "forex_realtime" : "CURRENCY_EXCHANGE_RATE",
            "forex_intraday" : "FX_INTRADAY",
            "forex_daily"    : "FX_DAILY",
            "global_quote"   : "GLOBAL_QUOTE",
            "rsi"            : "RSI",
            "macd"           : "MACD",
            "bbands"         : "BBANDS",
            "atr"            : "ATR",
            "adx"            : "ADX",
        },
    },

    # ─── CoinGecko ────────────────────────────────────────────────────────────
    "coingecko": {
        "enabled"       : True,
        "api_key"       : API_KEYS["COINGECKO"],
        "base_url"      : "https://api.coingecko.com/api/v3",
        "rate_limit_rpm": 10,
        "timeout_sec"   : 10,
        "retry_max"     : 3,
        "retry_delay"   : 3.0,
        "endpoints": {
            "price"         : "/simple/price",
            "market"        : "/coins/markets",
            "historical"    : "/coins/{id}/market_chart",
            "global"        : "/global",
        },
        "symbol_map"    : {
            "BTCUSDm" : "bitcoin",
            "BTCUSD"  : "bitcoin",
        },
    },

    # ─── yfinance ─────────────────────────────────────────────────────────────
    "yfinance": {
        "enabled"       : True,
        "timeout_sec"   : 15,
        "retry_max"     : 3,
        "retry_delay"   : 1.0,
        "auto_adjust"   : True,
        "valid_intervals": ["1m","2m","5m","15m","30m","60m","1h","4h","1d","1wk"],
    },

    # ─── Deriv WebSocket API ─────────────────────────────────────────────────
    "deriv": {
        "enabled"       : True,
        "api_token"     : API_KEYS["DERIV_API_TOKEN"],
        "app_id"        : API_KEYS["DERIV_APP_ID"],
        "ws_url"        : "wss://ws.binaryws.com/websockets/v3",
        "rest_url"      : "https://api.deriv.com",
        "timeout_sec"   : 15,
        "retry_max"     : 3,
        "retry_delay"   : 2.0,
        "synthetic_symbols": {
            "Volatility 75 Index"  : "R_75",
            "Volatility 90 Index"  : "R_90",
            "Volatility 10 Index"  : "R_10",
            "Volatility 25 Index"  : "R_25",
            "Volatility 50 Index"  : "R_50",
            "Volatility 100 Index" : "R_100",
        },
    },

    # ─── Finnhub ──────────────────────────────────────────────────────────────
    "finnhub": {
        "enabled"       : bool(API_KEYS["FINNHUB"]),
        "api_key"       : API_KEYS["FINNHUB"],
        "base_url"      : "https://finnhub.io/api/v1",
        "rate_limit_rpm": 30,
        "timeout_sec"   : 10,
        "retry_max"     : 2,
        "retry_delay"   : 1.5,
    },

    # ─── Twelve Data ──────────────────────────────────────────────────────────
    "twelve_data": {
        "enabled"       : bool(API_KEYS["TWELVE_DATA"]),
        "api_key"       : API_KEYS["TWELVE_DATA"],
        "base_url"      : "https://api.twelvedata.com",
        "rate_limit_rpm": 8,
        "timeout_sec"   : 10,
        "retry_max"     : 2,
        "retry_delay"   : 2.0,
    },

    # ─── NewsAPI ──────────────────────────────────────────────────────────────
    "newsapi": {
        "enabled"       : bool(API_KEYS["NEWSAPI"]),
        "api_key"       : API_KEYS["NEWSAPI"],
        "base_url"      : "https://newsapi.org/v2",
        "rate_limit_rpm": 10,
        "timeout_sec"   : 10,
        "keywords"      : [
            "forex", "gold", "bitcoin", "nasdaq", "dow jones",
            "federal reserve", "ECB", "inflation", "interest rate",
            "oil", "crude", "USD", "volatility",
        ],
    },

    # ─── Cache Configuration ──────────────────────────────────────────────────
    "cache": {
        "enabled"           : True,
        "price_ttl_sec"     : 5,
        "analysis_ttl_sec"  : 60,
        "daily_ttl_sec"     : 3600,
        "ohlcv_ttl_sec"     : 300,
        "sentiment_ttl_sec" : 600,
    },
}

# ==============================================================================
# SEHEMU 12: SESSION NA KILL ZONES
# ==============================================================================

SESSION_CONFIG: Dict[str, Any] = {
    "sessions": {
        "ASIA": {
            "start_utc"     : 0,
            "end_utc"       : 9,
            "peak_start"    : 1,
            "peak_end"      : 7,
            "liquidity"     : "LOW",
            "best_symbols"  : ["USDJPYm", "USDJPY"],
            "description"   : "Tokyo & Sydney Session",
        },
        "LONDON": {
            "start_utc"     : 7,
            "end_utc"       : 16,
            "peak_start"    : 8,
            "peak_end"      : 12,
            "liquidity"     : "HIGH",
            "best_symbols"  : ["EURUSDm","EURUSD","GBPUSDm","GBPUSD",
                               "XAUUSDm","XAUUSD","USDJPYm","USDJPY"],
            "description"   : "London Session — soko kubwa zaidi duniani",
        },
        "NEW_YORK": {
            "start_utc"     : 13,
            "end_utc"       : 22,
            "peak_start"    : 13,
            "peak_end"      : 17,
            "liquidity"     : "HIGH",
            "best_symbols"  : ["EURUSDm","EURUSD","GBPUSDm","GBPUSD",
                               "USTECHm","USTECH","US30m","US30",
                               "XAUUSDm","XAUUSD"],
            "description"   : "New York Session",
        },
        "OVERLAP": {
            "start_utc"     : 13,
            "end_utc"       : 16,
            "liquidity"     : "VERY_HIGH",
            "best_symbols"  : ["EURUSDm","EURUSD","GBPUSDm","GBPUSD",
                               "XAUUSDm","XAUUSD"],
            "description"   : "London + New York Overlap — biashara nyingi sana",
        },
        "OFF_PEAK": {
            "start_utc"     : 22,
            "end_utc"       : 0,
            "liquidity"     : "VERY_LOW",
            "best_symbols"  : [],
            "description"   : "Off-peak — epuka kabisa",
        },
        "ALL": {
            "description"   : "Masaa yote (crypto na synthetic)",
            "liquidity"     : "VARIABLE",
            "best_symbols"  : ["BTCUSDm","BTCUSD",
                               "Volatility 75 Index","Volatility 90 Index"],
        },
    },

    "kill_zones": {
        "ASIAN_KZ": {
            "start": (0, 0), "end": (4, 0),
            "priority": "MEDIUM", "bias": "NEUTRAL",
            "description": "Asian Kill Zone",
        },
        "LONDON_OPEN_KZ": {
            "start": (7, 0), "end": (9, 30),
            "priority": "VERY_HIGH", "bias": "DIRECTIONAL",
            "description": "London Open Kill Zone — sweep kubwa ya kila siku",
        },
        "LONDON_KZ": {
            "start": (7, 0), "end": (11, 0),
            "priority": "HIGH", "bias": "DIRECTIONAL",
            "description": "London Kill Zone",
        },
        "NY_OPEN_KZ": {
            "start": (13, 30), "end": (15, 0),
            "priority": "VERY_HIGH", "bias": "DIRECTIONAL",
            "description": "NY Open Kill Zone — reversals na continuations",
        },
        "NY_AM_KZ": {
            "start": (13, 30), "end": (16, 0),
            "priority": "HIGH", "bias": "DIRECTIONAL",
            "description": "New York AM Kill Zone",
        },
        "NY_PM_KZ": {
            "start": (18, 0), "end": (20, 0),
            "priority": "LOW", "bias": "REVERSAL",
            "description": "New York PM Kill Zone",
        },
        "LONDON_CLOSE": {
            "start": (15, 0), "end": (16, 30),
            "priority": "MEDIUM", "bias": "REVERSAL",
            "description": "London Close",
        },
    },

    "weekly_rules": {
        "MONDAY"    : {"caution": True,  "start_hour": 8,   "reason": "Gap risk"},
        "TUESDAY"   : {"caution": False, "best_day": True},
        "WEDNESDAY" : {"caution": False, "best_day": True},
        "THURSDAY"  : {"caution": False, "best_day": True},
        "FRIDAY"    : {"no_new_after": 16, "close_by": 17,  "caution": True},
        "SATURDAY"  : {"trading": False},
        "SUNDAY"    : {"trading": False, "resume_hour": 22},
    },
}

# ==============================================================================
# SEHEMU 13: TIMEFRAMES NA MTF CONFIGURATION
# ==============================================================================

TIMEFRAME_CONFIG: Dict[str, Any] = {
    "supported": {
        "M1"  : {"label": "1 Minute",   "seconds": 60,     "yf": "1m"},
        "M5"  : {"label": "5 Minutes",  "seconds": 300,    "yf": "5m"},
        "M15" : {"label": "15 Minutes", "seconds": 900,    "yf": "15m"},
        "M30" : {"label": "30 Minutes", "seconds": 1800,   "yf": "30m"},
        "H1"  : {"label": "1 Hour",     "seconds": 3600,   "yf": "1h"},
        "H4"  : {"label": "4 Hours",    "seconds": 14400,  "yf": "4h"},
        "D1"  : {"label": "1 Day",      "seconds": 86400,  "yf": "1d"},
        "W1"  : {"label": "1 Week",     "seconds": 604800, "yf": "1wk"},
    },
    "cascades": {
        "institutional": {
            "primary": "H4", "secondary": "H1", "entry": "M15",
            "min_bars": {"H4": 200, "H1": 200, "M15": 150},
        },
        "scalp": {
            "primary": "H1", "secondary": "M15", "entry": "M5",
            "min_bars": {"H1": 150, "M15": 100, "M5": 100},
        },
        "swing": {
            "primary": "D1", "secondary": "H4", "entry": "H1",
            "min_bars": {"D1": 200, "H4": 200, "H1": 100},
        },
        "long": {
            "primary": "W1", "secondary": "D1", "entry": "H4",
            "min_bars": {"W1": 100, "D1": 200, "H4": 200},
        },
    },
    "fetch_bars": {
        "M1": 500, "M5": 500, "M15": 400, "M30": 300,
        "H1": 300, "H4": 250, "D1": 200, "W1": 100,
    },
}

# ==============================================================================
# SEHEMU 14: SIGNAL ENGINE CONFIGURATION
# ==============================================================================

SIGNAL_CONFIG: Dict[str, Any] = {
    "CONFIDENCE_FULL"           : 0.70,
    "CONFIDENCE_REDUCED"        : 0.55,
    "CONFIDENCE_PROBE"          : 0.45,
    "MIN_CONFIDENCE"            : 0.40,

    "feature_weights": {
        "mss"               : 2.0,
        "bos"               : 1.5,
        "fvg"               : 1.2,
        "ifvg"              : 1.2,
        "bpr"               : 1.5,
        "crt"               : 1.0,
        "engulf"            : 1.0,
        "cisd"              : -0.7,
        "liquidity_sweep"   : 2.0,
        "order_block"       : 1.5,
        "breaker_block"     : 1.3,
        "volume_spike"      : 1.0,
        "volatility"        : 0.6,
        "institutional_flow": 1.3,
        "mtf_alignment"     : 1.0,
        "mtf_confluence"    : 1.2,
        "kill_zone"         : 0.8,
        "premium_discount"  : 0.7,
        "support_resistance": 0.9,
        "rsi_divergence"    : 0.8,
        "macd_cross"        : 0.7,
        "rejection_candle"  : 0.9,
    },

    "ENABLE_MTF_ANALYSIS"       : True,
    "MTF_MIN_CONFLUENCE"        : 0.55,
    "H4_REQUIRED"               : True,
    "ALLOW_COUNTER_TREND_MIN_CONFIDENCE": 0.72,

    "OB_LOOKBACK"               : 100,
    "OB_MAX_AGE"                : 200,
    "FVG_MIN_GAP_ATR_MULT"      : 0.10,
    "FVG_MAX_VISITS"            : 3,
    "FVG_MAX_AGE"               : 150,
    "MSS_LOOKBACK"              : 5,
    "BOS_LOOKBACK"              : 50,

    "RSI_PERIOD"                : 14,
    "RSI_OB"                    : 70.0,
    "RSI_OS"                    : 30.0,
    "ATR_PERIOD"                : 14,
    "MACD_FAST"                 : 12,
    "MACD_SLOW"                 : 26,
    "MACD_SIGNAL"               : 9,
    "EMA_FAST"                  : 20,
    "EMA_SLOW"                  : 50,
    "EMA_TREND"                 : 100,
    "ADX_PERIOD"                : 14,
    "ADX_TREND_THRESHOLD"       : 25,
    "BB_PERIOD"                 : 20,
    "BB_STD"                    : 2.0,
}

# ==============================================================================
# SEHEMU 15: FIBONACCI NA SMT
# ==============================================================================

FIBONACCI_LEVELS: Dict[float, str] = {
    0.0   : "Low / Start",
    0.236 : "23.6% — OTE zone mwanzo",
    0.382 : "38.2% — Retracement ya kawaida",
    0.500 : "50.0% — Equilibrium",
    0.618 : "61.8% — Golden Ratio / OTE Start",
    0.705 : "70.5%",
    0.786 : "78.6% — OTE End",
    1.000 : "High / End",
    1.272 : "127.2% Extension",
    1.618 : "161.8% Extension",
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
    "SYNTHETIC"         : ["Volatility 75 Index", "Volatility 90 Index"],
    "COMMODITY"         : ["XAUUSDm", "XAUUSD", "OIL_CRUDE"],
}

# ==============================================================================
# SEHEMU 16: ADAPTIVE LEARNING CONFIGURATION
# ==============================================================================

ADAPTIVE_CONFIG: Dict[str, Any] = {
    "ENABLED"                   : True,
    "LEARNING_RATE"             : 0.01,
    "MEMORY_WINDOW_TRADES"      : 200,
    "RETRAIN_INTERVAL_HOURS"    : 24,
    "MIN_SAMPLES_TO_ADAPT"      : 50,
    "FEATURE_IMPORTANCE_DECAY"  : 0.98,
    "PERFORMANCE_SMOOTHING"     : 0.95,

    # Adjust signal weights baada ya trades
    "ADJUST_FEATURE_WEIGHTS"    : True,
    "WEIGHT_ADJUSTMENT_RATE"    : 0.005,

    # Adjust lot size kulingana na performance ya hivi karibuni
    "ADJUST_LOT_SIZING"         : True,
    "PERFORMANCE_WINDOW_DAYS"   : 7,

    # State file
    "STATE_FILE"                : os.path.join(STATE_DIR, "adaptive_state.json"),
    "PERFORMANCE_FILE"          : os.path.join(STATE_DIR, "performance.json"),
}

# ==============================================================================
# SEHEMU 17: LOGGING CONFIGURATION
# ==============================================================================

LOG_CONFIG: Dict[str, Any] = {
    "LEVEL"                     : "INFO",
    "FORMAT"                    : "%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    "DATE_FORMAT"               : "%Y-%m-%d %H:%M:%S",
    "MAX_FILE_SIZE_MB"          : 10,
    "BACKUP_COUNT"              : 5,
    "FILES": {
        "main"      : os.path.join(LOGS_DIR, "nanobot_main.log"),
        "trades"    : os.path.join(LOGS_DIR, "nanobot_trades.log"),
        "signals"   : os.path.join(LOGS_DIR, "nanobot_signals.log"),
        "errors"    : os.path.join(LOGS_DIR, "nanobot_errors.log"),
        "telegram"  : os.path.join(LOGS_DIR, "nanobot_telegram.log"),
        "performance": os.path.join(LOGS_DIR, "nanobot_performance.log"),
    },
}

# ==============================================================================
# SEHEMU 18: UTHIBITISHO WA CONFIG (VALIDATION)
# ==============================================================================

def validate_config() -> List[str]:
    """Angalia mipangilio yote — rudisha orodha ya makosa."""
    errors: List[str] = []

    # Angalia LIVE_MODE
    if LIVE_MODE and PAPER_TRADING:
        errors.append("LIVE_MODE=True na PAPER_TRADING=True haziwezi kuwa pamoja")

    # Angalia broker accounts
    enabled_brokers = [k for k, v in BROKER_ACCOUNTS.items() if v.get("ENABLED")]
    if not enabled_brokers:
        errors.append("Hakuna broker account iliyowashwa (ENABLED=True)")

    for acct_name, acct in BROKER_ACCOUNTS.items():
        if not acct.get("ENABLED"):
            continue
        login = acct.get("LOGIN", "")
        pwd   = acct.get("PASSWORD", "")
        srv   = acct.get("SERVER", "")
        if not login or login in ("12345678", "87654321"):
            errors.append(f"{acct_name}: LOGIN haijawekwa (bado demo value)")
        if not pwd or "Password" in pwd or "password" in pwd.lower():
            errors.append(f"{acct_name}: PASSWORD haijawekwa")
        if not srv or srv in ("Exness-MT5Real", "Deriv-Server"):
            errors.append(f"{acct_name}: SERVER angalia kama ni sahihi")

    # Angalia Telegram
    if TELEGRAM_CONFIG["ENABLED"]:
        tok = TELEGRAM_CONFIG["BOT_TOKEN"]
        cid = TELEGRAM_CONFIG["CHAT_ID"]
        if not tok or "1234567890" in tok:
            errors.append("TELEGRAM: BOT_TOKEN haijawekwa sahihi")
        if not cid or cid == "123456789":
            errors.append("TELEGRAM: CHAT_ID haijawekwa sahihi")

    # Angalia symbols
    if not ACTIVE_SYMBOLS:
        errors.append("ACTIVE_SYMBOLS ni tupu!")

    for sym, spec in ACTIVE_SYMBOLS.items():
        ml = float(spec.get("min_lot", 0.001))
        xl = float(spec.get("max_lot", 5.0))
        if ml > xl:
            errors.append(f"{sym}: min_lot ({ml}) > max_lot ({xl})")
        if ml < LOT_CONFIG["GLOBAL_MIN_LOT"]:
            errors.append(f"{sym}: min_lot ({ml}) < GLOBAL_MIN_LOT")

    # Angalia risk
    if LOT_CONFIG["BASE_RISK_PCT"] > 0.05:
        errors.append(f"BASE_RISK_PCT ({LOT_CONFIG['BASE_RISK_PCT']}) ni kubwa sana (max 5%)")

    return errors

# ==============================================================================
# SEHEMU 19: HELPER FUNCTIONS
# ==============================================================================

def get_broker_for_symbol(symbol: str) -> str:
    """Rudisha broker name kwa symbol fulani."""
    if symbol in EXNESS_SYMBOLS:
        return "exness"
    elif symbol in DERIV_SYMBOLS:
        return "deriv"
    return "unknown"

def get_symbols_for_broker(broker: str) -> List[str]:
    """Rudisha orodha ya symbols kwa broker fulani."""
    if broker.lower() == "exness":
        return ALL_EXNESS_SYMBOLS
    elif broker.lower() == "deriv":
        return ALL_DERIV_SYMBOLS
    return []

def get_active_broker_accounts() -> List[str]:
    """Rudisha list ya broker accounts zilizowashwa."""
    return [k for k, v in BROKER_ACCOUNTS.items() if v.get("ENABLED", False)]

def get_symbol_spec(symbol: str) -> Optional[Dict[str, Any]]:
    """Rudisha specification ya symbol fulani."""
    return ACTIVE_SYMBOLS.get(symbol)

def get_pip_size(symbol: str) -> float:
    """Rudisha pip size ya symbol."""
    spec = ACTIVE_SYMBOLS.get(symbol, {})
    return float(spec.get("pip_size", 0.0001))

def get_pip_value(symbol: str) -> float:
    """Rudisha pip value per standard lot ya symbol."""
    spec = ACTIVE_SYMBOLS.get(symbol, {})
    return float(spec.get("pip_value_per_lot", 10.0))

def is_symbol_24h(symbol: str) -> bool:
    """Angalia kama symbol inafanya kazi masaa 24."""
    spec = ACTIVE_SYMBOLS.get(symbol, {})
    return bool(spec.get("is_24h", False))

def is_synthetic(symbol: str) -> bool:
    """Angalia kama symbol ni synthetic index."""
    spec = ACTIVE_SYMBOLS.get(symbol, {})
    return bool(spec.get("is_synthetic", False))

def get_trading_mode_config(mode: str) -> Dict[str, Any]:
    """Rudisha config ya trading mode fulani."""
    return TRADING_MODES.get(mode.upper(), TRADING_MODES["INTRADAY"])

def get_sl_tp_for_mode(symbol: str, mode: str) -> Tuple[int, int]:
    """Rudisha (sl_pips, tp_pips) default kwa symbol na trading mode."""
    spec = ACTIVE_SYMBOLS.get(symbol, {})
    category = spec.get("category", "forex")
    mode_cfg = get_trading_mode_config(mode)

    # Map category
    cat_key = category
    if category == "commodity" and "gold" in symbol.lower():
        cat_key = "gold"
    elif category == "commodity":
        cat_key = "oil"

    sl = mode_cfg["typical_sl_pips"].get(cat_key,
         mode_cfg["typical_sl_pips"].get("forex", 100))
    tp = mode_cfg["typical_tp_pips"].get(cat_key,
         mode_cfg["typical_tp_pips"].get("forex", 200))

    return int(sl), int(tp)

def format_lot(symbol: str, lot: float) -> float:
    """Round lot kwa lot_step ya symbol."""
    spec = ACTIVE_SYMBOLS.get(symbol, {})
    lot_step = float(spec.get("lot_step", 0.001))
    if lot_step > 0:
        lot = round(round(lot / lot_step) * lot_step,
                    LOT_CONFIG["LOT_DECIMAL_PLACES"])
    min_l, max_l, _ = get_lot_bounds(symbol)
    return max(min_l, min(max_l, lot))

# ==============================================================================
# SEHEMU 20: CHECK INTERVALS NA METADATA
# ==============================================================================

CHECK_INTERVALS: Dict[str, int] = {
    "HIGH_VOLATILITY"   : 5,
    "NORMAL"            : 10,
    "LOW_VOLATILITY"    : 30,
    "WEEKEND"           : 60,
    "SYNTHETIC"         : 3,    # V75/V90: angalia kila sekunde 3
}

ENGINE_METADATA: Dict[str, Any] = {
    "version"               : VERSION,
    "name"                  : ENGINE_NAME,
    "build_date"            : BUILD_DATE,
    "total_symbols"         : len(ACTIVE_SYMBOLS),
    "exness_symbols"        : len(EXNESS_SYMBOLS),
    "deriv_symbols"         : len(DERIV_SYMBOLS),
    "max_total_positions"   : POSITION_CONFIG["MAX_TOTAL_POSITIONS"],
    "base_risk_pct"         : LOT_CONFIG["BASE_RISK_PCT"],
    "min_lot_global"        : LOT_CONFIG["GLOBAL_MIN_LOT"],
    "max_lot_global"        : LOT_CONFIG["GLOBAL_MAX_LOT"],
    "telegram_enabled"      : TELEGRAM_CONFIG["ENABLED"],
    "live_mode"             : LIVE_MODE,
}

# ==============================================================================
# MWISHO — MAIN SELF-TEST
# ==============================================================================

if __name__ == "__main__":
    print("=" * 72)
    print(f"  {ENGINE_NAME} — CONFIG v{VERSION}")
    print("=" * 72)
    print(f"  LIVE_MODE      : {LIVE_MODE}")
    print(f"  PAPER_TRADING  : {PAPER_TRADING}")
    print(f"  Telegram       : {'✅ ENABLED' if TELEGRAM_CONFIG['ENABLED'] else '🔴 DISABLED'}")
    print()

    # Broker accounts
    print("── Broker Accounts ──")
    for aname, acfg in BROKER_ACCOUNTS.items():
        status = "🟢 ON" if acfg["ENABLED"] else "🔴 OFF"
        print(f"  {aname}: {acfg['BROKER']:10} | {status} | "
              f"Symbols: {len(acfg['ACTIVE_SYMBOLS'])}")
    print()

    # Symbols
    print(f"── Symbols ({len(ACTIVE_SYMBOLS)} total) ──")
    print(f"  Exness ({len(EXNESS_SYMBOLS)}): {', '.join(ALL_EXNESS_SYMBOLS)}")
    print(f"  Deriv  ({len(DERIV_SYMBOLS)}): {', '.join(ALL_DERIV_SYMBOLS)}")
    print()

    # Validation
    print("── Config Validation ──")
    errs = validate_config()
    if errs:
        print(f"  ⚠️  {len(errs)} makosa yamepatikana:")
        for e in errs:
            print(f"     ✗ {e}")
    else:
        print("  ✅ Config validation passed — hakuna makosa!")
    print()

    # Price-to-pip tests
    print("── Price-to-Pip Engine Tests ──")
    pip_tests = [
        ("EURUSDm", 0.0050,  "EURUSD 0.0050 distance"),
        ("USDJPYm", 0.50,    "USDJPY 0.50 distance"),
        ("XAUUSDm", 15.0,    "XAUUSD 15.0 distance"),
        ("Volatility 75 Index", 10.0, "V75 10.0 distance"),
        ("OIL_CRUDE", 1.0,   "OIL 1.0 distance"),
    ]
    for sym, dist, label in pip_tests:
        pips = price_distance_to_pips(sym, dist)
        back = pips_to_price_distance(sym, pips)
        print(f"  {label}: {dist} → {pips:.1f} pips → {back:.5f}")
    print()

    # SL/TP calculation test
    print("── SL/TP Calculation Tests ──")
    sltp_tests = [
        ("EURUSDm", 1.10000, "BUY",  30, 60),
        ("XAUUSDm", 2000.00, "SELL", 150, 300),
        ("USDJPYm", 150.000, "BUY",  50, 100),
    ]
    for sym, entry, direction, sl, tp in sltp_tests:
        sl_price, tp_price = calculate_sl_tp_prices(sym, entry, direction, sl, tp)
        print(f"  {sym} {direction} @ {entry}: SL={sl_price}  TP={tp_price}")
    print()

    # Lot sizing tests
    print("── AI Dynamic Lot Size Tests ──")
    lot_tests = [
        (10,     0,    "XAUUSDm",           150, 0.65, "normal", "LONDON"),
        (50,     0,    "EURUSDm",           100, 0.65, "normal", "LONDON"),
        (100,    0,    "GBPUSDm",           100, 0.70, "normal", "LONDON"),
        (500,    20,   "BTCUSDm",           500, 0.72, "normal", "NEW_YORK"),
        (1000,   50,   "USTECHm",           200, 0.68, "normal", "OVERLAP"),
        (5000,   200,  "US30m",             200, 0.75, "normal", "NEW_YORK"),
        (100,    0,    "Volatility 75 Index", 300, 0.75, "extreme", "ALL"),
        (50,     0,    "Volatility 90 Index", 400, 0.80, "extreme", "ALL"),
        (200,    0,    "OIL_CRUDE",         80,  0.65, "high",   "NEW_YORK"),
    ]
    print(f"  {'Symbol':25} {'Bal':>7} {'Profit':>7} {'SL':>5} "
          f"{'Conf':>5} {'Mode':10} → {'Lot':>7}")
    print("  " + "-" * 78)
    for bal, prof, sym, sl, conf, vol, sess in lot_tests:
        lot = compute_lot_size_ai(bal, prof, sym, sl, conf, vol, sess)
        print(f"  {sym:25} ${bal:>6} ${prof:>6} {sl:>5}p {conf:.2f} {sess:10} → {lot:.3f}")
    print()

    # Pending order tests
    print("── Pending Order Price Tests ──")
    pending_tests = [
        ("EURUSDm", 1.10000, "BUY_LIMIT",  20),
        ("EURUSDm", 1.10000, "BUY_STOP",   20),
        ("XAUUSDm", 2000.00, "SELL_LIMIT", 100),
        ("XAUUSDm", 2000.00, "SELL_STOP",  100),
    ]
    for sym, price, otype, pips in pending_tests:
        pending_price = calculate_pending_order_price(sym, price, otype, pips)
        print(f"  {sym} {otype} @ {price}, {pips}pips away → {pending_price}")
    print()

    print("=" * 72)
    print("  ⚠️  ONYO: LIVE_MODE=True PEKE YAKE baada ya DEMO kufanikiwa!")
    print("  ⚠️  Weka credentials halisi kwenye BROKER_ACCOUNTS kabla ya kutumia!")
    print("=" * 72)
