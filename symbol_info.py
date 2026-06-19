#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
================================================================================
SYMBOL_INFO.PY — NANOBOT AI INSTITUTIONAL SYMBOL INTELLIGENCE ENGINE v10.0
================================================================================
Toleo: 10.0.0 | Mwandishi: NanoBot AI Core Team
Symbols: XAUUSDm, BTCUSDm, USTECm, US30m, SP500m, EURUSDm, GBPUSDm, USDJPYm, VOLATILITY75
API: yfinance, CoinGecko, AlphaVantage, Deriv WebSocket, NewsAPI
================================================================================
"""
from __future__ import annotations
import os, json, time, math, warnings, logging, hashlib, threading, asyncio
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Tuple, Optional, Union, Any
from dataclasses import dataclass, field, asdict
from collections import defaultdict, deque
from enum import Enum
import numpy as np
import pandas as pd

try:
    import yfinance as yf
    _YF = True
except ImportError:
    _YF = False

try:
    import requests
    from requests.adapters import HTTPAdapter
    from urllib3.util.retry import Retry
    _REQ = True
except ImportError:
    _REQ = False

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

try:
    import config as cfg
    _CFG = True
except ImportError:
    _CFG = False
    class cfg:
        ACTIVE_SYMBOLS = {}
        API_CONFIG = {"cache": {"price_ttl_sec": 5, "analysis_ttl_sec": 60}}

logger = logging.getLogger("NanoBot_SYMBOL")
if not logger.handlers:
    h = logging.StreamHandler()
    h.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s"))
    logger.addHandler(h)
logger.setLevel(logging.INFO)

EPS = 1e-10
MIN_BARS = 50
ATR_P = 14; RSI_P = 14; MACD_F = 12; MACD_S = 26; MACD_SIG = 9
EMA20 = 20; EMA50 = 50; EMA100 = 100; ADX_P = 14; BB_P = 20

# ==============================================================================
# ENUMS
# ==============================================================================
class VolatilityRegime(Enum):
    EXTREMELY_LOW = "extremely_low"
    LOW           = "low"
    NORMAL        = "normal"
    ELEVATED      = "elevated"
    HIGH          = "high"
    EXTREME       = "extreme"

class MarketRegime(Enum):
    TRENDING_BULL = "trending_bull"
    TRENDING_BEAR = "trending_bear"
    RANGING       = "ranging"
    VOLATILE      = "volatile"
    NEUTRAL       = "neutral"

class TradingSession(Enum):
    ASIA     = "ASIA"
    LONDON   = "LONDON"
    NEW_YORK = "NEW_YORK"
    OVERLAP  = "OVERLAP"
    OFF_PEAK = "OFF_PEAK"
    ALL      = "ALL"

# ==============================================================================
# DATA CLASSES
# ==============================================================================
@dataclass
class SymbolSpec:
    name: str; display_name: str; category: str
    base_currency: str; quote_currency: str
    pip_size: float; pip_digits: int; point_size: float
    contract_size: int; pip_value_per_lot: float
    min_lot: float; max_lot: float; lot_step: float
    spread_max_pips: float; default_sl_pips: int; default_tp_pips: int
    sl_atr_mult: float; tp_rr_ratio: float
    trailing_pips: int; trailing_step: int
    is_jpy_pair: bool; is_crypto: bool; is_synthetic: bool; is_24h: bool
    optimal_sessions: List[str]; avoid_sessions: List[str]
    volatility_profile: str; margin_pct: float
    swap_long: float; swap_short: float
    yf_ticker: Optional[str]; coingecko_id: Optional[str]; deriv_symbol: Optional[str]
    priority: int; min_confidence: float; max_positions: int; tags: List[str]

@dataclass
class RealtimeQuote:
    symbol: str; bid: float; ask: float; mid: float
    spread_pips: float; change_pct: float; volume: float
    timestamp: datetime; source: str; valid: bool = True; error_msg: str = ""

@dataclass
class TechnicalSnapshot:
    symbol: str; timeframe: str; timestamp: datetime
    rsi: float = 50.0; macd_line: float = 0.0; macd_signal: float = 0.0
    macd_hist: float = 0.0; macd_bias: str = "NEUTRAL"
    adx: float = 0.0; plus_di: float = 0.0; minus_di: float = 0.0
    atr: float = 0.0; atr_pct: float = 0.0
    ema20: float = 0.0; ema50: float = 0.0; ema100: float = 0.0
    ema_alignment: str = "NEUTRAL"; price_vs_ema20: float = 0.0
    bb_upper: float = 0.0; bb_lower: float = 0.0; bb_mid: float = 0.0
    bb_width: float = 0.0; bb_position: float = 0.5
    vwap: float = 0.0; price_vs_vwap: float = 0.0
    regime: str = "neutral"; regime_confidence: float = 0.0
    trend_strength: float = 0.0; is_trending: bool = False
    vol_regime: str = "normal"; vol_score: float = 0.5
    hist_vol_1d: float = 0.0; hist_vol_7d: float = 0.0; hist_vol_30d: float = 0.0
    volume_ratio: float = 1.0; vol_spike: bool = False; inst_flow: float = 0.0
    current_price: float = 0.0; day_high: float = 0.0; day_low: float = 0.0
    swing_high: float = 0.0; swing_low: float = 0.0
    session: str = "OFF_PEAK"; session_bias: float = 1.0
    kill_zone: bool = False; kill_zone_name: str = ""
    liquidity_score: float = 0.5
    liquidity_above: Optional[float] = None; liquidity_below: Optional[float] = None
    engulfing: Optional[str] = None; pin_bar: Optional[str] = None
    rsi_divergence: Optional[str] = None
    poc: Optional[float] = None; vah: Optional[float] = None; val: Optional[float] = None
    order_blocks_bullish: List[Dict] = field(default_factory=list)
    order_blocks_bearish: List[Dict] = field(default_factory=list)
    fvgs_bullish: List[Dict] = field(default_factory=list)
    fvgs_bearish: List[Dict] = field(default_factory=list)
    premium_discount_zone: str = "neutral"
    price_action_score_buy: float = 0.0; price_action_score_sell: float = 0.0

@dataclass
class MarketSentiment:
    symbol: str; bullish_pct: float = 50.0; bearish_pct: float = 50.0
    news_score: float = 0.0; fear_greed: float = 50.0
    headlines: List[str] = field(default_factory=list)
    timestamp: datetime = field(default_factory=datetime.utcnow)

@dataclass
class FullSymbolAnalysis:
    symbol: str
    spec: Optional[SymbolSpec]
    quote: Optional[RealtimeQuote]
    technical_h4: Optional[TechnicalSnapshot]
    technical_h1: Optional[TechnicalSnapshot]
    technical_m15: Optional[TechnicalSnapshot]
    sentiment: Optional[MarketSentiment]
    lot_100: float = 0.01; lot_500: float = 0.01; lot_1000: float = 0.01
    lot_5000: float = 0.01; lot_10000: float = 0.01
    optimal_entry: bool = False
    analysis_time: datetime = field(default_factory=datetime.utcnow)
    data_source: str = "unknown"
    error_messages: List[str] = field(default_factory=list)

# ==============================================================================
# SYMBOL REGISTRY — 9 SYMBOLS
# ==============================================================================
SYMBOL_REGISTRY: Dict[str, SymbolSpec] = {
    "XAUUSDm": SymbolSpec(
        name="XAUUSDm", display_name="Gold / US Dollar",
        category="commodity", base_currency="XAU", quote_currency="USD",
        pip_size=0.1, pip_digits=2, point_size=0.01,
        contract_size=100, pip_value_per_lot=10.0,
        min_lot=0.01, max_lot=5.0, lot_step=0.01, spread_max_pips=3.0,
        default_sl_pips=150, default_tp_pips=300,
        sl_atr_mult=1.2, tp_rr_ratio=2.0, trailing_pips=100, trailing_step=10,
        is_jpy_pair=False, is_crypto=False, is_synthetic=False, is_24h=True,
        optimal_sessions=["LONDON","NEW_YORK","OVERLAP"], avoid_sessions=["ASIA"],
        volatility_profile="medium", margin_pct=0.5, swap_long=-5.5, swap_short=1.2,
        yf_ticker="GC=F", coingecko_id=None, deriv_symbol=None,
        priority=1, min_confidence=0.62, max_positions=3,
        tags=["safe_haven","commodity","precious_metal"],
    ),
    "BTCUSDm": SymbolSpec(
        name="BTCUSDm", display_name="Bitcoin / US Dollar",
        category="crypto", base_currency="BTC", quote_currency="USD",
        pip_size=1.0, pip_digits=2, point_size=0.01,
        contract_size=1, pip_value_per_lot=1.0,
        min_lot=0.01, max_lot=1.0, lot_step=0.01, spread_max_pips=50.0,
        default_sl_pips=500, default_tp_pips=1000,
        sl_atr_mult=1.5, tp_rr_ratio=2.0, trailing_pips=300, trailing_step=30,
        is_jpy_pair=False, is_crypto=True, is_synthetic=False, is_24h=True,
        optimal_sessions=["ALL"], avoid_sessions=[],
        volatility_profile="extreme", margin_pct=20.0, swap_long=0.0, swap_short=0.0,
        yf_ticker="BTC-USD", coingecko_id="bitcoin", deriv_symbol=None,
        priority=2, min_confidence=0.65, max_positions=3,
        tags=["crypto","bitcoin","volatile"],
    ),
    "USTECm": SymbolSpec(
        name="USTECm", display_name="NASDAQ 100 / USTECH",
        category="index", base_currency="USD", quote_currency="USD",
        pip_size=1.0, pip_digits=2, point_size=0.01,
        contract_size=1, pip_value_per_lot=1.0,
        min_lot=0.01, max_lot=5.0, lot_step=0.01, spread_max_pips=2.0,
        default_sl_pips=200, default_tp_pips=400,
        sl_atr_mult=1.0, tp_rr_ratio=2.0, trailing_pips=150, trailing_step=15,
        is_jpy_pair=False, is_crypto=False, is_synthetic=False, is_24h=False,
        optimal_sessions=["NEW_YORK","OVERLAP"], avoid_sessions=["ASIA"],
        volatility_profile="high", margin_pct=1.0, swap_long=-2.0, swap_short=-1.0,
        yf_ticker="NQ=F", coingecko_id=None, deriv_symbol=None,
        priority=2, min_confidence=0.60, max_positions=3,
        tags=["index","nasdaq","tech"],
    ),
    "US30m": SymbolSpec(
        name="US30m", display_name="Dow Jones Industrial Average",
        category="index", base_currency="USD", quote_currency="USD",
        pip_size=1.0, pip_digits=2, point_size=0.01,
        contract_size=1, pip_value_per_lot=1.0,
        min_lot=0.01, max_lot=5.0, lot_step=0.01, spread_max_pips=5.0,
        default_sl_pips=200, default_tp_pips=400,
        sl_atr_mult=1.0, tp_rr_ratio=2.0, trailing_pips=150, trailing_step=15,
        is_jpy_pair=False, is_crypto=False, is_synthetic=False, is_24h=False,
        optimal_sessions=["NEW_YORK","OVERLAP"], avoid_sessions=["ASIA"],
        volatility_profile="medium", margin_pct=1.0, swap_long=-1.5, swap_short=-0.8,
        yf_ticker="YM=F", coingecko_id=None, deriv_symbol=None,
        priority=2, min_confidence=0.60, max_positions=3,
        tags=["index","dow","us_market"],
    ),
    "SP500m": SymbolSpec(
        name="SP500m", display_name="S&P 500 Index",
        category="index", base_currency="USD", quote_currency="USD",
        pip_size=1.0, pip_digits=2, point_size=0.01,
        contract_size=1, pip_value_per_lot=1.0,
        min_lot=0.01, max_lot=5.0, lot_step=0.01, spread_max_pips=0.5,
        default_sl_pips=200, default_tp_pips=400,
        sl_atr_mult=1.0, tp_rr_ratio=2.0, trailing_pips=150, trailing_step=15,
        is_jpy_pair=False, is_crypto=False, is_synthetic=False, is_24h=False,
        optimal_sessions=["NEW_YORK","OVERLAP"], avoid_sessions=["ASIA"],
        volatility_profile="medium", margin_pct=1.0, swap_long=-1.8, swap_short=-0.9,
        yf_ticker="ES=F", coingecko_id=None, deriv_symbol=None,
        priority=2, min_confidence=0.60, max_positions=3,
        tags=["index","sp500","broad_market"],
    ),
    "EURUSDm": SymbolSpec(
        name="EURUSDm", display_name="Euro / US Dollar",
        category="forex", base_currency="EUR", quote_currency="USD",
        pip_size=0.0001, pip_digits=5, point_size=0.00001,
        contract_size=100_000, pip_value_per_lot=10.0,
        min_lot=0.01, max_lot=10.0, lot_step=0.01, spread_max_pips=2.0,
        default_sl_pips=150, default_tp_pips=300,
        sl_atr_mult=1.0, tp_rr_ratio=2.0, trailing_pips=100, trailing_step=5,
        is_jpy_pair=False, is_crypto=False, is_synthetic=False, is_24h=True,
        optimal_sessions=["LONDON","NEW_YORK","OVERLAP"], avoid_sessions=["ASIA"],
        volatility_profile="low", margin_pct=0.2, swap_long=-3.5, swap_short=0.5,
        yf_ticker="EURUSD=X", coingecko_id=None, deriv_symbol=None,
        priority=1, min_confidence=0.58, max_positions=3,
        tags=["forex","major","eur_usd"],
    ),
    "GBPUSDm": SymbolSpec(
        name="GBPUSDm", display_name="British Pound / US Dollar",
        category="forex", base_currency="GBP", quote_currency="USD",
        pip_size=0.0001, pip_digits=5, point_size=0.00001,
        contract_size=100_000, pip_value_per_lot=10.0,
        min_lot=0.01, max_lot=10.0, lot_step=0.01, spread_max_pips=3.0,
        default_sl_pips=150, default_tp_pips=300,
        sl_atr_mult=1.0, tp_rr_ratio=2.0, trailing_pips=100, trailing_step=5,
        is_jpy_pair=False, is_crypto=False, is_synthetic=False, is_24h=True,
        optimal_sessions=["LONDON","NEW_YORK","OVERLAP"], avoid_sessions=[],
        volatility_profile="medium", margin_pct=0.2, swap_long=-3.0, swap_short=1.0,
        yf_ticker="GBPUSD=X", coingecko_id=None, deriv_symbol=None,
        priority=1, min_confidence=0.58, max_positions=3,
        tags=["forex","major","cable"],
    ),
    "USDJPYm": SymbolSpec(
        name="USDJPYm", display_name="US Dollar / Japanese Yen",
        category="forex", base_currency="USD", quote_currency="JPY",
        pip_size=0.01, pip_digits=3, point_size=0.001,
        contract_size=100_000, pip_value_per_lot=9.09,
        min_lot=0.01, max_lot=10.0, lot_step=0.01, spread_max_pips=2.0,
        default_sl_pips=150, default_tp_pips=300,
        sl_atr_mult=1.0, tp_rr_ratio=2.0, trailing_pips=100, trailing_step=5,
        is_jpy_pair=True, is_crypto=False, is_synthetic=False, is_24h=True,
        optimal_sessions=["ASIA","LONDON","NEW_YORK"], avoid_sessions=[],
        volatility_profile="low", margin_pct=0.2, swap_long=3.5, swap_short=-5.5,
        yf_ticker="JPY=X", coingecko_id=None, deriv_symbol=None,
        priority=1, min_confidence=0.58, max_positions=3,
        tags=["forex","major","jpy","safe_haven"],
    ),
    "VOLATILITY75": SymbolSpec(
        name="VOLATILITY75", display_name="Volatility 75 Index (Deriv Synthetic)",
        category="synthetic", base_currency="USD", quote_currency="USD",
        pip_size=0.01, pip_digits=3, point_size=0.001,
        contract_size=1, pip_value_per_lot=0.01,
        min_lot=0.2, max_lot=20.0, lot_step=0.2, spread_max_pips=0.0,
        default_sl_pips=300, default_tp_pips=600,
        sl_atr_mult=1.5, tp_rr_ratio=2.0, trailing_pips=200, trailing_step=20,
        is_jpy_pair=False, is_crypto=False, is_synthetic=True, is_24h=True,
        optimal_sessions=["ALL"], avoid_sessions=[],
        volatility_profile="extreme", margin_pct=5.0, swap_long=0.0, swap_short=0.0,
        yf_ticker=None, coingecko_id=None, deriv_symbol="R_75",
        priority=3, min_confidence=0.70, max_positions=3,
        tags=["synthetic","volatility","deriv","v75"],
    ),
}

ALL_SYMBOLS       = list(SYMBOL_REGISTRY.keys())
FOREX_SYMBOLS     = [s for s in ALL_SYMBOLS if SYMBOL_REGISTRY[s].category == "forex"]
CRYPTO_SYMBOLS    = [s for s in ALL_SYMBOLS if SYMBOL_REGISTRY[s].category == "crypto"]
INDEX_SYMBOLS     = [s for s in ALL_SYMBOLS if SYMBOL_REGISTRY[s].category == "index"]
COMMODITY_SYMBOLS = [s for s in ALL_SYMBOLS if SYMBOL_REGISTRY[s].category == "commodity"]
SYNTHETIC_SYMBOLS = [s for s in ALL_SYMBOLS if SYMBOL_REGISTRY[s].category == "synthetic"]

SYMBOL_ALIASES: Dict[str, str] = {
    "GOLD":"XAUUSDm","XAUUSD":"XAUUSDm","XAU":"XAUUSDm",
    "BTC":"BTCUSDm","BITCOIN":"BTCUSDm","BTCUSD":"BTCUSDm",
    "NASDAQ":"USTECm","NAS100":"USTECm","USTEC":"USTECm","NDX":"USTECm","NQ":"USTECm",
    "DOW":"US30m","US30":"US30m","DJI":"US30m","DOWJONES":"US30m",
    "SP500":"SP500m","SPX":"SP500m","SPX500":"SP500m","ES":"SP500m",
    "EURUSD":"EURUSDm","EUR":"EURUSDm",
    "GBPUSD":"GBPUSDm","GBP":"GBPUSDm","CABLE":"GBPUSDm",
    "USDJPY":"USDJPYm","JPY":"USDJPYm",
    "V75":"VOLATILITY75","VOL75":"VOLATILITY75","R_75":"VOLATILITY75","VIX75":"VOLATILITY75",
}


# ==============================================================================
# SECTION 3: CACHE ENGINE
# ==============================================================================
class CacheEngine:
    def __init__(self):
        self._store: Dict[str, Tuple[Any, float]] = {}
        self._lock  = threading.RLock()
        self._hits  = 0; self._misses = 0

    def _key(self, ns: str, ident: str) -> str:
        raw = f"{ns}::{ident}"
        return hashlib.md5(raw.encode()).hexdigest()

    def get(self, ns: str, ident: str, ttl: float) -> Optional[Any]:
        k = self._key(ns, ident)
        with self._lock:
            if k in self._store:
                val, ts = self._store[k]
                if time.time() - ts < ttl:
                    self._hits += 1
                    return val
                del self._store[k]
            self._misses += 1
            return None

    def set(self, ns: str, ident: str, value: Any) -> None:
        k = self._key(ns, ident)
        with self._lock:
            self._store[k] = (value, time.time())

    def delete(self, ns: str, ident: str) -> None:
        k = self._key(ns, ident)
        with self._lock:
            self._store.pop(k, None)

    def flush_namespace(self, ns: str) -> int:
        removed = 0
        with self._lock:
            keys = [k for k in self._store
                    if hashlib.md5(f"{ns}::".encode()).hexdigest()[:8] in k or True]
            for k in list(self._store.keys()):
                val, ts = self._store[k]
                self._store.pop(k) if True else None
            removed = len(keys)
        self.__init__()
        return removed

    def stats(self) -> Dict:
        with self._lock:
            total = self._hits + self._misses
            return {
                "entries": len(self._store),
                "hits": self._hits,
                "misses": self._misses,
                "hit_rate": round(self._hits / max(1, total) * 100, 2),
            }

CACHE = CacheEngine()
TTL_PRICE    = 5
TTL_ANALYSIS = 60
TTL_DAILY    = 3600

# ==============================================================================
# SECTION 4: HTTP SESSION
# ==============================================================================
def build_session(retries: int = 3, backoff: float = 0.5) -> Optional[Any]:
    if not _REQ:
        return None
    s = requests.Session()
    retry = Retry(
        total=retries, backoff_factor=backoff,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET", "POST"],
    )
    adapter = HTTPAdapter(max_retries=retry)
    s.mount("http://", adapter); s.mount("https://", adapter)
    s.headers.update({"User-Agent": "NanoBot/10.0 (+trading-bot)"})
    return s

HTTP = build_session()

# ==============================================================================
# SECTION 5: DATA FETCHERS
# ==============================================================================
class YFinanceFetcher:
    PERIOD_MAP = {"M1":"1m","M5":"5m","M15":"15m","H1":"60m","H4":"1h","D1":"1d","W1":"1wk"}
    INTERVAL_MAP = {"M1":"1m","M5":"5m","M15":"15m","H1":"1h","H4":"1h","D1":"1d","W1":"1wk"}

    def _ticker(self, symbol: str) -> Optional[str]:
        spec = SYMBOL_REGISTRY.get(symbol)
        if spec and spec.yf_ticker:
            return spec.yf_ticker
        return None

    def fetch_ohlcv(self, symbol: str, timeframe: str = "H1",
                    limit: int = 300) -> Optional[pd.DataFrame]:
        if not _YF:
            return None
        ticker_sym = self._ticker(symbol)
        if not ticker_sym:
            return None
        interval = self.INTERVAL_MAP.get(timeframe, "1h")
        period_map = {"1m":"7d","5m":"60d","15m":"60d","1h":"730d","1d":"5y","1wk":"10y"}
        period = period_map.get(interval, "730d")
        cached = CACHE.get("yf_ohlcv", f"{symbol}_{timeframe}", TTL_ANALYSIS)
        if cached is not None:
            return cached
        try:
            warnings.filterwarnings("ignore")
            df = yf.download(ticker_sym, period=period, interval=interval,
                             progress=False, auto_adjust=True)
            if df is None or df.empty:
                return None
            df.index = pd.to_datetime(df.index, utc=True)
            df.columns = [c.lower() for c in df.columns]
            df = df.rename(columns={"adj close": "close"})
            df = df[["open","high","low","close","volume"]].dropna()
            if len(df) > limit:
                df = df.iloc[-limit:]
            CACHE.set("yf_ohlcv", f"{symbol}_{timeframe}", df)
            return df
        except Exception as e:
            logger.warning(f"YF OHLCV {symbol}: {e}")
            return None

    def fetch_realtime_price(self, symbol: str) -> Optional[RealtimeQuote]:
        cached = CACHE.get("yf_rt", symbol, TTL_PRICE)
        if cached:
            return cached
        ticker_sym = self._ticker(symbol)
        if not ticker_sym or not _YF:
            return None
        try:
            t  = yf.Ticker(ticker_sym)
            fi = t.fast_info
            bid = float(getattr(fi, "bid", 0) or 0)
            ask = float(getattr(fi, "ask", 0) or 0)
            mid = float(getattr(fi, "last_price", 0) or 0)
            if mid == 0:
                return None
            if bid == 0:
                bid = mid * 0.9998
            if ask == 0:
                ask = mid * 1.0002
            spec = SYMBOL_REGISTRY.get(symbol)
            spread_pips = round((ask - bid) / (spec.pip_size if spec else 0.0001), 2)
            prev_close  = float(getattr(fi, "previous_close", mid) or mid)
            chg_pct     = round((mid - prev_close) / max(prev_close, EPS) * 100, 4)
            vol         = float(getattr(fi, "three_month_average_volume", 0) or 0)
            q = RealtimeQuote(
                symbol=symbol, bid=bid, ask=ask, mid=mid,
                spread_pips=spread_pips, change_pct=chg_pct,
                volume=vol, timestamp=datetime.utcnow(), source="yfinance",
            )
            CACHE.set("yf_rt", symbol, q)
            return q
        except Exception as e:
            logger.warning(f"YF RT {symbol}: {e}")
            return None

    def fetch_multi_symbol(self, symbols: List[str]) -> Dict[str, Optional[RealtimeQuote]]:
        results: Dict[str, Optional[RealtimeQuote]] = {}
        for s in symbols:
            results[s] = self.fetch_realtime_price(s)
        return results

    def get_symbol_info(self, symbol: str) -> Dict:
        ticker_sym = self._ticker(symbol)
        if not ticker_sym or not _YF:
            return {}
        try:
            t = yf.Ticker(ticker_sym)
            return t.info or {}
        except Exception:
            return {}


class CoinGeckoFetcher:
    BASE = "https://api.coingecko.com/api/v3"

    def _get(self, path: str, params: Dict = None) -> Optional[Dict]:
        if not _REQ or not HTTP:
            return None
        api_key = os.getenv("COINGECKO_KEY","")
        headers = {"x-cg-pro-api-key": api_key} if api_key else {}
        try:
            r = HTTP.get(f"{self.BASE}{path}", params=params or {}, headers=headers, timeout=10)
            r.raise_for_status()
            return r.json()
        except Exception as e:
            logger.debug(f"CoinGecko {path}: {e}")
            return None

    def fetch_price(self, symbol: str) -> Optional[RealtimeQuote]:
        spec = SYMBOL_REGISTRY.get(symbol)
        if not spec or not spec.coingecko_id:
            return None
        cached = CACHE.get("cg_price", symbol, TTL_PRICE)
        if cached:
            return cached
        data = self._get("/simple/price", params={
            "ids": spec.coingecko_id,
            "vs_currencies": "usd",
            "include_24hr_change": "true",
            "include_24hr_vol": "true",
        })
        if not data or spec.coingecko_id not in data:
            return None
        d   = data[spec.coingecko_id]
        mid = float(d.get("usd", 0))
        if mid == 0:
            return None
        spread = mid * 0.0004
        q = RealtimeQuote(
            symbol=symbol, bid=mid-spread/2, ask=mid+spread/2, mid=mid,
            spread_pips=round(spread / spec.pip_size, 2),
            change_pct=round(float(d.get("usd_24h_change", 0)), 4),
            volume=float(d.get("usd_24h_vol", 0)),
            timestamp=datetime.utcnow(), source="coingecko",
        )
        CACHE.set("cg_price", symbol, q)
        return q

    def fetch_ohlcv(self, symbol: str, days: int = 90) -> Optional[pd.DataFrame]:
        spec = SYMBOL_REGISTRY.get(symbol)
        if not spec or not spec.coingecko_id:
            return None
        cached = CACHE.get("cg_ohlcv", symbol, TTL_DAILY)
        if cached is not None:
            return cached
        data = self._get(f"/coins/{spec.coingecko_id}/ohlc", params={"vs_currency":"usd","days":days})
        if not data:
            return None
        df = pd.DataFrame(data, columns=["timestamp","open","high","low","close"])
        df["timestamp"] = pd.to_datetime(df["timestamp"], unit="ms", utc=True)
        df = df.set_index("timestamp").astype(float)
        df["volume"] = 0.0
        CACHE.set("cg_ohlcv", symbol, df)
        return df

    def fetch_market_chart(self, symbol: str, days: int = 30) -> Optional[Dict]:
        spec = SYMBOL_REGISTRY.get(symbol)
        if not spec or not spec.coingecko_id:
            return None
        return self._get(f"/coins/{spec.coingecko_id}/market_chart",
                         params={"vs_currency":"usd","days":days,"interval":"hourly"})

    def fetch_global_data(self) -> Optional[Dict]:
        cached = CACHE.get("cg_global", "global", TTL_DAILY)
        if cached:
            return cached
        d = self._get("/global")
        if d:
            CACHE.set("cg_global", "global", d)
        return d

    def get_fear_greed_proxy(self) -> float:
        global_data = self.fetch_global_data()
        if not global_data:
            return 50.0
        try:
            mkt = global_data.get("data", {})
            btc_dom = float(mkt.get("market_cap_percentage", {}).get("btc", 50))
            chg_24h = list(mkt.get("market_cap_change_percentage_24h_usd", {0: 0}).values())
            avg_chg = float(np.mean(chg_24h)) if chg_24h else 0.0
            score   = 50.0 + avg_chg * 3 - (btc_dom - 50) * 0.2
            return float(np.clip(score, 0, 100))
        except Exception:
            return 50.0


class AlphaVantageFetcher:
    BASE = "https://www.alphavantage.co/query"

    def _get(self, params: Dict) -> Optional[Dict]:
        if not _REQ or not HTTP:
            return None
        api_key = os.getenv("ALPHA_VANTAGE_KEY", "")
        if not api_key:
            return None
        params["apikey"] = api_key
        try:
            r = HTTP.get(self.BASE, params=params, timeout=15)
            r.raise_for_status()
            return r.json()
        except Exception as e:
            logger.debug(f"AlphaVantage: {e}")
            return None

    def fetch_forex_rate(self, from_ccy: str, to_ccy: str) -> Optional[Dict]:
        return self._get({"function":"CURRENCY_EXCHANGE_RATE",
                          "from_currency":from_ccy,"to_currency":to_ccy})

    def fetch_fx_intraday(self, from_sym: str, to_sym: str,
                          interval: str = "60min") -> Optional[pd.DataFrame]:
        key = f"{from_sym}{to_sym}_{interval}"
        cached = CACHE.get("av_fx", key, TTL_ANALYSIS)
        if cached is not None:
            return cached
        data = self._get({"function":"FX_INTRADAY","from_symbol":from_sym,
                          "to_symbol":to_sym,"interval":interval,"outputsize":"full"})
        if not data:
            return None
        ts_key = f"Time Series FX ({interval})"
        ts = data.get(ts_key, {})
        if not ts:
            return None
        rows = []
        for dt_str, vals in ts.items():
            rows.append({
                "timestamp": pd.to_datetime(dt_str),
                "open":  float(vals.get("1. open", 0)),
                "high":  float(vals.get("2. high", 0)),
                "low":   float(vals.get("3. low", 0)),
                "close": float(vals.get("4. close", 0)),
                "volume": 0.0,
            })
        if not rows:
            return None
        df = pd.DataFrame(rows).set_index("timestamp").sort_index()
        CACHE.set("av_fx", key, df)
        return df

    def fetch_technical_indicator(self, symbol: str, function: str,
                                   interval: str = "60min", period: int = 14) -> Optional[Dict]:
        return self._get({"function":function,"symbol":symbol,
                          "interval":interval,"time_period":period,"series_type":"close"})


class DerivFetcher:
    WS_URL = "wss://ws.binaryws.com/websockets/v3?app_id=1089"

    def _generate_synthetic_v75(self, n_bars: int = 300,
                                  last_price: float = 500.0) -> pd.DataFrame:
        rng   = np.random.default_rng(int(time.time()) % 10_000)
        sigma = 0.0075
        prices = [last_price]
        for _ in range(n_bars * 4):
            prices.append(prices[-1] * math.exp((rng.normal(0, sigma))))
        ohlcv = []
        for i in range(0, len(prices) - 3, 4):
            chunk = prices[i:i+4]
            ohlcv.append({
                "open":  chunk[0], "high": max(chunk),
                "low":   min(chunk), "close": chunk[-1],
                "volume": float(rng.integers(100, 2000)),
            })
        df = pd.DataFrame(ohlcv[-n_bars:])
        df.index = pd.date_range(end=datetime.utcnow(), periods=len(df), freq="1h")
        return df

    def fetch_candles_sync(self, symbol: str = "VOLATILITY75",
                            granularity: int = 3600, count: int = 300) -> Optional[pd.DataFrame]:
        cached = CACHE.get("deriv_candles", f"{symbol}_{granularity}", TTL_ANALYSIS)
        if cached is not None:
            return cached
        if not _WS:
            df = self._generate_synthetic_v75(count)
            CACHE.set("deriv_candles", f"{symbol}_{granularity}", df)
            return df
        spec  = SYMBOL_REGISTRY.get(symbol)
        dsym  = (spec.deriv_symbol if spec else None) or "R_75"
        try:
            async def _fetch():
                async with websockets.connect(self.WS_URL, ping_interval=20) as ws:
                    req = json.dumps({"ticks_history": dsym, "adjust_start_time":1,
                                      "count": count, "end":"latest",
                                      "granularity": granularity, "style":"candles"})
                    await ws.send(req)
                    resp = json.loads(await asyncio.wait_for(ws.recv(), timeout=15))
                    return resp
            loop = asyncio.new_event_loop()
            resp = loop.run_until_complete(_fetch())
            loop.close()
            candles = resp.get("candles", [])
            if not candles:
                raise ValueError("empty candles")
            df = pd.DataFrame([{
                "open":  c["open"],"high": c["high"],
                "low":   c["low"], "close":c["close"],"volume":0.0,
                "timestamp": pd.to_datetime(c["epoch"], unit="s", utc=True),
            } for c in candles]).set_index("timestamp")
            CACHE.set("deriv_candles", f"{symbol}_{granularity}", df)
            return df
        except Exception as e:
            logger.warning(f"Deriv WS {symbol}: {e} — using synthetic fallback")
            df = self._generate_synthetic_v75(count)
            CACHE.set("deriv_candles", f"{symbol}_{granularity}", df)
            return df

    def fetch_realtime_tick(self, symbol: str = "VOLATILITY75") -> Optional[RealtimeQuote]:
        cached = CACHE.get("deriv_tick", symbol, TTL_PRICE)
        if cached:
            return cached
        if not _WS:
            return None
        spec = SYMBOL_REGISTRY.get(symbol)
        dsym = (spec.deriv_symbol if spec else None) or "R_75"
        try:
            async def _fetch():
                async with websockets.connect(self.WS_URL, ping_interval=20) as ws:
                    await ws.send(json.dumps({"ticks": dsym}))
                    resp = json.loads(await asyncio.wait_for(ws.recv(), timeout=10))
                    return resp
            loop = asyncio.new_event_loop()
            resp = loop.run_until_complete(_fetch())
            loop.close()
            tick = resp.get("tick", {})
            if not tick:
                return None
            mid  = float(tick.get("quote", 0))
            spread = mid * 0.0002
            q = RealtimeQuote(
                symbol=symbol, bid=mid-spread/2, ask=mid+spread/2, mid=mid,
                spread_pips=0.0, change_pct=0.0, volume=0.0,
                timestamp=datetime.utcnow(), source="deriv_ws",
            )
            CACHE.set("deriv_tick", symbol, q)
            return q
        except Exception as e:
            logger.debug(f"Deriv tick {symbol}: {e}")
            return None


class NewsApiFetcher:
    BASE = "https://newsapi.org/v2"
    KEYWORDS = {
        "XAUUSDm":    ["gold","XAU","precious metals","safe haven"],
        "BTCUSDm":    ["bitcoin","BTC","crypto","cryptocurrency"],
        "USTECm":     ["nasdaq","tech stocks","FAANG","semiconductor"],
        "US30m":      ["dow jones","DJIA","blue chip","US stocks"],
        "SP500m":     ["S&P 500","SPX","us equities","fed rate"],
        "EURUSDm":    ["euro","EUR","ECB","eurozone"],
        "GBPUSDm":    ["pound","GBP","UK economy","Bank of England"],
        "USDJPYm":    ["yen","JPY","Bank of Japan","BOJ"],
        "VOLATILITY75": ["volatility","VIX","market fear"],
    }

    def _get(self, path: str, params: Dict) -> Optional[Dict]:
        if not _REQ or not HTTP:
            return None
        api_key = os.getenv("NEWS_API_KEY", "")
        if not api_key:
            return None
        params["apiKey"] = api_key
        try:
            r = HTTP.get(f"{self.BASE}{path}", params=params, timeout=10)
            r.raise_for_status()
            return r.json()
        except Exception as e:
            logger.debug(f"NewsAPI {path}: {e}")
            return None

    def fetch_headlines(self, symbol: str, max_results: int = 20) -> List[str]:
        cached = CACHE.get("news", symbol, 1800)
        if cached is not None:
            return cached
        kw = self.KEYWORDS.get(symbol, ["forex","trading"])
        query = " OR ".join(f'"{k}"' for k in kw[:3])
        data  = self._get("/everything", {
            "q": query, "pageSize": max_results,
            "sortBy": "publishedAt", "language": "en",
            "from": (datetime.utcnow() - timedelta(days=2)).strftime("%Y-%m-%d"),
        })
        if not data or "articles" not in data:
            return []
        headlines = [a.get("title","") for a in data["articles"] if a.get("title")]
        CACHE.set("news", symbol, headlines)
        return headlines

    def compute_sentiment_score(self, headlines: List[str]) -> float:
        if not headlines:
            return 0.0
        BULL = ["bull","buy","rise","surge","rally","growth","strong","gain","high","positive",
                "breakout","up","green","profit","win","increase","boost","soar","optimis"]
        BEAR = ["bear","sell","fall","drop","crash","weak","loss","low","negative","breakdown",
                "down","red","decline","fear","uncertainty","plunge","dump","pessim","retreat"]
        scores = []
        for h in headlines:
            h_l = h.lower()
            b   = sum(1 for w in BULL if w in h_l)
            br  = sum(1 for w in BEAR if w in h_l)
            if b + br == 0:
                scores.append(0.0)
            else:
                scores.append((b - br) / (b + br))
        return float(np.clip(np.mean(scores), -1.0, 1.0))


# ==============================================================================
# SECTION 6: TECHNICAL CALCULATOR
# ==============================================================================
class TechnicalCalculator:

    @staticmethod
    def ema(series: pd.Series, period: int) -> pd.Series:
        return series.ewm(span=period, adjust=False).mean()

    @staticmethod
    def sma(series: pd.Series, period: int) -> pd.Series:
        return series.rolling(window=period).mean()

    @staticmethod
    def wma(series: pd.Series, period: int) -> pd.Series:
        w = np.arange(1, period + 1, dtype=float)
        def _wma(x):
            if len(x) < period:
                return np.nan
            return np.dot(x[-period:], w) / w.sum()
        return series.rolling(period).apply(_wma, raw=True)

    @staticmethod
    def hma(series: pd.Series, period: int) -> pd.Series:
        half  = max(1, int(period / 2))
        sqrtp = max(1, int(math.sqrt(period)))
        wma_h = TechnicalCalculator.wma(series, half)
        wma_f = TechnicalCalculator.wma(series, period)
        diff  = (2 * wma_h - wma_f).dropna()
        return TechnicalCalculator.wma(diff, sqrtp)

    @staticmethod
    def true_range(df: pd.DataFrame) -> pd.Series:
        high   = df["high"]; low = df["low"]; prev_c = df["close"].shift(1)
        tr1    = high - low
        tr2    = (high - prev_c).abs()
        tr3    = (low  - prev_c).abs()
        return pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)

    @staticmethod
    def atr(df: pd.DataFrame, period: int = ATR_P) -> pd.Series:
        tr = TechnicalCalculator.true_range(df)
        return tr.ewm(span=period, adjust=False).mean()

    @staticmethod
    def rsi(series: pd.Series, period: int = RSI_P) -> pd.Series:
        delta = series.diff()
        gain  = delta.clip(lower=0)
        loss  = (-delta).clip(lower=0)
        avg_g = gain.ewm(alpha=1/period, adjust=False).mean()
        avg_l = loss.ewm(alpha=1/period, adjust=False).mean()
        rs    = avg_g / (avg_l + EPS)
        return 100 - 100 / (1 + rs)

    @staticmethod
    def stoch_rsi(series: pd.Series, rsi_p: int = 14,
                   stoch_p: int = 14) -> Tuple[pd.Series, pd.Series]:
        rsi_vals = TechnicalCalculator.rsi(series, rsi_p)
        rsi_min  = rsi_vals.rolling(stoch_p).min()
        rsi_max  = rsi_vals.rolling(stoch_p).max()
        k        = 100 * (rsi_vals - rsi_min) / (rsi_max - rsi_min + EPS)
        d        = k.rolling(3).mean()
        return k, d

    @staticmethod
    def macd(series: pd.Series, fast: int = MACD_F,
              slow: int = MACD_S, signal: int = MACD_SIG) -> Tuple[pd.Series, pd.Series, pd.Series]:
        ema_fast   = series.ewm(span=fast, adjust=False).mean()
        ema_slow   = series.ewm(span=slow, adjust=False).mean()
        macd_line  = ema_fast - ema_slow
        signal_line= macd_line.ewm(span=signal, adjust=False).mean()
        hist       = macd_line - signal_line
        return macd_line, signal_line, hist

    @staticmethod
    def adx(df: pd.DataFrame, period: int = ADX_P) -> Tuple[pd.Series, pd.Series, pd.Series]:
        high   = df["high"]; low = df["low"]; close = df["close"]
        tr     = TechnicalCalculator.true_range(df)
        up     = high.diff()
        dn     = -low.diff()
        plus_dm  = np.where((up > dn) & (up > 0), up, 0.0)
        minus_dm = np.where((dn > up) & (dn > 0), dn, 0.0)
        atr_v  = tr.ewm(span=period, adjust=False).mean()
        plus_di  = 100 * pd.Series(plus_dm,  index=close.index).ewm(span=period, adjust=False).mean() / (atr_v + EPS)
        minus_di = 100 * pd.Series(minus_dm, index=close.index).ewm(span=period, adjust=False).mean() / (atr_v + EPS)
        dx     = 100 * (plus_di - minus_di).abs() / (plus_di + minus_di + EPS)
        adx_v  = dx.ewm(span=period, adjust=False).mean()
        return adx_v, plus_di, minus_di

    @staticmethod
    def bollinger_bands(series: pd.Series, period: int = BB_P,
                         std_dev: float = 2.0) -> Tuple[pd.Series, pd.Series, pd.Series]:
        mid   = series.rolling(period).mean()
        sigma = series.rolling(period).std(ddof=0)
        upper = mid + std_dev * sigma
        lower = mid - std_dev * sigma
        return upper, mid, lower

    @staticmethod
    def keltner_channels(df: pd.DataFrame, ema_p: int = 20,
                          atr_p: int = 14, mult: float = 1.5) -> Tuple[pd.Series, pd.Series, pd.Series]:
        mid   = TechnicalCalculator.ema(df["close"], ema_p)
        atr_v = TechnicalCalculator.atr(df, atr_p)
        upper = mid + mult * atr_v
        lower = mid - mult * atr_v
        return upper, mid, lower

    @staticmethod
    def vwap(df: pd.DataFrame) -> Tuple[pd.Series, pd.Series, pd.Series]:
        typical = (df["high"] + df["low"] + df["close"]) / 3
        vol     = df["volume"].replace(0, 1)
        cum_tv  = (typical * vol).cumsum()
        cum_v   = vol.cumsum()
        vwap_v  = cum_tv / cum_v
        std_dev = (typical - vwap_v).rolling(20).std(ddof=0)
        upper   = vwap_v + 2 * std_dev
        lower   = vwap_v - 2 * std_dev
        return vwap_v, upper, lower

    @staticmethod
    def williams_r(df: pd.DataFrame, period: int = 14) -> pd.Series:
        high = df["high"].rolling(period).max()
        low  = df["low"].rolling(period).min()
        return -100 * (high - df["close"]) / (high - low + EPS)

    @staticmethod
    def cci(df: pd.DataFrame, period: int = 20) -> pd.Series:
        typical = (df["high"] + df["low"] + df["close"]) / 3
        sma_t   = typical.rolling(period).mean()
        mad     = typical.rolling(period).apply(lambda x: np.mean(np.abs(x - x.mean())), raw=True)
        return (typical - sma_t) / (0.015 * mad + EPS)

    @staticmethod
    def mfi(df: pd.DataFrame, period: int = 14) -> pd.Series:
        typical = (df["high"] + df["low"] + df["close"]) / 3
        raw_mf  = typical * df["volume"]
        pos_mf  = raw_mf.where(typical > typical.shift(1), 0)
        neg_mf  = raw_mf.where(typical < typical.shift(1), 0)
        mfr     = pos_mf.rolling(period).sum() / (neg_mf.rolling(period).sum() + EPS)
        return 100 - 100 / (1 + mfr)

    @staticmethod
    def obv(df: pd.DataFrame) -> pd.Series:
        sign    = np.sign(df["close"].diff().fillna(0))
        vol_dir = df["volume"] * sign
        return vol_dir.cumsum()

    @staticmethod
    def ichimoku(df: pd.DataFrame) -> Dict[str, pd.Series]:
        def mid_hl(s: pd.DataFrame, p: int) -> pd.Series:
            return (s["high"].rolling(p).max() + s["low"].rolling(p).min()) / 2
        tenkan  = mid_hl(df, 9)
        kijun   = mid_hl(df, 26)
        span_a  = ((tenkan + kijun) / 2).shift(26)
        span_b  = mid_hl(df, 52).shift(26)
        chikou  = df["close"].shift(-26)
        return {"tenkan": tenkan, "kijun": kijun,
                "span_a": span_a, "span_b": span_b, "chikou": chikou}

    @staticmethod
    def pivot_points(df: pd.DataFrame) -> Dict[str, float]:
        last    = df.iloc[-1]
        h, l, c = float(last["high"]), float(last["low"]), float(last["close"])
        pp  = (h + l + c) / 3
        r1  = 2*pp - l;    s1 = 2*pp - h
        r2  = pp + (h-l);  s2 = pp - (h-l)
        r3  = h + 2*(pp-l);s3 = l - 2*(h-pp)
        return {"pp":pp,"r1":r1,"r2":r2,"r3":r3,"s1":s1,"s2":s2,"s3":s3}

    @staticmethod
    def camarilla_pivots(df: pd.DataFrame) -> Dict[str, float]:
        last    = df.iloc[-1]
        h, l, c = float(last["high"]), float(last["low"]), float(last["close"])
        diff    = h - l
        return {
            "R4": c + diff*1.1/2,"R3": c + diff*1.1/4,
            "R2": c + diff*1.1/6,"R1": c + diff*1.1/12,
            "S1": c - diff*1.1/12,"S2": c - diff*1.1/6,
            "S3": c - diff*1.1/4,"S4": c - diff*1.1/2,
        }

    @staticmethod
    def lr_slope(series: pd.Series, period: int = 20) -> float:
        y = series.iloc[-period:].values.astype(float)
        x = np.arange(len(y))
        if len(y) < 2:
            return 0.0
        slope = np.polyfit(x, y, 1)[0]
        return float(slope)

    @staticmethod
    def hist_volatility(series: pd.Series, period: int = 20) -> float:
        rets  = np.log(series / series.shift(1)).dropna()
        if len(rets) < period:
            return 0.0
        return float(rets.iloc[-period:].std() * math.sqrt(252) * 100)

    @staticmethod
    def realized_volatility(series: pd.Series, window: int = 5) -> pd.Series:
        rets    = np.log(series / series.shift(1))
        rv      = rets.rolling(window).apply(lambda x: np.sqrt(np.sum(x**2)), raw=True)
        return rv * math.sqrt(252 / window)

    @staticmethod
    def swing_high_low(df: pd.DataFrame, lookback: int = 5) -> Tuple[float, float]:
        highs   = df["high"].values[-lookback*3:]
        lows    = df["low"].values[-lookback*3:]
        if _SCI:
            h_peaks, _ = find_peaks(highs, distance=lookback)
            l_peaks, _ = find_peaks(-lows, distance=lookback)
            sh = float(highs[h_peaks[-1]]) if len(h_peaks) > 0 else float(np.max(highs))
            sl = float(lows[l_peaks[-1]])  if len(l_peaks) > 0 else float(np.min(lows))
        else:
            sh = float(np.max(highs[-lookback*2:]))
            sl = float(np.min(lows[-lookback*2:]))
        return sh, sl

    @staticmethod
    def market_structure(df: pd.DataFrame, lookback: int = 10) -> Dict:
        closes = df["close"].values[-lookback*4:]
        highs  = df["high"].values[-lookback*4:]
        lows   = df["low"].values[-lookback*4:]
        hh = float(np.max(highs[-lookback:])) > float(np.max(highs[-lookback*2:-lookback]))
        hl = float(np.min(lows[-lookback:]))  > float(np.min(lows[-lookback*2:-lookback]))
        lh = float(np.max(highs[-lookback:])) < float(np.max(highs[-lookback*2:-lookback]))
        ll = float(np.min(lows[-lookback:]))  < float(np.min(lows[-lookback*2:-lookback]))
        if hh and hl:   struct = "bullish"
        elif lh and ll: struct = "bearish"
        elif hh or hl:  struct = "weak_bull"
        elif lh or ll:  struct = "weak_bear"
        else:           struct = "range"
        return {"structure": struct, "HH":hh,"HL":hl,"LH":lh,"LL":ll}

    @staticmethod
    def candle_patterns(df: pd.DataFrame) -> Dict[str, Optional[str]]:
        if len(df) < 3:
            return {"engulfing": None, "pin_bar": None, "doji": None, "hammer": None}
        c1 = df.iloc[-2]; c0 = df.iloc[-1]
        body0     = abs(c0["close"] - c0["open"])
        body1     = abs(c1["close"] - c1["open"])
        candle_r0 = c0["high"] - c0["low"] + EPS

        engulfing = None
        if (c1["close"] < c1["open"] and c0["close"] > c0["open"]
                and c0["open"] < c1["close"] and c0["close"] > c1["open"]):
            engulfing = "bull_engulf"
        elif (c1["close"] > c1["open"] and c0["close"] < c0["open"]
                and c0["open"] > c1["close"] and c0["close"] < c1["open"]):
            engulfing = "bear_engulf"

        wick_up   = c0["high"] - max(c0["open"], c0["close"])
        wick_dn   = min(c0["open"], c0["close"]) - c0["low"]
        pin_bar   = None
        if wick_up > 2 * body0 and wick_up > 0.5 * candle_r0:
            pin_bar = "bear_pin"
        elif wick_dn > 2 * body0 and wick_dn > 0.5 * candle_r0:
            pin_bar = "bull_pin"

        doji   = "doji"   if body0 < 0.1 * candle_r0 else None
        hammer = None
        if wick_dn > 2 * body0 and wick_up < 0.5 * body0:
            hammer = "hammer"
        elif wick_up > 2 * body0 and wick_dn < 0.5 * body0:
            hammer = "shooting_star"

        return {"engulfing": engulfing, "pin_bar": pin_bar,
                "doji": doji, "hammer": hammer}

    @staticmethod
    def rsi_divergence(df: pd.DataFrame, rsi_vals: pd.Series,
                        lookback: int = 20) -> Optional[str]:
        try:
            prices = df["close"].values[-lookback:]
            rsi_v  = rsi_vals.values[-lookback:]
            if len(prices) < 5 or len(rsi_v) < 5:
                return None
            p_hi   = float(np.max(prices[-lookback//2:])) > float(np.max(prices[:lookback//2]))
            p_lo   = float(np.min(prices[-lookback//2:])) < float(np.min(prices[:lookback//2]))
            r_hi   = float(np.max(rsi_v[-lookback//2:])) > float(np.max(rsi_v[:lookback//2]))
            r_lo   = float(np.min(rsi_v[-lookback//2:])) < float(np.min(rsi_v[:lookback//2]))
            if p_hi and not r_hi:
                return "bearish_divergence"
            if p_lo and not r_lo:
                return "bullish_divergence"
        except Exception:
            pass
        return None

    @staticmethod
    def fibonacci_levels(high: float, low: float,
                          trend: str = "bullish") -> Dict[str, float]:
        diff = high - low
        lvls = [0.0, 0.236, 0.382, 0.5, 0.618, 0.786, 1.0, 1.272, 1.618]
        result = {}
        for lvl in lvls:
            if trend == "bullish":
                result[f"fib_{int(lvl*1000)}"] = high - diff * lvl
            else:
                result[f"fib_{int(lvl*1000)}"] = low + diff * lvl
        return result

    @staticmethod
    def volume_profile(df: pd.DataFrame, n_bins: int = 30) -> Dict:
        if df.empty:
            return {}
        prices    = df["close"].values
        volumes   = df["volume"].values
        bins      = np.linspace(prices.min(), prices.max(), n_bins)
        bin_idx   = np.digitize(prices, bins) - 1
        vol_bins  = np.zeros(n_bins)
        for i, bi in enumerate(bin_idx):
            bi = min(max(bi, 0), n_bins - 1)
            vol_bins[bi] += volumes[i]
        poc_bin   = int(np.argmax(vol_bins))
        poc_price = float(bins[poc_bin])
        total_vol = float(vol_bins.sum())
        cum_vol   = 0.0; vah_i = poc_bin; val_i = poc_bin
        hi_ptr    = poc_bin; lo_ptr = poc_bin
        while cum_vol < 0.7 * total_vol:
            hi_up = vol_bins[hi_ptr+1] if hi_ptr + 1 < n_bins else 0
            lo_dn = vol_bins[lo_ptr-1] if lo_ptr - 1 >= 0     else 0
            if hi_up >= lo_dn and hi_ptr + 1 < n_bins:
                hi_ptr += 1; cum_vol += hi_up; vah_i = hi_ptr
            elif lo_ptr - 1 >= 0:
                lo_ptr -= 1; cum_vol += lo_dn; val_i = lo_ptr
            else:
                break
        hvn_bins = np.argsort(vol_bins)[-5:]
        lvn_bins = np.argsort(vol_bins)[:5]
        return {
            "poc":  poc_price,
            "vah":  float(bins[vah_i]),
            "val":  float(bins[val_i]),
            "hvn":  [float(bins[i]) for i in sorted(hvn_bins)],
            "lvn":  [float(bins[i]) for i in sorted(lvn_bins)],
        }

    @staticmethod
    def institutional_flow(df: pd.DataFrame, period: int = 14) -> float:
        if df.empty or len(df) < period:
            return 0.0
        closes = df["close"].values[-period:]
        vols   = df["volume"].values[-period:]
        opens  = df["open"].values[-period:]
        flow   = 0.0
        for i in range(len(closes)):
            sign  = 1.0 if closes[i] >= opens[i] else -1.0
            flow += sign * vols[i]
        max_flow = float(np.sum(np.abs(vols))) + EPS
        return float(np.clip(flow / max_flow, -1.0, 1.0))

    @staticmethod
    def price_action_score(df: pd.DataFrame, rsi_v: pd.Series,
                            macd_hist: pd.Series, adx_v: pd.Series) -> Tuple[float, float]:
        patterns  = TechnicalCalculator.candle_patterns(df)
        close     = float(df["close"].iloc[-1])
        rsi_last  = float(rsi_v.iloc[-1]) if not rsi_v.empty else 50.0
        macd_last = float(macd_hist.iloc[-1]) if not macd_hist.empty else 0.0
        adx_last  = float(adx_v.iloc[-1]) if not adx_v.empty else 0.0

        buy_score = 0.0; sell_score = 0.0
        if patterns["engulfing"]  == "bull_engulf":  buy_score  += 25
        if patterns["engulfing"]  == "bear_engulf":  sell_score += 25
        if patterns["pin_bar"]    == "bull_pin":     buy_score  += 20
        if patterns["pin_bar"]    == "bear_pin":     sell_score += 20
        if patterns["hammer"]     == "hammer":       buy_score  += 15
        if patterns["hammer"]     == "shooting_star":sell_score += 15
        if rsi_last < 30:  buy_score  += 20
        elif rsi_last > 70:sell_score += 20
        if macd_last > 0:  buy_score  += 10
        elif macd_last < 0:sell_score += 10
        if adx_last > 25:
            buy_score  *= 1.2
            sell_score *= 1.2
        return float(min(buy_score, 100)), float(min(sell_score, 100))


# ==============================================================================
# SECTION 7: VOLATILITY ANALYZER
# ==============================================================================
class VolatilityAnalyzer:
    THRESHOLDS: Dict[str, Dict[str, Tuple[float,float]]] = {
        "commodity":  {"extremely_low":(0,5),"low":(5,10),"normal":(10,18),
                       "elevated":(18,28),"high":(28,40),"extreme":(40,999)},
        "crypto":     {"extremely_low":(0,15),"low":(15,30),"normal":(30,50),
                       "elevated":(50,80),"high":(80,120),"extreme":(120,999)},
        "index":      {"extremely_low":(0,8),"low":(8,14),"normal":(14,22),
                       "elevated":(22,35),"high":(35,55),"extreme":(55,999)},
        "forex":      {"extremely_low":(0,3),"low":(3,6),"normal":(6,10),
                       "elevated":(10,16),"high":(16,25),"extreme":(25,999)},
        "synthetic":  {"extremely_low":(0,30),"low":(30,60),"normal":(60,90),
                       "elevated":(90,130),"high":(130,180),"extreme":(180,999)},
    }

    def classify(self, symbol: str, hist_vol: float) -> Tuple[VolatilityRegime, float]:
        spec   = SYMBOL_REGISTRY.get(symbol)
        cat    = spec.category if spec else "forex"
        thrs   = self.THRESHOLDS.get(cat, self.THRESHOLDS["forex"])
        for regime_name, (lo, hi) in thrs.items():
            if lo <= hist_vol < hi:
                mid_r   = (lo + hi) / 2
                score   = 1.0 - abs(hist_vol - mid_r) / ((hi - lo) / 2 + EPS)
                return VolatilityRegime(regime_name), float(np.clip(score, 0, 1))
        return VolatilityRegime.EXTREME, 0.5

    def score(self, hist_vol: float, symbol: str) -> float:
        regime, conf = self.classify(symbol, hist_vol)
        order = list(VolatilityRegime)
        idx   = order.index(regime)
        return float(idx / (len(order) - 1))

    def is_tradeable(self, symbol: str, hist_vol: float) -> bool:
        regime, _ = self.classify(symbol, hist_vol)
        spec = SYMBOL_REGISTRY.get(symbol)
        profile = spec.volatility_profile if spec else "medium"
        blocked = {
            "low":     [VolatilityRegime.EXTREME],
            "medium":  [VolatilityRegime.EXTREMELY_LOW, VolatilityRegime.EXTREME],
            "high":    [VolatilityRegime.EXTREMELY_LOW],
            "extreme": [],
        }
        return regime not in blocked.get(profile, [])

# ==============================================================================
# SECTION 8: MARKET REGIME DETECTOR
# ==============================================================================
class MarketRegimeDetector:

    def detect(self, df: pd.DataFrame, symbol: str = "") -> Tuple[MarketRegime, float]:
        if df is None or len(df) < MIN_BARS:
            return MarketRegime.NEUTRAL, 0.3
        close  = df["close"]
        adx_v, pdi, mdi = TechnicalCalculator.adx(df, ADX_P)
        adx_last = float(adx_v.iloc[-1]) if not adx_v.empty else 0.0
        pdi_last = float(pdi.iloc[-1])   if not pdi.empty   else 25.0
        mdi_last = float(mdi.iloc[-1])   if not mdi.empty   else 25.0
        ema20_v  = TechnicalCalculator.ema(close, 20)
        ema50_v  = TechnicalCalculator.ema(close, 50)
        e20 = float(ema20_v.iloc[-1]); e50 = float(ema50_v.iloc[-1])
        slope    = TechnicalCalculator.lr_slope(close, 20)
        norm_slp = slope / (float(close.mean()) + EPS) * 100

        is_trending = adx_last > 22
        is_bull     = e20 > e50 and slope > 0 and pdi_last > mdi_last
        is_bear     = e20 < e50 and slope < 0 and mdi_last > pdi_last

        hvol = TechnicalCalculator.hist_volatility(close, 20)
        spec = SYMBOL_REGISTRY.get(symbol)
        cat  = spec.category if spec else "forex"
        vol_thresh = {"commodity":20,"crypto":60,"index":25,"forex":12,"synthetic":100}
        is_volatile = hvol > vol_thresh.get(cat, 20)

        if is_trending and is_bull:
            conf = min(1.0, adx_last / 50)
            return MarketRegime.TRENDING_BULL, round(conf, 3)
        if is_trending and is_bear:
            conf = min(1.0, adx_last / 50)
            return MarketRegime.TRENDING_BEAR, round(conf, 3)
        if is_volatile:
            return MarketRegime.VOLATILE, 0.6
        if adx_last < 18:
            bb_u, bb_m, bb_l = TechnicalCalculator.bollinger_bands(close, BB_P)
            bb_width = float((bb_u.iloc[-1] - bb_l.iloc[-1]) / (bb_m.iloc[-1] + EPS))
            conf = max(0.3, 1.0 - bb_width * 3)
            return MarketRegime.RANGING, round(conf, 3)
        return MarketRegime.NEUTRAL, 0.3

# ==============================================================================
# SECTION 9: SESSION ANALYZER
# ==============================================================================
class SessionAnalyzer:
    SESSIONS: Dict[str, Tuple[int, int]] = {
        "ASIA":     (0, 9),
        "LONDON":   (7, 16),
        "NEW_YORK": (13, 22),
        "OVERLAP":  (13, 16),
    }
    KILL_ZONES: Dict[str, Tuple[int, int, int]] = {
        "LONDON_OPEN":    (7, 9,   30),
        "LONDON_CLOSE":   (15, 16, 30),
        "NEW_YORK_OPEN":  (13, 15, 30),
        "ASIA_OPEN":      (0,  2,  30),
        "LONDON_NY_OVLP": (13, 16,  0),
    }

    def current_session(self, dt: Optional[datetime] = None) -> TradingSession:
        if dt is None:
            dt = datetime.utcnow()
        h = dt.hour
        if 13 <= h < 16:
            return TradingSession.OVERLAP
        if 13 <= h < 22:
            return TradingSession.NEW_YORK
        if 7 <= h < 16:
            return TradingSession.LONDON
        if 0 <= h < 9:
            return TradingSession.ASIA
        return TradingSession.OFF_PEAK

    def is_kill_zone(self, dt: Optional[datetime] = None) -> Tuple[bool, str]:
        if dt is None:
            dt = datetime.utcnow()
        h = dt.hour; m = dt.minute
        for name, (sh, eh, sm) in self.KILL_ZONES.items():
            if sh <= h < eh:
                if sm == 0 or m >= sm:
                    return True, name
        return False, ""

    def session_bias(self, symbol: str,
                      dt: Optional[datetime] = None) -> Tuple[float, str]:
        if dt is None:
            dt = datetime.utcnow()
        session = self.current_session(dt)
        spec    = SYMBOL_REGISTRY.get(symbol)
        if not spec:
            return 1.0, session.value
        if session.value in spec.avoid_sessions:
            return 0.5, session.value
        if session.value in spec.optimal_sessions or "ALL" in spec.optimal_sessions:
            return 1.3, session.value
        return 1.0, session.value

    def session_volatility_mult(self, symbol: str) -> float:
        session = self.current_session()
        mults = {
            TradingSession.OVERLAP:  1.4,
            TradingSession.NEW_YORK: 1.2,
            TradingSession.LONDON:   1.1,
            TradingSession.ASIA:     0.9,
            TradingSession.OFF_PEAK: 0.7,
        }
        base = mults.get(session, 1.0)
        spec = SYMBOL_REGISTRY.get(symbol)
        if spec and spec.is_24h:
            base = max(base, 1.0)
        return base

# ==============================================================================
# SECTION 10: LIQUIDITY ANALYZER
# ==============================================================================
class LiquidityAnalyzer:

    def find_order_blocks(self, df: pd.DataFrame,
                           lookback: int = 50) -> Tuple[List[Dict], List[Dict]]:
        bull_obs: List[Dict] = []; bear_obs: List[Dict] = []
        window = df.iloc[-lookback:] if len(df) >= lookback else df
        for i in range(1, len(window) - 2):
            c = window.iloc[i]
            n = window.iloc[i+1]
            if c["close"] < c["open"] and n["close"] > n["open"]:
                if n["close"] > c["open"]:
                    bull_obs.append({
                        "top":    float(c["open"]),
                        "bottom": float(c["close"]),
                        "mid":    float((c["open"] + c["close"]) / 2),
                        "idx":    i, "strength": float(abs(c["close"] - c["open"])),
                    })
            elif c["close"] > c["open"] and n["close"] < n["open"]:
                if n["close"] < c["open"]:
                    bear_obs.append({
                        "top":    float(c["close"]),
                        "bottom": float(c["open"]),
                        "mid":    float((c["open"] + c["close"]) / 2),
                        "idx":    i, "strength": float(abs(c["close"] - c["open"])),
                    })
        bull_obs.sort(key=lambda x: x["strength"], reverse=True)
        bear_obs.sort(key=lambda x: x["strength"], reverse=True)
        return bull_obs[:5], bear_obs[:5]

    def find_fair_value_gaps(self, df: pd.DataFrame,
                              lookback: int = 50) -> Tuple[List[Dict], List[Dict]]:
        bull_fvgs: List[Dict] = []; bear_fvgs: List[Dict] = []
        window = df.iloc[-lookback:] if len(df) >= lookback else df
        for i in range(1, len(window) - 1):
            prev = window.iloc[i-1]; curr = window.iloc[i]; nxt = window.iloc[i+1]
            if curr["low"] > prev["high"]:
                bull_fvgs.append({
                    "bottom": float(prev["high"]),
                    "top":    float(curr["low"]),
                    "mid":    float((prev["high"] + curr["low"]) / 2),
                    "filled": float(nxt["low"]) <= float(prev["high"]),
                })
            elif curr["high"] < prev["low"]:
                bear_fvgs.append({
                    "top":    float(prev["low"]),
                    "bottom": float(curr["high"]),
                    "mid":    float((prev["low"] + curr["high"]) / 2),
                    "filled": float(nxt["high"]) >= float(prev["low"]),
                })
        return [x for x in bull_fvgs if not x["filled"]][-5:], \
               [x for x in bear_fvgs if not x["filled"]][-5:]

    def detect_liquidity_sweeps(self, df: pd.DataFrame,
                                  lookback: int = 20) -> Tuple[Optional[float], Optional[float]]:
        if len(df) < lookback + 2:
            return None, None
        window     = df.iloc[-lookback-2:-2]
        recent     = df.iloc[-2:]
        prev_high  = float(window["high"].max())
        prev_low   = float(window["low"].min())
        swept_high = float(recent["high"].max()) > prev_high
        swept_low  = float(recent["low"].min())  < prev_low
        return (prev_high if swept_high else None,
                prev_low  if swept_low  else None)

    def premium_discount_zone(self, current_price: float,
                               swing_high: float, swing_low: float) -> str:
        if swing_high <= swing_low:
            return "neutral"
        eq   = (swing_high + swing_low) / 2
        pct  = (current_price - swing_low) / (swing_high - swing_low + EPS)
        if pct > 0.618:
            return "premium"
        elif pct < 0.382:
            return "discount"
        return "equilibrium"

    def compute_liquidity_score(self, current_price: float,
                                 bull_obs: List[Dict], bear_obs: List[Dict],
                                 fvg_bull: List[Dict], fvg_bear: List[Dict],
                                 liq_above: Optional[float],
                                 liq_below: Optional[float]) -> float:
        score = 0.5
        for ob in bull_obs:
            if ob["bottom"] <= current_price <= ob["top"]:
                score += 0.15
        for ob in bear_obs:
            if ob["bottom"] <= current_price <= ob["top"]:
                score -= 0.15
        if liq_above and abs(current_price - liq_above) / current_price < 0.003:
            score += 0.1
        if liq_below and abs(current_price - liq_below) / current_price < 0.003:
            score += 0.1
        return float(np.clip(score, 0.0, 1.0))

# ==============================================================================
# SECTION 11: PIP LOT ENGINE
# ==============================================================================
class PipLotEngine:

    def pip_value(self, symbol: str, lot: float,
                   account_currency: str = "USD") -> float:
        spec = SYMBOL_REGISTRY.get(symbol)
        if not spec:
            return 0.0
        return round(spec.pip_value_per_lot * lot, 4)

    def pips_to_price(self, symbol: str, pips: float) -> float:
        spec = SYMBOL_REGISTRY.get(symbol)
        if not spec:
            return pips * 0.0001
        return round(pips * spec.pip_size, 6)

    def price_to_pips(self, symbol: str, price_diff: float) -> float:
        spec = SYMBOL_REGISTRY.get(symbol)
        if not spec:
            return price_diff / 0.0001
        return round(price_diff / (spec.pip_size + EPS), 2)

    def compute_margin(self, symbol: str, lot: float, price: float,
                        leverage: int = 100) -> float:
        spec = SYMBOL_REGISTRY.get(symbol)
        if not spec:
            return 0.0
        notional = lot * spec.contract_size * price
        return round(notional * (spec.margin_pct / 100), 2)

    def compute_pnl(self, symbol: str, lot: float,
                     entry: float, current: float,
                     direction: str = "BUY") -> float:
        pips = self.price_to_pips(symbol, abs(current - entry))
        if direction == "BUY":
            sign = 1.0 if current >= entry else -1.0
        else:
            sign = 1.0 if current <= entry else -1.0
        return round(sign * self.pip_value(symbol, lot) * pips, 2)

    def compute_swap(self, symbol: str, lot: float,
                      direction: str, days: int = 1) -> float:
        spec = SYMBOL_REGISTRY.get(symbol)
        if not spec:
            return 0.0
        rate = spec.swap_long if direction == "BUY" else spec.swap_short
        return round(rate * lot * days, 4)

    def ai_dynamic_lot(self, symbol: str, balance: float,
                        confidence: float = 0.6, vol_score: float = 0.5,
                        session_mult: float = 1.0, streak: int = 0,
                        drawdown_pct: float = 0.0) -> float:
        spec = SYMBOL_REGISTRY.get(symbol)
        if not spec:
            return 0.01

        # Base lot from balance tiers
        tiers = [
            (10,    50,   0.01),
            (50,    100,  0.02),
            (100,   200,  0.03),
            (200,   500,  0.05),
            (500,   1000, 0.08),
            (1000,  2000, 0.10),
            (2000,  5000, 0.20),
            (5000,  10000,0.50),
            (10000, 25000,1.00),
            (25000, 999999999,2.00),
        ]
        base_lot = 0.01
        for lo, hi, lot_base in tiers:
            if lo <= balance < hi:
                base_lot = lot_base
                break

        # Confidence multiplier
        if confidence >= 0.85:   conf_m = 1.5
        elif confidence >= 0.75: conf_m = 1.2
        elif confidence >= 0.65: conf_m = 1.0
        elif confidence >= 0.55: conf_m = 0.8
        else:                    conf_m = 0.6

        # Volatility multiplier
        vol_m = 1.4 - vol_score * 0.8

        # Session multiplier
        sess_m = session_mult

        # Streak multiplier
        if streak >= 5:    streak_m = 1.3
        elif streak >= 3:  streak_m = 1.1
        elif streak >= 0:  streak_m = 1.0
        elif streak >= -3: streak_m = 0.8
        else:              streak_m = 0.6

        # Drawdown multiplier
        if drawdown_pct >= 20.0:   dd_m = 0.3
        elif drawdown_pct >= 15.0: dd_m = 0.5
        elif drawdown_pct >= 10.0: dd_m = 0.7
        elif drawdown_pct >= 5.0:  dd_m = 0.85
        else:                       dd_m = 1.0

        raw_lot = base_lot * conf_m * vol_m * sess_m * streak_m * dd_m
        steps   = round(raw_lot / spec.lot_step)
        final   = steps * spec.lot_step
        final   = round(max(spec.min_lot, min(spec.max_lot, final)), 2)
        return final

    def estimate_tp_sl_price(self, symbol: str, entry_price: float,
                              direction: str, sl_pips: Optional[int] = None,
                              rr: Optional[float] = None) -> Tuple[float, float]:
        spec = SYMBOL_REGISTRY.get(symbol)
        if not spec:
            return entry_price, entry_price
        sl_p = sl_pips or spec.default_sl_pips
        rr_r = rr or spec.tp_rr_ratio
        sl_price = entry_price - self.pips_to_price(symbol, sl_p) \
                   if direction == "BUY" else \
                   entry_price + self.pips_to_price(symbol, sl_p)
        tp_price = entry_price + self.pips_to_price(symbol, sl_p * rr_r) \
                   if direction == "BUY" else \
                   entry_price - self.pips_to_price(symbol, sl_p * rr_r)
        return round(tp_price, spec.pip_digits), round(sl_price, spec.pip_digits)


# ==============================================================================
# SECTION 12: UTILITIES
# ==============================================================================
def normalize_symbol_name(name: str) -> Optional[str]:
    sym_upper = name.strip().upper()
    if sym_upper in SYMBOL_REGISTRY:
        return sym_upper
    return SYMBOL_ALIASES.get(sym_upper)

def get_spec(symbol: str) -> Optional[SymbolSpec]:
    canon = normalize_symbol_name(symbol)
    return SYMBOL_REGISTRY.get(canon) if canon else None

def round_to_step(value: float, step: float) -> float:
    if step <= 0:
        return value
    return round(round(value / step) * step, 10)

def format_price(symbol: str, price: float) -> str:
    spec = SYMBOL_REGISTRY.get(symbol)
    digits = spec.pip_digits if spec else 5
    return f"{price:.{digits}f}"

def safe_float(val: Any, default: float = 0.0) -> float:
    try:
        return float(val)
    except Exception:
        return default

def compute_spread_cost(symbol: str, lot: float, spread_pips: Optional[float] = None) -> float:
    spec = SYMBOL_REGISTRY.get(symbol)
    if not spec:
        return 0.0
    sp = spread_pips if spread_pips is not None else spec.spread_max_pips
    pip_eng = PipLotEngine()
    return round(pip_eng.pip_value(symbol, lot) * sp, 4)

def is_market_open(symbol: str, dt: Optional[datetime] = None) -> bool:
    if dt is None:
        dt = datetime.utcnow()
    spec = SYMBOL_REGISTRY.get(symbol)
    if not spec:
        return True
    if spec.is_24h or spec.is_synthetic:
        return True
    # Index market hours approx (weekdays 13:30–21:00 UTC)
    if spec.category == "index":
        if dt.weekday() >= 5:
            return False
        return 13 <= dt.hour < 21
    return dt.weekday() < 5

def compute_risk_reward(entry: float, sl: float, tp: float) -> float:
    risk   = abs(entry - sl)
    reward = abs(tp - entry)
    if risk < EPS:
        return 0.0
    return round(reward / risk, 3)

# ==============================================================================
# SECTION 13: SYMBOL INTELLIGENCE ENGINE (ORCHESTRATOR)
# ==============================================================================
class SymbolIntelligenceEngine:

    def __init__(self):
        self.yf_fetcher      = YFinanceFetcher()
        self.cg_fetcher      = CoinGeckoFetcher()
        self.av_fetcher      = AlphaVantageFetcher()
        self.deriv_fetcher   = DerivFetcher()
        self.news_fetcher    = NewsApiFetcher()
        self.tech_calc       = TechnicalCalculator()
        self.vol_analyzer    = VolatilityAnalyzer()
        self.regime_detector = MarketRegimeDetector()
        self.session_analyzer= SessionAnalyzer()
        self.liq_analyzer    = LiquidityAnalyzer()
        self.pip_engine      = PipLotEngine()

    def _fetch_ohlcv(self, symbol: str, timeframe: str = "H1",
                     limit: int = 300) -> Optional[pd.DataFrame]:
        spec = SYMBOL_REGISTRY.get(symbol)
        if not spec:
            return None
        # Priority chain: yfinance → AlphaVantage → CoinGecko → Deriv → None
        if spec.category == "synthetic":
            gran_map = {"M15": 900, "H1": 3600, "H4": 14400, "D1": 86400}
            gran = gran_map.get(timeframe, 3600)
            return self.deriv_fetcher.fetch_candles_sync(symbol, gran, limit)

        if spec.category == "crypto":
            df = self.yf_fetcher.fetch_ohlcv(symbol, timeframe, limit)
            if df is not None and not df.empty:
                return df
            return self.cg_fetcher.fetch_ohlcv(symbol, days=90)

        if spec.category == "forex":
            df = self.yf_fetcher.fetch_ohlcv(symbol, timeframe, limit)
            if df is not None and not df.empty:
                return df
            base = spec.base_currency
            quote = spec.quote_currency
            interval_map = {"M15":"15min","H1":"60min","H4":"60min","D1":"daily"}
            iv = interval_map.get(timeframe, "60min")
            return self.av_fetcher.fetch_fx_intraday(base, quote, iv)

        # Commodity / Index
        df = self.yf_fetcher.fetch_ohlcv(symbol, timeframe, limit)
        return df

    def _fetch_realtime_quote(self, symbol: str) -> Optional[RealtimeQuote]:
        spec = SYMBOL_REGISTRY.get(symbol)
        if not spec:
            return None
        if spec.category == "synthetic":
            return self.deriv_fetcher.fetch_realtime_tick(symbol)
        if spec.category == "crypto":
            q = self.cg_fetcher.fetch_price(symbol)
            if q:
                return q
        return self.yf_fetcher.fetch_realtime_price(symbol)

    def build_technical_snapshot(self, symbol: str, timeframe: str = "H1",
                                   limit: int = 300) -> Optional[TechnicalSnapshot]:
        df = self._fetch_ohlcv(symbol, timeframe, limit)
        if df is None or len(df) < MIN_BARS:
            return None
        close = df["close"]
        snap  = TechnicalSnapshot(symbol=symbol, timeframe=timeframe,
                                   timestamp=datetime.utcnow(),
                                   current_price=float(close.iloc[-1]))
        snap.day_high  = float(df["high"].max())
        snap.day_low   = float(df["low"].min())

        # RSI
        rsi_s = TechnicalCalculator.rsi(close)
        snap.rsi = round(float(rsi_s.iloc[-1]), 3)

        # MACD
        ml, ms, mh = TechnicalCalculator.macd(close)
        snap.macd_line   = round(float(ml.iloc[-1]), 6)
        snap.macd_signal = round(float(ms.iloc[-1]), 6)
        snap.macd_hist   = round(float(mh.iloc[-1]), 6)
        snap.macd_bias   = "BULL" if snap.macd_hist > 0 else "BEAR"

        # ADX
        adx_v, pdi_v, mdi_v = TechnicalCalculator.adx(df)
        snap.adx      = round(float(adx_v.iloc[-1]), 3)
        snap.plus_di  = round(float(pdi_v.iloc[-1]), 3)
        snap.minus_di = round(float(mdi_v.iloc[-1]), 3)
        snap.is_trending = snap.adx > 22

        # ATR
        atr_v = TechnicalCalculator.atr(df)
        snap.atr     = round(float(atr_v.iloc[-1]), 6)
        snap.atr_pct = round(snap.atr / (snap.current_price + EPS) * 100, 4)

        # EMAs
        snap.ema20  = round(float(TechnicalCalculator.ema(close, EMA20).iloc[-1]), 6)
        snap.ema50  = round(float(TechnicalCalculator.ema(close, EMA50).iloc[-1]), 6)
        snap.ema100 = round(float(TechnicalCalculator.ema(close, EMA100).iloc[-1]), 6)
        if snap.ema20 > snap.ema50 > snap.ema100:
            snap.ema_alignment = "BULLISH"
        elif snap.ema20 < snap.ema50 < snap.ema100:
            snap.ema_alignment = "BEARISH"
        else:
            snap.ema_alignment = "MIXED"
        snap.price_vs_ema20 = round((snap.current_price - snap.ema20) / (snap.ema20 + EPS) * 100, 4)

        # Bollinger Bands
        bb_u, bb_m, bb_l = TechnicalCalculator.bollinger_bands(close)
        snap.bb_upper = round(float(bb_u.iloc[-1]), 6)
        snap.bb_mid   = round(float(bb_m.iloc[-1]), 6)
        snap.bb_lower = round(float(bb_l.iloc[-1]), 6)
        bb_range      = snap.bb_upper - snap.bb_lower
        snap.bb_width = round(bb_range / (snap.bb_mid + EPS), 4)
        snap.bb_position = round((snap.current_price - snap.bb_lower) / (bb_range + EPS), 4)

        # VWAP
        try:
            vwap_v, vwap_u, vwap_l = TechnicalCalculator.vwap(df)
            snap.vwap          = round(float(vwap_v.iloc[-1]), 6)
            snap.price_vs_vwap = round((snap.current_price - snap.vwap) / (snap.vwap + EPS) * 100, 4)
        except Exception:
            snap.vwap = snap.current_price

        # Regime
        regime, regime_conf = self.regime_detector.detect(df, symbol)
        snap.regime            = regime.value
        snap.regime_confidence = regime_conf
        snap.trend_strength    = round(snap.adx / 50, 3)

        # Volatility
        hv1 = TechnicalCalculator.hist_volatility(close, 20)
        hv7 = TechnicalCalculator.hist_volatility(close, 60)
        hv30= TechnicalCalculator.hist_volatility(close, 120)
        snap.hist_vol_1d   = round(hv1, 3)
        snap.hist_vol_7d   = round(hv7, 3)
        snap.hist_vol_30d  = round(hv30, 3)
        vol_regime, _ = self.vol_analyzer.classify(symbol, hv1)
        snap.vol_regime = vol_regime.value
        snap.vol_score  = round(self.vol_analyzer.score(hv1, symbol), 3)

        # Volume
        if "volume" in df.columns and df["volume"].sum() > 0:
            avg_vol = df["volume"].rolling(20).mean().iloc[-1]
            cur_vol = df["volume"].iloc[-1]
            snap.volume_ratio = round(float(cur_vol) / (float(avg_vol) + EPS), 3)
            snap.vol_spike    = snap.volume_ratio > 2.0
        snap.inst_flow = round(TechnicalCalculator.institutional_flow(df), 3)

        # Session
        sess_bias, sess_name = self.session_analyzer.session_bias(symbol)
        snap.session      = sess_name
        snap.session_bias = sess_bias
        kz, kz_name       = self.session_analyzer.is_kill_zone()
        snap.kill_zone    = kz
        snap.kill_zone_name = kz_name

        # Swing High/Low
        snap.swing_high, snap.swing_low = TechnicalCalculator.swing_high_low(df)

        # Liquidity
        bull_obs, bear_obs = self.liq_analyzer.find_order_blocks(df)
        snap.order_blocks_bullish = bull_obs
        snap.order_blocks_bearish = bear_obs
        fvg_bull, fvg_bear = self.liq_analyzer.find_fair_value_gaps(df)
        snap.fvgs_bullish = fvg_bull
        snap.fvgs_bearish = fvg_bear
        liq_above, liq_below = self.liq_analyzer.detect_liquidity_sweeps(df)
        snap.liquidity_above = liq_above
        snap.liquidity_below = liq_below
        snap.premium_discount_zone = self.liq_analyzer.premium_discount_zone(
            snap.current_price, snap.swing_high, snap.swing_low)
        snap.liquidity_score = self.liq_analyzer.compute_liquidity_score(
            snap.current_price, bull_obs, bear_obs, fvg_bull, fvg_bear, liq_above, liq_below)

        # Candle Patterns
        patterns = TechnicalCalculator.candle_patterns(df)
        snap.engulfing = patterns.get("engulfing")
        snap.pin_bar   = patterns.get("pin_bar")

        # RSI Divergence
        snap.rsi_divergence = TechnicalCalculator.rsi_divergence(df, rsi_s)

        # Volume Profile
        try:
            vp = TechnicalCalculator.volume_profile(df)
            snap.poc = vp.get("poc"); snap.vah = vp.get("vah"); snap.val = vp.get("val")
        except Exception:
            pass

        # Price Action Score
        snap.price_action_score_buy, snap.price_action_score_sell = \
            TechnicalCalculator.price_action_score(df, rsi_s, mh, adx_v)

        return snap

    def get_market_sentiment(self, symbol: str) -> MarketSentiment:
        cached = CACHE.get("sentiment", symbol, 1800)
        if cached:
            return cached
        headlines  = self.news_fetcher.fetch_headlines(symbol, 20)
        news_score = self.news_fetcher.compute_sentiment_score(headlines)
        fear_greed = 50.0
        if symbol in CRYPTO_SYMBOLS:
            fear_greed = self.cg_fetcher.get_fear_greed_proxy()
        bull_pct   = round(50 + news_score * 30, 2)
        bear_pct   = round(100 - bull_pct, 2)
        s = MarketSentiment(
            symbol=symbol, bullish_pct=bull_pct, bearish_pct=bear_pct,
            news_score=round(news_score, 4), fear_greed=fear_greed,
            headlines=headlines[:5],
        )
        CACHE.set("sentiment", symbol, s)
        return s

# ==============================================================================
# SECTION 14: MARKET SCANNER
# ==============================================================================
class MarketScanner:

    def __init__(self, engine: SymbolIntelligenceEngine):
        self.engine = engine
        self._lock  = threading.RLock()

    def scan_symbol(self, symbol: str) -> Dict:
        try:
            quote = self.engine._fetch_realtime_quote(symbol)
            snap  = self.engine.build_technical_snapshot(symbol, "H1")
            result = {
                "symbol":    symbol,
                "timestamp": datetime.utcnow().isoformat(),
                "price":     quote.mid if quote else (snap.current_price if snap else 0.0),
                "change_pct":quote.change_pct if quote else 0.0,
                "regime":    snap.regime if snap else "neutral",
                "adx":       snap.adx if snap else 0.0,
                "rsi":       snap.rsi if snap else 50.0,
                "vol_regime":snap.vol_regime if snap else "normal",
                "session":   snap.session if snap else "OFF_PEAK",
                "kill_zone": snap.kill_zone if snap else False,
                "pa_buy":    snap.price_action_score_buy  if snap else 0.0,
                "pa_sell":   snap.price_action_score_sell if snap else 0.0,
                "inst_flow": snap.inst_flow if snap else 0.0,
                "valid":     quote.valid if quote else False,
            }
            return result
        except Exception as e:
            return {"symbol": symbol, "error": str(e), "valid": False}

    def scan_all(self, symbols: Optional[List[str]] = None) -> List[Dict]:
        targets = symbols or ALL_SYMBOLS
        results: List[Dict] = []
        threads: List[threading.Thread] = []
        with self._lock:
            def _run(sym):
                r = self.scan_symbol(sym)
                with self._lock:
                    results.append(r)
            for s in targets:
                t = threading.Thread(target=_run, args=(s,), daemon=True)
                threads.append(t)
                t.start()
            for t in threads:
                t.join(timeout=30)
        results.sort(key=lambda x: x.get("pa_buy", 0) + x.get("pa_sell", 0), reverse=True)
        return results

    def top_opportunities(self, min_pa_score: float = 50.0,
                           n: int = 5) -> List[Dict]:
        all_results = self.scan_all()
        opps = [
            r for r in all_results
            if r.get("valid", False)
            and (r.get("pa_buy", 0) >= min_pa_score or r.get("pa_sell", 0) >= min_pa_score)
        ]
        return opps[:n]

# ==============================================================================
# SECTION 15: FULL ANALYSIS BUILDER
# ==============================================================================
class FullAnalysisBuilder:

    def __init__(self, engine: SymbolIntelligenceEngine):
        self.engine    = engine
        self.pip_engine= PipLotEngine()

    def build(self, symbol: str, balance: float = 1000.0,
               confidence: float = 0.65) -> FullSymbolAnalysis:
        errors: List[str] = []
        spec  = SYMBOL_REGISTRY.get(symbol)
        quote = None
        try:
            quote = self.engine._fetch_realtime_quote(symbol)
        except Exception as e:
            errors.append(f"quote_error: {e}")

        snap_h4 = None; snap_h1 = None; snap_m15 = None
        try:
            snap_h4  = self.engine.build_technical_snapshot(symbol, "H4")
        except Exception as e:
            errors.append(f"h4_error: {e}")
        try:
            snap_h1  = self.engine.build_technical_snapshot(symbol, "H1")
        except Exception as e:
            errors.append(f"h1_error: {e}")
        try:
            snap_m15 = self.engine.build_technical_snapshot(symbol, "M15")
        except Exception as e:
            errors.append(f"m15_error: {e}")

        sentiment = None
        try:
            sentiment = self.engine.get_market_sentiment(symbol)
        except Exception as e:
            errors.append(f"sentiment_error: {e}")

        sess_mult = (self.engine.session_analyzer.session_volatility_mult(symbol)
                     if spec else 1.0)
        vol_s     = snap_h1.vol_score if snap_h1 else 0.5

        lots = {}
        for bal in [100, 500, 1000, 5000, 10000]:
            lots[bal] = self.pip_engine.ai_dynamic_lot(
                symbol, float(bal), confidence, vol_s, sess_mult)

        is_entry = False
        if snap_h1:
            is_entry = (
                snap_h1.kill_zone and
                snap_h1.adx > 22 and
                (snap_h1.price_action_score_buy >= 50 or snap_h1.price_action_score_sell >= 50) and
                snap_h1.vol_regime not in ["extremely_low", "extreme"]
            )

        return FullSymbolAnalysis(
            symbol=symbol, spec=spec, quote=quote,
            technical_h4=snap_h4, technical_h1=snap_h1, technical_m15=snap_m15,
            sentiment=sentiment,
            lot_100=lots[100], lot_500=lots[500], lot_1000=lots[1000],
            lot_5000=lots[5000], lot_10000=lots[10000],
            optimal_entry=is_entry,
            data_source=("yfinance" if spec and spec.yf_ticker else "deriv"),
            error_messages=errors,
        )


# ==============================================================================
# SECTION 16: PUBLIC API FUNCTIONS
# ==============================================================================
_ENGINE: Optional[SymbolIntelligenceEngine] = None
_SCANNER: Optional[MarketScanner]           = None
_BUILDER: Optional[FullAnalysisBuilder]     = None
_INIT_LOCK = threading.Lock()

def _get_engine() -> SymbolIntelligenceEngine:
    global _ENGINE, _SCANNER, _BUILDER
    if _ENGINE is None:
        with _INIT_LOCK:
            if _ENGINE is None:
                _ENGINE  = SymbolIntelligenceEngine()
                _SCANNER = MarketScanner(_ENGINE)
                _BUILDER = FullAnalysisBuilder(_ENGINE)
    return _ENGINE

def get_realtime_quote(symbol: str) -> Optional[RealtimeQuote]:
    canon = normalize_symbol_name(symbol)
    if not canon:
        logger.error(f"Unknown symbol: {symbol}")
        return None
    e = _get_engine()
    return e._fetch_realtime_quote(canon)

def get_ohlcv(symbol: str, timeframe: str = "H1",
               limit: int = 300) -> Optional[pd.DataFrame]:
    canon = normalize_symbol_name(symbol)
    if not canon:
        return None
    e = _get_engine()
    return e._fetch_ohlcv(canon, timeframe, limit)

def get_technical_snapshot(symbol: str,
                             timeframe: str = "H1") -> Optional[TechnicalSnapshot]:
    canon = normalize_symbol_name(symbol)
    if not canon:
        return None
    e = _get_engine()
    return e.build_technical_snapshot(canon, timeframe)

def get_sentiment(symbol: str) -> Optional[MarketSentiment]:
    canon = normalize_symbol_name(symbol)
    if not canon:
        return None
    e = _get_engine()
    return e.get_market_sentiment(canon)

def get_full_analysis(symbol: str, balance: float = 1000.0,
                       confidence: float = 0.65) -> Optional[FullSymbolAnalysis]:
    canon = normalize_symbol_name(symbol)
    if not canon:
        return None
    _get_engine()
    return _BUILDER.build(canon, balance, confidence)

def scan_all_symbols() -> List[Dict]:
    _get_engine()
    return _SCANNER.scan_all()

def top_trade_opportunities(min_score: float = 50.0, n: int = 5) -> List[Dict]:
    _get_engine()
    return _SCANNER.top_opportunities(min_score, n)

def get_lot_size(symbol: str, balance: float, confidence: float = 0.65,
                  vol_score: float = 0.5, session_mult: float = 1.0,
                  streak: int = 0, drawdown_pct: float = 0.0) -> float:
    canon = normalize_symbol_name(symbol)
    if not canon:
        return 0.01
    pip_eng = PipLotEngine()
    return pip_eng.ai_dynamic_lot(canon, balance, confidence, vol_score,
                                   session_mult, streak, drawdown_pct)

def get_symbol_spec(symbol: str) -> Optional[SymbolSpec]:
    return get_spec(symbol)

def get_pip_value(symbol: str, lot: float) -> float:
    canon = normalize_symbol_name(symbol)
    if not canon:
        return 0.0
    return PipLotEngine().pip_value(canon, lot)

def get_pnl(symbol: str, lot: float, entry: float,
             current: float, direction: str = "BUY") -> float:
    canon = normalize_symbol_name(symbol)
    if not canon:
        return 0.0
    return PipLotEngine().compute_pnl(canon, lot, entry, current, direction)

def get_tp_sl(symbol: str, entry_price: float,
               direction: str, sl_pips: Optional[int] = None,
               rr: Optional[float] = None) -> Tuple[float, float]:
    canon = normalize_symbol_name(symbol)
    if not canon:
        return entry_price, entry_price
    return PipLotEngine().estimate_tp_sl_price(canon, entry_price, direction, sl_pips, rr)

def get_margin(symbol: str, lot: float, price: float,
                leverage: int = 100) -> float:
    canon = normalize_symbol_name(symbol)
    if not canon:
        return 0.0
    return PipLotEngine().compute_margin(canon, lot, price, leverage)

def check_market_open(symbol: str) -> bool:
    canon = normalize_symbol_name(symbol)
    return is_market_open(canon or symbol)

def get_current_session() -> str:
    s = SessionAnalyzer()
    return s.current_session().value

def get_cache_stats() -> Dict:
    return CACHE.stats()

def flush_cache() -> None:
    global CACHE
    CACHE = CacheEngine()

# ==============================================================================
# SECTION 17: SYMBOL REPORT FORMATTER
# ==============================================================================
def format_symbol_report(analysis: FullSymbolAnalysis) -> str:
    lines = []
    sym = analysis.symbol
    spec = analysis.spec
    lines.append("=" * 72)
    lines.append(f"  NANOBOT SYMBOL REPORT — {sym}")
    if spec:
        lines.append(f"  {spec.display_name} | Category: {spec.category.upper()}")
    lines.append(f"  Generated: {analysis.analysis_time.strftime('%Y-%m-%d %H:%M:%S')} UTC")
    lines.append("=" * 72)

    if analysis.quote:
        q = analysis.quote
        lines.append(f"\n[PRICE]  Bid={q.bid:.5f}  Ask={q.ask:.5f}  Mid={q.mid:.5f}")
        lines.append(f"         Spread={q.spread_pips:.2f} pips | Change={q.change_pct:+.4f}%")
        lines.append(f"         Source: {q.source} | Valid: {q.valid}")

    for tf, snap in [("H4", analysis.technical_h4), ("H1", analysis.technical_h1),
                     ("M15", analysis.technical_m15)]:
        if snap is None:
            continue
        lines.append(f"\n[{tf}]  Regime={snap.regime.upper()}  ADX={snap.adx:.1f}"
                     f"  RSI={snap.rsi:.1f}  MACD_bias={snap.macd_bias}")
        lines.append(f"       EMA={snap.ema_alignment}  ATR={snap.atr:.5f}"
                     f"  Vol={snap.vol_regime.upper()}")
        lines.append(f"       PA_buy={snap.price_action_score_buy:.0f}%"
                     f"  PA_sell={snap.price_action_score_sell:.0f}%"
                     f"  Inst_flow={snap.inst_flow:+.3f}")
        lines.append(f"       Session={snap.session}  KillZone={snap.kill_zone}"
                     f"  {'['+snap.kill_zone_name+']' if snap.kill_zone_name else ''}")
        lines.append(f"       OBs_bull={len(snap.order_blocks_bullish)}"
                     f"  OBs_bear={len(snap.order_blocks_bearish)}"
                     f"  FVG_bull={len(snap.fvgs_bullish)}"
                     f"  FVG_bear={len(snap.fvgs_bearish)}")
        if snap.rsi_divergence:
            lines.append(f"       [!] RSI Divergence: {snap.rsi_divergence}")
        if snap.engulfing:
            lines.append(f"       [!] Pattern: {snap.engulfing}")
        if snap.pin_bar:
            lines.append(f"       [!] Pin Bar: {snap.pin_bar}")

    if analysis.sentiment:
        s = analysis.sentiment
        lines.append(f"\n[SENTIMENT]  Bull={s.bullish_pct:.1f}%  Bear={s.bearish_pct:.1f}%"
                     f"  NewsScore={s.news_score:+.3f}  FearGreed={s.fear_greed:.0f}")

    lines.append(f"\n[LOT SIZES (AI Dynamic)]")
    lines.append(f"  $100→{analysis.lot_100}  $500→{analysis.lot_500}"
                 f"  $1k→{analysis.lot_1000}  $5k→{analysis.lot_5000}"
                 f"  $10k→{analysis.lot_10000}")
    lines.append(f"\n[OPTIMAL ENTRY: {'YES ✓' if analysis.optimal_entry else 'NO'}]")

    if analysis.error_messages:
        lines.append(f"\n[WARNINGS]")
        for err in analysis.error_messages:
            lines.append(f"  ! {err}")

    lines.append("=" * 72)
    return "\n".join(lines)

# ==============================================================================
# SECTION 18: SELF-TEST / __MAIN__
# ==============================================================================
def _run_self_test():
    print("\n" + "=" * 70)
    print("  NANOBOT SYMBOL_INFO.PY — SELF-TEST")
    print("=" * 70)

    # 1. Symbol registry
    assert len(SYMBOL_REGISTRY) == 9, f"Expected 9 symbols, got {len(SYMBOL_REGISTRY)}"
    print(f"[OK] Registry: {len(SYMBOL_REGISTRY)} symbols")

    # 2. Normalization
    assert normalize_symbol_name("gold")   == "XAUUSDm"
    assert normalize_symbol_name("BTC")    == "BTCUSDm"
    assert normalize_symbol_name("nasdaq") == "USTECm"
    assert normalize_symbol_name("V75")    == "VOLATILITY75"
    print("[OK] Symbol normalization")

    # 3. Pip engine
    pip = PipLotEngine()
    pv = pip.pip_value("EURUSDm", 1.0)
    assert pv == 10.0, f"Expected 10.0, got {pv}"
    pv_jpy = pip.pip_value("USDJPYm", 1.0)
    assert pv_jpy > 0, "JPY pip value must be positive"
    print("[OK] PipLotEngine")

    # 4. Lot sizing
    lot = pip.ai_dynamic_lot("XAUUSDm", 1000.0, confidence=0.70)
    assert 0.01 <= lot <= 5.0, f"Bad lot: {lot}"
    lot_big = pip.ai_dynamic_lot("XAUUSDm", 25000.0, confidence=0.80)
    assert lot_big >= lot, "Larger balance should yield >= lot"
    print(f"[OK] AI Lot sizing — $1k→{lot}  $25k→{lot_big}")

    # 5. Volatility analyzer
    va = VolatilityAnalyzer()
    reg, conf = va.classify("EURUSDm", 7.5)
    assert isinstance(reg, VolatilityRegime)
    print(f"[OK] VolatilityAnalyzer — EURUSD hv=7.5% → {reg.value}")

    # 6. Session
    sa = SessionAnalyzer()
    sess = sa.current_session()
    print(f"[OK] Session: {sess.value}")
    kz, kz_name = sa.is_kill_zone()
    print(f"[OK] Kill zone: {kz} {kz_name}")

    # 7. Cache
    CACHE.set("test", "ping", {"value": 42})
    result = CACHE.get("test", "ping", 60)
    assert result and result["value"] == 42
    print("[OK] Cache engine")

    # 8. Technical Calculator with synthetic data
    np.random.seed(42)
    n = 200
    prices = pd.Series(100 + np.cumsum(np.random.randn(n) * 0.5))
    df_test = pd.DataFrame({
        "open":   prices - 0.1,
        "high":   prices + 0.5,
        "low":    prices - 0.5,
        "close":  prices,
        "volume": np.random.randint(100, 5000, n).astype(float),
    })
    rsi_out  = TechnicalCalculator.rsi(prices)
    assert not rsi_out.dropna().empty
    macd_l, macd_s, macd_h = TechnicalCalculator.macd(prices)
    assert not macd_l.dropna().empty
    adx_o, pdi_o, mdi_o = TechnicalCalculator.adx(df_test)
    assert not adx_o.dropna().empty
    bb_u, bb_m, bb_l = TechnicalCalculator.bollinger_bands(prices)
    assert float(bb_u.iloc[-1]) >= float(bb_l.iloc[-1])
    patterns = TechnicalCalculator.candle_patterns(df_test)
    assert "engulfing" in patterns
    vp = TechnicalCalculator.volume_profile(df_test)
    assert "poc" in vp
    print("[OK] TechnicalCalculator — RSI, MACD, ADX, BB, Patterns, VolumeProfile")

    # 9. Market regime
    mrd = MarketRegimeDetector()
    regime, conf = mrd.detect(df_test, "EURUSDm")
    assert isinstance(regime, MarketRegime)
    print(f"[OK] MarketRegimeDetector → {regime.value} (conf={conf:.2f})")

    # 10. Liquidity
    la = LiquidityAnalyzer()
    bull_obs, bear_obs = la.find_order_blocks(df_test)
    fvg_b, fvg_bear    = la.find_fair_value_gaps(df_test)
    print(f"[OK] LiquidityAnalyzer — OBs_bull={len(bull_obs)} OBs_bear={len(bear_obs)}"
          f" FVG_bull={len(fvg_b)}")

    # 11. Fibonacci
    fibs = TechnicalCalculator.fibonacci_levels(2000.0, 1900.0)
    assert "fib_382" in fibs
    print("[OK] Fibonacci levels")

    # 12. P&L and Margin
    pnl = pip.compute_pnl("EURUSDm", 1.0, 1.1000, 1.1050, "BUY")
    assert pnl > 0, f"Expected profit, got {pnl}"
    margin = pip.compute_margin("EURUSDm", 1.0, 1.1000, 100)
    assert margin > 0
    print(f"[OK] P&L={pnl}  Margin={margin}")

    # Summary
    print("\n" + "=" * 70)
    print("  ALL SELF-TESTS PASSED ✓")
    print("=" * 70)
    print(f"  Cache stats: {CACHE.stats()}")
    print(f"  Symbols: {', '.join(ALL_SYMBOLS)}")
    print("=" * 70 + "\n")


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "test":
        _run_self_test()
    elif len(sys.argv) > 1:
        sym   = sys.argv[1]
        bal   = float(sys.argv[2]) if len(sys.argv) > 2 else 1000.0
        print(f"\nFetching full analysis for {sym} (balance={bal})...")
        analysis = get_full_analysis(sym, balance=bal)
        if analysis:
            print(format_symbol_report(analysis))
        else:
            print(f"Could not analyse {sym}")
    else:
        _run_self_test()
