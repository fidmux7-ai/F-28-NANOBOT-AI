#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
================================================================================
CONFIG.PY — NANOBOT AI INSTITUTIONAL TRADING ENGINE — MIPANGILIO KAMILI
================================================================================
Toleo    : 10.0.0 (Institutional Grade — NanoBot AI Core)
Mwandishi: NanoBot AI Core Team

MAELEZO (Swahili):
    Faili hili ndilo moyo wa mipangilio yote ya NanoBot AI Trading Engine.
    Linajumuisha:
      - Symbols 9 tu zilizochaguliwa (zilizo na nguvu ya juu ya ishara)
      - Kiwango cha positions: max 3 kwa kila symbol = jumla 27 max
      - Lot sizing inayotokana moja kwa moja na balance au profit
      - Mipangilio ya API (yfinance, CoinGecko, Alpha Vantage, Deriv)
      - Kill zones, sessions, na hatari kamili
      - Mfumo wa kujifunza na kubadilika (adaptive config)

DESCRIPTION (English):
    This is the master configuration file for NanoBot AI Trading Engine.
    All modules import from here. Contains:
      - 9 curated symbols (high-signal-quality assets only)
      - Position limits: max 3 per symbol = 27 total maximum
      - Balance/profit-driven lot sizing (AI-calculated)
      - API configurations (live market data)
      - Kill zones, sessions, and comprehensive risk management
      - Adaptive learning configuration

SYMBOLS ZINAZOFANYA KAZI (Active Trading Symbols):
    1. XAUUSDm    — Gold vs USD
    2. BTCUSDm    — Bitcoin vs USD
    3. USTECm     — NASDAQ 100 (USTECH)
    4. US30m      — Dow Jones Industrial Average
    5. SP500m     — S&P 500 Index
    6. EURUSDm    — Euro vs USD
    7. GBPUSDm    — British Pound vs USD
    8. USDJPYm    — USD vs Japanese Yen
    9. VOLATILITY75 — Deriv Synthetic Volatility 75 Index

HATUA MUHIMU:
    - LIVE_MODE = False mpaka uthibitishe kwenye DEMO
    - Badilisha API_KEYS kwa keys halisi
    - Angalia MAX_POSITIONS_PER_SYMBOL na MAX_TOTAL_POSITIONS
