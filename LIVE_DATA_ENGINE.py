#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
================================================================================
LIVE_DATA_ENGINE.PY — NANOBOT AI REAL-TIME DATA PIPELINE v1.0
================================================================================
Toleo   : 1.0.0
Tarehe  : 2026

KANUNI KUU — KABLA YA KUSOMA CHOCHOTE:
───────────────────────────────────────
Faili hii HAIFANYI simulation. HAIFANYI backtest. HAITENGENEZI data ya bandia.

Kila nambari inayotoka hapa imetoka MOJA KWA MOJA kutoka:
  → mt5.copy_rates_from_pos()     ← OHLCV halisi kutoka broker
  → mt5.symbol_info_tick()        ← Bei ya live ya sasa hivi
  → mt5.account_info()            ← Balance/Equity ya akaunti yako
  → mt5.positions_get()           ← Trades zako zilizo wazi sasa

Kama MT5 haipo au haijaunganika → Engine inasimama na inaeleza sababu.
HAIJARIBU kuendelea na data ya kufabuliwa. KAMWE.

MUUNDO (Layers 4):
───────────────────
  LAYER 1: MT5ConnectionManager   — Unganika + angalia afya ya muunganiko
  LAYER 2: LiveTickFeed           — Bei ya sasa kwa kila symbol (kila sekunde)
  LAYER 3: LiveOHLCVFeed          — Candles halisi (M1→D1) kutoka broker
  LAYER 4: LiveAccountMonitor     — Balance, Equity, Positions za akaunti

BROKER SUPPORT:
───────────────
  ✅ Exness MT5     — XAUUSDm, EURUSDm, GBPUSDm, USDJPYm, BTCUSDm, n.k
  ✅ Deriv MT5      — XAUUSD, EURUSD, GBPUSD, Volatility 75 Index, n.k
  ✅ Deriv Synthetic— V75, V90, Crash 500, Boom 500, Step Index (via MT5)

JINSI YA KUTUMIA (ndani ya TRADE_EXECUTOR):
────────────────────────────────────────────
  from LIVE_DATA_ENGINE import LiveDataEngine, get_live_engine

  engine = get_live_engine()
  ok, msg = engine.connect(login=123456, password="pass", server="Exness-MT5Real4")

  # Pata bei ya sasa
  tick = engine.get_tick("XAUUSDm")
  print(tick.bid, tick.ask, tick.spread_pips)

  # Pata candles halisi
  df = engine.get_ohlcv("XAUUSDm", "H1", bars=200)

  # Pata hali ya akaunti
  account = engine.get_account()
  print(account.balance, account.equity)
