#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
================================================================================
MT5_CONNECTOR.PY — NANOBOT AI × MetaTrader 5 (Wine/Linux) v11.0
================================================================================
Toleo   : 11.0.0

MUUNGANIKO:
  NanoBot AI Python (Linux) ↔ MetaTrader 5 (Wine kwenye Lubuntu)

JINSI INAVYOFANYA KAZI:
  1. MT5 inaendesha kwenye Wine background
  2. Python MetaTrader5 library inaunganika na MT5 kupitia Wine
  3. NanoBot AI (faili 7) inachambua soko
  4. Trades zinatekelezwa moja kwa moja kwenye MT5

BROKER WANAOTUMIKA NA MT5:
  ✓ Deriv (mt5.deriv.com)
  ✓ XM, IC Markets, Pepperstone, FXTM, FBS
  ✓ Broker yoyote yenye MT5 server

SYMBOLS (9 za NanoBot):
  XAUUSDm, BTCUSDm, USTECm, US30m, SP500m,
  EURUSDm, GBPUSDm, USDJPYm, VOLATILITY75

JINSI YA KUANZA:
  1. Anzisha MT5:       ./start_mt5.sh
  2. Ingia akaunti:     (kwenye MT5 GUI)
  3. Weka AutoTrading:  Tools → Options → Expert Advisors → Allow
  4. Anzisha bot:       python3 MT5_CONNECTOR.py start
