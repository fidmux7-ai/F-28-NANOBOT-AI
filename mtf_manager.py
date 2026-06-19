#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
================================================================================
MTF_MANAGER.PY — NANOBOT AI MULTI-TIMEFRAME MANAGER v10.0
================================================================================
Toleo   : 10.0.0
Mwandishi: NanoBot AI Core Team

KAZI KAMA:
  Kusimamia timeframes zote 9:
    1MN  → Monthly   (Long Position Trading — miezi hadi mwaka)
    1W   → Weekly    (Swing/Long Trading — wiki hadi miezi)
    1D   → Daily     (Swing Trading — siku hadi wiki)
    4H   → 4-Hour    (Swing/Intraday — masaa 4-24)
    1H   → Hourly    (Intraday Trading — masaa 1-8)
    30M  → 30-Minute (Intraday — nusu saa hadi masaa machache)
    15M  → 15-Minute (Scalping/Intraday)
    5M   → 5-Minute  (Scalping)
    1M   → 1-Minute  (Scalping haraka sana)

TRADING STYLES:
  SCALPING      → 1M, 5M, 15M  — uchambuzi haraka wa sekunde/dakika
  INTRADAY      → 15M, 30M, 1H — uchambuzi wa masaa
  SWING         → 4H, 1D, 1W   — uchambuzi wa siku/wiki
  LONG_POSITION → 1D, 1W, 1MN  — uchambuzi wa miezi

FEATURES:
  ✓ Auto-detect trading style bora zaidi kwa kila symbol+timeframe
  ✓ HTF (Higher Timeframe) bias confirmation
  ✓ MTF confluence scoring kwa maamuzi bora
  ✓ Inaagiza data kutoka symbol_info.py
  ✓ Thread-safe scanning ya symbols zote 9 kwa wakati mmoja
  ✓ Kill zone + session filtering kwa kila style
  ✓ Confidence scoring kwa kila timeframe na style

MATUMIZI:
    >>> from mtf_manager import MTFManager
    >>> mgr = MTFManager()
    >>> result = mgr.analyse_symbol("XAUUSDm")
    >>> print(result.best_style)
    >>> signals = mgr.scan_all_symbols()