================================================================================
"""

from __future__ import annotations
import os
import math
from typing import Dict, Any, List, Tuple, Optional

# ==============================================================================
# SEHEMU 1: MFUMO WA UENDESHAJI (SYSTEM MODE)
# ==============================================================================

# Hali ya kufanya kazi (LAZIMA False kwa demo)
LIVE_MODE: bool = False
BACKTEST_MODE: bool = False
PAPER_TRADING: bool = True

# Toleo la mfumo
VERSION: str = "10.0.0"
ENGINE_NAME: str = "NanoBot AI Institutional Engine"
BUILD_DATE: str = "2025"

# Njia za faili muhimu
BASE_DIR: str = os.path.dirname(os.path.abspath(__file__))
LOGS_DIR: str = os.path.join(BASE_DIR, "logs")
DATA_DIR: str = os.path.join(BASE_DIR, "data")
MODELS_DIR: str = os.path.join(BASE_DIR, "models")
STATE_DIR: str = os.path.join(BASE_DIR, "state")

# Unda saraka zinazohitajika
for _d in [LOGS_DIR, DATA_DIR, MODELS_DIR, STATE_DIR]:
    os.makedirs(_d, exist_ok=True)

# ==============================================================================
# SEHEMU 2: SYMBOLS ZINAZOFANYA KAZI — 9 SYMBOLS (3 × 9 = 27 MAX TRADES)
# ==============================================================================

# ─── Symbol Registry Kamili ──────────────────────────────────────────────────
ACTIVE_SYMBOLS: Dict[str, Dict[str, Any]] = {

    # ─── GOLD ────────────────────────────────────────────────────────────────
    "XAUUSDm": {
        "display_name"          : "Gold / US Dollar",
        "category"              : "commodity",
        "base_currency"         : "XAU",
        "quote_currency"        : "USD",
        "pip_size"              : 0.1,
        "pip_digits"            : 2,
        "point_size"            : 0.01,
        "contract_size"         : 100,          # troy ounces per standard lot
        "pip_value_per_lot"     : 10.0,         # USD per pip per standard lot
        "min_lot"               : 0.01,
        "max_lot"               : 5.0,
        "lot_step"              : 0.01,
        "spread_max_pips"       : 3.0,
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
        "correlated_with"       : ["XAGUSDm", "DXY_inverse"],
        "yfinance_ticker"       : "GC=F",
        "alpha_vantage_ticker"  : "XAU",
        "priority"              : 1,
        "signal_min_confidence" : 0.62,
        "max_positions"         : 3,
        "tags"                  : ["safe_haven", "commodity", "precious_metal"],
        "description"           : "Dhahabu dhidi ya Dola ya Marekani — ishara za juu",
    },

    # ─── BITCOIN ─────────────────────────────────────────────────────────────
    "BTCUSDm": {
        "display_name"          : "Bitcoin / US Dollar",
        "category"              : "crypto",
        "base_currency"         : "BTC",
        "quote_currency"        : "USD",
        "pip_size"              : 1.0,
        "pip_digits"            : 2,
        "point_size"            : 0.01,
        "contract_size"         : 1,
        "pip_value_per_lot"     : 1.0,
        "min_lot"               : 0.01,
        "max_lot"               : 1.0,
        "lot_step"              : 0.01,
        "spread_max_pips"       : 50.0,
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
        "margin_pct"            : 20.0,
        "swap_long"             : 0.0,
        "swap_short"            : 0.0,
        "correlated_with"       : ["ETHUSDm"],
        "yfinance_ticker"       : "BTC-USD",
        "coingecko_id"          : "bitcoin",
        "priority"              : 2,
        "signal_min_confidence" : 0.65,
        "max_positions"         : 3,
        "tags"                  : ["crypto", "bitcoin", "volatile", "digital_asset"],
        "description"           : "Bitcoin — cryptocurrency yenye nguvu — hatari ya juu",
    },

    # ─── NASDAQ 100 ───────────────────────────────────────────────────────────
    "USTECm": {
        "display_name"          : "NASDAQ 100 / USTECH",
        "category"              : "index",
        "base_currency"         : "USD",
        "quote_currency"        : "USD",
        "pip_size"              : 1.0,
        "pip_digits"            : 2,
        "point_size"            : 0.01,
        "contract_size"         : 1,
        "pip_value_per_lot"     : 1.0,
        "min_lot"               : 0.01,
        "max_lot"               : 5.0,
        "lot_step"              : 0.01,
        "spread_max_pips"       : 2.0,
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
        "correlated_with"       : ["US30m", "SP500m"],
        "yfinance_ticker"       : "NQ=F",
        "alpha_vantage_ticker"  : "NDX",
        "priority"              : 2,
        "signal_min_confidence" : 0.60,
        "max_positions"         : 3,
        "tags"                  : ["index", "nasdaq", "tech", "us_market"],
        "description"           : "NASDAQ 100 — index ya teknolojia ya Marekani",
    },

    # ─── DOW JONES ───────────────────────────────────────────────────────────
    "US30m": {
        "display_name"          : "Dow Jones Industrial Average",
        "category"              : "index",
        "base_currency"         : "USD",
        "quote_currency"        : "USD",
        "pip_size"              : 1.0,
        "pip_digits"            : 2,
        "point_size"            : 0.01,
        "contract_size"         : 1,
        "pip_value_per_lot"     : 1.0,
        "min_lot"               : 0.01,
        "max_lot"               : 5.0,
        "lot_step"              : 0.01,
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
        "volatility_profile"    : "medium",
        "margin_pct"            : 1.0,
        "swap_long"             : -1.5,
        "swap_short"            : -0.8,
        "correlated_with"       : ["USTECm", "SP500m"],
        "yfinance_ticker"       : "YM=F",
        "alpha_vantage_ticker"  : "DJI",
        "priority"              : 2,
        "signal_min_confidence" : 0.60,
        "max_positions"         : 3,
        "tags"                  : ["index", "dow", "us_market", "blue_chip"],
        "description"           : "Dow Jones — index ya makampuni makubwa ya Marekani",
    },

    # ─── S&P 500 ──────────────────────────────────────────────────────────────
    "SP500m": {
        "display_name"          : "S&P 500 Index",
        "category"              : "index",
        "base_currency"         : "USD",
        "quote_currency"        : "USD",
        "pip_size"              : 1.0,
        "pip_digits"            : 2,
        "point_size"            : 0.01,
        "contract_size"         : 1,
        "pip_value_per_lot"     : 1.0,
        "min_lot"               : 0.01,
        "max_lot"               : 5.0,
        "lot_step"              : 0.01,
        "spread_max_pips"       : 0.5,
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
        "swap_long"             : -1.8,
        "swap_short"            : -0.9,
        "correlated_with"       : ["USTECm", "US30m"],
        "yfinance_ticker"       : "ES=F",
        "alpha_vantage_ticker"  : "SPX",
        "priority"              : 2,
        "signal_min_confidence" : 0.60,
        "max_positions"         : 3,
        "tags"                  : ["index", "sp500", "us_market", "broad_market"],
        "description"           : "S&P 500 — index pana ya masoko ya Marekani",
    },

    # ─── EURUSD ───────────────────────────────────────────────────────────────
    "EURUSDm": {
        "display_name"          : "Euro / US Dollar",
        "category"              : "forex",
        "base_currency"         : "EUR",
        "quote_currency"        : "USD",
        "pip_size"              : 0.0001,
        "pip_digits"            : 5,
        "point_size"            : 0.00001,
        "contract_size"         : 100_000,
        "pip_value_per_lot"     : 10.0,
        "min_lot"               : 0.01,
        "max_lot"               : 10.0,
        "lot_step"              : 0.01,
        "spread_max_pips"       : 2.0,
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
        "correlated_with"       : ["GBPUSDm", "DXY_inverse"],
        "yfinance_ticker"       : "EURUSD=X",
        "alpha_vantage_ticker"  : "EUR",
        "priority"              : 1,
        "signal_min_confidence" : 0.58,
        "max_positions"         : 3,
        "tags"                  : ["forex", "major", "eur_usd", "european"],
        "description"           : "Euro dhidi ya Dola — jozi kuu ya forex duniani",
    },

    # ─── GBPUSD ───────────────────────────────────────────────────────────────
    "GBPUSDm": {
        "display_name"          : "British Pound / US Dollar",
        "category"              : "forex",
        "base_currency"         : "GBP",
        "quote_currency"        : "USD",
        "pip_size"              : 0.0001,
        "pip_digits"            : 5,
        "point_size"            : 0.00001,
        "contract_size"         : 100_000,
        "pip_value_per_lot"     : 10.0,
        "min_lot"               : 0.01,
        "max_lot"               : 10.0,
        "lot_step"              : 0.01,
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
        "avoid_sessions"        : [],
        "volatility_profile"    : "medium",
        "margin_pct"            : 0.2,
        "swap_long"             : -3.0,
        "swap_short"            : 1.0,
        "correlated_with"       : ["EURUSDm"],
        "yfinance_ticker"       : "GBPUSD=X",
        "alpha_vantage_ticker"  : "GBP",
        "priority"              : 1,
        "signal_min_confidence" : 0.58,
        "max_positions"         : 3,
        "tags"                  : ["forex", "major", "cable", "gbp_usd"],
        "description"           : "Pauni ya Uingereza dhidi ya Dola — jozi ya Cable",
    },

    # ─── USDJPY ───────────────────────────────────────────────────────────────
    "USDJPYm": {
        "display_name"          : "US Dollar / Japanese Yen",
        "category"              : "forex",
        "base_currency"         : "USD",
        "quote_currency"        : "JPY",
        "pip_size"              : 0.01,
        "pip_digits"            : 3,
        "point_size"            : 0.001,
        "contract_size"         : 100_000,
        "pip_value_per_lot"     : 9.09,         # approximate at 110 JPY/USD
        "min_lot"               : 0.01,
        "max_lot"               : 10.0,
        "lot_step"              : 0.01,
        "spread_max_pips"       : 2.0,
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
        "correlated_with"       : ["EURJPYm", "GBPJPYm"],
        "yfinance_ticker"       : "JPY=X",
        "alpha_vantage_ticker"  : "JPY",
        "priority"              : 1,
        "signal_min_confidence" : 0.58,
        "max_positions"         : 3,
        "tags"                  : ["forex", "major", "jpy", "yen", "safe_haven"],
        "description"           : "Dola ya Marekani dhidi ya Yen ya Japan",
    },

    # ─── VOLATILITY 75 INDEX (Deriv Synthetic) ──────────────────────────────
    "VOLATILITY75": {
        "display_name"          : "Volatility 75 Index (Deriv Synthetic)",
        "category"              : "synthetic",
        "base_currency"         : "USD",
        "quote_currency"        : "USD",
        "pip_size"              : 0.01,
        "pip_digits"            : 3,
        "point_size"            : 0.001,
        "contract_size"         : 1,
        "pip_value_per_lot"     : 0.01,
        "min_lot"               : 0.2,
        "max_lot"               : 20.0,
        "lot_step"              : 0.2,
        "spread_max_pips"       : 0.0,          # fixed synthetic spread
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
        "correlated_with"       : [],
        "yfinance_ticker"       : None,         # Not available on yfinance
        "deriv_symbol"          : "R_75",       # Deriv API symbol
        "deriv_market"          : "synthetic_index",
        "priority"              : 3,
        "signal_min_confidence" : 0.70,         # Higher bar for synthetic
        "max_positions"         : 3,
        "tags"                  : ["synthetic", "volatility", "deriv", "v75"],
        "description"           : "Deriv Synthetic V75 — index ya bandia yenye mwendo mkubwa",
    },
}

# ─── Majina ya symbols kwa matumizi ya haraka ─────────────────────────────────
ALL_SYMBOLS: List[str] = list(ACTIVE_SYMBOLS.keys())
FOREX_SYMBOLS: List[str]     = [s for s, c in ACTIVE_SYMBOLS.items() if c["category"] == "forex"]
CRYPTO_SYMBOLS: List[str]    = [s for s, c in ACTIVE_SYMBOLS.items() if c["category"] == "crypto"]
INDEX_SYMBOLS: List[str]     = [s for s, c in ACTIVE_SYMBOLS.items() if c["category"] == "index"]
COMMODITY_SYMBOLS: List[str] = [s for s, c in ACTIVE_SYMBOLS.items() if c["category"] == "commodity"]
SYNTHETIC_SYMBOLS: List[str] = [s for s, c in ACTIVE_SYMBOLS.items() if c["category"] == "synthetic"]

# ==============================================================================
# SEHEMU 3: MIPANGILIO YA POSITIONS NA BIASHARA
# ==============================================================================

POSITION_CONFIG: Dict[str, Any] = {
    # ─── Mipaka ya Positions ──────────────────────────────────────────────────
    "MAX_POSITIONS_PER_SYMBOL"  : 3,        # Positions 3 tu kwa kila symbol
    "MAX_TOTAL_POSITIONS"       : 27,       # Jumla ya juu: 9 symbols × 3 = 27
    "MAX_POSITIONS_PER_SESSION" : 15,       # Usizidi 15 kwa kipindi kimoja cha biashara
    "MAX_POSITIONS_PER_CATEGORY": {
        "forex"     : 9,    # Forex: 3 symbols × 3 = 9
        "commodity" : 3,    # Commodity (Gold): 3
        "crypto"    : 3,    # Crypto (BTC): 3
        "index"     : 9,    # Indices: 3 symbols × 3 = 9
        "synthetic" : 3,    # Synthetic: 3
    },

    # ─── Positions za Wakati Mmoja kwa Category ───────────────────────────────
    "ALLOW_SAME_DIRECTION_MULTI": True,     # Ruhusu positions nyingi upande mmoja
    "SAME_DIRECTION_MAX"        : 3,        # Max 3 kwa upande mmoja kwa symbol
    "OPPOSITE_DIRECTION_ALLOWED": False,    # Usifungue opposite kwa symbol moja

    # ─── Wakati wa Kuingia ────────────────────────────────────────────────────
    "MIN_BARS_BETWEEN_ENTRIES"  : 3,        # Mstari 3 kati ya entries kwa symbol
    "ENTRY_STAGGER_SECONDS"     : 30,       # Sekunde kati ya entries nyingi
    "MAX_ENTRY_SLIPPAGE_PIPS"   : 2.0,      # Slippage ya juu inayokubalika
}

# ==============================================================================
# SEHEMU 4: LOT SIZING ENGINE — INAYOTOKANA NA BALANCE/PROFIT
# ==============================================================================

LOT_CONFIG: Dict[str, Any] = {
    # ─── Msingi wa Hesabu (AI-driven) ────────────────────────────────────────
    "SIZING_METHOD"             : "ai_dynamic",
    # Chaguo: "fixed", "risk_pct", "kelly", "volatility_adjusted", "ai_dynamic"

    # ─── Risk Percentage (kwa ajili ya risk_pct na ai_dynamic) ───────────────
    "BASE_RISK_PCT"             : 0.01,     # 1% ya balance kwa kila trade
    "MAX_RISK_PCT_PER_TRADE"    : 0.02,     # Kamwe usizidi 2% kwa trade moja
    "MAX_RISK_PCT_ALL_OPEN"     : 0.06,     # Jumla ya juu ya hatari kwa trades zote wazi: 6%
    "MIN_RISK_PCT"              : 0.005,    # Kiwango cha chini cha risk: 0.5%

    # ─── Vipimo vya Lots ──────────────────────────────────────────────────────
    "GLOBAL_MIN_LOT"            : 0.01,
    "GLOBAL_MAX_LOT"            : 10.0,
    "LOT_DECIMAL_PLACES"        : 2,

    # ─── AI Dynamic Scaling (Kinachofanya NanoBot kuwa smart) ─────────────────
    # Lot size inabadilika kulingana na:
    #   1. Balance ya sasa
    #   2. Profit/loss iliyopita (drawdown au profit streak)
    #   3. Volatility ya soko
    #   4. Confidence ya signal
    #   5. Session (London/NY = larger lots, Asia/OFF_PEAK = smaller)

    "AI_SCALING_FACTORS": {
        # Balance tiers → lot multiplier (AI inachagua tier inayofaa)
        "balance_tiers": [
            {"min": 0,       "max": 50,      "base_lot": 0.01, "risk_pct": 0.01},
            {"min": 50,      "max": 100,     "base_lot": 0.01, "risk_pct": 0.01},
            {"min": 100,     "max": 200,     "base_lot": 0.02, "risk_pct": 0.01},
            {"min": 200,     "max": 500,     "base_lot": 0.03, "risk_pct": 0.01},
            {"min": 500,     "max": 1_000,   "base_lot": 0.05, "risk_pct": 0.01},
            {"min": 1_000,   "max": 2_500,   "base_lot": 0.10, "risk_pct": 0.01},
            {"min": 2_500,   "max": 5_000,   "base_lot": 0.20, "risk_pct": 0.01},
            {"min": 5_000,   "max": 10_000,  "base_lot": 0.50, "risk_pct": 0.01},
            {"min": 10_000,  "max": 25_000,  "base_lot": 1.00, "risk_pct": 0.01},
            {"min": 25_000,  "max": 1e9,     "base_lot": 2.00, "risk_pct": 0.01},
        ],

        # Multipliers kulingana na hali
        "confidence_multipliers": {
            "extreme"  : 1.3,   # Confidence > 0.85
            "high"     : 1.15,  # Confidence 0.75-0.85
            "medium"   : 1.0,   # Confidence 0.60-0.75
            "low"      : 0.7,   # Confidence 0.45-0.60
        },
        "volatility_multipliers": {
            "extremely_low" : 1.2,
            "low"           : 1.1,
            "normal"        : 1.0,
            "elevated"      : 0.85,
            "high"          : 0.70,
            "extreme"       : 0.50,
        },
        "session_multipliers": {
            "OVERLAP"   : 1.1,
            "LONDON"    : 1.0,
            "NEW_YORK"  : 1.0,
            "ASIA"      : 0.8,
            "OFF_PEAK"  : 0.6,
            "ALL"       : 1.0,
        },
        "streak_multipliers": {
            # Baada ya hasara mfululizo, punguza lots
            "loss_streak_0"  : 1.0,
            "loss_streak_1"  : 0.9,
            "loss_streak_2"  : 0.8,
            "loss_streak_3"  : 0.6,
            "loss_streak_4+" : 0.5,
            # Baada ya ushindi mfululizo, ongeza kidogo
            "win_streak_3"   : 1.05,
            "win_streak_5+"  : 1.10,
        },

        # Profit-based reinvestment
        "reinvest_profit_pct" : 0.50,   # Reinvest 50% ya profit iliyoongezeka
        "drawdown_reduction"  : {
            "dd_5pct"  : 0.80,  # Drawdown 5%  → punguza lot kwa 20%
            "dd_10pct" : 0.60,  # Drawdown 10% → punguza lot kwa 40%
            "dd_15pct" : 0.40,  # Drawdown 15% → punguza lot kwa 60%
            "dd_20pct" : 0.20,  # Drawdown 20% → punguza sana, karibu kusimama
        },
    },

    # ─── Symbol-Specific Lot Overrides ───────────────────────────────────────
    "SYMBOL_LOT_OVERRIDES": {
        "VOLATILITY75": {
            "min_lot"     : 0.2,
            "lot_step"    : 0.2,
            "max_lot"     : 10.0,
            "risk_multiplier" : 0.5,  # V75 ni hatari — punguza mara 2
        },
        "BTCUSDm": {
            "min_lot"     : 0.01,
            "lot_step"    : 0.01,
            "max_lot"     : 0.5,
            "risk_multiplier" : 0.6,  # Crypto hatari — punguza
        },
    },

    # ─── Mahesabu ya Kihisi (Protective Limits) ──────────────────────────────
    "NEVER_EXCEED_MARGIN_CALL_THRESHOLD": True,
    "MARGIN_SAFETY_BUFFER_PCT"          : 0.30,  # Hifadhi 30% ya margin kama buffer
    "MAX_EXPOSURE_TO_EQUITY_PCT"        : 0.80,  # Exposure ya juu = 80% ya equity
}

# ==============================================================================
# SEHEMU 5: RISK MANAGEMENT KAMILI
# ==============================================================================

RISK_CONFIG: Dict[str, Any] = {
    # ─── Daily Drawdown ───────────────────────────────────────────────────────
    "MAX_DAILY_LOSS_PCT"        : 0.05,     # 5% hasara ya siku → simama biashara
    "MAX_WEEKLY_LOSS_PCT"       : 0.10,     # 10% wiki
    "MAX_MONTHLY_LOSS_PCT"      : 0.18,     # 18% mwezi
    "MAX_CONSECUTIVE_LOSSES"    : 3,        # Hasara 3 mfululizo → simama

    # ─── Trailing Drawdown ────────────────────────────────────────────────────
    "TRAILING_DRAWDOWN_PCT"     : 0.10,     # 10% toka kiwango cha juu cha equity
    "CLOSE_ALL_ON_TRAILING_DD"  : True,

    # ─── Emergency ────────────────────────────────────────────────────────────
    "EMERGENCY_STOP"            : False,
    "EMERGENCY_DRAWDOWN_PCT"    : 0.20,     # 20% → funga kila kitu, simama
    "EMERGENCY_NOTIFY"          : True,

    # ─── Profit Target ───────────────────────────────────────────────────────
    "DAILY_PROFIT_TARGET_PCT"   : 0.05,     # Baada ya 5% profit leo, pumzika
    "WEEKLY_PROFIT_TARGET_PCT"  : 0.12,
    "STOP_TRADING_AFTER_TARGET" : False,    # Endelea hata baada ya target

    # ─── Anti-Martingale ──────────────────────────────────────────────────────
    "ANTI_MARTINGALE"           : True,     # Punguza lot baada ya hasara
    "ANTI_MARTINGALE_FACTOR"    : 0.8,      # Punguza kwa 20% kwa kila hasara

    # ─── Correlation Guard ────────────────────────────────────────────────────
    "MAX_CORRELATION"           : 0.80,     # Usifungue pairs zenye correlation > 80%
    "CORRELATION_PAIRS_BLOCK"   : [
        ("EURUSDm", "GBPUSDm"),     # Correlation kubwa
        ("USTECm",  "US30m"),       # Correlation kubwa
        ("USTECm",  "SP500m"),      # Correlation kubwa
        ("US30m",   "SP500m"),      # Correlation kubwa
    ],

    # ─── SL/TP Defaults ───────────────────────────────────────────────────────
    "DEFAULT_RR_RATIO"          : 2.0,      # Risk:Reward = 1:2
    "MIN_RR_RATIO"              : 1.5,
    "MAX_RR_RATIO"              : 4.0,
    "SL_ATR_MULTIPLIER"         : 1.0,
    "TP_ATR_MULTIPLIER"         : 2.0,
    "BREAKEVEN_TRIGGER_R"       : 1.0,      # Hamia breakeven baada ya 1R
    "PARTIAL_CLOSE_R"           : 1.5,      # Funga 50% baada ya 1.5R
    "PARTIAL_CLOSE_PCT"         : 0.50,
    "TRAILING_START_R"          : 1.5,      # Anza trailing baada ya 1.5R

    # ─── Spread Guard ────────────────────────────────────────────────────────
    "MAX_SPREAD_MULTIPLIER"     : 2.0,      # Usifungue kama spread > 2× ya kawaida
    "REJECT_HIGH_SPREAD"        : True,

    # ─── Time Filters ─────────────────────────────────────────────────────────
    "NO_TRADE_MINUTES_BEFORE_NEWS" : 30,   # Dakika 30 kabla ya habari muhimu
    "NO_TRADE_MINUTES_AFTER_NEWS"  : 15,   # Dakika 15 baada ya habari
    "NO_NEW_TRADES_FRIDAY_AFTER"   : 16,   # Saa UTC: hakuna trades mpya Ijumaa baada
}

# ==============================================================================
# SEHEMU 6: API CONFIGURATION — VYANZO VYA DATA
# ==============================================================================

API_CONFIG: Dict[str, Any] = {
    # ─── Alpha Vantage (Forex, Commodities, Stocks) ───────────────────────────
    "alpha_vantage": {
        "enabled"       : True,
        "api_key"       : os.getenv("ALPHA_VANTAGE_KEY", "demo"),
        "base_url"      : "https://www.alphavantage.co/query",
        "rate_limit_rpm": 5,        # Free tier: 5 requests/minute
        "timeout_sec"   : 10,
        "retry_max"     : 3,
        "retry_delay"   : 2.0,
        "endpoints": {
            "forex_realtime" : "CURRENCY_EXCHANGE_RATE",
            "forex_intraday" : "FX_INTRADAY",
            "forex_daily"    : "FX_DAILY",
            "commodity"      : "COMMODITY_MONTHLY",
            "global_quote"   : "GLOBAL_QUOTE",
            "rsi"            : "RSI",
            "macd"           : "MACD",
            "bbands"         : "BBANDS",
            "atr"            : "ATR",
            "adx"            : "ADX",
        },
    },

    # ─── CoinGecko (Crypto — Free Tier) ──────────────────────────────────────
    "coingecko": {
        "enabled"       : True,
        "api_key"       : os.getenv("COINGECKO_KEY", ""),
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
            "trending"      : "/search/trending",
        },
        "symbol_map": {
            "BTCUSDm": "bitcoin",
            "ETHUSDm": "ethereum",
        },
    },

    # ─── yfinance (Yahoo Finance — kwa indices, forex, gold) ─────────────────
    "yfinance": {
        "enabled"       : True,
        "timeout_sec"   : 15,
        "retry_max"     : 3,
        "retry_delay"   : 1.0,
        "auto_adjust"   : True,
        "valid_intervals": ["1m", "2m", "5m", "15m", "30m", "60m", "90m",
                            "1h", "4h", "1d", "5d", "1wk", "1mo", "3mo"],
    },

    # ─── Deriv API (Volatility 75 na Synthetic Indices) ──────────────────────
    "deriv": {
        "enabled"       : True,
        "api_key"       : os.getenv("DERIV_API_KEY", ""),
        "app_id"        : os.getenv("DERIV_APP_ID", "1089"),
        "ws_url"        : "wss://ws.binaryws.com/websockets/v3",
        "rest_url"      : "https://api.deriv.com",
        "timeout_sec"   : 15,
        "retry_max"     : 3,
        "retry_delay"   : 2.0,
        "synthetic_symbols": {
            "VOLATILITY75" : "R_75",
            "VOLATILITY10" : "R_10",
            "VOLATILITY25" : "R_25",
            "VOLATILITY50" : "R_50",
            "VOLATILITY100": "R_100",
        },
    },

    # ─── Open Exchange Rates (Forex backup) ───────────────────────────────────
    "openexchange": {
        "enabled"       : True,
        "api_key"       : os.getenv("OPENEXCHANGE_KEY", ""),
        "base_url"      : "https://openexchangerates.org/api",
        "rate_limit_rpm": 10,
        "timeout_sec"   : 10,
    },

    # ─── NewsAPI (Habari za soko) ──────────────────────────────────────────────
    "newsapi": {
        "enabled"       : True,
        "api_key"       : os.getenv("NEWS_API_KEY", ""),
        "base_url"      : "https://newsapi.org/v2",
        "rate_limit_rpm": 10,
        "timeout_sec"   : 10,
        "keywords"      : ["forex", "gold", "bitcoin", "nasdaq", "dow jones",
                           "federal reserve", "ECB", "inflation", "interest rate"],
    },

    # ─── Cache Settings ───────────────────────────────────────────────────────
    "cache": {
        "enabled"       : True,
        "price_ttl_sec" : 5,        # Bei ya sasa: cache sekunde 5
        "analysis_ttl_sec": 60,     # Uchambuzi: cache dakika 1
        "daily_ttl_sec" : 3600,     # Data ya kila siku: cache saa 1
    },
}

# ==============================================================================
# SEHEMU 7: MASAA YA BIASHARA NA KILL ZONES
# ==============================================================================

SESSION_CONFIG: Dict[str, Any] = {
    # ─── Sessions (UTC) ───────────────────────────────────────────────────────
    "sessions": {
        "ASIA": {
            "start_utc"     : 0,
            "end_utc"       : 9,
            "peak_start"    : 1,
            "peak_end"      : 7,
            "description"   : "Tokyo & Sydney Session",
            "liquidity"     : "LOW",
            "best_symbols"  : ["USDJPYm"],
        },
        "LONDON": {
            "start_utc"     : 7,
            "end_utc"       : 16,
            "peak_start"    : 8,
            "peak_end"      : 12,
            "description"   : "London Session — soko kubwa zaidi duniani",
            "liquidity"     : "HIGH",
            "best_symbols"  : ["EURUSDm", "GBPUSDm", "USDJPYm", "XAUUSDm"],
        },
        "NEW_YORK": {
            "start_utc"     : 13,
            "end_utc"       : 22,
            "peak_start"    : 13,
            "peak_end"      : 17,
            "description"   : "New York Session",
            "liquidity"     : "HIGH",
            "best_symbols"  : ["EURUSDm", "GBPUSDm", "USTECm", "US30m", "SP500m", "XAUUSDm"],
        },
        "OVERLAP": {
            "start_utc"     : 13,
            "end_utc"       : 16,
            "description"   : "London + New York Overlap — biashara nyingi sana",
            "liquidity"     : "VERY_HIGH",
            "best_symbols"  : ["EURUSDm", "GBPUSDm", "XAUUSDm"],
        },
        "OFF_PEAK": {
            "start_utc"     : 22,
            "end_utc"       : 0,
            "description"   : "Off-peak — epuka",
            "liquidity"     : "VERY_LOW",
            "best_symbols"  : [],
        },
        "ALL": {
            "description"   : "Masaa yote (crypto na synthetic)",
            "liquidity"     : "VARIABLE",
            "best_symbols"  : ["BTCUSDm", "VOLATILITY75"],
        },
    },

    # ─── Kill Zones (ICT) ─────────────────────────────────────────────────────
    "kill_zones": {
        "ASIAN_KZ": {
            "start"     : (0, 0),
            "end"       : (4, 0),
            "priority"  : "MEDIUM",
            "bias"      : "NEUTRAL",
            "description": "Asian Kill Zone — ACC/Distribution kwa London",
        },
        "LONDON_KZ": {
            "start"     : (7, 0),
            "end"       : (11, 0),
            "priority"  : "HIGH",
            "bias"      : "DIRECTIONAL",
            "description": "London Kill Zone — sweep kubwa ya kila siku",
        },
        "NY_AM_KZ": {
            "start"     : (13, 30),
            "end"       : (16, 0),
            "priority"  : "HIGH",
            "bias"      : "DIRECTIONAL",
            "description": "New York AM Kill Zone — reversals na continuations",
        },
        "NY_PM_KZ": {
            "start"     : (18, 0),
            "end"       : (20, 0),
            "priority"  : "LOW",
            "bias"      : "REVERSAL",
            "description": "New York PM Kill Zone — priority ndogo",
        },
        "LONDON_CLOSE": {
            "start"     : (15, 0),
            "end"       : (16, 30),
            "priority"  : "MEDIUM",
            "bias"      : "REVERSAL",
            "description": "London Close — kufunga positions",
        },
    },

    # ─── Mipango ya Siku ya Wiki ──────────────────────────────────────────────
    "weekly_rules": {
        "MONDAY": {
            "caution"           : True,
            "reason"            : "Gap risk kutoka wikendi",
            "start_trading_hour": 8,    # UTC
        },
        "TUESDAY": {"caution": False, "best_day": True},
        "WEDNESDAY": {"caution": False, "best_day": True},
        "THURSDAY": {"caution": False, "best_day": True},
        "FRIDAY": {
            "no_new_trades_after": 16,  # UTC
            "close_all_by"       : 17,  # UTC
            "caution"            : True,
            "reason"             : "Wikendi risk — funga positions",
        },
        "SATURDAY": {"trading_allowed": False},
        "SUNDAY"  : {"trading_allowed": False, "resume_hour": 22},  # UTC
    },
}

# ==============================================================================
# SEHEMU 8: TIMEFRAMES NA MTF CONFIGURATION
# ==============================================================================

TIMEFRAME_CONFIG: Dict[str, Any] = {
    # ─── Timeframes Zinazosaidiwa ──────────────────────────────────────────────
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

    # ─── MTF Cascades (H4 → H1 → M15 ndio msingi) ───────────────────────────
    "cascades": {
        "institutional": {
            "primary"   : "H4",
            "secondary" : "H1",
            "entry"     : "M15",
            "min_bars"  : {"H4": 200, "H1": 200, "M15": 150},
        },
        "scalp": {
            "primary"   : "H1",
            "secondary" : "M15",
            "entry"     : "M5",
            "min_bars"  : {"H1": 150, "M15": 100, "M5": 100},
        },
    },

    # ─── Bars Za Kufetch ──────────────────────────────────────────────────────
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
# SEHEMU 9: SIGNAL ENGINE CONFIGURATION
# ==============================================================================

SIGNAL_CONFIG: Dict[str, Any] = {
    # ─── Viwango vya Confidence ───────────────────────────────────────────────
    "CONFIDENCE_FULL"           : 0.70,     # Kiwango cha juu: full position
    "CONFIDENCE_REDUCED"        : 0.55,     # Kiwango cha kati: reduced position
    "CONFIDENCE_PROBE"          : 0.45,     # Kiwango cha chini: probe trade
    "MIN_CONFIDENCE"            : 0.40,     # Chini ya hii: usifungue

    # ─── Weights za Features ─────────────────────────────────────────────────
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
        "liquidity_void"    : 0.8,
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

    # ─── MTF Thresholds ───────────────────────────────────────────────────────
    "ENABLE_MTF_ANALYSIS"       : True,
    "MTF_MIN_CONFLUENCE"        : 0.55,
    "H4_REQUIRED"               : True,     # H4 lazima iwe aligned
    "ALLOW_COUNTER_TREND_MIN_CONFIDENCE": 0.70,

    # ─── Order Block ──────────────────────────────────────────────────────────
    "OB_LOOKBACK"               : 100,
    "OB_MAX_AGE"                : 200,
    "OB_BODY_MULTIPLIER"        : 1.6,

    # ─── FVG ─────────────────────────────────────────────────────────────────
    "FVG_MIN_GAP_ATR_MULT"      : 0.10,
    "FVG_MAX_VISITS"            : 3,
    "FVG_MAX_AGE"               : 150,

    # ─── MSS / BOS ───────────────────────────────────────────────────────────
    "MSS_LOOKBACK"              : 5,
    "BOS_LOOKBACK"              : 50,

    # ─── Indicators ───────────────────────────────────────────────────────────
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
    "ADX_TREND_THRESHOLD"       : 25.0,
    "BB_PERIOD"                 : 20,
    "BB_STDDEV"                 : 2.0,

    # ─── Candle Patterns ─────────────────────────────────────────────────────
    "ENGULF_BODY_RATIO"         : 1.0,
    "PIN_BAR_WICK_PCT"          : 0.66,
    "DOJI_BODY_PCT"             : 0.05,
    "HAMMER_WICK_RATIO"         : 2.0,

    # ─── Premium / Discount ──────────────────────────────────────────────────
    "PREMIUM_ZONE_PCT"          : 0.80,
    "DISCOUNT_ZONE_PCT"         : 0.20,
    "EQUILIBRIUM_PCT"           : 0.50,
}

# ==============================================================================
# SEHEMU 10: EXECUTION CONFIG
# ==============================================================================

EXECUTOR_CONFIG: Dict[str, Any] = {
    # ─── MT5 Connection ───────────────────────────────────────────────────────
    "MT5_SERVER"            : os.getenv("MT5_SERVER", ""),
    "MT5_LOGIN"             : int(os.getenv("MT5_LOGIN", "0")),
    "MT5_PASSWORD"          : os.getenv("MT5_PASSWORD", ""),
    "MT5_TIMEOUT"           : 5000,     # milliseconds

    # ─── Trade Settings ───────────────────────────────────────────────────────
    "MAGIC_NUMBER"          : 202510,
    "TRADE_COMMENT"         : "NanoBot_AI_v10",
    "MAX_SLIPPAGE_PIPS"     : 2.0,
    "DEVIATION_POINTS"      : 20,
    "USE_MARKET_ORDERS"     : True,
    "USE_LIMIT_ORDERS"      : False,
    "LIMIT_OFFSET_ATR"      : 0.3,
    "ORDER_EXPIRY_BARS"     : 5,

    # ─── Timing ──────────────────────────────────────────────────────────────
    "MAIN_LOOP_INTERVAL_SEC": 10,
    "MAX_CYCLE_TIME_SEC"    : 8,
    "API_FETCH_INTERVAL_SEC": 60,

    # ─── Partial Close & Management ───────────────────────────────────────────
    "ENABLE_PARTIAL_CLOSE"  : True,
    "ENABLE_TRAILING_STOP"  : True,
    "ENABLE_BREAKEVEN"      : True,

    # ─── Logging ──────────────────────────────────────────────────────────────
    "LOG_TRADES"            : True,
    "LOG_FORMAT"            : "json",
    "LOG_DIR"               : LOGS_DIR,
}

# ==============================================================================
# SEHEMU 11: ADAPTIVE LEARNING CONFIG (ADAPTOR.PY)
# ==============================================================================

ADAPTIVE_CONFIG: Dict[str, Any] = {
    "ENABLE_ADAPTIVE_LEARNING"      : True,
    "LEARNING_RATE"                 : 0.05,
    "MIN_LEARNING_RATE"             : 0.01,
    "MAX_LEARNING_RATE"             : 0.10,
    "PERFORMANCE_HISTORY_LENGTH"    : 200,
    "ENABLE_CONTEXT_AWARE_LEARNING" : True,
    "CONTEXT_KEYS"                  : ["symbol", "session", "volatility", "regime"],
    "WEIGHT_MIN_POSITIVE"           : 0.2,
    "WEIGHT_MAX"                    : 3.0,
    "WEIGHT_MIN_NEGATIVE"           : -2.5,
    "WEIGHT_MAX_NEGATIVE"           : -0.5,
    "ADAPTOR_STATE_FILE"            : os.path.join(STATE_DIR, "adaptor_state.json"),
    "AUTO_SAVE_ADAPTOR"             : True,
    "AUTO_SAVE_INTERVAL_MINUTES"    : 60,
    "DEFAULT_WEIGHTS"               : SIGNAL_CONFIG["feature_weights"],
}

# ==============================================================================
# SEHEMU 12: LIQUIDITY CONFIG
# ==============================================================================

LIQUIDITY_CONFIG: Dict[str, Any] = {
    "DEFAULT_LOOKBACK"          : 100,
    "ATR_PERIOD"                : 14,
    "VOLUME_BINS"               : 80,
    "VALUE_AREA_PCT"            : 0.70,
    "HVN_THRESHOLD"             : 1.0,
    "LVN_THRESHOLD"             : 0.5,
    "SWEEP_WICK_THRESHOLD"      : 0.5,
    "SWEEP_LOOKBACK"            : 80,
    "ORDER_FLOW_LOOKBACK"       : 20,
    "ABSORPTION_VOL_MULT"       : 1.5,
    "EXHAUSTION_VOL_RATIO"      : 0.7,
    "CLUSTER_BINS"              : 50,
    "CLUSTER_MIN_VOLUME"        : 0.1,
    "STOP_RUN_VOL_MULT"         : 1.5,
    "STOP_RUN_LOOKBACK"         : 20,
    "VOL_REGIME_ATR_LOW"        : 0.7,
    "VOL_REGIME_ATR_HIGH"       : 1.3,
    "VWAP_STD_BANDS"            : [1.0, 2.0, 3.0],
    "SESSION_HIGH_LOW_LOOKBACK" : 5,
    "MANIPULATION_VOL_MULT"     : 2.5,
    "PREMIUM_PCT"               : 0.80,
    "DISCOUNT_PCT"              : 0.20,
    "score_weights": {
        "volume_profile": 20,
        "order_flow"    : 20,
        "volatility"    : 10,
        "sweeps"        : 15,
        "clusters"      : 15,
        "stop_runs"     : 10,
        "imbalance"     : 10,
    },
}

# ==============================================================================
# SEHEMU 13: LOGGING CONFIG
# ==============================================================================

LOGGING_CONFIG: Dict[str, Any] = {
    "log_dir"       : LOGS_DIR,
    "log_level"     : "INFO",
    "log_format"    : "%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    "date_format"   : "%Y-%m-%d %H:%M:%S",
    "max_file_mb"   : 50,
    "backup_count"  : 5,
    "console_output": True,
    "file_output"   : True,
    "module_levels" : {
        "NanoBot_SIGNALS"   : "INFO",
        "NanoBot_LIQUIDITY" : "INFO",
        "NanoBot_EXECUTOR"  : "INFO",
        "NanoBot_ADAPTOR"   : "INFO",
        "NanoBot_SYMBOL"    : "INFO",
        "NanoBot_MTF"       : "INFO",
    },
}

# ==============================================================================
# SEHEMU 14: NOTIFICATION CONFIG
# ==============================================================================

NOTIFY_CONFIG: Dict[str, Any] = {
    "ENABLED"               : False,
    "TELEGRAM_TOKEN"        : os.getenv("TELEGRAM_TOKEN", ""),
    "TELEGRAM_CHAT_ID"      : os.getenv("TELEGRAM_CHAT_ID", ""),
    "EMAIL"                 : os.getenv("NOTIFY_EMAIL", ""),
    "NOTIFY_ON_TRADE"       : True,
    "NOTIFY_ON_ERROR"       : True,
    "NOTIFY_ON_DD"          : True,
    "NOTIFY_ON_TARGET"      : True,
    "NOTIFY_DAILY_SUMMARY"  : True,
    "SUMMARY_HOUR_UTC"      : 22,
}

# ==============================================================================
# SEHEMU 15: VALIDATION FUNCTIONS
# ==============================================================================

def get_symbol_config(symbol: str) -> Optional[Dict[str, Any]]:
    """Pata mipangilio ya symbol moja. Returns None kama haipatikani."""
    return ACTIVE_SYMBOLS.get(symbol)

def is_symbol_active(symbol: str) -> bool:
    """Angalia kama symbol imewashwa."""
    return symbol in ACTIVE_SYMBOLS

def get_max_positions_for_symbol(symbol: str) -> int:
    """Rudisha idadi ya juu ya positions kwa symbol."""
    cfg = ACTIVE_SYMBOLS.get(symbol, {})
    return cfg.get("max_positions", POSITION_CONFIG["MAX_POSITIONS_PER_SYMBOL"])

def get_lot_bounds(symbol: str) -> Tuple[float, float, float]:
    """Rudisha (min_lot, max_lot, lot_step) kwa symbol."""
    overrides = LOT_CONFIG["SYMBOL_LOT_OVERRIDES"].get(symbol, {})
    sym = ACTIVE_SYMBOLS.get(symbol, {})
    min_lot  = overrides.get("min_lot",  sym.get("min_lot",  0.01))
    max_lot  = overrides.get("max_lot",  sym.get("max_lot",  5.0))
    lot_step = overrides.get("lot_step", sym.get("lot_step", 0.01))
    return float(min_lot), float(max_lot), float(lot_step)

def get_pip_value(symbol: str) -> float:
    """Rudisha pip value ya kila lot kwa USD."""
    sym = ACTIVE_SYMBOLS.get(symbol, {})
    return float(sym.get("pip_value_per_lot", 10.0))

def validate_config() -> List[str]:
    """Kagua mipangilio na rudisha orodha ya makosa."""
    errors: List[str] = []
    if not ACTIVE_SYMBOLS:
        errors.append("ACTIVE_SYMBOLS ni tupu!")
    for sym, cfg_ in ACTIVE_SYMBOLS.items():
        if cfg_.get("min_lot", 0) >= cfg_.get("max_lot", 1):
            errors.append(f"{sym}: min_lot >= max_lot")
        if cfg_.get("max_positions", 0) <= 0:
            errors.append(f"{sym}: max_positions lazima iwe > 0")
    n_sym = len(ACTIVE_SYMBOLS)
    max_per = POSITION_CONFIG["MAX_POSITIONS_PER_SYMBOL"]
    declared_total = POSITION_CONFIG["MAX_TOTAL_POSITIONS"]
    theoretical = n_sym * max_per
    if theoretical != declared_total:
        errors.append(
            f"Position math: {n_sym} symbols × {max_per} = {theoretical}, "
            f"lakini MAX_TOTAL_POSITIONS = {declared_total}"
        )
    if RISK_CONFIG["MAX_DAILY_LOSS_PCT"] >= RISK_CONFIG["MAX_MONTHLY_LOSS_PCT"]:
        errors.append("MAX_DAILY_LOSS_PCT lazima iwe ndogo kuliko MAX_MONTHLY_LOSS_PCT")
    return errors

def get_category_symbols(category: str) -> List[str]:
    """Pata symbols za aina fulani."""
    return [s for s, c in ACTIVE_SYMBOLS.items() if c.get("category") == category]

def is_kill_zone_active() -> bool:
    """Angalia kama sasa tuko ndani ya kill zone yoyote."""
    import datetime
    now_utc = datetime.datetime.utcnow()
    h, m = now_utc.hour, now_utc.minute
    total_min = h * 60 + m
    for kz_name, kz in SESSION_CONFIG["kill_zones"].items():
        sh, sm = kz["start"]
        eh, em = kz["end"]
        start_min = sh * 60 + sm
        end_min   = eh * 60 + em
        if start_min <= total_min <= end_min:
            return True
    return False

def compute_lot_size_ai(
    balance: float,
    profit_pnl: float,
    symbol: str,
    sl_pips: float,
    signal_confidence: float = 0.60,
    volatility_regime: str = "normal",
    session: str = "LONDON",
    consecutive_losses: int = 0,
    consecutive_wins: int = 0,
    drawdown_pct: float = 0.0,
) -> float:
    """
    Hesabu ya Lot Size kwa AI — inayotokana moja kwa moja na balance/profit.

    Kanuni:
        1. Pata balance tier inayofaa
        2. Hesabu risk amount = balance × risk_pct
        3. Hesabu base lot = risk_amount / (sl_pips × pip_value)
        4. Rekebisha kwa confidence, volatility, session, streak, drawdown
        5. Clamp ndani ya min/max ya symbol

    Args:
        balance         : Saldo la akaunti (USD)
        profit_pnl      : Profit/loss iliyopatikana leo (kwa scaling)
        symbol          : Jina la symbol
        sl_pips         : Stop loss kwa pips
        signal_confidence: Confidence ya signal (0-1)
        volatility_regime: Hali ya volatility
        session         : Session ya sasa
        consecutive_losses: Hasara mfululizo
        consecutive_wins  : Ushindi mfululizo
        drawdown_pct    : Drawdown ya sasa (kama 0.05 = 5%)

    Returns:
        float: Lot size iliyohesabiwa
    """
    # Usalama
    if balance <= 0 or sl_pips <= 0:
        sym = ACTIVE_SYMBOLS.get(symbol, {})
        return float(sym.get("min_lot", 0.01))

    # Override kwa symbol
    sym_override = LOT_CONFIG["SYMBOL_LOT_OVERRIDES"].get(symbol, {})
    risk_multiplier = float(sym_override.get("risk_multiplier", 1.0))

    # Pata tier ya balance
    ai_factors = LOT_CONFIG["AI_SCALING_FACTORS"]
    tiers = ai_factors["balance_tiers"]
    selected_tier = tiers[0]
    for tier in tiers:
        if tier["min"] <= balance < tier["max"]:
            selected_tier = tier
            break

    risk_pct = selected_tier["risk_pct"] * risk_multiplier

    # Punguza risk kama tuna drawdown
    dd_rules = ai_factors["drawdown_reduction"]
    if drawdown_pct >= 0.20:
        risk_pct *= float(dd_rules["dd_20pct"])
    elif drawdown_pct >= 0.15:
        risk_pct *= float(dd_rules["dd_15pct"])
    elif drawdown_pct >= 0.10:
        risk_pct *= float(dd_rules["dd_10pct"])
    elif drawdown_pct >= 0.05:
        risk_pct *= float(dd_rules["dd_5pct"])

    # Clamp risk_pct
    risk_pct = max(LOT_CONFIG["MIN_RISK_PCT"], min(LOT_CONFIG["MAX_RISK_PCT_PER_TRADE"], risk_pct))

    # Risk amount
    equity = balance + profit_pnl if profit_pnl > 0 else balance
    risk_amount = equity * risk_pct

    # Pip value
    pip_val = get_pip_value(symbol)
    if pip_val <= 0:
        pip_val = 10.0

    # Base lot
    raw_lot = risk_amount / (sl_pips * pip_val)

    # Multipliers
    # Confidence
    conf_m = ai_factors["confidence_multipliers"]
    if signal_confidence >= 0.85:
        conf_factor = float(conf_m["extreme"])
    elif signal_confidence >= 0.75:
        conf_factor = float(conf_m["high"])
    elif signal_confidence >= 0.60:
        conf_factor = float(conf_m["medium"])
    else:
        conf_factor = float(conf_m["low"])

    # Volatility
    vol_m = ai_factors["volatility_multipliers"]
    vol_factor = float(vol_m.get(volatility_regime, 1.0))

    # Session
    sess_m = ai_factors["session_multipliers"]
    sess_factor = float(sess_m.get(session, 1.0))

    # Streak
    streak_m = ai_factors["streak_multipliers"]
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
    else:
        streak_factor = float(streak_m["loss_streak_0"])

    # Final lot
    final_lot = raw_lot * conf_factor * vol_factor * sess_factor * streak_factor

    # Clamp to symbol bounds
    min_lot, max_lot, lot_step = get_lot_bounds(symbol)
    # Round to lot_step
    if lot_step > 0:
        final_lot = round(round(final_lot / lot_step) * lot_step, LOT_CONFIG["LOT_DECIMAL_PLACES"])
    final_lot = max(min_lot, min(max_lot, final_lot))

    return float(final_lot)

# ==============================================================================
# SEHEMU 16: FIBONACCI NA SMT
# ==============================================================================

FIBONACCI_LEVELS: Dict[float, str] = {
    0.0   : "Low / Start",
    0.236 : "23.6%",
    0.382 : "38.2% (Retracement)",
    0.500 : "50.0% (Equilibrium)",
    0.618 : "61.8% (Golden Ratio / OTE Start)",
    0.705 : "70.5%",
    0.786 : "78.6% (OTE End)",
    1.000 : "High / End",
    1.272 : "127.2% Extension",
    1.618 : "161.8% Extension",
    2.618 : "261.8% Extension",
}

SMT_CORRELATION_GROUPS: Dict[str, List[str]] = {
    "US_INDICES" : ["USTECm", "US30m", "SP500m"],
    "USD_PAIRS"  : ["EURUSDm", "GBPUSDm"],
    "JPY_SAFE"   : ["USDJPYm", "XAUUSDm"],
    "CRYPTO"     : ["BTCUSDm"],
    "SYNTHETIC"  : ["VOLATILITY75"],
}

# ==============================================================================
# SEHEMU 17: MAGIC NUMBERS NA METADATA
# ==============================================================================

MAGIC_NUMBERS: Dict[str, int] = {
    "XAUUSDm"   : 202501,
    "BTCUSDm"   : 202502,
    "USTECm"    : 202503,
    "US30m"     : 202504,
    "SP500m"    : 202505,
    "EURUSDm"   : 202506,
    "GBPUSDm"   : 202507,
    "USDJPYm"   : 202508,
    "VOLATILITY75": 202509,
    "BACKTEST"  : 999999,
}

CHECK_INTERVALS: Dict[str, int] = {
    "HIGH_VOLATILITY": 5,
    "NORMAL"         : 10,
    "LOW_VOLATILITY" : 30,
    "WEEKEND"        : 60,
}

# ==============================================================================
# MWISHO WA CONFIG.PY — UTHIBITISHO WA HARAKA
# ==============================================================================

if __name__ == "__main__":
    print("=" * 70)
    print(f"{ENGINE_NAME} — CONFIG v{VERSION}")
    print("=" * 70)
    print(f"LIVE_MODE  : {LIVE_MODE}")
    print(f"Symbols    : {len(ACTIVE_SYMBOLS)} ({', '.join(ALL_SYMBOLS)})")
    print(f"Max Pos/Sym: {POSITION_CONFIG['MAX_POSITIONS_PER_SYMBOL']}")
    print(f"Max Total  : {POSITION_CONFIG['MAX_TOTAL_POSITIONS']}")
    print(f"Base Risk  : {LOT_CONFIG['BASE_RISK_PCT']*100:.1f}%")
    print(f"Max DD/Day : {RISK_CONFIG['MAX_DAILY_LOSS_PCT']*100:.1f}%")
    print()

    # Validation
    errs = validate_config()
    if errs:
        print("⚠️  CONFIG ERRORS:")
        for e in errs:
            print(f"   ✗ {e}")
    else:
        print("✅ Config validation passed — hakuna makosa!")

    # Lot size demo
    print()
    print("── Lot Size Demo (AI Dynamic Sizing) ──")
    test_cases = [
        (10,    0,   "XAUUSDm", 150, 0.65, "LONDON"),
        (50,    0,   "XAUUSDm", 150, 0.70, "LONDON"),
        (100,   0,   "EURUSDm", 100, 0.65, "LONDON"),
        (500,   20,  "BTCUSDm", 500, 0.72, "NEW_YORK"),
        (1000,  50,  "USTECm",  200, 0.68, "OVERLAP"),
        (5000,  200, "GBPUSDm", 100, 0.80, "NEW_YORK"),
        (10,    0,   "VOLATILITY75", 300, 0.75, "ALL"),
    ]
    print(f"  {'Symbol':12} {'Bal':>7} {'Profit':>7} {'SL':>5} {'Conf':>5} {'Session':10} → {'Lot':>6}")
    print("  " + "-" * 65)
    for bal, prof, sym, sl, conf, sess in test_cases:
        lot = compute_lot_size_ai(bal, prof, sym, sl, conf, "normal", sess)
        print(f"  {sym:12} ${bal:>6} ${prof:>6} {sl:>5}p {conf:.2f} {sess:10} → {lot:.2f}")
    print()
    print("=" * 70)
    print("ONYO: Weka LIVE_MODE=True TU baada ya majaribio ya DEMO kwenye!")
    print("=" * 70)
