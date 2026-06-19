#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
================================================================================
CONFIG.PY — MIPANGILIO YA MFUMO WA TJR SMART MONEY ENGINE
================================================================================
Toleo    : 3.0 (Ultimate)
Mwandishi: TJR Team
Tarehe   : 2025-03-02

MAELEZO:
    Faili hili lina mipangilio yote ya msingi inayotumika na LIQUIDITY.py,
    SIGNALS.py, na TRADE_EXECUTOR.py. Badilisha hapa pekee — files nyingine
    zinaagiza moja kwa moja kutoka hapa.

    MUHIMU: Usibadilishe LIVE_MODE = True mpaka umejaribu vizuri kwenye DEMO.
================================================================================
"""

from __future__ import annotations
from typing import Dict, Any, List, Optional, Tuple
import os

# ============================================================
# SEHEMU YA 1: HALI YA UENDESHAJI (RUNTIME MODE)
# ============================================================

LIVE_MODE: bool = False          # True = biashara za kweli | False = simulation/demo
DEBUG_MODE: bool = True          # True = logi za kina zaidi
BACKTEST_MODE: bool = False      # True = jaribu historia (backtest)

# ============================================================
# SEHEMU YA 2: SYMBOLS NA TIMEFRAMES
# ============================================================

# Symbol kuu ya kufanyia biashara (kwa default)
DEFAULT_SYMBOL: str = "EURUSD"

# Orodha ya symbols zote zinazoweza kutumika
ALLOWED_SYMBOLS: List[str] = [
    # Forex Majors
    "EURUSD", "GBPUSD", "USDJPY", "USDCHF",
    "AUDUSD", "NZDUSD", "USDCAD",
    # Forex Minors
    "EURGBP", "EURJPY", "GBPJPY", "AUDJPY",
    "EURAUD", "GBPAUD", "EURCAD",
    # Metals
    "XAUUSD", "XAGUSD",
    # Indices
    "US30", "SPX500", "NAS100", "GER40",
    # Crypto (ikiwa broker anaunga mkono)
    "BTCUSD", "ETHUSD",
    # Oil
    "USOIL", "UKOIL",
]

# Timeframe ya kuingia (LTF = Lower Timeframe)
ENTRY_TIMEFRAME: str = "M5"

# Timeframe ya mwelekeo (HTF = Higher Timeframe)
HTF_TIMEFRAME: str = "H1"

# Timeframe ya ziada (kwa kina zaidi)
EXTRA_HTF_TIMEFRAME: str = "H4"

# Orodha ya timeframes zinazotambuliwa (kwa MT5)
VALID_TIMEFRAMES: List[str] = [
    "M1", "M5", "M15", "M30",
    "H1", "H4", "H12",
    "D1", "W1", "MN1"
]

# Idadi ya mishumaa ya kuleta kwa kila timeframe
BARS_CONFIG: Dict[str, int] = {
    "M1":  1000,
    "M5":  800,
    "M15": 600,
    "M30": 500,
    "H1":  400,
    "H4":  300,
    "H12": 200,
    "D1":  150,
    "W1":  100,
    "MN1": 60,
}

# Idadi ya mishumaa ya default kwa LTF
FETCH_BARS: int = BARS_CONFIG.get(ENTRY_TIMEFRAME, 800)

# Idadi ya mishumaa ya default kwa HTF
HTF_FETCH_BARS: int = BARS_CONFIG.get(HTF_TIMEFRAME, 400)

# ============================================================
# SEHEMU YA 3: USIMAMIZI WA HATARI (RISK MANAGEMENT)
# ============================================================

# Asilimia ya hatari kwa kila biashara (2% ya akaunti)
RISK_PCT: float = 0.02

# Ukubwa wa fixed lot (tumia None ili kutumia RISK_PCT)
LOT_SIZE: Optional[float] = 0.10

# Lots ndogo ndogo (kwa layered entries)
LAYER_LOTS: List[float] = [0.01, 0.01, 0.02]

# Kizidishi cha SL kulingana na ATR
SL_ATR_MULT: float = 1.0

# Uwiano wa chini wa reward/risk
MIN_REWARD_RATIO: float = 1.5

# Uwiano wa juu wa reward/risk
MAX_REWARD_RATIO: float = 4.0

# Upeo wa juu wa lots kwa amri moja
ABSOLUTE_MAX_LOT_PER_ORDER: float = 5.0

# Upeo wa juu wa lots zote wazi kwa wakati mmoja
ABSOLUTE_MAX_OPEN_LOTS: float = 10.0

# Idadi ya juu ya positions kwa setup moja
MAX_OPEN_PER_SETUP: int = 1

# ============================================================
# SEHEMU YA 4: VICHOCHEO VYA ISHARA (SIGNAL THRESHOLDS)
# ============================================================

# Kiwango cha chini cha confidence ya ishara kufanya biashara
CONFIDENCE_THRESHOLD: float = 0.55

# Kiwango cha chini cha alignment ya HTF na LTF
HTF_ALIGNMENT_MIN: float = 0.45

# Kiwango cha juu cha confidence (strong signal)
STRONG_CONFIDENCE: float = 0.62

# Kiwango cha chini cha confidence (weak signal)
WEAK_CONFIDENCE: float = 0.50

# Kizingiti cha RCM (Reversal Confluence Matrix)
REVERSAL_RCM_THRESHOLD: float = 65.0

# ============================================================
# SEHEMU YA 5: VIASHIRIA VYA MSINGI (INDICATOR PARAMS)
# ============================================================

# Kipindi cha ATR
ATR_PERIOD: int = 14

# Kipindi cha RSI
RSI_PERIOD: int = 14

# Kiwango cha overbought cha RSI
RSI_OVERBOUGHT: float = 70.0

# Kiwango cha oversold cha RSI
RSI_OVERSOLD: float = 30.0

# Kipindi cha EMA kwa HTF
EMA_HTF_PERIOD: int = 50

# Kipindi cha SMA kwa HTF
SMA_HTF_PERIOD: int = 100

# Kipindi cha default cha lookback
DEFAULT_LOOKBACK: int = 80

# Mishumaa ya chini inayohitajika kwa uchambuzi
MIN_BARS_REQUIRED: int = 80

# ============================================================
# SEHEMU YA 6: MIPANGILIO YA LIQUIDITY ENGINE
# ============================================================

# Idadi ya bins kwa volume profile
VOLUME_PROFILE_BINS: int = 80

# Idadi ya bins kwa imbalance detection
IMBALANCE_GRID_BINS: int = 50

# Kizidishi cha wick kwa sweep detection
SWEEP_WICK_THRESHOLD: float = 0.5

# Kizidishi cha volume kwa stop runs
STOP_RUN_VOLUME_MULT: float = 1.5

# Kizidishi cha volume kwa iceberg detection
ICEBERG_VOLUME_SPIKE: float = 2.0

# Kizidishi cha mwili kwa order block detection
OB_BODY_MULTIPLIER: float = 1.6

# Kizidishi cha chini cha FVG (kama sehemu ya ATR)
FVG_MIN_GAP_ATR_MULT: float = 0.1

# Idadi ya juu ya visits kwa FVG kuendelea kuwa valid
FVG_VISIT_LIMIT: int = 3

# ============================================================
# SEHEMU YA 7: MIPANGILIO YA EXECUTOR
# ============================================================

# Nambari ya uchawi (magic number) kwa MT5
MAGIC: int = 987654

# Maoni ya biashara
TRADE_COMMENT: str = "AI_SMART_TJR_v3"

# Muda wa kusubiri kati ya mzunguko mmoja na mwingine (sekunde)
CHECK_INTERVAL_SEC: int = 10

# Kizidishi cha trailing stop kulingana na ATR
TRAILING_ATR_MULT: float = 0.5

# Vikao vya biashara (kill zones) - masaa ya server
KILL_ZONE_SESSIONS: List[Tuple[int, int]] = [
    (7, 10),   # London Open
    (13, 16),  # New York Open
    (8, 17),   # Default active hours
]

# Sarafa ya akaunti
ACCOUNT_CURRENCY: str = "USD"

# ============================================================
# SEHEMU YA 8: MIPANGILIO YA FAILI NA LOGI
# ============================================================

# Saraka ya logi
LOG_DIR: str = "executor_logs"

# Saraka ya matokeo ya backtest
BACKTEST_DIR: str = "backtest_results"

# Muundo wa faili ya logi
LOG_FORMAT: str = "%(asctime)s [%(levelname)s] %(name)s: %(message)s"

# Kiwango cha logi (DEBUG, INFO, WARNING, ERROR)
LOG_LEVEL: str = "DEBUG" if DEBUG_MODE else "INFO"

# Hifadhi logi kwenye faili?
LOG_TO_FILE: bool = True

# Jina la faili ya logi
LOG_FILENAME: str = "tjr_engine.log"

# ============================================================
# SEHEMU YA 9: VIGEZO VYA HALI YA JUU (ADVANCED PARAMS)
# ============================================================

# Joto la sigmoid kwa fusion ya confidence
CONFIDENCE_TEMP: float = 6.0

# Kizidishi cha SL kwa reversal trades
REVERSAL_SL_MULT: float = 1.2

# Kizidishi cha volume kwa absorption detection
ABSORPTION_VOLUME_MULT: float = 1.5

# Kizidishi cha safu kwa displacement detection
DISPLACEMENT_PRICE_MULT: float = 0.8

# Ukanda wa tete wa chini (kama sehemu ya ATR ya muda mrefu)
VOLATILITY_LOW_RATIO: float = 0.7

# Ukanda wa tete wa juu (kama sehemu ya ATR ya muda mrefu)
VOLATILITY_HIGH_RATIO: float = 1.3

# Kiwango cha chini cha cluster volume (kama sehemu ya jumla)
MIN_CLUSTER_VOLUME_PCT: float = 0.1

# ============================================================
# SEHEMU YA 10: DICTIONARY KAMILI YA EXECUTOR (kwa urahisi)
# ============================================================

EXECUTOR_CONFIG: Dict[str, Any] = {
    # Hali ya uendeshaji
    "LIVE_MODE": LIVE_MODE,
    "DEBUG_MODE": DEBUG_MODE,
    "BACKTEST_MODE": BACKTEST_MODE,

    # Symbols na timeframes
    "SYMBOL": DEFAULT_SYMBOL,
    "ENTRY_TIMEFRAME": ENTRY_TIMEFRAME,
    "HTF_TIMEFRAME": HTF_TIMEFRAME,
    "EXTRA_HTF_TIMEFRAME": EXTRA_HTF_TIMEFRAME,
    "FETCH_BARS": FETCH_BARS,
    "HTF_FETCH_BARS": HTF_FETCH_BARS,

    # Hatari
    "RISK_PCT": RISK_PCT,
    "LOT_SIZE": LOT_SIZE,
    "LAYER_LOTS": LAYER_LOTS,
    "SL_ATR_MULT": SL_ATR_MULT,
    "MIN_REWARD_RATIO": MIN_REWARD_RATIO,
    "MAX_REWARD_RATIO": MAX_REWARD_RATIO,
    "ABSOLUTE_MAX_LOT_PER_ORDER": ABSOLUTE_MAX_LOT_PER_ORDER,
    "ABSOLUTE_MAX_OPEN_LOTS": ABSOLUTE_MAX_OPEN_LOTS,
    "MAX_OPEN_PER_SETUP": MAX_OPEN_PER_SETUP,

    # Vichocheo
    "CONFIDENCE_THRESHOLD": CONFIDENCE_THRESHOLD,
    "HTF_ALIGNMENT_MIN": HTF_ALIGNMENT_MIN,
    "STRONG_CONFIDENCE": STRONG_CONFIDENCE,
    "WEAK_CONFIDENCE": WEAK_CONFIDENCE,
    "REVERSAL_RCM_THRESHOLD": REVERSAL_RCM_THRESHOLD,

    # Viashiria
    "ATR_PERIOD": ATR_PERIOD,
    "RSI_PERIOD": RSI_PERIOD,
    "RSI_OVERBOUGHT": RSI_OVERBOUGHT,
    "RSI_OVERSOLD": RSI_OVERSOLD,
    "DEFAULT_LOOKBACK": DEFAULT_LOOKBACK,
    "MIN_BARS_REQUIRED": MIN_BARS_REQUIRED,

    # Liquidity
    "VOLUME_PROFILE_BINS": VOLUME_PROFILE_BINS,
    "IMBALANCE_GRID_BINS": IMBALANCE_GRID_BINS,
    "SWEEP_WICK_THRESHOLD": SWEEP_WICK_THRESHOLD,
    "OB_BODY_MULTIPLIER": OB_BODY_MULTIPLIER,
    "FVG_MIN_GAP_ATR_MULT": FVG_MIN_GAP_ATR_MULT,
    "FVG_VISIT_LIMIT": FVG_VISIT_LIMIT,

    # Executor
    "MAGIC": MAGIC,
    "TRADE_COMMENT": TRADE_COMMENT,
    "CHECK_INTERVAL_SEC": CHECK_INTERVAL_SEC,
    "TRAILING_ATR_MULT": TRAILING_ATR_MULT,
    "KILL_ZONE_SESSIONS": KILL_ZONE_SESSIONS,

    # Logi
    "LOG_DIR": LOG_DIR,
    "LOG_LEVEL": LOG_LEVEL,
    "LOG_TO_FILE": LOG_TO_FILE,
    "LOG_FILENAME": LOG_FILENAME,
}

# ============================================================
# SEHEMU YA 11: UTHIBITISHAJI WA MIPANGILIO (VALIDATION)
# ============================================================

def validate_config(cfg: Dict[str, Any] = None) -> List[str]:
    """
    Thibitisha mipangilio na urudishe orodha ya makosa (ikiwa ipo).

    Args:
        cfg: Kamusi ya mipangilio (default EXECUTOR_CONFIG)

    Returns:
        List ya ujumbe wa makosa. Tupu ikiwa hakuna makosa.
    """
    if cfg is None:
        cfg = EXECUTOR_CONFIG
    errors = []

    # Thibitisha RISK_PCT
    if not (0 < cfg.get("RISK_PCT", 0.02) <= 0.1):
        errors.append(f"RISK_PCT lazima iwe kati ya 0 na 0.1 (sasa: {cfg.get('RISK_PCT')})")

    # Thibitisha LOT_SIZE ikiwa imewekwa
    if cfg.get("LOT_SIZE") is not None:
        if cfg["LOT_SIZE"] <= 0 or cfg["LOT_SIZE"] > cfg.get("ABSOLUTE_MAX_LOT_PER_ORDER", 5.0):
            errors.append(f"LOT_SIZE lazima iwe kati ya 0 na {cfg.get('ABSOLUTE_MAX_LOT_PER_ORDER')} (sasa: {cfg.get('LOT_SIZE')})")

    # Thibitisha CONFIDENCE_THRESHOLD
    if not (0 < cfg.get("CONFIDENCE_THRESHOLD", 0.55) < 1):
        errors.append(f"CONFIDENCE_THRESHOLD lazima iwe kati ya 0 na 1 (sasa: {cfg.get('CONFIDENCE_THRESHOLD')})")

    # Thibitisha SYMBOL
    if cfg.get("SYMBOL") not in ALLOWED_SYMBOLS:
        errors.append(f"SYMBOL '{cfg.get('SYMBOL')}' haipo kwenye ALLOWED_SYMBOLS")

    # Thibitisha ENTRY_TIMEFRAME
    if cfg.get("ENTRY_TIMEFRAME") not in VALID_TIMEFRAMES:
        errors.append(f"ENTRY_TIMEFRAME '{cfg.get('ENTRY_TIMEFRAME')}' haipo kwenye VALID_TIMEFRAMES")

    # Thibitisha MIN_REWARD_RATIO
    if cfg.get("MIN_REWARD_RATIO", 1.5) < 1.0:
        errors.append(f"MIN_REWARD_RATIO lazima iwe >= 1.0 (sasa: {cfg.get('MIN_REWARD_RATIO')})")

    # Thibitisha ABSOLUTE_MAX_OPEN_LOTS
    if cfg.get("ABSOLUTE_MAX_OPEN_LOTS", 10.0) <= 0:
        errors.append(f"ABSOLUTE_MAX_OPEN_LOTS lazima iwe > 0 (sasa: {cfg.get('ABSOLUTE_MAX_OPEN_LOTS')})")

    # Thibitisha LAYER_LOTS
    if not isinstance(cfg.get("LAYER_LOTS"), list) or len(cfg.get("LAYER_LOTS", [])) == 0:
        errors.append("LAYER_LOTS lazima iwe orodha isiyo tupu")

    return errors


def get_config(symbol: str = None, entry_tf: str = None, htf_tf: str = None) -> Dict[str, Any]:
    """
    Pata mipangilio iliyobinafsishwa kwa symbol na timeframe maalum.

    Args:
        symbol: Symbol ya biashara (default DEFAULT_SYMBOL)
        entry_tf: Timeframe ya kuingia (default ENTRY_TIMEFRAME)
        htf_tf: Timeframe ya mwelekeo (default HTF_TIMEFRAME)

    Returns:
        Kamusi ya mipangilio iliyobinafsishwa
    """
    cfg = EXECUTOR_CONFIG.copy()
    if symbol is not None:
        if symbol not in ALLOWED_SYMBOLS:
            raise ValueError(f"Symbol '{symbol}' haitambuliwi. Tumia moja ya: {ALLOWED_SYMBOLS}")
        cfg["SYMBOL"] = symbol
        # Rekebisha fetch bars kulingana na symbol
        if "XAU" in symbol or "XAG" in symbol:
            cfg["FETCH_BARS"] = max(600, cfg["FETCH_BARS"])
        elif "BTC" in symbol or "ETH" in symbol:
            cfg["FETCH_BARS"] = max(1000, cfg["FETCH_BARS"])
    if entry_tf is not None:
        if entry_tf not in VALID_TIMEFRAMES:
            raise ValueError(f"Timeframe '{entry_tf}' haitambuliwi. Tumia moja ya: {VALID_TIMEFRAMES}")
        cfg["ENTRY_TIMEFRAME"] = entry_tf
        cfg["FETCH_BARS"] = BARS_CONFIG.get(entry_tf, 800)
    if htf_tf is not None:
        if htf_tf not in VALID_TIMEFRAMES:
            raise ValueError(f"HTF timeframe '{htf_tf}' haitambuliwi.")
        cfg["HTF_TIMEFRAME"] = htf_tf
        cfg["HTF_FETCH_BARS"] = BARS_CONFIG.get(htf_tf, 400)
    return cfg


# ============================================================
# SELF-TEST
# ============================================================
if __name__ == "__main__":
    print("=" * 60)
    print("CONFIG.PY - Thibitisha mipangilio")
    print("=" * 60)

    errors = validate_config()
    if errors:
        print("\n❌ Makosa yaliyopatikana:")
        for e in errors:
            print(f"   - {e}")
    else:
        print("\n✅ Mipangilio yote ni sahihi!")

    print(f"\nSymbol ya default: {DEFAULT_SYMBOL}")
    print(f"Timeframe ya kuingia: {ENTRY_TIMEFRAME}")
    print(f"Timeframe ya mwelekeo: {HTF_TIMEFRAME}")
    print(f"LOT_SIZE: {LOT_SIZE}")
    print(f"RISK_PCT: {RISK_PCT * 100:.1f}%")
    print(f"LIVE_MODE: {LIVE_MODE}")
    print(f"\nSymbols zinazotumika: {len(ALLOWED_SYMBOLS)}")
    print("=" * 60)