================================================================================
"""
from __future__ import annotations

import os, math, time, json, logging, threading, warnings
from datetime import datetime, timedelta
from typing import Dict, List, Tuple, Optional, Any, Union
from dataclasses import dataclass, field, asdict
from enum import Enum
from collections import deque, defaultdict

import numpy as np
import pandas as pd

# ── Imports kutoka NanoBot Engine ──────────────────────────────────────────────
try:
    from symbol_info import (
        SYMBOL_REGISTRY, ALL_SYMBOLS, SYMBOL_ALIASES,
        SymbolSpec, RealtimeQuote, TechnicalSnapshot,
        TechnicalCalculator, VolatilityAnalyzer, MarketRegimeDetector,
        SessionAnalyzer, LiquidityAnalyzer, PipLotEngine,
        YFinanceFetcher, CoinGeckoFetcher, AlphaVantageFetcher,
        DerivFetcher, CacheEngine, normalize_symbol_name,
        EPS, MIN_BARS, ATR_P, RSI_P,
    )
    _SYMINFO = True
except ImportError:
    _SYMINFO = False
    warnings.warn("symbol_info.py haipatikani — baadhi ya vipengele vitapungua", ImportWarning)

try:
    import yfinance as yf
    _YF = True
except ImportError:
    _YF = False

try:
    import websockets
    _WS = True
except ImportError:
    _WS = False

try:
    from scipy.signal import find_peaks
    _SCI = True
except ImportError:
    _SCI = False

# ── Logger ─────────────────────────────────────────────────────────────────────
logger = logging.getLogger("NanoBot_MTF")
if not logger.handlers:
    h = logging.StreamHandler()
    h.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s"))
    logger.addHandler(h)
logger.setLevel(logging.INFO)

EPS = 1e-10

# ==============================================================================
# SECTION 1: TIMEFRAME DEFINITIONS & CONSTANTS
# ==============================================================================

class Timeframe(Enum):
    """Timeframes zote 9 zinazotumika na NanoBot"""
    M1  = "M1"    # 1  Minute  — Scalping haraka
    M5  = "M5"    # 5  Minutes — Scalping
    M15 = "M15"   # 15 Minutes — Scalping/Intraday
    M30 = "M30"   # 30 Minutes — Intraday
    H1  = "H1"    # 1  Hour    — Intraday
    H4  = "H4"    # 4  Hours   — Swing/Intraday
    D1  = "D1"    # 1  Day     — Swing/Long
    W1  = "W1"    # 1  Week    — Swing/Long
    MN1 = "MN1"   # 1  Month   — Long Position

class TradingStyle(Enum):
    """Aina za trading zinazotambuliwa na MTF Manager"""
    SCALPING       = "SCALPING"        # 1M–15M: haraka, dakika hadi saa 1
    INTRADAY       = "INTRADAY"        # 15M–1H: masaa maalum ya soko
    SWING          = "SWING"           # 4H–1W: siku hadi wiki
    LONG_POSITION  = "LONG_POSITION"   # 1D–1MN: wiki hadi miezi
    NONE           = "NONE"            # Hakuna fursa nzuri

# Timeframes zinazohusiana na kila style
STYLE_TIMEFRAMES: Dict[TradingStyle, List[Timeframe]] = {
    TradingStyle.SCALPING:      [Timeframe.M1, Timeframe.M5, Timeframe.M15],
    TradingStyle.INTRADAY:      [Timeframe.M15, Timeframe.M30, Timeframe.H1],
    TradingStyle.SWING:         [Timeframe.H4, Timeframe.D1, Timeframe.W1],
    TradingStyle.LONG_POSITION: [Timeframe.D1, Timeframe.W1, Timeframe.MN1],
}

# Kwa kila timeframe, ni higher timeframes gani zinahitajika kwa confirmation
HTF_MAP: Dict[Timeframe, List[Timeframe]] = {
    Timeframe.M1:  [Timeframe.M15, Timeframe.H1, Timeframe.H4],
    Timeframe.M5:  [Timeframe.M30, Timeframe.H1, Timeframe.H4],
    Timeframe.M15: [Timeframe.H1,  Timeframe.H4, Timeframe.D1],
    Timeframe.M30: [Timeframe.H1,  Timeframe.H4, Timeframe.D1],
    Timeframe.H1:  [Timeframe.H4,  Timeframe.D1, Timeframe.W1],
    Timeframe.H4:  [Timeframe.D1,  Timeframe.W1, Timeframe.MN1],
    Timeframe.D1:  [Timeframe.W1,  Timeframe.MN1],
    Timeframe.W1:  [Timeframe.MN1],
    Timeframe.MN1: [],
}

# Jina la kawaida la yfinance interval kwa kila timeframe
YF_INTERVAL: Dict[Timeframe, str] = {
    Timeframe.M1:  "1m",
    Timeframe.M5:  "5m",
    Timeframe.M15: "15m",
    Timeframe.M30: "30m",
    Timeframe.H1:  "1h",
    Timeframe.H4:  "1h",   # yfinance haina 4h, tutatumia 1h na resample
    Timeframe.D1:  "1d",
    Timeframe.W1:  "1wk",
    Timeframe.MN1: "1mo",
}

YF_PERIOD: Dict[Timeframe, str] = {
    Timeframe.M1:  "7d",
    Timeframe.M5:  "60d",
    Timeframe.M15: "60d",
    Timeframe.M30: "60d",
    Timeframe.H1:  "730d",
    Timeframe.H4:  "730d",
    Timeframe.D1:  "5y",
    Timeframe.W1:  "10y",
    Timeframe.MN1: "max",
}

# Dakika za kila timeframe
TF_MINUTES: Dict[Timeframe, int] = {
    Timeframe.M1:   1,
    Timeframe.M5:   5,
    Timeframe.M15:  15,
    Timeframe.M30:  30,
    Timeframe.H1:   60,
    Timeframe.H4:   240,
    Timeframe.D1:   1440,
    Timeframe.W1:   10080,
    Timeframe.MN1:  43200,
}

# Maelezo ya kina kwa kila timeframe
TF_DESCRIPTION: Dict[Timeframe, str] = {
    Timeframe.M1:  "1-Minute (Scalping haraka — uchambuzi wa sekunde/dakika)",
    Timeframe.M5:  "5-Minute (Scalping — uchambuzi wa dakika 5-30)",
    Timeframe.M15: "15-Minute (Scalping/Intraday — dakika 15 hadi saa 2)",
    Timeframe.M30: "30-Minute (Intraday — saa 1-4)",
    Timeframe.H1:  "1-Hour (Intraday — saa 1-8)",
    Timeframe.H4:  "4-Hour (Swing/Intraday — saa 4-48)",
    Timeframe.D1:  "Daily (Swing Trading — siku 1-14)",
    Timeframe.W1:  "Weekly (Swing/Long — wiki 1-12)",
    Timeframe.MN1: "Monthly (Long Position — mwezi 1 hadi mwaka 2)",
}

# Kiwango cha chini cha ADX kwa kila style (trend filter)
MIN_ADX: Dict[TradingStyle, float] = {
    TradingStyle.SCALPING:      18.0,
    TradingStyle.INTRADAY:      20.0,
    TradingStyle.SWING:         22.0,
    TradingStyle.LONG_POSITION: 20.0,
}

# Kiwango cha chini cha confidence kwa kila style
MIN_CONFIDENCE: Dict[TradingStyle, float] = {
    TradingStyle.SCALPING:      0.55,
    TradingStyle.INTRADAY:      0.60,
    TradingStyle.SWING:         0.62,
    TradingStyle.LONG_POSITION: 0.60,
}

# ==============================================================================
# SECTION 2: DATA CLASSES
# ==============================================================================

@dataclass
class TimeframeBar:
    """Taarifa za msingi za bar moja katika timeframe"""
    timeframe:    Timeframe
    timestamp:    datetime
    open:         float
    high:         float
    low:          float
    close:        float
    volume:       float
    is_bullish:   bool    = False
    body_size:    float   = 0.0
    upper_wick:   float   = 0.0
    lower_wick:   float   = 0.0
    range_size:   float   = 0.0

@dataclass
class TimeframeAnalysis:
    """Uchambuzi kamili wa timeframe moja"""
    symbol:          str
    timeframe:       Timeframe
    timestamp:       datetime

    # Bei
    current_price:   float = 0.0
    open_price:      float = 0.0
    high_price:      float = 0.0
    low_price:       float = 0.0
    prev_close:      float = 0.0

    # Mwelekeo
    trend_direction: str   = "NEUTRAL"   # BULLISH / BEARISH / NEUTRAL
    trend_strength:  float = 0.0         # 0.0 – 1.0
    is_trending:     bool  = False
    ema_alignment:   str   = "MIXED"     # BULLISH / BEARISH / MIXED

    # Indicators
    rsi:             float = 50.0
    rsi_zone:        str   = "NEUTRAL"   # OVERSOLD / NEUTRAL / OVERBOUGHT
    macd_hist:       float = 0.0
    macd_bias:       str   = "NEUTRAL"
    adx:             float = 0.0
    plus_di:         float = 0.0
    minus_di:        float = 0.0
    atr:             float = 0.0
    atr_pct:         float = 0.0

    # EMAs
    ema8:            float = 0.0
    ema21:           float = 0.0
    ema50:           float = 0.0
    ema100:          float = 0.0
    ema200:          float = 0.0

    # Bollinger Bands
    bb_upper:        float = 0.0
    bb_mid:          float = 0.0
    bb_lower:        float = 0.0
    bb_width:        float = 0.0
    bb_position:     float = 0.5
    bb_squeeze:      bool  = False

    # VWAP
    vwap:            float = 0.0
    price_vs_vwap:   float = 0.0

    # Volatility
    hist_vol:        float = 0.0
    vol_regime:      str   = "normal"
    vol_expanding:   bool  = False

    # Structure
    swing_high:      float = 0.0
    swing_low:       float = 0.0
    market_structure:str   = "range"
    hh:              bool  = False
    hl:              bool  = False
    lh:              bool  = False
    ll:              bool  = False

    # Liquidity
    premium_discount: str  = "equilibrium"
    order_blocks_bull: List[Dict] = field(default_factory=list)
    order_blocks_bear: List[Dict] = field(default_factory=list)
    fvg_bull:          List[Dict] = field(default_factory=list)
    fvg_bear:          List[Dict] = field(default_factory=list)
    liq_above:         Optional[float] = None
    liq_below:         Optional[float] = None
    liquidity_score:   float = 0.5

    # Candle Patterns
    engulfing:       Optional[str] = None
    pin_bar:         Optional[str] = None
    doji:            Optional[str] = None

    # Pivot Points
    pivot:           float = 0.0
    r1:              float = 0.0; r2: float = 0.0; r3: float = 0.0
    s1:              float = 0.0; s2: float = 0.0; s3: float = 0.0

    # Ichimoku (kwa Swing/Long)
    ichimoku_bull:   bool  = False
    ichimoku_bear:   bool  = False
    price_above_cloud: bool = False

    # Fibonacci
    fib_levels:      Dict[str, float] = field(default_factory=dict)

    # Volume
    volume_ratio:    float = 1.0
    volume_spike:    bool  = False
    inst_flow:       float = 0.0

    # Price Action
    pa_score_buy:    float = 0.0
    pa_score_sell:   float = 0.0

    # Session
    session:         str   = "OFF_PEAK"
    kill_zone:       bool  = False
    kill_zone_name:  str   = ""

    # Trading Style inaofaa zaidi kwa timeframe hii
    suggested_style: TradingStyle = TradingStyle.NONE
    style_confidence: float = 0.0

    # HTF Bias (kutoka timeframes za juu)
    htf_bias:        str   = "NEUTRAL"   # BULLISH / BEARISH / NEUTRAL
    htf_confirmed:   bool  = False

    # Bars zilizochambuliwa
    bars_count:      int   = 0
    data_source:     str   = "unknown"
    error_msg:       str   = ""

@dataclass
class MTFStyleResult:
    """Matokeo ya uchambuzi wa trading style moja"""
    style:              TradingStyle
    primary_timeframe:  Timeframe
    confirm_timeframe:  Timeframe
    htf_timeframe:      Timeframe

    direction:          str   = "NEUTRAL"   # BUY / SELL / NEUTRAL
    confidence:         float = 0.0         # 0.0 – 1.0
    is_valid:           bool  = False

    # Vipengele vya scoring
    trend_score:        float = 0.0
    momentum_score:     float = 0.0
    structure_score:    float = 0.0
    liquidity_score:    float = 0.0
    session_score:      float = 0.0
    htf_score:          float = 0.0

    # Signal details
    entry_zone_hi:      float = 0.0
    entry_zone_lo:      float = 0.0
    suggested_sl_pips:  int   = 0
    suggested_rr:       float = 0.0
    lot_size_1k:        float = 0.01
    lot_size_5k:        float = 0.01

    # Reasons
    bull_reasons:       List[str] = field(default_factory=list)
    bear_reasons:       List[str] = field(default_factory=list)
    warnings:           List[str] = field(default_factory=list)

    # Uchambuzi wa kila timeframe
    primary_analysis:   Optional[TimeframeAnalysis] = None
    confirm_analysis:   Optional[TimeframeAnalysis] = None
    htf_analysis:       Optional[TimeframeAnalysis] = None
    timestamp:          datetime = field(default_factory=datetime.utcnow)

@dataclass
class MTFSymbolResult:
    """Matokeo kamili ya uchambuzi wa symbol moja — styles zote 4"""
    symbol:             str
    timestamp:          datetime

    # Matokeo ya kila style
    scalping:           Optional[MTFStyleResult] = None
    intraday:           Optional[MTFStyleResult] = None
    swing:              Optional[MTFStyleResult] = None
    long_position:      Optional[MTFStyleResult] = None

    # Jibu bora zaidi
    best_style:         TradingStyle = TradingStyle.NONE
    best_confidence:    float        = 0.0
    best_direction:     str          = "NEUTRAL"
    best_result:        Optional[MTFStyleResult] = None

    # Muhtasari wa symbols
    current_price:      float = 0.0
    dominant_trend:     str   = "NEUTRAL"
    market_regime:      str   = "neutral"
    session:            str   = "OFF_PEAK"
    kill_zone:          bool  = False
    is_tradeable:       bool  = False
    data_source:        str   = "unknown"
    errors:             List[str] = field(default_factory=list)


# ==============================================================================
# SECTION 3: MTF DATA FETCHER — Kupata data za kila timeframe
# ==============================================================================
class MTFDataFetcher:
    """Inasimamia kupata OHLCV data kwa timeframes zote 9"""

    RESAMPLE_MAP: Dict[str, str] = {
        "M1":"1min","M5":"5min","M15":"15min","M30":"30min",
        "H1":"1h","H4":"4h","D1":"1D","W1":"1W","MN1":"1ME",
    }

    def __init__(self):
        self._lock = threading.RLock()
        if _SYMINFO:
            self.cache   = CacheEngine()
            self.yf_f    = YFinanceFetcher()
            self.cg_f    = CoinGeckoFetcher()
            self.av_f    = AlphaVantageFetcher()
            self.deriv_f = DerivFetcher()
        else:
            self.cache = None

    def _ttl_for_tf(self, tf: Timeframe) -> int:
        """TTL ya cache kulingana na timeframe"""
        ttl_map = {
            Timeframe.M1:  10,
            Timeframe.M5:  30,
            Timeframe.M15: 60,
            Timeframe.M30: 120,
            Timeframe.H1:  300,
            Timeframe.H4:  900,
            Timeframe.D1:  3600,
            Timeframe.W1:  86400,
            Timeframe.MN1: 86400,
        }
        return ttl_map.get(tf, 300)

    def _resample_to_tf(self, df: pd.DataFrame, tf: Timeframe) -> pd.DataFrame:
        """Resample H1 data kwenda H4 au timeframes zingine"""
        rule = self.RESAMPLE_MAP.get(tf.value)
        if not rule or df.empty:
            return df
        try:
            df_r = df.resample(rule).agg({
                "open":   "first",
                "high":   "max",
                "low":    "min",
                "close":  "last",
                "volume": "sum",
            }).dropna()
            return df_r
        except Exception as e:
            logger.debug(f"Resample {tf.value}: {e}")
            return df

    def fetch_ohlcv(self, symbol: str, tf: Timeframe,
                    limit: int = 500) -> Optional[pd.DataFrame]:
        """Kupata data ya OHLCV kwa symbol na timeframe maalum"""
        if not _SYMINFO:
            return self._fetch_synthetic(symbol, tf, limit)

        cache_key = f"{symbol}_{tf.value}"
        ttl = self._ttl_for_tf(tf)

        # Angalia cache kwanza
        if self.cache:
            cached = self.cache.get("mtf_ohlcv", cache_key, ttl)
            if cached is not None and len(cached) >= MIN_BARS:
                return cached

        spec = SYMBOL_REGISTRY.get(symbol)
        if not spec:
            return None

        df = None

        # ── Synthetic (Deriv V75) ──────────────────────────────────────────────
        if spec.is_synthetic:
            gran_map = {
                Timeframe.M1:  60,    Timeframe.M5:  300,
                Timeframe.M15: 900,   Timeframe.M30: 1800,
                Timeframe.H1:  3600,  Timeframe.H4:  14400,
                Timeframe.D1:  86400, Timeframe.W1:  604800,
                Timeframe.MN1: 2592000,
            }
            gran = gran_map.get(tf, 3600)
            df = self.deriv_f.fetch_candles_sync(symbol, gran, limit)

        # ── Crypto ────────────────────────────────────────────────────────────
        elif spec.is_crypto:
            if tf in [Timeframe.M1, Timeframe.M5, Timeframe.M15, Timeframe.M30]:
                # yfinance kwa intraday crypto
                df = self._yf_fetch(symbol, tf, limit)
            else:
                df = self._yf_fetch(symbol, tf, limit)
                if df is None or df.empty:
                    df = self.cg_f.fetch_ohlcv(symbol, days=365)

        # ── Forex ─────────────────────────────────────────────────────────────
        elif spec.category == "forex":
            df = self._yf_fetch(symbol, tf, limit)
            if df is None or df.empty:
                base, quote = spec.base_currency, spec.quote_currency
                iv_map = {
                    Timeframe.M15:"15min", Timeframe.M30:"30min",
                    Timeframe.H1:"60min",  Timeframe.H4:"60min",
                    Timeframe.D1:"daily",
                }
                iv = iv_map.get(tf, "60min")
                df = self.av_f.fetch_fx_intraday(base, quote, iv)

        # ── Commodity / Index ──────────────────────────────────────────────────
        else:
            df = self._yf_fetch(symbol, tf, limit)

        # Resample H1→H4 kama lazima
        if df is not None and not df.empty and tf == Timeframe.H4:
            if df.index.freq and "h" in str(df.index.freq).lower():
                df = self._resample_to_tf(df, Timeframe.H4)

        # Ensure index ni DatetimeIndex
        if df is not None and not df.empty:
            if not isinstance(df.index, pd.DatetimeIndex):
                df.index = pd.to_datetime(df.index, utc=True)
            df = df.sort_index()
            if len(df) > limit:
                df = df.iloc[-limit:]
            # Hifadhi cache
            if self.cache:
                self.cache.set("mtf_ohlcv", cache_key, df)

        return df

    def _yf_fetch(self, symbol: str, tf: Timeframe,
                   limit: int = 500) -> Optional[pd.DataFrame]:
        """Kupata data kutoka yfinance"""
        if not _YF or not _SYMINFO:
            return None
        spec = SYMBOL_REGISTRY.get(symbol)
        if not spec or not spec.yf_ticker:
            return None
        try:
            interval = YF_INTERVAL.get(tf, "1h")
            period   = YF_PERIOD.get(tf, "730d")
            import warnings
            warnings.filterwarnings("ignore")
            df = yf.download(
                spec.yf_ticker, period=period, interval=interval,
                progress=False, auto_adjust=True,
            )
            if df is None or df.empty:
                return None
            df.columns = [str(c).lower().strip() for c in df.columns]
            df = df.rename(columns={"adj close": "close"})
            needed = [c for c in ["open","high","low","close","volume"] if c in df.columns]
            df = df[needed].dropna()
            if "volume" not in df.columns:
                df["volume"] = 0.0
            if len(df) > limit:
                df = df.iloc[-limit:]
            return df
        except Exception as e:
            logger.debug(f"YF fetch {symbol} {tf.value}: {e}")
            return None

    def _fetch_synthetic(self, symbol: str, tf: Timeframe,
                          limit: int = 300) -> pd.DataFrame:
        """Tengeneza data ya synthetic kwa majaribio"""
        rng = np.random.default_rng(hash(f"{symbol}{tf.value}") % 2**32)
        minutes = TF_MINUTES.get(tf, 60)
        sigma   = 0.001 * math.sqrt(minutes)
        prices  = [1000.0]
        for _ in range(limit * 4):
            prices.append(prices[-1] * math.exp(rng.normal(0, sigma)))
        ohlcv = []
        for i in range(0, len(prices) - 3, 4):
            ch = prices[i:i+4]
            ohlcv.append({
                "open":   ch[0], "high": max(ch),
                "low":    min(ch), "close": ch[-1],
                "volume": float(rng.integers(100, 10000)),
            })
        df = pd.DataFrame(ohlcv[-limit:])
        freq_str = f"{minutes}min" if minutes < 1440 else "1D"
        df.index = pd.date_range(
            end=datetime.utcnow(), periods=len(df), freq=freq_str
        )
        return df

    def fetch_all_timeframes(self, symbol: str,
                              timeframes: List[Timeframe],
                              limit: int = 500) -> Dict[Timeframe, Optional[pd.DataFrame]]:
        """Kupata data za timeframes zote kwa wakati mmoja (threads)"""
        results: Dict[Timeframe, Optional[pd.DataFrame]] = {}
        lock    = threading.Lock()

        def _run(tf: Timeframe):
            df = self.fetch_ohlcv(symbol, tf, limit)
            with lock:
                results[tf] = df

        threads = [threading.Thread(target=_run, args=(tf,), daemon=True)
                   for tf in timeframes]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=45)

        return results


# ==============================================================================
# SECTION 4: TIMEFRAME ANALYZER — Uchambuzi wa kila timeframe peke yake
# ==============================================================================
class TimeframeAnalyzer:
    """Inachambua dataframe moja na kutoa TimeframeAnalysis kamili"""

    def __init__(self):
        if _SYMINFO:
            self.tech   = TechnicalCalculator()
            self.vol_a  = VolatilityAnalyzer()
            self.reg_d  = MarketRegimeDetector()
            self.sess_a = SessionAnalyzer()
            self.liq_a  = LiquidityAnalyzer()
            self.pip_e  = PipLotEngine()

    def analyse(self, symbol: str, tf: Timeframe,
                 df: pd.DataFrame, limit: int = 300) -> TimeframeAnalysis:
        """Uchambuzi kamili wa timeframe moja"""
        result = TimeframeAnalysis(
            symbol=symbol, timeframe=tf, timestamp=datetime.utcnow(),
        )

        if df is None or len(df) < 30:
            result.error_msg = f"Data haitoshi: {len(df) if df is not None else 0} bars"
            return result

        if len(df) > limit:
            df = df.iloc[-limit:]

        close  = df["close"]
        high   = df["high"]
        low    = df["low"]
        volume = df.get("volume", pd.Series(np.zeros(len(df)), index=df.index))
        result.bars_count     = len(df)
        result.current_price  = float(close.iloc[-1])
        result.open_price     = float(df["open"].iloc[-1])
        result.high_price     = float(high.max())
        result.low_price      = float(low.min())
        result.prev_close     = float(close.iloc[-2]) if len(close) > 1 else result.current_price

        # ── RSI ────────────────────────────────────────────────────────────────
        if _SYMINFO:
            rsi_s = TechnicalCalculator.rsi(close)
        else:
            rsi_s = self._rsi_fallback(close)
        result.rsi = round(float(rsi_s.dropna().iloc[-1]) if not rsi_s.dropna().empty else 50.0, 2)
        if result.rsi < 30:
            result.rsi_zone = "OVERSOLD"
        elif result.rsi > 70:
            result.rsi_zone = "OVERBOUGHT"
        else:
            result.rsi_zone = "NEUTRAL"

        # ── MACD ──────────────────────────────────────────────────────────────
        if _SYMINFO:
            ml, ms, mh = TechnicalCalculator.macd(close)
        else:
            ml, ms, mh = self._macd_fallback(close)
        result.macd_hist = round(float(mh.iloc[-1]) if not mh.empty else 0.0, 8)
        result.macd_bias = "BULLISH" if result.macd_hist > 0 else "BEARISH"

        # ── ADX ───────────────────────────────────────────────────────────────
        if _SYMINFO and len(df) >= 14:
            adx_v, pdi_v, mdi_v = TechnicalCalculator.adx(df)
            result.adx      = round(float(adx_v.dropna().iloc[-1]) if not adx_v.dropna().empty else 0.0, 2)
            result.plus_di  = round(float(pdi_v.dropna().iloc[-1]) if not pdi_v.dropna().empty else 0.0, 2)
            result.minus_di = round(float(mdi_v.dropna().iloc[-1]) if not mdi_v.dropna().empty else 0.0, 2)
        result.is_trending = result.adx > 22

        # ── ATR ────────────────────────────────────────────────────────────────
        if _SYMINFO and len(df) >= 14:
            atr_v = TechnicalCalculator.atr(df)
            result.atr = round(float(atr_v.dropna().iloc[-1]) if not atr_v.dropna().empty else 0.0, 8)
        result.atr_pct = round(result.atr / (result.current_price + EPS) * 100, 4)

        # ── EMAs ──────────────────────────────────────────────────────────────
        def _ema(p: int) -> float:
            if _SYMINFO:
                s = TechnicalCalculator.ema(close, p)
            else:
                s = close.ewm(span=p, adjust=False).mean()
            return round(float(s.iloc[-1]) if not s.empty else result.current_price, 8)

        result.ema8   = _ema(8)
        result.ema21  = _ema(21)
        result.ema50  = _ema(50)
        result.ema100 = _ema(100) if len(close) >= 100 else result.ema50
        result.ema200 = _ema(200) if len(close) >= 200 else result.ema100

        # EMA alignment
        cp = result.current_price
        if cp > result.ema8 > result.ema21 > result.ema50:
            result.ema_alignment = "BULLISH"
        elif cp < result.ema8 < result.ema21 < result.ema50:
            result.ema_alignment = "BEARISH"
        else:
            result.ema_alignment = "MIXED"

        # ── Trend direction & strength ─────────────────────────────────────────
        if _SYMINFO:
            regime_obj, reg_conf = self.reg_d.detect(df, symbol)
            result.market_structure = regime_obj.value
        else:
            result.market_structure = "neutral"
            reg_conf = 0.3

        if result.ema_alignment == "BULLISH" and result.macd_bias == "BULLISH":
            result.trend_direction = "BULLISH"
            result.trend_strength  = round(min(1.0, result.adx / 50 + reg_conf * 0.3), 3)
        elif result.ema_alignment == "BEARISH" and result.macd_bias == "BEARISH":
            result.trend_direction = "BEARISH"
            result.trend_strength  = round(min(1.0, result.adx / 50 + reg_conf * 0.3), 3)
        else:
            result.trend_direction = "NEUTRAL"
            result.trend_strength  = round(reg_conf * 0.3, 3)

        # ── Bollinger Bands ────────────────────────────────────────────────────
        if _SYMINFO:
            bb_u, bb_m, bb_l = TechnicalCalculator.bollinger_bands(close)
        else:
            bb_m = close.rolling(20).mean()
            std  = close.rolling(20).std(ddof=0)
            bb_u = bb_m + 2 * std
            bb_l = bb_m - 2 * std
        result.bb_upper = round(float(bb_u.iloc[-1]), 8)
        result.bb_mid   = round(float(bb_m.iloc[-1]), 8)
        result.bb_lower = round(float(bb_l.iloc[-1]), 8)
        bb_range = result.bb_upper - result.bb_lower
        result.bb_width    = round(bb_range / (result.bb_mid + EPS), 4)
        result.bb_position = round((cp - result.bb_lower) / (bb_range + EPS), 4)
        # BB squeeze: width ndogo kuliko kawaida
        hist_bb_width = float((bb_u - bb_l).rolling(50).mean().iloc[-1]) if len(df) >= 50 else bb_range
        result.bb_squeeze = bb_range < hist_bb_width * 0.6

        # ── VWAP ──────────────────────────────────────────────────────────────
        try:
            if _SYMINFO:
                vwap_s, _, _ = TechnicalCalculator.vwap(df)
                result.vwap = round(float(vwap_s.iloc[-1]), 8)
            else:
                typical = (high + low + close) / 3
                vol_nonzero = volume.replace(0, 1)
                result.vwap = round(float((typical * vol_nonzero).cumsum().iloc[-1]
                                          / vol_nonzero.cumsum().iloc[-1]), 8)
            result.price_vs_vwap = round((cp - result.vwap) / (result.vwap + EPS) * 100, 4)
        except Exception:
            result.vwap = cp

        # ── Historical Volatility ──────────────────────────────────────────────
        if _SYMINFO:
            result.hist_vol = round(TechnicalCalculator.hist_volatility(close, 20), 3)
            vol_reg, _ = self.vol_a.classify(symbol, result.hist_vol)
            result.vol_regime = vol_reg.value
        else:
            rets = np.log(close / close.shift(1)).dropna()
            result.hist_vol = round(float(rets.std() * math.sqrt(252) * 100), 3)
            result.vol_regime = "normal"

        # Vol expanding?
        if len(close) >= 40:
            hv_short = float(np.log(close / close.shift(1)).dropna().iloc[-10:].std() * math.sqrt(252) * 100)
            hv_long  = float(np.log(close / close.shift(1)).dropna().iloc[-40:].std() * math.sqrt(252) * 100)
            result.vol_expanding = hv_short > hv_long * 1.15

        # ── Swing High/Low & Market Structure ──────────────────────────────────
        lb = min(10, len(df) // 5)
        if _SYMINFO:
            result.swing_high, result.swing_low = TechnicalCalculator.swing_high_low(df, lb)
            struct = TechnicalCalculator.market_structure(df, lb)
        else:
            result.swing_high = float(high.iloc[-lb*2:].max())
            result.swing_low  = float(low.iloc[-lb*2:].min())
            struct = {"HH":False,"HL":False,"LH":False,"LL":False,"structure":"range"}
        result.hh = struct.get("HH", False)
        result.hl = struct.get("HL", False)
        result.lh = struct.get("LH", False)
        result.ll = struct.get("LL", False)

        # Premium / Discount zone
        if _SYMINFO:
            result.premium_discount = self.liq_a.premium_discount_zone(
                cp, result.swing_high, result.swing_low)

        # ── Liquidity: Order Blocks & FVGs ─────────────────────────────────────
        if _SYMINFO:
            result.order_blocks_bull, result.order_blocks_bear = \
                self.liq_a.find_order_blocks(df)
            result.fvg_bull, result.fvg_bear = \
                self.liq_a.find_fair_value_gaps(df)
            result.liq_above, result.liq_below = \
                self.liq_a.detect_liquidity_sweeps(df)
            result.liquidity_score = self.liq_a.compute_liquidity_score(
                cp, result.order_blocks_bull, result.order_blocks_bear,
                result.fvg_bull, result.fvg_bear,
                result.liq_above, result.liq_below,
            )

        # ── Candle Patterns ────────────────────────────────────────────────────
        if _SYMINFO:
            pats = TechnicalCalculator.candle_patterns(df)
            result.engulfing = pats.get("engulfing")
            result.pin_bar   = pats.get("pin_bar")
            result.doji      = pats.get("doji")

        # ── Pivot Points ───────────────────────────────────────────────────────
        if _SYMINFO and len(df) >= 2:
            try:
                pivots = TechnicalCalculator.pivot_points(df)
                result.pivot = pivots.get("pp", 0.0)
                result.r1 = pivots.get("r1", 0.0); result.r2 = pivots.get("r2", 0.0)
                result.r3 = pivots.get("r3", 0.0); result.s1 = pivots.get("s1", 0.0)
                result.s2 = pivots.get("s2", 0.0); result.s3 = pivots.get("s3", 0.0)
            except Exception:
                pass

        # ── Ichimoku (kwa H4, D1, W1, MN1) ───────────────────────────────────
        if _SYMINFO and tf in [Timeframe.H4, Timeframe.D1, Timeframe.W1, Timeframe.MN1]:
            try:
                ichi = TechnicalCalculator.ichimoku(df)
                span_a = float(ichi["span_a"].dropna().iloc[-1]) if not ichi["span_a"].dropna().empty else cp
                span_b = float(ichi["span_b"].dropna().iloc[-1]) if not ichi["span_b"].dropna().empty else cp
                cloud_top    = max(span_a, span_b)
                cloud_bottom = min(span_a, span_b)
                result.price_above_cloud = cp > cloud_top
                tenkan = float(ichi["tenkan"].dropna().iloc[-1]) if not ichi["tenkan"].dropna().empty else cp
                kijun  = float(ichi["kijun"].dropna().iloc[-1])  if not ichi["kijun"].dropna().empty else cp
                result.ichimoku_bull = (cp > cloud_top and tenkan > kijun and span_a > span_b)
                result.ichimoku_bear = (cp < cloud_bottom and tenkan < kijun and span_a < span_b)
            except Exception:
                pass

        # ── Fibonacci ──────────────────────────────────────────────────────────
        if _SYMINFO and result.swing_high > result.swing_low:
            try:
                trend = "bullish" if result.trend_direction == "BULLISH" else "bearish"
                result.fib_levels = TechnicalCalculator.fibonacci_levels(
                    result.swing_high, result.swing_low, trend)
            except Exception:
                pass

        # ── Volume ────────────────────────────────────────────────────────────
        if volume.sum() > 0:
            avg_vol = float(volume.rolling(20).mean().iloc[-1])
            cur_vol = float(volume.iloc[-1])
            result.volume_ratio = round(cur_vol / (avg_vol + EPS), 3)
            result.volume_spike = result.volume_ratio > 2.0
        if _SYMINFO:
            result.inst_flow = round(TechnicalCalculator.institutional_flow(df), 3)

        # ── Session & Kill Zone ────────────────────────────────────────────────
        if _SYMINFO:
            sess_bias, sess_name = self.sess_a.session_bias(symbol)
            result.session = sess_name
            kz, kz_name    = self.sess_a.is_kill_zone()
            result.kill_zone      = kz
            result.kill_zone_name = kz_name

        # ── Price Action Score ─────────────────────────────────────────────────
        if _SYMINFO:
            result.pa_score_buy, result.pa_score_sell = TechnicalCalculator.price_action_score(
                df, rsi_s, mh, adx_v if _SYMINFO else pd.Series([result.adx]))

        return result

    # ── Fallback indicators (bila symbol_info) ─────────────────────────────────
    @staticmethod
    def _rsi_fallback(close: pd.Series, period: int = 14) -> pd.Series:
        delta = close.diff()
        gain  = delta.clip(lower=0).ewm(alpha=1/period, adjust=False).mean()
        loss  = (-delta).clip(lower=0).ewm(alpha=1/period, adjust=False).mean()
        rs    = gain / (loss + EPS)
        return 100 - 100 / (1 + rs)

    @staticmethod
    def _macd_fallback(close: pd.Series) -> Tuple[pd.Series, pd.Series, pd.Series]:
        ema_f  = close.ewm(span=12, adjust=False).mean()
        ema_s  = close.ewm(span=26, adjust=False).mean()
        line   = ema_f - ema_s
        signal = line.ewm(span=9, adjust=False).mean()
        return line, signal, line - signal


# ==============================================================================
# SECTION 5: TRADING STYLE CLASSIFIER — Kugundua style inayofaa zaidi
# ==============================================================================
class TradingStyleClassifier:
    """
    Inaamua ni trading style gani inafaa zaidi kwa symbol + timeframe maalum
    kulingana na:
      - Timeframe yenyewe
      - Nguvu ya trend
      - Volatility regime
      - Session / Kill zone
      - Confidence scores
    """

    # Vigezo vya kila style
    STYLE_PARAMS: Dict[TradingStyle, Dict] = {
        TradingStyle.SCALPING: {
            "min_adx":        15.0,
            "min_atr_pct":    0.05,
            "max_atr_pct":    2.0,
            "min_rsi_neutral":(35, 65),  # RSI ndani ya hizi inafanya kazi
            "ideal_sessions": ["ALL"],
            "kill_zone_bonus": 0.10,
            "vol_allowed":    ["extremely_low","low","normal","elevated","high"],
            "description":    "Haraka – dakika 1-15, spread lazima iwe ndogo",
        },
        TradingStyle.INTRADAY: {
            "min_adx":        18.0,
            "min_atr_pct":    0.08,
            "max_atr_pct":    3.0,
            "min_rsi_neutral":(30, 70),
            "ideal_sessions": ["LONDON","NEW_YORK","OVERLAP"],
            "kill_zone_bonus": 0.15,
            "vol_allowed":    ["low","normal","elevated","high"],
            "description":    "Masaa – saa 1-8, bora wakati wa session kubwa",
        },
        TradingStyle.SWING: {
            "min_adx":        20.0,
            "min_atr_pct":    0.5,
            "max_atr_pct":    10.0,
            "min_rsi_neutral":(25, 75),
            "ideal_sessions": ["ALL"],
            "kill_zone_bonus": 0.05,
            "vol_allowed":    ["normal","elevated","high","extreme"],
            "description":    "Siku – siku 1-14, trend inabidi iwe wazi",
        },
        TradingStyle.LONG_POSITION: {
            "min_adx":        18.0,
            "min_atr_pct":    1.0,
            "max_atr_pct":    50.0,
            "min_rsi_neutral":(20, 80),
            "ideal_sessions": ["ALL"],
            "kill_zone_bonus": 0.0,
            "vol_allowed":    ["normal","elevated","high","extreme"],
            "description":    "Muda mrefu – wiki hadi miezi, macro trend",
        },
    }

    def classify_for_timeframe(self, tf: Timeframe) -> List[TradingStyle]:
        """Ni styles zipi zinazofaa kwa timeframe hii?"""
        compatible: List[TradingStyle] = []
        for style, tfs in STYLE_TIMEFRAMES.items():
            if tf in tfs:
                compatible.append(style)
        return compatible

    def score_style(self, style: TradingStyle,
                     primary: TimeframeAnalysis,
                     confirm: Optional[TimeframeAnalysis] = None,
                     htf: Optional[TimeframeAnalysis] = None) -> Tuple[float, str, List[str], List[str]]:
        """
        Toa score ya 0.0-1.0 kwa style maalum kulingana na uchambuzi wa timeframes
        Returns: (score, direction, bull_reasons, bear_reasons)
        """
        params = self.STYLE_PARAMS.get(style, {})
        bull_pts = 0.0; bear_pts = 0.0
        total_pts = 0.0
        bull_reasons: List[str] = []
        bear_reasons: List[str] = []
        warnings_list: List[str] = []

        # ── 1. Trend Direction (30 pts) ─────────────────────────────────────
        total_pts += 30
        if primary.trend_direction == "BULLISH":
            bull_pts += 30; bull_reasons.append(f"Trend: BULLISH (ADX={primary.adx:.1f})")
        elif primary.trend_direction == "BEARISH":
            bear_pts += 30; bear_reasons.append(f"Trend: BEARISH (ADX={primary.adx:.1f})")
        else:
            bull_pts += 10; bear_pts += 10
            warnings_list.append("Trend ni NEUTRAL — hatari ya fakeout")

        # ── 2. EMA Alignment (20 pts) ───────────────────────────────────────
        total_pts += 20
        if primary.ema_alignment == "BULLISH":
            bull_pts += 20; bull_reasons.append("EMA alignment: BULLISH (EMA8>21>50)")
        elif primary.ema_alignment == "BEARISH":
            bear_pts += 20; bear_reasons.append("EMA alignment: BEARISH (EMA8<21<50)")
        else:
            bull_pts += 5; bear_pts += 5

        # ── 3. RSI Zone (15 pts) ─────────────────────────────────────────────
        total_pts += 15
        rsi_lo, rsi_hi = params.get("min_rsi_neutral", (30, 70))
        if primary.rsi < 30:
            bull_pts += 15; bull_reasons.append(f"RSI Oversold ({primary.rsi:.1f}) — rebound expected")
        elif primary.rsi > 70:
            bear_pts += 15; bear_reasons.append(f"RSI Overbought ({primary.rsi:.1f}) — reversal risk")
        elif rsi_lo <= primary.rsi <= rsi_hi:
            if primary.trend_direction == "BULLISH":
                bull_pts += 10
            elif primary.trend_direction == "BEARISH":
                bear_pts += 10

        # ── 4. MACD Bias (10 pts) ────────────────────────────────────────────
        total_pts += 10
        if primary.macd_bias == "BULLISH":
            bull_pts += 10; bull_reasons.append("MACD histogram bullish")
        else:
            bear_pts += 10; bear_reasons.append("MACD histogram bearish")

        # ── 5. Structure & Price Action (15 pts) ─────────────────────────────
        total_pts += 15
        pa_pts = 0.0
        if primary.engulfing == "bull_engulf":
            bull_pts += 8; bull_reasons.append("Bullish Engulfing candle")
            pa_pts += 8
        elif primary.engulfing == "bear_engulf":
            bear_pts += 8; bear_reasons.append("Bearish Engulfing candle")
            pa_pts += 8
        if primary.pin_bar == "bull_pin":
            bull_pts += 7; bull_reasons.append("Bullish Pin Bar")
            pa_pts += 7
        elif primary.pin_bar == "bear_pin":
            bear_pts += 7; bear_reasons.append("Bearish Pin Bar")
            pa_pts += 7
        if pa_pts == 0:
            if primary.hh and primary.hl:
                bull_pts += 10; bull_reasons.append("Structure: HH+HL (bullish)")
            elif primary.lh and primary.ll:
                bear_pts += 10; bear_reasons.append("Structure: LH+LL (bearish)")

        # ── 6. Liquidity (10 pts) ────────────────────────────────────────────
        total_pts += 10
        if primary.order_blocks_bull and primary.trend_direction == "BULLISH":
            bull_pts += 7; bull_reasons.append(f"OB Bullish ({len(primary.order_blocks_bull)} blocks)")
        if primary.order_blocks_bear and primary.trend_direction == "BEARISH":
            bear_pts += 7; bear_reasons.append(f"OB Bearish ({len(primary.order_blocks_bear)} blocks)")
        if primary.fvg_bull:
            bull_pts += 3; bull_reasons.append(f"FVG Bullish gap ({len(primary.fvg_bull)})")
        if primary.fvg_bear:
            bear_pts += 3; bear_reasons.append(f"FVG Bearish gap ({len(primary.fvg_bear)})")

        # Premium/Discount
        if primary.premium_discount == "discount" and primary.trend_direction == "BULLISH":
            bull_pts += 5; bull_reasons.append("Bei ipo Discount zone — BUY bora")
        elif primary.premium_discount == "premium" and primary.trend_direction == "BEARISH":
            bear_pts += 5; bear_reasons.append("Bei ipo Premium zone — SELL bora")

        # ── 7. HTF Confirmation (20 pts extra) ──────────────────────────────
        if htf:
            total_pts += 20
            if htf.trend_direction == "BULLISH":
                bull_pts += 20; bull_reasons.append(f"HTF ({htf.timeframe.value}) bias: BULLISH")
            elif htf.trend_direction == "BEARISH":
                bear_pts += 20; bear_reasons.append(f"HTF ({htf.timeframe.value}) bias: BEARISH")
            else:
                bull_pts += 5; bear_pts += 5
                warnings_list.append(f"HTF ({htf.timeframe.value}) ni NEUTRAL")

        # ── 8. Confirm Timeframe (10 pts extra) ──────────────────────────────
        if confirm:
            total_pts += 10
            if confirm.trend_direction == primary.trend_direction and primary.trend_direction != "NEUTRAL":
                bull_pts += 10 if confirm.trend_direction == "BULLISH" else 0
                bear_pts += 10 if confirm.trend_direction == "BEARISH" else 0
                bull_reasons.append(f"Confirm TF ({confirm.timeframe.value}) inaungana") \
                    if confirm.trend_direction == "BULLISH" else \
                    bear_reasons.append(f"Confirm TF ({confirm.timeframe.value}) inaungana")

        # ── 9. Kill Zone Bonus ────────────────────────────────────────────────
        kz_bonus = params.get("kill_zone_bonus", 0.0)
        if primary.kill_zone and kz_bonus > 0:
            bonus_pts = kz_bonus * total_pts
            bull_pts += bonus_pts if primary.trend_direction == "BULLISH" else 0
            bear_pts += bonus_pts if primary.trend_direction == "BEARISH" else 0
            bull_reasons.append(f"Kill Zone aktif: {primary.kill_zone_name}") \
                if primary.trend_direction == "BULLISH" else \
                bear_reasons.append(f"Kill Zone aktif: {primary.kill_zone_name}")

        # ── 10. Volume Spike Bonus ────────────────────────────────────────────
        if primary.volume_spike:
            if primary.trend_direction == "BULLISH":
                bull_pts += 5; bull_reasons.append("Volume spike — nguvu ya institutional")
            elif primary.trend_direction == "BEARISH":
                bear_pts += 5; bear_reasons.append("Volume spike — nguvu ya institutional")

        # ── Ichimoku (kwa Swing/Long) ─────────────────────────────────────────
        if style in [TradingStyle.SWING, TradingStyle.LONG_POSITION]:
            if primary.ichimoku_bull:
                bull_pts += 8; bull_reasons.append("Ichimoku: Bei juu ya cloud — BULLISH")
            elif primary.ichimoku_bear:
                bear_pts += 8; bear_reasons.append("Ichimoku: Bei chini ya cloud — BEARISH")

        # ── ADX Filter ────────────────────────────────────────────────────────
        min_adx = params.get("min_adx", 18.0)
        if primary.adx < min_adx:
            # Punguza score kwa 30% kama trend ni dhaifu
            bull_pts *= 0.7
            bear_pts *= 0.7
            warnings_list.append(f"ADX={primary.adx:.1f} < {min_adx} — trend dhaifu")

        # ── Volatility Filter ──────────────────────────────────────────────────
        vol_allowed = params.get("vol_allowed", [])
        if primary.vol_regime not in vol_allowed:
            bull_pts *= 0.5
            bear_pts *= 0.5
            warnings_list.append(f"Vol regime '{primary.vol_regime}' si bora kwa {style.value}")

        # ── Final Score ───────────────────────────────────────────────────────
        if total_pts == 0:
            return 0.0, "NEUTRAL", [], []

        raw_bull = bull_pts / total_pts
        raw_bear = bear_pts / total_pts

        if raw_bull > raw_bear and raw_bull > 0.5:
            direction = "BUY"
            score     = round(min(1.0, raw_bull), 4)
        elif raw_bear > raw_bull and raw_bear > 0.5:
            direction = "SELL"
            score     = round(min(1.0, raw_bear), 4)
        else:
            direction = "NEUTRAL"
            score     = round(max(raw_bull, raw_bear) * 0.6, 4)

        return score, direction, bull_reasons, bear_reasons


# ==============================================================================
# SECTION 6: MTF STYLE ENGINE — Kujenga MTFStyleResult kwa kila style
# ==============================================================================
class MTFStyleEngine:
    """
    Kwa kila trading style, inachagua timeframes sahihi,
    inafanya uchambuzi wa kila TF, na kujenga MTFStyleResult kamili.
    """

    # Timeframes zinazotumiwa kwa kila style
    # (primary TF, confirmation TF, HTF)
    STYLE_TF_CONFIG: Dict[TradingStyle, Tuple[Timeframe, Timeframe, Timeframe]] = {
        TradingStyle.SCALPING:      (Timeframe.M5,  Timeframe.M15, Timeframe.H1),
        TradingStyle.INTRADAY:      (Timeframe.M30, Timeframe.H1,  Timeframe.H4),
        TradingStyle.SWING:         (Timeframe.H4,  Timeframe.D1,  Timeframe.W1),
        TradingStyle.LONG_POSITION: (Timeframe.D1,  Timeframe.W1,  Timeframe.MN1),
    }

    def __init__(self, fetcher: MTFDataFetcher, tf_analyzer: TimeframeAnalyzer):
        self.fetcher     = fetcher
        self.tf_analyzer = tf_analyzer
        self.classifier  = TradingStyleClassifier()
        if _SYMINFO:
            self.pip_engine = PipLotEngine()

    def build_style_result(self, symbol: str,
                            style: TradingStyle,
                            all_tf_data: Dict[Timeframe, Optional[pd.DataFrame]],
                            all_tf_analysis: Dict[Timeframe, Optional[TimeframeAnalysis]]) -> MTFStyleResult:
        """Jenga MTFStyleResult kamili kwa style moja"""

        primary_tf, confirm_tf, htf_tf = self.STYLE_TF_CONFIG[style]

        primary = all_tf_analysis.get(primary_tf)
        confirm = all_tf_analysis.get(confirm_tf)
        htf     = all_tf_analysis.get(htf_tf)

        result = MTFStyleResult(
            style=style,
            primary_timeframe=primary_tf,
            confirm_timeframe=confirm_tf,
            htf_timeframe=htf_tf,
            primary_analysis=primary,
            confirm_analysis=confirm,
            htf_analysis=htf,
        )

        if primary is None or primary.bars_count < 30:
            result.warnings.append(f"Data ya {primary_tf.value} haitoshi")
            return result

        # ── Score kupitia classifier ──────────────────────────────────────────
        score, direction, bull_r, bear_r = self.classifier.score_style(
            style, primary, confirm, htf)

        result.confidence     = score
        result.direction      = direction
        result.bull_reasons   = bull_r
        result.bear_reasons   = bear_r
        result.is_valid       = (score >= MIN_CONFIDENCE[style]
                                  and direction != "NEUTRAL"
                                  and primary.adx >= MIN_ADX[style])

        # ── Component scores ──────────────────────────────────────────────────
        result.trend_score     = round(primary.trend_strength, 3)
        result.momentum_score  = round(abs(primary.rsi - 50) / 50, 3)
        result.structure_score = round(primary.liquidity_score, 3)
        result.liquidity_score = round(primary.liquidity_score, 3)
        result.session_score   = 1.0 if primary.kill_zone else 0.5
        result.htf_score       = round(htf.trend_strength, 3) if htf else 0.0

        # ── Entry Zone ────────────────────────────────────────────────────────
        cp  = primary.current_price
        atr = primary.atr if primary.atr > 0 else cp * 0.001
        result.entry_zone_hi = round(cp + atr * 0.3, 8)
        result.entry_zone_lo = round(cp - atr * 0.3, 8)

        # ── SL/TP Pips per style ──────────────────────────────────────────────
        style_sl_pips = {
            TradingStyle.SCALPING:      20,
            TradingStyle.INTRADAY:      60,
            TradingStyle.SWING:         150,
            TradingStyle.LONG_POSITION: 300,
        }
        spec = SYMBOL_REGISTRY.get(symbol) if _SYMINFO else None
        default_sl = spec.default_sl_pips if spec else style_sl_pips[style]
        result.suggested_sl_pips = style_sl_pips.get(style, default_sl)
        result.suggested_rr      = 2.0

        # ── Lot Sizes ─────────────────────────────────────────────────────────
        if _SYMINFO:
            vol_s = primary.vol_regime
            vs = {"extremely_low":0.1,"low":0.3,"normal":0.5,"elevated":0.7,"high":0.8,"extreme":0.9}
            vol_score = vs.get(vol_s, 0.5)
            result.lot_size_1k = self.pip_engine.ai_dynamic_lot(
                symbol, 1000.0, score, vol_score)
            result.lot_size_5k = self.pip_engine.ai_dynamic_lot(
                symbol, 5000.0, score, vol_score)

        return result

    def build_all_styles(self, symbol: str,
                          all_tf_data: Dict[Timeframe, Optional[pd.DataFrame]],
                          all_tf_analysis: Dict[Timeframe, Optional[TimeframeAnalysis]]
                          ) -> Dict[TradingStyle, MTFStyleResult]:
        """Jenga MTFStyleResult kwa styles zote 4"""
        return {
            style: self.build_style_result(symbol, style, all_tf_data, all_tf_analysis)
            for style in TradingStyle
            if style != TradingStyle.NONE
        }

# ==============================================================================
# SECTION 7: HTF BIAS ENGINE — Kukagua bias kutoka timeframes za juu
# ==============================================================================
class HTFBiasEngine:
    """
    Inachambua timeframes za juu (HTF) na kutoa bias (BULLISH/BEARISH/NEUTRAL)
    ambayo inasaidia kufanya maamuzi sahihi kwenye TF ndogo.
    """

    def get_htf_bias(self, tf_analyses: Dict[Timeframe, Optional[TimeframeAnalysis]],
                      primary_tf: Timeframe) -> Tuple[str, float, List[str]]:
        """
        Angalia HTF timeframes zinazohusiana na primary_tf.
        Returns: (bias_direction, confidence, reasons)
        """
        htf_tfs = HTF_MAP.get(primary_tf, [])
        bull_votes = 0; bear_votes = 0; total = 0
        reasons: List[str] = []

        for htf_tf in htf_tfs:
            ana = tf_analyses.get(htf_tf)
            if ana is None or ana.bars_count < 20:
                continue
            total += 1
            w = 1.0  # weight sawa kwa TF zote (unaweza kuongeza weights)
            if ana.trend_direction == "BULLISH":
                bull_votes += w
                reasons.append(f"{htf_tf.value}: BULLISH (ADX={ana.adx:.0f})")
            elif ana.trend_direction == "BEARISH":
                bear_votes += w
                reasons.append(f"{htf_tf.value}: BEARISH (ADX={ana.adx:.0f})")
            else:
                reasons.append(f"{htf_tf.value}: NEUTRAL")

        if total == 0:
            return "NEUTRAL", 0.3, ["HTF data haipatikani"]

        bull_pct = bull_votes / total
        bear_pct = bear_votes / total

        if bull_pct >= 0.67:
            return "BULLISH", round(bull_pct, 3), reasons
        elif bear_pct >= 0.67:
            return "BEARISH", round(bear_pct, 3), reasons
        elif bull_pct > bear_pct:
            return "WEAK_BULL", round(bull_pct, 3), reasons
        elif bear_pct > bull_pct:
            return "WEAK_BEAR", round(bear_pct, 3), reasons
        return "NEUTRAL", 0.3, reasons

    def apply_htf_bias(self, analyses: Dict[Timeframe, Optional[TimeframeAnalysis]]) -> None:
        """Weka HTF bias kwenye kila TimeframeAnalysis"""
        for tf, ana in analyses.items():
            if ana is None:
                continue
            bias, conf, reasons = self.get_htf_bias(analyses, tf)
            ana.htf_bias      = bias
            ana.htf_confirmed = (bias in ["BULLISH","BEARISH"] and conf >= 0.6)

# ==============================================================================
# SECTION 8: CONFLUENCE SCORER — Kupima nguvu ya ishara
# ==============================================================================
class MTFConfluenceScorer:
    """
    Inahesabu confluence score ya ishara kwa kutumia timeframes nyingi.
    Confluence ya juu inamaanisha ishara ni ya kuamini zaidi.
    """

    def score(self, style_result: MTFStyleResult) -> float:
        """
        Confluence score 0.0 – 1.0 kulingana na:
          - Trend + EMA alignment
          - Momentum (RSI + MACD)
          - Structure (Pivots, OBs, FVGs)
          - Liquidity (Kill zone, session)
          - HTF confirmation
          - Volume confirmation
        """
        if not style_result.is_valid:
            return 0.0

        total = 0.0; weights = 0.0

        def _add(score: float, weight: float, label: str = ""):
            nonlocal total, weights
            total   += score * weight
            weights += weight

        primary = style_result.primary_analysis
        confirm = style_result.confirm_analysis
        htf     = style_result.htf_analysis

        if primary is None:
            return 0.0

        # 1. Trend (25%)
        _add(primary.trend_strength, 0.25, "trend")

        # 2. Momentum RSI (10%)
        rsi_score = 0.5
        if primary.direction == "BUY" and primary.rsi < 50:
            rsi_score = (50 - primary.rsi) / 50
        elif primary.direction == "SELL" and primary.rsi > 50:
            rsi_score = (primary.rsi - 50) / 50
        _add(rsi_score, 0.10, "rsi")

        # 3. MACD (5%)
        macd_score = 1.0 if (
            (style_result.direction == "BUY"  and primary.macd_bias == "BULLISH") or
            (style_result.direction == "SELL" and primary.macd_bias == "BEARISH")
        ) else 0.0
        _add(macd_score, 0.05, "macd")

        # 4. Liquidity (15%)
        _add(primary.liquidity_score, 0.15, "liquidity")

        # 5. Structure (15%)
        struct_score = 0.5
        if style_result.direction == "BUY"  and primary.hh and primary.hl:
            struct_score = 1.0
        elif style_result.direction == "SELL" and primary.lh and primary.ll:
            struct_score = 1.0
        _add(struct_score, 0.15, "structure")

        # 6. Kill Zone (10%)
        _add(1.0 if primary.kill_zone else 0.3, 0.10, "kill_zone")

        # 7. HTF Confirmation (15%)
        if htf:
            htf_score = 0.0
            if htf.trend_direction == "BULLISH" and style_result.direction == "BUY":
                htf_score = 1.0
            elif htf.trend_direction == "BEARISH" and style_result.direction == "SELL":
                htf_score = 1.0
            elif htf.trend_direction == "NEUTRAL":
                htf_score = 0.4
            _add(htf_score, 0.15, "htf")
        else:
            _add(0.3, 0.15, "htf_missing")

        # 8. Confirm TF (5%)
        if confirm:
            c_score = 1.0 if confirm.trend_direction == primary.trend_direction else 0.2
            _add(c_score, 0.05, "confirm")

        final = total / (weights + EPS)
        return round(min(1.0, final), 4)

    def interpret(self, score: float) -> str:
        """Tafsiri ya score kwa maneno"""
        if score >= 0.80:   return "STRONG — Ishara nzuri sana, ingia sasa"
        elif score >= 0.65: return "MODERATE — Ishara nzuri, angalia entry"
        elif score >= 0.50: return "WEAK — Ishara dhaifu, subiri zaidi"
        else:               return "INVALID — Usiingie, hatari kubwa"


# ==============================================================================
# SECTION 9: MTF MANAGER — Kitengo kikuu cha usimamizi
# ==============================================================================
class MTFManager:
    """
    Kitengo kikuu cha MTF Management System.
    Kinasimamia uchambuzi wa symbols zote 9 kwa timeframes zote 9,
    na kutoa matokeo kamili ya trading style inayofaa zaidi.

    MATUMIZI:
        mgr = MTFManager()
        result = mgr.analyse_symbol("XAUUSDm")
        print(result.best_style)
        print(result.best_confidence)

        # Scan symbols zote
        all_results = mgr.scan_all_symbols()
    """

    ALL_TIMEFRAMES: List[Timeframe] = list(Timeframe)

    def __init__(self, symbols: Optional[List[str]] = None):
        self.symbols    = symbols or (ALL_SYMBOLS if _SYMINFO else
                                       ["XAUUSDm","BTCUSDm","EURUSDm"])
        self.fetcher    = MTFDataFetcher()
        self.tf_analyzer= TimeframeAnalyzer()
        self.style_engine = MTFStyleEngine(self.fetcher, self.tf_analyzer)
        self.htf_engine = HTFBiasEngine()
        self.confluence = MTFConfluenceScorer()
        self._lock      = threading.RLock()
        self._last_scan: Dict[str, MTFSymbolResult] = {}
        logger.info(f"MTFManager initialized — {len(self.symbols)} symbols")

    def analyse_symbol(self, symbol: str,
                        timeframes: Optional[List[Timeframe]] = None,
                        limit: int = 500) -> MTFSymbolResult:
        """
        Uchambuzi kamili wa symbol moja kwa timeframes zote na styles zote 4.
        Returns MTFSymbolResult na jibu bora zaidi (best_style).
        """
        canon = normalize_symbol_name(symbol) if _SYMINFO else symbol
        if not canon:
            logger.error(f"Symbol haijulikani: {symbol}")
            return MTFSymbolResult(symbol=symbol, timestamp=datetime.utcnow(),
                                    errors=[f"Symbol haijulikani: {symbol}"])

        tfs = timeframes or self.ALL_TIMEFRAMES
        result = MTFSymbolResult(symbol=canon, timestamp=datetime.utcnow())
        errors: List[str] = []

        # ── 1. Pata data za timeframes zote ──────────────────────────────────
        logger.info(f"Fetching {len(tfs)} timeframes for {canon}...")
        tf_data = self.fetcher.fetch_all_timeframes(canon, tfs, limit)

        # ── 2. Chambua kila timeframe ─────────────────────────────────────────
        tf_analyses: Dict[Timeframe, Optional[TimeframeAnalysis]] = {}
        for tf in tfs:
            df = tf_data.get(tf)
            if df is not None and len(df) >= 30:
                try:
                    ana = self.tf_analyzer.analyse(canon, tf, df, limit)
                    tf_analyses[tf] = ana
                except Exception as e:
                    errors.append(f"{tf.value} analysis error: {e}")
                    tf_analyses[tf] = None
            else:
                tf_analyses[tf] = None
                if df is None:
                    errors.append(f"{tf.value}: data haipatikani")

        # ── 3. Weka HTF bias kwenye kila analysis ─────────────────────────────
        self.htf_engine.apply_htf_bias(tf_analyses)

        # ── 4. Chambua styles zote 4 ──────────────────────────────────────────
        style_results = self.style_engine.build_all_styles(
            canon, tf_data, tf_analyses)

        # Weka confluence score
        for style, sr in style_results.items():
            sr.confidence = max(sr.confidence, self.confluence.score(sr))

        result.scalping       = style_results.get(TradingStyle.SCALPING)
        result.intraday       = style_results.get(TradingStyle.INTRADAY)
        result.swing          = style_results.get(TradingStyle.SWING)
        result.long_position  = style_results.get(TradingStyle.LONG_POSITION)

        # ── 5. Pata jibu bora zaidi ───────────────────────────────────────────
        best_style      = TradingStyle.NONE
        best_conf       = 0.0
        best_result_obj = None

        for style in [TradingStyle.INTRADAY, TradingStyle.SCALPING,
                       TradingStyle.SWING, TradingStyle.LONG_POSITION]:
            sr = style_results.get(style)
            if sr and sr.is_valid and sr.confidence > best_conf:
                best_conf       = sr.confidence
                best_style      = style
                best_result_obj = sr

        result.best_style      = best_style
        result.best_confidence = round(best_conf, 4)
        result.best_direction  = best_result_obj.direction if best_result_obj else "NEUTRAL"
        result.best_result     = best_result_obj

        # ── 6. Taarifa za jumla ───────────────────────────────────────────────
        h1_ana = tf_analyses.get(Timeframe.H1)
        d1_ana = tf_analyses.get(Timeframe.D1)

        if h1_ana:
            result.current_price = h1_ana.current_price
            result.session       = h1_ana.session
            result.kill_zone     = h1_ana.kill_zone
            result.market_regime = h1_ana.market_structure

        if d1_ana:
            result.dominant_trend = d1_ana.trend_direction

        result.is_tradeable = best_style != TradingStyle.NONE
        result.errors       = errors

        # Hifadhi matokeo
        with self._lock:
            self._last_scan[canon] = result

        logger.info(f"{canon} → best={best_style.value} conf={best_conf:.2f}")
        return result

    def scan_all_symbols(self, parallel: bool = True) -> List[MTFSymbolResult]:
        """Chambua symbols zote 9 (au zilizowekwa) kwa wakati mmoja"""
        results: List[MTFSymbolResult] = []
        lock = threading.Lock()

        def _run(sym: str):
            try:
                r = self.analyse_symbol(sym)
                with lock:
                    results.append(r)
            except Exception as e:
                logger.error(f"scan_all_symbols {sym}: {e}")
                with lock:
                    results.append(MTFSymbolResult(
                        symbol=sym, timestamp=datetime.utcnow(), errors=[str(e)]))

        if parallel:
            threads = [threading.Thread(target=_run, args=(s,), daemon=True)
                       for s in self.symbols]
            for t in threads:
                t.start()
            for t in threads:
                t.join(timeout=120)
        else:
            for s in self.symbols:
                _run(s)

        results.sort(key=lambda x: x.best_confidence, reverse=True)
        return results

    def get_style_opportunities(self,
                                  style: TradingStyle,
                                  min_confidence: float = 0.60,
                                  scan_results: Optional[List[MTFSymbolResult]] = None
                                  ) -> List[MTFStyleResult]:
        """Pata fursa bora za style maalum kutoka kwenye scan zote"""
        if scan_results is None:
            scan_results = self.scan_all_symbols()

        opps: List[MTFStyleResult] = []
        for res in scan_results:
            style_map = {
                TradingStyle.SCALPING:      res.scalping,
                TradingStyle.INTRADAY:      res.intraday,
                TradingStyle.SWING:         res.swing,
                TradingStyle.LONG_POSITION: res.long_position,
            }
            sr = style_map.get(style)
            if sr and sr.is_valid and sr.confidence >= min_confidence:
                opps.append(sr)

        opps.sort(key=lambda x: x.confidence, reverse=True)
        return opps

    def get_last_scan(self, symbol: str) -> Optional[MTFSymbolResult]:
        """Pata matokeo ya mwisho ya symbol bila kupata data mpya"""
        canon = normalize_symbol_name(symbol) if _SYMINFO else symbol
        return self._last_scan.get(canon)

    def analyse_single_tf(self, symbol: str,
                            tf: Timeframe,
                            limit: int = 500) -> Optional[TimeframeAnalysis]:
        """Chambua timeframe moja tu bila kufanya uchambuzi wote"""
        canon = normalize_symbol_name(symbol) if _SYMINFO else symbol
        if not canon:
            return None
        df = self.fetcher.fetch_ohlcv(canon, tf, limit)
        if df is None or len(df) < 30:
            return None
        return self.tf_analyzer.analyse(canon, tf, df, limit)

    def detect_style_for_tf(self, symbol: str,
                              tf: Timeframe) -> Tuple[TradingStyle, float]:
        """
        Gundua ni trading style gani inayofaa zaidi kwa symbol+timeframe maalum.
        Hii ndiyo function inayojibu swali: "XAUUSDm 15M ni SCALPING au INTRADAY?"
        """
        canon = normalize_symbol_name(symbol) if _SYMINFO else symbol
        if not canon:
            return TradingStyle.NONE, 0.0

        # Pata timeframes zinazohusiana
        styles_for_tf = self.style_engine.classifier.classify_for_timeframe(tf)
        if not styles_for_tf:
            return TradingStyle.NONE, 0.0

        # Pata data ya timeframe hii + HTF zake
        needed_tfs = set([tf] + HTF_MAP.get(tf, [])[:2])
        tf_data     = self.fetcher.fetch_all_timeframes(canon, list(needed_tfs))
        tf_analyses: Dict[Timeframe, Optional[TimeframeAnalysis]] = {}
        for t, df in tf_data.items():
            if df is not None and len(df) >= 30:
                tf_analyses[t] = self.tf_analyzer.analyse(canon, t, df)

        # Apply HTF bias
        self.htf_engine.apply_htf_bias(tf_analyses)

        primary = tf_analyses.get(tf)
        if primary is None:
            return TradingStyle.NONE, 0.0

        # Score kila style inayofaa
        best_style = TradingStyle.NONE
        best_score = 0.0

        for style in styles_for_tf:
            htf_tfs = [t for t in HTF_MAP.get(tf, []) if t in tf_analyses]
            htf_ana = tf_analyses.get(htf_tfs[0]) if htf_tfs else None

            score, direction, _, _ = self.style_engine.classifier.score_style(
                style, primary, htf=htf_ana)

            if score > best_score:
                best_score = score
                best_style = style

        return best_style, round(best_score, 4)


# ==============================================================================
# SECTION 10: REPORT FORMATTERS — Kuandika ripoti nzuri
# ==============================================================================

def format_tf_analysis(ana: TimeframeAnalysis) -> str:
    """Andika muhtasari mfupi wa TimeframeAnalysis"""
    lines = []
    tf_desc = TF_DESCRIPTION.get(ana.timeframe, ana.timeframe.value)
    lines.append(f"\n  ┌─ {ana.timeframe.value} [{tf_desc}]")
    lines.append(f"  │  Price={ana.current_price:.5f}  "
                  f"Trend={ana.trend_direction}  ADX={ana.adx:.1f}  RSI={ana.rsi:.1f}")
    lines.append(f"  │  EMA={ana.ema_alignment}  MACD={ana.macd_bias}  "
                  f"ATR={ana.atr:.5f}  Vol={ana.vol_regime.upper()}")
    lines.append(f"  │  Session={ana.session}  KillZone={ana.kill_zone}"
                  f"{'  ['+ana.kill_zone_name+']' if ana.kill_zone_name else ''}")
    lines.append(f"  │  OBs_bull={len(ana.order_blocks_bull)}"
                  f"  OBs_bear={len(ana.order_blocks_bear)}"
                  f"  FVG_bull={len(ana.fvg_bull)}  FVG_bear={len(ana.fvg_bear)}")
    lines.append(f"  │  Premium/Discount={ana.premium_discount.upper()}"
                  f"  InstFlow={ana.inst_flow:+.3f}")
    if ana.engulfing:
        lines.append(f"  │  [CANDLE] {ana.engulfing}")
    if ana.pin_bar:
        lines.append(f"  │  [CANDLE] {ana.pin_bar}")
    if ana.ichimoku_bull:
        lines.append(f"  │  [ICHIMOKU] BULLISH — Bei juu ya cloud")
    elif ana.ichimoku_bear:
        lines.append(f"  │  [ICHIMOKU] BEARISH — Bei chini ya cloud")
    lines.append(f"  │  HTF_bias={ana.htf_bias}  Confirmed={ana.htf_confirmed}")
    lines.append(f"  │  PA_buy={ana.pa_score_buy:.0f}%  PA_sell={ana.pa_score_sell:.0f}%")
    lines.append(f"  └─ Bars={ana.bars_count}  Source={ana.data_source}")
    return "\n".join(lines)

def format_style_result(sr: MTFStyleResult, confluence_score: float = 0.0) -> str:
    """Andika ripoti ya trading style moja"""
    lines = []
    status = "✅ VALID" if sr.is_valid else "❌ INVALID"
    lines.append(f"\n{'='*68}")
    lines.append(f"  STYLE: {sr.style.value}  |  {status}")
    lines.append(f"  Direction: {sr.direction}  |  Confidence: {sr.confidence:.2%}")
    lines.append(f"  Confluence: {confluence_score:.2%}  |  "
                  f"TFs: {sr.primary_timeframe.value}→{sr.confirm_timeframe.value}→{sr.htf_timeframe.value}")
    lines.append(f"  SL: {sr.suggested_sl_pips} pips  |  R:R={sr.suggested_rr}")
    lines.append(f"  Lot@$1k={sr.lot_size_1k}  |  Lot@$5k={sr.lot_size_5k}")
    lines.append(f"  Entry zone: {sr.entry_zone_lo:.5f} – {sr.entry_zone_hi:.5f}")

    if sr.direction == "BUY" and sr.bull_reasons:
        lines.append(f"\n  🟢 BUY REASONS:")
        for r in sr.bull_reasons[:8]:
            lines.append(f"     • {r}")
    elif sr.direction == "SELL" and sr.bear_reasons:
        lines.append(f"\n  🔴 SELL REASONS:")
        for r in sr.bear_reasons[:8]:
            lines.append(f"     • {r}")

    if sr.warnings:
        lines.append(f"\n  ⚠️  WARNINGS:")
        for w in sr.warnings:
            lines.append(f"     ! {w}")

    # Muhtasari wa timeframes
    for label, ana in [("PRIMARY", sr.primary_analysis),
                         ("CONFIRM", sr.confirm_analysis),
                         ("HTF",     sr.htf_analysis)]:
        if ana:
            lines.append(f"\n  [{label} — {ana.timeframe.value}]")
            lines.append(f"    Trend={ana.trend_direction}  ADX={ana.adx:.1f}"
                          f"  RSI={ana.rsi:.1f}  {ana.ema_alignment}")
    lines.append(f"{'='*68}")
    return "\n".join(lines)

def format_symbol_mtf_report(result: MTFSymbolResult) -> str:
    """Andika ripoti kamili ya symbol moja — styles zote 4"""
    lines = []
    lines.append("\n" + "╔" + "═"*70 + "╗")
    lines.append(f"║  NANOBOT MTF REPORT — {result.symbol:<20} {result.timestamp.strftime('%Y-%m-%d %H:%M UTC'):>25}  ║")
    lines.append("╠" + "═"*70 + "╣")
    lines.append(f"║  Price={result.current_price:.5f}  Trend={result.dominant_trend:<8}"
                  f"  Session={result.session:<10}  KillZone={str(result.kill_zone):<5}  ║")
    lines.append(f"║  Regime={result.market_regime:<15}"
                  f"  Tradeable={str(result.is_tradeable):<5}  ║")
    lines.append("╠" + "═"*70 + "╣")

    # JIBU BORA
    if result.best_result:
        sr = result.best_result
        lines.append(f"║  🏆 BEST STYLE: {result.best_style.value:<15}"
                      f"  Direction={result.best_direction:<6}"
                      f"  Confidence={result.best_confidence:.0%}  ║")
        lines.append(f"║     SL={sr.suggested_sl_pips}pips  R:R={sr.suggested_rr}"
                      f"  Lot@$1k={sr.lot_size_1k}  Lot@$5k={sr.lot_size_5k}"
                      f"  ║")
        lines.append(f"║     Entry: {sr.entry_zone_lo:.5f} – {sr.entry_zone_hi:.5f}"
                      f"  TFs: {sr.primary_timeframe.value}→{sr.confirm_timeframe.value}→{sr.htf_timeframe.value}  ║")
    else:
        lines.append("║  ⚪ HAKUNA FURSA — Subiri mpaka masharti yafikiwe              ║")

    lines.append("╠" + "═"*70 + "╣")
    lines.append("║  UCHAMBUZI WA STYLES ZOTE 4:                                      ║")

    # Kila style
    style_map = {
        "⚡ SCALPING":       result.scalping,
        "📊 INTRADAY":       result.intraday,
        "📈 SWING":          result.swing,
        "🌐 LONG_POSITION":  result.long_position,
    }
    for label, sr in style_map.items():
        if sr:
            status = "✅" if sr.is_valid else "❌"
            dir_str = f"{sr.direction:<5}" if sr.direction != "NEUTRAL" else "—    "
            lines.append(f"║  {status} {label:<17}"
                          f"  {dir_str}  conf={sr.confidence:.2%}"
                          f"  TF={sr.primary_timeframe.value:<3}"
                          f"  SL={sr.suggested_sl_pips}pips   ║")
        else:
            lines.append(f"║  ❓ {label:<17}  Data haipatikani                     ║")

    if result.errors:
        lines.append("╠" + "═"*70 + "╣")
        lines.append("║  ⚠️  MAKOSA / ONYO:                                             ║")
        for err in result.errors[:4]:
            truncated = err[:65]
            lines.append(f"║    ! {truncated:<65}  ║")

    lines.append("╚" + "═"*70 + "╝")
    return "\n".join(lines)

def format_scan_summary(results: List[MTFSymbolResult]) -> str:
    """Muhtasari wa scan ya symbols zote"""
    lines = []
    lines.append("\n" + "="*72)
    lines.append("  NANOBOT MTF SCAN — MUHTASARI WA SYMBOLS ZOTE")
    lines.append(f"  Wakati: {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}")
    lines.append("="*72)
    lines.append(f"  {'SYMBOL':<14} {'BEST_STYLE':<16} {'DIR':<6} {'CONF':<8}"
                  f"{'SESSION':<12} {'KZ':<6} {'TREND':<9}")
    lines.append("  " + "-"*70)

    for r in results:
        style_str = r.best_style.value if r.best_style != TradingStyle.NONE else "—"
        conf_str  = f"{r.best_confidence:.0%}" if r.best_confidence > 0 else "—"
        kz_str    = "YES" if r.kill_zone else "no"
        lines.append(
            f"  {r.symbol:<14} {style_str:<16} {r.best_direction:<6} {conf_str:<8}"
            f"{r.session:<12} {kz_str:<6} {r.dominant_trend:<9}"
        )

    tradeable = [r for r in results if r.is_tradeable]
    lines.append("  " + "-"*70)
    lines.append(f"  Symbols zenye fursa: {len(tradeable)}/{len(results)}")

    # Top 3
    if tradeable:
        lines.append(f"\n  🏆 TOP OPPORTUNITIES:")
        for i, r in enumerate(tradeable[:3], 1):
            sr = r.best_result
            if sr:
                lines.append(f"  {i}. {r.symbol:<12} {r.best_style.value:<14}"
                              f" {r.best_direction}  conf={r.best_confidence:.0%}"
                              f"  Lot@$1k={sr.lot_size_1k}")
    lines.append("="*72 + "\n")
    return "\n".join(lines)

# ==============================================================================
# SECTION 11: PUBLIC API FUNCTIONS
# ==============================================================================
_MTF_MANAGER: Optional[MTFManager] = None
_MTF_LOCK     = threading.Lock()

def _get_manager() -> MTFManager:
    global _MTF_MANAGER
    if _MTF_MANAGER is None:
        with _MTF_LOCK:
            if _MTF_MANAGER is None:
                _MTF_MANAGER = MTFManager()
    return _MTF_MANAGER

def analyse_symbol(symbol: str,
                    timeframes: Optional[List[Timeframe]] = None) -> MTFSymbolResult:
    """Public API: Chambua symbol moja kwa styles zote 4"""
    return _get_manager().analyse_symbol(symbol, timeframes)

def scan_all() -> List[MTFSymbolResult]:
    """Public API: Scan symbols zote 9"""
    return _get_manager().scan_all_symbols()

def get_scalping_opportunities(min_conf: float = 0.60) -> List[MTFStyleResult]:
    """Public API: Pata fursa za Scalping"""
    return _get_manager().get_style_opportunities(TradingStyle.SCALPING, min_conf)

def get_intraday_opportunities(min_conf: float = 0.60) -> List[MTFStyleResult]:
    """Public API: Pata fursa za Intraday"""
    return _get_manager().get_style_opportunities(TradingStyle.INTRADAY, min_conf)

def get_swing_opportunities(min_conf: float = 0.60) -> List[MTFStyleResult]:
    """Public API: Pata fursa za Swing"""
    return _get_manager().get_style_opportunities(TradingStyle.SWING, min_conf)

def get_long_position_opportunities(min_conf: float = 0.60) -> List[MTFStyleResult]:
    """Public API: Pata fursa za Long Position"""
    return _get_manager().get_style_opportunities(TradingStyle.LONG_POSITION, min_conf)

def detect_trading_style(symbol: str, tf: Timeframe) -> Tuple[TradingStyle, float]:
    """
    Public API: Gundua style inayofaa kwa symbol + timeframe.
    Mfano: detect_trading_style("XAUUSDm", Timeframe.M15)
           → (TradingStyle.INTRADAY, 0.73)
    """
    return _get_manager().detect_style_for_tf(symbol, tf)

def get_timeframe_analysis(symbol: str, tf: Timeframe) -> Optional[TimeframeAnalysis]:
    """Public API: Pata uchambuzi wa timeframe moja"""
    return _get_manager().analyse_single_tf(symbol, tf)

def get_htf_bias(symbol: str, primary_tf: Timeframe) -> Tuple[str, float, List[str]]:
    """Public API: Pata HTF bias kwa timeframe maalum"""
    mgr    = _get_manager()
    tfs    = [primary_tf] + HTF_MAP.get(primary_tf, [])
    tf_data = mgr.fetcher.fetch_all_timeframes(symbol, tfs)
    tf_analyses: Dict[Timeframe, Optional[TimeframeAnalysis]] = {}
    for t, df in tf_data.items():
        if df is not None and len(df) >= 30:
            tf_analyses[t] = mgr.tf_analyzer.analyse(symbol, t, df)
    return mgr.htf_engine.get_htf_bias(tf_analyses, primary_tf)

def print_symbol_report(symbol: str) -> None:
    """Public API: Chapisha ripoti kamili ya symbol"""
    result = analyse_symbol(symbol)
    print(format_symbol_mtf_report(result))
    # Kila style kwa kina
    scorer = MTFConfluenceScorer()
    for style, sr in [
        ("SCALPING",      result.scalping),
        ("INTRADAY",      result.intraday),
        ("SWING",         result.swing),
        ("LONG_POSITION", result.long_position),
    ]:
        if sr and sr.is_valid:
            conf = scorer.score(sr)
            print(format_style_result(sr, conf))

def print_scan_report() -> None:
    """Public API: Chapisha ripoti ya scan ya symbols zote"""
    results = scan_all()
    print(format_scan_summary(results))


# ==============================================================================
# SECTION 12: SELF-TEST & __MAIN__
# ==============================================================================
def _run_self_test():
    """Majaribio ya kina ya MTF Manager"""
    print("\n" + "="*70)
    print("  NANOBOT MTF_MANAGER.PY — SELF-TEST")
    print("="*70)
    errors_found = 0

    # ── 1. Timeframe Enums ────────────────────────────────────────────────────
    assert len(list(Timeframe)) == 9, "Timeframes lazima ziwe 9"
    print(f"[OK] Timeframes: {[tf.value for tf in Timeframe]}")

    # ── 2. Trading Styles ────────────────────────────────────────────────────
    assert len(TradingStyle) == 5  # incl. NONE
    print(f"[OK] Trading Styles: {[s.value for s in TradingStyle]}")

    # ── 3. STYLE_TIMEFRAMES mapping ──────────────────────────────────────────
    for style, tfs in STYLE_TIMEFRAMES.items():
        assert len(tfs) >= 2, f"{style} lazima iwe na TFs ≥ 2"
    print("[OK] STYLE_TIMEFRAMES mapping sahihi")

    # ── 4. HTF Map ────────────────────────────────────────────────────────────
    for tf in Timeframe:
        assert tf in HTF_MAP, f"{tf} haipatikani kwenye HTF_MAP"
    print("[OK] HTF_MAP kamili")

    # ── 5. TradingStyleClassifier ─────────────────────────────────────────────
    clf = TradingStyleClassifier()
    styles_m15 = clf.classify_for_timeframe(Timeframe.M15)
    assert TradingStyle.SCALPING  in styles_m15, "M15 lazima iwe SCALPING"
    assert TradingStyle.INTRADAY  in styles_m15, "M15 lazima iwe INTRADAY"
    styles_h4 = clf.classify_for_timeframe(Timeframe.H4)
    assert TradingStyle.SWING     in styles_h4,  "H4 lazima iwe SWING"
    styles_mn1 = clf.classify_for_timeframe(Timeframe.MN1)
    assert TradingStyle.LONG_POSITION in styles_mn1, "MN1 lazima iwe LONG_POSITION"
    print("[OK] TradingStyleClassifier — M15→[SCALPING,INTRADAY], H4→SWING, MN1→LONG")

    # ── 6. Synthetic data generation ─────────────────────────────────────────
    fetcher = MTFDataFetcher()
    df_syn  = fetcher._fetch_synthetic("XAUUSDm", Timeframe.H1, 300)
    assert df_syn is not None and len(df_syn) == 300, "Synthetic data lazima iwe 300 bars"
    assert all(c in df_syn.columns for c in ["open","high","low","close","volume"])
    print(f"[OK] Synthetic data: {len(df_syn)} H1 bars")

    # ── 7. TimeframeAnalyzer na synthetic data ────────────────────────────────
    tf_ana = TimeframeAnalyzer()
    # Tengeneza data halisi zaidi
    np.random.seed(99)
    n = 300
    prices = pd.Series(2000.0 + np.cumsum(np.random.randn(n) * 2))
    df_test = pd.DataFrame({
        "open":   prices - 0.5,
        "high":   prices + 1.5,
        "low":    prices - 1.5,
        "close":  prices,
        "volume": np.random.randint(1000, 50000, n).astype(float),
    })
    df_test.index = pd.date_range(end=datetime.utcnow(), periods=n, freq="1h")

    ana = tf_ana.analyse("XAUUSDm", Timeframe.H1, df_test)
    assert isinstance(ana, TimeframeAnalysis)
    assert ana.bars_count == n
    assert 0 < ana.current_price < 10000
    assert 0 <= ana.rsi <= 100
    assert 0 <= ana.adx <= 100
    print(f"[OK] TimeframeAnalyzer → price={ana.current_price:.2f} RSI={ana.rsi:.1f} ADX={ana.adx:.1f}")
    print(f"     Trend={ana.trend_direction} EMA={ana.ema_alignment} Vol={ana.vol_regime}")

    # ── 8. TradingStyleClassifier.score_style ────────────────────────────────
    score, direction, bull_r, bear_r = clf.score_style(TradingStyle.INTRADAY, ana)
    assert 0.0 <= score <= 1.0
    assert direction in ["BUY","SELL","NEUTRAL"]
    print(f"[OK] score_style(INTRADAY) → {direction} conf={score:.2%}")
    print(f"     Bull reasons: {len(bull_r)}  Bear reasons: {len(bear_r)}")

    # ── 9. HTFBiasEngine ─────────────────────────────────────────────────────
    htf_engine = HTFBiasEngine()
    dummy_analyses = {
        Timeframe.H1:  ana,
        Timeframe.H4:  ana,
        Timeframe.D1:  ana,
    }
    htf_engine.apply_htf_bias(dummy_analyses)
    assert hasattr(ana, "htf_bias")
    print(f"[OK] HTFBiasEngine → htf_bias={ana.htf_bias} confirmed={ana.htf_confirmed}")

    # ── 10. MTFStyleEngine ───────────────────────────────────────────────────
    style_eng = MTFStyleEngine(fetcher, tf_ana)
    tf_data_dummy    = {Timeframe.H1: df_test, Timeframe.H4: df_test,
                         Timeframe.D1: df_test, Timeframe.W1: df_test}
    tf_analyses_dum  = {tf: tf_ana.analyse("XAUUSDm", tf, df_test)
                         for tf in tf_data_dummy}
    style_results    = style_eng.build_all_styles("XAUUSDm", tf_data_dummy, tf_analyses_dum)
    assert TradingStyle.SCALPING in style_results
    assert TradingStyle.INTRADAY in style_results
    assert TradingStyle.SWING    in style_results
    assert TradingStyle.LONG_POSITION in style_results
    print(f"[OK] MTFStyleEngine — styles zote 4 zimejengwa")
    for style, sr in style_results.items():
        print(f"     {style.value:<16}: {sr.direction:<5} conf={sr.confidence:.2%}"
              f" valid={sr.is_valid}")

    # ── 11. MTFConfluenceScorer ──────────────────────────────────────────────
    scorer = MTFConfluenceScorer()
    for style, sr in style_results.items():
        cscore = scorer.score(sr)
        assert 0.0 <= cscore <= 1.0
    print("[OK] MTFConfluenceScorer — scores zote valid")

    # ── 12. Formatters ───────────────────────────────────────────────────────
    intraday_sr = style_results.get(TradingStyle.INTRADAY)
    if intraday_sr:
        report = format_style_result(intraday_sr, scorer.score(intraday_sr))
        assert "INTRADAY" in report
    dummy_result = MTFSymbolResult(
        symbol="XAUUSDm", timestamp=datetime.utcnow(),
        scalping=style_results.get(TradingStyle.SCALPING),
        intraday=style_results.get(TradingStyle.INTRADAY),
        swing=style_results.get(TradingStyle.SWING),
        long_position=style_results.get(TradingStyle.LONG_POSITION),
        current_price=ana.current_price,
        dominant_trend=ana.trend_direction,
        best_style=TradingStyle.INTRADAY,
        best_confidence=score,
        best_direction=direction,
        best_result=intraday_sr,
    )
    report = format_symbol_mtf_report(dummy_result)
    assert "XAUUSDm" in report
    print("[OK] Formatters — format_style_result, format_symbol_mtf_report")

    # ── 13. detect_style_for_tf (synthetic) ──────────────────────────────────
    # Tumia synthetic mode bila network
    mgr = MTFManager(symbols=["XAUUSDm"])
    # Test classifier tu bila network
    styles_15m = clf.classify_for_timeframe(Timeframe.M15)
    assert len(styles_15m) >= 2
    print(f"[OK] M15 compatible styles: {[s.value for s in styles_15m]}")

    # ── 14. Style descriptions ───────────────────────────────────────────────
    for tf, desc in TF_DESCRIPTION.items():
        assert len(desc) > 10
    print("[OK] TF descriptions zote kamili")

    # ── 15. MIN_CONFIDENCE values ────────────────────────────────────────────
    for style, min_c in MIN_CONFIDENCE.items():
        assert 0.5 <= min_c <= 0.8
    print("[OK] MIN_CONFIDENCE values sahihi")

    # ── Muhtasari ────────────────────────────────────────────────────────────
    print("\n" + "="*70)
    if errors_found == 0:
        print("  ALL SELF-TESTS PASSED ✓")
    else:
        print(f"  MAKOSA {errors_found} yaliyopatikana ✗")
    print("="*70)
    print("  TIMEFRAMES ZINAZOTUMIKA:")
    for tf in Timeframe:
        styles_c = clf.classify_for_timeframe(tf)
        style_names = [s.value for s in styles_c] if styles_c else ["—"]
        print(f"    {tf.value:<5} → {TF_DESCRIPTION[tf]}")
        print(f"           Styles: {', '.join(style_names)}")
    print("="*70 + "\n")


if __name__ == "__main__":
    import sys
    args = sys.argv[1:]

    if not args or args[0] == "test":
        _run_self_test()

    elif args[0] == "scan":
        print("Scanning symbols zote...")
        results = scan_all()
        print(format_scan_summary(results))

    elif args[0] == "analyse" and len(args) >= 2:
        sym = args[1]
        print(f"\nKuchambuliwa: {sym}")
        print_symbol_report(sym)

    elif args[0] == "style" and len(args) >= 3:
        sym = args[1]
        tf_name = args[2].upper()
        try:
            tf = Timeframe(tf_name)
            style, conf = detect_trading_style(sym, tf)
            print(f"\n{sym} [{tf.value}] → Style: {style.value}  Confidence: {conf:.2%}")
            print(f"Description: {TF_DESCRIPTION.get(tf, '')}")
        except ValueError:
            print(f"Timeframe haijulikani: {tf_name}")
            print(f"Valid timeframes: {[tf.value for tf in Timeframe]}")

    elif args[0] == "scalping":
        print("Scalping opportunities...")
        opps = get_scalping_opportunities(0.55)
        for o in opps:
            print(f"  {o.direction} conf={o.confidence:.2%} SL={o.suggested_sl_pips}pips")

    elif args[0] == "intraday":
        print("Intraday opportunities...")
        opps = get_intraday_opportunities(0.60)
        for o in opps:
            print(f"  {o.direction} conf={o.confidence:.2%} SL={o.suggested_sl_pips}pips")

    else:
        print("MATUMIZI:")
        print("  python mtf_manager.py test")
        print("  python mtf_manager.py scan")
        print("  python mtf_manager.py analyse XAUUSDm")
        print("  python mtf_manager.py style XAUUSDm M15")
        print("  python mtf_manager.py scalping")
        print("  python mtf_manager.py intraday")