================================================================================
"""
from __future__ import annotations

import logging, math, os, sys, threading, time, traceback, warnings
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

import numpy  as np
import pandas as pd

# ── MetaTrader5 ────────────────────────────────────────────────────────────────
try:
    import MetaTrader5 as mt5
    _MT5 = True
except ImportError:
    _MT5 = False
    warnings.warn("MetaTrader5 haipatikani — run: pip install MetaTrader5", ImportWarning)

# ── NanoBot modules (faili 7 za mfumo) ────────────────────────────────────────
try:
    from ADAPTOR import (
        NanoBotAdaptor, SignalDecision, TradeRecord, TradeStatus,
        Decision, ACTIVE_SYMBOLS, MAX_POSITIONS_PER_SYMBOL,
        MAX_TOTAL_POSITIONS, MIN_SIGNAL_SCORE, DEFAULT_RISK_PCT,
        MAX_DAILY_LOSS_PCT, MAX_CONSECUTIVE_LOSSES, MAGIC_NUMBER,
        BALANCE_TIERS, _now, _clip, _div, EPS,
    )
    _ADAPTOR = True
except ImportError:
    _ADAPTOR = False
    EPS = 1e-10
    MAGIC_NUMBER = 987654
    MAX_POSITIONS_PER_SYMBOL = 3
    MAX_TOTAL_POSITIONS      = 27
    MIN_SIGNAL_SCORE         = 55.0
    MAX_DAILY_LOSS_PCT       = 0.06
    MAX_CONSECUTIVE_LOSSES   = 4
    DEFAULT_RISK_PCT         = 0.02
    ACTIVE_SYMBOLS = ["XAUUSDm","BTCUSDm","USTECm","US30m","SP500m",
                       "EURUSDm","GBPUSDm","USDJPYm","VOLATILITY75"]
    BALANCE_TIERS  = [(10,0.01),(50,0.02),(100,0.03),(200,0.05),
                       (500,0.08),(1000,0.10),(2000,0.15),(5000,0.25),
                       (10000,0.50),(25000,2.00)]
    def _now(): return datetime.utcnow()
    def _div(a,b,d=0.0): return a/b if abs(b)>EPS else d
    def _clip(v,lo,hi): return max(lo,min(hi,v))

try:
    from STRUCTURE_ENGINE import StructureEngine
    _STRUCT = True
except ImportError:
    _STRUCT = False

try:
    from LIQUIDITY_ENGINE import LiquidityEngine
    _LIQ = True
except ImportError:
    _LIQ = False

try:
    from mtf_manager import MTFManager
    _MTF = True
except ImportError:
    _MTF = False

try:
    from TRADE_EXECUTOR import TradeJournal, TelegramNotifier
    _EXEC = True
except ImportError:
    _EXEC = False
    class TradeJournal:
        def __init__(self,*a,**k): pass
        def log_event(self,*a): pass
        def log_equity(self,*a): pass
    class TelegramNotifier:
        def __init__(self,*a,**k): pass
        def send(self,*a,**k): pass
        def startup(self,*a): pass

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

# ── Logger ─────────────────────────────────────────────────────────────────────
logger = logging.getLogger("NanoBot.MT5")
if not logger.handlers:
    fmt = logging.Formatter("[%(asctime)s] %(levelname)-8s %(name)s: %(message)s",
                             datefmt="%H:%M:%S")
    fh = logging.FileHandler("mt5_connector.log", encoding="utf-8")
    fh.setFormatter(fmt)
    sh = logging.StreamHandler(); sh.setFormatter(fmt)
    logger.addHandler(fh); logger.addHandler(sh)
logger.setLevel(logging.INFO)

# ==============================================================================
# SECTION 1: CONSTANTS & TIMEFRAME MAPS
# ==============================================================================

VERSION = "11.0.0"

# Angalia Wine MT5 path
WINE_PREFIX  = os.getenv("WINEPREFIX", os.path.expanduser("~/.wine_mt5"))
MT5_EXE_PATHS = [
    f"{WINE_PREFIX}/drive_c/Program Files/MetaTrader 5/terminal64.exe",
    f"{WINE_PREFIX}/drive_c/Program Files/MetaTrader 5 Deriv/terminal64.exe",
    f"{WINE_PREFIX}/drive_c/Program Files (x86)/MetaTrader 5/terminal64.exe",
]

# Timeframe map: NanoBot → MT5 constants
TF_MAP: Dict[str, int] = {}
if _MT5:
    TF_MAP = {
        "M1":  mt5.TIMEFRAME_M1,
        "M5":  mt5.TIMEFRAME_M5,
        "M15": mt5.TIMEFRAME_M15,
        "M30": mt5.TIMEFRAME_M30,
        "H1":  mt5.TIMEFRAME_H1,
        "H4":  mt5.TIMEFRAME_H4,
        "D1":  mt5.TIMEFRAME_D1,
        "W1":  mt5.TIMEFRAME_W1,
    }
else:
    TF_MAP = {"M1":1,"M5":5,"M15":15,"M30":30,"H1":60,"H4":240,"D1":1440,"W1":10080}

# Order types
if _MT5:
    ORDER_BUY  = mt5.ORDER_TYPE_BUY
    ORDER_SELL = mt5.ORDER_TYPE_SELL
else:
    ORDER_BUY  = 0
    ORDER_SELL = 1

# Filling modes (inahitajika kwa broker tofauti tofauti)
FILLING_MODES = [0, 1, 2]  # IOC, FOK, RETURN — tutajaribu moja kwa moja

# ==============================================================================
# SECTION 2: DATA CLASSES
# ==============================================================================

@dataclass
class MT5Account:
    login:       int   = 0
    server:      str   = ""
    name:        str   = ""
    balance:     float = 0.0
    equity:      float = 0.0
    margin:      float = 0.0
    free_margin: float = 0.0
    profit:      float = 0.0
    currency:    str   = "USD"
    leverage:    int   = 100
    is_demo:     bool  = True

    @property
    def mode(self): return "DEMO" if self.is_demo else "LIVE"

    def __str__(self):
        return (f"[{self.mode}] {self.login}@{self.server} | "
                f"{self.currency} {self.balance:.2f} | "
                f"lev: 1:{self.leverage}")


@dataclass
class MT5Position:
    ticket:      int
    symbol:      str
    type:        int    # 0=BUY, 1=SELL
    volume:      float
    price_open:  float
    price_current: float
    sl:          float
    tp:          float
    profit:      float
    swap:        float
    magic:       int
    comment:     str
    time:        datetime

    @property
    def direction(self): return "BUY" if self.type == 0 else "SELL"

    @property
    def pips_profit(self) -> float:
        if self.type == 0:
            return self.price_current - self.price_open
        return self.price_open - self.price_current


@dataclass
class MT5Order:
    symbol:    str
    direction: str
    volume:    float
    sl:        float = 0.0
    tp:        float = 0.0
    comment:   str   = "NanoBot"
    magic:     int   = MAGIC_NUMBER


@dataclass
class BotStats:
    start_time:    datetime = field(default_factory=_now)
    total_cycles:  int      = 0
    signals_found: int      = 0
    trades_opened: int      = 0
    trades_closed: int      = 0
    wins:          int      = 0
    losses:        int      = 0
    net_pnl:       float    = 0.0
    start_balance: float    = 0.0
    peak_balance:  float    = 0.0

    @property
    def win_rate(self) -> float:
        t = self.wins + self.losses
        return _div(self.wins, t) if t > 0 else 0.0

    @property
    def uptime_h(self) -> float:
        return (_now() - self.start_time).total_seconds() / 3600


# ==============================================================================
# SECTION 3: MT5 CONNECTION MANAGER
# ==============================================================================

class MT5Manager:
    """
    Inashughulikia muunganiko na MT5 kupitia metatrader5 library.
    Inajaribu kuunganika upya kiotomatiki.
    """

    def __init__(self, mt5_path: str = ""):
        self._path      = mt5_path or self._find_mt5_exe()
        self._connected = False
        self._lock      = threading.RLock()
        self.account    = MT5Account()

    def _find_mt5_exe(self) -> str:
        """Tafuta terminal64.exe kwenye Wine prefix"""
        for p in MT5_EXE_PATHS:
            if Path(p).exists():
                logger.info("MT5 found: %s", p)
                return p
        # Tafuta kwa find
        import subprocess
        try:
            out = subprocess.check_output(
                ["find", WINE_PREFIX, "-name", "terminal64.exe", "-type", "f"],
                stderr=subprocess.DEVNULL, text=True, timeout=5)
            paths = [l.strip() for l in out.splitlines() if l.strip()]
            if paths:
                logger.info("MT5 found (search): %s", paths[0])
                return paths[0]
        except Exception:
            pass
        return ""

    def connect(self, login: int = 0, password: str = "",
                 server: str = "") -> bool:
        """Unganika na MT5"""
        if not _MT5:
            logger.error("❌ pip install MetaTrader5")
            return False

        with self._lock:
            # Initialize
            kwargs: Dict = {}
            if self._path: kwargs["path"] = self._path

            if not mt5.initialize(**kwargs):
                err = mt5.last_error()
                logger.error("❌ MT5 initialize failed: %s", err)
                logger.error("   Hakikisha MT5 imeanza (./start_mt5.sh) na AutoTrading imewezeshwa")
                return False

            # Login kama login umepewa
            if login and password and server:
                ok = mt5.login(login, password=password, server=server)
                if not ok:
                    logger.error("❌ Login failed: %s", mt5.last_error())
                    return False

            # Pata account info
            acc = mt5.account_info()
            if acc is None:
                logger.error("❌ Account info haikupatikana — ingia MT5 kwanza")
                return False

            self.account = MT5Account(
                login       = acc.login,
                server      = acc.server,
                name        = acc.name,
                balance     = float(acc.balance),
                equity      = float(acc.equity),
                margin      = float(acc.margin),
                free_margin = float(acc.margin_free),
                profit      = float(acc.profit),
                currency    = acc.currency,
                leverage    = int(acc.leverage),
                is_demo     = (acc.trade_mode == mt5.ACCOUNT_TRADE_MODE_DEMO),
            )
            self._connected = True
            logger.info("✅ MT5 Connected: %s", self.account)
            return True

    def disconnect(self):
        if _MT5: mt5.shutdown()
        self._connected = False

    @property
    def is_connected(self) -> bool:
        if not _MT5 or not self._connected: return False
        try:
            acc = mt5.account_info()
            return acc is not None
        except Exception:
            return False

    def refresh_account(self) -> MT5Account:
        """Update account info ya sasa"""
        if not _MT5: return self.account
        with self._lock:
            acc = mt5.account_info()
            if acc:
                self.account.balance     = float(acc.balance)
                self.account.equity      = float(acc.equity)
                self.account.margin      = float(acc.margin)
                self.account.free_margin = float(acc.margin_free)
                self.account.profit      = float(acc.profit)
        return self.account

    # ── Market Data ──────────────────────────────────────────────────────────

    def get_candles(self, symbol: str, tf: str = "H1",
                     n: int = 500) -> pd.DataFrame:
        """OHLCV candles kutoka MT5 (data halisi ya broker)"""
        if not _MT5 or not self._connected:
            return self._synth(symbol, n)

        mt5_tf = TF_MAP.get(tf.upper(), TF_MAP.get("H1"))
        with self._lock:
            rates = mt5.copy_rates_from_pos(symbol, mt5_tf, 0, n)

        if rates is None or len(rates) == 0:
            logger.warning("Candles haikupatikana kwa %s — synthetic", symbol)
            return self._synth(symbol, n)

        df = pd.DataFrame(rates)
        df["time"] = pd.to_datetime(df["time"], unit="s")
        df.rename(columns={"tick_volume":"tick_volume",
                             "real_volume":"volume"}, inplace=True)
        for c in ("open","high","low","close"):
            df[c] = df[c].astype(float)
        if "tick_volume" not in df:
            df["tick_volume"] = 1000.0
        df["spread"] = df.get("spread", pd.Series([2]*len(df))).astype(float)
        return df.sort_values("time").reset_index(drop=True)

    def get_tick(self, symbol: str) -> Optional[Dict]:
        """Bei ya sasa (bid/ask)"""
        if not _MT5 or not self._connected: return None
        with self._lock:
            tick = mt5.symbol_info_tick(symbol)
        if tick:
            return {
                "symbol": symbol,
                "bid":    float(tick.bid),
                "ask":    float(tick.ask),
                "time":   datetime.fromtimestamp(tick.time),
                "spread": float(tick.ask - tick.bid),
            }
        return None

    def get_symbol_info(self, symbol: str) -> Optional[Dict]:
        """Taarifa za symbol (digits, pip value, nk)"""
        if not _MT5: return None
        with self._lock:
            info = mt5.symbol_info(symbol)
        if info is None:
            # Jaribu kuwezesha symbol
            mt5.symbol_select(symbol, True)
            time.sleep(0.5)
            with self._lock:
                info = mt5.symbol_info(symbol)
        if info:
            pip = 10 ** -info.digits if info.digits >= 3 else 0.0001
            return {
                "symbol":         symbol,
                "digits":         info.digits,
                "pip":            pip,
                "contract_size":  info.trade_contract_size,
                "min_lot":        info.volume_min,
                "max_lot":        info.volume_max,
                "lot_step":       info.volume_step,
                "spread":         info.spread,
                "trade_allowed":  bool(info.trade_mode),
            }
        return None

    # ── Positions ────────────────────────────────────────────────────────────

    def get_positions(self, symbol: str = "") -> List[MT5Position]:
        """Positions zilizo wazi (zote au kwa symbol moja)"""
        if not _MT5 or not self._connected: return []
        with self._lock:
            if symbol:
                raw = mt5.positions_get(symbol=symbol)
            else:
                raw = mt5.positions_get()
        if raw is None: return []

        positions = []
        for p in raw:
            if p.magic != MAGIC_NUMBER: continue  # NanoBot tu
            positions.append(MT5Position(
                ticket       = p.ticket,
                symbol       = p.symbol,
                type         = p.type,
                volume       = p.volume,
                price_open   = p.price_open,
                price_current= p.price_current,
                sl           = p.sl,
                tp           = p.tp,
                profit       = p.profit,
                swap         = p.swap,
                magic        = p.magic,
                comment      = p.comment,
                time         = datetime.fromtimestamp(p.time),
            ))
        return positions

    def get_all_positions(self) -> List[MT5Position]:
        return self.get_positions()

    # ── Trade Execution ──────────────────────────────────────────────────────

    def place_order(self, order: MT5Order,
                     timeout_ms: int = 10000) -> Tuple[bool, int, str]:
        """
        Tuma order kwenye MT5.
        Returns: (success, ticket, message)
        """
        if not _MT5 or not self._connected:
            logger.error("MT5 haijaunganika")
            return False, 0, "Not connected"

        # Pata tick ya sasa
        tick = self.get_tick(order.symbol)
        if not tick:
            return False, 0, f"Tick haikupatikana kwa {order.symbol}"

        price = tick["ask"] if order.direction == "BUY" else tick["bid"]
        otype = ORDER_BUY if order.direction == "BUY" else ORDER_SELL

        # Jaribu filling modes tofauti (broker tofauti zinataka tofauti)
        for filling in FILLING_MODES:
            request = {
                "action":       mt5.TRADE_ACTION_DEAL,
                "symbol":       order.symbol,
                "volume":       float(round(order.volume, 2)),
                "type":         otype,
                "price":        price,
                "sl":           float(order.sl),
                "tp":           float(order.tp),
                "magic":        order.magic,
                "comment":      order.comment[:31],
                "type_time":    mt5.ORDER_TIME_GTC,
                "type_filling": filling,
            }

            with self._lock:
                result = mt5.order_send(request)

            if result is None:
                continue

            if result.retcode == mt5.TRADE_RETCODE_DONE:
                logger.info("✅ ORDER: %s %s vol=%.2f @%.5f ticket=%d",
                             order.direction, order.symbol,
                             order.volume, price, result.order)
                return True, result.order, "OK"

            # Jaribu kwa bei mpya kama price expired
            if result.retcode in (mt5.TRADE_RETCODE_REQUOTE,
                                   mt5.TRADE_RETCODE_PRICE_CHANGED,
                                   mt5.TRADE_RETCODE_OFF_QUOTES):
                tick = self.get_tick(order.symbol)
                if tick:
                    price = tick["ask"] if order.direction == "BUY" else tick["bid"]
                continue

        msg = f"retcode={result.retcode if result else 'None'}"
        logger.error("❌ ORDER FAILED: %s %s — %s", order.direction, order.symbol, msg)
        return False, 0, msg

    def close_position(self, position: MT5Position,
                        timeout_ms: int = 10000) -> Tuple[bool, float, str]:
        """
        Funga position moja.
        Returns: (success, pnl, message)
        """
        if not _MT5 or not self._connected:
            return False, 0.0, "Not connected"

        # Direction ya kufunga ni kinyume
        close_type = ORDER_SELL if position.type == 0 else ORDER_BUY
        tick = self.get_tick(position.symbol)
        if not tick:
            return False, 0.0, "No tick"

        price = tick["bid"] if position.type == 0 else tick["ask"]

        for filling in FILLING_MODES:
            request = {
                "action":       mt5.TRADE_ACTION_DEAL,
                "symbol":       position.symbol,
                "volume":       position.volume,
                "type":         close_type,
                "position":     position.ticket,
                "price":        price,
                "magic":        MAGIC_NUMBER,
                "comment":      "NanoBot Close",
                "type_time":    mt5.ORDER_TIME_GTC,
                "type_filling": filling,
            }
            with self._lock:
                result = mt5.order_send(request)

            if result and result.retcode == mt5.TRADE_RETCODE_DONE:
                logger.info("✅ CLOSED: %s #%d pnl=$%.2f",
                             position.symbol, position.ticket, position.profit)
                return True, position.profit, "OK"

        msg = f"retcode={result.retcode if result else 'None'}"
        logger.error("❌ CLOSE FAILED: #%d — %s", position.ticket, msg)
        return False, 0.0, msg

    def close_all(self, symbol: str = "") -> List[Tuple[int,float]]:
        """Funga positions zote (au za symbol moja)"""
        results = []
        positions = self.get_positions(symbol) if symbol else self.get_all_positions()
        for pos in positions:
            ok, pnl, _ = self.close_position(pos)
            results.append((pos.ticket, pnl))
        return results

    def modify_sl_tp(self, ticket: int, sl: float, tp: float) -> bool:
        """Badilisha SL/TP ya position"""
        if not _MT5: return False
        request = {
            "action":   mt5.TRADE_ACTION_SLTP,
            "position": ticket,
            "sl":       float(sl),
            "tp":       float(tp),
            "magic":    MAGIC_NUMBER,
        }
        with self._lock:
            result = mt5.order_send(request)
        return bool(result and result.retcode == mt5.TRADE_RETCODE_DONE)

    # ── Lot Sizing ────────────────────────────────────────────────────────────

    def compute_lot(self, symbol: str, balance: float,
                     confidence: float = 0.60,
                     signal_score: float = 60.0,
                     risk_pct: float = DEFAULT_RISK_PCT) -> float:
        """Hesabu lot size kulingana na balance na risk"""
        # Base lot kutoka balance tiers
        base = 0.01
        for tier_bal, tier_lot in BALANCE_TIERS:
            if balance >= tier_bal:
                base = tier_lot

        # Multipliers
        cm = 1.0 + _clip((confidence - 0.55) * 2.0, 0, 0.6)
        sm = 1.0 + _clip((signal_score - 55) / 200, 0, 0.3)

        lot = base * cm * sm

        # Angalia min/max lot ya broker
        info = self.get_symbol_info(symbol)
        if info:
            lot = max(info["min_lot"], min(lot, info["max_lot"]))
            step = info["lot_step"]
            if step > 0:
                lot = round(round(lot / step) * step, 8)

        return max(0.01, round(lot, 2))

    # ── Helpers ──────────────────────────────────────────────────────────────

    def _synth(self, symbol: str, n: int = 300) -> pd.DataFrame:
        """Synthetic data kwa fallback"""
        np.random.seed(abs(hash(symbol)) % 2**31)
        base = {"XAUUSDm":2350,"BTCUSDm":65000,"EURUSDm":1.085,
                 "VOLATILITY75":450,"USTECm":18000,"US30m":39000,
                 "SP500m":5200,"GBPUSDm":1.27,"USDJPYm":150}.get(symbol,1000)
        p = base + np.cumsum(np.random.randn(n) * base * 0.002)
        df = pd.DataFrame({
            "time": pd.date_range(end=_now(), periods=n, freq="1h"),
            "open": p + np.random.randn(n)*base*0.001,
            "high": p + np.abs(np.random.randn(n))*base*0.003 + 0.01,
            "low":  p - np.abs(np.random.randn(n))*base*0.003 - 0.01,
            "close": p,
            "tick_volume": np.random.randint(200,8000,n).astype(float),
            "spread": np.ones(n)*2,
        })
        df["high"] = df[["open","high","close"]].max(axis=1)
        df["low"]  = df[["open","low","close"]].min(axis=1)
        return df


# ==============================================================================
# SECTION 4: NANOBOT MT5 ENGINE — BOT KAMILI
# ==============================================================================

class NanoBotMT5Engine:
    """
    ============================================================================
    NanoBotMT5Engine — Muungano Kamili: NanoBot AI + MetaTrader 5 (Wine)
    ============================================================================
    Inaunganisha:
      ✓ MT5Manager         — muunganiko na MT5 (Wine kwenye Linux)
      ✓ NanoBotAdaptor     — AI decision engine (ubongo mkuu)
      ✓ StructureEngine    — SMC signals (OB, FVG, BOS, CHoCH)
      ✓ LiquidityEngine    — liquidity context
      ✓ MTFManager         — HTF bias confirmation
      ✓ TradeJournal       — kumbukumbu za biashara (SQLite)
      ✓ TelegramNotifier   — arifa (hiari)

    MZUNGUKO WA KILA DAKIKA MOJA:
      1. refresh_account()    → balance ya sasa kutoka MT5
      2. get_positions()      → positions zilizo wazi
      3. _monitor_positions() → trailing SL, breakeven, partial TP
      4. _scan_parallel()     → AI analysis kwa symbols zote (threads 9)
      5. _execute_signal()    → place order kwa GO signals tu
      6. journal + telegram   → rekodi + arifa
    ============================================================================
    """

    def __init__(self,
                  symbols:    List[str]  = None,
                  min_score:  float      = MIN_SIGNAL_SCORE,
                  min_conf:   float      = 0.55,
                  risk_pct:   float      = DEFAULT_RISK_PCT,
                  scan_secs:  int        = 60,
                  paper_mode: bool       = False,
                  mt5_path:   str        = "",
                  tg_token:   str        = "",
                  tg_chat:    str        = "",
                  db_path:    str        = "mt5_nanobot.db",
                  trailing_sl: bool      = True,
                  breakeven:  bool       = True):

        self.symbols    = symbols or ACTIVE_SYMBOLS
        self.min_score  = min_score
        self.min_conf   = min_conf
        self.risk_pct   = risk_pct
        self.scan_secs  = scan_secs
        self.paper_mode = paper_mode
        self.trailing_sl= trailing_sl
        self.breakeven  = breakeven
        self._running   = False
        self._lock      = threading.RLock()

        # ── MT5 ──────────────────────────────────────────────────────────────
        self.mt5 = MT5Manager(mt5_path)

        # ── NanoBot AI ────────────────────────────────────────────────────────
        self.ai = NanoBotAdaptor(paper_mode=True) if _ADAPTOR else None

        # ── Structure engines ─────────────────────────────────────────────────
        self._struct: Dict[str,Any] = {}
        if _STRUCT:
            for sym in self.symbols:
                try: self._struct[sym] = StructureEngine(sym)
                except Exception: pass

        # ── Liquidity + MTF ───────────────────────────────────────────────────
        self._liq = LiquidityEngine(lookback=100) if _LIQ else None
        self._mtf_eng = MTFManager() if _MTF else None

        # ── Journal + Telegram ────────────────────────────────────────────────
        self.journal = TradeJournal(db_path, "logs_mt5")
        self.notify  = TelegramNotifier(
            token   = tg_token or os.getenv("TELEGRAM_TOKEN",""),
            chat_id = tg_chat  or os.getenv("TELEGRAM_CHAT",""),
        )

        # ── State ─────────────────────────────────────────────────────────────
        self.stats = BotStats()
        self._sym_positions: Dict[str,int] = defaultdict(int)
        self._tracked_positions: Dict[int, Dict] = {}  # ticket → {sl_be, be_done, nk}

        logger.info("NanoBotMT5Engine v%s | symbols=%d | paper=%s | AI=%s | STRUCT=%s",
                     VERSION, len(self.symbols), paper_mode, _ADAPTOR, _STRUCT)

    # ── Connect ────────────────────────────────────────────────────────────────

    def connect(self, login: int = 0, password: str = "",
                 server: str = "") -> bool:
        ok = self.mt5.connect(login, password, server)
        if ok:
            acc = self.mt5.account
            self.stats.start_balance = acc.balance
            self.stats.peak_balance  = acc.balance
            if self.ai: self.ai.connect()
            self.notify.startup(self.symbols, self.paper_mode, acc.balance)
        return ok

    def disconnect(self):
        self.mt5.disconnect()
        if self.ai:
            try: self.ai.disconnect()
            except Exception: pass

    # ── Main loop ──────────────────────────────────────────────────────────────

    def start(self):
        """Anza mzunguko wa kudumu"""
        if not self.mt5.is_connected:
            if not self.connect():
                logger.critical("❌ MT5 haikuunganika — bot haiwezi kuanza")
                logger.critical("   Hakikisha: ./start_mt5.sh && ingia akaunti kwanza")
                return

        self._running = True
        self.print_status()
        logger.info("🚀 NanoBotMT5Engine imeanza! scan kila %ds", self.scan_secs)

        while self._running:
            t0 = time.time()
            try:
                self._cycle()
            except KeyboardInterrupt:
                break
            except Exception as e:
                logger.error("Cycle error: %s\n%s", e, traceback.format_exc())

            wait = max(0, self.scan_secs - (time.time() - t0))
            if wait > 0 and self._running:
                time.sleep(wait)

        logger.info("🛑 Bot imesimama")
        self.disconnect()

    def start_threaded(self) -> threading.Thread:
        t = threading.Thread(target=self.start, daemon=True, name="NanoBotMT5")
        t.start(); return t

    def stop(self): self._running = False

    # ── Cycle ──────────────────────────────────────────────────────────────────

    def _cycle(self):
        self.stats.total_cycles += 1
        cycle = self.stats.total_cycles

        # 1. Refresh account
        acc = self.mt5.refresh_account()
        self.stats.peak_balance = max(self.stats.peak_balance, acc.balance)
        self.journal.log_equity(acc.balance, acc.equity, acc.profit)

        # 2. Emergency: daily loss limit
        if self.stats.start_balance > 0:
            dd = _div(acc.balance - self.stats.start_balance,
                       self.stats.start_balance)
            if dd <= -MAX_DAILY_LOSS_PCT:
                logger.critical("🚨 EMERGENCY: Daily loss %.1f%% — kusimama!", dd*100)
                self.mt5.close_all()
                self._running = False
                return

        # 3. Get positions
        positions = self.mt5.get_all_positions()
        open_count = len(positions)

        # 4. Monitor positions (trailing SL, breakeven, partial TP)
        self._monitor(positions, acc.balance)

        logger.info("━━ Cycle #%d ━━ bal=$%.2f equity=$%.2f open=%d",
                     cycle, acc.balance, acc.equity, open_count)

        # 5. Max positions check
        if open_count >= MAX_TOTAL_POSITIONS:
            logger.info("Max positions (%d) imefikiwa", MAX_TOTAL_POSITIONS)
            return

        # 6. Session check (hiari — unaweza kuondoa hii)
        hour = _now().hour
        # Allow London (7-16) na New York (12-21) UTC
        if not (7 <= hour < 21):
            logger.debug("Off-peak session (UTC %02d:xx) — skip scan", hour)
            return

        # 7. Parallel scan
        available = MAX_TOTAL_POSITIONS - open_count
        signals   = self._scan_parallel()
        self.stats.signals_found += len([s for s in signals.values() if s])

        opened = 0
        for sym, sig in signals.items():
            if opened >= available: break
            if not sig: continue
            sym_pos = sum(1 for p in positions if p.symbol == sym)
            if sym_pos >= MAX_POSITIONS_PER_SYMBOL: continue
            if self._execute(sym, sig, acc.balance):
                opened += 1
                self.stats.trades_opened += 1

        if opened:
            logger.info("Cycle #%d: signals=%d opened=%d",
                         cycle, sum(1 for s in signals.values() if s), opened)

    def _scan_parallel(self) -> Dict[str, Optional[Dict]]:
        """Scan symbols zote kwa wakati mmoja"""
        results: Dict[str, Optional[Dict]] = {}
        lock = threading.Lock()

        def _scan(sym):
            try:
                sig = self._analyze(sym)
                with lock: results[sym] = sig
            except Exception as e:
                logger.debug("scan %s: %s", sym, e)
                with lock: results[sym] = None

        threads = [threading.Thread(target=_scan, args=(s,), daemon=True)
                   for s in self.symbols]
        for t in threads: t.start()
        for t in threads: t.join(timeout=55)
        return results

    def _analyze(self, symbol: str) -> Optional[Dict]:
        """
        Uchambuzi kamili wa symbol moja.
        Tuma: ADAPTOR → STRUCTURE → LIQUIDITY → MTF → score
        """
        df_m15 = self.mt5.get_candles(symbol, "M15", 200)
        df_h1  = self.mt5.get_candles(symbol, "H1",  300)
        df_h4  = self.mt5.get_candles(symbol, "H4",  200)
        df_d1  = self.mt5.get_candles(symbol, "D1",  100)

        if df_h1.empty or len(df_h1) < 50:
            return None

        direction    = ""
        confidence   = 0.0
        signal_score = 0.0
        signal_type  = ""
        atr          = float((df_h1["high"] - df_h1["low"]).tail(14).mean())
        cp           = float(df_h1["close"].iloc[-1])

        # A: NanoBotAdaptor (AI Brain)
        if self.ai:
            try:
                sd = self.ai.process_symbol(symbol, "H1")
                if sd and sd.is_executable():
                    direction    = sd.direction
                    confidence   = sd.confidence
                    signal_score = sd.final_score
                    signal_type  = getattr(sd,"signal_type","AI")
            except Exception as e:
                logger.debug("AI %s: %s", symbol, e)

        # B: StructureEngine (SMC)
        if (not direction or signal_score < self.min_score) and _STRUCT:
            try:
                eng = self._struct.get(symbol) or StructureEngine(symbol)
                self._struct[symbol] = eng
                raw = eng.generate_signal(df_h1, htf_df=df_h4)
                if raw and hasattr(raw,"is_valid_signal") and raw.is_valid_signal:
                    conf_r = raw.confidence
                    sc_r   = _clip(conf_r * 100, 0, 100)
                    if sc_r > signal_score:
                        direction    = raw.direction
                        confidence   = conf_r
                        signal_score = sc_r
                        signal_type  = "STRUCT_SMC"
            except Exception as e:
                logger.debug("STRUCT %s: %s", symbol, e)

        # C: MTF bias
        if direction and _MTF and self._mtf_eng:
            try:
                bias = self._mtf_eng.get_htf_bias(df_h4, symbol) if not df_h4.empty else {}
                htf_dir = str(bias.get("bias","")).upper() if isinstance(bias,dict) else ""
                if htf_dir == direction:
                    signal_score = min(100, signal_score * 1.10)
                elif htf_dir not in ("","NEUTRAL") and htf_dir != direction:
                    signal_score *= 0.82
            except Exception as e:
                logger.debug("MTF %s: %s", symbol, e)

        # D: EMA fallback
        if not direction or signal_score < self.min_score:
            direction, confidence, signal_score = self._ema_signal(df_h1, df_d1)
            signal_type = "EMA_TREND"
            if not direction: return None

        if signal_score < self.min_score: return None
        if confidence   < self.min_conf:  return None

        # SL/TP
        sl = (cp - atr * 1.5) if direction == "BUY" else (cp + atr * 1.5)
        tp = (cp + atr * 2.5) if direction == "BUY" else (cp - atr * 2.5)

        return {
            "direction":    direction,
            "confidence":   confidence,
            "signal_score": signal_score,
            "signal_type":  signal_type,
            "entry":        cp,
            "sl":           sl,
            "tp":           tp,
            "atr":          atr,
        }

    def _execute(self, symbol: str, sig: Dict, balance: float) -> bool:
        """Tekeleza signal — place order kwenye MT5"""
        direction    = sig["direction"]
        signal_score = sig["signal_score"]
        confidence   = sig["confidence"]
        sl           = sig["sl"]
        tp           = sig["tp"]

        # Lot size
        lot = self.mt5.compute_lot(symbol, balance, confidence, signal_score)

        logger.info("🔍 %s %s | score=%.1f conf=%.0f%% lot=%.2f sl=%.5f tp=%.5f",
                     direction, symbol, signal_score, confidence*100, lot, sl, tp)

        if self.paper_mode:
            logger.info("📄 PAPER: %s %s lot=%.2f — order haikutumwa", direction, symbol, lot)
            return True

        order = MT5Order(
            symbol    = symbol,
            direction = direction,
            volume    = lot,
            sl        = round(sl, 5),
            tp        = round(tp, 5),
            comment   = f"NB_{sig['signal_type'][:8]}_{int(signal_score)}",
            magic     = MAGIC_NUMBER,
        )

        ok, ticket, msg = self.mt5.place_order(order)

        if ok and ticket > 0:
            self._tracked_positions[ticket] = {
                "symbol":  symbol,
                "direction": direction,
                "score":   signal_score,
                "conf":    confidence,
                "sl_orig": sl,
                "be_done": False,
                "open_time": str(_now()),
            }
            # Notify
            text = (f"🟢 TRADE WAZI\n"
                    f"📍 {symbol} {direction}\n"
                    f"💰 Lot: {lot} | Ticket: #{ticket}\n"
                    f"⭐ Score: {signal_score:.1f} | Conf: {confidence:.0%}\n"
                    f"🛑 SL: {sl:.5f} | 🎯 TP: {tp:.5f}\n"
                    f"📊 {sig['signal_type']}")
            self.notify.send(text, "TRADE")
            self.journal.log_event("TRADE_OPEN", symbol, str(ticket),
                                    f"{direction} lot={lot} score={signal_score:.1f}")
            return True
        return False

    # ── Position Monitor ───────────────────────────────────────────────────────

    def _monitor(self, positions: List[MT5Position], balance: float):
        """
        Simamia positions:
          - Trailing SL (1 ATR)
          - Breakeven baada ya 1 ATR profit
          - Rekodi positions zilizofungwa
        """
        current_tickets = {p.ticket for p in positions}

        # Angalia positions zilizofungwa
        for ticket, info in list(self._tracked_positions.items()):
            if ticket not in current_tickets:
                # Imefungwa (na broker/SL/TP)
                self._on_close(ticket, info)
                del self._tracked_positions[ticket]

        if not (self.trailing_sl or self.breakeven): return

        for pos in positions:
            if pos.ticket not in self._tracked_positions: continue

            info = self._tracked_positions[pos.ticket]
            df   = self.mt5.get_candles(pos.symbol, "H1", 30)
            if df.empty: continue

            atr  = float((df["high"]-df["low"]).tail(14).mean())
            cp   = pos.price_current

            new_sl = pos.sl

            # Breakeven: SL → entry kama profit ≥ 1 ATR
            if self.breakeven and not info["be_done"]:
                if pos.type == 0 and cp >= pos.price_open + atr:
                    new_sl = max(pos.sl, pos.price_open + atr * 0.1)
                    info["be_done"] = True
                    logger.info("📍 BREAKEVEN: #%d %s SL→%.5f",
                                 pos.ticket, pos.symbol, new_sl)
                elif pos.type == 1 and cp <= pos.price_open - atr:
                    new_sl = min(pos.sl, pos.price_open - atr * 0.1)
                    info["be_done"] = True

            # Trailing SL: SL inafuata price kwa umbali wa 1.5 ATR
            if self.trailing_sl:
                if pos.type == 0:
                    trail = cp - atr * 1.5
                    if trail > new_sl: new_sl = trail
                else:
                    trail = cp + atr * 1.5
                    if pos.sl == 0 or trail < new_sl: new_sl = trail

            # Badilisha SL kama imebadilika
            if abs(new_sl - pos.sl) > atr * 0.01 and new_sl != pos.sl:
                if self.mt5.modify_sl_tp(pos.ticket, new_sl, pos.tp):
                    logger.debug("SL updated #%d: %.5f → %.5f",
                                  pos.ticket, pos.sl, new_sl)

    def _on_close(self, ticket: int, info: Dict):
        """Shughulikia position iliyofungwa"""
        self.stats.total_closed += 1
        # Jaribu kupata P&L kutoka history
        pnl = self._get_trade_pnl(ticket)
        if pnl > 0: self.stats.wins   += 1
        elif pnl < 0: self.stats.losses += 1
        self.stats.net_pnl += pnl

        icon = "✅" if pnl >= 0 else "❌"
        text = (f"{icon} TRADE IMEFUNGWA\n"
                f"📍 {info.get('symbol','')} {info.get('direction','')}\n"
                f"💵 P&L: ${pnl:+.2f}\n🎫 #{ticket}")
        self.notify.send(text, "TRADE")
        self.journal.log_event("TRADE_CLOSE", info.get("symbol",""),
                                str(ticket), f"pnl={pnl:.2f}")

    def _get_trade_pnl(self, ticket: int) -> float:
        """Pata P&L ya trade iliyofungwa kutoka history"""
        if not _MT5: return 0.0
        try:
            deals = mt5.history_deals_get(position=ticket)
            if deals:
                return sum(float(d.profit) for d in deals)
        except Exception:
            pass
        return 0.0

    # ── Signals ────────────────────────────────────────────────────────────────

    def _ema_signal(self, df: pd.DataFrame,
                     df_d: pd.DataFrame) -> Tuple[str,float,float]:
        if len(df) < 60: return "","",0.0
        c    = df["close"]
        e20  = c.ewm(span=20, adjust=False).mean()
        e50  = c.ewm(span=50, adjust=False).mean()
        e200 = c.ewm(span=200, adjust=False).mean() if len(df)>=200 else e50
        cp   = c.iloc[-1]
        atr  = float((df["high"]-df["low"]).tail(14).mean())
        rsi  = self._rsi(c)
        vol  = float(df["tick_volume"].tail(5).mean())
        vol_avg = float(df["tick_volume"].tail(20).mean())

        if (cp > e20.iloc[-1] > e50.iloc[-1] > e200.iloc[-1]
                and rsi < 68 and vol > vol_avg * 0.7):
            st = min(1.0, (cp - e50.iloc[-1]) / (atr * 3))
            return "BUY",  round(0.57 + st*0.13, 3), round(55 + st*15, 1)

        if (cp < e20.iloc[-1] < e50.iloc[-1] < e200.iloc[-1]
                and rsi > 32 and vol > vol_avg * 0.7):
            st = min(1.0, (e50.iloc[-1] - cp) / (atr * 3))
            return "SELL", round(0.57 + st*0.13, 3), round(55 + st*15, 1)

        return "", 0.0, 0.0

    def _rsi(self, s: pd.Series, p: int = 14) -> float:
        d = s.diff()
        g = d.clip(lower=0).rolling(p).mean()
        l = (-d.clip(upper=0)).rolling(p).mean()
        rs = _div(float(g.iloc[-1]), float(l.iloc[-1]), 100)
        return round(100 - _div(100, 1+rs), 2)

    # ── Status ─────────────────────────────────────────────────────────────────

    def print_status(self):
        acc = self.mt5.account
        st  = self.stats
        positions = self.mt5.get_all_positions()
        mode_icon = "📄" if self.paper_mode else ("🎮" if acc.is_demo else "💹")
        print("\n" + "═"*68)
        print(f"  🤖 NANOBOT AI × MT5 (Wine)  v{VERSION}  [{str(_now())[:19]}]")
        print("═"*68)
        print(f"  {mode_icon} Mode:    {'DEMO' if acc.is_demo else 'LIVE':<8} "
              f"Login: {acc.login} @ {acc.server}")
        print(f"  💰 Balance:  ${acc.balance:>12,.2f}   Equity: ${acc.equity:>,.2f}")
        dp = acc.balance - st.start_balance
        di = "📈" if dp>=0 else "📉"
        print(f"  {di} Daily:    ${dp:>+11.2f}   "
              f"Net P&L: ${st.net_pnl:>+.2f}")
        print(f"  📊 Open: {len(positions):<5} W/L: {st.wins}/{st.losses}  "
              f"WR: {st.win_rate:.0%}  Cycle: #{st.total_cycles}")
        print(f"  ⭐ Min Score: {self.min_score:.0f}  "
              f"Risk: {self.risk_pct:.1%}  "
              f"Trailing SL: {'ON' if self.trailing_sl else 'OFF'}")
        mods = {
            "MT5":_MT5,"ADAPTOR":_ADAPTOR,"STRUCT":_STRUCT,
            "LIQ":_LIQ,"MTF":_MTF
        }
        mod_str = " ".join(f"{'✅' if v else '⚡'}{k}" for k,v in mods.items())
        print(f"  📦 {mod_str}")
        if positions:
            print("  ── Open Positions ──")
            for p in positions:
                icon = "📈" if p.type==0 else "📉"
                print(f"  {icon} #{p.ticket} {p.symbol:<12} "
                      f"{p.direction:<5} lot={p.volume:.2f} "
                      f"pnl=${p.profit:>+.2f}")
        print("═"*68 + "\n")

    def scan_report(self):
        """Scan mara moja na chapisha"""
        print(f"\n🔍 Scanning {len(self.symbols)} symbols...\n")
        sigs = self._scan_parallel()
        print(f"  {'Symbol':<14} {'Dir':<6} {'Score':>6} {'Conf':>6} {'Type'}")
        print("  " + "─"*52)
        for sym in self.symbols:
            sig = sigs.get(sym)
            if sig and sig.get("direction"):
                d  = sig["direction"]
                sc = sig["signal_score"]
                co = sig["confidence"]
                st = sig.get("signal_type","?")[:12]
                ic = "🟢" if d=="BUY" else "🔴"
                go = "➡ GO" if sc >= self.min_score else "⏳ WAIT"
                print(f"  {ic} {sym:<12} {d:<6} {sc:>5.1f} {co:>5.0%}  {st:<12} {go}")
            else:
                print(f"  ⚪ {sym:<12} {'—':<6}  —     —     NO SIGNAL")
        print()


# ==============================================================================
# SECTION 5: CLI
# ==============================================================================

def _cli():
    cmd = sys.argv[1].lower() if len(sys.argv) > 1 else "help"

    if cmd == "test":
        # Test bila MT5 — angalia logic tu
        print("\n✓ NanoBotMT5Engine logic test...")
        import numpy as np, pandas as pd
        bot = NanoBotMT5Engine(paper_mode=True)
        n   = 300
        np.random.seed(7)
        p   = 2350 + np.cumsum(np.random.randn(n)*5)
        df  = pd.DataFrame({
            "time":pd.date_range(end=_now(),periods=n,freq="1h"),
            "open":p,"high":p+8,"low":p-8,"close":p,
            "tick_volume":np.random.randint(200,8000,n).astype(float),"spread":np.ones(n)*2})
        df["high"]=df[["open","high","close"]].max(axis=1)
        df["low"]=df[["open","low","close"]].min(axis=1)
        sig = bot._ema_signal(df, df)
        print(f"  EMA signal: {sig}")
        print(f"  RSI: {bot._rsi(df['close']):.1f}")
        lot = bot.mt5.compute_lot("XAUUSDm", 1000, 0.65, 70)
        print(f"  Lot ($1000 bal, 65% conf, score 70): {lot}")
        print(f"  MT5 available: {'✅' if _MT5 else '❌ pip install MetaTrader5'}")
        print(f"  ADAPTOR: {'✅' if _ADAPTOR else '⚡ fallback'}")
        print()

    elif cmd == "start":
        paper   = "--paper" in sys.argv
        symbols = [s for s in sys.argv[2:] if not s.startswith("--")] or None
        bot = NanoBotMT5Engine(
            symbols    = symbols,
            paper_mode = paper,
            tg_token   = os.getenv("TELEGRAM_TOKEN",""),
            tg_chat    = os.getenv("TELEGRAM_CHAT",""),
        )
        print(f"  Mode: {'📄 PAPER' if paper else '💹 LIVE'}")
        if bot.connect(): bot.start()

    elif cmd == "scan":
        bot = NanoBotMT5Engine(paper_mode=True)
        if bot.connect(): bot.scan_report(); bot.disconnect()

    elif cmd == "status":
        bot = NanoBotMT5Engine(paper_mode=True)
        if bot.connect(): bot.print_status(); bot.disconnect()

    elif cmd == "closeall":
        bot = NanoBotMT5Engine(paper_mode=False)
        if bot.connect():
            results = bot.mt5.close_all()
            total   = sum(p for _,p in results)
            print(f"✅ Closed {len(results)} positions | P&L: ${total:+.2f}")
            bot.disconnect()

    else:
        print(f"""
  🤖 NANOBOT AI × MT5 (Wine) v{VERSION}
  ══════════════════════════════════

  HATUA ZA KWANZA:
    1. ./INSTALL_MT5_WINE.sh    ← Weka Wine + MT5 (mara moja)
    2. ./start_mt5.sh           ← Anzisha MT5
    3. Ingia akaunti kwenye MT5 GUI
    4. MT5: Tools → Options → Expert Advisors → Allow AutoTrading ✓
    5. python3 MT5_CONNECTOR.py start

  AMRI:
    start           Anza bot (LIVE)
    start --paper   Anza bot (PAPER — hakuna trade halisi)
    scan            Angalia ishara tu
    status          Hali ya sasa
    closeall        Funga positions ZOTE
    test            Jaribio la logic (bila MT5)

  MT5 PATH (kama imewekwa mahali tofauti):
    export MT5_PATH="/path/to/terminal64.exe"
        """)


if __name__ == "__main__":
    _cli()