================================================================================
"""
from __future__ import annotations

import logging
import threading
import time
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

# ── MetaTrader5 — REQUIRED ────────────────────────────────────────────────────
try:
    import MetaTrader5 as mt5
    _MT5_AVAILABLE = True
except ImportError:
    mt5 = None
    _MT5_AVAILABLE = False

# ── NanoBot CONFIG ────────────────────────────────────────────────────────────
try:
    import CONFIG as cfg
    _CFG = True
except ImportError:
    cfg = None
    _CFG = False

# =============================================================================
# LOGGER
# =============================================================================

logger = logging.getLogger("NanoBot_LiveData")
if not logger.handlers:
    _fmt = logging.Formatter(
        "[%(asctime)s] %(levelname)-8s %(name)s: %(message)s",
        "%Y-%m-%d %H:%M:%S"
    )
    _sh = logging.StreamHandler()
    _sh.setFormatter(_fmt)
    logger.addHandler(_sh)
    try:
        _fh = logging.FileHandler("live_data.log", encoding="utf-8")
        _fh.setFormatter(_fmt)
        logger.addHandler(_fh)
    except Exception:
        pass
logger.setLevel(logging.INFO)

# =============================================================================
# TIMEFRAME MAP — MT5 constants
# =============================================================================

TF_MAP: Dict[str, int] = {}
if _MT5_AVAILABLE:
    TF_MAP = {
        "M1"  : mt5.TIMEFRAME_M1,
        "M5"  : mt5.TIMEFRAME_M5,
        "M15" : mt5.TIMEFRAME_M15,
        "M30" : mt5.TIMEFRAME_M30,
        "H1"  : mt5.TIMEFRAME_H1,
        "H4"  : mt5.TIMEFRAME_H4,
        "D1"  : mt5.TIMEFRAME_D1,
        "W1"  : mt5.TIMEFRAME_W1,
        "MN1" : mt5.TIMEFRAME_MN1,
    }

# Bars za chini zinazohitajika kwa kila timeframe ili uchambuzi ufanye kazi
TF_MIN_BARS: Dict[str, int] = {
    "M1": 100, "M5": 100, "M15": 100, "M30": 100,
    "H1": 200, "H4": 200, "D1": 100, "W1": 52, "MN1": 24,
}

# Cache TTL kwa sekunde — data inabaki valid kwa muda huu
TF_CACHE_TTL: Dict[str, float] = {
    "M1": 10.0, "M5": 20.0, "M15": 45.0, "M30": 90.0,
    "H1": 300.0, "H4": 900.0, "D1": 3600.0, "W1": 86400.0, "MN1": 259200.0,
}

TICK_CACHE_TTL  : float = 1.0    # Bei ya sasa inabaki valid sekunde 1
ACCOUNT_CACHE_TTL: float = 5.0   # Account data inabaki valid sekunde 5

# =============================================================================
# DATA STRUCTURES
# =============================================================================

@dataclass
class LiveTick:
    """Bei ya sasa halisi kutoka MT5 — kila kitu ni data ya kweli."""
    symbol      : str
    bid         : float
    ask         : float
    last        : float
    time        : datetime
    spread_pips : float
    pip_size    : float
    fetched_at  : float = field(default_factory=time.time)

    @property
    def mid(self) -> float:
        return round((self.bid + self.ask) / 2, 8)

    def is_fresh(self, max_age_sec: float = 2.0) -> bool:
        return (time.time() - self.fetched_at) <= max_age_sec

    def spread_is_ok(self, max_spread_pips: float) -> bool:
        return self.spread_pips <= max_spread_pips


@dataclass
class LiveAccount:
    """Hali ya akaunti halisi kutoka MT5."""
    login           : int
    server          : str
    balance         : float
    equity          : float
    margin          : float
    free_margin     : float
    margin_level    : float   # %
    profit          : float   # P&L ya positions zilizo wazi
    currency        : str
    leverage        : int
    is_demo         : bool
    fetched_at      : float = field(default_factory=time.time)

    @property
    def drawdown_pct(self) -> float:
        if self.balance <= 0:
            return 0.0
        return round((self.balance - self.equity) / self.balance * 100, 2)

    @property
    def free_margin_pct(self) -> float:
        if self.equity <= 0:
            return 0.0
        return round(self.free_margin / self.equity * 100, 2)

    def is_fresh(self, max_age_sec: float = 10.0) -> bool:
        return (time.time() - self.fetched_at) <= max_age_sec


@dataclass
class LivePosition:
    """Position moja iliyofunguliwa — data halisi kutoka MT5."""
    ticket          : int
    symbol          : str
    direction       : str     # BUY | SELL
    volume          : float
    open_price      : float
    current_price   : float
    sl              : float
    tp              : float
    profit          : float
    swap            : float
    magic           : int
    comment         : str
    open_time       : datetime


@dataclass
class ConnectionStatus:
    """Hali ya muunganiko na MT5."""
    connected       : bool
    login           : int
    server          : str
    terminal_build  : int
    ping_ms         : float
    last_check      : float = field(default_factory=time.time)
    error_msg       : str   = ""

    @property
    def is_healthy(self) -> bool:
        return self.connected and self.ping_ms < 500


# =============================================================================
# LAYER 1: MT5 CONNECTION MANAGER
# =============================================================================

class MT5ConnectionManager:
    """
    Inasimamia muunganiko na MT5 — connection moja imara na reliable.

    Inafanya:
    - Kuunganika na broker (initialize + login)
    - Kuangalia afya ya muunganiko kila sekunde 30
    - Kuunganika upya kama connection imevunjika
    - Kutoa makosa wazi badala ya kuendelea na data ya uongo
    """

    HEALTH_CHECK_INTERVAL = 30.0   # Angalia kila sekunde 30
    MAX_RECONNECT_ATTEMPTS = 5
    RECONNECT_DELAY = 3.0

    def __init__(self):
        self._lock          = threading.Lock()
        self._connected     = False
        self._status        = None
        self._login         = 0
        self._password      = ""
        self._server        = ""
        self._mt5_path      = ""
        self._health_thread = None
        self._running       = False

    @property
    def is_connected(self) -> bool:
        return self._connected and _MT5_AVAILABLE

    def connect(
        self,
        login    : int,
        password : str,
        server   : str,
        mt5_path : str = "",
    ) -> Tuple[bool, str]:
        """
        Unganika na MT5 broker.

        Returns: (success, message)
        """
        if not _MT5_AVAILABLE:
            msg = ("❌ MetaTrader5 library haijainstallwa.\n"
                   "Weka: pip install MetaTrader5")
            logger.error(msg)
            return False, msg

        self._login    = login
        self._password = password
        self._server   = server
        self._mt5_path = mt5_path

        with self._lock:
            return self._do_connect()

    def _do_connect(self) -> Tuple[bool, str]:
        """Fanya muunganiko halisi na MT5."""
        # Fungua MT5
        init_kwargs = {}
        if self._mt5_path:
            init_kwargs["path"] = self._mt5_path

        if not mt5.initialize(**init_kwargs):
            err = mt5.last_error()
            msg = f"❌ mt5.initialize() imeshindwa: {err}"
            logger.error(msg)
            self._connected = False
            return False, msg

        # Login na broker
        ok = mt5.login(
            login    = self._login,
            password = self._password,
            server   = self._server,
        )

        if not ok:
            err = mt5.last_error()
            mt5.shutdown()
            msg = f"❌ Login imeshindwa (login={self._login}, server={self._server}): {err}"
            logger.error(msg)
            self._connected = False
            return False, msg

        # Angalia muunganiko
        info = mt5.terminal_info()
        acct = mt5.account_info()

        if not info or not acct:
            mt5.shutdown()
            msg = "❌ Imeshindwa kupata terminal/account info baada ya login"
            logger.error(msg)
            self._connected = False
            return False, msg

        self._connected = True
        self._status = ConnectionStatus(
            connected     = True,
            login         = acct.login,
            server        = acct.server,
            terminal_build= info.build,
            ping_ms       = 0.0,
        )

        logger.info(
            "✅ MT5 imeunganika | Login=%d | Server=%s | "
            "Balance=%.2f %s | %s | Build=%d",
            acct.login, acct.server,
            acct.balance, acct.currency,
            "DEMO" if acct.trade_mode == 0 else "LIVE",
            info.build,
        )

        # Anza health check thread
        self._start_health_monitor()

        return True, f"✅ Imeunganika: {acct.server} (login={acct.login})"

    def disconnect(self):
        """Kata muunganiko na MT5 kwa usalama."""
        self._running = False
        if self._connected and _MT5_AVAILABLE:
            mt5.shutdown()
            self._connected = False
            logger.info("MT5 imekatika")

    def get_status(self) -> Optional[ConnectionStatus]:
        return self._status

    def _start_health_monitor(self):
        """Anza thread ya kuangalia afya ya muunganiko."""
        if self._health_thread and self._health_thread.is_alive():
            return
        self._running = True
        self._health_thread = threading.Thread(
            target  = self._health_loop,
            daemon  = True,
            name    = "MT5HealthMonitor",
        )
        self._health_thread.start()
        logger.debug("Health monitor thread imeanza")

    def _health_loop(self):
        """Loop ya kuangalia muunganiko — inafanya kazi nyuma."""
        while self._running:
            time.sleep(self.HEALTH_CHECK_INTERVAL)
            if not self._running:
                break
            self._check_health()

    def _check_health(self):
        """Angalia kama MT5 bado imeunganika."""
        if not _MT5_AVAILABLE:
            return
        try:
            t_start = time.time()
            info = mt5.terminal_info()
            ping  = (time.time() - t_start) * 1000

            if not info or not info.connected:
                logger.warning("⚠️ MT5 imepoteza muunganiko — inajaribu upya...")
                self._connected = False
                self._attempt_reconnect()
            else:
                if self._status:
                    self._status.ping_ms    = round(ping, 1)
                    self._status.last_check = time.time()
                    self._status.connected  = True
                logger.debug("MT5 Health OK | ping=%.1fms", ping)

        except Exception as e:
            logger.warning("Health check error: %s", e)
            self._connected = False

    def _attempt_reconnect(self):
        """Jaribu kuunganika tena baada ya kupoteza muunganiko."""
        for attempt in range(1, self.MAX_RECONNECT_ATTEMPTS + 1):
            logger.info("Reconnect jaribio %d/%d...",
                        attempt, self.MAX_RECONNECT_ATTEMPTS)
            time.sleep(self.RECONNECT_DELAY * attempt)

            ok, msg = self._do_connect()
            if ok:
                logger.info("✅ Reconnect imefanikiwa")
                return

        logger.error("❌ Reconnect imeshindwa mara %d — angalia MT5 yako",
                     self.MAX_RECONNECT_ATTEMPTS)


# =============================================================================
# LAYER 2: LIVE TICK FEED — Bei ya sasa halisi
# =============================================================================

class LiveTickFeed:
    """
    Inatoa bei ya sasa (bid/ask/spread) kutoka MT5 moja kwa moja.

    HAKUNA simulation. HAKUNA approximation.
    Kila tick imetoka kwa: mt5.symbol_info_tick()
    """

    def __init__(self, connection: MT5ConnectionManager):
        self._conn   = connection
        self._cache  : Dict[str, LiveTick] = {}
        self._lock   = threading.Lock()

    def get_tick(self, symbol: str) -> Optional[LiveTick]:
        """
        Pata bei ya sasa ya symbol.

        Inajua:
        - Cache ya sekunde 1 ili kuepuka calls nyingi sana
        - Kama MT5 haijibu → rudisha None (SIKO NA DATA — si data ya bandia)
        """
        if not self._conn.is_connected:
            logger.warning("LiveTick: MT5 haijaunganika — hakuna bei kwa %s", symbol)
            return None

        with self._lock:
            # Angalia cache
            cached = self._cache.get(symbol)
            if cached and cached.is_fresh(TICK_CACHE_TTL):
                return cached

        # Pata bei mpya kutoka MT5
        try:
            raw = mt5.symbol_info_tick(symbol)
            if raw is None:
                # Jaribu kuwezesha symbol kwanza
                mt5.symbol_select(symbol, True)
                time.sleep(0.1)
                raw = mt5.symbol_info_tick(symbol)

            if raw is None:
                logger.warning("LiveTick: MT5 haijatoa data kwa %s — symbol ipo?", symbol)
                return None

            # Pata pip size kutoka CONFIG au hesabu
            pip_size = self._get_pip_size(symbol)
            spread_pips = round((raw.ask - raw.bid) / pip_size, 1) if pip_size > 0 else 0.0

            tick = LiveTick(
                symbol      = symbol,
                bid         = raw.bid,
                ask         = raw.ask,
                last        = raw.last,
                time        = datetime.fromtimestamp(raw.time, tz=timezone.utc).replace(tzinfo=None),
                spread_pips = spread_pips,
                pip_size    = pip_size,
                fetched_at  = time.time(),
            )

            with self._lock:
                self._cache[symbol] = tick

            return tick

        except Exception as e:
            logger.error("LiveTick error kwa %s: %s", symbol, e)
            return None

    def get_ticks_bulk(self, symbols: List[str]) -> Dict[str, Optional[LiveTick]]:
        """Pata bei za symbols nyingi kwa wakati mmoja."""
        results = {}
        for sym in symbols:
            results[sym] = self.get_tick(sym)
        return results

    def _get_pip_size(self, symbol: str) -> float:
        """Pata pip size kutoka CONFIG au kutoka MT5 symbol info."""
        # Jaribu kutoka CONFIG kwanza
        if _CFG:
            info = cfg.get_symbol_info(symbol)
            if info:
                return float(info.get("pip_size", 0.0001))

        # Fallback: hesabu kutoka MT5 symbol info
        sym_info = mt5.symbol_info(symbol)
        if sym_info:
            digits = sym_info.digits
            if digits == 3:   return 0.01     # JPY pairs
            if digits == 2:   return 0.1      # Gold/Indices
            if digits == 5:   return 0.0001   # Standard forex
            if digits == 8:   return 0.00001  # Crypto

        return 0.0001   # Default forex


# =============================================================================
# LAYER 3: LIVE OHLCV FEED — Candles halisi kutoka broker
# =============================================================================

class LiveOHLCVFeed:
    """
    Inatoa OHLCV halisi kutoka MT5 kwa timeframes zote.

    CHANZO CHA DATA: mt5.copy_rates_from_pos()
    Hii inatoa candles halisi kutoka broker — sio yfinance, sio simulation.

    Kwa Exness:  XAUUSDm, EURUSDm, n.k — data kamili
    Kwa Deriv:   XAUUSD, EURUSD, Volatility 75 Index — data kamili
    Kwa Synthetic (V75, Crash, Boom): MT5 inatoa data yake mwenyewe
    """

    def __init__(self, connection: MT5ConnectionManager):
        self._conn  = connection
        self._cache : Dict[str, Dict[str, Any]] = {}   # {symbol: {tf: {data, time}}}
        self._lock  = threading.Lock()

    def get_ohlcv(
        self,
        symbol  : str,
        timeframe: str,
        bars    : int = 500,
    ) -> Optional[pd.DataFrame]:
        """
        Pata candles halisi kutoka MT5.

        Returns: DataFrame yenye columns: open, high, low, close, tick_volume, time
        Returns None kama MT5 haijibu au data haitoshi — KAMWE haireturni data bandia.

        Args:
            symbol    : Jina la symbol (e.g. "XAUUSDm", "Volatility 75 Index")
            timeframe : "M1","M5","M15","M30","H1","H4","D1","W1","MN1"
            bars      : Idadi ya candles (default 500)
        """
        if not self._conn.is_connected:
            logger.warning("LiveOHLCV: MT5 haijaunganika — hakuna data kwa %s %s",
                           symbol, timeframe)
            return None

        # Angalia cache
        with self._lock:
            cached = self._cache.get(symbol, {}).get(timeframe)
            if cached:
                age = time.time() - cached["fetched_at"]
                ttl = TF_CACHE_TTL.get(timeframe, 60.0)
                if age < ttl:
                    return cached["data"]

        # Pata data mpya kutoka MT5
        df = self._fetch_from_mt5(symbol, timeframe, bars)

        if df is not None:
            with self._lock:
                if symbol not in self._cache:
                    self._cache[symbol] = {}
                self._cache[symbol][timeframe] = {
                    "data"      : df,
                    "fetched_at": time.time(),
                }

        return df

    def _fetch_from_mt5(
        self,
        symbol    : str,
        timeframe : str,
        bars      : int,
    ) -> Optional[pd.DataFrame]:
        """Fanya MT5 call halisi na rejesha DataFrame."""
        tf_const = TF_MAP.get(timeframe)
        if tf_const is None:
            logger.error("LiveOHLCV: Timeframe '%s' haijulikani", timeframe)
            return None

        try:
            # Wezesha symbol kama haijawezeshwa
            if not mt5.symbol_select(symbol, True):
                logger.warning("LiveOHLCV: Imeshindwa kuweza symbol %s", symbol)

            # ── HAPA NDIPO DATA HALISI INATOKA ──────────────────────────────
            rates = mt5.copy_rates_from_pos(symbol, tf_const, 0, bars)
            # ─────────────────────────────────────────────────────────────────

            if rates is None or len(rates) == 0:
                err = mt5.last_error()
                logger.warning(
                    "LiveOHLCV: MT5 haikutoa data kwa %s %s | error=%s",
                    symbol, timeframe, err
                )
                return None

            # Badilisha kuwa DataFrame
            df = pd.DataFrame(rates)

            # Badilisha time kutoka Unix timestamp
            df["time"] = pd.to_datetime(df["time"], unit="s", utc=True)
            df["time"] = df["time"].dt.tz_localize(None)

            # Hakikisha columns zipo
            required = ["open", "high", "low", "close", "tick_volume", "time"]
            for col in required:
                if col not in df.columns:
                    logger.error("LiveOHLCV: Column '%s' haipo kwenye data ya %s",
                                 col, symbol)
                    return None

            # Angalia bars za chini
            min_bars = TF_MIN_BARS.get(timeframe, 50)
            if len(df) < min_bars:
                logger.warning(
                    "LiveOHLCV: %s %s — bars %d chini ya minimum %d",
                    symbol, timeframe, len(df), min_bars
                )
                # Endelea — ni onyo tu si kizuizi

            # Set index
            df = df.set_index("time").sort_index()

            logger.debug(
                "LiveOHLCV: %s %s — %d candles | "
                "Last close=%.5f | %s UTC",
                symbol, timeframe, len(df),
                df["close"].iloc[-1],
                df.index[-1].strftime("%Y-%m-%d %H:%M"),
            )

            return df

        except Exception as e:
            logger.error("LiveOHLCV error kwa %s %s: %s", symbol, timeframe, e)
            return None

    def get_ohlcv_multi_tf(
        self,
        symbol     : str,
        timeframes : List[str],
        bars       : int = 500,
    ) -> Dict[str, Optional[pd.DataFrame]]:
        """
        Pata candles za timeframes nyingi kwa wakati mmoja.

        Inatumia threads kwa kasi — H1, H4, D1 kwa wakati mmoja.
        """
        import concurrent.futures

        results: Dict[str, Optional[pd.DataFrame]] = {}

        def _fetch(tf):
            return tf, self.get_ohlcv(symbol, tf, bars)

        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as executor:
            futures = {executor.submit(_fetch, tf): tf for tf in timeframes}
            for future in concurrent.futures.as_completed(futures, timeout=30):
                try:
                    tf, df = future.result()
                    results[tf] = df
                except Exception as e:
                    tf = futures[future]
                    logger.error("Multi-TF fetch error kwa %s: %s", tf, e)
                    results[tf] = None

        # Log matokeo
        ok_count = sum(1 for df in results.values() if df is not None)
        logger.info(
            "LiveOHLCV multi-TF: %s — %d/%d timeframes OK",
            symbol, ok_count, len(timeframes)
        )

        return results

    def get_latest_close(self, symbol: str, timeframe: str = "H1") -> Optional[float]:
        """Pata bei ya kufunga ya candle ya mwisho — rahisi na ya haraka."""
        df = self.get_ohlcv(symbol, timeframe, bars=10)
        if df is not None and not df.empty:
            return float(df["close"].iloc[-1])
        return None

    def get_atr(
        self,
        symbol    : str,
        timeframe : str = "H1",
        period    : int = 14,
    ) -> Optional[float]:
        """
        Hesabu ATR halisi kutoka candles za MT5.

        Hii ni muhimu sana kwa SL/TP calculations.
        """
        df = self.get_ohlcv(symbol, timeframe, bars=period + 10)
        if df is None or len(df) < period:
            return None

        # True Range
        high  = df["high"]
        low   = df["low"]
        close = df["close"]

        tr = pd.concat([
            high - low,
            (high - close.shift(1)).abs(),
            (low  - close.shift(1)).abs(),
        ], axis=1).max(axis=1)

        atr = float(tr.rolling(period).mean().iloc[-1])
        return round(atr, 8) if not np.isnan(atr) else None

    def invalidate_cache(self, symbol: str = "", timeframe: str = ""):
        """Futa cache ili kulazimisha data mpya."""
        with self._lock:
            if symbol and timeframe:
                if symbol in self._cache:
                    self._cache[symbol].pop(timeframe, None)
            elif symbol:
                self._cache.pop(symbol, None)
            else:
                self._cache.clear()


# =============================================================================
# LAYER 4: LIVE ACCOUNT MONITOR — Hali ya akaunti halisi
# =============================================================================

class LiveAccountMonitor:
    """
    Inafuatilia hali ya akaunti yako moja kwa moja kutoka MT5.

    DATA HALISI:
    - mt5.account_info()   → balance, equity, margin, n.k
    - mt5.positions_get()  → trades zilizo wazi sasa hivi
    """

    def __init__(self, connection: MT5ConnectionManager):
        self._conn          = connection
        self._account_cache : Optional[LiveAccount] = None
        self._positions_cache: List[LivePosition]   = []
        self._lock          = threading.Lock()

    def get_account(self) -> Optional[LiveAccount]:
        """
        Pata hali ya akaunti kutoka MT5.

        Returns None kama MT5 haijibu — KAMWE haireturni data bandia.
        """
        if not self._conn.is_connected:
            return None

        # Angalia cache
        with self._lock:
            if (self._account_cache and
                    self._account_cache.is_fresh(ACCOUNT_CACHE_TTL)):
                return self._account_cache

        try:
            raw = mt5.account_info()
            if raw is None:
                logger.warning("LiveAccount: mt5.account_info() imerudisha None")
                return None

            account = LiveAccount(
                login        = raw.login,
                server       = raw.server,
                balance      = raw.balance,
                equity       = raw.equity,
                margin       = raw.margin,
                free_margin  = raw.margin_free,
                margin_level = raw.margin_level,
                profit       = raw.profit,
                currency     = raw.currency,
                leverage     = raw.leverage,
                is_demo      = raw.trade_mode == 0,
                fetched_at   = time.time(),
            )

            with self._lock:
                self._account_cache = account

            return account

        except Exception as e:
            logger.error("LiveAccount error: %s", e)
            return None

    def get_positions(
        self,
        symbol : str = "",
        magic  : int = 0,
    ) -> List[LivePosition]:
        """
        Pata trades zilizo wazi kutoka MT5.

        Args:
            symbol : Chuja kwa symbol (wazi = zote)
            magic  : Chuja kwa magic number (0 = zote)
        """
        if not self._conn.is_connected:
            return []

        try:
            # Pata positions kutoka MT5
            if symbol:
                raw_positions = mt5.positions_get(symbol=symbol)
            else:
                raw_positions = mt5.positions_get()

            if raw_positions is None:
                return []

            positions = []
            for p in raw_positions:
                # Filter kwa magic kama imewekwa
                if magic and p.magic != magic:
                    continue

                direction = "BUY" if p.type == mt5.ORDER_TYPE_BUY else "SELL"

                pos = LivePosition(
                    ticket        = p.ticket,
                    symbol        = p.symbol,
                    direction     = direction,
                    volume        = p.volume,
                    open_price    = p.price_open,
                    current_price = p.price_current,
                    sl            = p.sl,
                    tp            = p.tp,
                    profit        = p.profit,
                    swap          = p.swap,
                    magic         = p.magic,
                    comment       = p.comment,
                    open_time     = datetime.fromtimestamp(
                                      p.time, tz=timezone.utc
                                    ).replace(tzinfo=None),
                )
                positions.append(pos)

            with self._lock:
                self._positions_cache = positions

            return positions

        except Exception as e:
            logger.error("LivePositions error: %s", e)
            return []

    def get_total_pnl(self) -> float:
        """P&L ya jumla ya positions zilizo wazi sasa."""
        positions = self.get_positions()
        return round(sum(p.profit + p.swap for p in positions), 2)

    def get_position_count(
        self,
        symbol : str = "",
        magic  : int = 0,
    ) -> int:
        """Hesabu positions zilizo wazi."""
        return len(self.get_positions(symbol=symbol, magic=magic))


# =============================================================================
# MAIN ENGINE — Inachanganya layers zote 4
# =============================================================================

class LiveDataEngine:
    """
    Injini kuu ya data halisi — inachanganya layers zote 4.

    Hii ndiyo class unayoitumia ndani ya TRADE_EXECUTOR na engines zote.

    KANUNI: Kila data inayotoka hapa ni halisi. Kama data haipatikani,
    engine inakuambia wazi badala ya kutoa data ya uongo.

    Mfano wa kutumia:
    ─────────────────
        engine = LiveDataEngine()
        ok, msg = engine.connect(
            login=123456, password="mypass", server="Exness-MT5Real4"
        )

        if ok:
            # Bei ya sasa
            tick = engine.get_tick("XAUUSDm")

            # Candles halisi
            df_h1 = engine.get_ohlcv("XAUUSDm", "H1", bars=200)
            df_h4 = engine.get_ohlcv("XAUUSDm", "H4", bars=200)

            # Multi-TF kwa wakati mmoja
            dfs = engine.get_ohlcv_multi_tf("XAUUSDm", ["M15","H1","H4","D1"])

            # Hali ya akaunti
            account = engine.get_account()
            print(f"Balance: ${account.balance:.2f}")
    """

    def __init__(self):
        self._conn    = MT5ConnectionManager()
        self._ticks   = LiveTickFeed(self._conn)
        self._ohlcv   = LiveOHLCVFeed(self._conn)
        self._account = LiveAccountMonitor(self._conn)

        logger.info(
            "LiveDataEngine v1.0 | MT5=%s",
            "✅ Available" if _MT5_AVAILABLE else "❌ NOT INSTALLED"
        )

    # ── Connection ─────────────────────────────────────────────────────────────

    def connect(
        self,
        login    : int    = 0,
        password : str    = "",
        server   : str    = "",
        mt5_path : str    = "",
    ) -> Tuple[bool, str]:
        """
        Unganika na MT5 broker.

        Kama credentials hazijawekwa, inajaribu kutoka CONFIG.py kwanza.
        """
        # Jaribu CONFIG kama credentials hazijawekwa
        if not login and _CFG:
            accts = cfg.get_active_accounts()
            if accts:
                first = accts[0]
                login    = login    or first.get("LOGIN", 0)
                password = password or first.get("PASSWORD", "")
                server   = server   or first.get("SERVER", "")
                mt5_path = mt5_path or first.get("MT5_PATH", "")
                logger.info(
                    "LiveDataEngine: Kutumia credentials kutoka CONFIG.py "
                    "(broker=%s)", first.get("BROKER", "?")
                )

        if not login:
            return False, "❌ Login haijawekwa — weka kwenye CONFIG.py au pita moja kwa moja"

        return self._conn.connect(login, password, server, mt5_path)

    def connect_account(self, account_dict: Dict[str, Any]) -> Tuple[bool, str]:
        """Unganika kwa kutumia account dict kutoka CONFIG.py."""
        return self._conn.connect(
            login    = account_dict.get("LOGIN", 0),
            password = account_dict.get("PASSWORD", ""),
            server   = account_dict.get("SERVER", ""),
            mt5_path = account_dict.get("MT5_PATH", ""),
        )

    def disconnect(self):
        self._conn.disconnect()

    @property
    def is_connected(self) -> bool:
        return self._conn.is_connected

    # ── Tick Data ──────────────────────────────────────────────────────────────

    def get_tick(self, symbol: str) -> Optional[LiveTick]:
        """Bei ya sasa halisi — bid, ask, spread."""
        return self._ticks.get_tick(symbol)

    def get_ticks(self, symbols: List[str]) -> Dict[str, Optional[LiveTick]]:
        """Bei za symbols nyingi kwa wakati mmoja."""
        return self._ticks.get_ticks_bulk(symbols)

    def get_price(self, symbol: str) -> Optional[float]:
        """Bei ya kati (mid) — rahisi na ya haraka."""
        tick = self.get_tick(symbol)
        return tick.mid if tick else None

    def get_bid(self, symbol: str) -> Optional[float]:
        """Bid price — kwa SELL orders."""
        tick = self.get_tick(symbol)
        return tick.bid if tick else None

    def get_ask(self, symbol: str) -> Optional[float]:
        """Ask price — kwa BUY orders."""
        tick = self.get_tick(symbol)
        return tick.ask if tick else None

    def get_spread(self, symbol: str) -> Optional[float]:
        """Spread kwa pips."""
        tick = self.get_tick(symbol)
        return tick.spread_pips if tick else None

    # ── OHLCV Data ─────────────────────────────────────────────────────────────

    def get_ohlcv(
        self,
        symbol    : str,
        timeframe : str,
        bars      : int = 500,
    ) -> Optional[pd.DataFrame]:
        """
        Candles halisi kutoka MT5.

        Timeframes: "M1","M5","M15","M30","H1","H4","D1","W1","MN1"
        """
        return self._ohlcv.get_ohlcv(symbol, timeframe, bars)

    def get_ohlcv_multi_tf(
        self,
        symbol     : str,
        timeframes : List[str],
        bars       : int = 500,
    ) -> Dict[str, Optional[pd.DataFrame]]:
        """Candles za timeframes nyingi kwa wakati mmoja (parallel)."""
        return self._ohlcv.get_ohlcv_multi_tf(symbol, timeframes, bars)

    def get_atr(
        self,
        symbol    : str,
        timeframe : str = "H1",
        period    : int = 14,
    ) -> Optional[float]:
        """ATR halisi kutoka candles za MT5."""
        return self._ohlcv.get_atr(symbol, timeframe, period)

    def invalidate_cache(self, symbol: str = ""):
        """Laza data mpya iletwe — futa cache."""
        self._ohlcv.invalidate_cache(symbol)

    # ── Account Data ───────────────────────────────────────────────────────────

    def get_account(self) -> Optional[LiveAccount]:
        """Hali kamili ya akaunti halisi."""
        return self._account.get_account()

    def get_balance(self) -> Optional[float]:
        """Balance ya akaunti kwa USD (au currency yako)."""
        acc = self.get_account()
        return acc.balance if acc else None

    def get_equity(self) -> Optional[float]:
        """Equity ya akaunti (balance + P&L ya sasa)."""
        acc = self.get_account()
        return acc.equity if acc else None

    def get_positions(
        self,
        symbol : str = "",
        magic  : int = 0,
    ) -> List[LivePosition]:
        """Trades zilizo wazi kutoka MT5."""
        return self._account.get_positions(symbol=symbol, magic=magic)

    def get_position_count(self, symbol: str = "") -> int:
        """Hesabu trades zilizo wazi."""
        return self._account.get_position_count(symbol=symbol)

    # ── Status na Health ───────────────────────────────────────────────────────

    def get_status(self) -> Dict[str, Any]:
        """Hali kamili ya engine — kwa logs na monitoring."""
        status = self._conn.get_status()
        account = self.get_account()

        return {
            "connected"     : self.is_connected,
            "login"         : status.login if status else 0,
            "server"        : status.server if status else "",
            "ping_ms"       : status.ping_ms if status else 0.0,
            "mt5_available" : _MT5_AVAILABLE,
            "balance"       : account.balance if account else 0.0,
            "equity"        : account.equity if account else 0.0,
            "drawdown_pct"  : account.drawdown_pct if account else 0.0,
            "is_demo"       : account.is_demo if account else True,
            "positions_open": self.get_position_count(),
        }

    def get_full_market_snapshot(
        self,
        symbol    : str,
        timeframes: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """
        Picha kamili ya soko kwa symbol moja — tick + OHLCV + ATR.

        Hii ndiyo inayoitwa na CONTEXT_ANALYZER kwa kila symbol.

        Returns dict yenye data zote zinazohitajika na engines zingine.
        """
        if timeframes is None:
            timeframes = ["M15", "H1", "H4", "D1"]

        tick     = self.get_tick(symbol)
        ohlcv    = self.get_ohlcv_multi_tf(symbol, timeframes, bars=500)
        atr_h1   = self.get_atr(symbol, "H1", period=14)
        atr_h4   = self.get_atr(symbol, "H4", period=14)
        account  = self.get_account()

        snapshot = {
            "symbol"     : symbol,
            "timestamp"  : datetime.now(timezone.utc).replace(tzinfo=None),
            "data_source": "MT5_LIVE",   # Daima — sio simulation

            # Bei ya sasa
            "tick": {
                "bid"         : tick.bid if tick else None,
                "ask"         : tick.ask if tick else None,
                "mid"         : tick.mid if tick else None,
                "spread_pips" : tick.spread_pips if tick else None,
                "is_fresh"    : tick.is_fresh() if tick else False,
            },

            # OHLCV kwa kila timeframe
            "ohlcv"      : ohlcv,

            # ATR halisi
            "atr_h1"     : atr_h1,
            "atr_h4"     : atr_h4,

            # Akaunti
            "account": {
                "balance"    : account.balance if account else None,
                "equity"     : account.equity if account else None,
                "free_margin": account.free_margin if account else None,
            },

            # Quality check — engines zingine zinatumia hii
            "data_quality": {
                "tick_ok"    : tick is not None and tick.is_fresh(),
                "ohlcv_ok"   : {tf: df is not None for tf, df in ohlcv.items()},
                "account_ok" : account is not None,
                "can_analyze": (
                    tick is not None and
                    ohlcv.get("H1") is not None and
                    ohlcv.get("H4") is not None
                ),
            },
        }

        # Log
        quality = snapshot["data_quality"]
        logger.info(
            "MarketSnapshot: %s | Tick=%s | H1=%s | H4=%s | D1=%s | "
            "Price=%.5f | ATR_H1=%.5f",
            symbol,
            "✅" if quality["tick_ok"] else "❌",
            "✅" if quality["ohlcv_ok"].get("H1") else "❌",
            "✅" if quality["ohlcv_ok"].get("H4") else "❌",
            "✅" if quality["ohlcv_ok"].get("D1") else "❌",
            tick.mid if tick else 0,
            atr_h1 or 0,
        )

        return snapshot

    def print_live_status(self):
        """Onyesha hali ya sasa kwenye terminal — kwa monitoring."""
        s = self.get_status()
        account = self.get_account()

        print("\n" + "═" * 60)
        print("  📡 LIVE DATA ENGINE — Hali ya Sasa")
        print("═" * 60)
        print(f"  MT5:        {'✅ Available' if _MT5_AVAILABLE else '❌ HAIJAINSTALLWA'}")
        print(f"  Connection: {'✅ Connected' if s['connected'] else '❌ Disconnected'}")

        if s["connected"]:
            print(f"  Login:      {s['login']}")
            print(f"  Server:     {s['server']}")
            print(f"  Ping:       {s['ping_ms']:.1f}ms")
            print(f"  Mode:       {'📄 DEMO' if s['is_demo'] else '⚡ LIVE'}")

        if account:
            print(f"\n  💰 Akaunti:")
            print(f"     Balance:  ${account.balance:,.2f}")
            print(f"     Equity:   ${account.equity:,.2f}")
            print(f"     Drawdown: {account.drawdown_pct:.2f}%")
            print(f"     Margin:   ${account.margin:,.2f}")
            print(f"     Free:     ${account.free_margin:,.2f} ({account.free_margin_pct:.1f}%)")

        positions = self.get_positions()
        if positions:
            print(f"\n  📊 Positions Wazi: {len(positions)}")
            total_pnl = sum(p.profit for p in positions)
            for p in positions[:5]:
                icon = "🟢" if p.profit >= 0 else "🔴"
                print(f"     {icon} {p.direction:4} {p.symbol:20} "
                      f"vol={p.volume:.3f} P&L=${p.profit:+.2f}")
            print(f"     ─────────────────────────────────────")
            print(f"     Total P&L: ${total_pnl:+.2f}")

        print("═" * 60)


# =============================================================================
# GLOBAL INSTANCE — Tumia hii kote kwenye mfumo
# =============================================================================

_global_engine : Optional[LiveDataEngine] = None
_engine_lock   = threading.Lock()


def get_live_engine() -> LiveDataEngine:
    """
    Pata (au unda) LiveDataEngine moja ya global.

    Tumia hii ndani ya engines zote ili engine moja ishirikiwe:

        from LIVE_DATA_ENGINE import get_live_engine
        engine = get_live_engine()
    """
    global _global_engine
    with _engine_lock:
        if _global_engine is None:
            _global_engine = LiveDataEngine()
        return _global_engine


# =============================================================================
# JINSI YA KUUNGANISHA NA MFUMO WOTE (Mwongozo)
# =============================================================================
#
#  ══════════════════════════════════════════════════════
#  HATUA 1: Ndani ya TRADE_EXECUTOR.__init__()
#  ══════════════════════════════════════════════════════
#     from LIVE_DATA_ENGINE import get_live_engine
#     self._live = get_live_engine()
#
#
#  ══════════════════════════════════════════════════════
#  HATUA 2: Ndani ya TRADE_EXECUTOR.connect()
#  ══════════════════════════════════════════════════════
#     # Unganika kwa kutumia CONFIG.py
#     ok, msg = self._live.connect()   # Inasoma credentials kutoka CONFIG
#     if not ok:
#         logger.error("LiveDataEngine: %s", msg)
#         return False
#
#
#  ══════════════════════════════════════════════════════
#  HATUA 3: Ndani ya _full_cycle() — kwa kila symbol
#  ══════════════════════════════════════════════════════
#     snapshot = self._live.get_full_market_snapshot(
#         symbol     = sym,
#         timeframes = ["M15", "H1", "H4", "D1"],
#     )
#
#     if not snapshot["data_quality"]["can_analyze"]:
#         logger.warning("Hakuna data kwa %s — skipping", sym)
#         continue
#
#     # Tuma data kwenye engines
#     df_h1 = snapshot["ohlcv"]["H1"]
#     df_h4 = snapshot["ohlcv"]["H4"]
#     tick  = snapshot["tick"]
#
#
#  ══════════════════════════════════════════════════════
#  HATUA 4: Ndani ya _refresh_account()
#  ══════════════════════════════════════════════════════
#     account = self._live.get_account()
#     if account:
#         self._balance = account.balance
#         self._equity  = account.equity
#
#
#  ══════════════════════════════════════════════════════
#  HATUA 5: Ndani ya _monitor_cycle() — kwa kila position
#  ══════════════════════════════════════════════════════
#     tick = self._live.get_tick(trade.symbol)
#     if tick and tick.is_fresh():
#         current_price = tick.mid
#         # ... trailing stop, BE, partial close
#
# =============================================================================


# =============================================================================
# MAIN — Majaribio ya live connection
# =============================================================================

if __name__ == "__main__":
    print("\n" + "═" * 65)
    print("  📡 NANOBOT AI — LIVE DATA ENGINE v1.0")
    print("  Majaribio ya muunganiko halisi na MT5")
    print("═" * 65)

    if not _MT5_AVAILABLE:
        print("\n  ❌ MetaTrader5 haijainstallwa!")
        print("  Weka kwa amri hii:")
        print("  pip install MetaTrader5")
        print()
        exit(1)

    engine = LiveDataEngine()

    # Jaribu kuunganika kwa kutumia CONFIG.py
    print("\n  🔌 Inaunganika na MT5 (kutumia CONFIG.py)...")
    ok, msg = engine.connect()

    print(f"\n  {msg}")

    if not ok:
        print("\n  Weka credentials zako kwenye CONFIG.py:")
        print("  ACCOUNT_0['LOGIN']    = nambari yako ya login")
        print("  ACCOUNT_0['PASSWORD'] = password yako")
        print("  ACCOUNT_0['SERVER']   = e.g. 'Exness-MT5Real4'")
        exit(1)

    # Onyesha hali
    engine.print_live_status()

    # Majaribio ya data halisi
    test_symbols = []
    if _CFG:
        syms = cfg.get_active_symbols()
        test_symbols = syms[:3] if syms else ["XAUUSDm"]
    else:
        test_symbols = ["XAUUSDm"]

    print(f"\n  📊 Majaribio ya data halisi kwa symbols: {test_symbols}")
    print("  " + "─" * 60)

    for sym in test_symbols:
        print(f"\n  🔍 {sym}:")

        # Bei ya sasa
        tick = engine.get_tick(sym)
        if tick:
            print(f"     Bid:    {tick.bid:.5f}")
            print(f"     Ask:    {tick.ask:.5f}")
            print(f"     Mid:    {tick.mid:.5f}")
            print(f"     Spread: {tick.spread_pips:.1f} pips")
        else:
            print(f"     ❌ Tick haipatikani")

        # Candles halisi
        for tf in ["M15", "H1", "H4"]:
            df = engine.get_ohlcv(sym, tf, bars=50)
            if df is not None:
                last_close = df["close"].iloc[-1]
                last_time  = df.index[-1].strftime("%Y-%m-%d %H:%M")
                atr = engine.get_atr(sym, tf)
                print(f"     {tf:4}: close={last_close:.5f} | "
                      f"bars={len(df)} | ATR={atr:.5f if atr else 'N/A'} | "
                      f"last={last_time} UTC")
            else:
                print(f"     {tf:4}: ❌ Data haipatikani")

    # Snapshot kamili
    if test_symbols:
        print(f"\n  📸 Full snapshot kwa {test_symbols[0]}:")
        snap = engine.get_full_market_snapshot(
            test_symbols[0], ["M15", "H1", "H4", "D1"]
        )
        dq = snap["data_quality"]
        print(f"     Source:      {snap['data_source']}")
        print(f"     Can analyze: {'✅' if dq['can_analyze'] else '❌'}")
        print(f"     Tick OK:     {'✅' if dq['tick_ok'] else '❌'}")
        for tf, ok_tf in dq["ohlcv_ok"].items():
            print(f"     {tf:4} OK:   {'✅' if ok_tf else '❌'}")

    print("\n" + "═" * 65)
    print("  ✅ LIVE_DATA_ENGINE.py — Imepakiwa bila makosa")
    print("  📡 Data yote imetoka MOJA KWA MOJA kutoka MT5")
    print("  🚫 HAKUNA simulation | HAKUNA yfinance | HAKUNA random")
    print("═" * 65 + "\n")

    engine.disconnect()
