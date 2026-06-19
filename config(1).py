#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
================================================================================
CONFIG.py — TJR Smart Money Engine — Mipangilio Kamili
================================================================================
Toleo: 3.0 (Ultimate)
Mwandishi: TJR Team

MAELEZO:
    Faili hili lina mipangilio yote ya mfumo wa biashara ya TJR Smart Money Engine.
    Inajumuisha mipangilio ya:
        - Symbols na timeframes (jozi za fedha)
        - Vipimo vya hatari (risk management)
        - Mipangilio ya signal generation
        - Mipangilio ya liquidity analysis
        - Mipangilio ya execution
        - Kill zones na masaa ya biashara
        - Mipangilio ya logging

MATUMIZI:
    from config import SIGNAL_CONFIG, LIQUIDITY_CONFIG, EXECUTOR_CONFIG, SYMBOLS

ONYO:
    - Badilisha LIVE_MODE = True TU baada ya kujaribu kwa DEMO account!
    - Angalia na ubadilishe mipangilio ya hatari kulingana na akaunti yako.
================================================================================
"""

from __future__ import annotations
from typing import Dict, Any, List, Tuple, Optional

# ==============================================================================
# SEHEMU 1: MIPANGILIO YA SYMBOLS NA TIMEFRAMES
# ==============================================================================

# Symbols zote zinazosaidiwa
SYMBOLS = {
    # Forex Majors
    'EURUSD': {
        'description': 'Euro vs US Dollar',
        'category': 'Forex Major',
        'pip_value': 10.0,       # dola kwa pip kwa 1 standard lot
        'spread_max': 2.0,       # pips za juu za spread (kukataa trade)
        'session': 'london_ny',
        'priority': 1
    },
    'GBPUSD': {
        'description': 'British Pound vs US Dollar',
        'category': 'Forex Major',
        'pip_value': 10.0,
        'spread_max': 3.0,
        'session': 'london_ny',
        'priority': 1
    },
    'USDJPY': {
        'description': 'US Dollar vs Japanese Yen',
        'category': 'Forex Major',
        'pip_value': 9.0,
        'spread_max': 2.0,
        'session': 'asian_london',
        'priority': 2
    },
    'USDCHF': {
        'description': 'US Dollar vs Swiss Franc',
        'category': 'Forex Major',
        'pip_value': 10.0,
        'spread_max': 3.0,
        'session': 'london',
        'priority': 2
    },
    'AUDUSD': {
        'description': 'Australian Dollar vs US Dollar',
        'category': 'Forex Major',
        'pip_value': 10.0,
        'spread_max': 2.5,
        'session': 'asian_london',
        'priority': 2
    },
    'USDCAD': {
        'description': 'US Dollar vs Canadian Dollar',
        'category': 'Forex Major',
        'pip_value': 7.5,
        'spread_max': 3.0,
        'session': 'ny',
        'priority': 3
    },
    'NZDUSD': {
        'description': 'New Zealand Dollar vs US Dollar',
        'category': 'Forex Major',
        'pip_value': 10.0,
        'spread_max': 3.0,
        'session': 'asian',
        'priority': 3
    },

    # Forex Minors
    'EURGBP': {
        'description': 'Euro vs British Pound',
        'category': 'Forex Minor',
        'pip_value': 12.0,
        'spread_max': 3.0,
        'session': 'london',
        'priority': 3
    },
    'EURJPY': {
        'description': 'Euro vs Japanese Yen',
        'category': 'Forex Minor',
        'pip_value': 9.0,
        'spread_max': 3.0,
        'session': 'london_asian',
        'priority': 2
    },
    'GBPJPY': {
        'description': 'British Pound vs Japanese Yen',
        'category': 'Forex Minor',
        'pip_value': 9.0,
        'spread_max': 4.0,
        'session': 'london_ny',
        'priority': 2
    },
    'EURAUD': {
        'description': 'Euro vs Australian Dollar',
        'category': 'Forex Minor',
        'pip_value': 6.8,
        'spread_max': 4.0,
        'session': 'london',
        'priority': 3
    },

    # Commodities / Metals
    'XAUUSD': {
        'description': 'Gold vs US Dollar',
        'category': 'Commodity',
        'pip_value': 100.0,
        'spread_max': 0.50,
        'session': 'london_ny',
        'priority': 1
    },
    'XAGUSD': {
        'description': 'Silver vs US Dollar',
        'category': 'Commodity',
        'pip_value': 50.0,
        'spread_max': 0.05,
        'session': 'ny',
        'priority': 3
    },

    # Indices (CFD)
    'US30': {
        'description': 'Dow Jones Industrial Average',
        'category': 'Index',
        'pip_value': 1.0,
        'spread_max': 5.0,
        'session': 'ny',
        'priority': 2
    },
    'SPX500': {
        'description': 'S&P 500 Index',
        'category': 'Index',
        'pip_value': 1.0,
        'spread_max': 0.50,
        'session': 'ny',
        'priority': 2
    },
    'NAS100': {
        'description': 'NASDAQ 100',
        'category': 'Index',
        'pip_value': 1.0,
        'spread_max': 2.0,
        'session': 'ny',
        'priority': 2
    },
    'GER40': {
        'description': 'German DAX 40',
        'category': 'Index',
        'pip_value': 1.0,
        'spread_max': 2.0,
        'session': 'london',
        'priority': 3
    },

    # Cryptocurrencies (kwa brokers wanaosaidiwa)
    'BTCUSD': {
        'description': 'Bitcoin vs US Dollar',
        'category': 'Crypto',
        'pip_value': 1.0,
        'spread_max': 50.0,
        'session': '24h',
        'priority': 3
    },
    'ETHUSD': {
        'description': 'Ethereum vs US Dollar',
        'category': 'Crypto',
        'pip_value': 1.0,
        'spread_max': 5.0,
        'session': '24h',
        'priority': 4
    },
}

# Default symbol kwa execution
DEFAULT_SYMBOL = 'EURUSD'

# Timeframes zinazoungwa mkono (MT5 format)
TIMEFRAMES = {
    'M1':  {'label': '1 Minute',  'seconds': 60,    'mt5_code': 'TIMEFRAME_M1'},
    'M5':  {'label': '5 Minutes', 'seconds': 300,   'mt5_code': 'TIMEFRAME_M5'},
    'M15': {'label': '15 Minutes','seconds': 900,   'mt5_code': 'TIMEFRAME_M15'},
    'M30': {'label': '30 Minutes','seconds': 1800,  'mt5_code': 'TIMEFRAME_M30'},
    'H1':  {'label': '1 Hour',    'seconds': 3600,  'mt5_code': 'TIMEFRAME_H1'},
    'H4':  {'label': '4 Hours',   'seconds': 14400, 'mt5_code': 'TIMEFRAME_H4'},
    'D1':  {'label': '1 Day',     'seconds': 86400, 'mt5_code': 'TIMEFRAME_D1'},
    'W1':  {'label': '1 Week',    'seconds': 604800,'mt5_code': 'TIMEFRAME_W1'},
}

# Multi-timeframe cascade (HTF -> LTF kwa ajili ya uchambuzi)
MTF_CASCADES = {
    'scalping': {
        'htf': 'H1',
        'mtf': 'M15',
        'ltf': 'M5',
        'entry_tf': 'M1',
        'description': 'Scalping setup kwa mara kwa mara'
    },
    'intraday': {
        'htf': 'H4',
        'mtf': 'H1',
        'ltf': 'M15',
        'entry_tf': 'M5',
        'description': 'Intraday trading kwa siku moja'
    },
    'swing': {
        'htf': 'D1',
        'mtf': 'H4',
        'ltf': 'H1',
        'entry_tf': 'M15',
        'description': 'Swing trading kwa siku kadhaa'
    },
    'position': {
        'htf': 'W1',
        'mtf': 'D1',
        'ltf': 'H4',
        'entry_tf': 'H1',
        'description': 'Position trading kwa wiki au zaidi'
    }
}

# ==============================================================================
# SEHEMU 2: KILL ZONES NA MASAA YA BIASHARA
# ==============================================================================

# Vikao vya soko (kwa wakati wa UTC)
TRADING_SESSIONS = {
    'asian': {
        'name': 'Asian Session',
        'start_utc': 0,     # 00:00 UTC (Tokyo/Sydney inaanza)
        'end_utc': 9,       # 09:00 UTC
        'pairs': ['USDJPY', 'AUDUSD', 'NZDUSD', 'EURJPY'],
        'volatility': 'LOW',
        'description': 'Kipindi cha Tokyo na Sydney'
    },
    'london': {
        'name': 'London Session',
        'start_utc': 7,     # 07:00 UTC
        'end_utc': 16,      # 16:00 UTC
        'pairs': ['EURUSD', 'GBPUSD', 'EURGBP', 'EURJPY'],
        'volatility': 'HIGH',
        'description': 'Kipindi cha London (kikubwa zaidi duniani)'
    },
    'new_york': {
        'name': 'New York Session',
        'start_utc': 13,    # 13:00 UTC
        'end_utc': 22,      # 22:00 UTC
        'pairs': ['EURUSD', 'GBPUSD', 'USDCAD', 'US30', 'NAS100'],
        'volatility': 'HIGH',
        'description': 'Kipindi cha New York'
    },
    'london_ny_overlap': {
        'name': 'London-NY Overlap',
        'start_utc': 13,    # 13:00 UTC
        'end_utc': 16,      # 16:00 UTC
        'pairs': ['EURUSD', 'GBPUSD', 'GBPJPY'],
        'volatility': 'VERY_HIGH',
        'description': 'Overlap ya London na New York (biashara nyingi zaidi)'
    },
    'asian_london_overlap': {
        'name': 'Asian-London Overlap',
        'start_utc': 7,     # 07:00 UTC
        'end_utc': 9,       # 09:00 UTC
        'pairs': ['EURJPY', 'GBPJPY', 'USDJPY'],
        'volatility': 'HIGH',
        'description': 'Overlap ya Asian na London'
    },
}

# Kill zones maalum (ICT concept) — wakati wa UTC
KILL_ZONES = {
    'asian_kz': {
        'start': (0, 0),    # (saa, dakika)
        'end': (4, 0),
        'description': 'Asian Kill Zone (ACC/DIST ya London)',
        'bias': 'NEUTRAL',
        'priority': 'MEDIUM'
    },
    'london_kz': {
        'start': (7, 0),
        'end': (11, 0),
        'description': 'London Kill Zone (main sweep zone)',
        'bias': 'DIRECTIONAL',
        'priority': 'HIGH'
    },
    'ny_am_kz': {
        'start': (13, 30),
        'end': (16, 0),
        'description': 'New York AM Kill Zone (reversals/continuations)',
        'bias': 'DIRECTIONAL',
        'priority': 'HIGH'
    },
    'ny_pm_kz': {
        'start': (18, 0),
        'end': (20, 0),
        'description': 'New York PM Kill Zone (lower priority)',
        'bias': 'REVERSAL',
        'priority': 'LOW'
    },
    'london_close': {
        'start': (15, 0),
        'end': (16, 30),
        'description': 'London Close (risk reduction)',
        'bias': 'REVERSAL',
        'priority': 'MEDIUM'
    },
}

# Siku ambazo biashara haifanyiki
RESTRICTED_HOURS = {
    'daily': {
        'avoid_first_minutes': 15,   # Dakika 15 za kwanza baada ya kufunguliwa soko
        'avoid_last_minutes': 30,    # Dakika 30 za mwisho kabla ya kufungwa
        'avoid_weekend_close': True, # Epuka biashara mwisho wa wiki
    },
    'weekly': {
        'monday_caution': True,   # Uangalifu siku ya Jumatatu (gap risk)
        'friday_close_early': True, # Funga trades mapema Ijumaa
        'friday_no_new_trades_after': 16,  # Hakuna trades mpya Ijumaa baada ya saa hii
    }
}

# ==============================================================================
# SEHEMU 3: MIPANGILIO YA SIGNAL ENGINE
# ==============================================================================

SIGNAL_CONFIG = {
    # --- Mipangilio ya msingi ---
    'default_lookback': 150,          # Mishumaa ya kuangalia kwa uchambuzi
    'min_bars_required': 80,          # Mishumaa mingi inayohitajika
    'rsi_period': 14,                 # Kipindi cha RSI
    'rsi_ob': 70.0,                   # RSI overbought threshold
    'rsi_os': 30.0,                   # RSI oversold threshold
    'atr_period': 14,                 # Kipindi cha ATR

    # --- Mipangilio ya confidence ---
    'confidence_temp': 6.0,           # Joto la sigmoid (confidence sharpness)
    'strong_confidence': 0.62,        # Threshold ya signal kali
    'weak_confidence': 0.50,          # Threshold ya signal dhaifu
    'min_signal_confidence': 0.48,    # Confidence ya chini kabisa

    # --- Mipangilio ya Order Blocks ---
    'ob_body_multiplier': 1.6,        # Kizidishi cha mwili kwa OB detection
    'ob_lookback': 100,               # Mishumaa ya nyuma kwa OB search
    'ob_max_age': 200,                # Umri wa juu wa OB (katika mishumaa)
    'ob_min_touches': 1,              # Touch za chini kwa OB validation
    'ob_max_touches': 6,              # Touch za juu (zaidi = weak)
    'ob_premium_zone': 0.75,          # Sehemu ya juu ya OB kama premium
    'ob_discount_zone': 0.25,         # Sehemu ya chini ya OB kama discount

    # --- Mipangilio ya FVG ---
    'fvg_min_gap_atr_multiple': 0.1,  # Pengo la chini la FVG (x ATR)
    'fvg_visit_limit': 3,             # Visits za juu kwa FVG valid
    'fvg_max_age': 150,               # Umri wa juu wa FVG (mishumaa)
    'fvg_class_a_min_gap': 0.3,       # Pengo la class A FVG (x ATR)

    # --- Mipangilio ya Swings ---
    'swing_left': 3,                  # Mishumaa ya kushoto kwa swing detection
    'swing_right': 3,                 # Mishumaa ya kulia kwa swing detection
    'swing_htf_left': 5,              # Swing left kwa HTF
    'swing_htf_right': 5,             # Swing right kwa HTF

    # --- Mipangilio ya MSS/BOS ---
    'mss_lookback': 5,                # Lookback kwa MSS
    'bos_lookback': 50,               # Lookback kwa BOS
    'choch_lookback': 30,             # Lookback kwa CHoCH (Change of Character)

    # --- Mipangilio ya Reversal ---
    'reversal_rcm_threshold': 65.0,   # RCM score ya reversal
    'reversal_wick_ratio': 0.6,       # Ratio ya wick kwa reversal confirmation
    'reversal_vol_spike': 1.6,        # Volume spike multiplier kwa reversal

    # --- Mipangilio ya Premium/Discount ---
    'premium_zone_pct': 0.8,          # Sehemu ya juu ya range = premium
    'discount_zone_pct': 0.2,         # Sehemu ya chini ya range = discount
    'equilibrium_pct': 0.5,           # Katikati ya range = equilibrium

    # --- Mipangilio ya VSA ---
    'vsa_volume_threshold': 0.7,      # Volume dhaifu ratio (< x * avg)
    'vsa_upthrust_vol': 1.5,          # Volume kwa upthrust
    'vsa_selling_climax_vol': 2.0,    # Volume kwa selling climax

    # --- Mipangilio ya Momentum ---
    'dmr_lookback': 3,                # Candles kwa DMR calculation
    'rvi_lookback': 10,               # Lookback kwa RVI

    # --- Mipangilio ya Multi-Timeframe ---
    'htf_ema_period': 50,             # EMA ya HTF
    'htf_sma_period': 100,            # SMA ya HTF
    'htf_alignment_weight': 0.15,     # Weight ya HTF alignment kwenye score

    # --- Mipangilio ya Wyckoff ---
    'wyckoff_lookback': 200,          # Lookback kwa Wyckoff phases
    'wyckoff_min_range_atr': 3.0,     # Range ya chini ya Wyckoff (x ATR)

    # --- Mipangilio ya Candle Patterns ---
    'doji_threshold': 0.05,           # Ratio ya mwili kwa doji
    'hammer_wick_ratio': 2.0,         # Ratio ya wick kwa hammer
    'engulfing_body_ratio': 1.0,      # Engulfing body lazima ifikie (x previous body)
    'pin_bar_wick_ratio': 0.66,       # Pin bar: wick >= x * total range

    # --- Mipangilio ya AI Ensemble ---
    'ai_conf_threshold': 0.6,         # AI confidence threshold
    'ai_agree_boost': 0.18,           # Score boost kama AI inakubaliana
    'ai_conflict_penalty': 0.3,       # Score penalty kama AI inapingana

    # --- Mipangilio ya SL/TP ---
    'sl_atr_multiplier': 1.0,         # SL = ATR x hii
    'min_reward_ratio': 1.5,          # Ratio ya chini ya reward
    'max_reward_ratio': 4.0,          # Ratio ya juu ya reward
    'reversal_sl_multiplier': 1.2,    # SL pana zaidi kwa reversals

    # --- Mipangilio ya Scoring ---
    'score_weights': {
        'mss': 20,
        'liq_sweep': 16,
        'true_reversal': 22,
        'ob_retest': 12,
        'fvg': 10,
        'price_rsi_div': 12,
        'po3': 10,
        'bos': 8,
        'ifvg': 8,
        'bpr': 10,
        'ob_type': 8,
        'engulfing': 7,
        'rsi_extreme': 6,
        'div_simple': 10,
        'vsa': 8,
        'pressure_high': 12,
        'of_shift': 10,
        'cisd': 5,
        'rcm_reversal': 14,
        'price_vol_div': 8,
    },

    # --- Debug / Verbose ---
    'verbose': False,
    'log_level': 'INFO',
}

# ==============================================================================
# SEHEMU 4: MIPANGILIO YA LIQUIDITY ANALYZER
# ==============================================================================

LIQUIDITY_CONFIG = {
    # --- Mipangilio ya Msingi ---
    'default_lookback': 100,          # Lookback ya default
    'atr_period': 14,                 # Kipindi cha ATR
    'verbose': False,

    # --- Volume Profile ---
    'volume_bins': 80,                # Bins kwa volume profile
    'value_area_pct': 0.70,           # Value area percentage
    'hvn_threshold': 1.0,             # HVN = volume > mean + threshold * std
    'lvn_threshold': 0.5,             # LVN = volume < mean * threshold

    # --- Imbalance Zones ---
    'imbalance_grid': 50,             # Grid bins kwa imbalance
    'imbalance_max_visits': 2,        # Visits za juu kwa zone valid

    # --- Sweeps ---
    'sweep_wick_threshold': 0.5,      # Wick ya chini (x ATR) kwa sweep
    'sweep_lookback': 80,             # Lookback kwa sweep detection

    # --- Order Flow ---
    'order_flow_lookback': 20,        # Lookback kwa order flow shift
    'absorption_vol_mult': 1.5,       # Volume multiplier kwa absorption
    'exhaustion_vol_ratio': 0.7,      # Volume ratio kwa exhaustion
    'displacement_threshold': 0.5,   # Threshold ya displacement strength

    # --- Liquidity Clusters ---
    'cluster_bins': 50,               # Bins kwa cluster detection
    'cluster_min_volume': 0.1,        # Kiwango cha chini cha volume (% ya jumla)
    'cluster_merge_threshold': 0.001, # Karibu kiasi gani clusters ziunganishwe

    # --- Stop Runs ---
    'stop_run_vol_mult': 1.5,         # Volume multiplier kwa stop run
    'stop_run_lookback': 20,          # Lookback kwa stop runs

    # --- Iceberg Orders ---
    'iceberg_vol_spike': 2.0,         # Volume spike threshold
    'iceberg_window': 20,             # Dirisha la kutafuta
    'iceberg_min_occurrences': 3,     # Matukio ya chini

    # --- Volatility Regime ---
    'vol_regime_atr_low': 0.7,        # ATR ratio kwa LOW volatility
    'vol_regime_atr_high': 1.3,       # ATR ratio kwa HIGH volatility

    # --- VWAP ---
    'vwap_std_bands': [1.0, 2.0, 3.0], # VWAP standard deviation bands
    'vwap_session_reset': True,       # Reset VWAP kila siku

    # --- Session Liquidity ---
    'session_high_low_lookback': 5,   # Bars kwa kukokotoa session H/L
    'midnight_open_lookback': 3,      # Bars kwa midnight open

    # --- Manipulation Detection ---
    'manipulation_vol_mult': 2.5,     # Volume spike kwa manipulation
    'manipulation_reverse_pct': 0.5,  # % ya reversal kwa manipulation
    'manipulation_lookback': 10,      # Lookback kwa manipulation check

    # --- Pressure ---
    'pressure_lookback': 50,          # Lookback kwa pressure calculation

    # --- Premium / Discount ---
    'premium_pct': 0.80,              # Sehemu ya juu ya range = premium
    'discount_pct': 0.20,             # Sehemu ya chini ya range = discount

    # --- Liquidity Score Weights ---
    'score_weights': {
        'volume_profile': 20,
        'order_flow': 20,
        'volatility': 10,
        'sweeps': 15,
        'clusters': 15,
        'stop_runs': 10,
        'imbalance': 10,
    },
}

# ==============================================================================
# SEHEMU 5: MIPANGILIO YA TRADE EXECUTOR
# ==============================================================================

EXECUTOR_CONFIG = {
    # --- Mipangilio ya Msingi ---
    'LIVE_MODE': False,               # LAZIMA uwe False mpaka uwe tayari kwa live!
    'SYMBOL': DEFAULT_SYMBOL,         # Symbol ya kufanyia biashara
    'ENTRY_TIMEFRAME': 'M5',          # TFL (entry timeframe)
    'HTF_TIMEFRAME': 'H1',            # HTF (higher timeframe)
    'MTF_TIMEFRAME': 'M15',           # MTF (medium timeframe)
    'FETCH_BARS': 800,                # Bars za kufetch kwa LTF
    'HTF_FETCH_BARS': 500,            # Bars za kufetch kwa HTF
    'MTF_FETCH_BARS': 600,            # Bars za kufetch kwa MTF

    # --- Hatari (Risk Management) ---
    'RISK_PCT': 0.02,                 # 2% ya balance kwa kila trade
    'MAX_DAILY_LOSS_PCT': 0.06,       # 6% daily drawdown limit
    'MAX_WEEKLY_LOSS_PCT': 0.12,      # 12% weekly drawdown limit
    'MAX_MONTHLY_LOSS_PCT': 0.20,     # 20% monthly drawdown limit
    'MAX_CONSECUTIVE_LOSSES': 3,      # Hasara mfululizo za juu kabla ya kusimama

    # --- Lots ---
    'LOT_SIZE': None,                 # None = tumia risk % based sizing
    'MIN_LOT': 0.01,                  # Lot ya chini
    'MAX_LOT': 5.0,                   # Lot ya juu
    'LAYER_LOTS': [0.01, 0.01, 0.02], # Lots kwa layered entries
    'ABSOLUTE_MAX_LOT_PER_ORDER': 5.0, # Kikomo cha juu kwa amri moja
    'ABSOLUTE_MAX_OPEN_LOTS': 10.0,   # Kikomo cha juu cha lots wazi

    # --- Signal Thresholds ---
    'CONFIDENCE_THRESHOLD': 0.55,     # Confidence ya chini kwa trade
    'HTF_ALIGNMENT_MIN': 0.45,        # Alignment ya chini kwa HTF/LTF
    'RCM_MIN_SCORE': 45.0,            # RCM score ya chini

    # --- SL/TP ---
    'SL_ATR_MULT': 1.0,               # SL multiplier
    'MIN_REWARD_RATIO': 1.5,          # TP/SL ya chini
    'MAX_REWARD_RATIO': 4.0,          # TP/SL ya juu
    'TRAILING_ATR_MULT': 0.5,         # Trailing stop ATR multiplier
    'BREAKEVEN_TRIGGER_R': 1.0,       # Kuhamia breakeven baada ya R ya hii

    # --- Position Management ---
    'PARTIAL_CLOSE_R': 2.0,           # Funga sehemu baada ya R ya hii
    'PARTIAL_CLOSE_PCT': 0.50,        # % ya kufunga (50%)
    'MAX_OPEN_PER_SETUP': 1,          # Positions za juu kwa setup moja

    # --- MT5 Settings ---
    'MAGIC': 987654,                  # Magic number
    'TRADE_COMMENT': 'TJR_AI_SMT',    # Maoni ya trade
    'DEVIATION': 20,                  # Deviation ya bei inayokubalika

    # --- Order Types ---
    'USE_LIMIT_ORDERS': False,        # Tumia limit orders badala ya market
    'LIMIT_OFFSET_ATR': 0.3,          # Offset ya limit order (x ATR)
    'ORDER_EXPIRY_BARS': 5,           # Bars kabla ya order kufuta

    # --- Kill Zone Sessions ---
    'KILL_ZONE_SESSIONS': [(7, 16)],  # UTC: London session (saa 7-16)
    'PREFERRED_SESSIONS': ['london', 'london_ny_overlap'],
    'AVOID_LOW_LIQUIDITY': True,      # Epuka wakati wa liquidity ndogo

    # --- Timing ---
    'CHECK_INTERVAL_SEC': 10,         # Sekunde kati ya kila check
    'MAX_CYCLE_TIME_SEC': 8,          # Muda wa juu wa kila cycle

    # --- Safety Features ---
    'EMERGENCY_STOP': False,          # Emergency stop - funga kila kitu
    'MAX_DRAWDOWN_CLOSE_ALL': 0.15,   # Funga kila kitu kama drawdown > hii
    'ANTI_MARTINGALE': True,          # Punguza size baada ya hasara

    # --- Logging ---
    'LOG_DIR': 'executor_logs',       # Saraka ya logs
    'LOG_TRADES': True,               # Hifadhi kila trade
    'LOG_FORMAT': 'json',             # Format ya logs (json au csv)
    'MAX_LOG_SIZE_MB': 50,            # Ukubwa wa juu wa log file
    'DIAGNOSTIC_MODE': False,         # Hifadhi diagnostics za kina

    # --- Notifications ---
    'NOTIFY_ON_TRADE': False,         # Notify kwa kila trade
    'NOTIFY_EMAIL': '',               # Email ya notifications
    'NOTIFY_TELEGRAM_TOKEN': '',      # Telegram bot token
    'NOTIFY_TELEGRAM_CHAT': '',       # Telegram chat ID

    # --- Backtesting ---
    'BACKTEST_MODE': False,           # Hali ya backtest
    'BACKTEST_INITIAL_CAPITAL': 10000.0,  # Capital ya kuanza backtest
    'BACKTEST_COMMISSION': 0.0001,    # Commission (% ya trade)
    'BACKTEST_SLIPPAGE': 0.5,         # Slippage ya wastani (pips)
}

# ==============================================================================
# SEHEMU 6: MIPANGILIO YA MULTI-SYMBOL
# ==============================================================================

MULTI_SYMBOL_CONFIG = {
    'ACTIVE_SYMBOLS': ['EURUSD', 'GBPUSD', 'XAUUSD'],  # Symbols zinazofanya kazi
    'MAX_SIMULTANEOUS_TRADES': 3,      # Trades za juu kwa wakati mmoja
    'CORRELATION_LIMIT': 0.80,         # Usimamishe trade kama correlation > hii
    'PORTFOLIO_RISK_PCT': 0.06,        # Total portfolio risk ya juu
    'SYMBOL_RISK_ALLOCATION': {
        'EURUSD': 0.33,
        'GBPUSD': 0.33,
        'XAUUSD': 0.34,
    },
    'CORRELATION_PAIRS': [
        # Pairs zinazohusiana ambazo hazipaswi kufunguliwa pamoja
        ('EURUSD', 'GBPUSD'),    # Strong positive correlation
        ('EURUSD', 'USDCHF'),    # Strong negative correlation
        ('AUDUSD', 'NZDUSD'),    # Strong positive correlation
    ],
}

# ==============================================================================
# SEHEMU 7: MIPANGILIO YA PATTERN DETECTION
# ==============================================================================

PATTERN_CONFIG = {
    # --- Candle Patterns ---
    'DOJI_BODY_RATIO': 0.05,          # Mwili lazima uwe < x ya jumla range
    'LONG_LEGGED_DOJI_WICK': 0.3,     # Wick ya chini kwa long-legged doji
    'HAMMER_WICK_RATIO': 2.0,         # Lower wick >= x * body
    'SHOOTING_STAR_WICK_RATIO': 2.0,  # Upper wick >= x * body
    'MARUBOZU_WICK_RATIO': 0.05,      # Wick ya juu kwa marubozu (< x * body)
    'SPINNING_TOP_WICK_RATIO': 1.0,   # Upper/lower wick >= body
    'PIN_BAR_WICK_PCT': 0.66,         # Wick >= x * total range
    'INSIDE_BAR_STRICT': False,       # Strict: high & low ndani kabisa

    # --- SMT Patterns ---
    'SMT_DIVERGENCE_WINDOW': 20,      # Dirisha la kutafuta divergence
    'SMT_MIN_DIFF_PCT': 0.002,        # Tofauti ya chini (%) kati ya pairs

    # --- Wyckoff ---
    'WYCKOFF_MIN_PHASE_BARS': 20,     # Bars za chini kwa Wyckoff phase
    'WYCKOFF_MAX_PHASE_BARS': 200,    # Bars za juu kwa Wyckoff phase
    'WYCKOFF_SPRING_WICK': 0.3,       # Spring: wick chini ya support (x ATR)
    'WYCKOFF_UPTHRUST_WICK': 0.3,     # Upthrust: wick juu ya resistance

    # --- Elliott Wave ---
    'ELLIOTT_MIN_WAVE_SIZE': 20,      # Saizi ya chini ya wave (mishumaa)
    'ELLIOTT_WAVE_RATIO_MIN': 0.382,  # Fibonacci ratio ya chini
    'ELLIOTT_WAVE_RATIO_MAX': 0.618,  # Fibonacci ratio ya juu

    # --- Fibonacci ---
    'FIB_LEVELS': [0.0, 0.236, 0.382, 0.5, 0.618, 0.786, 1.0, 1.272, 1.618],
    'FIB_GOLDEN_ZONE': (0.618, 0.786),  # OTE (Optimal Trade Entry)
    'FIB_EXTENSION_TARGETS': [1.272, 1.618, 2.618],  # TP targets

    # --- Supply/Demand ---
    'SD_MIN_CANDLES': 3,              # Mishumaa ya chini kwa S/D zone
    'SD_MAX_TESTS': 3,                # Tests za juu kabla zone haijakuwa valid
    'SD_FRESHNESS_BARS': 200,         # Zone ni "fresh" kwa bars hizi
    'SD_STRENGTH_MULTIPLIER': 1.4,    # Ukubwa wa mwendo kuondoka S/D

    # --- ICT Concepts ---
    'INDUCEMENT_LOOKBACK': 50,        # Lookback kwa inducement detection
    'TURTLE_SOUP_LOOKBACK': 20,       # Lookback kwa turtle soup pattern
    'SILVER_BULLET_HOURS': [(10, 11), (14, 15), (15, 16)],  # Silver Bullet windows (NY time)
    'OTE_FIB_ZONE': (0.618, 0.786),   # Optimal Trade Entry zone
    'IPDA_LOOKBACK': 20,              # IPDA (Interbank Price Delivery Algorithm)
}

# ==============================================================================
# SEHEMU 8: MIPANGILIO YA BACKTESTING NA TATHMINI
# ==============================================================================

BACKTEST_CONFIG = {
    'initial_capital': 10000.0,       # Capital ya kuanza
    'commission_pct': 0.0001,         # Commission (%)
    'slippage_pips': 0.5,             # Slippage ya wastani (pips)
    'spread_included': True,          # Jumlisha spread kwenye cost
    'use_tick_data': False,           # Tumia tick data (polepole zaidi)

    # --- Walk-Forward ---
    'walk_forward_in_sample': 0.70,   # 70% ya data kwa in-sample
    'walk_forward_out_sample': 0.30,  # 30% ya data kwa out-of-sample
    'walk_forward_windows': 5,        # Idadi ya windows za walk-forward

    # --- Performance Metrics ---
    'benchmark_profit_factor': 1.5,   # Profit factor ya chini inayokubalika
    'benchmark_win_rate': 0.45,       # Win rate ya chini inayokubalika
    'benchmark_max_dd': 0.20,         # Drawdown ya juu inayokubalika
    'benchmark_sharpe': 1.0,          # Sharpe ratio ya chini inayokubalika

    # --- Monte Carlo ---
    'mc_simulations': 1000,           # Simulations za Monte Carlo
    'mc_confidence': 0.95,            # Confidence level

    # --- Optimization ---
    'opt_metric': 'profit_factor',    # Metric ya kuboresha
    'opt_trials': 100,                # Trials za optimization
}

# ==============================================================================
# SEHEMU 9: MIPANGILIO YA LOGGING NA MONITORING
# ==============================================================================

LOGGING_CONFIG = {
    'log_dir': 'logs',
    'log_level': 'INFO',
    'log_format': '%(asctime)s [%(levelname)s] %(name)s: %(message)s',
    'date_format': '%Y-%m-%d %H:%M:%S',
    'max_file_size_mb': 50,
    'backup_count': 5,
    'console_output': True,
    'file_output': True,

    # Per-module log levels
    'module_levels': {
        'TJR_SIGNALS': 'INFO',
        'TJR_LIQUIDITY': 'INFO',
        'TJR_EXECUTOR': 'INFO',
    },

    # Trade log columns
    'trade_log_columns': [
        'timestamp', 'symbol', 'direction', 'signal_type', 'confidence',
        'entry_price', 'sl', 'tp', 'lot_size', 'magic', 'comment',
        'htf_trend', 'ltf_mss', 'liquidity_score', 'rcm_score',
        'reasons', 'session', 'timeframe', 'atr'
    ],
}

# ==============================================================================
# SEHEMU 10: MIPANGILIO YA UJUMLA NA UINGIZAJI HARAKA
# ==============================================================================

# Default timeframe cascades kwa symbol types
DEFAULT_CASCADES = {
    'Forex Major': 'intraday',
    'Forex Minor': 'intraday',
    'Commodity': 'intraday',
    'Index': 'scalping',
    'Crypto': 'swing',
}

# Fibonacci levels muhimu
FIB_LEVELS = {
    0.0:   'Low',
    0.236: '23.6%',
    0.382: '38.2%',
    0.5:   '50%',
    0.618: '61.8% (Golden Ratio)',
    0.786: '78.6%',
    1.0:   'High',
    1.272: '127.2%',
    1.618: '161.8%',
    2.618: '261.8%',
}

# SMT correlation pairs
SMT_CORRELATION_PAIRS = {
    'DXY_pairs': ['EURUSD', 'GBPUSD', 'AUDUSD', 'NZDUSD'],
    'DXY_inverse': ['USDJPY', 'USDCHF', 'USDCAD'],
    'gold_silver': ['XAUUSD', 'XAGUSD'],
    'eur_correlated': ['EURUSD', 'EURGBP', 'EURJPY', 'EURAUD'],
}

# Nambari za uchawi (magic numbers) kwa strategies tofauti
MAGIC_NUMBERS = {
    'scalping': 100001,
    'intraday': 100002,
    'swing': 100003,
    'reversal': 100004,
    'breakout': 100005,
    'test': 999999,
}

# Muda wa kukagua (sekunde) kwa hali tofauti za soko
CHECK_INTERVALS = {
    'HIGH_VOLATILITY': 5,    # Kagua kila sekunde 5
    'NORMAL': 10,            # Kagua kila sekunde 10
    'LOW_VOLATILITY': 30,    # Kagua kila sekunde 30
    'WEEKEND': 60,           # Kagua kila dakika 1
}

# ==============================================================================
# MWISHO WA CONFIG.PY
# ==============================================================================

if __name__ == '__main__':
    print("=" * 60)
    print("TJR Smart Money Engine — CONFIG.py")
    print("=" * 60)
    print(f"Symbols zinazoungwa mkono: {len(SYMBOLS)}")
    print(f"Timeframes: {list(TIMEFRAMES.keys())}")
    print(f"Kill zones: {list(KILL_ZONES.keys())}")
    print(f"LIVE_MODE: {EXECUTOR_CONFIG['LIVE_MODE']}")
    print(f"Default symbol: {EXECUTOR_CONFIG['SYMBOL']}")
    print(f"Risk per trade: {EXECUTOR_CONFIG['RISK_PCT']*100:.1f}%")
    print(f"Confidence threshold: {EXECUTOR_CONFIG['CONFIDENCE_THRESHOLD']}")
    print("=" * 60)
    print("Onyo: Weka LIVE_MODE=True TU baada ya majaribio ya DEMO!")
    print("=" * 60)
