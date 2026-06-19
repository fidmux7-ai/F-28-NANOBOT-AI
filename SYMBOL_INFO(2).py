#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
╔══════════════════════════════════════════════════════════════════════════════╗
║                                                                              ║
║   📊 NANOBOT AI — SYMBOL_INFO.PY v13.0.0                                    ║
║   Real-Time Symbol Intelligence Engine                                       ║
║   MT5 Bridge → Technical Analysis → ICT/SMC → Signal Context                ║
║                                                                              ║
╠══════════════════════════════════════════════════════════════════════════════╣
║                                                                              ║
║  KAZI YA FAILI HII:                                                          ║
║  ─────────────────                                                           ║
║  Faili hii ni "macho ya AI" — inachukua data ya wakati halisi                ║
║  kutoka MT5 Bridge na kuibadilisha kuwa taarifa kamili za uchambuzi.         ║
║                                                                              ║
║  CHANZO CHA DATA:                                                            ║
║  ─────────────────                                                           ║
║  1. MT5 Bridge (EA_CONNECTOR/BRIDGE_SERVER) — CHANZO KIKUU                  ║
║     ✓ OHLCV bars za wakati halisi (kila timeframe)                           ║
║     ✓ Tick data (bid/ask/last kila tick)                                     ║
║     ✓ Account info (balance, equity, margin)                                 ║
║     ✓ Symbol info (digits, pip, contract size)                               ║
║  2. yfinance — BACKUP TU (kama bridge haipo)                                 ║
║                                                                              ║
║  TECHNICAL INDICATORS (coded manually — transparency 100%):                 ║
║  ──────────────────────────────────────────────────────────                 ║
║  ✓ ATR (Wilder's RMA — sahihi 100%)                                         ║
║  ✓ RSI (14/21) — overbought/oversold                                        ║
║  ✓ MACD (12/26/9) — momentum na cross detection                             ║
║  ✓ EMA 20/50/100/200 — trend layers                                         ║
║  ✓ Bollinger Bands — squeeze na breakout                                    ║
║  ✓ ADX + DI+/DI- — trend strength                                           ║
║  ✓ Stochastic %K/%D — overbought/oversold                                   ║
║  ✓ VWAP (session-anchored) + ±1σ/±2σ/±3σ bands                            ║
║  ✓ CCI — commodity channel index                                             ║
║  ✓ Williams %R — momentum                                                   ║
║  ✓ Volume Delta + CVD — buying vs selling pressure                          ║
║                                                                              ║
║  ICT / SMC STRUCTURES:                                                       ║
║  ─────────────────────                                                       ║
║  ✓ Swing Highs/Lows (zigzag)                                                ║
║  ✓ BOS (Break of Structure) — up/down                                       ║
║  ✓ MSS/CHoCH (Market Structure Shift)                                       ║
║  ✓ Order Blocks (Bullish/Bearish)                                           ║
║  ✓ Fair Value Gaps (FVG/iFVG)                                               ║
║  ✓ Balanced Price Range (BPR = FVG + OB overlap)                           ║
║  ✓ Liquidity Pools (BSL/SSL/EQH/EQL)                                        ║
║  ✓ Premium/Discount zones                                                   ║
║  ✓ OTE zones (61.8%–78.6% Fibonacci)                                       ║
║  ✓ VWAP bounce/rejection                                                    ║
║  ✓ DMR (Displacement Momentum Ratio)                                        ║
║  ✓ RVI (Reaction Velocity Index)                                            ║
║                                                                              ║
║  SESSION INTELLIGENCE:                                                       ║
║  ─────────────────────                                                       ║
║  ✓ Current session (Tokyo/London/NY/Overlap)                                ║
║  ✓ Kill Zone detection (London Open, NY Open, Silver Bullet)                ║
║  ✓ Session multipliers kwa lot sizing                                        ║
║                                                                              ║
╚══════════════════════════════════════════════════════════════════════════════╝
"""
from __future__ import annotations

import logging
import math
import os
import threading
import time
import warnings
from collections import defaultdict, deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple, Union

import numpy as np
import pandas as pd

# ── Optional imports ───────────────────────────────────────────────────────────
try:
    import yfinance as yf
    _YF = True
except ImportError:
    _YF = False

try:
    from scipy.signal import argrelextrema
    _SCI = True
except ImportError:
    _SCI = False

# ── Bridge import ──────────────────────────────────────────────────────────────
try:
    from BRIDGE_SERVER import TickData, OHLCVBar, AccountID
    from EA_CONNECTOR  import EAConnector, get_connector
    _BRIDGE = True
except ImportError:
    _BRIDGE = False

# ── CONFIG import ──────────────────────────────────────────────────────────────
try:
    import CONFIG as cfg
    _CFG = True
except ImportError:
    _CFG = False

# =============================================================================
# LOGGER
# =============================================================================

logger = logging.getLogger("NanoBot_SymbolInfo")
if not logger.handlers:
    _h = logging.StreamHandler()
    _h.setFormatter(logging.Formatter(
        "[%(asctime)s] %(levelname)-8s %(name)s: %(message)s",
        "%Y-%m-%d %H:%M:%S"
    ))
    logger.addHandler(_h)
logger.setLevel(logging.DEBUG if os.getenv("NANOBOT_DEBUG") else logging.INFO)

# =============================================================================
# SEHEMU 1 ║ CONSTANTS
# =============================================================================

EPS             : float = 1e-10
MIN_BARS        : int   = 50

# Indicator periods
ATR_PERIOD      : int   = 14
RSI_PERIOD      : int   = 14
RSI_PERIOD_2    : int   = 21
MACD_FAST       : int   = 12
MACD_SLOW       : int   = 26
MACD_SIGNAL     : int   = 9
EMA_20          : int   = 20
EMA_50          : int   = 50
EMA_100         : int   = 100
EMA_200         : int   = 200
ADX_PERIOD      : int   = 14
BB_PERIOD       : int   = 20
BB_STD          : float = 2.0
STOCH_K         : int   = 14
STOCH_D         : int   = 3
STOCH_SLOW      : int   = 3
CCI_PERIOD      : int   = 20
WILLR_PERIOD    : int   = 14
VWAP_SESSION_H  : int   = 7     # London open = VWAP session start (UTC)

# Swing detection
SWING_LEFT      : int   = 5
SWING_RIGHT     : int   = 5

# OTE Fibonacci zone
OTE_START       : float = 0.618
OTE_END         : float = 0.786

# =============================================================================
# SEHEMU 2 ║ ENUMS
# =============================================================================

class MarketRegime(Enum):
    STRONG_TREND_UP   = "strong_trend_up"
    TREND_UP          = "trend_up"
    WEAK_TREND_UP     = "weak_trend_up"
    RANGING           = "ranging"
    WEAK_TREND_DOWN   = "weak_trend_down"
    TREND_DOWN        = "trend_down"
    STRONG_TREND_DOWN = "strong_trend_down"
    CHOPPY            = "choppy"
    UNKNOWN           = "unknown"

class VolatilityRegime(Enum):
    NONE      = "none"
    VERY_LOW  = "very_low"
    LOW       = "low"
    NORMAL    = "normal"
    ELEVATED  = "elevated"
    HIGH      = "high"
    VERY_HIGH = "very_high"
    EXTREME   = "extreme"

class TradingSession(Enum):
    TOKYO        = "TOKYO"
    LONDON       = "LONDON"
    NY_LONDON_OVL= "NY_LONDON_OVL"
    NEW_YORK     = "NEW_YORK"
    ASIA         = "ASIA"
    OFF_PEAK     = "OFF_PEAK"
    WEEKEND      = "WEEKEND"

class SignalBias(Enum):
    STRONG_BUY  = "STRONG_BUY"
    BUY         = "BUY"
    NEUTRAL     = "NEUTRAL"
    SELL        = "SELL"
    STRONG_SELL = "STRONG_SELL"

# =============================================================================
# SEHEMU 3 ║ DATA STRUCTURES
# =============================================================================

@dataclass
class PipInfo:
    """Taarifa za pip kwa symbol."""
    symbol          : str
    pip_size        : float
    point_size      : float
    digits          : int
    contract_size   : float
    pip_value_lot1  : float
    lot_min         : float
    lot_max         : float
    lot_step        : float

    def price_to_pips(self, dist: float) -> float:
        return abs(dist) / self.pip_size if self.pip_size > EPS else 0.0

    def pips_to_price(self, pips: float) -> float:
        return abs(pips) * self.pip_size

    def pip_value(self, lot: float = 1.0) -> float:
        return self.pip_value_lot1 * lot

    def sl_price(self, entry: float, pips: float, direction: str) -> float:
        dist = self.pips_to_price(pips)
        return entry - dist if direction == "BUY" else entry + dist

    def tp_price(self, entry: float, pips: float, direction: str) -> float:
        dist = self.pips_to_price(pips)
        return entry + dist if direction == "BUY" else entry - dist

    def rr_ratio(self, entry: float, sl: float, tp: float) -> float:
        sl_p = self.price_to_pips(abs(entry - sl))
        tp_p = self.price_to_pips(abs(tp - entry))
        return round(tp_p / sl_p, 2) if sl_p > EPS else 0.0

    def lot_for_risk(self, balance: float, risk_pct: float,
                     sl_pips: float) -> float:
        if sl_pips <= EPS:
            return self.lot_min
        risk_usd = balance * risk_pct
        raw_lot  = risk_usd / (sl_pips * self.pip_value_lot1)
        raw_lot  = max(self.lot_min, min(self.lot_max, raw_lot))
        if self.lot_step > EPS:
            raw_lot = math.floor(raw_lot / self.lot_step) * self.lot_step
        return round(raw_lot, 3)


@dataclass
class LivePrice:
    """Bei ya wakati halisi."""
    symbol          : str
    bid             : float
    ask             : float
    mid             : float
    spread_pips     : float
    volume          : int
    timestamp       : float
    account_id      : str   = ""
    latency_ms      : float = 0.0
    source          : str   = "MT5_BRIDGE"

    @property
    def is_fresh(self) -> bool:
        return (time.time() - self.timestamp) < 10.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "symbol"      : self.symbol,
            "bid"         : self.bid,
            "ask"         : self.ask,
            "mid"         : self.mid,
            "spread_pips" : self.spread_pips,
            "timestamp"   : self.timestamp,
            "source"      : self.source,
        }


@dataclass
class IndicatorSnapshot:
    """Snapshot kamili ya indicators kwa candle moja ya mwisho."""
    symbol          : str
    timeframe       : str
    timestamp       : float

    # Price
    open            : float = 0.0
    high            : float = 0.0
    low             : float = 0.0
    close           : float = 0.0
    volume          : int   = 0

    # ATR
    atr             : float = 0.0
    atr_pips        : float = 0.0
    atr_pct         : float = 0.0   # ATR / close

    # RSI
    rsi_14          : float = 50.0
    rsi_21          : float = 50.0
    rsi_signal      : str   = "NEUTRAL"   # OVERBOUGHT | OVERSOLD | NEUTRAL

    # MACD
    macd_line       : float = 0.0
    macd_signal_line: float = 0.0
    macd_histogram  : float = 0.0
    macd_cross      : str   = "NONE"   # BULL_CROSS | BEAR_CROSS | NONE

    # EMA
    ema_20          : float = 0.0
    ema_50          : float = 0.0
    ema_100         : float = 0.0
    ema_200         : float = 0.0
    ema_trend       : str   = "NEUTRAL"   # BULLISH | BEARISH | NEUTRAL

    # Price vs EMA
    above_ema20     : bool  = False
    above_ema50     : bool  = False
    above_ema200    : bool  = False

    # Bollinger Bands
    bb_upper        : float = 0.0
    bb_middle       : float = 0.0
    bb_lower        : float = 0.0
    bb_width        : float = 0.0
    bb_pct          : float = 0.5    # 0 = lower, 1 = upper
    bb_squeeze      : bool  = False

    # ADX
    adx             : float = 0.0
    plus_di         : float = 0.0
    minus_di        : float = 0.0
    adx_trend       : str   = "RANGING"   # STRONG_TREND | TRENDING | RANGING

    # Stochastic
    stoch_k         : float = 50.0
    stoch_d         : float = 50.0
    stoch_signal    : str   = "NEUTRAL"

    # VWAP
    vwap            : float = 0.0
    vwap_upper_1sd  : float = 0.0
    vwap_lower_1sd  : float = 0.0
    vwap_upper_2sd  : float = 0.0
    vwap_lower_2sd  : float = 0.0
    vwap_position   : str   = "NEUTRAL"   # ABOVE | BELOW | AT

    # CCI & Williams %R
    cci             : float = 0.0
    williams_r      : float = -50.0

    # Volume Delta
    delta           : float = 0.0
    cvd             : float = 0.0
    buy_vol_pct     : float = 0.50

    # Regime
    market_regime   : MarketRegime     = MarketRegime.UNKNOWN
    volatility      : VolatilityRegime = VolatilityRegime.NORMAL
    vol_percentile  : float = 0.50

    # Overall bias (composite)
    bias            : SignalBias = SignalBias.NEUTRAL
    bias_score      : float = 0.0    # -100 (strong sell) → +100 (strong buy)
    bias_confidence : float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        d = self.__dict__.copy()
        d["market_regime"] = self.market_regime.value
        d["volatility"]    = self.volatility.value
        d["bias"]          = self.bias.value
        return d


@dataclass
class StructureSnapshot:
    """ICT/SMC market structure snapshot."""
    symbol          : str
    timeframe       : str
    timestamp       : float

    # BOS / MSS
    last_bos        : Optional[str] = None   # "UP" | "DOWN"
    last_mss        : Optional[str] = None   # "BULL" | "BEAR"
    bos_price       : float = 0.0
    mss_price       : float = 0.0

    # Swing points (mwisho 3)
    last_swing_high : float = 0.0
    last_swing_low  : float = 0.0
    prev_swing_high : float = 0.0
    prev_swing_low  : float = 0.0

    # Order Blocks
    bull_ob_high    : float = 0.0
    bull_ob_low     : float = 0.0
    bear_ob_high    : float = 0.0
    bear_ob_low     : float = 0.0
    ob_strength     : float = 0.0

    # FVG
    bull_fvg_high   : float = 0.0
    bull_fvg_low    : float = 0.0
    bear_fvg_high   : float = 0.0
    bear_fvg_low    : float = 0.0
    fvg_active      : bool  = False

    # BPR (OB + FVG overlap)
    bpr_high        : float = 0.0
    bpr_low         : float = 0.0
    bpr_active      : bool  = False

    # Liquidity
    nearest_bsl     : float = 0.0   # Buy-side liquidity (above)
    nearest_ssl     : float = 0.0   # Sell-side liquidity (below)
    equal_highs     : float = 0.0
    equal_lows      : float = 0.0

    # Premium / Discount
    premium_level   : float = 0.0
    discount_level  : float = 0.0
    equilibrium     : float = 0.0
    price_zone      : str   = "NEUTRAL"   # PREMIUM | DISCOUNT | EQUILIBRIUM

    # OTE zone
    ote_high        : float = 0.0
    ote_low         : float = 0.0
    in_ote          : bool  = False

    # DMR na RVI
    dmr             : float = 0.0   # Displacement Momentum Ratio
    rvi             : float = 0.0   # Reaction Velocity Index

    # Overall structure bias
    structure_bias  : str   = "NEUTRAL"   # BULLISH | BEARISH | NEUTRAL
    structure_score : float = 0.0         # 0-100

    def to_dict(self) -> Dict[str, Any]:
        return self.__dict__.copy()


@dataclass
class SessionInfo:
    """Taarifa za session ya biashara."""
    session         : TradingSession
    name            : str
    is_kill_zone    : bool
    kill_zone_name  : str
    lot_multiplier  : float
    priority        : int     # 1-5
    hours_utc       : Tuple[int, int]
    is_weekend      : bool = False

    @property
    def is_tradeable(self) -> bool:
        return (not self.is_weekend and
                self.session not in (TradingSession.OFF_PEAK,))


@dataclass
class FullSymbolSnapshot:
    """Snapshot kamili ya symbol — kila kitu pamoja."""
    symbol          : str
    timestamp       : float
    live_price      : Optional[LivePrice]
    indicators      : Optional[IndicatorSnapshot]
    structure       : Optional[StructureSnapshot]
    session         : Optional[SessionInfo]
    data_quality    : float = 1.0   # 0-1
    source          : str   = "MT5_BRIDGE"

    @property
    def current_price(self) -> float:
        if self.live_price:
            return self.live_price.mid
        if self.indicators:
            return self.indicators.close
        return 0.0

    @property
    def overall_bias(self) -> str:
        """Pata bias ya jumla kwa kutumia indicators na structure."""
        ind_score  = self.indicators.bias_score if self.indicators else 0.0
        struct_score = self.structure.structure_score if self.structure else 0.0

        # Weight: 60% indicators, 40% structure
        combined = ind_score * 0.60 + struct_score * 0.40

        if combined >= 60:   return "STRONG_BUY"
        if combined >= 25:   return "BUY"
        if combined <= -60:  return "STRONG_SELL"
        if combined <= -25:  return "SELL"
        return "NEUTRAL"

    def summary(self) -> str:
        p = self.current_price
        b = self.overall_bias
        v = self.indicators.volatility.value if self.indicators else "?"
        s = self.session.name if self.session else "?"
        kz = f" [{self.session.kill_zone_name}]" \
             if (self.session and self.session.is_kill_zone) else ""
        return f"{self.symbol}: {p:.5f} | {b} | {v} | {s}{kz}"

# =============================================================================
# SEHEMU 4 ║ PIP ENGINE
# =============================================================================

class PipEngine:
    """Hesabu za pip, lot, na P&L kwa symbols zote."""

    # Fallback values kama CONFIG haipo
    _FALLBACK: Dict[str, Dict[str, float]] = {
        "XAUUSDm" : {"pip":0.1,  "pv":1.0,  "cs":100.0,   "min":0.01,  "max":50.0,  "step":0.01},
        "XAUUSD"  : {"pip":0.1,  "pv":1.0,  "cs":100.0,   "min":0.01,  "max":50.0,  "step":0.01},
        "BTCUSDm" : {"pip":1.0,  "pv":1.0,  "cs":1.0,     "min":0.001, "max":2.0,   "step":0.001},
        "BTCUSD"  : {"pip":1.0,  "pv":1.0,  "cs":1.0,     "min":0.001, "max":2.0,   "step":0.001},
        "USTECHm" : {"pip":1.0,  "pv":1.0,  "cs":1.0,     "min":0.001, "max":5.0,   "step":0.001},
        "US30m"   : {"pip":1.0,  "pv":1.0,  "cs":1.0,     "min":0.001, "max":5.0,   "step":0.001},
        "EURUSDm" : {"pip":0.0001,"pv":10.0,"cs":100000.0, "min":0.001, "max":5.0,   "step":0.001},
        "EURUSD"  : {"pip":0.0001,"pv":10.0,"cs":100000.0, "min":0.001, "max":5.0,   "step":0.001},
        "GBPUSDm" : {"pip":0.0001,"pv":10.0,"cs":100000.0, "min":0.001, "max":5.0,   "step":0.001},
        "GBPUSD"  : {"pip":0.0001,"pv":10.0,"cs":100000.0, "min":0.001, "max":5.0,   "step":0.001},
        "USDJPYm" : {"pip":0.01, "pv":6.6,  "cs":100000.0, "min":0.001, "max":5.0,   "step":0.001},
        "USDJPY"  : {"pip":0.01, "pv":6.6,  "cs":100000.0, "min":0.001, "max":5.0,   "step":0.001},
        "Volatility 75 Index" : {"pip":0.01,"pv":0.1,"cs":1.0,"min":0.001,"max":50.0,"step":0.001},
        "Volatility 90 Index" : {"pip":0.01,"pv":0.1,"cs":1.0,"min":0.001,"max":50.0,"step":0.001},
        "Volatility 25 Index" : {"pip":0.001,"pv":0.01,"cs":1.0,"min":0.001,"max":50.0,"step":0.001},
        "Crash 500 Index"     : {"pip":1.0, "pv":0.1,"cs":1.0,"min":0.001,"max":20.0,"step":0.001},
        "Boom 500 Index"      : {"pip":1.0, "pv":0.1,"cs":1.0,"min":0.001,"max":20.0,"step":0.001},
        "Step Index"          : {"pip":0.1, "pv":0.1,"cs":1.0,"min":0.001,"max":200.0,"step":0.001},
        "USOil"   : {"pip":0.01,"pv":1.0,  "cs":100.0,    "min":0.001, "max":10.0,  "step":0.001},
        "USTECH"  : {"pip":1.0, "pv":1.0,  "cs":1.0,      "min":0.001, "max":5.0,   "step":0.001},
        "US30"    : {"pip":1.0, "pv":1.0,  "cs":1.0,      "min":0.001, "max":5.0,   "step":0.001},
    }

    def get_pip_info(self, symbol: str) -> PipInfo:
        """Pata PipInfo kamili ya symbol."""
        if _CFG:
            d = getattr(cfg, "ALL_SYMBOLS", {}).get(symbol, {})
            if d:
                return PipInfo(
                    symbol        = symbol,
                    pip_size      = float(d.get("pip_size",     0.0001)),
                    point_size    = float(d.get("point_size",   0.00001)),
                    digits        = int  (d.get("digits",       5)),
                    contract_size = float(d.get("contract_size",100000.0)),
                    pip_value_lot1= float(d.get("pip_value_lot1",10.0)),
                    lot_min       = float(d.get("lot_min",      0.001)),
                    lot_max       = float(d.get("lot_max",      5.0)),
                    lot_step      = float(d.get("lot_step",     0.001)),
                )
        fb = self._FALLBACK.get(symbol, {"pip":0.0001,"pv":10.0,"cs":100000.0,"min":0.001,"max":5.0,"step":0.001})
        return PipInfo(
            symbol        = symbol,
            pip_size      = fb["pip"],
            point_size    = fb["pip"] / 10,
            digits        = 5 if fb["pip"] == 0.0001 else 2,
            contract_size = fb["cs"],
            pip_value_lot1= fb["pv"],
            lot_min       = fb["min"],
            lot_max       = fb["max"],
            lot_step      = fb["step"],
        )

    def pip_size(self, symbol: str) -> float:
        return self.get_pip_info(symbol).pip_size

    def price_to_pips(self, symbol: str, dist: float) -> float:
        ps = self.pip_size(symbol)
        return abs(dist) / ps if ps > EPS else 0.0

    def pips_to_price(self, symbol: str, pips: float) -> float:
        return abs(pips) * self.pip_size(symbol)

    def pip_value(self, symbol: str, lot: float = 1.0) -> float:
        return self.get_pip_info(symbol).pip_value_lot1 * lot

    def pnl(self, symbol: str, lot: float, open_p: float,
             close_p: float, direction: str) -> float:
        pip_diff = (close_p - open_p if direction == "BUY"
                    else open_p - close_p)
        ps = self.pip_size(symbol)
        pips = pip_diff / ps if ps > EPS else 0
        return round(pips * self.pip_value(symbol, lot), 2)

    def lot_for_risk(self, symbol: str, balance: float,
                     risk_pct: float, sl_pips: float) -> float:
        return self.get_pip_info(symbol).lot_for_risk(balance, risk_pct, sl_pips)

    def is_synthetic(self, symbol: str) -> bool:
        synth = ["volatility","crash","boom","step","jump","range"]
        return any(k in symbol.lower() for k in synth)


# =============================================================================
# SEHEMU 5 ║ TECHNICAL CALCULATOR — All indicators coded manually
# =============================================================================

class TechCalc:
    """
    Hesabu za technical indicators zote coded manually.
    Hakuna TA-Lib wala libraries za nje — transparency kamili.
    Kila formula ni ya kibiashara halisi.
    """

    # ──────────────────────────────────────────────────────────────────────────
    # ATR — Wilder's Average True Range
    # ──────────────────────────────────────────────────────────────────────────

    @staticmethod
    def atr(df: pd.DataFrame, period: int = ATR_PERIOD) -> pd.Series:
        """
        ATR kwa Wilder's RMA (Recursive Moving Average).
        Hii ndiyo ATR halisi inayotumika na MetaTrader.

        True Range = max(H-L, |H-PC|, |L-PC|)
        ATR = RMA(TR, period)
        """
        if len(df) < period + 1:
            return pd.Series(dtype=float)

        h  = df["high"]
        l  = df["low"]
        pc = df["close"].shift(1)

        tr = pd.concat([
            h - l,
            (h - pc).abs(),
            (l - pc).abs(),
        ], axis=1).max(axis=1)

        # Wilder's RMA (alpha = 1/period)
        atr_s = pd.Series(index=df.index, dtype=float)
        # Tafuta index ya kwanza yenye data
        first_valid = tr.first_valid_index()
        if first_valid is None:
            return atr_s

        start = df.index.get_loc(first_valid) if first_valid in df.index else 0
        if start + period > len(df):
            return atr_s

        # Seed: SMA ya TR kwa period kwanza
        atr_s.iloc[start + period - 1] = tr.iloc[start:start + period].mean()

        alpha = 1.0 / period
        for i in range(start + period, len(df)):
            atr_s.iloc[i] = atr_s.iloc[i-1] * (1 - alpha) + tr.iloc[i] * alpha

        return atr_s

    @staticmethod
    def atr_value(df: pd.DataFrame, period: int = ATR_PERIOD) -> float:
        """Rudisha thamani moja ya ATR ya mwisho."""
        s = TechCalc.atr(df, period).dropna()
        return float(s.iloc[-1]) if len(s) > 0 else 0.0

    # ──────────────────────────────────────────────────────────────────────────
    # RSI — Wilder's RSI
    # ──────────────────────────────────────────────────────────────────────────

    @staticmethod
    def rsi(prices: pd.Series, period: int = RSI_PERIOD) -> pd.Series:
        """
        RSI kwa Wilder's RMA (sawa na MetaTrader).
        RSI = 100 - 100/(1 + RS)
        RS  = RMA(gains) / RMA(losses)
        """
        delta  = prices.diff()
        gains  = delta.clip(lower=0)
        losses = (-delta).clip(lower=0)

        # RMA (Wilder's)
        alpha  = 1.0 / period
        avg_g  = gains.ewm(alpha=alpha, min_periods=period, adjust=False).mean()
        avg_l  = losses.ewm(alpha=alpha, min_periods=period, adjust=False).mean()

        rs  = avg_g / (avg_l + EPS)
        return 100.0 - (100.0 / (1.0 + rs))

    @staticmethod
    def rsi_value(df: pd.DataFrame, period: int = RSI_PERIOD) -> float:
        s = TechCalc.rsi(df["close"], period).dropna()
        return float(s.iloc[-1]) if len(s) > 0 else 50.0

    @staticmethod
    def rsi_signal(rsi_val: float) -> str:
        if rsi_val >= 70:  return "OVERBOUGHT"
        if rsi_val <= 30:  return "OVERSOLD"
        if rsi_val >= 60:  return "BULLISH"
        if rsi_val <= 40:  return "BEARISH"
        return "NEUTRAL"

    # ──────────────────────────────────────────────────────────────────────────
    # EMA
    # ──────────────────────────────────────────────────────────────────────────

    @staticmethod
    def ema(prices: pd.Series, period: int) -> pd.Series:
        """EMA ya kawaida."""
        return prices.ewm(span=period, adjust=False, min_periods=period).mean()

    @staticmethod
    def sma(prices: pd.Series, period: int) -> pd.Series:
        return prices.rolling(period, min_periods=period).mean()

    # ──────────────────────────────────────────────────────────────────────────
    # MACD
    # ──────────────────────────────────────────────────────────────────────────

    @staticmethod
    def macd(prices: pd.Series,
             fast: int = MACD_FAST,
             slow: int = MACD_SLOW,
             signal: int = MACD_SIGNAL
             ) -> Tuple[pd.Series, pd.Series, pd.Series]:
        """
        MACD = EMA(fast) - EMA(slow)
        Signal = EMA(MACD, signal)
        Histogram = MACD - Signal
        """
        ema_f = TechCalc.ema(prices, fast)
        ema_s = TechCalc.ema(prices, slow)
        line  = ema_f - ema_s
        sig   = TechCalc.ema(line, signal)
        hist  = line - sig
        return line, sig, hist

    @staticmethod
    def macd_values(df: pd.DataFrame) -> Tuple[float, float, float]:
        ml, sl, ht = TechCalc.macd(df["close"])
        def _last(s): v = s.dropna(); return float(v.iloc[-1]) if len(v) else 0.0
        return _last(ml), _last(sl), _last(ht)

    @staticmethod
    def macd_cross(df: pd.DataFrame) -> str:
        """Gundua MACD cross ya hivi karibuni."""
        ml, sl, ht = TechCalc.macd(df["close"])
        ht = ht.dropna()
        if len(ht) < 2:
            return "NONE"
        # Bull cross: histogram ilibadilika toka negative → positive
        if ht.iloc[-2] < 0 and ht.iloc[-1] > 0:
            return "BULL_CROSS"
        if ht.iloc[-2] > 0 and ht.iloc[-1] < 0:
            return "BEAR_CROSS"
        return "NONE"

    # ──────────────────────────────────────────────────────────────────────────
    # Bollinger Bands
    # ──────────────────────────────────────────────────────────────────────────

    @staticmethod
    def bollinger(prices: pd.Series,
                  period: int   = BB_PERIOD,
                  n_std: float  = BB_STD
                  ) -> Tuple[pd.Series, pd.Series, pd.Series]:
        """BB: middle = SMA(period), upper/lower = ±n_std×std"""
        mid   = TechCalc.sma(prices, period)
        std   = prices.rolling(period, min_periods=period).std()
        upper = mid + n_std * std
        lower = mid - n_std * std
        return upper, mid, lower

    @staticmethod
    def bb_values(df: pd.DataFrame) -> Tuple[float, float, float, float, bool]:
        """Rudisha (upper, mid, lower, pct_b, is_squeeze)."""
        u, m, l = TechCalc.bollinger(df["close"])
        u_v = float(u.dropna().iloc[-1]) if len(u.dropna()) else 0.0
        m_v = float(m.dropna().iloc[-1]) if len(m.dropna()) else 0.0
        l_v = float(l.dropna().iloc[-1]) if len(l.dropna()) else 0.0
        close = float(df["close"].iloc[-1])
        rng   = u_v - l_v if u_v > l_v else EPS
        pct_b = (close - l_v) / rng
        # Squeeze: BB width ndogo sana dhidi ya historia
        widths = (u - l).dropna()
        squeeze = False
        if len(widths) >= 20:
            w_now = widths.iloc[-1]
            w_avg = widths.rolling(20).mean().iloc[-1]
            squeeze = (w_now < w_avg * 0.70) if w_avg > EPS else False
        return u_v, m_v, l_v, round(pct_b, 3), squeeze

    # ──────────────────────────────────────────────────────────────────────────
    # ADX — Average Directional Index
    # ──────────────────────────────────────────────────────────────────────────

    @staticmethod
    def adx(df: pd.DataFrame,
            period: int = ADX_PERIOD) -> Tuple[pd.Series, pd.Series, pd.Series]:
        """
        ADX + DI+ + DI-
        Tumia Wilder's RMA kwa smoothing.
        """
        if len(df) < period * 2:
            nan = pd.Series(dtype=float, index=df.index)
            return nan, nan, nan

        h  = df["high"]
        l  = df["low"]
        pc = df["close"].shift(1)

        # True Range
        tr = pd.concat([h - l, (h - pc).abs(), (l - pc).abs()], axis=1).max(axis=1)

        # Directional Movement
        up_m  = h - h.shift(1)
        dn_m  = l.shift(1) - l

        pdm = np.where((up_m > dn_m) & (up_m > 0), up_m, 0.0)
        ndm = np.where((dn_m > up_m) & (dn_m > 0), dn_m, 0.0)

        pdm_s = pd.Series(pdm, index=df.index, dtype=float)
        ndm_s = pd.Series(ndm, index=df.index, dtype=float)

        alpha = 1.0 / period

        # RMA smoothing
        tr_rma  = tr.ewm(alpha=alpha,  adjust=False, min_periods=period).mean()
        pdm_rma = pdm_s.ewm(alpha=alpha, adjust=False, min_periods=period).mean()
        ndm_rma = ndm_s.ewm(alpha=alpha, adjust=False, min_periods=period).mean()

        pdi = 100.0 * pdm_rma / (tr_rma + EPS)
        ndi = 100.0 * ndm_rma / (tr_rma + EPS)

        dx   = 100.0 * (pdi - ndi).abs() / (pdi + ndi + EPS)
        adx_s= dx.ewm(alpha=alpha, adjust=False, min_periods=period).mean()

        return adx_s, pdi, ndi

    @staticmethod
    def adx_values(df: pd.DataFrame) -> Tuple[float, float, float, str]:
        """Rudisha (adx, +DI, -DI, signal)."""
        adx_s, pdi, ndi = TechCalc.adx(df)
        def _l(s): v = s.dropna(); return float(v.iloc[-1]) if len(v) else 0.0
        av = _l(adx_s); pv = _l(pdi); nv = _l(ndi)
        if av >= 40:   signal = "STRONG_TREND"
        elif av >= 25: signal = "TRENDING"
        else:          signal = "RANGING"
        return av, pv, nv, signal

    # ──────────────────────────────────────────────────────────────────────────
    # Stochastic
    # ──────────────────────────────────────────────────────────────────────────

    @staticmethod
    def stochastic(df: pd.DataFrame,
                   k: int = STOCH_K,
                   d: int = STOCH_D,
                   slow: int = STOCH_SLOW
                   ) -> Tuple[pd.Series, pd.Series]:
        """Stochastic %K (slowed) na %D."""
        hh = df["high"].rolling(k).max()
        ll = df["low"].rolling(k).min()
        raw_k  = 100.0 * (df["close"] - ll) / (hh - ll + EPS)
        k_slow = raw_k.rolling(slow).mean()   # Slowed %K
        d_line = k_slow.rolling(d).mean()     # %D
        return k_slow, d_line

    @staticmethod
    def stoch_values(df: pd.DataFrame) -> Tuple[float, float, str]:
        k_s, d_s = TechCalc.stochastic(df)
        def _l(s): v = s.dropna(); return float(v.iloc[-1]) if len(v) else 50.0
        kv = _l(k_s); dv = _l(d_s)
        if kv >= 80 and dv >= 80: sig = "OVERBOUGHT"
        elif kv <= 20 and dv <= 20: sig = "OVERSOLD"
        elif kv > dv and kv < 80:   sig = "BULLISH"
        elif kv < dv and kv > 20:   sig = "BEARISH"
        else: sig = "NEUTRAL"
        return kv, dv, sig

    # ──────────────────────────────────────────────────────────────────────────
    # VWAP — Session-anchored
    # ──────────────────────────────────────────────────────────────────────────

    @staticmethod
    def vwap(df: pd.DataFrame,
             session_start_h: int = VWAP_SESSION_H
             ) -> Tuple[pd.Series, pd.Series, pd.Series, pd.Series, pd.Series]:
        """
        Session-anchored VWAP + ±1σ/±2σ bands.
        Inareset kwa kila session mpya (London open kwa default).

        Returns: (vwap, upper_1, upper_2, lower_1, lower_2)
        """
        if df.empty or "time" not in df.columns:
            nan = pd.Series(dtype=float, index=df.index)
            return nan, nan, nan, nan, nan

        tp  = (df["high"] + df["low"] + df["close"]) / 3.0
        vol = df["tick_volume"].replace(0, 1).astype(float)

        vwap_v = pd.Series(dtype=float, index=df.index)
        u1_v   = pd.Series(dtype=float, index=df.index)
        u2_v   = pd.Series(dtype=float, index=df.index)
        l1_v   = pd.Series(dtype=float, index=df.index)
        l2_v   = pd.Series(dtype=float, index=df.index)

        # Normalize time column
        try:
            if pd.api.types.is_datetime64_any_dtype(df["time"]):
                times = pd.to_datetime(df["time"])
                if times.dt.tz is not None:
                    times = times.dt.tz_localize(None)
            else:
                times = pd.to_datetime(df["time"], utc=True).dt.tz_localize(None)
        except Exception:
            times = pd.Series(range(len(df)))

        cum_tpv = 0.0
        cum_vol = 0.0
        cum_tp2v= 0.0
        last_h  = -1

        for i in range(len(df)):
            try:
                t = times.iloc[i]
                h = t.hour if hasattr(t, "hour") else 12
            except Exception:
                h = 12

            # Reset kwa session mpya
            if h == session_start_h and last_h != session_start_h:
                cum_tpv = 0.0
                cum_vol = 0.0
                cum_tp2v= 0.0
            last_h = h

            tp_i  = float(tp.iloc[i])
            vol_i = float(vol.iloc[i])

            cum_tpv  += tp_i * vol_i
            cum_vol  += vol_i
            cum_tp2v += (tp_i ** 2) * vol_i

            vw = cum_tpv / cum_vol if cum_vol > EPS else tp_i
            variance = max(0.0, cum_tp2v / cum_vol - vw**2) if cum_vol > EPS else 0.0
            std = math.sqrt(variance)

            vwap_v.iloc[i] = vw
            u1_v.iloc[i]   = vw + 1.0 * std
            u2_v.iloc[i]   = vw + 2.0 * std
            l1_v.iloc[i]   = vw - 1.0 * std
            l2_v.iloc[i]   = vw - 2.0 * std

        return vwap_v, u1_v, u2_v, l1_v, l2_v

    @staticmethod
    def vwap_values(df: pd.DataFrame) -> Tuple[float, float, float, float, float, str]:
        """Rudisha thamani za mwisho za VWAP bands."""
        vw, u1, u2, l1, l2 = TechCalc.vwap(df)
        def _l(s): v = s.dropna(); return float(v.iloc[-1]) if len(v) else 0.0
        vv = _l(vw); u1v = _l(u1); u2v = _l(u2); l1v = _l(l1); l2v = _l(l2)
        close = float(df["close"].iloc[-1])
        if close > u1v:   pos = "ABOVE"
        elif close < l1v: pos = "BELOW"
        else:             pos = "AT"
        return vv, u1v, u2v, l1v, l2v, pos

    # ──────────────────────────────────────────────────────────────────────────
    # CCI
    # ──────────────────────────────────────────────────────────────────────────

    @staticmethod
    def cci(df: pd.DataFrame, period: int = CCI_PERIOD) -> float:
        """Commodity Channel Index."""
        if len(df) < period:
            return 0.0
        tp     = (df["high"] + df["low"] + df["close"]) / 3.0
        sma_tp = tp.rolling(period).mean()
        mean_d = tp.rolling(period).apply(
            lambda x: np.mean(np.abs(x - np.mean(x))), raw=True
        )
        cci_s  = (tp - sma_tp) / (0.015 * mean_d + EPS)
        v      = cci_s.dropna()
        return float(v.iloc[-1]) if len(v) else 0.0

    # ──────────────────────────────────────────────────────────────────────────
    # Williams %R
    # ──────────────────────────────────────────────────────────────────────────

    @staticmethod
    def williams_r(df: pd.DataFrame, period: int = WILLR_PERIOD) -> float:
        """Williams %R — ranges from -100 (oversold) to 0 (overbought)."""
        if len(df) < period:
            return -50.0
        hh = df["high"].rolling(period).max()
        ll = df["low"].rolling(period).min()
        wr = -100.0 * (hh - df["close"]) / (hh - ll + EPS)
        v  = wr.dropna()
        return float(v.iloc[-1]) if len(v) else -50.0

    # ──────────────────────────────────────────────────────────────────────────
    # Volume Delta + CVD
    # ──────────────────────────────────────────────────────────────────────────

    @staticmethod
    def volume_delta(df: pd.DataFrame) -> Tuple[pd.Series, pd.Series, float]:
        """
        Volume Delta = buy_vol - sell_vol kwa kila candle.
        CVD = cumsum(delta).

        Approximation kwa OHLCV:
        - Bullish candle (close > open) → tick_volume ni buy
        - Bearish candle (close < open) → tick_volume ni sell
        """
        vol  = df["tick_volume"].astype(float)
        is_up= df["close"] >= df["open"]

        buy_v  = np.where(is_up,  vol, 0.0)
        sell_v = np.where(~is_up, vol, 0.0)

        delta = pd.Series(buy_v - sell_v, index=df.index)
        cvd   = delta.cumsum()

        total   = vol.tail(20).sum()
        buy_sum = pd.Series(buy_v).tail(20).sum()
        buy_pct = buy_sum / total if total > EPS else 0.5

        return delta, cvd, float(buy_pct)

    # ──────────────────────────────────────────────────────────────────────────
    # Market Regime Detection
    # ──────────────────────────────────────────────────────────────────────────

    @staticmethod
    def detect_regime(df: pd.DataFrame) -> Tuple[MarketRegime, float]:
        """
        Gundua hali ya soko kwa kutumia ADX + EMA alignment.
        Returns: (regime, confidence 0-1)
        """
        if len(df) < 50:
            return MarketRegime.UNKNOWN, 0.0

        adx_v, pdi, ndi, _ = TechCalc.adx_values(df)
        close = df["close"]

        e20  = TechCalc.ema(close, 20).iloc[-1]
        e50  = TechCalc.ema(close, 50).iloc[-1]
        e200 = TechCalc.ema(close, 200).iloc[-1] if len(df) >= 200 else e50
        cur  = float(close.iloc[-1])

        bullish_stack = (cur > e20 > e50) if e20 > 0 and e50 > 0 else False
        bearish_stack = (cur < e20 < e50) if e20 > 0 and e50 > 0 else False

        if adx_v >= 40 and bullish_stack:
            return MarketRegime.STRONG_TREND_UP, min(1.0, adx_v/60)
        if adx_v >= 40 and bearish_stack:
            return MarketRegime.STRONG_TREND_DOWN, min(1.0, adx_v/60)
        if adx_v >= 25 and pdi > ndi:
            return MarketRegime.TREND_UP, adx_v/50
        if adx_v >= 25 and ndi > pdi:
            return MarketRegime.TREND_DOWN, adx_v/50
        if adx_v < 20:
            # Angalia choppy vs ranging
            bb_u, bb_m, bb_l = TechCalc.bollinger(close)
            bb_width = (bb_u - bb_l).dropna()
            if len(bb_width) >= 20:
                recent_w = bb_width.iloc[-1]
                avg_w    = bb_width.mean()
                if recent_w < avg_w * 0.7:
                    return MarketRegime.RANGING, 0.7
            return MarketRegime.CHOPPY, 0.5

        if bullish_stack: return MarketRegime.WEAK_TREND_UP,   0.4
        if bearish_stack: return MarketRegime.WEAK_TREND_DOWN,  0.4
        return MarketRegime.RANGING, 0.5

    # ──────────────────────────────────────────────────────────────────────────
    # Volatility Regime
    # ──────────────────────────────────────────────────────────────────────────

    @staticmethod
    def volatility_regime(df: pd.DataFrame,
                           symbol: str = ""
                           ) -> Tuple[VolatilityRegime, float]:
        """
        Gundua volatility regime kwa ATR percentile.
        Returns: (regime, percentile 0-1)
        """
        if len(df) < 50:
            return VolatilityRegime.NORMAL, 0.5

        atr_s  = TechCalc.atr(df, 14).dropna()
        if len(atr_s) < 20:
            return VolatilityRegime.NORMAL, 0.5

        cur_atr= float(atr_s.iloc[-1])
        pct    = float((atr_s < cur_atr).mean())

        # Scale thresholds kwa category ya symbol
        is_synth  = any(k in symbol.lower() for k in
                       ["volatility","crash","boom","step"])
        is_crypto = "btc" in symbol.lower() or "crypto" in symbol.lower()

        if is_synth or is_crypto:
            # Synthetic/crypto — ATR inaweza kuwa kubwa sana kwa kawaida
            thresholds = [0.05, 0.15, 0.35, 0.65, 0.80, 0.92, 0.98]
        else:
            thresholds = [0.05, 0.15, 0.35, 0.65, 0.80, 0.92, 0.98]

        regimes = [
            VolatilityRegime.NONE, VolatilityRegime.VERY_LOW,
            VolatilityRegime.LOW,  VolatilityRegime.NORMAL,
            VolatilityRegime.ELEVATED, VolatilityRegime.HIGH,
            VolatilityRegime.VERY_HIGH, VolatilityRegime.EXTREME,
        ]
        for i, thresh in enumerate(thresholds):
            if pct <= thresh:
                return regimes[i], pct
        return VolatilityRegime.EXTREME, pct


# =============================================================================
# SEHEMU 6 ║ ICT/SMC STRUCTURE ENGINE
# =============================================================================

class StructureEngine:
    """
    Gundua ICT/SMC market structures kutoka OHLCV data.

    Inajumuisha:
    - Swing points (zigzag)
    - BOS / MSS / CHoCH
    - Order Blocks
    - FVG na BPR
    - Liquidity pools
    - Premium/Discount zones
    - OTE zones
    - DMR na RVI
    """

    def __init__(self, pip_engine: Optional[PipEngine] = None):
        self._pip = pip_engine or PipEngine()

    # ── Swing Points ──────────────────────────────────────────────────────────

    def find_swings(
        self, df: pd.DataFrame,
        left: int = SWING_LEFT, right: int = SWING_RIGHT
    ) -> Tuple[List[Tuple[int, float]], List[Tuple[int, float]]]:
        """
        Gundua swing highs na lows kwa pivot method.

        Returns: (swing_highs, swing_lows) kama list ya (index, price)
        """
        highs: List[Tuple[int, float]] = []
        lows:  List[Tuple[int, float]] = []
        n = len(df)

        if _SCI and n >= left + right + 1:
            # Scipy method — sahihi zaidi
            h_arr = df["high"].values
            l_arr = df["low"].values

            # argrelextrema returns relative maxima/minima indices
            h_idx = argrelextrema(h_arr, np.greater_equal, order=left)[0]
            l_idx = argrelextrema(l_arr, np.less_equal,    order=left)[0]

            for i in h_idx:
                if i >= right and i < n - right:
                    highs.append((int(i), float(h_arr[i])))
            for i in l_idx:
                if i >= right and i < n - right:
                    lows.append((int(i), float(l_arr[i])))
        else:
            # Manual method
            for i in range(left, n - right):
                is_h = all(df["high"].iloc[i] >= df["high"].iloc[j]
                           for j in range(i - left, i + right + 1) if j != i)
                is_l = all(df["low"].iloc[i] <= df["low"].iloc[j]
                           for j in range(i - left, i + right + 1) if j != i)
                if is_h: highs.append((i, float(df["high"].iloc[i])))
                if is_l: lows.append((i,  float(df["low"].iloc[i])))

        return highs, lows

    # ── BOS / MSS ─────────────────────────────────────────────────────────────

    def detect_bos(
        self, df: pd.DataFrame, lookback: int = 50
    ) -> Tuple[Optional[str], float]:
        """
        Break of Structure (BOS).
        BOS UP:   last candle closes above prior swing high
        BOS DOWN: last candle closes below prior swing low

        Returns: (direction, level) — direction = "UP"/"DOWN"/None
        """
        if len(df) < lookback + 2:
            return None, 0.0

        window    = df.iloc[-(lookback+1):-1]
        last_close= float(df["close"].iloc[-1])
        prev_close= float(df["close"].iloc[-2])

        high = float(window["high"].max())
        low  = float(window["low"].min())

        if last_close > high and prev_close <= high:
            return "UP", high
        if last_close < low and prev_close >= low:
            return "DOWN", low
        return None, 0.0

    def detect_mss(
        self, df: pd.DataFrame, lookback: int = 10
    ) -> Tuple[Optional[str], float]:
        """
        Market Structure Shift (MSS/CHoCH).
        Kama break ya recent swing high/low — nguvu zaidi ya BOS.

        Returns: ("BULL"/"BEAR"/None, level)
        """
        if len(df) < lookback + 5:
            return None, 0.0

        highs, lows = self.find_swings(df.iloc[-(lookback+5):])
        last_close  = float(df["close"].iloc[-1])
        prev_close  = float(df["close"].iloc[-2])

        if highs:
            recent_h = sorted(highs, key=lambda x: x[0])[-1][1]
            if last_close > recent_h and prev_close <= recent_h:
                return "BULL", recent_h

        if lows:
            recent_l = sorted(lows, key=lambda x: x[0])[-1][1]
            if last_close < recent_l and prev_close >= recent_l:
                return "BEAR", recent_l

        return None, 0.0

    # ── Order Blocks ──────────────────────────────────────────────────────────

    def find_order_blocks(
        self, df: pd.DataFrame, lookback: int = 100,
        pip_size: float = 0.0001
    ) -> Tuple[Optional[Dict], Optional[Dict]]:
        """
        Gundua Order Block mwisho wa bullish na bearish.

        Bullish OB: Bearish candle kabla ya impulse bullish
                    (kabla ya candle ambayo ilifunga juu ya swing high)
        Bearish OB: Bullish candle kabla ya impulse bearish

        Returns: (bull_ob, bear_ob) — kila moja ni dict au None
        """
        if len(df) < 10:
            return None, None

        n       = min(lookback, len(df) - 4)
        sl      = df.iloc[-n:].reset_index(drop=True)
        bull_ob = None
        bear_ob = None

        min_size = 3.0   # Minimum OB size kwa pips

        for i in range(2, len(sl) - 2):
            c  = sl.iloc[i]
            n1 = sl.iloc[i+1]
            n2 = sl.iloc[i+2]

            # Bullish OB: c ni bearish, n1+n2 ni impulse bullish
            if (c["close"] < c["open"] and
                n1["close"] > n1["open"] and
                n2["close"] > n2["open"] and
                n1["close"] > c["high"]):

                ob_h = float(c["open"])
                ob_l = float(c["close"])
                size_pips = (ob_h - ob_l) / pip_size if pip_size > EPS else 0

                if size_pips >= min_size:
                    vol_ratio = (float(c["tick_volume"]) /
                                (float(sl["tick_volume"].mean()) + EPS))
                    strength  = min(1.0, (size_pips / 50) * 0.5 + vol_ratio * 0.5)
                    bull_ob   = {
                        "high"      : ob_h,
                        "low"       : ob_l,
                        "mid"       : (ob_h + ob_l) / 2,
                        "index"     : i,
                        "strength"  : round(strength, 3),
                        "size_pips" : round(size_pips, 1),
                        "type"      : "BULLISH_OB",
                    }

            # Bearish OB: c ni bullish, n1+n2 ni impulse bearish
            elif (c["close"] > c["open"] and
                  n1["close"] < n1["open"] and
                  n2["close"] < n2["open"] and
                  n1["close"] < c["low"]):

                ob_h = float(c["close"])
                ob_l = float(c["open"])
                size_pips = (ob_h - ob_l) / pip_size if pip_size > EPS else 0

                if size_pips >= min_size:
                    vol_ratio = (float(c["tick_volume"]) /
                                (float(sl["tick_volume"].mean()) + EPS))
                    strength  = min(1.0, (size_pips / 50) * 0.5 + vol_ratio * 0.5)
                    bear_ob   = {
                        "high"      : ob_h,
                        "low"       : ob_l,
                        "mid"       : (ob_h + ob_l) / 2,
                        "index"     : i,
                        "strength"  : round(strength, 3),
                        "size_pips" : round(size_pips, 1),
                        "type"      : "BEARISH_OB",
                    }

        return bull_ob, bear_ob

    # ── FVG ───────────────────────────────────────────────────────────────────

    def find_fvg(
        self, df: pd.DataFrame, lookback: int = 20,
        pip_size: float = 0.0001
    ) -> Tuple[Optional[Dict], Optional[Dict]]:
        """
        Gundua FVG (Fair Value Gap) mwisho.

        Bullish FVG: Gap kati ya candle[i] high na candle[i+2] low
        Bearish FVG: Gap kati ya candle[i] low na candle[i+2] high

        Returns: (bull_fvg, bear_fvg)
        """
        if len(df) < 5:
            return None, None

        n    = min(lookback, len(df) - 2)
        sl   = df.iloc[-n:].reset_index(drop=True)
        bull = None
        bear = None

        min_gap = 2.0  # Minimum gap kwa pips

        for i in range(len(sl) - 2):
            a = sl.iloc[i]
            b = sl.iloc[i+1]
            c = sl.iloc[i+2]

            # Bullish FVG: Gap kati ya a high na c low
            gap = float(c["low"]) - float(a["high"])
            if gap > min_gap * pip_size:
                cur_close = float(df["close"].iloc[-1])
                filled = cur_close < float(a["high"]) + gap * 0.5
                bull = {
                    "high"      : float(c["low"]),
                    "low"       : float(a["high"]),
                    "mid"       : (float(c["low"]) + float(a["high"])) / 2,
                    "gap_pips"  : round(gap / pip_size, 1) if pip_size > EPS else 0,
                    "filled"    : filled,
                    "index"     : i,
                    "type"      : "BULLISH_FVG",
                }

            # Bearish FVG: Gap kati ya a low na c high
            gap2 = float(a["low"]) - float(c["high"])
            if gap2 > min_gap * pip_size:
                cur_close = float(df["close"].iloc[-1])
                filled = cur_close > float(c["high"]) + gap2 * 0.5
                bear = {
                    "high"      : float(a["low"]),
                    "low"       : float(c["high"]),
                    "mid"       : (float(a["low"]) + float(c["high"])) / 2,
                    "gap_pips"  : round(gap2 / pip_size, 1) if pip_size > EPS else 0,
                    "filled"    : filled,
                    "index"     : i,
                    "type"      : "BEARISH_FVG",
                }

        return bull, bear

    # ── BPR ───────────────────────────────────────────────────────────────────

    def detect_bpr(self, bull_ob: Optional[Dict],
                   bull_fvg: Optional[Dict]) -> Tuple[bool, float, float]:
        """
        Balanced Price Range = overlap ya OB na FVG.
        Hii ndiyo eneo bora zaidi la kuingia.

        Returns: (has_bpr, bpr_high, bpr_low)
        """
        if not bull_ob or not bull_fvg:
            return False, 0.0, 0.0

        overlap_h = min(bull_ob["high"], bull_fvg["high"])
        overlap_l = max(bull_ob["low"],  bull_fvg["low"])

        if overlap_h > overlap_l:
            return True, overlap_h, overlap_l
        return False, 0.0, 0.0

    # ── Liquidity Pools ───────────────────────────────────────────────────────

    def find_liquidity_pools(
        self, df: pd.DataFrame, lookback: int = 100,
        equal_threshold_pips: float = 3.0, pip_size: float = 0.0001
    ) -> Dict[str, Any]:
        """
        Gundua liquidity pools:
        - BSL (Buy-Side Liquidity): juu ya swing highs
        - SSL (Sell-Side Liquidity): chini ya swing lows
        - Equal Highs/Lows (nguvu zaidi)
        """
        if len(df) < 20:
            return {}

        sl_df   = df.iloc[-lookback:]
        highs, lows = self.find_swings(sl_df)

        # BSL: swing high ya hivi karibuni
        bsl = max([h[1] for h in highs], default=0.0)

        # SSL: swing low ya hivi karibuni
        ssl = min([l[1] for l in lows],  default=0.0)

        # Equal highs: swing highs zinazokaribiana sana
        eq_thresh = equal_threshold_pips * pip_size
        eq_highs  = 0.0
        if len(highs) >= 2:
            h_prices = [h[1] for h in highs[-5:]]
            for i in range(len(h_prices)):
                for j in range(i+1, len(h_prices)):
                    if abs(h_prices[i] - h_prices[j]) < eq_thresh:
                        eq_highs = max(h_prices[i], h_prices[j])

        eq_lows   = 0.0
        if len(lows) >= 2:
            l_prices = [l[1] for l in lows[-5:]]
            for i in range(len(l_prices)):
                for j in range(i+1, len(l_prices)):
                    if abs(l_prices[i] - l_prices[j]) < eq_thresh:
                        eq_lows = min(l_prices[i], l_prices[j])

        return {
            "bsl"       : bsl,
            "ssl"       : ssl,
            "eq_highs"  : eq_highs,
            "eq_lows"   : eq_lows,
        }

    # ── Premium / Discount ───────────────────────────────────────────────────

    def premium_discount(
        self, df: pd.DataFrame, lookback: int = 100
    ) -> Dict[str, float]:
        """
        Hesabu Premium, Discount na Equilibrium zones.
        Premium zone: juu ya 61.8% ya range
        Discount zone: chini ya 38.2% ya range
        Equilibrium: 50% ya range
        """
        if len(df) < 5:
            return {}

        sl   = df.iloc[-lookback:]
        high = float(sl["high"].max())
        low  = float(sl["low"].min())
        rng  = high - low if high > low else EPS

        return {
            "high"          : high,
            "low"           : low,
            "range"         : rng,
            "premium_level" : low + rng * 0.618,
            "equilibrium"   : low + rng * 0.500,
            "discount_level": low + rng * 0.382,
        }

    # ── OTE Zone ─────────────────────────────────────────────────────────────

    def ote_zone(
        self, swing_low: float, swing_high: float, direction: str
    ) -> Tuple[float, float]:
        """
        Hesabu OTE zone (61.8%–78.6% Fibonacci retracement).

        Kwa BUY: Retracement kutoka swing high → swing low
        Kwa SELL: Retracement kutoka swing low → swing high
        """
        rng = abs(swing_high - swing_low)
        if direction == "BUY":
            ote_h = swing_high - rng * OTE_START  # 61.8%
            ote_l = swing_high - rng * OTE_END    # 78.6%
        else:
            ote_l = swing_low + rng * OTE_START
            ote_h = swing_low + rng * OTE_END
        return round(ote_h, 8), round(ote_l, 8)

    # ── DMR (Displacement Momentum Ratio) ────────────────────────────────────

    def dmr(self, df: pd.DataFrame, lookback: int = 5) -> float:
        """
        DMR = max(range ya candles za impulse) / mean(range)
        Juu zaidi = displacement kubwa zaidi ya kitaasisi.
        """
        if len(df) < lookback + 2:
            return 0.0
        sl  = df.iloc[-(lookback+1):-1]
        rng = sl["high"] - sl["low"]
        mx  = float(rng.max())
        mn  = float(rng.mean())
        return round(mx / mn, 2) if mn > EPS else 0.0

    # ── RVI (Reaction Velocity Index) ────────────────────────────────────────

    def rvi(self, df: pd.DataFrame, lookback: int = 10) -> float:
        """
        RVI = kasi ya recovery baada ya sweep/impulse.
        Juu zaidi = taasisi wanajibu haraka zaidi.
        """
        if len(df) < lookback + 3:
            return 0.0

        sl = df.iloc[-(lookback+1):-1].reset_index(drop=True)

        # Tafuta candle yenye wick kubwa zaidi
        max_wick  = 0.0
        max_idx   = 0
        for i, row in sl.iterrows():
            body = abs(float(row["close"]) - float(row["open"]))
            wick = (float(row["high"]) - float(row["low"])) - body
            if wick > max_wick:
                max_wick = wick
                max_idx  = i

        if max_wick <= 0:
            return 0.0

        # Hesabu recovery time
        for j in range(max_idx + 1, len(sl)):
            if sl.iloc[j]["close"] > sl.iloc[j]["open"]:
                recovery = j - max_idx
                return round(max_wick / recovery, 5) if recovery > 0 else max_wick
        return round(max_wick / max(len(sl) - max_idx, 1), 5)

    # ── Full Structure Snapshot ───────────────────────────────────────────────

    def get_snapshot(
        self, df: pd.DataFrame,
        symbol: str, timeframe: str,
        pip_size: float = 0.0001
    ) -> StructureSnapshot:
        """
        Gundua structure yote na rudisha StructureSnapshot kamili.
        """
        snap = StructureSnapshot(
            symbol    = symbol,
            timeframe = timeframe,
            timestamp = time.time(),
        )

        if len(df) < MIN_BARS:
            return snap

        # BOS
        bos_dir, bos_lvl = self.detect_bos(df, 50)
        if bos_dir:
            snap.last_bos   = bos_dir
            snap.bos_price  = bos_lvl

        # MSS
        mss_dir, mss_lvl = self.detect_mss(df, 15)
        if mss_dir:
            snap.last_mss   = mss_dir
            snap.mss_price  = mss_lvl

        # Swings
        highs, lows = self.find_swings(df)
        if len(highs) >= 2:
            snap.last_swing_high = highs[-1][1]
            snap.prev_swing_high = highs[-2][1]
        elif len(highs) == 1:
            snap.last_swing_high = highs[-1][1]

        if len(lows) >= 2:
            snap.last_swing_low = lows[-1][1]
            snap.prev_swing_low = lows[-2][1]
        elif len(lows) == 1:
            snap.last_swing_low = lows[-1][1]

        # Order Blocks
        bull_ob, bear_ob = self.find_order_blocks(df, lookback=80,
                                                   pip_size=pip_size)
        if bull_ob:
            snap.bull_ob_high = bull_ob["high"]
            snap.bull_ob_low  = bull_ob["low"]
            snap.ob_strength  = bull_ob.get("strength", 0.5)
        if bear_ob:
            snap.bear_ob_high = bear_ob["high"]
            snap.bear_ob_low  = bear_ob["low"]

        # FVG
        bull_fvg, bear_fvg = self.find_fvg(df, lookback=20, pip_size=pip_size)
        if bull_fvg and not bull_fvg.get("filled", True):
            snap.bull_fvg_high = bull_fvg["high"]
            snap.bull_fvg_low  = bull_fvg["low"]
            snap.fvg_active    = True
        if bear_fvg and not bear_fvg.get("filled", True):
            snap.bear_fvg_high = bear_fvg["high"]
            snap.bear_fvg_low  = bear_fvg["low"]

        # BPR
        has_bpr, bpr_h, bpr_l = self.detect_bpr(bull_ob, bull_fvg)
        if has_bpr:
            snap.bpr_high   = bpr_h
            snap.bpr_low    = bpr_l
            snap.bpr_active = True

        # Liquidity Pools
        liq = self.find_liquidity_pools(df, pip_size=pip_size)
        snap.nearest_bsl = liq.get("bsl", 0.0)
        snap.nearest_ssl = liq.get("ssl", 0.0)
        snap.equal_highs = liq.get("eq_highs", 0.0)
        snap.equal_lows  = liq.get("eq_lows",  0.0)

        # Premium / Discount
        pd_zones = self.premium_discount(df)
        snap.premium_level  = pd_zones.get("premium_level",  0.0)
        snap.discount_level = pd_zones.get("discount_level", 0.0)
        snap.equilibrium    = pd_zones.get("equilibrium",    0.0)

        # Price zone
        close = float(df["close"].iloc[-1])
        if snap.premium_level > 0 and close >= snap.premium_level:
            snap.price_zone = "PREMIUM"
        elif snap.discount_level > 0 and close <= snap.discount_level:
            snap.price_zone = "DISCOUNT"
        else:
            snap.price_zone = "EQUILIBRIUM"

        # OTE zone
        if snap.last_swing_high > 0 and snap.last_swing_low > 0:
            bias = "BUY" if snap.last_bos == "UP" else "SELL"
            ote_h, ote_l = self.ote_zone(snap.last_swing_low,
                                          snap.last_swing_high, bias)
            snap.ote_high = ote_h
            snap.ote_low  = ote_l
            snap.in_ote   = ote_l <= close <= ote_h

        # DMR na RVI
        snap.dmr = self.dmr(df)
        snap.rvi = self.rvi(df)

        # Structure score na bias
        score = 0.0
        if snap.last_bos == "UP":   score += 20
        elif snap.last_bos == "DOWN": score -= 20
        if snap.last_mss == "BULL": score += 25
        elif snap.last_mss == "BEAR": score -= 25
        if snap.price_zone == "DISCOUNT": score += 10
        elif snap.price_zone == "PREMIUM": score -= 10
        if snap.in_ote: score += 15
        if snap.bpr_active: score += 15
        if snap.fvg_active and close >= snap.bull_fvg_low: score += 10
        score += min(10, snap.dmr * 3)
        score += min(5, snap.rvi * 2)

        snap.structure_score = round(max(-100, min(100, score)), 1)
        if score >= 30:   snap.structure_bias = "BULLISH"
        elif score <= -30: snap.structure_bias = "BEARISH"
        else:              snap.structure_bias = "NEUTRAL"

        return snap


# =============================================================================
# SEHEMU 7 ║ SESSION ANALYZER
# =============================================================================

class SessionAnalyzer:
    """Changanua session ya biashara ya wakati halisi."""

    # Kill zones na wakati wao (UTC hours:minutes)
    KILL_ZONES = {
        "LONDON_OPEN"    : (7,  0,  9,  0, 1.20),
        "NY_OPEN"        : (12, 0,  14, 0, 1.20),
        "LONDON_CLOSE"   : (15, 30, 16, 30, 1.10),
        "TOKYO_OPEN"     : (0,  0,  2,  0, 1.05),
        "SILVER_BULLET_1": (3,  0,  4,  0, 1.15),
        "SILVER_BULLET_2": (10, 0,  11, 0, 1.15),
        "SILVER_BULLET_3": (14, 30, 15, 30, 1.10),
    }

    # Session lot multipliers
    LOT_MULT = {
        TradingSession.NY_LONDON_OVL : 1.20,
        TradingSession.LONDON        : 1.10,
        TradingSession.NEW_YORK      : 1.05,
        TradingSession.TOKYO         : 0.90,
        TradingSession.ASIA          : 0.80,
        TradingSession.OFF_PEAK      : 0.50,
    }

    def get_session_info(self, dt: Optional[datetime] = None) -> SessionInfo:
        """Pata taarifa za session ya sasa au wakati maalum."""
        if dt is None:
            dt = datetime.now(timezone.utc)

        h = dt.hour
        m = dt.minute
        wd= dt.weekday()  # 0=Mon, 6=Sun

        # Wikendi
        if wd >= 5:
            return SessionInfo(
                session     = TradingSession.WEEKEND,
                name        = "WEEKEND",
                is_kill_zone= False,
                kill_zone_name= "",
                lot_multiplier= 0.0,
                priority    = 0,
                hours_utc   = (0, 24),
                is_weekend  = True,
            )

        # Gundua session
        if 12 <= h < 16:
            session = TradingSession.NY_LONDON_OVL
            priority= 5
        elif 7 <= h < 16:
            session = TradingSession.LONDON
            priority= 4
        elif 12 <= h < 21:
            session = TradingSession.NEW_YORK
            priority= 4
        elif 0 <= h < 9:
            session = TradingSession.TOKYO
            priority= 2
        else:
            session = TradingSession.OFF_PEAK
            priority= 0

        # Kill zone check
        kz_name = ""
        kz_mult = 1.0
        for name, (sh, sm, eh, em, mult) in self.KILL_ZONES.items():
            start_min = sh * 60 + sm
            end_min   = eh * 60 + em
            now_min   = h  * 60 + m
            if start_min <= now_min < end_min:
                kz_name = name
                kz_mult = mult
                break

        hours = {
            TradingSession.NY_LONDON_OVL : (12, 16),
            TradingSession.LONDON        : (7,  16),
            TradingSession.NEW_YORK      : (12, 21),
            TradingSession.TOKYO         : (0,  9),
            TradingSession.OFF_PEAK      : (21, 24),
        }.get(session, (0, 24))

        lot_mult = kz_mult * self.LOT_MULT.get(session, 1.0)

        return SessionInfo(
            session        = session,
            name           = session.value,
            is_kill_zone   = bool(kz_name),
            kill_zone_name = kz_name,
            lot_multiplier = round(lot_mult, 2),
            priority       = priority,
            hours_utc      = hours,
        )

    def is_kill_zone(self) -> Tuple[bool, str, float]:
        """Angalia kama sasa ni kill zone."""
        info = self.get_session_info()
        return info.is_kill_zone, info.kill_zone_name, info.lot_multiplier


# =============================================================================
# SEHEMU 8 ║ OHLCV DATA MANAGER
# =============================================================================

class OHLCVManager:
    """
    Simamia na hifadhi OHLCV data kutoka MT5 Bridge.

    Features:
    - Cache na TTL kwa kila timeframe
    - Buffer ya real-time bars (inayojazwa na bridge callbacks)
    - Fallback kwa yfinance (kama bridge haipo)
    - Data validation na cleaning
    """

    # Cache TTL per timeframe (sekunde)
    _TTL: Dict[str, float] = {
        "M1": 10, "M5": 20, "M15": 45, "M30": 90,
        "H1": 300, "H4": 900, "D1": 3600, "W1": 86400,
    }

    # yfinance timeframe mapping
    _YF_TF: Dict[str, str] = {
        "M1": "1m", "M5": "5m", "M15": "15m", "M30": "30m",
        "H1": "1h", "H4": "1h", "D1": "1d", "W1": "1wk",
    }

    # yfinance symbol mapping (MT5 → yfinance)
    _YF_SYM: Dict[str, str] = {
        "XAUUSDm":"GC=F",  "XAUUSD":"GC=F",
        "BTCUSDm":"BTC-USD","BTCUSD":"BTC-USD",
        "USTECHm":"NQ=F",  "USTECH":"NQ=F",
        "US30m"  :"YM=F",  "US30":"YM=F",
        "EURUSDm":"EURUSD=X","EURUSD":"EURUSD=X",
        "GBPUSDm":"GBPUSD=X","GBPUSD":"GBPUSD=X",
        "USDJPYm":"USDJPY=X","USDJPY":"USDJPY=X",
        "USOil"  :"CL=F",
    }

    def __init__(self):
        self._cache : Dict[str, Tuple[pd.DataFrame, float]] = {}
        self._buffer: Dict[str, Dict[str, deque]] = defaultdict(
            lambda: defaultdict(lambda: deque(maxlen=2000))
        )
        self._lock  = threading.RLock()

    def push_bar(self, symbol: str, timeframe: str,
                 bar_dict: Dict[str, Any]) -> None:
        """
        Ongeza bar mpya kwenye buffer (inaitwa na bridge callback).
        """
        with self._lock:
            self._buffer[symbol][timeframe].append(bar_dict)
            # Invalidate cache
            key = f"{symbol}_{timeframe}"
            self._cache.pop(key, None)

    def get_ohlcv(
        self,
        symbol      : str,
        timeframe   : str  = "H1",
        bars        : int  = 500,
        connector   : Optional[EAConnector] = None,
    ) -> Optional[pd.DataFrame]:
        """
        Pata OHLCV DataFrame.

        Priority:
        1. Bridge buffer (real-time bars kutoka EA)
        2. Cache (kama bado fresh)
        3. yfinance (fallback)
        """
        key = f"{symbol}_{timeframe}"
        ttl = self._TTL.get(timeframe, 60.0)

        # 1. Angalia cache
        with self._lock:
            if key in self._cache:
                df, ts = self._cache[key]
                if time.time() - ts < ttl and len(df) >= MIN_BARS:
                    return df.copy()

        # 2. Jaribu bridge buffer
        df = self._from_buffer(symbol, timeframe, bars)
        if df is not None and len(df) >= MIN_BARS:
            with self._lock:
                self._cache[key] = (df.copy(), time.time())
            return df.copy()

        # 3. yfinance fallback
        if _YF:
            df = self._from_yfinance(symbol, timeframe, bars)
            if df is not None and len(df) >= MIN_BARS:
                with self._lock:
                    self._cache[key] = (df.copy(), time.time())
                logger.debug("yfinance fallback: %s [%s] %d bars",
                             symbol, timeframe, len(df))
                return df.copy()

        logger.warning("OHLCV: Hakuna data kwa %s [%s]", symbol, timeframe)
        return None

    def _from_buffer(self, symbol: str, timeframe: str,
                     bars: int) -> Optional[pd.DataFrame]:
        """Jenga DataFrame kutoka bridge buffer."""
        with self._lock:
            buf = list(self._buffer[symbol].get(timeframe, []))
        if len(buf) < MIN_BARS:
            return None
        try:
            df = pd.DataFrame(buf[-bars:])
            df = self._normalize_df(df)
            return df
        except Exception:
            return None

    def _from_yfinance(self, symbol: str, timeframe: str,
                       bars: int) -> Optional[pd.DataFrame]:
        """Pata data kutoka yfinance (backup)."""
        if not _YF:
            return None
        ticker = self._YF_SYM.get(symbol)
        if not ticker:
            return None

        yf_tf = self._YF_TF.get(timeframe, "1h")
        days_per_bar = {
            "1m":1/1440,"5m":1/288,"15m":1/96,"30m":1/48,
            "1h":1/24,"1d":1,"1wk":7,
        }.get(yf_tf, 1/24)
        days = max(5, math.ceil(bars * days_per_bar * 1.3))
        days = min(days, 730)

        try:
            t  = yf.Ticker(ticker)
            h  = t.history(period=f"{days}d", interval=yf_tf,
                            auto_adjust=True, prepost=False)
            if h.empty:
                return None
            df = h.reset_index()
            df.columns = [c.lower().replace(" ","_") for c in df.columns]
            # Rename columns
            col_map = {}
            for c in df.columns:
                if "date" in c or "datetime" in c: col_map[c] = "time"
                elif c == "volume": col_map[c] = "tick_volume"
            df = df.rename(columns=col_map)
            df = self._normalize_df(df)
            return df.tail(bars).reset_index(drop=True)
        except Exception as e:
            logger.debug("yfinance error %s: %s", symbol, e)
            return None

    @staticmethod
    def _normalize_df(df: pd.DataFrame) -> pd.DataFrame:
        """Normalize na validate OHLCV DataFrame."""
        if df is None or df.empty:
            return df
        df = df.copy()

        # Ensure numeric
        for col in ["open","high","low","close"]:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors="coerce")

        if "tick_volume" not in df.columns:
            df["tick_volume"] = 100
        if "spread" not in df.columns:
            df["spread"] = 0

        # Time column
        if "time" in df.columns:
            df["time"] = pd.to_datetime(df["time"], utc=True, errors="coerce")

        # Validate
        df = df.dropna(subset=["open","high","low","close"])
        df = df[df["close"] > 0]
        df = df[df["high"] >= df["low"]]

        # Sort
        if "time" in df.columns:
            df = df.sort_values("time")
        df = df.reset_index(drop=True)

        return df[["time","open","high","low","close","tick_volume","spread"]
                  if "time" in df.columns
                  else ["open","high","low","close","tick_volume","spread"]]

    def invalidate(self, symbol: str, timeframe: str = "") -> None:
        with self._lock:
            keys = [k for k in self._cache
                    if k.startswith(symbol) and
                    (not timeframe or k.endswith(timeframe))]
            for k in keys:
                del self._cache[k]


# =============================================================================
# SEHEMU 9 ║ LIVE PRICE MANAGER
# =============================================================================

class LivePriceManager:
    """
    Simamia bei za wakati halisi kutoka MT5 Bridge.

    Inajaza kutoka bridge tick callbacks na hutoa:
    - Bei ya sasa (bid/ask/mid)
    - Spread ya sasa
    - Latency measurement
    - Spike detection
    """

    _SPIKE_PIPS: Dict[str, float] = {
        "XAUUSDm": 50, "XAUUSD": 50,
        "BTCUSDm": 500,"BTCUSD": 500,
        "EURUSDm": 30, "EURUSD": 30,
        "GBPUSDm": 40, "GBPUSD": 40,
        "USDJPYm": 30, "USDJPY": 30,
        "Volatility 75 Index": 100,
        "Crash 500 Index": 200,
    }

    def __init__(self, pip_engine: PipEngine):
        self._pip    = pip_engine
        self._prices : Dict[str, LivePrice] = {}
        self._prev   : Dict[str, float]     = {}
        self._lock   = threading.Lock()

    def push_tick(self, symbol: str, bid: float, ask: float,
                  volume: int = 0, ts: float = 0.0,
                  account_id: str = "") -> Optional[LivePrice]:
        """Pokea tick mpya (kutoka bridge callback)."""
        if bid <= 0 or ask <= 0:
            return None

        pip_size = self._pip.pip_size(symbol)
        spread_p = (ask - bid) / pip_size if pip_size > EPS else 0.0
        mid      = (bid + ask) / 2
        ts       = ts or time.time()

        # Spike detection
        with self._lock:
            prev = self._prev.get(symbol, 0.0)
            if prev > 0:
                spike_thresh = self._SPIKE_PIPS.get(symbol, 50)
                diff_pips    = abs(mid - prev) / pip_size if pip_size > EPS else 0
                if diff_pips > spike_thresh:
                    logger.warning("⚡ SPIKE %s: %.5f→%.5f (%.0fp)",
                                   symbol, prev, mid, diff_pips)
                    return None

            lp = LivePrice(
                symbol      = symbol,
                bid         = bid,
                ask         = ask,
                mid         = mid,
                spread_pips = round(spread_p, 2),
                volume      = volume,
                timestamp   = ts,
                account_id  = account_id,
                source      = "MT5_BRIDGE",
            )
            self._prices[symbol] = lp
            self._prev[symbol]   = mid
            return lp

    def get_price(self, symbol: str) -> Optional[LivePrice]:
        with self._lock:
            lp = self._prices.get(symbol)
            if lp and lp.is_fresh:
                return lp
        return None

    def get_mid(self, symbol: str) -> float:
        lp = self.get_price(symbol)
        return lp.mid if lp else 0.0

    def get_spread(self, symbol: str) -> float:
        lp = self.get_price(symbol)
        return lp.spread_pips if lp else 0.0

    def all_symbols(self) -> List[str]:
        with self._lock:
            return list(self._prices.keys())


# =============================================================================
# SEHEMU 10 ║ SYMBOL INTELLIGENCE ENGINE — MKURUGENZI MKUU
# =============================================================================

class SymbolIntelligenceEngine:
    """
    ╔═══════════════════════════════════════════════════════════╗
    ║  📊 SymbolIntelligenceEngine — Ubongo wa Data             ║
    ╚═══════════════════════════════════════════════════════════╝

    Engine kuu inayounganisha:
    - LivePriceManager  (bei za wakati halisi)
    - OHLCVManager      (data ya candles)
    - TechCalc          (indicators zote)
    - StructureEngine   (ICT/SMC)
    - SessionAnalyzer   (session na kill zones)
    - PipEngine         (pip calculations)

    MATUMIZI:
        engine = SymbolIntelligenceEngine()

        # Pata snapshot kamili
        snap = engine.get_full_snapshot("XAUUSDm", "H1")
        print(snap.summary())

        # Pata indicators tu
        ind = engine.get_indicators("XAUUSDm", "M15")
        print(f"RSI: {ind.rsi_14:.1f} ATR: {ind.atr_pips:.1f}p")

        # Pata bei ya sasa
        price = engine.get_price("XAUUSDm")

        # Callback kwa bridge ticks
        engine.on_tick_from_bridge(tick_data)
    """

    def __init__(self):
        self._pip       = PipEngine()
        self._tech      = TechCalc()
        self._struct    = StructureEngine(self._pip)
        self._session   = SessionAnalyzer()
        self._ohlcv     = OHLCVManager()
        self._prices    = LivePriceManager(self._pip)
        self._lock      = threading.RLock()

        # Cache ya snapshots
        self._ind_cache     : Dict[str, Tuple[IndicatorSnapshot, float]]  = {}
        self._struct_cache  : Dict[str, Tuple[StructureSnapshot, float]]  = {}
        self._ind_cache_ttl : float = 10.0   # Sekunde

        logger.info("SymbolIntelligenceEngine imeanzishwa ✅")

    # ─────────────────────────────────────────────────────────────────────────
    # BRIDGE CALLBACKS
    # ─────────────────────────────────────────────────────────────────────────

    def on_tick_from_bridge(self, tick: Any) -> None:
        """
        Callback ya tick kutoka Bridge/EA_CONNECTOR.
        Inaitwa kila tick mpya inayoingia.
        """
        try:
            if hasattr(tick, "bid"):
                # TickData object kutoka BRIDGE_SERVER
                self._prices.push_tick(
                    symbol     = tick.symbol,
                    bid        = tick.bid,
                    ask        = tick.ask,
                    volume     = getattr(tick, "volume", 0),
                    ts         = getattr(tick, "time",   time.time()),
                    account_id = getattr(tick, "account_id", ""),
                )
            elif isinstance(tick, dict):
                self._prices.push_tick(
                    symbol     = tick.get("symbol", ""),
                    bid        = float(tick.get("bid", 0)),
                    ask        = float(tick.get("ask", 0)),
                    volume     = int  (tick.get("volume", 0)),
                    ts         = float(tick.get("time", time.time())),
                )
        except Exception as e:
            logger.debug("on_tick_from_bridge error: %s", e)

    def on_bar_from_bridge(self, bar: Any) -> None:
        """
        Callback ya bar mpya kutoka Bridge.
        Inaitwa kila candle mpya inayokamilika.
        """
        try:
            if hasattr(bar, "symbol"):
                bar_dict = {
                    "time"        : getattr(bar, "time",        0),
                    "open"        : getattr(bar, "open",        0),
                    "high"        : getattr(bar, "high",        0),
                    "low"         : getattr(bar, "low",         0),
                    "close"       : getattr(bar, "close",       0),
                    "tick_volume" : getattr(bar, "volume",      0),
                    "spread"      : getattr(bar, "spread",      0),
                }
                self._ohlcv.push_bar(bar.symbol, bar.timeframe, bar_dict)
                # Invalidate indicator cache
                key = f"{bar.symbol}_{bar.timeframe}"
                with self._lock:
                    self._ind_cache.pop(key,    None)
                    self._struct_cache.pop(key, None)
            elif isinstance(bar, dict):
                self._ohlcv.push_bar(
                    bar.get("symbol", ""),
                    bar.get("timeframe", "M5"),
                    bar,
                )
        except Exception as e:
            logger.debug("on_bar_from_bridge error: %s", e)

    # ─────────────────────────────────────────────────────────────────────────
    # DATA ACCESS
    # ─────────────────────────────────────────────────────────────────────────

    def get_price(self, symbol: str) -> Optional[LivePrice]:
        """Pata bei ya wakati halisi."""
        return self._prices.get_price(symbol)

    def get_ohlcv(
        self, symbol: str, timeframe: str = "H1",
        bars: int = 500
    ) -> Optional[pd.DataFrame]:
        """Pata OHLCV DataFrame."""
        return self._ohlcv.get_ohlcv(symbol, timeframe, bars)

    def get_pip_info(self, symbol: str) -> PipInfo:
        return self._pip.get_pip_info(symbol)

    # ─────────────────────────────────────────────────────────────────────────
    # INDICATORS
    # ─────────────────────────────────────────────────────────────────────────

    def get_indicators(
        self, symbol: str, timeframe: str = "H1",
        bars: int = 500, use_cache: bool = True
    ) -> Optional[IndicatorSnapshot]:
        """
        Hesabu indicators zote na rudisha IndicatorSnapshot.

        Inatumia cache kwa sekunde 10 kwa performance.
        """
        key = f"{symbol}_{timeframe}"

        # Cache check
        if use_cache:
            with self._lock:
                cached = self._ind_cache.get(key)
            if cached:
                snap, ts = cached
                if time.time() - ts < self._ind_cache_ttl:
                    return snap

        # Pata OHLCV
        df = self.get_ohlcv(symbol, timeframe, bars)
        if df is None or len(df) < MIN_BARS:
            return None

        pip_info = self._pip.get_pip_info(symbol)
        snap     = self._compute_indicators(df, symbol, timeframe, pip_info)

        # Hifadhi kwenye cache
        with self._lock:
            self._ind_cache[key] = (snap, time.time())

        return snap

    def _compute_indicators(
        self, df: pd.DataFrame,
        symbol: str, timeframe: str,
        pip_info: PipInfo,
    ) -> IndicatorSnapshot:
        """Hesabu indicators zote kwa DataFrame."""
        close = df["close"]
        n     = len(df)
        ts    = time.time()

        snap = IndicatorSnapshot(
            symbol    = symbol,
            timeframe = timeframe,
            timestamp = ts,
        )

        # Last OHLCV
        snap.open   = float(df["open"].iloc[-1])
        snap.high   = float(df["high"].iloc[-1])
        snap.low    = float(df["low"].iloc[-1])
        snap.close  = float(close.iloc[-1])
        snap.volume = int  (df["tick_volume"].iloc[-1])

        # ATR
        atr_v = TechCalc.atr_value(df)
        snap.atr      = round(atr_v, 8)
        snap.atr_pips = round(pip_info.price_to_pips(atr_v), 1)
        snap.atr_pct  = round(atr_v / snap.close, 6) if snap.close > 0 else 0.0

        # RSI
        snap.rsi_14     = round(TechCalc.rsi_value(df, RSI_PERIOD),   1)
        snap.rsi_21     = round(TechCalc.rsi_value(df, RSI_PERIOD_2), 1)
        snap.rsi_signal = TechCalc.rsi_signal(snap.rsi_14)

        # MACD
        ml, sl_line, ht = TechCalc.macd_values(df)
        snap.macd_line        = round(ml, 8)
        snap.macd_signal_line = round(sl_line, 8)
        snap.macd_histogram   = round(ht, 8)
        snap.macd_cross       = TechCalc.macd_cross(df)

        # EMA
        def _ema_val(p):
            if n < p: return 0.0
            s = TechCalc.ema(close, p).dropna()
            return round(float(s.iloc[-1]), 8) if len(s) else 0.0

        snap.ema_20  = _ema_val(EMA_20)
        snap.ema_50  = _ema_val(EMA_50)
        snap.ema_100 = _ema_val(EMA_100)
        snap.ema_200 = _ema_val(EMA_200)

        # Price vs EMA
        c = snap.close
        snap.above_ema20  = c > snap.ema_20  if snap.ema_20  > 0 else False
        snap.above_ema50  = c > snap.ema_50  if snap.ema_50  > 0 else False
        snap.above_ema200 = c > snap.ema_200 if snap.ema_200 > 0 else False

        # EMA trend
        if snap.ema_20 > 0 and snap.ema_50 > 0 and snap.ema_200 > 0:
            if snap.ema_20 > snap.ema_50 > snap.ema_200:
                snap.ema_trend = "BULLISH"
            elif snap.ema_20 < snap.ema_50 < snap.ema_200:
                snap.ema_trend = "BEARISH"
            else:
                snap.ema_trend = "MIXED"
        else:
            snap.ema_trend = "NEUTRAL"

        # Bollinger Bands
        if n >= BB_PERIOD:
            u, m, l, pct, squeeze = TechCalc.bb_values(df)
            snap.bb_upper  = round(u, 8)
            snap.bb_middle = round(m, 8)
            snap.bb_lower  = round(l, 8)
            snap.bb_width  = round(u - l, 8)
            snap.bb_pct    = round(pct, 3)
            snap.bb_squeeze= squeeze

        # ADX
        if n >= ADX_PERIOD * 2:
            av, pv, nv, adx_sig = TechCalc.adx_values(df)
            snap.adx      = round(av, 1)
            snap.plus_di  = round(pv, 1)
            snap.minus_di = round(nv, 1)
            snap.adx_trend= adx_sig

        # Stochastic
        if n >= STOCH_K + STOCH_D + STOCH_SLOW:
            kv, dv, stoch_sig = TechCalc.stoch_values(df)
            snap.stoch_k      = round(kv, 1)
            snap.stoch_d      = round(dv, 1)
            snap.stoch_signal = stoch_sig

        # VWAP
        if n >= 20 and "time" in df.columns:
            vv, u1, u2, l1, l2, pos = TechCalc.vwap_values(df)
            snap.vwap          = round(vv, 8)
            snap.vwap_upper_1sd= round(u1, 8)
            snap.vwap_lower_1sd= round(l1, 8)
            snap.vwap_upper_2sd= round(u2, 8)
            snap.vwap_lower_2sd= round(l2, 8)
            snap.vwap_position = pos

        # CCI & Williams
        snap.cci       = round(TechCalc.cci(df), 1)
        snap.williams_r= round(TechCalc.williams_r(df), 1)

        # Volume Delta
        delta_s, cvd_s, buy_pct = TechCalc.volume_delta(df)
        snap.delta     = round(float(delta_s.iloc[-1]), 1)
        snap.cvd       = round(float(cvd_s.iloc[-1]),   1)
        snap.buy_vol_pct = round(buy_pct, 3)

        # Market Regime
        snap.market_regime, _ = TechCalc.detect_regime(df)

        # Volatility
        snap.volatility, snap.vol_percentile = TechCalc.volatility_regime(df, symbol)

        # Overall Bias Score (-100 → +100)
        score = 0.0

        # RSI contribution (±25)
        if snap.rsi_14 >= 70:   score -= 20
        elif snap.rsi_14 >= 60: score += 10
        elif snap.rsi_14 <= 30: score += 20
        elif snap.rsi_14 <= 40: score -= 10

        # EMA trend (±20)
        if snap.ema_trend == "BULLISH":  score += 20
        elif snap.ema_trend == "BEARISH": score -= 20

        # MACD (±15)
        if snap.macd_cross == "BULL_CROSS":  score += 15
        elif snap.macd_cross == "BEAR_CROSS": score -= 15
        elif snap.macd_histogram > 0: score += 8
        elif snap.macd_histogram < 0: score -= 8

        # ADX direction (±15)
        if snap.adx >= 25:
            if snap.plus_di > snap.minus_di: score += 15
            else:                            score -= 15

        # VWAP (±10)
        if snap.vwap_position == "ABOVE":   score += 10
        elif snap.vwap_position == "BELOW": score -= 10

        # Volume Delta (±10)
        if snap.buy_vol_pct >= 0.65: score += 10
        elif snap.buy_vol_pct <= 0.35: score -= 10

        # Stochastic (±8)
        if snap.stoch_signal == "OVERSOLD":   score += 8
        elif snap.stoch_signal == "OVERBOUGHT": score -= 8

        snap.bias_score      = round(max(-100, min(100, score)), 1)
        snap.bias_confidence = round(abs(score) / 100, 3)

        if score >= 60:    snap.bias = SignalBias.STRONG_BUY
        elif score >= 25:  snap.bias = SignalBias.BUY
        elif score <= -60: snap.bias = SignalBias.STRONG_SELL
        elif score <= -25: snap.bias = SignalBias.SELL
        else:              snap.bias = SignalBias.NEUTRAL

        return snap

    # ─────────────────────────────────────────────────────────────────────────
    # STRUCTURE
    # ─────────────────────────────────────────────────────────────────────────

    def get_structure(
        self, symbol: str, timeframe: str = "H1",
        bars: int = 500, use_cache: bool = True
    ) -> Optional[StructureSnapshot]:
        """
        Gundua ICT/SMC market structure.
        """
        key = f"{symbol}_{timeframe}"

        if use_cache:
            with self._lock:
                cached = self._struct_cache.get(key)
            if cached:
                snap, ts = cached
                if time.time() - ts < self._ind_cache_ttl:
                    return snap

        df = self.get_ohlcv(symbol, timeframe, bars)
        if df is None or len(df) < MIN_BARS:
            return None

        pip_info = self._pip.get_pip_info(symbol)
        snap     = self._struct.get_snapshot(df, symbol, timeframe,
                                              pip_info.pip_size)

        with self._lock:
            self._struct_cache[key] = (snap, time.time())

        return snap

    # ─────────────────────────────────────────────────────────────────────────
    # SESSION
    # ─────────────────────────────────────────────────────────────────────────

    def get_session(self, dt: Optional[datetime] = None) -> SessionInfo:
        return self._session.get_session_info(dt)

    def is_kill_zone(self) -> Tuple[bool, str, float]:
        return self._session.is_kill_zone()

    # ─────────────────────────────────────────────────────────────────────────
    # FULL SNAPSHOT
    # ─────────────────────────────────────────────────────────────────────────

    def get_full_snapshot(
        self,
        symbol      : str,
        timeframe   : str  = "H1",
        bars        : int  = 500,
        include_struct: bool = True,
    ) -> FullSymbolSnapshot:
        """
        Pata snapshot kamili ya symbol — kila kitu pamoja.

        Hii ndiyo function kuu inayotumika na SIGNAL_ENGINE.
        """
        price  = self.get_price(symbol)
        ind    = self.get_indicators(symbol, timeframe, bars)
        struct = self.get_structure(symbol, timeframe, bars) if include_struct else None
        sess   = self.get_session()

        # Data quality score
        quality = 1.0
        if price is None:       quality -= 0.2
        if ind is None:         quality -= 0.4
        if struct is None:      quality -= 0.2
        if ind and ind.atr == 0: quality -= 0.1

        return FullSymbolSnapshot(
            symbol       = symbol,
            timestamp    = time.time(),
            live_price   = price,
            indicators   = ind,
            structure    = struct,
            session      = sess,
            data_quality = round(max(0.0, quality), 2),
            source       = "MT5_BRIDGE" if price else "YFINANCE_FALLBACK",
        )

    def get_multi_tf_snapshot(
        self,
        symbol      : str,
        timeframes  : List[str] = ["M15", "H1", "H4"],
        bars        : int = 500,
    ) -> Dict[str, FullSymbolSnapshot]:
        """
        Pata snapshots za timeframes nyingi kwa wakati mmoja.
        Inatumika na MTF_MANAGER na SIGNAL_ENGINE.
        """
        result: Dict[str, FullSymbolSnapshot] = {}
        for tf in timeframes:
            try:
                result[tf] = self.get_full_snapshot(symbol, tf, bars)
            except Exception as e:
                logger.error("Multi-TF error %s [%s]: %s", symbol, tf, e)
        return result

    def scan_symbols(
        self,
        symbols     : Optional[List[str]] = None,
        timeframe   : str   = "H1",
        min_score   : float = 25.0,
    ) -> List[Tuple[str, FullSymbolSnapshot]]:
        """
        Scan symbols zote na rudisha zile zenye bias kubwa.
        Inatumika na TRADE_EXECUTOR kwa scanning ya symbols.

        Returns: list ya (symbol, snapshot) sorted kwa |bias_score|
        """
        if symbols is None:
            if _CFG:
                try:
                    symbols = list(getattr(cfg, "ALL_SYMBOLS", {}).keys())
                except Exception:
                    symbols = []
            if not symbols:
                symbols = list(PipEngine._FALLBACK.keys())

        results: List[Tuple[str, FullSymbolSnapshot]] = []
        for sym in symbols:
            try:
                snap = self.get_full_snapshot(sym, timeframe)
                score = abs(snap.indicators.bias_score) if snap.indicators else 0
                if score >= min_score:
                    results.append((sym, snap))
            except Exception as e:
                logger.debug("Scan error %s: %s", sym, e)

        # Sort kwa |bias_score| descending
        results.sort(
            key=lambda x: abs(x[1].indicators.bias_score)
                          if x[1].indicators else 0,
            reverse=True,
        )
        return results

    # ─────────────────────────────────────────────────────────────────────────
    # UTILITY
    # ─────────────────────────────────────────────────────────────────────────

    def format_snapshot(self, snap: FullSymbolSnapshot) -> str:
        """Fomati snapshot kwa urahisi wa kusoma."""
        lines = [
            f"{'═'*60}",
            f"  📊 {snap.symbol} [{snap.indicators.timeframe if snap.indicators else '?'}]",
            f"{'─'*60}",
        ]

        if snap.live_price:
            lp = snap.live_price
            lines.append(
                f"  Price  : {lp.mid:.5f}  "
                f"spread={lp.spread_pips:.1f}p  [{lp.source}]"
            )

        if snap.indicators:
            ind = snap.indicators
            lines += [
                f"  ATR    : {ind.atr_pips:.1f} pips  ({ind.volatility.value})",
                f"  RSI    : {ind.rsi_14:.1f}  [{ind.rsi_signal}]",
                f"  MACD   : {ind.macd_histogram:+.5f}  [{ind.macd_cross}]",
                f"  EMA    : 20={ind.ema_20:.5f} 50={ind.ema_50:.5f}  [{ind.ema_trend}]",
                f"  ADX    : {ind.adx:.1f}  [{ind.adx_trend}]",
                f"  VWAP   : {ind.vwap:.5f}  [{ind.vwap_position}]",
                f"  CCI    : {ind.cci:.1f}  Williams: {ind.williams_r:.1f}",
                f"  Bias   : {ind.bias.value}  (score={ind.bias_score:+.0f})",
                f"  Regime : {ind.market_regime.value}",
            ]

        if snap.structure:
            st = snap.structure
            lines += [
                f"{'─'*60}",
                f"  BOS    : {st.last_bos or 'None'}  MSS: {st.last_mss or 'None'}",
                f"  Zone   : {st.price_zone}  OTE: {'✅' if st.in_ote else '❌'}",
                f"  DMR    : {st.dmr:.2f}  RVI: {st.rvi:.5f}",
                f"  S.Bias : {st.structure_bias} ({st.structure_score:+.0f})",
            ]
            if st.bpr_active:
                lines.append(
                    f"  BPR    : {st.bpr_low:.5f}–{st.bpr_high:.5f} 💎"
                )

        if snap.session:
            sess = snap.session
            kz   = f" 🎯{sess.kill_zone_name}" if sess.is_kill_zone else ""
            lines.append(
                f"  Session: {sess.name}{kz}  lot_mult={sess.lot_multiplier:.2f}"
            )

        lines += [
            f"{'─'*60}",
            f"  OVERALL: {snap.overall_bias}  quality={snap.data_quality:.0%}",
            f"{'═'*60}",
        ]
        return "\n".join(lines)


# =============================================================================
# SEHEMU 11 ║ GLOBAL INSTANCE
# =============================================================================

_engine: Optional[SymbolIntelligenceEngine] = None

def get_engine() -> SymbolIntelligenceEngine:
    """Pata au unda global SymbolIntelligenceEngine."""
    global _engine
    if _engine is None:
        _engine = SymbolIntelligenceEngine()
    return _engine

# Convenience shortcuts
PIP         = PipEngine()
SESSION     = SessionAnalyzer()
TECH        = TechCalc()
STRUCTURE   = StructureEngine(PIP)

def get_snapshot(symbol: str, timeframe: str = "H1") -> FullSymbolSnapshot:
    """Shorthand: pata snapshot kamili."""
    return get_engine().get_full_snapshot(symbol, timeframe)

def get_indicators(symbol: str, timeframe: str = "H1") -> Optional[IndicatorSnapshot]:
    return get_engine().get_indicators(symbol, timeframe)

def get_structure(symbol: str, timeframe: str = "H1") -> Optional[StructureSnapshot]:
    return get_engine().get_structure(symbol, timeframe)

def get_price(symbol: str) -> Optional[LivePrice]:
    return get_engine().get_price(symbol)

def get_atr(symbol: str, timeframe: str = "H1") -> float:
    ind = get_indicators(symbol, timeframe)
    return ind.atr if ind else 0.0

def get_atr_pips(symbol: str, timeframe: str = "H1") -> float:
    ind = get_indicators(symbol, timeframe)
    return ind.atr_pips if ind else 0.0

def is_kill_zone() -> Tuple[bool, str, float]:
    return SESSION.is_kill_zone()

def price_to_pips(symbol: str, dist: float) -> float:
    return PIP.price_to_pips(symbol, dist)

def pips_to_price(symbol: str, pips: float) -> float:
    return PIP.pips_to_price(symbol, pips)

def lot_for_risk(symbol: str, balance: float,
                 risk_pct: float, sl_pips: float) -> float:
    return PIP.lot_for_risk(symbol, balance, risk_pct, sl_pips)


# =============================================================================
# SEHEMU 12 ║ SELF-TEST
# =============================================================================

def _run_self_test() -> None:
    """Unit tests za SYMBOL_INFO.py."""
    import sys

    passed = 0
    failed = 0

    def check(name: str, cond: bool, info: str = "") -> None:
        nonlocal passed, failed
        if cond:
            passed += 1
            print(f"  ✅ {name}")
        else:
            failed += 1
            print(f"  ❌ {name}  {info}")

    print("=" * 60)
    print("  SYMBOL_INFO.py — Self Test")
    print("=" * 60)

    # ── Synthetic data ────────────────────────────────────────────────────────
    rng = np.random.default_rng(42)
    N   = 400
    p   = 2400.0 + np.cumsum(rng.standard_normal(N) * 2)
    time_idx = pd.date_range(
        end=pd.Timestamp.utcnow(), periods=N, freq="5min"
    )
    df = pd.DataFrame({
        "time"        : time_idx,
        "open"        : p + rng.standard_normal(N) * 0.5,
        "high"        : p + np.abs(rng.standard_normal(N)) * 3 + 1,
        "low"         : p - np.abs(rng.standard_normal(N)) * 3 - 1,
        "close"       : p + rng.standard_normal(N) * 0.5,
        "tick_volume" : rng.integers(50, 500, N),
        "spread"      : rng.integers(2, 10, N),
    })
    # Fix OHLC consistency
    df["high"]  = df[["open","high","close"]].max(axis=1) + 0.5
    df["low"]   = df[["open","low","close"]].min(axis=1)  - 0.5

    print("\n  ── PipEngine ──")
    pip = PipEngine()
    pi  = pip.get_pip_info("XAUUSDm")
    check("PipInfo XAUUSDm",   pi.pip_size == 0.1)
    check("PipInfo EURUSDm",   pip.pip_size("EURUSDm") == 0.0001)
    check("PipInfo USDJPYm",   pip.pip_size("USDJPYm") == 0.01)
    check("PipInfo V75",       pip.pip_size("Volatility 75 Index") == 0.01)
    check("price_to_pips",     abs(pip.price_to_pips("XAUUSDm", 1.0) - 10.0) < 0.1)
    check("pips_to_price",     abs(pip.pips_to_price("EURUSDm", 10) - 0.001) < 0.00001)
    check("lot_for_risk",      pip.lot_for_risk("XAUUSDm", 1000, 0.02, 150) >= 0.01)
    check("pnl BUY profit",    pip.pnl("XAUUSDm", 0.01, 2400, 2415, "BUY") > 0)
    check("pnl SELL profit",   pip.pnl("XAUUSDm", 0.01, 2400, 2385, "SELL") > 0)
    check("is_synthetic V75",  pip.is_synthetic("Volatility 75 Index"))
    check("not synthetic EUR",  not pip.is_synthetic("EURUSDm"))

    print("\n  ── TechCalc ──")
    tc   = TechCalc()
    atr  = tc.atr(df, 14).dropna()
    check("ATR not empty",     len(atr) > 0)
    check("ATR > 0",           float(atr.iloc[-1]) > 0)
    check("ATR value",         tc.atr_value(df) > 0)

    rsi  = tc.rsi(df["close"], 14).dropna()
    check("RSI range 0-100",   rsi.between(0, 100).all())
    check("RSI value",         0 < tc.rsi_value(df) < 100)

    ml, sl, ht = tc.macd(df["close"])
    check("MACD not empty",    len(ml.dropna()) > 0)
    check("MACD histogram",    len(ht.dropna()) > 0)

    e20 = tc.ema(df["close"], 20).dropna()
    check("EMA20 not empty",   len(e20) > 0)
    check("EMA20 > 0",         float(e20.iloc[-1]) > 0)

    bb_u, bb_m, bb_l = tc.bollinger(df["close"])
    check("BB upper >= lower", (bb_u.dropna() >= bb_l.dropna()).all())

    adx_s, pdi, ndi = tc.adx(df)
    check("ADX >= 0",          adx_s.dropna().ge(0).all())

    k_s, d_s = tc.stochastic(df)
    check("Stoch K 0-100",     k_s.dropna().between(0, 100).all())

    # Need time column for VWAP
    vw, u1, u2, l1, l2 = tc.vwap(df)
    check("VWAP not empty",    len(vw.dropna()) > 0)

    check("CCI float",         isinstance(tc.cci(df), float))
    check("Williams -100..0",  -100 <= tc.williams_r(df) <= 0)

    delta, cvd, buy_pct = tc.volume_delta(df)
    check("Delta not empty",   len(delta) > 0)
    check("Buy pct 0-1",       0.0 <= buy_pct <= 1.0)

    regime, conf = tc.detect_regime(df)
    check("Regime enum",       isinstance(regime, MarketRegime))
    check("Regime conf 0-1",   0.0 <= conf <= 1.0)

    vol_r, vol_p = tc.volatility_regime(df, "XAUUSDm")
    check("Volatility enum",   isinstance(vol_r, VolatilityRegime))
    check("Vol percentile",    0.0 <= vol_p <= 1.0)

    print("\n  ── StructureEngine ──")
    se = StructureEngine(pip)
    highs, lows = se.find_swings(df)
    check("Swings found",      len(highs) > 0 or len(lows) > 0)

    bos_dir, bos_lvl = se.detect_bos(df)
    check("BOS result",        bos_dir in ("UP","DOWN",None))

    mss_dir, _ = se.detect_mss(df)
    check("MSS result",        mss_dir in ("BULL","BEAR",None))

    bull_ob, bear_ob = se.find_order_blocks(df, pip_size=0.1)
    check("OB result",         bull_ob is None or isinstance(bull_ob, dict))

    bull_fvg, bear_fvg = se.find_fvg(df, pip_size=0.1)
    check("FVG result",        bull_fvg is None or isinstance(bull_fvg, dict))

    pd_z = se.premium_discount(df)
    check("P/D zones",         "premium_level" in pd_z)

    liq = se.find_liquidity_pools(df, pip_size=0.1)
    check("Liquidity pools",   "bsl" in liq)

    struct_snap = se.get_snapshot(df, "XAUUSDm", "M5", 0.1)
    check("StructureSnapshot", isinstance(struct_snap, StructureSnapshot))
    check("Struct bias set",   struct_snap.structure_bias in ("BULLISH","BEARISH","NEUTRAL"))

    print("\n  ── SessionAnalyzer ──")
    sa   = SessionAnalyzer()
    sess = sa.get_session_info()
    check("Session enum",      isinstance(sess.session, TradingSession))
    check("Lot multiplier > 0",sess.lot_multiplier >= 0)
    check("Priority 0-5",      0 <= sess.priority <= 5)

    kz, name, mult = sa.is_kill_zone()
    check("Kill zone bool",    isinstance(kz, bool))
    check("Kill zone name str",isinstance(name, str))

    print("\n  ── SymbolIntelligenceEngine ──")
    engine = SymbolIntelligenceEngine()

    # Push test bars into buffer
    for _, row in df.iterrows():
        engine._ohlcv.push_bar("XAUUSDm", "M5", {
            "time": str(row["time"]), "open": row["open"],
            "high": row["high"], "low": row["low"],
            "close": row["close"], "tick_volume": row["tick_volume"],
            "spread": row["spread"],
        })

    # Push test tick
    engine._prices.push_tick("XAUUSDm", 2400.5, 2400.8, 100)

    ind_snap = engine.get_indicators("XAUUSDm", "M5")
    check("Indicators not None",    ind_snap is not None)
    if ind_snap:
        check("Indicators ATR > 0",  ind_snap.atr > 0)
        check("Indicators RSI 0-100",0 < ind_snap.rsi_14 < 100)
        check("Indicators bias set", isinstance(ind_snap.bias, SignalBias))
        check("Bias score -100..100",-100 <= ind_snap.bias_score <= 100)

    struct_snap2 = engine.get_structure("XAUUSDm", "M5")
    check("Structure not None",    struct_snap2 is not None)

    full = engine.get_full_snapshot("XAUUSDm", "M5")
    check("Full snapshot",         isinstance(full, FullSymbolSnapshot))
    check("Full snapshot quality", 0.0 <= full.data_quality <= 1.0)
    check("Full overall bias",     full.overall_bias in (
        "STRONG_BUY","BUY","NEUTRAL","SELL","STRONG_SELL"
    ))
    if ind_snap:
        print(f"\n  Sample format:")
        print(engine.format_snapshot(full))

    # Global shortcuts test
    check("get_engine()",       get_engine() is not None)

    print("\n" + "─" * 60)
    print(f"  Tests: {passed+failed} | ✅ {passed} | ❌ {failed}")
    if failed == 0:
        print("  🎉 Tests ZOTE zimepita!")
    else:
        print(f"  ⚠️  Tests {failed} zimeshindwa")
    print("─" * 60 + "\n")


if __name__ == "__main__":
    import sys
    args = sys.argv[1:]

    if not args or args[0] == "test":
        _run_self_test()

    elif args[0] == "scan" and len(args) >= 2:
        tf  = args[2] if len(args) > 2 else "H1"
        eng = get_engine()
        syms = [args[1]]
        print(f"\nScanning {args[1]} [{tf}]...")
        snap = eng.get_full_snapshot(args[1], tf)
        print(eng.format_snapshot(snap))

    elif args[0] == "session":
        info = SESSION.get_session_info()
        print(f"\nSession: {info.name}")
        print(f"Kill Zone: {info.kill_zone_name or 'None'}")
        print(f"Lot Multiplier: {info.lot_multiplier}")
        print(f"Priority: {info.priority}/5")

    else:
        print("MATUMIZI:")
        print("  python SYMBOL_INFO.py test")
        print("  python SYMBOL_INFO.py scan XAUUSDm H1")
        print("  python SYMBOL_INFO.py session")
